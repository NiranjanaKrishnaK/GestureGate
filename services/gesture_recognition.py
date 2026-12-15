import math
from collections.abc import Sequence
from typing import Any


OPEN_PALM = "Open_Palm"
CLOSED_FIST = "Closed_Fist"
NO_GESTURE = "No_Gesture"
FINGER_JOINTS = ((5, 6, 7), (9, 10, 11), (13, 14, 15), (17, 18, 19))


def _point(landmark: Any) -> tuple[float, float, float]:
    return float(landmark.x), float(landmark.y), float(landmark.z)


def _joint_angle(first: Any, joint: Any, third: Any) -> float:
    first_point = _point(first)
    joint_point = _point(joint)
    third_point = _point(third)
    first_vector = tuple(a - b for a, b in zip(first_point, joint_point))
    second_vector = tuple(a - b for a, b in zip(third_point, joint_point))
    first_length = math.sqrt(sum(value * value for value in first_vector))
    second_length = math.sqrt(sum(value * value for value in second_vector))
    if first_length == 0 or second_length == 0:
        return 0.0
    cosine = sum(a * b for a, b in zip(first_vector, second_vector))
    cosine /= first_length * second_length
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _distance(first: Any, second: Any) -> float:
    first_point = _point(first)
    second_point = _point(second)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first_point, second_point)))


def classify_hands(hands: Sequence[Any]) -> dict[str, Any]:
    """Classify a single detected hand using finger-joint geometry, not an ML model."""
    scores = {OPEN_PALM: 0.0, CLOSED_FIST: 0.0, NO_GESTURE: 1.0}
    if not hands:
        return {
            "gesture": NO_GESTURE,
            "confidence": 1.0,
            "scores": scores,
            "landmark_status": "No hand landmarks detected.",
        }

    if len(hands) != 1 or len(hands[0].landmark) < 21:
        scores[NO_GESTURE] = 0.0
        return {
            "gesture": NO_GESTURE,
            "confidence": 0.0,
            "scores": scores,
            "landmark_status": "Show one complete hand for gesture recognition.",
        }

    landmarks = hands[0].landmark
    wrist = _point(landmarks[0])
    index_mcp = _point(landmarks[5])
    pinky_mcp = _point(landmarks[17])
    index_vector = tuple(value - origin for value, origin in zip(index_mcp, wrist))
    pinky_vector = tuple(value - origin for value, origin in zip(pinky_mcp, wrist))
    palm_normal = (
        index_vector[1] * pinky_vector[2] - index_vector[2] * pinky_vector[1],
        index_vector[2] * pinky_vector[0] - index_vector[0] * pinky_vector[2],
        index_vector[0] * pinky_vector[1] - index_vector[1] * pinky_vector[0],
    )
    normal_length = math.sqrt(sum(value * value for value in palm_normal))
    palm_facing_score = (
        _clamp((abs(palm_normal[2]) / normal_length - 0.45) / 0.4)
        if normal_length > 0
        else 0.0
    )
    palm_width = _distance(landmarks[5], landmarks[17])
    thumb_spread = (
        _distance(landmarks[4], landmarks[5]) / palm_width
        if palm_width > 0
        else 0.0
    )
    thumb_score = _clamp((thumb_spread - 0.35) / 0.5)
    angles = [
        _joint_angle(landmarks[mcp], landmarks[pip], landmarks[dip])
        for mcp, pip, dip in FINGER_JOINTS
    ]
    extended = sum(angle >= 150.0 for angle in angles)
    curled = sum(angle <= 130.0 for angle in angles)
    raw_open_score = sum(_clamp((angle - 130.0) / 50.0) for angle in angles) / len(angles)
    raw_fist_score = sum(_clamp((150.0 - angle) / 40.0) for angle in angles) / len(angles)
    open_score = raw_open_score * palm_facing_score * thumb_score
    fist_score = raw_fist_score * palm_facing_score
    scores[OPEN_PALM] = open_score
    scores[CLOSED_FIST] = fist_score

    if (
        extended >= 3
        and raw_open_score > raw_fist_score
        and palm_facing_score >= 0.5
        and thumb_spread >= 0.55
    ):
        gesture = OPEN_PALM
        confidence = open_score
    elif (
        curled >= 3
        and raw_fist_score > raw_open_score
        and palm_facing_score >= 0.5
    ):
        gesture = CLOSED_FIST
        confidence = fist_score
    else:
        gesture = NO_GESTURE
        confidence = _clamp(1.0 - max(open_score, fist_score))
    scores[NO_GESTURE] = _clamp(1.0 - max(open_score, fist_score))
    return {
        "gesture": gesture,
        "confidence": confidence,
        "scores": scores,
        "landmark_status": (
            "One hand detected; palm-facing check passed."
            if palm_facing_score >= 0.5
            else "Turn one complete hand toward the camera."
        ),
    }


class ConsecutiveGestureGate:
    def __init__(
        self,
        confidence_threshold: float = 0.65,
        required_frames: int = 10,
        stability_seconds: float = 1.2,
        cooldown_seconds: float = 3.0,
    ) -> None:
        if not 0.0 <= confidence_threshold <= 1.0:
            raise ValueError("confidence_threshold must be between 0 and 1.")
        if required_frames < 1:
            raise ValueError("required_frames must be at least 1.")
        if stability_seconds < 0:
            raise ValueError("stability_seconds cannot be negative.")
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds cannot be negative.")
        self.confidence_threshold = confidence_threshold
        self.required_frames = required_frames
        self.stability_seconds = stability_seconds
        self.cooldown_seconds = cooldown_seconds
        self._gesture: str | None = None
        self._count = 0
        self._stable_since: float | None = None
        self._last_navigation_at: float | None = None

    @property
    def count(self) -> int:
        return self._count

    def reset(self) -> None:
        self._gesture = None
        self._count = 0
        self._stable_since = None

    def evaluate(self, gesture: str, confidence: float, now: float) -> dict[str, Any]:
        if not math.isfinite(confidence) or confidence < self.confidence_threshold:
            self.reset()
            return {"count": 0, "navigate_to": None, "message": "Uncertain prediction – Keep scanning."}
        if gesture not in (OPEN_PALM, CLOSED_FIST):
            self.reset()
            return {"count": 0, "navigate_to": None, "message": "No gesture detected – Keep scanning."}
        if (
            self._last_navigation_at is not None
            and now - self._last_navigation_at < self.cooldown_seconds
        ):
            self.reset()
            return {"count": 0, "navigate_to": None, "message": "Navigation cooldown active. Keep scanning."}

        if self._gesture != gesture:
            self._gesture = gesture
            self._count = 0
            self._stable_since = None
        self._count = min(self._count + 1, self.required_frames)
        if self._count < self.required_frames:
            return {
                "count": self._count,
                "navigate_to": None,
                "message": f"{gesture.replace('_', ' ')} detected – Confirming... {self._count}/{self.required_frames}",
            }

        if self._stable_since is None:
            self._stable_since = now
        if now - self._stable_since < self.stability_seconds:
            return {
                "count": self._count,
                "navigate_to": None,
                "message": f"{gesture.replace('_', ' ')} detected – Confirming stability...",
            }

        self._last_navigation_at = now
        destination = "/learning" if gesture == OPEN_PALM else "/chatbot"
        message = (
            "Open Palm detected – Opening Learning Hub..."
            if gesture == OPEN_PALM
            else "Closed Fist detected – Opening AI Chat..."
        )
        return {"count": self._count, "navigate_to": destination, "message": message}

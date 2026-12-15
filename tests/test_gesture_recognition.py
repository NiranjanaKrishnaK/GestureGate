import math
from types import SimpleNamespace
import unittest

from services.gesture_recognition import (
    CLOSED_FIST,
    NO_GESTURE,
    OPEN_PALM,
    ConsecutiveGestureGate,
    classify_hands,
)


def hand_with_finger_angles(angles, palm_facing=True):
    landmarks = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
    landmarks[0] = SimpleNamespace(x=0.0, y=1.0, z=0.0)
    if palm_facing:
        mcp_x_positions = (0.3, 0.1, -0.1, -0.3)
        landmarks[17] = SimpleNamespace(x=-0.3, y=0.0, z=0.0)
    else:
        mcp_x_positions = (0.0, 0.1, -0.1, 0.0)
        landmarks[17] = SimpleNamespace(x=0.0, y=0.0, z=0.6)
    landmarks[4] = SimpleNamespace(x=0.9, y=0.0, z=0.0)
    for (mcp, pip, dip), angle, mcp_x in zip(
        ((5, 6, 7), (9, 10, 11), (13, 14, 15), (17, 18, 19)),
        angles,
        mcp_x_positions,
    ):
        mcp_z = 0.6 if mcp == 17 and not palm_facing else 0.0
        landmarks[mcp] = SimpleNamespace(x=mcp_x, y=0.0, z=mcp_z)
        landmarks[pip] = SimpleNamespace(x=mcp_x + 1.0, y=0.0, z=mcp_z)
        landmarks[dip] = SimpleNamespace(
            x=mcp_x + 1.0 - math.cos(math.radians(angle)),
            y=math.sin(math.radians(angle)),
            z=mcp_z,
        )
    return SimpleNamespace(landmark=landmarks)


class GestureRecognitionTests(unittest.TestCase):
    def test_open_palm_requires_extended_fingers(self):
        result = classify_hands([hand_with_finger_angles([175, 170, 175, 170])])
        self.assertEqual(result["gesture"], OPEN_PALM)

    def test_closed_fist_requires_curled_fingers(self):
        result = classify_hands([hand_with_finger_angles([90, 100, 95, 105])])
        self.assertEqual(result["gesture"], CLOSED_FIST)

    def test_missing_or_ambiguous_hand_is_no_gesture(self):
        self.assertEqual(classify_hands([])["gesture"], NO_GESTURE)
        self.assertEqual(classify_hands([hand_with_finger_angles([140] * 4)])["gesture"], NO_GESTURE)
        self.assertEqual(
            classify_hands([hand_with_finger_angles([175] * 4, palm_facing=False)])["gesture"],
            NO_GESTURE,
        )

    def test_gate_requires_ten_uninterrupted_confident_frames(self):
        gate = ConsecutiveGestureGate(confidence_threshold=0.65)
        for frame in range(9):
            decision = gate.evaluate(OPEN_PALM, 0.9, frame / 30)
            self.assertIsNone(decision["navigate_to"])
        for frame in range(9, 60):
            decision = gate.evaluate(OPEN_PALM, 0.9, frame / 30)
            if decision["navigate_to"]:
                break
        self.assertEqual(decision["navigate_to"], "/learning")

    def test_gate_resets_on_class_change_no_gesture_and_low_confidence(self):
        gate = ConsecutiveGestureGate(confidence_threshold=0.65)
        for frame in range(4):
            gate.evaluate(OPEN_PALM, 0.9, frame)
        gate.evaluate(CLOSED_FIST, 0.9, 4)
        self.assertEqual(gate.count, 1)
        gate.evaluate(NO_GESTURE, 1.0, 5)
        self.assertEqual(gate.count, 0)
        gate.evaluate(OPEN_PALM, 0.5, 6)
        self.assertEqual(gate.count, 0)

    def test_low_confidence_no_gesture_is_reported_as_uncertain(self):
        gate = ConsecutiveGestureGate(confidence_threshold=0.65)
        decision = gate.evaluate(NO_GESTURE, 0.2, 0)
        self.assertIn("Uncertain", decision["message"])
        self.assertEqual(gate.count, 0)

    def test_gate_applies_navigation_cooldown(self):
        gate = ConsecutiveGestureGate(confidence_threshold=0.65, cooldown_seconds=3.0)
        for frame in range(10):
            decision = gate.evaluate(OPEN_PALM, 0.9, frame / 30)
        for frame in range(10, 60):
            decision = gate.evaluate(OPEN_PALM, 0.9, frame / 30)
            if decision["navigate_to"]:
                break
        self.assertEqual(decision["navigate_to"], "/learning")
        self.assertIn("cooldown", gate.evaluate(CLOSED_FIST, 0.9, 2.0)["message"])


if __name__ == "__main__":
    unittest.main()

import logging
import threading
import time
from typing import Any

import cv2

from services.gesture_recognition import ConsecutiveGestureGate, classify_hands
from services.hand_detection import HandDetector

LOGGER = logging.getLogger(__name__)


class CameraService:
    def __init__(self, camera_index: int = 0, confidence_threshold: float = 0.65) -> None:
        self.camera_index = camera_index
        self._gate = ConsecutiveGestureGate(confidence_threshold=confidence_threshold)
        self._lock = threading.Lock()
        self._stream_condition = threading.Condition(self._lock)
        self._lifecycle_lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._latest_frame: bytes | None = None
        self._active_streams = 0
        self._session_generation = 0
        self._status: dict[str, Any] = self._initial_status()

    def _initial_status(self) -> dict[str, Any]:
        return {
            "camera_status": "Initialising",
            "model_status": "Waiting",
            "gesture": "Waiting for gesture",
            "confidence": 0.0,
            "scores": {"Open_Palm": 0.0, "Closed_Fist": 0.0, "No_Gesture": 0.0},
            "consecutive_count": 0,
            "required_frames": self._gate.required_frames,
            "confidence_threshold": self._gate.confidence_threshold,
            "navigation_eligible": False,
            "scanner_status": "Initialising camera...",
            "landmark_status": "Waiting for hand landmarks.",
            "navigate_to": None,
        }

    def start(self) -> int:
        with self._lifecycle_lock:
            worker = self._worker
            if worker is not None and worker.is_alive():
                status = self.status()
                if (
                    not self._stop_event.is_set()
                    and status["camera_status"] not in ("Unavailable", "Stopped")
                    and not status.get("navigate_to")
                ):
                    return self._session_generation
                worker.join(timeout=3.0)
                if worker.is_alive():
                    message = "The previous camera session is still stopping. Please retry."
                    self._update_status(
                        camera_status="Unavailable",
                        scanner_status=message,
                    )
                    raise RuntimeError(message)

            self._stop_event.clear()
            with self._lock:
                self._latest_frame = None
                self._gate.reset()
                self._status = self._initial_status()
            self._worker = threading.Thread(
                target=self._run,
                name="gesturegate-camera",
                daemon=True,
            )
            self._session_generation += 1
            self._worker.start()
            return self._session_generation

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                **self._status,
                "scores": dict(self._status["scores"]),
            }

    def latest_frame(self) -> bytes | None:
        with self._lock:
            return self._latest_frame

    @property
    def active_stream_count(self) -> int:
        with self._lock:
            return self._active_streams

    def stream_is_current(self, session_id: int) -> bool:
        with self._lifecycle_lock:
            worker = self._worker
            return (
                session_id == self._session_generation
                and not self._stop_event.is_set()
                and worker is not None
                and worker.is_alive()
            )

    def stream(self, session_id: int):
        with self._lifecycle_lock:
            if not self.stream_is_current(session_id):
                return
            with self._stream_condition:
                self._active_streams += 1
        try:
            while not self._stop_event.is_set():
                frame = self.latest_frame()
                if frame is not None:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                status = self.status()
                if status.get("navigate_to") or status["camera_status"] in ("Unavailable", "Stopped"):
                    return
                time.sleep(0.04)
        finally:
            with self._stream_condition:
                self._active_streams -= 1
                self._stream_condition.notify_all()

    def stop(self, timeout: float = 3.0, wait_for_streams: bool = True) -> bool:
        with self._lifecycle_lock:
            deadline = time.monotonic() + timeout
            if wait_for_streams:
                with self._stream_condition:
                    while self._active_streams:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            return False
                        self._stream_condition.wait(remaining)

            self._stop_event.set()
            self._session_generation += 1
            worker = self._worker
            if worker is not None and worker is not threading.current_thread():
                worker.join(timeout=max(0.0, deadline - time.monotonic()))
                if worker.is_alive():
                    self._update_status(
                        camera_status="Unavailable",
                        scanner_status="Camera is still stopping. Please retry.",
                    )
                    return False

            self._update_status(
                camera_status="Stopped",
                scanner_status="Scanner stopped.",
                navigate_to=None,
                consecutive_count=0,
                navigation_eligible=False,
            )
            return True

    def _update_status(self, **updates: Any) -> None:
        with self._lock:
            self._status.update(updates)

    def _run(self) -> None:
        capture = None
        detector = None
        error_message = None
        try:
            capture = cv2.VideoCapture(self.camera_index)
            if not capture.isOpened():
                raise RuntimeError(
                    f"Camera {self.camera_index} is unavailable. Check its connection and close other camera apps."
                )
            detector = HandDetector()
            self._update_status(
                camera_status="Ready",
                model_status="MediaPipe Hands geometry rules ready",
                scanner_status="Scanner ready – Show a gesture.",
            )

            while not self._stop_event.is_set():
                success, frame = capture.read()
                if not success or frame is None:
                    raise RuntimeError("The webcam stopped returning frames.")
                frame = cv2.flip(frame, 1)
                frame, hands = detector.process(frame)
                classification = classify_hands(hands)
                decision = self._gate.evaluate(
                    classification["gesture"],
                    classification["confidence"],
                    time.monotonic(),
                )
                status = {
                    "camera_status": "Ready",
                    "model_status": "MediaPipe Hands geometry rules ready",
                    "gesture": classification["gesture"],
                    "confidence": classification["confidence"],
                    "scores": classification["scores"],
                    "consecutive_count": decision["count"],
                    "required_frames": self._gate.required_frames,
                    "confidence_threshold": self._gate.confidence_threshold,
                    "navigation_eligible": decision["navigate_to"] is not None,
                    "scanner_status": decision["message"],
                    "landmark_status": classification["landmark_status"],
                    "navigate_to": decision["navigate_to"],
                }
                encoded, jpeg = cv2.imencode(".jpg", frame)
                if not encoded:
                    raise RuntimeError("Could not encode the processed camera frame.")
                with self._lock:
                    self._status.update(status)
                    self._latest_frame = jpeg.tobytes()
                if decision["navigate_to"]:
                    break
        except Exception as error:
            error_message = str(error) or "Camera processing failed."
            LOGGER.exception("GestureGate camera processing stopped.")
        finally:
            cleanup_error = None
            try:
                if detector is not None:
                    detector.close()
            except Exception as error:
                cleanup_error = str(error) or "MediaPipe cleanup failed."
                LOGGER.exception("GestureGate hand detector cleanup failed.")
            finally:
                if capture is not None:
                    try:
                        capture.release()
                    except Exception as error:
                        cleanup_error = str(error) or "Webcam cleanup failed."
                        LOGGER.exception("GestureGate webcam cleanup failed.")
            if error_message:
                self._update_status(
                    camera_status="Unavailable",
                    scanner_status=error_message,
                )
            elif cleanup_error:
                self._update_status(
                    camera_status="Unavailable",
                    scanner_status=cleanup_error,
                )
            elif self.status().get("navigate_to"):
                self._update_status(camera_status="Stopped")
            elif self._stop_event.is_set():
                self._update_status(
                    camera_status="Stopped",
                    scanner_status="Scanner stopped.",
                )

    def shutdown(self) -> None:
        self.stop(wait_for_streams=False)

from typing import Any

import cv2
import mediapipe as mp


class HandDetector:
    def __init__(self) -> None:
        self._hands_api = mp.solutions.hands
        self._hands = self._hands_api.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._drawing = mp.solutions.drawing_utils

    def process(self, frame: Any) -> tuple[Any, list[Any]]:
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self._hands.process(rgb_frame)
        detected_hands = results.multi_hand_landmarks or []
        for hand_landmarks in detected_hands:
            self._drawing.draw_landmarks(
                frame,
                hand_landmarks,
                self._hands_api.HAND_CONNECTIONS,
            )
        return frame, detected_hands

    def close(self) -> None:
        self._hands.close()

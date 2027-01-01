import threading
from typing import Optional

import cv2
import mediapipe as mp
import numpy as np

from quatro.control.camera.base import CameraController
from quatro.control.camera.lean import (
    EARS,
    EYES,
    HIPS,
    SHOULDERS,
    WRISTS,
    compute_hands_tilt,
    compute_lean,
)
from quatro.control.motion_detection_heuristics import HeuristicsDetector

MIN_HAND_SIZE = 0.2  # Relative to the image size
INDEX_FINGER_TIP = mp.solutions.hands.HandLandmark.INDEX_FINGER_TIP
WRIST = mp.solutions.hands.HandLandmark.WRIST
NOSE = mp.solutions.pose.PoseLandmark.NOSE
# Same order as the COCO joints
LEAN_JOINTS = EYES + EARS + SHOULDERS + WRISTS + HIPS
MEDIAPIPE_JOINTS = (2, 5, 7, 8, 11, 12, 15, 16, 23, 24)


class MediaPipeController(CameraController):
    """Controller implementation using MediaPipe for pose and hand detection.

    Waiting for a frame and detecting the pose takes several game frames, so this runs
    in a background thread. Except when displaying the webcam feed, as OpenCV windows
    have to be updated from the main thread.
    """

    def __init__(
        self,
        webcam_show: bool = False,
        allow_hand_control: bool = False,
        allow_body_control: bool = True,
        track_marker: bool = False,
    ):
        super().__init__(
            webcam_show, allow_hand_control, allow_body_control, track_marker
        )
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            raise RuntimeError("Cannot open the webcam")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640 if track_marker else 320)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480 if track_marker else 240)

        self.motion_detector = HeuristicsDetector()
        self.hands = None
        self.pose = None
        if allow_hand_control:
            self.hands = mp.solutions.hands.Hands(
                max_num_hands=1,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.7,
            )
        if allow_body_control:
            self.pose = mp.solutions.pose.Pose(min_detection_confidence=0.7)

        self._stop = threading.Event()
        self._thread = None
        if not webcam_show:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            super().process_webcam()

    def process_webcam(self) -> None:
        """Nothing to do when the background thread is already updating the position."""
        if self._thread is None:
            super().process_webcam()

    def get_frame(self) -> Optional[np.ndarray]:
        success, frame = self.cap.read()
        if not success:
            self._stop.wait(0.1)  # Do not hog the CPU if the webcam is unplugged
            return None
        if self.marker_tracker is not None:
            self.marker_tracker.update(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        return frame

    def detect_position(self, frame: Optional[np.ndarray]) -> Optional[float]:
        """Hand position if there's one and it's allowed, otherwise position of the nose."""
        if frame is None:
            return None
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        position = None
        if self.hands is not None:
            position = self._detect_hand(rgb_frame, frame)
        if position is None and self.pose is not None:
            position = self._detect_body(rgb_frame, frame)
        return position

    def _detect_hand(
        self, rgb_frame: np.ndarray, display_frame: np.ndarray
    ) -> Optional[float]:
        hands_landmarks = self.hands.process(rgb_frame).multi_hand_landmarks
        if not hands_landmarks:
            return None
        hand = hands_landmarks[0]
        if self.webcam_show:
            mp.solutions.drawing_utils.draw_landmarks(
                display_frame, hand, mp.solutions.hands.HAND_CONNECTIONS
            )
        finger, wrist = hand.landmark[INDEX_FINGER_TIP], hand.landmark[WRIST]
        hand_size = ((finger.x - wrist.x) ** 2 + (finger.y - wrist.y) ** 2) ** 0.5
        return finger.x if hand_size > MIN_HAND_SIZE else None

    def _detect_body(
        self, rgb_frame: np.ndarray, display_frame: np.ndarray
    ) -> Optional[float]:
        body = self.pose.process(rgb_frame).pose_landmarks
        self.current_lean = self.current_hands = None
        if not body:
            return None
        if self.webcam_show:
            mp.solutions.drawing_utils.draw_landmarks(
                display_frame, body, mp.solutions.pose.POSE_CONNECTIONS
            )
        height, width = rgb_frame.shape[:2]
        keypoints = {
            index: (
                body.landmark[joint].x * width,
                body.landmark[joint].y * height,
                body.landmark[joint].visibility,
            )
            for index, joint in zip(LEAN_JOINTS, MEDIAPIPE_JOINTS)
        }
        self.current_lean = compute_lean(keypoints)
        self.current_hands = compute_hands_tilt(keypoints)
        nose = body.landmark[NOSE]
        self.current_action = self.motion_detector.infer_action(nose.y)
        return nose.x

    def release_resources(self) -> None:
        """Release camera and cleanup resources."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        self.cap.release()
        for model in (self.hands, self.pose):
            if model is not None:
                model.close()
        if self.webcam_show:
            cv2.destroyAllWindows()

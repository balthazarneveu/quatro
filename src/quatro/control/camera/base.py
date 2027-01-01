from abc import ABC, abstractmethod
from typing import Optional, Tuple

import cv2
import numpy as np

SMOOTHING = 0.3  # Weight of the previous position


class CameraController(ABC):
    """Track the lateral position of the player in front of the camera.

    Call `process_webcam` at each frame, then read `current_position`:
    from 0 (left) to 1 (right), None when nobody is detected.
    """

    def __init__(
        self,
        webcam_show: bool = False,
        allow_hand_control: bool = False,
        allow_body_control: bool = True,
        track_marker: bool = False,
    ):
        """Base camera controller class.

        Args:
            webcam_show (bool): Whether to show the webcam feed
            allow_hand_control (bool): Whether to enable hand control
            allow_body_control (bool): Whether to enable body control
            track_marker (bool): Whether to look for an ArUco marker, used as a wheel
        """
        assert (
            allow_hand_control or allow_body_control
        ), "At least one control mode must be enabled."
        self.allow_body_control = allow_body_control
        self.allow_hand_control = allow_hand_control
        self.webcam_show = webcam_show
        self.current_position: Optional[float] = None
        self.current_action: Optional[str] = None
        # In degrees, positive when leaning to the right. None if unknown
        self.current_lean: Optional[float] = None
        # (degrees, reliability) of the line between the hands. None if unknown
        self.current_hands: Optional[Tuple[float, float]] = None
        self.marker_tracker = None
        if track_marker:
            from quatro.control.camera.marker import MarkerTracker

            self.marker_tracker = MarkerTracker()
        self._previous_position: Optional[float] = None

    @property
    def current_marker(self) -> Optional[float]:
        """Angle of the marker in degrees, None if it is not visible."""
        return None if self.marker_tracker is None else self.marker_tracker.angle

    @abstractmethod
    def get_frame(self) -> Optional[np.ndarray]:
        """Get a BGR frame from the camera, None if not available or not needed."""

    @abstractmethod
    def detect_position(self, frame: Optional[np.ndarray]) -> Optional[float]:
        """Detect the lateral position of the player, None if nobody is found.

        Args:
            frame: Mirrored frame. Annotated in place if webcam_show is True
        """

    @abstractmethod
    def release_resources(self) -> None:
        """Release camera and cleanup resources."""

    def process_webcam(self) -> None:
        """Update the current position from the camera."""
        frame = self.get_frame()
        if frame is not None:
            frame = cv2.flip(frame, 1)
        position = self.detect_position(frame)
        # Single assignment: may be read from another thread
        self.current_position = self._smooth(position)
        if self.webcam_show and frame is not None:
            cv2.imshow("Webcam Feed", frame)
            cv2.waitKey(1)

    def _smooth(self, position: Optional[float]) -> Optional[float]:
        if position is None:
            return None
        if self._previous_position is not None:
            position = (1 - SMOOTHING) * position + SMOOTHING * self._previous_position
        self._previous_position = position
        return position

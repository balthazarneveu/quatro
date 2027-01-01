"""ArUco marker used as a steering wheel: glued on a stick, a plate, handlebars..."""

import math
import time
from typing import Optional

import cv2
import numpy as np

DICTIONARY = cv2.aruco.DICT_4X4_50
MAX_AGE = 0.5  # seconds. The marker may be blurry or hidden for a short time


def angle_difference(a: float, b: float) -> float:
    """a - b in degrees, between -180 and 180"""
    return (a - b + 180) % 360 - 180


class MarkerTracker:
    def __init__(self):
        parameters = cv2.aruco.DetectorParameters()
        # Small markers, far from the camera
        parameters.minMarkerPerimeterRate = 0.02
        dictionary = cv2.aruco.getPredefinedDictionary(DICTIONARY)
        self.detector = cv2.aruco.ArucoDetector(dictionary, parameters)
        self._last = None  # angle, time. Single assignment: read from another thread

    def update(self, gray: np.ndarray) -> None:
        """Find the closest marker in an image which is NOT mirrored."""
        corners, _ids, _rejected = self.detector.detectMarkers(gray)
        if len(corners) == 0:
            return
        closest = max(corners, key=lambda c: cv2.contourArea(c.astype(np.float32)))
        top_left, top_right, bottom_right, bottom_left = closest.reshape(4, 2)
        dx, dy = (top_right - top_left) + (bottom_right - bottom_left)
        # The player is facing the camera: the direction is inverted
        self._last = -math.degrees(math.atan2(dy, dx)), time.monotonic()

    @property
    def angle(self) -> Optional[float]:
        """Rotation in degrees, positive = turned to the right by the player.

        None if the marker is not visible.
        """
        last = self._last
        if last is None or time.monotonic() - last[1] > MAX_AGE:
            return None
        return last[0]


def create_marker_image(size: int, marker_id: int = 0) -> np.ndarray:
    dictionary = cv2.aruco.getPredefinedDictionary(DICTIONARY)
    return cv2.aruco.generateImageMarker(dictionary, marker_id, size)

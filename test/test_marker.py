import cv2
import numpy as np
import pytest

from quatro.control.camera.marker import (
    MAX_AGE,
    MarkerTracker,
    angle_difference,
    create_marker_image,
)
from quatro.control.lean_control import LeanControl


def create_scene(angle, size=60, glued=0):
    """Camera image of a marker turned to the right by the player (angle in degrees)"""
    scene = np.full((960, 1280), 120, np.uint8)
    marker = np.rot90(create_marker_image(240), glued)
    marker = cv2.copyMakeBorder(marker, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    # cv2 rotates counterclockwise, which is the right of a player facing the camera
    matrix = cv2.getRotationMatrix2D((160, 160), angle, size / 240)
    matrix[:, 2] += (540, 340)
    return cv2.warpAffine(
        marker, matrix, (1280, 960), scene, cv2.INTER_AREA, cv2.BORDER_TRANSPARENT
    )


@pytest.mark.parametrize("angle", [-60, -20, 0, 20, 60])
@pytest.mark.parametrize("size", [30, 150])  # pixels
def test_marker_angle(angle, size):
    tracker = MarkerTracker()
    tracker.update(create_scene(angle, size))
    assert tracker.angle == pytest.approx(angle, abs=3)


def test_marker_disappears(monkeypatch):
    tracker = MarkerTracker()
    assert tracker.angle is None
    tracker.update(create_scene(10))
    tracker.update(np.zeros((960, 1280), np.uint8))
    assert tracker.angle is not None  # May only be blurry
    angle, time = tracker._last
    tracker._last = angle, time - MAX_AGE
    assert tracker.angle is None


def test_angle_difference():
    assert angle_difference(-170, 170) == 20
    assert angle_difference(10, 350) == 20


class FakeBody:
    current_lean = None
    current_hands = None
    current_marker = None

    def __init__(self):
        self.tracker = MarkerTracker()

    def show(self, *args, **kwargs):
        self.tracker.update(create_scene(*args, **kwargs))
        self.current_marker = self.tracker.angle

    def process_webcam(self):
        pass


@pytest.mark.parametrize("glued", range(4))
@pytest.mark.parametrize("use_hands", [True, False])
def test_steer_with_a_marker_glued_in_any_direction(glued, use_hands):
    """Without seeing the body at all"""
    body = FakeBody()
    control = LeanControl(body, use_hands)
    for angle, expected in ((5, 0.02), (60, 1), (-60, -1), (27, 0.5)):
        body.show(angle, glued=glued)
        for _ in range(150):
            control.update(1 / 60)
        assert control.ready and control.player_visible
        assert control.steering == pytest.approx(expected, abs=0.05)
    body.current_marker = None  # Back to the body
    body.current_lean = 0.0
    for _ in range(60):
        control.update(1 / 60)
    assert control.marker_angle is None and abs(control.steering) < 0.05

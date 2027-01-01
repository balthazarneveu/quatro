import math

import numpy as np
import pytest

from quatro.control.camera.player_selection import PlayerSelector


def test_central_person_is_selected_first():
    assert PlayerSelector().select([0.05, 0.55, 0.9], 0.0) == 1


def test_player_is_followed_in_front_of_spectators():
    """The player moves from one side to the other, with people behind and on the sides"""
    selector = PlayerSelector()
    selector.select([0.5], 0.0)
    for step in range(1, 200):
        player = 0.5 + 0.13 * math.sin(step * 0.2)
        # The order given by the camera is not reliable
        people = [0.05, 0.5, player, 0.92] if step % 2 else [player, 0.92, 0.5, 0.05]
        if abs(player - 0.5) > 0.05:  # Otherwise both are at the same place
            assert people[selector.select(people, step * 0.1)] == player
        else:
            selector.position = player


def test_hidden_player_is_not_replaced_by_someone_on_the_side():
    selector = PlayerSelector()
    selector.select([0.45, 0.95], 0.0)
    assert selector.select([0.95], 0.5) is None
    assert selector.select([0.95, 0.5], 1.0) == 1
    # The player left for good
    assert selector.select([0.95], 5.0) == 0
    # But the game is for the person in the center, as soon as there's one
    assert selector.select([0.95, 0.6], 5.1) == 1


def test_nobody():
    assert PlayerSelector().select([], 0.0) is None


def test_camera_controller_ignores_spectators():
    picamera = pytest.importorskip("quatro.control.camera.picamera_controller")
    controller = object.__new__(picamera.PiCameraController)
    picamera.CameraController.__init__(controller)
    controller.last_keypoints = None
    controller.player_selector = PlayerSelector()

    def person(x, confidence=0.9):
        return np.tile([x, 240.0, confidence], (17, 1))

    people = np.stack([person(620), person(320), person(10), person(330, 0.0)])
    controller._select_player(people)
    controller.process_webcam()
    assert controller.current_position == pytest.approx(0.5)

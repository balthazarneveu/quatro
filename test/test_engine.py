import numpy as np
import pygame
import pytest

from quatro.control.motion_detection_heuristics import HeuristicsDetector
from quatro.engine.pinhole_camera import Camera
from quatro.engine.smoothing import SmoothFollower


def test_projection_matches_rotation_matrices():
    camera = Camera(x=1, y=40, z=2, focal_length=1000, w=720, h=1280)
    camera.pitch, camera.yaw = -18.0, 12.0  # Angles can be modified while playing
    pitch, yaw = np.radians([camera.pitch, camera.yaw])
    rotation_x = np.array(
        [
            [1, 0, 0],
            [0, np.cos(pitch), -np.sin(pitch)],
            [0, np.sin(pitch), np.cos(pitch)],
        ]
    )
    rotation_y = np.array(
        [[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]]
    )
    x, y, z = rotation_x @ rotation_y @ (np.array([5.0, 7.0, 60.0]) - [1, 40, 2])
    expected = (1000 * x / z + 360, -1000 * y / z + 640)
    assert tuple(camera.project(pygame.Vector3(5, 7, 60))) == pytest.approx(expected)


def test_point_behind_camera_is_not_projected():
    assert Camera().project(pygame.Vector3(0, 0, -1)) is None


@pytest.mark.parametrize("step, action", [(-0.1, "JUMP"), (0.1, "CROUCH"), (0, None)])
def test_motion_heuristics(step, action):
    detector = HeuristicsDetector()
    for index in range(10):
        detector.infer_action(0.5 + index * step)
    assert detector.current_action == action


def test_follower_is_smooth_between_camera_updates():
    """The camera runs at 10 fps and the game at 60 fps"""
    follower = SmoothFollower()
    position, positions = 0.0, []
    for frame in range(120):
        target = min((frame // 6) * 1.0, 10.0)  # Jumps by 1 at each camera update
        position = follower.update(position, target, 1 / 60)
        positions.append(position)
    steps = np.diff(positions)
    assert steps.min() > -1e-6  # Never goes backwards
    assert steps.max() < 0.25  # No jump
    assert positions[-1] == pytest.approx(10.0, abs=1e-2)

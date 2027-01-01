import math
import random

import numpy as np
import pygame
import pytest

from quatro.control.pose_control import HOLD_DURATION, PoseControl
from quatro.control.properties import WEBCAM
from quatro.games import pose_train
from quatro.games.common import SCORE, WIN
from quatro.games.pose_world import (
    ARRIVED,
    DEPARTURE,
    EASY_POSES,
    HELPED,
    NUM_GATES,
    OPEN,
    POSES,
    PROFILE,
    SIMPLE_POSES,
    STAGE_GATES,
    STATION,
    STOP_DISTANCE,
    Pose,
    TrainWorld,
    choose_poses,
    get_direction,
    pose_matches,
)

ALL_POSES = EASY_POSES + SIMPLE_POSES + POSES + [PROFILE]
STAGE = [OPEN] * STAGE_GATES
JOURNEY = (STAGE + [STATION, DEPARTURE]) * 3 + STAGE + [ARRIVED]
RELAXED = Pose("", ((8, 5), (8, 5)))


def create_keypoints(pose, wrists=0.8, elbows=0.8, error=0.0, width=110):
    """Keypoints (not mirrored) of a player doing this pose"""
    keypoints = np.zeros((17, 3))
    half = width / 2 * (0.3 if pose.profile else 1)
    keypoints[3], keypoints[4] = (350, 130, 0.8), (290, 130, 0.0 if pose.profile else 1)
    for side, angles in enumerate(pose.arms):
        sign = 1 if side else -1
        position = pygame.Vector2(320 + sign * half, 220)  # Mirrored
        joints = [(position, 0.8)]
        for angle, confidence in zip(angles, (elbows, wrists)):
            angle += random.uniform(-error, error)
            position = position + get_direction(angle, side) * 0.8 * width
            joints.append((position, confidence))
        for index, (point, confidence) in zip((5, 7, 9), joints):
            keypoints[index + side] = (640 - point.x, point.y, confidence)
    return keypoints


class FakeBody:
    last_keypoints = None
    released = False

    def process_webcam(self):
        pass

    def release_resources(self):
        self.released = True


def observe(control, pose, duration=1.0, **options):
    for frame in range(round(duration * 60)):
        if frame % 6 == 0:
            control.body_control.last_keypoints = create_keypoints(pose, **options)
        control.update(1 / 60)
    return control.pose


@pytest.mark.parametrize("pose", ALL_POSES, ids=lambda pose: pose.name)
def test_only_the_right_pose_matches(pose):
    control = PoseControl(FakeBody())
    observe(control, RELAXED)
    body = observe(control, pose, error=6)
    assert [p.name for p in ALL_POSES if pose_matches(body, p)] == [pose.name]


@pytest.mark.parametrize("pose", ALL_POSES, ids=lambda pose: pose.name)
def test_hands_out_of_the_image(pose):
    control = PoseControl(FakeBody())
    observe(control, RELAXED)
    assert not pose_matches(control.pose, pose)
    assert pose_matches(observe(control, pose, wrists=0.0), pose)


@pytest.mark.parametrize("pose", ALL_POSES, ids=lambda pose: pose.name)
def test_approximate_pose(pose):
    for seed in range(10):
        random.seed(seed)
        control = PoseControl(FakeBody())
        observe(control, RELAXED)
        assert pose_matches(observe(control, pose, error=18), pose)


def test_arms_not_visible():
    control = PoseControl(FakeBody())
    observe(control, EASY_POSES[0])
    assert control.arms_visible
    observe(control, EASY_POSES[0], HOLD_DURATION + 0.2, wrists=0.0, elbows=0.0)
    assert control.player_visible and not control.arms_visible
    assert not any(pose_matches(control.pose, pose) for pose in ALL_POSES)
    for _ in range(120):
        control.update(1 / 60)
    assert not control.player_visible


def test_moving_back_is_not_a_profile():
    control = PoseControl(FakeBody())
    for width in np.linspace(140, 90, 60):
        observe(control, RELAXED, 0.1, width=width)
        assert not control.pose.profile
    observe(control, RELAXED, 20, width=45)  # Suddenly far away
    assert not control.pose.profile


def test_choice_of_the_poses():
    for seed in range(50):
        random.seed(seed)
        poses = choose_poses()
        assert len(poses) == NUM_GATES and len(set(poses)) == NUM_GATES
        assert poses[:2] == EASY_POSES and poses.count(PROFILE) == 1
        assert all(a.name != b.name for a, b in zip(poses, poses[1:]))


def play(reaction, error=15, seed=0, **options):
    """Does the pose some time after the previous gate"""
    random.seed(seed)
    world, control = TrainWorld(), PoseControl(FakeBody())
    events, duration, since = [], 0.0, 0.0
    while not world.arrived and duration < 900:
        gate = world.gate
        pose = gate.pose if gate and since > reaction else RELAXED
        observe(control, pose, 0.1, error=error, **options)
        for _ in range(6):
            new = world.update(1 / 60, control.pose, control.player_visible)
            since = 0.0 if new else since + 1 / 60
            events += new
        duration += 0.1
    return world, events, duration


def test_quick_player_never_stops():
    world, events, duration = play(reaction=2)
    assert events == JOURNEY
    assert world.num_perfect == NUM_GATES and 150 < duration < 220


def test_slow_player_arrives_too():
    world, events, duration = play(reaction=11, error=25)
    assert events == JOURNEY
    assert world.num_perfect == 0 and duration < 420


def test_nobody_is_stuck():
    """The train waits at the gate, then goes on"""
    world, control = TrainWorld(), PoseControl(FakeBody())
    observe(control, RELAXED)
    for _ in range(15 * 60):
        assert world.update(1 / 60, control.pose) == []
    gate = world.gate
    assert gate is world.gates[0] and world.speed < 0.5
    assert world.position == pytest.approx(gate.position - STOP_DISTANCE, abs=0.5)
    _, events, _ = play(reaction=math.inf)
    # Some poses are close to the arms down when the gate is easier
    assert len(events) == len(JOURNEY) and events.count(HELPED) > 10


def test_waits_for_the_player():
    world = TrainWorld()
    for _ in range(600):
        world.update(1 / 60, PoseControl(FakeBody()).pose, playing=False)
    assert world.position == 0 and world.waiting == 0


class FakeClock:
    def tick(self, _fps=0):
        return 1000 / 30


def test_win_in_front_of_the_camera(monkeypatch):
    class PlayingBody(FakeBody):
        world, frame = None, 0

        def process_webcam(self):
            self.frame += 1
            if self.frame % 3 == 0:
                gate = self.world.gate
                pose = gate.pose if gate and self.frame > 30 else RELAXED
                self.last_keypoints = create_keypoints(pose)

    body = PlayingBody()

    def create_world():
        body.world = TrainWorld()
        return body.world

    monkeypatch.setattr(pygame.time, "Clock", FakeClock)
    monkeypatch.setattr(pose_train, "TrainWorld", create_world)
    monkeypatch.setattr(pose_train, "create_camera_controller", lambda: body)
    context = pose_train.launch_pose_train(
        (180, 320), audio=False, controller=(WEBCAM,)
    )
    assert context[WIN] and context[SCORE] == NUM_GATES and body.released

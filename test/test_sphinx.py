import random

import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games import sphinx_world as world
from quatro.games.sphinx import SphinxScene
from quatro.games.sphinx_world import Mystery, find_aim, find_pose

STEP = 1 / 30


def create_scene():
    random.seed(0)
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    return SphinxScene(screen, body, short=True), body


def live(mystery, pose=lambda m: None, aim=lambda m: 0.0, energy=0.0):
    """Until the end of the story. Returns the names of the events"""
    names = []
    while mystery.progress < 1:
        events = mystery.update(STEP, pose(mystery), aim(mystery), energy)
        names += [name for name, _ in events]
    return names


@pytest.mark.parametrize("duration", (60, 110))
def test_poses(duration):
    mystery = Mystery(duration)
    assert len(mystery.poses) == mystery.count
    assert set(mystery.poses) == set(range(world.NUM_POSES))
    assert all(a != b for a, b in zip(mystery.poses, mystery.poses[1:]))


@pytest.mark.parametrize("duration", (60, 110))
def test_good_player(duration):
    mystery = Mystery(duration)
    names = live(mystery, lambda m: m.pose, lambda m: m.target or 0.0, 1.0)
    assert mystery.awake_time < world.MIN_SLEEP + 0.1
    assert mystery.by_child == mystery.count == mystery.built
    assert mystery.rays_by_child == world.NUM_RAYS
    assert world.HELPED not in names
    assert names.count(world.ALL_LIT) == names.count(world.PURRS) == 1


@pytest.mark.parametrize("wrong", (False, True))
def test_everything_happens_without_help(wrong):
    """Nothing is done, or always the wrong thing"""
    mystery = Mystery(60)

    def pose(mystery):
        return None if mystery.pose is None else (mystery.pose + 1) % world.NUM_POSES

    def aim(mystery):
        return -(mystery.target or 0.0)

    names = live(mystery, pose, aim) if wrong else live(mystery)
    assert mystery.by_child == mystery.rays_by_child == 0
    assert names.count(world.HELPED) == names.count(world.BUILT) == mystery.count
    assert mystery.rays == world.NUM_RAYS and mystery.stars == world.NUM_STARS


def test_story_waits_for_the_player():
    mystery = Mystery(60)
    for _ in range(300):
        mystery.update(STEP, world.UP, 1.0, 1.0, playing=False)
    assert mystery.time == 0 and not mystery.awake


def test_gestures():
    scene, body = create_scene()
    left_up, right_up = (UP[0], DOWN[1]), (DOWN[0], UP[1])
    for hands, pose, aim in (
        (UP, world.UP, 0),
        (WIDE, world.WIDE, 0),
        (right_up, world.RIGHT, 1),
        (left_up, world.LEFT, -1),
        (((-1.2, 1.0), (1.2, -1.0)), world.RIGHT, 1),
        (((-1.3, -0.25), (1.3, 0.2)), world.WIDE, None),
        (DOWN, None, 0),
    ):
        body.hands = hands
        for _ in range(30):
            body.step(STEP)
            scene.motion.update(STEP)
        assert find_pose(scene.motion) == pose
        if aim is not None:
            assert find_aim(scene.motion) == pytest.approx(aim, abs=0.15)
    body.lean = 20.0  # Leaning is enough for the mirrors
    for _ in range(60):
        body.step(STEP)
        scene.motion.update(STEP)
    assert find_aim(scene.motion) > 0.5


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    scene, body = create_scene()
    frames = 0
    while not scene.finished:
        if mode != "idle":
            scene.autopilot(body)
        body.visible = mode != "leaves" or not 20 < frames * STEP < 28
        body.step(STEP)
        scene.update(STEP)
        if frames % 15 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 110
    assert scene.won
    mystery = scene.mystery
    assert mystery.built == mystery.count and mystery.rays == world.NUM_RAYS
    if mode == "autopilot":
        assert mystery.by_child == mystery.count
        assert mystery.rays_by_child == world.NUM_RAYS

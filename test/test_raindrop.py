"""The raindrop in the eucalyptus"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import raindrop_world as world
from quatro.games.raindrop import RaindropScene
from quatro.games.raindrop_world import Descent

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def go_down(descent, steer=lambda descent: 0.0, limit=400.0):
    """Up to the end. Returns the names of the events, and the duration"""
    names, time = [], 0.0
    while descent.awake is None or descent.awake < world.AWAKE_TIME:
        names += [name for name, _ in descent.update(STEP, steer(descent))]
        assert world.MARGIN - 30 < descent.x < world.WIDTH + 30
        time += STEP
        assert time < limit
    return names, time


@pytest.mark.parametrize("duration", (60, 110))
@pytest.mark.parametrize("steering", (-1.0, 0.0, 1.0))
def test_always_reaches_the_nose(duration, steering):
    descent = Descent(duration)
    names, time = go_down(descent, lambda _: steering)
    assert abs(time - duration) < 8
    for name in (world.LAST, world.PLOP, world.WOKE):
        assert names.count(name) == 1
    assert descent.swallowed > 15 and descent.radius > world.START_RADIUS + 10


def test_lean_chooses_the_side():
    left, right = Descent(60), Descent(60)
    for descent, steering in ((left, -1.0), (right, 1.0)):
        for _ in range(25):
            descent.update(STEP)
        assert descent.on_leaf
        start = descent.x
        for _ in range(20):
            descent.update(STEP, steering)
        assert (descent.x - start) * steering > 20


def test_leaf_bends_under_the_drop():
    descent = Descent(60)
    while not descent.on_leaf:
        descent.update(STEP)
    leaf = descent.level
    largest = 0.0
    while descent.on_leaf:
        descent.update(STEP)
        largest = max(largest, leaf.bend)
    assert largest > 0.12
    for _ in range(150):
        descent._bend(STEP)
    assert abs(leaf.bend) < 0.01


def test_drop_waits_for_the_player():
    descent = Descent(60)
    while not descent.on_leaf:
        descent.update(STEP)
    for _ in range(300):
        descent.update(STEP, 1.0, playing=False)
    assert descent.on_leaf and descent.current == 0


def test_last_leaf_catches_everybody():
    descent = Descent(60)
    descent.time = 50.0
    names, _ = go_down(descent, lambda _: random.uniform(-1, 1))
    assert names.count(world.LAST) == 1


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = RaindropScene(screen, body, short=True)
    frames = 0
    while not scene.finished:
        if mode != "idle":
            scene.autopilot(body)
        body.visible = mode != "leaves" or not 20 < frames * STEP < 28
        body.step(STEP)
        scene.update(STEP)
        if frames % 10 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 110
    assert scene.won
    if mode == "autopilot":
        assert scene.descent.golden >= 5 and scene.descent.riders

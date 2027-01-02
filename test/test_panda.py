"""The panda which walks from the bamboo forest to the festival"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import panda_world as world
from quatro.games.panda import PandaScene
from quatro.games.panda_world import BRIDGE, LANTERN, SHOOT, Walk

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def live(walk, seconds, **gestures):
    """Returns the names of the events"""
    names = []
    for _ in range(round(seconds / STEP)):
        names += [name for name, _ in walk.update(STEP, **gestures)]
    return names


def go_to(walk, item, distance):
    walk.position = item.position - distance
    for other in walk.hangings:
        other.done = other.done or other.position < walk.position


@pytest.mark.parametrize("duration", (60, 110))
def test_idle_child_sees_everything(duration):
    walk = Walk(duration)
    names = live(walk, duration + 2)
    assert names.count(world.ARRIVED) == 1 and walk.finished
    assert names.count(world.UNDER) == names.count(world.DUCKED) == len(walk.bars)
    assert walk.grabbed == walk.ducked == 0
    assert {hanging.kind for hanging in walk.hangings} == {SHOOT, LANTERN}


@pytest.mark.parametrize("side", (-1, 1))
def test_grabs_with_the_arm_of_this_side(side):
    for good in (True, False):
        walk = Walk(60)
        hanging = next(h for h in walk.hangings if h.side == side)
        go_to(walk, hanging, 55)
        arm = side if good else -side
        names = live(walk, 1.0, arms=(arm < 0, arm > 0))
        assert hanging.grabbed == good
        assert (world.GRABBED in names) == good


def test_any_arm_is_enough_when_close():
    walk = Walk(60)
    hanging = walk.hangings[0]
    go_to(walk, hanging, 200)
    arms = (hanging.side > 0, hanging.side < 0)  # The other one
    live(walk, 2.0, steering=float(hanging.side), arms=arms)
    assert hanging.grabbed


def test_crouching_rolls_faster():
    walking, rolling = Walk(60), Walk(60)
    live(walking, 2)
    names = live(rolling, 2, crouch=1.0)
    assert world.ROLLED in names and rolling.roll is not None
    assert rolling.position > 1.25 * walking.position
    live(rolling, 1.5)
    assert rolling.roll is None


@pytest.mark.parametrize("crouch", (0.0, 1.0))
def test_rolls_under_the_bars(crouch):
    walk = Walk(60)
    bar = walk.bars[0]
    go_to(walk, bar, 60)
    while bar.age is None:
        walk.update(STEP, crouch=crouch)
    assert walk.roll is not None
    assert bar.ducked == (crouch > 0)


def test_bridge():
    walk = Walk(60)
    start, end = (limit * walk.length for limit in BRIDGE)
    assert walk.height(start - 1) == walk.height(end + 1) == 0
    assert walk.height((start + end) / 2) == pytest.approx(world.BRIDGE_HEIGHT)


def test_waits_for_the_player():
    here, away = Walk(60), Walk(60)
    live(here, 10)
    names = live(away, 10, playing=False, arms=(True, True))
    assert away.position < 0.5 * here.position and away.time == 0
    assert world.GRABBED not in names


def test_raising_the_arms_releases_lanterns():
    walk = Walk(60)
    walk.position = walk.length - 1
    live(walk, 0.5)
    assert walk.party is not None
    names = live(walk, 1, arms=(True, True))
    assert names == [world.RELEASED]  # Once for each gesture
    live(walk, 0.2)
    assert live(walk, 0.2, arms=(True, False)) == [world.RELEASED]


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    scene = PandaScene(screen, body, short=True)
    frames = 0
    while not scene.finished:
        if mode != "idle":
            scene.autopilot(body)
        body.visible = mode != "leaves" or not 8 < frames * STEP < 15
        body.step(STEP)
        scene.update(STEP)
        if frames % 10 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 95
    walk = scene.walk
    assert scene.won and scene.stars == (2 if mode == "idle" else 3)
    if mode == "autopilot":
        assert walk.grabbed >= 0.8 * walk.total and walk.ducked >= len(walk.bars) - 1

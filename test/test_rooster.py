"""The rooster which wakes up the farm, then the sun"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import rooster_world as world
from quatro.games.rooster import SLEEPERS, RoosterScene
from quatro.games.rooster_world import Farm

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def live(farm, seconds, flapping=False, period=0.0, playing=True):
    """period: of the hands going up and down. Returns the names of the events"""
    names = []
    for _ in range(round(seconds / STEP)):
        hands = None
        if period:
            hands = -1.0 if farm.time % period < period / 2 else 1.0
        names += [name for name, _ in farm.update(STEP, flapping, hands, playing)]
    return names


@pytest.mark.parametrize("duration", (60, 110))
def test_idle_child_sees_everything(duration):
    farm = Farm(duration)
    names = live(farm, duration + 1)
    assert names.count(world.LANDED) == world.NUM_PERCHES
    assert names.count(world.SUNRISE) == 1 and farm.finished
    assert farm.strokes == farm.hops == 0
    # Time for the sun
    assert farm.top_time < 0.56 * duration
    assert farm.sunrise > 0.9 * duration


def test_flapping_climbs_faster():
    lazy, busy = Farm(60), Farm(60)
    live(lazy, 12)
    live(busy, 12, flapping=True)
    assert busy.perch >= lazy.perch + 2


def test_hands_raise_the_sun():
    slow, fast = Farm(60), Farm(60)
    for farm, period in ((slow, 0.0), (fast, 1.3)):
        live(farm, 20, flapping=True)
        assert farm.raising
        live(farm, 10, period=period)
    assert fast.strokes >= 7 and fast.sun > slow.sun + 0.3
    live(fast, 25, period=1.3)
    assert fast.finished


def test_still_hands_do_not_raise_the_sun():
    farm = Farm(60)
    live(farm, 20, flapping=True)
    for height in (-1.0, 0.1, -0.2, -1.0):
        for _ in range(20):
            farm.update(STEP, False, height)
    assert farm.strokes == 1


def test_waits_for_the_player():
    farm = Farm(60)
    live(farm, 5)
    place = farm.climb
    live(farm, 20, playing=False)
    assert farm.climb == place


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    scene = RoosterScene(screen, body, short=True)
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
        assert frames * STEP < 90
    assert scene.won and scene.stars == (2 if mode == "idle" else 3)
    assert len(scene.woken) == sum(map(len, SLEEPERS.values()))

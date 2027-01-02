"""The laziest koala of the bush"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import koala_world as world
from quatro.games.koala import KoalaScene
from quatro.games.koala_world import Journey

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def travel(journey, seconds=None, until=None, **gestures):
    """Returns the names of the events"""
    names, time = [], 0.0
    while time < (seconds or 200) and not (until and until(journey)):
        names += [name for name, _ in journey.update(STEP, **gestures)]
        time += STEP
    return names


def on_the_road(journey):
    return journey.part == world.ROAD


def test_moving_wakes_the_koala_sooner():
    lazy, active = Journey(60), Journey(60)
    names = travel(lazy, until=on_the_road)
    travel(active, until=on_the_road, energy=1.0)
    assert active.time < lazy.time - 2 and lazy.time < 20
    for name in (world.DROP, world.SLEPT, world.WOKE, world.THUD):
        assert names.count(name) == 1
    assert names.count(world.BARK) == 3


def test_all_the_gears_in_order():
    journey = Journey(60)
    travel(journey, until=on_the_road, energy=1.0)
    gears = []
    while journey.part == world.ROAD:
        events = journey.update(STEP, running=1.0)
        gears += [detail for name, detail in events if name == world.FASTER]
    assert gears == [world.WALK, world.TROT, world.RUN, world.ROCKET]
    assert journey.overtaken >= 8


def test_stops_then_dozes():
    journey = Journey(110)
    travel(journey, until=on_the_road, energy=1.0)
    travel(journey, seconds=6, running=1.0)
    fast = journey.speed
    names = travel(journey, seconds=12)
    assert fast > 20 and journey.speed == 0
    assert world.SLOWER in names and world.DOZED in names
    assert world.WOKE in travel(journey, seconds=1, running=0.8)


def test_jumps_over_a_log():
    journey = Journey(60)
    travel(journey, until=on_the_road, energy=1.0)
    travel(journey, seconds=7, running=1.0)
    journey.jump, journey.logs = None, []
    names = [name for name, _ in journey.update(STEP, running=1.0, jump=True)]
    assert world.LEAPT in names and len(journey.logs) == 1
    log = journey.logs[0]
    while log.depth < world.KOALA:
        journey.update(STEP, running=1.0)
    assert journey.height > 90


def test_idle_child_arrives_too():
    journey = Journey(60)
    names = travel(journey, until=lambda journey: journey.progress >= 1)
    assert world.ARRIVED in names and world.ASLEEP in names
    assert names.count(world.CUDDLE) == world.FRIENDS
    assert world.LATE in names and world.PASSED in names


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = KoalaScene(screen, body, short=True)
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
        assert scene.journey.overtaken >= 6 and scene.journey.leaps >= 2

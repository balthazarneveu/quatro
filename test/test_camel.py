"""The caravan in the desert"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import camel_world as world
from quatro.games.camel import CamelScene
from quatro.games.camel_world import Caravan

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def travel(caravan, until=1.0, push=0.0, crouch=None, jump=None):
    """Returns the names of the events"""
    names = []
    while caravan.progress < until:
        low = 0.9 if crouch and crouch(caravan) else 0.0
        leap = bool(jump and jump(caravan))
        names += [name for name, _ in caravan.update(STEP, push, low, leap)]
        assert caravan.height >= caravan.ground(caravan.x) - 1e-6
    return names


def downhill(caravan):
    return caravan.slope(caravan.x) < -0.1


def test_story_without_any_gesture():
    caravan = Caravan(60)
    names = travel(caravan)
    for name in (
        world.STORMY,
        world.CLEAR,
        world.MIRAGE_SEEN,
        world.VANISHED,
        world.ARRIVED,
        world.NIGHTFALL,
        world.CAMPED,
    ):
        assert names.count(name) == 1
    assert names.count(world.FRIEND) == world.NUM_FRIENDS
    assert names.count(world.GULP) >= 6


@pytest.mark.parametrize("duration", (60, 110))
def test_arrives_in_time(duration):
    for push in (-1.0, 0.0, 1.0):
        caravan = Caravan(duration)
        travel(caravan, world.OASIS + 0.03, push, crouch=downhill)
        assert caravan.arrived and not caravan.sliding


def test_leaning_and_sliding_are_faster():
    lazy, pushing, sliding = Caravan(60), Caravan(60), Caravan(60)
    travel(lazy, 0.3)
    travel(pushing, 0.3, push=1.0)
    names = travel(sliding, 0.3, push=1.0, crouch=downhill)
    assert world.SLID in names
    assert sliding.x > 1.1 * pushing.x > 1.3 * lazy.x


def test_leap_from_the_top():
    caravan = Caravan(60)
    while caravan.distance_to_top() > 110 or caravan.ground(caravan.x) < 100:
        caravan.update(STEP)
    names = [name for name, _ in caravan.update(STEP, jump=True)]
    assert world.LEAPT not in names  # A bit early: waits for the top
    highest = 0.0
    while world.LANDED not in names:
        names += [name for name, _ in caravan.update(STEP)]
        highest = max(highest, caravan.height - caravan.ground(caravan.x))
    assert names.count(world.LEAPT) == 1 and highest > 150


def test_closed_eyes_shorten_the_storm():
    brave, wise = Caravan(60), Caravan(60)
    travel(brave, 0.6)
    travel(wise, 0.6, crouch=lambda caravan: caravan.storm > 0)
    assert wise.clear_time < brave.clear_time


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    scene = CamelScene(screen, body, short=True)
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
    if mode == "autopilot":
        assert scene.caravan.slides >= 2 and scene.caravan.leaps >= 2
        assert scene.caravan.caught >= 8

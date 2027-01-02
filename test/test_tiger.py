"""The young tiger of the palace"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import tiger_world as world
from quatro.games.tiger import TigerScene
from quatro.games.tiger_world import CURTAIN, CUSHIONS, Journey

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def live(journey, seconds, **gestures):
    """Returns the names of the events"""
    names = []
    for _ in range(round(seconds / STEP)):
        names += [name for name, _ in journey.update(STEP, **gestures)]
    return names


def go_before(journey, kind):
    obstacle = next(o for o in journey.obstacles if o.kind == kind)
    journey.position = journey.target = obstacle.position - 15
    return obstacle


def test_roar_lights_the_lamps_little_by_little():
    journey = Journey(60)
    assert world.ROARED in live(journey, STEP, roar=True)
    first = journey.front
    live(journey, 0.5)
    assert first < journey.front < journey.target
    live(journey, 1.5)
    assert journey.front == journey.target and journey.roars == 1


def test_arms_kept_up_do_not_roar_all_the_time():
    assert live(Journey(60), 5, roar=True).count(world.ROARED) <= 3


def test_cushions():
    journey = Journey(60)
    go_before(journey, CUSHIONS)
    assert world.BOUNCED in live(journey, 0.6)
    journey = Journey(60)
    go_before(journey, CUSHIONS)
    assert world.CLEARED in live(journey, 0.6, jump=True)


def test_curtain():
    journey = Journey(60)
    go_before(journey, CURTAIN)
    assert world.TANGLED in live(journey, 0.6)
    journey = Journey(60)
    go_before(journey, CURTAIN)
    assert world.SNEAKED in live(journey, 0.6, crouch=1.0)


def test_bells_are_taken_on_their_side():
    journey = Journey(60)
    bell = journey.bells[0]
    journey.position, journey.x = bell.position - 12, bell.x
    steering = bell.x / world.MAX_X
    assert world.BELL in live(journey, 0.4, steering=steering)


@pytest.mark.parametrize("mode", ["autopilot", "idle", "leaves"])
def test_always_wins(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = TigerScene(screen, body, short=True)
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
    assert scene.won
    if mode == "autopilot":
        journey = scene.journey
        assert scene.stars == 3 and journey.roars >= 3
        assert journey.cleared >= 0.8 * len(journey.obstacles)

import random

import pygame
import pytest

from quatro.control.camera.fake import UP, FakeBody
from quatro.games import mushroom_world as world
from quatro.games.mushroom import MushroomScene
from quatro.games.mushroom_world import Climb

STEP = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def bounce(climb, seconds=None, **gestures):
    """Returns the names of the events"""
    names = []
    for _ in range(int((seconds or climb.duration + 1) / STEP)):
        names += [name for name, _ in climb.update(STEP, **gestures)]
    return names


@pytest.mark.parametrize("duration", (60, 110))
@pytest.mark.parametrize("side", (0.0, -1.0))
def test_always_arrives(duration, side):
    climb = Climb(duration)
    names = bounce(climb, side=side)
    assert names.count(world.ARRIVED) == names.count(world.LAUNCHED) == 1
    assert climb.arrived and climb.bounces > 0.6 * duration


@pytest.mark.parametrize("duration", (60, 110))
def test_arrives_before_the_end(duration):
    climb = Climb(duration)
    while not climb.arrived:
        climb.update(STEP)
    assert 0.85 < climb.progress < 0.98


def test_lands_on_the_mushrooms():
    climb = Climb(60)
    previous = climb.leap
    for _ in range(int(40 / STEP)):
        climb.update(STEP, side=random.uniform(-1, 1))
        if climb.leap is not previous:
            previous = climb.leap
            row = climb.rows[climb.row]
            assert (climb.x, climb.y) in [(m.x, m.y) for m in row.mushrooms]


def test_goes_up_only_while_playing():
    climb = Climb(60)
    bounce(climb, 5, playing=False)
    assert climb.row == 0 and climb.time == 0
    bounce(climb, 5)
    assert climb.row >= 3


def test_choice_of_the_side():
    left, right = Climb(60), Climb(60)
    places = []
    for climb, side in ((left, -0.8), (right, 0.8)):
        random.seed(1)
        xs = []
        for _ in range(int(12 / STEP)):
            row = climb.row
            climb.update(STEP, side=side)
            if climb.row != row:
                xs.append(climb.x)
        places.append(sum(xs) / len(xs))
    assert places[0] < 260 and places[1] > 460


@pytest.mark.parametrize("gesture", ("jump", "arms_up", "crouch"))
def test_super_bounce(gesture):
    climb = Climb(60)
    bounce(climb, 1.5)
    names = []
    for frame in range(int(2.5 / STEP)):
        early = frame < 9
        gestures = {"crouch": 1.0} if gesture == "crouch" else {gesture: True}
        gestures = gestures if early else {}
        names += [name for name, _ in climb.update(STEP, **gestures)]
    assert world.LEAPT in names


def test_moth_helps():
    climb = Climb(60)
    climb._grow()
    row = climb.rows[1]
    row.mushrooms = [world.Mushroom(112.0, row.y, world.RED, 0)]
    climb.leap = climb._aim(False, True, [])
    names = bounce(climb, 1.2, side=1.0)
    assert world.CARRIED in names and climb.helped == 1


@pytest.mark.parametrize("mode", ("autopilot", "idle", "arms", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = MushroomScene(screen, body, short=True)
    frames = 0
    while not scene.finished:
        if mode in ("autopilot", "leaves"):
            scene.autopilot(body)
        elif mode == "arms" and frames > 90:
            body.hands = UP
        body.visible = mode != "leaves" or not 20 < frames * STEP < 28
        body.step(STEP)
        scene.update(STEP)
        if frames % 15 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 110
    assert scene.won and scene.climb.arrived
    if mode == "autopilot":
        assert scene.climb.caught > 25 and scene.climb.leaps >= 3

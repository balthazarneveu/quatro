import random
from types import SimpleNamespace

import pygame
import pytest

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games import giant_world
from quatro.games.giant import GiantScene
from quatro.games.giant_world import (
    BIRDS,
    BOAT,
    CENTER,
    SCALE,
    SHOULDER_Y,
    TRAIN,
    Giant,
    GiantWorld,
    bend_arm,
)

DT = 1 / 30
Vector = pygame.Vector2


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def create_motion(hands=(None, None)):
    """hands: on the screen"""
    hands = [
        hand
        and Vector((hand[0] - CENTER) / SCALE[0], (hand[1] - SHOULDER_Y) / SCALE[1])
        for hand in hands
    ]
    return SimpleNamespace(hands=hands, visible=True, side=0.0, lean=0.0, crouch=0.0)


def wait(world, duration, hands=(None, None), until=None):
    names = []
    for _ in range(round(duration / DT)):
        names += [event[0] for event in world.update(DT, create_motion(hands))]
        if until in names:
            break
    return names


def start(kind):
    world = GiantWorld(60)
    world.step = world.story.index(kind) - 1
    world.time = world.budget * (world.step + 1)
    wait(world, 1.1 + giant_world.INTRO)
    assert world.kind == kind and world.active
    return world


def test_arms_follow_the_player():
    giant = Giant()
    for _ in range(40):
        giant.follow(create_motion(((120, 300), (600, 500))), [None, None], 0, DT)
    assert giant.hands[LEFT].distance_to((120, 300)) < 3
    assert giant.hands[RIGHT].distance_to((600, 500)) < 3
    assert giant.arm_point(LEFT, 1) == giant.hands[LEFT]


@pytest.mark.parametrize("side", [LEFT, RIGHT])
def test_elbow_moves_smoothly(side):
    shoulder = Vector(300, 590)
    elbows = [
        bend_arm(shoulder, shoulder + Vector(170, 0).rotate(angle), side)
        for angle in range(0, 361, 2)
    ]
    assert all(a.distance_to(b) < 25 for a, b in zip(elbows, elbows[1:]))


def test_boat_is_carried_to_the_lake():
    world = start(BOAT)
    boat = world.items[0]
    assert giant_world.GRAB in wait(world, 1.0, (None, boat.position))
    events = wait(world, 2.0, (None, boat.goal), giant_world.DELIVERED)
    assert giant_world.DELIVERED in events
    wait(world, 1.5)
    assert world.cheer > 0 and boat.position.distance_to(boat.place) < 1


def test_birds_rest_on_one_arm():
    world = start(BIRDS)
    events = wait(world, 8, ((60, 560), None), giant_world.DONE)
    assert events.count(giant_world.PERCH) >= 5 and giant_world.DONE in events


def test_train_crosses_the_bridge():
    world = start(TRAIN)
    assert wait(world, 1) == []  # It waits
    events = wait(world, 12, ((90, 560), (640, 620)), giant_world.DONE)
    assert giant_world.DEPART in events and giant_world.DONE in events
    wait(world, 1)
    assert world.giant.bridge < 0.05


def create_scene(short=True):
    pygame.init()
    screen = pygame.Surface((180, 320))
    pygame.display.set_mode((180, 320))
    return GiantScene(screen, FakeBody(), short=short)


def play(scene, duration, autopilot=True, hidden=(0, 0)):
    body, time = scene.body_control, 0.0
    while not scene.over and time < duration:
        if autopilot:
            scene.autopilot(body)
        body.visible = not hidden[0] <= time < hidden[1]
        body.step(DT)
        scene.update(DT)
        if int(time / DT) % 10 == 0:
            scene.draw()
        time += DT
    return time


@pytest.mark.parametrize("short, low, high", [(True, 48, 75), (False, 85, 130)])
def test_autopilot(short, low, high):
    scene = create_scene(short)
    assert low < play(scene, 150) < high
    assert scene.won


@pytest.mark.parametrize("hands", [DOWN, (None, None)])
def test_idle_player(hands):
    scene = create_scene()
    scene.body_control.hands = hands
    assert play(scene, 120, autopilot=False) < 90
    assert scene.won


def test_player_leaves_and_comes_back():
    scene = create_scene()
    assert play(scene, 120, hidden=(20, 28)) < 90
    assert scene.won

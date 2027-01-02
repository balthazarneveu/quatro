import math
import random

import pygame
import pytest
from two_players import TwoPlayers

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games import pizza_world
from quatro.games.pizza import PizzaScene
from quatro.games.pizza_world import (
    CATCH,
    CHEESE,
    DOUGH,
    EAT,
    FLY,
    LAND,
    MOON,
    OVEN_STEP,
    SAUCE,
    SHARE,
    TOPPINGS,
    PizzaWorld,
)

DT = 1 / 30
Vector = pygame.Vector2


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def start(step, index=0):
    world = PizzaWorld()
    world.index = index
    world._start_pizza()
    world.recipe_step = world.recipe.index(step) - 1
    world._next([])
    return world


def play_world(world, duration, move=None):
    """move: hands at a given time. Returns the time of the step, and the events"""
    step, events, hands = world.step, [], None
    for frame in range(round(duration / DT)):
        before, hands = hands, move(frame * DT) if move else []
        segments = [(a, b, 0) for a, b in zip(before or hands, hands)]
        events += [event[0] for event in world.update(DT, segments, hands)]
        if world.step != step:
            return frame * DT, events
    return duration, events


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("step", [DOUGH, SAUCE, CHEESE, OVEN_STEP, SHARE])
def test_gestures_are_faster_than_the_help(step, index):
    if step not in start(DOUGH, index).recipe:
        return
    world = start(step, index)
    fast, _ = play_world(world, 20, world.gesture)
    slow, _ = play_world(start(step, index), 20)
    assert fast < 7 and fast < slow < 14


def test_toppings_are_caught_or_fall_on_the_pizza():
    world = start(TOPPINGS)
    _, events = play_world(world, 15, world.gesture)
    assert events.count(CATCH) >= 4 and world.placed == world.num_toppings
    world = start(TOPPINGS)
    _, events = play_world(world, 15)
    assert CATCH not in events and world.placed == world.num_toppings


@pytest.mark.parametrize("index, moon", [(0, False), (1, True)])
def test_flight(index, moon):
    world = start(FLY, index)
    top = 0
    while world.step == FLY:
        names = [event[0] for event in world.update(DT, [], [])]
        moon = moon and (MOON not in names)
        top = max(top, world.altitude)
    assert LAND in names and not moon and world.altitude == 0
    assert top > (pizza_world.MOON_HEIGHT if index else 2000)


def test_everybody_eats():
    world = start(SHARE, 1)
    eaten = set()
    for _ in range(round(20 / DT)):
        events = world.update(DT, [], [])
        eaten |= {piece.guest for name, _, piece in events if name == EAT}
    assert eaten == set(range(len(world.guests))) and world.finished


def create_scene(body, short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    return PizzaScene(screen, body, short=short)


def play(scene, body, duration, autopilot=True, hidden=(0, 0)):
    time = 0.0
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


@pytest.mark.parametrize("short, low, high", [(True, 45, 75), (False, 75, 130)])
def test_autopilot(short, low, high):
    body = FakeBody()
    scene = create_scene(body, short)
    assert low < play(scene, body, 150) < high
    assert scene.won


@pytest.mark.parametrize("hands", [DOWN, (None, None)])
def test_idle_player(hands):
    body = FakeBody()
    body.hands = hands
    scene = create_scene(body)
    assert play(scene, body, 140, autopilot=False) < 100
    assert scene.won


def test_player_leaves_and_comes_back():
    body = FakeBody()
    scene = create_scene(body)
    assert play(scene, body, 120, hidden=(11, 18)) < 90
    assert scene.won


def test_two_players():
    """They cook together, one of them leaves and comes back"""
    body = TwoPlayers()
    scene = create_scene(body)
    counts = set()
    for frame in range(round(100 / DT)):
        if scene.over:
            break
        for index in range(2):
            turn = (9 + index) * frame * DT
            x, y = 150 * math.cos(turn), 260 * math.sin(0.7 * turn)
            body.hands[index] = ((200 + x, 780 + y), (520 + x, 780 - y))
        body.present[1] = not 15 < frame * DT < 24
        body.step(DT)
        scene.update(DT)
        if frame % 10 == 0:
            scene.draw()
        counts.add(len(scene.control.players))
    assert scene.won and counts >= {1, 2}

"""The stork flying along its river"""

import random

import pygame
import pytest

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.bird import BirdScene
from quatro.games.bird_world import (
    FLAP,
    FRIEND,
    HOME,
    LATE,
    MAX_X,
    NEST_Y,
    SKIM,
    SPEED,
    SWOOPED,
    THERMAL,
    Stork,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def fly(stork, duration, period=0.0, **gestures):
    """period: between two flaps, in seconds"""
    events = []
    for frame in range(round(duration / DT)):
        flapped = period > 0 and frame % round(period / DT) == 0
        gestures.setdefault("steering", 0.0)
        new = stork.update(DT, flapped=flapped, **gestures)
        assert stork.y >= Stork.to_y(SKIM) - 0.1
        events += [name for name, _ in new]
    return events


@pytest.mark.parametrize("duration", [60, 110])
def test_goes_home_without_any_gesture(duration):
    stork = Stork(duration)
    events = fly(stork, 1.2 * duration, spread=0.0)
    assert events.count(HOME) == 1 and FLAP not in events
    assert events.count(FRIEND) + events.count(LATE) == stork.total
    assert stork.y == pytest.approx(NEST_Y, abs=0.5)


def test_flapping_raises_the_bird():
    stork = Stork(60)
    stork.thermals = []
    start = stork.height
    fly(stork, 0.9, period=5)
    assert start + 0.05 < stork.height < start + 0.35
    fly(stork, 5, period=0.8)
    assert stork.height > 0.9
    fly(stork, 6)  # Slowly goes down
    assert 0.4 < stork.height < 0.95
    fly(stork, 15, spread=0.0)
    assert stork.height < 0.1


def test_dive_then_swoop():
    stork = Stork(60)
    stork.thermals = []
    stork.height = 0.8
    start = stork.position
    fly(stork, 2.5, dive=1.0)
    assert stork.height < -0.15 and stork.position - start > 2.6 * SPEED
    events = fly(stork, 1.6)
    assert SWOOPED in events and stork.height > 0.15


def test_flapping_is_not_a_dive():
    stork = Stork(60)
    fly(stork, 6, period=0.8, dive=0.6)
    assert stork.height > 0.8


def test_steering():
    stork = Stork(60)
    fly(stork, 2, steering=1.0)
    assert stork.x == pytest.approx(MAX_X, abs=2)
    fly(stork, 2, steering=-3.0)
    assert stork.x == pytest.approx(-MAX_X, abs=2)


def test_warm_air():
    stork = Stork(60)
    stork.height = 0.0
    thermal = stork.thermals[0]
    stork.position = thermal.position - 200
    events = fly(stork, 4)
    assert events.count(THERMAL) == 1 and stork.height > 0.35


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return BirdScene(screen, body, short=short), body


def play(scene, body, duration, autopilot=True, visible=True):
    for frame in range(round(duration / DT)):
        if scene.finished:
            break
        body.visible = visible
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if frame % 15 == 0:
            scene.draw()


def test_autopilot():
    scene, body = create_scene()
    play(scene, body, 75)
    assert scene.finished and scene.won and scene.stars == 3
    assert scene.stork.joined == scene.stork.total == len(scene.friends)
    assert scene.stork.caught > 15
    assert 50 < scene.play_time < 68


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won


def test_wings_follow_the_arms():
    scene, body = create_scene()
    play(scene, body, 5)
    for height, sign in ((-1.0, 1), (1.0, -1)):
        body.hands = ((-1.2, height), (1.2, height))
        play(scene, body, 0.6, autopilot=False)
        assert scene.wings * sign > 0.4


def test_player_only_moves_aside():
    scene, body = create_scene()
    body.hands = DOWN
    body.side = -1.0
    play(scene, body, 8, autopilot=False)
    assert scene.stork.x < -0.25 * MAX_X


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    position = scene.stork.position
    play(scene, body, 5)
    assert scene.playing and scene.stork.position > position + 200

"""The frog jumping on the pond"""

import random

import pygame
import pytest

from quatro.control.camera.fake import UP, FakeBody
from quatro.games.frog import FrogScene
from quatro.games.frog_world import (
    AUTO_JUMP,
    CATCH,
    CONCERT,
    EMERGE,
    GIANT_JUMP,
    JOIN,
    JUMP,
    LAND,
    LILY,
    MUSHROOM,
    RIDE_LENGTH,
    TURTLE,
    Pad,
    Pond,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def wait(pond, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in pond.update(DT, **gestures)]
    return events


def test_jump():
    pond = Pond(60)
    assert wait(pond, 1) == []
    events = [name for name, _ in pond.update(DT, jump=True)]
    assert events == [JUMP]
    assert LAND in wait(pond, 1)
    assert pond.pad.depth == pytest.approx(1, abs=0.1)
    assert pond.depth == pond.pad.depth and pond.flight is None


def test_crouch_then_stand_up():
    pond = Pond(60)
    assert JUMP not in wait(pond, 0.5, crouch=0.6)
    assert pond.charge > 0.5  # Squashed
    assert JUMP in wait(pond, 0.2, crouch=0.0)


def test_small_crouch_is_ignored():
    pond = Pond(60)
    wait(pond, 0.5, crouch=0.2)
    assert JUMP not in wait(pond, 0.5)


def test_choose_the_side():
    pond = Pond(60)
    wait(pond, 0.3)
    row = [Pad(LILY, x, 1.0, 0) for x in (-1.0, 0.0, 1.0)]
    pond.rows[0] = row
    for side, pad in ((-0.8, row[0]), (0.1, row[1]), (0.7, row[2])):
        wait(pond, 0.1, side=side)
        assert pond.target is pad


def test_big_jumps():
    for crouch, pad_kind in ((1.0, LILY), (0.5, MUSHROOM)):
        pond = Pond(60)
        pond.pad.kind = pad_kind
        wait(pond, 0.3, crouch=crouch)
        wait(pond, 1.5)
        assert pond.pad.depth == pytest.approx(2, abs=0.1)


def test_turtle_ride():
    pond = Pond(60)
    turtle = Pad(TURTLE, 0.0, 1.0, 0)
    pond.rows[:4] = [[turtle]]
    wait(pond, 0.3)
    wait(pond, 1.0, jump=True)
    assert pond.pad is turtle and pond.ride > 0
    wait(pond, 1.5, side=1.0)
    assert pond.x > 0.9
    wait(pond, 3)
    assert pond.ride == 0
    assert turtle.depth == pytest.approx(1 + RIDE_LENGTH, abs=0.1)


@pytest.mark.parametrize("duration", [60, 110])
def test_nobody_jumps(duration):
    """The frog goes alone"""
    pond = Pond(duration)
    events = wait(pond, AUTO_JUMP - 0.5)
    assert JUMP not in events
    events += wait(pond, duration + 2)
    assert events.count(GIANT_JUMP) == events.count(CONCERT) == 1
    assert events.count(JOIN) == events.count(EMERGE) >= pond.num_friends - 2


def test_nothing_moves_without_player():
    pond = Pond(60)
    pond.update(DT, jump=True)
    wait(pond, 1.5, playing=False)
    assert pond.flight is None  # Has landed
    assert wait(pond, 10, jump=True, playing=False) == []


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return FrogScene(screen, body, short=short), body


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


@pytest.mark.parametrize("short", [True, False])
def test_autopilot(short):
    scene, body = create_scene(short)
    play(scene, body, 130)
    pond = scene.pond
    assert scene.finished and scene.won
    assert len(pond.friends) == pond.num_friends
    assert pond.caught > 12 and pond.jumps > 20
    assert 0.85 < scene.play_time / scene.duration < 1.1


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won


def test_raised_arms():
    scene, body = create_scene()
    play(scene, body, 1, autopilot=False)
    body.hands = UP
    play(scene, body, 0.5, autopilot=False)
    assert scene.pond.jumps == 1


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    jumps = scene.pond.jumps
    play(scene, body, 5)
    assert scene.playing and scene.pond.jumps > jumps


def test_flies_are_caught_in_flight():
    pond = Pond(60)
    wait(pond, 0.3)
    assert CATCH in wait(pond, 5, jump=True)

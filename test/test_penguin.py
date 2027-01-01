"""The penguin going down the snowy hills"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.penguin import PenguinScene
from quatro.games.penguin_world import (
    ARRIVAL,
    BABY,
    FISH,
    JUMP,
    LAND,
    MAX_X,
    NIGHT,
    SPEED,
    TRICK,
    Slope,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def slide(slope, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in slope.update(DT, **gestures)]
    return events


@pytest.mark.parametrize("duration", [60, 110])
def test_slope(duration):
    """The whole slope, without any gesture"""
    slope = Slope(duration)
    events = slide(slope, duration + 3)
    assert events.count(ARRIVAL) == 1
    assert events.count(JUMP) == events.count(LAND) == len(slope.jumps)
    assert TRICK not in events
    assert slope.position == pytest.approx(slope.length, abs=12)
    assert slope.mood(0) == 0 and slope.mood(slope.length) == NIGHT


def test_steering():
    slope = Slope(60)
    slide(slope, 1.0)
    slide(slope, 1.0, steering=1.0)
    assert slope.x == pytest.approx(MAX_X, abs=0.5)
    slope.update(DT, steering=-1.0)
    slope.update(DT, steering=-1.0)
    assert slope.tilt < 0
    slide(slope, 1.0, steering=-3.0)
    assert slope.x == pytest.approx(-MAX_X, abs=0.5)


def test_tuck_is_faster():
    slope = Slope(60)
    slide(slope, 2)
    speed = slope.speed
    slide(slope, 1.5, tuck=1.0)
    assert slope.speed > 1.15 * speed


def test_tricks():
    slope = Slope(60)
    events = slide(slope, 62, arms=True)
    assert events.count(TRICK) >= len(slope.jumps)


def test_babies_follow_the_sledge():
    slope = Slope(60)
    slope.babies, slope.items = 4, []
    slide(slope, 5, steering=0.5)
    places = slope.passengers()
    positions = [position for position, _, _ in places]
    assert len(places) == 4 and positions == sorted(positions, reverse=True)
    assert all(0 < slope.position - position < 12 for position in positions)
    assert places[-1][1] == pytest.approx(slope.x, abs=0.2)


def test_missed_babies_are_easier_to_reach():
    slope = Slope(60)
    slope.items = [item for item in slope.items if item.kind == BABY]
    for item in slope.items:
        item.x = 8.0
    slide(slope, 45, steering=0.0)
    assert slope.babies > 0


def test_stops_when_nobody_plays():
    slope = Slope(60)
    slide(slope, 3)
    slide(slope, 2, playing=False)
    position = slope.position
    slide(slope, 1, playing=False)
    assert slope.position == pytest.approx(position, abs=0.5)
    assert slope.speed < 0.02 * SPEED


def test_fish_in_a_row():
    slope = Slope(60)
    line = [item for item in slope.items if item.kind == FISH and not item.height > 1]
    assert line
    for item in slope.items:
        item.x = 0.0
    slide(slope, 15)
    assert slope.fish >= 10


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return PenguinScene(screen, body, short=short), body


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
    assert scene.slope.babies == scene.slope.num_babies
    assert scene.slope.tricks >= 4 and scene.slope.fish > 30
    assert 50 < scene.play_time < 66


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 75, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    position = scene.slope.position
    play(scene, body, 5)
    assert scene.playing and scene.slope.position > position + 50

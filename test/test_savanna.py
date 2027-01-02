"""The lion which brings the rain back to the savanna"""

import random

import numpy as np
import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.savanna import SavannaScene
from quatro.games.savanna_world import (
    CLIMB,
    DONE,
    GREAT,
    HOP,
    LEAP,
    MAX_X,
    ROARING,
    RUNNING,
    SMALL_ROAR,
    SPEED,
    SPLASH,
    STREAM,
    SUMMIT,
    WAITING,
    WAVE,
    Savanna,
)
from quatro.sound.assets.sound_assets import PATH, SOUNDS

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def run(savanna, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in savanna.update(DT, **gestures)]
        assert savanna.y >= -0.1
    return events


@pytest.mark.parametrize("duration", [60, 110])
def test_arrives_without_any_gesture(duration):
    savanna = Savanna(duration)
    events = run(savanna, 1.35 * duration)
    assert events.count(DONE) == 1 and GREAT not in events
    assert events.count(WAVE) == savanna.num_rocks + 1
    assert events.count(CLIMB) == savanna.num_rocks
    streams = sum(obstacle.kind == STREAM for obstacle in savanna.obstacles)
    assert events.count(SPLASH) == streams
    assert events.count(HOP) == len(savanna.obstacles) - streams
    assert savanna.y == pytest.approx(SUMMIT, abs=1)


def test_steering():
    savanna = Savanna(60)
    run(savanna, 1.5, steering=1.0)
    assert savanna.x == pytest.approx(MAX_X, abs=2)
    run(savanna, 1.5, steering=-4.0)
    assert savanna.x == pytest.approx(-MAX_X, abs=2)


@pytest.mark.parametrize("ahead", [0.35, 0.7, 1.1, 1.6, 1.9])
def test_leaps_over_an_obstacle(ahead):
    """Early and late gestures both work"""
    savanna = Savanna(60)
    obstacle = savanna.obstacles[0]
    savanna.position = obstacle.start - ahead * SPEED
    events = run(savanna, DT, leap=True)
    for _ in range(round(3 / DT)):
        events += [name for name, _ in savanna.update(DT)]
        if obstacle.start < savanna.position < obstacle.end:
            assert savanna.y > 3
    assert events.count(GREAT) == 1 and HOP not in events


def test_leap_just_for_fun():
    savanna = Savanna(60)
    assert LEAP in run(savanna, 0.1, leap=True)
    run(savanna, 1.5, leap=True)  # Arms still up: only one
    assert savanna.leap is None


def test_roar_on_a_rock():
    savanna = Savanna(60)
    for obstacle in savanna.obstacles:
        obstacle.passed = True
    savanna.position = savanna.rocks[0] - 300
    run(savanna, 2.8)
    assert savanna.state == WAITING
    events = run(savanna, 1.5, roar=True)
    assert savanna.state == ROARING and events.count(WAVE) == 1
    assert savanna.radius > 50
    run(savanna, 3)
    assert savanna.state == RUNNING and savanna.roars == 1


def test_small_roar():
    savanna = Savanna(60)
    assert run(savanna, 6, roar=True).count(SMALL_ROAR) in (1, 2)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return SavannaScene(screen, body, short=short), body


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
    savanna = scene.savanna
    assert scene.finished and scene.won and scene.stars == 3
    assert savanna.great == len(savanna.obstacles)
    assert savanna.bloomed > 0.8 * len(savanna.flowers)
    assert len(scene.friends) >= 8
    assert 50 < scene.play_time < 68


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 85, autopilot=False)
    assert scene.finished and scene.won
    assert scene.play_time < 75


def test_roar_changes_the_ground():
    scene, body = create_scene()
    rock = scene.savanna.rocks[0]
    row = round((rock + 200 - scene.land.land.start) * scene.land.land.resolution)
    image = scene.land.ground.levels[0]
    before = image[row].astype(int).mean(axis=0)
    while scene.savanna.roars == 0 or scene.filled < 0:
        play(scene, body, 0.5)
    after = image[row].astype(int).mean(axis=0)
    assert before[2] > before[1] and after[1] > after[2]  # BGR: orange, then green


def test_gestures():
    scene, body = create_scene()
    play(scene, body, 4, autopilot=False)
    body.hands = UP
    play(scene, body, 2, autopilot=False)
    assert scene.savanna.leap_age > 0
    body.hands = DOWN
    play(scene, body, 2, autopilot=False)
    body.hands = WIDE
    before = scene.savanna.since_roar
    play(scene, body, 1.5, autopilot=False)
    assert scene.savanna.since_roar < before


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 6)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    play(scene, body, 5)
    assert scene.playing


def test_sounds():
    pygame.mixer.init(44100, -16, 2)
    for name, seconds, level in (("lion_roar", 3.0, -17), ("warm_rain", 4.6, -26)):
        sound = pygame.mixer.Sound(SOUNDS[name][PATH])
        signal = pygame.sndarray.array(sound) / 32768
        assert sound.get_length() == pytest.approx(seconds, abs=0.1)
        assert np.abs(signal).max() < 0.8
        assert 10 * np.log10((signal**2).mean()) == pytest.approx(level, abs=3)

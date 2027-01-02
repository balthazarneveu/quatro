"""The little plane above the fields, the sea and the mountains"""

import random

import pygame
import pytest

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.plane import PlaneScene
from quatro.games.plane_world import (
    GIANT,
    LANDED,
    MAX_X,
    MISSED,
    RING,
    SHOW,
    SPEED,
    Flight,
)
from quatro.graphics.pictograms import PLANE

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def fly(flight, duration, steering=0.0, spread=1.0, **options):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in flight.update(DT, steering, spread, **options)]
    return events


@pytest.mark.parametrize("duration", [60, 110])
@pytest.mark.parametrize("spread", [0.0, 1.0])
def test_always_lands(duration, spread):
    flight = Flight(duration)
    events = fly(flight, 1.3 * duration, spread=spread)
    assert [events.count(name) for name in (SHOW, GIANT, LANDED)] == [1, 1, 1]
    assert events.count(RING) + events.count(MISSED) == flight.total
    assert flight.speed < 1 and flight.y < 5


def test_steering():
    flight = Flight(60)
    fly(flight, 2, steering=1.0)
    assert flight.x == pytest.approx(MAX_X, abs=2) and flight.bank > 0.4
    fly(flight, 2, steering=-3.0)
    assert flight.x == pytest.approx(-MAX_X, abs=2) and flight.bank < -0.4


def test_arms_down_then_up():
    flight = Flight(60)
    fly(flight, 2)
    height = flight.y
    fly(flight, 4, spread=0.0)
    assert height - 20 < flight.y < height - 8 and flight.speed < 0.9 * SPEED
    fly(flight, 4)
    assert flight.y > height - 2


def test_missed_rings_are_easier():
    flight = Flight(60)
    for ring in flight.rings[:-1]:
        ring.x = 60.0
    events = fly(flight, 45)
    assert events[0] != RING and RING in events


def test_dive_close_to_the_ground():
    flight = Flight(60)
    fly(flight, 2)
    height, position = flight.y, flight.position
    fly(flight, 2.2, dive=1.0)
    assert 30 < flight.y < 55 < height - 60
    assert flight.position - position > 2.3 * SPEED
    fly(flight, 2.5)
    assert flight.y > height - 3


def test_low_rings_need_a_dive():
    def count(dive):
        flight, passed = Flight(60), 0
        while flight.landing == 0:
            ring = flight.rings[0] if flight.rings else None
            low = bool(dive and ring and ring.low)
            steering = ring.x / MAX_X if ring else 0.0
            for name, item in flight.update(DT, steering, 1.0, dive=float(low)):
                passed += name == RING and item.low
        return passed

    assert count(True) >= 3 and count(True) > count(False)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return PlaneScene(screen, body, short=short), body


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
    assert scene.flight.passed == scene.flight.total
    assert 50 < scene.play_time < 66


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 15, autopilot=False)
    assert scene.hint == PLANE and scene.hint_time > 0
    play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won


def test_player_only_moves_aside():
    scene, body = create_scene()
    body.hands = DOWN
    body.side = 1.0
    play(scene, body, 8, autopilot=False)
    assert scene.flight.x > 0.25 * MAX_X


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    position = scene.flight.position
    play(scene, body, 5)
    assert scene.playing and scene.flight.position > position + 300


def test_other_screen_size():
    """Without the direct access to the pixels of the screen"""
    pygame.init()
    screen = pygame.display.set_mode((203, 361))
    scene = PlaneScene(screen, FakeBody(), short=True)
    scene.update(DT)
    scene.draw()
    assert screen.get_at((100, 340)) != (0, 0, 0)

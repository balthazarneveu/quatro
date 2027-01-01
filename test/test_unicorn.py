import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.unicorn import UnicornScene
from quatro.games.unicorn_world import (
    BOUNCE,
    COLORS,
    FLIGHT,
    LAND,
    LEAP,
    MAX_X,
    RING,
    Ride,
)

DT = 1 / 30


def finish_ride(ride, get_arms=lambda ride: 0.0, side=0.0):
    """All the events, and the time it took"""
    events, duration = [], 0.0
    while not ride.done:
        events += ride.update(DT, side, get_arms(ride))
        duration += DT
        assert duration < 200
    return events, duration


def leap_over_gaps(ride):
    gap = ride.next_gap
    return 1.0 if gap and 0 < gap.start - ride.position < 30 else 0.0


@pytest.fixture(autouse=True)
def prepare():
    pygame.init()
    pygame.display.set_mode((180, 320))
    random.seed(1)


def test_leaps():
    ride = Ride(60)
    gaps = len(ride.gaps)
    events, duration = finish_ride(ride, leap_over_gaps)
    assert events.count(LEAP) == gaps - 1
    assert events.count(FLIGHT) == 1
    assert events.count(RING) == gaps - 1
    assert events.count(LAND) == gaps
    assert BOUNCE not in events
    assert 50 < duration < 75


def test_clouds_bounce_when_the_arms_stay_down():
    ride = Ride(60)
    gaps = len(ride.gaps)
    events, duration = finish_ride(ride)
    assert events.count(BOUNCE) == events.count(LAND) == gaps
    assert ride.height == pytest.approx(0, abs=1)
    assert duration < 80


def test_late_arms_save_the_leap():
    ride = Ride(60)
    gap = ride.gaps[0]
    while ride.position < gap.start + 8:
        ride.update(DT)
    assert ride.height < 0
    events = []
    while ride.position < gap.end:
        events += ride.update(DT, arms=1.0)
    assert LEAP in events and BOUNCE not in events


def test_follows_the_player():
    ride = Ride(60)
    for _ in range(40):
        ride.update(DT, side=1.0)
    assert ride.x == pytest.approx(MAX_X, abs=0.5)


def test_arms_always_up():
    ride = Ride(60)
    finish_ride(ride, lambda ride: 1.0)
    assert ride.collected > 0


def test_missing_colors_are_given():
    ride = Ride(60)
    count = 0
    while ride.give_color():
        count += 1
    assert count == COLORS


def play(scene, body, autopilot=True, hide=()):
    duration = 0.0
    while not scene.finished:
        if autopilot:
            scene.autopilot(body)
        body.visible = not any(start < duration < end for start, end in hide)
        body.step(DT)
        scene.update(DT)
        if round(duration / DT) % 20 == 0:
            scene.draw()
        duration += DT
        assert duration < 200
    return duration


@pytest.mark.parametrize("short", [True, False])
def test_autopilot(short):
    body = FakeBody()
    scene = UnicornScene(pygame.Surface((180, 320)), body, short=short)
    play(scene, body)
    assert scene.won and scene.stars == 3
    assert scene.ride.colors == COLORS


def test_idle_player_finishes():
    body = FakeBody()
    scene = UnicornScene(pygame.Surface((180, 320)), body, short=True)
    assert play(scene, body, autopilot=False) < 90
    assert scene.won


def test_player_leaves_and_comes_back():
    body = FakeBody()
    scene = UnicornScene(pygame.Surface((180, 320)), body, short=True)
    play(scene, body, hide=[(5, 9), (12, 18), (45, 50)])
    assert scene.won

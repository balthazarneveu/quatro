import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.rocket import RocketScene
from quatro.games.rocket_world import (
    ASTEROID,
    ASTRONAUT,
    BOOST,
    BOOSTER,
    COMET,
    DOCKED,
    DOCKED_Y,
    FINALE,
    JUPITER,
    MARS,
    MAX_X,
    MOON,
    SATURN,
    SHOWER,
    SPACE_REACHED,
    STAR,
    TAKE_OFF,
    TANK,
    WIDTH,
    Flight,
    Thing,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def prepare():
    pygame.init()
    pygame.display.set_mode((180, 320))
    random.seed(1)


def fly(flight, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += flight.update(DT, **gestures)
    return events


def test_take_off_with_the_arms_up():
    flight = Flight(60, 12)
    assert TAKE_OFF not in fly(flight, 1.5, arms=1.0)
    assert 0.5 < flight.power < 1
    assert TAKE_OFF in fly(flight, 1.5, arms=1.0)
    assert flight.altitude > 0


def test_take_off_alone():
    flight = Flight(60, 12)
    assert TAKE_OFF in fly(flight, 11)


def test_all_the_stages():
    for arms in (0.0, 1.0):
        flight = Flight(60, 12)
        events = fly(flight, 61, arms=arms)
        stages = (TAKE_OFF, SPACE_REACHED, BOOSTER, TANK, SHOWER, FINALE, DOCKED)
        assert [event for event in events if event in stages] == list(stages)
        assert ASTRONAUT in events
        assert flight.y == DOCKED_Y and flight.x == pytest.approx(WIDTH / 2, abs=3)


@pytest.mark.parametrize("duration", [60, 110])
def test_planets_in_the_right_order(duration):
    flight, kinds = Flight(duration, 12), []
    while not flight.finale:
        flight.update(DT)
        kinds += [m.kind for m in flight.landmarks if m.kind not in kinds]
    assert kinds == [MOON, MARS, JUPITER, SATURN, COMET]


def test_stars_are_visible_in_advance():
    """Even with the boost, the child has 2.5 seconds to react"""
    flight = Flight(60, 12)
    fly(flight, 15, arms=1.0)
    star = Thing(STAR, WIDTH / 2, 0)
    flight.things = [star]
    fly(flight, 2.4, arms=1.0)
    assert star.y < flight.y


def test_boost_is_faster():
    slow, fast = Flight(60, 12), Flight(60, 12)
    for flight in (slow, fast):
        fly(flight, 3, arms=1.0)
    fly(slow, 5)
    assert BOOST in fly(fast, 5, arms=1.0) or fast.boosting
    assert fast.altitude > 1.25 * slow.altitude


def test_follows_the_player():
    flight = Flight(60, 12)
    fly(flight, 3, arms=1.0)
    fly(flight, 3, side=1.0)
    assert flight.x == pytest.approx(WIDTH / 2 + MAX_X, abs=10)


def test_asteroid_only_bounces():
    flight = Flight(60, 12)
    fly(flight, 3, arms=1.0)
    flight.collected = 9
    flight.things = [Thing(ASTEROID, flight.x + 20, flight.y - 60)]
    assert ASTEROID in flight.update(DT)
    assert flight.wobble > 0
    assert flight.collected == 9
    assert flight.things[0].velocity > 0


def test_star_is_collected():
    flight = Flight(60, 12)
    fly(flight, 3, arms=1.0)
    flight.things = [Thing(STAR, flight.x + 60, flight.y)]
    assert STAR in flight.update(DT)


def test_missing_points_are_given():
    flight = Flight(60, 12)
    count = 0
    while flight.give_point():
        count += 1
    assert count == flight.lit_points == 12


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
    scene = RocketScene(pygame.Surface((180, 320)), body, short=short)
    play(scene, body)
    assert scene.won and scene.stars == 3
    assert scene.view.glow == 1.0
    assert scene.flight.collected >= 0.8 * scene.flight.goal


def test_idle_player_finishes():
    body = FakeBody()
    scene = RocketScene(pygame.Surface((180, 320)), body, short=True)
    assert play(scene, body, autopilot=False) < 90
    assert scene.won and scene.view.glow == 1.0


def test_player_leaves_and_comes_back():
    body = FakeBody()
    scene = RocketScene(pygame.Surface((180, 320)), body, short=True)
    play(scene, body, hide=[(1, 4), (12, 18), (56, 62)])
    assert scene.won

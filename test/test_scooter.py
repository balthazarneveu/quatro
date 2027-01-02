"""The scooter race in the town and in the park"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.scooter import ScooterScene
from quatro.games.scooter_world import (
    FINISH,
    HOP_START,
    LAND,
    MAX_X,
    PAD,
    RAMP,
    SPEED,
    STAR,
    TRICK,
    Item,
    Race,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def ride(race, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in race.update(DT, **gestures)]
    return events


def put(race, *items):
    race.items = list(items)
    race.obstacles = [item for item in items if item.kind == RAMP]


@pytest.mark.parametrize("duration", [60, 110])
def test_idle_race(duration):
    race = Race(duration)
    events = ride(race, duration)
    assert events.count(FINISH) == 1
    assert TRICK not in events
    assert race.stars > 10
    assert race.speed < 1  # After the finish line


def test_steering():
    race = Race(60)
    ride(race, 1.5, side=1.0)
    assert race.x == pytest.approx(MAX_X, abs=0.3)
    ride(race, 1.5, side=-4.0)
    assert race.x == pytest.approx(-MAX_X, abs=0.3)


def test_ramp():
    race = Race(60)
    put(race, Item(RAMP, 80.0, 0.0))
    events = ride(race, 5)
    assert events.count(HOP_START) == events.count(LAND) == 1
    assert race.tricks == 0


@pytest.mark.parametrize("delay", [-0.7, 0.3])
def test_big_trick(delay):
    """The arms can go up too early or too late"""
    race = Race(60)
    ride(race, 2)
    put(race, Item(RAMP, race.position + SPEED, 0.0))
    ride(race, 1 + delay)
    events = ride(race, 0.1, arms=True) + ride(race, 3)
    assert events.count(TRICK) == 1


def test_small_hop_anywhere():
    race = Race(60)
    put(race)
    ride(race, 2)
    events = ride(race, 2, arms=True)
    assert events == [HOP_START, LAND]


def test_boost():
    race = Race(60)
    put(race, Item(PAD, 100.0, 1.0))
    events = ride(race, 4)
    assert PAD in events and race.speed > 1.1 * SPEED


def test_stars_are_attracted():
    race = Race(60)
    put(race, Item(STAR, 100.0, 3.7))
    assert STAR in ride(race, 4)


def test_friends_stay_close():
    race = Race(60)
    for _ in range(round(52 / DT)):
        race.update(DT)
        assert all(-20 < rival.gap < 40 for rival in race.rivals)
        assert sorted(race.ranking) == [-1, 0, 1, 2]


def test_stops_when_nobody_plays():
    race = Race(60)
    ride(race, 3)
    ride(race, 3, playing=False)
    position = race.position
    ride(race, 1, playing=False)
    assert race.position == pytest.approx(position, abs=0.5)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return ScooterScene(screen, body, short=short), body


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
    assert scene.race.rank == 1 and scene.podium.ranking[0] == 0
    assert scene.race.tricks >= 4 and scene.race.stars > 40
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
    position = scene.race.position
    play(scene, body, 5)
    assert scene.playing and scene.race.position > position + 50

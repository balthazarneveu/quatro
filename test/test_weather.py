import math
import random

import pygame
import pytest

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.weather import WeatherScene
from quatro.games.weather_world import (
    AUTUMN,
    DOUBLE,
    GRANTED,
    RAIN,
    RAINBOW,
    SHORT_WISHES,
    SNOW,
    SPRING,
    SUN,
    WEATHERS,
    WIND,
    WINTER,
    WISHES,
    Gestures,
    Seasons,
    WeatherWorld,
    get_angle,
)
from quatro.graphics.animation.weather_sprites import split_row

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def sweep(body, time):
    move = math.sin(4 * time)
    body.hands = ((-0.5 + move, 0.1), (0.5 + move, 0.1))


def crouch(body, time):
    body.crouch = 0.9 if time % 2 < 0.9 else 0.0


@pytest.mark.parametrize(
    "weather, move",
    [
        (SUN, lambda body, time: setattr(body, "hands", UP)),
        (RAIN, lambda body, time: body.flap(time)),
        (WIND, sweep),
        (SNOW, crouch),
        (RAINBOW, lambda body, time: setattr(body, "hands", WIDE)),
    ],
)
@pytest.mark.parametrize("asked", [True, False])
def test_gestures(weather, move, asked):
    """Each gesture gives its weather, even when nothing is asked"""
    body = FakeBody()
    motion, gestures = BodyMotion(body), Gestures()
    totals = {name: 0.0 for name in WEATHERS}
    for frame in range(round(6 / DT)):
        if frame * DT > 2:  # Standing at first
            move(body, frame * DT)
        body.step(DT)
        motion.update(DT)
        found = gestures.update(DT, motion, weather if asked else None)
        if frame * DT > 3:
            for name in WEATHERS:
                totals[name] += found[name] * DT / 3
    assert max(totals, key=totals.get) == weather
    assert totals[weather] > 0.4


def test_standing_still_does_nothing():
    body = FakeBody()
    motion, gestures = BodyMotion(body), Gestures()
    for _ in range(90):
        body.step(DT)
        motion.update(DT)
        found = gestures.update(DT, motion, SUN)
    assert max(found.values()) < 0.2


def test_seasons_turn_around_the_island():
    seasons = Seasons(SPRING)
    seasons.launch(AUTUMN)
    seasons.move(0.5)
    right, left = get_angle(1, 0), get_angle(-1, 0)
    assert (right, left) == (0.25, 0.75)
    assert seasons.at(right) == AUTUMN and seasons.at(left) == SPRING
    # In front, the limit is in the middle: the new season is on the right
    rows = split_row(seasons, 0.5, 1.0)
    assert [season for *_, season in rows] == [SPRING, AUTUMN]
    assert rows[0][1] == pytest.approx(0, abs=1e-6)
    seasons.launch(WINTER)
    seasons.move(0.2)
    assert seasons.at(0.1) == WINTER and seasons.at(0.6) == AUTUMN
    seasons.move(1)
    assert not seasons.fronts and seasons.base == WINTER


@pytest.mark.parametrize("duration, wishes", [(60, SHORT_WISHES), (110, tuple(WISHES))])
def test_weather_comes_by_itself(duration, wishes):
    world = WeatherWorld(duration, wishes)
    events = []
    still = {name: 0.0 for name in WEATHERS}
    while not world.finished:
        events += world.update(DT, still)
        assert world.time < duration + 3
    assert world.time > duration - 8
    assert [wish for name, wish in events if name == GRANTED] == list(wishes)
    assert (DOUBLE, None) in events and len(world.grown) == len(WISHES)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return WeatherScene(screen, body, short=short), body


def play(scene, body, duration, autopilot=True, visible=True):
    body.visible = visible
    for frame in range(round(duration / DT)):
        if scene.finished:
            return
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if frame % 10 == 0:
            scene.draw()


@pytest.mark.parametrize("short", [True, False])
def test_autopilot(short):
    scene, body = create_scene(short)
    play(scene, body, 125)
    assert scene.finished and scene.won
    assert scene.play_time < (58 if short else 105)  # Faster than without gestures


@pytest.mark.parametrize("short", [True, False])
def test_idle(short):
    scene, body = create_scene(short)
    body.hands = DOWN
    play(scene, body, 75 if short else 128, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 9)
    play(scene, body, 6, visible=False)
    index, rest = scene.world.index, scene.world.rest
    play(scene, body, 1, visible=False)
    assert not scene.playing
    assert (scene.world.index, scene.world.rest) == (index, rest)
    play(scene, body, 8)
    assert scene.playing and scene.world.index > index

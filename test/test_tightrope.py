"""Walk on a rope above a fairground"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import tightrope_world as world
from quatro.games.tightrope import TightropeScene
from quatro.games.tightrope_world import Walk

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def go(walk, duration, pilot=True, **kwargs):
    events = []
    for _ in range(round(duration / DT)):
        control = -2 * walk.balance.value if pilot else 0.0
        control = min(max(control, -1.0), 1.0)
        events += [name for name, _ in walk.update(DT, control, **kwargs)]
    return events


@pytest.mark.parametrize("duration, short", [(60, True), (110, False)])
def test_good_player(duration, short):
    walk = Walk(duration, short)
    events = go(walk, duration - world.FINALE + 1)
    assert walk.arrived and walk.falls == 0
    assert events.count(world.HOOP) == 3
    assert events.count(world.BLOW) >= 2 and events.count(world.LANDED) >= 2
    assert walk.collected == walk.num_stars


@pytest.mark.parametrize("duration, short", [(60, True), (110, False)])
def test_idle_player(duration, short):
    walk = Walk(duration, short)
    events = go(walk, duration - world.FINALE + 3, pilot=False)
    assert walk.arrived
    assert 1 <= walk.falls <= 7
    assert events.count(world.BACK) == events.count(world.BOUNCE) == walk.falls


def test_wind_is_announced():
    walk = Walk(60)
    while walk.gust is None:
        go(walk, DT)
    assert walk.push == 0
    go(walk, world.GUST_WARNING - 0.2)
    assert walk.push == 0
    go(walk, 1.0)
    assert walk.push * walk.gust.side > 0.1


def test_stops_when_nobody_plays():
    walk = Walk(60)
    go(walk, 5)
    position = walk.position
    go(walk, 5, playing=False)
    assert walk.position == position


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return TightropeScene(screen, body, short=short), body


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
    assert scene.walk.falls == 0
    assert 50 < scene.play_time < 66


def test_idle_scene():
    scene, body = create_scene()
    play(scene, body, 75, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    position = scene.walk.position
    play(scene, body, 5)
    assert scene.playing and scene.walk.position > position + 5

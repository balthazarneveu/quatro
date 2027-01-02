import math
import random

import pygame
import pytest
from two_players import TwoPlayers

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.snow import SnowScene
from quatro.games.snow_world import (
    BUBBLE,
    FLAKE,
    LAND,
    SLICE,
    STAR,
    STORM,
    Item,
    SnowWorld,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def blade(x, y, length=40):
    return pygame.Vector2(x - length, y), pygame.Vector2(x + length, y), 0


def names(events):
    return [event.name for event in events]


def test_slice():
    world = SnowWorld(60)
    item = Item(FLAKE, 300, 400)
    world.items = [item]
    assert names(world.update(DT, [blade(600, 900)])) == []
    # A hand which does not move does not slice
    assert names(world.update(DT, [blade(item.x, item.y, 1)])) == []
    assert names(world.update(DT, [blade(item.x, item.y)])) == [SLICE]
    assert world.sliced == 1 and world.growth > 0 and not world.items


def test_special_flake_brings_a_storm():
    world = SnowWorld(60)
    world.items = [Item(STAR, 300, 400)]
    assert names(world.update(DT, [blade(300, 400)])) == [SLICE, STORM]
    assert world.pace < 0.5
    for _ in range(round(4 / DT)):
        world.update(DT)
    assert world.pace == 1 and len(world.items) > 6


def test_flakes_landing_on_the_lake_help():
    world = SnowWorld(60)
    world.items = [Item(FLAKE, 300, 1100, 0, 100), Item(BUBBLE, 300, 1200, 0, -90)]
    events = []
    for _ in range(round(1 / DT)):
        events += world.update(DT)
    assert names(events) == [LAND] and world.growth > 0


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return SnowScene(screen, body, short=short), body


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


@pytest.mark.parametrize("short", (True, False))
def test_autopilot(short):
    scene, body = create_scene(short)
    play(scene, body, 75 if short else 130)
    assert scene.finished and scene.won and scene.stars == 3
    assert scene.world.sliced > 40
    assert scene.built == len(scene.parts)


def test_idle_player():
    scene, body = create_scene()
    body.hands = DOWN
    play(scene, body, 50, autopilot=False)
    assert scene.world.sliced == 0 and 0.2 < scene.world.growth < 0.8
    play(scene, body, 30, autopilot=False)
    assert scene.finished and scene.won
    assert scene.built == len(scene.parts)  # Complete for everybody


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    time = scene.world.time
    play(scene, body, 1, visible=False)
    assert not scene.playing and scene.world.time == time
    play(scene, body, 2)
    assert scene.playing and scene.world.time > time + 1


def test_two_players():
    """Both of them slice, one leaves and comes back"""
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = TwoPlayers()
    scene = SnowScene(screen, body, short=True)
    hands, counts = set(), set()
    for frame in range(round(80 / DT)):
        if scene.finished:
            break
        for index in range(2):
            turn = (5 + index) * frame * DT
            x, y = 150 * math.cos(turn), 300 * math.sin(0.7 * turn)
            body.hands[index] = ((200 + x, 560 + y), (520 + x, 560 - y))
        body.present[1] = not 15 < frame * DT < 24
        body.step(DT)
        before = scene.world.sliced
        scene.update(DT)
        if frame % 10 == 0:
            scene.draw()
        counts.add(len(scene.control.players))
        if scene.world.sliced > before:
            hands |= {segment[2] for segment in scene.control.segments}
    assert counts >= {1, 2} and hands >= {0, 1}
    assert scene.finished and scene.won

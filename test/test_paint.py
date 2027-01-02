import math
import random

import pygame
import pytest
from two_players import TwoPlayers

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.paint import PaintScene
from quatro.games.paint_world import ALIVE, COMPLETE, DROP, TURN, PaintWorld
from quatro.graphics.animation.paint_sprites import SPOTS, pose

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def create_world():
    return PaintWorld(60, {name: SPOTS[name] for name in ("meadow", "fair")})


def names(events):
    return [event[0] for event in events]


def test_painting_wakes_up_a_drawing():
    world = create_world()
    sun = SPOTS["meadow"][0]
    events = []
    for k in range(40):
        x = sun.x + 90 * math.sin(0.5 * k)
        end = x + 30, sun.y - 100 + 5 * k
        events += world.update(DT, [((x, sun.y - 105 + 5 * k), end, 0)])
    assert ALIVE in names(events) and sun.name in world.page.alive
    assert "rabbit" not in world.page.alive


def test_hand_which_does_not_move():
    world = create_world()
    for _ in range(30):
        world.update(DT, [((300, 300), (300, 300), 0)])
    assert world.page.painted == 0


def test_everything_comes_alive_alone():
    world = create_world()
    events = []
    while not world.finished:
        events += world.update(DT)
        assert world.total < 62
    names_ = names(events)
    assert names_.count(COMPLETE) == 2 and names_.count(TURN) == 1
    assert DROP in names_ and not world.page.cells
    assert names_.count(ALIVE) == len(SPOTS["meadow"]) + len(SPOTS["fair"])


@pytest.mark.parametrize("name", list(SPOTS))
def test_moves_begin_on_the_paper(name):
    """No jump when a drawing comes alive"""
    for spot in SPOTS[name]:
        if spot.name != "fireworks":
            first, then = pose(spot, 0.0), pose(spot, 0.02)
            for (_, _, x, y), (_, _, x2, y2) in zip(first, then):
                assert math.hypot(x2 - x, y2 - y) < 12


def create_scene(short=True, body=None):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = body or FakeBody()
    return PaintScene(screen, body, short=short), body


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
    play(scene, body, 130)
    assert scene.finished and scene.won
    assert scene.play_time > (40 if short else 65)


@pytest.mark.parametrize("short", [True, False])
def test_idle(short):
    scene, body = create_scene(short)
    body.hands = DOWN
    play(scene, body, 75 if short else 125, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 9)
    play(scene, body, 6, visible=False)
    painted, total = scene.world.page.painted, scene.world.total
    play(scene, body, 1, visible=False)
    assert not scene.playing
    assert (scene.world.page.painted, scene.world.total) == (painted, total)
    play(scene, body, 2)
    assert scene.playing and scene.world.total > total + 1


def test_two_players():
    """Each hand has its colour, and both sides are painted"""
    scene, body = create_scene(body=TwoPlayers())
    hands, alone = set(), True
    for frame in range(round(75 / DT)):
        if scene.finished:
            break
        for index in range(2):
            turn = (3 + index) * frame * DT
            x, y = 130 * math.cos(turn), 400 * math.sin(0.7 * turn)
            body.hands[index] = ((200 + x, 600 + y), (520 + x, 600 - y))
        body.present[1] = not 15 < frame * DT < 24  # Leaves, and comes back
        body.step(DT)
        scene.update(DT)
        hands |= {stamp.hand for stamp in scene.world.stamps}
        if frame % 10 == 0:
            scene.draw()
        if 22 < frame * DT < 24:
            alone = alone and len(scene.control.players) == 1
    assert alone and {0, 1, 2, 3} <= hands
    assert scene.finished and scene.won

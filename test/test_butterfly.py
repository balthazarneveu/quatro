"""Butterfly world: the arms are the wings"""

import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.butterfly import ButterflyScene
from quatro.games.butterfly_world import (
    BOUNCED,
    FLOOR,
    PETALS,
    START_Y,
    TOP,
    ButterflyWorld,
)

DT = 1 / 30


def fly(world, duration, **gesture):
    names = []
    for _ in range(round(duration / DT)):
        world.update(DT, True, **gesture)
        names += [event.name for event in world.events]
        assert TOP <= world.y <= FLOOR
    return names


def test_energy_goes_up_and_rest_goes_down():
    world = ButterflyWorld(60, seed=1)
    fly(world, 1.0, energy=0.7)
    assert world.y < START_Y - 80
    high = world.y
    fly(world, 1.5)
    assert world.y > high + 80


def test_half_of_the_gesture_is_enough_to_stay_in_the_air():
    world = ButterflyWorld(60, seed=1)
    fly(world, 10, energy=0.35)
    assert world.y < 0.75 * FLOOR


def test_open_arms_glide():
    heights = []
    for wide in (False, True):
        world = ButterflyWorld(60, seed=1)
        world.pollen, world.flowers = [], []
        fly(world, 1.2, wide=wide)
        heights.append(world.y)
    assert heights[1] < heights[0] - 50


def test_soft_bounce_on_the_grass():
    world = ButterflyWorld(60, seed=1)
    world.play_time, world.y, world.vy = 10, FLOOR - 20, 150
    assert BOUNCED in fly(world, 0.5)


def create_scene(body, size=(180, 320)):
    pygame.init()
    screen = pygame.display.set_mode(size)
    return ButterflyScene(screen, body, short=True)


def play(scene, body, duration=100.0, move=None):
    frame = 0
    while not scene.finished and frame * DT < duration:
        if move is not None:
            move(body)
        body.step(DT)
        scene.update(DT)
        if frame % 40 == 0:
            scene.draw()
        frame += 1


def test_autopilot_plays_well():
    body = FakeBody()
    scene = create_scene(body)
    play(scene, body, move=scene.autopilot)
    assert scene.finished and scene.won and scene.stars == 3
    assert scene.world.blooms > 0.8 * scene.world.passed
    assert scene.shown_petals == PETALS


@pytest.mark.parametrize("hands", [DOWN, UP, (None, None)])
def test_idle_player_finishes(hands):
    body = FakeBody()
    body.hands = hands
    scene = create_scene(body)
    play(scene, body)
    assert scene.finished and scene.won


def test_wings_follow_the_arms():
    body = FakeBody()
    scene = create_scene(body)
    body.hands = UP[0], DOWN[1]
    play(scene, body, 1.0)
    assert scene.wings[0] > 0.8 and scene.wings[1] < -0.8


def test_player_leaves_and_comes_back():
    body = FakeBody()
    scene = create_scene(body)
    play(scene, body, 5, scene.autopilot)
    body.visible = False
    play(scene, body, 6)
    time = scene.play_time
    assert time < 8
    body.visible = True
    play(scene, body, 3, scene.autopilot)
    assert scene.play_time > time + 2

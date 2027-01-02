import random

import numpy as np
import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games import zebra_ride_world as world
from quatro.games.zebra_ride import ZebraRideScene
from quatro.games.zebra_ride_world import Ride, find_direction

STEP = 1 / 30


def create_scene(size=(360, 640)):
    random.seed(0)
    pygame.init()
    screen = pygame.display.set_mode(size)
    body = FakeBody()
    return ZebraRideScene(screen, body, short=True), body


@pytest.mark.parametrize("duration", (60, 110))
@pytest.mark.parametrize("helped", (False, True))
def test_ride(duration, helped):
    ride = Ride(duration)
    names = []
    while ride.progress < 1:
        gate = ride.gate
        gesture = gate.direction if gate and not helped else None
        names += [name for name, _ in ride.update(STEP, gesture)]
        if gate is not None and gate.z - ride.position < 2:
            assert gate.open == 1  # Never through a closed gate
    assert ride.by_child == (0 if helped else len(ride.gates))
    assert names.count(world.PASSED) == len(ride.gates) >= 5
    assert names.count(world.FLOOD) == 1
    assert ride.hops == len(ride.gates) - 1


def test_gestures():
    scene, body = create_scene()
    for hands, direction in (
        (UP, world.VERTICAL),
        (WIDE, world.HORIZONTAL),
        ((DOWN[0], UP[1]), world.RISING),
        ((UP[0], DOWN[1]), world.FALLING),
        (DOWN, None),
    ):
        body.hands = hands
        for _ in range(30):
            body.step(STEP)
            scene.motion.update(STEP)
        assert find_direction(scene.motion) == direction


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    scene, body = create_scene()
    frames = 0
    while not scene.finished:
        if mode != "idle":
            scene.autopilot(body)
        body.visible = mode != "leaves" or not 20 < frames * STEP < 28
        body.step(STEP)
        scene.update(STEP)
        if frames % 15 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 110
    assert scene.won
    if mode == "autopilot":
        assert scene.ride.by_child == len(scene.ride.gates)
        assert scene.ride.leaps >= 3 and scene.ride.collected >= 9


def test_no_flashes():
    """Large contrasted stripes: never more than 3 flashes per second on a large area"""
    scene, body = create_scene((180, 320))
    small, rate = [], 15
    while not scene.over:
        scene.autopilot(body)
        for _ in range(2):
            body.step(STEP)
            scene.update(STEP)
        scene.draw()
        picture = pygame.transform.smoothscale(scene.screen, (45, 80))
        small.append(pygame.surfarray.array3d(picture).mean(axis=2) / 255)
    light = np.array(small)
    # Changes of the same direction are added, a flash is one up and one down
    level, last = light[0].copy(), np.zeros(light[0].shape)
    turns = np.zeros(light.shape, bool)
    for index, picture in enumerate(light):
        move = picture - level
        large = np.abs(move) > 0.1
        turns[index] = large & (np.sign(move) != last)
        last = np.where(large, np.sign(move), last)
        further = large | (np.sign(move) == last)
        level = np.where(further, picture, level)
    windows = [turns[i : i + rate].sum(axis=0) / 2 for i in range(len(turns) - rate)]
    area = (np.array(windows) > 3).mean(axis=(1, 2)).max()
    assert area < 0.15

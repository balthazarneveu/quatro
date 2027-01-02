import random

import numpy as np
import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games import zebra_world as world
from quatro.games.zebra import ZebraScene
from quatro.games.zebra_world import Hideout, find_direction

STEP = 1 / 30


def create_scene(size=(360, 640)):
    random.seed(0)
    pygame.init()
    screen = pygame.display.set_mode(size)
    body = FakeBody()
    return ZebraScene(screen, body, short=True), body


def live(hideout, gesture=lambda h: None, running=0.0, jump=lambda h: False):
    """Until the end of the story. Returns the names of the events"""
    names = []
    while hideout.progress < 1:
        events = hideout.update(STEP, gesture(hideout), running, jump(hideout))
        names += [name for name, _ in events]
    return names


@pytest.mark.parametrize("duration", (60, 110))
def test_directions(duration):
    hideout = Hideout(duration)
    directions = hideout.directions
    assert len(directions) == hideout.count
    assert set(directions) == set(range(world.NUM_DIRECTIONS))
    assert all(a != b for a, b in zip(directions, directions[1:]))


def test_right_gesture_melts_before_the_lion():
    hideout = Hideout(60)
    seen = []

    def gesture(hideout):
        if hideout.lion is not None and hideout.scene not in seen:
            seen.append(hideout.scene)
            assert hideout.lion > 0.9 and hideout.hidden > 0.1
        return hideout.direction

    names = live(hideout, gesture)
    assert hideout.by_child == hideout.count == names.count(world.MELTED)
    assert world.HELPED not in names and names.count(world.FLOOD) == 1


@pytest.mark.parametrize("wrong", (False, True))
def test_nobody_is_ever_seen(wrong):
    """Without any gesture, or with a wrong one: hidden when the lion looks"""
    hideout = Hideout(60)

    def gesture(hideout):
        if hideout.lion_looks:
            assert hideout.hidden > 0.2
        return (hideout.direction + 1) % world.NUM_DIRECTIONS if wrong else None

    names = live(hideout, gesture)
    assert hideout.by_child == 0
    assert names.count(world.HELPED) == names.count(world.PAINTED) == hideout.count
    assert hideout.hops == hideout.count and hideout.leaps == 0


def test_running_and_jumping():
    slow, fast = Hideout(60), Hideout(60)
    live(slow)

    def jump(hideout):
        ahead = (hideout.gap or 0) - hideout.position
        return 0 < ahead < world.NEAR + 0.8 * hideout.speed

    live(fast, running=1.0, jump=jump)
    assert fast.position > 1.15 * slow.position
    assert fast.leaps >= fast.count and fast.hops == 0


def test_gestures():
    scene, body = create_scene()

    def look():
        for _ in range(30):
            body.step(STEP)
            scene.motion.update(STEP)
        return find_direction(scene.motion)

    for hands, direction in (
        (UP, world.VERTICAL),
        (WIDE, world.HORIZONTAL),
        ((DOWN[0], UP[1]), world.RISING),
        ((UP[0], DOWN[1]), world.FALLING),
        (((-1.2, 1.0), (1.2, -1.0)), world.RISING),
        (DOWN, None),
    ):
        body.hands = hands
        assert look() == direction
    body.fly(-0.9, 40)  # Tilted arms, like a plane
    assert look() == world.RISING
    for frame in range(60):
        body.flap(frame * STEP)
        body.step(STEP)
        scene.motion.update(STEP)
    assert find_direction(scene.motion) == world.WAVES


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
        assert scene.hideout.by_child == scene.hideout.count
        assert scene.hideout.leaps >= 4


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
    flashes = np.array(
        [turns[i : i + rate].sum(axis=0) / 2 for i in range(len(turns) - rate)]
    )
    area = (flashes > 3).mean(axis=(1, 2)).max()
    assert area < 0.15

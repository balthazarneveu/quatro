"""The elephant, its trunk and its friends"""

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import elephant_world as world
from quatro.games.elephant import ElephantScene
from quatro.games.elephant_world import Parade

STEP = 1 / 30


def live(parade, seconds, **gestures):
    """Returns the names of the events"""
    names = []
    for _ in range(round(seconds / STEP)):
        names += [name for name, _ in parade.update(STEP, **gestures)]
    return names


def go_to(parade, chapter):
    parade.time = (world.STARTS[chapter] + world.WALK) * parade.duration


def test_trunk_follows_the_highest_hand():
    parade = Parade(60)
    parade.fruits = []
    for side, x in enumerate((-1.2, 1.2)):
        hands = [(-0.75, 1.2), (0.75, 1.2)]
        hands[side] = (x, -0.5)
        live(parade, 1.5, hands=hands)
        target = world.hand_to_screen(x, -0.5)
        assert world.distance(parade.tip, target) < 15 and parade.arm == side


def test_pick_a_fruit_and_give_it_to_the_baby():
    parade = Parade(60)
    fruit = world.FRUITS[3]
    x = (fruit[0] - 360) / world.REACH_X
    y = (fruit[1] - world.MIDDLE_Y) / world.REACH_Y
    names = live(parade, 1.5, hands=[None, (x, y)])
    assert world.GRABBED in names and parade.held is not None
    names = live(parade, 1.5, hands=[None, (1.0, 1.1)])
    assert names.count(world.FED) == 1 and parade.held is None


def test_stomping_drops_fruits():
    parade = Parade(60)
    names = live(parade, STEP, stomp=True) + live(parade, 2)
    assert names.count(world.DROPPED) == 2 and names.count(world.FED) >= 2


def test_ears_blow_the_storm_away():
    parade = Parade(60)
    go_to(parade, world.STORM)
    for _ in range(5):
        live(parade, 0.5)
        names = live(parade, STEP, flapped=True, energy=1.0)
    assert parade.storm == 0 and world.CLEAR in names


def test_herd_answers():
    parade = Parade(60)
    names = live(parade, 2.5, arms_up=True)
    assert names.count(world.CALLED) == 1
    assert names.count(world.ANSWERED) == len(world.ANSWERS)


def test_idle_child_sees_everything():
    parade = Parade(60)
    names = live(parade, 61)
    once = (world.CLEAR, world.LIFTED, world.THROWN, world.KISSED, world.CHORUS)
    assert [names.count(name) for name in once] == [1] * len(once)
    assert parade.fed >= 1 and parade.passed == world.NUM_MEERKATS


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = ElephantScene(screen, body, short=True)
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
        assert frames * STEP < 90
    assert scene.won and scene.parade.kissed
    if mode == "autopilot":
        assert scene.parade.fed >= 4 and scene.parade.calls >= 3

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import whale_world as world
from quatro.games.whale import WhaleScene
from quatro.games.whale_world import Tale, leap_place

STEP = 1 / 30


def tell(tale, seconds, **gestures):
    """Returns the names of the events"""
    names = []
    for _ in range(round(seconds / STEP)):
        names += [name for name, _ in tale.update(STEP, **gestures)]
    return names


def highest_jet(fill_time):
    tale = Tale(60)
    tale.fill = world.TRICKLE
    tell(tale, fill_time, dive=1.0)
    top = 0.0
    for _ in range(60):
        tale.update(STEP, up=True)
        top = max(top, tale.height)
    return top


def test_a_full_whale_blows_higher():
    small, large = highest_jet(0.0), highest_jet(1.5)
    assert 120 < small < 480 and large > small + 120


def test_the_jet_lifts_a_friend():
    tale = Tale(60)
    tell(tale, 2.5)
    friend = tale.friends[0]
    friend.x = tale.x
    tell(tale, 1.3, dive=1.0)
    names = tell(tale, 2.5, up=True)
    assert world.CATCH_FRIEND in names and world.BOARD in names
    assert friend.state >= world.HOPPING and len(tale.saved) == 1


def test_a_friend_falls_without_water():
    tale = Tale(60)
    tell(tale, 2.5)
    friend = tale.friends[0]
    friend.x, tale.fill = tale.x, 0.3
    tale.update(STEP, up=True)
    tell(tale, 0.4, up=True)
    assert friend.state == world.RIDING and friend.y < world.SEA
    tell(tale, 2.0)
    assert friend.state == world.FLOATING


def test_water_brings_life_sooner():
    idle, active = Tale(60), Tale(60)
    for tale in (idle, active):
        tale.time = (world.ISLAND + world.TRAVEL) * 60
    for _ in range(3):
        tell(active, 1.3, dive=1.0)
        tell(active, 1.3, up=True)
    tell(idle, 3.9)
    assert active.water > 0.8 > idle.water


@pytest.mark.parametrize("dive", (0.0, 1.0))
def test_idle_child_sees_the_whole_story(dive):
    tale = Tale(60)
    names = tell(tale, 66, dive=dive)
    for name in (world.CALM, world.CONSTELLATION, world.OUT, world.CRASH):
        assert names.count(name) == 1
    assert names.count(world.STAR) == len(world.STARS)
    assert names.count(world.BLOOM) == 4 and tale.water == 1
    assert names.count(world.BLOW) >= 7 and len(tale.saved) >= 1


def test_the_whale_leaves_the_water():
    heights = [leap_place(ratio / 20)[1] for ratio in range(21)]
    assert min(heights) < 500 and heights[0] > 1280 and heights[-1] > 1280
    assert leap_place(0)[2] > 60 and leap_place(1)[2] < -60


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = WhaleScene(screen, body, short=True)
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
    assert scene.won and all(scene.tale.stars)
    if mode == "autopilot":
        assert len(scene.tale.saved) >= 3 and scene.tale.blows >= 9

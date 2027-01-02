import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import dolphin_world as world
from quatro.games.dolphin import DolphinScene
from quatro.games.dolphin_world import Ocean

STEP = 1 / 30


def swim(ocean, seconds, dive=0.0, up=False, until=None):
    """Returns the events"""
    events = []
    for _ in range(round(seconds / STEP)):
        events += ocean.update(STEP, dive, up)
        if until in [name for name, _ in events]:
            break
    return events


def leap(dive_time):
    """Height of the leap after a dive"""
    ocean = Ocean(60)
    ocean.next_ring = 1e9
    swim(ocean, dive_time, dive=1.0)
    for name, detail in swim(ocean, 5, up=True, until=world.OUT):
        if name == world.OUT:
            return detail, ocean
    raise AssertionError("still under the water")


def test_a_long_dive_makes_a_high_leap():
    small, _ = leap(0.0)
    large, ocean = leap(2.2)
    assert 50 < small < 200 and large > 400
    names = [name for name, _ in swim(ocean, 4, up=True, until=world.IN)]
    assert names.count(world.FLIPPED) >= 1
    assert world.HOOP in names and names.count(world.STAR) > 5


def test_no_somersault_with_the_arms_down():
    _, ocean = leap(2.2)
    swim(ocean, 4, until=world.IN)
    assert ocean.flips == 0


@pytest.mark.parametrize("dive", (0.0, 1.0))
def test_idle_child_sees_the_whole_story(dive):
    ocean = Ocean(60)
    names = [name for name, _ in swim(ocean, 70, dive=dive)]
    assert names.count(world.FRIEND) == world.NUM_FRIENDS
    assert names.count(world.OUT) >= 5
    assert names.count(world.GRAND) == 1 and ocean.landed
    assert ocean.best > 450
    assert 0 <= max(pose.y for pose in ocean.history) < world.DEEP + 50


def test_waits_for_the_child():
    ocean = Ocean(60)
    for _ in range(300):
        ocean.update(STEP, playing=False)
    assert ocean.time == 0 and ocean.leaps > 0 and ocean.finale is None


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = DolphinScene(screen, body, short=True)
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
    assert scene.won
    if mode == "autopilot":
        assert scene.ocean.big_leaps >= 6
        assert len(scene.ocean.friends) == world.NUM_FRIENDS

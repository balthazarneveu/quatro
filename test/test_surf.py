import math

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import surf_world as world
from quatro.games.surf import SurfScene
from quatro.games.surf_world import Ride

STEP = 1 / 30


def ride_along(ride, control=0.0, jump=None, seconds=None):
    """Returns the names of the events"""
    names = []
    for _ in range(int((seconds or ride.duration + 1) / STEP)):
        pressed = jump(ride) if jump else False
        names += [name for name, _ in ride.update(STEP, control, pressed)]
    return names


def test_leaning_moves_on_the_face_and_gives_speed():
    high, low = Ride(60), Ride(60)
    ride_along(high, -1.0, seconds=2)
    ride_along(low, 1.0, seconds=2)
    assert high.angle > world.LIP > 20 > low.angle
    assert high.speed > low.speed + 0.3


def test_jump_over_the_lip_is_higher():
    ride = Ride(60)
    ride_along(ride, 0.0, seconds=1)
    assert (world.JUMP, False) in ride.update(STEP, 0.0, True)
    ride_along(ride, -1.0, seconds=2)
    assert (world.JUMP, True) in ride.update(STEP, -1.0, True)
    ride_along(ride, -1.0, seconds=world.AERIAL / 2)
    assert ride.height > 200
    assert (world.LAND) in ride_along(ride, 0.0, seconds=1)


def test_wipeout_only_when_staying_on_the_lip():
    ride = Ride(60)
    names = ride_along(ride, -1.0)
    assert ride.falls >= 1
    assert world.RESCUED in names
    for control in (0.0, 0.5, 1.0, -0.4):
        assert world.FALL not in ride_along(Ride(60), control)


def test_story():
    names = ride_along(Ride(60))
    story = [world.ENTER, world.EXIT, world.NIGHTFALL, world.WHALE_COMES]
    story += [world.TAIL_UP, world.TAIL_SPLASH]
    assert [name for name in names if name in story] == story


def test_child_who_does_not_move_catches_some_lights():
    ride = Ride(60)
    ride_along(ride)
    assert 0.3 * ride.possible < ride.collected


def test_wave_is_continuous():
    ride = Ride(60)
    curl, mouth = ride.curl, ride.mouth
    while ride.progress < 1:
        ride.update(STEP)
        assert abs(ride.curl - curl) < 0.05 and abs(ride.mouth - mouth) < 0.2
        curl, mouth = ride.curl, ride.mouth
        assert math.isfinite(ride.angle)


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = SurfScene(screen, body, short=True)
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
        assert scene.ride.aerials >= 2
        assert scene.ride.collected > 0.6 * scene.ride.possible

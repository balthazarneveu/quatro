import numpy as np
import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.control.pose_control import BodyPose
from quatro.games import shoal_world as world
from quatro.games.shoal import ShoalScene
from quatro.games.shoal_world import Shoal
from quatro.graphics.animation import shoal_sprites as sprites

STEP = 1 / 30


@pytest.fixture(scope="module")
def shapes():
    pygame.init()
    pygame.display.set_mode((360, 640))
    return sprites.create_figures(), sprites.create_bodies()


def swim(shoal, until=None, cheat=False):
    """Returns the names of the events"""
    names = []
    while not shoal.finished and not (until and until(shoal)):
        names += [name for name, _ in shoal.update(STEP, BodyPose(), cheat=cheat)]
        assert shoal.time < shoal.duration + 15
    return names


def test_every_pose_has_a_shape(shapes):
    figures, bodies = shapes
    for asana in world.ASANAS:
        assert len(figures[asana.shape].points) == world.COUNT
    assert len(bodies) == 2


@pytest.mark.parametrize("duration", (60, 120))
def test_poses_pass_anyway(shapes, duration):
    shoal = Shoal(duration, *shapes, seed=1)
    names = swim(shoal)
    assert names.count(world.HELPED) == shoal.done >= 3
    assert shoal.copied == 0 and world.CHANGED not in names
    assert world.DANCING in names and world.GIANT in names


def test_copying_is_faster(shapes):
    shoal = Shoal(60, *shapes, seed=1)
    names = swim(shoal, cheat=True)
    assert names.count(world.CHANGED) == shoal.copied >= 5
    assert world.HELPED not in names


def test_order_changes_without_repetition(shapes):
    orders = {tuple(Shoal(60, *shapes, seed=seed).order) for seed in range(6)}
    assert len(orders) > 3
    assert all(sorted(order) == list(range(len(world.ASANAS))) for order in orders)


def test_fishes_draw_the_whale(shapes):
    shoal = Shoal(60, *shapes, seed=2)
    swim(shoal)
    assert shoal.shape == "whale"
    assert np.isfinite(shoal.positions).all()
    inside = (shoal.positions > (-60, 0)) & (shoal.positions < (780, 1280))
    assert inside.all(axis=1).mean() > 0.97


def test_assign_uses_each_place_once():
    rng = np.random.default_rng(0)
    places = world.assign(rng.uniform(0, 700, (50, 2)), rng.uniform(0, 700, (50, 2)))
    assert sorted(places) == list(range(50))


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = ShoalScene(screen, body, short=True)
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
        assert scene.shoal.copied >= 4

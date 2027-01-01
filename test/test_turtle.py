"""Sea turtle: simulation, and whole game with an imaginary player"""

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.turtle import TurtleScene
from quatro.games.turtle_world import (
    BABY,
    BUBBLE,
    CURRENT,
    JELLY,
    LEFT,
    RANGE,
    RIGHT,
    Item,
    School,
    TurtleWorld,
    Vector,
)

DT = 1 / 30
DOWN = (Vector(-0.75, 1.2), Vector(0.75, 1.2))
UP = (Vector(-0.7, -1.3), Vector(0.7, -1.3))
WIDE = (Vector(-1.6, 0), Vector(1.6, 0))


def swim(world, duration, side=0.0, energy=0.0, hands=DOWN):
    energies = [energy, energy]
    for frame in range(round(duration / DT)):
        world.move_arms(hands, energies, DT)
        world.steer(side, energies, energy > 0 and frame % 25 == 0, DT)
        world.update(DT)


def test_flippers_follow_the_arms():
    world = TurtleWorld(60, 7)
    for hands, low, high in ((DOWN, 60, 90), (WIDE, -10, 10), (UP, -100, -60)):
        swim(world, 1, hands=hands)
        assert all(low < angle < high for angle in world.arms)
    swim(world, 1, hands=(DOWN[0], UP[1]))
    assert world.arms[LEFT] > 60 and world.arms[RIGHT] < -60


def test_speed_and_steering():
    world = TurtleWorld(60, 7)
    swim(world, 3)
    assert world.speed == pytest.approx(CURRENT, rel=0.1)
    swim(world, 2, side=-1, energy=1)
    assert world.speed > 2.5 * CURRENT
    assert world.position.x < -0.8 * RANGE
    swim(world, 2, side=1)
    assert world.position.x > 0.8 * RANGE
    assert world.journey < 1


def test_collect():
    world = TurtleWorld(60, 7)
    swim(world, 1)
    world.items = [Item(BUBBLE, 0, 620), Item(BABY, 20, 620)]
    swim(world, 0.1)
    assert len(world.babies) == 1 and not world.items
    assert {name for name, _, _ in world.events} == {"bubble", "baby"}


def test_jelly_is_soft():
    world = TurtleWorld(60, 7)
    swim(world, 1)
    world.items = [Item(JELLY, 30, 600)]
    swim(world, 0.3)
    assert world.wobble > 0 and world.position.x < -20
    assert "boing" in [name for name, _, _ in world.events]


def test_fish_move_away():
    school = School(1, 600, 0)
    school.center.x = 0
    for _ in range(40):
        school.speed = 0
        school.update(DT, 0, Vector(0, 600))
    assert (
        min(position.distance_to((0, 600)) for position, _ in school.positions()) > 90
    )


@pytest.mark.parametrize("energy", [0, 1])
def test_journey_lasts_the_same_time(energy):
    world = TurtleWorld(40, 7)
    swim(world, 39, energy=energy)
    assert 0.9 < world.journey <= 1 and world.surface > 0.7


def run(scene, body, autopilot=True, leave=False):
    frame = 0
    while not scene.finished and frame < 4000:
        if autopilot:
            scene.autopilot(body)
        if leave:
            body.visible = not 300 < frame < 480
        body.step(DT)
        scene.update(DT)
        if frame % 20 == 0:
            scene.draw()
        frame += 1
    assert scene.finished and scene.won
    return frame * DT


@pytest.fixture
def screen():
    pygame.init()
    return pygame.display.set_mode((180, 320))


def test_autopilot(screen):
    body = FakeBody()
    scene = TurtleScene(screen, body, short=True)
    assert run(scene, body) < 70
    assert scene.stars == 3 and len(scene.world.babies) >= 6


def test_idle_player(screen):
    body = FakeBody()
    scene = TurtleScene(screen, body, short=True)
    run(scene, body, autopilot=False)
    assert len(scene.world.babies) >= 3


def test_player_leaves_and_comes_back(screen):
    body = FakeBody()
    scene = TurtleScene(screen, body, short=True)
    assert run(scene, body, leave=True) > 65

"""Night forest: the light of the hands wakes everybody up"""

import pygame
import pytest

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.fireflies import FirefliesScene
from quatro.games.fireflies_world import (
    FINALE,
    LANTERN,
    NUM_SHORT,
    FirefliesWorld,
)

DT = 1 / 30


def wait(world, duration, hands=(), playing=True):
    names = []
    for _ in range(round(duration / DT)):
        world.update(DT, playing, hands)
        names += [event.name for event in world.events]
    return names


def test_light_wakes_up():
    world = FirefliesWorld(60, True, seed=1)
    target = world.targets[0]
    wait(world, 0.3, [(target.x + 60, target.y)])
    assert not target.awake and target.exposure > 0
    wait(world, 2, [(target.x + 60, target.y)])
    assert target.awake


def test_nothing_happens_without_light_before_the_help():
    world = FirefliesWorld(60, True, seed=1)
    wait(world, 3)
    assert world.found == 0


def test_fireflies_light_the_lanterns():
    world = FirefliesWorld(60, True, seed=1)
    lantern = next(target for target in world.targets if target.kind == LANTERN)
    world.fireflies[0].position = pygame.Vector2(lantern.x, lantern.y + 150)
    world.fireflies[0].home = pygame.Vector2(lantern.x, lantern.y + 150)
    wait(world, 2, [(lantern.x, lantern.y + 100)])
    assert lantern.awake


def test_everything_wakes_up_alone():
    world = FirefliesWorld(60, True, seed=1)
    for _ in range(round(61 / DT)):
        world.update(DT, True, [])
    assert world.finished
    assert world.found == sum(NUM_SHORT) == world.count


def test_pause():
    world = FirefliesWorld(60, True, seed=1)
    target = world.targets[0]
    wait(world, 5, [(target.x, target.y)], playing=False)
    assert world.found == 0 and world.state_time == 0


def create_scene(body, size=(180, 320)):
    pygame.init()
    screen = pygame.display.set_mode(size)
    return FirefliesScene(screen, body, short=True)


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


def test_autopilot_finds_everybody():
    body = FakeBody()
    scene = create_scene(body)
    play(scene, body, move=scene.autopilot)
    assert scene.finished and scene.won
    assert scene.world.found == scene.world.count == scene.bulbs


@pytest.mark.parametrize("hands", [DOWN, (None, None)])
def test_idle_player_finishes(hands):
    body = FakeBody()
    body.hands = hands
    scene = create_scene(body)
    play(scene, body)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    body = FakeBody()
    scene = create_scene(body)
    play(scene, body, 5, scene.autopilot)
    body.visible = False
    play(scene, body, 6)
    found = scene.world.found
    assert scene.world.state != FINALE
    body.visible = True
    play(scene, body, 9, scene.autopilot)
    assert scene.world.found > found

import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.roofs import CAT, RoofsScene
from quatro.games.roofs_world import (
    BOUNCE,
    FALL,
    GAP,
    JUMP,
    LANDED,
    MISSED,
    READY,
    RUN,
    SIT,
    SPEED,
    RoofsWorld,
)

DT = 1 / 30


def go_to(world, distance):
    """Before the edge of the first roof"""
    while world.gaps[0].start - world.mother.x > distance:
        world.update(DT)


def run(world, duration, **options):
    names = []
    for _ in range(round(duration / DT)):
        names += [name for name, *_ in world.update(DT, **options)]
    return names


@pytest.mark.parametrize("distance", (230, 110, 20, -30))
def test_jump_early_or_late(distance):
    world = RoofsWorld(60)
    go_to(world, distance)
    names = [name for name, *_ in world.update(DT, jumped=True)]
    names += run(world, 3.5)
    assert JUMP in names and LANDED in names and BOUNCE not in names
    assert world.mother.state == RUN and world.mother.x > world.gaps[0].end
    assert (READY in names) == (distance > 200)


def test_missed_jump_bounces():
    world = RoofsWorld(60)
    go_to(world, 10)
    names = run(world, 3.5)
    assert names.count(MISSED) == 1 and names.count(BOUNCE) == 2  # And the kitten
    assert world.mother.state == RUN and world.mother.y == world.roofs[1].y


def test_arms_up_longer_jumps_higher():
    tops = []
    for raised in (False, True):
        world = RoofsWorld(60)
        go_to(world, 60)
        world.update(DT, jumped=True)
        heights = []
        for _ in range(20):
            world.update(DT, raised=raised)
            heights.append(world.mother.y)
        tops.append(min(heights))
    assert tops[1] < tops[0] - 30


def test_kittens_follow():
    world = RoofsWorld(60)
    kitten = world.cats[1]
    go_to(world, 60)
    world.update(DT, jumped=True)
    assert world.mother.state == JUMP and kitten.state == RUN
    run(world, 1.0)
    assert kitten.state == JUMP


def test_gaps_are_seen_in_advance():
    world = RoofsWorld(110)
    for first, second in zip(world.gaps, world.gaps[1:]):
        if second.kind == GAP:
            assert second.start - first.end > 2.5 * SPEED


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return RoofsScene(screen, body, short=short), body


def play(scene, body, duration, autopilot=True, visible=True):
    for frame in range(round(duration / DT)):
        if scene.finished:
            break
        body.visible = visible
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if frame % 15 == 0:
            scene.draw()


@pytest.mark.parametrize("short", (True, False))
def test_autopilot(short):
    scene, body = create_scene(short)
    play(scene, body, 80 if short else 135)
    assert scene.finished and scene.won and scene.stars == 3
    assert scene.world.misses == 0 and scene.world.jumps > 5
    assert all(cat.state == SIT for cat in scene.world.cats)
    assert len(scene.world.cats) == 4 and scene.sky_points == len(CAT)
    assert abs(scene.play_time - scene.duration) < 8


@pytest.mark.parametrize("hands", (DOWN, UP))
def test_idle_player(hands):
    scene, body = create_scene()
    body.hands = hands
    play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won
    assert (scene.world.misses > 5) == (hands == DOWN)
    assert scene.sky_points == len(CAT)


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 6)
    play(scene, body, 4, visible=False)
    position = scene.world.mother.x
    play(scene, body, 1, visible=False)
    assert not scene.playing and scene.world.mother.x == position
    play(scene, body, 3)
    assert scene.world.mother.x > position + 200
    assert scene.world.mother.state != FALL

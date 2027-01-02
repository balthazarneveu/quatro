import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import dino_world as world
from quatro.games.dino import DinoScene
from quatro.games.dino_world import Trek

STEP = 1 / 30


def walk(trek, running=0.0, seconds=None, jump=None, arms_up=None):
    """Returns the names of the events"""
    names = []
    for _ in range(int((seconds or trek.duration + 1) / STEP)):
        jumping = jump(trek) if jump else False
        calling = arms_up(trek) if arms_up else False
        names += [name for name, _ in trek.update(STEP, running, jumping, calling)]
    return names


def test_running_goes_faster_and_brings_friends():
    slow, fast = Trek(60), Trek(60)
    walk(slow, 0.0, 12)
    walk(fast, 1.0, 12)
    assert fast.position > 1.6 * slow.position > 500
    assert len(fast.friends) == world.NUM_FRIENDS > len(slow.friends)


def test_obstacles_are_seen_early():
    trek = Trek(60)
    seen = {}
    while trek.progress < world.LAST_OBSTACLE:
        trek.update(STEP, 1.0)
        for obstacle in trek.obstacles:
            distance = obstacle.position - trek.position
            if distance < 510:  # On the screen
                seen.setdefault(id(obstacle), [trek.time, None, obstacle])
            if obstacle.done and seen[id(obstacle)][1] is None:
                seen[id(obstacle)][1] = trek.time
    times = [end - start for start, end, _ in seen.values() if end]
    assert len(times) >= 3 and min(times) > 1.9


def test_early_jump_counts_and_late_child_hops():
    def early(trek):
        ahead = [o.position - trek.position for o in trek.obstacles if not o.done]
        return any(0 < d < world.NEAR + 0.9 * trek.speed for d in ahead)

    jumper, walker = Trek(60), Trek(60)
    assert world.LEAPT in walk(jumper, 0.8, jump=early)
    assert jumper.fruits >= 3 and jumper.hops == 0
    names = walk(walker)
    assert world.LEAPT not in names and walker.hops >= 2
    assert walker.jump is None


def test_roar_wakes_the_giants_sooner():
    idle, loud = Trek(60), Trek(60)
    walk(idle)
    names = walk(loud, arms_up=lambda trek: trek.progress > world.WAKE)
    assert world.CALLED in names
    assert loud.wake_time < idle.wake_time
    for trek in (idle, loud):
        assert all(trek.rise(giant) == 1 for giant in range(world.NUM_GIANTS))


def test_giants_are_up_before_the_ride():
    trek = Trek(60)
    while trek.progress < world.LANDING[1]:
        trek.update(STEP)
    assert trek.rise(1) == 1 and trek.lift == 0


def test_giants_answer():
    trek = Trek(60)
    while not trek.above:
        trek.update(STEP)
    trek.update(STEP, arms_up=True)
    assert walk(trek, seconds=3).count(world.ANSWER) == world.NUM_SINGERS


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = DinoScene(screen, body, short=True)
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
        assert scene.trek.fruits >= 2
        assert scene.trek.songs >= 2 * world.NUM_SINGERS
        assert len(scene.trek.friends) == world.NUM_FRIENDS

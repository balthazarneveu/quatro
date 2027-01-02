import math

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import raft_world as world
from quatro.games.raft import RaftScene
from quatro.games.raft_world import Race

STEP = 1 / 30


def race_along(race, play=None, seconds=100.0):
    """play: arguments of `update`. Returns the names of the events"""
    names = []
    while race.time < seconds and (race.finished or 0) < world.CRUISE + 0.1:
        arguments = play(race) if play else ()
        names += [name for name, _ in race.update(STEP, *arguments)]
    return names


def test_story_without_any_gesture():
    race = Race(60)
    names = race_along(race)
    story = (world.LAUNCH, world.SPLASH, world.ENTER, world.EXIT, world.PODIUM)
    expected = [world.LAUNCH, world.SPLASH, world.ENTER, world.EXIT]
    expected += [world.LAUNCH, world.SPLASH] * 2 + [world.PODIUM]
    assert [name for name in names if name in story] == expected
    assert 45 < race.time < 58
    assert race.collected > 0.3 * race.possible
    assert sorted(race.ranking) == [-1, 0, 1, 2]


@pytest.mark.parametrize("duration", (60, 110))
def test_duration_does_not_depend_on_the_player(duration):
    lazy, fast = Race(duration), Race(duration)
    race_along(lazy)
    race_along(fast, lambda race: (0.0, True, 1.0))
    assert abs(lazy.time - fast.time) < 4


def test_steering_climbs_on_the_walls():
    left, right = Race(60), Race(60)
    race_along(left, lambda race: (-1.0,), 2)
    race_along(right, lambda race: (1.0,), 2)
    assert left.x < 0 < right.x and right.x - left.x > 10  # The bend pushes to a side
    assert left.altitude > left.course.at(left.course.heights, left.position) + 1


def test_arms_up_in_a_waterfall():
    race = Race(60)
    names = race_along(race, lambda race: (0.0, race.flight is not None))
    assert names.count(world.FLIP) == race.flips == len(world.FALLS)


def test_branches():
    race = Race(60)
    assert race_along(race).count(world.LEAVES) == len(world.BRANCHES)
    race = Race(60)
    names = race_along(race, lambda race: (0.0, False, 0.0, 1.0))
    assert names.count(world.DUCK) == race.ducked == len(world.BRANCHES)


def test_flight_has_no_jump():
    race = Race(60)
    altitude = race.altitude
    while race.finished is None:
        race.update(STEP, 0.0, True)
        assert math.isfinite(race.altitude)
        assert abs(race.altitude - altitude) < 12
        altitude = race.altitude


def test_friends_never_stay_between_the_camera_and_the_player():
    race = Race(60)
    frames = [0, 0, 0]
    while race.finished is None:
        race.update(STEP, 0.3 * math.sin(race.time))
        for index, rival in enumerate(race.rivals):
            frames[index] += -14 < rival.gap < -4
    assert max(frames) * STEP < 6


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = RaftScene(screen, body, short=True)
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
        assert scene.race.collected > 0.7 * scene.race.possible
        assert scene.race.flips == 3 and scene.race.ducked == 4
        assert scene.race.ranking[0] == -1

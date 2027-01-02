import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import snails_world as world
from quatro.games.snails import SnailsScene
from quatro.games.snails_world import Race

STEP = 1 / 30


def drive(race, active=True, seconds=None):
    """Returns the names of the events"""
    names = []
    for _ in range(int((seconds or race.duration) / STEP)):
        side = energy = crouch = 0.0
        if active:
            goal = race.next_goal(70)
            side = goal.x / world.MAX_X if goal else 0.0
            crouch = float(race.section == world.SLIDE)
            energy = 0.8 * (race.time % 4 < 1 and not crouch)
        names += [name for name, _ in race.update(STEP, side, energy, crouch, True)]
    return names


def test_start_lights_then_everybody_goes():
    race = Race(60)
    names = drive(race, False, world.LIGHTS - 0.2)
    assert names.count(world.LIGHT) == 3 and world.GO not in names
    assert race.position == pytest.approx(0.0, abs=1.0)
    assert world.GO in drive(race, False, 1.0)


def test_active_player_overtakes_everybody():
    race = Race(60)
    names = drive(race)
    assert names.count(world.OVERTOOK) >= world.NUM_RIVALS
    assert race.rank == 0 and race.drops > 25
    for name in (world.TOOK_OFF, world.SPUN, world.LAUNCHED, world.FIZZLED):
        assert name in names


def test_idle_player_finishes_too():
    race = Race(60)
    names = drive(race, False)
    assert world.FINISHED in names and world.PODIUM in names
    assert race.rank > 0
    assert 45 < race.finish_time < 57


@pytest.mark.parametrize("behavior", ["autopilot", "idle", "leaves"])
def test_scene_always_wins(behavior):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    scene = SnailsScene(screen, body, short=True)
    sections = set()
    for index in range(int(75 / STEP)):
        if behavior == "autopilot":
            scene.autopilot(body)
        elif behavior == "leaves" and index == 300:
            body.stop()
        body.step(STEP)
        scene.update(STEP)
        sections.add(scene.race.section)
        if index % 30 == 0:
            scene.draw()
        if scene.finished:
            break
    assert scene.finished and scene.won
    assert sections == set(range(6))

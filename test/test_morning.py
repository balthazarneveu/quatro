"""The morning warm-up of the hedgehog"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.morning import MorningScene
from quatro.games.morning_world import (
    BOARDED,
    FLY,
    JUMP,
    JUMPED,
    MILL,
    NEXT,
    NUM_PUMPS,
    PEAKS,
    PHASES,
    PUMP,
    PUMPED,
    STRETCH,
    Routine,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def start(phase):
    routine = Routine()
    routine.index = PHASES.index(phase)
    return routine


def wait(routine, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += [name for name, _ in routine.update(DT, **gestures)]
    return events


@pytest.mark.parametrize("duration", [60, 110])
def test_idle(duration):
    routine = Routine(duration)
    events = wait(routine, duration + 3)
    assert routine.finished and events.count(NEXT) == len(PHASES) - 1
    assert events.count(PUMPED) == NUM_PUMPS
    assert events.count(JUMPED) == len(PEAKS) and events.count(BOARDED) == 1


@pytest.mark.parametrize(
    "phase, gesture", [(STRETCH, {"arms": 1}), (MILL, {"energy": 1})]
)
def test_gestures_are_faster(phase, gesture):
    lazy, active = start(phase), start(phase)
    wait(lazy, 2)
    wait(active, 2, **gesture)
    assert active.effort > 1.8 * lazy.effort


def test_pump():
    routine = start(PUMP)
    wait(routine, 0.4)
    for _ in range(4):
        assert wait(routine, DT, pumped=True) + wait(routine, 0.4) == [PUMPED]
    assert routine.effort == pytest.approx(4 / NUM_PUMPS, abs=0.01)


def test_crouching_then_standing_is_a_jump():
    routine = start(JUMP)
    wait(routine, 0.5, crouch=1.0)
    events = wait(routine, 1.0, crouch=0.0)
    assert events == [JUMPED] and routine.altitude > 0


def test_nothing_happens_without_a_player():
    routine = Routine()
    assert wait(routine, 20, arms=1, playing=False) == []
    assert routine.effort == 0


def play(duration, autopilot=True, gone=()):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    scene = MorningScene(screen, body, short=True)
    for frame in range(round(duration / DT)):
        if scene.finished:
            break
        body.visible = not (gone and gone[0] < frame * DT < gone[1])
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if frame % 12 == 0:
            scene.draw()
    return scene


def test_autopilot():
    scene = play(75)
    assert scene.finished and scene.won
    assert scene.routine.phase == FLY and scene.routine.boarded
    assert scene.play_time > 35


def test_idle_player():
    scene = play(75, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves():
    scene = play(95, gone=(20, 28))
    assert scene.finished and scene.won

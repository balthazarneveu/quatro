"""Copy the moves of the dancer"""

import random
from types import SimpleNamespace

import pygame
import pytest

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.dance import DanceScene
from quatro.games.dance_world import (
    AHEAD,
    ARMS_UP,
    ARMS_WIDE,
    BAR,
    CHIMES,
    CHORDS,
    CROUCH,
    DONE,
    HIT,
    LEFT_ARM,
    MISS,
    MISSED,
    MOVES,
    NUM_BEATS,
    RIGHT_ARM,
    STEP_LEFT,
    STEP_RIGHT,
    TEMPO,
    WAITING,
    WAVE,
    DanceGame,
    Step,
    chime_at,
    is_doing,
)

DT = 1 / 30
SPB = 60 / TEMPO
GESTURES = {
    ARMS_UP: {"hands": UP},
    ARMS_WIDE: {"hands": WIDE},
    LEFT_ARM: {"hands": (UP[0], DOWN[1])},
    RIGHT_ARM: {"hands": (DOWN[0], UP[1])},
    CROUCH: {"crouch": 0.75},
    STEP_LEFT: {"side": -0.4},
    STEP_RIGHT: {"side": 0.4},
    WAVE: {},
}


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


@pytest.mark.parametrize("gesture", MOVES)
def test_recognize_the_moves(gesture):
    """With the real measures of the gestures. Nothing is recognized at rest"""
    body = FakeBody()
    motion = BodyMotion(body)
    seen = set()
    for frame in range(120):
        if frame == 60:
            assert not any(is_doing(move, motion) for move in MOVES)
            for name, value in GESTURES[gesture].items():
                setattr(body, name, value)
        if frame >= 60 and gesture == WAVE:
            body.flap(frame * DT, 0.7)
        body.step(DT)
        motion.update(DT)
        if frame > 75:
            seen |= {move for move in MOVES if is_doing(move, motion)}
    assert gesture in seen
    if gesture != WAVE:  # Waving goes through the other ones
        assert seen == {gesture}


def still(**values):
    motion = SimpleNamespace(
        hands=[pygame.Vector2(hand) for hand in DOWN],
        arms_up=False,
        is_raised=lambda side: False,
        arms_wide=False,
        spread=0.0,
        energy=0.0,
        flapped=False,
        crouch=0.0,
        side=0.0,
        lean=0.0,
        movement=0.0,
    )
    vars(motion).update(values)
    return motion


def play_step(start, end, length=4):
    """A single move, 3 s later"""
    game = DanceGame(60)
    game._next = 1000.0
    game.steps = [Step(3 / SPB, ARMS_UP, length)]
    events = []
    for frame in range(round(6 / DT)):
        now = frame * DT
        motion = still(arms_up=start < now < end)
        events += [(name, now) for name, _ in game.update(DT, True, motion, now / SPB)]
    return events


@pytest.mark.parametrize("start, end", [(2.0, 2.8), (3.1, 3.3), (4.4, 4.8)])
def test_wide_window(start, end):
    events = play_step(start, end)
    assert [name for name, _ in events] == [HIT]
    assert events[0][1] > 2.9  # Never before the music


@pytest.mark.parametrize("start, end", [(1.0, 2.3), (5.0, 5.5)])
def test_miss(start, end):
    assert [name for name, _ in play_step(start, end)] == [MISS]


def test_moves_are_known_in_advance():
    game = DanceGame(60)
    seen = []
    while not game.finished:
        game.update(DT, True, still(), game.beat + DT / SPB)
        assert game.time < 66
        for step in game.steps:
            if step not in seen:
                seen.append(step)
                assert game.delay(step.beat) > 3
        assert all(game.delay(step.beat) < AHEAD + 18 * SPB for step in game.steps)
    lengths = [step.length for step in seen]
    assert lengths[:8] == [4] * 8 and lengths.count(2) >= 8


def test_chimes():
    notes, scale = (5, 7, 9, 0, 2), (5, 7, 9, 10, 0, 2, 4)
    for degree, chimes in CHIMES.items():
        chord = {scale[(degree - 1 + step) % 7] for step in (0, 2, 4)}
        assert {notes[chime] for chime in chimes} <= chord
    assert NUM_BEATS == BAR * len(CHORDS) == 96
    assert chime_at(0) == chime_at(NUM_BEATS) == CHIMES[1][0]


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return DanceScene(screen, body, short=short), body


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


@pytest.mark.parametrize("short", [True, False])
def test_autopilot(short):
    scene, body = create_scene(short)
    play(scene, body, 130)
    assert scene.finished and scene.won
    assert scene.game.misses == 0
    assert scene.game.hits > (22 if short else 45)
    assert len(scene.friends) == 6
    assert scene.duration - 3 < scene.play_time < scene.duration + 4


def test_motionless_player():
    scene, body = create_scene()
    play(scene, body, 75, autopilot=False)
    assert scene.finished and scene.won and scene.game.hits == 0
    assert len(scene.friends) == 6  # Everybody comes for the end


def test_jiggling_is_enough():
    """Without any real move, the party is livelier"""
    parties = []
    for amplitude in (0.0, 0.3):
        scene, body = create_scene()
        for frame in range(round(35 / DT)):
            shift = amplitude * (-1) ** (frame // 6)
            body.hands = tuple((x + shift, y - 0.3) for x, y in DOWN)
            body.step(DT)
            scene.update(DT)
        parties.append(scene.game.show)
    assert parties[1] > parties[0] + 0.25


@pytest.mark.parametrize("moment", [12, 53])
def test_player_leaves_and_comes_back(moment):
    scene, body = create_scene()
    play(scene, body, moment)
    play(scene, body, 9, visible=False)
    assert not scene.playing and not scene.over
    misses, hits = scene.game.misses, scene.game.hits
    assert all(step.state in (DONE, MISSED, WAITING) for step in scene.game.steps)
    play(scene, body, 60)
    assert scene.finished and scene.game.misses == misses and scene.game.hits > hits

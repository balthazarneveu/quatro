"""Notes on two lanes: one for each arm"""

import random

import pygame
import pytest

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.guitar import GuitarScene
from quatro.games.guitar_world import (
    AHEAD,
    BOTH,
    CAUGHT,
    CHIMES,
    CHORDS,
    HELD,
    HIT,
    HOLDING,
    LEVELS,
    MISS,
    MISSED,
    NUM_BEATS,
    TEMPO,
    TICK,
    WAITING,
    GuitarGame,
    Note,
    chime_at,
)

DT = 1 / 30
SPB = 60 / TEMPO


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def single(length=0, side=LEFT):
    """Only one note, 3 s later"""
    game = GuitarGame(60)
    game.ended = True
    game.notes = [Note(3 / SPB, side, length)]
    return game


def play_game(game, duration, raised, playing=True):
    """raised: function of the time, in seconds of music"""
    events = []
    for _ in range(round(duration / DT)):
        now = game.beat * SPB + DT
        events += game.update(DT, playing, raised(now), now / SPB)
    return [name for name, _ in events]


@pytest.mark.parametrize("delay", [-0.3, 0.0, 0.4])
def test_wide_window(delay):
    """The camera sees the gesture 0.2 s later"""
    seen = 3 + delay + 0.2
    game = single()
    events = play_game(game, 5, lambda t: (seen < t < seen + 0.3, False))
    assert events.count(HIT) == 1 and MISS not in events


@pytest.mark.parametrize("start, end", [(1.0, 2.5), (3.9, 4.5)])
def test_miss(start, end):
    game = single()
    events = play_game(game, 5, lambda t: (start < t < end, False))
    assert events.count(MISS) == 1 and HIT not in events


def test_arm_already_up():
    events = play_game(single(), 5, lambda t: (1 < t < 3.2, False))
    assert HIT in events


def test_wrong_arm():
    events = play_game(single(side=RIGHT), 5, lambda t: (2.9 < t < 3.4, False))
    assert HIT not in events


def test_long_note():
    game = single(length=3)
    events = play_game(game, 6, lambda t: (3 < t < 6, False))
    assert events.count(HIT) == events.count(HELD) == 1
    assert events.count(TICK) == 2
    game = single(length=3)
    events = play_game(game, 6, lambda t: (3 < t < 3.5, False))
    assert HELD not in events and MISS not in events


def test_patterns():
    """The arms have time to go down"""
    for level in LEVELS:
        for first in level:
            for second in level:
                steps = first + tuple((b + 8, s, n) for b, s, n in second)
                for side in BOTH:
                    notes = [(b, n) for b, sides, n in steps if side in sides]
                    for (beat, length), (following, _) in zip(notes, notes[1:]):
                        assert following - beat - length >= 2
                beats = [beat for beat, _, _ in steps]
                assert min(b - a for a, b in zip(beats, beats[1:])) >= 1


def test_chimes():
    notes = (5, 7, 9, 0, 2)  # F G A C D
    scale = (5, 7, 9, 10, 0, 2, 4)
    for degree, chimes in CHIMES.items():
        chord = {scale[(degree - 1 + step) % 7] for step in (0, 2, 4)}
        assert {notes[chime] for chime in chimes} <= chord
    assert NUM_BEATS == 4 * len(CHORDS) == 96
    assert chime_at(0) == chime_at(NUM_BEATS) == CHIMES[1][0]
    assert chime_at(24) in CHIMES[2] and chime_at(26) in CHIMES[5]


def test_notes_are_known_in_advance():
    game = GuitarGame(60)
    seen = set()
    for _ in range(round(50 / DT)):
        game.update(DT, True, (False, False), game.beat + DT / SPB)
        for note in game.notes:
            if id(note) not in seen and note.state == WAITING:
                seen.add(id(note))
                assert game.delay(note.beat) > AHEAD - 2.5
                assert note.beat == int(note.beat)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return GuitarScene(screen, body, short=short), body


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
    assert scene.game.hits > (25 if short else 55)
    assert scene.joined == 4 and scene.lit_lamps >= 16
    assert scene.duration - 2 < scene.play_time < scene.duration + 3


@pytest.mark.parametrize("hands", [DOWN, UP])
def test_motionless_player(hands):
    scene, body = create_scene()
    body.hands = hands
    play(scene, body, 75, autopilot=False)
    assert scene.finished and scene.won
    assert (scene.game.hits > 0) == (hands == UP)


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    hits = scene.game.hits
    play(scene, body, 8, visible=False)
    assert not scene.playing
    misses = scene.game.misses
    assert all(n.state in (MISSED, CAUGHT, WAITING, HOLDING) for n in scene.game.notes)
    play(scene, body, 12)
    assert scene.game.hits > hits + 2 and scene.game.misses == misses

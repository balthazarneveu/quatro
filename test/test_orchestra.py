"""The child conducts four sections, which stay together"""

import random

import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.orchestra import LAYERS, OrchestraScene
from quatro.games.orchestra_world import (
    ANNOUNCE,
    BRASS,
    CALLED,
    CHORD,
    CRASH,
    DRUMS,
    LOUD,
    OVATION,
    SOFT,
    STRINGS,
    TEND,
    WINDS,
    WOKEN,
    OrchestraGame,
    find_section,
    measure_strength,
)
from quatro.sound import sound
from quatro.sound.sound import get_playback, pause_all_sounds, start_music
from quatro.sound.stems import Stems

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


@pytest.mark.parametrize(
    "hand, section",
    [
        ((-1.6, 0.0), STRINGS),
        ((1.6, 0.0), WINDS),
        ((-0.7, -1.3), BRASS),
        ((0.9, -1.1), DRUMS),
        ((0.75, 1.2), None),  # Arms at rest
        ((0.2, 0.2), None),  # In front of the body
        (None, None),
    ],
)
def test_pointing(hand, section):
    assert find_section(hand) == section


def test_called_section_is_easier():
    hand = (-1.3, -0.3)
    assert find_section(hand) == STRINGS and find_section(hand, [BRASS]) == BRASS
    hand = (1.2, -0.7)
    assert find_section(hand) == DRUMS and find_section(hand, [WINDS]) == WINDS


def run(game, duration, **options):
    events = []
    for _ in range(round(duration / DT)):
        events += game.update(DT, True, **options)
    return events


def test_wake_up():
    game = OrchestraGame(60)
    events = run(game, 2)
    assert (CALLED, STRINGS) in events and game.gain(STRINGS) == 0
    events = run(game, 0.5, pointed=(STRINGS, None), strength=0.2)
    assert (WOKEN, STRINGS) in events
    assert game.gain(STRINGS) > 0.6 and game.gain(WINDS) == 0


def test_passing_hand_wakes_nobody():
    game = OrchestraGame(60)
    assert run(game, 0.15, pointed=(BRASS, None)) == []


def test_any_section_can_be_woken():
    game = OrchestraGame(60)
    assert (WOKEN, DRUMS) in run(game, 0.6, pointed=(None, DRUMS))


def test_size_of_the_gestures():
    calm = measure_strength((0.05, 0.05), ((-0.75, 1.2), (0.75, 1.2)))
    one = measure_strength((1.0, 0.0), ((-0.75, 0.0), (0.75, 1.2)))
    both = measure_strength((1.0, 1.0), ((-0.7, -1.3), (0.7, -1.3)))
    assert calm < 0.1 and one > 0.8 and both == 1
    game = OrchestraGame(60)
    run(game, 1, pointed=(STRINGS, None))
    run(game, 3)
    soft = game.gain(STRINGS)
    run(game, 0.6, strength=1.0)
    assert game.gain(STRINGS) > 3 * soft > 0


def test_silent_drums_do_not_crash():
    game = OrchestraGame(60)
    assert (CRASH, None) not in run(game, 1, stroke=True)
    run(game, 1, pointed=(None, DRUMS))
    assert run(game, 1, stroke=True).count((CRASH, None)) == 2


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return OrchestraScene(screen, body, short=short), body


def play(scene, body, duration, autopilot=True, visible=True):
    phases = []
    for frame in range(round(duration / DT)):
        if scene.finished:
            break
        body.visible = visible
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        phases.append(scene.game.phase)
        if frame % 15 == 0:
            scene.draw()
    return phases


@pytest.mark.parametrize("short", [True, False])
def test_autopilot(short):
    scene, body = create_scene(short)
    phases = play(scene, body, 130)
    assert scene.finished and scene.won
    assert {ANNOUNCE, SOFT, LOUD, TEND, OVATION} <= set(phases)
    assert scene.score > (16 if short else 30)
    assert scene.duration - 8 < scene.play_time < scene.duration + 4


@pytest.mark.parametrize("hands", [DOWN, UP, (None, None)])
def test_motionless_player(hands):
    """The musicians wake up alone, and the last chord is always heard"""
    scene, body = create_scene()
    body.hands = hands
    phases = play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won and OVATION in phases


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 12)
    play(scene, body, 6, visible=False)
    before = scene.play_time
    assert not scene.playing
    play(scene, body, 70)
    assert scene.play_time > before and scene.finished


# The real sound


@pytest.fixture
def mixer():
    pygame.mixer.quit()
    pygame.mixer.init(44100, -16, 2)
    sound._load_sound.cache_clear()
    yield
    sound.stop_all_sounds()
    sound._load_sound.cache_clear()
    pygame.mixer.quit()


def test_layers(mixer):
    lengths = {sound._load_sound(n).get_length() for n in ("music_orchestra", *LAYERS)}
    assert len(lengths) == 1  # Together, loop after loop
    base = start_music("music_orchestra")
    stems = Stems("music_orchestra", LAYERS)
    for _ in range(60):
        stems.update(DT, 0.5, (0.0, 0.4, 0.8, 0.0))
    assert len(stems.channels) == 4 and pygame.mixer.get_num_channels() >= 20
    playback = get_playback("music_orchestra")
    assert playback.channel is base  # Still known by the MusicPlayer
    assert [round(c.get_volume(), 1) for c in stems.channels] == [0.0, 0.4, 0.8, 0.0]
    pause_all_sounds(True)
    pause_all_sounds(False)
    assert all(channel.get_busy() for channel in stems.channels)
    channels = list(stems.channels)
    sound.release_music(base)  # The world is being left
    stems.update(DT, 0.5, (1.0,) * 4)
    assert stems.channels == [] and stems.released
    pygame.time.wait(700)
    assert not any(channel.get_busy() for channel in channels)


def test_without_sound(mixer):
    stems = Stems("music_orchestra", LAYERS)
    stems.update(DT, 1.0, (1.0,) * 4)
    assert stems.channels == []


def test_last_chord():
    game = OrchestraGame(60)
    events = []
    while not game.finished:
        events += game.update(DT, True, (), 0.0)
        assert game.time < 75
    assert events.count((CHORD, None)) == 1

"""Dance with the music, and freeze when it stops. Also: interrupting a music"""

import math
import random
import time

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.statue import StatueScene
from quatro.games.statue_world import (
    COUNTED,
    DANCE,
    FINALE,
    FREEZE,
    GO_ON,
    MAX_DANCE,
    MAX_FREEZE,
    MIN_DANCE,
    MIN_FREEZE,
    MOVED,
    NUM_COUNTS,
    REWARDED,
    STOPPED,
    STYLED,
    TEMPO,
    StatueGame,
    create_rounds,
)
from quatro.sound import sound
from quatro.sound.music import MusicPlayer
from quatro.sound.music_clock import MusicClock

DT = 1 / 30
MUSIC = "music_portal"  # Any other one


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def play_game(game, duration, movement, playing=True, running=0.0, style=0):
    """movement: function of the phase"""
    events = []
    for _ in range(round(duration / DT)):
        game.beat_time = getattr(game, "beat_time", 0.0) + DT
        beat = game.beat_time * TEMPO / 60
        now = movement(game.phase)
        new = game.update(DT, playing, now, beat, running, style)
        events += [name for name, _ in new]
    return events


def good(phase):
    return 0.1 if phase == FREEZE else 2.0


@pytest.mark.parametrize("duration", [60, 110])
def test_rounds(duration):
    for _ in range(20):
        rounds = create_rounds(duration)
        assert len(rounds) == (6 if duration == 60 else 12)
        assert all(MIN_DANCE <= dance <= MAX_DANCE for dance, _ in rounds)
        assert all(MIN_FREEZE <= freeze <= MAX_FREEZE for _, freeze in rounds)


@pytest.mark.parametrize("duration", [60, 110])
def test_good_player(duration):
    game = StatueGame(duration)
    events = play_game(game, duration + 4, good)
    assert game.finished and game.position > 0.98
    assert events.count(STOPPED) == events.count(REWARDED) == game.round
    assert events.count(COUNTED) == NUM_COUNTS * game.round
    assert MOVED not in events and STYLED not in events


def get_duration(**options):
    random.seed(1)
    game = StatueGame(110)
    duration = 0.0
    events = []
    while not game.finished:
        events += play_game(game, DT, good, **options)
        duration += DT
    return duration, events


def test_running_is_faster():
    dancing, _ = get_duration()
    running, _ = get_duration(running=1.0)
    assert 40 < running < 0.7 * dancing


def test_cool_poses():
    """Leap forward, without any change for those who rest"""
    dancing, events = get_duration()
    cool, cool_events = get_duration(style=2)
    assert STYLED not in events
    assert cool_events.count(STYLED) == cool_events.count(REWARDED)
    assert cool < 0.9 * dancing


def test_player_who_never_stops():
    """Seen once in each round, and easier each time"""
    game = StatueGame(60)
    tolerance = game.tolerance
    events = play_game(game, 64, lambda phase: 5.0)
    assert game.finished and game.position > 0.98
    assert events.count(MOVED) == game.num_rounds and REWARDED not in events
    assert game.tolerance > tolerance + 1


def test_time_to_stop():
    """A late reaction and a noisy pose are accepted"""
    game = StatueGame(60)

    def noisy(phase):
        if phase != FREEZE:
            return 2.0
        late = game.phase_time < 0.9
        return 3.0 if late or random.random() < 0.15 else 0.5

    events = play_game(game, 64, noisy)
    assert MOVED not in events and events.count(REWARDED) == game.num_rounds


def test_nobody_in_front_of_the_camera():
    game = StatueGame(60)
    while game.phase != FREEZE:
        play_game(game, DT, good)
    assert game.silent
    assert play_game(game, DT, good, playing=False) == [GO_ON]
    assert not game.silent and game.phase == DANCE


# The scene


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return StatueScene(screen, body, short=short), body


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
    assert scene.game.statues == scene.game.round >= 2
    assert 0.35 * scene.duration < scene.play_time < 0.8 * scene.duration
    assert not scene.clock.held


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 75, autopilot=False)
    assert scene.finished and scene.won and scene.game.phase == FINALE


def test_restless_player():
    """Dances all the time: nothing serious"""
    scene, body = create_scene()
    for frame in range(round(75 / DT)):
        swing = math.sin(9 * frame * DT)
        body.hands = ((-1.2, -0.3 + swing), (1.2, -0.3 - swing))
        body.step(DT)
        scene.update(DT)
        if frame % 30 == 0:
            scene.draw()
    assert scene.finished and scene.won and scene.game.statues == 0


def test_player_leaves_during_the_silence():
    scene, body = create_scene()
    while scene.game.phase != FREEZE:
        play(scene, body, DT)
    play(scene, body, 4, visible=False)
    assert not scene.clock.held and not scene.playing
    play(scene, body, 3)
    assert scene.playing


# The music really stops


@pytest.fixture
def mixer(monkeypatch):
    pygame.mixer.quit()
    pygame.init()
    pygame.mixer.init()
    sound._load_sound.cache_clear()
    monkeypatch.setattr(sound, "mute", False)
    yield
    sound.stop_all_sounds()
    sound._load_sound.cache_clear()


def run(clock, duration):
    end = time.perf_counter() + duration
    while time.perf_counter() < end:
        time.sleep(0.01)
        clock.update(0.01)


@pytest.mark.parametrize("adventure", [True, False])
def test_music_stops_and_goes_on(mixer, adventure):
    player = MusicPlayer()
    if adventure:
        player.play(MUSIC, fade=0)
    else:
        sound.play_sound(MUSIC, loop=-1)
    clock = MusicClock(MUSIC, 120, 32)
    playback = sound.get_playback(MUSIC)
    run(clock, 0.3)
    assert clock.time == pytest.approx(playback.position, abs=0.05)
    clock.hold(True)
    run(clock, 0.25)
    position = playback.position
    run(clock, 0.2)
    assert playback.position == position == clock.time
    sound.pause_all_sounds(True)  # By the user, then the music is still held
    sound.pause_all_sounds(False)
    assert playback.position == position
    clock.hold(False)
    run(clock, 0.25)
    assert position + 0.1 < playback.position < position + 0.3
    assert playback.channel.get_volume() == 1.0


def test_held_music_can_fade_out(mixer):
    """Otherwise its channel would be lost"""
    player = MusicPlayer()
    player.play(MUSIC, fade=0)
    clock = MusicClock(MUSIC, 120, 32)
    channel = player.channel
    clock.hold(True)
    run(clock, 0.2)
    player.stop(fade=50)
    time.sleep(0.4)
    assert not channel.get_busy() and sound.get_playback(MUSIC) is None
    run(clock, 0.1)  # The scene is still there during the transition


def test_slow_frames(mixer):
    sound.play_sound(MUSIC, loop=-1)
    clock = MusicClock(MUSIC, 120, 32)
    clock.update(0.01)
    time.sleep(0.4)
    clock.update(0.05)  # As in play_scene
    assert clock.time == pytest.approx(sound.get_playback(MUSIC).position, abs=0.03)


def test_simulated_time(mixer):
    """Much faster than the music"""
    sound.play_sound(MUSIC, loop=-1)
    clock = MusicClock(MUSIC, 120, 32)
    for _ in range(300):
        clock.update(DT)
    assert clock.time > 8

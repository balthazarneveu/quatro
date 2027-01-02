"""Musics and sound effects: created by script/create_music.py and script/create_sounds.py"""

import numpy as np
import pygame
import pytest

from quatro.games.worlds import WORLDS
from quatro.sound.assets.sound_assets import EFFECTS, MUSICS, PATH, SOUNDS

RATE = 44100
LONG_EFFECTS = {"magic": 1.6, "portal": 2.6}  # seconds
QUIET_MUSIC = "music_fireflies"


@pytest.fixture(scope="module", autouse=True)
def mixer():
    pygame.mixer.quit()
    pygame.mixer.init(RATE, -16, 2)
    yield
    pygame.mixer.quit()


def load(name: str) -> np.ndarray:
    """From -1 to 1, one column for each side"""
    sound = pygame.mixer.Sound(SOUNDS[name][PATH])
    return pygame.sndarray.array(sound).astype(np.float32) / 32768


def decibels(signal: np.ndarray) -> float:
    return 10 * np.log10((signal**2).mean() + 1e-12)


@pytest.mark.parametrize("name", SOUNDS)
def test_file_exists(name):
    assert SOUNDS[name][PATH].stat().st_size > 1000


@pytest.mark.parametrize("name", EFFECTS)
def test_effect(name):
    signal = load(name)
    assert 0.1 < len(signal) / RATE <= LONG_EFFECTS.get(name, 0.8) + 0.01
    assert 0.3 < np.abs(signal).max() < 0.9
    assert -27 < decibels(signal) < -14
    # No click at the beginning nor at the end
    assert np.abs(signal[:20]).max() < 0.06 and np.abs(signal[-20:]).max() < 0.06


@pytest.mark.parametrize("name", MUSICS)
def test_music(name):
    signal = load(name)
    low, high = (12, 18) if name == "music_portal" else (40, 70)
    assert low < len(signal) / RATE < high
    assert SOUNDS[name][PATH].stat().st_size < 700 * 1024
    assert np.abs(signal).max() < 0.89  # -1 dBFS
    expected = -25 if name == QUIET_MUSIC else -21
    assert abs(decibels(signal) - expected) < 2
    seconds = signal[: len(signal) // RATE * RATE].reshape(-1, RATE, 2)
    assert min(decibels(second) for second in seconds) > expected - 15
    # Played again and again: the last sample is followed by the first one
    jump = np.abs(signal[0] - signal[-1]).max()
    assert jump < 1.5 * np.quantile(np.abs(np.diff(signal, axis=0)), 0.999)
    size = RATE // 20
    assert min(decibels(signal[:size]), decibels(signal[-size:])) > expected - 20


@pytest.mark.parametrize("name", WORLDS)
def test_sounds_of_the_worlds(name):
    """A missing one would close the world as soon as it opens"""
    scene = WORLDS[name].load_class()
    for sound in (scene.MUSIC, *getattr(scene, "SOUNDS", ())):
        assert SOUNDS[sound][PATH].exists()

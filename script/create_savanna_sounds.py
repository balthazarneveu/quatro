"""Synthesize the sounds of the savanna: roars, gallop on the earth and warm rain."""

import numpy as np
from create_sounds import RATE, delayed, drop, noise, rise, save, sweep, times

rng = np.random.default_rng(4)


def wander(duration: float, speed: float) -> np.ndarray:
    """Smooth random curve, from -1 to 1. speed: changes per second"""
    count = int(duration * speed) + 3
    t = times(duration) * speed
    return np.interp(t, range(count), rng.uniform(-1, 1, count))


def growl(duration: float, pitches, openings, roughness: float) -> np.ndarray:
    """Voice of the lion.

    Args:
        pitches: in Hz, from the beginning to the end
        openings: of the mouth, 0 to 1: the sound is brighter
        roughness: slow beats in the throat
    """
    t = times(duration)
    places = np.linspace(0, duration, len(pitches))
    pitch = np.interp(t, places, pitches) * (1 + 0.035 * wander(duration, 22))
    opening = np.interp(t, np.linspace(0, duration, len(openings)), openings)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    first, second = 260 + 380 * opening, 700 + 650 * opening
    signal = np.zeros_like(t)
    for n in range(1, 24):
        frequency = n * pitch
        level = 1 / (1 + ((frequency - first) / 170) ** 2)
        level += 0.4 * opening / (1 + ((frequency - second) / 260) ** 2)
        level += 0.5 * (n == 1)
        signal += level * np.sin(n * phase + 0.4 * n * n)
    beats = 0.5 + 0.5 * np.sin(phase / 3 + 1.5 * wander(duration, 9))
    signal *= 1 - roughness * beats
    breath = noise(duration, 180, 900) + 0.5 * opening * noise(duration, 700, 1900)
    return signal + 1.1 * breath * (0.5 + 0.5 * opening) * (1 - 0.6 * roughness * beats)


def create_roar() -> np.ndarray:
    """Powerful but warm: it swells slowly, then goes away over the plain"""
    duration = 3.0
    t = times(duration)
    voice = growl(
        duration,
        (78, 104, 128, 122, 108, 92, 76, 66),
        (0.1, 0.6, 1, 0.95, 0.7, 0.4, 0.1),
        0.55,
    )
    voice *= rise(t, 0.32) * np.clip((2.35 - t) / 1.3, 0, 1) ** 1.2
    chest = (
        sweep(duration, 62, 44) * rise(t, 0.3) * np.exp(-np.maximum(t - 0.8, 0) * 1.6)
    )
    signal = voice / np.abs(voice).max() + 0.35 * chest
    return signal + 0.22 * delayed(signal, 0.31) + 0.1 * delayed(signal, 0.58)


def create_growl() -> np.ndarray:
    """Short answer of a young lion"""
    t = times(0.78)
    voice = growl(0.78, (110, 150, 138, 96), (0.2, 0.9, 0.7, 0.1), 0.45)
    return voice * rise(t, 0.09) * np.clip((0.78 - t) / 0.45, 0, 1)


def create_gallop() -> np.ndarray:
    """Four soft paws on the earth"""
    signal = np.zeros(int(0.46 * RATE))
    for start, pitch, level in (
        (0, 92, 0.7),
        (0.07, 84, 1),
        (0.21, 104, 0.65),
        (0.28, 90, 0.9),
    ):
        t = times(0.16)
        thud = sweep(0.16, 1.5 * pitch, 0.7 * pitch) * np.exp(-t * 30)
        thud += 0.3 * noise(0.16, 250, 1500) * np.exp(-t * 55)
        thud *= rise(t, 0.006) * np.linspace(1, 0, len(t))
        first = int(start * RATE)
        signal[first : first + len(t)] += level * thud
    return signal


def create_rain() -> np.ndarray:
    """A shower which comes and goes, with drops on the leaves"""
    duration = 4.6
    t = times(duration)
    signal = 0.5 * noise(duration, 900, 6500) + 0.35 * noise(duration, 300, 1200)
    signal *= 1 + 0.2 * wander(duration, 5)
    for start in rng.uniform(0.4, duration - 0.7, 80):
        pitch = rng.uniform(500, 1500)
        drip = drop(pitch, 1.8 * pitch, 0.05, 0.08) * rng.uniform(0.1, 0.5)
        first = int(start * RATE)
        signal[first : first + len(drip)] += drip
    return signal * rise(t, 0.9) * np.clip((duration - t) / 1.6, 0, 1) ** 1.3


if __name__ == "__main__":
    save("lion_roar", create_roar(), 0.72)
    save("lion_growl", create_growl(), 0.5)
    save("gallop", create_gallop(), 0.5)
    save("warm_rain", create_rain(), 0.34)

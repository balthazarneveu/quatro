"""Synthesize the song of the rooster: cock-a-doodle-doo."""

import numpy as np
from create_sounds import RATE, delayed, noise, save, times

DURATION = 1.75
# Time (s), pitch (Hz), strength, opening of the beak
SONG = (
    (0.00, 430, 0.0, 0.2),
    (0.04, 560, 0.8, 0.6),
    (0.15, 600, 0.7, 0.5),
    (0.19, 560, 0.0, 0.2),
    (0.24, 700, 0.0, 0.3),
    (0.28, 800, 0.85, 0.7),
    (0.37, 790, 0.7, 0.6),
    (0.41, 760, 0.1, 0.3),
    (0.46, 860, 0.9, 0.8),
    (0.56, 880, 0.75, 0.7),
    (0.60, 850, 0.12, 0.3),
    (0.68, 980, 1.0, 1.0),
    (0.95, 1010, 1.0, 1.0),
    (1.25, 900, 0.85, 0.8),
    (1.50, 700, 0.5, 0.5),
    (1.68, 520, 0.0, 0.2),
    (DURATION, 480, 0.0, 0.1),
)


def create_crow() -> np.ndarray:
    t = times(DURATION)
    moments, pitches, levels, openings = np.array(SONG).T
    pitch = np.interp(t, moments, pitches)
    tremble = np.clip((t - 0.75) / 0.3, 0, 1)
    pitch *= 1 + 0.018 * tremble * np.sin(2 * np.pi * 11 * t)
    level, opening = (np.interp(t, moments, v) for v in (levels, openings))
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    signal = np.zeros_like(t)
    first, second = 900 + 500 * opening, 2100 + 500 * opening
    for n in range(1, 9):  # Throat of a bird
        frequency = n * pitch
        part = 0.25 * (n == 1) + 1 / (1 + ((frequency - first) / 420) ** 2)
        part += 0.55 * opening / (1 + ((frequency - second) / 500) ** 2)
        signal += part * np.sin(n * phase + 0.3 * n * n)
    rasp = 1 - 0.16 * (1 + np.sin(2 * np.pi * 70 * t))
    signal = signal * rasp + 0.16 * noise(DURATION, 900, 3600)
    signal *= level
    # The farm answers
    return signal + 0.16 * delayed(signal, 0.19) + 0.08 * delayed(signal, 0.37)


if __name__ == "__main__":
    save("crow", create_crow(), 0.5)

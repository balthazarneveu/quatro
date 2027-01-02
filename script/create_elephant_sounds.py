"""Synthesize the voice of the elephant."""

import numpy as np
from create_sounds import RATE, delayed, noise, rise, save, times

rng = np.random.default_rng(7)


def create_trumpet() -> np.ndarray:
    """Goes up, trembles, then falls: bright like brass, but cheerful"""
    duration = 1.5
    t = times(duration)
    pitch = np.interp(t, (0, 0.13, 0.3, 0.8, 1.1, 1.5), (250, 400, 560, 600, 470, 300))
    shake = np.interp(t, (0, 0.3, 0.6, 1.5), (0, 0.01, 0.035, 0.05))
    wobble = np.sin(2 * np.pi * 17 * t) + 0.5 * np.sin(2 * np.pi * 7.3 * t)
    pitch = pitch * (1 + shake * wobble)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    opening = np.interp(t, (0, 0.25, 0.9, 1.5), (0.1, 1, 0.8, 0.15))
    signal = np.zeros_like(t)
    for n in range(1, 13):
        level = 1 / (1 + ((n * pitch - 1150) / (350 + 500 * opening)) ** 2)
        level += 0.5 * (n == 1)
        signal += level * np.sin(n * phase + 0.3 * n * n)
    rough = 1 - 0.22 * (0.5 + 0.5 * np.sin(phase / 4))
    signal = signal * rough + 0.25 * opening * noise(duration, 900, 3200)
    signal *= rise(t, 0.05) * np.clip((duration - t) / 0.55, 0, 1) ** 1.2
    return signal + 0.2 * delayed(signal, 0.19) + 0.1 * delayed(signal, 0.37)


if __name__ == "__main__":
    save("trumpet", create_trumpet(), 0.5)

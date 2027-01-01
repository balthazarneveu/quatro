"""Synthesize the sound effects: countdown, fruit slicing game, little train."""

import wave
from pathlib import Path

import numpy as np

RATE = 44100
FOLDER = Path(__file__).parent.parent / "assets" / "sounds"
rng = np.random.default_rng(0)


def times(duration):
    return np.arange(int(duration * RATE)) / RATE


def noise(duration, low, high):
    """Noise between 2 frequencies"""
    size = int(duration * RATE)
    spectrum = np.fft.rfft(rng.normal(size=size))
    frequencies = np.fft.rfftfreq(size, 1 / RATE)
    spectrum[(frequencies < low) | (frequencies > high)] = 0
    signal = np.fft.irfft(spectrum, size)
    return signal / np.abs(signal).max()


def sweep(duration, start, end):
    t = times(duration)
    frequency = start * (end / start) ** (t / duration)
    return np.sin(2 * np.pi * np.cumsum(frequency) / RATE)


def save(name, signal, volume):
    signal = signal / np.abs(signal).max() * volume
    signal[-400:] *= np.linspace(1, 0, 400)
    with wave.open(str(FOLDER / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((signal * 32767).astype("<i2").tobytes())


def create_slice(pitch):
    """Short whistle of the blade, then something wet"""
    t = times(0.32)
    blade = noise(0.32, 2500 * pitch, 9000) * np.exp(-(((t - 0.035) / 0.022) ** 2))
    wet = noise(0.32, 250, 1500 * pitch) * np.exp(-np.maximum(t - 0.05, 0) * 20)
    wet *= (t > 0.04) * (0.6 + 0.4 * np.sin(2 * np.pi * 38 * pitch * t))
    drop = sweep(0.32, 220 * pitch, 620 * pitch) * np.exp(-(((t - 0.13) / 0.03) ** 2))
    return 0.55 * blade + wet + 0.35 * drop


def create_combo():
    t = times(0.6)
    signal = np.zeros_like(t)
    for index, note in enumerate((784, 988, 1175, 1568)):
        delay = t - index * 0.065
        tone = np.sin(2 * np.pi * note * delay) + 0.3 * np.sin(4 * np.pi * note * delay)
        signal += (delay > 0) * tone * np.exp(-np.maximum(delay, 0) * 9)
    return signal


def create_explosion():
    """Soft: this is for children"""
    t = times(0.7)
    return noise(0.7, 40, 700) * np.exp(-t * 7) + sweep(0.7, 150, 45) * np.exp(-t * 6)


def create_whistle():
    """Choo choo!"""
    t = times(0.9)
    signal = sum(np.sin(2 * np.pi * note * t) for note in (622, 740, 932))
    signal += 0.5 * noise(0.9, 600, 3000)
    short, long = (t < 0.22), (t > 0.3)
    envelope = short * np.minimum(t / 0.03, 1) * np.minimum((0.22 - t) / 0.05, 1)
    envelope += long * np.minimum((t - 0.3) / 0.03, 1) * np.minimum((0.9 - t) / 0.3, 1)
    return signal * envelope


def create_bell(duration, notes, decay):
    """Soft xylophone"""
    t = times(duration)
    signal = np.zeros_like(t)
    for note in notes:
        signal += np.sin(2 * np.pi * note * t) * np.exp(-t * decay)
        signal += 0.25 * np.sin(8 * np.pi * note * t) * np.exp(-t * decay * 4)
    return signal * np.minimum(t / 0.004, 1)


if __name__ == "__main__":
    for index, pitch in enumerate((0.85, 1.0, 1.2)):
        save(f"slice_{index}", create_slice(pitch), 0.7)
    save("combo", create_combo(), 0.45)
    save("explosion", create_explosion(), 0.7)
    save("whistle", create_whistle(), 0.4)
    save("count", create_bell(0.4, (523,), 9), 0.5)
    save("count_go", create_bell(1.0, (1047, 1319, 1568), 4), 0.5)

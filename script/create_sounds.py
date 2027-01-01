"""Synthesize the sound effects: countdown, fruit slicing game, little train, adventure.

The notes belong to F major, like the musics of script/create_music.py.
"""

import wave
from pathlib import Path

import numpy as np

RATE = 44100
FOLDER = Path(__file__).parent.parent / "assets" / "sounds"
rng = np.random.default_rng(0)
# Pentatonic scale of F major, from F5: always in tune with the musics
F5, G5, A5, C6, D6, F6 = 698.5, 784.0, 880.0, 1046.5, 1174.7, 1396.9
C5 = C6 / 2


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


def create_explosion():
    """Soft: this is for children"""
    t = times(0.7)
    return noise(0.7, 40, 700) * np.exp(-t * 7) + sweep(0.7, 150, 45) * np.exp(-t * 6)


def create_whistle():
    """Choo choo!"""
    t = times(0.9)
    signal = sum(np.sin(2 * np.pi * note * t) for note in (C5, F5, A5))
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


def rise(t, duration):
    """Soft attack"""
    return np.sin(np.pi / 2 * np.minimum(np.maximum(t, 0) / duration, 1)) ** 2


def add_notes(duration, notes, interval, decay):
    """Little bells, one after the other"""
    size = int(duration * RATE)
    signal = np.zeros(size)
    for index, note in enumerate(notes):
        start = int(index * interval * RATE)
        late = np.arange(size - start) / RATE
        tone = np.sin(2 * np.pi * note * late)
        tone += 0.22 * np.sin(4 * np.pi * note * late) * np.exp(-late * decay)
        tone += 0.1 * np.sin(8 * np.pi * note * late) * np.exp(-late * 4 * decay)
        signal[start:] += tone * np.exp(-late * decay) * rise(late, 0.005)
    return signal


def moving_wind(duration, pitches, peak):
    """Noise whose pitch moves from one frequency to the next, loudest at `peak` seconds"""
    t = times(duration)
    signal = np.zeros_like(t)
    width = duration / len(pitches)
    for index, pitch in enumerate(pitches):
        center = (index + 0.5) * width
        band = noise(duration, pitch / 1.35, pitch * 1.35)
        signal += band * np.exp(-(((t - center) / width) ** 2))
    shape = np.where(t < peak, t / peak, (duration - t) / (duration - peak))
    return signal * np.sin(np.pi / 2 * np.clip(shape, 0, 1)) ** 2


def drop(start, end, duration, size):
    """Bubble: the pitch rises quickly. size: of the whole sound, in seconds"""
    signal = np.zeros(int(size * RATE))
    t = times(duration)
    tone = sweep(duration, start, end) * rise(t, 0.006) * np.exp(-t * 3.5 / duration)
    signal[: len(t)] = tone * np.linspace(1, 0, len(t)) ** 0.5
    return signal


def delayed(signal, delay):
    start = int(delay * RATE)
    return np.concatenate([np.zeros(start), signal[: len(signal) - start]])


def create_sparkle():
    return add_notes(0.6, (C6, F6, 1.26 * F6), 0.05, 8)


def create_magic():
    """Harp going up, then a chord which shines"""
    scale = (F5, G5, A5, C6, D6)
    notes = [note / 2 for note in scale] + list(scale) + [F6]
    signal = add_notes(1.5, notes, 0.055, 3.5)
    chord = delayed(add_notes(1.5, (C6, F6, 1.26 * F6), 0.02, 3), 0.6)
    t = times(1.5)
    return (signal + 0.7 * chord) * (1 + 0.15 * np.sin(2 * np.pi * 7 * t))


def create_portal():
    """A door to another world: breath of wind, and a chord which swells"""
    t = times(2.5)
    wind = moving_wind(2.5, (250, 380, 560, 800, 1100, 1400, 1100, 800), 1.5)
    chord = np.zeros_like(t)
    for note in (F5 / 4, F5 / 2, A5 / 2, C5, F5, C6):
        for detune in (0.997, 1.003):
            chord += np.sin(2 * np.pi * note * detune * t) * (300 / (300 + note))
    swell = np.where(t < 1.5, rise(t, 1.5), np.exp(-(np.maximum(t - 1.5, 0)) * 3))
    notes = [note / 2 for note in (F5, A5, C6)] + [F5, A5, C6, D6, F6]
    stars = delayed(add_notes(2.5, notes, 0.13, 4), 0.4)
    return 0.45 * wind + 0.16 * chord * swell + 0.4 * stars


def create_bump():
    """Cushion"""
    t = times(0.35)
    thud = sweep(0.35, 210, 88) * np.exp(-t * 13) * rise(t, 0.006)
    return thud + 0.2 * noise(0.35, 150, 900) * np.exp(-t * 35) * rise(t, 0.004)


def create_boing():
    """Spring"""
    t = times(0.7)
    pitch = (
        233 * (1 + 0.5 * t) * (1 + 0.3 * np.exp(-t * 4) * np.sin(2 * np.pi * 8.5 * t))
    )
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    signal = np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase)
    return signal * np.exp(-t * 4.5) * rise(t, 0.01)


def create_land():
    t = times(0.4)
    thud = sweep(0.4, 150, 65) * np.exp(-t * 14) * rise(t, 0.006)
    grass = noise(0.4, 500, 2600) * np.exp(-t * 18) * rise(t, 0.015)
    return thud + 0.35 * grass


def create_flap():
    """Big soft wings"""
    t = times(0.4)
    down = noise(0.4, 130, 1000) * np.exp(-(((t - 0.11) / 0.05) ** 2))
    up = noise(0.4, 250, 1500) * np.exp(-(((t - 0.27) / 0.045) ** 2))
    return down + 0.45 * up


def create_bubble():
    blips = ((320, 700, 0), (420, 950, 0.1), (560, 1250, 0.18))
    return sum(
        delayed(drop(low, high, 0.13, 0.42), delay) for low, high, delay in blips
    )


def create_pop():
    t = times(0.18)
    return drop(430, 1250, 0.11, 0.18) + 0.2 * noise(0.18, 700, 3000) * np.exp(-t * 90)


def create_splash():
    t = times(0.8)
    water = noise(0.8, 350, 3800) * np.exp(-t * 7) * rise(t, 0.025)
    low = noise(0.8, 120, 500) * np.exp(-t * 11) * rise(t, 0.02)
    drops = ((500, 1100, 0.2), (700, 1500, 0.31), (420, 900, 0.42), (800, 1600, 0.5))
    drips = sum(delayed(drop(a, b, 0.1, 0.8), delay) for a, b, delay in drops)
    return water + 0.7 * low + 0.28 * drips


def create_hoof():
    """Clop! Half a coconut"""
    t = times(0.2)
    signal = np.sin(2 * np.pi * 520 * t) * np.exp(-t * 38)
    signal += 0.5 * np.sin(2 * np.pi * 905 * t) * np.exp(-t * 60)
    signal += 0.3 * noise(0.2, 300, 1800) * np.exp(-t * 90)
    return signal * rise(t, 0.003)


def create_snow():
    """Footstep: many little cracks"""
    t = times(0.35)
    cracks = np.zeros_like(t)
    for start in np.sort(rng.uniform(0.0, 0.2, 26)):
        late = np.maximum(t - start, 0)
        cracks += (late > 0) * np.exp(-late * 160) * rng.uniform(0.3, 1)
    return noise(0.35, 700, 3600) * cracks * rise(t, 0.02) * np.exp(-t * 6)


def create_croak():
    """Rib-bit"""
    signal = np.zeros(int(0.5 * RATE))
    for start, duration, pitch in ((0.0, 0.16, 175), (0.2, 0.24, 233)):
        t = times(duration)
        beats = 0.5 + 0.5 * np.sin(2 * np.pi * 42 * t - np.pi / 2)
        voice = sum(
            np.sin(2 * np.pi * n * pitch * (1 + 0.3 * t) * t)
            / (1 + ((n * pitch - 750) / 350) ** 2)
            for n in range(1, 12)
        )
        shape = np.sin(np.pi * t / duration) ** 0.7
        begin = int(start * RATE)
        signal[begin : begin + len(t)] += voice * beats * shape
    return signal


def create_engine():
    """Vroom! A small and friendly motorbike"""
    t = times(0.75)
    pitch = 62 + 62 * np.sin(np.pi / 2 * np.minimum(t / 0.5, 1)) ** 2
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    signal = sum(np.sin(n * phase) / (1 + (n * 90 / 380) ** 2) for n in range(1, 14))
    signal *= 1 + 0.35 * np.sin(phase / 2)
    return signal * rise(t, 0.06) * np.clip((0.75 - t) / 0.3, 0, 1)


if __name__ == "__main__":
    for index, pitch in enumerate((0.85, 1.0, 1.2)):
        save(f"slice_{index}", create_slice(pitch), 0.7)
    save("combo", add_notes(0.6, (F5, A5, C6, F6), 0.065, 9), 0.45)
    save("explosion", create_explosion(), 0.7)
    save("whistle", create_whistle(), 0.4)
    save("count", create_bell(0.4, (C5,), 9), 0.5)
    save("count_go", create_bell(1.0, (F5, A5, C6), 4), 0.5)
    for index, note in enumerate((F5, G5, A5, C6, D6)):
        save(f"chime_{index}", add_notes(0.75, (note,), 0, 6), 0.35)
    save("sparkle", create_sparkle(), 0.4)
    save("magic", create_magic(), 0.5)
    save("portal", create_portal(), 0.55)
    save("bump", create_bump(), 0.6)
    save("whoosh", moving_wind(0.5, (350, 600, 1000, 1500, 1000), 0.22), 0.5)
    save("boing", create_boing(), 0.45)
    save("land", create_land(), 0.6)
    save("flap", create_flap(), 0.5)
    save("bubble", create_bubble(), 0.4)
    save("pop", create_pop(), 0.5)
    save("splash", create_splash(), 0.6)
    save("hoof", create_hoof(), 0.75)
    save("snow", create_snow(), 0.7)
    save("croak", create_croak(), 0.7)
    save("engine", create_engine(), 0.45)

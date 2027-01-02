"""Compose and synthesize the musics of the adventure.

python script/create_music.py           # all of them
python script/create_music.py moto      # a single one

The same theme (THEME) comes back in all the worlds, with other instruments, rhythms and
modes. Everything is close to F major, like the sound effects of script/create_sounds.py:
the musics can be mixed during the transitions, and the chimes are always in tune.

Each piece is a seamless loop: all the computations are circular. The end of the notes and
the reverb of the last bar are heard at the beginning of the first one.
"""

import argparse
import subprocess
import time
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, List, Sequence, Tuple, Union

import numpy as np

RATE = 44100
FOLDER = Path(__file__).parent.parent / "assets" / "sounds" / "music"
LOUDNESS = -21.0  # dBFS, weighted like the ear does
PEAK = 0.84  # -1.5 dBFS
QUALITY = "3"

MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
LYDIAN, MIXOLYDIAN = (0, 2, 4, 6, 7, 9, 11), (0, 2, 4, 5, 7, 9, 10)
F, C, D, B_FLAT = 65, 60, 62, 58  # MIDI notes

# ------------------------------ the theme ------------------------------
# Degrees of the scale for each bar: 1 = tonic, 8 = one octave higher, -2 = low fifth (0 = 7)
THEME = ((1, 5, 6, 5), (3, 2, 3, 5), (6, 8, 7, 6), (5,))  # Question
THEME += ((1, 5, 6, 5), (3, 2, 3, 1), (4, 3, 2, -2), (1,))  # Answer
# Lower voice, played together with the theme
SECOND = ((-2, 3, 1, 3), (1, -1, 1, 3), (4, 6, 5, 4), (2,))
SECOND += ((-2, 3, 1, 3), (1, -1, 1, -1), (2, 1, 0, 0), (3,))
BRIDGE = ((4, 6, 8, 6), (5, 3, 5), (2, 4, 6, 4), (3, 1, 3))
BRIDGE += ((4, 6, 8, 9), (10, 9, 8, 5), (6, 8, 6, 4), (5,))
Chord = Union[int, Tuple[int, int]]  # Degree of the root. Two chords in the same bar
THEME_CHORDS: Sequence[Chord] = (1, 6, 4, 5, 1, 6, (2, 5), 1)
BRIDGE_CHORDS: Sequence[Chord] = (4, 1, 2, 6, 4, 1, 2, 5)

# Durations of 4, 3 and 1 notes in a bar, in beats
Rhythm = Dict[int, Tuple[float, ...]]
STRAIGHT: Rhythm = {4: (1, 1.5, 0.5, 1), 3: (1.5, 0.5, 2), 1: (3,)}
BOUNCY: Rhythm = {4: (1, 1, 1, 1), 3: (1, 1, 2), 1: (2,)}
SYNCOPATED: Rhythm = {4: (1.5, 1, 1, 0.5), 3: (1.5, 1, 1.5), 1: (2.5,)}
WALTZ: Rhythm = {4: (1, 1, 0.5, 0.5), 3: (1, 0.5, 1.5), 1: (3,)}
GALLOP: Rhythm = {4: (1, 0.5, 1, 0.5), 3: (1, 0.5, 1.5), 1: (2.5,)}  # 6/8


# ------------------------------ oscillators ------------------------------
def times(duration: float) -> np.ndarray:
    return np.arange(int(duration * RATE)) / RATE


def frequency(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


TABLE_SIZE = 4096


@lru_cache(maxsize=None)
def wave_table(harmonics: Tuple[float, ...]) -> np.ndarray:
    phase = 2 * np.pi * np.arange(TABLE_SIZE + 1) / TABLE_SIZE
    table = sum(a * np.sin((n + 1) * phase) for n, a in enumerate(harmonics) if a)
    return table / np.abs(table).max()


def oscillate(pitch: Union[float, np.ndarray], t: np.ndarray, harmonics, start=0.0):
    """Periodic signal. pitch: in Hz, constant or not"""
    phase = pitch * t if np.isscalar(pitch) else np.cumsum(pitch) / RATE
    position = ((phase + start) % 1.0) * TABLE_SIZE
    return np.interp(position, np.arange(TABLE_SIZE + 1), wave_table(tuple(harmonics)))


def soft_harmonics(pitch: float, cutoff: float, odd=False, slope=1.0) -> tuple:
    """Spectrum of a saw (or square) wave through a gentle low-pass filter"""
    count = int(max(1, min(40, 9000 / pitch)))
    return tuple(
        (
            0.0
            if odd and n % 2 == 0
            else n**-slope / (1 + (n * pitch / cutoff) ** 4) ** 0.5
        )
        for n in range(1, count + 1)
    )


def envelope(t, duration, attack=0.01, release=0.1, decay=0.0, sustain=1.0):
    """Smooth attack, decay to the sustain level, and release after the duration"""
    level = sustain + (1 - sustain) * np.exp(-t / decay) if decay else 1.0
    rise = np.minimum(t / attack, 1.0)
    fall = np.clip(1 - (t - duration) / release, 0.0, 1.0)
    return level * np.sin(np.pi / 2 * rise) ** 2 * fall**2


def vibrato(pitch, t, depth=0.004, speed=5.2, delay=0.35):
    grow = np.clip((t - delay) / 0.4, 0.0, 1.0)
    return pitch * (1 + depth * grow * np.sin(2 * np.pi * speed * t))


@lru_cache(maxsize=None)
def noise(duration: float, low: float, high: float, seed: int = 0) -> np.ndarray:
    """Between 2 frequencies, with soft edges"""
    size = int(duration * RATE)
    spectrum = np.fft.rfft(np.random.default_rng(seed).normal(size=size))
    frequencies = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 1.0)
    spectrum /= np.sqrt(
        (1 + (low / frequencies) ** 6) * (1 + (frequencies / high) ** 6)
    )
    signal = np.fft.irfft(spectrum, size)
    return signal / np.abs(signal).max()


def struck(pitch, t, partials, hardness=0.002) -> np.ndarray:
    """Sum of decaying sines: (ratio of the frequency, level, decay time)"""
    signal = np.zeros_like(t)
    for ratio, level, decay in partials:
        if ratio * pitch < 12000:
            signal += level * np.sin(2 * np.pi * ratio * pitch * t) * np.exp(-t / decay)
    return signal * np.minimum(t / hardness, 1.0)


# ------------------------------ instruments ------------------------------
# (frequency, duration) -> signal, mono or stereo
def pluck(pitch, duration, decay=0.9, bright=1.0, position=0.21):
    """String: high harmonics vanish first"""
    t = times(decay * 2.2)
    count = int(min(14, 7000 / pitch))
    partials = [
        (
            n * (1 + 0.00012 * n * n),
            abs(np.sin(np.pi * n * position)) / n ** (1.25 / bright),
            decay / (1 + 0.45 * (n - 1)) * (330 / pitch) ** 0.3,
        )
        for n in range(1, count + 1)
    ]
    return struck(pitch, t, partials) * np.clip((t[-1] - t) / 0.1, 0, 1)


def pizzicato(pitch, duration):
    return pluck(pitch, duration, decay=0.26, bright=0.85, position=0.3)


def harp(pitch, duration):
    return pluck(pitch, duration, decay=1.5, bright=0.85, position=0.35)


def guitar(pitch, duration):
    return pluck(pitch, duration, decay=0.5, bright=1.0)


def celesta(pitch, duration):
    return struck(pitch, times(2.2), ((1, 1, 0.6), (2, 0.25, 0.4), (4, 0.16, 0.16)))


def music_box(pitch, duration):
    partials = ((1, 1, 0.9), (2.01, 0.16, 0.5), (3.02, 0.12, 0.25), (5.4, 0.06, 0.07))
    return struck(pitch, times(3.0), partials)


def bell(pitch, duration):
    partials = ((0.5, 0.25, 1.4), (1, 1, 1.1), (2, 0.4, 0.8), (2.99, 0.2, 0.5))
    return struck(pitch, times(3.6), partials + ((4.1, 0.1, 0.25),), 0.004)


def marimba(pitch, duration):
    partials = ((1, 1, 0.32), (3.93, 0.2, 0.07), (9.1, 0.05, 0.03))
    return struck(pitch, times(1.2), partials, 0.0025)


def deep_marimba(pitch, duration):
    """Under the water: round, and trembling slowly"""
    t = times(2.2)
    signal = struck(pitch, t, ((1, 1, 0.75), (2, 0.1, 0.4), (3.93, 0.1, 0.09)), 0.008)
    return signal * (1 + 0.22 * np.sin(2 * np.pi * 4.6 * t))


def electric_piano(pitch, duration):
    t = times(duration + 0.5)
    modulation = 1.1 * np.exp(-t / 0.35) * np.sin(2 * np.pi * pitch * t)
    tine = 0.1 * np.exp(-t / 0.05) * np.sin(2 * np.pi * 7 * pitch * t)
    signal = np.sin(2 * np.pi * pitch * t + modulation + tine)
    return signal * envelope(t, duration, 0.006, 0.4, 0.9, 0.15)


def ensemble(pitch, duration, cutoff, attack, release, detune=0.0035):
    """Several slightly detuned oscillators, different on the left and on the right"""
    t = times(duration + release)
    harmonics = soft_harmonics(pitch, cutoff)
    shape = envelope(t, duration, attack, release)
    sides = []
    for shift in (0.13, 0.61):
        voices = [
            oscillate(pitch * (1 + detune * k), t, harmonics, shift * (k + 2) * 1.7)
            for k in (-1, shift - 0.4, 1)
        ]
        sides.append(sum(voices) / 3 * shape)
    return np.array(sides)


def pad(pitch, duration):
    return ensemble(pitch, duration, 900, 0.7, 1.4)


def warm_pad(pitch, duration):
    return ensemble(pitch, duration, 480, 0.9, 1.6)


def strings(pitch, duration):
    return ensemble(pitch, duration, 1900, 0.16, 0.45)


def brass(pitch, duration):
    return ensemble(pitch, duration, 1500, 0.05, 0.16, 0.002)


def synth(pitch, duration):
    """Warm lead"""
    t = times(duration + 0.25)
    shape = envelope(t, duration, 0.03, 0.25, 0.5, 0.7)
    moving = vibrato(pitch, t)
    signal = oscillate(moving, t, soft_harmonics(pitch, 1600))
    signal += 0.6 * oscillate(moving * 1.004, t, soft_harmonics(pitch, 1600), 0.3)
    return signal * shape


def sequencer(pitch, duration):
    """Short soft note, for the arpeggios"""
    t = times(0.5)
    dark = oscillate(pitch, t, soft_harmonics(pitch, 600))
    clear = oscillate(pitch, t, soft_harmonics(pitch, 2200))
    return (dark + clear * np.exp(-t / 0.06)) * np.exp(-t / 0.16) * envelope(t, 0.4)


def flute(pitch, duration):
    t = times(duration + 0.14)
    shape = envelope(t, duration, 0.06, 0.14)
    signal = oscillate(vibrato(pitch, t, 0.0045), t, (1, 0.32, 0.12, 0.03))
    breath = noise(6.0, pitch * 0.8, pitch * 2.5)[: len(t)]
    return shape * (signal + breath * (0.07 + 0.2 * np.exp(-t / 0.05)))


def clarinet(pitch, duration):
    t = times(duration + 0.09)
    moving = vibrato(pitch, t, 0.0025, 4.8)
    signal = oscillate(moving, t, soft_harmonics(pitch, 1500, odd=True))
    signal += 0.12 * oscillate(moving, t, (0, 1, 0, 0.5))
    return signal * envelope(t, duration, 0.03, 0.09, 0.3, 0.8)


def tuba(pitch, duration):
    t = times(duration + 0.1)
    scoop = pitch * (1 - 0.03 * np.exp(-t / 0.03))
    signal = oscillate(scoop, t, soft_harmonics(pitch, 420, slope=0.8))
    return signal * envelope(t, duration, 0.025, 0.1, 0.25, 0.65)


def double_bass(pitch, duration):
    t = times(max(duration, 0.35) + 0.12)
    partials = [(n, n**-1.4, 0.6 / (1 + 0.35 * n)) for n in range(1, 9)]
    signal = struck(pitch, t, partials, 0.008)
    return signal * envelope(t, max(duration, 0.35), 0.008, 0.12)


def funk_bass(pitch, duration):
    t = times(duration + 0.06)
    dark = oscillate(pitch, t, soft_harmonics(pitch, 300))
    clear = oscillate(pitch, t, soft_harmonics(pitch, 1100))
    signal = dark + 0.9 * clear * np.exp(-t / 0.09)
    return signal * envelope(t, duration, 0.005, 0.06, 0.3, 0.55)


def sub_bass(pitch, duration):
    t = times(duration + 0.3)
    return oscillate(pitch, t, (1, 0.35, 0.1)) * envelope(t, duration, 0.05, 0.3)


# ------------------------------ percussions ------------------------------
def sweep(high, low, fall, decay, duration=0.5):
    t = times(duration)
    pitch = low + (high - low) * np.exp(-t / fall)
    signal = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-t / decay)
    return signal * np.minimum(t / 0.002, 1)


def puff(duration, low, high, decay, attack=0.002, seed=0):
    """Filtered noise"""
    t = times(duration)
    return (
        noise(duration, low, high, seed)
        * np.exp(-t / decay)
        * np.minimum(t / attack, 1)
    )


def snare():
    body = sweep(230, 175, 0.02, 0.06, 0.3)
    return 0.7 * body + puff(0.3, 900, 5000, 0.07)


def clap():
    signal = np.zeros(int(0.3 * RATE))
    for index, delay in enumerate((0, 0.011, 0.023)):
        start = int(delay * RATE)
        part = puff(0.25, 800, 3200, 0.014 if index < 2 else 0.06, seed=index)
        signal[start : start + len(part)] += part
    return signal


def sleigh_bells():
    t = times(0.35)
    rng = np.random.default_rng(3)
    signal = np.zeros_like(t)
    for _ in range(14):
        pitch, delay = rng.uniform(2800, 6500), rng.uniform(0, 0.035)
        late = np.maximum(t - delay, 0)
        ring = np.exp(-late / rng.uniform(0.04, 0.1)) * np.minimum(late / 0.003, 1)
        signal += np.sin(2 * np.pi * pitch * late) * ring
    return signal


def cymbal():
    """Swell, like a wave"""
    t = times(4.0)
    swell = np.where(t < 1.8, (t / 1.8) ** 2, np.exp(-(t - 1.8) / 0.7))
    return noise(4.0, 1500, 7000, 5) * swell * np.clip((4 - t) / 0.3, 0, 1)


DRUMS: Dict[str, Callable[[], np.ndarray]] = {
    "kick": lambda: sweep(120, 48, 0.03, 0.14),
    "heart": lambda: sweep(80, 45, 0.04, 0.16),  # Softer
    "snare": snare,
    "clap": clap,
    "rim": lambda: struck(1, times(0.12), ((830, 1, 0.015), (1290, 0.6, 0.01))),
    "brush": lambda: puff(0.3, 1200, 5200, 0.07, 0.012),
    "sweep": lambda: puff(0.5, 900, 3800, 0.16, 0.09, 2),
    "hat": lambda: puff(0.12, 5500, 10000, 0.022),
    "open_hat": lambda: puff(0.4, 5000, 9000, 0.09),
    "shaker": lambda: puff(0.14, 3500, 8000, 0.03, 0.02, 4),
    "conga": lambda: sweep(260, 205, 0.02, 0.11, 0.4),
    "tumba": lambda: sweep(190, 145, 0.02, 0.15, 0.5),
    "wood": lambda: struck(1, times(0.15), ((720, 1, 0.03), (1830, 0.3, 0.012))),
    "tom": lambda: sweep(150, 88, 0.05, 0.2, 0.7),
    "timpani": lambda: struck(87.3, times(1.6), ((1, 1, 0.5), (1.5, 0.4, 0.3))),
    "bells": sleigh_bells,
    "triangle": lambda: struck(
        1, times(1.2), ((2793, 1, 0.3), (5300, 0.35, 0.2)), 0.003
    ),
    "cymbal": cymbal,
}


# ------------------------------ mixing ------------------------------
def hearing(frequencies: np.ndarray) -> np.ndarray:
    """Sensitivity of the ear: less to the bass, more to the treble"""
    low = 1 / np.sqrt(1 + (90 / np.maximum(frequencies, 1)) ** 4)
    return low * (1 + 0.58 / (1 + (1500 / np.maximum(frequencies, 1)) ** 2))


def loudness(signal: np.ndarray) -> float:
    """In dB, only while there is something to hear"""
    size = 8192  # 0.2 s
    count = signal.shape[1] // size
    blocks = signal[:, : count * size].reshape(2, count, size)
    spectrum = np.fft.rfft(blocks) * hearing(np.fft.rfftfreq(size, 1 / RATE))
    power = 2 * (np.abs(spectrum) ** 2).sum(axis=2).mean(axis=0) / size**2
    return 10 * np.log10(power[power > 0.01 * power.max()].mean() + 1e-12)


def reverb_response(duration: float, size: int) -> np.ndarray:
    """Spectrum of a room: decaying noise, the treble vanishes faster"""
    rng = np.random.default_rng(1)
    t = times(duration * 1.3)
    response = np.zeros((2, size))
    for low, high, speed in ((150, 900, 1.0), (900, 2800, 1.4), (2800, 6500, 2.4)):
        for side in range(2):
            part = noise(duration * 1.3, low, high, int(rng.integers(1e6)))
            response[side, : len(t)] += part * np.exp(-6.9 * speed * t / duration)
    response[:, : len(t)] *= np.minimum(t / 0.012, 1)
    response /= np.sqrt((response**2).sum(axis=1, keepdims=True))
    return np.fft.rfft(response)


class Track:
    """One instrument. Its level is the loudness in the mix, in dB"""

    def __init__(self, song: "Song", instrument, level, pan, reverb, cutoff):
        self.song = song
        self.instrument = instrument
        self.level, self.pan, self.reverb, self.cutoff = level, pan, reverb, cutoff
        self.sound = np.zeros((2, song.size), dtype=np.float32)
        self.cache: Dict[tuple, np.ndarray] = {}

    def add(self, beat: float, signal: np.ndarray, velocity: float) -> None:
        song = self.song
        start = song.locate(beat) + song.rng.normal(0, 0.003 * RATE)
        gain = velocity * song.rng.uniform(0.9, 1.08)
        signal = np.atleast_2d(signal)[:, : song.size]
        # Circular: the end is heard at the beginning of the loop
        start = int(start) % song.size
        first = min(song.size - start, signal.shape[1])
        self.sound[:, start : start + first] += gain * signal[:, :first]
        self.sound[:, : signal.shape[1] - first] += gain * signal[:, first:]

    def note(self, beat, note, duration, velocity=1.0) -> None:
        """duration: in beats"""
        seconds = round(duration * 60 / self.song.tempo, 3)
        key = (note, seconds)
        if key not in self.cache:
            self.cache[key] = self.instrument(frequency(note), seconds)
        self.add(beat, self.cache[key], velocity)

    # Ways of playing. bars: number of the first one, then content of each bar
    def melody(
        self, start, bars, rhythm: Rhythm, octave=0, velocity=1.0, legato=0.95, shift=0
    ) -> None:
        """Degrees of the scale. shift: play some degrees higher, like a second voice"""
        song = self.song
        for index, degrees in enumerate(bars):
            beat = (start + index) * song.beats
            for rank, (degree, length) in enumerate(
                zip(degrees, rhythm[len(degrees)] if degrees else ())
            ):
                accent = 1.0 if rank == 0 else 0.86
                # The phrases grow towards their middle
                accent *= 0.9 + 0.14 * np.sin(np.pi * ((index % 4) + 0.5) / 4)
                if degree is not None:
                    note = song.note(degree + shift, octave)
                    self.note(beat, note, length * legato, velocity * accent)
                beat += length

    def chords(self, start, chords, pattern="x", center=60, velocity=1.0, length=None):
        """pattern: one bar, x = loud, o = soft, . = nothing"""
        song = self.song
        step = song.beats / len(pattern)
        voicing: List[int] = []
        for index, item in enumerate(chords):
            for rank, mark in enumerate(pattern):
                if mark == ".":
                    continue
                chord = song.chord_at(item, rank / len(pattern))
                voicing = song.voice(chord, voicing, center)
                beat = (start + index) * song.beats + rank * step
                duration = length or song.beats / pattern.count("x")
                loud = velocity * (1 if mark == "x" else 0.6) / 3
                for voice, note in enumerate(voicing):
                    self.note(beat + 0.012 * voice, note, duration, loud)

    def arpeggio(self, start, chords, order, center=60, velocity=1.0, length=1.0):
        """order: for one bar, number of the note of the chord (0 to 2, 3 = octave)"""
        song = self.song
        step = song.beats / len(order)
        voicing: List[int] = []
        for index, item in enumerate(chords):
            for rank, number in enumerate(order):
                if number is None:
                    continue
                chord = song.chord_at(item, rank / len(order))
                voicing = song.voice(chord, voicing, center)
                note = voicing[number % 3] + 12 * (number // 3)
                beat = (start + index) * song.beats + rank * step
                accent = velocity * (1.0 if rank == 0 else 0.8)
                self.note(beat, note, length, accent)

    def bass(self, start, chords, pattern, octave=-2, velocity=1.0) -> None:
        """pattern: (beat, interval from the root in degrees, duration)"""
        song = self.song
        for index, item in enumerate(chords):
            for beat, interval, duration in pattern:
                root = song.chord_at(item, beat / song.beats)
                root = root - 7 if root > 5 else root
                note = song.note(root + interval - 1, octave)
                place = (start + index) * song.beats + beat
                self.note(place, note, duration, velocity * (1 if beat == 0 else 0.85))

    def hits(self, start, count, pattern, velocity=1.0) -> None:
        """pattern: one or several bars separated by |"""
        bars = pattern.split("|")
        for index in range(count):
            bar = bars[index % len(bars)]
            for rank, mark in enumerate(bar):
                if mark != ".":
                    beat = (start + index + rank / len(bar)) * self.song.beats
                    loud = {"x": 1.0, "o": 0.55, "-": 0.3}[mark]
                    self.add(beat, self.instrument, velocity * loud)


def fast_size(size: float) -> int:
    """Closest number without big prime factors: the Fourier transforms are faster"""
    numbers = [
        2**a * 3**b * 5**c for a in range(4, 22) for b in range(5) for c in range(5)
    ]
    return min(numbers, key=lambda number: abs(number - size))


class Song:
    def __init__(
        self, tempo, bars, key=F, scale=MAJOR, beats=4, swing=0.5, room=1.6, level=0.0
    ):
        """
        Args:
            tempo: beats per minute
            beats: in each bar
            swing: part of the beat before its second half. 0.5 = straight
            room: duration of the reverb, in seconds
            level: louder or quieter than the other musics, in dB
        """
        self.bars, self.beats = bars, beats
        self.key, self.scale, self.swing = key, scale, swing
        self.room, self.level = room, level
        self.size = fast_size(bars * beats * 60 / tempo * RATE)
        self.tempo = bars * beats * 60 * RATE / self.size
        self.rng = np.random.default_rng(7)
        self.tracks: List[Track] = []

    def locate(self, beat: float) -> float:
        whole, part = divmod(beat, 1)
        if part < 0.5:
            part *= 2 * self.swing
        else:
            part = self.swing + (part - 0.5) * 2 * (1 - self.swing)
        return (whole + part) * 60 / self.tempo * RATE

    def note(self, degree: int, octave: int = 0) -> int:
        turns, step = divmod(degree - 1, 7)
        return self.key + 12 * (octave + turns) + self.scale[step]

    def chord_at(self, chord: Chord, part: float) -> int:
        """Degree of the chord in a part of the bar"""
        return chord if isinstance(chord, int) else chord[part >= 0.5]

    def voice(self, chord: int, previous: List[int], center: int) -> List[int]:
        """Three notes, as close as possible to the previous ones"""
        target = previous or [center - 4, center, center + 4]
        notes = [self.note(chord + interval) for interval in (0, 2, 4)]
        choices = []
        for shifts in np.ndindex(5, 5, 5):
            choice = sorted(n + 12 * (s - 2) for n, s in zip(notes, shifts))
            if choice[2] - choice[0] <= 12:
                move = sum(abs(a - b) for a, b in zip(choice, target))
                choices.append((move + 0.3 * abs(choice[1] - center), choice))
        return min(choices)[1]

    def track(self, instrument, level, pan=0.0, reverb=0.25, cutoff=None) -> Track:
        track = Track(self, instrument, level, pan, reverb, cutoff)
        self.tracks.append(track)
        return track

    def drum(self, name, level, pan=0.0, reverb=0.12) -> Track:
        return self.track(DRUMS[name](), level, pan, reverb)

    def mix(self) -> np.ndarray:
        frequencies = np.fft.rfftfreq(self.size, 1 / RATE)
        spectrum = np.zeros((2, len(frequencies)), dtype=complex)
        wet = np.zeros_like(spectrum)
        for track in self.tracks:
            gain = 10 ** ((track.level - loudness(track.sound)) / 20)
            angle = np.pi / 4 * (1 + track.pan)
            sides = np.sqrt(2) * np.array([[np.cos(angle)], [np.sin(angle)]])
            part = np.fft.rfft(track.sound) * gain * sides
            if track.cutoff:
                part /= np.sqrt(1 + (frequencies / track.cutoff) ** 4)
            spectrum += part
            wet += track.reverb * part
        spectrum += wet * reverb_response(self.room, self.size)
        # No rumble, and never shrill
        spectrum /= np.sqrt(1 + (35 / np.maximum(frequencies, 0.1)) ** 6)
        spectrum /= np.sqrt(1 + (frequencies / 7500) ** 4)
        signal = np.fft.irfft(spectrum, self.size)
        gain = 10 ** ((LOUDNESS + self.level - loudness(signal)) / 20)
        return limit(signal * gain)


def limit(signal: np.ndarray, knee: float = 0.5) -> np.ndarray:
    """Round the highest peaks"""
    size = np.abs(signal)
    above = np.maximum(size - knee, 0) / (PEAK - knee)
    rounded = np.minimum(size, knee) + (PEAK - knee) * np.tanh(above)
    return np.sign(signal) * rounded


# ------------------------------ the pieces ------------------------------
def moto() -> Song:
    """Driving, with a funky bass"""
    song = Song(112, 24, C, MIXOLYDIAN, room=0.9)
    groove = (1, 1, 4, 1, 1, 6, (2, 5), 1)
    bridge = (4, 4, 1, 1, 4, 4, 2, 5)
    form = ((0, groove), (8, bridge), (16, groove))
    bass = song.track(funk_bass, -5, 0, 0.03)
    walk = ((0, 1, 0.7), (0.75, 1, 0.2), (1.5, 8, 0.3), (2, 5, 0.4), (2.75, 7, 0.2))
    walk += ((3, 8, 0.3), (3.5, 5, 0.4))
    keys = song.track(electric_piano, -9, -0.3, 0.2)
    guitars = song.track(guitar, -11, 0.45, 0.15)
    for start, chords in form:
        bass.bass(start, chords, walk)
        keys.chords(start, chords, "..x...x...x..o..", 62, length=0.3)
        guitars.chords(start, chords, "....x..o....x.o.", 69, length=0.2)
    lead = song.track(synth, -2, 0.05, 0.22)
    lead.melody(0, THEME, SYNCOPATED, 1, legato=0.8)
    lead.melody(16, THEME, SYNCOPATED, 1, legato=0.8)
    horns = song.track(brass, -7, -0.2, 0.25)
    horns.melody(8, BRIDGE, SYNCOPATED, 0, legato=0.7)
    horns.melody(16, ((), (), (), (3, 5, 8)) * 2, STRAIGHT, 0, 0.8, 0.5)
    song.drum("kick", -6, 0, 0.02).hits(0, 24, "x.....x.x.......|x.....x.x..o....")
    song.drum("snare", -9, 0.05).hits(0, 24, "....x.......x..-|....x..-....x...")
    song.drum("hat", -17, 0.3, 0.05).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("clap", -15, -0.2).hits(8, 16, "....x.......x...")
    song.drum("tom", -11, -0.3).hits(7, 17, "............oxxx|" + "|".join(["."] * 7))
    return song


def train() -> Song:
    """Calm: breathe in, breathe out. The brushes are the wheels on the rails"""
    song = Song(80, 16, B_FLAT, room=2.0)
    chords = (1, 6, 4, 5, 1, 6, (2, 5), 1)
    bridge = (4, 1, 2, 6, 4, 1, 2, 5)
    breath = song.track(warm_pad, -8, 0, 0.4)
    strums = song.track(guitar, -8, -0.3, 0.3)
    bass = song.track(double_bass, -7, 0.1, 0.06)
    for start, part in ((0, chords), (8, bridge)):
        breath.chords(start, part, "x", 60)
        strums.arpeggio(start, part, (0, 1, 2, 1, 3, 2, 1, 2), 58, length=0.5)
        bass.bass(start, part, ((0, 1, 1.4), (2, 5, 0.9), (3.5, 5, 0.4)))
    lead = song.track(flute, -3, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1, 0.9)
    answer = song.track(clarinet, -5, -0.15, 0.35)
    answer.melody(8, BRIDGE, STRAIGHT, 0)
    lead.melody(12, BRIDGE[4:], STRAIGHT, 1, 0.6)
    song.drum("brush", -17, 0.2).hits(0, 16, "x.ooo.oox.ooo.oo")
    song.drum("heart", -12, 0, 0.05).hits(0, 16, "x.......o.......")
    song.drum("triangle", -22, 0.5, 0.5).hits(0, 16, "x...|....|....|....")
    return song


def bunny() -> Song:
    """Playful: everything hops"""
    song = Song(122, 24, F, room=0.9)
    hop = ((0, 1, 0.3), (1, 5, 0.3), (2, 8, 0.3), (3, 5, 0.3))
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    bass = song.track(double_bass, -6, 0.1, 0.05)
    chords = song.track(pizzicato, -8, -0.35, 0.2)
    for start, part in form:
        bass.bass(start, part, hop)
        chords.chords(start, part, "..x...x...x...xo", 65, length=0.2)
    lead = song.track(pizzicato, -1, 0.1, 0.3)
    lead.melody(0, THEME, BOUNCY, 1)
    lead.melody(16, THEME, BOUNCY, 1)
    wind = song.track(clarinet, -4, -0.1, 0.25)
    wind.melody(8, BRIDGE, BOUNCY, 0, legato=0.45)
    bells = song.track(celesta, -8, 0.35, 0.35)
    bells.melody(16, SECOND, BOUNCY, 1, 0.7)
    # Small jumps at the end of the phrases
    bells.melody(3, ((5, 8, 10),), {3: (2, 0.5, 0.5)}, 1)
    bells.melody(7, ((1, 5, 8),), {3: (2, 0.5, 0.5)}, 1)
    wood = song.drum("wood", -14, 0.3)
    wood.hits(0, 24, "x...o...x...o.o.|x...o...x.o.o...")
    song.drum("brush", -18, -0.2).hits(0, 24, "..x...x...x...x.")
    song.drum("heart", -11, 0, 0.03).hits(8, 16, "x.......x.......")
    song.drum("triangle", -22, -0.5, 0.4).hits(8, 16, "x...|....")
    return song


def fruit() -> Song:
    """Latin party with marimbas"""
    song = Song(116, 24, C, room=1.0)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    tumbao = ((0, 1, 1.2), (1.5, 5, 0.9), (2.5, 5, 0.4), (3, 8, 0.8))
    bass = song.track(double_bass, -4, 0, 0.04)
    montuno = song.track(electric_piano, -9, -0.35, 0.2)
    strum = song.track(guitar, -11, 0.4, 0.2)
    for start, part in form:
        bass.bass(start, part, tumbao)
        montuno.arpeggio(
            start,
            part,
            (0, None, 1, 2, None, 3, None, 1, None, 2, 3, None, 1, None, 2, None),
            64,
            length=0.3,
        )
        strum.chords(start, part, "..x..x....x..x..", 67, length=0.25)
    lead = song.track(marimba, -1, 0.1, 0.25)
    lead.melody(0, THEME, SYNCOPATED, 1)
    lead.melody(16, THEME, SYNCOPATED, 1)
    lead.melody(16, SECOND, SYNCOPATED, 1, 0.6)
    wind = song.track(flute, -4, -0.1, 0.3)
    wind.melody(8, BRIDGE, SYNCOPATED, 1, legato=0.8)
    lead.melody(8, ((), (8, 5, 3), (), (8, 6, 3)) * 2, SYNCOPATED, 1, 0.7)
    song.drum("wood", -14, -0.45).hits(0, 24, "x..x..x...x.x...")  # Clave
    song.drum("conga", -9, 0.35).hits(0, 24, "..o.x...o.o.x.xo")
    song.drum("tumba", -10, 0.2).hits(0, 24, "......xx......x.|......x.......xx")
    song.drum("shaker", -18, -0.2).hits(0, 24, "xo-oxo-oxo-oxo-o")
    song.drum("kick", -9, 0, 0.03).hits(8, 16, "x.......x.......")
    return song


def unicorn() -> Song:
    """Dreamy gallop, 6/8"""
    song = Song(126, 32, F, beats=3, room=2.4)
    dream = (1, 3, 4, 5, 1, 6, (2, 5), 1)
    form = (
        (0, dream),
        (8, BRIDGE_CHORDS),
        (16, THEME_CHORDS),
        (24, BRIDGE_CHORDS[:6] + (2, 5)),
    )
    waves = song.track(harp, -6, -0.25, 0.4)
    clouds = song.track(pad, -11, 0, 0.45)
    bass = song.track(double_bass, -9, 0.1, 0.08)
    for start, part in form:
        waves.arpeggio(start, part, (0, 1, 2, 3, 2, 1), 60, length=1)
        clouds.chords(start, part, "x", 65)
        bass.bass(start, part, ((0, 1, 1.4), (1.5, 5, 1)))
    lead = song.track(celesta, -2, 0.15, 0.45)
    lead.melody(0, THEME, GALLOP, 1)
    voice = song.track(flute, -4, -0.1, 0.45)
    voice.melody(8, BRIDGE, GALLOP, 1, 0.9)
    lead.melody(16, THEME, GALLOP, 1)
    voice.melody(16, SECOND, GALLOP, 0, 0.7)
    voice.melody(24, BRIDGE, GALLOP, 1)
    lead.melody(24, BRIDGE, GALLOP, 1, 0.55, shift=-2)
    song.drum("wood", -17, 0.25, 0.3).hits(0, 32, "x.ox.o")  # Hooves
    song.drum("heart", -13, 0, 0.1).hits(8, 24, "x..o..")
    shine = song.drum("triangle", -22, 0.5, 0.6)
    shine.hits(0, 32, "x.....|......|......|......")
    return song


def butterfly() -> Song:
    """Light waltz"""
    song = Song(132, 32, B_FLAT, beats=3, room=1.8)
    form = [(0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS)]
    form += [(24, (4, 1, 2, 6, 4, 1, (2, 5), 1))]
    low = song.track(double_bass, -8, 0, 0.06)
    steps = song.track(pizzicato, -9, -0.3, 0.3)
    wings = song.track(harp, -10, 0.35, 0.4)
    silk = song.track(pad, -13, 0, 0.4)
    for start, part in form:
        low.bass(start, part, ((0, 1, 1.2),))
        steps.chords(start, part, ".xo", 64, length=0.3)
        silk.chords(start, part, "x", 62)
    for start, part in form[1::2]:
        wings.arpeggio(start, part, (0, 1, 2, 3, 4, 5), 64, length=0.5)
    lead = song.track(flute, -2, 0.1, 0.4)
    lead.melody(0, THEME, WALTZ, 1)
    lead.melody(16, THEME, WALTZ, 1)
    bells = song.track(celesta, -5, -0.2, 0.4)
    bells.melody(8, BRIDGE, WALTZ, 1)
    bells.melody(16, ((), (5, 7, 10), (), (5, 8, 9)) * 2, WALTZ, 1, 0.6)
    lead.melody(24, BRIDGE[:6] + ((4, 3, 2, -2), (1,)), WALTZ, 1)
    song.drum("brush", -20, 0.3).hits(0, 32, ".xo")
    song.drum("triangle", -23, -0.5, 0.5).hits(8, 24, "x..|...|...|...")
    return song


def penguin() -> Song:
    """Jolly tuba in the snow"""
    song = Song(118, 24, F, swing=0.56, room=1.2)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    oompah = ((0, 1, 0.6), (2, 5, 0.6))
    low = song.track(tuba, -4, 0.1, 0.12)
    after = song.track(pizzicato, -9, -0.35, 0.25)
    for start, part in form:
        low.bass(start, part, oompah)
        after.chords(start, part, ".x.x", 65, length=0.3)
    low.bass(7, (1,), ((3, 3, 0.4), (3.5, 5, 0.4)))  # Waddling
    low.bass(23, (1,), ((3, 5, 0.4), (3.5, 3, 0.4)))
    lead = song.track(clarinet, -3, 0.05, 0.25)
    lead.melody(0, THEME, BOUNCY, 0, legato=0.6)
    bells = song.track(celesta, -4, 0.2, 0.35)
    bells.melody(8, BRIDGE, BOUNCY, 1)
    lead.melody(16, THEME, BOUNCY, 1, 0.8, legato=0.6)
    bells.melody(16, THEME, BOUNCY, 1, 0.8)
    choir = song.track(brass, -11, -0.1, 0.3)
    choir.chords(8, BRIDGE_CHORDS, "x", 60)
    song.drum("bells", -17, 0.3, 0.2).hits(0, 24, "x.o.x.o.x.o.x.o.")
    song.drum("brush", -17, -0.2).hits(0, 24, "....x.......x.oo")
    song.drum("heart", -9, 0, 0.05).hits(0, 24, "x.......x.......")
    return song


def turtle() -> Song:
    """Under the sea: the theme in minor, slow waves"""
    song = Song(76, 16, D, MINOR, room=3.0)
    chords = (1, 6, 4, 5, 1, 6, (4, 5), 1)
    bridge = (6, 3, 4, 1, 6, 3, 4, 5)
    deep = song.track(warm_pad, -6, 0, 0.5)
    drops = song.track(deep_marimba, -8, -0.3, 0.45)
    low = song.track(sub_bass, -9, 0, 0.1)
    for start, part in ((0, chords), (8, bridge)):
        deep.chords(start, part, "x", 60)
        drops.arpeggio(start, part, (0, None, 1, 2, None, 3, None, 2), 57)
        low.bass(start, part, ((0, 1, 2.6), (3, 5, 0.9)), -1)
    lead = song.track(deep_marimba, -2, 0.1, 0.5)
    lead.melody(0, THEME, STRAIGHT, 1)
    song_of_the_whale = song.track(flute, -6, -0.1, 0.7, cutoff=1500)
    melody = ((3, 5, 8), (7, 5, 3), (4, 6, 8), (5,))
    song_of_the_whale.melody(8, melody * 2, STRAIGHT, 0, 0.9)
    lead.melody(8, ((), (3, 5, 7), (), (1, 3, 5)) * 2, STRAIGHT, 1, 0.7)
    song.drum("sweep", -18, 0.3, 0.4).hits(0, 16, "x.......o.......")  # Waves
    song.drum("heart", -12, 0, 0.1).hits(0, 16, "x..o....x.......")
    song.drum("cymbal", -21, -0.2, 0.4).hits(0, 16, "....|....|....|..x.")
    return song


def frog() -> Song:
    """Swinging in the pond"""
    song = Song(112, 24, C, swing=0.64, room=1.0)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    walk = ((0, 1, 0.8), (1, 3, 0.8), (2, 5, 0.8), (3, 6, 0.8))
    bass = song.track(double_bass, -6, 0.05, 0.06)
    banjo = song.track(guitar, -9, -0.35, 0.18)
    for start, part in form:
        bass.bass(start, part, walk)
        banjo.chords(start, part, "..x...xo..x...x.", 64, length=0.2)
    lead = song.track(clarinet, -2, 0.1, 0.25)
    lead.melody(0, THEME, SYNCOPATED, 0, legato=0.75)
    lead.melody(16, THEME, SYNCOPATED, 0, legato=0.75)
    plucks = song.track(pizzicato, -5, -0.1, 0.25)
    plucks.melody(8, BRIDGE, SYNCOPATED, 1)
    plucks.melody(0, ((), (), (), (None, 3, 5, 8)) * 2, BOUNCY, 1, 0.8)
    low = song.track(tuba, -7, 0.25, 0.15)  # The big frog answers
    low.melody(8, ((), (1, 1, 5), (), (6, 6, 3)) * 2, SYNCOPATED, -1, 1, 0.4)
    vibes = song.track(marimba, -8, 0.35, 0.3)
    vibes.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    song.drum("hat", -18, 0.3, 0.08).hits(0, 24, "x...x.o.x...x.o.")
    song.drum("brush", -14, -0.15).hits(0, 24, "....x.......x...")
    song.drum("wood", -16, 0.45).hits(0, 24, "......x.......xo|..x...........x.")
    song.drum("heart", -9, 0, 0.03).hits(0, 24, "x.......x.......")
    return song


def fireflies() -> Song:
    """Music box in the night, very quiet"""
    song = Song(69, 16, F, room=3.0, level=-4.0)
    chords = (1, 6, 4, 5, 1, 6, (2, 5), 1)
    bridge = (4, 3, 2, 6, 4, 3, 2, 5)
    night = song.track(warm_pad, -8, 0, 0.5)
    stars = song.track(harp, -10, -0.3, 0.5)
    for start, part in ((0, chords), (8, bridge)):
        night.chords(start, part, "x", 60)
        stars.arpeggio(start, part, (0, None, 2, None, 1, None, 3, None), 57)
    box = song.track(music_box, -2, 0.1, 0.5)
    box.melody(0, THEME, STRAIGHT, 1)
    box.melody(8, BRIDGE, STRAIGHT, 1, 0.85)
    echo = song.track(music_box, -12, 0.55, 0.7)
    echo.melody(0, ((), (), (), (None, 8, 10)) * 2, STRAIGHT, 1, 0.8)
    glow = song.track(flute, -12, -0.2, 0.6, cutoff=1800)
    glow.melody(8, ((8,), (7,), (6,), (8,), (8,), (7,), (6,), (5,)), STRAIGHT, 0)
    song.drum("shaker", -28, 0.4, 0.4).hits(0, 16, "..x...x...x...x.")  # Crickets
    return song


def rocket() -> Song:
    """Wonder of the space: the bright fourth of the lydian mode"""
    song = Song(104, 24, F, LYDIAN, room=2.6)
    space = (1, 3, 2, 5, 1, 6, (2, 5), 1)
    bridge = (2, 1, 2, 6, 2, 1, 2, 5)
    form = ((0, space), (8, bridge), (16, space))
    engine = song.track(sequencer, -7, -0.3, 0.3)
    sky = song.track(pad, -9, 0, 0.45)
    low = song.track(sub_bass, -8, 0, 0.05)
    for start, part in form:
        engine.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1) * 2, 58, length=0.3)
        sky.chords(start, part, "x", 64)
        low.bass(start, part, ((0, 1, 1.4), (1.5, 1, 0.9), (2.5, 5, 1.3)), -1)
    lead = song.track(synth, -3, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1)
    lead.melody(16, THEME, STRAIGHT, 1)
    bells = song.track(bell, -6, 0.2, 0.5)
    climb = ((4, 6, 8, 6), (5, 3, 5), (2, 4, 6, 8), (3, 1, 3))
    bells.melody(8, climb + ((4, 6, 8, 9), (10, 9, 8, 5), (6, 8, 6, 4), (5,)), STRAIGHT)
    bells.melody(16, SECOND, STRAIGHT, 1, 0.6)
    song.drum("kick", -10, 0, 0.05).hits(0, 24, "x.......x.......")
    song.drum("clap", -16, 0.15, 0.3).hits(8, 16, "....x.......x...")
    song.drum("hat", -21, 0.35, 0.15).hits(0, 24, "..x...x...x...x.")
    song.drum("cymbal", -19, -0.2, 0.3).hits(0, 24, "|".join(["."] * 7) + "|..x.")
    return song


def plane() -> Song:
    """Wide and proud, above the clouds"""
    song = Song(104, 24, F, LYDIAN, room=2.2)
    soaring = (1, 2, 4, 5, 1, 6, (2, 5), 1)
    form = ((0, soaring), (8, BRIDGE_CHORDS), (16, soaring))
    sky = song.track(strings, -8, 0, 0.4)
    wind = song.track(harp, -11, 0.4, 0.4)
    bass = song.track(double_bass, -7, 0.05, 0.06)
    for start, part in form:
        sky.chords(start, part, "x", 62)
        wind.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1), 64, length=0.8)
        bass.bass(start, part, ((0, 1, 1.3), (1.5, 5, 0.4), (2, 8, 0.9), (3, 5, 0.8)))
    lead = song.track(brass, -3, -0.1, 0.35)
    lead.melody(0, THEME, STRAIGHT, 0, 0.9)
    lead.melody(16, THEME, STRAIGHT, 0)
    high = song.track(flute, -4, 0.15, 0.4)
    high.melody(8, BRIDGE, STRAIGHT, 1)
    high.melody(16, SECOND, STRAIGHT, 1, 0.8)
    song.drum("snare", -17, 0.2, 0.2).hits(0, 24, "x.oox.o.x.oox.oo")
    song.drum("kick", -10, 0, 0.03).hits(0, 24, "x.......x.......")
    song.drum("cymbal", -19, -0.2, 0.3).hits(7, 17, ("x|" + ".|" * 7)[:-1])
    return song


def bird() -> Song:
    """Majestic and slow: the wings and the wind"""
    song = Song(84, 24, B_FLAT, beats=3, room=2.8)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    air = song.track(warm_pad, -9, 0, 0.45)
    wings = song.track(harp, -8, -0.3, 0.4)
    bass = song.track(double_bass, -8, 0.1, 0.08)
    for start, part in form:
        air.chords(start, part, "x", 60)
        wings.arpeggio(start, part, (0, 1, 2, 3, 2, 1), 58, length=0.9)
        bass.bass(start, part, ((0, 1, 2.2),))
    lead = song.track(flute, -3, 0.15, 0.5)
    lead.melody(0, THEME, WALTZ, 1)
    lead.melody(16, THEME, WALTZ, 1)
    horn = song.track(clarinet, -4, -0.15, 0.4)
    horn.melody(8, BRIDGE, WALTZ, 0)
    high = song.track(strings, -7, 0.3, 0.45)
    high.melody(12, BRIDGE[4:], WALTZ, 1, 0.8)
    high.melody(16, SECOND, WALTZ, 1, 0.8)
    song.drum("heart", -13, 0, 0.1).hits(0, 24, "x.....|x...o.")
    song.drum("sweep", -20, 0.3, 0.3).hits(0, 24, "x.....|......")
    return song


def scooter() -> Song:
    """Sunny pop in the streets"""
    song = Song(118, 24, F, room=0.9)
    sunny = (1, 5, 6, 4, 1, 5, (2, 5), 1)
    form = ((0, sunny), (8, BRIDGE_CHORDS), (16, sunny))
    bass = song.track(funk_bass, -6, 0, 0.03)
    strums = song.track(guitar, -6, -0.35, 0.15)
    keys = song.track(electric_piano, -11, 0.35, 0.2)
    line = ((0, 1, 0.6), (1, 1, 0.4), (1.5, 5, 0.4), (2.5, 8, 0.4), (3, 5, 0.6))
    for start, part in form:
        bass.bass(start, part, line)
        strums.chords(start, part, "x...x.o..ox.x.o.", 67, length=0.35)
        keys.chords(start, part, "..o...x...o...x.", 64, length=0.25)
    lead = song.track(synth, -3, 0.1, 0.2)
    bells = song.track(marimba, -5, -0.15, 0.2)
    bells.melody(0, THEME, SYNCOPATED, 1)
    lead.melody(8, BRIDGE, SYNCOPATED, 0, legato=0.8)
    lead.melody(16, THEME, SYNCOPATED, 1, 0.9, legato=0.8)
    bells.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    song.drum("kick", -7, 0, 0.02).hits(0, 24, "x...x...x...x...")
    song.drum("clap", -12, 0.1).hits(0, 24, "....x.......x...|....x.......x..o")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("wood", -18, -0.4).hits(8, 16, "..x..x..x...x...")
    return song


def express() -> Song:
    """A train at full speed: the snare is the noise of the rails"""
    song = Song(138, 32, C, MIXOLYDIAN, room=1.0)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    form += ((24, BRIDGE_CHORDS),)
    bass = song.track(double_bass, -4, 0.05, 0.04)
    chug = song.track(guitar, -9, -0.35, 0.12)
    stabs = song.track(brass, -12, 0.35, 0.2)
    walk = ((0, 1, 0.8), (1, 3, 0.8), (2, 5, 0.8), (3, 6, 0.8))
    for start, part in form:
        bass.bass(start, part, walk)
        chug.chords(start, part, "..x...x...x...xo", 64, length=0.2)
        stabs.chords(start, part, "x...........o...", 62, length=0.3)
    lead = song.track(clarinet, -2, 0.1, 0.2)
    lead.melody(0, THEME, SYNCOPATED, 1, legato=0.7)
    horns = song.track(brass, -4, -0.15, 0.25)
    horns.melody(8, BRIDGE, SYNCOPATED, 0, legato=0.7)
    horns.melody(16, THEME, SYNCOPATED, 0, legato=0.7)
    lead.melody(16, SECOND, SYNCOPATED, 1, 0.9, legato=0.7)
    lead.melody(24, BRIDGE, SYNCOPATED, 1, legato=0.7)
    song.drum("brush", -12, 0.15, 0.1).hits(0, 32, "xoxxxoxxxoxxxoxx")  # Rails
    song.drum("kick", -9, 0, 0.02).hits(0, 32, "x.......x.......")
    song.drum("rim", -17, -0.3).hits(8, 24, "....x.......x...")
    song.drum("triangle", -22, 0.5, 0.4).hits(0, 32, "x...|....|....|....")
    return song


def tightrope() -> Song:
    """Circus on tiptoe"""
    song = Song(96, 24, F, beats=3, room=1.6)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    low = song.track(tuba, -7, 0, 0.1)
    steps = song.track(pizzicato, -7, -0.3, 0.25)
    for start, part in form:
        low.bass(start, part, ((0, 1, 0.6),))
        steps.chords(start, part, ".xx", 64, length=0.3)
    lead = song.track(music_box, -2, 0.15, 0.4)
    lead.melody(0, THEME, WALTZ, 1)
    lead.melody(16, THEME, WALTZ, 1)
    wind = song.track(clarinet, -3, -0.1, 0.3)
    wind.melody(8, BRIDGE, WALTZ, 0, legato=0.6)
    wind.melody(16, SECOND, WALTZ, 0, 0.8, legato=0.6)
    song.drum("brush", -19, 0.2).hits(0, 24, ".xo")
    song.drum("triangle", -22, -0.5, 0.5).hits(0, 24, "x..|...|...|...")
    song.drum("timpani", -16, 0.1, 0.3).hits(7, 17, "x..|" + "|".join(["..."] * 7))
    return song


def snow() -> Song:
    """Crystals in the polar night"""
    song = Song(100, 24, D, MINOR, room=3.2)
    cold = (1, 6, 3, 7, 1, 6, 4, 1)
    bright = (6, 3, 4, 1, 6, 3, 4, 5)
    form = ((0, cold), (8, bright), (16, cold))
    ice = song.track(pad, -9, 0, 0.5)
    drops = song.track(celesta, -9, 0.35, 0.5)
    bass = song.track(sub_bass, -9, 0, 0.05)
    for start, part in form:
        ice.chords(start, part, "x", 62)
        drops.arpeggio(start, part, (3, None, 2, 4, None, 1, 3, None), 69, length=0.8)
        bass.bass(start, part, ((0, 1, 1.8), (2.5, 5, 1.2)))
    lead = song.track(bell, -4, -0.1, 0.5)
    lead.melody(0, THEME, STRAIGHT, 1, 0.9)
    lead.melody(16, THEME, STRAIGHT, 1)
    high = song.track(harp, -4, -0.3, 0.45)
    high.melody(8, BRIDGE, STRAIGHT, 1)
    high.melody(16, SECOND, STRAIGHT, 1, 0.8)
    song.drum("heart", -12, 0, 0.1).hits(0, 24, "x.....o.x.......")
    song.drum("rim", -19, 0.3, 0.4).hits(4, 20, "....x.......x..o")
    song.drum("bells", -22, -0.3, 0.3).hits(8, 16, "x...o...x...o...")
    return song


def roofs() -> Song:
    """Jazz for the cats, at night"""
    song = Song(112, 24, D, MINOR, swing=0.64, room=1.5)
    prowl = (1, 1, 4, 1, 6, 4, (2, 5), 1)
    warm = (4, 1, 6, 3, 4, 1, 2, 5)
    form = ((0, prowl), (8, warm), (16, prowl))
    bass = song.track(double_bass, -3, 0, 0.06)
    keys = song.track(electric_piano, -8, -0.3, 0.25)
    walk = ((0, 1, 0.8), (1, 3, 0.8), (2, 5, 0.8), (3, 4, 0.7), (3.5, 2, 0.3))
    for start, part in form:
        bass.bass(start, part, walk)
        keys.chords(start, part, "..x....x..o.....", 64, length=0.5)
    lead = song.track(clarinet, -2, 0.1, 0.35)
    lead.melody(0, THEME, SYNCOPATED, 1, 0.9, legato=0.8)
    lead.melody(16, THEME, SYNCOPATED, 1, legato=0.8)
    tiptoe = song.track(pizzicato, -4, -0.1, 0.3)
    tiptoe.melody(8, BRIDGE, SYNCOPATED, 1)
    tiptoe.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    song.drum("brush", -14, 0.2).hits(0, 24, "x...x.o.x...x.o.")
    song.drum("rim", -16, -0.25).hits(0, 24, "....x.......x...")
    song.drum("heart", -13, 0, 0.05).hits(0, 24, "x.........x.....")
    song.drum("triangle", -23, 0.5, 0.5).hits(0, 24, "x...|....|....|....")
    return song


def savanna() -> Song:
    """Wide plains, hand drums and marimbas"""
    song = Song(108, 24, F, room=1.8)
    plain = (1, 4, 1, 5, 1, 4, (2, 5), 1)
    form = ((0, plain), (8, BRIDGE_CHORDS), (16, plain))
    bass = song.track(double_bass, -6, 0, 0.06)
    wood = song.track(deep_marimba, -6, -0.35, 0.2)
    light = song.track(marimba, -9, 0.4, 0.25)
    sun = song.track(strings, -12, 0, 0.45)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1.2), (1.5, 5, 0.4), (2.5, 8, 0.9)))
        wood.arpeggio(start, part, (0, None, 2, 1, None, 2, 0, None), 53, length=0.5)
        light.arpeggio(
            start, part, (None, 3, None, 4, 2, None, 3, None), 69, length=0.3
        )
        sun.chords(start, part, "x", 62)
    lead = song.track(flute, -2, 0.1, 0.4)
    lead.melody(0, THEME, SYNCOPATED, 1)
    horns = song.track(brass, -4, -0.1, 0.35)
    horns.melody(8, BRIDGE, SYNCOPATED, 0)
    lead.melody(16, THEME, SYNCOPATED, 1)
    horns.melody(16, SECOND, SYNCOPATED, 0, 0.8)
    song.drum("conga", -10, 0.35).hits(0, 24, "x..ox.o.x..ox.oo")
    song.drum("tumba", -9, -0.3).hits(0, 24, "x.....x...x.....|x.....x...x..x..")
    song.drum("shaker", -18, 0.2).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("tom", -13, 0, 0.15).hits(8, 16, "x.......x.......")
    return song


def surf() -> Song:
    """Sunny guitars on the waves"""
    song = Song(126, 24, C, MIXOLYDIAN, room=2.0)
    beach = (1, 1, 4, 1, 6, 4, (2, 5), 1)
    form = ((0, beach), (8, BRIDGE_CHORDS), (16, beach))
    bass = song.track(double_bass, -5, 0, 0.05)
    strums = song.track(guitar, -8, -0.35, 0.35)
    water = song.track(harp, -12, 0.4, 0.45)
    line = ((0, 1, 0.8), (1.5, 1, 0.4), (2, 5, 0.8), (3, 6, 0.8))
    for start, part in form:
        bass.bass(start, part, line)
        strums.chords(start, part, "..x...x...x.x.o.", 66, length=0.3)
        water.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1), 60, length=0.7)
    lead = song.track(guitar, -1, 0.1, 0.45)
    lead.melody(0, THEME, SYNCOPATED, 1, legato=0.9)
    lead.melody(16, THEME, SYNCOPATED, 1, legato=0.9)
    organ = song.track(electric_piano, -4, -0.1, 0.35)
    organ.melody(8, BRIDGE, SYNCOPATED, 1)
    organ.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    song.drum("kick", -8, 0, 0.02).hits(0, 24, "x.....x.x.......")
    song.drum("snare", -12, 0.05, 0.2).hits(0, 24, "....x..x....x...")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("cymbal", -17, -0.3, 0.4).hits(0, 24, "x|.|.|.")  # Waves
    return song


def dino() -> Song:
    """Heavy steps and light hearts in the jungle"""
    song = Song(116, 24, F, MIXOLYDIAN, room=1.6)
    jungle = (1, 1, 7, 4, 1, 1, (4, 5), 1)
    form = ((0, jungle), (8, BRIDGE_CHORDS), (16, jungle))
    low = song.track(tuba, -4, 0, 0.12)
    wood = song.track(deep_marimba, -7, -0.35, 0.2)
    for start, part in form:
        low.bass(start, part, ((0, 1, 0.7), (1, 5, 0.5), (2, 1, 0.7), (3, 5, 0.5)))
        wood.arpeggio(start, part, (None, 1, 2, None, 0, 2, None, 1), 58, length=0.4)
    lead = song.track(clarinet, -2, 0.1, 0.25)
    lead.melody(0, THEME, BOUNCY, 0, legato=0.6)
    wind = song.track(flute, -3, -0.1, 0.3)
    wind.melody(16, THEME, BOUNCY, 1, legato=0.7)
    horns = song.track(brass, -3, -0.15, 0.4)  # The giants
    horns.melody(8, BRIDGE, STRAIGHT, -1)
    horns.melody(16, SECOND, STRAIGHT, 0, 0.7)
    song.drum("timpani", -11, 0, 0.2).hits(0, 24, "x.......o.......")
    song.drum("tumba", -10, -0.3).hits(0, 24, "x..x..x.x..x..x.")
    song.drum("conga", -12, 0.35).hits(0, 24, "..x...xo..x...xx")
    song.drum("wood", -18, 0.45).hits(0, 24, "x.x...x.x.x...x.")
    return song


def giant() -> Song:
    """Slow and tender: a big heart above a small town"""
    song = Song(76, 16, B_FLAT, room=2.6)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS))
    air = song.track(strings, -9, 0, 0.45)
    bass = song.track(tuba, -8, 0, 0.15)
    town = song.track(music_box, -11, 0.4, 0.4)
    for start, part in form:
        air.chords(start, part, "x", 60)
        bass.bass(start, part, ((0, 1, 1.6), (2, 5, 1.4)))
        town.arpeggio(start, part, (0, 2, 1, 2, 3, 2, 1, 2), 72, length=0.5)
    lead = song.track(clarinet, -2, -0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 0)
    high = song.track(flute, -3, 0.15, 0.45)
    high.melody(8, BRIDGE, STRAIGHT, 1, 0.9)
    high.melody(4, SECOND[4:], STRAIGHT, 1, 0.6)
    song.drum("heart", -11, 0, 0.1).hits(0, 16, "x.......o.......")
    song.drum("triangle", -23, 0.5, 0.5).hits(0, 16, "x...|....|....|....")
    song.drum("brush", -20, -0.3).hits(4, 12, "..o...o...o...o.")
    return song


def pizza() -> Song:
    """Tarantella in the kitchen, 6/8"""
    song = Song(132, 32, D, MINOR, beats=3, room=1.0)
    cook = (1, 1, 4, 1, 1, 4, 5, 1)
    sunny = (3, 7, 3, 7, 6, 4, 5, 5)
    form = ((0, cook), (8, sunny), (16, cook), (24, sunny))
    bass = song.track(double_bass, -4, 0, 0.05)
    strums = song.track(guitar, -7, -0.35, 0.15)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.9), (1.5, 5, 0.9)))
        strums.chords(start, part, ".xx.xx", 64, length=0.25)
    lead = song.track(clarinet, -2, 0.1, 0.2)
    lead.melody(0, THEME, GALLOP, 1, legato=0.7)
    lead.melody(24, BRIDGE, GALLOP, 1, legato=0.7)
    mandolin = song.track(pluck, -2, -0.1, 0.25)
    mandolin.melody(8, BRIDGE, GALLOP, 1)
    mandolin.melody(16, THEME, GALLOP, 1)
    mandolin.melody(16, SECOND, GALLOP, 1, 0.8)
    song.drum("bells", -17, 0.3, 0.15).hits(0, 32, "x.ox.o")  # Tambourine
    song.drum("conga", -12, -0.25).hits(0, 32, "x..o.o")
    song.drum("kick", -11, 0, 0.02).hits(0, 32, "x..x..")
    song.drum("clap", -15, 0.1).hits(16, 16, "...x..")
    return song


def weather() -> Song:
    """Wind, drops and rays of sun"""
    song = Song(98, 24, F, LYDIAN, room=2.8)
    sky = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, sky), (8, BRIDGE_CHORDS), (16, sky))
    wind = song.track(warm_pad, -9, 0, 0.5)
    rain = song.track(celesta, -9, 0.4, 0.45)
    bass = song.track(double_bass, -8, 0, 0.08)
    for start, part in form:
        wind.chords(start, part, "x", 62)
        rain.arpeggio(start, part, (4, None, 2, 3, None, 1, 2, None), 70, length=0.4)
        bass.bass(start, part, ((0, 1, 1.7), (2, 5, 0.9), (3, 8, 0.8)))
    lead = song.track(harp, 0, -0.1, 0.45)
    lead.melody(0, THEME, STRAIGHT, 1)
    sun = song.track(strings, -3, 0.1, 0.45)
    sun.melody(8, BRIDGE, STRAIGHT, 1)
    sun.melody(16, THEME, STRAIGHT, 1, 0.9)
    lead.melody(16, SECOND, STRAIGHT, 1, 0.8)
    song.drum("sweep", -18, 0.3, 0.4).hits(0, 24, "x.......|..o.....")
    song.drum("heart", -12, 0, 0.08).hits(4, 20, "x.....o.x.......")
    song.drum("shaker", -21, -0.3, 0.2).hits(8, 16, "x-o-x-o-x-o-x-o-")
    song.drum("timpani", -19, 0, 0.5).hits(7, 17, "x|" + "|".join(["."] * 7))
    return song


def paint() -> Song:
    """Splashes of colors: every instrument has its own"""
    song = Song(120, 24, F, swing=0.6, room=1.2)
    play = (1, 6, 2, 5, 1, 6, (2, 5), 1)
    form = ((0, play), (8, BRIDGE_CHORDS), (16, play))
    bass = song.track(pizzicato, -3, 0, 0.12)
    keys = song.track(electric_piano, -9, -0.35, 0.2)
    drops = song.track(marimba, -10, 0.4, 0.25)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.5), (1, 3, 0.5), (2, 5, 0.5), (3, 3, 0.5)))
        keys.chords(start, part, "....x.......x.o.", 64, length=0.3)
        drops.arpeggio(
            start, part, (None, 3, 4, None, None, 5, 3, None), 69, length=0.3
        )
    first = song.track(marimba, -1, 0.1, 0.25)
    first.melody(0, THEME[:4], BOUNCY, 1)
    second = song.track(flute, -3, -0.15, 0.3)
    second.melody(4, THEME[4:], BOUNCY, 1, legato=0.7)
    horns = song.track(brass, -4, 0.15, 0.25)
    horns.melody(8, BRIDGE[:4], SYNCOPATED, 0, legato=0.6)
    first.melody(12, BRIDGE[4:], SYNCOPATED, 1)
    second.melody(16, THEME, BOUNCY, 1, legato=0.7)
    horns.melody(16, SECOND, BOUNCY, 0, 0.7, legato=0.6)
    song.drum("kick", -8, 0, 0.02).hits(0, 24, "x.......x.......")
    song.drum("brush", -13, 0.15).hits(0, 24, "....x.......x..o")
    song.drum("rim", -17, -0.3).hits(8, 16, "..x...x...x...x.")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x..ox..ox..ox..o")
    return song


def panda() -> Song:
    """Koto and bamboo flute, lanterns in the evening"""
    song = Song(96, 24, D, room=2.4)
    garden = (1, 6, 4, 1, 1, 6, (2, 5), 1)
    form = ((0, garden), (8, BRIDGE_CHORDS), (16, garden))
    koto = song.track(pluck, -6, -0.35, 0.3)
    bass = song.track(pizzicato, -7, 0, 0.15)
    air = song.track(warm_pad, -13, 0, 0.5)
    for start, part in form:
        koto.arpeggio(start, part, (0, None, 2, 3, None, 2, 4, None), 62, length=0.8)
        bass.bass(start, part, ((0, 1, 1.2), (2.5, 5, 0.9)))
        air.chords(start, part, "x", 62)
    bamboo = song.track(flute, -1, 0.15, 0.45)
    bamboo.melody(0, THEME, STRAIGHT, 1)
    bamboo.melody(16, THEME, STRAIGHT, 1)
    koto_lead = song.track(harp, -2, -0.15, 0.4)
    koto_lead.melody(8, BRIDGE, STRAIGHT, 1)
    koto_lead.melody(16, SECOND, STRAIGHT, 1, 0.75)
    song.drum("wood", -17, 0.4, 0.3).hits(0, 24, "x.....x...x.....|x.....x...x.x.o.")
    song.drum("tom", -13, -0.1, 0.25).hits(0, 24, "x.........o.....")
    song.drum("triangle", -22, 0.45, 0.5).hits(0, 24, "x...|....|..x.|....")
    return song


def raindrop() -> Song:
    """Drops on the leaves, each of them with its own little note"""
    song = Song(84, 20, B_FLAT, LYDIAN, room=3.0)
    sky = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, sky), (8, BRIDGE_CHORDS), (16, sky[4:]))
    light = song.track(pad, -11, 0, 0.5)
    drops = song.track(celesta, -7, 0.35, 0.5)
    water = song.track(harp, -9, -0.4, 0.45)
    for start, part in form:
        light.chords(start, part, "x", 64)
        drops.arpeggio(
            start, part, (None, 4, None, 2, None, None, 5, 3), 74, length=0.4
        )
        water.arpeggio(start, part, (0, 1, 2, 3, 2, 1, 2, 1), 60)
    lead = song.track(music_box, -1, -0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1)
    lead.melody(16, THEME[4:], STRAIGHT, 1)
    wind = song.track(flute, -4, 0.15, 0.45)
    wind.melody(8, BRIDGE, STRAIGHT, 1, 0.9)
    wind.melody(16, SECOND[4:], STRAIGHT, 1, 0.7)
    song.track(sub_bass, -13, 0, 0.1).bass(0, sky, ((0, 1, 3.5),), -1)
    song.drum("triangle", -23, 0.5, 0.6).hits(0, 20, "x...|..o.")
    return song


def koala() -> Song:
    """Yawning in the sun: a lazy tuba, then everybody hurries up"""
    song = Song(104, 24, F, MIXOLYDIAN, swing=0.66, room=1.4)
    lazy = (1, 1, 4, 1, 1, 7, (4, 5), 1)
    form = ((0, lazy), (8, BRIDGE_CHORDS), (16, lazy))
    low = song.track(tuba, -4, 0, 0.12)
    strums = song.track(guitar, -9, -0.35, 0.25)
    for start, part in form[:1]:
        low.bass(start, part, ((0, 1, 1.4), (2, 5, 1.2)))
        strums.chords(start, part, "....x.......x...", 64, length=0.5)
    for start, part in form[1:]:
        low.bass(start, part, ((0, 1, 0.7), (1, 3, 0.6), (2, 5, 0.7), (3, 6, 0.6)))
        strums.chords(start, part, "..x...x...x...x.", 64, length=0.3)
    sleepy = song.track(clarinet, -1, 0.1, 0.3)
    sleepy.melody(0, THEME, STRAIGHT, 0)
    sleepy.melody(8, BRIDGE, BOUNCY, 0, legato=0.7)
    quick = song.track(marimba, -2, 0.3, 0.25)
    quick.melody(16, THEME, BOUNCY, 1)
    sleepy.melody(16, SECOND, BOUNCY, 0, 0.75, legato=0.7)
    song.drum("brush", -15, 0.2).hits(0, 8, "....x.......x...")
    song.drum("wood", -18, -0.4, 0.2).hits(0, 24, "x.....x...x.....")
    song.drum("conga", -12, 0.3).hits(8, 16, "x..x..x.x..x..xo")
    song.drum("kick", -10, 0, 0.02).hits(8, 16, "x.......x.......")
    song.drum("shaker", -18, -0.25).hits(16, 8, "x-o-x-o-x-o-x-o-")
    return song


def dolphin() -> Song:
    """Leaps in the sun: bright and quick"""
    song = Song(122, 24, D, LYDIAN, room=2.0)
    waves = (1, 2, 1, 2, 6, 2, (4, 5), 1)
    form = ((0, waves), (8, BRIDGE_CHORDS), (16, waves))
    bass = song.track(double_bass, -6, 0, 0.05)
    sea = song.track(pad, -11, 0, 0.45)
    spray = song.track(marimba, -8, 0.4, 0.3)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1.3), (1.5, 1, 0.5), (2.5, 5, 1.2)))
        sea.chords(start, part, "x", 64)
        spray.arpeggio(start, part, (0, 1, 3, 2, 4, 3, 5, 3), 64, length=0.4)
    lead = song.track(flute, -1, -0.15, 0.35)
    lead.melody(0, THEME, SYNCOPATED, 1)
    violins = song.track(strings, -2, 0.1, 0.4)
    violins.melody(8, BRIDGE, SYNCOPATED, 1)
    violins.melody(16, THEME, SYNCOPATED, 1)
    lead.melody(16, SECOND, SYNCOPATED, 1, 0.9)
    song.drum("kick", -9, 0, 0.03).hits(0, 24, "x.....x...x.....")
    song.drum("clap", -16, 0.1, 0.25).hits(8, 16, "....x.......x...")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("cymbal", -18, -0.3, 0.4).hits(0, 24, "..x.|....|....|....")
    return song


def whale() -> Song:
    """Deep and wide: a very large heart in the ocean"""
    song = Song(80, 20, C, LYDIAN, room=3.2)
    deep = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, deep), (8, BRIDGE_CHORDS), (16, deep[4:]))
    ocean = song.track(warm_pad, -8, 0, 0.5)
    heart = song.track(sub_bass, -9, 0, 0.1)
    stars = song.track(bell, -14, 0.4, 0.5)
    for start, part in form:
        ocean.chords(start, part, "x", 58)
        heart.bass(start, part, ((0, 1, 1.8), (2, 5, 1.6)), -1)
        stars.arpeggio(start, part, (None, 2, None, 4, None, 3, None, 5), 70)
    voice = song.track(brass, -2, -0.1, 0.5)  # Of the whale
    voice.melody(0, THEME, STRAIGHT, -1)
    voice.melody(16, THEME[4:], STRAIGHT, 0)
    answer = song.track(strings, -3, 0.15, 0.5)
    answer.melody(8, BRIDGE, STRAIGHT, 1)
    answer.melody(4, SECOND[4:], STRAIGHT, 1, 0.6)
    answer.melody(16, SECOND[4:], STRAIGHT, 1, 0.8)
    song.drum("timpani", -12, 0, 0.35).hits(0, 20, "x.......|....|x.......|..o.")
    song.drum("cymbal", -17, -0.3, 0.5).hits(0, 20, "x...|....")
    return song


def rooster() -> Song:
    """Country dance before the sunrise, wide and bright at the end"""
    song = Song(116, 24, F, room=1.3)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    bass = song.track(pizzicato, -4, 0, 0.1)
    strums = song.track(guitar, -8, -0.35, 0.2)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.6), (1, 5, 0.5), (2, 1, 0.6), (3, 5, 0.5)))
        strums.chords(start, part, "..x...x...x...xo", 65, length=0.25)
    first = song.track(clarinet, -1, 0.1, 0.2)
    first.melody(0, THEME, BOUNCY, 0, legato=0.6)
    second = song.track(flute, -2, -0.15, 0.3)
    second.melody(8, BRIDGE, BOUNCY, 1, legato=0.7)
    sun = song.track(brass, -2, 0.1, 0.35)
    sun.melody(16, THEME, STRAIGHT, 0)
    sun.melody(12, ((5,), (6,), (7,), (8,)), STRAIGHT, -1, 0.7)
    second.melody(16, SECOND, BOUNCY, 1, 0.8)
    song.drum("wood", -17, 0.4, 0.15).hits(0, 24, "x.x.o.x.x.x.o.xx")
    song.drum("kick", -9, 0, 0.02).hits(0, 24, "x.......x.......")
    song.drum("brush", -13, 0.15).hits(0, 24, "....x.......x..o")
    song.drum("clap", -15, -0.2, 0.2).hits(16, 8, "....x.......x...")
    song.drum("cymbal", -16, 0, 0.4).hits(8, 8, "|".join(["."] * 7) + "|..x.")
    return song


def shoal() -> Song:
    """Breathing under the sea, a thousand small fishes around"""
    song = Song(72, 16, D, LYDIAN, room=3.2)
    calm = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, calm), (8, BRIDGE_CHORDS))
    breath = song.track(warm_pad, -8, 0, 0.5)
    fishes = song.track(celesta, -10, 0.4, 0.5)
    deep = song.track(deep_marimba, -7, -0.35, 0.4)
    for start, part in form:
        breath.chords(start, part, "x", 60)
        fishes.arpeggio(start, part, (0, 2, 4, 3, 5, 4, 2, 3), 74, length=0.4)
        deep.arpeggio(start, part, (0, None, 2, None, 1, None, 2, None), 55)
    lead = song.track(harp, 0, 0.1, 0.5)
    lead.melody(0, THEME, STRAIGHT, 1)
    wind = song.track(flute, -3, -0.1, 0.5)
    wind.melody(8, BRIDGE, STRAIGHT, 1, 0.9)
    lead.melody(8, ((), (5, 8, 5), (), (6, 8, 6)) * 2, STRAIGHT, 0, 0.7)
    song.drum("heart", -14, 0, 0.1).hits(0, 16, "x.......o.......")
    return song


def fox() -> Song:
    """Light steps along the river, in the rain"""
    song = Song(108, 24, C, MINOR, room=2.0)
    woods = (1, 6, 3, 7, 1, 6, (4, 5), 1)
    clearing = (6, 3, 4, 1, 6, 3, 4, 5)
    form = ((0, woods), (8, clearing), (16, woods))
    steps = song.track(pizzicato, -5, 0, 0.15)
    river = song.track(harp, -9, -0.4, 0.45)
    rain = song.track(celesta, -14, 0.45, 0.45)
    for start, part in form:
        steps.bass(start, part, ((0, 1, 0.5), (1.5, 5, 0.4), (2, 8, 0.5), (3, 5, 0.4)))
        river.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1), 62, length=0.7)
        rain.arpeggio(start, part, (None, 4, None, None, 3, None, 5, None), 76)
    lead = song.track(clarinet, -1, 0.1, 0.35)
    lead.melody(0, THEME, BOUNCY, 1, legato=0.7)
    violins = song.track(strings, -3, -0.1, 0.45)
    violins.melody(8, BRIDGE, STRAIGHT, 1)
    lead.melody(16, THEME, STRAIGHT, 1)
    violins.melody(16, SECOND, STRAIGHT, 1, 0.8)
    song.drum("shaker", -20, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("tom", -13, -0.1, 0.25).hits(8, 16, "x.....o.x.......")
    song.drum("brush", -17, -0.25).hits(0, 24, "....x.......x...")
    return song


def snails() -> Song:
    """A very serious race, for very small racers"""
    song = Song(138, 32, F, swing=0.6, room=1.1)
    form = ((0, THEME_CHORDS), (8, THEME_CHORDS), (16, BRIDGE_CHORDS))
    form += ((24, THEME_CHORDS),)
    bass = song.track(tuba, -4, 0, 0.08)
    off = song.track(pizzicato, -8, 0.35, 0.15)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.5), (2, 5, 0.5)))
        off.chords(start, part, "....x.......x...", 68, length=0.25)
    lead = song.track(clarinet, -1, -0.1, 0.2)
    lead.melody(0, THEME, BOUNCY, 1, legato=0.5)
    small = song.track(music_box, -3, 0.3, 0.3)
    small.melody(8, THEME, BOUNCY, 1)
    horns = song.track(brass, -3, 0.1, 0.25)
    horns.melody(16, BRIDGE, SYNCOPATED, 0, legato=0.6)
    horns.melody(24, THEME, SYNCOPATED, 0, legato=0.6)
    lead.melody(24, SECOND, BOUNCY, 1, 0.8, legato=0.5)
    song.drum("snare", -15, 0.1, 0.1).hits(0, 32, "o.o.x.oo|o.o.x.xx")
    song.drum("kick", -9, 0, 0.02).hits(0, 32, "x.......x.......")
    song.drum("wood", -17, -0.4, 0.1).hits(0, 32, "x.x.x.x.x.x.x.xx")
    song.drum("clap", -16, 0.25, 0.15).hits(24, 8, "....x.......x...")
    return song


def mushroom() -> Song:
    """Bouncing between the drops"""
    song = Song(112, 24, B_FLAT, LYDIAN, swing=0.62, room=2.0)
    moss = (1, 2, 1, 6, 1, 2, (4, 5), 1)
    form = ((0, moss), (8, BRIDGE_CHORDS), (16, moss))
    bounce = song.track(deep_marimba, -5, 0, 0.2)
    drops = song.track(celesta, -12, 0.4, 0.45)
    fog = song.track(warm_pad, -13, 0, 0.5)
    for start, part in form:
        bounce.bass(start, part, ((0, 1, 0.6), (1.5, 5, 0.4), (2, 8, 0.8)), -1)
        drops.arpeggio(
            start, part, (None, 4, None, 3, None, None, 5, 2), 76, length=0.3
        )
        fog.chords(start, part, "x", 62)
    lead = song.track(marimba, 0, -0.1, 0.3)
    lead.melody(0, THEME, BOUNCY, 1)
    lead.melody(16, THEME, BOUNCY, 1)
    wind = song.track(flute, -3, 0.15, 0.4)
    wind.melody(8, BRIDGE, BOUNCY, 1, legato=0.7)
    wind.melody(16, SECOND, BOUNCY, 1, 0.85, legato=0.7)
    song.drum("wood", -16, -0.4, 0.3).hits(0, 24, "x...o.x...x.o...")
    song.drum("conga", -14, 0.3).hits(0, 24, "..x...x...x..xo.")
    song.drum("heart", -12, 0, 0.05).hits(8, 16, "x.......x.......")
    return song


def elephant() -> Song:
    """Large feet, soft heart, red evening"""
    song = Song(88, 20, D, MIXOLYDIAN, room=1.9)
    plain = (1, 1, 7, 4, 1, 1, (4, 5), 1)
    form = ((0, plain), (8, BRIDGE_CHORDS), (16, plain[4:]))
    steps = song.track(tuba, -4, 0, 0.15)
    wood = song.track(marimba, -9, -0.4, 0.25)
    sky = song.track(strings, -12, 0, 0.45)
    for start, part in form:
        steps.bass(start, part, ((0, 1, 1.1), (1, 1, 0.5), (2, 5, 1.1), (3, 3, 0.5)))
        wood.arpeggio(start, part, (0, 2, None, 3, 1, None, 2, None), 60, length=0.4)
        sky.chords(start, part, "x", 62)
    lead = song.track(brass, -2, 0.1, 0.3)
    lead.melody(0, THEME, STRAIGHT, 0, legato=0.8)
    small = song.track(flute, -3, -0.15, 0.35)
    small.melody(8, BRIDGE, STRAIGHT, 1)
    lead.melody(16, THEME[4:], STRAIGHT, 0, legato=0.8)
    small.melody(16, SECOND[4:], STRAIGHT, 1, 0.8)
    song.drum("tom", -8, 0, 0.15).hits(0, 20, "x...o...x...o...")
    song.drum("tumba", -11, -0.3).hits(0, 20, "..x..xx...x..x.o")
    song.drum("conga", -13, 0.35).hits(4, 16, "x.ox..x.x.ox..xo")
    song.drum("shaker", -18, 0.25).hits(0, 20, "x-o-x-o-x-o-x-o-")
    return song


DESERT = (0, 1, 4, 5, 7, 8, 11)


def camel() -> Song:
    """A caravan under the stars"""
    song = Song(92, 24, D, DESERT, room=2.2)
    sand = (1, 1, 4, 1, 1, 6, 2, 1)
    dune = (4, 1, 4, 1, 6, 4, 2, 1)
    form = ((0, sand), (8, dune), (16, sand))
    bass = song.track(double_bass, -5, 0, 0.1)
    oud = song.track(pluck, -7, -0.35, 0.2)
    wind = song.track(warm_pad, -14, 0, 0.5)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.9), (1.5, 1, 0.4), (2.5, 5, 0.9)))
        oud.arpeggio(start, part, (0, None, 1, 2, None, 2, 1, None), 60, length=0.5)
        wind.chords(start, part, "x", 60)
    lead = song.track(clarinet, -1, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1)
    strings_lead = song.track(strings, -3, -0.1, 0.4)
    strings_lead.melody(8, BRIDGE, STRAIGHT, 0)
    oud_lead = song.track(pluck, -1, 0.2, 0.3)
    oud_lead.melody(16, THEME, STRAIGHT, 1)
    lead.melody(16, SECOND, STRAIGHT, 1, 0.75)
    song.drum("tumba", -9, 0, 0.15).hits(0, 24, "x..o..x.x..o....")
    song.drum("conga", -14, 0.3).hits(0, 24, "..x..xo...x..xxo")
    song.drum("bells", -21, -0.35, 0.3).hits(0, 24, "x...x...x...x...")
    return song


def zebra() -> Song:
    """Black keys, white keys"""
    song = Song(126, 24, C, swing=0.64, room=1.1)
    keys = (1, 6, 2, 5, 1, 6, (2, 5), 1)
    form = ((0, keys), (8, BRIDGE_CHORDS), (16, keys))
    walk = song.track(double_bass, -4, 0, 0.05)
    left = song.track(electric_piano, -8, -0.3, 0.15)
    for start, part in form:
        walk.bass(start, part, ((0, 1, 0.9), (1, 3, 0.9), (2, 5, 0.9), (3, 6, 0.9)))
        left.chords(start, part, "..x...x.....x...", 64, length=0.25)
    right = song.track(electric_piano, 0, 0.15, 0.2)
    right.melody(0, THEME, SYNCOPATED, 1, legato=0.7)
    right.melody(8, BRIDGE, BOUNCY, 1, legato=0.7)
    answer = song.track(clarinet, -3, -0.1, 0.25)
    answer.melody(16, THEME, SYNCOPATED, 1, legato=0.8)
    right.melody(16, SECOND, SYNCOPATED, 1, 0.9, legato=0.7)
    song.drum("hat", -18, 0.3).hits(0, 24, "x...x.o.x...x.o.")
    song.drum("brush", -13, 0.1).hits(0, 24, "....x.......x...")
    song.drum("kick", -10, 0, 0.02).hits(0, 24, "x.....o.x.......")
    song.drum("rim", -17, -0.3).hits(8, 16, "..x...x...x...x.")
    return song


def portal() -> Song:
    """The theme, plainly, in the magic tunnel. Twice faster: the whole theme in 16 s"""
    song = Song(120, 8, F, room=3.2)
    lead = song.track(celesta, 0, 0, 0.35)
    lead.melody(0, THEME, STRAIGHT, 1)
    low = song.track(bell, -7, 0.2, 0.5)
    low.melody(0, THEME, STRAIGHT, 0)
    clouds = song.track(pad, -7, 0, 0.5)
    clouds.chords(0, THEME_CHORDS, "x", 64)
    shimmer = song.track(harp, -14, -0.35, 0.5)
    shimmer.arpeggio(0, THEME_CHORDS, (0, 1, 2, 3, 2, 1, 2, 3), 57)
    glitter = song.track(music_box, -22, 0.45, 0.8)
    glitter.arpeggio(0, THEME_CHORDS, (None, 5, 4, 3) * 2, 76, length=0.5)
    song.track(sub_bass, -10, 0, 0.1).bass(0, THEME_CHORDS, ((0, 1, 3.5),), -1)
    song.drum("cymbal", -21, 0, 0.5).hits(0, 8, "....|....|....|..x.")
    return song


def finale() -> Song:
    """Everybody is there: the theme, the bridge, then the theme again with everything"""
    song = Song(112, 24, F, room=1.8)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    bass = song.track(double_bass, -5, 0, 0.05)
    violins = song.track(strings, -8, 0, 0.35)
    bounce = song.track(pizzicato, -11, 0.4, 0.25)
    waves = song.track(harp, -14, -0.45, 0.35)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.9), (1.5, 1, 0.4), (2, 5, 0.9), (3, 8, 0.8)))
        violins.chords(start, part, "x", 64)
        bounce.chords(start, part, "..x...x...x...x.", 69, length=0.2)
        waves.arpeggio(start, part, (0, 1, 2, 3, 2, 1, 2, 1), 57)
    horns = song.track(brass, -4, -0.1, 0.3)
    horns.melody(0, THEME, STRAIGHT, 0, legato=0.85)
    bells = song.track(celesta, -1, 0.15, 0.3)
    bells.melody(0, THEME, STRAIGHT, 1, 0.8)
    wind = song.track(flute, -5, 0.1, 0.35)
    wind.melody(8, BRIDGE, STRAIGHT, 1)
    horns.melody(8, ((), (5, 8, 5), (), (6, 8, 6)) * 2, STRAIGHT, -1, 0.7)
    horns.melody(16, THEME, STRAIGHT, 0, legato=0.85)
    horns.melody(16, SECOND, STRAIGHT, 0, 0.55, legato=0.85)
    bells.melody(16, THEME, STRAIGHT, 1)
    wind.melody(
        16, ((8,), (10,), (11,), (9,), (8,), (10,), (9,), (8,)), STRAIGHT, 1, 0.7
    )
    chimes = song.track(bell, -9, -0.25, 0.4)
    chimes.melody(16, ((8,), (6,), (8,), (5,), (8,), (6,), (6,), (8,)), STRAIGHT, 0)
    song.drum("kick", -8, 0, 0.04).hits(0, 24, "x.......x.......")
    song.drum("snare", -14, 0.05, 0.2).hits(0, 24, "....x.......x...|....x.......x.oo")
    song.drum("clap", -15, -0.25, 0.2).hits(16, 8, "....x.......x...")
    song.drum("bells", -20, 0.35, 0.2).hits(0, 24, "x.o.x.o.x.o.x.o.")
    song.drum("timpani", -10, -0.1, 0.25).hits(0, 24, "|".join(["."] * 7) + "|x...x.xx")
    song.drum("cymbal", -16, 0, 0.3).hits(0, 24, "|".join(["."] * 7) + "|..x.")
    return song


PIECES = {
    piece.__name__: piece
    for piece in (
        moto,
        train,
        bunny,
        fruit,
        unicorn,
        butterfly,
        penguin,
        turtle,
        frog,
        fireflies,
        rocket,
        plane,
        bird,
        scooter,
        express,
        tightrope,
        snow,
        roofs,
        savanna,
        surf,
        dino,
        giant,
        pizza,
        weather,
        paint,
        panda,
        raindrop,
        koala,
        dolphin,
        whale,
        rooster,
        shoal,
        fox,
        snails,
        mushroom,
        elephant,
        camel,
        zebra,
        portal,
        finale,
    )
}


def save(signal: np.ndarray, path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE)]
    command += ["-ac", "2", "-i", "-", "-c:a", "libvorbis", "-q:a", QUALITY, str(path)]
    subprocess.run(command, input=signal.T.astype("<f4").tobytes(), check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("pieces", nargs="*", help=", ".join(PIECES))
    parser.add_argument("-o", "--output", type=Path, default=FOLDER)
    args = parser.parse_args()
    for name in args.pieces or PIECES:
        start = time.perf_counter()
        music = PIECES[name]().mix()
        save(music, args.output / f"music_{name}.ogg")
        rms = 10 * np.log10((music**2).mean())
        print(
            f"{name}: {music.shape[1] / RATE:.1f} s, RMS {rms:.1f} dBFS, "
            f"peak {np.abs(music).max():.2f} ({time.perf_counter() - start:.0f} s)"
        )

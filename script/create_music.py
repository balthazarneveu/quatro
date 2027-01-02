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
from pathlib import Path
from typing import Callable, Dict, List, Sequence, Tuple, Union

import numpy as np
from world_instruments import DRUMS as WORLD_DRUMS
from world_instruments import (
    RATE,
    accordion,
    balafon,
    banjo,
    barrel_organ,
    choir,
    didgeridoo,
    dizi,
    double_reed,
    envelope,
    fiddle,
    frequency,
    guzheng,
    handpan,
    harmonica,
    kalimba,
    log_drum,
    mandolin,
    ney,
    noise,
    ocarina,
    oscillate,
    oud,
    power_chord,
    puff,
    ragtime_piano,
    rock_guitar,
    singers,
    soft_harmonics,
    steel_pan,
    struck,
    surf_guitar,
    sweep,
    talking_drum,
    theremin,
    times,
    toy_piano,
    ukulele,
    vibrato,
    water_drop,
    whale_voice,
    whistle,
)

FOLDER = Path(__file__).parent.parent / "assets" / "sounds" / "music"
LOUDNESS = -21.0  # dBFS, weighted like the ear does
PEAK = 0.84  # -1.5 dBFS
QUALITY, LOW_QUALITY = "3", "2"  # The second one when the file is too large
MAX_SIZE = 690 * 1024  # bytes

MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
LYDIAN, MIXOLYDIAN = (0, 2, 4, 6, 7, 9, 11), (0, 2, 4, 5, 7, 9, 10)
DORIAN, HARMONIC_MINOR = (0, 2, 3, 5, 7, 9, 10), (0, 2, 3, 5, 7, 8, 11)
HIJAZ = (0, 1, 4, 5, 7, 8, 10)
F, C, D, B_FLAT, A = 65, 60, 62, 58, 57  # MIDI notes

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
RAG: Rhythm = {4: (0.75, 1, 0.75, 1.5), 3: (0.75, 1.25, 2), 1: (2.5,)}
EIGHTHS: Rhythm = {count: (0.5,) * count for count in range(1, 9)}
EIGHTHS.update({1: (3,), 2: (2, 2), 4: (1, 1, 1, 1)})
SIX: Rhythm = {6: (0.5,) * 6}
THIRD = 1 / 3
TWELVE: Rhythm = {  # 12/8: each beat has three parts
    4: (1, 2 * THIRD, 4 * THIRD, 1),
    3: (4 * THIRD, 2 * THIRD, 2),
    2: (5 * THIRD, 7 * THIRD),
    1: (3,),
}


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
    **WORLD_DRUMS,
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

    def note(self, beat, note, duration, velocity=1.0, **style) -> None:
        """duration: in beats. style: options of the instrument"""
        seconds = round(duration * 60 / self.song.tempo, 3)
        key = (note, seconds, *style.values())
        if key not in self.cache:
            self.cache[key] = self.instrument(frequency(note), seconds, **style)
        self.add(beat, self.cache[key], velocity)

    def ornament(self, mark, beat, degree, octave, duration, velocity) -> None:
        """g, u: short note before, from above or from under. b: the note slides up.
        t: tremolo, faster and louder. o: with the lower octave"""
        note = self.song.note(degree, octave)
        if mark == "b":
            return self.note(beat, note, duration, velocity, bend=-2.0)
        if mark == "t" and duration > 0.7:
            count = max(3, round(duration * 60 / self.song.tempo / 0.095))
            for index in range(count):
                loud = velocity * (1 if index == 0 else 0.45 + 0.4 * index / count)
                place = beat + index * duration / count
                self.note(place, note, duration / count, loud)
            return
        if mark in "gu":
            other = self.song.note(degree + (1 if mark == "g" else -1), octave)
            early = 0.07 * self.song.tempo / 60  # 70 ms
            self.note(beat - early, other, early, 0.6 * velocity)
        elif mark == "o":
            self.note(beat, note - 12, duration, 0.6 * velocity)
        self.note(beat, note, duration, velocity)

    def glissando(self, beat, degrees, duration, octave=0, velocity=0.5) -> None:
        """One hand over all the strings: faster and louder at the end"""
        degrees = list(degrees)
        for index, degree in enumerate(degrees):
            ratio = index / len(degrees)
            place = beat + duration * ratio**0.8
            note = self.song.note(degree, octave)
            self.note(place, note, 1.0, velocity * (0.5 + 0.5 * ratio))

    # Ways of playing. bars: number of the first one, then content of each bar
    def melody(
        self,
        start,
        bars,
        rhythm: Rhythm,
        octave=0,
        velocity=1.0,
        legato=0.95,
        shift=0,
        marks=".",
    ) -> None:
        """Degrees of the scale.

        Args:
            shift: play some degrees higher, like a second voice
            marks: ornaments of the notes, again and again: see `ornament`
        """
        song = self.song
        count = 0
        for index, degrees in enumerate(bars):
            beat = (start + index) * song.beats
            for rank, (degree, length) in enumerate(
                zip(degrees, rhythm[len(degrees)] if degrees else ())
            ):
                accent = 1.0 if rank == 0 else 0.86
                # The phrases grow towards their middle
                accent *= 0.9 + 0.14 * np.sin(np.pi * ((index % 4) + 0.5) / 4)
                if degree is not None:
                    mark = marks[count % len(marks)]
                    args = octave, length * legato, velocity * accent
                    self.ornament(mark, beat, degree + shift, *args)
                    count += 1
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
    """Rock on the highway: a palm on the strings, then the guitar sings"""
    song = Song(116, 24, C, MIXOLYDIAN, room=1.0)
    groove = (1, 1, 4, 1, 1, 7, (4, 5), 1)
    bridge = (4, 4, 1, 1, 4, 4, 7, 5)
    form = ((0, groove), (8, bridge), (16, groove))
    bass = song.track(funk_bass, -6, 0, 0.03)
    riff = song.track(power_chord, -9, -0.35, 0.12)
    keys = song.track(electric_piano, -12, 0.4, 0.2)
    engine = ((0, 1, 0.4), (0.5, 1, 0.3), (1, 1, 0.3), (1.5, 1, 0.3), (2, 1, 0.4))
    engine += ((2.5, 1, 0.3), (3, 5, 0.3), (3.5, 7, 0.3))
    chug = ((0, 1, 0.5), (0.75, 1, 0.15), (1.5, 1, 0.3), (2, 1, 0.15), (2.5, 1, 0.3))
    chug += ((3, 1, 0.15), (3.5, 1, 0.3))
    for start, chords in form:
        bass.bass(start, chords, engine)
        riff.bass(start, chords, chug, -1)
        keys.chords(start, chords, "....x..o....x.o.", 64, length=0.2)
    lead = song.track(rock_guitar, -2, 0.1, 0.25)
    lead.melody(0, THEME, SYNCOPATED, 0, legato=0.9, marks="..b.")
    lead.melody(8, BRIDGE, SYNCOPATED, 0, 0.9, 0.8, marks="b...")
    lead.melody(16, THEME, SYNCOPATED, 1, 0.9, legato=0.9, marks="b...b.")
    answer = song.track(rock_guitar, -6, 0.45, 0.25)  # A second guitar
    answer.melody(16, SECOND, SYNCOPATED, 1, 0.9, 0.85)
    answer.melody(0, ((), (), (), (None, 8, 7, 5)) * 2, EIGHTHS, 0, legato=0.8)
    song.drum("kick", -6, 0, 0.02).hits(0, 24, "x.....x.x.......|x.....x.x..o....")
    song.drum("snare", -9, 0.05).hits(0, 24, "....x.......x..-|....x..-....x...")
    song.drum("hat", -18, 0.3, 0.05).hits(0, 24, "x.o.x.o.x.o.x.o.")
    song.drum("cymbal", -19, -0.2, 0.3).hits(0, 24, "|".join(["."] * 7) + "|..x.")
    song.drum("tom", -10, -0.3).hits(7, 17, "........o.o.oxxx|" + "|".join(["."] * 7))
    return song


def train() -> Song:
    """Calm: the accordion breathes in, breathes out. The brushes are the wheels"""
    song = Song(80, 16, B_FLAT, room=2.0)
    chords = (1, 6, 4, 5, 1, 6, (2, 5), 1)
    bridge = (4, 1, 2, 6, 4, 1, 2, 5)
    breath = song.track(accordion, -12, 0.25, 0.3, cutoff=1400)
    strums = song.track(guitar, -8, -0.3, 0.3)
    bass = song.track(double_bass, -7, 0.1, 0.06)
    for start, part in ((0, chords), (8, bridge)):
        breath.chords(start, part, "x", 60, length=3.6)
        strums.arpeggio(start, part, (0, 1, 2, 1, 3, 2, 1, 2), 58, length=0.5)
        bass.bass(start, part, ((0, 1, 1.4), (2, 5, 0.9), (3.5, 5, 0.4)))
    lead = song.track(flute, -3, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1, 0.9)
    answer = song.track(accordion, -3, -0.15, 0.3)
    answer.melody(8, BRIDGE, STRAIGHT, 0, marks="g.......")
    answer.melody(3, ((None, 8, 7, 5), (), (), (), (None, 3, 2, 1)), STRAIGHT, 0, 0.7)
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
    """Swinging in the pond: banjo, clarinet, and the very low voice of the big frog"""
    song = Song(112, 24, C, swing=0.64, room=1.0)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    walk = ((0, 1, 0.8), (1, 3, 0.8), (2, 5, 0.8), (3, 6, 0.8))
    bass = song.track(double_bass, -6, 0.05, 0.06)
    strums = song.track(banjo, -10, -0.35, 0.15)
    for start, part in form:
        bass.bass(start, part, walk)
        strums.arpeggio(start, part, (0, 2, 3, 1, 0, 2, 3, 2), 64, length=0.3)
    lead = song.track(clarinet, -2, 0.1, 0.25)
    lead.melody(0, THEME, SYNCOPATED, 0, legato=0.75, marks="g.....")
    lead.melody(16, THEME, SYNCOPATED, 0, legato=0.75, marks="..g...")
    plucks = song.track(banjo, -2, -0.1, 0.2)
    plucks.melody(8, BRIDGE, SYNCOPATED, 1, marks="u..")
    plucks.melody(0, ((), (), (), (None, 3, 5, 8)) * 2, BOUNCY, 1, 0.8)
    low = song.track(tuba, -7, 0.25, 0.15)  # The big frog answers
    low.melody(8, ((), (1, 1, 5), (), (6, 6, 3)) * 2, SYNCOPATED, -1, 1, 0.4)
    vibes = song.track(marimba, -8, 0.35, 0.3)
    vibes.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    drops = song.track(water_drop, -13, 0.4, 0.4)
    drops.melody(0, ((None, 5, None, 8), (), (None, None, 6, 3), ()) * 6, BOUNCY, 1)
    song.drum("hat", -19, 0.3, 0.08).hits(0, 24, "x...x.o.x...x.o.")
    song.drum("brush", -14, -0.15).hits(0, 24, "....x.......x...")
    song.drum("guiro", -18, 0.45).hits(0, 24, "......x.......x.|..x...........x.")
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
    """Wonder of the space: a theremin sings above the machines, in lydian mode"""
    song = Song(104, 24, F, LYDIAN, room=2.6)
    space = (1, 3, 2, 5, 1, 6, (2, 5), 1)
    bridge = (2, 1, 2, 6, 2, 1, 2, 5)
    form = ((0, space), (8, bridge), (16, space))
    engine = song.track(sequencer, -8, -0.3, 0.3)
    sky = song.track(pad, -10, 0, 0.45)
    low = song.track(sub_bass, -8, 0, 0.05)
    for start, part in form:
        engine.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1) * 2, 58, length=0.3)
        sky.chords(start, part, "x", 64)
        low.bass(start, part, ((0, 1, 1.4), (1.5, 1, 0.9), (2.5, 5, 1.3)), -1)
    lead = song.track(theremin, -2, 0.1, 0.45)
    lead.melody(0, THEME, STRAIGHT, 0)
    lead.melody(16, THEME, STRAIGHT, 1, 0.85)
    bells = song.track(bell, -4, 0.2, 0.5)
    climb = ((4, 6, 8, 6), (5, 3, 5), (2, 4, 6, 8), (3, 1, 3))
    bells.melody(8, climb + ((4, 6, 8, 9), (10, 9, 8, 5), (6, 8, 6, 4), (5,)), STRAIGHT)
    bells.melody(16, SECOND, STRAIGHT, 1, 0.6)
    lead.melody(12, ((8,), (10,), (9,), (5,)), STRAIGHT, 0, 0.6)
    beeps = song.track(sequencer, -15, 0.5, 0.5)  # Signals of the satellites
    beeps.melody(3, ((8, 8, 12, 8, None, None, None, None), (), (), ()) * 5, EIGHTHS, 1)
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
    """In the street: a mouth makes the drums, the record scratches"""
    song = Song(104, 24, F, swing=0.56, room=0.8)
    sunny = (1, 5, 6, 4, 1, 5, (2, 5), 1)
    form = ((0, sunny), (8, BRIDGE_CHORDS), (16, sunny))
    bass = song.track(funk_bass, -4, 0, 0.03)
    keys = song.track(electric_piano, -9, 0.35, 0.2)
    wah = song.track(guitar, -11, -0.4, 0.12)
    line = ((0, 1, 0.5), (0.75, 1, 0.2), (1.5, 8, 0.2), (2, 7, 0.2), (2.5, 5, 0.4))
    line += ((3.25, 3, 0.2), (3.5, 5, 0.3))
    for start, part in form:
        bass.bass(start, part, line)
        keys.chords(start, part, "x.....x...o.....", 64, length=0.5)
        wah.chords(start, part, "..xo..x.o.xo..xo", 69, length=0.12)
    bells = song.track(marimba, -3, -0.15, 0.2)
    bells.melody(0, THEME, SYNCOPATED, 1)
    horns = song.track(brass, -4, 0.15, 0.2)
    horns.melody(8, BRIDGE, SYNCOPATED, 0, legato=0.55)
    horns.melody(4, ((), (), (), (None, 5, 8, 8)), BOUNCY, 0, 0.8, 0.3)
    lead = song.track(synth, -3, 0.1, 0.2)
    lead.melody(16, THEME, SYNCOPATED, 1, 0.9, legato=0.8)
    bells.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    mouth = "x......xx.x.....|x......xx...x...|x......xx.x.....|x..x...x....x.x."
    song.drum("mouth_kick", -5, 0, 0.02).hits(0, 24, mouth)
    song.drum("mouth_snare", -9, 0.1).hits(0, 24, "....x.......x...|....x.......x.-o")
    song.drum("mouth_hat", -16, 0.25).hits(0, 24, "x.o.x.oox.o.x.oo")
    song.drum("scratch", -13, -0.35).hits(3, 21, "........x.xox...|.|.|.")
    song.drum("clap", -15, -0.2).hits(16, 8, "....x.......x...")
    return song


def express() -> Song:
    """A train at full speed: harmonica, banjo, and a washboard for the rails"""
    song = Song(138, 32, C, MIXOLYDIAN, room=1.0)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    form += ((24, BRIDGE_CHORDS),)
    bass = song.track(double_bass, -4, 0.05, 0.04)
    chug = song.track(guitar, -10, -0.35, 0.12)
    roll = song.track(banjo, -9, 0.4, 0.12)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.8), (1, 3, 0.8), (2, 5, 0.8), (3, 6, 0.8)))
        chug.chords(start, part, "..x...x...x...xo", 64, length=0.2)
        roll.arpeggio(start, part, (0, 1, 2, 3, 1, 2, 3, 2), 65, length=0.3)
    lead = song.track(harmonica, -1, 0.1, 0.25)
    lead.melody(0, THEME, SYNCOPATED, 1, legato=0.85, marks="b.....b")
    lead.melody(24, BRIDGE, SYNCOPATED, 1, legato=0.8, marks="b...")
    strings_lead = song.track(fiddle, -2, -0.15, 0.25)
    strings_lead.melody(8, BRIDGE, SYNCOPATED, 1, 0.9, 0.8, marks="g...")
    strings_lead.melody(16, THEME, SYNCOPATED, 1, legato=0.8, marks="g...")
    lead.melody(16, SECOND, SYNCOPATED, 1, 0.85, legato=0.8)
    # The locomotive whistles: two notes together
    call = song.track(harmonica, -9, 0.3, 0.6)
    for bar in (15, 31):
        call.chords(bar, (5,), "x.xx....", 72, length=0.9)
    song.drum("washboard", -12, 0.15, 0.1).hits(0, 32, "x-o-x-oox-o-x-oo")
    song.drum("brush", -15, -0.2, 0.1).hits(0, 32, "xoxxxoxxxoxxxoxx")
    song.drum("stomp", -8, 0, 0.03).hits(0, 32, "x.......x.......")
    song.drum("clap", -17, -0.3, 0.15).hits(16, 16, "....x.......x...")
    return song


def tightrope() -> Song:
    """Circus on tiptoe: the barrel organ of the merry-go-round"""
    song = Song(96, 24, F, beats=3, room=1.6)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    low = song.track(tuba, -7, 0, 0.1)
    steps = song.track(pizzicato, -8, -0.3, 0.25)
    pipes = song.track(barrel_organ, -12, 0.4, 0.25)
    for start, part in form:
        low.bass(start, part, ((0, 1, 0.6),))
        steps.chords(start, part, ".xx", 64, length=0.3)
        pipes.chords(start, part, ".xx", 67, length=0.35)
    lead = song.track(barrel_organ, -2, 0.1, 0.3)
    lead.melody(0, THEME, WALTZ, 0, legato=0.8, marks="g......")
    lead.melody(16, THEME, WALTZ, 0, legato=0.8, marks="g...")
    box = song.track(music_box, -4, 0.3, 0.4)
    box.melody(16, THEME, WALTZ, 1)
    box.melody(0, ((), (None, 8, 10), (), (None, 9, 12)) * 2, WALTZ, 1, 0.7)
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
    """Musette for the cats of the old town, at night"""
    song = Song(138, 48, D, HARMONIC_MINOR, beats=3, room=1.6)
    prowl = (1, 1, 4, 1, 6, 4, 5, 1)
    warm = (4, 1, 6, 3, 4, 1, 2, 5)
    form = ((0, prowl), (8, prowl), (16, warm), (24, prowl), (32, warm), (40, prowl))
    bass = song.track(double_bass, -4, 0, 0.06)
    strums = song.track(guitar, -8, -0.35, 0.2)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1.5),))
        strums.chords(start, part, ".xx", 62, length=0.3)
    lead = song.track(accordion, -1, 0.1, 0.3)
    lead.melody(8, THEME, WALTZ, 0, legato=0.9, marks="g....g.")
    lead.melody(24, THEME, WALTZ, 1, 0.9, legato=0.9, marks="g...")
    lead.melody(40, THEME, WALTZ, 1, 0.9, legato=0.9, marks="..g.g..")
    gypsy = song.track(guitar, -3, -0.1, 0.25)
    gypsy.melody(0, ((1, 3, 5, 8, 7, 5), (), (4, 6, 8, 9, 8, 6), ()) * 2, EIGHTHS, 0)
    gypsy.melody(16, BRIDGE, WALTZ, 1, marks="u..")
    violin = song.track(fiddle, -3, 0.35, 0.35)
    violin.melody(32, BRIDGE, WALTZ, 1, 0.9, marks="g...")
    violin.melody(40, SECOND, WALTZ, 1, 0.75)
    violin.melody(26, ((None, 8, 7, 6, 5, 4), (3,)) * 3, EIGHTHS, 1, 0.5)
    song.drum("brush", -18, 0.2).hits(0, 48, "..x.o.")
    song.drum("heart", -12, 0, 0.05).hits(0, 48, "x.....")
    song.drum("triangle", -23, 0.5, 0.5).hits(0, 48, "x..|...|...|...")
    return song


def savanna() -> Song:
    """Wide plains: djembes, talking drum, balafon, and the voices of the village. 12/8"""
    song = Song(104, 24, F, room=1.6)
    plain = (1, 4, 1, 5, 1, 4, (2, 5), 1)
    form = ((0, plain), (8, BRIDGE_CHORDS), (16, plain))
    bass = song.track(log_drum, -6, 0, 0.08)
    wood = song.track(balafon, -6, -0.4, 0.2)
    thumbs = song.track(kalimba, -9, 0.45, 0.25)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1), (4 / 3, 5, 1), (2, 8, 1), (10 / 3, 5, 1)))
        order = (0, None, 2, 1, None, 2, 3, None, 2, 1, 2, None)
        wood.arpeggio(start, part, order, 60, length=0.5)
        # Two beats against three
        thumbs.arpeggio(start, part, (4, None, 3, None, 5, None) * 2, 69, length=0.5)
    lead = song.track(kalimba, -1, 0.1, 0.3)
    lead.melody(0, THEME[:3], TWELVE, 1, marks="..o...")
    lead.melody(4, THEME[4:7], TWELVE, 1, marks="..o...")
    village = song.track(singers, -3, 0, 0.35)  # They answer
    village.melody(3, ((5, 5, 3, 5),), TWELVE, 0, legato=0.8)
    village.melody(7, ((1, 3, 1, 1),), TWELVE, 0, legato=0.8)
    flutes = song.track(flute, -3, 0.15, 0.35)
    flutes.melody(8, BRIDGE, TWELVE, 1, marks="g...g")
    village.melody(8, ((), (8, 5), (), (6, 5)) * 2, TWELVE, 0, 0.8, 0.7)
    village.melody(16, THEME, TWELVE, 0, 0.9)
    village.melody(16, SECOND, TWELVE, 0, 0.7)
    lead.melody(16, THEME, TWELVE, 1)
    talk = song.track(talking_drum, -9, 0.3, 0.15)
    talk.melody(3, ((None, 5, 5, 8), (), (), (5, 8, 1)) * 5, TWELVE, -1)
    song.drum("djembe_bass", -7, -0.1, 0.1).hits(0, 24, "x.....x..x..")
    hands = "..xx.x..xx.x|..xx.x..xxxx"
    song.drum("djembe", -9, -0.3).hits(0, 24, hands)
    song.drum("djembe_slap", -13, 0.25).hits(0, 24, "...x.....x..|...x..x..x.x")
    song.drum("dundun", -11, 0.1, 0.1).hits(8, 16, "x....x...x..")
    song.drum("agogo", -20, 0.45, 0.2).hits(0, 24, "x.x.xx.x.x.x")  # Iron bell
    song.drum("shaker", -18, 0.2).hits(0, 24, "x-ox-ox-ox-o")
    return song


def surf() -> Song:
    """Ukulele on the beach, and the trembling guitar of the sixties on the wave"""
    song = Song(126, 24, C, MIXOLYDIAN, room=2.0)
    beach = (1, 1, 4, 1, 6, 4, (2, 5), 1)
    form = ((0, beach), (8, BRIDGE_CHORDS), (16, beach))
    bass = song.track(double_bass, -5, 0, 0.05)
    strums = song.track(ukulele, -6, -0.35, 0.2)
    line = ((0, 1, 0.8), (1.5, 1, 0.4), (2, 5, 0.8), (3, 6, 0.8))
    for start, part in form:
        bass.bass(start, part, line)
        strums.chords(start, part, "x..ox.o.x..ox.oo", 69, length=0.3)
    lead = song.track(surf_guitar, -1, 0.1, 0.5)
    lead.melody(0, THEME, SYNCOPATED, 0, marks="b.....")
    lead.melody(16, THEME, SYNCOPATED, 0, marks="t..b..")
    small = song.track(ukulele, 0, -0.2, 0.25)
    small.melody(8, BRIDGE, SYNCOPATED, 1, marks="u..")
    small.melody(16, SECOND, SYNCOPATED, 1, 0.8)
    beach_choir = song.track(choir, -9, 0.2, 0.45)
    beach_choir.melody(8, ((8,), (8,), (9,), (8,), (8,), (8,), (9,), (9,)), STRAIGHT, 0)
    # Falling, like the wave
    lead.melody(15, ((12, 10, 9, 8, 6, 5, 3, 2),), EIGHTHS, 0, 0.8)
    song.drum("kick", -8, 0, 0.02).hits(0, 24, "x.....x.x.......")
    song.drum("snare", -12, 0.05, 0.25).hits(0, 24, "....x..x....x...")
    song.drum("tom", -12, -0.3, 0.2).hits(7, 17, "........x.xxo.xx|" + ".|" * 6 + ".")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("cymbal", -17, -0.3, 0.4).hits(0, 24, "x|.|.|.")  # Waves
    return song


def dino() -> Song:
    """Heavy steps and light hearts: hollow trunks and big skins in the jungle"""
    song = Song(116, 24, F, MIXOLYDIAN, room=1.6)
    jungle = (1, 1, 7, 4, 1, 1, (4, 5), 1)
    form = ((0, jungle), (8, BRIDGE_CHORDS), (16, jungle))
    low = song.track(tuba, -5, 0, 0.12)
    trunks = song.track(log_drum, -5, -0.35, 0.2)
    for start, part in form:
        low.bass(start, part, ((0, 1, 0.7), (1, 5, 0.5), (2, 1, 0.7), (3, 5, 0.5)))
        trunks.arpeggio(start, part, (None, 1, 2, 0, None, 2, 3, 1), 58, length=0.4)
    lead = song.track(clarinet, -2, 0.1, 0.25)
    lead.melody(0, THEME, BOUNCY, 0, legato=0.6, marks="g.....")
    wind = song.track(ocarina, -2, -0.1, 0.3)
    wind.melody(16, THEME, BOUNCY, 1, legato=0.7, marks="g...")
    horns = song.track(brass, -3, -0.15, 0.4)  # The giants
    horns.melody(8, BRIDGE, STRAIGHT, -1)
    horns.melody(16, SECOND, STRAIGHT, 0, 0.7)
    wind.melody(8, ((), (None, 10, 12), (), (None, 10, 8)) * 2, BOUNCY, 1, 0.6, 0.4)
    song.drum("taiko", -8, 0, 0.2).hits(0, 24, "x.......o.......|x.......o...o...")
    song.drum("djembe_bass", -11, -0.3).hits(0, 24, "x..x..x.x..x..x.")
    song.drum("djembe", -12, 0.35).hits(0, 24, "..x...xo..x...xx")
    song.drum("low_woodblock", -17, 0.45).hits(0, 24, "x.x...x.x.x...x.")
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
    """Tarantella in the kitchen: trembling mandolins and tambourine, 6/8"""
    song = Song(132, 32, D, MINOR, beats=3, room=1.0)
    cook = (1, 1, 4, 1, 1, 4, 5, 1)
    sunny = (3, 7, 3, 7, 6, 4, 5, 5)
    form = ((0, cook), (8, sunny), (16, cook), (24, sunny))
    bass = song.track(double_bass, -4, 0, 0.05)
    strums = song.track(guitar, -8, -0.35, 0.15)
    squeeze = song.track(accordion, -13, 0.4, 0.2)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.9), (1.5, 5, 0.9)))
        strums.chords(start, part, ".xx.xx", 64, length=0.25)
        squeeze.chords(start, part, "x..o..", 64, length=0.5)
    first = song.track(mandolin, -1, -0.15, 0.25)
    second = song.track(mandolin, -4, 0.3, 0.25)
    first.melody(0, THEME, GALLOP, 1, marks="t..")
    first.melody(8, BRIDGE, GALLOP, 1, marks="t...t")
    second.melody(8, BRIDGE, GALLOP, 1, 0.8, shift=-2, marks="t...t")
    lead = song.track(accordion, -2, 0.1, 0.2)
    lead.melody(16, THEME, GALLOP, 1, legato=0.8, marks="g..")
    second.melody(16, SECOND, GALLOP, 1, 0.9)
    lead.melody(24, BRIDGE, GALLOP, 1, legato=0.8, marks="g...")
    first.melody(24, ((8, 6, 4, 6, 8, 11), (10, 8, 7, 8, 7, 5)) * 4, SIX, 1, 0.55)
    song.drum("riq", -15, 0.3, 0.15).hits(0, 32, "x.ox.o|x.oxoo")  # Tambourine
    song.drum("frame_tap", -13, -0.25).hits(0, 32, "x..o.o")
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
    """Splashes of colors: every instrument has its own. A toy piano leads them"""
    song = Song(120, 24, F, swing=0.6, room=1.2)
    play = (1, 6, 2, 5, 1, 6, (2, 5), 1)
    form = ((0, play), (8, BRIDGE_CHORDS), (16, play))
    bass = song.track(pizzicato, -3, 0, 0.12)
    keys = song.track(ukulele, -10, -0.35, 0.2)
    drops = song.track(water_drop, -12, 0.4, 0.35)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.5), (1, 3, 0.5), (2, 5, 0.5), (3, 3, 0.5)))
        keys.chords(start, part, "....x.......x.o.", 67, length=0.3)
        order = (None, 3, 4, None, None, 5, 3, None)
        drops.arpeggio(start, part, order, 69, length=0.3)
    first = song.track(toy_piano, -1, 0.1, 0.25)
    first.melody(0, THEME[:4], BOUNCY, 1)
    second = song.track(flute, -3, -0.15, 0.3)
    second.melody(4, THEME[4:], BOUNCY, 1, legato=0.7, marks="g...")
    horns = song.track(brass, -4, 0.15, 0.25)
    horns.melody(8, BRIDGE[:4], SYNCOPATED, 0, legato=0.6)
    first.melody(12, BRIDGE[4:], SYNCOPATED, 1)
    wood = song.track(marimba, -2, 0.3, 0.25)
    wood.melody(16, THEME, BOUNCY, 1, marks="o...")
    second.melody(16, SECOND, BOUNCY, 1, 0.8, legato=0.7)
    first.melody(16, ((), (None, 10, 8), (), (None, 9, 12)) * 2, BOUNCY, 1, 0.7)
    song.drum("kick", -8, 0, 0.02).hits(0, 24, "x.......x.......")
    song.drum("brush", -13, 0.15).hits(0, 24, "....x.......x..o")
    song.drum("guiro", -18, -0.3).hits(8, 16, "..x.......x...x.")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x..ox..ox..ox..o")
    return song


# The black keys of a piano, or nearly: 1, 2, 3, 5 and 6 only
GARDEN_THEME = ((1, 5, 6, 5), (3, 2, 3, 5), (6, 8, 9, 6), (5,))
GARDEN_THEME += ((1, 5, 6, 5), (3, 2, 3, 1), (3, 2, -1, -2), (1,))
GARDEN_SECOND = ((-2, 3, 3, 3), (1, -1, 1, 3), (3, 6, 6, 3), (2,))
GARDEN_SECOND += ((-2, 3, 3, 3), (1, -1, 1, -1), (-1, -1, -2, -2), (3,))
GARDEN_BRIDGE = ((6, 8, 10, 8), (9, 8, 6), (5, 6, 8, 6), (5, 3, 5))
GARDEN_BRIDGE += ((6, 8, 10, 12), (10, 9, 8, 6), (5, 6, 3, 2), (5,))
GARDEN_CHORDS = {  # Broken chords of the zither
    1: (1, 5, 8, 10, 9, 8, 5, 3),
    5: (-2, 2, 5, 9, 8, 5, 2, 5),
    6: (-1, 3, 6, 8, 10, 8, 6, 3),
}


def panda() -> Song:
    """Lanterns in the bamboos: guzheng and bamboo flute, on five notes"""
    song = Song(92, 24, C, room=2.4)
    form = (
        (1, 6, 1, 5, 1, 6, 5, 1) + (6, 1, 5, 1, 6, 1, 5, 5) + (1, 6, 1, 5, 1, 6, 5, 1)
    )
    waves = song.track(guzheng, -8, -0.4, 0.3)
    low = song.track(guzheng, -9, 0, 0.15)
    air = song.track(choir, -17, 0, 0.5)
    for bar, chord in enumerate(form):
        waves.melody(bar, (GARDEN_CHORDS[chord],), EIGHTHS, 0)
        low.melody(bar, ((GARDEN_CHORDS[chord][0],) * 2,), EIGHTHS, -1)
        root = chord if chord < 5 else chord - 7
        air.melody(bar, ((root,),), {1: (3.9,)}, 0)
        air.melody(bar, ((root + 4,),), {1: (3.9,)}, 0)
    lead = song.track(guzheng, -1, 0.1, 0.35)
    lead.melody(0, GARDEN_THEME, STRAIGHT, 1, marks="b..tg..t.b.tt")
    bamboo = song.track(dizi, -2, 0.2, 0.4)
    bamboo.melody(8, GARDEN_BRIDGE, STRAIGHT, 0, marks="g....g...")
    bamboo.melody(16, GARDEN_THEME, STRAIGHT, 1, 0.9, marks="g....g...")
    bamboo.melody(3, ((None, 8, 6, 5),), STRAIGHT, 0, 0.7)
    lead.melody(
        8, ((), (None, 6, 5), (), (None, 3, 2)) * 2, STRAIGHT, 1, 0.8, marks="t"
    )
    lead.melody(16, GARDEN_SECOND, STRAIGHT, 1, 0.8, marks="...t")
    # The hand sweeps over all the strings
    sweep_up = (-6, -5, -4, -2, -1, 1, 2, 3, 5, 6, 8, 9, 10, 12, 13, 15)
    for bar, notes in ((7, sweep_up), (15, sweep_up), (23, sweep_up[::-1])):
        lead.glissando(4 * bar + 2.6, notes, 1.35, 0, 0.4)
    song.drum("woodblock", -18, 0.4, 0.3).hits(
        0, 24, "x.....x...x.....|x.....x...x.x.o."
    )
    song.drum("low_woodblock", -18, -0.35, 0.3).hits(0, 24, "....x.......x...")
    song.drum("taiko", -13, -0.1, 0.25).hits(0, 24, "x.........o.....")
    song.drum("gong", -17, 0.15, 0.4).hits(0, 24, "x...|....|....|....")
    return song


def raindrop() -> Song:
    """Drops on the leaves, and a handpan played with the tips of the fingers"""
    song = Song(84, 20, B_FLAT, LYDIAN, room=3.0)
    sky = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, sky), (8, BRIDGE_CHORDS), (16, sky[4:]))
    light = song.track(pad, -12, 0, 0.5)
    drops = song.track(water_drop, -9, 0.4, 0.5)
    hands = song.track(handpan, -7, -0.3, 0.35)
    for start, part in form:
        light.chords(start, part, "x", 64)
        order = (None, 4, None, 2, None, None, 5, 3)
        drops.arpeggio(start, part, order, 74, length=0.4)
        hands.arpeggio(start, part, (0, None, 2, 1, None, 2, 3, 1), 58)
    lead = song.track(handpan, 0, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1, marks="..o...")
    lead.melody(16, THEME[4:], STRAIGHT, 1)
    box = song.track(celesta, -6, 0.3, 0.5)
    box.melody(4, SECOND[4:], STRAIGHT, 1, 0.8)
    box.melody(8, ((), (None, 10, 12), (), (None, 8, 10)) * 2, STRAIGHT, 1, 0.8)
    wind = song.track(flute, -4, 0.15, 0.45)
    wind.melody(8, BRIDGE, STRAIGHT, 1, 0.9, marks="....g")
    wind.melody(16, SECOND[4:], STRAIGHT, 1, 0.7)
    song.track(sub_bass, -13, 0, 0.1).bass(0, sky, ((0, 1, 3.5),), -1)
    song.drum("triangle", -23, 0.5, 0.6).hits(0, 20, "x...|..o.")
    return song


def koala() -> Song:
    """Yawning in the bush: didgeridoo and clapsticks, then everybody hurries up"""
    song = Song(104, 24, F, MIXOLYDIAN, swing=0.66, room=1.4)
    lazy = (1, 1, 4, 1, 1, 7, (4, 5), 1)
    form = ((0, lazy), (8, BRIDGE_CHORDS), (16, lazy))
    breath = song.track(didgeridoo(song.tempo), -5, 0, 0.12)
    for bar in range(24):
        if bar % 8 not in (5, 6):  # Time to breathe
            breath.note(4 * bar, song.key - 24, 3.85)
    low = song.track(double_bass, -9, 0.1, 0.06)
    strums = song.track(ukulele, -9, -0.35, 0.25)
    for start, part in form[:1]:
        low.bass(start, part, ((0, 1, 1.4), (2, 5, 1.2)))
        strums.chords(start, part, "....x.......x...", 67, length=0.5)
    for start, part in form[1:]:
        low.bass(start, part, ((0, 1, 0.7), (1, 3, 0.6), (2, 5, 0.7), (3, 6, 0.6)))
        strums.chords(start, part, "..x...x...x...x.", 67, length=0.3)
    sleepy = song.track(clarinet, -1, 0.1, 0.3)
    sleepy.melody(0, THEME, STRAIGHT, 0, marks="u...")
    quick = song.track(marimba, -2, 0.3, 0.25)
    quick.melody(8, BRIDGE, BOUNCY, 1, marks="g...")
    sleepy.melody(8, ((), (8, 6, 5), (), (5, 4, 3)) * 2, BOUNCY, 0, 0.8, 0.6)
    quick.melody(16, THEME, BOUNCY, 1, marks="o.g.")
    sleepy.melody(16, SECOND, BOUNCY, 0, 0.75, legato=0.7)
    song.drum("clapsticks", -13, -0.4, 0.25).hits(0, 8, "x.......x.......")
    song.drum("clapsticks", -13, -0.4, 0.25).hits(8, 16, "x...x...x...x.x.")
    song.drum("brush", -16, 0.2).hits(0, 8, "....x.......x...")
    song.drum("djembe", -13, 0.3).hits(8, 16, "x..x..x.x..x..xo")
    song.drum("stomp", -9, 0, 0.03).hits(8, 16, "x.......x.......")
    song.drum("shaker", -18, -0.25).hits(16, 8, "x-o-x-o-x-o-x-o-")
    return song


def dolphin() -> Song:
    """Leaps in the sun: the steel drums of the islands"""
    song = Song(116, 24, F, room=1.8)
    waves = (1, 4, 1, 5, 6, 4, (2, 5), 1)
    form = ((0, waves), (8, BRIDGE_CHORDS), (16, waves))
    bass = song.track(double_bass, -5, 0, 0.05)
    sea = song.track(pad, -14, 0, 0.45)
    spray = song.track(steel_pan, -10, 0.45, 0.25)
    strums = song.track(ukulele, -10, -0.45, 0.2)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1.3), (1.5, 5, 0.9), (3, 8, 0.8)))
        sea.chords(start, part, "x", 64)
        spray.chords(start, part, "..xx..x...xx..x.", 65, length=0.3)
        strums.chords(start, part, "....x..o....x.o.", 69, length=0.2)
    lead = song.track(steel_pan, -1, -0.1, 0.3)
    lead.melody(0, THEME, SYNCOPATED, 1, marks="....t")
    lead.melody(16, THEME, SYNCOPATED, 1, marks="o...t")
    lead.melody(16, SECOND, SYNCOPATED, 1, 0.6)
    wind = song.track(flute, -3, 0.15, 0.35)
    wind.melody(8, BRIDGE, SYNCOPATED, 1, marks="g...")
    lead.melody(8, ((), (8, 10, 12, 10), (), (8, 10, 8, 6)) * 2, BOUNCY, 0, 0.7)
    wind.melody(16, ((), (), (), (None, 5, 8, 10)) * 2, BOUNCY, 1, 0.7)
    song.drum("kick", -8, 0, 0.03).hits(0, 24, "x...x...x...x...")
    song.drum("rim", -16, -0.25, 0.2).hits(0, 24, "...x..x....x..x.")
    song.drum("conga", -12, 0.3).hits(0, 24, "....x.xo....x.xx")
    song.drum("shaker", -18, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("cymbal", -18, -0.3, 0.4).hits(0, 24, "..x.|....|....|....")
    return song


def whale() -> Song:
    """Deep and wide: a giant sings, a choir of the abyss answers"""
    song = Song(80, 20, C, LYDIAN, room=3.2)
    deep = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, deep), (8, BRIDGE_CHORDS), (16, deep[4:]))
    ocean = song.track(choir, -9, 0, 0.5)
    heart = song.track(sub_bass, -9, 0, 0.1)
    stars = song.track(handpan, -12, 0.4, 0.5)
    for start, part in form:
        ocean.chords(start, part, "x", 58)
        heart.bass(start, part, ((0, 1, 1.8), (2, 5, 1.6)), -1)
        order = (None, 2, None, 4, None, 3, None, 5)
        stars.arpeggio(start, part, order, 66)
    voice = song.track(whale_voice, -1, -0.1, 0.5)
    voice.melody(0, THEME, STRAIGHT, 0, legato=0.85)
    voice.melody(16, THEME[4:], STRAIGHT, 0, legato=0.85)
    answer = song.track(strings, -3, 0.15, 0.5)
    answer.melody(8, BRIDGE, STRAIGHT, 1)
    answer.melody(4, SECOND[4:], STRAIGHT, 1, 0.6)
    answer.melody(16, SECOND[4:], STRAIGHT, 1, 0.8)
    voice.melody(9, ((None, 5), (), (), (None, 1)), {2: (1.5, 2.3)}, 0, 0.6)
    sonar = song.track(bell, -17, -0.45, 0.8)
    sonar.melody(0, ((12,), (), (), ()) * 5, STRAIGHT, 0)
    song.drum("timpani", -13, 0, 0.35).hits(0, 20, "x.......|....|x.......|..o.")
    song.drum("cymbal", -18, -0.3, 0.5).hits(0, 20, "x...|....")
    return song


def rooster() -> Song:
    """Country dance on the farm: fiddle, banjo and boots, before the sunrise"""
    song = Song(118, 24, F, room=1.2)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    bass = song.track(double_bass, -4, 0, 0.06)
    roll = song.track(banjo, -7, -0.35, 0.15)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.8), (2, 5, 0.8)))
        roll.arpeggio(start, part, (0, 2, 3, 1, 2, 3, 0, 2) * 2, 65, length=0.25)
    first = song.track(fiddle, -1, 0.1, 0.2)
    first.melody(0, THEME, BOUNCY, 1, 0.95, 0.75, marks="g..ug.")
    jaw = song.track(harmonica, -2, -0.15, 0.25)
    jaw.melody(8, BRIDGE, BOUNCY, 1, 0.9, 0.8, marks="b...")
    # Two strings together
    first.melody(8, ((), (5, 5, 8, 5), (), (6, 6, 8, 6)) * 2, BOUNCY, 0, 0.7, 0.5)
    sun = song.track(brass, -4, 0.1, 0.35)
    sun.melody(16, THEME, STRAIGHT, 0)
    sun.melody(12, ((5,), (6,), (7,), (8,)), STRAIGHT, -1, 0.7)
    first.melody(16, THEME, BOUNCY, 1, 0.9, 0.75, marks="g...")
    jaw.melody(16, SECOND, BOUNCY, 1, 0.8, 0.8)
    song.drum("stomp", -7, 0, 0.03).hits(0, 24, "x.......x.......")
    song.drum("clap", -13, -0.2, 0.15).hits(0, 24, "....x.......x...|....x.......x.xo")
    song.drum("washboard", -16, 0.35, 0.1).hits(0, 24, "x.oox.oox.oox.oo")
    song.drum("cymbal", -16, 0, 0.4).hits(8, 8, "|".join(["."] * 7) + "|..x.")
    return song


def shoal() -> Song:
    """Breathing under the sea: handpan, music box, a thousand small fishes around"""
    song = Song(72, 16, D, LYDIAN, room=3.2)
    calm = (1, 2, 6, 4, 1, 2, (4, 5), 1)
    form = ((0, calm), (8, BRIDGE_CHORDS))
    breath = song.track(choir, -12, 0, 0.5, cutoff=1500)
    fishes = song.track(music_box, -12, 0.4, 0.5)
    deep = song.track(handpan, -6, -0.35, 0.35)
    for start, part in form:
        breath.chords(start, part, "x", 60)
        fishes.arpeggio(start, part, (0, 2, 4, 3, 5, 4, 2, 3), 74, length=0.4)
        deep.arpeggio(start, part, (0, None, 2, None, 1, None, 2, None), 55)
    lead = song.track(handpan, 0, 0.1, 0.45)
    lead.melody(0, THEME, STRAIGHT, 1)
    wind = song.track(flute, -3, -0.1, 0.5)
    wind.melody(8, BRIDGE, STRAIGHT, 1, 0.9, marks="....g")
    lead.melody(8, ((), (5, 8, 5), (), (6, 8, 6)) * 2, STRAIGHT, 0, 0.7)
    song.drum("heart", -14, 0, 0.1).hits(0, 16, "x.......o.......")
    return song


def fox() -> Song:
    """Along the river in the rain: irish whistle, harp and frame drum"""
    song = Song(108, 24, D, DORIAN, room=1.9)
    woods = (1, 7, 3, 7, 1, 4, (7, 5), 1)
    clearing = (3, 7, 4, 1, 3, 7, 4, 5)
    form = ((0, woods), (8, clearing), (16, woods))
    steps = song.track(double_bass, -7, 0, 0.08)
    river = song.track(harp, -7, -0.4, 0.4)
    rain = song.track(water_drop, -17, 0.45, 0.45)
    for start, part in form:
        steps.bass(start, part, ((0, 1, 1.2), (2, 5, 0.9), (3.5, 5, 0.4)))
        river.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1), 62, length=0.7)
        rain.arpeggio(start, part, (None, 4, None, None, 3, None, 5, None), 76)
    lead = song.track(whistle, -2, 0.1, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1, marks="g.g...u")
    violin = song.track(fiddle, -2, -0.1, 0.35)
    violin.melody(8, BRIDGE, STRAIGHT, 0, marks="g....g")
    lead.melody(8, ((), (None, 8, 10, 8), (), (None, 7, 5, 3)) * 2, BOUNCY, 1, 0.6)
    lead.melody(16, THEME, BOUNCY, 1, marks="g...g.u")
    violin.melody(16, SECOND, STRAIGHT, 1, 0.75)
    song.drum("bodhran", -9, -0.1, 0.15).hits(0, 24, "x..ox.o.x..ox.oo")
    song.drum("shaker", -20, 0.3).hits(0, 24, "x-o-x-o-x-o-x-o-")
    song.drum("rim", -19, -0.3, 0.2).hits(8, 16, "....x.......x..o")
    return song


def snails() -> Song:
    """A very serious race for very small racers: a musette and a drum roll"""
    song = Song(138, 32, F, swing=0.6, room=1.1)
    form = ((0, THEME_CHORDS), (8, THEME_CHORDS), (16, BRIDGE_CHORDS))
    form += ((24, THEME_CHORDS),)
    bass = song.track(tuba, -4, 0, 0.08)
    off = song.track(accordion, -11, 0.35, 0.12)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.5), (2, 5, 0.5)))
        off.chords(start, part, "....x.......x...", 67, length=0.25)
    lead = song.track(accordion, -1, -0.1, 0.2)
    lead.melody(0, THEME, BOUNCY, 1, legato=0.6, marks="g....g..")
    small = song.track(music_box, -3, 0.3, 0.3)
    small.melody(8, THEME, BOUNCY, 1)
    wind = song.track(clarinet, -3, 0.1, 0.25)
    wind.melody(16, BRIDGE, SYNCOPATED, 1, legato=0.6, marks="g...")
    lead.melody(
        16, ((), (None, 8, 10, 8), (), (None, 8, 6, 5)) * 2, BOUNCY, 1, 0.6, 0.4
    )
    lead.melody(24, THEME, BOUNCY, 1, legato=0.6, marks="g...")
    wind.melody(24, SECOND, BOUNCY, 1, 0.8, legato=0.5)
    song.drum("snare", -15, 0.1, 0.1).hits(0, 32, "o.o.x.oo|o.o.x.xx")
    song.drum("kick", -9, 0, 0.02).hits(0, 32, "x.......x.......")
    song.drum("woodblock", -18, -0.4, 0.1).hits(0, 32, "x.x.x.x.x.x.x.xx")
    song.drum("clap", -16, 0.25, 0.15).hits(24, 8, "....x.......x...")
    return song


def mushroom() -> Song:
    """Bouncing between the drops: a round ocarina and wooden caps"""
    song = Song(112, 24, B_FLAT, LYDIAN, swing=0.62, room=2.0)
    moss = (1, 2, 1, 6, 1, 2, (4, 5), 1)
    form = ((0, moss), (8, BRIDGE_CHORDS), (16, moss))
    bounce = song.track(deep_marimba, -5, 0, 0.2)
    drops = song.track(water_drop, -11, 0.4, 0.45)
    fog = song.track(choir, -16, 0, 0.5, cutoff=1400)
    for start, part in form:
        bounce.bass(start, part, ((0, 1, 0.6), (1.5, 5, 0.4), (2, 8, 0.8)), -1)
        order = (None, 4, None, 3, None, None, 5, 2)
        drops.arpeggio(start, part, order, 72, length=0.3)
        fog.chords(start, part, "x", 62)
    lead = song.track(ocarina, -1, -0.1, 0.35)
    lead.melody(0, THEME, BOUNCY, 1, legato=0.7, marks="g...u..")
    lead.melody(16, THEME, BOUNCY, 1, legato=0.7, marks="..g.")
    caps = song.track(marimba, -2, 0.15, 0.3)
    caps.melody(8, BRIDGE, BOUNCY, 1, marks="g...")
    caps.melody(16, SECOND, BOUNCY, 1, 0.9)
    lead.melody(8, ((), (None, 10, 8), (), (None, 8, 5)) * 2, BOUNCY, 0, 0.7, 0.5)
    song.drum("low_woodblock", -16, -0.4, 0.3).hits(0, 24, "x...o.x...x.o...")
    song.drum("conga", -14, 0.3).hits(0, 24, "..x...x...x..xo.")
    song.drum("heart", -12, 0, 0.05).hits(8, 16, "x.......x.......")
    return song


def elephant() -> Song:
    """Large feet, soft heart, red evening: big drums, balafon and deep voices"""
    song = Song(84, 20, D, MIXOLYDIAN, room=1.9)
    plain = (1, 1, 7, 4, 1, 1, (4, 5), 1)
    form = ((0, plain), (8, BRIDGE_CHORDS), (16, plain[4:]))
    steps = song.track(tuba, -5, 0, 0.15)
    wood = song.track(balafon, -9, -0.4, 0.25)
    earth = song.track(choir, -10, 0, 0.4)
    for start, part in form:
        steps.bass(start, part, ((0, 1, 1.1), (1, 1, 0.5), (2, 5, 1.1), (3, 3, 0.5)))
        order = (0, 2, None, 3, 1, None, 2, None)
        wood.arpeggio(start, part, order, 62, length=0.4)
        earth.chords(start, part, "x", 54)
    lead = song.track(brass, -2, 0.1, 0.3)  # The trunk
    lead.melody(0, THEME, STRAIGHT, 0, legato=0.8, marks="u.....")
    small = song.track(kalimba, -1, -0.15, 0.3)
    small.melody(8, BRIDGE, STRAIGHT, 1, marks="o...")
    chant = song.track(singers, -7, 0.1, 0.4)
    chant.melody(8, ((), (8, 5, 3), (), (6, 5, 3)) * 2, STRAIGHT, 0, legato=0.8)
    lead.melody(16, THEME[4:], STRAIGHT, 0, legato=0.8)
    small.melody(16, SECOND[4:], STRAIGHT, 1, 0.8)
    talk = song.track(talking_drum, -9, 0.35, 0.2)
    talk.melody(3, ((None, None, 1, 5), (), (), ()) * 5, BOUNCY, 0)
    song.drum("dundun", -7, 0, 0.12).hits(0, 20, "x.......x.......|x.......x...o...")
    song.drum("djembe_bass", -12, -0.3).hits(0, 20, "..x..x....x..x..")
    song.drum("djembe", -13, 0.35).hits(4, 16, "x.ox..x.x.ox..xo")
    song.drum("shaker", -18, 0.25).hits(0, 20, "x-o-x-o-x-o-x-o-")
    return song


def camel() -> Song:
    """A caravan under the stars: oud, ney and darbuka"""
    # Hijaz on A: its notes are those of D minor, in tune with the chimes
    song = Song(92, 24, A, HIJAZ, room=2.0)
    sand = (1, 1, 4, 1, 1, 6, 2, 1)
    dune = (4, 1, 4, 1, 6, 4, 2, 1)
    form = ((0, sand), (8, dune), (16, sand))
    bass = song.track(double_bass, -8, 0, 0.1)
    plucks = song.track(oud, -5, -0.35, 0.2)
    wind = song.track(warm_pad, -15, 0, 0.5)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 0.9), (1.5, 1, 0.4), (2.5, 5, 0.9)), -1)
        order = (0, None, 0, 1, None, 2, 1, None)
        plucks.arpeggio(start, part, order, 55, length=0.5)
        wind.chords(start, part, "x", 57)
    lead = song.track(ney, -1, 0.15, 0.4)
    lead.melody(0, THEME, STRAIGHT, 1, marks="g....g")
    lute = song.track(oud, 0, -0.1, 0.25)
    lute.melody(8, BRIDGE, STRAIGHT, 1, marks="t..g...t")
    lute.melody(3, ((None, 8, 7, 6, 5, 4, 3, 2), (), (), ()), EIGHTHS, 1, 0.7)
    lute.melody(16, THEME, STRAIGHT, 1, marks="b..t.g")
    lead.melody(16, SECOND, STRAIGHT, 1, 0.75)
    lead.melody(8, ((), (), (), (None, 8, 6, 5)) * 2, STRAIGHT, 0, 0.7)
    # Maqsum: dum tek . tek dum . tek .
    song.drum("dum", -8, 0, 0.12).hits(0, 24, "x.......x.......")
    song.drum("tek", -14, 0.25).hits(0, 24, "..x...x.....x...|..x-..x.--..x-o-")
    song.drum("riq", -19, -0.35, 0.2).hits(0, 24, "x-o-x-o-x-o-x-o-")
    bells = song.drum("triangle", -24, 0.45, 0.4)  # On the neck of the camel
    bells.hits(0, 24, "x...|..x.")
    return song


def sphinx() -> Song:
    """The sphinx opens an eye: harps of the temple, ancient oboe, large frame drums"""
    song = Song(80, 20, D, HARMONIC_MINOR, room=3.0)
    temple = (1, 1, 4, 1, 1, 6, 5, 1)
    river = (4, 1, 6, 3, 4, 1, 5, 5)
    form = ((0, temple), (8, river), (16, temple[4:]))
    stones = song.track(choir, -8, 0, 0.5)
    harps = song.track(harp, -6, -0.35, 0.4)
    low = song.track(double_bass, -9, 0, 0.1)
    for start, part in form:
        stones.chords(start, part, "x", 57)
        harps.arpeggio(start, part, (0, 1, 2, 3, 4, None, 3, 2), 57)
        low.bass(start, part, ((0, 1, 3.0), (3, 5, 0.9)))
    lead = song.track(double_reed, -1, 0.1, 0.45)
    lead.melody(0, THEME, STRAIGHT, 0, marks="g.....g")
    answer = song.track(harp, -2, 0.3, 0.45)
    answer.melody(8, BRIDGE, STRAIGHT, 1, marks="o...")
    # Secrets: the same notes, far away
    echo = song.track(ney, -9, -0.45, 0.7)
    echo.melody(3, ((None, 8, 7, 5), (), (), (), (None, 5, 4, 1)), STRAIGHT, 1)
    lead.melody(8, ((), (None, 8, 5), (), (None, 3, 5)) * 2, STRAIGHT, 0, 0.7)
    lead.melody(16, THEME[4:], STRAIGHT, 0, marks="g...")
    answer.melody(16, SECOND[4:], STRAIGHT, 1, 0.8)
    for bar in (7, 15, 19):  # The harp opens the doors of the pyramid
        notes = range(1, 16) if bar < 19 else range(15, 0, -1)
        answer.glissando(4 * bar + 2.3, notes, 1.6, 0, 0.35)
    song.drum("frame_drum", -8, 0, 0.25).hits(
        0, 20, "x.....x.....o...|x.....x...o....."
    )
    song.drum("frame_tap", -17, 0.3, 0.25).hits(0, 20, "...o..o.x..o..o.")
    song.drum("sistrum", -20, -0.3, 0.3).hits(0, 20, "....x.......x.-o")
    song.drum("gong", -15, 0.1, 0.4).hits(0, 20, "x...|....|....|....")
    return song


def raft() -> Song:
    """Down the rapids of the jungle: samba drums, marimbas, and drops everywhere"""
    song = Song(132, 32, F, room=1.2)
    flow = (1, 1, 2, 5, 1, 6, (2, 5), 1)
    form = ((0, flow), (8, flow), (16, BRIDGE_CHORDS), (24, flow))
    bass = song.track(double_bass, -7, 0, 0.04)
    strums = song.track(ukulele, -9, -0.4, 0.15)
    foam = song.track(steel_pan, -12, 0.45, 0.25)
    for start, part in form:
        bass.bass(start, part, ((0, 1, 1.3), (1.5, 5, 0.4), (2, 5, 1.3), (3.5, 1, 0.4)))
        strums.chords(start, part, "x.ox..xo.x.ox.o.", 69, length=0.2)
        foam.arpeggio(start, part, (None, 3, 4, None, 5, 3, None, 4), 67, length=0.3)
    lead = song.track(marimba, -1, 0.1, 0.2)
    lead.melody(0, THEME, SYNCOPATED, 1, marks="o.....")
    pan_lead = song.track(steel_pan, -2, -0.15, 0.25)
    pan_lead.melody(8, THEME, SYNCOPATED, 1, marks="....t")
    lead.melody(8, SECOND, SYNCOPATED, 1, 0.8)
    pipes = song.track(whistle, -4, 0.2, 0.3)
    pipes.melody(16, BRIDGE, SYNCOPATED, 1, 0.9, marks="g...")
    lead.melody(16, ((), (8, 10, 12, 10), (), (8, 10, 8, 6)) * 2, BOUNCY, 0, 0.7)
    pipes.melody(24, THEME, SYNCOPATED, 1, 0.9, marks="g...")
    lead.melody(24, THEME, SYNCOPATED, 1, marks="o...")
    pan_lead.melody(24, SECOND, SYNCOPATED, 1, 0.7)
    # Waterfalls: all the notes go down
    fall = (15, 13, 12, 10, 8, 6, 5, 3, 1, -1, -2)
    for bar in (7, 15, 23, 31):
        lead.glissando(4 * bar + 2, fall, 1.6, 1, 0.6)
    drops = song.track(water_drop, -14, 0.3, 0.35)
    drops.melody(0, ((None, 12, None, 10, None, None, 13, None),) * 32, EIGHTHS, 1)
    song.drum("surdo", -10, 0, 0.06).hits(0, 32, "o.......x.......|o.......x.....o.")
    song.drum("kick", -13, 0, 0.02).hits(0, 32, "x..ox..ox..ox..o")
    song.drum("snare", -16, 0.15, 0.1).hits(0, 32, "xo-xo-xoxo-xo-ox")
    song.drum("shaker", -17, 0.35).hits(0, 32, "x-oxx-oxx-oxx-ox")
    song.drum("agogo", -18, -0.4, 0.15).hits(8, 24, "x.x....x.x......")
    song.drum("low_agogo", -18, -0.4, 0.15).hits(8, 24, "....x.x.....x.x.")
    song.drum("cuica", -16, 0.25).hits(4, 28, "....x.....x.....|................")
    song.drum("cuica_down", -16, 0.25).hits(4, 28, "......x.......x.|................")
    song.drum("tom", -11, -0.2).hits(7, 25, "x.xxx.xxxxxxxxxx|" + ".|" * 6 + ".")
    return song


def zebra() -> Song:
    """Ragtime on the black keys and the white keys of an old piano"""
    song = Song(112, 24, C, room=1.0)
    keys = (1, 6, 2, 5, 1, 6, (2, 5), 1)
    form = ((0, keys), (8, BRIDGE_CHORDS), (16, keys))
    left = song.track(ragtime_piano, -6, -0.25, 0.12)
    low = song.track(double_bass, -9, 0, 0.05)
    for start, part in form:  # Stride: a low note, a chord, a low note, a chord
        left.bass(start, part, ((0, 1, 0.45), (2, 5, 0.45)), -1)
        left.chords(start, part, "....x.......x...", 62, length=0.35)
        low.bass(start, part, ((0, 1, 0.7), (2, 5, 0.7)))
    right = song.track(ragtime_piano, 0, 0.15, 0.15)
    right.melody(0, THEME, RAG, 1, marks="o.....")
    right.melody(8, BRIDGE, RAG, 1, 0.9, marks="g...")
    right.melody(16, THEME, RAG, 1, marks="o.g.")
    fill = ((), (), (), (5, 6, 8, 9, 10, 9, 8, 6)) * 2
    right.melody(0, fill, EIGHTHS, 1, 0.6)
    answer = song.track(clarinet, -4, -0.1, 0.25)
    answer.melody(8, ((), (8, 6, 5), (), (6, 5, 3)) * 2, SYNCOPATED, 0, 0.8, 0.5)
    answer.melody(16, SECOND, SYNCOPATED, 1, 0.9, legato=0.7)
    toy = song.track(toy_piano, -9, 0.45, 0.3)
    toy.melody(16, fill, EIGHTHS, 1)
    song.drum("brush", -15, 0.1).hits(0, 24, "....x.......x.oo")
    song.drum("kick", -11, 0, 0.02).hits(0, 24, "x.......x.......")
    song.drum("woodblock", -17, 0.35).hits(0, 24, "x..x..x.x..x..x.")
    song.drum("clap", -17, -0.3, 0.15).hits(16, 8, "....x.......x...")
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
        sphinx,
        raft,
        portal,
        finale,
    )
}


def save(signal: np.ndarray, path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    for quality in (QUALITY, LOW_QUALITY):
        command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le"]
        command += ["-ar", str(RATE), "-ac", "2", "-i", "-"]
        command += ["-c:a", "libvorbis", "-q:a", quality, str(path)]
        subprocess.run(command, input=signal.T.astype("<f4").tobytes(), check=True)
        if path.stat().st_size < MAX_SIZE:
            break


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

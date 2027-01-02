"""Synthesis: oscillators, and the traditional instruments of the universes.

Used by script/create_music.py. Each instrument is a function (frequency, duration) -> signal,
mono or stereo. Some of them accept `bend`: the note starts this number of semitones away from
its pitch, then slides to it.
"""

from functools import lru_cache
from typing import Callable, Dict, Sequence, Tuple, Union

import numpy as np

RATE = 44100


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


Formants = Sequence[Tuple[float, float, float]]  # Frequency, width (Hz), gain


def resonance(pitch: float, formants: Formants) -> float:
    """Gain of a body, or of a mouth"""
    return sum(g / (1 + ((pitch - f) / width) ** 2) for f, width, g in formants)


def formant_harmonics(pitch: float, formants: Formants, slope=1.0, base=0.1) -> tuple:
    count = int(max(1, min(40, 7000 / pitch)))
    return tuple(
        (base + resonance(n * pitch, formants)) * n**-slope for n in range(1, count + 1)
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


def slide(t, bend: float, fall: float):
    """Ratio of the frequency: from `bend` semitones to the right pitch"""
    return 2 ** (bend / 12 * np.exp(-((t / fall) ** 2)))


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


def sweep(high, low, fall, decay, duration=0.5):
    t = times(duration)
    pitch = low + (high - low) * np.exp(-t / fall)
    signal = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-t / decay)
    return signal * np.minimum(t / 0.002, 1) * np.clip((duration - t) / 0.1, 0, 1)


def puff(duration, low, high, decay, attack=0.002, seed=0):
    """Filtered noise"""
    t = times(duration)
    return (
        noise(duration, low, high, seed)
        * np.exp(-t / decay)
        * np.minimum(t / attack, 1)
    )


def layer(*parts: np.ndarray) -> np.ndarray:
    """Sum of signals of different lengths"""
    signal = np.zeros(max(map(len, parts)))
    for part in parts:
        signal[: len(part)] += part
    return signal


# ------------------------------ strings ------------------------------
def string(
    pitch,
    decay=0.9,
    bright=1.0,
    position=0.21,
    bend=0.0,
    fall=0.07,
    shake=0.0,
    course=0.0,
    body: Formants = (),
    nail=0.0,
):
    """Plucked string: the high harmonics vanish first.

    Args:
        position: where it is plucked. Close to 0: thin and nasal
        shake: vibrato made by pressing the string, relative
        course: distance between two strings played together, relative
        nail: level of the noise of the plectrum
    """
    length = decay * (330 / pitch) ** 0.3
    t = times(min(2.4 * length, 4.0))
    curve = slide(t, bend, fall) if bend else np.ones_like(t)
    if shake:
        curve = vibrato(curve, t, shake, 5.0, 0.15)
    base = 2 * np.pi * pitch * np.cumsum(curve) / RATE
    signal = np.zeros_like(t)
    for n in range(1, int(min(16, 7000 / pitch)) + 1):
        level = abs(np.sin(np.pi * n * position)) / n ** (1.25 / bright)
        level *= 1 + resonance(n * pitch, body)
        ring = np.exp(-t * (1 + 0.42 * (n - 1)) / length)
        ratio = n * (1 + 0.00012 * n * n)
        wave = np.sin(ratio * base)
        if course:
            wave = 0.55 * wave + 0.55 * np.sin(ratio * (1 + course) * base + n)
        signal += level * ring * wave
    signal *= np.minimum(t / 0.002, 1) * np.clip((t[-1] - t) / 0.1, 0, 1)
    if nail:
        signal = layer(signal, nail * puff(0.05, 1200, 4200, 0.008))
    return signal


def guzheng(pitch, duration, bend=0.0):
    """Chinese zither: long silky strings, pressed by the left hand"""
    body = ((420, 160, 0.5), (1150, 350, 0.5))
    return string(pitch, 1.25, 1.12, 0.13, bend, 0.09, 0.0035, 0, body, 0.05)


def oud(pitch, duration, bend=0.0):
    """Round lute with double strings, without frets"""
    body = ((190, 70, 0.9), (430, 130, 0.6))
    return string(pitch, 0.55, 0.92, 0.24, bend, 0.05, 0.002, 0.0016, body, 0.09)


def mandolin(pitch, duration):
    body = ((480, 160, 0.5), (1300, 400, 0.4))
    return string(pitch, 0.42, 1.08, 0.16, 0, 0.05, 0, 0.0022, body, 0.08)


def banjo(pitch, duration, bend=0.0):
    """The skin stops the sound quickly"""
    body = ((700, 250, 0.9), (1500, 500, 0.5))
    return string(pitch, 0.27, 1.16, 0.1, bend, 0.04, 0, 0, body, 0.06)


def ukulele(pitch, duration):
    return string(pitch, 0.36, 0.85, 0.28, body=((520, 180, 0.7),), nail=0.03)


def surf_guitar(pitch, duration, bend=0.0):
    """Clean, with the tremolo of the amplifier"""
    signal = string(pitch, 0.95, 1.1, 0.17, bend, 0.06, 0.004, 0, (), 0.03)
    t = np.arange(len(signal)) / RATE
    return signal * (1 - 0.28 * (0.5 - 0.5 * np.cos(2 * np.pi * 7.5 * t)))


def _amplify(signal, drive: float, cutoff: float) -> np.ndarray:
    """Round distortion of a small amplifier, and its loudspeaker"""
    size = 2 ** int(np.ceil(np.log2(len(signal) + 1000)))
    spectrum = np.fft.rfft(np.tanh(drive * signal), size)
    frequencies = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 1)
    spectrum /= np.sqrt(1 + (frequencies / cutoff) ** 6)
    spectrum /= np.sqrt(1 + (70 / frequencies) ** 4)
    return np.fft.irfft(spectrum, size)[: len(signal)]


def rock_guitar(pitch, duration, bend=0.0):
    """Singing electric guitar: the distortion holds the note"""
    signal = string(pitch, 2.2, 0.95, 0.24, bend, 0.06, 0.006)
    t = np.arange(len(signal)) / RATE
    return _amplify(signal, 2.2, 2300) * envelope(t, duration, 0.004, 0.09)


def power_chord(pitch, duration):
    """Root, fifth and octave, damped by the palm"""
    strings = (string(pitch * ratio, 0.9, 0.9, 0.2) for ratio in (1, 1.498, 2.0))
    signal = layer(*strings)
    t = np.arange(len(signal)) / RATE
    return _amplify(signal, 1.5, 1800) * envelope(t, duration, 0.003, 0.06)


@lru_cache(maxsize=None)
def _fiddle_spectrum(pitch: float) -> tuple:
    body = ((290, 70, 0.8), (480, 110, 1.0), (1100, 350, 0.7), (2300, 600, 0.35))
    return formant_harmonics(pitch, body, 1.05, 0.25)


def fiddle(pitch, duration, bend=-0.35):
    """Popular violin, a single one"""
    t = times(duration + 0.12)
    moving = vibrato(pitch, t, 0.006, 5.6, 0.2) * slide(t, bend, 0.05)
    signal = oscillate(moving, t, _fiddle_spectrum(pitch))
    bow = noise(6.0, 1200, 4200, 4)[: len(t)]
    return (signal + 0.035 * bow) * envelope(t, duration, 0.035, 0.12, 0.2, 0.8)


def ragtime_piano(pitch, duration):
    """Old upright piano of a saloon: three strings, slightly out of tune"""
    t = times(min(duration + 0.5, 2.5))
    length = 1.1 * (262 / pitch) ** 0.5
    signal = np.zeros_like(t)
    for cents in (-7, 0, 6):
        tone = pitch * 2 ** (cents / 1200)
        for n in range(1, int(min(12, 6500 / pitch)) + 1):
            ratio = n * np.sqrt(1 + 0.0004 * n * n)
            level = n**-1.15 * (0.25 if n in (7, 8) else 1)
            wave = np.sin(2 * np.pi * ratio * tone * t + cents + n)
            signal += level * wave * np.exp(-t * (1 + 0.3 * n) / length)
    signal *= np.minimum(t / 0.002, 1)
    signal = layer(signal, 0.25 * puff(0.06, 250, 1600, 0.012))
    return signal * envelope(t, duration, 0.001, 0.16)


# ------------------------------ plates and blades ------------------------------
def kalimba(pitch, duration):
    """Blades of metal plucked by the thumbs, on a small wooden box"""
    partials = ((1, 1, 0.5), (2, 0.1, 0.35), (5.8, 0.13, 0.05), (9.6, 0.04, 0.03))
    signal = struck(pitch, times(2.0), partials, 0.0015)
    return layer(signal, 0.18 * sweep(300, 190, 0.01, 0.025, 0.15))


def balafon(pitch, duration):
    """African xylophone: gourds buzz under the wooden blades"""
    t = times(1.0)
    blade = struck(pitch, t, ((1, 1, 0.2), (2.86, 0.2, 0.06), (5.2, 0.08, 0.03)))
    buzz = np.abs(np.sin(np.pi * pitch * t)) ** 6 * np.sin(8 * np.pi * pitch * t)
    return blade + 0.16 * buzz * np.exp(-t / 0.09) * np.minimum(t / 0.006, 1)


def steel_pan(pitch, duration):
    """The octave grows just after the stroke"""
    t = times(1.9)
    bloom = 1 - 0.7 * np.exp(-t / 0.035)
    signal = np.sin(2 * np.pi * pitch * t) * np.exp(-t / 0.42)
    signal += 0.62 * bloom * np.sin(4.006 * np.pi * pitch * t) * np.exp(-t / 0.33)
    signal += 0.22 * bloom * np.sin(6.02 * np.pi * pitch * t) * np.exp(-t / 0.2)
    signal += 0.1 * np.sin(8.12 * np.pi * pitch * t) * np.exp(-t / 0.09)
    return signal * np.minimum(t / 0.004, 1)


def handpan(pitch, duration):
    """Soft metal played with the fingers: note, octave, and the fifth above"""
    t = times(3.2)
    partials = ((1, 1, 1.1), (2.002, 0.45, 0.85), (2.997, 0.26, 0.6), (5.1, 0.03, 0.1))
    trembling = 1 + 0.06 * np.sin(2 * np.pi * 3.1 * t)
    return struck(pitch, t, partials, 0.006) * trembling


def toy_piano(pitch, duration):
    partials = ((1, 1, 0.42), (2.72, 0.26, 0.2), (5.3, 0.12, 0.08), (8.1, 0.04, 0.03))
    signal = struck(pitch, times(1.6), partials)
    return layer(signal, 0.1 * puff(0.04, 800, 2500, 0.006))


# ------------------------------ winds and voices ------------------------------
def blown(
    pitch,
    duration,
    harmonics,
    attack=0.05,
    release=0.12,
    breath=0.05,
    shake=(0.004, 5.2, 0.35),
    bend=0.0,
    fall=0.06,
):
    """shake: depth, speed and delay of the vibrato"""
    t = times(duration + release)
    moving = vibrato(pitch, t, *shake) * slide(t, bend, fall)
    signal = oscillate(moving, t, harmonics)
    air = noise(6.0, pitch * 0.8, pitch * 2.6)[: len(t)]
    signal += air * breath * (1 + 2.5 * np.exp(-t / 0.05))
    return signal * envelope(t, duration, attack, release, 0.25, 0.85)


def dizi(pitch, duration, bend=-0.4):
    """Bamboo flute: a thin membrane makes it buzz a little"""
    harmonics = (1, 0.42, 0.3, 0.16, 0.12, 0.05)
    shake = (0.007, 5.4, 0.25)
    return blown(pitch, duration, harmonics, 0.035, 0.12, 0.09, shake, bend)


def ney(pitch, duration, bend=-0.8):
    """Reed flute of the desert: more air than note at the beginning"""
    harmonics = (1, 0.5, 0.16, 0.1, 0.03)
    shake = (0.007, 4.6, 0.3)
    return blown(pitch, duration, harmonics, 0.08, 0.2, 0.2, shake, bend, 0.1)


def whistle(pitch, duration, bend=-0.3):
    """Small irish flute"""
    shake = (0.004, 5.8, 0.3)
    return blown(pitch, duration, (1, 0.16, 0.05), 0.02, 0.07, 0.06, shake, bend, 0.03)


def ocarina(pitch, duration, bend=-0.5):
    """Almost a pure sound"""
    shake = (0.006, 5, 0.25)
    return blown(pitch, duration, (1, 0.05, 0.06), 0.04, 0.1, 0.07, shake, bend)


def double_reed(pitch, duration, bend=-0.5):
    """Ancient oboe, warm and serious"""
    formants = ((520, 200, 1.0), (1150, 300, 0.75), (2400, 500, 0.14))
    harmonics = formant_harmonics(pitch, formants, 0.55, 0.15)
    shake = (0.008, 4.8, 0.3)
    return blown(pitch, duration, harmonics, 0.06, 0.14, 0.02, shake, bend, 0.08)


def accordion(pitch, duration):
    """Musette: the reeds are slightly out of tune, and beat together. Stereo"""
    t = times(duration + 0.08)
    harmonics = soft_harmonics(pitch, 1900, slope=0.85)
    low, middle, high = (
        oscillate(pitch * 2 ** (cents / 1200), t, harmonics, start)
        for cents, start in ((-9, 0.0), (0, 0.31), (9, 0.62))
    )
    shape = envelope(t, duration, 0.035, 0.08)
    return np.array((low + middle, high + middle)) / 2 * shape


def barrel_organ(pitch, duration):
    """Little pipes of the fairground, with the octave"""
    still = (0.0, 5.0, 1.0)
    low = blown(pitch, duration, (1, 0.1, 0.18, 0.03), 0.015, 0.06, 0.04, still)
    high = blown(2 * pitch, duration, (1, 0.05), 0.02, 0.06, 0.02, still)
    return low + 0.35 * high


def harmonica(pitch, duration, bend=0.0):
    t = times(duration + 0.1)
    grow = np.clip((t - 0.2) / 0.3, 0, 1)  # Of the moves of the hand
    hand = 1 - 0.22 * grow * (0.5 - 0.5 * np.cos(2 * np.pi * 5.5 * t))
    formants = ((750, 300, 1.0), (1700, 500, 0.45))
    harmonics = formant_harmonics(pitch, formants, 0.75, 0.3)
    moving = pitch * slide(t, bend, 0.09)
    signal = oscillate(moving, t, harmonics)
    signal += 0.5 * oscillate(moving * 1.0035, t, harmonics, 0.4)
    return signal * hand * envelope(t, duration, 0.03, 0.1)


def theremin(pitch, duration, bend=-2.0):
    """A wave played by the hands in the air"""
    t = times(duration + 0.2)
    moving = vibrato(pitch, t, 0.013, 5.6, 0.15) * slide(t, bend, 0.11)
    signal = oscillate(moving, t, (1, 0.22, 0.1, 0.03))
    return signal * envelope(t, duration, 0.07, 0.2)


def whale_voice(pitch, duration, bend=-3.0):
    """Long calls which slide, with a soft growl"""
    t = times(duration + 0.5)
    moving = vibrato(pitch, t, 0.01, 3.4, 0.5) * slide(t, bend, 0.2)
    moving = moving * 2 ** (-2 / 12 * np.clip((t - duration) / 0.5, 0, 1))
    signal = oscillate(moving, t, (1, 0.45, 0.24, 0.12, 0.05))
    growl = 1 + 0.15 * np.sin(2 * np.pi * 23 * t) * np.exp(-t / 0.5)
    return signal * growl * envelope(t, duration, 0.18, 0.5)


OH = ((430, 130, 1.0), (820, 160, 0.55), (2500, 350, 0.05))
AH = ((700, 180, 1.0), (1150, 220, 0.6), (2600, 400, 0.08))


def _sing(pitch, duration, vowel: Formants, attack: float, release: float):
    """Eight voices, in stereo"""
    t = times(duration + release)
    harmonics = formant_harmonics(pitch, vowel, 0.9, 0.12)
    sides = np.zeros((2, len(t)))
    for number in range(8):
        tone = pitch * (1 + 0.0022 * ((number * 5) % 8 - 3.5))
        moving = vibrato(tone, t, 0.006, 4.5 + 0.23 * number, 0.05 * number)
        moving = moving * slide(t, -0.6 + 0.15 * (number % 5), 0.07)
        sides[number // 4] += oscillate(moving, t, harmonics, 0.13 * number)
    return sides / 4 * envelope(t, duration, attack, release)


def choir(pitch, duration):
    """Oooh"""
    return _sing(pitch, duration, OH, 0.14, 0.35)


def singers(pitch, duration):
    """Aaah, clearer and quicker"""
    return _sing(pitch, duration, AH, 0.05, 0.18)


def didgeridoo(tempo: float) -> Callable:
    """Long breath. The mouth moves with the beats: wah... wah wa-wa"""

    def play(pitch, duration):
        t = times(duration + 0.15)
        mouth = np.zeros_like(t)
        for start, size in ((0, 1.0), (1.5, 0.6), (2, 0.9), (3, 0.55), (3.5, 0.75)):
            late = np.maximum((t * tempo / 60) % 4 - start, 0) / 0.16
            mouth += size * late * np.exp(1 - late)
        mouth = np.minimum(mouth, 1.1)
        center = 330 + 750 * mouth
        phase = 2 * np.pi * np.cumsum(vibrato(pitch, t, 0.004, 3, 0)) / RATE
        signal = np.zeros_like(t)
        for n in range(1, int(1900 / pitch) + 1):
            open_mouth = 0.55 / (1 + ((n * pitch - center) / 130) ** 2)
            signal += n**-0.5 * (0.9 / n + open_mouth) * np.sin(n * phase + n * n)
        return signal * (1 + 0.25 * mouth) * envelope(t, duration, 0.06, 0.15)

    return play


def talking_drum(pitch, duration):
    """The strings around it are squeezed: the note goes up, like a question"""
    t = times(0.6)
    moving = pitch * 2 ** ((4 * np.clip(t / 0.16, 0, 1) - 2) / 12)
    phase = 2 * np.pi * np.cumsum(moving) / RATE
    signal = np.sin(phase) * np.exp(-t / 0.15)
    signal += 0.3 * np.sin(1.6 * phase) * np.exp(-t / 0.05)
    return signal * np.minimum(t / 0.002, 1)


def log_drum(pitch, duration):
    """Hollow trunk"""
    partials = ((1, 1, 0.16), (2.3, 0.22, 0.05), (4.1, 0.06, 0.02))
    return struck(pitch, times(0.8), partials, 0.003)


def water_drop(pitch, duration):
    """Plop: the bubble becomes smaller, its note goes up to the right pitch"""
    t = times(0.35)
    moving = pitch * 2 ** (0.55 * (np.clip(t / 0.05, 0, 1) - 1))
    signal = np.sin(2 * np.pi * np.cumsum(moving) / RATE) * np.exp(-t / 0.075)
    return signal * np.minimum(t / 0.004, 1)


# ------------------------------ percussions ------------------------------
def drum_skin(pitch, decay, slap=0.0, duration=0.6) -> np.ndarray:
    """Modes of a round skin, and the noise of the hand"""
    partials = ((1, 1, decay), (1.59, 0.5, 0.5 * decay), (2.14, 0.3, 0.35 * decay))
    signal = struck(pitch, times(duration), partials + ((2.9, 0.15, 0.2 * decay),))
    return layer(signal, slap * puff(0.12, 900, 3800, 0.016))


def jingles(count: int, decay: float, low=2600, high=5600, spread=0.03, seed=3):
    """Small cymbals, or the rings of a sistrum"""
    t = times(0.5)
    rng = np.random.default_rng(seed)
    signal = np.zeros_like(t)
    for _ in range(count):
        pitch, late = rng.uniform(low, high), t - rng.uniform(0, spread)
        ring = np.exp(-np.maximum(late, 0) / (decay * rng.uniform(0.6, 1.3)))
        rise = np.clip(late / 0.003, 0, 1)
        signal += np.sin(2 * np.pi * pitch * late) * ring * rise
    return signal / count


def gong():
    """Soft and deep, far away. It opens slowly"""
    t = times(4.5)
    rng = np.random.default_rng(8)
    signal = np.zeros_like(t)
    for ratio in (1, 1.5, 2.0, 2.52, 3.01, 3.7, 4.4, 5.3, 6.4):
        opening = 1 - 0.8 * np.exp(-t / (0.03 * ratio))
        wave = np.sin(2 * np.pi * 87.3 * ratio * t + rng.uniform(0, 6))
        signal += opening * wave * np.exp(-t / (2.2 / ratio**0.7)) / ratio**0.9
    return signal * np.minimum(t / 0.012, 1) * np.clip((4.5 - t) / 0.5, 0, 1)


def scrape(ticks: int, duration: float, low: float, high: float):
    """Ridges: washboard, or guiro"""
    signal = np.zeros(int((duration + 0.05) * RATE))
    for index in range(ticks):
        part = puff(0.04, low, high, 0.005, 0.001, index % 4)
        start = int(duration * (index / ticks) ** 0.85 * RATE)
        signal[start : start + len(part)] += part * (0.5 + 0.5 * index / ticks)
    return signal


def scratch():
    """Record pushed then pulled by the hand"""
    t = times(0.24)
    speed = np.abs(np.sin(np.pi * t / 0.12))
    phase = 2 * np.pi * np.cumsum(250 + 900 * speed) / RATE
    signal = 0.5 * (np.sin(phase) + 0.5 * np.sin(2.1 * phase))
    signal += noise(0.24, 700, 2600, 6)
    return signal * speed * np.clip((0.24 - t) / 0.02, 0, 1)


def cuica(up=True):
    """Wet cloth on a stick under a drum: it laughs"""
    t = times(0.26)
    ratio = np.clip(t / 0.16, 0, 1)
    moving = 430 * 2 ** ((ratio if up else 1 - ratio) * 0.75)
    return oscillate(moving, t, (1, 0.5, 0.3, 0.12)) * envelope(t, 0.17, 0.02, 0.08)


def block(pitch, decay, second=1.6):
    """Piece of wood, or of iron"""
    partials = ((1, 1, decay), (second, 0.35, 0.5 * decay))
    return struck(pitch, times(0.5), partials, 0.0015)


DRUMS: Dict[str, Callable[[], np.ndarray]] = {
    # Africa
    "djembe_bass": lambda: layer(
        sweep(104, 74, 0.03, 0.17, 0.7), puff(0.05, 200, 900, 0.01)
    ),
    "djembe": lambda: drum_skin(262, 0.085, 0.12),
    "djembe_slap": lambda: drum_skin(392, 0.045, 0.45, 0.4),
    "dundun": lambda: sweep(112, 65, 0.035, 0.27, 1.1),
    # Deserts
    "dum": lambda: layer(sweep(135, 92, 0.025, 0.17, 0.7), puff(0.04, 200, 900, 0.01)),
    "tek": lambda: drum_skin(523, 0.03, 0.5, 0.3),
    "frame_drum": lambda: layer(
        sweep(98, 73, 0.05, 0.36, 1.3), 0.25 * puff(0.3, 300, 1500, 0.05)
    ),
    "frame_tap": lambda: drum_skin(311, 0.05, 0.3, 0.4),
    "riq": lambda: layer(jingles(9, 0.05), 0.12 * drum_skin(440, 0.03, 0.2, 0.3)),
    "sistrum": lambda: jingles(12, 0.07, 2300, 4600, 0.07, 5),
    # Australia, Asia
    "clapsticks": lambda: block(1180, 0.035, 2.3),
    "woodblock": lambda: block(880, 0.04),
    "low_woodblock": lambda: block(587, 0.05),
    "gong": gong,
    "taiko": lambda: layer(
        sweep(108, 58, 0.05, 0.33, 1.3), 0.5 * puff(0.15, 120, 700, 0.03)
    ),
    # Brazil
    "surdo": lambda: sweep(88, 65, 0.03, 0.26, 1.0),
    "agogo": lambda: block(698, 0.11, 2.16),
    "low_agogo": lambda: block(523, 0.13, 2.16),
    "cuica": cuica,
    "cuica_down": lambda: cuica(False),
    "guiro": lambda: scrape(14, 0.16, 1800, 5200),
    # Country and town
    "washboard": lambda: scrape(7, 0.07, 1800, 5000),
    "stomp": lambda: layer(
        sweep(100, 60, 0.03, 0.11, 0.5), 0.6 * puff(0.12, 150, 1100, 0.02)
    ),
    "bodhran": lambda: layer(
        sweep(125, 88, 0.05, 0.16, 0.7), 0.1 * puff(0.06, 500, 1800, 0.01)
    ),
    "scratch": scratch,
    "mouth_kick": lambda: layer(
        sweep(170, 62, 0.022, 0.1, 0.4), 0.3 * puff(0.06, 200, 900, 0.012)
    ),
    "mouth_snare": lambda: layer(
        0.6 * sweep(260, 190, 0.02, 0.035, 0.2), puff(0.2, 1100, 4200, 0.045, 0.004, 7)
    ),
    "mouth_hat": lambda: puff(0.1, 4200, 8000, 0.02, 0.004, 9),
}

"""Compose the musics of the games played with the rhythm: statue, guitar, orchestra, dance.

python script/create_rhythm_music.py            # all of them
python script/create_rhythm_music.py guitar

The orchestra has one file for each section, all with the same length: the game starts
them together and only changes their volumes.

Same theme, same tools and same loudness as script/create_music.py. The tempo and the
chords come from the games: the notes to catch are always on the beats of the music.
"""

import argparse
import time
from pathlib import Path

import numpy as np
from create_music import (
    BOUNCY,
    BRIDGE,
    DRUMS,
    FOLDER,
    RATE,
    SECOND,
    STRAIGHT,
    SYNCOPATED,
    THEME,
    F,
    Song,
    bell,
    brass,
    celesta,
    clarinet,
    double_bass,
    electric_piano,
    ensemble,
    envelope,
    flute,
    funk_bass,
    guitar,
    harp,
    limit,
    marimba,
    oscillate,
    pizzicato,
    pluck,
    puff,
    save,
    soft_harmonics,
    strings,
    struck,
    sweep,
    times,
    tuba,
    vibrato,
    warm_pad,
)

from quatro.games import dance_world, guitar_world, orchestra_world, statue_world
from quatro.games.guitar_world import BRIDGE_CHORDS, THEME_CHORDS

FORM = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))


# ------------------------------ instruments ------------------------------
def accordion(pitch, duration):
    """Three reeds which are not perfectly in tune, like in a French ball"""
    t = times(duration + 0.08)
    shape = envelope(t, duration, 0.025, 0.08, 0.25, 0.8)
    harmonics = soft_harmonics(pitch, 1900, slope=0.9)
    sides = []
    for shift in (0.1, 0.55):
        reeds = [
            oscillate(pitch * (1 + detune), t, harmonics, shift * (rank + 1))
            for rank, detune in enumerate((-0.0032, 0.0, 0.0038))
        ]
        sides.append(sum(reeds) * shape)
    return np.array(sides)


def overdrive(signal, gain: float):
    """Warm distortion of an amplifier"""
    return np.tanh(gain * signal / np.abs(signal).max())


def electric_guitar(pitch, duration):
    """Singing lead: a long note held by the amplifier"""
    t = times(duration + 0.12)
    moving = vibrato(pitch, t, 0.006, 5.4, 0.25)
    string = oscillate(moving, t, soft_harmonics(pitch, 1500))
    string += 0.5 * oscillate(moving * 1.002, t, soft_harmonics(pitch, 2200), 0.3)
    return overdrive(string, 2.2) * envelope(t, duration, 0.008, 0.12, 0.7, 0.55)


def power_chord(pitch, duration):
    """Root, fifth and octave, a bit muted"""
    t = times(duration + 0.1)
    strings = np.zeros_like(t)
    for ratio, level in ((1, 1.0), (1.5, 0.7), (2, 0.5)):
        string = pluck(pitch * ratio, duration, decay=0.9, bright=1.1)[: len(t)]
        strings[: len(string)] += level * string
    return overdrive(strings, 2.6) * envelope(t, duration, 0.004, 0.1, 0.5, 0.4)


def violins(pitch, duration):
    """Singing, with a faster attack than the accompaniment"""
    return ensemble(pitch, duration, 2600, 0.06, 0.25, 0.003)


def trumpet(pitch, duration):
    """Bright when the note starts"""
    t = times(duration + 0.1)
    moving = vibrato(pitch, t, 0.003, 5.0, 0.3)
    dark = oscillate(moving, t, soft_harmonics(pitch, 1300))
    clear = oscillate(moving, t, soft_harmonics(pitch, 3200))
    bright = 0.35 + 0.65 * np.exp(-t / 0.12)
    return (dark + bright * clear) * envelope(t, duration, 0.02, 0.1, 0.3, 0.75)


def kettledrum(pitch, duration):
    """Timpani, with a real note"""
    partials = ((1, 1, 0.55), (1.5, 0.5, 0.35), (1.99, 0.3, 0.25), (2.44, 0.15, 0.2))
    return struck(pitch, times(1.8), partials, 0.003)


def chuck(pitch, duration):
    """Muted funky guitar"""
    return pluck(pitch, duration, decay=0.11, bright=1.35, position=0.14)


# ------------------------------ the pieces ------------------------------
def statue() -> Song:
    """Garden party: everybody wants to dance, so the silence is a surprise"""
    bars = statue_world.NUM_BEATS // 4
    song = Song(statue_world.TEMPO, bars, F, room=0.8)  # Short reverb: clear stops
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    hop = ((0, 1, 0.45), (1, 5, 0.3), (2, 8, 0.45), (3, 5, 0.3))
    bass = song.track(double_bass, -4, 0.05, 0.05)
    after = song.track(accordion, -11, -0.35, 0.15)
    strum = song.track(guitar, -10, 0.4, 0.15)
    for start, part in form:
        bass.bass(start, part, hop)
        after.chords(start, part, "..x...x...x...x.", 65, length=0.22)
        strum.chords(start, part, "..x..ox...x..oxo", 69, length=0.2)
    lead = song.track(accordion, -2, 0.1, 0.2)
    lead.melody(0, THEME, BOUNCY, 1, legato=0.7)
    lead.melody(16, THEME, BOUNCY, 1, legato=0.7)
    wind = song.track(clarinet, -3, -0.1, 0.2)
    wind.melody(8, BRIDGE, BOUNCY, 0, legato=0.5)
    wind.melody(16, SECOND, SYNCOPATED, 0, 0.7, legato=0.6)
    wood = song.track(marimba, -6, 0.3, 0.2)  # Answers at the end of the phrases
    wood.melody(0, ((), (), (), (5, 6, 8)) * 2, {3: (2, 1, 1)}, 1)
    wood.melody(8, ((), (8, 5, 3), (), (8, 6, 3)) * 2, SYNCOPATED, 1)
    plucks = song.track(pizzicato, -7, -0.3, 0.2)
    plucks.melody(16, THEME, BOUNCY, 1, 0.8, shift=2)
    song.drum("kick", -9, 0, 0.02).hits(0, bars, "x.......x.......")
    song.drum("clap", -12, -0.15, 0.1).hits(0, bars, "....x.......x...")
    song.drum("bells", -19, 0.3, 0.1).hits(0, bars, "x.o.x.o.x.o.x.o.")
    song.drum("wood", -16, 0.45).hits(0, bars, "......x.......xo|......x...x.x...")
    song.drum("tom", -11, -0.3).hits(7, 9, "........x.x.xxxx|" + _silent_bars(7))
    return song


def guitar_hero() -> Song:
    """Rock concert, slow enough for two small arms. The melody is on the beats"""
    bars = guitar_world.NUM_BEATS // guitar_world.BAR
    song = Song(guitar_world.TEMPO, bars, F, room=1.4)
    form = ((0, THEME_CHORDS), (8, BRIDGE_CHORDS), (16, THEME_CHORDS))
    drive = tuple((beat / 2, 1, 0.4) for beat in range(7)) + ((3.5, 5, 0.4),)
    bass = song.track(funk_bass, -5, 0, 0.03)
    chug = song.track(power_chord, -9, -0.45, 0.12)
    ring = song.track(power_chord, -10, 0.45, 0.2)
    organ = song.track(electric_piano, -12, 0.15, 0.25)
    for start, part in form:
        bass.bass(start, part, drive)
        chug.bass(start, part, drive, -1)
        ring.bass(start, part, ((0, 1, 1.8), (2, 1, 1.8)), -1)
        organ.chords(start, part, "x.......x.......", 64)
    lead = song.track(electric_guitar, -2, 0.05, 0.3)
    lead.melody(0, THEME, BOUNCY, 0, legato=0.9)
    lead.melody(8, BRIDGE, STRAIGHT, 0, legato=0.9)
    lead.melody(16, THEME, BOUNCY, 1, 0.9, legato=0.9)
    second = song.track(electric_guitar, -7, -0.3, 0.3)
    second.melody(16, SECOND, BOUNCY, 0, 0.8, legato=0.85)
    shine = song.track(celesta, -9, 0.35, 0.35)
    shine.melody(8, BRIDGE, STRAIGHT, 1)
    shine.melody(16, THEME, BOUNCY, 1, 0.8)
    song.drum("kick", -6, 0, 0.03).hits(0, bars, "x.....x.x.......|x.....x.x.o.....")
    song.drum("snare", -8, 0.05, 0.2).hits(0, bars, "....x.......x...")
    song.drum("hat", -18, 0.3, 0.05).hits(0, 16, "x.o.x.o.x.o.x.o.")
    song.drum("open_hat", -19, 0.3, 0.08).hits(16, bars - 16, "x...x...x...x...")
    song.drum("clap", -14, -0.25, 0.2).hits(8, 8, "....x.......x...")
    fill = "........x.xxx.xx|" + _silent_bars(7)
    song.drum("tom", -9, -0.25, 0.15).hits(7, bars - 7, fill)
    crash = "x...............|" + _silent_bars(7)
    song.drum("triangle", -22, 0.5, 0.5).hits(0, bars, crash)
    return song


def _silent_bars(count: int) -> str:
    return "|".join(["."] * count)


# ------------------------------ the orchestra ------------------------------
def _concert(bars: int = orchestra_world.NUM_BEATS // orchestra_world.BAR) -> Song:
    """The same hall for everybody"""
    return Song(orchestra_world.TEMPO, bars, F, room=1.9)


def orchestra() -> Song:
    """What is always heard: soft, and already beautiful without the sections"""
    song = _concert()
    clouds = song.track(warm_pad, -7, 0, 0.4)
    waves = song.track(harp, -6, -0.15, 0.35)
    low = song.track(double_bass, -7, 0.1, 0.15)
    for start, part in FORM:
        clouds.chords(start, part, "x", 60)
        waves.arpeggio(start, part, (0, 1, 2, 3, 4, 3, 2, 1), 57)
        low.bass(start, part, ((0, 1, 1.6), (2, 5, 1.4)))
    bells = song.track(celesta, -6, 0.15, 0.4)
    bells.melody(0, THEME, STRAIGHT, 1, 0.8)
    bells.melody(8, BRIDGE, STRAIGHT, 1, 0.8)
    bells.melody(16, THEME, STRAIGHT, 1, 0.8)
    return song


def orchestra_strings() -> Song:
    """The theme, and a lively accompaniment"""
    song = _concert()
    first = song.track(violins, -1, -0.45, 0.3)
    second = song.track(violins, -6, -0.2, 0.3)
    cellos = song.track(strings, -6, -0.05, 0.3)
    bows = song.track(pizzicato, -8, -0.55, 0.25)
    for start, part, melody, lower in (
        (0, THEME_CHORDS, THEME, SECOND),
        (8, BRIDGE_CHORDS, BRIDGE, ()),
        (16, THEME_CHORDS, THEME, SECOND),
    ):
        first.melody(start, melody, STRAIGHT, 1)
        second.melody(start, lower or melody, STRAIGHT, 0, 0.8)
        cellos.bass(start, part, ((0, 1, 1.9), (2, 5, 0.95), (3, 3, 0.95)), -1)
        bows.chords(start, part, "x.x.x.x.x.x.x.x.", 69, length=0.2)
    return song


def orchestra_winds() -> Song:
    """Birds: quick notes running above the theme"""
    song = _concert()
    birds = song.track(flute, -2, 0.5, 0.3)
    reeds = song.track(clarinet, -4, 0.3, 0.25)
    for start, part in FORM:
        order = (0, 1, 2, 3, 4, 3, 2, 1) if start != 8 else (3, 2, 3, 4, 3, 2, 1, 2)
        birds.arpeggio(start, part, order, 76, length=0.34)
    reeds.melody(0, SECOND, BOUNCY, 1, legato=0.7)
    reeds.melody(8, BRIDGE, BOUNCY, 0, legato=0.7)
    reeds.melody(16, SECOND, BOUNCY, 1, legato=0.7)
    return song


def orchestra_brass() -> Song:
    """Fanfare"""
    song = _concert()
    horns = song.track(brass, -4, -0.35, 0.3)
    low = song.track(tuba, -6, -0.15, 0.12)
    for start, part in FORM:
        horns.chords(start, part, "x.....x.x.......", 60, length=0.9)
        low.bass(start, part, ((0, 1, 0.8), (1.5, 1, 0.35), (2, 5, 0.8), (3, 1, 0.7)))
    lead = song.track(trumpet, -2, -0.3, 0.3)
    calls = ((1, 3, 5), (6, 5, 6), (8, 6, 8), (5, 7, 9))
    calls += ((8, 5, 8), (6, 5, 6), (6, 5, 7), (8,))
    gallop = {3: (0.75, 0.25, 2), 1: (3,)}
    lead.melody(0, calls, gallop, 0, legato=0.85)
    lead.melody(8, BRIDGE, BOUNCY, 0, legato=0.8)
    lead.melody(16, calls, gallop, 0, legato=0.85)
    return song


def orchestra_drums() -> Song:
    """A happy parade, with a glockenspiel"""
    song = _concert()
    skins = song.track(kettledrum, -3, 0.25, 0.2)
    for start, part in FORM:
        skins.bass(start, part, ((0, 1, 1), (2, 5, 1), (3, 5, 1), (3.5, 5, 1)))
    shine = song.track(bell, -7, 0.55, 0.3)
    shine.melody(0, THEME, STRAIGHT, 2)
    shine.melody(8, BRIDGE, STRAIGHT, 1)
    shine.melody(16, THEME, STRAIGHT, 2)
    march = "x..ox.o.x..ooxoo|x..ox.o.x.oxoxxx"
    song.drum("snare", -7, 0.35, 0.2).hits(0, song.bars, march)
    song.drum("kick", -6, 0.2, 0.15).hits(0, song.bars, "x.......x.......")
    song.drum("triangle", -15, 0.6, 0.3).hits(0, song.bars, "x...x...x...x.x.")
    swell = _silent_bars(7) + "|..x."
    song.drum("cymbal", -12, 0.4, 0.3).hits(0, song.bars, swell)
    return song


def orchestra_finale() -> Song:
    """Two bars of crescendo, then the last chord. This one is not a loop"""
    song = _concert(6)
    beats = round(orchestra_world.CRESCENDO * orchestra_world.TEMPO / 60)
    bows = song.track(violins, -4, -0.3, 0.3)
    skins = song.track(kettledrum, -5, 0.25, 0.25)
    for step in range(4 * beats):  # Everybody trembles on the fifth
        loud = 0.16 + 0.84 * (step / (4 * beats)) ** 1.6
        for degree in (5, 7, 9, 11):
            bows.note(step / 4, song.note(degree, 0), 0.22, loud / 2)
        skins.note(step / 4, song.note(5, -2), 1, loud)
    climb = song.track(flute, -7, 0.4, 0.3)
    horns = song.track(trumpet, -6, -0.2, 0.3)
    for step in range(2 * beats):
        loud = 0.3 + 0.7 * step / (2 * beats)
        climb.note(step / 2, song.note(step - 2, 1), 0.45, loud)
        if step % 2 == 0:
            horns.note(step / 2, song.note(step // 2 - 2, 0), 0.9, loud)
    swell = song.drum("cymbal", -9, 0.2, 0.3)  # Its peak is after 1.8 s
    swell.add(beats - 1.8 * song.tempo / 60, DRUMS["cymbal"](), 1.0)
    chord = song.track(violins, 1, -0.1, 0.5)
    loud_brass = song.track(brass, 0, 0.1, 0.5)
    for degree in (1, 5, 8, 10, 12, 15):
        chord.note(beats, song.note(degree, 0), 4.5, 0.8)
        loud_brass.note(beats, song.note(degree, -1), 4.5, 0.8)
    low = song.track(tuba, -2, 0, 0.2)
    low.note(beats, song.note(1, -2), 4)
    end = song.track(kettledrum, 0, 0.2, 0.3)
    shine = song.track(bell, -3, 0.3, 0.5)
    for beat, loud in ((0, 1.0), (0.5, 0.5), (1, 0.6), (1.5, 0.5), (2, 1.0)):
        end.note(beats + beat, song.note(1, -2), 2, loud)
    for index, degree in enumerate((8, 10, 12, 15)):
        shine.note(beats + 0.25 * index, song.note(degree, 1), 3)
    return song


def crash() -> np.ndarray:
    """Cymbals and big drum: an answer to a big gesture"""
    t = times(1.6)
    signal = np.zeros((2, len(t)))
    for side in range(2):
        metal = puff(1.6, 2200, 9000, 0.35, 0.002, 20 + side)
        metal += 0.6 * puff(1.6, 900, 5000, 0.12, 0.002, 30 + side)
        signal[side] = 0.5 * metal
    drum = sweep(95, 46, 0.05, 0.28, 1.6)
    return limit(0.75 * (signal + drum) * np.clip((1.6 - t) / 0.3, 0, 1))


def applause() -> np.ndarray:
    """Hundreds of hands"""
    duration = 6.0
    t = times(duration)
    rng = np.random.default_rng(4)
    hands = [
        puff(0.08, low, 2.6 * low, 0.011, 0.001, seed)
        for seed, low in enumerate(rng.uniform(600, 1500, 24))
    ]
    signal = np.zeros((2, len(t)))
    for _ in range(round(150 * duration)):
        start = int(rng.uniform(0, len(t) - 0.09 * RATE))
        hand = hands[rng.integers(len(hands))] * rng.uniform(0.2, 1.0) ** 2
        pan = rng.uniform(0.15, 0.85)
        for side, level in enumerate((1 - pan, pan)):
            signal[side, start : start + len(hand)] += level * hand
    shape = np.minimum(t / 0.5, 1) * np.clip((duration - t) / 2.5, 0, 1)
    signal *= shape
    return limit(signal * 0.09 / np.sqrt((signal**2).mean()))


# ------------------------------ the dance floor ------------------------------
def dance() -> Song:
    """Disco: nobody can stay still"""
    bars = dance_world.NUM_BEATS // dance_world.BAR
    song = Song(dance_world.TEMPO, bars, F, room=1.1)
    jump = tuple((beat / 2, 8 if beat % 2 else 1, 0.32) for beat in range(6))
    jump += ((3, 5, 0.3), (3.5, 6, 0.2), (3.75, 7, 0.2))
    bass = song.track(funk_bass, -3, 0, 0.03)
    scratch = song.track(chuck, -9, 0.5, 0.1)
    keys = song.track(electric_piano, -10, -0.4, 0.2)
    for start, part in FORM:
        bass.bass(start, part, jump)
        scratch.chords(start, part, "x.xo.xx.o.xo.xxo", 72, length=0.1)
        keys.chords(start, part, "x..x..x...x..x..", 65, length=0.3)
    horns = song.track(brass, -3, 0.15, 0.2)
    horns.melody(0, THEME, SYNCOPATED, 1, legato=0.6)
    horns.melody(16, THEME, SYNCOPATED, 1, legato=0.6)
    sky = song.track(violins, -5, -0.2, 0.35)  # Falling, like in the seventies
    falls = ((12, 10, 8), (), (11, 10, 8), (), (12, 10, 8), (), (9, 8, 7), (8,))
    sky.melody(0, falls, {3: (2, 0.5, 1.5), 1: (3,)}, 0, 0.8)
    sky.melody(8, BRIDGE, STRAIGHT, 1)
    sky.melody(16, falls, {3: (2, 0.5, 1.5), 1: (3,)}, 0, 0.9)
    wind = song.track(flute, -6, 0.3, 0.3)
    wind.melody(8, BRIDGE, SYNCOPATED, 1, legato=0.7)
    stabs = song.track(trumpet, -8, -0.3, 0.2)
    stabs.chords(0, THEME_CHORDS, "......x...x.....", 72, length=0.2)
    stabs.chords(16, THEME_CHORDS, "......x...x...xx", 72, length=0.2)
    shine = song.track(celesta, -8, 0.4, 0.3)
    shine.melody(16, THEME, SYNCOPATED, 2, 0.8)
    song.drum("kick", -4, 0, 0.02).hits(0, bars, "x...x...x...x...")
    song.drum("clap", -9, 0.05, 0.15).hits(0, bars, "....x.......x...")
    song.drum("snare", -14, 0.05, 0.1).hits(0, bars, "....x.......x..o")
    song.drum("open_hat", -15, 0.25, 0.05).hits(0, bars, "..x...x...x...x.")
    song.drum("hat", -23, -0.25, 0.05).hits(0, bars, "xoxoxoxoxoxoxoxo")
    song.drum("conga", -13, -0.4, 0.12).hits(8, 16, "..x..x.x..x..xx.")
    song.drum("tumba", -13, -0.3, 0.12).hits(8, 16, "x.......x..x....")
    fill = "........x.xxx.xx|" + _silent_bars(7)
    song.drum("tom", -9, -0.2, 0.12).hits(7, bars - 7, fill)
    return song


PIECES = {
    "statue": statue,
    "guitar": guitar_hero,
    "orchestra": orchestra,
    "orchestra_strings": orchestra_strings,
    "orchestra_winds": orchestra_winds,
    "orchestra_brass": orchestra_brass,
    "orchestra_drums": orchestra_drums,
    "orchestra_finale": orchestra_finale,
    "dance": dance,
}
EFFECTS = {"orchestra_crash": crash, "orchestra_applause": applause}
FADE = 2.5  # seconds, at the end of the last chord


def create_sound(name: str) -> np.ndarray:
    if name in EFFECTS:
        return EFFECTS[name]()
    signal = PIECES[name]().mix()
    if name == "orchestra_finale":
        left = (signal.shape[1] - np.arange(signal.shape[1])) / RATE
        signal = signal * np.clip(left / FADE, 0, 1) ** 2
    return signal


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("pieces", nargs="*", help=", ".join([*PIECES, *EFFECTS]))
    parser.add_argument("-o", "--output", type=Path, default=FOLDER)
    args = parser.parse_args()
    for name in args.pieces or [*PIECES, *EFFECTS]:
        begin = time.perf_counter()
        music = create_sound(name)
        save(music, args.output / f"music_{name}.ogg")
        rms = 10 * np.log10((music**2).mean())
        print(
            f"{name}: {music.shape[1] / RATE:.2f} s, RMS {rms:.1f} dBFS, "
            f"peak {np.abs(music).max():.2f} ({time.perf_counter() - begin:.0f} s)"
        )

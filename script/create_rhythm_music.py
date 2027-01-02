"""Compose the musics of the two games played with the rhythm: statue and guitar.

python script/create_rhythm_music.py            # both
python script/create_rhythm_music.py guitar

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
    FOLDER,
    RATE,
    SECOND,
    STRAIGHT,
    SYNCOPATED,
    THEME,
    F,
    Song,
    celesta,
    clarinet,
    double_bass,
    electric_piano,
    envelope,
    funk_bass,
    guitar,
    marimba,
    oscillate,
    pizzicato,
    pluck,
    save,
    soft_harmonics,
    times,
    vibrato,
)

from quatro.games import guitar_world, statue_world
from quatro.games.guitar_world import BRIDGE_CHORDS, THEME_CHORDS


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


PIECES = {"statue": statue, "guitar": guitar_hero}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("pieces", nargs="*", help=", ".join(PIECES))
    parser.add_argument("-o", "--output", type=Path, default=FOLDER)
    args = parser.parse_args()
    for name in args.pieces or PIECES:
        begin = time.perf_counter()
        music = PIECES[name]().mix()
        save(music, args.output / f"music_{name}.ogg")
        rms = 10 * np.log10((music**2).mean())
        print(
            f"{name}: {music.shape[1] / RATE:.2f} s, RMS {rms:.1f} dBFS, "
            f"peak {np.abs(music).max():.2f} ({time.perf_counter() - begin:.0f} s)"
        )

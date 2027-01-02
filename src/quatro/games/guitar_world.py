"""Notes coming on two lanes, in rhythm with the music: the rules, without any graphics.

The left arm catches the notes of the left lane, the right arm those of the right lane.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from quatro.control.body_motion import LEFT, RIGHT

# The music: script/create_rhythm_music.py uses the same values
TEMPO = 100.0  # beats per minute
BAR = 4  # beats
THEME_CHORDS = (1, 6, 4, 5, 1, 6, (2, 5), 1)  # One for each bar. Two in the same bar
BRIDGE_CHORDS = (4, 1, 2, 6, 4, 1, 2, 5)
CHORDS = THEME_CHORDS + BRIDGE_CHORDS + THEME_CHORDS
NUM_BEATS = BAR * len(CHORDS)  # In the loop
# Sounds of the notes: chimes (F G A C D) belonging to the chord
CHIMES = {1: (0, 2, 3), 2: (1, 4), 4: (0, 4), 5: (1, 3), 6: (0, 2, 4)}

LATENCY = 0.2  # seconds, between a gesture and its detection
EARLY, LATE = 0.35, 0.45  # seconds around the note
AHEAD = 5.0  # seconds. The notes are known in advance
FIRST_NOTE = 4.6  # seconds after the beginning
MAX_RELEASE = 0.5  # seconds. The arm may disappear during a long note
ENDING = 9.0  # seconds: last long note, then fireworks
HELP_AFTER = 4  # Missed notes in a row

WAITING, HOLDING, CAUGHT, MISSED = "waiting", "holding", "caught", "missed"
# Events: (name, note)
HIT, HELD, TICK, MISS = "hit", "held", "tick", "miss"
HELP, FINALE = "help", "finale"

BOTH = (LEFT, RIGHT)
L, R = (LEFT,), (RIGHT,)
Step = Tuple[int, Sequence[int], int]  # Beat, arms, number of beats to hold
# Two bars each. An arm has always two beats to go down and up again
EASY = (
    ((0, L, 0), (2, R, 0), (4, L, 0), (6, R, 0)),
    ((0, R, 0), (2, L, 0), (4, R, 0), (6, L, 0)),
    ((0, L, 0), (2, L, 0), (4, R, 0), (6, R, 0)),
)
TOGETHER = (
    ((0, L, 0), (2, R, 0), (4, BOTH, 0)),
    ((0, R, 0), (2, L, 0), (4, BOTH, 0), (6, BOTH, 0)),
)
LONG = (
    ((0, L, 3), (5, R, 0)),
    ((0, R, 3), (5, L, 0)),
    ((0, L, 0), (2, R, 0), (4, BOTH, 2)),
)
FAST = (
    ((0, L, 0), (1, R, 0), (2, L, 0), (4, R, 0), (5, L, 0), (6, R, 0)),
    ((0, R, 0), (1, L, 0), (2, R, 0), (3, L, 0), (5, BOTH, 0)),
    ((0, L, 0), (1, R, 0), (3, BOTH, 0), (5, L, 0), (6, R, 0)),
)
# The most difficult patterns, for each part of the game
LEVELS = (EASY, TOGETHER, LONG, TOGETHER, FAST, LONG, FAST)
FINAL_LENGTH = 4


@dataclass(eq=False)
class Note:
    beat: float
    side: int
    length: int = 0  # beats. 0 = short
    double: bool = False  # The other arm at the same time
    state: str = WAITING
    final: bool = False
    released: float = 0.0  # seconds without the arm, for the long notes
    ticks: int = 0


def chime_at(beat: float, variant: int = 0) -> int:
    """Number of the chime in tune with the music at this time"""
    bar, place = divmod(beat + 0.25, BAR)
    chord = CHORDS[int(bar) % len(CHORDS)]
    if isinstance(chord, tuple):
        chord = chord[place >= BAR / 2]
    choices = CHIMES[chord]
    return choices[variant % len(choices)]


class GuitarGame:
    """
    notes: the next ones, and those which have just been played
    show: 0 to 1, how lively the concert is
    """

    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.beat = 0.0
        self.beat_duration = 60 / TEMPO
        self.notes: List[Note] = []
        self.hits = self.misses = self.row = 0
        self.missed_row = 0  # One after the other
        self.expected = 0.55 * (duration - FIRST_NOTE - ENDING) * TEMPO / 60
        self.ended = False  # No more notes
        self.finale_time: Optional[float] = None
        self.finished = False
        self._next: Optional[float] = None  # Beat of the next pattern
        self._pattern = -1
        self._was_raised = [False, False]
        self.events: List[Tuple[str, Optional[Note]]] = []

    @property
    def show(self) -> float:
        if self.finale_time is not None:
            return 1.0
        played = min(self.time / (self.duration - ENDING), 1.0)
        return min(0.45 * played + 0.75 * self.hits / self.expected, 1.0)

    def delay(self, beat: float) -> float:
        """Seconds before this beat. Negative in the past"""
        return (beat - self.beat) * self.beat_duration

    def update(
        self,
        dt: float,
        playing: bool,
        raised: Sequence[bool],
        beat: float,
        beat_duration: float = 60 / TEMPO,
    ) -> List[Tuple[str, Optional[Note]]]:
        """
        Args:
            raised: for each arm
            beat: position in the music, never goes back to 0
        """
        self.events = []
        previous, self.beat, self.beat_duration = self.beat, beat, beat_duration
        if playing:
            self.time += dt
            self._create_notes()
        for side in BOTH:
            if playing:
                new = raised[side] and not self._was_raised[side]
                self._judge(side, raised[side], new)
                self._hold(dt, side, raised[side], previous)
            self._was_raised[side] = raised[side]
        if not playing:  # The notes go away, this is not a mistake
            for note in self.notes:
                if note.state in (WAITING, HOLDING) and self.delay(note.beat) < 0:
                    note.state = MISSED
        self.notes = [n for n in self.notes if self.delay(n.beat + n.length) > -1.5]
        self._update_finale(dt)
        return self.events

    # The chart

    def _create_notes(self) -> None:
        if self.ended:
            return
        if self._next is None or self.delay(self._next) < AHEAD - 2.5:
            # At the beginning, or when the player comes back: on the next bar
            start = self.beat + FIRST_NOTE / self.beat_duration
            self._next = BAR * math.ceil(start / BAR)
        while self.delay(self._next) < AHEAD and not self.ended:
            if self.time + self.delay(self._next) > self.duration - ENDING:
                self._add(self._next, BOTH, FINAL_LENGTH, final=True)
                self.ended = True
                return
            for step, sides, length in self._choose_pattern():
                self._add(self._next + step, sides, length)
            self._next += 2 * BAR

    def _choose_pattern(self) -> Sequence[Step]:
        """The first ones are easy, and when the player is lost too"""
        self._pattern += 1
        if self._pattern == 0:
            return EASY[0]
        if self.missed_row >= HELP_AFTER:
            return random.choice(EASY)
        played = self.time / (self.duration - ENDING)
        level = min(int(played * len(LEVELS)), len(LEVELS) - 1)
        return random.choice(LEVELS[level])

    def _add(self, beat, sides, length: int, final: bool = False) -> None:
        double = len(sides) == 2
        for side in sides:
            self.notes.append(Note(beat, side, length, double, final=final))

    # The player

    def _judge(self, side: int, raised: bool, new: bool) -> None:
        """Only the oldest note. new: the arm has just been raised"""
        for note in self.notes:
            if note.side != side or note.state != WAITING:
                continue
            late = -self.delay(note.beat)
            if late > LATE + LATENCY:
                self._miss(note)
                continue
            if new and late > LATENCY - EARLY or raised and late >= 0:
                self._catch(note)
            return

    def _catch(self, note: Note) -> None:
        note.state = HOLDING if note.length else CAUGHT
        self.hits += 1
        self.row += 1
        self.missed_row = 0
        self.events.append((HIT, note))

    def _miss(self, note: Note) -> None:
        note.state = MISSED
        self.misses += 1
        self.row = 0
        self.missed_row += 1
        self.events.append((MISS, note))
        if self.missed_row % HELP_AFTER == 0:
            self.events.append((HELP, note))

    def _hold(self, dt: float, side: int, raised: bool, previous: float) -> None:
        for note in self.notes:
            if note.side != side or note.state != HOLDING:
                continue
            note.released = 0.0 if raised else note.released + dt
            if self.delay(note.beat + note.length) <= 0:
                note.state = CAUGHT
                self.events.append((HELD, note))
            elif note.released > MAX_RELEASE:
                note.state = CAUGHT
            elif math.floor(self.beat) > max(math.floor(previous), note.beat):
                note.ticks += 1
                self.events.append((TICK, note))

    def _update_finale(self, dt: float) -> None:
        if self.finale_time is not None:
            self.finale_time += dt
            self.finished = self.time >= self.duration or self.finale_time > ENDING + 4
        elif self.ended and not any(n.state in (WAITING, HOLDING) for n in self.notes):
            self.finale_time = 0.0
            self.events.append((FINALE, None))

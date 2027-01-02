"""A dancer shows moves in rhythm and the child copies them: the rules, without graphics.

Every move is known long in advance, and a wide window around its beat counts. Just
jiggling with the music is useful too: the party grows with everything.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion

# The music: script/create_rhythm_music.py uses the same values
TEMPO = 108.0  # beats per minute
BAR = 4  # beats
GROOVE_CHORDS = (1, 6, 4, 5, 1, 6, (2, 5), 1)  # One for each bar. Two in the same bar
BREAK_CHORDS = (4, 1, 2, 6, 4, 1, 2, 5)
CHORDS = GROOVE_CHORDS + BREAK_CHORDS + GROOVE_CHORDS
NUM_BEATS = BAR * len(CHORDS)  # In the loop
# Sounds of the successes: chimes (F G A C D) belonging to the chord
CHIMES = {1: (0, 2, 3), 2: (1, 4), 4: (0, 4), 5: (1, 3), 6: (0, 2, 4)}

# The moves. Left and right of the screen, like in a mirror
ARMS_UP, ARMS_WIDE, LEFT_ARM, RIGHT_ARM = "up", "wide", "left_arm", "right_arm"
WAVE, CROUCH, STEP_LEFT, STEP_RIGHT = "wave", "crouch", "step_left", "step_right"
MOVES = (ARMS_UP, ARMS_WIDE, LEFT_ARM, RIGHT_ARM, WAVE, CROUCH, STEP_LEFT, STEP_RIGHT)

LATENCY = 0.2  # seconds, between a gesture and its detection
EARLY = 0.55  # seconds before the beat
LATE = 1.5  # seconds after it, or 85% of the time before the next move
AHEAD = 9.0  # seconds. The moves are known in advance
FIRST_MOVE = 4.6  # seconds after the beginning
ENDING = 12.0  # seconds: the big choreography
HELP_AFTER = 3  # Missed moves in a row
HOME_DELAY = 2.5  # seconds. Usual place of the player
STEP = 0.16  # Move aside, relative to the usual place
DANCING = 0.5  # Movement counting as free dancing

WAITING, DONE, MISSED = "waiting", "done", "missed"
# Events: (name, step)
HIT, MISS, HELP, FINALE, LAST = "hit", "miss", "help", "finale", "last"

Pattern = Sequence[Tuple[int, str]]  # Beat, move. Two bars each
# One move every 4 beats. The first ones, always in this order: all the moves
LESSON: Sequence[Pattern] = (
    ((0, ARMS_UP), (4, ARMS_WIDE)),
    ((0, LEFT_ARM), (4, RIGHT_ARM)),
    ((0, WAVE), (4, CROUCH)),
    ((0, STEP_LEFT), (4, STEP_RIGHT)),
)
EASY: Sequence[Pattern] = (
    ((0, ARMS_UP), (4, WAVE)),
    ((0, ARMS_WIDE), (4, ARMS_UP)),
)
MEDIUM: Sequence[Pattern] = (
    ((0, LEFT_ARM), (2, RIGHT_ARM), (4, ARMS_UP)),
    ((0, CROUCH), (2, ARMS_UP), (4, WAVE)),
    ((0, STEP_LEFT), (2, STEP_RIGHT), (4, ARMS_WIDE)),
    ((0, ARMS_WIDE), (2, ARMS_UP), (4, CROUCH)),
)
FAST: Sequence[Pattern] = (
    ((0, LEFT_ARM), (2, RIGHT_ARM), (4, LEFT_ARM), (6, RIGHT_ARM)),
    ((0, CROUCH), (2, ARMS_UP), (4, CROUCH), (6, ARMS_UP)),
    ((0, STEP_LEFT), (2, STEP_RIGHT), (4, ARMS_WIDE), (6, ARMS_UP)),
    ((0, ARMS_WIDE), (2, WAVE), (4, LEFT_ARM), (6, RIGHT_ARM)),
)
LEVELS = (MEDIUM, MEDIUM, FAST)
# Everybody together
CHOREOGRAPHY = (LEFT_ARM, RIGHT_ARM, ARMS_WIDE, ARMS_UP, WAVE, LEFT_ARM, RIGHT_ARM)
CHOREOGRAPHY += (CROUCH, ARMS_UP)


@dataclass(eq=False)
class Step:
    beat: float
    move: str
    length: int  # beats before the next one
    state: str = WAITING
    seen: bool = False  # The player has made the move
    finale: bool = False


def chime_at(beat: float, variant: int = 0) -> int:
    """Number of the chime in tune with the music at this time"""
    bar, place = divmod(beat + 0.25, BAR)
    chord = CHORDS[int(bar) % len(CHORDS)]
    if isinstance(chord, tuple):
        chord = chord[place >= BAR / 2]
    choices = CHIMES[chord]
    return choices[variant % len(choices)]


def is_doing(move: str, motion: BodyMotion, home: float = 0.0) -> bool:
    """Generous: young children are not precise. home: usual side of the player"""
    left, right = motion.hands
    if move == ARMS_UP:
        return motion.arms_up
    if move == ARMS_WIDE:
        level = None not in (left, right) and max(abs(left.y), abs(right.y)) < 0.9
        return motion.arms_wide or level and motion.spread > 0.5
    if move in (LEFT_ARM, RIGHT_ARM):
        side = LEFT if move == LEFT_ARM else RIGHT
        hand, other = (left, right) if side == LEFT else (right, left)
        return motion.is_raised(side) and (other is None or other.y > hand.y + 0.5)
    if move == WAVE:
        return motion.flapped or motion.energy > 0.45
    if move == CROUCH:
        return motion.crouch > 0.4
    sign = -1 if move == STEP_LEFT else 1
    return sign * (motion.side - home) > STEP or sign * motion.lean > 0.5


class DanceGame:
    """
    steps: the next moves, and the last ones
    groove: 0 to 1, how much the player is dancing. Smooth
    show: 0 to 1, how lively the party is
    """

    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.beat = 0.0
        self.beat_duration = 60 / TEMPO
        self.steps: List[Step] = []
        self.hits = self.misses = self.row = self.missed_row = 0
        self.groove = self.danced = 0.0  # danced: in seconds
        self.home = 0.0
        self.expected = 0.45 * (duration - FIRST_MOVE - ENDING) / (3 * 60 / TEMPO)
        self.finale_beat: Optional[float] = None  # First move of the choreography
        self.in_finale = self.finished = False
        self._next: Optional[float] = None  # Beat of the next pattern
        self._pattern = 0
        self.events: List[Tuple[str, Optional[Step]]] = []

    @property
    def show(self) -> float:
        if self.in_finale:
            return 1.0
        length = self.duration - ENDING
        played, danced = min(self.time / length, 1.0), min(self.danced / length, 1.0)
        return min(0.4 * played + 0.5 * danced + 0.5 * self.hits / self.expected, 1.0)

    def delay(self, beat: float) -> float:
        """Seconds before this beat. Negative in the past"""
        return (beat - self.beat) * self.beat_duration

    @property
    def current(self) -> Optional[Step]:
        """The move shown by the dancer"""
        past = [step for step in self.steps if self.delay(step.beat) <= 0]
        return past[-1] if past else None

    def update(
        self,
        dt: float,
        playing: bool,
        motion: BodyMotion,
        beat: float,
        beat_duration: float = 60 / TEMPO,
    ) -> List[Tuple[str, Optional[Step]]]:
        """beat: position in the music, never goes back to 0"""
        self.events = []
        self.beat, self.beat_duration = beat, beat_duration
        movement = min(motion.movement / 1.6, 1.0) if playing else 0.0
        delay = 0.25 if movement > self.groove else 0.9
        self.groove += (movement - self.groove) * min(1.0, dt / delay)
        if playing:
            self.time += dt
            self.danced += dt * (motion.movement > DANCING)
            self._create_steps()
            self.home += (motion.side - self.home) * min(1.0, dt / HOME_DELAY)
        elif self.finale_beat is not None and not self.finished:
            self.finale_beat = self._next = None  # Again when the player comes back
            self.steps = [s for s in self.steps if self.delay(s.beat) <= 0]
        for step in self.steps:
            self._judge(step, playing, motion)
        self.steps = [s for s in self.steps if self.delay(s.beat + s.length) > -2.0]
        self._update_finale()
        return self.events

    # The choreography

    def _create_steps(self) -> None:
        if self.finale_beat is not None:
            return
        if self._next is None or self.delay(self._next) < AHEAD - 5.5:
            # At the beginning, or when the player comes back: on the next bar
            start = self.beat + FIRST_MOVE / self.beat_duration
            self._next = BAR * math.ceil(start / BAR)
        while self.delay(self._next) < AHEAD:
            if self.time + self.delay(self._next) > self.duration - ENDING:
                self.finale_beat = self._next
                self._add([(2 * i, move) for i, move in enumerate(CHOREOGRAPHY)], True)
                return
            self._add(self._choose_pattern())
            self._next += 2 * BAR

    def _choose_pattern(self) -> Pattern:
        self._pattern += 1
        if self._pattern <= len(LESSON):
            return LESSON[self._pattern - 1]
        if self.missed_row >= HELP_AFTER:
            return random.choice(EASY)
        start = len(LESSON) * 2 * BAR * self.beat_duration + FIRST_MOVE
        played = (self.time - start + AHEAD) / (self.duration - ENDING - start)
        level = min(max(int(played * len(LEVELS)), 0), len(LEVELS) - 1)
        return random.choice(LEVELS[level])

    def _add(self, pattern: Pattern, finale: bool = False) -> None:
        end = 2 * len(pattern) + 2 if finale else 2 * BAR
        beats = [beat for beat, _ in pattern] + [end]
        for (beat, move), following in zip(pattern, beats[1:]):
            step = Step(self._next + beat, move, following - beat, finale=finale)
            self.steps.append(step)

    # The player

    def _judge(self, step: Step, playing: bool, motion: BodyMotion) -> None:
        if step.state != WAITING:
            return
        late = -self.delay(step.beat)
        if not playing:  # This is not a mistake
            if late > 0:
                step.state = MISSED
            return
        if late > LATENCY - EARLY and is_doing(step.move, motion, self.home):
            step.seen = True
        if step.seen and late >= -0.05:  # Celebrated with the music
            step.state = DONE
            self.hits += 1
            self.row += 1
            self.missed_row = 0
            self.events.append((HIT, step))
        elif late > min(0.85 * step.length * self.beat_duration, LATE) + LATENCY:
            step.state = MISSED
            self.misses += 1
            self.row = 0
            self.missed_row += 1
            self.events.append((MISS, step))
            if self.missed_row % HELP_AFTER == 0:
                self.events.append((HELP, step))

    def _update_finale(self) -> None:
        if self.finale_beat is None:
            return
        if not self.in_finale and self.delay(self.finale_beat) < 2.4:
            self.in_finale = True
            self.events.append((FINALE, None))
        last = self.finale_beat + 2 * (len(CHOREOGRAPHY) - 1)
        if not self.finished and self.delay(last) < -1.8:
            self.finished = True
            self.events.append((LAST, None))

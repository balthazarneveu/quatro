"""The child is the conductor: the rules, without any graphics.

Four sections of the orchestra. Pointing at one of them wakes it up, and puts it forward.
The size of the gestures gives the intensity of the music. Nobody can play badly.
"""

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from quatro.control.body_motion import LEFT, RAISED, RIGHT

# The music: script/create_rhythm_music.py uses the same values
TEMPO = 96.0  # beats per minute
BAR = 4  # beats
THEME_CHORDS = (1, 6, 4, 5, 1, 6, (2, 5), 1)  # One for each bar. Two in the same bar
BRIDGE_CHORDS = (4, 1, 2, 6, 4, 1, 2, 5)
CHORDS = THEME_CHORDS + BRIDGE_CHORDS + THEME_CHORDS
NUM_BEATS = BAR * len(CHORDS)  # In the loop
CRESCENDO = 8 * 60 / TEMPO  # seconds before the last chord

STRINGS, WINDS, BRASS, DRUMS = range(4)  # Left, right, upper left, upper right
SIDES = (LEFT, RIGHT, LEFT, RIGHT)
UPPER = (False, False, True, True)
ORDER = (STRINGS, WINDS, BRASS, DRUMS)  # The first calls

# Where a hand points at, relative to the shoulders
LOWEST_HAND = 0.55  # Below: the arm is resting
MIDDLE_HAND = -0.5  # Between the side sections and the upper ones
SIDE_HAND = 0.8  # Distance to the body
CALL_HELP, HYSTERESIS = 0.35, 0.15  # The called section is easier to reach
DWELL = 0.25  # seconds. The hand may only be passing by

LIFETIME = 22.0  # seconds, before a section falls asleep again
SLEEPY = 0.4  # Life under which it yawns, and plays quieter and quieter
CALLED_LIFE, DOZE = 0.12, 0.35  # A called section nearly stops. Life lost per second
TIRED = 0.8  # Between two moods, these ones are called
FIRST_CALL = 1.0  # seconds
CALL_GAP = 0.9  # Between two calls
HELP_AFTER = 8.0  # seconds without any answer: the section wakes up alone
ANNOUNCE_DURATION, MOOD_DURATION, TEND_DURATION = 3.2, 9.0, 6.0
FINALE_DURATION = 14.0
ARMS_HELP = 6.0  # seconds. The last crescendo starts anyway
OVATION_DURATION = 5.0
INTENSITY_RISE, INTENSITY_FALL = 0.12, 0.6  # seconds
SOFT_LIMIT, LOUD_LIMIT = 0.42, 0.55  # Intensities
CRASH_COOLDOWN = 0.7
NUM_LIGHTS = 8  # Lit one after the other during a mood

# Phases
WAKE, TEND, ANNOUNCE, SOFT, LOUD = "wake", "tend", "announce", "soft", "loud"
ARMS, CRESCENDO_PHASE, OVATION = "arms", "crescendo", "ovation"
MOODS = (SOFT, LOUD)
# Events: (name, section or number)
CALLED, WOKEN, ASLEEP, PHASE, LIGHT, BRAVO, CRASH, CHORD = (
    "called",
    "woken",
    "asleep",
    "phase",
    "light",
    "bravo",
    "crash",
    "chord",
)


def find_section(hand, called: Sequence[int] = (), current: Optional[int] = None):
    """Section shown by this hand (relative to the shoulders), None when it is resting"""
    if hand is None or hand[1] > LOWEST_HAND:
        return None
    side = LEFT if hand[0] < 0 else RIGHT
    border = MIDDLE_HAND
    for section in called:
        if SIDES[section] == side:
            border += CALL_HELP if UPPER[section] else -CALL_HELP
    if current is not None and SIDES[current] == side:
        border += HYSTERESIS if UPPER[current] else -HYSTERESIS
    if hand[1] < border:
        return BRASS if side == LEFT else DRUMS
    if abs(hand[0]) < SIDE_HAND:
        return None
    return STRINGS if side == LEFT else WINDS


def measure_strength(energies: Sequence[float], hands) -> float:
    """Size of the gestures, from 0 to 1. A single lively arm is enough"""
    raised = sum(hand is not None and hand[1] < RAISED for hand in hands)
    lively = 0.6 * max(energies) + 0.65 * sum(energies) / 2
    return min(lively + 0.2 * raised, 1.0)


@dataclass
class Section:
    life: float = 0.0  # 0 = asleep, 1 = has just been looked at
    awake: bool = False
    called: bool = False
    call_time: float = 0.0
    pointed: bool = False
    dwell: float = 0.0
    age: float = 99.0  # Since it woke up
    solo: float = 0.0  # 0 to 1: in front of the others. Smooth

    @property
    def voice(self) -> float:
        """Its volume, before the intensity"""
        ratio = min(self.life / SLEEPY, 1.0)
        return ratio * (2 - ratio) if self.awake else 0.0


class OrchestraGame:
    """
    intensity: 0 = pianissimo, 1 = fortissimo. Smooth
    mood: the next one while it is announced, or the current one
    reward: 0 to 1, lights won during the mood
    """

    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.sections = [Section() for _ in range(4)]
        self.intensity = 0.0
        self.phase, self.phase_time = WAKE, 0.0
        self.mood: Optional[str] = None
        self.reward = 0.0
        self.moods_played = 0
        self.score = 0  # Sections woken up by the player, and lights
        self.finished = False
        self._gap = CALL_GAP - FIRST_CALL  # Since the last call
        self._crash_age = CRASH_COOLDOWN
        self.events: List[Tuple[str, Optional[int]]] = []

    @property
    def called(self) -> List[int]:
        return [i for i, section in enumerate(self.sections) if section.called]

    @property
    def finale(self) -> bool:
        return self.phase in (ARMS, CRESCENDO_PHASE, OVATION)

    @property
    def base_gain(self) -> float:
        return 0.5 + 0.5 * self.intensity

    def gain(self, index: int) -> float:
        """Volume of a section, from 0 to 1"""
        section = self.sections[index]
        others = max(s.solo for s in self.sections)
        level = 0.2 + 0.8 * self.intensity
        level *= 1 - 0.3 * max(others - section.solo, 0.0)
        level += max(0.85 - level, 0.0) * section.solo
        return level * section.voice

    def update(
        self,
        dt: float,
        playing: bool,
        pointed: Sequence[Optional[int]] = (),
        strength: float = 0.0,
        arms_up: bool = False,
        stroke: bool = False,
        on_beat: bool = True,
    ) -> List[Tuple[str, Optional[int]]]:
        """
        Args:
            pointed: section shown by each hand
            strength: size of the gestures
            stroke: both arms have just gone down
            on_beat: the last crescendo starts with the music
        """
        self.events = []
        if not playing:
            pointed, strength, arms_up, stroke = (), 0.0, False, False
        if playing or self.phase in (CRESCENDO_PHASE, OVATION):
            self.time += dt
            self.phase_time += dt
        self._crash_age += dt
        delay = INTENSITY_RISE if strength > self.intensity else INTENSITY_FALL
        self.intensity += (strength - self.intensity) * min(1.0, dt / delay)
        for index, section in enumerate(self.sections):
            self._update_section(dt, index, section, index in pointed, playing)
        if playing and not self.finale:
            self._update_calls(dt)
        if stroke and self._crash_age > CRASH_COOLDOWN and self._can_crash():
            self._crash_age = 0.0
            self.events.append((CRASH, None))
        if playing or self.phase in (CRESCENDO_PHASE, OVATION):
            self._update_phase(dt, arms_up, on_beat)
        return self.events

    def _can_crash(self) -> bool:
        return self.sections[DRUMS].awake and self.phase not in (
            SOFT,
            CRESCENDO_PHASE,
            OVATION,
        )

    # The musicians

    def _update_section(self, dt, index, section: Section, pointed, playing) -> None:
        section.age += dt
        section.pointed = pointed and not self.finale
        section.dwell = section.dwell + dt if pointed else 0.0
        target = float(section.pointed and section.awake)
        section.solo += (target - section.solo) * min(1.0, dt / 0.15)
        if pointed and (section.called or section.dwell >= DWELL):
            if not section.awake or section.called:
                self.score += 1
                self._wake(index)
            section.life = min(1.0, section.life + 3 * dt)
        elif section.awake and playing and not self.finale:
            # Nobody falls asleep while the whole orchestra is asked something
            rest = 0.5 if self.phase in MOODS + (ANNOUNCE,) else 0.0
            if section.called:
                section.life = max(section.life - DOZE * dt, CALLED_LIFE)
            elif section.life > rest:
                section.life -= (1 - 0.6 * self.intensity) * dt / LIFETIME
            if section.life <= 0:
                section.awake = False
                self.events.append((ASLEEP, index))

    def _wake(self, index: int, life: float = 1.0) -> None:
        section = self.sections[index]
        section.awake, section.called, section.call_time = True, False, 0.0
        section.life, section.age = max(life, section.life), 0.0
        self._gap = 0.0
        self.events.append((WOKEN, index))

    def _update_calls(self, dt: float) -> None:
        """One after the other, when the whole orchestra is not asked something"""
        self._gap += dt
        for index in self.called:
            section = self.sections[index]
            section.call_time += dt
            if section.call_time > HELP_AFTER:  # Its neighbours wake it up
                self._wake(index, 0.8)
        if self.phase not in (WAKE, TEND) or self.called or self._gap < CALL_GAP:
            return
        limit = TIRED if self.phase == TEND else SLEEPY
        tired = [i for i in ORDER if self.sections[i].life < limit]
        if tired:
            index = min(tired, key=lambda i: self.sections[i].life)
            self.sections[index].called = True
            self.events.append((CALLED, index))

    # The concert

    def _enter(self, phase: str) -> None:
        self.phase, self.phase_time = phase, 0.0
        self.events.append((PHASE, None))

    def _update_phase(self, dt: float, arms_up: bool, on_beat: bool) -> None:
        getattr(self, f"_update_{self.phase}")(dt, arms_up, on_beat)

    def _update_wake(self, dt, arms_up, on_beat) -> None:
        if all(s.awake and s.age > 1.5 for s in self.sections):
            self._announce()
        elif self.time > self.duration - FINALE_DURATION:
            self._start_finale()

    def _update_tend(self, dt, arms_up, on_beat) -> None:
        if self.phase_time > TEND_DURATION and not self.called:
            self._announce()
        elif self.time > self.duration - FINALE_DURATION:
            self._start_finale()

    def _announce(self) -> None:
        """If there is enough time before the end"""
        needed = ANNOUNCE_DURATION + 0.7 * MOOD_DURATION
        if self.time + needed > self.duration - FINALE_DURATION:
            if self.phase != TEND:
                self._enter(TEND)
            return
        self.mood = MOODS[self.moods_played % 2]
        self.reward = 0.0
        for section in self.sections:
            section.called = False
        self._enter(ANNOUNCE)

    def _update_announce(self, dt, arms_up, on_beat) -> None:
        if self.phase_time > ANNOUNCE_DURATION:
            self._enter(self.mood)

    def _update_soft(self, dt, arms_up, on_beat) -> None:
        self._update_mood(dt, self.intensity < SOFT_LIMIT)

    def _update_loud(self, dt, arms_up, on_beat) -> None:
        self._update_mood(dt, self.intensity > LOUD_LIMIT)

    def _update_mood(self, dt: float, good: bool) -> None:
        """The lights are lit anyway, but much faster with the right gestures"""
        before = self.reward
        self.reward = min(1.0, before + dt / (5.5 if good else 22.0))
        number = int(NUM_LIGHTS * self.reward + 1e-6)
        if number > int(NUM_LIGHTS * before + 1e-6):
            self.score += good
            self.events.append((LIGHT, number - 1))
            if number == NUM_LIGHTS:
                self.events.append((BRAVO, None))
        if self.phase_time > MOOD_DURATION:
            self.moods_played += 1
            self.mood = None
            self._enter(TEND)

    def _start_finale(self) -> None:
        for index, section in enumerate(self.sections):
            section.called = False
            if not section.awake:
                self._wake(index)
        self.mood = None
        self._enter(ARMS)

    def _update_arms(self, dt, arms_up, on_beat) -> None:
        ready = arms_up and self.phase_time > 1.2 or self.phase_time > ARMS_HELP
        if ready and on_beat:
            self._enter(CRESCENDO_PHASE)

    def _update_crescendo(self, dt, arms_up, on_beat) -> None:
        if self.phase_time >= CRESCENDO:
            self.events.append((CHORD, None))
            self._enter(OVATION)

    def _update_ovation(self, dt, arms_up, on_beat) -> None:
        self.finished = self.phase_time > OVATION_DURATION

"""Dance with the music, freeze when it stops: the rules, without any graphics.

The same thing comes back: DANCE, COUNT (one, two, three...), FREEZE, REWARD.
"""

import math
import random
from typing import List, Tuple

# The music, see script/create_rhythm_music.py
TEMPO = 120.0  # beats per minute
NUM_BEATS = 96  # In the loop

DANCE, COUNT, FREEZE, REWARD, FINALE = "dance", "count", "freeze", "reward", "finale"
# Events
COUNTED = "counted"  # One more light: the music is going to stop
STOPPED = "stopped"  # The watcher looks
CALM = "calm"  # A butterfly has landed
MOVED = "moved"  # Seen by the watcher
STYLED = "styled"  # Cool pose! With its level
REWARDED = "rewarded"  # With the level of the pose
GO_ON = "go_on"  # Music!
ARRIVED = "arrived"  # Everybody is at the top
Event = Tuple[str, int]

NUM_COUNTS = 3  # One beat each
MIN_DANCE, MAX_DANCE = 3.5, 7.0  # seconds, including the three beats
MIN_FREEZE, MAX_FREEZE = 2.4, 3.0
REWARD_DURATION = 0.8  # The music is still stopped
ROUND_DURATION = 8.8  # Usually
FINALE_DURATION = 6.0
GRACE = 0.9  # seconds. To stop moving: the camera is also a bit late
STILL = 1.1  # Largest movement of a statue, in shoulders per second
HELP = 0.35  # More tolerance each time the player is seen
MAX_WOBBLE = 0.45  # seconds of movement
STYLE_DELAY = 0.45  # seconds without moving before the pose is judged
CALM_DURATION = 1.1  # seconds without moving before the butterfly lands
DANCING = 1.0  # Movement of somebody who really dances
# Speeds. 1 = the whole path in all the rounds
SLOW_STEP, DANCE_STEP, RUN_STEP = 0.45, 1.05, 1.7
LEAPS = (0.0, 0.02, 0.04)  # Part of the way, for each level of the pose
TOP = 0.9  # Then the party begins
STEP_BACK = 0.022  # Part of the way


def create_rounds(duration: float) -> List[Tuple[float, float]]:
    """Irregular durations of the dance and of the freeze"""
    total = duration - FINALE_DURATION
    count = max(1, round(total / ROUND_DURATION))
    freezes = [random.uniform(MIN_FREEZE, MAX_FREEZE) for _ in range(count)]
    dances = [random.uniform(MIN_DANCE, MAX_DANCE) for _ in range(count)]
    # Half a beat is lost on average to follow the rhythm
    wanted = total - sum(freezes) - count * (REWARD_DURATION + 30 / TEMPO)
    shift = (wanted - sum(dances)) / count
    dances = [min(max(d + shift, MIN_DANCE), MAX_DANCE - 0.5) for d in dances]
    return list(zip(dances, freezes))


class StatueGame:
    """
    position: on the path, from 0 to 1. Smooth
    lively: 0 to 1, how much the player dances. Smooth
    running: 0 to 1, how much the player runs. Smooth
    shaking: 0 to 1 (or more), how much a statue moves, 1 is too much
    stone: 0 to 1, how much the player has become a statue
    friends: number of guests following the player
    style: level of the pose of the statue, 0 = resting. Only increases in a round
    """

    def __init__(self, duration: float):
        self.rounds = create_rounds(duration)
        self.round = 0
        self.phase = DANCE
        self.phase_time = 0.0
        self.count = 0  # Lights switched on
        self.position = self._target = 0.0
        self.lively = self.running = self.shaking = self.stone = 0.0
        self.style = 0
        self.calm_time = self.wobble = 0.0
        self.tolerance = STILL
        self.seen = False  # In this round
        self.friends = 0
        self.statues = 0  # Successful rounds
        self.finished = False
        self._beat = 0
        self.events: List[Event] = []

    @property
    def silent(self) -> bool:
        """No music"""
        return self.phase in (FREEZE, REWARD)

    @property
    def num_rounds(self) -> int:
        return len(self.rounds)

    def _enter(self, phase: str) -> None:
        self.phase, self.phase_time = phase, 0.0

    def update(
        self,
        dt: float,
        playing: bool,
        movement: float,
        beat: float,
        running: float = 0.0,
        style: int = 0,
    ) -> List[Event]:
        """
        Args:
            movement: of the player, 0 = statue, more than 1 = dancing
            beat: position in the music
            running: 0 to 1
            style: level of the current pose, see pose_style.py
        """
        self.events = []
        new_beat = math.floor(beat) != self._beat
        self._beat = math.floor(beat)
        dancing = playing and not self.silent
        target = min(movement / DANCING, 1.0) if dancing else 0.0
        self.lively += (target - self.lively) * min(1.0, dt / 0.25)
        target = running if dancing else 0.0
        self.running += (target - self.running) * min(1.0, dt / 0.2)
        self._pose = style
        if self.phase == FINALE:
            self._update_finale(dt)
        elif playing:
            self.phase_time += dt
            getattr(self, f"_update_{self.phase}")(dt, movement, new_beat)
        elif self.phase != DANCE:  # Nobody is there: no silence
            self.count = 0
            self.stone = self.shaking = 0.0
            self._enter(DANCE)
            self.events.append((GO_ON, self.round))
        self.position += (self._target - self.position) * min(1.0, 5 * dt)
        return self.events

    def _walk(self, dt: float) -> None:
        """Those who run arrive early. The others also arrive, in the last round"""
        duration = self.rounds[self.round][0]
        speed = SLOW_STEP + (DANCE_STEP - SLOW_STEP) * self.lively
        speed += (RUN_STEP - speed) * self.running
        speed *= TOP / self.num_rounds / duration
        self._target = min(self._target + speed * dt, TOP)

    def _update_dance(self, dt: float, movement: float, new_beat: bool) -> None:
        self._walk(dt)
        self.stone = max(0.0, self.stone - 3 * dt)
        duration = self.rounds[self.round][0] - NUM_COUNTS * 60 / TEMPO
        if self.phase_time > duration and new_beat:
            self._enter(COUNT)
            self.count = 1
            self.events.append((COUNTED, 1))

    def _update_count(self, dt: float, movement: float, new_beat: bool) -> None:
        self._walk(dt)
        if not new_beat:
            return
        if self.count < NUM_COUNTS:
            self.count += 1
            self.events.append((COUNTED, self.count))
            return
        self._enter(FREEZE)
        self.calm_time = self.wobble = self.shaking = 0.0
        self.seen = False
        self.style = 0
        self.events.append((STOPPED, self.round))

    def _update_freeze(self, dt: float, movement: float, new_beat: bool) -> None:
        duration = self.rounds[self.round][1]
        self._target = max(self._target, 0.0)
        shaking = movement / self.tolerance
        self.shaking += (min(shaking, 2.0) - self.shaking) * min(1.0, dt / 0.08)
        if shaking < 1:
            was_calm = self.calm_time >= CALM_DURATION
            self.calm_time += dt
            self.wobble = max(0.0, self.wobble - dt)
            self.stone = min(1.0, self.stone + dt / (duration - GRACE - 0.3))
            if self.calm_time >= CALM_DURATION and not was_calm:
                self.events.append((CALM, self.round))
            # Once calm, otherwise the last move of the dance would count
            if self.calm_time > STYLE_DELAY and self._pose > self.style:
                self.style = self._pose
                self.events.append((STYLED, self.style))
        else:
            self.calm_time = 0.0
            self.stone = max(0.0, self.stone - 2.5 * dt)
            if self.phase_time > GRACE and not self.seen:
                self.wobble += dt
                if self.wobble > MAX_WOBBLE:
                    self._see_player()
        if self.phase_time > duration:
            self._reward()

    def _see_player(self) -> None:
        """Nothing serious: a small step back, and it gets easier"""
        self.seen = True
        self.tolerance += HELP
        self._target = max(0.0, self._target - STEP_BACK)
        self.events.append((MOVED, self.round))

    def _reward(self) -> None:
        self._enter(REWARD)
        self.shaking = 0.0
        if not self.seen:
            self.statues += 1
            self.friends += 1
            self._target = min(self._target + LEAPS[self.style], TOP)
            self.events.append((REWARDED, self.style))

    def _update_reward(self, dt: float, movement: float, new_beat: bool) -> None:
        self.stone = max(0.0, self.stone - 2.5 * dt)
        if self.phase_time < REWARD_DURATION:
            return
        self.round += 1
        self.count = 0
        self.events.append((GO_ON, self.round))
        if self.round == self.num_rounds or self._target >= TOP:
            self._target = 1.0
            self._enter(FINALE)
        else:
            self._enter(DANCE)

    def _update_finale(self, dt: float) -> None:
        """Everybody dances at the top of the garden"""
        before = self.phase_time
        self.phase_time += dt
        self.stone = max(0.0, self.stone - 2.5 * dt)
        if before < 1.2 <= self.phase_time:
            self.events.append((ARRIVED, self.round))
        self.finished = self.phase_time > FINALE_DURATION - 0.5

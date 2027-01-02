"""The morning warm-up of a little hedgehog, without any graphics.

Stretch to open the night like a curtain, turn the arms like a windmill, pump a giant duck,
jump on the bed up to it, then fly and breathe. Everything ends up happening by itself.
"""

import math
from typing import List, Tuple

STRETCH, MILL, PUMP, JUMP, FLY = PHASES = ("stretch", "mill", "pump", "jump", "fly")
# Longest duration of each phase when nobody moves, in seconds, for a game of 60 seconds
LIMITS = {STRETCH: 9.0, MILL: 11.0, PUMP: 12.0, JUMP: 16.0, FLY: 12.0}
# Events
NEXT, GUST, PUMPED, JUMPED, LANDED, BOARDED = (
    "next",
    "gust",
    "pumped",
    "jumped",
    "landed",
    "boarded",
)
STRETCH_TIME, MILL_TIME = 4.5, 8.0  # seconds of effort needed
NUM_PUMPS = 10
PAUSE = 1.1  # seconds, between two phases: time to admire
PEAKS = (170.0, 330.0, 620.0, 1050.0, 1650.0, 2500.0)  # Of the jumps, in pixels
DUCK_HEIGHT = 2380.0
IDLE_BOUNCE = 46.0


class Routine:
    """altitude: of the hedgehog above its bed. effort: 0 to 1, in the current phase"""

    def __init__(self, duration: float = 60.0):
        self.scale = duration / 60.0
        self.index = 0
        self.effort = 0.0
        self.pause = 0.0
        self.wind = 0.0  # 0 to 1, of the windmill
        self.turn = 0.0  # Angle of the windmill, in turns
        self.air = 0.0  # 0 to 1 in the duck. Follows the effort with a bounce
        self.squeeze = 0.0  # Of the pump, goes back to 0
        self.altitude = 0.0
        self.level = 0  # Number of real jumps
        self.peak = 0.0
        self.age = 0.0  # Of the jump
        self.duck = 0.0  # Altitude
        self.boarded = False
        self.breath = 0.0  # 0 to 1, arms up
        self.sun = 0.0  # 0 to 1
        self.finished = False
        self._wish = self._low = False
        self._waiting = 0.0
        self._gust = 0.0

    @property
    def phase(self) -> str:
        return PHASES[self.index]

    @property
    def jump_length(self) -> float:
        return 0.55 + 0.019 * math.sqrt(self.peak)

    def update(
        self,
        dt: float,
        arms: float = 0.0,
        energy: float = 0.0,
        pumped: bool = False,
        jumped: bool = False,
        crouch: float = 0.0,
        playing: bool = True,
    ) -> List[Tuple[str, float]]:
        """arms: 0 (down) to 1 (up)"""
        events: List[Tuple[str, float]] = []
        stood = self._low and crouch < 0.3
        self._low = crouch > 0.5 or self._low and not stood
        self._move(dt, arms if playing else 0.0, events)
        if not playing or self.finished:
            return events
        if self.pause > 0:
            self.pause -= dt
            if self.pause <= 0:
                self.index += 1
                self.effort = self._waiting = 0.0
                events.append((NEXT, self.index))
            return events
        slow = dt / (LIMITS[self.phase] * self.scale - PAUSE)
        getattr(self, f"_{self.phase}")(
            dt, slow, arms, energy, pumped, jumped or stood, events
        )
        if self.phase == FLY:
            self.finished = self.effort >= 1
        elif self.effort >= 1 and (self.phase != JUMP or self.boarded):
            self.effort, self.pause = 1.0, PAUSE
        return events

    def _move(self, dt: float, arms: float, events) -> None:
        self.squeeze = max(0.0, self.squeeze - 3.5 * dt)
        target = {STRETCH: 0.0, MILL: 0.0, PUMP: self.effort}.get(self.phase, 1.0)
        self.air += (target - self.air) * min(1.0, 7 * dt)
        if self.phase != MILL or self.pause > 0:
            self.wind += (0 - self.wind) * min(1.0, 1.5 * dt)
        self.turn += 1.5 * self.wind * dt
        if self.index > PHASES.index(PUMP) or self.phase == PUMP and self.pause > 0:
            self.duck += (DUCK_HEIGHT - self.duck) * min(1.0, 0.9 * dt)
        self.breath += (arms - self.breath) * min(1.0, 3 * dt)
        goal = (self.index + self.effort) / len(PHASES)
        self.sun += (goal - self.sun) * min(1.0, 1.5 * dt)
        if self.boarded:
            self.altitude = self.duck
        elif self.phase == JUMP:
            self._bounce(dt, events)

    def _stretch(self, dt, slow, arms, energy, pumped, jumped, events) -> None:
        self.effort += slow + max(arms - 0.3, 0.0) / 0.7 * dt / STRETCH_TIME

    def _mill(self, dt, slow, arms, energy, pumped, jumped, events) -> None:
        wanted = max(min(1.5 * energy, 1.0), 0.18)
        self.wind += (wanted - self.wind) * min(1.0, 4 * dt)
        self.effort += slow + min(1.5 * energy, 1.0) * dt / MILL_TIME
        self._gust += self.wind * dt
        if self._gust > 0.9:
            self._gust = 0.0
            events.append((GUST, self.wind))

    def _pump(self, dt, slow, arms, energy, pumped, jumped, events) -> None:
        self._waiting += dt
        late = self._waiting > LIMITS[PUMP] * self.scale / (NUM_PUMPS + 1)
        if (pumped or jumped) and self._waiting > 0.25 or late:
            self._waiting = 0.0
            self.squeeze = 1.0
            self.effort += 1 / NUM_PUMPS + 1e-6
            events.append((PUMPED, self.effort))

    def _jump(self, dt, slow, arms, energy, pumped, jumped, events) -> None:
        self._waiting += dt
        late = self._waiting > 1.5 * self.scale
        self._wish = self._wish or jumped or late and self.age == 0

    def _bounce(self, dt: float, events) -> None:
        self.age += dt
        ratio = self.age / self.jump_length if self.peak else 1.0
        last = self.level == len(PEAKS)
        if last and ratio > 0.5 and PEAKS[-1] * 4 * ratio * (1 - ratio) < self.duck:
            self.boarded = True
            self.effort = 1.0
            events.append((BOARDED, self.altitude))
        elif ratio >= 1:
            self.age = 0.0
            if self.peak > IDLE_BOUNCE:
                events.append((LANDED, self.peak))
            if (self._wish or self._waiting > 1.5 * self.scale) and not last:
                self.peak = PEAKS[self.level]
                self.level += 1
                self.effort = min(self.level / len(PEAKS), 0.99)
                self._waiting, self._wish = 0.0, False
                events.append((JUMPED, self.level))
            else:
                self.peak = IDLE_BOUNCE
            self.altitude = 0.0
        else:
            self.altitude = 4 * self.peak * ratio * (1 - ratio)

    def _fly(self, dt, slow, arms, energy, pumped, jumped, events) -> None:
        self.effort += slow

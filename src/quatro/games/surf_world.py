"""Simulation of the surf on one giant wave. No graphics here.

The place of the surfer is an angle on the face of the wave, in degrees: 0 = in the trough,
90 = on the vertical wall, on the left of the screen. The distances along the wave are
relative to the camera: see quatro.graphics.wave_water
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

from quatro.engine.smoothing import SmoothFollower

DEPTH = 1.22  # Of the surfer
OPEN_RANGE, BARREL_RANGE = (-16.0, 40.0, 96.0), (-20.0, 34.0, 84.0)  # Low, calm, high
LIP = 74.0  # Above this angle, a jump goes over the lip
AERIAL, HOP = 1.7, 0.9  # Duration in seconds
AERIAL_HEIGHT, HOP_HEIGHT = 250.0, 110.0  # pixels
WIPEOUT_DELAY = 2.2  # seconds on the lip
WIPEOUT = 3.4  # seconds: under water, then back with the dolphin
RESCUE = 1.5  # seconds: the dolphin arrives
CALM_AFTER = 14.0  # seconds between two wipeouts
DROP_STEP, DROPS_START, DROPS_AHEAD = 0.55, 4.0, 9.0
MAGNET, REACH = 30.0, 17.0  # degrees
LEAP = 1.5  # seconds
# Relative to the duration
SUNSET, BARREL, MOUTH = (0.26, 0.42), (0.34, 0.43), (0.6, 0.66)
NIGHT, WHALE, TAIL = (0.665, 0.755), (0.81, 0.93), 0.935
TAIL_DELAY = 0.03  # Then it falls
DOLPHINS = (0.1, 0.17, 0.24, 0.3, 0.7, 0.76, 0.84, 0.9)
# Events of Ride.update
DROP, JUMP, LAND, FALL, RESCUED, LEAPING = (
    "drop",
    "jump",
    "land",
    "fall",
    "rescued",
    "leap",
)
ENTER, TOUCH, EXIT, NIGHTFALL = "enter", "touch", "exit", "nightfall"
WHALE_COMES, TAIL_UP, TAIL_SPLASH = "whale", "tail", "tail_splash"


def ease(value: float, start: float, end: float) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Drop:
    """Light to catch. position: along the wave"""

    position: float
    angle: float


@dataclass
class Dolphin:
    """Leaps in an arc beside the surfer"""

    angle: float
    depth: float
    delay: float
    age: float = 0.0

    @property
    def ratio(self) -> float:
        return (self.age - self.delay) / LEAP


class Ride:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = self.travel = 0.0
        self.angle = OPEN_RANGE[1]
        self.velocity = 0.0  # degrees per second, positive upwards
        self.speed = 1.5
        self.jump: Optional[float] = None  # seconds since the start
        self.jump_duration, self.jump_height = HOP, HOP_HEIGHT
        self.style = False  # Arms wide in the air
        self.lip_time = 0.0
        self.calm_time = 5.0  # Before the next possible wipeout
        self.wipeout: Optional[float] = None
        self.drops: List[Drop] = []
        self.next_drop = DROPS_START
        self.dolphins: List[Dolphin] = []
        self.shows = list(DOLPHINS)
        self.collected = self.possible = self.aerials = self.falls = 0
        self.touching = False
        self.passed: set = set()  # Moments of the story
        self._follower = SmoothFollower(0.45)

    # The story

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def hour(self) -> float:
        """0 = day, 1 = sunset, 2 = night"""
        progress = self.progress
        return ease(progress, *SUNSET) + ease(progress, *NIGHT)

    @property
    def curl(self) -> float:
        """0 = open wave, 1 = barrel"""
        progress = self.progress
        barrel = ease(progress, *BARREL) * (1 - ease(progress, 0.63, 0.69))
        breath = 0.1 + 0.07 * math.sin(0.5 * self.time)
        return max(barrel, breath)

    @property
    def mouth(self) -> float:
        """Depth of the end of the barrel"""
        progress = self.progress
        deep = 2.7 + 2.6 * ease(progress, 0.43, 0.52)
        deep += 0.35 * math.sin(0.8 * self.time)
        return deep + (0.9 - deep) * ease(progress, *MOUTH)

    @property
    def in_barrel(self) -> bool:
        return self.curl > 0.8

    @property
    def whale(self) -> Optional[float]:
        """Passing below: 0 to 1"""
        start, end = WHALE
        ratio = (self.progress - start) / (end - start)
        return ratio if 0 <= ratio <= 1 else None

    @property
    def height(self) -> float:
        """Above the water, in pixels"""
        if self.jump is None:
            return 0.0
        ratio = self.jump / self.jump_duration
        return self.jump_height * 4 * ratio * (1 - ratio)

    def _tell(self, events: list) -> None:
        for moment, event in (
            (BARREL[1] - 0.03, ENTER),
            (MOUTH[1] - 0.015, EXIT),
            (NIGHT[1] - 0.02, NIGHTFALL),
            (WHALE[0], WHALE_COMES),
            (TAIL, TAIL_UP),
            (TAIL + TAIL_DELAY, TAIL_SPLASH),
        ):
            if self.progress >= moment and event not in self.passed:
                self.passed.add(event)
                events.append((event, None))

    # The surfer

    def update(
        self, dt: float, control=0.0, jump=False, wide=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            control: -1 to 1. On the left = towards the top of the wave
            jump: starts a jump, when it is possible
            wide: arms wide
        """
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
            self._tell(events)
        height = (self.angle - OPEN_RANGE[0]) / (OPEN_RANGE[2] - OPEN_RANGE[0])
        speed = 1.25 + 0.95 * height
        self.speed += (speed - self.speed) * min(1.0, 1.5 * dt)
        self.travel += self.speed * dt
        if self.wipeout is not None:
            self._recover(dt, events)
        else:
            self._steer(dt, control if playing else 0.0)
            self._fly(dt, jump and playing, wide, events)
            if playing:
                self._stay_on_the_lip(dt, control, events)
        self._catch(playing, events)
        self._move_dolphins(dt, playing, events)
        touching = self.in_barrel and self.angle > 40 and self.wipeout is None
        if touching and not self.touching:
            events.append((TOUCH, None))
        self.touching = touching
        return events

    def _steer(self, dt: float, control: float) -> None:
        curl = ease(self.curl, 0.3, 0.9)
        low, calm, high = (a + (b - a) * curl for a, b in zip(OPEN_RANGE, BARREL_RANGE))
        control = min(max(control, -1.0), 1.0)
        target = calm - control * (high - calm if control < 0 else calm - low)
        target += 5 * math.sin(0.9 * self.time)  # Never still
        angle = self._follower.update(self.angle, target, dt)
        if dt > 0:
            self.velocity = (angle - self.angle) / dt
        self.angle = angle

    def _fly(self, dt: float, jump: bool, wide: bool, events: list) -> None:
        if self.jump is None:
            if jump:
                over = self.angle > LIP and not self.in_barrel
                self.jump = 0.0
                self.style = False
                self.jump_duration = AERIAL if over else HOP
                self.jump_height = AERIAL_HEIGHT if over else HOP_HEIGHT
                self.aerials += over
                events.append((JUMP, over))
                for index in range(2 if over else 1):  # The dolphins do the same
                    self._call_dolphin(0.15 + 0.3 * index, index)
            return
        self.style = self.style or wide
        self.jump += dt
        if self.jump >= self.jump_duration:
            self.jump = None
            events.append((LAND, self.jump_height == AERIAL_HEIGHT))

    def _stay_on_the_lip(self, dt: float, control: float, events: list) -> None:
        self.calm_time -= dt
        high = self.angle > OPEN_RANGE[2] - 10 and control < -0.5
        if self.jump is not None or self.in_barrel or not high:
            self.lip_time = max(0.0, self.lip_time - dt)
            return
        self.lip_time += dt
        if self.lip_time > WIPEOUT_DELAY and self.calm_time < 0:
            self.wipeout = self.lip_time = 0.0
            self.falls += 1
            events.append((FALL, None))

    def _recover(self, dt: float, events: list) -> None:
        before = self.wipeout
        self.wipeout += dt
        target = 12.0
        self.angle += (target - self.angle) * min(1.0, 2.5 * dt)
        self.velocity = self._follower.velocity = 0.0
        if before < RESCUE <= self.wipeout:
            events.append((RESCUED, None))
        if self.wipeout >= WIPEOUT:
            self.wipeout = None
            self.calm_time = CALM_AFTER

    # Around the surfer

    def _catch(self, playing: bool, events: list) -> None:
        """Ribbons of light on the water, going up and down"""
        while self.next_drop < self.travel + DROPS_AHEAD:
            position = self.next_drop
            low, calm, high = BARREL_RANGE if self.curl > 0.3 else OPEN_RANGE
            wave = math.sin(position / 2.3) * 0.8
            angle = calm + wave * (high - calm if wave > 0 else calm - low)
            self.drops.append(Drop(position, angle))
            self.next_drop += DROP_STEP
            if round(position / DROP_STEP) % 14 == 0:  # Pause
                self.next_drop += 2.4
        kept = []
        for drop in self.drops:
            depth = drop.position - self.travel
            near = abs(drop.angle - self.angle)
            if depth < DEPTH + 0.9 and near < MAGNET and self.wipeout is None:
                drop.angle += (self.angle - drop.angle) * 0.1
            if depth > DEPTH:
                kept.append(drop)
                continue
            self.possible += playing
            if playing and near < REACH and self.wipeout is None:
                self.collected += 1
                events.append((DROP, drop))
        self.drops = kept

    def _call_dolphin(self, delay: float = 0.0, index: int = 0) -> None:
        if len(self.dolphins) < 4:
            angle = -18 - 13 * index + random.uniform(-4, 4)
            depth = 2.5 - 0.42 * index + random.uniform(-0.1, 0.1)
            self.dolphins.append(Dolphin(angle, depth, delay))

    def _move_dolphins(self, dt: float, playing: bool, events: list) -> None:
        if self.shows and self.progress >= self.shows[0]:
            self.shows.pop(0)
            for index in range(3):
                self._call_dolphin(0.4 * index, index)
        for dolphin in self.dolphins:
            before = dolphin.ratio
            dolphin.age += dt
            for moment in (0.0, 1.0):
                if before < moment <= dolphin.ratio:
                    events.append((LEAPING, dolphin))
        self.dolphins = [d for d in self.dolphins if d.ratio < 1]

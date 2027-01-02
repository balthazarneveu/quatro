"""Simulation of a walk on a rope above a magical fairground. No graphics here.

The position along the rope is in world units, and the walker goes ahead alone: the player
only keeps the balance. Everything is positive on the right.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional

from quatro.games.balance import Balance

FINALE = 5.0  # seconds, on the last platform
START_DELAY = 1.0
SPEEDS = (2.6, 6.0)  # units per second. Adjusted to arrive in time
WHEEL_SPEED = 1.5  # On the unicycle, relative to the walk
PLATFORM = 2.0  # Distance between the center and the end of a platform
STAR_STEP = 5.0
GUST_WARNING, GUST_DURATION, GUST_PUSH = 2.8, 2.4, 0.4
BIRD_FLIGHT, BIRD_REST, BIRD_PUSH = 3.0, 5.0, 0.2
FALL, RISE = 0.8, 1.1  # seconds: down to the trampoline, then back on the rope
GRACE = 1.2  # seconds without any danger after a fall
# Kinds of things along the rope
STATION_ON, STATION_OFF, HOOP, GUST, BIRD = "on", "off", "hoop", "gust", "bird"
# Events of Walk.update
STAR, WARN, BLOW, LANDED, LEFT = "star", "warn", "blow", "landed", "left"
FELL, BOUNCE, BACK, ARRIVED = "fell", "bounce", "back", "arrived"
# Place relative to the length of the rope
SHORT_PLAN = (
    (0.12, GUST),
    (0.26, BIRD),
    (0.42, STATION_ON),
    (0.475, HOOP),
    (0.53, HOOP),
    (0.585, HOOP),
    (0.64, STATION_OFF),
    (0.7, GUST),
    (0.82, BIRD),
)
LONG_PLAN = (
    (0.07, GUST),
    (0.15, BIRD),
    (0.25, GUST),
    (0.34, STATION_ON),
    (0.38, HOOP),
    (0.42, HOOP),
    (0.46, HOOP),
    (0.5, STATION_OFF),
    (0.54, BIRD),
    (0.64, GUST),
    (0.73, BIRD),
    (0.84, GUST),
    (0.91, BIRD),
)


@dataclass
class Item:
    kind: str
    position: float
    side: int = 0
    done: bool = False


@dataclass
class Gust:
    """Announced, then blowing towards its side"""

    side: int
    age: float = 0.0

    @property
    def blowing(self) -> bool:
        return self.age > GUST_WARNING

    @property
    def force(self) -> float:
        ratio = (self.age - GUST_WARNING) / GUST_DURATION
        return math.sin(math.pi * min(max(ratio, 0.0), 1.0)) ** 0.6

    @property
    def over(self) -> bool:
        return self.age > GUST_WARNING + GUST_DURATION


@dataclass
class Bird:
    """Flies to one end of the pole, rests there, then leaves"""

    side: int
    age: float = 0.0
    leaving: float = 0.0  # seconds

    @property
    def resting(self) -> bool:
        return self.age >= BIRD_FLIGHT and self.leaving == 0


class Walk:
    def __init__(self, duration: float, short: bool = True):
        self.duration = duration - FINALE
        self.length = 3.7 * self.duration
        self.position = 0.0
        self.time = 0.0
        self.balance = Balance()
        side = random.choice((-1, 1))
        self.items: List[Item] = []
        for place, kind in SHORT_PLAN if short else LONG_PLAN:
            if kind in (GUST, BIRD):
                side = -side
            self.items.append(Item(kind, place * self.length, side))
        self.platforms = [0.0, self.length]
        self.platforms += [
            i.position for i in self.items if i.kind in (STATION_ON, STATION_OFF)
        ]
        self.stars = [
            STAR_STEP * index
            for index in range(1, int(self.length / STAR_STEP))
            if all(abs(STAR_STEP * index - p) > PLATFORM for p in self.platforms)
        ]
        self.num_stars = len(self.stars)
        self.collected = self.falls = 0
        self.riding = False  # On the unicycle
        self.fall: Optional[float] = None  # seconds since the beginning of the fall
        self.fall_side = 1
        self.grace = START_DELAY
        self.gust: Optional[Gust] = None
        self.birds: List[Bird] = []
        self.speed = 0.0
        self.arrived = False

    @property
    def progress(self) -> float:
        return self.position / self.length

    @property
    def on_platform(self) -> bool:
        return any(abs(self.position - p) < PLATFORM for p in self.platforms)

    @property
    def push(self) -> float:
        push = GUST_PUSH * self.gust.side * self.gust.force if self.gust else 0.0
        return push + sum(BIRD_PUSH * bird.side for bird in self.birds if bird.resting)

    def _effort(self) -> float:
        """Remaining distance, as if everything was done on foot"""
        start = end = self.position
        for item in self.items:
            if item.kind == STATION_ON:
                start = item.position
            elif item.kind == STATION_OFF:
                end = item.position
        wheel = max(0.0, end - max(start, self.position))
        return self.length - self.position - wheel * (1 - 1 / WHEEL_SPEED)

    def update(self, dt: float, control=0.0, steady=0.0, playing=True) -> List[tuple]:
        """Returns a list of (event, item or side). See Balance.update"""
        events: List[tuple] = []
        if self.fall is not None:
            if playing:
                self.time += dt
            self._update_fall(dt, events)
        elif playing and not self.arrived:
            self.time += dt
            self._walk(dt, events)
            self._keep_balance(dt, control, steady, events)
        else:
            self.speed = 0.0
            self.balance.rest(dt)
        self._update_dangers(dt, events)
        return events

    def _walk(self, dt: float, events: list) -> None:
        remaining = max(self.duration - self.time, 0.5)
        target = min(max(self._effort() / remaining, SPEEDS[0]), SPEEDS[1])
        target *= WHEEL_SPEED if self.riding else 1.0
        if self.time < START_DELAY:
            target = 0.0
        self.speed += (target - self.speed) * min(1.0, 4 * dt)
        self.position += self.speed * dt
        while self.stars and self.stars[0] <= self.position:
            self.stars.pop(0)
            self.collected += 1
            events.append((STAR, self.balance.zone))
        for item in self.items:
            if item.done or item.position > self.position:
                continue
            item.done = True
            if item.kind == GUST:
                self.gust = Gust(item.side)
                events.append((WARN, item.side))
            elif item.kind == BIRD:
                self.birds = [Bird(item.side)]
                if item.position > 0.8 * self.length:  # Two friends: same weight
                    self.birds.append(Bird(-item.side, -2.5))
                events.append((BIRD, item.side))
            else:
                if item.kind != HOOP:
                    self.riding = item.kind == STATION_ON
                events.append((item.kind, item))
        if self.position >= self.length:
            self.position = self.length
            self.arrived = True
            self._send_birds_away(events)
            events.append((ARRIVED, None))

    def _keep_balance(self, dt: float, control, steady, events: list) -> None:
        self.grace = max(0.0, self.grace - dt)
        if self.grace > 0 or self.on_platform or self.arrived:
            self.balance.rest(dt)
        elif self.balance.update(dt, control, steady, self.push):
            self.fall = 0.0
            self.fall_side = 1 if self.balance.value > 0 else -1
            self.falls += 1
            self.speed = 0.0
            self._send_birds_away(events)
            events.append((FELL, self.fall_side))

    def _update_fall(self, dt: float, events: list) -> None:
        before = self.fall
        self.fall += dt
        if before < FALL <= self.fall:
            events.append((BOUNCE, self.fall_side))
        if self.fall >= FALL + RISE:
            self.fall = None
            self.balance.start(-self.fall_side)
            self.grace = GRACE
            events.append((BACK, None))

    def _update_dangers(self, dt: float, events: list) -> None:
        if self.gust:
            before = self.gust.blowing
            self.gust.age += dt
            if self.gust.blowing and not before:
                events.append((BLOW, self.gust.side))
            if self.gust.over:
                self.gust = None
        for bird in self.birds:
            before = bird.resting
            bird.age += dt
            if bird.leaving > 0:
                bird.leaving += dt
            elif bird.resting and not before:
                events.append((LANDED, bird.side))
            elif bird.age > BIRD_FLIGHT + BIRD_REST:
                bird.leaving = dt
                events.append((LEFT, bird.side))
        self.birds = [bird for bird in self.birds if bird.leaving < 3]

    def _send_birds_away(self, events: list) -> None:
        for bird in self.birds:
            if bird.leaving == 0:
                bird.leaving = 0.01
                events.append((LEFT, bird.side))

"""Simulation of the walk of a panda, from the bamboos to the festival. No graphics here.

x goes to the right, the position goes forward. Nobody loses: without any gesture, the panda
rolls under the obstacles by itself and the festival takes place.
"""

import math
import random
from typing import List, Optional, Sequence, Tuple

SPEED = 92.0  # Units per second
MAX_X = 30.0
FESTIVAL = 0.16  # Of the duration, at the end
SIDE = 31.0  # What hangs is there, on the left or on the right
REACH, BEHIND = 62.0, 8.0  # Distances
ROLL = 0.95  # seconds, at least
ROLL_SPEED = 1.5
DUCK = 30.0  # The panda rolls by itself at this distance
# Regions: relative to the length of the walk
GATES = (0.37, 0.5)
BRIDGE = (0.535, 0.6)
TOWN = 0.635
BRIDGE_HEIGHT = 20.0
SHOOT, LANTERN = range(2)
BAMBOO, CURTAIN = range(2)
# Events
GRABBED, MISSED, ROLLED, DUCKED, UNDER = "grabbed", "missed", "roll", "duck", "under"
ARRIVED, RELEASED = "arrived", "released"


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class Hanging:
    """Bamboo shoot or lantern"""

    def __init__(self, position: float, side: int, kind: int):
        self.position, self.side, self.kind = position, side, kind
        self.grabbed = self.done = False
        self.age = 0.0  # Since it was grabbed

    @property
    def x(self) -> float:
        return SIDE * self.side


class Bar:
    """Low bamboo or curtain across the way"""

    def __init__(self, position: float, kind: int):
        self.position, self.kind = position, kind
        self.ducked = False
        self.age: Optional[float] = None  # Since the panda went under it


class Walk:
    def __init__(self, duration: float):
        self.duration = duration
        self.festival = FESTIVAL * duration  # seconds
        self.length = (duration - self.festival) * SPEED
        self.time = self.position = 0.0
        self.speed = SPEED
        self.x = 0.0
        self.roll: Optional[float] = None  # seconds since the beginning
        self.party: Optional[float] = None  # seconds since the arrival
        self.grabbed = self.ducked = self.missed = self.releases = 0
        self._arms_were_up = False
        self.hangings: List[Hanging] = []
        self.bars: List[Bar] = []
        self._place(0.0, 0.34, SHOOT, 5.0)
        self._place(TOWN, 0.985, LANTERN, 2.2)

    def _place(self, start: float, end: float, kind: int, delay: float) -> None:
        """From time to time, something to go under instead of something to grab"""
        position = start * self.length + delay * SPEED
        count, last = 0, 0
        while position < end * self.length:
            if count % 4 == 2:
                self.bars.append(Bar(position, BAMBOO if kind == SHOOT else CURTAIN))
            else:
                side = random.choice((-1, 1))
                if side == last and random.random() < 0.6:
                    side = -side
                self.hangings.append(Hanging(position, side, kind))
                last = side
            count += 1
            position += 2.35 * SPEED

    @property
    def total(self) -> int:
        return len(self.hangings)

    @property
    def progress(self) -> float:
        """Of the walk"""
        return min(self.position / self.length, 1.0)

    def height(self, position: float) -> float:
        """Of the arched bridge"""
        start, end = (limit * self.length for limit in BRIDGE)
        if not start < position < end:
            return 0.0
        return BRIDGE_HEIGHT * math.sin(math.pi * (position - start) / (end - start))

    @property
    def finished(self) -> bool:
        return self.party is not None and self.party > self.festival

    def next_bar(self, distance: float) -> Optional[Bar]:
        for bar in self.bars:
            if bar.age is None and 0 < bar.position - self.position < distance:
                return bar
        return None

    def next_hanging(self, distance: float) -> Optional[Hanging]:
        for hanging in self.hangings:
            if not hanging.done and 0 < hanging.position - self.position < distance:
                return hanging
        return None

    def update(
        self,
        dt: float,
        steering: float = 0.0,
        arms: Sequence[bool] = (False, False),
        crouch: float = 0.0,
        playing: bool = True,
    ) -> List[Tuple[str, object]]:
        """
        Args:
            steering: -1 (left) to 1 (right)
            arms: raised ones, left then right
        """
        events: List[Tuple[str, object]] = []
        for hanging in self.hangings:
            hanging.age += dt * hanging.grabbed
        for bar in self.bars:
            if bar.age is not None:
                bar.age += dt
        if playing:
            self.time += dt
        else:
            arms, crouch, steering = (False, False), 0.0, 0.0
        steering = min(max(steering, -1.0), 1.0)
        if self.party is not None:
            self._celebrate(dt, arms, playing, events)
            return events
        self.x = approach(self.x, steering * MAX_X, dt, 0.28)
        self._roll(dt, crouch, events)
        self._advance(dt, playing)
        if playing:
            self._reach(arms, events)
        self._arms_were_up = any(arms)
        if self.position >= self.length:
            self.party, self.roll = 0.0, None
            events.append((ARRIVED, None))
        return events

    def _celebrate(self, dt: float, arms, playing: bool, events: list) -> None:
        self.party += dt * playing
        self.x = approach(self.x, 0.0, dt, 0.4)
        self.speed = 0.0
        up = any(arms)
        if up and not self._arms_were_up:
            self.releases += 1
            events.append((RELEASED, self.releases))
        self._arms_were_up = up

    def _roll(self, dt: float, crouch: float, events: list) -> None:
        bar = self.next_bar(DUCK)
        if self.roll is not None:
            self.roll += dt
            if self.roll > ROLL and crouch < 0.4 and bar is None:
                self.roll = None
        elif crouch > 0.5 or bar is not None:
            self.roll = 0.0
            events.append((ROLLED if crouch > 0.5 else DUCKED, bar))
        if bar is not None and crouch > 0.3:
            bar.ducked = True

    def _advance(self, dt: float, playing: bool) -> None:
        left = self.length - self.position
        time_left = max(self.duration - self.festival - self.time, 1.0)
        speed = min(max(left / time_left, 0.85 * SPEED), 1.15 * SPEED)
        if not playing:
            speed = 0.35 * SPEED
        if self.roll is not None:
            speed = max(speed, SPEED) * ROLL_SPEED
        self.speed = approach(self.speed, speed, dt, 0.2)
        before = self.position
        self.position = min(self.position + self.speed * dt, self.length)
        self.crossed = [b for b in self.bars if before < b.position <= self.position]

    def _reach(self, arms, events: list) -> None:
        for bar in self.crossed:
            bar.age = 0.0
            self.ducked += bar.ducked
            events.append((UNDER, bar))
        for hanging in self.hangings:
            ahead = hanging.position - self.position
            if hanging.done or ahead > REACH:
                continue
            good_arm = arms[int(hanging.side > 0)]
            close = any(arms) and abs(hanging.x - self.x) < 22
            if ahead < -BEHIND:
                hanging.done = True
                self.missed += 1
                events.append((MISSED, hanging))
            elif (good_arm or close) and self.roll is None:
                hanging.done = hanging.grabbed = True
                self.grabbed += 1
                events.append((GRABBED, hanging))

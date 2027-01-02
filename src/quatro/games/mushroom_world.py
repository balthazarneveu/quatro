"""Simulation of a dormouse which bounces up the forest, from mushroom to mushroom.

No graphics here. Distances in pixels for a screen of 720 x 1280, y goes up. The story
depends on the time: each landing is on a mushroom, whatever the child does.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

WIDTH = 720.0
COLUMNS = (112.0, 236.0, 360.0, 484.0, 608.0)
LAYOUTS = ((0, 3), (1, 4), (1, 3), (0, 2), (2, 4), (0, 2, 4), (0, 3), (1, 4))
ROW = 262.0  # Between two rows of mushrooms
ROWS_AHEAD = 5
SUPER_ROWS = 3
TOP_GAP = 1150.0  # Last leap, out of the trees
BOUNCE, SUPER, LAST = 0.98, 1.5, 2.3  # Duration in seconds
CARRY = 0.9  # More, with the help of the moth
ARC = {BOUNCE: 180.0, SUPER: 190.0, LAST: 130.0}  # Above the straight line
REACH = 205.0  # Further from any mushroom, the moth helps
RANGE = 265.0  # Of the child's moves, from the middle
CATCH = 92.0  # Distance to a firefly
WISH = 1.0  # seconds: an early jump still counts
SPLASH = 0.45  # Duration of the squash of a cap
# Parts of the story, relative to the duration
MIST, GLOW, LIGHT, END = 0.2, 0.44, 0.74, 0.83
MOSS_ZONE, MIST_ZONE, GLOW_ZONE, LIGHT_ZONE = range(4)
RED, FLAT, BLUE, PUFF, TINY, NOTE, GIANT = range(7)  # Mushrooms
BOUNCED, LEAPT, BURST, SANK, NOTED = "bounced", "leapt", "burst", "sank", "noted"
CAUGHT, CARRIED, LAUNCHED, ARRIVED = "caught", "carried", "launched", "arrived"


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def get_zone(progress: float) -> int:
    return sum(progress >= limit for limit in (MIST, GLOW, LIGHT))


@dataclass
class Mushroom:
    x: float
    y: float
    kind: int
    zone: int
    note: int = 0
    age: float = math.inf  # seconds since the last landing
    gone: bool = False  # The puffball has burst

    @property
    def sink(self) -> float:
        """The tiny one is not strong enough"""
        if self.kind != TINY or self.age > 1.2:
            return 0.0
        return 46 * math.sin(math.pi * min(self.age / 1.2, 1.0) ** 0.6)

    @property
    def squash(self) -> float:
        """1 = flattened, negative = stretched"""
        if self.age > 3 * SPLASH:
            return 0.0
        return math.cos(9 * self.age) * math.exp(-4.2 * self.age)


@dataclass
class Row:
    y: float
    mushrooms: List[Mushroom]


@dataclass
class Firefly:
    x: float
    y: float
    caught: bool = False


@dataclass
class Leap:
    x: float
    y: float
    row: int
    duration: float
    height: float
    large: bool = False
    carried: bool = False
    age: float = 0.0
    target: Optional[Mushroom] = field(default=None)

    @property
    def ratio(self) -> float:
        return min(self.age / self.duration, 1.0)


class Climb:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.rows = [Row(0.0, [Mushroom(360.0, 0.0, RED, MOSS_ZONE)])]
        self.fireflies: List[Firefly] = []
        self.row = 0
        self.x, self.y = 360.0, 0.0
        self.top: Optional[int] = None  # Number of the last row
        self.arrived = False
        self.wish = 0.0
        self.was_crouching = self.were_up = False
        self.bounces = self.leaps = self.caught = self.helped = 0
        self.leap: Leap = self._aim(False, False, [])

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def zone(self) -> int:
        return get_zone(self.progress)

    @property
    def speed(self) -> float:
        """Of the climb, positive when going up"""
        leap = self.leap
        rise = self.rows[leap.row].y - leap.y
        return (rise + 4 * leap.height * (1 - 2 * leap.ratio)) / leap.duration

    def update(
        self, dt: float, side=0.0, crouch=0.0, jump=False, arms_up=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail). side: -1 (left) to 1"""
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
            crouching = crouch > 0.5
            raised = arms_up and not self.were_up
            if jump or raised or (self.was_crouching and crouch < 0.3):
                self.wish = WISH
            self.was_crouching = crouching or (self.was_crouching and crouch >= 0.3)
            self.were_up = arms_up
        self.wish = max(0.0, self.wish - dt)
        for row in self.rows[max(0, self.row - 6) :]:
            for mushroom in row.mushrooms:
                mushroom.age += dt
        self._grow()
        self._fly(dt, side if playing else 0.0, events)
        if self.leap.ratio >= 1:
            self._land(playing, events)
        return events

    def _grow(self) -> None:
        """New mushrooms, above the screen"""
        while self.top is None and len(self.rows) <= self.leap.row + ROWS_AHEAD:
            last, number = self.rows[-1], len(self.rows)
            if self.progress > END:
                y = last.y + TOP_GAP
                self.rows.append(Row(y, [Mushroom(360.0, y, GIANT, LIGHT_ZONE)]))
                self.top = number
                return
            # Seen in a few seconds
            zone = get_zone(self.progress + 3.5 / self.duration)
            y = last.y + ROW
            layout = LAYOUTS[random.randrange(len(LAYOUTS))] if number > 1 else (1, 3)
            kinds = self._choose_kinds(zone, len(layout), number)
            self.rows.append(
                Row(
                    y,
                    [
                        Mushroom(
                            COLUMNS[column] + random.uniform(-10, 10),
                            y + random.uniform(-16, 16),
                            kind,
                            zone,
                            (number + 2 * index) % 5,
                        )
                        for index, (column, kind) in enumerate(zip(layout, kinds))
                    ],
                )
            )
            if number % 2 == 0:  # Above one of the mushrooms: a good reason to go there
                there = random.choice(self.rows[-1].mushrooms)
                for dx, dy in ((-34, 120), (0, 160), (34, 120)):
                    self.fireflies.append(Firefly(there.x + dx, there.y + dy))

    @staticmethod
    def _choose_kinds(zone: int, count: int, number: int) -> List[int]:
        if zone == GLOW_ZONE:
            kinds = [NOTE] * count
            if number % 4 == 0:
                kinds[random.randrange(count)] = BLUE
            return kinds
        usual = (RED, RED, FLAT) if count < 3 else (RED,)
        kinds = [random.choice(usual) for _ in range(count)]
        special = (BLUE, PUFF, None, TINY, PUFF)[number % 5]
        if special is not None and number > 2:
            kinds[random.randrange(count)] = special
        return kinds

    def _aim(self, large: bool, up: bool, events: list) -> Leap:
        rows = (SUPER_ROWS if large else 1) if up else 0
        target = self.row + rows
        duration = SUPER if large else BOUNCE
        if up and self.top is not None and target >= self.top:
            target = self.top if self.row == self.top - 1 else self.top - 1
            if target == self.top:
                duration, large = LAST, True
                events.append((LAUNCHED, None))
        target = min(target, len(self.rows) - 1)
        height = ARC[duration] if up else 120.0
        return Leap(self.x, self.y, target, duration, height, large)

    def _fly(self, dt: float, side: float, events: list) -> None:
        leap = self.leap
        leap.age += dt
        ratio = leap.ratio
        row = self.rows[leap.row]
        wanted = WIDTH / 2 + RANGE * min(max(side, -1.0), 1.0)
        if leap.target is None:
            if leap.row == self.row:  # In the same place
                wanted = min(
                    (m.x for m in row.mushrooms), key=lambda x: abs(x - self.x)
                )
            nearest = min(row.mushrooms, key=lambda m: abs(m.x - wanted))
            if ratio > 0.5:
                leap.target = nearest
                far = abs(nearest.x - wanted) > REACH
                if far and not leap.large and leap.row != self.row:
                    leap.carried = True
                    leap.age += CARRY * ratio  # Same place, slower
                    leap.duration += CARRY
                    self.helped += 1
                    events.append((CARRIED, nearest))
            goal, delay = wanted, 0.2
        else:
            left = max(leap.duration - leap.age, 0.0)
            goal, delay = leap.target.x, max(0.3 * left, 0.02)
        self.x += (goal - self.x) * (1 - math.exp(-dt / delay))
        ratio = leap.ratio
        end = leap.target.y if leap.target else row.y
        self.y = leap.y + (end - leap.y) * ratio + 4 * leap.height * ratio * (1 - ratio)
        for firefly in self.fireflies:
            if not firefly.caught:
                near = math.hypot(firefly.x - self.x, firefly.y - self.y - 50) < CATCH
                # Left behind by a large leap: they follow anyway
                passed = leap.large and firefly.y < self.y
                if near or (passed and abs(firefly.x - self.x) < 1.6 * CATCH):
                    firefly.caught = True
                    self.caught += 1
                    events.append((CAUGHT, firefly))
        self.fireflies = [
            f for f in self.fireflies if not f.caught and f.y > self.y - 1200
        ]

    def _land(self, playing: bool, events: list) -> None:
        mushroom = self.leap.target
        assert mushroom is not None
        mushroom.age = 0.0
        self.row = self.leap.row
        self.x, self.y = mushroom.x, mushroom.y
        if self.row == self.top:
            if not self.arrived:
                self.arrived = True
                events.append((ARRIVED, mushroom))
            self.leap = self._aim(False, False, events)
            self.leap.height = 60.0
            return
        large = playing and (mushroom.kind == BLUE or self.wish > 0)
        if playing:
            self.bounces += 1
            self.leaps += large
        event = {PUFF: BURST, TINY: SANK, NOTE: NOTED}.get(mushroom.kind, BOUNCED)
        if mushroom.gone:
            event = BOUNCED
        events.append((event, mushroom))
        if large:
            self.wish = 0.0
            events.append((LEAPT, mushroom))
        if mushroom.kind == PUFF:
            mushroom.gone = True
        self.leap = self._aim(large, playing, events)

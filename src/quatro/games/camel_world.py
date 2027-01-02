"""Simulation of the caravan: dunes, slides, leaps, and the story. No graphics here.

The distances are in pixels, for a screen of 720 x 1280. x goes to the right, heights go up.
The story depends on the time: the child who does not move sees everything too.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np

WALK, PUSH = 172.0, 130.0  # Speed, and what leaning forward adds
SLIDE_SPEED = 720.0
GRAVITY = 950.0
LEAP = 380.0
CREST = 170.0  # Distance to the top of a dune, for a larger leap
WISH = 0.7  # seconds: a jump made before the top still counts
AHEAD = 1000.0  # The ground is created at this distance
REACH = 105.0  # To catch a date
NUM_GULPS = 9
NUM_FRIENDS = 4
# Relative to the duration
CANYON = 0.2
STORM, CLEARING = 0.37, 0.49
MIRAGE, VANISH = 0.55, 0.6
OASIS, LEAVING = 0.66, 0.79  # The camel drinks there
NIGHT = 0.82
CAMP = 0.93
FRIENDS = (0.07, 0.17, 0.31, 0.52)
# Kinds of ground
LARGE, MEDIUM, DOUBLE, LOW, TO_RED, RED, TO_GOLD, GREEN = range(8)
# Events
SLID, LEAPT, LANDED, DATE, FRIEND = "slid", "leapt", "landed", "date", "friend"
STORMY, CLEAR, MIRAGE_SEEN, VANISHED = "storm", "clear", "mirage", "vanished"
ARRIVED, GULP, NIGHTFALL, CAMPED, WISHED = "arrived", "gulp", "night", "camp", "wished"


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def _dunes(length: int, *points: Tuple[float, float]) -> np.ndarray:
    """Smooth heights through (x, height). Flat at each point"""
    x = np.arange(length + 1, dtype=float)
    heights = np.zeros(length + 1)
    points = ((0, 0), *points, (length, 0))
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        ratio = np.clip((x - x1) / (x2 - x1), 0, 1)
        part = (x >= x1) & (x <= x2)
        shape = ratio * ratio * (3 - 2 * ratio)
        heights[part] = (y1 + (y2 - y1) * shape)[part]
    return heights


SHAPES = {
    LARGE: _dunes(1240, (680, 330)),
    MEDIUM: _dunes(900, (500, 215)),
    DOUBLE: _dunes(1380, (430, 180), (680, 90), (960, 260)),
    LOW: _dunes(620, (330, 70)),
    TO_RED: _dunes(620, (330, 80)),
    RED: _dunes(1000, (480, 190), (620, 170)),
    TO_GOLD: _dunes(620, (300, 90)),
    GREEN: _dunes(1700, (200, 24), (400, 0)),
}
TOPS = {LARGE: (680,), MEDIUM: (500,), DOUBLE: (430, 960), LOW: (330,)}
TOPS.update({TO_RED: (330,), RED: (600,), TO_GOLD: (300,), GREEN: ()})


@dataclass
class Tile:
    kind: int
    start: float

    @property
    def end(self) -> float:
        return self.start + len(SHAPES[self.kind]) - 1


@dataclass
class Date:
    """Fruit of the palm trees"""

    x: float
    y: float


@dataclass
class Caravan:
    duration: float
    time: float = 0.0
    x: float = 260.0
    height: float = 0.0  # Of the feet
    speed: float = WALK
    rise: float = 0.0  # Vertical speed, in the air
    flying: bool = False
    sliding: bool = False
    sheltered: float = 0.0  # seconds with the eyes closed, during the storm
    closed: bool = False
    drunk: float = 0.0  # Gulps
    drinking: float = 0.0  # seconds left, of the current gulp
    wish: float = 0.0
    caught: int = 0
    slides: int = 0
    leaps: int = 0
    wishes: int = 0
    friends: List[float] = field(default_factory=list)  # Time of their arrival
    tiles: List[Tile] = field(default_factory=list)
    dates: List[Date] = field(default_factory=list)
    water: float = math.inf  # x of the camel when it drinks
    clear_time: float = math.inf
    passed: set = field(default_factory=set)

    def __post_init__(self):
        self.tiles.append(Tile(LOW, -620.0))
        self._create_ground()
        self.height = self.ground(self.x)

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    # The ground

    def _choose(self, start: float) -> int:
        """Next piece of ground, depending on the story"""
        progress = self.progress
        last = self.tiles[-1].kind
        if self.water < math.inf:
            return LOW
        if progress >= MIRAGE:
            return GREEN
        if CANYON <= progress < STORM:
            return RED if last in (TO_RED, RED) else TO_RED
        if last in (TO_RED, RED):
            return TO_GOLD
        if len(self.tiles) < 3:
            return LARGE
        choices = [kind for kind in (LARGE, MEDIUM, DOUBLE) if kind != last]
        return random.choice(choices)

    def _create_ground(self) -> None:
        while self.tiles[-1].end < self.x + AHEAD:
            start = self.tiles[-1].end
            tile = Tile(self._choose(start), start)
            self.tiles.append(tile)
            if tile.kind == GREEN:
                self.water = start + 560
            for top in TOPS[tile.kind]:
                self._hang_dates(tile, top)
        self.tiles = [tile for tile in self.tiles if tile.end > self.x - 1100]
        self.dates = [date for date in self.dates if date.x > self.x - 500]

    def _hang_dates(self, tile: Tile, top: float) -> None:
        """An arch above the top for a leap, or a line on the way down"""
        high = SHAPES[tile.kind][round(top)]
        if high < 100:
            return
        if random.random() < 0.6:
            for step in range(5):
                ratio = step / 4
                x = top + 20 + 400 * ratio
                y = high + 235 - 150 * (2 * ratio - 0.7) ** 2
                self.dates.append(Date(tile.start + x, y))
        else:
            for step in range(4):
                x = tile.start + top + 130 + 75 * step
                self.dates.append(Date(x, self.ground(x) + 105))

    def ground(self, x: float) -> float:
        for tile in reversed(self.tiles):
            if tile.start <= x <= tile.end:
                return float(SHAPES[tile.kind][round(x - tile.start)])
        return 0.0

    def slope(self, x: float) -> float:
        """Positive when it goes up"""
        return (self.ground(x + 40) - self.ground(x - 40)) / 80

    def distance_to_top(self) -> float:
        """Positive before the top"""
        tops = [tile.start + top for tile in self.tiles for top in TOPS[tile.kind]]
        return min((top - self.x for top in tops), key=abs, default=math.inf)

    # The story

    @property
    def storm(self) -> float:
        """0 to 1"""
        fade = 0.045 * self.duration
        start = ease(self.time, STORM * self.duration, STORM * self.duration + fade)
        if self.clear_time == math.inf:
            return start
        return start * (1 - ease(self.time, self.clear_time, self.clear_time + fade))

    @property
    def arrived(self) -> bool:
        return self.progress >= OASIS and self.x >= self.water - 1

    @property
    def night(self) -> bool:
        return self.progress >= NIGHT

    def update(
        self, dt: float, push=0.0, crouch=0.0, jump=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            push: -1 to 1, leaning forward (to the right)
            crouch: 0 to 1
            jump: the child has just jumped, or raised the arms
        """
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
        else:
            push, crouch, jump = 0.0, 0.0, False
        self.wish = WISH if jump else max(0.0, self.wish - dt)
        self.closed = crouch > 0.45
        self._tell(dt, events)
        if self.night:
            if jump:
                self.wishes += 1
                events.append((WISHED, None))
            return events
        self._create_ground()
        if self.arrived:
            self._drink(dt, jump or self.closed, events)
        elif self.flying:
            self._fly(dt, events)
        else:
            self._walk(dt, push, events)
        if self.progress < OASIS:
            self._catch(events)
        return events

    def _once(self, event: str, condition: bool, events: list) -> None:
        if condition and event not in self.passed:
            self.passed.add(event)
            events.append((event, None))

    def _tell(self, dt: float, events: list) -> None:
        progress = self.progress
        self._once(STORMY, progress >= STORM, events)
        if STORM < progress < CLEARING and self.closed:
            self.sheltered += dt
        if self.clear_time == math.inf and (
            progress >= CLEARING or (progress > 0.43 and self.sheltered > 2.0)
        ):
            self.clear_time = self.time
            events.append((CLEAR, None))
        self._once(MIRAGE_SEEN, progress >= MIRAGE, events)
        self._once(VANISHED, progress >= VANISH, events)
        self._once(NIGHTFALL, self.night, events)
        self._once(CAMPED, progress >= CAMP, events)
        count = len(self.friends)
        if count < NUM_FRIENDS and progress >= FRIENDS[count]:
            self.friends.append(self.time)
            events.append((FRIEND, count))

    def _walk(self, dt: float, push: float, events: list) -> None:
        slope = self.slope(self.x)
        target = WALK + PUSH * min(max(push, -0.4), 1.0)
        target *= 1 - 0.45 * max(slope, 0.0) * (1 - 0.7 * max(push, 0.0))
        target *= 1 + 0.5 * max(-slope, 0.0)
        hurry = self.water - self.x < 2600 and self.progress > VANISH
        if hurry:  # It smells the water
            left = max(OASIS * self.duration - self.time, 0.4)
            target = min(max(target, (self.water - self.x) / left), 760.0)
        going_down = slope < -0.14
        if self.closed and going_down and not self.sliding and not hurry:
            self.sliding = True
            self.slides += 1
            events.append((SLID, None))
        if self.sliding:
            self.speed += (-slope * 1150 - 0.45 * self.speed + 60) * dt
            self.speed = min(self.speed, SLIDE_SPEED)
            # Goes on with its speed on the next dune
            if self.speed < 1.25 * WALK and slope > -0.14:
                self.sliding = False
            elif not self.closed and self.speed < 2 * WALK and slope > -0.1:
                self.sliding = False
        else:
            self.speed += (target - self.speed) * min(1.0, 2.6 * dt)
        self._advance(dt)
        self.height = self.ground(self.x)
        if self.wish > 0 and not hurry:
            near = self.distance_to_top()
            if not 0.25 * self.speed < near < WISH * self.speed + 40:
                self._leap(-60 < near < CREST, events)

    def _leap(self, high: bool, events: list) -> None:
        self.wish = 0.0
        self.flying, self.sliding = True, False
        self.leaps += 1
        self.rise = LEAP * (1.35 if high else 1.0) + 0.2 * self.speed
        self.speed = max(self.speed, 1.6 * WALK) + (70 if high else 0)
        events.append((LEAPT, high))

    def _fly(self, dt: float, events: list) -> None:
        self._advance(dt)
        self.rise -= GRAVITY * dt
        self.height += self.rise * dt
        ground = self.ground(self.x)
        if self.height <= ground:
            self.height, self.flying = ground, False
            strong = self.rise < -450
            if self.slope(self.x) < -0.2 and self.closed:
                self.sliding = True
            events.append((LANDED, strong))

    def _advance(self, dt: float) -> None:
        self.x += self.speed * dt
        if self.x >= self.water:
            self.x, self.speed = self.water, 0.0
            self.flying = self.sliding = False

    def _drink(self, dt: float, more: bool, events: list) -> None:
        """Endlessly. Faster with the gestures of the child"""
        self._once(ARRIVED, True, events)
        self.speed, self.flying, self.sliding = 0.0, False, False
        self.height = self.ground(self.x)
        self.drinking = max(0.0, self.drinking - dt * (1.8 if more else 1.0))
        if self.progress < LEAVING and self.drinking == 0:
            self.drinking = 1.0
            self.drunk = min(self.drunk + 1, NUM_GULPS)
            events.append((GULP, None))

    def _catch(self, events: list) -> None:
        left = []
        for date in self.dates:
            distance = math.hypot(date.x - self.x - 40, date.y - self.height - 130)
            if distance < REACH:
                self.caught += 1
                events.append((DATE, date))
            else:
                left.append(date)
        self.dates = left

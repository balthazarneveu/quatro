"""Simulation of the raft race on a natural waterslide. No graphics here.

The slide is described along its length `s`, one value per unit. x goes across the channel,
0 in the middle: the further from it, the higher on the walls.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

from quatro.engine.smoothing import SmoothFollower

SPEED = 42.0  # Units per second
RIDE_SHARE = 0.84  # Of the duration. Then the podium
CAMERA_BACK = 17.0
VIEW = 430  # Length of the slide after the end, still visible
WALL = 0.05  # Height of the walls = WALL * x²
RIM = 13.5  # Beyond it: the jungle
MAX_X = 11.0
REACH = 9.0  # How far the player can steer
CENTRIFUGAL = 440.0
MAGNET = 2.7
SLOPE = 0.26
# Relative to the length of the slide
ARCHES = (0.085, 0.27, 0.315, 0.70, 0.90)
CAVE = (0.37, 0.505)
BRANCHES = (0.6, 0.66, 0.76, 0.83)
# Place, drop, length and duration of the flight
FALLS = (
    (0.165, 34.0, 62.0, 1.7),
    (0.525, 100.0, 112.0, 2.9),
    (0.965, 165.0, 150.0, 4.2),
)
LONGER = 1.25  # Flight with the arms up
HOP = 9.0  # Height of the somersault
CRUISE = 3.0  # seconds on the lagoon
NUM_RIVALS = 3
# Places of the landscape
JUNGLE, GROTTO, GOLDEN, LAGOON = range(4)
# Events of Race.update
FLOWER, BOOST, LAUNCH, FLIP, SPLASH = "flower", "boost", "launch", "flip", "splash"
ENTER, EXIT, DUCK, LEAVES, OVERTAKE = "enter", "exit", "duck", "leaves", "overtake"
BUMP, ARCH, PODIUM = "bump", "arch", "podium"


def ease(value: float, start: float, end: float) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Fall:
    lip: float
    drop: float
    length: float
    duration: float


@dataclass
class Flower:
    position: float
    x: float
    age: float = -1.0  # Since it has been caught


@dataclass
class Rival:
    kind: int
    gap: float  # In front of the player
    x: float = 0.0
    line: float = 0.0  # Favorite place across the slide
    phase: float = 0.0
    bumped: float = 9.0  # seconds since the last time


class Course:
    """The shape of the slide, one value per unit"""

    def __init__(self, length: float, seed: int = 4):
        rng = random.Random(seed)
        self.length = length
        size = int(length) + VIEW + 200
        s = np.arange(size, dtype=float)
        self.falls = [Fall(round(f * length), *rest) for f, *rest in FALLS]
        half = 7.0
        self.tunnels: List[Tuple[float, float]] = [
            (round(a * length) - half, round(a * length) + half) for a in ARCHES
        ]
        self.cave = tuple(round(c * length) for c in CAVE)
        self.tunnels.append(self.cave)
        self.tunnels.sort()
        self.branches = [round(b * length) for b in BRANCHES]
        # Bends on one side, then on the other one
        curve, start, side = np.zeros(size), 30.0, 1
        while start < size:
            span = rng.uniform(70, 125)
            bend = side * rng.uniform(0.0125, 0.019)
            inside = (s >= start) & (s < start + span)
            curve[inside] = bend * np.sin(np.pi * (s[inside] - start) / span) ** 1.3
            start, side = start + span + rng.uniform(0, 14), -side
        for fall in self.falls:  # Straight around the waterfalls
            curve *= 1 - np.exp(-(((s - fall.lip - 25) / 62) ** 4))
        curve[s > self.falls[-1].lip - 40] = 0
        self.curves = curve
        self.headings = np.cumsum(curve)
        self.offsets = np.cumsum(self.headings)
        waves = 0.15 * np.sin(s / 21.0) + 0.07 * np.sin(s / 9.7 + 1)
        slopes = SLOPE + waves
        last = self.falls[-1].lip
        calm = np.zeros(size)
        for fall in self.falls:  # Flat just before the lip, then at the landing
            landing = fall.lip + fall.length
            calm = np.maximum(calm, np.exp(-(((s - fall.lip + 6) / 16) ** 2)))
            calm = np.maximum(calm, np.exp(-(((s - landing) / 26) ** 2)))
        slopes = slopes * (1 - calm) + 0.04 * calm
        slopes[s > last] = 0.0
        self.slopes = slopes  # Without the waterfalls
        heights = -np.cumsum(slopes)
        for fall in self.falls:
            heights -= fall.drop * np.clip((s - fall.lip) / 2, 0, 1)
        self.heights = heights
        # One side is the mountain, the other one is the valley
        self.flank = np.tanh(2.4 * np.sin(s / 118.0 + 0.6))
        self.lagoon = np.clip((s - last) / 2, 0, 1)

    def at(self, values: np.ndarray, s: float) -> float:
        s = min(max(s, 0.0), len(values) - 1.001)
        index = int(s)
        start = float(values[index])
        return start + (float(values[index + 1]) - start) * (s - index)

    def place(self, s: float) -> int:
        if s > self.falls[2].lip:
            return LAGOON
        if s > self.cave[1]:
            return GOLDEN
        return GROTTO if self.in_cave(s) else JUNGLE

    def in_cave(self, s: float) -> bool:
        return self.cave[0] < s < self.cave[1]

    def fall_at(self, s: float) -> Optional[Fall]:
        for fall in self.falls:
            if fall.lip <= s < fall.lip + fall.length:
                return fall
        return None

    def wall(self, s: float, x: float) -> float:
        """Height of the wall"""
        return WALL * x * x * (1 - 0.96 * self.at(self.lagoon, s))

    def altitude(self, s: float, x: float, hop: float = 0.0) -> float:
        """Of a raft: on the water, or flying after a waterfall"""
        fall = self.fall_at(s)
        if fall is None:
            return self.at(self.heights, s) + self.wall(s, x)
        ratio = (s - fall.lip) / fall.length
        start = self.at(self.heights, fall.lip - 1) + self.wall(fall.lip - 1, x)
        landing = fall.lip + fall.length
        end = self.at(self.heights, landing) + self.wall(landing, x)
        return start + (end - start) * ratio**2 + 4 * hop * ratio * (1 - ratio)

    def outside(self, s: float) -> float:
        """Where the bend pushes the rafts"""
        return -CENTRIFUGAL * self.at(self.curves, s)


class Race:
    def __init__(self, duration: float, seed: int = 4):
        flights = 1.1 * sum(fall[3] for fall in FALLS)
        jumps = sum(fall[2] for fall in FALLS[:2])
        cruise = (RIDE_SHARE * duration - flights - 0.5) * SPEED
        self.course = Course((cruise + jumps) / FALLS[-1][0], seed)
        self.time = self.position = 0.0
        self.x = self.control = self.velocity = 0.0
        self.speed = 0.6 * SPEED
        self.boost = 0.0  # 0 to 1
        self.paddling = 0.0  # 0 to 1, smooth
        self.crouch = 0.0
        self.flight: Optional[Fall] = None
        self.hop = 0.0
        self.flip = False  # Somersault during this flight
        self.flip_start = 0.0
        self.leaf = 0.0  # seconds: a leaf on the head
        self.combo = self.collected = self.flips = self.ducked = 0
        self.lost_time = 9.0  # Since the last flower
        self.lead = 0.0  # Earned by playing well
        self.finished: Optional[float] = None  # seconds since the arrival
        self.flowers = self._place_flowers()
        self.possible = len(self.flowers)
        self.rivals = [
            Rival(kind, 17.0 + 15 * kind, line=(-4.5, 4.5, 0.0)[kind], phase=2.1 * kind)
            for kind in range(NUM_RIVALS)
        ]
        self.ranking: List[int] = []  # Kinds, -1 = the player
        self._rank = self.rank
        self._follower = SmoothFollower(0.28)
        self._branches = list(self.course.branches)

    def _place_flowers(self) -> List[Flower]:
        """In garlands. Half of them where the slide leads by itself"""
        course, flowers, s = self.course, [], 70.0
        count = 0
        while s < course.falls[-1].lip - 30:
            shift = (0.0, 5.0, 0.0, -5.0)[count % 4]
            for step in range(5):
                place = s + 7 * step
                if any(-8 < place - f.lip < f.length + 14 for f in course.falls):
                    continue
                x = course.outside(place) + shift * (0.5 + math.sin(math.pi * step / 4))
                flowers.append(Flower(place, min(max(x, 1 - MAX_X), MAX_X - 1)))
            count += 1
            s += 76
        for fall in course.falls:  # In the sky
            for step in range(5):
                place = fall.lip + fall.length * (0.2 + 0.13 * step)
                flowers.append(Flower(place, 0.0))
        return sorted(flowers, key=lambda f: f.position)

    @property
    def rank(self) -> int:
        """1 = first"""
        return 1 + sum(rival.gap > 0 for rival in self.rivals)

    @property
    def flight_ratio(self) -> float:
        if self.flight is None:
            return 0.0
        return (self.position - self.flight.lip) / self.flight.length

    @property
    def altitude(self) -> float:
        return self.course.altitude(self.position, self.x, self.hop)

    @property
    def spin(self) -> float:
        """Of the somersault, 0 to 1"""
        if not self.flip or self.flight is None:
            return 0.0
        end = min(self.flip_start + 0.5, 1.0)
        return ease(self.flight_ratio, self.flip_start, end)

    def next_branch(self) -> Optional[float]:
        return self._branches[0] - self.position if self._branches else None

    def next_fall(self) -> Optional[float]:
        for fall in self.course.falls:
            if fall.lip > self.position:
                return fall.lip - self.position
        return None

    def update(self, dt, control=0.0, arms_up=False, paddle=0.0, crouch=0.0) -> list:
        """Returns the events: (name, detail)"""
        events: List[tuple] = []
        self.time += dt
        self.leaf = max(0.0, self.leaf - dt)
        self.lost_time += dt
        if self.lost_time > 2.5:
            self.combo = 0
        self.crouch += (crouch - self.crouch) * min(1.0, 8 * dt)
        was = self.paddling
        self.paddling += (min(paddle, 1.0) - self.paddling) * min(1.0, 5 * dt)
        if was < 0.5 <= self.paddling and self.flight is None:
            events.append((BOOST, None))
        if self.finished is not None:
            before, self.finished = self.finished, self.finished + dt
            if before < CRUISE <= self.finished:
                events.append((PODIUM, None))
        if self.flight is not None:
            self._fly(dt, control, arms_up, events)
        elif self.finished is not None:
            self.speed += (7.0 - self.speed) * min(1.0, 1.6 * dt)
            self.position += self.speed * dt
            self._steer(dt, 0.5 * control, 0.0)
        else:
            self._slide(dt, control, events)
        self._meet(events)
        self._move_rivals(dt, events)
        for flower in self.flowers:
            if flower.age >= 0:
                flower.age += dt
        limit = self.position - 15
        self.flowers = [f for f in self.flowers if f.age < 0.5 and f.position > limit]
        return events

    def _fly(self, dt: float, control: float, arms_up: bool, events) -> None:
        fall = self.flight
        if arms_up and not self.flip and self.flight_ratio < 0.6:
            self.flip, self.flip_start = True, self.flight_ratio
            self.flips += 1
            self.lead += 5
            events.append((FLIP, None))
        goal = min(HOP * fall.drop / 60, 16.0) if self.flip else 2.0
        self.hop += (goal - self.hop) * min(1.0, 3 * dt)
        self.speed = fall.length / fall.duration / (LONGER if self.flip else 1.0)
        self.position += self.speed * dt
        self._steer(dt, 0.55 * control, 0.0)
        if self.position < fall.lip + fall.length:
            return
        self.flight, self.flip, self.hop = None, False, 0.0
        self.speed = 0.85 * SPEED
        events.append((SPLASH, fall.drop))
        if fall is self.course.falls[-1]:
            self.finished = 0.0
            order = sorted(self.rivals, key=lambda r: -r.gap)
            self.ranking = [rival.kind for rival in order]
            self.ranking.insert(self.rank - 1, -1)

    def _slide(self, dt: float, control: float, events) -> None:
        course, previous = self.course, self.position
        # The current is stronger for the late ones: the trip always has the same length
        late = min(max(self.time - self._expected_time(previous), -4.0), 4.0)
        effort = self.paddling
        if course.in_cave(previous):
            effort = max(effort, self.crouch)
        self.boost += (effort - self.boost) * min(1.0, 3 * dt)
        self.lead += 2.2 * self.boost * dt
        target = SPEED * (1 + 0.07 * late) * (1 + 0.22 * self.boost)
        self.speed += (target - self.speed) * min(1.0, 2.5 * dt)
        self.position += self.speed * dt
        self._steer(dt, control, course.outside(self.position))
        for tunnel in course.tunnels:
            cave = tunnel == course.cave
            if previous < tunnel[0] <= self.position:
                events.append((ENTER if cave else ARCH, None))
            elif cave and previous < tunnel[1] <= self.position:
                events.append((EXIT, None))
        for fall in course.falls:
            if previous < fall.lip <= self.position:
                self.flight, self.hop = fall, 0.0
                events.append((LAUNCH, fall.drop))

    def _expected_time(self, position: float) -> float:
        """When the raft should be there"""
        time, jumped = 0.5, 0.0
        for fall in self.course.falls:
            if position > fall.lip + 1:
                time += 1.1 * fall.duration
                jumped += fall.length
        return time + (position - jumped) / SPEED

    def _steer(self, dt: float, control: float, outside: float) -> None:
        self.control = control
        target = min(max(REACH * control + outside, -MAX_X), MAX_X)
        before = self.x
        self.x = self._follower.update(self.x, target, dt)
        if dt > 0:
            self.velocity = (self.x - before) / dt

    def _meet(self, events) -> None:
        for flower in self.flowers:
            if flower.age >= 0 or abs(flower.position - self.position) > 2.6:
                continue
            if abs(flower.x - self.x) < MAGNET or self.flight is not None:
                flower.age = 0.0
                self.collected += 1
                self.combo += 1
                self.lost_time = 0.0
                self.lead += 0.7
                events.append((FLOWER, flower))
        while self._branches and self._branches[0] <= self.position:
            self._branches.pop(0)
            if self.crouch > 0.35:
                self.ducked += 1
                self.lead += 3
                events.append((DUCK, None))
            else:
                self.leaf = 3.0
                events.append((LEAVES, None))

    def _move_rivals(self, dt: float, events) -> None:
        course = self.course
        progress = self.position / course.length
        for rival in self.rivals:
            rival.bumped += dt
            # They wait for the player, and let the good ones win
            swing = 11 * math.sin(0.33 * self.time + rival.phase)
            target = 21 + 9 * rival.kind + swing - 17 * progress
            target -= min(self.lead, 34 + 10 * progress) * (0.9 - 0.12 * rival.kind)
            if self.flight is None and self.finished is None:
                rival.gap += min(max(0.5 * (target - rival.gap), -9.0), 9.0) * dt
                if -18 < rival.gap < -2:  # Between the camera and the player: no delay
                    rival.gap += math.copysign(14.0, target + 6) * dt
            elif -18 < rival.gap < -1:
                rival.gap -= 20 * dt
            goal = 0.75 * course.outside(self.position + rival.gap) + rival.line
            goal += 1.6 * math.sin(0.9 * self.time + rival.phase)
            if abs(rival.gap) < 9:  # Never through each other
                side = math.copysign(1.0, rival.x - self.x or 1.0)
                if abs(goal - self.x) < 7.2:
                    goal = self.x + 7.2 * side
                if abs(goal) > MAX_X + 1:
                    goal = self.x - 7.2 * side
                touching = abs(rival.gap) < 4.5 and abs(rival.x - self.x) < 4.8
                if touching and rival.bumped > 2.5 and self.flight is None:
                    rival.bumped = 0.0
                    events.append((BUMP, rival))
            rival.x += (goal - rival.x) * min(1.0, 2.4 * dt)
        rank = self.rank
        if rank < self._rank and self.finished is None:
            events.append((OVERTAKE, rank))
        self._rank = rank

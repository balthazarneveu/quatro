"""Simulation of the train race: three tracks, obstacles to avoid or to jump. No graphics here.

The position along the tracks is in world units. Nobody loses: a bump only slows down.
"""

import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, List, Optional, Tuple

from quatro.engine.smoothing import SmoothFollower

SEGMENT = 6.0
SPEED = 36.0  # units per second
LANE = 6.8  # Distance between two tracks
OUTER_TRACK = 16.0  # The other trains have their own tracks
LEAVE_CENTER, BACK_TO_CENTER = 0.42, 0.24  # Hysteresis: place of the player
FINALE = 6.0  # seconds, in the station
BRAKING_DISTANCE = 62.0
VISIBLE = 330.0  # The obstacles are chosen at this distance: 9 seconds before
ROW_STEP = 116.0  # Between two obstacles
WARNING = 105.0  # Event before an obstacle
TAKE_OFF = 55.0  # A leap started at this distance goes over the obstacle
AUTO_TAKE_OFF = 20.0  # When the arms are already up
WISH_MEMORY = 0.5  # seconds
LANDING = 12.0
LEAP_HEIGHT, FREE_LEAP, FREE_HEIGHT = 7.5, 32.0, 4.5
GAP_LENGTH, LOG_LENGTH = 12.0, 3.0
MIN_AIR = 1.0
NUM_WAGONS = 6
WAGON_STEP = 6.2  # Distance between two wagons
STARS_IN_ROW = 8
COLLECT_X, COLLECT_HEIGHT = 3.4, 5.0
MAGNET_DISTANCE = 30.0
COMBO_DELAY = 1.0
DAY, SUNSET, NIGHT = range(3)
# Relative to the length of the race
BRIDGES = ((0.17, 0.3), (0.52, 0.65))
TUNNELS = ((0.375, 0.445), (0.73, 0.79))

BARRIER, LOG, GAP, BROKEN = "barrier", "log", "gap", "broken"  # Obstacles
LOW = (LOG, GAP)
# Events of Track.update
STAR, WAGON, LANE_CHANGE, LEAP, OVER, LAND = (
    "star",
    "wagon",
    "lane",
    "leap",
    "over",
    "land",
)
BUMP, BOUNCE, WARN_SIDE, WARN_JUMP, AVOIDED = (
    "bump",
    "bounce",
    "warn_side",
    "warn_jump",
    "avoided",
)
TUNNEL, RIBBON = "tunnel", "ribbon"


@dataclass
class Row:
    """Obstacles side by side: one for each track"""

    position: float
    kinds: List[Optional[str]]
    warned: bool = False
    passed: bool = False
    hit_age: float = field(default=0.0)  # For the animation of the broken barrier

    @property
    def wide(self) -> bool:
        """The same one on the three tracks"""
        return self.kinds[0] in LOW and len(set(self.kinds)) == 1

    def length(self, lane: int) -> float:
        return GAP_LENGTH if self.kinds[lane] == GAP else LOG_LENGTH


@dataclass
class Star:
    position: float
    x: float
    height: float = 0.0


@dataclass
class Leap:
    start: float
    end: float
    peak: float
    funny: bool = False  # Without jumping: the train bounces

    def height(self, position: float) -> float:
        ratio = (position - self.start) / (self.end - self.start)
        return self.peak * math.sin(math.pi * min(max(ratio, 0.0), 1.0))


class Track:
    def __init__(self, duration: float):
        self.length = SPEED * (duration - FINALE)
        self.position = 0.0
        self.lane = 1
        self.x = 0.0
        self.velocity_x = 0.0
        self.height = 0.0
        self.speed = 0.0
        self.leap: Optional[Leap] = None
        self.rows: List[Row] = []
        self.stars: List[Star] = []
        self.bridges = [self._align(*ends) for ends in BRIDGES]
        self.tunnels = [self._align(*ends) for ends in TUNNELS]
        self.next_row = 5.5 * SPEED
        self.num_rows = 0
        self.previous_free = 1
        rows = (self.length - self.next_row) / ROW_STEP - len(TUNNELS)
        self.stars_per_wagon = max(5, int(0.66 * STARS_IN_ROW * rows / NUM_WAGONS))
        self.collected = 0
        self.wagons = 0
        self.combo, self.combo_age = 0, COMBO_DELAY
        self.bumps = self.jumps = self.avoided = 0
        self.help = 0.0  # 0 to 1, after several bumps
        self.wish = 0.0
        self.arms_were_up = False
        self.shock = 0.0  # Remaining time of the funny bounce
        self.finished = False
        self.after_finish = 0.0
        self.gaps = [10.0, 16.0]  # Of the other trains, ahead of the player
        self.trail: Deque[Tuple[float, float, float]] = deque(maxlen=400)
        self._follower = SmoothFollower(0.3)

    def _align(self, start: float, end: float) -> Tuple[float, float]:
        return tuple(round(r * self.length / SEGMENT) * SEGMENT for r in (start, end))

    # The landscape

    @staticmethod
    def curve(position: float) -> float:
        wave = math.sin(position / 190) + 0.6 * math.sin(position / 101 + 1)
        return 0.014 * wave * min(1.0, max(position - 60, 0.0) / 250)

    @staticmethod
    def ground(position: float) -> float:
        return 3.5 * math.sin(position / 115) * min(1.0, max(position, 0.0) / 200)

    @staticmethod
    def _inside(position: float, places, margin: float = 0.0) -> bool:
        return any(a - margin <= position < b + margin for a, b in places)

    def on_bridge(self, position: float, margin: float = 0.0) -> bool:
        return self._inside(position, self.bridges, margin)

    def in_tunnel(self, position: float, margin: float = 0.0) -> bool:
        return self._inside(position, self.tunnels, margin)

    def mood(self, position: float) -> int:
        """The light changes in the middle of each tunnel"""
        return sum(position > (a + b) / 2 for a, b in self.tunnels)

    # Obstacles

    def _add_rows(self) -> None:
        while self.next_row < min(self.position + VISIBLE, self.length - 75):
            position = self.next_row
            self.next_row += ROW_STEP
            if self.in_tunnel(position, 45):
                self._add_stars(position, self.previous_free, 0.0)
                continue
            bridge = self.on_bridge(position, -20)
            if not bridge and self.on_bridge(position, 20):  # Not on the cliff
                position += 40
                self.next_row = position + ROW_STEP
                bridge = self.on_bridge(position, -20)
            self._add_row(position, GAP if bridge else LOG)

    def _add_row(self, position: float, low: str) -> None:
        kinds: List[Optional[str]] = [None] * 3
        number = self.num_rows
        self.num_rows += 1
        # Change lane first, then jump, then everything together
        style = ("one", "low", "two", "mixed", "low")[number % 5]
        others = [lane for lane in range(3) if lane != self.previous_free]
        free = random.choice(others)
        if self.help > 0.6:  # Nothing in front of somebody who does not move
            free = self.lane
        height = 0.0
        if style == "low":
            kinds = [low] * 3
            free = self.previous_free
            height = LEAP_HEIGHT
        elif style == "one":
            kinds[self.previous_free if free != self.previous_free else free - 1] = (
                BARRIER
            )
        else:
            kinds = [BARRIER] * 3
            kinds[free] = None
            if style == "mixed":  # Two ways to go on
                other = random.choice([lane for lane in range(3) if lane != free])
                kinds[other] = low
        self.previous_free = free
        self.rows.append(Row(position, kinds))
        self._add_stars(position, free, height)

    def _add_stars(self, position: float, lane: int, height: float) -> None:
        """They show where to go, and where to jump"""
        for index in range(STARS_IN_ROW):
            shift = (index - 4.5) * 9 + 4
            arc = max(0.0, math.cos(math.pi * shift / 50)) if abs(shift) < 25 else 0.0
            star = Star(position + shift, (lane - 1) * LANE, height * arc)
            self.stars.append(star)

    @property
    def coming_row(self) -> Optional[Row]:
        return next((row for row in self.rows if not row.passed), None)

    def update(
        self, dt: float, side: float = 0.0, arms: bool = False, playing: bool = True
    ) -> List[str]:
        """Move everything.

        Args:
            side: from -1 (left) to 1 (right), place of the player
            arms: arms up, or jump
            playing: False to stay stopped
        """
        events: List[str] = []
        self.shock = max(0.0, self.shock - dt)
        target = SPEED if playing or self.leap else 0.0
        if self.finished:
            self.after_finish += dt
            left = self.length + BRAKING_DISTANCE - self.position
            target = min(SPEED, 1.3 * max(left, 0.0))
            self.speed = min(self.speed, target + 1)
        self.speed += (target - self.speed) * min(1.0, 1.7 * dt)
        previous = self.position
        self.position += self.speed * dt
        self._add_rows()
        active = playing and not self.finished
        if active:
            self._change_lane(side, events)
        x = self._follower.update(self.x, (self.lane - 1) * LANE, dt)
        self.velocity_x = (x - self.x) / dt if dt > 0 else 0.0
        self.x = x
        self._fly(dt, arms and active, events)
        if active:
            self._meet_obstacles(events)
            self._collect(dt, previous, events)
        self._move_rivals(dt, playing)
        if not self.trail or self.position > self.trail[-1][0] + 0.02:
            self.trail.append((self.position, self.x, self.height))
        for start, _ in self.tunnels:
            if previous < start <= self.position:
                events.append(TUNNEL)
        if not self.finished and self.position >= self.length:
            self.finished = True
            events.append(RIBBON)
        for row in self.rows:
            row.hit_age += dt if BROKEN in row.kinds else 0.0
        self.rows = [row for row in self.rows if row.position > self.position - 50]
        return events

    def _change_lane(self, side: float, events: List[str]) -> None:
        lane = self.lane
        if side > LEAVE_CENTER:
            lane = 2
        elif side < -LEAVE_CENTER:
            lane = 0
        elif abs(side) < BACK_TO_CENTER or side * (lane - 1) < 0:
            lane = 1
        if lane != self.lane:
            self.lane = lane
            events.append(LANE_CHANGE)

    def _low_ahead(self) -> Optional[Tuple[float, float]]:
        """Start and end of the next thing to jump on this track"""
        row = self.coming_row
        if row is None or row.kinds[self.lane] not in LOW:
            return None
        return row.position, row.position + row.length(self.lane)

    def _fly(self, dt: float, arms: bool, events: List[str]) -> None:
        raised = arms and not self.arms_were_up
        self.arms_were_up = arms
        self.wish = WISH_MEMORY if raised else max(0.0, self.wish - dt)
        low = self._low_ahead()
        distance = low[0] - self.position if low else math.inf
        ready = self.wish > 0 or (arms and distance < AUTO_TAKE_OFF)
        if self.leap is None and ready:
            self.wish = 0.0
            if distance < TAKE_OFF:
                self.leap = Leap(self.position, low[1] + LANDING, LEAP_HEIGHT)
            else:
                end = self.position + FREE_LEAP
                self.leap = Leap(self.position, end, FREE_HEIGHT)
            events.append(LEAP)
        elif self.leap and low and ready and self.leap.end < low[1] + LANDING:
            if distance < AUTO_TAKE_OFF:  # Another jump in the air
                self.leap.end = low[1] + LANDING
        self.height = self.leap.height(self.position) if self.leap else 0.0
        if self.leap and self.position >= self.leap.end:
            self.leap = None
            events.append(LAND)

    def _meet_obstacles(self, events: List[str]) -> None:
        row = self.coming_row
        if row is None:
            return
        distance = row.position - self.position
        if distance < WARNING and not row.warned:
            row.warned = True
            kind = row.kinds[self.lane]
            if kind:
                events.append(WARN_JUMP if kind in LOW else WARN_SIDE)
        if distance > 0:
            return
        row.passed = True
        kind = row.kinds[self.lane]
        if kind == BARRIER:
            row.kinds[self.lane] = BROKEN
            self.speed *= 0.3
            self.shock = 1.0
            self.bumps += 1
            self.help = min(1.0, self.help + 0.35)
            events.append(BUMP)
        elif kind in LOW and self.height < MIN_AIR:
            end = row.position + row.length(self.lane) + LANDING + 4
            self.leap = Leap(self.position, end, 5.0, funny=True)
            self.speed *= 0.75
            self.shock = 1.0
            self.bumps += 1
            events.append(BOUNCE)
        elif kind in LOW:
            self.jumps += 1
            events.append(OVER)
        else:
            self.avoided += 1
            self.help = max(0.0, self.help - 0.1)
            events.append(AVOIDED)

    def _collect(self, dt: float, previous: float, events: List[str]) -> None:
        self.combo_age += dt
        kept = []
        for star in self.stars:
            distance = star.position - self.position
            if distance > MAGNET_DISTANCE:
                kept.append(star)
                continue
            dx, dy = self.x - star.x, self.height - star.height
            if abs(dx) < 0.7 * LANE:
                star.x += dx * min(1.0, 5 * dt)
                if self.leap:
                    star.height += dy * min(1.0, 5 * dt)
            if distance > 0:
                kept.append(star)
            elif abs(dx) < COLLECT_X and abs(dy) < COLLECT_HEIGHT:
                self.collected += 1
                self.combo = self.combo + 1 if self.combo_age < COMBO_DELAY else 1
                self.combo_age = 0.0
                events.append(STAR)
                full = self.collected >= (self.wagons + 1) * self.stars_per_wagon
                if full and self.wagons < NUM_WAGONS:
                    self.wagons += 1
                    events.append(WAGON)
            elif distance > -12:
                kept.append(star)
        self.stars = kept

    def _move_rivals(self, dt: float, playing: bool) -> None:
        """They stay close, sometimes ahead, and arrive just behind"""
        if self.finished:  # Next to the player in the station
            targets = [-3.0, -7.0]
        elif not playing:
            return
        else:
            wave = self.position / 120
            targets = [14 + 17 * math.sin(wave), 16 + 19 * math.sin(0.8 * wave + 2)]
            if self.position > self.length - 4.5 * SPEED:
                targets = [-4.0, -9.0]
        for index, target in enumerate(targets):
            move = min(max(0.8 * (target - self.gaps[index]), -9.0), 9.0)
            self.gaps[index] += move * dt

    def wagon_places(self) -> List[Tuple[float, float, float]]:
        """(position, x, height) of each wagon, following the way of the engine"""
        places = []
        trail = list(self.trail)
        index = len(trail) - 1
        for number in range(self.wagons):
            position = self.position - (number + 1) * WAGON_STEP
            while index > 0 and trail[index][0] > position:
                index -= 1
            _, x, height = trail[index] if trail else (0.0, 0.0, 0.0)
            places.append((position, x, height))
        return places

    @property
    def filling(self) -> float:
        """Of the next wagon, 0 to 1"""
        if self.wagons >= NUM_WAGONS:
            return 1.0
        return self.collected / self.stars_per_wagon - self.wagons

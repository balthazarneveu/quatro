"""Simulation of the unicorn galloping on a rainbow road. No graphics here.

The position along the road is in world units. x = 0 is the center of the road, positive
on the right. Everything ends: the speed never depends on the skills of the player.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional

from quatro.engine.smoothing import SmoothFollower

SEGMENT = 6.0  # Length of the pieces of the road
SPEED = 46.0  # units per second
SLOW_SPEED = 0.62  # Before a gap: some time to raise the arms
ROAD_WIDTH = 12.0  # From the center to the side
MAX_X = 9.0
COLORS = 7  # Of the rainbow
TAKE_OFF = 52.0  # A leap can start at this distance before a gap
HINT_DISTANCE = 150.0
LANDING = 14.0  # After the gap
LEAP_HEIGHT, FREE_LEAP_HEIGHT, FLIGHT_HEIGHT = 11.0, 7.0, 24.0
FREE_LEAP = 62.0  # Length
CLOUD_DEPTH = 10.0  # The clouds under the road are bouncy
COLLECT_X, COLLECT_HEIGHT = 5.0, 9.0
MAGNET_DISTANCE, MAGNET_X = 42.0, 8.5
WISH_MEMORY = 0.5  # seconds, as the gestures are short
IDLE_DELAY = 5.0  # seconds
COMBO_DELAY = 1.3

# Events returned by Ride.update
STAR, COLOR, LEAP, RING, BOUNCE, LAND, HINT, FLIGHT, ARCH = (
    "star",
    "color",
    "leap",
    "ring",
    "bounce",
    "land",
    "hint",
    "flight",
    "arch",
)


@dataclass
class Star:
    position: float
    x: float
    height: float = 0.0
    heart: bool = False


@dataclass
class Gap:
    """Hole in the road, with a ring of light above it. The long one is a flight"""

    start: float
    end: float
    long: bool = False
    hinted: bool = False
    ring: Optional[float] = None

    @property
    def length(self) -> float:
        return self.end - self.start


@dataclass
class Leap:
    start: float
    end: float
    peak: float
    bounce: bool = False  # On a cloud, as the player forgot to raise the arms
    bounced: bool = False
    gap: Optional[Gap] = None


def arc(ratio: float) -> float:
    """0 at both ends, 1 in the middle"""
    return math.sin(math.pi * min(max(ratio, 0.0), 1.0))


def flight_arc(ratio: float) -> float:
    """Goes up quickly, and stays high for a long time"""
    return min(1.0, arc(ratio) * 2.2) ** 1.5


class Ride:
    def __init__(self, duration: float):
        self.length = SPEED * duration * 0.96
        self.position = 0.0
        self.x = 0.0
        self.velocity_x = 0.0
        self.height = 0.0  # Above the road
        self.speed = 0.0
        self.leap: Optional[Leap] = None
        self.stars: List[Star] = []
        self.gaps: List[Gap] = []
        self.arches: List[float] = []  # Giant rainbows, under the long flight
        self._build()
        self.collected = 0
        self.missed = 0
        # Reached before the end, even without all the stars
        self.goal = max(COLORS, round(0.84 * len(self.stars)))
        self.combo = 0
        self.combo_age = COMBO_DELAY
        self.idle = 0.0
        self.wish = 0.0
        self.help = 0.0  # 0 to 1, when the player does not manage
        self._follower = SmoothFollower(0.22)
        self._height_follower = SmoothFollower(0.16)

    def _build(self) -> None:
        """Lines of stars, leaps, then the long flight over the giant rainbows"""
        flight_start = self._align(self.length - 17.0 * SPEED)
        flight_end = self._align(self.length - 5.5 * SPEED)
        count = max(2, round((flight_start - 8 * SPEED) / (10.5 * SPEED)))
        first = 10.5 * SPEED
        for index in range(count):
            ratio = index / count
            start = self._align(first + (flight_start - first) * ratio)
            self.gaps.append(Gap(start, start + 48.0 + 12.0 * min(index, 3)))
        self.gaps.append(Gap(flight_start, flight_end, long=True))
        side = random.choice((-1, 1))
        position = 2.6 * SPEED
        self._add_line(position, 0.0, 0.0, 4)
        position += 4 * 13
        for gap in self.gaps:
            while position < gap.start - 125:
                self._add_line(
                    position + 20, side * 7.5, side * random.choice((7.5, 0))
                )
                side = -side
                position += 20 + 6 * 13 + 18
            position = gap.end + LANDING + 10
            self._add_leap_stars(gap)
        while position < self.length - 60:
            self._add_line(position, 0.0, side * 6.0, 6, heart=True)
            side = -side
            position += 6 * 13
        self.stars.sort(key=lambda star: star.position)

    @staticmethod
    def _align(position: float) -> float:
        return round(position / SEGMENT) * SEGMENT

    def _add_line(
        self, position: float, start: float, end: float, count=6, heart=False
    ) -> None:
        for index in range(count):
            ratio = index / max(count - 1, 1)
            x = start + (end - start) * (1 - math.cos(math.pi * ratio)) / 2
            self.stars.append(Star(position + 13 * index, x, heart=heart))

    def _add_leap_stars(self, gap: Gap) -> None:
        if not gap.long:
            gap.ring = (gap.start + gap.end) / 2
            for ratio in (0.2, 0.35, 0.5, 0.65, 0.8):
                position = gap.start + ratio * gap.length
                height = LEAP_HEIGHT * arc(0.2 + 0.6 * ratio)
                self.stars.append(Star(position, 0.0, height, heart=True))
            return
        self.arches = [gap.start + ratio * gap.length for ratio in (0.3, 0.52, 0.76)]
        count = int(gap.length / 20)
        for index in range(3, count - 3):
            ratio = index / count
            x = 7.5 * math.sin(index * 0.55)
            height = FLIGHT_HEIGHT * flight_arc(ratio)
            heart = index % 8 > 3
            self.stars.append(
                Star(gap.start + ratio * gap.length, x, height, heart=heart)
            )

    # The road

    @staticmethod
    def curve(position: float) -> float:
        """Soft turns, always different"""
        wave = math.sin(position / 173) + 0.7 * math.sin(position / 97 + 1)
        return 0.017 * wave * min(1.0, max(position, 0.0) / 200)

    @staticmethod
    def ground(position: float) -> float:
        wave = 7 * math.sin(position / 105) + 4 * math.sin(position / 61 + 2)
        return wave * min(1.0, max(position, 0.0) / 200)

    def is_hole(self, position: float) -> bool:
        return any(gap.start <= position < gap.end for gap in self.gaps)

    @property
    def next_gap(self) -> Optional[Gap]:
        return next((gap for gap in self.gaps if gap.end > self.position), None)

    @property
    def colors(self) -> float:
        """How many colors of the rainbow are back. Not an integer"""
        return min(COLORS, COLORS * self.collected / self.goal)

    @property
    def flying(self) -> bool:
        return self.leap is not None and not (
            self.leap.bounce and not self.leap.bounced
        )

    @property
    def in_long_flight(self) -> bool:
        return self.leap is not None and bool(self.leap.gap and self.leap.gap.long)

    @property
    def done(self) -> bool:
        return self.position >= self.length

    def update(
        self, dt: float, side: float = 0.0, arms: float = 0.0, playing: bool = True
    ) -> List[str]:
        """Move everything.

        Args:
            side: from -1 (left) to 1 (right), place of the player
            arms: 0 to 1, when one arm or both arms are up
            playing: False to stay stopped
        """
        events: List[str] = []
        gap = self.next_gap
        target = SPEED if playing else 0.0
        if playing and gap and self.leap is None and arms == 0:
            if 0 < gap.start - self.position < 80:
                target *= SLOW_SPEED
        if self.leap and not playing:  # Never stopped in the air
            target = SPEED
        self.speed += (target - self.speed) * min(1.0, 2.0 * dt)
        previous = self.position
        self.position += self.speed * dt
        if playing:
            self._move_aside(dt, side)
            self.wish = WISH_MEMORY if arms > 0 else max(0.0, self.wish - dt)
            if gap and not gap.hinted and gap.start - self.position < HINT_DISTANCE:
                gap.hinted = True
                events.append(HINT)
        events += self._fly(dt, arms, gap)
        if playing:
            events += self._collect(dt, previous)
        for arch in self.arches:
            if previous < arch <= self.position:
                events.append(ARCH)
        return events

    def _move_aside(self, dt: float, side: float) -> None:
        target = min(max(side, -1.0), 1.0) * MAX_X
        x = self._follower.update(self.x, target, dt)
        if dt > 0:
            self.velocity_x = (x - self.x) / dt
        self.x = x
        self.idle = 0.0 if abs(self.velocity_x) > 2.5 else self.idle + dt

    def _fly(self, dt: float, arms: float, gap: Optional[Gap]) -> List[str]:
        events = []
        leap = self.leap
        near = gap is not None and self.position > gap.start - TAKE_OFF
        falling = leap is not None and leap.bounce and not leap.bounced
        if self.wish > 0 and (leap is None or falling):
            self.wish = 0.0
            leap = self._take_off(gap, near, max(arms, 0.5))
            events.append(FLIGHT if near and gap.long else LEAP)
        elif leap is None and gap is not None and self.position >= gap.start:
            leap = Leap(
                gap.start, gap.end + LANDING, LEAP_HEIGHT * 1.2, bounce=True, gap=gap
            )
            self.help = min(1.0, self.help + 0.5)
        self.leap = leap
        target = self._leap_height(leap, arms, events) if leap else 0.0
        self.height = self._height_follower.update(self.height, target, dt)
        if leap:
            if leap.gap and leap.gap.ring and self.position > leap.gap.ring:
                leap.gap.ring = None
                if self.height > 2:
                    events.append(RING)
            if self.position >= leap.end:
                self.leap = None
                events.append(LAND)
        return events

    def _take_off(self, gap: Optional[Gap], near: bool, arms: float) -> Leap:
        start = self.position
        if near:
            self.help = max(0.0, self.help - 0.25)
            peak = FLIGHT_HEIGHT if gap.long else LEAP_HEIGHT
            return Leap(start, gap.end + LANDING, peak, gap=gap)
        end = start + FREE_LEAP * arms
        if gap and end > gap.start - 10:  # Goes over the gap too
            peak = FLIGHT_HEIGHT if gap.long else LEAP_HEIGHT
            return Leap(start, gap.end + LANDING, peak, gap=gap)
        return Leap(start, end, FREE_LEAP_HEIGHT * arms)

    def _leap_height(self, leap: Leap, arms: float, events: List[str]) -> float:
        ratio = (self.position - leap.start) / (leap.end - leap.start)
        long = leap.gap is not None and leap.gap.long
        if leap.bounce:
            fall = 30.0 / (leap.end - leap.start)
            if ratio < fall:
                return -CLOUD_DEPTH * math.sin(math.pi / 2 * ratio / fall)
            if not leap.bounced:
                leap.bounced = True
                events.append(BOUNCE)
            ratio = (ratio - fall) / (1 - fall)
        if long:
            return FLIGHT_HEIGHT * flight_arc(ratio) * (1 + 0.12 * arms)
        return leap.peak * arc(ratio) * (1 + 0.2 * arms)

    def _collect(self, dt: float, previous: float) -> List[str]:
        events = []
        self.combo_age += dt
        if self.combo_age > COMBO_DELAY:
            self.combo = 0
        # Somebody who does not move, or who misses a lot: the stars come closer
        attraction = 2.5 + 5.0 * max(self.help, min(1.0, self.idle / IDLE_DELAY - 1))
        kept = []
        for star in self.stars:
            distance = star.position - self.position
            if distance > MAGNET_DISTANCE:
                kept.append(star)
                continue
            dx = self.x - star.x
            if abs(dx) < MAGNET_X or attraction > 4.5:
                star.x += dx * min(1.0, attraction * dt)
            dy = self.height - star.height
            if self.leap and abs(dy) < 2 * COLLECT_HEIGHT:
                star.height += dy * min(1.0, 5 * dt)
            if distance > 0:
                kept.append(star)
            elif abs(self.x - star.x) < COLLECT_X and abs(dy) < COLLECT_HEIGHT:
                events += self._take()
            elif distance > -14:
                kept.append(star)  # Still visible
            else:
                self.missed += 1
        self.stars = kept
        return events

    def _take(self) -> List[str]:
        before = int(self.colors)
        self.collected += 1
        self.combo = self.combo + 1 if self.combo_age < COMBO_DELAY else 1
        self.combo_age = 0.0
        return [STAR, COLOR] if int(self.colors) > before else [STAR]

    def give_color(self) -> bool:
        """At the end, the missing colors are a present. False if the rainbow is complete"""
        if self.colors >= COLORS:
            return False
        following = int(self.colors + 1e-6) + 1
        self.collected = math.ceil(following * self.goal / COLORS)
        return True

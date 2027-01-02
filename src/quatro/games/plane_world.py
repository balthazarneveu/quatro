"""A little plane flying through rings, above the fields, the sea and the mountains."""

import math
import random
from typing import List, Optional, Tuple

SPEED = 130.0  # Units per second
MAX_X = 62.0  # The plane follows the arms up to there
RING_RADIUS = 21.0
REACH = 27.0  # Generous
HELP = 7.0  # More after each missed ring
RING_INTERVAL = 4.1  # seconds
FIRST_RING = 5.2
SHOW_START, LANDING_START = 0.745, 0.9  # Relative to the length
SINK = 15.0  # When the arms are down
SLOW = 0.8
RUNWAY_Y = 3.2  # Height of the plane standing on its wheels
CRUISE_Y = 144.0
TRAIL_COLORS = 6

RING, STAR, MISSED, GIANT, SHOW, LANDED = (
    "ring",
    "star",
    "missed",
    "giant",
    "show",
    "landed",
)


class Ring:
    def __init__(self, position: float, x: float, color: int, giant=False):
        self.position, self.x, self.color, self.giant = position, x, color, giant


class Star:
    def __init__(self, position: float, x: float):
        self.position, self.x = position, x


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class Flight:
    """Position of the plane, rings and stars"""

    def __init__(self, duration: float):
        self.duration = duration
        self.length = duration * SPEED  # The plane lands a bit before
        self.position = self.time = 0.0
        self.speed = SPEED
        self.x = self.bank = 0.0  # bank: -1 to 1
        self.lift = 1.0  # 0 when the arms are down
        self.sink = 0.0
        self.rings: List[Ring] = []
        self.stars: List[Star] = []
        self.passed = self.caught = self.missed = 0
        self.show = self.landed = False
        self._place_rings()

    def _place_rings(self) -> None:
        side = random.choice((-1, 1))
        position, previous = FIRST_RING * SPEED, 0.0
        end = SHOW_START * self.length
        count = 0
        while position < end:
            x = side * random.uniform(28, 48) if count else side * 12.0
            self.rings.append(Ring(position, x, count % TRAIL_COLORS))
            if count:  # Stars show the way from one ring to the next one
                for step in range(1, 5):
                    ratio = 0.2 + 0.15 * step
                    there = position - (1 - ratio) * RING_INTERVAL * SPEED
                    self.stars.append(
                        Star(there, previous + (x - previous) * ease(ratio))
                    )
            previous, side = x, -side
            count += 1
            position += RING_INTERVAL * SPEED
        # Everybody goes through the last one
        self.rings.append(Ring(0.865 * self.length, 0.0, 0, giant=True))
        self.total = count

    @property
    def progress(self) -> float:
        return min(self.position / self.length, 1.0)

    @property
    def landing(self) -> float:
        """0 = in the sky, 1 = on the ground"""
        end = 0.985
        return ease((self.progress - LANDING_START) / (end - LANDING_START))

    @property
    def y(self) -> float:
        cruise = CRUISE_Y - self.sink
        return cruise + (RUNWAY_Y - cruise) * self.landing

    def update(
        self, dt: float, steering: float, spread: float, playing: bool = True
    ) -> List[Tuple[str, Optional[object]]]:
        """
        Args:
            steering: -1 (left) to 1 (right)
            spread: 1 when the arms are straight
        """
        events: List[Tuple[str, Optional[object]]] = []
        steering = min(max(steering, -1.0), 1.0) if playing else 0.0
        # Bumps of the detection do not matter
        target = 1.0 if spread > 0.45 or not playing or self.landing > 0 else 0.0
        self.lift = approach(self.lift, target, dt, 0.5 if target else 0.9)
        self.sink = approach(self.sink, SINK * (1 - self.lift), dt, 0.4)
        self._steer(dt, steering)
        self._advance(dt, playing)
        self._reach(events)
        if not self.show and self.progress > SHOW_START:
            self.show = True
            events.append((SHOW, None))
        if not self.landed and self.landing >= 1:
            self.landed = True
            events.append((LANDED, None))
        return events

    def _steer(self, dt: float, steering: float) -> None:
        freedom = 1 - self.landing
        previous = self.x
        self.x = approach(self.x, steering * MAX_X * freedom, dt, 0.38)
        sideways = (self.x - previous) / max(dt, 1e-3) / 95
        bank = (0.6 * steering + 0.55 * sideways) * freedom
        self.bank = approach(self.bank, min(max(bank, -1.0), 1.0), dt, 0.1)

    def _advance(self, dt: float, playing: bool) -> None:
        if playing:
            self.time += dt
        speed = SPEED * (SLOW + (1 - SLOW) * self.lift)
        if playing and self.lift > 0.7:  # Catches up, slowly
            late = self.time * SPEED - self.position
            speed *= 1 + min(max(late / 1500, 0.0), 0.15)
        if not playing and self.landing == 0:
            speed = 0.45 * SPEED  # Waits for the player
        if self.landing >= 1:  # Brakes
            speed = max(0.0, 2.2 * (self.length + 60 - self.position))
            speed = min(speed, SPEED)
        self.speed = approach(self.speed, speed, dt, 0.5)
        self.position += self.speed * dt

    def _reach(self, events: list) -> None:
        help_distance = min(self.missed, 4) * HELP
        for ring in self.rings:
            ahead = ring.position - self.position
            if self.missed and 0 < ahead < 260 and not ring.giant:
                # Comes closer to the plane
                limit = min(abs(self.x - ring.x), 0.12 * self.missed)
                ring.x += math.copysign(limit, self.x - ring.x)
        while self.rings and self.rings[0].position <= self.position:
            ring = self.rings.pop(0)
            if ring.giant:
                events.append((GIANT, ring))
            elif abs(ring.x - self.x) < REACH + help_distance:
                self.passed += 1
                self.missed = 0
                events.append((RING, ring))
            else:
                self.missed += 1
                events.append((MISSED, ring))
        while self.stars and self.stars[0].position <= self.position:
            star = self.stars.pop(0)
            if abs(star.x - self.x) < 20 + help_distance:
                self.caught += 1
                events.append((STAR, star))

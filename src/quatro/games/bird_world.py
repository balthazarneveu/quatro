"""A stork follows a river through the valley, meets its friends and goes back to its nest."""

import math
import random
from typing import List, Optional, Tuple

SPEED = 105.0  # Units per second
MAX_X = 46.0  # From the middle of the valley
LOW_Y, HIGH_Y = 34.0, 112.0  # Heights of the flight
NEST_Y = 66.0
FLAP_PUSH = 0.36  # Relative to the range of heights, per second
GLIDE, SINK = -0.05, -0.12  # Same unit. Arms straight, or down
FRIEND_SPEED = 0.55  # Relative to the bird
FRIEND_REACH, LIGHT_REACH = (32.0, 0.34), (17.0, 0.24)  # x, height
HELP = 0.25  # Larger after each missed friend
NUM_LIGHTS = 5
DIVE_RATE = 1.1  # Range of heights per second
SKIM = -0.22  # Lowest height, just above the water. Only during a dive
SWOOP = 0.8  # Push given by a dive, when the bird opens its wings again
LANDING = 420.0  # Distance to the nest
THERMAL_RADIUS = 30.0

LIGHT, FRIEND, LATE, THERMAL, FLAP, HOME, SWOOPED = (
    "light",
    "friend",
    "late",
    "thermal",
    "flap",
    "home",
    "swooped",
)


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


RIVERS = ((0.8, 2.1), (3.6, 5.2))  # Phases of the curves


class Course:
    """Curves of the river"""

    def __init__(self, length: float):
        self.length = length
        # Few rivers: their landscapes are kept on the disk
        self.variant = random.randrange(len(RIVERS))
        self.phases = RIVERS[self.variant]

    def x(self, z: float) -> float:
        fade = ease(z / 500) * ease((self.length - 80 - z) / 700)
        wave = 92 * math.sin(z / 430 + self.phases[0])
        return fade * (wave + 26 * math.sin(z / 205 + self.phases[1]))

    def slope(self, z: float) -> float:
        return (self.x(z + 15) - self.x(z - 15)) / 30


class Target:
    """Something to reach. x: from the middle of the valley, height: 0 to 1"""

    def __init__(self, position: float, x: float, height: float):
        self.position, self.x, self.height = position, x, height


class Stork:
    """The player, the other storks, the lights and the warm air"""

    def __init__(self, duration: float):
        self.duration = duration
        self.length = duration * SPEED  # The nest is there
        self.course = Course(self.length)
        self.position = self.time = 0.0
        self.speed = SPEED
        self.x = self.bank = 0.0
        self.height, self.rise = 0.45, 0.0
        self.diving = self.speed_up = 0.0  # speed_up: energy of the dive, up to 1
        self.joined = self.missed = self.caught = 0
        self.home = False
        self.since_flap = 10.0
        self.friends: List[Target] = []
        self.lights: List[Target] = []
        self.thermals: List[Target] = []
        self._place_targets(6 if duration < 80 else 8)

    def _place_targets(self, count: int) -> None:
        heights = (0.4, 0.72, 0.5, 0.85, 0.45, 0.78, 0.55, 0.85)
        side = random.choice((-1, 1))
        start, end = 9.0 * SPEED, self.length - 11.0 * SPEED
        x = height = 0.0
        for index in range(count):
            position = start + (end - start) * index / (count - 1)
            side = -side
            next_x, next_height = side * random.uniform(18, 34), heights[index]
            self.friends.append(Target(position, next_x, next_height))
            for step in range(NUM_LIGHTS):  # They show the way to the friend
                ratio = (step + 1) / (NUM_LIGHTS + 1)
                there = position - (1 - ratio) * 4.6 * SPEED
                self.lights.append(
                    Target(
                        there,
                        x + (next_x - x) * ease(ratio),
                        height + (next_height - height) * ease(ratio),
                    )
                )
            x, height = next_x, next_height
            if index % 2 == 0 and index < count - 1:
                # Down to the river: lights just above the water
                for step, low in enumerate((0.12, *7 * (0.7 * SKIM,))):
                    there = position + (1.0 + 0.4 * step) * SPEED
                    self.lights.append(Target(there, 0.25 * next_x, low))
                x, height = 0.25 * next_x, 0.1
            if index % 2 == 1 and index < count - 1:
                # Warm air, far enough from the lights
                there = position + 2.2 * SPEED
                self.thermals.append(Target(there, 0.3 * next_x, 1.0))
        self.total = count

    @property
    def progress(self) -> float:
        return min(self.position / self.length, 1.0)

    @property
    def landing(self) -> float:
        """0 = in the sky, 1 = in the nest"""
        return ease(1 - (self.length - self.position) / LANDING)

    @property
    def y(self) -> float:
        flying = self.to_y(self.height)
        # Comes from above
        arc = 16 * math.sin(math.pi * self.landing)
        return flying + (NEST_Y - flying) * self.landing + arc

    @staticmethod
    def to_y(height: float) -> float:
        return LOW_Y + (HIGH_Y - LOW_Y) * height

    def ahead(self, friend: Target) -> float:
        """Distance to a friend: it flies slowly, up to the meeting point"""
        return (friend.position - self.position) * (1 - FRIEND_SPEED)

    def next_target(self, duration: float) -> Optional[Target]:
        """duration: in seconds"""
        targets = [*self.lights[:1], *self.friends[:1]]
        targets = [t for t in targets if t.position > self.position]
        if not targets:
            return None
        first = min(targets, key=lambda target: target.position)
        near = first.position - self.position < duration * SPEED
        return first if near else None

    def update(
        self,
        dt: float,
        steering: float,
        spread: float = 1.0,
        energy: float = 0.0,
        flapped: bool = False,
        playing: bool = True,
        dive: float = 0.0,
    ) -> List[Tuple[str, Optional[Target]]]:
        """
        Args:
            steering: -1 (left) to 1 (right)
            spread: 1 when the arms are straight
            energy: 0 to 1, of the arms
            flapped: when the arms have just gone down
            dive: 1 to go down to the river
        """
        events: List[Tuple[str, Optional[Target]]] = []
        self.since_flap += dt
        if playing:
            self.time += dt
            if flapped:
                self.rise = min(self.rise + FLAP_PUSH, 0.5)
                self.since_flap = 0.0
                events.append((FLAP, None))
        else:
            steering, spread, energy, dive = 0.0, 1.0, 0.0, 0.0
        # The arms also go down when they flap
        if self.since_flap < 0.9 or energy > 0.55 or self.landing > 0:
            dive = 0.0
        self.diving = approach(self.diving, dive, dt, 0.1)
        self._climb(dt, spread, energy, events)
        self._steer(dt, min(max(steering, -1.0), 1.0))
        self._advance(dt, playing)
        if playing:
            self._reach(dt, events)
        if not self.home and self.position > self.length - 4:
            self.home = True
            events.append((HOME, None))
        return events

    def _climb(self, dt: float, spread: float, energy: float, events: list) -> None:
        if self.diving > 0.3:
            if self.height > SKIM + 0.03:
                self.speed_up = min(self.speed_up + 1.4 * dt, 1.0)
            self.rise = approach(self.rise, -DIVE_RATE * self.diving, dt, 0.22)
            self.height += self.rise * dt
            if self.height < SKIM:
                self.height, self.rise = SKIM, 0.0
            return
        if self.speed_up > 0.35:
            self.rise = SWOOP * self.speed_up
            events.append((SWOOPED, None))
        self.speed_up = 0.0
        if self.height < 0.0:  # Out of the spray
            self.rise = max(self.rise, 0.3)
        active = spread > 0.4 or self.since_flap < 1.2
        glide = GLIDE if active else SINK
        if energy > 0.3:  # Small moves also help
            glide += 0.16 * min(energy, 1.0)
        for thermal in self.thermals:
            near = abs(thermal.position - self.position) < 1.2 * SPEED
            if near and abs(thermal.x - self.x) < THERMAL_RADIUS:
                if self.position < thermal.position + 40:
                    glide = 0.42
                if not getattr(thermal, "used", False):
                    thermal.used = True
                    events.append((THERMAL, thermal))
        self.rise = approach(self.rise, glide, dt, 0.65)
        height = self.height + self.rise * dt
        if height > 1.0 or height < 0.0 > self.rise:  # Soft limits
            self.rise = approach(self.rise, 0.0, dt, 0.1)
        self.height = min(max(height, min(self.height, 0.0)), 1.0)

    def _steer(self, dt: float, steering: float) -> None:
        freedom = 1 - self.landing
        previous = self.x
        self.x = approach(self.x, steering * MAX_X * freedom, dt, 0.42)
        sideways = (self.x - previous) / max(dt, 1e-3) / 80
        turn = 0.9 * self.course.slope(self.position + 40)
        bank = (0.5 * steering + 0.5 * sideways + 0.5 * turn) * freedom
        self.bank = approach(self.bank, min(max(bank, -1.0), 1.0), dt, 0.14)

    def _advance(self, dt: float, playing: bool) -> None:
        left = self.length - self.position
        time_left = max(self.duration - self.time, 1.0)
        speed = min(max(left / time_left, 0.85 * SPEED), 1.15 * SPEED)
        if not playing and not self.home:
            speed = 0.35 * SPEED if left > LANDING else speed
        speed *= 1 + 0.4 * self.diving
        speed = min(speed, 0.9 * max(left, 0.0) + 3)
        self.speed = approach(self.speed, speed if left > 0 else 0.0, dt, 0.25)
        self.position = min(self.position + self.speed * dt, self.length)

    def _reach(self, dt: float, events: list) -> None:
        helping = 1 + HELP * min(self.missed, 4)
        for target in (*self.friends[:1], *self.lights[:2]):
            left = target.position - self.position
            if 0 < left < 1.3 * SPEED:  # Comes a bit closer
                strength = 0.5 * helping * dt
                if (
                    abs(target.x - self.x) < 45
                    and abs(target.height - self.height) < 0.5
                ):
                    target.x += (self.x - target.x) * strength
                    if target.height > 0:  # The others stay on the river
                        target.height += (self.height - target.height) * strength
        for targets, (reach_x, reach_height) in (
            (self.lights, LIGHT_REACH),
            (self.friends, FRIEND_REACH),
        ):
            while targets and targets[0].position <= self.position:
                target = targets.pop(0)
                near = abs(target.x - self.x) < reach_x * helping
                near &= abs(target.height - self.height) < reach_height * helping
                if targets is self.lights:
                    if near:
                        self.caught += 1
                        events.append((LIGHT, target))
                else:
                    self.joined += near
                    self.missed = 0 if near else self.missed + 1
                    # It follows the others anyway
                    events.append((FRIEND if near else LATE, target))

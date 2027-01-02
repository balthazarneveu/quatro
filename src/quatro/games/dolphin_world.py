"""Simulation of a dolphin: speed is gained under the water, and spent in the air.

No graphics here. The distances are in pixels, for a screen of 720 x 1280. y goes down, the
surface of the sea is at 0. The story depends on the time: the child who does nothing sees
everything too.
"""

import math
import random
from collections import deque
from dataclasses import dataclass
from typing import List, Optional, Tuple

CRUISE = 330.0  # Speed
FAST = 470.0  # Added when the dolphin is full of energy
DEEP = 1080.0  # The floor is a bit lower
CALM = 190.0  # Usual depth
GRAVITY = 640.0  # Long leaps
CHARGE, LEAK = 1.7, 6.0  # seconds, to gain all the energy, and to lose it
BREATH = 5.5  # seconds: then the dolphin goes up by itself
CALM_BREATH = 3.6  # Same thing near the surface
FLIP = 0.85  # seconds, for a somersault
NUM_FRIENDS = 4
LEAPS_PER_FRIEND = 1.0
FRIEND_PATIENCE = 0.17  # Of the story: a friend comes anyway
RING_REACH = 130.0
RING_SPACING = (1150, 1500)
STAR_STEP = 0.17  # seconds of flight between two stars
# Relative to the duration
GOLDEN, SUNSET = 0.34, 0.68
FINALE = 0.84
FINAL_DIVE = 2.6  # seconds
FINAL_POWER = 1.12
# Events of Ocean.update
OUT, IN, RING, STAR, HOOP, FRIEND, FLIPPED, GATHER, GRAND = (
    "out",
    "in",
    "ring",
    "star",
    "hoop",
    "friend",
    "flip",
    "gather",
    "grand",
)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Thing:
    """Ring of bubbles, star or hoop of light"""

    x: float
    y: float
    kind: str
    age: float = 0.0
    done: float = 0.0  # seconds, since it was reached
    tilt: float = 0.0  # degrees


@dataclass
class Pose:
    time: float
    y: float
    angle: float  # degrees, up when positive
    flip: float  # 0 to 1
    bend: float


class Ocean:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0  # Of the story
        self.clock = 0.0  # Never stops, slow during the last leap
        self.x, self.y = 0.0, CALM
        self.speed = CRUISE
        self.vy = 0.0  # In the air
        self.angle = 0.0
        self.flip: Optional[float] = None
        self.flips = 0
        self.power = 0.1
        self.in_air = False
        self.breath = 0.0  # Time under the water
        self.going_up = 0.0  # seconds: without any gesture
        self.leaps = self.big_leaps = self.caught = 0
        self.best = 0.0  # Height
        self.friends: List[float] = []  # Time of their arrival
        self.things: List[Thing] = []
        self.next_ring = 1500.0
        self.history: deque = deque(maxlen=240)
        self.finale: Optional[float] = None  # seconds since the last dive
        self.landed = False  # After the last leap
        self.grand = False
        self.arms_up = self.bow = 0.0
        self._remember()

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def slowness(self) -> float:
        """Slow motion at the top of the last leap"""
        if not self.grand or not self.in_air:
            return 1.0
        return 0.42 + 0.58 * min(abs(self.vy) / 620, 1.0)

    def update(
        self, dt: float, dive=0.0, up=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            dive: 0 to 1
            up: the arms are up, or the child has just jumped
        """
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
        else:
            dive, up = 0.0, False
        if playing and self.progress >= FINALE:
            dive, up = self._end(dt, dive, up, events)
        dt *= self.slowness
        self.clock += dt
        self.going_up = max(0.0, self.going_up - dt)
        if self.in_air:
            self._fly(dt, up, events)
        else:
            self._swim(dt, dive, up, events)
        self._move_things(dt, events)
        if playing and self.finale is None:
            self._invite(events)
        self._remember()
        return events

    def _end(self, dt: float, dive: float, up: bool, events: list):
        """Everybody dives, then the largest leap"""
        if self.landed:
            return 0.0, False
        if self.finale is None:
            if self.in_air:
                return dive, up
            self.finale = 0.0
            self.going_up = 0.0
            self.things = [t for t in self.things if t.done]
            while len(self.friends) < NUM_FRIENDS:
                self.friends.append(self.clock)
            events.append((GATHER, None))
        self.finale += dt
        if self.grand:
            return 0.0, True
        if self.finale < FINAL_DIVE:
            return 1.0, False
        self.power = FINAL_POWER
        return 0.0, True

    def _swim(self, dt: float, dive: float, up: bool, events: list) -> None:
        self.breath += dt
        limit = BREATH if dive > 0.5 else CALM_BREATH
        if self.breath > limit and self.finale is None:
            self.going_up = 2.5
            self.breath = 0.0
        rising = up or self.going_up > 0
        if dive > 0.5 and not rising:
            self.power = min(self.power + dt / CHARGE * (1.05 - 0.4 * self.power), 1.0)
            target = -58.0 if self.y < DEEP - 130 else 0.0
            if target == 0:
                target = 0.25 * (self.y - DEEP)
        elif rising:
            target = 66.0
        else:
            self.power = max(self.power - dt / LEAK, 0.08)
            wave = CALM + 55 * math.sin(1.9 * self.clock)
            target = min(max(0.16 * (self.y - wave), -34), 40)
        speed = CRUISE + FAST * self.power
        self.speed += (speed - self.speed) * min(1.0, 2.6 * dt)
        quick = 5.2 if rising else 3.4
        self.angle += (target - self.angle) * min(1.0, quick * dt)
        turn = math.radians(self.angle)
        self.x += self.speed * math.cos(turn) * dt
        self.y -= self.speed * math.sin(turn) * dt
        self.y = min(self.y, DEEP + 30)
        if self.y < 0:
            self._leave(math.sin(turn), events)

    def _leave(self, slope: float, events: list) -> None:
        self.in_air = True
        self.leaps += 1
        self.going_up = 0.0
        self.vy = -max(self.speed * slope * 1.08, 260.0)
        height = self.vy**2 / (2 * GRAVITY)
        self.best = max(self.best, height)
        big = height > 260
        self.big_leaps += big
        self.flip = None
        self.grand = self.finale is not None and self.finale >= FINAL_DIVE
        if self.grand:
            events.append((GRAND, None))
        events.append((OUT, height))
        self._light(big)

    def _light(self, big: bool) -> None:
        """Stars along the coming leap"""
        air = -2 * self.vy / GRAVITY
        count = int(air / STAR_STEP)
        for index in range(2, count - 1):
            t = index * STAR_STEP
            y = self.vy * t + GRAVITY * t * t / 2
            x = self.x + self._air_speed * t
            middle = abs(t - air / 2) < STAR_STEP
            if not middle or not big:
                self.things.append(Thing(x, y, STAR, -0.03 * index))
        if big:
            t = air / 2
            y = self.vy * t / 2
            self.things.append(Thing(self.x + self._air_speed * t, y, HOOP))

    @property
    def _air_speed(self) -> float:
        return 250.0 + 110.0 * self.power

    def _fly(self, dt: float, up: bool, events: list) -> None:
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        self.x += self._air_speed * dt
        # Time left before the water
        left = (-self.vy + math.sqrt(max(self.vy**2 - 2 * GRAVITY * self.y, 0))) / (
            GRAVITY
        )
        if self.flip is None:
            started = self.y < -70
            allowed = not self.grand or self.vy < -300  # Side by side before the sun
            if up and started and allowed and left > FLIP + 0.2:
                self.flip = 0.0
        else:
            self.flip += dt / FLIP
            if self.flip >= 1:
                self.flip = None
                self.flips += 1
                events.append((FLIPPED, None))
        target = math.degrees(math.atan2(-self.vy, self._air_speed + 90))
        self.angle += (target - self.angle) * min(1.0, 9 * dt)
        if self.y >= 0:
            self._enter(events)

    def _enter(self, events: list) -> None:
        self.in_air = False
        self.flip = None
        self.breath = 0.0
        self.y = 0.0
        self.speed = max(0.85 * math.hypot(self.vy, self._air_speed), CRUISE)
        self.power *= 0.55
        events.append((IN, self.vy**2 / (2 * GRAVITY)))
        self.vy = 0.0
        if self.grand:
            self.landed = True

    def _move_things(self, dt: float, events: list) -> None:
        for thing in self.things:
            thing.age += dt
            if thing.done:
                thing.done += dt
                continue
            far = thing.x - self.x
            if thing.kind == RING:
                if abs(far) < 30 and abs(thing.y - self.y) < RING_REACH:
                    thing.done = 1e-6
                    self.power = min(self.power + 0.3, 1.0)
                    self.caught += 1
                    events.append((RING, thing))
                elif 0 < far < 420 and not self.in_air:  # It comes a bit closer
                    thing.y += (self.y - thing.y) * 0.8 * dt
            elif far < 10 and thing.age > 0:
                thing.done = 1e-6
                self.caught += 1
                events.append((thing.kind, thing))
        self.things = [t for t in self.things if t.done < 0.7 and t.x > self.x - 700]
        if self.next_ring < self.x + 900:
            if self.finale is None:
                y = random.uniform(430, 900)
                self.things.append(Thing(self.next_ring, y, RING))
                self.things.append(Thing(self.next_ring + 150, y + 30, RING))
            self.next_ring += random.uniform(*RING_SPACING)

    def _invite(self, events: list) -> None:
        count = len(self.friends)
        if count == NUM_FRIENDS:
            return
        ready = self.big_leaps >= LEAPS_PER_FRIEND * (count + 1)
        recent = self.friends and self.clock - self.friends[-1] < 3.5
        if (ready and not recent) or self.progress > FRIEND_PATIENCE * (count + 1):
            self.friends.append(self.clock)
            events.append((FRIEND, count))

    def _remember(self) -> None:
        beat = math.sin(self.clock * (7 + 7 * self.power))
        bend = 0.75 * beat * (0.25 if self.in_air else 1.0)
        pose = Pose(self.clock, self.y, self.angle, self.flip or 0.0, bend)
        self.history.append(pose)

    def pose(self, delay: float) -> Pose:
        """Where the dolphin was some time ago: the friends do the same thing later"""
        wanted = self.clock - delay
        for pose in reversed(self.history):
            if pose.time <= wanted:
                return pose
        return self.history[0]

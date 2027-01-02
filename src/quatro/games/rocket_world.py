"""Simulation of a space shuttle: launch pad, clouds, planets, space station. No graphics.

Lengths are in pixels of a screen of 720x1280, y goes down. The duration is fixed: using
the boost is fun, and brings more stars.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional

from quatro.engine.smoothing import SmoothFollower

WIDTH, HEIGHT = 720, 1280
START_Y = 760.0  # Of the center of the shuttle
SHUTTLE_Y, BOOST_RISE = 900.0, 50.0
MAX_X = 260.0  # From the center
SPEED, BOOST_SPEED = 225.0, 125.0  # pixels per second, the second one is added
POWER_DURATION = 2.4  # seconds with both arms up before the take-off
AUTOMATIC_DELAY = 5.0  # The engine starts alone when nothing happens
DECK_ALTITUDE = 24.0  # Of the thick clouds, multiplied by the duration
DECK_HALF = 400.0  # Half of their height
BOOSTERS_TIME, TANK_TIME = 1.2, 5.0  # seconds in space, when they are dropped
FINALE_DURATION = 10.0  # seconds
APPROACH_TIME, DOCKING_TIME = 2.8, 6.6  # seconds, since the beginning of the finale
STATION_Y, DOCKED_Y = 400.0, 672.0
COLLECT_DISTANCE, MAGNET_DISTANCE = 88.0, 165.0
STAR_STEP, LINE_GAP = 96.0, 310.0  # Between the stars of a line, between the lines
COMBO_DELAY = 1.2
STARS_PER_SECOND = 1.5  # To build the whole station

STAR, CLOUD, GULL, SATELLITE, ASTRONAUT, ASTEROID, PEBBLE, BOOSTER, TANK = (
    "star",
    "cloud",
    "gull",
    "satellite",
    "astronaut",
    "asteroid",
    "pebble",  # Small asteroid, far away
    "booster",
    "tank",
)
MOON, MARS, JUPITER, SATURN, COMET = "moon", "mars", "jupiter", "saturn", "comet"
# Other events returned by Flight.update. Meeting something: its kind
TAKE_OFF, SPACE_REACHED, BOOST, SHOWER, HINT, FINALE, DOCKED, POINT = (
    "take_off",
    "space",
    "boost",
    "shower",
    "hint",
    "finale",
    "docked",
    "point",
)
# The order of the travel: moment of the journey in space (0 to 1), kind, x, half height
LANDMARKS = (
    (0.10, MOON, 545, 235),
    (0.27, MARS, 165, 160),
    (0.43, JUPITER, 590, 320),
    (0.62, SATURN, 300, 270),
    (0.80, COMET, 560, 260),
)
CROSSING = 0.27  # Part of the journey to go through the screen
ENCOUNTERS = ((0.03, SATELLITE), (0.13, SATELLITE), (0.26, ASTRONAUT), (0.6, SATELLITE))
FIELD_START, FIELD_END = 0.35, 0.52  # Asteroids
SHOWER_START = 0.84  # Shooting stars around the comet


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Thing:
    kind: str
    x: float
    y: float
    depth: float = 1.0  # Speed relative to the shuttle: small when it is far away
    variant: int = 0
    velocity: float = 0.0  # Sideways
    angle: float = 0.0  # degrees
    spin: float = 0.0
    met: bool = False
    age: float = 0.0


@dataclass
class Landmark:
    """Planet or comet, behind everything"""

    kind: str
    x: float
    y: float
    size: float  # Half of its height


class Flight:
    def __init__(self, duration: float, points: int):
        """
        Args:
            points: parts of the space station to build with the stars
        """
        self.duration = duration
        self.points = points
        self.goal = max(points, round(STARS_PER_SECOND * (duration - 15)))
        self.time = 0.0
        self.power = 0.0  # Of the engine before the take-off
        self.waiting = 0.0
        self.flying = False
        self.boost = 0.0
        self.boosting = False
        self.unused_boost = 0.0
        self.altitude = 0.0
        self.speed = 0.0
        self.x, self.y = WIDTH / 2, START_Y
        self.velocity_x = 0.0
        self.wobble = 0.0  # Remaining time, after a bump
        self.push = 0.0  # Sideways
        self.has_boosters = self.has_tank = True
        self.things: List[Thing] = []
        self.landmarks: List[Landmark] = []
        self.collected = 0
        self.combo = 0
        self.combo_age = COMBO_DELAY
        self.idle = 0.0
        self.space_start: Optional[float] = None  # Time above the clouds
        self.in_shower = self.docked = False
        self._gifts: List[Thing] = []  # Stars given by the astronaut
        self._next_landmark = self._next_encounter = 0
        self._next_stars = 150.0
        self._next_cloud = self._next_rock = 0.0
        self._line_x = WIDTH / 2  # Of the last stars
        self._follower = SmoothFollower(0.24)
        for index in range(4):
            self.things.append(
                Thing(GULL, 60 + 62 * index, 330 + 34 * (index % 3), 0.5, index, 26)
            )

    @property
    def lit_points(self) -> int:
        """Parts of the station"""
        return min(self.points, self.points * self.collected // self.goal)

    @property
    def done(self) -> bool:
        return self.time >= self.duration

    @property
    def in_space(self) -> bool:
        return self.space_start is not None

    @property
    def finale_time(self) -> float:
        """Negative before"""
        return self.time - self.duration + FINALE_DURATION

    @property
    def finale(self) -> bool:
        return self.finale_time > 0

    @property
    def space_time(self) -> float:
        return self.time - self.space_start if self.in_space else 0.0

    @property
    def journey_duration(self) -> float:
        start = self.space_start if self.in_space else 0.0
        return self.duration - FINALE_DURATION - start

    @property
    def journey(self) -> float:
        """0 above the clouds, 1 near the station"""
        return min(self.space_time / self.journey_duration, 1.0)

    @property
    def deck_y(self) -> float:
        """Middle of the thick clouds between the sky and the space"""
        return self.altitude - DECK_ALTITUDE * self.duration - DECK_HALF

    def update(
        self, dt: float, side: float = 0.0, arms: float = 0.0, playing: bool = True
    ) -> List[str]:
        """Move everything.

        Args:
            side: from -1 (left) to 1 (right), place of the player
            arms: 0 to 1, when one arm or both arms are up
            playing: False when there is nobody
        """
        events: List[str] = []
        self.wobble = max(0.0, self.wobble - dt)
        if playing:
            in_finale = self.finale
            self.time += dt
            if self.finale and not in_finale:
                events.append(FINALE)
            if self.flying:
                self._steer(dt, side)
            else:
                self._warm_up(dt, arms, events)
        if self.flying:
            self._fly(dt, arms if playing else 0.0, events)
            if playing and not self.finale:
                self._change_stage(events)
                self._create_things()
        self._move_things(dt, playing and not self.finale, events)
        self._move_landmarks(dt)
        return events

    def _steer(self, dt: float, side: float) -> None:
        self.push *= math.exp(-3 * dt)
        reach = MAX_X * (1 - ease(self.finale_time / APPROACH_TIME))
        target = WIDTH / 2 + min(max(side, -1.0), 1.0) * reach + self.push
        x = self._follower.update(self.x, target, dt)
        self.velocity_x = (x - self.x) / dt if dt > 0 else 0.0
        self.x = x
        self.idle = 0.0 if abs(self.velocity_x) > 60 else self.idle + dt

    def _warm_up(self, dt: float, arms: float, events: List[str]) -> None:
        """The fire grows while the arms are up"""
        self.waiting = 0.0 if arms > 0 else self.waiting + dt
        if arms > 0:
            self.power += arms * dt / POWER_DURATION
        elif self.waiting > AUTOMATIC_DELAY or self.time > 2 * AUTOMATIC_DELAY:
            self.power += 0.5 * dt / POWER_DURATION
        else:
            self.power = max(0.0, self.power - 0.1 * dt)
        if self.power >= 1:
            self.power = 1.0
            self.flying = True
            events.append(TAKE_OFF)

    def _fly(self, dt: float, arms: float, events: List[str]) -> None:
        least = 0.5 if self.in_shower else 0.0
        target = 0.0 if self.finale else max(arms, least)
        delay = 0.25 if target > self.boost else 0.6
        self.boost += (target - self.boost) * min(1.0, dt / delay)
        boosting = arms > 0 and not self.finale
        if boosting and not self.boosting:
            events.append(BOOST)
        self.boosting = boosting
        self.unused_boost = 0.0 if boosting or self.finale else self.unused_boost + dt
        if self.unused_boost > 11:
            self.unused_boost = 0.0
            events.append(HINT)
        target = 60.0 if self.finale else SPEED + BOOST_SPEED * self.boost
        self.speed += (target - self.speed) * min(1.0, 1.8 * dt)
        self.altitude += self.speed * dt
        approach = (self.finale_time - APPROACH_TIME) / (DOCKING_TIME - APPROACH_TIME)
        if approach > 0:
            self.y += (DOCKED_Y - self.y) * ease(approach) ** 2 * min(1.0, 9 * dt)
            if approach >= 1:
                self.y = DOCKED_Y
                if not self.docked:
                    self.docked = True
                    events.append(DOCKED)
        else:
            y = SHUTTLE_Y - BOOST_RISE * self.boost
            self.y += (y - self.y) * min(1.0, 1.5 * dt)

    def _change_stage(self, events: List[str]) -> None:
        if not self.in_space:
            if self.deck_y > self.y:
                self.space_start = self.time
                events.append(SPACE_REACHED)
            return
        if self.has_boosters and self.space_time > BOOSTERS_TIME:
            self.has_boosters = False
            for side in (-1, 1):
                booster = Thing(BOOSTER, self.x, self.y, 0.42, side, side * 62)
                booster.spin = side * 17
                self.things.append(booster)
            events.append(BOOSTER)
        if self.has_tank and self.space_time > TANK_TIME:
            self.has_tank = False
            side = 1 if self.x < WIDTH / 2 else -1
            tank = Thing(TANK, self.x, self.y, 0.42, 0, side * 48, spin=side * 13)
            self.things.append(tank)
            events.append(TANK)
        if not self.in_shower and self.journey > SHOWER_START:
            self.in_shower = True
            events.append(SHOWER)

    # Things on the way

    def _create_things(self) -> None:
        if self.altitude > self._next_stars:
            self._next_stars = self.altitude + self._add_stars()
        if self.altitude > self._next_cloud and self.deck_y < -900:
            self._next_cloud = self.altitude + random.uniform(190, 330)
            x = random.choice((random.uniform(0, 170), random.uniform(550, 720)))
            depth = random.uniform(0.6, 1.0)
            self.things.append(Thing(CLOUD, x, -160, depth, random.randrange(3)))
        if not self.in_space:
            return
        journey = self.journey
        index = self._next_landmark
        if index < len(LANDMARKS) and journey > LANDMARKS[index][0]:
            _, kind, x, size = LANDMARKS[index]
            self.landmarks.append(Landmark(kind, x, -size, size))
            self._next_landmark += 1
        index = self._next_encounter
        if index < len(ENCOUNTERS) and journey > ENCOUNTERS[index][0]:
            self._add_encounter(ENCOUNTERS[index][1], index)
            self._next_encounter += 1
        if FIELD_START < journey < FIELD_END and self.altitude > self._next_rock:
            self._add_rocks()

    def _add_stars(self) -> float:
        """A line or a wave. Returns the distance before the following ones"""
        if self.in_shower:
            x = WIDTH / 2 + random.uniform(-230, 230)
            self.things.append(Thing(STAR, x, -60))
            return 74.0
        count = 5
        start = random.uniform(-200, 200)
        amplitude = random.choice((0, 90, 150)) * random.choice((-1, 1))
        for index in range(count):
            x = WIDTH / 2 + start + amplitude * math.sin(index * 0.75)
            x = min(max(x, 100), WIDTH - 100)
            self._line_x = x
            self.things.append(Thing(STAR, x, -60 - index * STAR_STEP))
        return count * STAR_STEP + LINE_GAP

    def _add_encounter(self, kind: str, index: int) -> None:
        direction = 1 if index % 2 else -1
        x = WIDTH / 2 - direction * 470
        if kind == ASTRONAUT:
            self.things.append(Thing(ASTRONAUT, x, 130, 0.3, 0, direction * 62))
        else:
            self.things.append(
                Thing(SATELLITE, x, 150, 0.36, index % 3 % 2, direction * 88)
            )

    def _add_rocks(self) -> None:
        """A big one, away from the stars, and small ones far away"""
        self._next_rock = self.altitude + random.uniform(260, 340)
        x = random.uniform(40, 190)
        x = x if self._line_x > WIDTH / 2 else WIDTH - x
        spin = random.choice((-1, 1)) * random.uniform(20, 45)
        variant = random.randrange(3)
        self.things.append(Thing(ASTEROID, x, -120, 0.95, variant, spin=spin))
        for _ in range(4):
            x, y = random.uniform(0, WIDTH), random.uniform(-260, -60)
            depth = random.uniform(0.35, 0.7)
            variant = random.randrange(3)
            self.things.append(Thing(PEBBLE, x, y, depth, variant, spin=-spin))

    def _move_landmarks(self, dt: float) -> None:
        for landmark in self.landmarks:
            distance = HEIGHT + 2 * landmark.size
            speed = distance / (CROSSING * self.journey_duration)
            landmark.y += speed * (0.85 + 0.35 * self.boost) * dt
            if landmark.kind == COMET:
                landmark.x -= 0.28 * speed * dt
            if self.finale:  # Makes room for the station
                landmark.y += 260 * dt
        self.landmarks = [m for m in self.landmarks if m.y < HEIGHT + m.size]

    def _move_things(self, dt: float, playing: bool, events: List[str]) -> None:
        self.combo_age += dt
        if self.combo_age > COMBO_DELAY:
            self.combo = 0
        # The stars come to somebody who does not move
        reach = MAGNET_DISTANCE + 70 * min(1.0, max(0.0, self.idle - 4) / 3)
        kept = []
        for thing in self.things:
            thing.age += dt
            thing.angle += thing.spin * dt
            thing.y += self.speed * thing.depth * dt
            thing.x += thing.velocity * dt
            if self.finale:
                thing.y += 420 * dt
            if thing.y > HEIGHT + 260 or abs(thing.x - WIDTH / 2) > 620:
                continue
            distance = math.hypot(thing.x - self.x, thing.y - self.y)
            if thing.kind == STAR and playing:
                if distance < COLLECT_DISTANCE:
                    self._take_star(events)
                    continue
                if distance < reach:
                    ratio = min(1.0, 7 * dt)
                    thing.x += (self.x - thing.x) * ratio
                    thing.y += (self.y - thing.y) * ratio
            elif playing and not thing.met:
                self._meet(thing, distance, events)
            kept.append(thing)
        self.things = kept + self._gifts
        self._gifts = []

    def _take_star(self, events: List[str]) -> None:
        before = self.lit_points
        self.collected += 1
        self.combo = self.combo + 1 if self.combo_age < COMBO_DELAY else 1
        self.combo_age = 0.0
        events.append(STAR)
        if self.lit_points > before:
            events.append(POINT)

    def _meet(self, thing: Thing, distance: float, events: List[str]) -> None:
        if thing.kind in (SATELLITE, ASTRONAUT):
            if 60 < thing.x < WIDTH - 60 and thing.y > self.y - 560:
                thing.met = True
                events.append(thing.kind)
                if thing.kind == ASTRONAUT:
                    self._gifts = [
                        Thing(STAR, thing.x + 90 * i, thing.y - 150 - 40 * (i == 0))
                        for i in (-1, 0, 1)
                    ]
        elif thing.kind == ASTEROID and distance < 118:
            thing.met = True
            direction = 1 if thing.x > self.x else -1
            thing.velocity = direction * 210
            thing.spin = direction * 120
            self.push = -direction * 120
            self.wobble = 0.8
            events.append(ASTEROID)

    def give_point(self) -> bool:
        """At the end, the missing stars are a present. False if nothing is missing"""
        if self.lit_points >= self.points:
            return False
        self.collected = math.ceil((self.lit_points + 1) * self.goal / self.points)
        return True

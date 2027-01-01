"""Simulation of a rocket going up through the sky, then in space. No graphics here.

Lengths are in pixels of a screen of 720x1280, y goes down. The duration is fixed: using
the boost is fun, and brings more stars.
"""

import math
import random
from dataclasses import dataclass
from typing import List

from quatro.engine.smoothing import SmoothFollower

WIDTH, HEIGHT = 720, 1280
ROCKET_Y, BOOST_RISE = 850.0, 130.0
START_Y = 745.0
MAX_X = 265.0  # From the center
SPEED, BOOST_SPEED = 330.0, 330.0  # pixels per second, the second one is added
POWER_DURATION = 2.4  # seconds with both arms up before the take-off
AUTOMATIC_DELAY = 5.0  # The engine starts alone when nothing happens
SPACE = 0.34  # Progress when the sky becomes dark
SHOWER_START, SHOWER_END = 0.7, 0.84  # Shooting stars everywhere
FINALE_DURATION = 6.0  # seconds: the constellation fills the sky
COLLECT_DISTANCE, MAGNET_DISTANCE = 88.0, 165.0
STAR_STEP = 105.0  # Between the stars of a line
COMBO_DELAY = 1.0
NUM_PLANETS = 6

STAR, CLOUD, PLANET, ASTEROID, ALIEN, BIRD = (
    "star",
    "cloud",
    "planet",
    "asteroid",
    "alien",
    "bird",
)
# Other events returned by Flight.update. Meeting something: its kind
TAKE_OFF, SPACE_REACHED, BOOST, SHOWER, HINT, FINALE, POINT = (
    "take_off",
    "space",
    "boost",
    "shower",
    "hint",
    "finale",
    "point",
)


@dataclass
class Thing:
    kind: str
    x: float
    y: float
    depth: float = 1.0  # Speed relative to the rocket: small when it is far away
    variant: int = 0
    velocity: float = 0.0  # Sideways
    spin: float = 0.0
    happy: float = 0.0  # Remaining time
    met: bool = False
    age: float = 0.0


class Flight:
    def __init__(self, duration: float, points: int):
        """
        Args:
            points: of the constellation to draw
        """
        self.duration = duration
        self.points = points
        self.goal = max(points, round(2.3 * duration))
        self.time = 0.0
        self.power = 0.0  # Of the engine before the take-off
        self.waiting = 0.0
        self.flying = False
        self.boost = 0.0
        self.boosting = False
        self.unused_boost = 0.0
        self.altitude = 0.0
        self.speed = 0.0
        self.x = WIDTH / 2
        self.y = START_Y
        self.velocity_x = 0.0
        self.wobble = 0.0  # Remaining time, after a bump
        self.push = 0.0  # Sideways
        self.things: List[Thing] = []
        self.collected = 0
        self.combo = 0
        self.combo_age = COMBO_DELAY
        self.idle = 0.0
        self.finale = False
        self.in_space = self.in_shower = False
        self._next_stars = 250.0
        self._next_scenery = 0.0
        self._next_planet = self._next_friend = 0.0
        self._planet = random.randrange(NUM_PLANETS)
        self._side = random.choice((-1, 1))
        self._follower = SmoothFollower(0.24)

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def lit_points(self) -> int:
        """Of the constellation"""
        return min(self.points, self.points * self.collected // self.goal)

    @property
    def done(self) -> bool:
        return self.time >= self.duration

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
            self.time += dt
            self._steer(dt, side)
            if not self.flying:
                self._warm_up(dt, arms, events)
        if self.flying:
            self._fly(dt, arms if playing else 0.0, events)
            if playing and not self.finale:
                self._create_things()
            self._move_things(dt, playing and not self.finale, events)
        return events

    def _steer(self, dt: float, side: float) -> None:
        reach = MAX_X if self.flying else 60.0
        self.push *= math.exp(-3 * dt)
        target = WIDTH / 2 + min(max(side, -1.0), 1.0) * reach + self.push
        if self.finale:
            target = WIDTH / 2 + 0.2 * (target - WIDTH / 2)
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
        least = 0.55 if self.in_shower else 0.0
        target = 0.0 if self.finale else max(arms, least)
        delay = 0.25 if target > self.boost else 0.6
        self.boost += (target - self.boost) * min(1.0, dt / delay)
        boosting = arms > 0 and not self.finale
        if boosting and not self.boosting:
            events.append(BOOST)
        self.boosting = boosting
        self.unused_boost = 0.0 if boosting else self.unused_boost + dt
        if self.unused_boost > 11:
            self.unused_boost = 0.0
            events.append(HINT)
        target = SPEED + BOOST_SPEED * self.boost
        if self.finale:
            target = 110.0
        self.speed += (target - self.speed) * min(1.0, 1.8 * dt)
        self.altitude += self.speed * dt
        y = ROCKET_Y - BOOST_RISE * self.boost + (190 if self.finale else 0)
        self.y += (y - self.y) * min(1.0, 2.2 * dt)
        self._change_stage(events)

    def _change_stage(self, events: List[str]) -> None:
        progress = self.progress
        if not self.in_space and progress > SPACE:
            self.in_space = True
            events.append(SPACE_REACHED)
        shower = SHOWER_START < progress < SHOWER_END
        if shower and not self.in_shower:
            events.append(SHOWER)
        self.in_shower = shower
        if not self.finale and self.time > self.duration - FINALE_DURATION:
            self.finale = True
            events.append(FINALE)

    # Things on the way

    def _create_things(self) -> None:
        if self.altitude > self._next_stars:
            self._next_stars = self.altitude + self._add_stars()
        if self.altitude > self._next_scenery and not self.in_space:
            self._next_scenery = self.altitude + random.uniform(250, 420)
            x = random.choice((random.uniform(0, 190), random.uniform(530, 720)))
            depth = random.uniform(0.65, 1.0)
            cloud = Thing(CLOUD, x, -160, depth, random.randrange(3))
            self.things.append(cloud)
        if self.in_shower:
            return
        if self.in_space and self.altitude > self._next_planet:
            self._next_planet = self.altitude + random.uniform(1250, 1500)
            self._planet += 1
            self._side = -self._side
            x = WIDTH / 2 + self._side * random.uniform(215, 265)
            variant = self._planet % NUM_PLANETS
            self.things.append(Thing(PLANET, x, -200, 0.62, variant))
        if self.altitude > self._next_friend and self.altitude > 1500:
            self._next_friend = self.altitude + random.uniform(1500, 2000)
            self._add_friend()

    def _add_stars(self) -> float:
        """A line, a wave or a heart... Returns the distance before the following ones"""
        if self.in_shower:
            x = WIDTH / 2 + random.uniform(-250, 250)
            self.things.append(Thing(STAR, x, -60, 1.0, random.randrange(4)))
            return 62.0
        count = 5
        start = random.uniform(-200, 200)
        amplitude = random.choice((0, 90, 150)) * random.choice((-1, 1))
        for index in range(count):
            x = WIDTH / 2 + start + amplitude * math.sin(index * 0.75)
            x = min(max(x, 100), WIDTH - 100)
            star = Thing(STAR, x, -60 - index * STAR_STEP, 1.0, index % 4)
            self.things.append(star)
        return count * STAR_STEP + 480

    def _add_friend(self) -> None:
        direction = random.choice((-1, 1))
        x = WIDTH / 2 - direction * 460
        if not self.in_space:
            self.things.append(Thing(BIRD, x, 120, 0.35, 0, direction * 150))
        elif random.random() < 0.5:
            self.things.append(Thing(ALIEN, x, 130, 0.45, 0, direction * 120))
        else:
            x = WIDTH / 2 + random.uniform(-190, 190)
            asteroid = Thing(
                ASTEROID, x, -120, 0.9, random.randrange(2), direction * 14
            )
            asteroid.spin = direction * 40
            self.things.append(asteroid)

    def _move_things(self, dt: float, playing: bool, events: List[str]) -> None:
        self.combo_age += dt
        if self.combo_age > COMBO_DELAY:
            self.combo = 0
        # The stars come to somebody who does not move
        reach = MAGNET_DISTANCE + 70 * min(1.0, max(0.0, self.idle - 4) / 3)
        kept = []
        for thing in self.things:
            thing.age += dt
            thing.happy = max(0.0, thing.happy - dt)
            thing.y += self.speed * thing.depth * dt
            thing.x += thing.velocity * dt
            if self.finale:  # Makes room for the constellation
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
            elif playing:
                self._meet(thing, distance, events)
            kept.append(thing)
        self.things = kept + self._gifts
        self._gifts = []

    _gifts: List[Thing] = []  # Stars given by the aliens

    def _take_star(self, events: List[str]) -> None:
        before = self.lit_points
        self.collected += 1
        self.combo = self.combo + 1 if self.combo_age < COMBO_DELAY else 1
        self.combo_age = 0.0
        events.append(STAR)
        if self.lit_points > before:
            events.append(POINT)

    def _meet(self, thing: Thing, distance: float, events: List[str]) -> None:
        if thing.kind == PLANET and abs(thing.y - self.y) < 420:
            thing.happy = 0.5
            if not thing.met:
                thing.met = True
                events.append(PLANET)
        elif thing.met:
            return
        elif thing.kind in (ALIEN, BIRD) and abs(thing.y - self.y) < 480:
            if 0 < thing.x < WIDTH:
                thing.met = True
                thing.happy = 3.0
                events.append(thing.kind)
                self._gifts = [
                    Thing(STAR, thing.x + 70 * i, thing.y - 40 * (i % 2), 0.8, i % 4)
                    for i in (-1, 0, 1)
                ]
        elif thing.kind == ASTEROID and distance < 125:
            thing.met = True
            thing.happy = 2.0
            direction = 1 if thing.x > self.x else -1
            thing.velocity = direction * 260
            thing.spin = direction * 260
            self.push = -direction * 150
            self.wobble = 1.0
            events.append(ASTEROID)

    def give_point(self) -> bool:
        """At the end, the missing stars are a present. False if nothing is missing"""
        if self.lit_points >= self.points:
            return False
        self.collected = math.ceil((self.lit_points + 1) * self.goal / self.points)
        return True

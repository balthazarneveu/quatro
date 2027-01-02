"""Simulation of the snowflakes sliced with both hands. No graphics here.

The screen is 1280 units high. y goes down, like on the screen. Nothing can be lost: each
slice makes the ice palace grow, and the flakes landing on the lake help a little.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.games.fruit_world import distance_to_segment

WIDTH, HEIGHT = 720.0, 1280.0
LAKE_Y = 1130.0  # Where the flakes land

FLAKE, CRYSTAL, BUBBLE, STAR, SMALL = "flake", "crystal", "bubble", "star", "small"
NUM_DESIGNS = 5  # Of the flakes
RADIUS = {FLAKE: 78.0, CRYSTAL: 66.0, BUBBLE: 64.0, STAR: 104.0, SMALL: 44.0}
GROWTH = {FLAKE: 1.0, CRYSTAL: 1.0, BUBBLE: 1.0, STAR: 2.0, SMALL: 0.3}
LANDING_HELP = 0.4  # Growth of the palace when nobody has sliced the flake

BLADE_RADIUS = 34.0  # Forgiving: no need to touch the flake
MIN_BLADE_SPEED = 150.0  # units / s. A hand which rests does not slice
SLICES_PER_SECOND = 0.8  # Needed to complete the palace
FALL_SPEED = (128.0, 165.0)
STAR_TIMES = (0.27, 0.64)  # Relative to the duration
SLOW_DURATION, SLOW_PACE = 1.3, 0.22
STORM_DURATION = 6.0
STORM_INTERVAL = 0.14
FINALE_DURATION = 6.5  # The sky and the lake become empty, then something wonderful

# Events
SLICE, LAND, STORM, FINALE = "slice", "land", "storm", "finale"


@dataclass
class Event:
    name: str
    item: Optional["Item"] = None
    angle: float = 0.0  # Of the blade, in degrees, counterclockwise on the screen
    player: int = 0


class Item:
    def __init__(self, kind: str, x: float, y: float, vx=0.0, vy=0.0, design=0):
        self.kind, self.design = kind, design
        self.center, self.y = x, y
        self.vx, self.vy = vx, vy
        self.age = 0.0
        self.sway = random.uniform(12, 30) if kind != SMALL else 6.0
        self.phase = random.uniform(0, 6.28)
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(14, 34) * random.choice((-1, 1))
        self.radius = RADIUS[kind]

    @property
    def x(self) -> float:
        return self.center + self.sway * math.sin(1.1 * self.age + self.phase)

    def update(self, dt: float) -> None:
        self.age += dt
        self.center += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt


class SnowWorld:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0  # Since the beginning, when the player is there
        self.items: List[Item] = []
        self.sliced = 0
        self.growth = 0.0  # Of the palace, from 0 to 1
        self.slow = self.storm = 0.0  # Remaining time
        self.wind = 1  # Direction of the storm
        self.next_item = 0.3
        self.stars = [ratio * duration for ratio in STAR_TIMES]
        self.lane = 0
        self.goal = SLICES_PER_SECOND * (duration - FINALE_DURATION)
        self.num_players = 1

    @property
    def pace(self) -> float:
        """Speed of the time: everything is slow just after a special flake"""
        return SLOW_PACE if self.slow > 0 else 1.0

    @property
    def finale(self) -> float:
        """From 0 to 1, at the end"""
        start = self.duration - FINALE_DURATION
        return min(max((self.time - start) / FINALE_DURATION, 0.0), 1.0)

    @property
    def finished(self) -> bool:
        return self.time >= self.duration

    def update(
        self, dt: float, blades: Sequence[Tuple] = (), playing: bool = True
    ) -> List[Event]:
        """
        Args:
            blades: (start, end, index of the player) of the move of each hand
            playing: False when nobody is there: nothing new comes
        """
        if dt <= 0:
            return []
        events = []
        pace = self.pace
        self.slow = max(0.0, self.slow - dt)
        for item in self.items:
            item.update(dt * pace)
        for item in list(self.items):
            if item.kind != SMALL and item.vy > 0 and item.y > LAKE_Y:
                self._grow(LANDING_HELP * GROWTH[item.kind])
                events.append(Event(LAND, item))
                self.items.remove(item)
            elif item.y > HEIGHT + 80 or item.y < -160 or self._is_gone(item):
                self.items.remove(item)
        if not playing:
            return events
        before = self.finale
        self.time += dt
        if self.finale > 0:
            if before == 0:
                events.append(Event(FINALE))
            self.growth += (1.0 - self.growth) * min(1.0, 1.6 * dt)
        elif self.slow == 0:
            self._throw(dt)
        return events + self._slice(dt, blades)

    @staticmethod
    def _is_gone(item: Item) -> bool:
        return (item.x < -90 and item.vx <= 0) or (item.x > WIDTH + 90 and item.vx >= 0)

    def _throw(self, dt: float) -> None:
        self.next_item -= dt
        if self.storm > 0:
            self.storm = max(0.0, self.storm - dt)
            if self.next_item <= 0:
                self.next_item = STORM_INTERVAL
                self._add_small()
            return
        if self.next_item > 0:
            return
        if self.stars and self.time > self.stars[0]:
            self.stars.pop(0)
            x = WIDTH * random.uniform(0.35, 0.65)
            self.items.append(Item(STAR, x, -120, 0, 150))
            self.next_item = 1.6
            return
        kind = random.choices((FLAKE, CRYSTAL, BUBBLE), (0.62, 0.2, 0.18))[0]
        # From one side to the other one: both hands are useful
        self.lane = (self.lane + random.choice((2, 3))) % 5
        x = WIDTH * (0.14 + 0.18 * self.lane + random.uniform(-0.04, 0.04))
        design = random.randrange(NUM_DESIGNS)
        if kind == BUBBLE:  # Rises from the lake
            self.items.append(Item(kind, x, HEIGHT + 70, 0, -random.uniform(105, 130)))
        else:
            speed = random.uniform(*FALL_SPEED)
            self.items.append(Item(kind, x, -90, 0, speed, design))
        rhythm = 1.05 - 0.3 * self.time / self.duration
        if self.num_players > 1:
            rhythm *= 0.65
        self.next_item = rhythm * random.uniform(0.75, 1.25)

    def _add_small(self) -> None:
        """Blown by the wind"""
        vx, vy = self.wind * random.uniform(190, 290), random.uniform(170, 260)
        x = WIDTH * random.uniform(-0.55, 0.85)
        x = x if self.wind > 0 else WIDTH - x
        design = random.randrange(NUM_DESIGNS)
        self.items.append(Item(SMALL, x, -60, vx, vy, design))

    def _grow(self, slices: float) -> None:
        self.growth = min(1.0, self.growth + slices / self.goal)

    def _slice(self, dt: float, blades) -> List[Event]:
        events = []
        for start, end, player in blades:
            move = pygame.Vector2(end) - pygame.Vector2(start)
            if move.length() / dt < MIN_BLADE_SPEED:
                continue
            angle = math.degrees(math.atan2(-move.y, move.x))
            for item in list(self.items):
                distance = distance_to_segment((item.x, item.y), start, end)
                if distance > item.radius + BLADE_RADIUS or item.y < -20:
                    continue
                self.items.remove(item)
                self.sliced += 1
                self._grow(GROWTH[item.kind])
                events.append(Event(SLICE, item, angle, player))
                if item.kind == STAR:
                    self.slow, self.storm = SLOW_DURATION, STORM_DURATION
                    self.wind = random.choice((-1, 1))
                    self.next_item = 0.0
                    events.append(Event(STORM, item))
        return events

"""Simulation of the butterfly: flap the arms to go up, glide down gently.

Lengths are in pixels of a 720x1280 screen, y goes down.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

WIDTH, HEIGHT = 720, 1280
PLAYER_X = 260  # On the screen
START_Y = 620.0
SPEED = 190.0  # Of the travel, per second
FINAL_SPEED = 120.0  # Once the game is over
TOP, FLOOR = 190.0, 1040.0
SOFT_TOP = 170.0  # The lift decreases over this height
SINK, GLIDE_SINK = 165.0, 75.0  # Speed when the arms do not move, then wide open
LIFT = 600.0  # With a full energy
IMPULSE = 130.0  # For each flap
REACTION = 0.28  # seconds
BOUNCE = 260.0
MAGNETISM = 55.0  # Maximum speed towards the trail of pollen
IDLE_ENERGY, IDLE_DELAY = 0.1, 4.0
BREEZE = 250.0  # Helps when the player does nothing
LEARNING, LEARNING_HEIGHT = 7.0, 740.0  # Stays above the picture of the gesture
BREEZE_DURATION, BREEZE_HEIGHT = 1.6, 560.0

GARDEN, SKY, MEADOW = "garden", "sky", "meadow"
SKY_START, MEADOW_START = 0.34, 0.68  # Relative to the duration
WOW_START = 0.84
KINDS = ("gerbera", "sunflower", "poppy", "daisy", "star", "dahlia")
FLOWER_GAP = 520.0
WOW_GAP = 235.0
FIRST_FLOWER = 760.0
LOW, HIGH = (800.0, 920.0), (350.0, 560.0)  # Heights of the flowers
MARGIN = 420.0  # Things are created out of the screen
FLOWER_REACH_X, FLOWER_REACH_Y = 120.0, 190.0
POLLEN_REACH = 125.0
POLLEN_GAP = 74.0
PETALS = 10  # Progress: one petal for each new flower, all of them at the end

BLOOM, POLLEN, BOUNCED, BREEZED, WOW, HELPED = (
    "bloom",
    "pollen",
    "bounced",
    "breezed",
    "wow",
    "helped",
)


@dataclass
class Flower:
    x: float  # Along the travel
    y: float
    kind: str
    place: str
    age: Optional[float] = None  # Since it's open

    @property
    def open(self) -> bool:
        return self.age is not None


@dataclass
class Pollen:
    x: float
    y: float
    row: int  # Place in the trail


@dataclass
class Event:
    name: str
    x: float = 0.0  # On the screen
    y: float = 0.0
    kind: str = ""
    row: int = 0


def find_place(progress: float) -> str:
    if progress < SKY_START:
        return GARDEN
    return SKY if progress < MEADOW_START else MEADOW


class ButterflyWorld:
    def __init__(self, duration: float, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.duration = duration
        self.distance = 0.0
        self.speed = 0.0
        self.y, self.vy = START_Y, 0.0
        self.time = 0.0
        self.play_time = 0.0
        self.idle = 0.0  # Time without any move
        self.breeze = 0.0  # Remaining time
        self.flowers: List[Flower] = []
        self.pollen: List[Pollen] = []
        self.blooms = self.passed = 0
        self.missed = 0  # In a row
        self.streak = 0  # Of pollen
        self.wow = False
        self.events: List[Event] = []
        self._previous = (PLAYER_X + 150.0, START_Y)  # End of the trail of pollen
        self._high = False
        self._next_x = FIRST_FLOWER
        self._extend()

    @property
    def progress(self) -> float:
        return min(self.play_time / self.duration, 1.0)

    @property
    def place(self) -> str:
        return find_place(self.progress)

    @property
    def petals(self) -> int:
        if self.wow:
            return PETALS
        expected = 0.72 * WOW_START * self.duration * SPEED / FLOWER_GAP
        return min(int(PETALS * self.blooms / expected), PETALS - 1)

    def to_screen(self, x: float) -> float:
        return x - self.distance

    # ------------------------------------------------------------- the travel

    def _extend(self) -> None:
        while self._next_x < self.distance + WIDTH + MARGIN:
            self._add_flower()

    def _add_flower(self) -> None:
        x = self._next_x
        arrival = self.play_time + (x - PLAYER_X - self.distance) / SPEED
        progress = arrival / self.duration
        place = find_place(progress)
        self._high = not self._high
        y = self.rng.uniform(*(HIGH if self._high else LOW))
        if self.missed >= 2:  # Closer to the player
            y = min(max(self.y + self.rng.uniform(-60, 60), HIGH[0]), LOW[1])
        wonderful = progress > WOW_START
        kind = KINDS[int(x / 100) % len(KINDS)]
        if self.flowers and self.flowers[-1].kind == kind:
            kind = KINDS[(KINDS.index(kind) + 1) % len(KINDS)]
        self.flowers.append(Flower(x, y, kind, place))
        if not wonderful or self._high:
            self._add_pollen(self._previous, (x, y))
            self._previous = x, y
        self._next_x += WOW_GAP if wonderful else FLOWER_GAP

    def _add_pollen(self, start: Tuple[float, float], end: Tuple[float, float]):
        count = int((end[0] - start[0] - 150) / POLLEN_GAP)
        for row in range(count):
            x = start[0] + 110 + row * POLLEN_GAP
            ratio = (x - start[0]) / (end[0] - start[0])
            if end[1] < start[1]:
                ratio = ratio * ratio * (3 - 2 * ratio)
            # Gliding: flat at the beginning
            else:
                ratio **= 1.5
            y = start[1] + (end[1] - start[1]) * ratio
            self.pollen.append(Pollen(x, y, row))

    def find_target(self) -> Optional[float]:
        """Height of the next interesting thing"""
        x = self.distance + PLAYER_X
        things = [p for p in self.pollen if x < p.x < x + 260]
        things += [f for f in self.flowers if not f.open and x < f.x < x + 260]
        return min(things, key=lambda thing: thing.x).y if things else None

    # --------------------------------------------------------------- the game

    def update(
        self,
        dt: float,
        playing: bool,
        energy: float = 0.0,
        flapped: bool = False,
        wide: bool = False,
        over: bool = False,
    ) -> None:
        self.events = []
        self.time += dt
        speed = SPEED if playing else FINAL_SPEED if over else 0.0
        self.speed += (speed - self.speed) * min(1.0, 2.5 * dt)
        self.distance += self.speed * dt
        if playing:
            self.play_time += dt
            self._fly(dt, energy, flapped, wide)
            self._touch(dt)
        else:  # Hovers
            height = 0.5 * HEIGHT if over else START_Y
            self.vy = (height + 26 * math.sin(2 * self.time) - self.y) * 1.5
            self.y += self.vy * dt
        if not self.wow and self.progress >= WOW_START:
            self.wow = True
            self.events.append(Event(WOW, PLAYER_X, self.y))
        for flower in self.flowers:
            if flower.open:
                flower.age += dt
            elif self.wow and self.to_screen(flower.x) < WIDTH - 170:
                self._open(flower, HELPED)
        self._extend()
        left = self.distance - 200
        self.flowers = [f for f in self.flowers if f.x > left]
        self.pollen = [p for p in self.pollen if p.x > left]

    def _fly(self, dt: float, energy: float, flapped: bool, wide: bool) -> None:
        self.idle = 0.0 if energy > IDLE_ENERGY else self.idle + dt
        sink = GLIDE_SINK if wide and energy < 0.35 else SINK
        room = min(max((self.y - TOP) / SOFT_TOP, 0.0), 1.0)
        target = sink - LIFT * min(energy, 1.0) * room
        if flapped:
            self.vy -= IMPULSE * room
        height = self.find_target()
        if height is not None and abs(height - self.y) < 320:
            pull = (height - self.y) * 0.6
            target += min(max(pull, -MAGNETISM), MAGNETISM)
        if self.idle > IDLE_DELAY and self.y > 0.5 * (BREEZE_HEIGHT + FLOOR):
            self.idle = 0.0
            self.breeze = BREEZE_DURATION
            self.events.append(Event(BREEZED, PLAYER_X, self.y))
        if self.breeze > 0 and self.y > BREEZE_HEIGHT:
            target = min(target, -BREEZE)
        self.breeze = max(0.0, self.breeze - dt)
        if self.play_time < LEARNING and self.y > LEARNING_HEIGHT:
            target = min(target, LEARNING_HEIGHT - self.y)
        self.vy += (target - self.vy) * min(1.0, dt / REACTION)
        self.y += self.vy * dt
        if self.y < TOP:
            self.y, self.vy = TOP, max(self.vy, 0.0)
        elif self.y > FLOOR:
            self.y, self.vy = FLOOR, -BOUNCE
            self.events.append(Event(BOUNCED, PLAYER_X, FLOOR))

    def _touch(self, dt: float) -> None:
        x = self.distance + PLAYER_X
        for flower in self.flowers:
            if flower.open:
                continue
            if abs(flower.x - x) < FLOWER_REACH_X:
                if abs(flower.y - self.y) < FLOWER_REACH_Y:
                    self.missed = 0
                    self._open(flower, BLOOM)
            elif flower.x < x - FLOWER_REACH_X:
                self.missed += 1
                self._open(flower, HELPED)  # By the small butterflies behind
        for grain in self.pollen:
            distance = math.hypot(grain.x - x, grain.y - self.y)
            if distance < POLLEN_REACH:
                self.streak = self.streak + 1 if grain.row else 0
                position = self.to_screen(grain.x), grain.y
                self.events.append(Event(POLLEN, *position, row=self.streak))
                grain.x = -math.inf
        self.pollen = [grain for grain in self.pollen if grain.x > 0]

    def _open(self, flower: Flower, name: str) -> None:
        flower.age = 0.0
        self.passed += 1
        if name == BLOOM or self.wow:
            self.blooms += 1
        position = self.to_screen(flower.x), flower.y
        self.events.append(Event(name, *position, kind=flower.kind))

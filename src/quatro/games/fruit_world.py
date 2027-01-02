"""Simulation of the fruit slicing game. No graphics here.

The screen is 1280 units high. y goes down, like on the screen.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import pygame

HEIGHT = 1280.0
GRAVITY = 620.0  # Low: the fruits float for a while
DURATION = 90.0
GOAL = 70  # Points to fill the glass
DUO_GOAL = 2.0  # Two players have to slice more fruits...
DUO_RHYTHM = 0.62  # ...which are thrown faster
TEAM_BONUS = 1  # Combo made by both players

RADIUS = {
    "watermelon": 92.0,
    "pineapple": 78.0,
    "orange": 70.0,
    "apple": 70.0,
    "lemon": 66.0,
    "plum": 62.0,
    "kiwi": 62.0,
    "strawberry": 62.0,
}
GOLDEN, BOMB = "golden", "bomb"
FRUITS = tuple(RADIUS)
RADIUS = {**RADIUS, GOLDEN: 72.0, BOMB: 62.0}

BLADE_RADIUS = 30.0  # Forgiving: no need to touch the fruit
BOMB_MARGIN = -18.0  # The bomb has to be really touched
MIN_BLADE_SPEED = 220.0  # units / s. A hand which does not move does not slice
COMBO_DELAY = 0.45  # seconds between two fruits
MIN_COMBO = 3
GOLDEN_POINTS = 3
BOMB_POINTS = 4  # Lost
FRENZY_DURATION = 5.0
FRENZY_TIMES = (28.0, 60.0)  # When the golden fruit is thrown
BOMBS_START = 20.0
# The bombs cross the top of the screen: never near the hands of a player who rests
BOMB_Y = (0.36, 0.43)  # Start and end, relative to the height
BOMB_CROSSING = 2.1  # seconds
BOMB_BLADE_SPEED = 480.0  # Only a real slice makes it explode

# Events
SLICE, COMBO, EXPLOSION, FRENZY, START, WON, TIME_OUT = (
    "slice",
    "combo",
    "explosion",
    "frenzy",
    "start",
    "won",
    "time_out",
)


@dataclass
class Event:
    name: str
    x: float = 0.0
    y: float = 0.0
    kind: str = ""
    angle: float = 0.0  # Of the blade, in degrees, counterclockwise on the screen
    value: int = 0  # Points
    velocity: Tuple[float, float] = (0.0, 0.0)
    team: bool = False  # Combo made by both players


class Fruit:
    def __init__(self, kind, x, y, vx=0.0, vy=0.0, floating=False):
        self.kind = kind
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.angle = random.uniform(-25, 25)
        self.spin = random.uniform(50, 120) * random.choice((-1, 1))
        self.floating = floating  # Waiting for the player
        if floating:
            self.angle = self.spin = 0.0
        elif kind == BOMB:  # Its face stays visible
            self.angle, self.spin = -self.spin / 8, self.spin / 8

    def update(self, dt: float) -> None:
        self.angle += self.spin * dt
        if not self.floating:
            self.x += self.vx * dt
            self.y += self.vy * dt + GRAVITY * dt**2 / 2
            self.vy += GRAVITY * dt


def distance_to_segment(point, start, end) -> float:
    point, start, end = (pygame.Vector2(p) for p in (point, start, end))
    direction = end - start
    length = direction.length_squared()
    ratio = (point - start).dot(direction) / length if length else 0.0
    return point.distance_to(start + direction * min(max(ratio, 0.0), 1.0))


class FruitWorld:
    def __init__(self, width: float = 720.0):
        self.width = width
        self.started = False
        # Slice it to start: shows how to play
        self.fruits: List[Fruit] = [
            Fruit("watermelon", width / 2, 0.52 * HEIGHT, floating=True)
        ]
        self.queue: List[list] = []  # [delay, kind, x]
        self.time = 0.0
        self.goal = GOAL
        self.num_players = 1
        self.contributions = [0, 0]  # Fruits sliced by each player
        self.points = 0
        self.sliced = 0
        self.best_combo = 0
        self.frenzy = 0.0  # Remaining time
        self.won = self.lost = False
        self.next_wave = 0.8
        self.goldens = list(FRENZY_TIMES)
        self.combo: List[Tuple[float, float, int]] = []  # Fruits: x, y, player
        self.combo_age = 0.0
        self.last_kind: Optional[str] = None

    @property
    def over(self) -> bool:
        return self.won or self.lost

    @property
    def time_left(self) -> float:
        return max(0.0, DURATION - self.time)

    def set_num_players(self, count: int) -> None:
        """They play together. Only the remaining part of the glass changes"""
        if count == self.num_players or self.over:
            return
        ratio = DUO_GOAL if count > 1 else 1 / DUO_GOAL
        remaining = max(1, round((self.goal - self.points) * ratio))
        self.goal = self.points + remaining
        self.num_players = count

    def update(
        self, dt: float, blades: Sequence[Tuple] = (), playing: bool = True
    ) -> List[Event]:
        """Move everything.

        Args:
            blades: (start, end, index of the player) of the move of each hand since
                the last update
            playing: False when the hands can't be seen: time stops, no more fruits
        """
        if dt <= 0:
            return []
        for fruit in self.fruits:
            fruit.update(dt)
        self.fruits = [f for f in self.fruits if f.vy < 0 or f.y < HEIGHT + 130]
        if self.over:
            return []
        if self.started and playing:
            self.time += dt
            self.frenzy = max(0.0, self.frenzy - dt)
            self._throw(dt)
        events = self._slice(dt, blades)
        self.combo_age += dt
        if self.combo and self.combo_age > COMBO_DELAY:
            events += self._finish_combo()
        if self.points >= self.goal:
            self.won = True
            events.append(Event(WON))
        elif self.time >= DURATION:
            self.lost = True
            events.append(Event(TIME_OUT))
        return events

    def _throw(self, dt: float) -> None:
        for item in self.queue:
            item[0] -= dt
        for _, kind, x in [item for item in self.queue if item[0] <= 0]:
            self._add(kind, x)
        self.queue = [item for item in self.queue if item[0] > 0]
        self.next_wave -= dt
        if self.next_wave > 0:
            return
        if self.frenzy > 0:
            self.queue.append([0.0, self._choose(), self._lanes(1)[0]])
            self.next_wave = 0.33 * self._rhythm
            return
        progress = self.time / DURATION
        most = 2 + int(progress * 3)  # 2, 3, then 4 fruits
        count = random.randint(max(1, most - 2), most)
        count += self.num_players > 1 and self.time > 10
        kinds = [self._choose() for _ in range(count)]
        if self.goldens and self.time > self.goldens[0]:
            self.goldens.pop(0)
            kinds = [GOLDEN]
        elif self.time > BOMBS_START and random.random() < 0.3:
            kinds.append(BOMB)
        delay = 0.0
        for kind, x in zip(kinds, self._lanes(len(kinds))):
            self.queue.append([delay, kind, x])
            delay += random.choice((0.0, 0.15, 0.3))
        pause = random.uniform(1.5, 2.0) - 0.3 * progress
        self.next_wave = delay + pause * self._rhythm

    @property
    def _rhythm(self) -> float:
        return DUO_RHYTHM if self.num_players > 1 else 1.0

    def _choose(self) -> str:
        """Never the same fruit twice in a row"""
        self.last_kind = random.choice([k for k in FRUITS if k != self.last_kind])
        return self.last_kind

    def _lanes(self, count: int) -> List[float]:
        """Spread on the width of the screen, so that the fruits are not hidden"""
        step = 0.72 * self.width / count
        lanes = [
            0.14 * self.width + (index + random.uniform(0.25, 0.75)) * step
            for index in range(count)
        ]
        random.shuffle(lanes)
        return lanes

    def _add_bomb(self) -> None:
        """From one side to the other one"""
        side = random.choice((-1, 1))
        margin = RADIUS[BOMB] + 20
        x = self.width / 2 - side * (self.width / 2 + margin)
        vx = side * (self.width + 2 * margin) / BOMB_CROSSING
        y = random.uniform(*BOMB_Y) * HEIGHT
        self.fruits.append(Fruit(BOMB, x, y, vx, -GRAVITY * BOMB_CROSSING / 2))

    def _add(self, kind: str, x: float) -> None:
        if kind == BOMB:
            return self._add_bomb()
        start = HEIGHT + 100
        top = random.uniform(0.25, 0.44) * HEIGHT
        speed = math.sqrt(2 * GRAVITY * (start - top))
        # Lands on the other side of the screen, not too far from its border
        landing = self.width * random.uniform(0.25, 0.75)
        vx = 0.6 * (landing - x) / (2 * speed / GRAVITY)
        self.fruits.append(Fruit(kind, x, start, vx, -speed))

    def _slice(self, dt: float, blades) -> List[Event]:
        events = []
        for start, end, player in blades:
            move = pygame.Vector2(end) - pygame.Vector2(start)
            speed = move.length() / dt
            if speed < MIN_BLADE_SPEED:
                continue
            angle = math.degrees(math.atan2(-move.y, move.x))
            for fruit in list(self.fruits):
                if fruit.kind == BOMB and speed < BOMB_BLADE_SPEED:
                    continue
                margin = BOMB_MARGIN if fruit.kind == BOMB else BLADE_RADIUS
                distance = distance_to_segment((fruit.x, fruit.y), start, end)
                if distance < RADIUS[fruit.kind] + margin:
                    self.fruits.remove(fruit)
                    events += self._touch(fruit, angle, player)
        return events

    def _touch(self, fruit: Fruit, angle: float, player: int) -> List[Event]:
        def event(name, value=0):
            velocity = fruit.vx, fruit.vy
            return Event(name, fruit.x, fruit.y, fruit.kind, angle, value, velocity)

        if fruit.kind == BOMB:
            lost = min(BOMB_POINTS, self.points)
            self.points -= lost
            self.combo = []
            return [event(EXPLOSION, -lost)]
        if not self.started:
            self.started = True
            return [event(SLICE), event(START)]
        points = GOLDEN_POINTS if fruit.kind == GOLDEN else 1
        self.points += points
        self.sliced += 1
        self.contributions[player] += 1
        self.combo.append((fruit.x, fruit.y, player))
        self.combo_age = 0.0
        events = [event(SLICE, points)]
        if fruit.kind == GOLDEN:
            self.frenzy = FRENZY_DURATION
            self.next_wave = 0.5
            self.queue = []
            self.fruits = [f for f in self.fruits if f.kind != BOMB]
            events.append(event(FRENZY))
        return events

    def _finish_combo(self) -> List[Event]:
        count = len(self.combo)
        x, y, _ = (sum(values) / count for values in zip(*self.combo))
        team = len({player for _, _, player in self.combo}) > 1
        self.combo = []
        if count < MIN_COMBO:
            return []
        self.best_combo = max(self.best_combo, count)
        bonus = min(count - 1, 4) + TEAM_BONUS * team
        self.points += bonus
        return [Event(COMBO, x, y, str(count), value=bonus, team=team)]

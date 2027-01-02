"""Simulation of the pizzeria: each step of the recipe has its own gesture.

Everything is in pixels of a screen of 720 x 1280. The altitude goes up.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Set, Tuple

import pygame

Vector = pygame.Vector2

WIDTH = 720.0
CENTER = Vector(360, 972)  # Of the pizza on the counter
SQUASH = 0.62  # The counter is seen from above, but not completely
RADIUS, GIANT_RADIUS = 210.0, 330.0
DOUGH_RADIUS = 78.0  # At the beginning
HOLD_Y = 700.0  # Where the dough turns
OVEN = Vector(360, 612)  # Its mouth

ORDER, DOUGH, FLY, SAUCE, TOPPINGS, CHEESE, OVEN_STEP, SHARE, PARTY = (
    "order",
    "dough",
    "fly",
    "sauce",
    "toppings",
    "cheese",
    "oven",
    "share",
    "party",
)
RECIPE = (ORDER, DOUGH, FLY, SAUCE, TOPPINGS, CHEESE, OVEN_STEP, SHARE)
# The moon gives its cheese, and the way back is so fast that the dough is cooked
GIANT_RECIPE = (ORDER, DOUGH, FLY, SAUCE, TOPPINGS, SHARE, PARTY)
# Events
STEP, TOSS, MOON, LAND, SPLASH, THROW, CATCH, PLACE, FLAKE, FIRE, BAKED, SERVE, EAT = (
    "step",
    "toss",
    "moon",
    "land",
    "splash",
    "throw",
    "catch",
    "place",
    "flake",
    "fire",
    "baked",
    "serve",
    "eat",
)

TASTY = ("tomato", "mushroom", "basil", "olive", "pepper")
ODD = ("banana", "fish", "donut", "strawberry", "duck", "sock")
GUESTS = (("bear", "bunny"), ("fox", "frog"), ("mouse", "owl"))
CROWD = ("bear", "bunny", "fox", "frog", "mouse")

PATIENCE = 4.0  # seconds before the help
ORDER_TIME = 1.8
SPIN_TIME = 2.6  # To stretch the dough, with fast hands
FAST = 1300.0  # Speed of a busy hand
TOSS_SPEED = 750.0
WAIT_TOSS = 2.2  # Then it flies alone
ROOFS_HEIGHT, MOON_HEIGHT = 2300.0, 4650.0
FLIGHT = (2.3, 0.0, 2.2)  # seconds: up, on the moon, down
MOON_FLIGHT = (4.3, 1.7, 3.1)
BRUSH = 84.0
GRID = 11  # Cells of sauce along the diameter
ENOUGH_SAUCE = 0.86
HAND_REACH = 92.0
AIR_TIME = 2.5
FALL_TIME = 0.45  # From the hand to the pizza
CHEESE_TIME = 2.3
NUM_FLAKES = 60
BAKE_TIME = 2.0
SLICES, GIANT_SLICES = 6, 10
SLICE_DELAY = 0.22
EAT_TIME = 1.1
PARTY_TIME = 4.5


@dataclass
class Topping:
    kind: str
    start: Vector
    top: float  # y of the highest point
    goal: Tuple[float, float]  # On the pizza, from -1 to 1
    position: Vector = field(default_factory=Vector)
    age: float = 0.0
    caught: float = -1.0  # Time since it was touched
    left: Vector = field(default_factory=Vector)
    angle: float = 0.0


@dataclass
class Slice:
    index: int
    guest: int = 0
    age: float = -1.0  # Since it left the pizza


def smooth(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def segment_distance(point: Vector, start: Vector, end: Vector) -> float:
    move = end - start
    length = move.length_squared()
    ratio = 0 if length == 0 else min(max((point - start).dot(move) / length, 0), 1)
    return (start + move * ratio).distance_to(point)


class PizzaWorld:
    def __init__(self, num_pizzas: int = 2, seed: int = 0):
        """The last one is gigantic"""
        self.rng = random.Random(seed)
        self.num_pizzas = num_pizzas
        self.index = 0
        self.recipe_step = -1
        self.step = ""
        self.time = 0.0  # Since the beginning of the step
        self.work = 0.0  # Gestures, 0 = still, 1 = fast
        self.lazy = 0.0  # Time without any gesture
        self.hands: List[Vector] = []
        self.finished = False
        self.party = 0.0
        self._start_pizza()

    def _start_pizza(self) -> None:
        self.stretch = 0.0  # 0 = ball of dough, 1 = ready
        self.spin, self.spin_speed = 0.0, 2.0
        self.hold = Vector(CENTER.x, HOLD_Y)
        self.altitude = 0.0
        self.ready_time = 0.0
        self.sauce: Set[Tuple[int, int]] = set()
        self.brush = Vector(0, 0)
        self.toppings: List[Topping] = []
        self.to_throw = self._choose_toppings()
        self.num_toppings = len(self.to_throw)
        self.placed = 0
        self.cheese, self.flakes = 0.0, 0
        self.push = 0.0  # 1 = in the oven
        self.bake = 0.0  # Time in the oven
        self.cooked = 0.0
        self.slices: List[Slice] = []
        self.slice_time = 0.0
        self.meals = [0.0] * len(self.guests)  # Time still chewing
        self.bounced = False

    # -------------------------------------------------------------- properties

    @property
    def is_giant(self) -> bool:
        return self.index == self.num_pizzas - 1

    @property
    def recipe(self) -> Sequence[str]:
        return GIANT_RECIPE if self.is_giant else RECIPE

    @property
    def guests(self) -> Sequence[str]:
        return CROWD if self.is_giant else GUESTS[self.index % len(GUESTS)]

    @property
    def radius(self) -> float:
        return GIANT_RADIUS if self.is_giant else RADIUS

    @property
    def dough_radius(self) -> float:
        return DOUGH_RADIUS + (self.radius - DOUGH_RADIUS) * self.stretch

    @property
    def num_slices(self) -> int:
        return GIANT_SLICES if self.is_giant else SLICES

    @property
    def flight(self) -> Sequence[float]:
        return MOON_FLIGHT if self.is_giant else FLIGHT

    @property
    def ready(self) -> bool:
        """The dough can fly"""
        return self.step == DOUGH and self.stretch >= 1

    def guest_x(self, index: int) -> float:
        if self.is_giant:
            return 84 + 138 * index
        return (100, 620)[index]

    def place(self, u: float, v: float) -> Vector:
        """On the counter"""
        return CENTER + Vector(u, v * SQUASH) * self.radius

    def _choose_toppings(self) -> List[str]:
        count = 9 if self.is_giant else 6
        kinds = [TASTY[(self.index + k) % len(TASTY)] for k in range(count)]
        odd = self.rng.sample(ODD, 4)
        # Nobody expects them
        for place, kind in zip((2, 5, 7, 8), odd):
            if place < count:
                kinds[place] = kind
        return kinds

    @property
    def order(self) -> List[str]:
        """Toppings wished by the guests"""
        return [TASTY[(self.index + k) % len(TASTY)] for k in range(len(self.guests))]

    # ------------------------------------------------------------------ update

    def update(
        self, dt: float, segments: Sequence, hands: Sequence[Vector], playing=True
    ) -> List[tuple]:
        """Returns the events: (name, position, details)

        Args:
            segments: moves of the hands since the last time (start, end, player)
            hands: visible ones
        """
        events: List[tuple] = []
        self.hands = [Vector(hand) for hand in hands]
        path = sum(start.distance_to(end) for start, end, *_ in segments)
        work = min(path / max(dt, 1e-3) / FAST, 1.6)
        self.work += (work - self.work) * (1 - math.exp(-dt / 0.15))
        self.meals = [max(meal - dt, 0) for meal in self.meals]
        self.spin += self.spin_speed * dt
        if not playing and self.step != FLY:
            return events
        self.time += dt
        self.lazy = 0.0 if self.work > 0.12 else self.lazy + dt
        if self.step == "":
            self._next(events)
        elif self.step == ORDER:
            if self.time > ORDER_TIME:
                self._next(events)
        elif self.step == DOUGH:
            self._turn_dough(dt, segments, events)
        elif self.step == FLY:
            self._fly(dt, events)
        elif self.step == SAUCE:
            self._spread(dt, segments, events)
        elif self.step == TOPPINGS:
            self._garnish(dt, segments, events)
        elif self.step == CHEESE:
            self._sprinkle(dt, events)
        elif self.step == OVEN_STEP:
            self._bake(dt, events)
        elif self.step == SHARE:
            self._share(dt, segments, events)
        elif self.step == PARTY:
            self.party += dt
            self.finished = self.party > PARTY_TIME
        return events

    def _next(self, events: List[tuple]) -> None:
        self.recipe_step += 1
        if self.recipe_step == len(self.recipe):
            self.index += 1
            self.recipe_step = 0
            self._start_pizza()
        self.step = self.recipe[self.recipe_step]
        self.time, self.lazy, self.work = 0.0, 0.0, 0.0
        events.append((STEP, Vector(CENTER), self.step))

    def _help(self, start: float = PATIENCE) -> float:
        """From 0 to 1: the player does not know what to do, or can't"""
        late = max(self.time - 2 * start, self.lazy - start)
        return min(max(late, 0.0), 1.0)

    # ------------------------------------------------------------------- dough

    def _turn_dough(self, dt: float, segments, events: List[tuple]) -> None:
        effort = max(self.work, self._help(1.8) * 0.8, 0.06)
        self.stretch = min(self.stretch + effort * dt / SPIN_TIME, 1.0)
        goal = 3 + 9 * min(effort, 1.2)
        self.spin_speed += (goal - self.spin_speed) * min(3 * dt, 1)
        target = Vector(CENTER.x, HOLD_Y)
        if self.hands:  # It follows the hands a little
            middle = sum(self.hands, Vector()) / len(self.hands)
            target += (middle - target) * 0.3
            target.y = min(max(target.y, 560), 820)
        self.hold += (target - self.hold) * min(6 * dt, 1)
        if self.stretch < 1:
            return
        self.ready_time += dt
        up = max((start.y - end.y for start, end, *_ in segments), default=0) / dt
        raised = any(hand.y < 330 for hand in self.hands)
        tossed = self.ready_time > 0.35 and (up > TOSS_SPEED or raised)
        if tossed or self.ready_time > WAIT_TOSS:
            self._next(events)
            events.append((TOSS, Vector(self.hold), None))

    def _fly(self, dt: float, events: List[tuple]) -> None:
        up, stay, down = self.flight
        height = MOON_HEIGHT if self.is_giant else ROOFS_HEIGHT + 260 * self.index
        time = self.time
        self.spin_speed = 12 + 4 * self.work
        if time < up:
            ratio = time / up
            power = 2.0 if self.is_giant else 1.9
            self.altitude = height * (1 - (1 - ratio) ** power)
        elif time < up + stay:  # Jumps on the moon
            ratio = (time - up) / stay
            self.altitude = height + 210 * abs(math.sin(2 * math.pi * ratio))
            self.cheese = ratio
            if not self.bounced:
                self.bounced = True
                events.append((MOON, Vector(CENTER), None))
        elif time < up + stay + down:
            ratio = (time - up - stay) / down
            self.altitude = height * (1 - ratio**1.9)
            if self.is_giant:
                self.cooked = smooth(1.6 * ratio)
        else:
            self.altitude = 0.0
            self.hold = Vector(CENTER)
            events.append((LAND, Vector(CENTER), None))
            self._next(events)
            return
        # The dough falls in the middle of the counter
        goal = CENTER if time > up + stay else Vector(CENTER.x, HOLD_Y)
        self.hold += (goal - self.hold) * min(2.5 * dt, 1)

    # ------------------------------------------------------------------- sauce

    def _cells(self) -> List[Tuple[int, int]]:
        half = GRID // 2
        cells = [(a, b) for a in range(-half, half + 1) for b in range(-half, half + 1)]
        return [(a, b) for a, b in cells if math.hypot(a, b) <= half + 0.3]

    def _spread(self, dt: float, segments, events: List[tuple]) -> None:
        if self.time < 0.5:
            return
        strokes = [(start, end) for start, end, *_ in segments]
        if self._help(2.2) > 0:  # A spiral
            turn = 5.5 * (self.time - 2.2)
            size = 0.16 + 0.72 * abs(math.sin(0.16 * turn))
            self.brush = Vector(size, 0).rotate_rad(turn)
            place = self.place(*self.brush)
            strokes.append((place, place))
        half, new = GRID // 2, False
        brush = BRUSH * self.radius / RADIUS
        for cell in self._cells():
            if cell in self.sauce:
                continue
            place = self.place(0.86 * cell[0] / half, 0.86 * cell[1] / half)
            for start, end in strokes:
                # Wide from the top to the bottom too
                a, b, c = (
                    Vector(p.x, CENTER.y + (p.y - CENTER.y) * 1.2)
                    for p in (place, start, end)
                )
                if segment_distance(a, b, c) < brush:
                    self.sauce.add(cell)
                    events.append((SPLASH, place, cell))
                    new = True
                    break
        if not new and len(self.sauce) > ENOUGH_SAUCE * len(self._cells()):
            for cell in self._cells():  # The last ones
                if cell not in self.sauce:
                    self.sauce.add(cell)
                    place = self.place(0.86 * cell[0] / half, 0.86 * cell[1] / half)
                    events.append((SPLASH, place, cell))
            self._next(events)

    # ---------------------------------------------------------------- toppings

    def _garnish(self, dt: float, segments, events: List[tuple]) -> None:
        interval = 0.5 if self.is_giant else 0.62
        thrown = self.num_toppings - len(self.to_throw)
        if self.to_throw and self.time > 0.8 + interval * thrown:
            side = thrown % 2
            golden = 2.4 * thrown  # Well spread over the pizza
            size = 0.68 * math.sqrt((thrown + 0.5) / self.num_toppings)
            goal = size * math.cos(golden), size * math.sin(golden)
            start = Vector((44, 676)[side], 800)
            top = self.rng.uniform(330, 470)
            topping = Topping(self.to_throw.pop(0), start, top, goal, Vector(start))
            self.toppings.append(topping)
            events.append((THROW, Vector(start), topping))
        for topping in self.toppings:
            self._move_topping(topping, dt, segments, events)
        self.toppings = [
            t
            for t in self.toppings
            if t.caught < FALL_TIME and (t.caught >= 0 or t.age < AIR_TIME)
        ]
        if not self.toppings and not self.to_throw:
            self._next(events)

    def _move_topping(self, topping, dt: float, segments, events: List[tuple]) -> None:
        topping.age += dt
        goal = self.place(*topping.goal)
        if topping.caught >= 0:
            topping.caught += dt
            topping.angle += 900 * dt
            ratio = smooth(topping.caught / FALL_TIME)
            topping.position = topping.left + (goal - topping.left) * ratio
            landed = topping.caught >= FALL_TIME
        else:
            topping.angle += 150 * dt
            ratio = topping.age / AIR_TIME
            line = topping.start + (goal - topping.start) * ratio
            lift = (topping.start.y + goal.y) / 2 - topping.top
            line.y -= 4 * lift * ratio * (1 - ratio)
            topping.position = line
            landed = ratio >= 1
            for start, end, *_ in segments:
                close = segment_distance(line, start, end) < HAND_REACH
                if close and 0.3 < topping.age and ratio < 0.94:
                    topping.caught, topping.left = 0.0, Vector(line)
                    events.append((CATCH, Vector(line), topping))
                    break
        if landed:
            self.placed += 1
            events.append((PLACE, goal, topping))

    # ------------------------------------------------------------------ cheese

    def _sprinkle(self, dt: float, events: List[tuple]) -> None:
        effort = max(min(self.work, 1.3), 0.8 * self._help(1.8))
        self.cheese = min(self.cheese + effort * dt / CHEESE_TIME, 1.0)
        while self.flakes < self.cheese * NUM_FLAKES:
            angle = self.rng.uniform(0, 2 * math.pi)
            size = 0.82 * math.sqrt(self.rng.random())
            spot = size * math.cos(angle), size * math.sin(angle)
            events.append((FLAKE, self.place(*spot), spot))
            self.flakes += 1
        if self.cheese >= 1:
            self._next(events)

    # -------------------------------------------------------------------- oven

    @property
    def pizza_place(self) -> Tuple[Vector, float]:
        """Center and scale, on its way to the oven"""
        ratio = smooth(self.push)
        return CENTER + (OVEN - CENTER) * ratio, 1 - 0.56 * ratio

    def _bake(self, dt: float, events: List[tuple]) -> None:
        if self.bake == 0:
            high = sorted(hand.y for hand in self.hands)[:2]
            goal = 0.0
            if high:
                # One arm alone is slower
                reach = sum((900 - y) / 330 for y in high) / 2
                goal = min(max(reach, 0), 1.05)
            speed = 1.5 if goal > self.push + 0.02 else 0.0
            speed = max(speed, 0.6 * self._help(2.0))
            if self.time > 0.7:
                self.push = min(self.push + speed * dt, 1.0)
            if self.push >= 1:
                self.bake = dt
                events.append((FIRE, Vector(OVEN), None))
            return
        self.bake += dt
        if self.bake < BAKE_TIME:
            return
        if self.cooked == 0:
            self.cooked = 1.0
            events.append((BAKED, Vector(OVEN), None))
        self.push = max(self.push - 1.4 * dt, 0.0)  # Here it is!
        if self.push == 0:
            self._next(events)

    # ------------------------------------------------------------------- share

    def slice_place(self, index: int) -> Vector:
        angle = 2 * math.pi * (index + 0.5) / self.num_slices
        return self.place(0.6 * math.cos(angle), 0.6 * math.sin(angle))

    def _share(self, dt: float, segments, events: List[tuple]) -> None:
        if not self.slices:
            self.slices = [Slice(index) for index in range(self.num_slices)]
        self.slice_time += dt
        waiting = [piece for piece in self.slices if piece.age < 0]
        if waiting and self.time > 0.9 and self.slice_time > SLICE_DELAY:
            reach = 96 * self.radius / RADIUS
            near = None
            for piece in waiting:
                place = self.slice_place(piece.index)
                if any(segment_distance(place, a, b) < reach for a, b, *_ in segments):
                    near = near or piece
            if near is None and self.lazy + self.time > 2 * 2:
                if self.slice_time > 0.5:
                    near = waiting[0]
            if near:
                self._serve(near, events)
        for piece in self.slices:
            if piece.age < 0:
                continue
            before = piece.age
            piece.age += dt
            if before < FALL_TIME * 1.5 <= piece.age:
                self.meals[piece.guest] = EAT_TIME
                place = Vector(self.guest_x(piece.guest), 560)
                events.append((EAT, place, piece))
        if not waiting and min(piece.age for piece in self.slices) > 2.1:
            self._next(events)

    def _serve(self, piece: Slice, events: List[tuple]) -> None:
        served = sum(other.age >= 0 for other in self.slices)
        piece.guest, piece.age = served % len(self.guests), 0.0
        self.slice_time = 0.0
        events.append((SERVE, self.slice_place(piece.index), piece))

    # --------------------------------------------------------------- autopilot

    def gesture(self, time: float) -> Optional[List[Vector]]:
        """What the two hands should do now"""
        circle = Vector(95, 0).rotate(430 * time)
        if self.step == DOUGH:
            if self.ready:
                return [Vector(260, 300), Vector(460, 300)]
            return [Vector(255, 690) + circle, Vector(465, 690) - circle]
        if self.step == SAUCE:
            far = self.radius * 0.62
            a, b = math.cos(4.6 * time), math.sin(1.9 * time)
            move = Vector(0.45 * far * a, far * SQUASH * b)
            return [CENTER - (far * 0.55, 0) + move, CENTER + (far * 0.55, 0) + move]
        if self.step == TOPPINGS:
            result = [Vector(220, 620), Vector(500, 620)]
            for topping in self.toppings:
                side = int(topping.position.x > WIDTH / 2)
                if topping.caught < 0 and topping.age > 0.5:
                    result[side] = Vector(topping.position)
            return result
        if self.step == CHEESE:
            shake = Vector(60 * math.sin(15 * time), 50 * math.sin(11 * time))
            return [Vector(250, 760) + shake, Vector(470, 760) - shake]
        if self.step == OVEN_STEP:
            y = max(900 - 300 * self.time, 540)
            return [Vector(250, y), Vector(470, y)]
        if self.step == SHARE:
            turn = 230 * time
            size = self.radius * 0.6
            first = Vector(size, 0).rotate(turn)
            first.y *= SQUASH
            return [CENTER + first, CENTER - first]
        if self.step in (FLY, PARTY):
            sway = Vector(0, 90 * math.sin(6 * time))
            return [Vector(150, 420) + sway, Vector(570, 420) - sway]
        return None

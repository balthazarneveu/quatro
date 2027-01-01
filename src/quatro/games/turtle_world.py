"""Simulation of the sea turtle: swimming up from the coral reef to the moon, without any drawing.

Lengths are in pixels of a 720x1280 screen: x from the center, y from the top.
The turtle stays around the middle of the screen, everything else goes down.
"""

import math
import random
from collections import deque
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.engine.smoothing import SmoothFollower

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
LEFT, RIGHT = 0, 1
REEF, KELP, WRECK, ABYSS, PLANKTON = "reef", "kelp", "wreck", "abyss", "plankton"
# Start of each landscape, as a part of the journey
ZONES = ((0.0, REEF), (0.23, KELP), (0.43, WRECK), (0.58, ABYSS), (0.79, PLANKTON))
WRECK_PLACE = 0.45  # Of the sunken ship
WHALE_START, WHALE_DURATION = 0.83, 8.5  # seconds
SURFACE_DURATION = 5.0  # seconds. The surface appears before the end

TURTLE_Y = 640.0
RANGE = 235.0  # Of the turtle, on both sides
CURRENT = 120.0  # Speed without swimming
SWIM_SPEED = 260.0
STROKE_SPEED = 110.0  # Added by each big stroke
USUAL_SPEED = 300.0
MAX_TILT = 24.0  # degrees
SHOULDER = 0.5  # Distance between a shoulder and the middle
REST_ARMS = (78.0, 78.0)  # Flippers along the body
MIN_ARM, MAX_ARM = -96.0, 104.0  # degrees. 0 = aside, negative = forward
ARM_LENGTH = 1.45  # Of the player, when it's stretched

FIRST_BABY, LAST_BABY = 0.07, 0.8  # Part of the journey
CATCH_RADIUS = 105.0
MAGNET_RANGE = 420.0
IDLE_DELAY = 5.0  # seconds. Then the babies come closer by themselves
CHIMES = 5
CHIME_MEMORY = 3.0  # seconds. Then the melody starts again
TRAIL_STEP = 6.0
PATTERNS = {  # Places of the bubbles: x from -1 to 1
    "line": (0.0, 0.0, 0.0, 0.0, 0.0),
    "slope": (-0.8, -0.4, 0.0, 0.4, 0.8),
    "wave": (0.0, 0.7, 0.0, -0.7, 0.0),
    "arc": (-0.6, 0.1, 0.4, 0.1, -0.6),
}

BUBBLE, EGG, BABY, CHEST, JELLY, PUFFER = (
    "bubble",
    "egg",
    "baby",
    "chest",
    "jelly",
    "puffer",
)
CARRIERS = (EGG, BABY, CHEST)  # There's a little turtle inside


def find_zone(journey: float) -> str:
    return [name for start, name in ZONES if journey >= start][-1]


class Item:
    """Something to touch"""

    def __init__(self, kind: str, x: float, y: float, variant: int = 0):
        self.kind = kind
        self.position = Vector(x, y)
        self.variant = variant
        self.phase = random.uniform(0, 2 * math.pi)
        self.squash = 0.0  # 1 just after a bump
        self.touched = False


class Baby:
    """Follows the trail of its mother"""

    def __init__(self, position: Vector, index: int, variant: int):
        self.position = Vector(position)
        self.index = index
        self.variant = variant
        self.angle = 0.0
        self.age = 0.0
        self.velocity = (SmoothFollower(0.55), SmoothFollower(0.55))

    def follow(self, target: Vector, dt: float) -> None:
        self.age += dt
        before = Vector(self.position)
        for axis in (0, 1):
            self.position[axis] = self.velocity[axis].update(
                before[axis], target[axis], dt
            )
        angle = 0.09 * (self.position.x - before.x) / max(dt, 1e-3)
        angle = min(max(angle, -40.0), 40.0)
        self.angle += (angle - self.angle) * min(1.0, 5 * dt)


class School:
    """Fish swimming together across the screen, and moving away from the turtle"""

    def __init__(self, direction: int, y: float, variant: int, count: int = 16):
        self.direction = direction
        self.variant = variant
        self.center = Vector(-direction * (WIDTH / 2 + 170), y)
        self.speed = random.uniform(85, 125)
        self.fish = []  # [place in the school, move to avoid the turtle, phase]
        for index in range(count):
            angle, radius = index * 2.4, math.sqrt((index + 0.5) / count)
            place = Vector(
                160 * radius * math.cos(angle), 95 * radius * math.sin(angle)
            )
            self.fish.append([place, Vector(), random.uniform(0, 6)])

    def update(self, dt: float, scroll: float, turtle: Vector) -> None:
        self.center += (self.direction * self.speed * dt, 0.75 * scroll)
        for fish in self.fish:
            offset = self.center + fish[0] - turtle
            distance = max(offset.length(), 1.0)
            push = max(0.0, 1 - distance / 260) * 190
            fish[1] += (offset * (push / distance) - fish[1]) * min(1.0, 5 * dt)

    def positions(self):
        for place, move, phase in self.fish:
            yield self.center + place + move, phase

    @property
    def gone(self) -> bool:
        return (
            self.center.y > HEIGHT + 300
            or self.direction * self.center.x > WIDTH / 2 + 200
        )


class Plankton:
    """Tiny lights which wake up around the turtle"""

    def __init__(self, count: int = 110):
        self.dots = [  # x, y, light
            [random.uniform(-360, 360), random.uniform(0, HEIGHT), 0.0]
            for _ in range(count)
        ]
        self.amount = 0.0  # 0 to 1, in the whole sea

    def update(self, dt: float, scroll: float, swimmers: Sequence[Vector]) -> None:
        for dot in self.dots:
            dot[1] += scroll
            dot[2] = max(dot[2] - 0.55 * dt, 0.0)
            if dot[1] > HEIGHT + 20:
                dot[:] = [random.uniform(-360, 360), dot[1] - HEIGHT - 40, 0.0]
            for swimmer in swimmers:
                distance = abs(dot[0] - swimmer.x) + abs(dot[1] - swimmer.y)
                if distance < 210:
                    dot[2] = max(dot[2], 1.25 - distance / 210)


class TurtleWorld:
    def __init__(self, duration: float, babies: int, surface_y: float = 560.0):
        self.duration = duration
        self.total = babies
        self.surface_y = surface_y  # At the end
        self.time = 0.0
        self.left = duration  # Time before the end
        self.journey = 0.0
        self.distance = 0.0
        self.position = Vector(0, TURTLE_Y)
        self.tilt = 0.0
        self.speed = 0.0
        self.stroke = 0.0
        self.push = 0.0  # Sideways, after a bump
        self.wobble = 0.0
        self.joy = 0.0
        self.arms = list(REST_ARMS)
        self.reaches = [0.9, 0.9]
        self.idle_time = 0.0
        self.babies: List[Baby] = []
        self.items: List[Item] = []
        self.schools: List[School] = []
        self.plankton = Plankton()
        self.whale: Optional[float] = None  # 0 to 1
        self.wreck_y: Optional[float] = None
        self.surface = 0.0  # 0 to 1
        self.events: List[Tuple[str, Vector, int]] = []  # name, position, number
        self.missed = 0
        self._chime, self._chime_age = 0, 0.0
        self._trail = deque([0.0], maxlen=400)
        self._trail_distance = 0.0
        self._paddle = 0.0
        self._side_follower = SmoothFollower(0.4)
        self._arm_followers = [SmoothFollower(0.1), SmoothFollower(0.1)]
        self._next_bubbles, self._next_bump = 500.0, 2600.0
        self._next_school = 3.0
        self._whale_seen = False

    @property
    def zone(self) -> str:
        return find_zone(self.journey)

    @property
    def expected(self) -> int:
        """How many babies should have been met"""
        ratio = (self.journey - FIRST_BABY) / (LAST_BABY - FIRST_BABY)
        return min(math.floor(max(ratio + 1e-6, -1) * (self.total - 1)) + 1, self.total)

    # ------------------------------ the player ------------------------------
    def move_arms(self, hands, energies, dt: float) -> None:
        """The flippers do the same thing as the arms: even when the game is waiting"""
        self._paddle += dt * (1.2 + 7 * sum(energies) / 2)
        for side, hand in enumerate(hands):
            if hand is None:  # Swims alone. The keyboard has no arms
                power = min(0.2 + energies[side], 1.0)
                target = 25 + 62 * power * math.sin(self._paddle) + 20 * (1 - power)
                reach = 0.9
            else:
                sign = -1 if side == LEFT else 1
                arm = Vector(sign * hand.x - SHOULDER, hand.y)
                target = math.degrees(math.atan2(arm.y, arm.x))
                if target > 150 or target < -150:  # Arms crossed
                    target = MAX_ARM if arm.y > 0 else MIN_ARM
                target += 3 * math.sin(2.2 * self.time + side)
                reach = min(arm.length() / ARM_LENGTH, 1.0)
            target = min(max(target, MIN_ARM), MAX_ARM)
            self.arms[side] = self._arm_followers[side].update(
                self.arms[side], target, dt
            )
            self.reaches[side] += (reach - self.reaches[side]) * min(1.0, 8 * dt)

    def steer(self, side: float, energies, flapped: bool, dt: float) -> None:
        """side: -1 to 1, where to go"""
        side += 0.3 * min(max(energies[RIGHT] - energies[LEFT], -1.0), 1.0)
        self.push *= math.exp(-2.5 * dt)
        target = min(max(side, -1.0), 1.0) * RANGE * (1 - 0.8 * self.surface)
        before = self.position.x
        x = self._side_follower.update(before, target, dt) + self.push * dt
        self.position.x = min(max(x, -RANGE), RANGE)
        drift = (self.position.x - before) / max(dt, 1e-3)
        tilt = min(max(0.07 * drift, -MAX_TILT), MAX_TILT)
        self.tilt += (tilt - self.tilt) * min(1.0, 6 * dt)
        energy = min(sum(energies) / 2, 1.0)
        self.idle_time = 0.0 if energy > 0.15 else self.idle_time + dt
        if flapped:
            self.stroke = 1.0
            self.events.append(("stroke", Vector(self.position), 0))
        self.stroke *= math.exp(-2.2 * dt)
        speed = CURRENT + SWIM_SPEED * energy + STROKE_SPEED * self.stroke
        self.speed += (speed - self.speed) * min(1.0, 2.5 * dt)

    # ------------------------------ the world ------------------------------
    def update(self, dt: float, playing: bool = True) -> None:
        self.time += dt
        self.joy = max(self.joy - dt, 0.0)
        self.wobble = max(self.wobble - 1.3 * dt, 0.0)
        if self.journey == 0 and not playing:
            self.speed = 0.0  # Waits for the start above the sand
        elif not playing:
            self.speed += (0.35 * CURRENT - self.speed) * min(1.0, 2 * dt)
        scroll = self.speed * dt * (1 - 0.92 * self.surface)
        if playing:
            self._travel(dt)
            self._spawn()
        self.distance += scroll
        self._move_turtle(dt)
        self._move_items(dt, scroll, playing)
        self._move_babies(dt)
        for school in self.schools:
            school.update(dt, scroll, self.position)
        self.schools = [school for school in self.schools if not school.gone]
        glowing = self.zone in (ABYSS, PLANKTON)
        self.plankton.amount += (glowing - self.plankton.amount) * min(1.0, 0.7 * dt)
        if self.plankton.amount > 0.05:
            swimmers = [self.position] + [baby.position for baby in self.babies]
            self.plankton.update(dt, scroll, swimmers)
        if self.wreck_y is not None:
            self.wreck_y += 0.8 * scroll
        if self.whale is not None:
            self.whale += dt / WHALE_DURATION
            if self.whale >= 1:
                self.whale = None

    def _travel(self, dt: float) -> None:
        """Swimming goes faster, but the journey always lasts the same time"""
        self.left = max(self.left - dt, 0.0)
        pace = 0.55 + 0.45 * self.speed / USUAL_SPEED
        self.journey += (1 - self.journey) * min(pace * dt / (self.left + dt), 1.0)
        self.surface = min(max(1 - self.left / SURFACE_DURATION, 0.0), 1.0)
        if self.wreck_y is None and self.journey > WRECK_PLACE:
            self.wreck_y = -330.0
        if not self._whale_seen and self.journey > WHALE_START:
            self._whale_seen = True
            self.whale = 0.0
            self.events.append(("whale", Vector(self.position), 0))

    def _move_turtle(self, dt: float) -> None:
        ahead = 60 * min((self.speed - CURRENT) / SWIM_SPEED, 1.3)
        y = TURTLE_Y - ahead + 7 * math.sin(1.7 * self.time)
        arrival = self.surface**2 * (3 - 2 * self.surface)
        y += (self.surface_y + 52 + 6 * math.sin(1.7 * self.time) - y) * arrival
        self.position.y += (y - self.position.y) * min(1.0, 3 * dt)

    def _free_x(self) -> float:
        return random.uniform(-1, 1) * (RANGE - 30)

    def _spawn(self) -> None:
        busy = any(item.kind in CARRIERS for item in self.items)
        if self.surface > 0:
            return
        if len(self.babies) < self.expected and not busy:
            kinds = {REEF: EGG, WRECK: CHEST}
            kind = kinds.get(self.zone, BABY)
            # Easier after a miss, or when the player does not move
            easy = self.missed > 0 or self.idle_time > IDLE_DELAY
            x = self.position.x if easy else self._free_x()
            x = min(max(x, -RANGE), RANGE)
            self.items.append(Item(kind, x, -110, len(self.babies)))
        if self.distance > self._next_bubbles:
            self._next_bubbles = self.distance + random.uniform(900, 1200)
            self._spawn_bubbles()
        if self.distance > self._next_bump and self.journey < 0.8:
            self._next_bump = self.distance + random.uniform(900, 1500)
            kind = JELLY if self.zone in (WRECK, ABYSS) else PUFFER
            x = self._free_x()
            self.items.append(Item(kind, x, -130, random.randrange(3)))
            if self.zone == ABYSS:  # There's always a way between them
                x += RANGE if x < 0 else -RANGE
                self.items.append(Item(JELLY, x, -470, random.randrange(3)))
        if self.time > self._next_school and self.journey < 0.95:
            self._next_school = self.time + random.uniform(6, 9)
            direction = random.choice((-1, 1))
            self.schools.append(
                School(direction, random.uniform(60, 330), random.randrange(3))
            )

    def _spawn_bubbles(self) -> None:
        pattern = PATTERNS[random.choice(list(PATTERNS))]
        sign, center = random.choice((-1, 1)), 0.45 * self._free_x()
        for index, x in enumerate(pattern):
            y = -60 - 105 * index
            self.items.append(Item(BUBBLE, center + sign * 120 * x, y))

    def _move_items(self, dt: float, scroll: float, playing: bool) -> None:
        self._chime_age += dt
        if self._chime_age > CHIME_MEMORY:
            self._chime = 0
        for item in self.items:
            position = item.position
            position.y += scroll
            item.squash = max(item.squash - 1.6 * dt, 0.0)
            if item.kind in (JELLY, PUFFER):
                position.x += 24 * math.sin(1.1 * self.time + item.phase) * dt
                position.y -= 14 * dt
            if playing:
                self._attract(item, dt)
                self._touch(item)
        missed = [
            item
            for item in self.items
            if item.position.y > HEIGHT + 120 and item.kind in CARRIERS
        ]
        self.missed += len(missed)
        self.items = [
            item
            for item in self.items
            if item.position.y < HEIGHT + 120
            and not (item.touched and item.kind not in (JELLY, PUFFER))
        ]

    def _attract(self, item: Item, dt: float) -> None:
        offset = self.position - item.position
        if item.kind in CARRIERS and self.surface > 0:  # Nobody stays alone
            item.position += offset * min(1.0, 2.5 * dt)
            return
        if item.kind in (JELLY, PUFFER) or abs(offset.y) > MAGNET_RANGE:
            return
        speed = 30.0 if item.kind == BUBBLE else 75.0
        if item.kind in CARRIERS and self.idle_time > IDLE_DELAY:
            speed = 220.0
        move = min(max(offset.x, -speed * dt), speed * dt)
        item.position.x += move

    def _touch(self, item: Item) -> None:
        offset = item.position - self.position
        radius = CATCH_RADIUS + (30 if item.kind in CARRIERS else 0)
        if offset.length() > radius:
            return
        if item.kind in (JELLY, PUFFER):
            if not item.touched:
                item.touched, item.squash = True, 1.0
                self.push = -math.copysign(330.0, offset.x)
                self.wobble = 1.0
                self.events.append(("boing", Vector(item.position), item.variant))
            return
        item.touched = True
        if item.kind == BUBBLE:
            self.events.append(("bubble", Vector(item.position), self._chime))
            self._chime = (self._chime + 1) % CHIMES
            self._chime_age = 0.0
            return
        self.missed = 0
        self.joy = 1.2
        self.events.append((item.kind, Vector(item.position), len(self.babies)))
        self.babies.append(Baby(item.position, len(self.babies), item.variant))

    def _move_babies(self, dt: float) -> None:
        while self._trail_distance < self.distance:
            self._trail_distance += TRAIL_STEP
            self._trail.appendleft(self.position.x)
        spacing = min(70.0, 430.0 / max(self.total - 1, 1))
        for baby in self.babies:
            behind = 165 + spacing * baby.index
            # The trail is shorter on the screen than in the sea when the turtle is fast
            place = min(int(behind / TRAIL_STEP), len(self._trail) - 1)
            wave = 46 * math.sin(2.1 * self.time - 0.85 * baby.index)
            x = self._trail[place] + wave
            target = Vector(x, self.position.y + behind)
            if self.surface > 0:
                arrival = self.surface**2 * (3 - 2 * self.surface)
                target += (self._surface_place(baby.index) - target) * arrival
            baby.follow(target, dt)

    def _surface_place(self, index: int) -> Vector:
        """All around their mother, looking at the moon"""
        side = -1 if index % 2 else 1
        rank = index // 2
        x = side * (155 + 170 * rank / max((self.total - 1) // 2, 1))
        y = self.surface_y + 8 + 22 * (rank % 2) + 7 * math.sin(2 * self.time + index)
        return Vector(x, y)

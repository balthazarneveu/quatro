"""Simulation of the boat game, seen from above. No graphics here.

x goes to the right, z goes forward. A heading of 0 degrees looks towards +z,
and increases when turning to the right.
"""

import math
import random
from typing import List, Optional, Tuple

WORLD_RADIUS = 260.0
SPEED = 30.0  # units per second
TURBO_SPEED = 52.0
TURBO_DURATION = 2.5
MAX_TURN_RATE = 62.0  # degrees per second
TURN_SLOWDOWN = 0.4  # Sharp turns are slower: no endless circle around an animal
TURN_INERTIA = 0.35  # seconds needed by the boat to react
BOAT_RADIUS = 8.0

HARBOUR_RADIUS = 46.0  # The animals are safe when the boat is that close
LIGHTHOUSE_RADIUS = 24.0
ISLAND_RADIUS = 24.0
NUM_ISLANDS = 7
NUM_ANIMALS = 6
PICK_UP_RADIUS = 20.0
ROPE_LENGTH = 15.0  # Between the boat and the first animal
ANIMAL_SPACING = 11.0
NUM_GATES = 4
GATE_WIDTH = 34.0
FULL_LOAD = 3  # Advise to go back to the harbour

SHARK_SPEED = 15.0
SHARK_SIGHT = 60.0
SHARK_RADIUS = 10.0
SHARK_REST = 30.0  # seconds. Does not attack twice in a row
SAFE_DURATION = 8.0  # No other attack during this time

WAITING, TOWED, SAVED = "waiting", "towed", "saved"
# Events returned by World.update
PICKED_UP, DELIVERED, LOST, BUMPED, TURBO = (
    "picked",
    "delivered",
    "lost",
    "bump",
    "turbo",
)


def angle_difference(a: float, b: float) -> float:
    """a - b in degrees, between -180 and 180"""
    return (a - b + 180) % 360 - 180


def heading_to(x: float, z: float) -> float:
    return math.degrees(math.atan2(x, z))


class Floating:
    """Anything which has a position on the sea"""

    def __init__(self, x: float, z: float, kind=0):
        self.x, self.z = x, z
        self.kind = kind

    def distance(self, other) -> float:
        return math.hypot(self.x - other.x, self.z - other.z)


class Animal(Floating):
    def __init__(self, x, z, kind):
        super().__init__(x, z, kind)
        self.state = WAITING


class Gate(Floating):
    """Two buoys: going in between gives a turbo"""

    def __init__(self, x, z, angle):
        super().__init__(x, z)
        self.side_x = math.cos(math.radians(angle)) * GATE_WIDTH / 2
        self.side_z = math.sin(math.radians(angle)) * GATE_WIDTH / 2
        self.previous_side = 0.0

    def buoys(self) -> List[Tuple[float, float]]:
        return [
            (self.x + side * self.side_x, self.z + side * self.side_z)
            for side in (-1, 1)
        ]

    def crossed_by(self, boat: Floating) -> bool:
        dx, dz = boat.x - self.x, boat.z - self.z
        side = dx * self.side_z - dz * self.side_x
        crossed = side * self.previous_side < 0
        self.previous_side = side
        return crossed and math.hypot(dx, dz) < GATE_WIDTH / 2


class Shark(Floating):
    def __init__(self, x, z):
        super().__init__(x, z)
        self.home = Floating(x, z)
        self.time = random.uniform(0, 10)
        self.rest = 0.0


class World:
    def __init__(self, num_sharks: int = 2):
        self.boat = Floating(-45.0, -95.0)  # The lighthouse is visible at the start
        self.heading = 0.0
        self.turn_rate = 0.0
        self.speed = 0.0
        self.turbo = 0.0  # Remaining time
        self.safe = 0.0
        self.time = 0.0
        self.trail = [(self.boat.x, self.boat.z)]  # Most recent position first
        self.lighthouse = Floating(0.0, 0.0)
        self.towed: List[Animal] = []
        self._place_elements(num_sharks)

    def _place_elements(self, num_sharks: int) -> None:
        self.islands = []
        for index in range(NUM_ISLANDS):
            obstacles = self.islands + [self.boat]
            x, z = self._free_place(obstacles, 76.0, 95.0, WORLD_RADIUS - 20)
            self.islands.append(Floating(x, z, index % 3))
        self.animals = []
        for index in range(NUM_ANIMALS):
            # In all directions, and further and further
            sector = index * 360 / NUM_ANIMALS
            far = 120.0 + 20.0 * index
            x, z = self._free_place(
                self.islands + self.animals, 46.0, far - 30, far, sector
            )
            self.animals.append(Animal(x, z, index))
        self.gates = []
        for _ in range(NUM_GATES):
            others = self.islands + self.animals + self.gates
            x, z = self._free_place(others, 52.0, 75.0, WORLD_RADIUS - 40)
            self.gates.append(Gate(x, z, random.uniform(0, 180)))
        self.sharks = []
        for _ in range(num_sharks):
            others = self.islands + self.sharks + self.animals + [self.boat]
            x, z = self._free_place(others, 65.0, 110.0, WORLD_RADIUS - 40)
            self.sharks.append(Shark(x, z))

    @staticmethod
    def _free_place(others, spacing, min_radius, max_radius, sector=None):
        """Random place around the lighthouse, far enough from the others"""
        while True:
            for _ in range(200):
                angle = random.uniform(0, 360)
                if sector is not None:
                    angle = sector + random.uniform(-35, 35)
                radius = random.uniform(min_radius, max_radius)
                x = radius * math.sin(math.radians(angle))
                z = radius * math.cos(math.radians(angle))
                place = Floating(x, z)
                if all(place.distance(other) > spacing for other in others):
                    return x, z
            spacing *= 0.9  # Too crowded

    @property
    def saved(self) -> int:
        return sum(animal.state == SAVED for animal in self.animals)

    @property
    def finished(self) -> bool:
        return self.saved == len(self.animals)

    def target(self) -> Floating:
        """Where to go now: closest animal, or harbour"""
        waiting = [animal for animal in self.animals if animal.state == WAITING]
        if not waiting or len(self.towed) >= FULL_LOAD:
            return self.lighthouse
        return min(waiting, key=self.boat.distance)

    def target_angle(self) -> float:
        """Direction of the target relative to the boat, positive = on the right"""
        target = self.target()
        direction = heading_to(target.x - self.boat.x, target.z - self.boat.z)
        return angle_difference(direction, self.heading)

    def update(
        self, dt: float, steering: float, sailing: bool = True
    ) -> List[Tuple[str, Floating]]:
        """Move everything.

        Args:
            steering: from -1 (left) to 1 (right)
            sailing: False to stop the engine
        Returns: list of (event, element)
        """
        events = []
        if sailing:
            self.time += dt
        self.turbo = max(0.0, self.turbo - dt)
        self.safe = max(0.0, self.safe - dt)
        self._steer(dt, steering)
        target_speed = TURBO_SPEED if self.turbo > 0 else SPEED
        target_speed *= 1 - TURN_SLOWDOWN * abs(self.turn_rate) / MAX_TURN_RATE
        reactivity = 1.5 if sailing else 2.5
        target_speed = target_speed if sailing else 0.0
        self.speed += (target_speed - self.speed) * min(1.0, reactivity * dt)
        self.boat.x += math.sin(math.radians(self.heading)) * self.speed * dt
        self.boat.z += math.cos(math.radians(self.heading)) * self.speed * dt
        for obstacle, radius in self._obstacles():
            if self._bump(obstacle, radius + BOAT_RADIUS, dt):
                events.append((BUMPED, obstacle))
        for gate in self.gates:
            if gate.crossed_by(self.boat):
                self.turbo = TURBO_DURATION
                events.append((TURBO, gate))
        self._tow(dt)
        events += self._rescue()
        events += self._move_sharks(dt)
        return events

    def _obstacles(self):
        yield self.lighthouse, LIGHTHOUSE_RADIUS
        for island in self.islands:
            yield island, ISLAND_RADIUS

    def _steer(self, dt: float, steering: float) -> None:
        target = MAX_TURN_RATE * min(max(steering, -1.0), 1.0)
        self.turn_rate += (target - self.turn_rate) * min(1.0, dt / TURN_INERTIA)
        # No turn on the spot
        self.heading += self.turn_rate * min(1.0, self.speed / SPEED) * dt
        # The current brings back the boat when it goes too far
        excess = math.hypot(self.boat.x, self.boat.z) - WORLD_RADIUS
        if excess > 0:
            back = heading_to(-self.boat.x, -self.boat.z)
            strength = min(1.0, excess / 30) * 90 * dt
            difference = angle_difference(back, self.heading)
            self.heading += min(max(difference, -strength), strength)
        self.heading %= 360

    def _bump(self, obstacle: Floating, radius: float, dt: float) -> bool:
        """Slide along the shore. Returns True for a real shock"""
        distance = self.boat.distance(obstacle)
        if distance >= radius or distance == 0:
            return False
        away_x = (self.boat.x - obstacle.x) / distance
        away_z = (self.boat.z - obstacle.z) / distance
        self.boat.x = obstacle.x + away_x * radius
        self.boat.z = obstacle.z + away_z * radius
        away = heading_to(away_x, away_z)
        difference = angle_difference(away, self.heading)
        shock = abs(difference) > 120 and self.speed > 0.7 * SPEED
        if abs(difference) > 80:
            # Turn towards the closest free direction, so it's impossible to be stuck
            self.heading += math.copysign(min(160 * dt, abs(difference)), difference)
            self.speed = max(self.speed * (0.35 if shock else 1.0), 0.25 * SPEED)
        return shock

    def _tow(self, dt: float) -> None:
        """The animals go exactly where the boat went."""
        last = self.trail[0]
        if math.hypot(self.boat.x - last[0], self.boat.z - last[1]) > 1.0:
            self.trail.insert(0, (self.boat.x, self.boat.z))
            max_length = ROPE_LENGTH + ANIMAL_SPACING * NUM_ANIMALS
            del self.trail[int(max_length * 1.1) :]
        for index, animal in enumerate(self.towed):
            x, z = self._trail_position(ROPE_LENGTH + index * ANIMAL_SPACING)
            # Smooth, as the animal has to join the line first
            ratio = min(1.0, 7 * dt)
            animal.x += (x - animal.x) * ratio
            animal.z += (z - animal.z) * ratio

    def _trail_position(self, distance: float) -> Tuple[float, float]:
        """Point at a given distance behind the boat"""
        x, z = self.boat.x, self.boat.z
        for next_x, next_z in self.trail:
            length = math.hypot(next_x - x, next_z - z)
            if length >= distance > 0:
                ratio = distance / length
                return x + (next_x - x) * ratio, z + (next_z - z) * ratio
            distance -= length
            x, z = next_x, next_z
        return x, z

    def _rescue(self) -> List[Tuple[str, Floating]]:
        events = []
        for animal in self.animals:
            if (
                animal.state == WAITING
                and animal.distance(self.boat) < PICK_UP_RADIUS
                and self.safe < SAFE_DURATION - 1
            ):
                animal.state = TOWED
                self.towed.append(animal)
                events.append((PICKED_UP, animal))
        if self.towed and self.boat.distance(self.lighthouse) < HARBOUR_RADIUS:
            for animal in self.towed:
                animal.state = SAVED
                events.append((DELIVERED, animal))
            self.towed = []
        return events

    def _move_sharks(self, dt: float) -> List[Tuple[str, Floating]]:
        events = []
        for shark in self.sharks:
            shark.time += dt
            shark.rest = max(0.0, shark.rest - dt)
            hungry = shark.rest == 0 and self.safe == 0 and len(self.towed) > 0
            goal = Floating(
                shark.home.x + 32 * math.cos(shark.time * 0.5),
                shark.home.z + 32 * math.sin(shark.time * 0.5),
            )
            near_harbour = shark.distance(self.lighthouse) < HARBOUR_RADIUS + 30
            sees_boat = shark.distance(self.boat) < SHARK_SIGHT
            # Only interested in the animals
            if hungry and sees_boat and not near_harbour:
                goal = min(self.towed, key=shark.distance)
            dx, dz = goal.x - shark.x, goal.z - shark.z
            distance = math.hypot(dx, dz)
            if distance > 0.5:
                step = min(SHARK_SPEED * dt, distance)
                shark.x += dx / distance * step
                shark.z += dz / distance * step
            for obstacle, radius in self._obstacles():
                space = shark.distance(obstacle)
                if 0 < space < radius + 8:
                    push = (radius + 8) / space
                    shark.x = obstacle.x + (shark.x - obstacle.x) * push
                    shark.z = obstacle.z + (shark.z - obstacle.z) * push
            if hungry:
                if min(shark.distance(a) for a in self.towed) < SHARK_RADIUS:
                    # Scared: the last one lets the rope go, and has to be rescued again
                    animal = self.towed.pop()
                    animal.state = WAITING
                    self.safe = SAFE_DURATION
                    shark.rest = SHARK_REST
                    events.append((LOST, animal))
        return events


def steering_from_lean(
    lean: Optional[float],
    neutral: float = 0.0,
    dead_zone: float = 2.5,
    max_lean: float = 17.0,
) -> float:
    """From -1 to 1. Angles in degrees: nothing happens in the dead zone."""
    if lean is None:
        return 0.0
    lean -= neutral
    strength = (abs(lean) - dead_zone) / (max_lean - dead_zone)
    return math.copysign(min(max(strength, 0.0), 1.0), lean)

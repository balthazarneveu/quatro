"""Places of the trees, of the rocks and of the animals of the savanna."""

import math
import random
from typing import List, Optional, Tuple

from quatro.games.savanna_world import RAMP, Savanna, ease
from quatro.graphics.animation.savanna_land import (
    KOPJES,
    PLAIN,
    RIVER,
    SHORE,
    SUNSET,
    SavannaLand,
)

# Animals joining the lion after a roar, in each landscape
FRIENDS = {
    PLAIN: ("impala", "impala", "zebra", "zebra"),
    KOPJES: ("giraffe", "impala", "giraffe"),
    RIVER: ("elephant", "zebra", "elephant"),
    SUNSET: ("giraffe", "zebra"),
}
# Around the lion: distance to the way, ahead. They never hide what comes next
SLOTS = {
    "impala": ((-50, 62), (52, 74), (-66, 120), (70, 150), (88, 120)),
    "zebra": ((70, 104), (-76, 84), (-92, 150), (100, 190), (-112, 120)),
    "giraffe": ((-108, 205), (118, 235), (-130, 260), (140, 290)),
    "elephant": ((112, 150), (-124, 185), (150, 200), (-150, 240)),
}
ARRIVAL = 3.0  # seconds
GATHERING = 6.5
# Kind, place (x, distance to the great rock), image: 0 and 1 drink, 2 and 3 look up
LAKE_PLACES = (
    ("giraffe", -58, 338, 2),
    ("giraffe", 74, 334, 3),
    ("elephant", -8, 344, 2),
    ("zebra", -96, 318, 0),
    ("impala", 30, 338, 0),
    ("impala", 104, 312, 1),
    ("zebra", -30, 342, 3),
)
# For the friends of the lion, on both sides
SHORES = ((118, 178), (136, 214), (132, 262), (154, 238), (112, 300), (160, 190))
SHORES += ((172, 268), (150, 312))


class Item:
    """Something which does not depend on the player. born: when it turned green"""

    def __init__(self, name: str, x: float, z: float, region: int, index: int = 0):
        self.name, self.x, self.z, self.region = name, x, z, region
        self.index = index
        self.y = 0.0
        self.size = 1.0
        self.phase = random.uniform(0, 6)
        self.born: Optional[float] = None
        self.kind = ""  # Of the animals
        self.limit = 0.0  # They stop there
        self.way = 1  # Side where they go
        self.gone = False


class Friend:
    """An animal which comes after a roar, then runs with the lion up to the lake"""

    def __init__(self, kind: str, index: int, rock: float):
        self.kind, self.index, self.rock = kind, index, rock
        self.slot = (60.0, 100.0)
        self.age = -0.9 - 0.25 * random.random()
        self.phase = 8 * random.random()
        self.cadence = {"impala": 15, "zebra": 13, "giraffe": 9, "elephant": 10}[kind]
        self.still = random.choice((2, 3))

    def place(self, savanna: Savanna, moving: bool, gathering: Optional[float]):
        """(x, z, gait)"""
        side, ahead = self.slot
        sign = 1 if side > 0 else -1
        z = savanna.position + ahead
        if self.age < ARRIVAL and not moving:
            z = self.rock + ahead
            ratio = min(max(self.age, 0.0) / ARRIVAL, 1.0)
            x = savanna.course.x(z) + side + sign * 190 * (1 - ratio)
            return x, z, "walk"
        if gathering is not None:
            return self._go_to_lake(savanna, gathering)
        x = savanna.course.x(z) + side + 2.5 * math.sin(0.8 * self.age + self.phase)
        return x, z, "run" if moving else "still"

    def _go_to_lake(self, savanna: Savanna, gathering: float):
        side, ahead = self.slot
        sign = 1 if side > 0 else -1
        far, distance = SHORES[self.index % len(SHORES)]
        ratio = gathering / GATHERING
        start = savanna.length - RAMP - 190 + ahead
        aside = ease(ratio / 0.3)
        x = side + (sign * 150 - side) * aside  # Around the great rock
        x += (sign * far - sign * 150) * ease((ratio - 0.65) / 0.35)
        z = start + (savanna.length + distance - start) * min(ratio, 1.0)
        x += savanna.course.x(z)
        if ratio < 1:
            return x, z, "run"
        self.still = self.index % 3
        return x, z, "still"


class Bird:
    """Flies away"""

    def __init__(self, x: float, y: float, z: float, kind: str, delay: float):
        self.x, self.y, self.z, self.kind = x, y, z, kind
        self.age, self.phase = -delay, random.uniform(0, 8)
        self.left = random.random() < 0.5
        side = -1 if self.left else 1
        self.speed = side * random.uniform(28, 46), random.uniform(20, 30)

    def update(self, dt: float) -> None:
        self.age += dt
        if self.age > 0:
            quick = ease(self.age / 0.8)
            self.x += self.speed[0] * quick * dt
            self.y += self.speed[1] * quick * dt
            self.z += 95 * quick * dt


def choose_slot(kind: str, taken: List[Tuple[float, float]]) -> Tuple[float, float]:
    for slot in SLOTS[kind]:
        if slot not in taken:
            return slot
    return random.choice(SLOTS[kind])


def place_items(savanna: Savanna, land: SavannaLand) -> List[Item]:
    """Sorted along the way"""
    course, rng = savanna.course, random.Random(random.random())
    items: List[Item] = []
    places = land.land

    def add(name: str, side: float, z: float, index: int = 0, shadow=None) -> Item:
        item = Item(name, course.x(z) + side, z, land.region_at(z), index)
        if shadow:
            land.add_shadow(item.x + 0.25 * shadow[0], z - 2, *shadow)
        items.append(item)
        return item

    def is_free(side: float, z: float, room: float) -> bool:
        """Neither on the water, nor in a ravine, nor on the great rock"""
        if places.height(course.x(z) + side, z) < SHORE + 10:
            return False
        if -RAMP - 20 < z - savanna.length < 420 and abs(side) < 190:
            return False
        return all(
            abs(z - obstacle.position) > obstacle.size / 2 + room
            for obstacle in savanna.obstacles
        )

    end = savanna.length + 900
    z = 20.0
    while z < savanna.length + 20:  # Tall grass
        z += rng.uniform(5, 9)
        side = rng.choice((-1, 1))
        far = 25 + 90 * rng.random() ** 1.5
        on_ramp = z > savanna.length - RAMP - 30
        if on_ramp:
            far += 75
        place = places.height(course.x(z) + side * far, z) > SHORE + 10
        if place and is_free(side * far, z, 9) or on_ramp:
            item = add("grass", side * far, z, int(side < 0))
            item.size = rng.uniform(0.75, 1.15)
    z = 120.0
    side = 1
    while z < end:
        region = land.region_at(z)
        side = -side
        z += {PLAIN: 62, KOPJES: 66, RIVER: 58, SUNSET: 74}[region] * rng.uniform(
            0.7, 1.3
        )
        far = 92 + 250 * rng.random() ** 1.6
        names = {
            PLAIN: ("acacia", "acacia", "bush", "mound"),
            KOPJES: ("baobab", "kopje", "acacia", "bush", "baobab"),
            RIVER: ("acacia", "bush", "acacia"),
            SUNSET: ("acacia", "baobab", "acacia", "bush"),
        }[region]
        name = rng.choice(names)
        if name in ("bush", "mound"):
            far = 52 + 0.5 * (far - 92)
        if name == "kopje":
            far += 25
        if not is_free(side * far, z, 30):
            continue
        sizes = {"acacia": (25, 9), "baobab": (22, 8), "kopje": (44, 12)}
        shadow = sizes.get(name, (11, 4)) if far < 200 else None
        index = rng.randrange(2) if name in ("acacia", "bush") else 0
        item = add(name, side * far, z, index, shadow)
        item.size = rng.uniform(0.85, 1.15)
        if name in ("mound", "kopje") and far < 190:  # Somebody watches
            guard = add("meerkat", side * far, z - 1)
            guard.y = 13.5 if name == "mound" else 41.0
    z = savanna.length - RAMP + 90
    while z < savanna.length + 16:  # Dry grass on the edges of the great rock
        ratio = (z - savanna.length + RAMP) / (RAMP + 26)
        for side in (-1, 1):
            item = add("grass", side * (69 - 34 * ratio), z, int(side < 0))
            item.y = savanna.ground(z) - 1
            item.size = rng.uniform(0.5, 0.8)
        z += rng.uniform(13, 24)
    for side in (-1, 1):  # Large stones on both sides of the great rock
        for ahead, far in ((RAMP + 10, 108), (RAMP - 130, 112), (150, 96)):
            add("kopje", side * far, savanna.length - ahead)
    _add_herds(savanna, rng, add)
    start, last = land.river
    z = start + 60
    while z < last - 40:  # Flamingos in the river
        z += rng.uniform(190, 260)
        for index in range(5):
            there = z + 9 * index
            x = land.river_x(there) + rng.uniform(-15, 15)
            item = add("flamingo", x - course.x(there), there, index)
            item.way = rng.choice((-1, 1))
    items.sort(key=lambda item: item.z)
    return items


def _add_herds(savanna: Savanna, rng, add) -> None:
    kinds = ("impala", "zebra", "giraffe", "elephant", "zebra", "giraffe", "elephant")
    z, count = 420.0, 0
    while z < savanna.length + 500:
        kind = kinds[count % len(kinds)]
        side = -1 if count % 2 else 1
        far = rng.uniform(150, 230)
        gap = {"impala": 24, "zebra": 34, "giraffe": 44, "elephant": 54}[kind]
        for index in range(3 if kind != "impala" else 4):
            item = add("herd", side * (far + gap * index), z + rng.uniform(-9, 9))
            item.kind, item.way = kind, -side
            near_rock = -RAMP - 100 < z - savanna.length < 450
            far_enough = (215 if near_rock else 108) + gap * index
            item.limit = item.x - side * (far + gap * index - far_enough)
            item.x -= item.way * 9 * z / 110  # They will have walked until then
            if kind == "elephant" and index == 2:
                item.size = 0.55  # Calf
        z += rng.uniform(300, 430)
        count += 1

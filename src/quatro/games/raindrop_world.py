"""Simulation of a raindrop going down in a flowering eucalyptus. No graphics here.

Pixels, for a screen of 720 x 1280. y goes down, from the top of the tree. There is always
something below to catch the drop: a leaf, flowers or the web of a spider. Nobody loses.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

WIDTH = 720.0
MARGIN = 46.0  # The drop stays this far from the edges
GRAVITY, MAX_FALL = 980.0, 560.0
AIR_SPEED, AIR_DELAY = 340.0, 0.3  # The player steers the drop while it falls
SPACING = 430.0  # Between two levels
# On a leaf
SLIDE, PUSH, FRICTION = 620.0, 560.0, 1.5
MAX_SLIDE = 430.0
PATIENCE = 3.4  # seconds on a leaf, before it bends much more
BOUNCE = 640.0  # Speed above a flower
MAX_BOUNCES = 3  # On the same level
FLOWER_RADIUS = 128.0
START_RADIUS, FULL_RADIUS = 36.0, 66.0
GROWTH = 24.0  # Dew drops
NUM_BEADS = 5
# seconds before the end
LAST_LEVEL = 19.0  # The next level is the last leaf
LAST_ROLL = 11.0  # Whatever happens, the drop leaves the last leaf soon after that
FALL_TIME = 6.0  # seconds, in slow motion. In short games
LAST_FALL = 2300.0
AWAKE_TIME = 2.6  # The koala opens one eye, then the game is won
# Kinds of levels
LEAF, FLOWERS, WEB, ROUND = range(4)
ORDER = (
    LEAF,
    FLOWERS,
    LEAF,
    ROUND,
    LEAF,
    WEB,
    LEAF,
    FLOWERS,
    ROUND,
    LEAF,
    FLOWERS,
    LEAF,
)
LADYBIRD, BEETLE, CATERPILLAR = range(3)
INSECTS = {2: LADYBIRD, 4: BEETLE, 8: CATERPILLAR}  # Who waits on which level
# Events of Descent.update
LANDED, SWALLOWED, GOLDEN, BOUNCED, WEBBED = (
    "landed",
    "swallow",
    "golden",
    "bounce",
    "web",
)
LEFT, BOARDED, LAST, PLOP, WOKE = "left", "boarded", "last", "plop", "woke"


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


@dataclass
class Bead:
    """Dew. On a leaf: x is relative to it, from 0 to 1. Otherwise: in pixels"""

    x: float
    y: float
    size: float
    golden: bool = False


@dataclass
class Level:
    kind: int
    index: int
    y: float
    side: int = -1  # Where the branch is: -1 = on the left
    x: float = 0.0  # Of the stem of a leaf, or middle of a round one
    length: float = 0.0
    bend: float = 0.0
    bend_speed: float = 0.0
    flowers: List[Tuple[float, float, int]] = field(default_factory=list)
    squash: List[float] = field(default_factory=list)
    beads: List[Bead] = field(default_factory=list)
    insect: Optional[Tuple[int, float]] = None  # Kind, place from 0 to 1
    last: bool = False
    bounces: int = 0

    # Leaves: s goes from 0 (the stem) to 1 (the tip)

    def place_x(self, s: float) -> float:
        if self.kind == ROUND:
            return self.x + (s - 0.5) * self.length
        return self.x - self.side * s * self.length

    def find(self, x: float) -> float:
        if self.kind == ROUND:
            return (x - self.x) / self.length + 0.5
        return (self.x - x) * self.side / self.length

    def depth(self, s: float) -> float:
        """Height of the leaf below its stem"""
        if self.kind == ROUND:
            return self.length * (0.34 * (s - 0.5) ** 2 + 0.55 * self.bend * (s - 0.5))
        rest = -0.06 * s + 0.24 * s * s
        return self.length * (rest + 0.62 * self.bend * s * s)

    def slope(self, s: float) -> float:
        return (self.depth(s + 0.01) - self.depth(s - 0.01)) / (0.02 * self.length)


class Descent:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.levels: List[Level] = []
        self.current = 0  # Level which will catch the drop, or holds it
        self.on_leaf = False
        self.s = 0.0  # Place on the leaf
        self.leaf_time = 0.0
        self.vx = self.vy = 0.0
        self.swallowed = self.golden = self.bounces = 0
        self.riders: List[int] = []
        self.squeeze = 0.0  # Deformation: positive = flat
        self.squeeze_speed = 0.0
        self.fall_time: Optional[float] = None  # Since the last leaf
        self.awake: Optional[float] = None  # Since the drop has fallen on the nose
        self.nose = (360.0, 0.0)
        self.fall_start = (360.0, 0.0)
        for _ in range(3):
            self._add_level()
        first = self.levels[0]
        self.x, self.y = first.place_x(0.2), first.y - 330.0

    @property
    def radius(self) -> float:
        ratio = 1 - math.exp(-self.swallowed / GROWTH)
        return START_RADIUS + (FULL_RADIUS - START_RADIUS) * ratio

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def falling(self) -> bool:
        """The last, long fall"""
        return self.fall_time is not None and self.awake is None

    @property
    def level(self) -> Optional[Level]:
        if self.current < len(self.levels):
            return self.levels[self.current]
        return None

    def _add_level(self) -> None:
        index = len(self.levels)
        last = self.time > self.duration - LAST_LEVEL
        kind = LEAF if last else ORDER[index % len(ORDER)]
        y = 560 + index * SPACING + (30 if kind == FLOWERS else 0)
        level = Level(kind, index, y, side=1 if index % 4 < 2 else -1)
        if kind == LEAF:
            level.last = last
            level.length = 690.0 if last else random.uniform(520, 590)
            level.x = -24.0 if level.side < 0 else WIDTH + 24
            places = [0.2 + 0.7 * step / NUM_BEADS for step in range(NUM_BEADS)]
            for step, s in enumerate(places):
                size = random.uniform(9, 14)
                level.beads.append(Bead(s + random.uniform(-0.03, 0.03), 0, size))
            level.beads[0].golden = True
            level.beads[0].size = 17
            if last:
                level.beads = level.beads[2:]
        elif kind == ROUND:
            level.x = WIDTH / 2 + random.uniform(-50, 50)
            level.length = 430.0
            for s in (0.08, 0.24, 0.76, 0.92):
                level.beads.append(Bead(s, 0, random.uniform(9, 14)))
            level.beads[random.choice((0, -1))].golden = True
        elif kind == FLOWERS:
            shift = random.uniform(-14, 14)
            level.flowers = [
                (178 + shift, y + random.uniform(-30, 30), index // 3 % 3),
                (542 + shift, y + random.uniform(-30, 30), (index // 3 + 1) % 3),
            ]
            level.squash = [0.0, 0.0]
            for x, top, _ in level.flowers:
                for turn in (-38, 0, 38):
                    far = FLOWER_RADIUS + (165 if turn == 0 else 95)
                    place = rotate(0, -far, turn)
                    bead = Bead(x + place[0], top + place[1], 11, turn == 0)
                    level.beads.append(bead)
        else:
            for step in range(7):
                x = 90 + 90 * step
                level.beads.append(
                    Bead(x, y - 44 + 40 * math.sin(math.pi * step / 6), 11)
                )
        if index in INSECTS and kind in (LEAF, ROUND):
            level.insect = INSECTS[index], 0.82 if kind == LEAF else 0.5
        self.levels.append(level)

    def update(
        self, dt: float, steering: float = 0.0, playing: bool = True
    ) -> List[Tuple[str, object]]:
        """steering: -1 (left) to 1 (right). Returns a list of (event, detail)"""
        events: List[Tuple[str, object]] = []
        steering = min(max(steering, -1.0), 1.0) if playing else 0.0
        if playing:
            self.time += dt
        self._wobble(dt)
        self._bend(dt)
        if self.fall_time is not None:
            self._fall_slowly(dt, steering, events)
        elif self.on_leaf:
            self._roll(dt, steering, playing, events)
        else:
            self._fly(dt, steering, playing, events)
        if playing:
            self._swallow(events)
        while len(self.levels) < self.current + 3 and not self.levels[-1].last:
            self._add_level()
        return events

    def _wobble(self, dt: float) -> None:
        """Spring of the surface of the water"""
        self.squeeze_speed += (-260 * self.squeeze - 5.5 * self.squeeze_speed) * dt
        self.squeeze += self.squeeze_speed * dt
        self.squeeze = min(max(self.squeeze, -0.4), 0.45)

    def _bend(self, dt: float) -> None:
        """The leaves go back to their place like springs"""
        for level in self.levels[max(0, self.current - 2) : self.current + 1]:
            held = self.on_leaf and level is self.level
            target = 0.0
            if held:
                late = ease(self.leaf_time, PATIENCE, PATIENCE + 2.5)
                weight = self.radius / FULL_RADIUS
                if level.kind == ROUND:
                    target = (self.s - 0.5) * (0.9 + 1.2 * late)
                else:
                    target = weight * (0.1 + 0.55 * self.s**2) + 0.3 * late
            stiff, damping = (60, 11) if held else (130, 4.2)
            force = stiff * (target - level.bend) - damping * level.bend_speed
            level.bend_speed += force * dt
            level.bend += level.bend_speed * dt
            level.squash = [approach(value, 0.0, dt, 0.16) for value in level.squash]

    # In the air

    def _fly(self, dt, steering, playing, events) -> None:
        self.vy = min(self.vy + GRAVITY * dt, MAX_FALL)
        self.vx = approach(self.vx, steering * AIR_SPEED, dt, AIR_DELAY)
        level = self.level
        before = self.y
        if level.kind == FLOWERS and level.bounces < MAX_BOUNCES:
            # Toward the closest flower
            near = min((flower[0] for flower in level.flowers), key=self._far)
            if abs(steering) < 0.3:
                self.vx = approach(self.vx, 1.8 * (near - self.x), dt, 0.35)
        elif level.kind == ROUND and abs(steering) < 0.3:
            self.vx = approach(self.vx, level.x - self.x, dt, 0.5)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if not MARGIN < self.x < WIDTH - MARGIN:
            self.x = min(max(self.x, MARGIN), WIDTH - MARGIN)
            self.vx = 0.0
        self._land(level, before, playing, events)
        if self.y > level.y + 0.45 * SPACING + 0.5 * level.length * (
            level.kind == LEAF
        ):
            self._next()

    def _far(self, x: float) -> float:
        return abs(x - self.x)

    def _next(self) -> None:
        self.current += 1
        if self.current >= len(self.levels):
            self._add_level()

    def _land(self, level, before, playing, events) -> None:
        bottom = self.radius
        if self.vy < 0:
            return
        if level.kind in (LEAF, ROUND):
            s = level.find(self.x)
            if level.last:  # Nobody misses it
                s = min(max(s, 0.1), 0.93)
            if not 0.03 < s < (0.96 if level.kind == LEAF else 0.97):
                return
            surface = level.y + level.depth(s)
            if before + bottom <= surface + 30 and self.y + bottom >= surface:
                self.on_leaf, self.s, self.leaf_time = True, s, 0.0
                level.bend_speed += 0.0016 * self.vy * (s if level.kind == LEAF else 0)
                if level.kind == ROUND:
                    level.bend_speed += 0.006 * self.vy * (s - 0.5)
                self.squeeze_speed += 0.011 * self.vy
                self.vx *= 0.5
                events.append((LANDED, level))
                if level.last:
                    events.append((LAST, None))
        elif level.bounces >= MAX_BOUNCES:
            return
        elif level.kind == FLOWERS:
            for index, (x, y, _) in enumerate(level.flowers):
                across = (self.x - x) / (1.12 * FLOWER_RADIUS)
                if abs(across) >= 1:
                    continue
                top = y - 0.72 * FLOWER_RADIUS * math.sqrt(1 - across**2)
                if before + bottom <= top + 34 and self.y + bottom >= top:
                    level.squash[index] = 1.0
                    self._bounce(level, BOUNCE, playing)
                    self.vx += 240 * across
                    events.append((BOUNCED, (x, top)))
        elif self.y + bottom >= level.y + 30 and before + bottom <= level.y + 64:
            level.bend_speed += 9.0
            level.x = self.x
            self._bounce(level, 0.8 * BOUNCE, playing, 2)
            events.append((WEBBED, None))

    def _bounce(self, level, speed: float, playing: bool, count=MAX_BOUNCES) -> None:
        if playing:
            level.bounces += 1
            self.bounces += 1
            if level.bounces >= count:
                level.bounces = MAX_BOUNCES
        self.vy = -speed * (1 - 0.14 * level.bounces)
        self.squeeze_speed += 7.5

    # On a leaf

    def _roll(self, dt, steering, playing, events) -> None:
        level = self.level
        self.leaf_time += dt * playing
        toward = 1 if level.kind == ROUND else -level.side
        slope = level.slope(self.s)  # Positive: down toward the larger s
        late = ease(self.leaf_time, PATIENCE, PATIENCE + 2.5)
        force = SLIDE * slope + PUSH * (1 - 0.95 * late) * steering * toward
        if level.kind == ROUND and playing:
            if abs(self.s - 0.5) < 0.05 and self.leaf_time > 1.4:
                force += 160 if level.index % 2 else -160
            force *= 1.15
        elif playing:
            # A lazy child goes down too
            force += 40 + 420 * late
            if level.last and self.time > self.duration - LAST_ROLL:
                force += 1200
        speed = self.vx * toward
        speed = min(max(speed + force * dt, -0.7 * MAX_SLIDE), MAX_SLIDE)
        speed *= math.exp(-FRICTION * dt)
        if not playing:
            speed = 0.0
        self.s += speed * dt / level.length
        if level.kind == LEAF and self.s < 0.09:
            self.s, speed = 0.09, max(speed, 0.0)
        self.vx = speed * toward
        self.x = level.place_x(self.s)
        surface = level.y + level.depth(self.s)
        self.vy = (surface - self.radius * (1 - 0.3 * self.squeeze) - self.y) / dt
        self.vy = min(max(self.vy, -300.0), 320.0)
        self.y = surface - self.radius * (1 - 0.3 * self.squeeze)
        if level.insect and abs(level.insect[1] - self.s) < 0.07 and playing:
            self.riders.append(level.insect[0])
            events.append((BOARDED, level.insect[0]))
            level.insect = None
        if self.s > 0.97 or (level.kind == ROUND and self.s < 0.03):
            self.on_leaf = False
            self.squeeze_speed -= 5
            events.append((LEFT, None))
            if level.last:
                self._start_fall()
            else:
                self._next()

    # Dew

    def _swallow(self, events: list) -> None:
        for level in self.levels[max(0, self.current - 1) : self.current + 1]:
            held = self.on_leaf and level is self.level
            for bead in list(level.beads):
                if level.kind in (LEAF, ROUND):
                    near = held and abs(bead.x - self.s) * level.length < self.radius
                else:
                    far = math.hypot(bead.x - self.x, bead.y - self.y)
                    near = far < self.radius + bead.size + 14
                if near:
                    level.beads.remove(bead)
                    self.swallowed += 2 if bead.golden else 1
                    self.golden += bead.golden
                    self.squeeze_speed += 2.2
                    events.append((GOLDEN if bead.golden else SWALLOWED, bead))

    # The end

    def _start_fall(self) -> None:
        self.fall_time = 0.0
        self.fall_start = self.x, self.y
        self.nose = 360.0, self.y + LAST_FALL

    def _fall_slowly(self, dt, steering, events) -> None:
        if self.awake is not None:
            self.awake += dt
            if self.awake > 0.5 and self.awake - dt <= 0.5:
                events.append((WOKE, None))
            return
        self.fall_time += dt
        ratio = min(self.fall_time / FALL_TIME, 1.0)
        # Fast, then slow in the middle of the rainbow, then fast again
        y = ratio + 0.13 * math.sin(2 * math.pi * ratio)
        x0, y0 = self.fall_start
        before = self.y
        self.y = y0 + (self.nose[1] - y0) * y
        self.vy = (self.y - before) / max(dt, 1e-3)
        self.vx = approach(self.vx, 90 * steering, dt, 0.4)
        drift = 46 * math.sin(4.2 * ratio) * math.sin(math.pi * ratio)
        target = x0 + (self.nose[0] - x0) * ease(ratio, 0, 0.8) + drift
        target = min(max(target + self.vx * (1 - ratio), MARGIN), WIDTH - MARGIN)
        self.x = approach(self.x, target, dt, 0.12)
        if ratio >= 1:
            self.awake = 0.0
            self.x = self.nose[0]
            events.append((PLOP, None))


def rotate(x: float, y: float, degrees: float) -> Tuple[float, float]:
    turn = math.radians(degrees)
    return x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(
        turn
    )

"""Simulation of the sledge going down the snowy hills. No graphics here.

The slope is a list of short segments, with a curvature and a height. Its section looks like
a half-pipe: flat in the middle, with a bank on each side. x = 0 is the center.
"""

import math
import random
from collections import deque
from typing import List, NamedTuple, Optional, Sequence, Tuple

SEGMENT = 5.0  # Length
SPEED = 44.0  # units per second
FLOOR = 9.0  # Half of the width of the flat part
BANK_WIDTH, BANK_HEIGHT = 6.5, 5.0
MAX_X = 12.5  # A bit on the banks
STEEPNESS = 0.28  # Mean slope
VISIBLE_AFTER_END = 90  # segments

FISH, BABY, SNOWMAN, HEAP = "fish", "baby", "snowman", "heap"
# Events returned by Slope.update, with the FISH, BABY, SNOWMAN and HEAP which are reached
JUMP, LAND, TRICK, TURBO, ARRIVAL = "jump", "land", "trick", "turbo", "arrival"
DAY, SUNSET, NIGHT = range(3)

REACH = {FISH: 4.5, BABY: 5.0, SNOWMAN: 3.6, HEAP: 3.6}  # Along x
HELP = 1.5  # More reach for each missed baby
FISH_FOR_TURBO = 5
TURBO_DURATION = 2.5  # seconds
SNOWY_DURATION = 1.2
TRICK_DURATION = 0.9
NUM_HATS = 6
BABY_GAP, TRAIN_LENGTH = 1.7, 9.0

JUMPS = (0.19, 0.45, 0.56, 0.75)  # Relative to the length of the slope
LONG_JUMPS = (0.1, 0.19, 0.25, 0.42, 0.5, 0.58, 0.75, 0.83)
TUNNELS = ((0.29, 0.35), (0.63, 0.69))
FINAL_LENGTH = 425.0  # Giant jump and village
RAMP = (0.5, 1.4, 2.6, 4.0)  # Heights of the segments before a jump


class Jump(NamedTuple):
    start: float
    length: float
    height: float
    giant: bool = False

    def contains(self, position: float) -> bool:
        return self.start <= position < self.start + self.length


class Item:
    def __init__(self, kind: str, position: float, x: float, height: float = 0.0):
        self.kind, self.position, self.x, self.height = kind, position, x, height
        self.hat = 0  # Of the babies


def bank_height(x: float) -> float:
    return BANK_HEIGHT * (max(abs(x) - FLOOR, 0.0) / BANK_WIDTH) ** 2


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


class Slope:
    def __init__(self, duration: float):
        self.duration = duration
        self.length = duration * SPEED  # The village is there
        long = duration > 80
        self.num_babies = 10 if long else 6
        self.valley_start = self._snap(1 - FINAL_LENGTH / self.length)
        self.curves: List[float] = []
        self.heights: List[float] = []
        self._build_slope()
        self.tunnels = [(self._snap(start), self._snap(end)) for start, end in TUNNELS]
        jumps = LONG_JUMPS if long else JUMPS
        self.jumps = [Jump(self._snap(ratio), 75.0, 8.0) for ratio in jumps]
        self.jumps.append(Jump(self.valley_start, 210.0, 9.0, giant=True))
        for jump in self.jumps:
            self._build_ramp(jump)
        self.items: List[Item] = []
        self._place_items()
        self.position = 0.0
        self.speed = 0.0
        self.x = 0.0
        self.tilt = 0.0  # -1 to 1
        self.tuck = 0.0  # On the belly
        self.altitude = self.height(0.0)
        self.jump: Optional[Jump] = None
        self.trick = 0.0  # Remaining time
        self.tricks = 0
        self.turbo = self.snowy = 0.0
        self.fish = self.babies = self.missed = 0
        self.time = 0.0
        self.arrived = False
        self.trail = deque([(0.0, 0.0, 0.0)], maxlen=200)  # position, x, air

    def _snap(self, ratio: float) -> float:
        """Beginning of a segment"""
        return round(ratio * self.length / SEGMENT) * SEGMENT

    def _build_slope(self) -> None:
        total = int(self.length / SEGMENT) + VISIBLE_AFTER_END
        side = random.choice((-1, 1))
        self.curves += [0.0] * 12
        while len(self.curves) < total:
            strength = side * random.uniform(0.016, 0.036)
            side = -side
            size = random.randint(24, 40)
            self.curves += [
                strength * math.sin(math.pi * i / size) ** 2 for i in range(size)
            ]
            self.curves += [0.0] * random.randint(0, 6)
        arrival = self.valley_start / SEGMENT + 42
        for index in range(int(arrival) - 50, len(self.curves)):
            self.curves[index] = 0.0  # A straight line to the village
        height, phase = 0.0, random.uniform(0, 2 * math.pi)
        for index in range(len(self.curves)):
            waves = 0.17 * math.sin(index / 7.5 + phase)
            waves += 0.1 * math.sin(index / 4.1 + 2 * phase)
            flat = min(max((index - arrival) / 12, 0.0), 0.85)
            self.heights.append(height)
            height -= (STEEPNESS + waves) * (1 - flat) * SEGMENT

    def _build_ramp(self, jump: Jump) -> None:
        lip = int(jump.start / SEGMENT)
        for before, height in enumerate(reversed(RAMP)):
            self.heights[lip - before] += height

    def _place_items(self) -> None:
        """A bit of everything, alternately on each side: this is a slalom"""
        for jump in self.jumps:
            for step in range(5):
                ratio = (step + 1) / 6
                position = jump.start + ratio * jump.length
                air = self._path_altitude(jump, position) - self.height(position)
                self.items.append(Item(FISH, position, 0.0, air + 2.0))
        cycle = (FISH, BABY, SNOWMAN, FISH, HEAP)
        side = random.choice((-1, 1))
        position = 75.0
        step = 0
        while position < self.jumps[-1].start - 40:
            kind = cycle[step % len(cycle)]
            if self._is_free(position, kind):
                self._place(kind, position, side)
                side = -side
                step += 1
                position += 46
            else:
                position += 10

    def _is_free(self, position: float, kind: str) -> bool:
        for jump in self.jumps:
            if jump.start - 50 < position < jump.start + jump.length + 12:
                return False
        return kind in (FISH, BABY) or not self.in_tunnel(position, 20)

    def _place(self, kind: str, position: float, side: int) -> None:
        if kind == FISH:
            for step in range(5):
                x = side * 9.5 * math.sin(math.pi * (step + 1) / 6)
                self.items.append(Item(FISH, position + 6.5 * step, x, 1.0))
        elif kind == HEAP:
            for x in (-5.5, 0.0, 5.5):
                self.items.append(Item(HEAP, position + abs(x), x + side * 2))
        else:
            item = Item(kind, position, side * random.uniform(6.0, 8.0))
            item.hat = sum(i.kind == kind for i in self.items) % NUM_HATS
            self.items.append(item)

    def height(self, position: float) -> float:
        index, ratio = divmod(max(position, 0.0) / SEGMENT, 1.0)
        low, high = self.heights[int(index)], self.heights[int(index) + 1]
        return low + (high - low) * ratio

    def curve(self, position: float) -> float:
        return self.curves[int(max(position, 0.0) / SEGMENT)]

    def in_tunnel(self, position: float, margin: float = 0.0) -> bool:
        return any(a - margin <= position < b + margin for a, b in self.tunnels)

    def mood(self, position: float) -> int:
        """The light changes in the middle of the tunnels"""
        return sum(position >= (start + end) / 2 for start, end in self.tunnels)

    @property
    def valley(self) -> Tuple[float, float]:
        """Without any ground"""
        giant = self.jumps[-1]
        return giant.start, giant.start + giant.length - 3 * SEGMENT

    @property
    def air(self) -> float:
        """Height above the ground"""
        return max(self.altitude - self.height(self.position), 0.0)

    def _path_altitude(self, jump: Jump, position: float) -> float:
        ratio = (position - jump.start) / jump.length
        start, end = self.height(jump.start), self.height(jump.start + jump.length)
        arc = 4 * jump.height * ratio * (1 - ratio)
        return start + (end - start) * ratio + arc

    def next_jump(self) -> Optional[Jump]:
        ahead = [jump for jump in self.jumps if jump.start >= self.position]
        return ahead[0] if ahead else None

    def passengers(self) -> Sequence[Tuple[float, float, float]]:
        """Position, x and height above the ground of the babies behind the sledge"""
        gap = min(BABY_GAP, TRAIN_LENGTH / max(self.babies, 1))
        places = []
        trail = reversed(self.trail)
        point = next(trail)
        for index in range(self.babies):
            position = self.position - 2.6 - index * gap
            while point[0] > position:
                following = next(trail, None)
                if following is None:
                    break
                point = following
            places.append((position, point[1], point[2]))
        return places

    def update(
        self,
        dt: float,
        steering: float = 0.0,
        tuck: float = 0.0,
        arms: bool = False,
        playing: bool = True,
    ) -> List[Tuple[str, Optional[Item]]]:
        """Move everything.

        Args:
            steering: where to go, from -1 (left) to 1 (right)
            tuck: 0 to 1, to go faster
            arms: raised or open, for the tricks in the air
            playing: False to stop, unless the sledge is flying
        """
        events: List[Tuple[str, Optional[Item]]] = []
        moving = playing or self.jump is not None
        if moving:
            self.time += dt
        self.turbo = max(0.0, self.turbo - dt)
        self.snowy = max(0.0, self.snowy - dt)
        self.tuck = approach(self.tuck, tuck if playing else 0.0, dt, 0.1)
        self._slide(dt, moving)
        self._steer(dt, steering if playing else self.x / MAX_X)
        self._fly(dt, arms and playing, events)
        self.trail.append((self.position, self.x, self.air))
        if playing:
            self._reach_items(dt, events)
        if not self.arrived and self.position >= self.length - 45:
            self.arrived = True
            events.append((ARRIVAL, None))
        return events

    def _slide(self, dt: float, moving: bool) -> None:
        left = self.length - self.position
        # On time at the village, even after a lot of turbos
        time_left = max(self.duration - self.time, 1.0)
        speed = min(max(left / time_left, 0.85 * SPEED), 1.15 * SPEED)
        if self.jump is None:
            speed *= 1 + 0.3 * max(self.tuck, min(self.turbo, 1.0))
            speed *= 1 - 0.3 * min(self.snowy / SNOWY_DURATION, 1.0) ** 2
        if self.arrived:  # Slows down in the village
            speed = max(0.0, 1.1 * (left - 8))
        elif not moving:
            speed = 0.0
        self.speed = approach(self.speed, speed, dt, 0.35)
        self.position += self.speed * dt

    def _steer(self, dt: float, steering: float) -> None:
        target = min(max(steering, -1.0), 1.0) * MAX_X
        previous = self.x
        self.x = approach(self.x, target, dt, 0.16)
        sideways = (self.x - previous) / max(dt, 1e-3) / 26
        bank = 0.45 * math.copysign(min(bank_height(self.x) / 2, 1.0), self.x)
        turn = 7 * self.curve(self.position) * min(self.speed / SPEED, 1.0)
        tilt = min(max(sideways + turn - bank, -1.0), 1.0)
        self.tilt = approach(self.tilt, tilt, dt, 0.1)

    def _fly(self, dt: float, arms: bool, events: list) -> None:
        if self.jump is None:
            for jump in self.jumps:
                if jump.contains(self.position) and self.position < jump.start + 12:
                    self.jump = jump
                    self.tricks_before = self.tricks
                    events.append((JUMP, None))
        if self.jump is None:
            self.altitude = self.height(self.position)
        elif self.jump.contains(self.position):
            self.altitude = self._path_altitude(self.jump, self.position)
            end = self.jump.start + self.jump.length
            time_left = (end - self.position) / max(self.speed, 1.0)
            if arms and self.trick <= 0 and time_left > 0.5:
                self.trick = TRICK_DURATION
                self.tricks += 1
                events.append((TRICK, None))
        else:
            self.jump = None
            self.trick = 0.0
            self.altitude = self.height(self.position)
            events.append((LAND, None))
        self.trick = max(0.0, self.trick - dt)

    def _reach_items(self, dt: float, events: list) -> None:
        remaining = []
        for item in self.items:
            ahead = item.position - self.position
            reach = REACH[item.kind]
            if item.kind == BABY:
                if self.babies >= self.num_babies:
                    remaining.append(item)  # Just waves
                    continue
                reach += HELP * self.missed
            near = abs(item.x - self.x) < reach
            if near and item.kind == FISH and 0 < ahead < 16:
                item.x = approach(item.x, self.x, dt, 0.15)
            if ahead > 3.5:
                remaining.append(item)
            elif ahead > -4 and near and abs(item.height - self.air) < 7:
                events.append((item.kind, item))
                self._take(item, events)
            elif ahead > -25:
                remaining.append(item)
            elif item.kind == BABY:
                self.missed += 1
        self.items = remaining

    def _take(self, item: Item, events: list) -> None:
        if item.kind == FISH:
            self.fish += 1
            if self.fish % FISH_FOR_TURBO == 0:
                self.turbo = TURBO_DURATION
                events.append((TURBO, None))
        elif item.kind == BABY:
            self.babies += 1
            self.missed = 0
        else:
            self.snowy = SNOWY_DURATION

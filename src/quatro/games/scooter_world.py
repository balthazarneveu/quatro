"""Simulation of the scooter race in the town and in the park. No graphics here.

The position along the road is in world units. x = 0 is the center of the road, positive
on the right. The friends stay close to the player: nobody is ever left alone.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

from quatro.engine.smoothing import SmoothFollower

SEGMENT = 6.0  # Length of the pieces of the road
SPEED = 42.0  # units per second
ROAD_WIDTH = 11.0  # From the center to the side
MAX_X = 8.5
FINALE = 6.5  # seconds, after the finish line: podium
BRAKING = 1.5  # seconds, after the finish line
BOOST, BOOST_DURATION = 0.4, 1.5  # Added speed, seconds
RAMP_LENGTH, RAMP_HEIGHT, RAMP_WIDTH = 7.0, 2.4, 4.6  # Width: from the center
HOP, BIG_HOP, FREE_HOP = (42.0, 6.0), (60.0, 9.5), (26.0, 3.4)  # Length, height
WISH_MEMORY = 1.0  # seconds. The arms can go up before the ramp
LAST_TRICK = 0.7  # The arms can go up until this part of the hop
MAGNET_DISTANCE, MAGNET_X = 40.0, 3.8
COLLECT_X, COLLECT_HEIGHT = 3.6, 5.0
IDLE_DELAY = 5.0  # seconds
COMBO_DELAY = 1.0
TOWN, PARK, SQUARE = range(3)  # Landscapes
PARK_START, SQUARE_START = 0.34, 0.72  # Relative to the length of the race

# Kinds of items, which are also the events when the player reaches them
STAR, RAMP, PAD, PUDDLE = "star", "ramp", "pad", "puddle"
# Other events of Race.update
HOP_START, TRICK, LAND, OVERTAKE, FINISH = "hop", "trick", "land", "overtake", "finish"
WEIGHTS = {STAR: 1.0, RAMP: 2.0, PAD: 2.0, TRICK: 2.0}
GOOD_MERIT = 0.8  # Part of the things to collect, enough to be the first one
THRESHOLDS = (0.2, 0.45, 0.7)  # Standing needed to overtake each friend


@dataclass
class Item:
    kind: str
    position: float
    x: float
    height: float = 0.0


@dataclass
class Hop:
    start: float
    length: float
    peak: float
    big: bool = False
    trick: bool = True  # False: small one, without a ramp

    def ratio(self, position: float) -> float:
        return (position - self.start) / self.length

    def height(self, position: float) -> float:
        return self.peak * math.sin(math.pi * min(max(self.ratio(position), 0.0), 1.0))


class Rival:
    """A friend. gap: distance ahead of the player"""

    def __init__(self, index: int, gap: float, x: float):
        self.index = index
        self.gap = gap
        self.x = self.lane = x
        self.tilt = 0.0
        self.height = 0.0
        self.hop: Optional[Hop] = None
        self.splashed = False  # During one frame
        self._follower = SmoothFollower(0.5)

    def target_gap(self, standing: float, progress: float, position: float) -> float:
        """Ahead at the beginning, then behind, one friend after the other"""
        order = math.tanh((THRESHOLDS[self.index] - standing) / 0.08)
        distance = 12 + 6 * self.index if order > 0 else 6.5 + self.index
        wave = math.sin(position / (105 + 19 * self.index) + 2.1 * self.index)
        calm = min(1.0, max(0.0, (0.97 - progress) / 0.12))  # No surprise at the end
        return distance * order + 7.5 * wave * calm

    def update(self, dt: float, race: "Race", playing: bool) -> None:
        before = race.position + self.gap
        if playing:
            target = self.target_gap(race.standing, race.progress, race.position)
            move = min(max(0.9 * (target - self.gap), -11.0), 11.0)
            self.gap += move * dt
        position = race.position + self.gap
        wanted = self.lane + 2.2 * math.sin(position / 60 + 2 * self.index)
        if abs(self.gap) < 13 and abs(wanted - race.x) < 5:  # Leaves some room
            side = 1 if self.x > race.x else -1
            if abs(race.x + 5 * side) > MAX_X + 1:
                side = -side
            wanted = race.x + 5 * side
        for other in race.rivals:
            if other is not self and abs(other.gap - self.gap) < 8:
                dx = self.x - other.x
                if abs(dx) < 4.5:
                    wanted += 4.5 * (1 if (dx or self.index - other.index) > 0 else -1)
        wanted = min(max(wanted, -ROAD_WIDTH + 1.5), ROAD_WIDTH - 1.5)
        x = self._follower.update(self.x, wanted, dt)
        speed = (x - self.x) / dt if dt > 0 else 0.0
        self.tilt = min(max(speed / 12, -1.0), 1.0)
        self.x = x
        self.splashed = False
        for item in race.obstacles:
            if before < item.position <= position and self.hop is None:
                if item.kind == RAMP and abs(x - item.x) < RAMP_WIDTH:
                    self.hop = Hop(position, *HOP)
                elif item.kind == PUDDLE and abs(x - item.x) < 3.5:
                    self.splashed = True
        self.height = self.hop.height(position) if self.hop else 0.0
        if self.hop and self.hop.ratio(position) >= 1:
            self.hop = None


class Race:
    def __init__(self, duration: float):
        self.length = SPEED * (duration - FINALE)
        self.position = 0.0
        self.x = 0.0
        self.velocity_x = 0.0
        self.height = 0.0
        self.speed = 0.0
        self.boost = 0.0  # Remaining time
        self.hop: Optional[Hop] = None
        self.items: List[Item] = []
        self._build()
        self.obstacles = [item for item in self.items if item.kind in (RAMP, PUDDLE)]
        self.pads = [item for item in self.items if item.kind == PAD]
        self.stars = self.tricks = 0
        self.num_stars = sum(item.kind == STAR for item in self.items)
        self.gained = self.possible = 0.0
        self.combo, self.combo_age = 0, COMBO_DELAY
        self.idle = 0.0
        self.wish = 0.0
        self.arms_were_up = False
        self.after_finish = 0.0  # seconds
        self.finished = False
        self.rivals = [Rival(0, 7.0, -6.6), Rival(1, 7.0, 6.6), Rival(2, 17.0, 1.0)]
        self.rank = 4
        self._follower = SmoothFollower(0.2)
        self._height_follower = SmoothFollower(0.08)

    # The road

    @staticmethod
    def curve(position: float) -> float:
        wave = math.sin(position / 151) + 0.8 * math.sin(position / 83 + 1)
        return 0.02 * wave * min(1.0, max(position - 60, 0.0) / 200)

    @staticmethod
    def ground(position: float) -> float:
        wave = 4.5 * math.sin(position / 88) + 2.5 * math.sin(position / 53 + 2)
        return wave * min(1.0, max(position, 0.0) / 200)

    def landscape(self, position: float) -> int:
        ratio = position / self.length
        return TOWN if ratio < PARK_START else PARK if ratio < SQUARE_START else SQUARE

    def _build(self) -> None:
        """Pieces of road one after the other, always in another order"""
        pieces = (self._add_ramp, self._add_pads, self._add_puddles, self._add_wave)
        position, side = 3.2 * SPEED, random.choice((-1, 1))
        position = self._add_wave(position, side) + 24
        position = self._add_ramp(position, 0) + 24  # Nobody can miss the first one
        bag: list = []
        while position < self.length - 190:
            if not bag:
                bag = random.sample(pieces, len(pieces)) + [self._add_ramp]
            side = -side
            place = 0 if random.random() < 0.3 else side
            position = bag.pop()(position, place) + 24
        self.items.sort(key=lambda item: item.position)

    def _add_line(self, position, start, end, count, step=10.0) -> float:
        for index in range(count):
            ratio = index / max(count - 1, 1)
            x = start + (end - start) * (1 - math.cos(math.pi * ratio)) / 2
            self.items.append(Item(STAR, position + step * index, x))
        return position + step * count

    def _add_wave(self, position: float, side: int) -> float:
        side = side or 1
        position = self._add_line(position, 0, 6.5 * side, 5)
        return self._add_line(position, 6.5 * side, -3.0 * side, 5)

    def _add_ramp(self, position: float, side: int) -> float:
        x = 5.2 * side
        position = self._add_line(position, x, x, 3)
        self.items.append(Item(RAMP, position + 8, x))
        hop = Hop(position + 8, *HOP)
        for ratio in (0.3, 0.5, 0.7):
            place = hop.start + ratio * hop.length
            self.items.append(Item(STAR, place, x, hop.height(place)))
        return hop.start + BIG_HOP[0] + 6

    def _add_pads(self, position: float, side: int) -> float:
        x = 5.5 * side
        self.items.append(Item(PAD, position + 12, x))
        return self._add_line(position + 28, x, -x / 2, 6, 12.0)

    def _add_puddles(self, position: float, side: int) -> float:
        side = side or -1
        for index in range(3):
            x = side * (5.0 if index % 2 else -5.0)
            self.items.append(Item(PUDDLE, position + 30 * index + 8, x))
            self._add_line(position + 30 * index, -0.9 * x, -0.9 * x, 2)
        return position + 90

    @property
    def progress(self) -> float:
        return min(self.position / self.length, 1.0)

    @property
    def merit(self) -> float:
        """Part of the things already collected"""
        return self.gained / max(self.possible, 1.0)

    @property
    def standing(self) -> float:
        """0 to 1. The friends are overtaken one after the other, until the last part"""
        return min(self.merit / GOOD_MERIT, 1.0) * min(self.progress / 0.85, 1.0)

    @property
    def ranking(self) -> List[int]:
        """-1 = the player, or the index of a friend. The first one comes first"""
        gaps = [(0.0, -1)] + [(rival.gap, rival.index) for rival in self.rivals]
        return [index for _, index in sorted(gaps, key=lambda gap: -gap[0])]

    def next_ramp(self) -> Optional[Item]:
        ramps = (item for item in self.obstacles if item.kind == RAMP)
        return next((r for r in ramps if r.position > self.position), None)

    def update(
        self, dt: float, side: float = 0.0, arms: bool = False, playing: bool = True
    ) -> List[Tuple[str, Optional[Item]]]:
        """Move everybody.

        Args:
            side: from -1 (left) to 1 (right), place of the player
            arms: arms up, or jump
            playing: False to stay stopped
        """
        events: List[Tuple[str, Optional[Item]]] = []
        self.boost = max(0.0, self.boost - dt)
        target, reaction = SPEED if playing else 0.0, 2.0
        if self.boost > 0:
            target *= 1 + BOOST
        if self.hop is not None:
            target = max(target, SPEED)  # Never stopped in the air
        if self.finished:
            self.after_finish += dt
            target, reaction = 0.0, 1.6
        self.speed += (target - self.speed) * min(1.0, reaction * dt)
        previous = self.position
        self.position += self.speed * dt
        if playing and not self.finished:
            self._move_aside(dt, side)
        self._fly(dt, arms and playing, previous, events)
        if playing and not self.finished:
            self._reach(dt, previous, events)
        for rival in self.rivals:
            rival.update(dt, self, playing and not self.finished)
        if not self.finished:
            rank = 1 + sum(rival.gap > 0 for rival in self.rivals)
            if rank < self.rank:
                events.append((OVERTAKE, None))
            self.rank = rank
            if self.position >= self.length:
                self.finished = True
                events.append((FINISH, None))
        return events

    def _move_aside(self, dt: float, side: float) -> None:
        target = min(max(side, -1.0), 1.0) * MAX_X
        x = self._follower.update(self.x, target, dt)
        if dt > 0:
            self.velocity_x = (x - self.x) / dt
        self.x = x
        self.idle = 0.0 if abs(self.velocity_x) > 2.5 else self.idle + dt

    def _fly(self, dt: float, arms: bool, previous: float, events: list) -> None:
        self.wish = WISH_MEMORY if arms else max(0.0, self.wish - dt)
        raised = arms and not self.arms_were_up
        self.arms_were_up = arms
        if self.hop is None:
            for item in self.obstacles:
                if item.kind == RAMP and previous < item.position <= self.position:
                    if abs(item.x - self.x) < RAMP_WIDTH:
                        self.hop = Hop(self.position, *HOP)
                        self._gain(RAMP)
                        events.append((HOP_START, item))
            ramp = self.next_ramp()
            near = ramp is not None and ramp.position - self.position < 45
            if self.hop is None and raised and not near:
                self.hop = Hop(self.position, *FREE_HOP, trick=False)
                events.append((HOP_START, None))
        hop = self.hop
        if hop and hop.trick and not hop.big and self.wish > 0:
            if hop.ratio(self.position) < LAST_TRICK:
                hop.length, hop.peak = BIG_HOP
                hop.big = True
                self.tricks += 1
                self._gain(TRICK)
                events.append((TRICK, None))
        target = hop.height(self.position) if hop else 0.0
        self.height = self._height_follower.update(self.height, target, dt)
        if hop and hop.ratio(self.position) >= 1:
            self.hop = None
            events.append((LAND, None))

    def _gain(self, kind: str) -> None:
        self.gained += WEIGHTS[kind]

    def _reach(self, dt: float, previous: float, events: list) -> None:
        self.combo_age += dt
        # The stars come to somebody who does not move
        help_ = min(max(self.idle / IDLE_DELAY - 1, 0.0), 0.2)
        kept = []
        for item in self.items:
            distance = item.position - self.position
            if item.kind != STAR:
                if distance > -30:
                    kept.append(item)
                if previous < item.position <= self.position:
                    self._touch(item, events)
                continue
            if 0 < distance < MAGNET_DISTANCE:
                dx = self.x - item.x
                if abs(dx) < MAGNET_X * (1 + help_):
                    item.x += dx * min(1.0, 4 * dt)
                if abs(self.height - item.height) < 2 * COLLECT_HEIGHT:
                    item.height += (self.height - item.height) * min(1.0, 5 * dt)
            if distance > 0:
                kept.append(item)
                continue
            if previous < item.position:
                self.possible += WEIGHTS[STAR]
            near = abs(self.height - item.height) < COLLECT_HEIGHT
            if near and abs(self.x - item.x) < COLLECT_X:
                self.stars += 1
                self._gain(STAR)
                self.combo = self.combo + 1 if self.combo_age < COMBO_DELAY else 1
                self.combo_age = 0.0
                events.append((STAR, item))
            elif distance > -12:
                kept.append(item)  # Still visible
        self.items = kept

    def _touch(self, item: Item, events: list) -> None:
        if item.kind == RAMP:
            self.possible += WEIGHTS[RAMP]
        elif item.kind == PAD:
            self.possible += WEIGHTS[PAD]
            if self.hop is None and abs(item.x - self.x) < 4.6:
                self.boost = BOOST_DURATION
                self._gain(PAD)
                events.append((PAD, item))
        elif self.hop is None and abs(item.x - self.x) < 3.8:
            events.append((PUDDLE, item))

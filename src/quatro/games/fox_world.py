"""A fox goes up a mountain river, from stone to stone, up to its source. No graphics here.

x: from the middle of the river, d: distance along the river. In pixels, for a screen of
720 x 1280. Nobody loses: the fox also finds its way alone.
"""

import math
import random
from typing import List, Optional, Tuple

STONE, SAND, LEAF, FALL = range(4)  # Places
SIT, HOP, RUN, LEAP, CLIMB, SHELTER, SHAKE, OPENING, REUNION = range(9)  # Fox
FROG, HEDGEHOG, SQUIRREL, DUCKLING = range(4)
REACH = 165.0  # Largest x of the stones
ROW = 150.0  # Between two rows of stones
HOP_TIME, HOP_HEIGHT = 0.62, 62.0
PAUSE = 0.24  # Before the next hop
RUN_SPEED = 290.0
LEAP_TIME, CLIMB_TIME = 1.05, 1.7
WAIT = 1.9  # seconds, in front of a waterfall: then the fox climbs on the side
EARLY = 1.6  # A jump made before the waterfall still counts
SHOWER = 5.6  # seconds under the leaf
LAZY_SHAKE = 3.4  # The fox shakes itself anyway
SHAKE_EFFORT = 1.0  # seconds of moving
OPEN_EFFORT = 2.2  # seconds with open arms
OPEN_PATIENCE = 5.0
REUNION_TIME = 4.2
LEAF_HEIGHT = 190.0
# Events
LANDED, GOLD, FRIEND, JUMPED, CLIMBED, TOP, RAIN, SNUGGLE = (
    "landed",
    "gold",
    "friend",
    "jumped",
    "climbed",
    "top",
    "rain",
    "snuggle",
)
SUN, SHAKING, SHOOK, ARRIVED, OPENED, MET = (
    "sun",
    "shaking",
    "shook",
    "arrived",
    "opened",
    "met",
)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


class Row:
    """Stones side by side, or a single place"""

    def __init__(self, kind: int, d: float, places: List[float], climb: float = 0.0):
        self.kind, self.d, self.places = kind, d, places
        self.climb = climb  # Height of the waterfall just before it
        self.gold: Optional[int] = None  # Index of the place of a golden leaf
        self.friend: Optional[int] = None
        self.friend_place = 0.0
        self.rain = 0  # 1: the rain starts here

    def nearest(self, x: float) -> int:
        return min(range(len(self.places)), key=lambda i: abs(self.places[i] - x))


class Friend:
    """Follows the fox on the stones behind it"""

    def __init__(self, kind: int, rank: int, x: float, d: float, row: int):
        self.kind, self.rank = kind, rank
        self.x, self.d, self.height, self.side = x, d, 0.0, 1
        self.row = row
        self.start = self.end = (x, d)
        self.time = self.duration = 0.0

    @property
    def moving(self) -> bool:
        return self.time < self.duration

    def go(self, x: float, d: float) -> None:
        self.start, self.end, self.time = (self.x, self.d), (x, d), 0.0
        self.duration = 0.5 + 0.0007 * abs(d - self.d)
        if abs(x - self.x) > 4:
            self.side = 1 if x > self.x else -1

    def update(self, dt: float) -> None:
        if not self.moving:
            self.height = 0.0
            return
        self.time = min(self.time + dt, self.duration)
        ratio = self.time / self.duration
        (x1, d1), (x2, d2) = self.start, self.end
        self.x, self.d = x1 + (x2 - x1) * ratio, d1 + (d2 - d1) * ratio
        self.height = 4 * (40 + 0.12 * abs(d2 - d1)) * ratio * (1 - ratio)


class River:
    def __init__(self, duration: float):
        self.duration = duration
        self.rows: List[Row] = []
        self.falls: List[Tuple[float, float]] = []  # Foot of a waterfall, height
        self._build(long=duration > 80)
        self.time = self.clock = 0.0
        self.row = 0  # Where the fox is
        self.place = 0
        first = self.rows[0]
        self.x, self.d, self.height = first.places[0], first.d, 0.0
        self.side = 1  # Direction of the fox
        self.state, self.state_time = SIT, 0.0
        self.pause = 1.2
        self.start = self.end = (self.x, self.d)
        self.duration_move = HOP_TIME
        self.target: Optional[Tuple[int, int]] = None  # Next row and place
        self.wish = 0.0
        self.rain = 0.0  # 0 to 1
        self.raining = False
        self.rainbow = 0.0
        self.wet = 0.0
        self.snuggle = 0.0
        self.snuggled = False
        self.effort = 0.0
        self.opening = 0.0  # Of the large waterfall, 0 to 1
        self.friends: List[Friend] = []
        self.golds = self.leaps = self.climbs = 0
        self.met = False

    # The river

    def _build(self, long: bool) -> None:
        self._next_d = 0.0
        self._add(STONE, [0.0])
        story = [6, "fall", 4, "rain", 5, "fall", 5, "fall", 3]
        if long:
            story = [8, "fall", 5, "rain", 6, "fall", 7, "fall", 6, "rain", 7, "fall"]
            story += [8, "fall", 4]
        heights = iter((210.0, 270.0, 340.0, 260.0, 380.0))
        side = random.choice((-1, 1))
        friends = [FROG, HEDGEHOG, SQUIRREL, DUCKLING]
        for item in story:
            if item == "fall":
                self._waterfall(next(heights))
                self._sand(side)
                side = -side
            elif item == "rain":
                self._add(LEAF, [0.0], 190.0)
            else:
                self._stones(item)
                if friends:
                    row = self.rows[-2]
                    row.friend = friends.pop(0)
                    side_of_friend = random.choice((-1, 1))  # No stone there
                    row.friend_place = 212.0 * side_of_friend
                    row.places = [-150.0 * side_of_friend, 20.0 * side_of_friend]
                    row.gold = random.randrange(2)
        leaves = [i for i, row in enumerate(self.rows) if row.kind == LEAF]
        for index in leaves:  # It rains a bit before the shelter
            self.rows[index - 2].rain = 1
        self._add(FALL, [0.0], 190.0)
        self.length = self.rows[-1].d

    def _add(self, kind: int, places: List[float], gap=ROW, climb=0.0) -> Row:
        self._next_d += gap if self.rows else 0.0
        row = Row(kind, self._next_d, places, climb)
        self.rows.append(row)
        return row

    def _stones(self, count: int) -> None:
        for _ in range(count):
            shift = random.uniform(-16, 16)
            places = random.choice(
                ((-150, 20), (-20, 150), (-165, 0, 165), (-120, 120))
            )
            places = [x + shift for x in places]
            places = [min(max(x, -REACH), REACH) for x in places]
            row = self._add(STONE, places)
            row.gold = random.randrange(len(places))

    def _waterfall(self, height: float) -> None:
        self._add(STONE, [random.choice((-60.0, 0.0, 60.0))], 165.0)
        self.falls.append((self._next_d + 62, height))
        self._add(STONE, [0.0], height + 150, climb=height)

    def _sand(self, side: int) -> None:
        """A beach: the fox runs across the river"""
        self._add(SAND, [-175.0 * side], 130.0)
        self._add(SAND, [175.0 * side], 235.0)

    # The fox

    @property
    def progress(self) -> float:
        return min(self.d / self.length, 1.0)

    @property
    def finished(self) -> bool:
        return self.state == REUNION and self.state_time > REUNION_TIME

    @property
    def here(self) -> Row:
        return self.rows[self.row]

    @property
    def aim(self) -> Optional[Tuple[float, float]]:
        """Place where the fox is about to go"""
        if self.target is None:
            return None
        row, place = self.target
        return self.rows[row].places[place], self.rows[row].d

    def _enter(self, state: int) -> None:
        self.state, self.state_time = state, 0.0

    def update(
        self,
        dt: float,
        side: float = 0.0,
        jump: bool = False,
        crouch: float = 0.0,
        moving: float = 0.0,
        opened: float = 0.0,
        playing: bool = True,
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            side: -1 (left) to 1, where the child is
            jump: or when the arms go up
            moving: 0 to 1, shaking the body
            opened: 0 to 1, arms wide open
        """
        events: List[Tuple[str, object]] = []
        self.clock += dt
        self.wish = EARLY if jump and playing else max(0.0, self.wish - dt)
        if playing or self.state in (HOP, RUN, LEAP, CLIMB):
            self.time += dt
            self.state_time += dt
            self._choose(side)
            if self.state == SIT:
                self._sit(events)
            elif self.state in (HOP, RUN, LEAP, CLIMB):
                self._move(events)
            elif self.state == SHELTER:
                self._hide(dt, crouch, events)
            elif self.state == SHAKE:
                self._shake(dt, moving, events)
            elif self.state == OPENING:
                self._open(dt, opened, events)
        self._change_weather(dt)
        self._follow(dt)
        return events

    def _choose(self, side: float) -> None:
        if self.state != SIT or self.row + 1 >= len(self.rows):
            self.target = None
            return
        index = self.row + 1
        self.target = index, self.rows[index].nearest(side * REACH)

    def _sit(self, events: list) -> None:
        if self.state_time < self.pause or self.target is None:
            return
        row = self.rows[self.target[0]]
        if row.climb:
            if self.wish > 0:
                self.wish = 0.0
                self.leaps += 1
                self._go(LEAP, LEAP_TIME)
                events.append((JUMPED, None))
            elif self.state_time > WAIT:
                self.climbs += 1
                self._go(CLIMB, CLIMB_TIME)
                events.append((CLIMBED, None))
        elif row.kind == SAND and self.here.kind == SAND:
            far = math.hypot(row.places[0] - self.x, row.d - self.d)
            self._go(RUN, far / RUN_SPEED)
        else:
            self._go(HOP, HOP_TIME)

    def _go(self, state: int, duration: float) -> None:
        self._enter(state)
        index, place = self.target
        row = self.rows[index]
        self.start = self.x, self.d
        self.end = row.places[place], row.d
        self.duration_move = duration
        if abs(self.end[0] - self.x) > 12:
            self.side = 1 if self.end[0] > self.x else -1
        self.next = index, place

    def _move(self, events: list) -> None:
        ratio = min(self.state_time / self.duration_move, 1.0)
        (x1, d1), (x2, d2) = self.start, self.end
        if self.state == CLIMB:  # On the rocks of the side, then back
            bank = 150 * (1 if x1 + x2 >= 0 else -1)
            self.side = 1 if bank > 0 else -1
            self.x = x1 + (x2 - x1) * ratio + bank * math.sin(math.pi * ratio)
            steps = 5 * ratio  # Little by little
            step = int(steps) + ease(steps - int(steps), 0.15, 0.85)
            self.d = d1 + (d2 - d1) * min(step / 5, 1.0)
            self.height = 14 * abs(math.sin(5 * math.pi * ratio))
        else:
            self.x, self.d = x1 + (x2 - x1) * ratio, d1 + (d2 - d1) * ratio
            high = {HOP: HOP_HEIGHT, LEAP: 150.0, RUN: 0.0}[self.state]
            self.height = 4 * high * ratio * (1 - ratio)
        if ratio >= 1:
            self._land(events)

    def _land(self, events: list) -> None:
        climbing = self.state in (LEAP, CLIMB)
        running = self.state == RUN
        self.row, self.place = self.next
        self.height = 0.0
        row = self.here
        self._enter(SIT)
        self.pause = 0.03 if row.kind == SAND else PAUSE
        events.append((TOP if climbing else LANDED, running))
        if row.gold == self.place:
            row.gold = None
            self.golds += 1
            events.append((GOLD, None))
        if row.friend is not None:
            friend = Friend(
                row.friend, len(self.friends), row.friend_place, row.d, self.row
            )
            self.friends.append(friend)
            row.friend = None
            events.append((FRIEND, friend.kind))
        if row.rain and not self.raining:
            self.raining = True
            events.append((RAIN, None))
        if row.kind == LEAF:
            self._enter(SHELTER)
            self.snuggle, self.snuggled = 0.0, False
        elif row.kind == FALL:
            self._enter(OPENING)
            events.append((ARRIVED, None))

    def _hide(self, dt: float, crouch: float, events: list) -> None:
        self.snuggle = approach(self.snuggle, float(crouch > 0.4), dt, 0.25)
        if self.snuggle > 0.7 and not self.snuggled:
            self.snuggled = True
            events.append((SNUGGLE, None))
        if self.state_time > SHOWER:
            self.raining = False
            self.effort = 0.0
            self._enter(SHAKE)
            events.append((SUN, None))

    def _shake(self, dt: float, moving: float, events: list) -> None:
        if self.state_time < 0.7:
            return
        lazy = self.state_time > LAZY_SHAKE
        if moving > 0.35 or lazy:
            self.effort += dt
            self.wet = max(0.0, self.wet - 1.1 * dt)
            events.append((SHAKING, None))
        if self.effort > SHAKE_EFFORT:
            self.wet = 0.0
            self._enter(SIT)
            self.pause = 0.5
            events.append((SHOOK, None))

    def _open(self, dt: float, opened: float, events: list) -> None:
        if self.state_time < 1.2:
            return
        speed = opened if opened > 0.35 else 0.0
        if self.state_time > OPEN_PATIENCE:
            speed = max(speed, 0.6)
        self.opening = min(1.0, self.opening + speed * dt / OPEN_EFFORT)
        if self.opening >= 1:
            self._enter(REUNION)
            self.met = True
            events.append((OPENED, None))

    def _change_weather(self, dt: float) -> None:
        self.rain = approach(self.rain, float(self.raining), dt, 0.9)
        sunny = not self.raining and self.wet > 0 or self.state == SHAKE
        if sunny or self.met:
            self.rainbow = min(1.0, self.rainbow + 0.6 * dt)
        else:
            self.rainbow = max(0.0, self.rainbow - 0.12 * dt)
        outside = self.state != SHELTER
        if self.raining and outside:
            self.wet = min(1.0, self.wet + 0.8 * dt)

    def _follow(self, dt: float) -> None:
        for friend in self.friends:
            if not friend.moving:
                self._lead(friend)
            friend.update(dt)

    def _lead(self, friend: Friend) -> None:
        rank = friend.rank
        if self.state in (SHELTER, SHAKE, OPENING, REUNION):
            if friend.row < self.row - 1:
                friend.row += 1
                row = self.rows[friend.row]
                friend.go(row.places[rank % len(row.places)], row.d - 4)
                return
            # Everybody around the fox
            spots = ((-112, -18), (112, -16), (-168, -2), (168, 0))
            x, d = spots[rank]
            tight = 1 - 0.16 * self.snuggle * (self.state == SHELTER)
            x, d = self.here.places[0] + x * tight, self.here.d + d
            if self.state in (OPENING, REUNION):
                x *= 1.25
            friend.row = self.row
            if math.hypot(x - friend.x, d - friend.d) > 8:
                friend.go(x, d)
            return
        behind = 1 + rank // 2
        if self.row - friend.row > behind and friend.row + 1 < len(self.rows):
            friend.row += 1
            row = self.rows[friend.row]
            x = row.places[row.nearest(friend.x)]
            friend.go(x + (34 if rank % 2 else -34), row.d + 2)

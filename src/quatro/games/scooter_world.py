"""Simulation of the scooter race: town, park and skatepark. No graphics here.

The position along the road is in world units. x = 0 is the center of the road, positive
on the right. The friends stay close to the player: nobody is ever left alone.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

from quatro.engine.smoothing import SmoothFollower
from quatro.games.balance import Balance

SEGMENT = 6.0  # Length of the pieces of the road
SPEED = 42.0  # units per second
ROAD_WIDTH = 11.0  # From the center to the side
MAX_X = 8.5
FINALE = 6.5  # seconds, after the finish line: podium
BRAKING = 1.5  # seconds, after the finish line
BOOST, BOOST_DURATION = 0.4, 1.5  # Added speed, seconds
RAMP_LENGTH, RAMP_HEIGHT, RAMP_WIDTH = 7.0, 2.4, 4.6  # Width: from the center
HOP, BIG_HOP, FREE_HOP = (44.0, 7.0), (64.0, 12.0), (26.0, 3.4)  # Length, height
WISH_MEMORY = 1.0  # seconds. The arms can go up before the ramp
LAST_TRICK = 0.75  # The arms can go up until this part of the hop
MAGNET_DISTANCE, MAGNET_X = 40.0, 3.8
COLLECT_X, COLLECT_HEIGHT = 3.6, 5.0
IDLE_DELAY = 5.0  # seconds
COMBO_DELAY = 1.0
TOWN, PARK, SKATE, SQUARE = range(4)  # Landscapes
STARTS = (0.0, 0.26, 0.48, 0.76)  # Relative to the length of the race
RAIL_HEIGHT, RAIL_WIDTH = 1.7, 4.4  # Width: distance where the rail catches the scooter
RAIL_SPEED = 0.9  # Relative to the usual speed
SHORT_RAIL, LONG_RAIL = 84.0, 120.0
WALL_X, WALL_RADIUS, WALL_ANGLE = 10.6, 8.0, 72.0  # Curved walls. Foot, size, degrees
WALL_LENGTH, MAX_CLIMB = 78.0, 58.0
WALL_SIDE = 0.45  # Place of the player, to climb on the wall
NUDGE = 0.15  # Move aside which has no effect on the balance

# Kinds of items, which are also the events when the player reaches them
STAR, RAMP, PAD, PUDDLE = "star", "ramp", "pad", "puddle"
RAIL, WALL = "rail", "wall"
# Other events of Race.update
HOP_START, TRICK, LAND, OVERTAKE, FINISH = "hop", "trick", "land", "overtake", "finish"
GRIND, GRIND_END, GRIND_FALL = "grind", "grind_end", "grind_fall"
CLIMB, WALL_END = "climb", "wall_end"
WEIGHTS = {STAR: 1.0, RAMP: 2.0, PAD: 2.0, TRICK: 2.0, GRIND: 2.0, GRIND_END: 3.0}
WEIGHTS[CLIMB] = 3.0
# Tricks in the air
TAILWHIP, SUPERMAN, ROLL_LEFT, ROLL_RIGHT = "tailwhip", "superman", "left", "right"
SPIN = "spin"
GAP = 12.0  # Between two pieces of road: a trick, then immediately another one
GOOD_MERIT = 0.8  # Part of the things to collect, enough to be the first one
THRESHOLDS = (0.2, 0.45, 0.7)  # Standing needed to overtake each friend


@dataclass
class Item:
    kind: str
    position: float
    x: float  # For a wall: its side, -1 or 1
    height: float = 0.0
    length: float = 0.0  # Of a rail or of a wall
    done: bool = False  # Rail already used

    @property
    def end(self) -> float:
        return self.position + self.length


@dataclass
class Hop:
    start: float
    length: float
    peak: float
    big: bool = False
    trick: bool = True  # False: small one, without a ramp
    style: str = ""  # Kind of trick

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
        self.grinding = False
        self.step = 0.0  # Height above the ground, on a rail
        self._follower = SmoothFollower(0.4)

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
        if -21 < self.gap < 13 and abs(wanted - race.x) < 5:  # Leaves some room
            side = 1 if self.x > race.x else -1
            if abs(race.x + 5 * side) > MAX_X + 1:
                side = -side
            wanted = race.x + 5 * side
        for other in race.rivals:
            if other is not self and abs(other.gap - self.gap) < 8:
                dx = self.x - other.x
                if abs(dx) < 4.5:
                    wanted += 4.5 * (1 if (dx or self.index - other.index) > 0 else -1)
        rail = next((r for r in race.rails if r.position <= position <= r.end), None)
        if rail and abs(wanted - rail.x) < 3.4:  # On it, or beside it
            on_it = abs(wanted - rail.x) < 1.7 and race.rail is not rail
            side = 1 if self.x > rail.x else -1
            wanted = rail.x + (0 if on_it else 3.6 * side)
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
        self.grinding = bool(rail) and abs(x - rail.x) < 1.2 and self.hop is None
        target = RAIL_HEIGHT if self.grinding else 0.0
        self.step += (target - self.step) * min(1.0, 12 * dt)
        self.height = max(self.height, self.step)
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
        self.rails = [item for item in self.items if item.kind == RAIL]
        self.walls = [item for item in self.items if item.kind == WALL]
        self.rail: Optional[Item] = None  # Under the scooter
        self.balance = Balance(drift=0.12, instability=0.7, authority=1.4)
        self.side_reference = 0.0  # Of the player, during a grind
        self.lane = 0.0  # Place on the flat part of the road
        self.air = 0.0  # Height of the hop, or of the rail
        self.wall: Optional[Item] = None
        self.climb = 0.0  # On a wall: 0 to 1
        self.climbed = False
        self.style = 0  # Number of successful tricks
        self.stars = self.tricks = 0
        self.num_stars = sum(item.kind == STAR for item in self.items)
        self.gained = self.possible = 0.0
        self.combo, self.combo_age = 0, COMBO_DELAY
        self.idle = 0.0
        self.wish = 0.0
        self.wished_trick = TAILWHIP
        self.arms_were_up = False
        self.after_finish = 0.0  # seconds
        self.finished = False
        self.rivals = [Rival(0, 7.0, -6.6), Rival(1, 7.0, 6.6), Rival(2, 17.0, 1.0)]
        self.rank = 4
        self._follower = SmoothFollower(0.2)
        self._height_follower = SmoothFollower(0.08)
        self._climb_follower = SmoothFollower(0.38)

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
        return sum(ratio >= start for start in STARTS[1:])

    def _build(self) -> None:
        """Pieces of road one after the other, always in another order"""
        others = [self._add_pads, self._add_puddles, self._add_wave]
        position, side = 3.2 * SPEED, random.choice((-1, 1))
        position = self._add_line(position, 0, 0, 4) + GAP
        position = self._add_ramp(position, 0) + GAP  # Nobody can miss the first ones
        position = self._add_rail(position, 0) + GAP
        position = self._add_wall(position, side) + GAP
        bag: list = []
        while position < self.length - 190:
            if not bag:
                bag = [self._add_ramp, self._add_rail, self._add_ramp, self._add_wall]
                turn = random.randrange(4)  # Never the same trick twice in a row
                bag = bag[turn:] + bag[:turn]
                bag.insert(random.randrange(4), others[0])
                others.append(others.pop(0))
            side = -side
            place = 0 if random.random() < 0.3 else side
            position = bag.pop()(position, place) + GAP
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

    def _add_rail(self, position: float, side: int) -> float:
        x = 4.6 * side
        position = self._add_line(position, x, x, 3) + 8
        length = LONG_RAIL if self.landscape(position) == PARK else SHORT_RAIL
        self.items.append(Item(RAIL, position, x, 0.0, length))
        for index in range(1, int(length / 12)):
            self.items.append(Item(STAR, position + 12 * index, x, RAIL_HEIGHT))
        return position + length + BIG_HOP[0]

    def _add_wall(self, position: float, side: int) -> float:
        """The stars show the way to the wall, and on the wall"""
        side = side or random.choice((-1, 1))
        position = self._add_line(position, 0, 8.0 * side, 4) + 6
        self.items.append(Item(WALL, position, side, 0.0, WALL_LENGTH))
        for ratio in (0.24, 0.38, 0.52, 0.66):
            dx, height = self.wall_place(0.9 if 0.3 < ratio < 0.6 else 0.7)
            place = position + ratio * WALL_LENGTH
            self.items.append(Item(STAR, place, side * (MAX_X + dx), height))
        return position + WALL_LENGTH + 10

    @staticmethod
    def wall_place(climb: float) -> Tuple[float, float]:
        """Move aside and height, on a curved wall"""
        angle = math.radians(MAX_CLIMB * climb)
        foot = (WALL_X - MAX_X) * min(1.0, 3 * climb)
        dx = foot + WALL_RADIUS * math.sin(angle)
        return dx, WALL_RADIUS * (1 - math.cos(angle))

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
        self,
        dt: float,
        side: float = 0.0,
        arms: bool = False,
        playing: bool = True,
        trick: str = TAILWHIP,
        control: float = 0.0,
        steady: float = 0.0,
    ) -> List[Tuple[str, Optional[Item]]]:
        """Move everybody.

        Args:
            side: from -1 (left) to 1 (right), place of the player
            arms: arms up, or any other gesture for a trick
            playing: False to stay stopped
            trick: done with this gesture
            control, steady: see Balance.update, for the rails. Moving aside works as well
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
        if self.rail is not None:
            target *= RAIL_SPEED
        self.speed += (target - self.speed) * min(1.0, reaction * dt)
        previous = self.position
        self.position += self.speed * dt
        if playing and not self.finished:
            self._move_aside(dt, side)
            self._ride_walls(dt, side, events)
            self._grind(dt, side, control, steady, previous, events)
        self._fly(dt, arms and playing, trick, previous, events)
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
        rail = self.next_rail()
        if self.rail is not None:
            target = self.rail.x
        elif rail is not None and rail.position - self.position < 26:
            if abs(target - rail.x) < RAIL_WIDTH:  # Attracted
                target = rail.x
        lane = self._follower.update(self.lane, target, dt)
        if dt > 0:
            self.velocity_x = (lane - self.lane) / dt
        self.lane = self.x = lane
        self.idle = 0.0 if abs(self.velocity_x) > 2.5 else self.idle + dt

    def next_rail(self) -> Optional[Item]:
        return next((r for r in self.rails if r.position > self.position), None)

    def _ride_walls(self, dt: float, side: float, events: list) -> None:
        """Somebody on the side of the road climbs on the wall"""
        if self.climb < 0.02:
            self.wall = None
        for wall in self.walls:
            if wall.position < self.position < wall.end - 24 and self.hop is None:
                if side * wall.x > WALL_SIDE:
                    self.wall = wall
        wall = self.wall
        target = 0.0
        if wall is not None and self.position < wall.end - 24:
            target = float(side * wall.x > WALL_SIDE - 0.15)
        climb = self._climb_follower.update(self.climb, target, dt)
        self.climb = min(max(climb, 0.0), 1.0)
        if wall is None:
            return
        dx, _ = self.wall_place(self.climb)
        self.x = self.lane + wall.x * dx
        self.idle = 0.0
        if self.climb > 0.6 and not self.climbed:
            self.climbed = True
            self.style += 1
            self._gain(CLIMB)
            events.append((CLIMB, wall))
        elif self.climb < 0.12 and self.climbed:
            self.climbed = False
            events.append((WALL_END, wall))

    def _grind(self, dt, side, control, steady, previous: float, events: list) -> None:
        if self.rail is None:
            for rail in self.rails:
                # Somebody coming late can still reach the first part
                start = previous < rail.position <= self.position
                late = rail.position < self.position < rail.position + 0.4 * rail.length
                reach = RAIL_WIDTH if start else 1.5 if late else 0.0
                low = self.air < RAIL_HEIGHT + 1.5 and self.climb < 0.1
                if abs(rail.x - self.lane) < reach and low and not rail.done:
                    rail.done = True
                    self.rail, self.hop = rail, None
                    self.side_reference = side
                    self.balance.start()
                    self._gain(GRIND)
                    events.append((GRIND, rail))
            return
        shift = side - self.side_reference
        self.side_reference += shift * min(1.0, dt / 3.0)
        shift = math.copysign(max(abs(shift) - NUDGE, 0.0), shift)
        control = min(max(control + 2.0 * shift, -1.0), 1.0)
        rail = self.rail
        if self.position >= rail.end:
            self.rail = None
            self.hop = Hop(self.position, *HOP)  # With a trick, if the player wants
            self.style += 1
            self.balance.help = max(0.0, self.balance.help - 0.15)
            self._gain(GRIND_END)
            events.append((GRIND_END, rail))
        elif self.balance.update(dt, control, steady):
            self.rail = None
            self.hop = Hop(self.position, 20.0, 1.9, trick=False)
            events.append((GRIND_FALL, rail))

    def _fly(self, dt, arms: bool, trick: str, previous: float, events: list) -> None:
        if arms:
            self.wish, self.wished_trick = WISH_MEMORY, trick
        else:
            self.wish = max(0.0, self.wish - dt)
        raised = arms and not self.arms_were_up
        self.arms_were_up = arms
        if self.hop is None and self.rail is None and self.climb < 0.1:
            for item in self.obstacles:
                if item.kind == RAMP and previous < item.position <= self.position:
                    if abs(item.x - self.x) < RAMP_WIDTH:
                        self.hop = Hop(self.position, *HOP)
                        self._gain(RAMP)
                        events.append((HOP_START, item))
            ramp, rail = self.next_ramp(), self.next_rail()
            near = any(i and i.position - self.position < 45 for i in (ramp, rail))
            if self.hop is None and raised and not near:
                self.hop = Hop(self.position, *FREE_HOP, trick=False)
                events.append((HOP_START, None))
        hop = self.hop
        if hop and hop.trick and not hop.big and self.wish > 0:
            if hop.ratio(self.position) < LAST_TRICK:
                hop.length, hop.peak = BIG_HOP
                hop.big = True
                hop.style = self.wished_trick
                self.tricks += 1
                self.style += 1
                self._gain(TRICK)
                events.append((TRICK, None))
        target = hop.height(self.position) if hop else 0.0
        if self.rail is not None:
            target = RAIL_HEIGHT
        self.air = self._height_follower.update(self.air, target, dt)
        self.height = self.air + self.wall_place(self.climb)[1]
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
                if distance > -30 - item.length:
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
        elif item.kind == RAIL:
            self.possible += WEIGHTS[GRIND] + WEIGHTS[GRIND_END]
        elif item.kind == WALL:
            self.possible += WEIGHTS[CLIMB]
        elif item.kind == PAD:
            self.possible += WEIGHTS[PAD]
            if self.hop is None and abs(item.x - self.x) < 4.6:
                self.boost = BOOST_DURATION
                self._gain(PAD)
                events.append((PAD, item))
        elif item.kind == PUDDLE and self.hop is None and abs(item.x - self.x) < 3.8:
            events.append((PUDDLE, item))

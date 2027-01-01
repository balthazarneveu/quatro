"""Simulation of the pond: a frog jumps from pad to pad. No graphics here.

The pads are in rows, one unit from the other. `depth` is the distance along the pond, and
x goes from -1 (left) to 1 (right). The frog always lands on a pad.
"""

import math
import random
from typing import List, Optional, Tuple

LILY, LOTUS, MUSHROOM, TURTLE, CROCODILE, STAGE = (
    "lily",
    "lotus",
    "mushroom",
    "turtle",
    "crocodile",
    "stage",
)
# Events returned by Pond.update, with the pad or the fly. JOIN: pad and friend
JUMP, GIANT_JUMP, LAND, CATCH, EMERGE, JOIN, CONCERT = (
    "jump",
    "giant_jump",
    "land",
    "catch",
    "emerge",
    "join",
    "concert",
)
MORNING, RAIN, SUNSET, NIGHT = range(4)
STAGE_ENDS = (0.25, 0.46, 0.67)  # Relative to the duration
ROWS_AHEAD = 7
VIEW_DELAY = 4.0  # seconds. The new rows are far: they belong to the next stage

CHARGE_START, CHARGE_JUMP = 0.25, 0.35  # Crouching
BIG_CHARGE = 0.8  # Jumps over a row
JUMP_DURATION, BIG_JUMP_DURATION, GIANT_JUMP_DURATION = 0.72, 1.0, 3.8  # seconds
JUMP_HEIGHT, BIG_JUMP_HEIGHT, GIANT_JUMP_HEIGHT = 0.75, 1.3, 2.2
REST = 0.15  # Between two jumps
AUTO_JUMP = 6.0  # seconds. The frog goes alone when nobody jumps
FINAL_AUTO_JUMP = 3.0
RIDE_LENGTH, RIDE_DURATION = 3.0, 4.0  # On the turtle
FINAL_DURATION = 8.5  # From the giant jump to the end of the time
GIANT_LENGTH = 5
CATCH_X, CATCH_DEPTH = 0.55, 0.4
SIDE_CHOICE = 1.3  # No need to go to the edge of the image


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class Pad:
    def __init__(self, kind: str, x: float, depth: float, stage: int, variant: int = 0):
        self.kind, self.x, self.depth = kind, x, depth
        self.stage, self.variant = stage, variant
        self.age: Optional[float] = None  # Since the frog landed here
        self.sinking = 0.0  # Disappears from 0 to 1
        self.friend: Optional[int] = None  # Waits here
        self.friend_age = 0.0

    @property
    def height(self) -> float:
        """Of the feet of the frog"""
        return {MUSHROOM: 0.42, TURTLE: 0.1, CROCODILE: 0.1}.get(self.kind, 0.0)


class Fly:
    def __init__(self, x: float, depth: float, height: float, glowing: bool):
        self.x, self.depth, self.height = x, depth, height
        self.glowing = glowing  # Firefly or dragonfly


class Flight:
    def __init__(self, start: Pad, end: Pad, duration: float, height: float, giant):
        self.start, self.end = start, end
        self.start_x = 0.0
        self.duration, self.height, self.giant = duration, height, giant
        self.time = 0.0

    @property
    def ratio(self) -> float:
        return min(self.time / self.duration, 1.0)


class Pond:
    def __init__(self, duration: float):
        self.duration = duration
        self.num_friends = 5 if duration < 80 else 8
        self.time = 0.0
        self.rows: List[List[Pad]] = []
        self.flies: List[Fly] = []
        self.rest = 0.0
        self.waiting = 0.0  # Since the last jump
        self.charge = 0.0  # How much the frog is squashed
        self.peak = 0.0
        self.pending = False  # The player has jumped a bit too early
        self.flight: Optional[Flight] = None
        self.ride = 0.0  # Remaining time on the turtle
        self.friends: List[int] = []  # Which have joined
        self.called = 0  # Friends who came out of the water
        self.caught = self.jumps = 0
        self.final = self.concert = False
        self.num_rows = 0
        self.next_depth = 1.0
        self.turtles = 0
        self.released_peak = 0.0
        self.hop = 0.0  # Remaining time of a small jump on the turtle
        self.sunk: List[Pad] = []  # Disappearing, not in the rows anymore
        self.pad = Pad(LILY, 0.0, 0.0, MORNING)
        self._add_rows()
        self.x, self.depth, self.height = 0.0, 0.0, 0.0
        self.target = self._choose(0.0)

    @property
    def stage(self) -> int:
        return self._stage_at(self.time)

    def _stage_at(self, time: float) -> int:
        return sum(time / self.duration > end for end in STAGE_ENDS)

    def _add_rows(self) -> None:
        while self.next_depth <= self.pad.depth + ROWS_AHEAD and not self.final:
            self._add_row()

    def _add_row(self) -> None:
        number, depth = self.num_rows, self.next_depth
        stage = self._stage_at(self.time + VIEW_DELAY)
        self.num_rows += 1
        self.next_depth += 1
        kind = LILY
        if number < 2:  # Learn to jump first
            places = [0.0]
        elif number % 5 == 4:
            places = [0.0]
            kind = {
                MORNING: LOTUS,
                RAIN: MUSHROOM,
                SUNSET: (TURTLE, CROCODILE)[self.turtles % 2],
                NIGHT: LOTUS,
            }[stage]
            self.turtles += stage == SUNSET
        elif number % 5 == 1:
            places = [-1.0, 0.0, 1.0]
        else:
            places = random.choice(([-0.8, 0.8], [-1.0, 0.2], [-0.2, 1.0]))
        row = []
        for index, x in enumerate(places):
            pad = Pad(kind, x, depth, stage, random.randrange(6))
            pad.depth += random.uniform(-0.09, 0.09) if kind == LILY else 0.0
            if kind == LILY and index == 0 and number % 5 == 3:
                pad.kind = MUSHROOM if stage == RAIN else LOTUS
            row.append(pad)
        self.rows.append(row)
        if kind == TURTLE:
            self._add_ride(depth)
        elif number > 0:
            x = random.choice(places)
            self.flies.append(Fly(x * 0.9, depth - 0.45, 0.55, stage >= SUNSET))

    def _add_ride(self, depth: float) -> None:
        """Flies along the way of the turtle"""
        side = random.choice((-1, 1))
        for step in range(7):
            x = side * 0.9 * math.sin(2 * math.pi * (step + 0.5) / 7)
            self.flies.append(Fly(x, depth + 0.35 + 0.42 * step, 0.45, True))
        self.next_depth += RIDE_LENGTH

    def _next_rows(self) -> List[List[Pad]]:
        limit = self.pad.depth + 0.5
        return [row for row in self.rows if row[0].depth > limit]

    def _choose(self, side: float, skip: int = 0) -> Pad:
        rows = self._next_rows()
        row = rows[min(skip, len(rows) - 1)]
        wanted = min(max(side * SIDE_CHOICE, -1.0), 1.0)
        return min(row, key=lambda pad: abs(pad.x - wanted))

    def _can_skip(self) -> bool:
        """A big jump never misses a friend nor something special"""
        rows = self._next_rows()
        if self.final or len(rows) < 2:
            return False
        special = (TURTLE, CROCODILE, STAGE)
        return all(p.friend is None and p.kind not in special for p in rows[0])

    def update(
        self,
        dt: float,
        side: float = 0.0,
        crouch: float = 0.0,
        jump: bool = False,
        playing: bool = True,
    ) -> List[Tuple[str, object]]:
        """Move everything.

        Args:
            side: of the player, from -1 (left) to 1 (right)
            crouch: 0 to 1. The frog jumps when the player stands up
            jump: True during one frame, when the player jumps or raises the arms
        """
        events: List[Tuple[str, object]] = []
        for row in self.rows:
            for pad in row:
                if pad.age is not None:
                    pad.age += dt
                if pad.friend is not None:
                    pad.friend_age += dt
        for pad in self.sunk:
            pad.sinking += dt / 0.7
        if playing:
            self.time += dt
        released = self._charge(crouch if playing else 0.0, dt) and playing
        if self.flight is not None:
            self._fly(dt, side, (jump or released) and playing, events)
        elif playing and not self.concert:
            self.waiting += dt
            self.rest = max(0.0, self.rest - dt)
            self._call_friend(events)
            self._prepare_final()
            self.target = self._choose(side)
            patience = FINAL_AUTO_JUMP if self.final else AUTO_JUMP
            if self.ride > 0:
                self._ride(dt, side, jump or released)
            elif jump or released or self.pending or self.waiting > patience:
                if self.rest <= 0:
                    self._jump(side, self.released_peak if released else 0.0, events)
        self._catch_flies(events)
        self._forget()
        return events

    def _charge(self, crouch: float, dt: float) -> bool:
        """True when the player stands up again"""
        released = False
        if crouch > CHARGE_START:
            self.peak = max(self.peak, crouch)
        if self.peak >= CHARGE_JUMP and crouch < 0.5 * self.peak:
            self.released_peak = self.peak
            released = True
        if released or crouch < 0.15:
            self.peak = 0.0
        target = crouch if self.flight is None else 0.0
        self.charge += (target - self.charge) * min(1.0, dt / 0.06)
        return released

    def _jump(self, side: float, power: float, events: list) -> None:
        giant = self.final and self._next_rows()[0][0].kind == STAGE
        duration, height = JUMP_DURATION, JUMP_HEIGHT
        skip = 0
        if giant:
            duration, height = GIANT_JUMP_DURATION, GIANT_JUMP_HEIGHT
        elif (power > BIG_CHARGE or self.pad.kind == MUSHROOM) and self._can_skip():
            duration, height, skip = BIG_JUMP_DURATION, BIG_JUMP_HEIGHT, 1
        self.target = self._choose(side, skip)
        self.flight = Flight(self.pad, self.target, duration, height, giant)
        self.flight.start_x = self.x
        self.flight_depth = self.depth
        self.pending = False
        self.waiting = 0.0
        self.jumps += 1
        events.append((GIANT_JUMP if giant else JUMP, self.target))

    def _fly(self, dt: float, side: float, again: bool, events: list) -> None:
        flight = self.flight
        flight.time += dt
        ratio = flight.ratio
        if again and ratio > 0.65:
            self.pending = True
        end = flight.end
        if flight.giant:
            ratio = 0.6 * ratio + 0.4 * ease(ratio)
        self.x = flight.start_x + (end.x - flight.start_x) * ratio
        self.depth = self.flight_depth + (end.depth - self.flight_depth) * ratio
        base = flight.start.height + (end.height - flight.start.height) * ratio
        self.height = base + 4 * flight.height * ratio * (1 - ratio)
        if flight.ratio >= 1:
            self._land(end, events)

    def _land(self, pad: Pad, events: list) -> None:
        self.flight = None
        self.pad = pad
        self.x, self.depth, self.height = pad.x, pad.depth, pad.height
        pad.age = 0.0
        self.rest = REST
        events.append((LAND, pad))
        for other in self._row_of(pad):  # Comes whatever the chosen pad
            if other.friend is not None:
                self.friends.append(other.friend)
                events.append((JOIN, (other, other.friend)))
                other.friend = None
        if pad.kind == TURTLE:
            self.ride = RIDE_DURATION
        elif pad.kind == STAGE:
            self.concert = True
            events.append((CONCERT, pad))
        self._add_rows()

    def _row_of(self, pad: Pad) -> List[Pad]:
        return next((row for row in self.rows if pad in row), [pad])

    def _ride(self, dt: float, side: float, hop: bool) -> None:
        self.ride = max(0.0, self.ride - dt)
        self.waiting = 0.0
        pad = self.pad
        wanted = min(max(side * SIDE_CHOICE, -1.0), 1.0)
        pad.x += (wanted - pad.x) * min(1.0, 4 * dt)
        speed = RIDE_LENGTH / RIDE_DURATION
        pad.depth += speed * dt
        self.x, self.depth = pad.x, pad.depth
        if hop and self.height <= pad.height + 0.01:
            self.hop = 0.5
        self.hop = max(0.0, self.hop - dt)
        ratio = self.hop / 0.5
        self.height = pad.height + 1.6 * ratio * (1 - ratio)

    def _call_friend(self, events: list) -> None:
        """A small frog comes out of the water, two rows further"""
        if self.called >= self.num_friends or self.called > len(self.friends):
            return
        time = self.duration - FINAL_DURATION - 3
        if self.time < time * (self.called + 0.4) / self.num_friends:
            return
        rows = self._next_rows()
        row = rows[1 if len(rows) > 1 and not self.final else 0]
        if row[0].kind in (STAGE, TURTLE, CROCODILE):
            row = rows[0]
        if row[0].kind in (STAGE, TURTLE, CROCODILE):
            return
        pad = random.choice(row)
        pad.friend, pad.friend_age = self.called, 0.0
        self.called += 1
        events.append((EMERGE, pad))

    def _prepare_final(self) -> None:
        """After the next row, nothing but the reflection of the moon"""
        if self.final or self.ride > 0:
            return
        if self.time < self.duration - FINAL_DURATION - 1.5:
            return
        row = self._next_rows()[0]
        if row[0].kind == TURTLE:
            return
        self.final = True
        limit = row[0].depth + 0.5
        self.sunk = [pad for r in self.rows if r[0].depth > limit for pad in r]
        self.rows = [r for r in self.rows if r[0].depth <= limit]
        self.flies = [fly for fly in self.flies if fly.depth < limit]
        depth = round(row[0].depth) + GIANT_LENGTH
        for step in range(8):  # Along the giant jump
            ratio = (step + 1) / 9
            height = 4 * GIANT_JUMP_HEIGHT * ratio * (1 - ratio) + 0.3
            place = row[0].depth + ratio * GIANT_LENGTH
            side = 0.5 * math.sin(4 * math.pi * ratio)
            self.flies.append(Fly(side, place, height, True))
        self.rows.append([Pad(STAGE, 0.0, depth, NIGHT)])

    def _catch_flies(self, events: list) -> None:
        if self.flight is None and self.ride <= 0:
            return
        width = 2.0 if self.flight and self.flight.giant else CATCH_X
        for fly in list(self.flies):
            near = abs(fly.depth - self.depth) < CATCH_DEPTH
            if near and abs(fly.x - self.x) < width:
                self.flies.remove(fly)
                self.caught += 1
                events.append((CATCH, fly))

    def _forget(self) -> None:
        limit = self.depth - 2.5
        self.rows = [row for row in self.rows if row[0].depth > limit]
        self.flies = [fly for fly in self.flies if fly.depth > limit]
        self.sunk = [pad for pad in self.sunk if pad.sinking < 1]

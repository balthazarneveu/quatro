"""Simulation of the cats running over the roofs. No graphics here.

Lengths are pixels of a 720x1280 screen. x goes to the right, y goes down. Nobody falls: when
the jump is missed, something soft stretched between the houses sends the cats back up.
"""

import math
import random
from typing import List, Optional

SPEED, ROPE_SPEED = 182.0, 145.0  # pixels / s
GROUND = 905.0  # Usual height of the roofs on the screen
WIDTHS = (560, 620, 680)  # Of the houses
LAST_WIDTH = 1180
GAP, ROPE = "gap", "rope"
GAP_WIDTH, ROPE_WIDTH = 185.0, 540.0
ROPE_SAG = 34.0
NET_DEPTH = 150.0  # Of the soft thing, below the lowest roof
FIRST_GAP = 5.2  # seconds
ROPE_RHYTHM = 5  # One gap out of 5 is crossed on a rope

JUMP_AHEAD = 120.0  # Distance to the edge: the cat can jump now
READY_AHEAD = 260.0  # The jump is kept in memory until the edge
MEMORY = 1.2  # seconds
LANDING = 45.0  # After the edge of the next roof
MIN_JUMP, HOP = 210.0, 165.0  # Lengths
JUMP_HEIGHT, HOP_HEIGHT, BOOST = 96.0, 78.0, 84.0
LATE = 0.55  # Part of the fall where a late jump still works

OFFSETS = (0.0, 96.0, 158.0, 212.0)  # Of each cat, behind the mother
SIT_OFFSETS = (0.0, 80.0, -72.0, 136.0)  # In front of the moon
REACH = 66.0  # To catch a light
LIGHTS_HEIGHT = 52.0  # Of the body of the cats
SIT_DURATION = 7.5  # seconds

RUN, JUMP, FALL, BOUNCE, SIT, WAIT = "run", "jump", "fall", "bounce", "sit", "wait"
# Events
CAUGHT, LANTERN, MISSED, JOINED, BIRDS, LANDED, READY, ARRIVED = (
    "caught",
    "lantern",
    "missed",
    "joined",
    "birds",
    "landed",
    "ready",
    "arrived",
)


class Roof:
    def __init__(self, start: float, end: float, y: float, index: int):
        self.start, self.end, self.y, self.index = start, end, y, index
        self.birds: Optional[float] = None  # Position of a few birds
        self.last = False


class Gap:
    """Between two roofs"""

    def __init__(self, left: Roof, right: Roof, kind: str, index: int):
        self.left, self.right, self.kind, self.index = left, right, kind, index
        self.start, self.end = left.end, right.start
        self.middle = (self.start + self.end) / 2
        self.net = max(left.y, right.y) + NET_DEPTH
        self.missed = self.crossed = False
        self.push = 0.0  # Of the net, or of the rope, under the paws
        self.push_speed = 0.0

    def update(self, dt: float) -> None:
        """Elastic"""
        self.push_speed += (-190 * self.push - 7 * self.push_speed) * dt
        self.push += self.push_speed * dt

    def rope_height(self, x: float) -> float:
        ratio = min(max((x - self.start) / (self.end - self.start), 0.0), 1.0)
        y = self.left.y + (self.right.y - self.left.y) * ratio
        return y + 4 * ROPE_SAG * ratio * (1 - ratio)


class Light:
    """Star to collect, or lantern of a rope"""

    def __init__(self, x: float, y: float, lantern: bool = False):
        self.x, self.y, self.lantern = x, y, lantern
        self.caught = False


class Cat:
    """index: 0 = mother"""

    def __init__(self, index: int, x: float, y: float, state: str = RUN):
        self.index, self.x, self.y, self.state = index, x, y, state
        self.offset = OFFSETS[index]
        self.distance = 0.0  # For the run cycle
        self.on_rope = False
        self.start = self.end = (x, y)  # Of the current jump
        self.height = 0.0
        self.landing = 9.0  # Time since the last landing
        self.hops: List[float] = []  # Places where the mother has hopped
        self.sit = 0.0  # Time

    @property
    def jump_ratio(self) -> float:
        return (self.x - self.start[0]) / max(self.end[0] - self.start[0], 1)

    def leap(self, end_x: float, end_y: float, height: float, state=JUMP) -> None:
        self.start, self.end = (self.x, self.y), (end_x, end_y)
        self.height, self.state = height, state

    def follow_arc(self) -> bool:
        """True at the end"""
        ratio = min(max(self.jump_ratio, 0.0), 1.0)
        y0, y1 = self.start[1], self.end[1]
        if self.state == FALL:
            self.y = y0 + (y1 - y0) * ratio**2
        else:
            self.y = y0 + (y1 - y0) * ratio - 4 * self.height * ratio * (1 - ratio)
        return ratio >= 1


class RoofsWorld:
    def __init__(self, duration: float, seed: int = 3):
        self.duration = duration
        self.time = 0.0
        self.roofs: List[Roof] = []
        self.gaps: List[Gap] = []
        self.lights: List[Light] = []
        self.speed = SPEED
        self.request = 0.0  # Time left to remember the jump asked by the player
        self.ready = False
        self.was_raised = False
        self.caught = self.jumps = self.misses = 0
        self.events: List[tuple] = []  # (name, x, y)
        self._create_town(random.Random(seed))
        y = self.roofs[0].y
        self.cats = [Cat(0, 0.0, y), Cat(1, -OFFSETS[1], y)]
        self._place_friends()
        self.sitting = 0.0  # Time since everybody has arrived

    # ----------------------------------------------------------------- town

    def _create_town(self, rng: random.Random) -> None:
        length = SPEED * (self.duration - SIT_DURATION - 5)
        self.roofs = [Roof(-700.0, FIRST_GAP * SPEED, GROUND, 0)]
        y = GROUND
        while not self.roofs[-1].last:
            left, index = self.roofs[-1], len(self.roofs)
            kind = ROPE if index % ROPE_RHYTHM == ROPE_RHYTHM - 2 else GAP
            start = left.end + (ROPE_WIDTH if kind == ROPE else GAP_WIDTH)
            last = start + 420 > length
            y += rng.choice((-1, 1)) * rng.uniform(30, 75)
            if abs(y - GROUND) > 65:
                y = GROUND - math.copysign(rng.uniform(10, 50), y - GROUND)
            width = LAST_WIDTH if last else WIDTHS[index % len(WIDTHS)]
            roof = Roof(start, start + width, GROUND if last else y, index)
            roof.last = last
            self.roofs.append(roof)
            self.gaps.append(Gap(left, roof, kind, index - 1))
        self.goal = self.roofs[-1].start + 430  # Where they sit
        for gap in self.gaps:
            self._add_lights(gap)
        for roof in self.roofs[1:-1]:
            middle = (roof.start + roof.end) / 2
            if roof.index % 3 == 1:
                roof.birds = middle - 70
            elif roof.index % 3 == 2:  # Worth a hop
                for k in range(3):
                    height = 128 + (26 if k == 1 else 0)
                    self.lights.append(Light(middle + 44 * (k - 1), roof.y - height))
            else:
                for k in range(3):
                    self.lights.append(Light(middle + 52 * (k - 1), roof.y - 58))

    def _add_lights(self, gap: Gap) -> None:
        """They show the way"""
        if gap.kind == ROPE:
            for k in range(9):
                x = gap.start + (k + 0.5) * (gap.end - gap.start) / 9
                self.lights.append(Light(x, gap.rope_height(x), True))
            return
        start, end = gap.start - 35, gap.end + LANDING
        for k in range(5):
            ratio = 0.14 + 0.18 * k
            y = gap.left.y + (gap.right.y - gap.left.y) * ratio
            y -= 4 * JUMP_HEIGHT * ratio * (1 - ratio) + LIGHTS_HEIGHT
            self.lights.append(Light(start + (end - start) * ratio, y))
        if gap.index % 2:  # For those who keep their arms up
            top = min(gap.left.y, gap.right.y) - JUMP_HEIGHT - BOOST - LIGHTS_HEIGHT
            self.lights.append(Light(gap.middle, top))

    def _place_friends(self) -> None:
        """Two kittens wait on a roof"""
        for index, ratio in ((2, 0.34), (3, 0.62)):
            count = len(self.roofs)
            roof = self.roofs[min(max(round(ratio * count), index), count - 2)]
            x = roof.start + 0.8 * (roof.end - roof.start)
            self.cats.append(Cat(index, x, roof.y, WAIT))

    # ----------------------------------------------------------------- game

    @property
    def mother(self) -> Cat:
        return self.cats[0]

    @property
    def finished(self) -> bool:
        return self.sitting > SIT_DURATION

    @property
    def progress(self) -> float:
        """Of the way, from 0 to 1"""
        return min(max(self.mother.x / self.goal, 0.0), 1.0)

    def next_gap(self, x: float) -> Optional[Gap]:
        return next((gap for gap in self.gaps if gap.end > x), None)

    def ground(self, x: float) -> float:
        for roof in self.roofs:
            if x <= roof.end:
                if x >= roof.start:
                    return roof.y
                return self.gaps[roof.index - 1].rope_height(x)
        return self.roofs[-1].y

    def update(
        self, dt: float, playing=True, jumped=False, raised=False
    ) -> List[tuple]:
        """
        Args:
            jumped: The player has just jumped
            raised: The arms are up
        Returns:
            (name, x, y) of what happens
        """
        self.events = []
        for gap in self.gaps:
            gap.update(dt)
        if not playing:
            return self.events
        self.time += dt
        self.request = max(0.0, self.request - dt)
        fresh = jumped or (raised and not self.was_raised)
        self.was_raised = raised
        if fresh:
            self.request = MEMORY
        self._run(dt)
        self._control(raised, fresh)
        for cat in self.cats:
            self._move(cat, dt)
        if self.mother.state == JUMP and raised and self.mother.jump_ratio < 0.6:
            limit = JUMP_HEIGHT + BOOST
            self.mother.height = min(self.mother.height + 190 * dt, limit)
        self._catch_lights()
        self._scare_birds()
        if all(cat.state == SIT for cat in self.cats):
            self.sitting += dt
        return self.events

    def _run(self, dt: float) -> None:
        """Slower on the ropes, and at the end"""
        mother = self.mother
        speed = ROPE_SPEED if mother.on_rope else SPEED
        rest = self.goal - mother.x
        speed = min(speed, 30 + 1.1 * max(rest, 0))
        self.speed += (speed - self.speed) * min(1.0, 4 * dt)

    def _control(self, raised: bool, fresh: bool) -> None:
        mother = self.mother
        gap = self.next_gap(mother.x)
        wanted = self.request > 0 or raised
        if mother.state == FALL and wanted and mother.jump_ratio < LATE:
            gap.missed = False  # A bit late: it's fine
            self._leap_over(gap)
            return
        if mother.state != RUN:
            return
        distance = gap.start - mother.x if gap else self.goal - mother.x
        if gap and gap.kind == GAP:
            if wanted and 0 < distance <= JUMP_AHEAD:
                self._leap_over(gap)
                return
            if self.request > 0 and 0 < distance <= READY_AHEAD:
                self.request = MEMORY  # Until the edge
                if not self.ready:
                    self.ready = True
                    self.events.append((READY, mother.x, mother.y))
                return
        if not fresh:
            return
        room = gap.end - mother.x if mother.on_rope else distance
        if room > HOP + 20:  # Just for fun
            self._hop(mother, mother.x + HOP)
            self.request = 0.0
            for cat in self.cats[1:]:
                if cat.state not in (WAIT, SIT):
                    cat.hops.append(mother.x - HOP * random.uniform(0, 0.3))

    def _leap_over(self, gap: Gap) -> None:
        mother = self.mother
        end = max(gap.end + LANDING, mother.x + MIN_JUMP)
        length = end - mother.x
        height = JUMP_HEIGHT * (0.72 + 0.28 * length / 260)
        mother.leap(end, gap.right.y, height)
        self.request, self.ready = 0.0, False
        gap.crossed = True
        self.jumps += 1
        self.events.append((JUMP, mother.x, mother.y))

    def _hop(self, cat: Cat, end: float) -> None:
        cat.leap(end, self.ground(end), HOP_HEIGHT)
        self.events.append((JUMP, cat.x, cat.y))

    def _move(self, cat: Cat, dt: float) -> None:
        cat.landing += dt
        if cat.state == SIT:
            cat.sit += dt
            return
        mother = self.mother
        if cat.state == WAIT:
            if mother.x - cat.offset < cat.x:
                return
            cat.state = RUN
            self.events.append((JOINED, cat.x, cat.y))
        before = cat.x
        if cat is mother:
            cat.x = min(cat.x + self.speed * dt, self.goal)
        else:
            if mother.x > self.roofs[-1].start + 100:
                goal = SIT_OFFSETS[cat.index]
                step = min(75 * dt, abs(goal - cat.offset))
                cat.offset += math.copysign(step, goal - cat.offset)
            cat.x = mother.x - cat.offset
        cat.distance += cat.x - before
        if cat.state in (JUMP, FALL, BOUNCE):
            if cat.follow_arc():
                self._end_arc(cat)
        else:
            self._run_on_roof(cat)
        arrived = mother.x >= self.goal - 0.5 and cat.state == RUN
        if arrived and abs(cat.offset - SIT_OFFSETS[cat.index]) < 1:
            cat.state = SIT
            if cat is mother:
                self.events.append((ARRIVED, cat.x, cat.y))

    def _end_arc(self, cat: Cat) -> None:
        if cat.state == FALL:  # On the net
            gap = self.next_gap(cat.x)
            gap.push_speed += 420 if cat.index == 0 else 220
            self.events.append((BOUNCE, cat.x, cat.y))
            cat.leap(gap.end + LANDING, gap.right.y, 175, BOUNCE)
            return
        cat.state, cat.landing = RUN, 0.0
        cat.y = self.ground(cat.x)
        if cat.index == 0:
            self.events.append((LANDED, cat.x, cat.y))

    def _run_on_roof(self, cat: Cat) -> None:
        gap = self.next_gap(cat.x)
        cat.on_rope = gap is not None and cat.x > gap.start
        if cat.on_rope and gap.kind == ROPE:
            cat.y = gap.rope_height(cat.x)
            gap.push = max(gap.push, 5)
        else:
            cat.y = self.ground(min(cat.x, gap.start) if gap else cat.x)
        if gap and gap.kind == GAP:
            # Each kitten has its own way of jumping
            early = (0, 34, 20, 48)[cat.index]
            if cat.index and not gap.missed and cat.x > gap.start - early:
                height = (0, 92, 70, 104)[cat.index]
                cat.leap(gap.end + 30 + 5 * cat.index, gap.right.y, height)
                return
            if cat.x >= gap.start:
                if cat.index == 0:
                    gap.missed = True
                    self.ready = False
                    self.misses += 1
                    self.events.append((MISSED, cat.x, cat.y))
                cat.leap(gap.middle + 6, gap.net - 14, 0, FALL)
                return
        if cat.hops and cat.x > cat.hops[0]:
            cat.hops.pop(0)
            end = cat.x + 0.8 * HOP
            if not gap or end < gap.start - 50 or (cat.on_rope and end < gap.end):
                cat.leap(end, self.ground(end), 0.8 * HOP_HEIGHT)

    def _catch_lights(self) -> None:
        for light in self.lights:
            if light.caught or abs(light.x - self.mother.x) > 260:
                continue
            for cat in self.cats:
                if cat.state in (WAIT, SIT):
                    continue
                if light.lantern:
                    caught = cat is self.mother and cat.x > light.x
                else:
                    center = cat.y - (LIGHTS_HEIGHT if cat.index == 0 else 34)
                    reach = REACH if cat.index == 0 else 0.6 * REACH
                    caught = math.hypot(light.x - cat.x, light.y - center) < reach
                if caught:
                    light.caught = True
                    self.caught += not light.lantern
                    name = LANTERN if light.lantern else CAUGHT
                    self.events.append((name, light.x, light.y))
                    break

    def _scare_birds(self) -> None:
        for roof in self.roofs:
            if roof.birds is not None and roof.birds - self.mother.x < 130:
                self.events.append((BIRDS, roof.birds, roof.y))
                roof.birds = None

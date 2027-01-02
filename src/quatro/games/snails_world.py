"""Simulation of the grand prix of the snails, in a giant garden. No graphics here.

The position along the track is in world units, x = 0 is the middle of the path, positive on
the right. The race follows its schedule: the child who plays overtakes everybody, and the one
who does nothing reaches the finish too.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

ROAD_WIDTH = 11.5  # From the middle to the side
MAX_X = 9.5
LANES = (-6.5, 0.0, 6.5)
CRAWL, LAWN, BERRIES, SLIDE, POND, NIGHT = range(6)
# Part of the duration of the race, and normal speed in units per second
SECTIONS = ((0.085, 13.0), (0.17, 44.0), (0.18, 50.0), (0.17, 82.0), (0.165, 50.0))
SECTIONS += ((0.23, 60.0),)
RACE = 0.9  # Part of the duration: then comes the podium
LIGHTS = 2.4  # seconds: three berries, then go
BOOST, BOOST_TIME = 0.45, 1.5
DRAFT = 0.32  # On a shiny trail
SPIN_SLIDE, SPIN_FLAT = 0.5, 0.18
SLOW = 0.45
ALTITUDE, LEAP_ALTITUDE, LAUNCH_ALTITUDE = 9.5, 14.0, 21.0
FLIGHT, LEAP, LAUNCH = 0.75, 0.95, 1.5  # seconds before the descent
LONGEST_FLIGHT = 3.2
CLEAR = 3.0  # Height above the obstacles
DROP_X, TRAIL_X, OBSTACLE_X, CAP_X = 3.6, 3.4, 3.6, 4.4
NUM_RIVALS = 5
# Merit needed to stay in front of each of them, the last one is the beetle
THRESHOLDS = (0.1, 0.27, 0.45, 0.64, 0.86)
GAP = 105.0  # Distance for a difference of merit of 1
SPRINT = 0.93  # Of the track: the leader can be overtaken from there
PLAYED = 0.22  # Merit of a child who plays
POND_DROP = 9.0  # Height of the end of the slide above the pond
DROP, TRAIL, CAP, STONE = "drop", "trail", "cap", "stone"
# Events of Race.update
LIGHT, GO, CAUGHT, BUMPED, BROKEN, TOOK_OFF, BOUNCED = (
    "light",
    "go",
    "caught",
    "bumped",
    "broken",
    "took_off",
    "bounced",
)
TOUCHED_DOWN, SPUN, DRAFTED, LAUNCHED, SPLASHED, OVERTOOK = (
    "touched_down",
    "spun",
    "drafted",
    "launched",
    "splashed",
    "overtook",
)
ENTERED, FIZZLED, FINISHED, PODIUM = "entered", "fizzled", "finished", "podium"


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def approach(value: float, target: float, dt: float, delay: float) -> float:
    return target + (value - target) * math.exp(-dt / delay)


@dataclass
class Item:
    kind: str
    position: float
    x: float
    length: float = 0.0  # Of a trail
    variant: int = 0
    done: bool = False


class Rival:
    def __init__(self, index: int):
        self.index = index
        self.threshold = THRESHOLDS[index]
        self.gap = 9.0 + 11.0 * index  # Distance in front of the player
        self.x = LANES[index % 3] * 0.9
        self.lane = self.x
        self.change = 2.0 + index  # seconds before another lane
        self.ahead = True
        self.height = 0.0


class Race:
    def __init__(self, duration: float):
        self.duration = duration
        self.race_time = RACE * duration - LIGHTS
        self.starts = [0.0]  # Of each section
        for share, speed in SECTIONS:
            self.starts.append(self.starts[-1] + share * self.race_time * speed)
        self.length = self.starts[-1]
        self.time = self.position = self.speed = 0.0
        self.finish_time = math.inf
        self.x = self.tilt = 0.0
        self.lights = 0
        self.boost = self.bump = 0.0  # seconds left
        self.air = self.height = self.fall = 0.0
        self.altitude = ALTITUDE
        self.flight_time = 0.0
        self.launched = False
        self.spin = 0.0  # 0 to 1
        self.spinning = self.drafting = False
        self.merit = 0.0
        self.drops = self.overtaken = self.flights = 0
        self.fizzled = False
        self.section = CRAWL
        self.rivals = [Rival(index) for index in range(NUM_RIVALS)]
        self.items: List[Item] = []
        self._place_items()
        self.next_item = 0

    # The track

    def locate(self, position: float) -> Tuple[int, float]:
        """Section, and progress inside it"""
        for index in range(len(SECTIONS) - 1, -1, -1):
            if position >= self.starts[index]:
                break
        start, end = self.starts[index : index + 2]
        return index, min(max((position - start) / (end - start), 0.0), 1.0)

    def nominal_time(self, position: float) -> float:
        """Since the start"""
        index, ratio = self.locate(position)
        before = sum(share for share, _ in SECTIONS[:index])
        return (before + ratio * SECTIONS[index][0]) * self.race_time

    def ground(self, position: float) -> float:
        """Height of the path"""
        section, ratio = self.locate(position)
        low = -74.0
        if position >= self.length:
            return low
        if section == CRAWL:
            return 0.0
        fade = math.sin(math.pi * ratio)
        if section == LAWN:
            return 2.6 * math.sin(position / 21) * fade
        if section == BERRIES:
            return 20 * ease(1.1 * ratio) + 2.2 * math.sin(position / 18) * fade
        if section == SLIDE:
            end = low + POND_DROP
            ramp = 5.0 * ease((ratio - 0.95) / 0.05)
            drop = 0.85 * ease(ratio / 0.95) + 0.15 * min(ratio / 0.95, 1.0)
            return 20 + (end - 5.0 - 20) * drop + ramp
        if section == POND:
            return low
        return low + 2.4 * math.sin(position / 24) * fade

    def curve(self, position: float) -> float:
        section, ratio = self.locate(position)
        if position >= self.length or section == CRAWL:
            return 0.0
        power = (0, 0.05, 0.055, 0.085, 0.035, 0.05)[section]
        fade = min(1.0, 5 * ratio, 5 * (1 - ratio))
        wave = (150.0, 150.0, 130.0, 230.0, 170.0, 190.0)[section]
        phase = (position - self.starts[section]) / wave * 2 * math.pi
        return power * fade * math.sin(phase) * (-1 if section % 2 else 1)

    def _place_items(self) -> None:
        rng = random.Random(random.randrange(4))
        side = rng.choice((-1, 1))
        add = self.items.append

        def drops(position: float, x: float, count: int, step=7.0, drift=0.0) -> float:
            for index in range(count):
                add(Item(DROP, position + index * step, x + index * drift))
            return position + count * step

        for section in (LAWN, BERRIES, SLIDE, POND, NIGHT):
            start, end = self.starts[section : section + 2]
            speed = SECTIONS[section][1]
            position = start + (14.0 if section == LAWN else 0.9 * speed)
            limit = end - (1.1 if section in (SLIDE, NIGHT) else 0.3) * speed
            pattern = 0
            while position < limit:
                side = -side
                x = side * rng.uniform(5.0, 7.0)
                kind = pattern % 4
                if section == SLIDE:
                    kind = (0, 1)[pattern % 2]
                room = limit - position
                if kind == 0:
                    position = drops(position, x, 4)
                elif kind == 1:
                    length = min(1.1 * speed, room)
                    add(Item(TRAIL, position, -x, length, rng.randrange(5)))
                    position += length
                elif kind == 2 and room > 1.5 * speed:
                    # A mushroom to bounce on, and drops high in the air
                    add(Item(CAP, position, 0.6 * x))
                    for index in range(3):
                        place = position + (0.45 + 0.17 * index) * speed
                        add(Item(DROP, place, 0.6 * x, variant=1))
                    position += 1.2 * speed
                elif kind == 3:
                    add(Item(STONE, position + 8, x, variant=rng.randrange(3)))
                    add(Item(STONE, position + 12, 0.15 * x, variant=rng.randrange(3)))
                    drops(position + 4, -x, 3)
                    position += 20
                position += 0.45 * speed
                pattern += 1
        self.items.sort(key=lambda item: item.position)

    # State

    @property
    def started(self) -> bool:
        return self.time >= LIGHTS

    @property
    def finished(self) -> bool:
        return self.position >= self.length

    @property
    def podium(self) -> float:
        """seconds since the curtain falls on the track"""
        return self.time - self.finish_time - 1.6

    @property
    def flying(self) -> bool:
        return self.height > 0.4 or self.air > 0

    @property
    def rank(self) -> int:
        """0 = first"""
        return sum(rival.gap > 0 for rival in self.rivals)

    def update(
        self, dt: float, steering=0.0, energy=0.0, crouch=0.0, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            steering: -1 to 1, place on the path
            energy: 0 to 1, of the arms
            crouch: 0 to 1
        """
        events: List[Tuple[str, object]] = []
        if not playing:
            steering = energy = crouch = 0.0
            if not self.started or self.podium > 0:
                return events
            if not self.finished:
                self.speed = approach(self.speed, 8.0, dt, 0.5)
                self._advance(dt, events)
                self._fly(dt, 0.0, events)
            return events
        before, self.time = self.time, self.time + dt
        if not self.started:
            lights = int(3.999 * self.time / LIGHTS)
            if lights > self.lights:
                self.lights = lights
                events.append((LIGHT, lights))
            return events
        if before < LIGHTS:
            self.lights = 4
            events.append((GO, None))
        if before < self.time - self.podium <= self.time:
            events.append((PODIUM, None))
        self._steer(dt, steering)
        self._use_shell(dt, crouch, events)
        self._fly(dt, energy, events)
        self._accelerate(dt)
        self._advance(dt, events)
        self._meet(dt, events)
        self._move_rivals(dt, events)
        return events

    def _steer(self, dt: float, steering: float) -> None:
        target = min(max(steering, -1.0), 1.0) * MAX_X
        before = self.x
        self.x = approach(self.x, target, dt, 0.32 if self.section else 0.8)
        sideways = (self.x - before) / max(dt, 1e-3) / 24
        self.tilt = approach(self.tilt, min(max(sideways, -1.0), 1.0), dt, 0.1)

    def _use_shell(self, dt: float, crouch: float, events: list) -> None:
        spinning = crouch > (0.3 if self.spinning else 0.5) and self.section > CRAWL
        spinning = spinning and not self.finished
        if spinning and not self.spinning:
            events.append((SPUN, None))
        self.spinning = spinning
        self.spin = approach(self.spin, float(spinning), dt, 0.12)
        if spinning:
            self._deserve((0.05 if self.section == SLIDE else 0.02) * dt)

    def _deserve(self, merit: float) -> None:
        self.merit = min(self.merit + 36 / self.duration * merit, 1.0)

    def _fly(self, dt: float, energy: float, events: list) -> None:
        flapping = energy > 0.42 and not self.finished and self.section > CRAWL
        if flapping and not self.flying and not self.spinning:
            self.air, self.altitude, self.flight_time = FLIGHT, ALTITUDE, 0.0
            self.flights += 1
            self._deserve(0.035)
            events.append((TOOK_OFF, None))
        if not self.flying:
            self.fall = self.height = 0.0
            return
        self.flight_time += dt
        if flapping and self.flight_time < LONGEST_FLIGHT:
            self.air = max(self.air, 0.25)
        self.air = max(0.0, self.air - dt)
        if self.air > 0:
            self.height = approach(self.height, self.altitude, dt, 0.24)
            self.fall = 0.0
            return
        self.fall += 34 * dt
        self.height -= self.fall * dt
        if self.height <= 0:
            self.height = self.fall = 0.0
            if self.section == POND:
                events.append((SPLASHED, self.launched))
            else:
                events.append((TOUCHED_DOWN, None))
            self.launched = False

    def _jump(self, duration: float, altitude: float) -> None:
        self.air, self.altitude, self.flight_time = duration, altitude, 0.0
        self.height = max(self.height, 0.5)

    def _accelerate(self, dt: float) -> None:
        self.boost = max(0.0, self.boost - dt)
        self.bump = max(0.0, self.bump - dt)
        if self.finished:
            self.speed = approach(self.speed, 10.0, dt, 0.7)
            return
        speed = SECTIONS[self.section][1]
        gain = BOOST * min(1.0, 2 * self.boost)
        gain += DRAFT * self.drafting
        gain += self.spin * (SPIN_SLIDE if self.section == SLIDE else SPIN_FLAT)
        gain -= SLOW * min(1.0, 2 * self.bump)
        # Back to the schedule, without showing it
        late = self.time - LIGHTS - self.nominal_time(self.position)
        gain += min(max(0.09 * late, -0.45), 0.35)
        if late > 6:
            gain += 0.1 * (late - 6)
        delay = 0.9 if self.section == LAWN else 0.35
        self.speed = approach(self.speed, speed * (1 + gain), dt, delay)

    def _advance(self, dt: float, events: list) -> None:
        was_finished = self.finished
        self.position += self.speed * dt
        section = self.locate(self.position)[0]
        if section != self.section:
            self.section = section
            events.append((ENTERED, section))
            if section == POND:  # From the end of the slide
                self.height += POND_DROP
                self._jump(LAUNCH, LAUNCH_ALTITUDE)
                self.launched = True
                events.append((LAUNCHED, None))
        if self.finished and not was_finished:
            self.finish_time = self.time
            events.append((FINISHED, self.rank))

    def _meet(self, dt: float, events: list) -> None:
        was_drafting, self.drafting = self.drafting, False
        for item in self.items[self.next_item :]:
            ahead = item.position - self.position
            if ahead > 3.0:
                break
            side = abs(item.x - self.x)
            if item.kind == TRAIL:
                inside = ahead < 0 < ahead + item.length
                if inside and side < TRAIL_X and self.height < CLEAR:
                    self.drafting = True
                    self._deserve(0.05 * dt)
            elif item.done or ahead > 1.0 or ahead < -4.0:
                continue
            elif item.kind == DROP:
                high = self.height > CLEAR
                if side < DROP_X and high == bool(item.variant):
                    item.done = True
                    self.drops += 1
                    self.boost = BOOST_TIME
                    self._deserve(0.028)
                    events.append((CAUGHT, item))
            elif item.kind == CAP and side < CAP_X and self.height < CLEAR:
                item.done = True
                self._jump(LEAP, LEAP_ALTITUDE)
                self._deserve(0.03)
                events.append((BOUNCED, item))
            elif item.kind == STONE and side < OBSTACLE_X and self.height < CLEAR:
                item.done = True
                if not self.spinning:
                    self.bump = 0.7
                events.append((BROKEN if self.spinning else BUMPED, item))
        while self.next_item < len(self.items):
            item = self.items[self.next_item]
            if item.position + item.length > self.position - 6:
                break
            self.next_item += 1
        if self.drafting and not was_drafting:
            events.append((DRAFTED, None))

    def _move_rivals(self, dt: float, events: list) -> None:
        progress = self.position / self.length
        merit = self.merit
        if progress < SPRINT:  # The cheater is always a bit ahead
            merit = min(merit, THRESHOLDS[-1] - 0.13)
        elif self.merit > PLAYED:
            merit = 1.1
        if merit > 1 and not self.fizzled:
            self.fizzled = True
            events.append((FIZZLED, None))
        for rival in self.rivals:
            wave = math.sin(0.9 * self.time + 2.1 * rival.index)
            target = GAP * (rival.threshold - merit) + 5 * wave
            if progress > SPRINT and merit <= 1:  # A close finish, for everybody
                target = 6.0 + 5.0 * rival.index
            target = min(max(target, -26.0), 75.0)
            if self.section == CRAWL:
                target = 9.0 + 10.0 * rival.index
            if self.finished:
                target = rival.gap  # They brake together
            step = (target - rival.gap) * min(1.0, 0.9 * dt)
            limit = (26.0 if merit > 1 else 15.0) * dt
            rival.gap += min(max(step, -limit), limit)
            # Overtaken for the first time
            if rival.ahead and rival.gap < -1:
                rival.ahead = False
                self.overtaken += 1
                events.append((OVERTOOK, rival.index))
            rival.change -= dt
            if rival.change < 0:
                rival.change = 2.5 + (1.7 * rival.index + self.time) % 2.5
                rival.lane = LANES[int(self.time + 1.9 * rival.index) % 3]
            lane = rival.lane
            if abs(rival.gap) < 9 and abs(rival.x - self.x) < 6.5:  # Polite
                push = math.copysign(7.0, rival.x - self.x or 1)
                lane = self.x + push
                if abs(lane) > MAX_X + 1:
                    lane = self.x - push
            lane = min(max(lane, -MAX_X - 0.5), MAX_X + 0.5)
            rival.x = approach(rival.x, lane, dt, 0.55)
            # Each of them leaps from the slide too
            place = self.position + rival.gap - self.starts[POND]
            ratio = place / (1.25 * max(self.speed, 30.0))
            flight = 0.0 < ratio < 1.0
            rival.height = 0.0
            if flight:
                rival.height = POND_DROP * (1 - ratio) + 44 * ratio * (1 - ratio)

    def next_goal(self, distance: float) -> Optional[Item]:
        """The closest thing to catch on the path"""
        for item in self.items[self.next_item :]:
            ahead = item.position - self.position
            if ahead > distance:
                break
            if item.done or item.kind == STONE:
                continue
            if ahead + item.length > 1 and (item.kind == TRAIL or ahead > 1):
                return item
        return None

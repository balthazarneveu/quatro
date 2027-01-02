"""A young lion runs through the dry savanna: wherever it roars, the rain and the life return.

z goes along the way, x across it. The lion never gets hurt, and always arrives.
"""

import math
import random
from itertools import cycle
from typing import List, Optional, Tuple

from quatro.games.bird_world import Course, approach, ease

SPEED = 128.0  # Units per second
MAX_X = 36.0  # From the middle of the way
ROCK_TOP = 15.0
RAMP, SUMMIT = 400.0, 78.0  # Great rock at the end: length of the slope, height
LEAP_TIME, MIN_LEAP_TIME, MAX_LEAP_TIME = 0.95, 0.8, 1.7  # seconds
LEAP_AHEAD = 1.95  # seconds. An early gesture is not lost
LATE = 0.3  # seconds. The lion jumps alone
LANDING = 16.0  # Distance after an obstacle
WAIT, LONG_WAIT = 0.5, 3.4  # seconds on the rock: before the roar, without any gesture
INHALE, ROAR, LAST_ROAR = 0.45, 3.1, 4.2
STOP = 4.9  # Usual duration of a stop on a rock
ALIVE = 0.62  # Part of the way to the next rock which turns green
FLOWER_AHEAD = 62.0  # They open in front of the lion
FLOWER_REACH, HELP, MAX_REACH = 14.0, 3.0, 26.0
SMALL_ROAR_PAUSE = 3.5
SMALL_ROAR_RADIUS = 75.0

LOG, STREAM, RAVINE = "log", "stream", "ravine"
SIZES = {LOG: 9.0, STREAM: 52.0, RAVINE: 46.0}  # Along the way
HEIGHTS = {LOG: 17.0, STREAM: 13.0, RAVINE: 19.0}  # Of the leaps

RUNNING, WAITING, ROARING = range(3)
# Events
LEAP, GREAT, HOP, SPLASH, LAND = "leap", "great", "hop", "splash", "land"
BLOOM, CLIMB, WAVE, DONE, SMALL_ROAR = "bloom", "climb", "wave", "done", "small_roar"


class Flower:
    """Closed until the lion comes close to it"""

    def __init__(self, position: float, x: float):
        self.position, self.x = position, x
        self.open = self.passed = False


class Obstacle:
    """position: of its middle"""

    def __init__(self, position: float, kind: str):
        self.position, self.kind = position, kind
        self.size = SIZES[kind]
        self.passed = self.splashed = False

    @property
    def start(self) -> float:
        return self.position - self.size / 2

    @property
    def end(self) -> float:
        return self.position + self.size / 2


class Savanna:
    def __init__(self, duration: float):
        self.duration = duration
        self.num_rocks = 3 if duration < 80 else 5  # Without the great one
        stops = self.num_rocks * STOP + 4.5
        self.leg = (duration - stops) * SPEED / (self.num_rocks + 1)
        self.length = self.leg * (self.num_rocks + 1)  # The top of the great rock
        self.course = Course(self.length)
        self.rocks = [self.leg * (index + 1) for index in range(self.num_rocks)]
        self.rocks.append(self.length)
        self.obstacles: List[Obstacle] = []
        self.flowers: List[Flower] = []
        self._place()
        self.position = self.x = self.y = 0.0
        self.speed, self.turn = SPEED, 0.0  # turn: -1 to 1
        self.state = RUNNING
        self.state_time = 0.0
        self.roars = 0  # Number of rocks where the lion has roared
        self.radius: Optional[float] = None  # Of the wave
        self.leap: Optional[List[float]] = (
            None  # start, duration, height, first, last y
        )
        self.leap_age = 0.0
        self.wanted = 0.0  # seconds since an early gesture
        self.was_asking = False
        self.since_roar = 0.0
        self.bloomed = self.great = self.missed = 0

    def _place(self) -> None:
        kinds = cycle((LOG, STREAM, RAVINE))
        side = random.choice((-1, 1))
        for leg in range(self.num_rocks + 1):
            start = leg * self.leg
            places = (0.36, 0.68)
            if leg == self.num_rocks:  # The great rock needs room
                places = (0.34,)
            limits = [start + (150 if leg else 260)]
            for place in places:
                obstacle = Obstacle(start + place * self.leg, next(kinds))
                self.obstacles.append(obstacle)
                limits += [obstacle.start - 70, obstacle.end + 110]
            last = RAMP + 40 if leg == self.num_rocks else 130
            limits.append(start + self.leg - last)
            for first, end in zip(limits[::2], limits[1::2]):
                side = -side
                count = max(2, min(5, int((end - first) / 62) + 1))
                far = random.uniform(15, 30)
                for index in range(count):
                    ratio = index / (count - 1)
                    bend = math.sin(math.pi * ratio)
                    self.flowers.append(
                        Flower(first + (end - first) * ratio, side * far * bend)
                        if count > 3
                        else Flower(first + (end - first) * ratio, side * far)
                    )

    @property
    def progress(self) -> float:
        return min(self.position / self.length, 1.0)

    @property
    def last(self) -> bool:
        """On the great rock, or climbing it"""
        return self.roars >= self.num_rocks

    @property
    def rock(self) -> float:
        """Next one, or the one under the lion"""
        return self.rocks[min(self.roars, self.num_rocks)]

    @property
    def leap_ratio(self) -> Optional[float]:
        return None if self.leap is None else min(self.leap_age / self.leap[0], 1.0)

    @property
    def roaring(self) -> float:
        """0 = no, otherwise the time since the lion opens its mouth"""
        return max(self.state_time - INHALE, 0.0) if self.state == ROARING else 0.0

    def ground(self, position: float) -> float:
        """Height of the slope of the great rock"""
        return SUMMIT * ease((position - self.length + RAMP) / (RAMP - 30)) ** 1.2

    def next_obstacle(self) -> Optional[Obstacle]:
        for obstacle in self.obstacles:
            if not obstacle.passed:
                return obstacle
        return None

    def next_flower(self, ahead: float) -> Optional[Flower]:
        """Within this duration, in seconds"""
        for flower in self.flowers:
            distance = flower.position - self.position
            if -2 < distance < ahead * SPEED and not flower.open:
                return flower
        return None

    def update(
        self, dt: float, steering=0.0, leap=False, roar=False, playing=True
    ) -> List[Tuple[str, float]]:
        """One step.

        Args:
            steering: -1 to 1, wanted place across the way
            leap: the arms are raised, or the player jumps
            roar: the arms are open

        Returns:
            (name, strength or position) of the events
        """
        events: List[Tuple[str, float]] = []
        self.state_time += dt
        self.since_roar += dt
        if self.radius is not None:
            self._spread(dt)
        asking = leap and not self.was_asking
        self.was_asking = leap
        if self.state == RUNNING:
            self._run(dt, steering if playing else 0.0, playing)
            self._look_for_leaps(dt, asking and playing, leap and playing, events)
            self._pass_flowers(events)
            if roar and playing and self.since_roar > SMALL_ROAR_PAUSE:
                near = self.rock - self.position < 1.6 * SPEED
                if not near and self.leap is None:
                    self.since_roar = 0.0
                    events.append((SMALL_ROAR, self.position))
        elif self.state == WAITING:
            self.speed = 0.0
            self.x = approach(self.x, 0.0, dt, 0.3)
            self.turn = approach(self.turn, 0.0, dt, 0.15)
            ready = (roar or leap) and self.state_time > WAIT
            if playing and (ready or self.state_time > LONG_WAIT):
                self._change(ROARING)
        elif self.state == ROARING:
            self._roar(dt, events)
        return events

    def _change(self, state: int) -> None:
        self.state, self.state_time = state, 0.0

    def _run(self, dt: float, steering: float, playing: bool) -> None:
        speed = SPEED if playing else 0.75 * SPEED
        obstacle = self.next_obstacle()
        if obstacle and obstacle.kind == STREAM and self.leap is None:
            if obstacle.start < self.position < obstacle.end:
                speed *= 0.72
        if self.last:  # The slope
            speed *= 1 - 0.3 * ease((self.position - self.length + RAMP) / 150)
        self.speed = approach(self.speed, speed, dt, 0.25)
        before = self.x
        target = min(max(steering, -1.0), 1.0) * MAX_X
        room = self.rock - self.position - 150
        if room < 0:  # In the middle of the rock
            target *= max(1 + room / 150, 0.0)
        self.x = approach(self.x, target, dt, 0.24)
        self.turn = approach(self.turn, (self.x - before) / dt / 75, dt, 0.1)
        self.turn = min(max(self.turn, -1.0), 1.0)
        self.position += self.speed * dt
        if self.leap is None:
            self.y = self.ground(self.position)
        if self.last and self.position >= self.length:
            self.position = self.length
            self._change(WAITING)

    def _look_for_leaps(self, dt: float, asking: bool, held: bool, events) -> None:
        if self.leap is not None:
            self._fly(dt, events)
            return
        self.wanted = self.wanted - dt if self.wanted > 0 else 0.0
        if asking:
            self.wanted = LEAP_AHEAD
        # Up on the rock
        if not self.last:
            distance = self.rock - self.position
            if distance < LEAP_TIME * SPEED:
                self._take_off(distance / self.speed, 9.0, ROCK_TOP)
                events.append((CLIMB, self.position))
                return
        obstacle = self.next_obstacle()
        ahead = math.inf
        if obstacle:
            ahead = (obstacle.start - self.position) / SPEED
            if self.position > obstacle.end:
                obstacle.passed = True
                return
        if ahead < 0:
            return
        if (self.wanted or held) and ahead < MAX_LEAP_TIME - 0.55:
            self._jump_over(obstacle)
            self.great += 1
            self.wanted = 0.0
            events += [(LEAP, self.position), (GREAT, obstacle.position)]
        elif ahead < LATE and obstacle.kind != STREAM:
            self._jump_over(obstacle)
            events.append((HOP, obstacle.position))
        elif ahead < 0.05 and not obstacle.splashed:
            obstacle.splashed = True
            events.append((SPLASH, obstacle.position))
        elif asking and ahead > LEAP_AHEAD and self._is_free():
            self._take_off(LEAP_TIME, 13.0, 0.0)
            self.wanted = 0.0
            events.append((LEAP, self.position))

    def _is_free(self) -> bool:
        """Far enough from the next rock for a leap just for fun"""
        room = RAMP + 150 if self.last else 2.2 * LEAP_TIME * SPEED
        return self.rock - self.position > room

    def _jump_over(self, obstacle: Obstacle) -> None:
        duration = (obstacle.end + LANDING - self.position) / SPEED
        duration = min(max(duration, MIN_LEAP_TIME), MAX_LEAP_TIME)
        self._take_off(duration, HEIGHTS[obstacle.kind], 0.0)
        obstacle.passed = True

    def _take_off(self, duration: float, height: float, end: float) -> None:
        self.leap = [duration, height, self.y, end]
        self.leap_age = 0.0

    def _fly(self, dt: float, events) -> None:
        duration, height, first, last = self.leap
        self.leap_age += dt
        ratio = self.leap_age / duration
        if ratio < 1:
            base = first + (last - first) * ease(ratio)
            self.y = base + height * 4 * ratio * (1 - ratio)
            return
        self.leap = None
        self.y = last
        events.append((LAND, self.position))
        if last == ROCK_TOP:
            self.position = self.rock
            self._change(WAITING)

    def _pass_flowers(self, events) -> None:
        reach = min(FLOWER_REACH + HELP * self.missed, MAX_REACH)
        for flower in self.flowers:
            ahead = flower.position - self.position
            if flower.passed or ahead > FLOWER_AHEAD:
                continue
            if not flower.open and abs(flower.x - self.x) < reach:
                flower.open = True
                self.bloomed += 1
                self.missed = 0
                events.append((BLOOM, flower.position))
            if ahead < -4:
                flower.passed = True
                self.missed += not flower.open

    def _roar(self, dt: float, events) -> None:
        if self.state_time >= INHALE > self.state_time - dt:
            self.radius = 1.0
            events.append((WAVE, self.rock))
        if self.last:
            if self.state_time > LAST_ROAR and self.roars == self.num_rocks:
                self.roars += 1
                events.append((DONE, self.rock))
                self._change(WAITING)
                self.state_time = -math.inf
        elif self.state_time > ROAR:
            self.roars += 1
            self.since_roar = 0.0
            self._change(RUNNING)
            self.speed = SPEED
            self._take_off(LEAP_TIME, 7.0, 0.0)
            events.append((LEAP, self.position))

    def _spread(self, dt: float) -> None:
        """The wave goes faster and faster"""
        self.radius += (150 + 0.75 * self.radius) * dt
        if self.radius > 1500:
            self.radius = None

    def alive_limit(self, rock: int) -> float:
        """End of the land which turns green thanks to this rock"""
        if rock >= self.num_rocks:
            return math.inf
        return self.rocks[rock] + ALIVE * self.leg

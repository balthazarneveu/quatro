"""Simulation of the walk of a small dinosaur. No graphics here.

The distances are in pixels, for a screen of 720 x 1280. The story depends on the time: the
child who does not run sees everything too.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

WALK, RUN = 100.0, 115.0  # Speed without running, and what running adds
AHEAD = 640.0  # Obstacles are created at this distance
NEAR = 78.0  # The small dinosaur jumps at this distance of the obstacle
EARLY = 1.3  # seconds: a jump made before the obstacle still counts
LEAP, HOP = 1.0, 0.62  # Duration in seconds
LEAP_HEIGHT, HOP_HEIGHT = 190.0, 66.0
ROAR = 1.3  # seconds
NUM_GIANTS = 3  # In the jungle
NUM_SINGERS = 4  # Above the trees
NUM_FRIENDS = 4
FRIEND_ENERGY = 2.6  # seconds of running for each friend
FRIEND_PATIENCE = 0.085  # A friend comes anyway, for each of these parts of the story
LOG, STREAM = range(2)
# Relative to the duration
LAST_OBSTACLE = 0.3
WAKE, AWAKE = 0.34, 0.4  # The giants wait for a roar, then get up anyway
RISE = 0.085  # Duration
LANDING = (0.5, 0.545)  # The large head comes down to the path
LIFT = (0.565, 0.68)
FINALE = 0.92
# Events of Trek.update
LEAPT, HOPPED, LANDED, FRIEND, ROARED = "leap", "hop", "land", "friend", "roar"
RISING, CALLED, HEAD_DOWN, BOARD = "rising", "called", "head_down", "board"
ABOVE, ANSWER, CHORUS, STARTLED = "above", "answer", "chorus", "startled"


def ease(value: float, start: float, end: float) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Obstacle:
    position: float
    kind: int
    done: bool = False
    fruits: bool = True  # Above it, for a large jump


class Trek:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = self.position = 0.0
        self.vigor = 0.0  # 0 to 1: how fast the child runs
        self.energy = 0.0
        self.friends: List[float] = []  # Time of their arrival
        self.obstacles: List[Obstacle] = []
        self.next_obstacle = 900.0
        self.jump: Optional[float] = None
        self.jump_duration, self.jump_height = HOP, HOP_HEIGHT
        self.wish = 0.0  # seconds: the child has just jumped
        self.roar = 0.0  # seconds left
        self.wake_time: Optional[float] = None  # Of the giants
        self.answers = [0.0] * NUM_SINGERS  # seconds of singing left
        self.waiting: List[Tuple[float, int]] = []  # Answers to come
        self.call_time = 0.0  # Since the last roar
        self.leaps = self.hops = self.roars = self.songs = self.fruits = 0
        self.passed: set = set()

    # The story

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    def rise(self, giant: int) -> float:
        """0 = a hill, 1 = a giant on its feet"""
        if self.wake_time is None:
            return 0.0
        start = self.wake_time + 0.035 * giant * self.duration
        return ease(self.time, start, start + RISE * self.duration)

    @property
    def head_down(self) -> float:
        return ease(self.progress, *LANDING)

    @property
    def lift(self) -> float:
        """0 = on the path, 1 = above the trees"""
        return ease(self.progress, *LIFT)

    @property
    def boarded(self) -> bool:
        return self.progress >= LANDING[1]

    @property
    def above(self) -> bool:
        return self.lift > 0.97

    @property
    def speed(self) -> float:
        return WALK + RUN * self.vigor

    @property
    def height(self) -> float:
        """Of the jump"""
        if self.jump is None:
            return 0.0
        ratio = self.jump / self.jump_duration
        return 4 * self.jump_height * ratio * (1 - ratio)

    def update(
        self, dt: float, running=0.0, jump=False, arms_up=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            running: 0 to 1
            arms_up: the child has just raised the arms
        """
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
        running = running if playing else 0.0
        self.vigor += (running - self.vigor) * min(1.0, 2.5 * dt)
        self.position += self.speed * dt
        self.energy += running * dt
        self.roar = max(0.0, self.roar - dt)
        self.wish = max(0.0, self.wish - dt)
        self.answers = [max(0.0, left - dt) for left in self.answers]
        if playing:
            self._tell(events)
            self._invite(events)
            if arms_up and self.roar == 0:
                self._call(events)
            if jump:
                self.wish = EARLY
        self._jump(dt, playing, events)
        self._sing(dt, events)
        return events

    def _once(self, event: str, condition: bool, events: list) -> None:
        if condition and event not in self.passed:
            self.passed.add(event)
            events.append((event, None))

    def _tell(self, events: list) -> None:
        if self.wake_time is None and self.progress >= AWAKE:
            self._wake(events)
        self._once(HEAD_DOWN, self.progress >= LANDING[0], events)
        self._once(BOARD, self.boarded, events)
        self._once(ABOVE, self.above, events)
        if self.progress >= FINALE and CHORUS not in self.passed:
            self._once(CHORUS, True, events)
            self.roar = ROAR
            self.waiting = [(0.25 * index, index) for index in range(NUM_SINGERS)]

    def _wake(self, events: list) -> None:
        self.wake_time = self.time
        events.append((RISING, None))

    def _invite(self, events: list) -> None:
        """Friends come when the child runs, and after a while anyway"""
        count = len(self.friends)
        if count == NUM_FRIENDS or self.progress > LANDING[0]:
            return
        ready = self.energy > FRIEND_ENERGY * (count + 1)
        if ready or self.progress > FRIEND_PATIENCE * (count + 1.4):
            self.friends.append(self.time)
            events.append((FRIEND, count))

    def _call(self, events: list) -> None:
        self.roar = ROAR
        self.roars += 1
        events.append((ROARED, None))
        if self.wake_time is None and self.progress >= WAKE:
            events.append((CALLED, None))
            self._wake(events)
        elif self.above:  # The closest first
            self.waiting = [(0.45 + 0.32 * i, i) for i in range(NUM_SINGERS)]

    def _sing(self, dt: float, events: list) -> None:
        self.waiting = [(delay - dt, index) for delay, index in self.waiting]
        for delay, index in self.waiting:
            if delay <= 0:
                self.answers[index] = 1.5
                self.songs += 1
                events.append((ANSWER, index))
        self.waiting = [(delay, index) for delay, index in self.waiting if delay > 0]

    def _jump(self, dt: float, playing: bool, events: list) -> None:
        on_the_path = self.progress < LAST_OBSTACLE
        while self.next_obstacle < self.position + AHEAD:
            if on_the_path:
                kind = random.choice((LOG, LOG, STREAM))
                self.obstacles.append(Obstacle(self.next_obstacle, kind))
            self.next_obstacle += random.uniform(620, 800)
        self.obstacles = [o for o in self.obstacles if o.position > self.position - 400]
        if self.jump is not None:
            self.jump += dt
            if self.jump >= self.jump_duration:
                self.jump = None
                events.append((LANDED, self.jump_height == LEAP_HEIGHT))
            return
        ahead = [o for o in self.obstacles if not o.done and o.position > self.position]
        distance = ahead[0].position - self.position if ahead else math.inf
        if distance < NEAR:
            obstacle = ahead[0]
            obstacle.done = True
            self._start(self.wish > 0, obstacle, events)
        elif self.wish > 0 and distance > NEAR + EARLY * self.speed:  # For fun
            self._start(True, None, events)

    def _start(self, large: bool, obstacle: Optional[Obstacle], events: list) -> None:
        self.jump = 0.0
        self.wish = 0.0
        self.jump_duration = LEAP if large else HOP
        self.jump_height = LEAP_HEIGHT if large else HOP_HEIGHT
        self.leaps += large
        self.hops += not large
        if large and obstacle is not None:
            obstacle.fruits = False
            self.fruits += 1
        events.append((LEAPT if large else HOPPED, obstacle))

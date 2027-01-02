"""Simulation of a zebra galloping through a land of striped hills. No graphics here.

Distances are in meters: z goes forward, x to the right of the road, heights go up.
"""

import math
import random
from typing import List, Optional, Tuple

import numpy as np

from quatro.games.zebra_world import FALLING, HORIZONTAL, RISING, VERTICAL

SPEED, FASTER = 8.5, 2.0  # m/s. Slow enough for the stripes not to flash
SPACING = 84.0  # Between two gates
FIRST_GATE = 62.0
SIGHT = 52.0  # The gesture counts from this distance
OPENING = 15.0  # A gate opens at this distance
HELP = 19.0  # Without the gesture, the zebra finds the stripes alone
HOLD = 0.45  # seconds: to keep the right gesture
GAP, GAP_LENGTH = 31.0, 4.0  # After each gate
TUNNEL, TUNNEL_LENGTH = 16.0, 40.0
TUNNEL_SCENE = 2
ARCH = 62.0
BALLS = (16.0, 20.0, 24.0)
LION = 11.0
NEAR = 1.6  # Distance of the jump
EARLY = 1.2  # seconds: a jump made before the gap still counts
LEAP, HOP = 1.1, 0.8  # seconds
LEAP_HEIGHT, HOP_HEIGHT = 2.6, 1.2
ROAD = 3.4  # Largest distance to the middle
SOLVED, HELPED, OPENED, PASSED, LIONS, BALL, LEAPT, HOPPED, LANDED, FLOOD = (
    "solved",
    "helped",
    "opened",
    "passed",
    "lion",
    "ball",
    "leapt",
    "hopped",
    "landed",
    "flood",
)


def find_direction(motion) -> Optional[int]:
    """Direction of the stripes made by the arms. None: no particular gesture"""
    left, right = motion.is_raised(0), motion.is_raised(1)
    if left and right:
        return VERTICAL
    if left != right:
        return RISING if right else FALLING
    if motion.spread > 0.45 and motion.hands_visible and motion.hands[0] is not None:
        if abs(motion.bank) < 0.6:
            return HORIZONTAL
        return FALLING if motion.bank > 0 else RISING
    return None


def middle(z):
    """Curves of the road"""
    return 9 * np.sin(0.026 * z) + 3 * np.sin(0.061 * z + 2)


def turn(z):
    """Slope of middle"""
    return 0.234 * np.cos(0.026 * z) + 0.183 * np.cos(0.061 * z + 2)


def road_height(z):
    return 1.35 * np.sin(0.085 * z) + 0.55 * np.sin(0.19 * z + 1)


def height(x, z):
    """The road rolls like waves, between large hills"""
    side = np.clip((np.abs(x) - 8) / 26, 0, 1)
    side = side * side * (3 - 2 * side)
    hills = 9 + 6 * np.sin(0.05 * z + 1.3 * np.sign(x) + 0.08 * x)
    return road_height(z) + side * hills


def choose_directions(count: int) -> List[int]:
    """The easiest ones first. Never the same one twice in a row"""
    tilted = [RISING, FALLING]
    random.shuffle(tilted)
    first = [VERTICAL, HORIZONTAL, *tilted]
    while len(first) < count:
        others = [d for d in (VERTICAL, HORIZONTAL, RISING, FALLING) if d != first[-1]]
        first.append(random.choice(others))
    return first[:count]


class Gate:
    def __init__(self, index: int, direction: int):
        self.index, self.direction = index, direction
        self.z = FIRST_GATE + index * SPACING
        self.solved = self.by_child = False
        self.open = 0.0  # 0 to 1
        self.side = -1 if index % 2 else 1  # Of the lion
        self.lane = random.choice((-1, 1)) * 2.0  # Of the balls

    @property
    def gap(self) -> Optional[float]:
        return None if self.index == TUNNEL_SCENE else self.z + GAP


class Ride:
    """The zebra, the gates and the gaps"""

    def __init__(self, duration: float):
        self.duration = duration
        self.time = self.position = self.x = 0.0
        self.speed = SPEED
        count = max(4, int((0.84 * duration * SPEED - FIRST_GATE) / SPACING) + 1)
        directions = choose_directions(count)
        self.gates = [Gate(i, direction) for i, direction in enumerate(directions)]
        self.passed = 0  # Gates
        self.held = 0.0
        self.wanted: Optional[int] = None  # Stripes of the zebra, None = its own ones
        self.balls = [
            [gate.z + ahead, gate.lane, False] for gate in self.gates for ahead in BALLS
        ]
        self.collected = self.leaps = self.hops = 0
        self.jump: Optional[float] = None
        self.jump_duration, self.jump_height = HOP, HOP_HEIGHT
        self.wish = 0.0
        self.done: set = set()  # Gaps and lions

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def finale(self) -> bool:
        return self.passed >= len(self.gates)

    @property
    def gate(self) -> Optional[Gate]:
        """The next one"""
        return None if self.finale else self.gates[self.passed]

    @property
    def active(self) -> Optional[Gate]:
        """The gate which waits for the gesture"""
        gate = self.gate
        if gate is None or gate.solved or gate.z - self.position > SIGHT:
            return None
        return gate

    @property
    def by_child(self) -> int:
        return sum(gate.by_child for gate in self.gates)

    @property
    def up(self) -> float:
        """Height of the jump"""
        if self.jump is None:
            return 0.0
        ratio = self.jump / self.jump_duration
        return 4 * self.jump_height * ratio * (1 - ratio)

    def next_gap(self) -> Optional[float]:
        for gate in self.gates:
            if gate.gap is not None and gate.gap not in self.done:
                return gate.gap
        return None

    def update(
        self, dt: float, gesture=None, steer=0.0, running=0.0, jump=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail)"""
        events: List[Tuple[str, object]] = []
        self.time += dt if playing else 0.0
        target = SPEED + FASTER * (running if playing else 0.0)
        self.speed += (target - self.speed) * min(1.0, 2 * dt)
        self.position += self.speed * dt
        goal = ROAD * min(max(steer, -1.0), 1.0) if playing else 0.0
        self.x += (goal - self.x) * min(1.0, 4 * dt)
        self._match(dt, gesture if playing else None, events)
        for ball in self.balls:
            if not ball[2] and abs(ball[0] - self.position) < 0.6:
                if abs(ball[1] - self.x) < 1.9:
                    ball[2] = True
                    self.collected += 1
                    events.append((BALL, ball[1]))
        self.wish = EARLY if jump and playing else max(0.0, self.wish - dt)
        self._jump(dt, events)
        return events

    def _match(self, dt: float, gesture: Optional[int], events: list) -> None:
        self.wanted = gesture
        gate = self.gate
        if gate is None:
            return
        ahead = gate.z - self.position
        if self.active is not None:
            # A short error of the detection does not matter
            right = gesture == gate.direction
            self.held = max(0.0, self.held + (dt if right else -0.5 * dt))
            if self.held >= HOLD:
                gate.solved = gate.by_child = True
                events.append((SOLVED, gate))
            elif ahead < HELP:
                gate.solved = True
                events.append((HELPED, gate))
        if gate.solved:
            self.wanted = gate.direction
            if ahead < OPENING:
                if gate.open == 0:
                    events.append((OPENED, gate))
                gate.open = min(1.0, gate.open + dt / 0.8)
        if ahead <= 0:
            self.passed += 1
            self.held = 0.0
            events.append((PASSED, gate))
            events.append((LIONS, gate))
            if self.finale:
                events.append((FLOOD, None))

    def _jump(self, dt: float, events: list) -> None:
        if self.jump is not None:
            self.jump += dt
            if self.jump >= self.jump_duration:
                self.jump = None
                events.append((LANDED, self.jump_height == LEAP_HEIGHT))
            return
        gap = self.next_gap()
        ahead = math.inf if gap is None else gap - self.position
        if ahead < NEAR:
            self.done.add(gap)
            self._leap(self.wish > 0, events)
        elif self.wish > 0 and ahead > NEAR + EARLY * self.speed:  # For fun
            self._leap(True, events)

    def _leap(self, large: bool, events: list) -> None:
        self.jump, self.wish = 0.0, 0.0
        self.jump_duration = LEAP if large else HOP
        self.jump_height = LEAP_HEIGHT if large else HOP_HEIGHT
        self.leaps += large
        self.hops += not large
        events.append((LEAPT if large else HOPPED, None))

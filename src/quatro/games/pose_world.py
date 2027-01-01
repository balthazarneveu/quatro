"""Simulation of the little train: copy the poses to open the gates. No graphics here.

Nobody loses: the train waits in front of the gate, which becomes easier with time.
"""

import math
import random
from typing import List, NamedTuple, Optional, Tuple

import pygame

from quatro.control.pose_control import Arm, BodyPose

NUM_GATES = 10
FIRST_GATE = 190.0  # Position on the railway
GATE_SPACING = 185.0
STOP_DISTANCE = 32.0  # Between the train and a closed gate
MATCH_DISTANCE = 120.0  # The pose counts when the gate is closer than this
ARRIVAL = 170.0  # Between the last gate and the station

SPEED = 27.0  # units per second
ACCELERATION = 16.0
BRAKING = 11.0
HOLD_DURATION = 0.8  # seconds. Keep the pose
TOLERANCE = 34.0  # degrees
FOREARM_TOLERANCE = 1.3  # Relative to the upper arm
HELP_TOLERANCE = 20.0  # Added progressively...
HELP_START, HELP_END = 5.0, 15.0  # ...after waiting in front of the gate
OPEN_ANYWAY = 25.0

# Events
OPEN, HELPED, ARRIVED = "open", "helped", "arrived"


class Pose(NamedTuple):
    """Angles of the upper arm and of the forearm: 0 = down, 90 = outside, 180 = up.

    The first arm is on the left of the screen.
    """

    name: str
    arms: Tuple[Tuple[float, float], Tuple[float, float]] = ((0, 0), (0, 0))
    profile: bool = False


EASY_POSES = [
    Pose("L'AVION", ((90, 90), (90, 90))),
    Pose("LE Y", ((132, 132), (132, 132))),
]
POSES = [
    Pose("LE CACTUS", ((90, 175), (90, 175))),
    Pose("LA FUSÉE", ((174, 178), (174, 178))),
    Pose("LE SUPER-HÉROS", ((170, 175), (52, -52))),
    Pose("LA THÉIÈRE", ((52, -52), (95, 150))),
    Pose("LE ROBOT", ((90, 175), (90, 5))),
    Pose("LE TOBOGGAN", ((130, 130), (50, 50))),
    Pose("LE CHEF", ((52, -52), (52, -52))),
]
PROFILE = Pose("DE PROFIL", profile=True)


def get_direction(angle: float, side: int) -> pygame.Vector2:
    """Side: 0 = on the left of the screen, 1 = on the right"""
    sign = 1 if side else -1
    radians = math.radians(angle)
    return pygame.Vector2(sign * math.sin(radians), math.cos(radians))


def arm_matches(arm: Arm, side: int, pose: Pose, tolerance: float) -> bool:
    if arm.upper is None:
        return False
    upper, fore = (get_direction(angle, side) for angle in pose.arms[side])
    if _difference(arm.upper, upper) > tolerance:
        return False
    # The hands may be out of the image
    limit = FOREARM_TOLERANCE * tolerance
    return arm.fore is None or _difference(arm.fore, fore) <= limit


def _difference(first: pygame.Vector2, second: pygame.Vector2) -> float:
    return abs((first.angle_to(second) + 180) % 360 - 180)


def pose_matches(body: BodyPose, pose: Pose, tolerance: float = TOLERANCE) -> bool:
    if pose.profile:
        return body.profile
    return all(
        arm_matches(arm, side, pose, tolerance) for side, arm in enumerate(body.arms)
    )


class Gate:
    def __init__(self, position: float, pose: Pose):
        self.position, self.pose = position, pose
        self.open = False
        self.perfect = False  # Opened before the train stops
        self.opening = 0.0  # From 0 to 1


class TrainWorld:
    def __init__(self):
        poses = random.sample(POSES, len(POSES))
        poses.insert(random.randint(2, 4), PROFILE)
        poses = (EASY_POSES + poses)[:NUM_GATES]
        self.gates = [
            Gate(FIRST_GATE + index * GATE_SPACING, pose)
            for index, pose in enumerate(poses)
        ]
        self.end = self.gates[-1].position + ARRIVAL
        self.position = 0.0
        self.speed = 0.0
        self.progress = 0.0  # Of the current pose, from 0 to 1
        self.matching = False
        self.waiting = 0.0  # Time in front of the gate
        self.arrived = False

    @property
    def gate(self) -> Optional[Gate]:
        """Next closed gate"""
        return next((gate for gate in self.gates if not gate.open), None)

    @property
    def tolerance(self) -> float:
        ratio = (self.waiting - HELP_START) / (HELP_END - HELP_START)
        return TOLERANCE + HELP_TOLERANCE * min(max(ratio, 0.0), 1.0)

    @property
    def num_perfect(self) -> int:
        return sum(gate.perfect for gate in self.gates)

    def update(
        self, dt: float, body: BodyPose, playing: bool = True, cheat: bool = False
    ) -> List[str]:
        """Move the train, compare the poses.

        Args:
            playing: False to wait for the player
            cheat: The pose is always right (keyboard)
        """
        gate = self.gate
        stop = gate.position - STOP_DISTANCE if gate else self.end
        # Speed allowing to stop at the right place
        room = max(stop - self.position, 0.0)
        target = min(SPEED, math.sqrt(2 * BRAKING * room)) if playing else 0.0
        change = ACCELERATION * dt if target > self.speed else 2 * BRAKING * dt
        self.speed += min(max(target - self.speed, -change), change)
        self.position = min(self.position + self.speed * dt, stop)
        for other in self.gates:
            if other.open:
                other.opening = min(1.0, other.opening + 2 * dt)
        if gate is None:
            if not self.arrived and room < 0.5:
                self.arrived = True
                self.speed = 0.0
                return [ARRIVED]
            return []
        self.matching = False
        if not playing or gate.position - self.position > MATCH_DISTANCE:
            return []
        stopped = room < 1.0
        if stopped:
            self.waiting += dt
        self.matching = cheat or pose_matches(body, gate.pose, self.tolerance)
        if self.matching:
            self.progress += dt / HOLD_DURATION
        else:  # A short mistake is forgiven
            self.progress = max(0.0, self.progress - 0.7 * dt / HOLD_DURATION)
        helped = self.waiting > OPEN_ANYWAY
        if self.progress < 1 and not helped:
            return []
        gate.open = True
        gate.perfect = not stopped
        self.progress = self.waiting = 0.0
        self.matching = False
        return [HELPED if helped else OPEN]

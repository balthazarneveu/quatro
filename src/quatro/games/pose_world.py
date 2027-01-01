"""Simulation of the little train: copy the poses to open the gates. No graphics here.

Nobody loses: the train waits in front of the gate, which becomes easier with time.
The journey has several stages, with a station between them to rest the arms. The last
pose of each stage has to be held for longer, like in yoga.
"""

import math
import random
from typing import List, NamedTuple, Optional, Tuple

import pygame

from quatro.control.pose_control import Arm, BodyPose

NUM_STAGES = 4
STAGE_GATES = 5
NUM_GATES = NUM_STAGES * STAGE_GATES
FIRST_GATE = 190.0  # Position on the railway
GATE_SPACING = 185.0
STOP_DISTANCE = 32.0  # Between the train and a closed gate
MATCH_DISTANCE = 120.0  # The pose counts when the gate is closer than this
ARRIVAL = 170.0  # Between the last gate of a stage and the station
STATION_GAP = 170.0  # Additional distance between two stages
STATION_STOP = 5.0  # seconds

SPEED = 27.0  # units per second
ACCELERATION = 16.0
BRAKING = 11.0
HOLD_DURATION = 0.8  # seconds. Keep the pose
LONG_HOLD_DURATION = 4.0  # At the end of each stage
LONG_HOLD_MARGIN = 3.0  # A long pose is perfect even after a short stop
TOLERANCE = 34.0  # degrees
FOREARM_TOLERANCE = 1.3  # Relative to the upper arm
HELP_TOLERANCE = 20.0  # Added progressively...
HELP_START, HELP_END = 5.0, 15.0  # ...after waiting in front of the gate
OPEN_ANYWAY = 20.0

# Events
OPEN, HELPED, ARRIVED = "open", "helped", "arrived"
STATION, DEPARTURE = "station", "departure"


class Pose(NamedTuple):
    """Angles of the upper arm and of the forearm: 0 = down, 90 = outside, 180 = up.

    The first arm is on the left of the screen.
    """

    name: str
    arms: Tuple[Tuple[float, float], Tuple[float, float]] = ((0, 0), (0, 0))
    profile: bool = False

    def mirror(self) -> "Pose":
        return self._replace(arms=self.arms[::-1])


EASY_POSES = [
    Pose("L'AVION", ((90, 90), (90, 90))),
    Pose("LE Y", ((132, 132), (132, 132))),
]
SIMPLE_POSES = [
    Pose("LE CACTUS", ((90, 175), (90, 175))),
    Pose("LA FUSÉE", ((174, 178), (174, 178))),
    Pose("LE PINGOUIN", ((48, 70), (48, 70))),
    Pose("LA GIRAFE", ((174, 178), (10, 5))),
    Pose("L'ÉPOUVANTAIL", ((90, 5), (90, 5))),
    Pose("LE SOLEIL", ((130, 225), (130, 225))),
]
POSES = [
    Pose("LE SUPER-HÉROS", ((170, 175), (52, -52))),
    Pose("LA THÉIÈRE", ((52, -52), (95, 150))),
    Pose("LE ROBOT", ((90, 175), (90, 5))),
    Pose("LE TOBOGGAN", ((130, 130), (50, 50))),
    Pose("LE CHEF", ((52, -52), (52, -52))),
    Pose("L'HORLOGE", ((174, 178), (90, 90))),
    Pose("LA DANSEUSE", ((130, 225), (52, -52))),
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


def choose_poses() -> List[Pose]:
    """Easy poses first. The same pose never comes back too soon"""
    simple = random.sample(SIMPLE_POSES, len(SIMPLE_POSES))
    start = EASY_POSES + simple[: STAGE_GATES - len(EASY_POSES)]
    others = simple[len(start) - len(EASY_POSES) :] + POSES + [PROFILE]
    asymmetric = [pose for pose in others if pose.arms[0] != pose.arms[1]]
    missing = NUM_GATES - len(start) - len(others)
    others += [pose.mirror() for pose in random.sample(asymmetric, missing)]
    while True:
        random.shuffle(others)
        poses = start + others
        names = [pose.name for pose in poses]
        varied = all(len(set(names[i : i + 4])) == 4 for i in range(NUM_GATES - 3))
        if varied and PROFILE not in poses[STAGE_GATES - 1 :: STAGE_GATES]:
            return poses


class Gate:
    def __init__(self, position: float, pose: Pose, long: bool = False):
        self.position, self.pose = position, pose
        self.long = long  # Hold the pose and breathe
        self.open = False
        self.perfect = False  # Opened before the train stops
        self.opening = 0.0  # From 0 to 1

    @property
    def hold_duration(self) -> float:
        return LONG_HOLD_DURATION if self.long else HOLD_DURATION


class Station:
    """Between two stages: a friend gets on the train"""

    def __init__(self, position: float):
        self.position = position
        self.time = 0.0  # Since the arrival of the train
        self.done = False


class TrainWorld:
    def __init__(self):
        self.gates = []
        for index, pose in enumerate(choose_poses()):
            stage, rank = divmod(index, STAGE_GATES)
            position = FIRST_GATE + index * GATE_SPACING + stage * STATION_GAP
            self.gates.append(Gate(position, pose, long=rank == STAGE_GATES - 1))
        self.stations = [
            Station(gate.position + ARRIVAL) for gate in self.gates[:-1] if gate.long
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
    def stage(self) -> int:
        return sum(station.done for station in self.stations)

    @property
    def station(self) -> Optional[Station]:
        """Where the train is stopped"""
        return next((s for s in self.stations if s.time > 0 and not s.done), None)

    @property
    def near_station(self) -> bool:
        """The next stop is a station, not a gate"""
        gate = self.gate
        return gate is None or any(
            not station.done and station.position < gate.position
            for station in self.stations
        )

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
        station = next((s for s in self.stations if not s.done), None)
        if station and station.position < stop:
            stop = station.position
        else:
            station = None
        # Speed allowing to stop at the right place
        room = max(stop - self.position, 0.0)
        target = min(SPEED, math.sqrt(2 * BRAKING * room)) if playing else 0.0
        change = ACCELERATION * dt if target > self.speed else 2 * BRAKING * dt
        self.speed += min(max(target - self.speed, -change), change)
        self.position = min(self.position + self.speed * dt, stop)
        for other in self.gates:
            if other.open:
                other.opening = min(1.0, other.opening + 2 * dt)
        if station:
            return self._wait_at_station(station, dt) if room < 0.5 else []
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
            self.progress += dt / gate.hold_duration
        else:  # A short mistake is forgiven
            self.progress = max(0.0, self.progress - 0.7 * dt / gate.hold_duration)
        helped = self.waiting > OPEN_ANYWAY
        if self.progress < 1 and not helped:
            return []
        gate.open = True
        gate.perfect = self.waiting <= (LONG_HOLD_MARGIN if gate.long else 0)
        self.progress = self.waiting = 0.0
        self.matching = False
        return [HELPED if helped else OPEN]

    def _wait_at_station(self, station: Station, dt: float) -> List[str]:
        arriving = station.time == 0
        station.time += dt
        if arriving:
            self.speed = 0.0
            return [STATION]
        if station.time > STATION_STOP:
            station.done = True
            return [DEPARTURE]
        return []

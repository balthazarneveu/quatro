"""Simulation of a giant stone kitten: the Sphinx wakes up, plays, and builds its pyramid.

No graphics here. The story depends on the time only, the player makes everything happen
earlier. Chapters: the Sphinx sleeps under the sand, it asks riddles without any word (poses
to copy), a ray of sun is guided from mirror to mirror inside the pyramid, then the night.
"""

import math
import random
from typing import List, Optional, Tuple

Event = Tuple[str, object]
# Poses of the riddles. RIGHT, LEFT: this arm is up, the other one is down
UP, WIDE, RIGHT, LEFT = range(4)
NUM_POSES = 4
# Chapters, relative to the duration
ASK, INSIDE, NIGHT = 0.17, 0.53, 0.8
SLEEP = 0.085  # The latest moment to wake up
MIN_SLEEP = 2.6  # seconds: to look at it
WAKING_ENERGY = 1.1  # seconds of big moves
RISE = 3.6  # seconds, to come out of the sand
RIDDLE = 5.4  # seconds, about
# In each riddle, relative to its duration
SHOWN, GIVE_UP = 0.14, 0.72
HOLD = 0.4  # seconds: to keep the right pose
FLIGHT = 1.15  # seconds, of the blocks
# In the pyramid, relative to the duration of this chapter
FIRST_RAY, LAST_RAY = 0.13, 0.9
NUM_RAYS = 4
RAY_HOLD = 0.35  # seconds
NEAR_TARGET = 0.38  # Of the aim
MUMMY_KNOCKS, MUMMY_OUT, MUMMY_FREE = 0.2, 0.34, 0.62
# During the night, relative to the duration of this chapter
CAPSTONE, BEAM, STARS, CAT, PURR = 0.02, 0.13, 0.24, 0.62, 0.66
# Events of Mystery.update
STIRS, WAKES, YAWNS, ASKS, ANSWERED, HELPED, BUILT, ENTERS, LIT, ALL_LIT = (
    "stirs",
    "wakes",
    "yawns",
    "asks",
    "answered",
    "helped",
    "built",
    "enters",
    "lit",
    "all_lit",
)
KNOCKS, JUMPS_OUT, FREE, NIGHTFALL, SHINES, STAR, PURRS = (
    "knocks",
    "jumps_out",
    "free",
    "nightfall",
    "shines",
    "star",
    "purrs",
)
NUM_STARS = 12  # Of the cat in the sky


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def find_pose(motion) -> Optional[int]:
    """Pose made by the player. Tolerant: young children don't stand like a drawing"""
    left, right = motion.is_raised(0), motion.is_raised(1)
    if left and right:
        return UP
    if left != right:
        return RIGHT if right else LEFT
    if motion.arms_wide or motion.spread > 0.4:
        if None in motion.hands:
            return None
        if abs(motion.bank) < 0.65:
            return WIDE
        return LEFT if motion.bank > 0 else RIGHT
    return None


def find_aim(motion) -> float:
    """Direction of the mirror, -1 to 1: towards the highest hand, or leaning"""
    left, right = motion.hands
    aim = 0.0
    if left is not None and right is not None:
        if min(left.y, right.y) < 0.3:  # Not when both arms only follow the body
            aim = (left.y - right.y) / 1.3
    elif motion.is_raised(0) or motion.is_raised(1):
        aim = 1.0 if motion.is_raised(1) else -1.0
    if abs(aim) < 0.3:
        aim = 1.2 * motion.lean
    return min(max(aim, -1.0), 1.0)


def choose_poses(count: int) -> List[int]:
    """The easiest ones first. Never the same one twice in a row"""
    sides = [RIGHT, LEFT]
    random.shuffle(sides)
    poses = [UP, WIDE, *sides]
    while len(poses) < count:
        poses.append(random.choice([p for p in range(NUM_POSES) if p != poses[-1]]))
    return poses[:count]


class Mystery:
    """The Sphinx, its riddles and the ray of sun"""

    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        # Waking up
        self.stirring = 0.0  # 0 to 1
        self.awake_time: Optional[float] = None
        # Riddles
        self.count = max(4, round((INSIDE - ASK) * duration / RIDDLE))
        self.poses = choose_poses(self.count)
        self.riddle = -1  # Current one
        self.held = 0.0
        self.solved = False
        self.by_child = 0
        self.built = 0  # Rows of blocks
        self.flight: Optional[float] = None  # Time of the blocks in the air
        # Mirrors
        side = random.choice((-1, 1))
        self.sides = [side * (-1) ** index for index in range(NUM_RAYS)]
        self.rays = 0  # Which have reached their mirror
        self.ray_start = FIRST_RAY * self.inside_duration
        self.aim = 0.0  # Smooth
        self.ray_held = 0.0
        self.rays_by_child = 0
        self.stars = 0
        self.passed: set = set()

    # Chapters

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def awake(self) -> bool:
        return self.awake_time is not None

    @property
    def awake_for(self) -> float:
        """seconds"""
        return 0.0 if self.awake_time is None else self.time - self.awake_time

    @property
    def rising(self) -> float:
        """0 under the sand, 1 sitting"""
        return ease(self.awake_for / RISE, 0.12, 0.72)

    @property
    def asking(self) -> bool:
        return self.awake and ASK <= self.progress < INSIDE

    @property
    def riddle_time(self) -> float:
        """0 to 1 in each riddle"""
        ratio = (self.progress - ASK) / (INSIDE - ASK) * self.count
        return ratio - max(self.riddle, 0)

    @property
    def pose(self) -> Optional[int]:
        """Shown by the Sphinx"""
        if self.asking and self.riddle >= 0 and self.riddle_time < 0.93:
            return self.poses[self.riddle]
        return None

    @property
    def inside(self) -> bool:
        return INSIDE <= self.progress < NIGHT

    @property
    def inside_duration(self) -> float:
        return (NIGHT - INSIDE) * self.duration

    @property
    def inside_time(self) -> float:
        """0 to 1"""
        return (self.progress - INSIDE) / (NIGHT - INSIDE)

    @property
    def night(self) -> bool:
        return self.progress >= NIGHT

    @property
    def night_time(self) -> float:
        """0 to 1"""
        return (self.progress - NIGHT) / (1 - NIGHT)

    @property
    def target(self) -> Optional[float]:
        """Of the aim: where the next mirror is"""
        if not self.inside or self.rays >= NUM_RAYS or self.inside_time < FIRST_RAY:
            return None
        return 0.72 * self.sides[self.rays]

    @property
    def near(self) -> bool:
        """The ray touches the next mirror"""
        target = self.target
        return target is not None and self.aim * target > target**2 - 0.72 * NEAR_TARGET

    def update(
        self, dt: float, pose=None, aim=0.0, energy=0.0, playing=True
    ) -> List[Event]:
        """Returns a list of (event, detail).

        Args:
            pose: see find_pose
            aim: see find_aim
            energy: of the arms
        """
        events: List[Event] = []
        if playing:
            self.time += dt
        else:
            pose, aim, energy = None, 0.0, 0.0
        if not self.awake:
            self._sleep(dt, pose, energy, events)
        elif self.awake_for > 0.45 * RISE:
            self._once(YAWNS, events)
        if self.flight is not None:
            self.flight += dt
            if self.flight >= FLIGHT:
                self.flight = None
                self.built += 1
                events.append((BUILT, self.built))
        if self.asking:
            self._ask(dt, pose, events)
        elif self.inside:
            self._guide(dt, aim, playing, events)
        elif self.night:
            self._shine(events)
        return events

    def _once(self, event: str, events: List[Event]) -> None:
        if event not in self.passed:
            self.passed.add(event)
            events.append((event, None))

    def _sleep(self, dt: float, pose, energy: float, events: List[Event]) -> None:
        move = max(min(energy, 1.0), 0.7 * (pose is not None))
        before = self.stirring
        self.stirring = min(1.0, self.stirring + move * dt / WAKING_ENERGY)
        if int(3 * before) < int(3 * self.stirring):
            events.append((STIRS, self.stirring))
        ready = self.stirring >= 1 and self.time > MIN_SLEEP
        if ready or self.progress >= SLEEP:
            self.stirring = 1.0
            self.awake_time = self.time
            events.append((WAKES, None))

    def _ask(self, dt: float, pose: Optional[int], events: List[Event]) -> None:
        ratio = (self.progress - ASK) / (INSIDE - ASK) * self.count
        index = min(int(ratio), self.count - 1)
        if index != self.riddle:
            self.riddle, self.solved, self.held = index, False, 0.0
            events.append((ASKS, self.poses[index]))
        if self.solved or self.riddle_time < SHOWN:
            return
        right = pose == self.poses[index]
        # A short error of the detection does not matter
        self.held = max(0.0, self.held + (dt if right else -0.5 * dt))
        late = self.riddle_time > GIVE_UP
        if self.held >= HOLD or late:
            self.solved = True
            self.held = HOLD
            self.flight = 0.0
            self.by_child += not late
            events.append((HELPED if late else ANSWERED, index))

    def _guide(self, dt: float, aim: float, playing: bool, events) -> None:
        now = self.inside_time
        for event, start in (
            (ENTERS, 0.0),
            (KNOCKS, MUMMY_KNOCKS),
            (JUMPS_OUT, MUMMY_OUT),
            (FREE, MUMMY_FREE),
        ):
            if now >= start:
                self._once(event, events)
        target = self.target
        if target is None:
            return
        slot = (LAST_RAY - FIRST_RAY) / NUM_RAYS
        late = now > FIRST_RAY + slot * (self.rays + 0.75)
        if late and playing:  # The mirror turns alone
            aim = target
        self.aim += (aim - self.aim) * min(1.0, 5 * dt)
        since = now * self.inside_duration - self.ray_start
        good = self.near and since > 0.5
        self.ray_held = max(0.0, self.ray_held + (dt if good else -0.5 * dt))
        if self.ray_held >= RAY_HOLD:
            self.ray_held = self.aim = 0.0
            self.ray_start = now * self.inside_duration
            self.rays += 1
            self.rays_by_child += not late
            events.append((LIT, self.rays))
            if self.rays == NUM_RAYS:
                events.append((ALL_LIT, None))

    def _shine(self, events: List[Event]) -> None:
        now = self.night_time
        self._once(NIGHTFALL, events)
        if now >= BEAM:
            self._once(SHINES, events)
        if now >= STARS:
            count = math.floor(NUM_STARS * (now - STARS) / (CAT - STARS)) + 1
            while self.stars < min(count, NUM_STARS):
                self.stars += 1
                events.append((STAR, self.stars - 1))
        if now >= PURR:
            self._once(PURRS, events)

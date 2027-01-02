"""Simulation of a zebra hiding in a world of stripes. No graphics here.

The story depends on the time only. The same scene comes back again and again: the zebra
gallops, stops in front of large stripes, and a short-sighted lion goes by.
The distances are in pixels, for a screen of 720 x 1280.
"""

import random
from typing import List, Optional, Tuple

# Directions of the stripes, and the gestures which give them
VERTICAL, HORIZONTAL, RISING, FALLING, WAVES = range(5)  # RISING = /, FALLING = \
NUM_DIRECTIONS = 5
GALLOP, FASTER = 250.0, 90.0  # Speed without running, and what running adds
SCENE = 9.6  # seconds, about
FINALE = 0.8  # Relative to the duration
# In each scene, relative to its duration
ARRIVAL = 0.38
LION_IN, LION_LOOKS, LION_LEAVES, LION_OUT = 0.41, 0.63, 0.78, 0.9
GIVE_UP = 0.61  # The zebra finds the right stripes alone
HOLD = 0.45  # seconds: to keep the right gesture
GAP_AHEAD = 640.0  # After the beginning of the scene
NEAR = 95.0  # Distance of the jump
EARLY = 1.3  # seconds: a jump made before the gap still counts
LEAP, HOP = 1.0, 0.66  # seconds
LEAP_HEIGHT, HOP_HEIGHT = 200.0, 80.0
KEY_WIDTH = 120.0  # Of the piano
# Events of Savanna.update
MELTED, HELPED, PAINTED, LION, LOOKED, LEAPT, HOPPED, LANDED, NOTE, FLOOD = (
    "melted",
    "helped",
    "painted",
    "lion",
    "looked",
    "leapt",
    "hopped",
    "landed",
    "note",
    "flood",
)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def find_direction(motion) -> Optional[int]:
    """Direction of the stripes made by the body. None: no particular gesture"""
    left, right = motion.is_raised(0), motion.is_raised(1)
    if motion.energy > 0.5:
        return WAVES
    if left and right:
        return VERTICAL
    if left != right:
        return RISING if right else FALLING
    if motion.spread > 0.45 and motion.hands_visible and motion.hands[0] is not None:
        if abs(motion.bank) < 0.6:
            return HORIZONTAL
        return FALLING if motion.bank > 0 else RISING
    if abs(motion.lean) > 0.6:
        return RISING if motion.lean > 0 else FALLING
    return None


def choose_directions(count: int) -> List[int]:
    """The easiest ones first. Never the same one twice in a row"""
    tilted = [RISING, FALLING]
    random.shuffle(tilted)
    first = [VERTICAL, HORIZONTAL, tilted[0], WAVES, tilted[1]]
    while len(first) < count:
        others = [d for d in range(NUM_DIRECTIONS) if d not in first[-2:]]
        first.append(random.choice(others))
    return first[:count]


class Hideout:
    """The zebra, the stripes and the lion"""

    def __init__(self, duration: float):
        self.duration = duration
        self.time = self.position = 0.0
        self.speed = 0.0
        self.vigor = 0.0  # How fast the child runs, 0 to 1
        self.count = max(4, round(FINALE * duration / SCENE))
        self.directions = choose_directions(self.count)
        self.scene = 0
        self.scene_start = 0.0  # Position
        self.stop_position = 0.0  # Where the zebra has stopped
        self.wanted: Optional[int] = None  # Stripes of the zebra, None = its own ones
        self.held = 0.0
        self.melted = False  # In this scene
        self.hidden = 0.0  # 0 to 1, smooth
        self.by_child = 0  # Scenes solved by the child
        self.painted = 0  # Parts of the world
        self.gap: Optional[float] = None  # Position
        self.leap_done = False
        self.jump: Optional[float] = None
        self.jump_duration, self.jump_height = HOP, HOP_HEIGHT
        self.wish = 0.0
        self.leaps = self.hops = self.notes = 0
        self.passed: set = set()
        self._start_scene()

    def _start_scene(self) -> None:
        self.scene_start = self.position
        self.gap = self.position + GAP_AHEAD
        self.leap_done = self.melted = False
        self.held = 0.0
        self.passed.clear()

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def finale(self) -> bool:
        return self.scene >= self.count

    @property
    def scene_time(self) -> float:
        """0 to 1 in each scene, then it goes on during the finale"""
        return self.time / (FINALE * self.duration) * self.count - self.scene

    @property
    def direction(self) -> int:
        return self.directions[min(self.scene, self.count - 1)]

    @property
    def stopped(self) -> bool:
        return not self.finale and ARRIVAL <= self.scene_time < LION_OUT

    @property
    def scene_duration(self) -> float:
        return FINALE * self.duration / self.count

    @property
    def panel(self) -> float:
        """Distance to the large stripes, on the right of the zebra when it is positive"""
        if self.finale:
            return -2000.0
        left = (ARRIVAL - self.scene_time) * self.scene_duration
        if left > 0:
            return 0.62 * (GALLOP + 20) * left
        return -0.62 * (self.position - self.stop_position)

    @property
    def lion(self) -> Optional[float]:
        """1 = on the right of the screen, 0 = in front of the zebra, -1 = on the left"""
        time = self.scene_time
        if self.finale or not LION_IN < time < LION_OUT:
            return None
        if time < LION_LOOKS:
            return 1 - (time - LION_IN) / (LION_LOOKS - LION_IN)
        if time < LION_LEAVES:
            return 0.0
        return -(time - LION_LEAVES) / (LION_OUT - LION_LEAVES)

    @property
    def lion_looks(self) -> bool:
        return not self.finale and LION_LOOKS <= self.scene_time < LION_LEAVES

    @property
    def height(self) -> float:
        """Of the jump"""
        if self.jump is None:
            return 0.0
        ratio = self.jump / self.jump_duration
        return 4 * self.jump_height * ratio * (1 - ratio)

    def update(
        self, dt: float, gesture=None, running=0.0, jump=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail)"""
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
        running = running if playing else 0.0
        self.vigor += (running - self.vigor) * min(1.0, 2.5 * dt)
        if not self.finale and self.scene_time >= 1:
            self.scene += 1
            self._start_scene()
            if self.finale:
                self.gap = None
                events.append((FLOOD, None))
        target = 0.0 if self.stopped else GALLOP + FASTER * self.vigor
        self.speed += (target - self.speed) * min(1.0, (7 if self.stopped else 3) * dt)
        before = self.position
        self.position += self.speed * dt
        if self.scene_time < ARRIVAL:
            self.stop_position = self.position
        key = int(self.position / KEY_WIDTH)
        if key != int(before / KEY_WIDTH) and self.jump is None:
            self.notes += 1
            events.append((NOTE, key))
        self.wish = EARLY if jump and playing else max(0.0, self.wish - dt)
        self._hide(dt, gesture if playing else None, events)
        self._jump(dt, events)
        return events

    def _once(self, event: str, events: list) -> None:
        if event not in self.passed:
            self.passed.add(event)
            events.append((event, self.scene))

    def _hide(self, dt: float, gesture: Optional[int], events: list) -> None:
        time = self.scene_time
        inside = not self.finale and ARRIVAL - 0.06 < time < LION_OUT
        if inside and not self.melted:
            self.wanted = gesture
            # A short error of the detection does not matter
            right = gesture == self.direction
            self.held = max(0.0, self.held + (dt if right else -0.5 * dt))
            if self.stopped and self.held >= HOLD:
                self.melted = True
                self.by_child += 1
                events.append((MELTED, self.direction))
            elif time > GIVE_UP:
                self.melted = True
                events.append((HELPED, self.direction))
        if self.melted:
            self.wanted = self.direction
        if not inside:
            self.wanted = None
        if inside and time > LION_IN:
            self._once(LION, events)
        if self.lion_looks:
            self._once(LOOKED, events)
        if not self.finale and time >= LION_OUT and PAINTED not in self.passed:
            self.painted += 1
            self._once(PAINTED, events)
        target = 1.0 if inside and self.melted else 0.0
        self.hidden += (target - self.hidden) * min(1.0, 4 * dt)

    def _jump(self, dt: float, events: list) -> None:
        if self.jump is not None:
            self.jump += dt
            if self.jump >= self.jump_duration:
                self.jump = None
                events.append((LANDED, self.jump_height == LEAP_HEIGHT))
            return
        if self.stopped:
            return
        ahead = self.gap - self.position if self.gap is not None else 9999.0
        if not self.leap_done and ahead < NEAR:
            self.leap_done = True
            self._leap(self.wish > 0, events)
        elif self.wish > 0 and (self.leap_done or ahead > NEAR + EARLY * self.speed):
            if self.scene_time < ARRIVAL - 0.12 or self.finale:  # For fun
                self._leap(True, events)

    def _leap(self, large: bool, events: list) -> None:
        self.jump, self.wish = 0.0, 0.0
        self.jump_duration = LEAP if large else HOP
        self.jump_height = LEAP_HEIGHT if large else HOP_HEIGHT
        self.leaps += large
        self.hops += not large
        events.append((LEAPT if large else HOPPED, None))

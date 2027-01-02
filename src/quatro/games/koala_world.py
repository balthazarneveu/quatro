"""Simulation of the laziest koala of the bush. No graphics here.

It sleeps in its tree, wakes up little by little, then runs: everybody overtakes it, before
being overtaken. The story depends on the time: it also ends for the child who does nothing.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

# Parts of the story
TREE, ROAD, HOME = range(3)
# Stages of the awakening
SNORE, PEEK, DOZE, YAWN, SCRATCH, SLIDE, SIT = range(7)
EFFORT = 1.7  # seconds of moving, for the two stages where the koala sleeps
IDLE_EFFORT = 0.38  # It wakes up anyway
MIN_TIMES = (2.6, 1.7, 1.8, 1.7, 1.8, 2.6, 1.3)  # seconds, for each stage
# Speeds on the road
CRAWL, WALK, TROT, RUN, ROCKET = range(5)
STARTS = (0.0, 0.8, 1.7, 2.6, 3.55)  # Levels where they start
SPEEDS = (5.0, 24.0, 66.0, 130.0, 215.0)  # World units per second
GAIN, LOSS = 0.31, 0.42  # Levels per second
PATIENCE = 1.0  # seconds without running, before slowing down
DOZE_DELAY = 4.5
# Relative to the duration
ROAD_END = 0.84
LEAP_TIME, LEAP_HEIGHT = 0.95, 165.0
HOP_TIME, HOP_HEIGHT = 0.6, 62.0
LOG_INTERVAL = 7.5  # seconds
# Depths, from the camera: the koala is at 100, those who are closer are ahead of it
NEAR, FAR = 46.0, 900.0
KOALA = 100.0
SNAIL, WOMBAT, ECHIDNA, KANGAROO, EMU, JEEP = range(6)
COMING = (WOMBAT, ECHIDNA, SNAIL)  # They overtake the koala
COMING_INTERVAL = 1.9
OVERTAKEN = (  # Kind, side, level of the koala which is needed
    (SNAIL, 1, 0.75),
    (WOMBAT, -1, 1.25),
    (ECHIDNA, 1, 1.8),
    (KANGAROO, -1, 2.4),
    (KANGAROO, 1, 2.6),
    (EMU, -1, 3.0),
    (EMU, 1, 3.3),
    (JEEP, -1, 3.6),
    (EMU, 1, 3.6),
    (KANGAROO, -1, 3.6),
    (JEEP, 1, 3.7),
)
FRIENDS = 4  # Around the koala at the end
# Events of Journey.update
DROP, WOKE, SLEPT, STAGE, BARK, THUD = "drop", "woke", "slept", "stage", "bark", "thud"
DEPART, FASTER, SLOWER, DOZED = "depart", "faster", "slower", "dozed"
PASSED, LATE, LEAPT, HOPPED, LANDED = "passed", "late", "leapt", "hopped", "landed"
ARRIVED, ASLEEP, CUDDLE = "arrived", "asleep", "cuddle"


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Racer:
    kind: int
    side: int
    rate: float  # Growth of the depth: positive when the koala overtakes it
    depth: float
    passed: bool = False
    age: float = 0.0


@dataclass
class Log:
    depth: float


class Journey:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.part, self.stage = TREE, SNORE
        self.part_time = self.stage_time = 0.0
        self.effort = 0.0
        self.jerks = 0  # While sliding
        # Road
        self.level = self.position = 0.0
        self.gear = CRAWL
        self.rest_time = 0.0
        self.dozing = False
        self.jump: Optional[float] = None
        self.jump_time, self.jump_height = HOP_TIME, HOP_HEIGHT
        self.racers: List[Racer] = []
        self.logs: List[Log] = []
        self.log_wait = LOG_INTERVAL
        self.coming = list(COMING)
        self.next = 0  # To overtake
        self.racer_wait = 1.2
        self.overtaken = self.leaps = 0
        # Home
        self.asleep = False
        self.cuddles = 0

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def slide(self) -> float:
        """0 = up in the tree, 1 = on the ground. In three jerks"""
        if self.part != TREE or self.stage < SLIDE:
            return 0.0
        if self.stage > SLIDE:
            return 1.0
        ratio = self.stage_time / MIN_TIMES[SLIDE]
        return (
            0.24 * ease(ratio, 0.05, 0.2)
            + 0.26 * ease(ratio, 0.38, 0.52)
            + (0.5 * max(0.0, (ratio - 0.72) / 0.28) ** 2)
        )

    @property
    def climb(self) -> float:
        """0 = at the foot of the last tree, 1 = on its branch"""
        return ease(self.part_time, 0.9, 2.3) if self.part == HOME else 0.0

    @property
    def speed(self) -> float:
        first = min(int(self.level), 3)
        ratio = self.level - first
        speed = SPEEDS[first] + (SPEEDS[first + 1] - SPEEDS[first]) * ratio
        return 0.0 if self.dozing else speed

    @property
    def height(self) -> float:
        if self.jump is None:
            return 0.0
        ratio = self.jump / self.jump_time
        return 4 * self.jump_height * ratio * (1 - ratio)

    def update(
        self, dt: float, running=0.0, energy=0.0, jump=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            running: 0 to 1
            energy: 0 to 1, any move
        """
        events: List[Tuple[str, object]] = []
        if playing:
            self.time += dt
        else:
            running = energy = 0.0
            jump = False
        if self.part == TREE:
            self._wake(dt if playing else 0.0, max(running, energy), jump, events)
        elif self.part == ROAD:
            self.part_time += dt
            self._run(dt, running, jump, playing, events)
            if self.progress > ROAD_END:
                self._go(HOME, ARRIVED, events)
        else:
            self.part_time += dt
            self._rest(events)
        return events

    def _go(self, part: int, event: str, events: list) -> None:
        self.part, self.part_time = part, 0.0
        events.append((event, None))

    # In the tree

    def _wake(self, dt: float, energy: float, jump: bool, events: list) -> None:
        self.stage_time += dt
        ready = self.stage_time > MIN_TIMES[self.stage]
        if self.stage in (SNORE, DOZE):
            self.effort += (max(energy, IDLE_EFFORT) + 0.0) * dt + 0.6 * jump
            ready &= self.effort > EFFORT
        elif self.stage == SLIDE:
            for index, start in enumerate((0.05, 0.38, 0.72)):
                if self.jerks == index and self.stage_time > start * MIN_TIMES[SLIDE]:
                    self.jerks += 1
                    events.append((BARK, index))
        if not ready:
            return
        events.append(
            {
                SNORE: (DROP, None),
                PEEK: (SLEPT, None),
                DOZE: (WOKE, None),
                SLIDE: (THUD, None),
            }.get(self.stage, (STAGE, self.stage + 1))
        )
        self.effort = self.stage_time = 0.0
        if self.stage == SIT:
            self._go(ROAD, DEPART, events)
        else:
            self.stage += 1

    # On the road

    def _run(self, dt, running, jump, playing, events) -> None:
        self._change_level(dt, running, playing, events)
        self.position += self.speed * dt
        self._jump(dt, jump, playing, events)
        self._meet(dt, playing, events)

    def _change_level(self, dt, running, playing, events) -> None:
        if running > 0.2:
            self.rest_time = 0.0
            # The first steps are the hardest ones
            lazy = 0.75 if self.level < 1 else 1.0
            self.level += GAIN * lazy * min(1.0, 0.45 + 0.7 * running) * dt
            if self.dozing:
                self.dozing = False
                events.append((WOKE, None))
        else:
            self.rest_time += dt
            if self.rest_time > PATIENCE:
                self.level -= LOSS * dt
        # Without any help, the koala walks a bit at the end
        road = (self.progress - 0.42) / (ROAD_END - 0.42)
        floor = 1.9 * min(max(road, 0.0), 1.0)
        if floor > 0.35 and self.dozing and playing:
            self.dozing = False
            events.append((WOKE, None))
        self.level = min(max(self.level, floor), 4.0)
        if self.level < 0.3 and self.rest_time > DOZE_DELAY and not self.dozing:
            self.dozing = True
            events.append((DOZED, None))
        gear = max(g for g in range(5) if self.level >= STARTS[g])
        if gear < self.gear and self.level > STARTS[self.gear] - 0.25:
            gear = self.gear  # No hesitation
        if gear != self.gear:
            events.append((FASTER if gear > self.gear else SLOWER, gear))
            self.gear = gear

    def _jump(self, dt, jump, playing, events) -> None:
        """A log is always there when the child jumps. Small hops otherwise"""
        for log in self.logs:
            log.depth += self.speed * dt
        self.logs = [log for log in self.logs if log.depth < FAR]
        if self.jump is not None:
            self.jump += dt
            if self.jump >= self.jump_time:
                self.jump = None
                events.append((LANDED, self.jump_height == LEAP_HEIGHT))
            return
        self.log_wait -= dt * (self.gear >= TROT)
        # Comes from behind the camera: below the koala in the middle of the jump
        if jump:
            self._start(True, events)
        elif self.log_wait < 0 and playing:
            self.log_wait = random.uniform(0.8, 1.2) * LOG_INTERVAL
            self._start(False, events)

    def _start(self, large: bool, events: list) -> None:
        self.jump = 0.0
        self.jump_time = LEAP_TIME if large else HOP_TIME
        self.jump_height = LEAP_HEIGHT if large else HOP_HEIGHT
        self.leaps += large
        if self.gear >= WALK:
            self.logs.append(Log(KOALA - 4 - 0.5 * self.jump_time * self.speed))
            self.log_wait = max(self.log_wait, 3.0)
        events.append((LEAPT if large else HOPPED, None))

    def _meet(self, dt, playing, events) -> None:
        for racer in self.racers:
            racer.age += dt
            racer.depth *= math.exp(racer.rate * dt)
            if not racer.passed and (racer.depth - KOALA) * racer.rate > 0:
                racer.passed = True
                self.overtaken += racer.rate > 0
                events.append((PASSED if racer.rate > 0 else LATE, racer))
        self.racers = [r for r in self.racers if NEAR - 1 < r.depth < FAR]
        self.racer_wait -= dt
        if self.racer_wait > 0 or not playing:
            return
        if self.level < 0.7 and self.coming:
            kind = self.coming.pop(0)
            side = 1 if len(self.coming) % 2 else -1
            self.racers.append(Racer(kind, side, -0.62, 420.0))
            self.racer_wait = COMING_INTERVAL
        elif self.progress < ROAD_END - 0.03:
            kind, side, level = OVERTAKEN[self.next % len(OVERTAKEN)]
            if self.next >= len(OVERTAKEN):
                level = 3.6
            if self.level >= level:
                self.coming = []
                self.next += 1
                if self.next == len(OVERTAKEN):
                    self.next = 3  # The fast ones again
                rate = 0.5 + 0.17 * self.level
                self.racers.append(Racer(kind, side, rate, NEAR))
                self.racer_wait = 1.9 - 0.25 * self.level

    # At home

    def _rest(self, events: list) -> None:
        if not self.asleep and self.part_time > 3.5:
            self.asleep = True
            events.append((ASLEEP, None))
        if self.cuddles < FRIENDS and self.part_time > 4.1 + 0.75 * self.cuddles:
            self.cuddles += 1
            events.append((CUDDLE, self.cuddles - 1))

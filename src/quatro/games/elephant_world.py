"""Simulation of the day of an elephant: its trunk, its ears and its friends. No graphics.

The places are in pixels, for a screen of 720 x 1280. The story depends on the time: the
child who does nothing sees everything too, as the trunk then finds its way alone.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

BASE = (360.0, 905.0)  # Of the trunk
REST = (420.0, 1090.0)  # Its tip, when no hand is visible
REACH_X, REACH_Y, MIDDLE_Y = 225.0, 350.0, 700.0  # From the hand to the screen
NUM_CHAPTERS = 5
TREE, STORM, LOG, GIRAFFE, WATER = range(NUM_CHAPTERS)
STARTS = (0.0, 0.25, 0.41, 0.58, 0.72)  # Relative to the duration
WALK = 0.062  # Same thing: between two places
FRUITS = ((196, 404), (300, 330), (420, 366), (528, 318), (590, 420), (110, 330))
BABY, FRIENDS = (588.0, 1075.0), (118.0, 1100.0)  # Mouths
GRAB, FEED = 62.0, 112.0  # Distances
PATIENCE = {TREE: 4.5, LOG: 4.0, GIRAFFE: 2.6}  # seconds, then the trunk goes alone
LOG_PLACE, LOG_HIGH = (392.0, 1128.0), 560.0
LOG_HOLD = 2.6  # seconds: the meerkats run
NUM_MEERKATS = 6
NOSE = (505.0, 560.0)  # Of the giraffe
CALL, STOMP_TIME = 1.5, 0.5
GUST = 0.21  # Of the storm, blown away by one flap
ANSWERS = (0.5, 0.85, 1.2, 1.6)
# Events of Parade.update
GRABBED, FED, DROPPED, GROWN = "grabbed", "fed", "dropped", "grown"
GUSTED, CLEAR, STOMPED = "gusted", "clear", "stomped"
LIFTED, PASSED, THROWN = "lifted", "passed", "thrown"
KISSED, CALLED, ANSWERED, ARRIVED, CHORUS = (
    "kissed",
    "called",
    "answered",
    "arrived",
    "chorus",
)
Event = Tuple[str, object]


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def distance(first: Sequence[float], second: Sequence[float]) -> float:
    return math.hypot(first[0] - second[0], first[1] - second[1])


def hand_to_screen(x: float, y: float) -> Tuple[float, float]:
    """Hand relative to the shoulders -> place of the tip of the trunk"""
    x, y = BASE[0] + REACH_X * x, MIDDLE_Y + REACH_Y * y
    return min(max(x, 40.0), 680.0), min(max(y, 235.0), 1140.0)


@dataclass
class Fruit:
    x: float
    y: float
    size: float = 1.0  # Grows again
    state: str = "tree"  # tree, trunk, fall, eaten
    speed: float = 0.0
    target: int = 0  # 0 = the baby, 1 = the friends


class Parade:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.tip = list(REST)
        self.velocity = [0.0, 0.0]
        self.arm: Optional[int] = None  # The hand which is the trunk
        self.fruits = [Fruit(x, y) for x, y in FRUITS]
        self.held: Optional[Fruit] = None
        self.waiting = 0.0  # Since the last success: the trunk then helps
        self.fed = self.calls = self.flaps = self.stomps = 0
        self.storm = 1.0
        self.ears = 0.0  # 0 = resting, 1 = wide open
        self.log = [*LOG_PLACE]
        self.log_state = "ground"  # ground, lifted, thrown
        self.log_time = 0.0  # In the air
        self.log_speed = [0.0, 0.0]
        self.passed = 0  # Meerkats on the other side
        self.kissed = False
        self.call = self.stomp = 0.0  # seconds left
        self.answers: List[Tuple[float, int]] = []  # Delay, elephant
        self.spraying = [0.0] * len(ANSWERS)  # seconds left, for the herd
        self.arrived = self.chorus = False
        self.was_calling = False

    # The story

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def chapter(self) -> int:
        return sum(self.progress >= start for start in STARTS) - 1

    @property
    def walk(self) -> float:
        """Position of the elephant: a whole number in front of each place"""
        chapter = self.chapter
        if chapter == 0:
            return 0.0
        start = STARTS[chapter]
        return chapter - 1 + ease(self.progress, start, start + WALK)

    @property
    def walking(self) -> float:
        """0 to 1: speed"""
        if self.chapter == 0:
            return 0.0
        ratio = (self.progress - STARTS[self.chapter]) / WALK
        return math.sin(math.pi * ratio) if 0 < ratio < 1 else 0.0

    @property
    def there(self) -> bool:
        """In front of the place of this chapter"""
        return self.progress >= STARTS[self.chapter] + 0.85 * WALK or not self.chapter

    @property
    def evening(self) -> float:
        return ease(self.progress, STARTS[GIRAFFE], STARTS[WATER] + 0.7 * WALK)

    @property
    def giraffe(self) -> float:
        """0 = away, 1 = its head is close to the trunk"""
        start = STARTS[GIRAFFE] + 0.5 * WALK
        here = ease(self.progress, start, start + 0.04)
        return here * (1 - ease(self.progress, STARTS[WATER] - 0.012, STARTS[WATER]))

    @property
    def spray(self) -> bool:
        """Water goes out of the trunk"""
        return self.chapter == WATER and self.there

    # Moves

    def update(
        self,
        dt: float,
        hands: Sequence[Optional[Tuple[float, float]]] = (None, None),
        spread: float = 0.0,
        flapped: bool = False,
        energy: float = 0.0,
        stomp: bool = False,
        arms_up: bool = False,
        playing: bool = True,
    ) -> List[Event]:
        """
        Args:
            hands: relative to the shoulders, like BodyMotion.hands
            spread: 0 to 1, both arms wide
            energy: 0 to 1, of both arms
            stomp: the child has just jumped
        """
        events: List[Event] = []
        if playing:
            self.time += dt
        else:
            hands, spread, energy, flapped, stomp = (None, None), 0.0, 0.0, False, False
            arms_up = False
        self.call = max(0.0, self.call - dt)
        self.stomp = max(0.0, self.stomp - dt)
        wide = max(spread, min(1.4 * energy, 1.0), 0.8 * (self.call > 0))
        self.ears += (wide - self.ears) * min(1.0, 7 * dt)
        self.waiting += dt if self.there and playing else 0.0
        self._move_trunk(dt, self._choose_target(hands))
        if stomp and self.stomp == 0:
            self._start_stomp(events)
        if flapped:
            self.flaps += 1
            events.append((GUSTED, None))
        if arms_up and not self.was_calling and self.call == 0:
            self._start_call(events)
        self.was_calling = arms_up
        self._eat(dt, events)
        if self.chapter == STORM and self.there and playing:
            self._blow(dt, flapped, energy, events)
        self._lift(dt, events)
        if self.chapter == GIRAFFE and self.giraffe > 0.95 and not self.kissed:
            if distance(self.tip, NOSE) < 85:
                self.kissed = True
                events.append((KISSED, None))
        self._answer(dt, events)
        return events

    def _choose_target(self, hands) -> Tuple[float, float]:
        """The trunk follows the most adventurous hand, without changing all the time"""
        scores = []
        for side, hand in enumerate(hands):
            score = -9.0 if hand is None else -hand[1] + 0.3 * abs(hand[0])
            scores.append(score + 0.45 * (side == self.arm))
        best = 0 if scores[0] > scores[1] else 1
        self.arm = best if hands[best] is not None else None
        target = REST if self.arm is None else hand_to_screen(*hands[best][:2])
        helped = self._find_help()
        if helped is not None:
            patience = PATIENCE[self.chapter]
            idle = self.arm is None or hands[best][1] > 0.75
            power = ease(self.waiting, patience * (0.6 if idle else 1.0), patience + 2)
            # A bit of magnet when it is close
            near = 0.55 * ease(190 - distance(target, helped), 0, 150)
            power = max(power, near)
            target = tuple(a + (b - a) * power for a, b in zip(target, helped))
        return target

    def _find_help(self) -> Optional[Tuple[float, float]]:
        """Where the trunk should go now"""
        if not self.there:
            return None
        if self.chapter == TREE:
            if self.held is not None:
                # The mouth on the same side, when the hand goes down
                side = self.tip[0] < 360
                return FRIENDS if side else BABY
            ripe = [f for f in self.fruits if f.state == "tree" and f.size >= 1]
            if ripe:
                fruit = min(ripe, key=lambda f: distance((f.x, f.y), self.tip))
                return fruit.x, fruit.y
        elif self.chapter == LOG:
            if self.log_state == "ground":
                return LOG_PLACE
            if self.log_state == "lifted":
                return LOG_PLACE[0], LOG_HIGH
        elif self.chapter == GIRAFFE and self.giraffe > 0.9 and not self.kissed:
            return NOSE
        return None

    def _move_trunk(self, dt: float, target) -> None:
        """Spring: it is alive, and a bit late"""
        steps = max(1, math.ceil(dt / 0.012))
        for _ in range(steps):
            for axis in (0, 1):
                pull = 130 * (target[axis] - self.tip[axis])
                self.velocity[axis] += (pull - 19 * self.velocity[axis]) * dt / steps
                self.tip[axis] += self.velocity[axis] * dt / steps

    def _start_stomp(self, events: list) -> None:
        self.stomp = STOMP_TIME
        self.stomps += 1
        events.append((STOMPED, None))
        if self.chapter == TREE:
            ripe = [f for f in self.fruits if f.state == "tree" and f.size >= 1]
            for fruit in ripe[:2]:
                fruit.state, fruit.speed = "fall", 0.0
                events.append((DROPPED, fruit))

    def _eat(self, dt: float, events: list) -> None:
        in_time = self.chapter == TREE
        for fruit in self.fruits:
            if fruit.state == "tree":
                before = fruit.size
                fruit.size = min(1.0, fruit.size + 0.4 * dt)
                if before < 1 <= fruit.size:
                    events.append((GROWN, fruit))
                near = distance((fruit.x, fruit.y), self.tip) < GRAB
                if in_time and near and self.held is None and fruit.size >= 1:
                    fruit.state, self.held, self.waiting = "trunk", fruit, 0.0
                    events.append((GRABBED, fruit))
            elif fruit.state == "trunk":
                fruit.x, fruit.y = self.tip
                for index, mouth in enumerate((BABY, FRIENDS)):
                    if distance(self.tip, mouth) < FEED or not in_time:
                        fruit.target = index
                        self._feed(fruit, events)
                        break
            else:  # Falls into a mouth
                fruit.target = int(fruit.x < 360)
                mouth = FRIENDS if fruit.target else BABY
                fruit.speed += 1500 * dt
                fruit.y += fruit.speed * dt
                fruit.x += (mouth[0] - fruit.x) * min(1.0, 5 * dt)
                if fruit.y > mouth[1]:
                    self._feed(fruit, events)

    def _feed(self, fruit: Fruit, events: list) -> None:
        self.fed += 1
        self.waiting = 0.0
        if self.held is fruit:
            self.held = None
        events.append((FED, fruit.target))
        index = self.fruits.index(fruit)
        self.fruits[index] = Fruit(*FRUITS[index], size=-0.9 - random.random())

    def _blow(self, dt: float, flapped: bool, energy: float, events: list) -> None:
        if self.storm == 0:
            return
        before = self.storm
        self.storm -= GUST * flapped + 0.1 * min(energy, 1.0) * dt
        # It goes away by itself at the end of the chapter
        left = (STARTS[LOG] - 0.02 - self.progress) * self.duration
        self.storm = min(self.storm, max(0.0, left / 1.6))
        if self.storm <= 0 < before:
            self.storm = 0.0
            events.append((CLEAR, None))

    def _lift(self, dt: float, events: list) -> None:
        if self.log_state == "ground":
            near = distance(self.tip, LOG_PLACE) < 95
            if self.chapter == LOG and self.there and near:
                self.log_state, self.waiting = "lifted", 0.0
                events.append((LIFTED, None))
        elif self.log_state == "lifted":
            for axis in (0, 1):
                self.log[axis] += (self.tip[axis] - self.log[axis]) * min(1.0, 11 * dt)
            if self.log[1] < LOG_PLACE[1] - 130:  # High enough
                self.log_time += dt
                count = int(NUM_MEERKATS * self.log_time / LOG_HOLD)
                while self.passed < min(count, NUM_MEERKATS):
                    self.passed += 1
                    events.append((PASSED, self.passed))
            if self.log_time > LOG_HOLD + 0.7 or self.chapter > LOG:
                self.passed = NUM_MEERKATS
                self.log_state, self.log_speed = "thrown", [-620.0, -1150.0]
                events.append((THROWN, None))
        else:
            self.log_speed[1] += 1500 * dt
            for axis in (0, 1):
                self.log[axis] += self.log_speed[axis] * dt

    def _start_call(self, events: list) -> None:
        self.call = CALL
        self.calls += 1
        events.append((CALLED, None))
        self.answers = [(delay, index) for index, delay in enumerate(ANSWERS)]

    def _answer(self, dt: float, events: list) -> None:
        self.spraying = [max(0.0, left - dt) for left in self.spraying]
        self.answers = [(delay - dt, index) for delay, index in self.answers]
        for delay, index in self.answers:
            if delay <= 0:
                self.spraying[index] = 1.9
                events.append((ANSWERED, index))
        self.answers = [item for item in self.answers if item[0] > 0]
        if self.chapter == WATER and self.there and not self.arrived:
            self.arrived = True
            events.append((ARRIVED, None))
        if self.progress > 0.93 and not self.chorus:
            self.chorus = True
            self._start_call(events)
            events.append((CHORUS, None))

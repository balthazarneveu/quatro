"""Simulation of the gentle giant: its arms, and the tiny world which needs its help.

Everything is in pixels of a screen of 720 x 1280.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import pygame

from quatro.control.body_motion import LEFT, RIGHT

Vector = pygame.Vector2

CENTER = 360.0
SHOULDER_X, SHOULDER_Y = 150.0, 590.0
SCALE = (205.0, 230.0)  # From shoulder widths to pixels
REACH_X, REACH_Y = (40.0, 680.0), (140.0, 792.0)  # The paws rest on the hill
ARM_LENGTH = 296.0
RADII = (62.0, 42.0)  # Of the arm at the shoulder, at the wrist
HAND_TIME = 0.07  # Smoothing
REST = (Vector(196, 786), Vector(524, 786))
BRIDGE = (Vector(102, 650), Vector(618, 650))  # Paws against the cliffs

BOAT, CLOUD, BIRDS, TRAIN, SHEEP = "boat", "cloud", "birds", "train", "sheep"
BALLOON, STARS, MOON = "balloon", "stars", "moon"
SHORT_STORY = (BOAT, CLOUD, BIRDS, TRAIN, BALLOON, STARS, MOON)
LONG_STORY = (BOAT, CLOUD, SHEEP, TRAIN, BIRDS, BALLOON, TRAIN, STARS, MOON)
# Events
COME, GRAB, DONE, DELIVERED, PERCH, DEPART, NIGHT = (
    "come",
    "grab",
    "done",
    "delivered",
    "perch",
    "depart",
    "night",
)

INTRO = 1.3  # The item arrives
FLY_TIME = 0.9  # From the hand to its place
CHEER_TIME = (1.8, 5.5)
PARTY_TIME = 8.5
BRIDGE_DELAY = 0.35
RAIL_Y = 571.0  # Center of the wagons on the cliffs
TRAIN_START, TRAIN_WAIT, TRAIN_END = -60.0, 62.0, 1010.0
TRAIN_SPEED = 205.0
NUM_BIRDS = 5
MOONLIGHT = 0.8
SONG_TIME = 2.2


@dataclass
class Item:
    """Something to carry"""

    kind: str
    start: Vector
    goal: Vector  # Where to bring it
    place: Vector  # Where it stays at the end
    reach: float = 135.0  # Grabbed when a hand is closer
    near: float = 150.0  # Delivered when it is closer to the goal
    position: Vector = field(default_factory=Vector)
    hands: List[int] = field(default_factory=list)
    done: float = -1.0  # Time since it was delivered
    left: Vector = field(default_factory=Vector)  # When it was delivered

    def __post_init__(self):
        self.position = Vector(self.start)


@dataclass
class Bird:
    position: Vector
    side: int = LEFT
    slot: float = 0.5  # Along the arm
    perched: bool = False


def create_items(kind: str) -> List[Item]:
    if kind == BOAT:
        return [Item(kind, Vector(360, 768), Vector(176, 780), Vector(180, 838))]
    if kind == CLOUD:
        goal, place = Vector(590, 330), Vector(566, 330)
        return [Item(kind, Vector(120, 300), goal, place, 165, 170)]
    if kind == BALLOON:
        goal, place = Vector(600, 740), Vector(660, 764)
        return [Item(kind, Vector(560, 330), goal, place, 150, 130)]
    if kind == SHEEP:
        return [
            Item(kind, Vector(x, 570), Vector(goal, 770), Vector(goal, 812), 130, 150)
            for x, goal in ((58, 290), (662, 440), (40, 350))
        ]
    if kind == STARS:
        return [
            Item(kind, Vector(x, 786), Vector(x, 260), Vector(place, y), 120, 120)
            for x, place, y in (
                (90, 92, 190),
                (640, 628, 190),
                (232, 190, 84),
                (492, 530, 84),
                (360, 360, 50),
            )
        ]
    if kind == MOON:
        goal, place = Vector(CENTER, 200), Vector(CENTER, 176)
        return [Item(kind, Vector(CENTER, 744), goal, place, 215, 140)]
    return []


def bend_arm(shoulder: Vector, hand: Vector, side: int) -> Vector:
    """Position of the elbow: outside and low, straight when the hand is far"""
    move = hand - shoulder
    distance = max(move.length(), 1.0)
    half = ARM_LENGTH / 2
    height = math.sqrt(max(half * half - distance * distance / 4, 0.0))
    across = Vector(-move.y, move.x) / distance
    outside = Vector(-0.8 if side == LEFT else 0.8, 0.6)
    direction = min(max(3 * across.dot(outside), -1.0), 1.0)
    return shoulder + move / 2 + across * height * direction * 0.85


class Giant:
    """Follows the joints of the player"""

    def __init__(self):
        self.hands = [Vector(rest) for rest in REST]
        self.x, self.sink, self.lean = 0.0, 0.0, 0.0
        self.help = [0.0, 0.0]  # 1 = it moves its arm itself
        self.bridge = 0.0

    def shoulder(self, side: int) -> Vector:
        x = CENTER + self.x + (SHOULDER_X if side == RIGHT else -SHOULDER_X)
        drop = 26 * self.lean * (1 if side == RIGHT else -1)
        return Vector(x + 14 * self.lean, SHOULDER_Y + self.sink + drop)

    @property
    def head(self) -> Vector:
        return Vector(CENTER + 1.25 * self.x + 52 * self.lean, 400 + 1.15 * self.sink)

    def elbow(self, side: int) -> Vector:
        return bend_arm(self.shoulder(side), self.hands[side], side)

    def arm_point(self, side: int, ratio: float) -> Vector:
        """Smooth curve. 0 = shoulder, 1 = hand"""
        start, end = self.shoulder(side), self.hands[side]
        # The curve goes through the elbow
        bend = 2 * self.elbow(side) - (start + end) / 2
        a, b, c = (1 - ratio) ** 2, 2 * ratio * (1 - ratio), ratio**2
        return start * a + bend * b + end * c

    def arm_top(self, side: int, ratio: float) -> Vector:
        radius = RADII[0] + (RADII[1] - RADII[0]) * ratio
        return self.arm_point(side, ratio) - Vector(0, radius)

    def is_open(self, side: int) -> bool:
        """A good place for a bird"""
        away = self.hands[side].x - self.shoulder(side).x
        return (away if side == RIGHT else -away) > 75 and self.hands[side].y < 715

    def follow(self, motion, wishes, help_time: float, dt: float) -> None:
        """motion: BodyMotion. wishes: where the hands are useful"""
        fast = 1 - math.exp(-dt / HAND_TIME)
        slow = 1 - math.exp(-dt / 0.14)
        visible = motion.visible
        self.x += ((62 * motion.side if visible else 0) - self.x) * slow
        self.lean += ((motion.lean if visible else 0) - self.lean) * slow
        self.sink += ((64 * motion.crouch if visible else 0) - self.sink) * slow
        for side in (LEFT, RIGHT):
            hand = motion.hands[side] if visible else None
            target = Vector(REST[side])
            if hand is not None:
                target = Vector(hand.x * SCALE[0], hand.y * SCALE[1])
                target += (CENTER + self.x, SHOULDER_Y + self.sink)
            target.x = min(max(target.x, REACH_X[0]), REACH_X[1])
            target.y = min(max(target.y, REACH_Y[0]), REACH_Y[1])
            helped = help_time > 0 and wishes[side] is not None
            self.help[side] += ((1.0 if helped else 0.0) - self.help[side]) * (
                1 - math.exp(-dt / 0.7)
            )
            if wishes[side] is not None:
                target += (wishes[side] - target) * self.help[side]
            target += (BRIDGE[side] - target) * self.bridge
            move = (target - self.hands[side]) * fast
            limit = 2600 * dt
            if self.help[side] > 0.05:  # Quiet
                limit = 520 * dt
            if move.length() > limit:
                move.scale_to_length(limit)
            self.hands[side] += move


class GiantWorld:
    def __init__(self, duration: float, long: bool = False, seed: int = 0):
        self.rng = random.Random(seed)
        self.duration = duration
        self.story = LONG_STORY if long else SHORT_STORY
        self.budget = (duration - PARTY_TIME) / len(self.story)
        self.giant = Giant()
        self.time = 0.0
        self.step = -1
        self.kind = ""
        self.items: List[Item] = []
        self.kept: List[Item] = []  # Delivered by the previous steps
        self.birds: List[Bird] = []
        self.task_time = 0.0
        self.cheer = 1.0  # Time before the next step
        self.daytime = 0.0  # 0 = morning, 1 = night
        self.rain, self.growth = 0.0, 0.0
        self.train: Optional[float] = None
        self.hold = 0.0
        self.song = 0.0
        self.party = 0.0  # Time since the moon is in the sky

    # -------------------------------------------------------------- properties

    @property
    def finished(self) -> bool:
        return self.party > PARTY_TIME

    @property
    def active(self) -> bool:
        return self.cheer <= 0 and self.task_time > INTRO

    @property
    def patience(self) -> float:
        """Time before the giant helps. Shorter when the story is late"""
        late = self.time - self.task_time - self.budget * self.step
        return max(0.62 * self.budget - max(late, 0), 2.8)

    def wishes(self) -> List[Optional[Vector]]:
        """Useful position of each hand"""
        result: List[Optional[Vector]] = [None, None]
        if not self.active:
            return result
        if self.kind in (BIRDS, TRAIN):
            return [Vector(hand) for hand in BRIDGE]
        waiting = [item for item in self.items if item.done < 0]
        for item in waiting:  # The ones which are already in a hand
            for side in item.hands:
                result[side] = Vector(item.goal)
        for item in waiting:
            if item.hands:
                continue
            side = LEFT if item.start.x < CENTER else RIGHT
            if item.kind == MOON:
                result = [item.position + (-50, 0), item.position + (50, 0)]
            elif result[side] is None:
                result[side] = Vector(item.position)
        return result

    # ------------------------------------------------------------------ update

    def update(self, dt: float, motion, playing: bool = True) -> List[tuple]:
        """Returns the events: (name, kind, position)"""
        events: List[tuple] = []
        self.time += dt
        held = self.task_time - self.patience if self.active else 0.0
        self.giant.follow(motion, self.wishes(), held, dt)
        self._move_items(dt, events)
        self._move_train(dt, events)
        self._move_birds(dt, events)
        goal = 0 if self.party > 0 else max(self.step, 0) / (len(self.story) - 1)
        speed = dt / (0.7 * self.budget)
        self.daytime += min(max(goal - self.daytime, 0), speed / len(self.story) * 2)
        if self.party > 0:  # The moon lights the valley
            self.daytime = max(self.daytime - 0.08 * dt, MOONLIGHT)
        self.rain = max(self.rain - dt, 0.0)
        if self.rain > 0:
            self.growth = min(self.growth + dt / 3.2, 1.0)
        if self.party > 0:
            self.party += dt
        elif playing:
            self._play(dt, events)
        return events

    def _play(self, dt: float, events: list) -> None:
        if self.cheer > 0:
            self.cheer -= dt
            if self.cheer <= 0:
                self._next(events)
            return
        self.task_time += dt
        if not self.active:
            return
        if self.kind == BIRDS:
            self._welcome_birds(dt, events)
        elif self.kind == TRAIN:
            self._hold_bridge(dt, events)
        else:
            self._carry(dt, events)

    def _next(self, events: list) -> None:
        self.step += 1
        self.kind = self.story[self.step]
        self.kept += self.items
        self.items = create_items(self.kind)
        self.task_time = 0.0
        if self.kind == BIRDS:
            self.birds = [
                Bird(
                    Vector(-60 - 70 * k if k % 2 == 0 else 780 + 70 * k, 260 + 40 * k),
                    side=k % 2,
                    slot=(0.95, 0.9, 0.62, 0.55, 0.3)[k],
                )
                for k in range(NUM_BIRDS)
            ]
        elif self.kind == TRAIN:
            self.train, self.hold = TRAIN_START, 0.0
        for item in self.items:
            item.position = self.arrival(item)
        events.append((COME, self.kind, Vector(CENTER, 300)))

    def _finish(self, events: list, position: Vector) -> None:
        events.append((DONE, self.kind, Vector(position)))
        if self.kind == MOON:
            self.party = 0.001
            events.append((NIGHT, self.kind, Vector(position)))
            return
        # Keep the rhythm of the story
        late = self.budget * (self.step + 1) - self.time
        self.cheer = min(max(late, CHEER_TIME[0]), CHEER_TIME[1])

    # ------------------------------------------------------------------- items

    def arrival(self, item: Item) -> Vector:
        """Position during the introduction"""
        ratio = min(self.task_time / INTRO, 1.0)
        rest = (1 - ratio) ** 2
        away = {
            BOAT: (0, 60),
            CLOUD: (-330, 0),
            SHEEP: (-110 if item.start.x < CENTER else 110, 0),
            BALLOON: (140, -480),
            STARS: (0, -900),
            MOON: (0, 260),
        }[item.kind]
        return item.start + Vector(away) * rest

    def _carry(self, dt: float, events: list) -> None:
        giant = self.giant
        busy = [side for item in self.items for side in item.hands if item.done < 0]
        for item in self.items:
            if item.done >= 0:
                continue
            for side in (LEFT, RIGHT):
                both = item.kind == MOON
                if side in busy or (item.hands and not both):
                    continue
                distance = giant.hands[side].distance_to(item.position)
                if distance < item.reach:
                    if not item.hands:
                        events.append((GRAB, item.kind, Vector(item.position)))
                    item.hands.append(side)
                    busy.append(side)
            if item.hands and item.position.distance_to(item.goal) < item.near:
                item.done, item.left = 0.0, Vector(item.position)
                item.hands = []
                events.append((DELIVERED, item.kind, Vector(item.position)))
                if item.kind == CLOUD:
                    self.rain = 6.0
        if all(item.done > FLY_TIME for item in self.items):
            self._finish(events, self.items[-1].position)

    def _move_items(self, dt: float, events: list) -> None:
        soft = 1 - math.exp(-dt / 0.09)
        for item in self.kept:
            item.done += dt
        for item in self.items:
            if item.done >= 0:
                item.done += dt
                ratio = min(item.done / FLY_TIME, 1.0)
                ratio = ratio * ratio * (3 - 2 * ratio)
                item.position = item.left + (item.place - item.left) * ratio
            elif item.hands:
                hands = [self.giant.hands[side] for side in item.hands]
                target = sum(hands, Vector()) / len(hands)
                if item.kind == BOAT:
                    target += (0, -18)
                item.position += (target - item.position) * soft
            elif self.task_time <= INTRO:
                item.position = self.arrival(item)

    # ------------------------------------------------------------------- birds

    def _welcome_birds(self, dt: float, events: list) -> None:
        if all(bird.perched for bird in self.birds):
            self.song += dt
            if self.song > SONG_TIME:
                self._finish(events, self.giant.head)

    def _move_birds(self, dt: float, events: list) -> None:
        sides = [side for side in (LEFT, RIGHT) if self.giant.is_open(side)]
        leaving = self.kind != BIRDS or self.cheer > 0
        for index, bird in enumerate(self.birds):
            circle = Vector(150, 0).rotate(70 * self.time + 72 * index)
            if leaving:
                bird.perched = False
                bird.position += Vector(90 + 30 * index, -240) * dt * 1.3
                continue
            side = index % 2 if index % 2 in sides or not sides else sides[0]
            if side != bird.side:
                bird.side, bird.perched = side, False
            if bird.side in sides and self.task_time > INTRO + 0.3 * index:
                target = self.giant.arm_top(bird.side, bird.slot) - Vector(0, 20)
            else:  # It waits around the head
                bird.perched = False
                target = Vector(CENTER + 1.7 * circle.x, 250 + 0.5 * circle.y)
            move = target - bird.position
            if bird.perched:
                bird.position = target
                continue
            if bird.side in sides and move.length() < 14:
                bird.perched = True
                events.append((PERCH, BIRDS, Vector(target)))
            speed = min(5 * move.length() + 60, 620) * dt
            if move.length() > speed:
                move.scale_to_length(speed)
            bird.position += move
        self.birds = [bird for bird in self.birds if bird.position.y > -80]

    # ------------------------------------------------------------------- train

    @property
    def is_bridge(self) -> bool:
        """Both arms are open, more or less at the same height"""
        giant = self.giant
        return all(
            giant.is_open(side) and giant.hands[side].y > 400 for side in (LEFT, RIGHT)
        )

    def _hold_bridge(self, dt: float, events: list) -> None:
        if self.train > TRAIN_WAIT:
            return
        self.hold = self.hold + dt if self.is_bridge else 0.0
        if self.hold > BRIDGE_DELAY:
            self.train = TRAIN_WAIT + 0.01
            events.append((DEPART, TRAIN, Vector(TRAIN_WAIT, RAIL_Y)))

    def _move_train(self, dt: float, events: list) -> None:
        rolling = self.train is not None and self.train > TRAIN_WAIT
        # Once it is on the arms, they stay there
        goal = 1.0 if rolling and self.train < TRAIN_END - 40 else 0.0
        self.giant.bridge += (goal - self.giant.bridge) * (1 - math.exp(-dt / 0.16))
        if self.train is None:
            return
        if rolling:
            ready = min(max(2 * self.giant.bridge - 0.9, 0), 1)
            self.train += TRAIN_SPEED * ready * dt if goal else TRAIN_SPEED * dt
            if self.train > TRAIN_END:
                self.train = None
                self._finish(events, self.giant.head)
        else:
            self.train = min(self.train + 95 * dt, TRAIN_WAIT)

    def rail(self, x: float) -> float:
        """Height of the center of a wagon: on the cliff, the arms, the shoulders"""
        giant = self.giant
        points: Sequence[Vector] = [
            Vector(-400, RAIL_Y),
            Vector(84, RAIL_Y),
            *(giant.arm_top(LEFT, k / 8) - (0, 29) for k in range(7, 0, -1)),
            giant.head + (0, 90),
            *(giant.arm_top(RIGHT, k / 8) - (0, 29) for k in range(1, 8)),
            Vector(636, RAIL_Y),
            Vector(1200, RAIL_Y),
        ]
        for start, end in zip(points, points[1:]):
            if start.x <= x <= end.x:
                ratio = (x - start.x) / max(end.x - start.x, 1e-3)
                return start.y + (end.y - start.y) * ratio
        return RAIL_Y

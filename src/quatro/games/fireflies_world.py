"""Simulation of the night forest: the light of the hands wakes everything up.

Lengths are in pixels of a 720x1280 screen, y goes down.
"""

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import pygame

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
ANIMAL, FLOWER, MUSHROOM, LANTERN = "animal", "flower", "mushroom", "lantern"
# kind, name, position. The last ones of each place are only there in the long game
PLACES = (
    (  # Clearing
        (MUSHROOM, "", 150, 1040),
        (ANIMAL, "hedgehog", 560, 1045),
        (FLOWER, "gerbera", 360, 900),
        (ANIMAL, "bunny", 560, 745),
        (FLOWER, "star", 120, 745),
        (ANIMAL, "squirrel", 205, 450),
        (LANTERN, "", 480, 470),
        (ANIMAL, "mouse", 350, 1110),
    ),
    (  # Pond
        (ANIMAL, "frog", 205, 1050),
        (LANTERN, "", 175, 470),
        (ANIMAL, "fox", 575, 800),
        (FLOWER, "dahlia", 520, 1035),
        (LANTERN, "", 560, 440),
        (ANIMAL, "deer", 190, 760),
        (LANTERN, "", 370, 610),
        (MUSHROOM, "", 375, 860),
    ),
    (  # Great tree
        (ANIMAL, "bear", 565, 1035),
        (LANTERN, "", 135, 730),
        (ANIMAL, "owl", 360, 560),
        (LANTERN, "", 590, 715),
        (LANTERN, "", 150, 430),
        (LANTERN, "", 580, 410),
        (MUSHROOM, "", 150, 1050),
        (FLOWER, "poppy", 360, 1090),
    ),
)
NUM_SHORT = (7, 7, 8)  # Targets of each place in the short game

EXPLORE, CELEBRATE, TRAVEL, FINALE = "explore", "celebrate", "travel", "finale"
CELEBRATION, JOURNEY = 1.7, 1.7  # seconds
MIN_EXPLORATION = 0.75  # Relative to the longest one
HELP_TIME = 3.0  # At the end of the exploration, everything left wakes up
HELP_INTERVAL = 0.4

REACH = 160.0  # Of the light of a hand
EXPOSURE, FADING = 0.8, 3.0  # seconds needed in the light, and to forget it
MAX_PAUSE = 1.7  # Between two friends: each one is enjoyed
CALL_DELAY, CALL_INTERVAL = 4.0, 2.2  # Something giggles when nothing is found
GIFT_DELAY = 11.0  # Then wakes up alone
HOP_INTERVAL = 1.6  # An awake friend hops when it's touched again

VISITOR_DELAY = 1.1  # Between two butterflies, once everybody is awake
VISITOR_REACH = 130.0

NUM_FIREFLIES = 9
CATCH_REACH = 135.0
DELIVERY_REACH = 210.0  # Between a hand with fireflies and a lantern
CARRY_TIME = 4.0  # They go alone to the lantern after this duration
FLIGHT_SPEED = 620.0

FOUND, CALLED, CAUGHT, HOPPED = "found", "called", "caught", "hopped"
LIT_PLACE, TRAVELED, WOW, VISITOR = "lit_place", "traveled", "wow", "visitor"


@dataclass
class Target:
    """Something sleeping in the dark"""

    kind: str
    name: str
    x: float
    y: float
    index: int  # Among all the places
    exposure: float = 0.0  # From 0 to 1
    age: Optional[float] = None  # Since it woke up
    call: float = 0.0  # Remaining time of the giggle
    hop: float = 0.0
    booked: bool = False  # A firefly is coming

    @property
    def awake(self) -> bool:
        return self.age is not None

    @property
    def position(self) -> Vector:
        return Vector(self.x, self.y)


@dataclass
class Firefly:
    position: Vector
    home: Vector
    phase: float
    hand: Optional[int] = None
    carried: float = 0.0
    lantern: Optional[Target] = None


@dataclass
class Event:
    name: str
    target: Optional[Target] = None
    position: Optional[Vector] = None


class FirefliesWorld:
    def __init__(self, duration: float, short: bool, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.finale_duration = max(8.0, 0.12 * duration)
        journeys = 2 * (CELEBRATION + JOURNEY)
        self.exploration = (duration - journeys - self.finale_duration) / 3
        self.pause = min(self.exploration / 12, MAX_PAUSE)
        self.places: List[List[Target]] = []
        self.count = 0
        for place, number in zip(PLACES, NUM_SHORT):
            targets = []
            for kind, name, x, y in place[: number if short else None]:
                targets.append(Target(kind, name, x, y, self.count))
                self.count += 1
            self.places.append(targets)
        self.place = 0
        self.state = EXPLORE
        self.state_time = 0.0
        self.time = 0.0
        self.lonely = 0.0  # Time since the last discovery
        self.next_call = CALL_DELAY
        self.found = 0
        self.fireflies = [self._create_firefly() for _ in range(NUM_FIREFLIES)]
        self.visitor: Optional[Vector] = None  # Butterfly to touch, for fun
        self.visitor_delay = VISITOR_DELAY
        self.events: List[Event] = []

    @property
    def targets(self) -> List[Target]:
        """In the current place"""
        return self.places[self.place]

    @property
    def sleeping(self) -> List[Target]:
        return [target for target in self.targets if not target.awake]

    @property
    def finished(self) -> bool:
        return self.state == FINALE and self.state_time > self.finale_duration

    def _create_firefly(self) -> Firefly:
        home = Vector(self.rng.uniform(110, 610), self.rng.uniform(380, 1000))
        return Firefly(Vector(home), home, self.rng.uniform(0, 6.28))

    def update(
        self, dt: float, playing: bool, hands: Sequence[Optional[Tuple[float, float]]]
    ) -> None:
        """hands: always in the same order, None for the hidden ones"""
        self.events = []
        self.time += dt
        hands = [Vector(hand) if playing and hand else None for hand in hands]
        for target in self.targets:
            if target.awake:
                target.age += dt
            target.call = max(0.0, target.call - dt)
            target.hop = max(0.0, target.hop - dt)
        self._move_fireflies(dt, hands)
        if not playing:
            return
        self.state_time += dt
        if self.state == EXPLORE:
            self._explore(dt, hands)
        elif self.state == CELEBRATE and self.state_time > CELEBRATION:
            self._change(TRAVEL)
        elif self.state == TRAVEL and self.state_time > JOURNEY:
            self.place += 1
            self._change(EXPLORE)
            self.fireflies = [self._create_firefly() for _ in range(NUM_FIREFLIES)]
            self.events.append(Event(TRAVELED))
        self._play_with_friends(hands)

    def _change(self, state: str) -> None:
        self.state, self.state_time = state, 0.0
        self.lonely, self.next_call = 0.0, CALL_DELAY

    # ----------------------------------------------------------- exploration

    def _explore(self, dt: float, hands) -> None:
        for target in self.sleeping:
            if target.kind == LANTERN:  # Waits for the fireflies
                continue
            close = self._distance(target.position, hands) < REACH
            change = dt / EXPOSURE if close else -dt / FADING
            target.exposure = min(max(0.0, target.exposure + change), 1.0)
            if target.exposure >= 1 and self.lonely > self.pause:
                self.wake_up(target)
        self._help(dt)
        self._invite(dt, hands)
        if not self.sleeping and self.state_time > MIN_EXPLORATION * self.exploration:
            last = self.place == len(self.places) - 1
            self._change(FINALE if last else CELEBRATE)
            self.visitor = None
            self.events.append(Event(WOW if last else LIT_PLACE))

    def _invite(self, dt: float, hands) -> None:
        """There is always something to do, even when everybody is awake"""
        if self.visitor is not None:
            if self._distance(self.visitor, hands) < VISITOR_REACH:
                self.events.append(Event(VISITOR, None, self.visitor))
                self.visitor = None
            return
        self.visitor_delay -= dt
        if not self.sleeping and self.visitor_delay < 0:
            self.visitor_delay = VISITOR_DELAY
            for _ in range(10):  # Not already under a hand
                x, y = self.rng.uniform(120, 600), self.rng.uniform(300, 900)
                self.visitor = Vector(x, y)
                if self._distance(self.visitor, hands) > 1.6 * VISITOR_REACH:
                    break

    @staticmethod
    def _distance(position: Vector, hands) -> float:
        distances = [position.distance_to(hand) for hand in hands if hand is not None]
        return min(distances, default=math.inf)

    def wake_up(self, target: Target) -> None:
        target.exposure, target.age, target.call = 1.0, 0.0, 0.0
        self.found += 1
        self.lonely, self.next_call = 0.0, CALL_DELAY
        self.events.append(Event(FOUND, target, target.position))

    def _help(self, dt: float) -> None:
        sleeping = self.sleeping
        if not sleeping:
            return
        self.lonely += dt
        if self.lonely > self.next_call:
            self.next_call += CALL_INTERVAL
            target = self.rng.choice(sleeping)
            target.call = 1.3
            self.events.append(Event(CALLED, target, target.position))
        if self.lonely > GIFT_DELAY:
            self.wake_up(sleeping[0])
        elif self.state_time > self.exploration - HELP_TIME:
            if self.lonely > HELP_INTERVAL:
                self.wake_up(sleeping[0])

    def _play_with_friends(self, hands) -> None:
        for target in self.targets:
            if target.awake and target.age > 2.5 and target.hop == 0:
                if self._distance(target.position, hands) < 0.6 * REACH:
                    target.hop = HOP_INTERVAL
                    self.events.append(Event(HOPPED, target, target.position))

    # ------------------------------------------------------------- fireflies

    def _move_fireflies(self, dt: float, hands) -> None:
        for firefly in self.fireflies:
            phase = firefly.phase + self.time
            if firefly.lantern is not None:
                self._deliver(firefly, dt)
            elif firefly.hand is not None:
                hand = hands[firefly.hand] if firefly.hand < len(hands) else None
                if hand is not None:
                    orbit = Vector(78, 0).rotate(200 * phase + 70 * firefly.phase)
                    self._approach(firefly, hand + orbit, 9 * dt)
                firefly.carried += dt
                self._find_lantern(firefly, hand)
                if hand is None and firefly.carried > CARRY_TIME:
                    firefly.hand = None
            else:
                wave = Vector(math.sin(0.9 * phase), math.sin(1.3 * phase)) * 60
                self._approach(firefly, firefly.home + wave, 1.5 * dt)
                self._catch(firefly, hands)

    @staticmethod
    def _approach(firefly: Firefly, goal: Vector, ratio: float) -> None:
        firefly.position += (goal - firefly.position) * min(ratio, 1.0)

    def _catch(self, firefly: Firefly, hands) -> None:
        for index, hand in enumerate(hands):
            if hand is not None and hand.distance_to(firefly.position) < CATCH_REACH:
                firefly.hand, firefly.carried = index, 0.0
                self.events.append(Event(CAUGHT, None, Vector(firefly.position)))
                return

    def _find_lantern(self, firefly: Firefly, hand: Optional[Vector]) -> None:
        if self.state != EXPLORE:
            return
        lanterns = [t for t in self.sleeping if t.kind == LANTERN and not t.booked]
        if not lanterns:
            return
        lantern = min(lanterns, key=lambda t: t.position.distance_to(firefly.position))
        close = hand is not None and hand.distance_to(lantern.position) < DELIVERY_REACH
        if (close and firefly.carried > 0.3) or firefly.carried > CARRY_TIME:
            firefly.lantern, firefly.hand = lantern, None
            lantern.booked = True

    def _deliver(self, firefly: Firefly, dt: float) -> None:
        lantern = firefly.lantern
        move = lantern.position - firefly.position
        step = FLIGHT_SPEED * dt
        if move.length() > step:
            firefly.position += move.normalize() * step
            return
        firefly.position = lantern.position
        if not lantern.awake:
            self.wake_up(lantern)
        # Another one comes: there are always enough of them
        new = self._create_firefly()
        firefly.position, firefly.home = Vector(new.home.x, -40), new.home
        firefly.lantern = None

"""Simulation of a whale which blows water very high, and of what rides on its jet.

No graphics here. The distances are in pixels, for a screen of 720 x 1280, y goes down. The
story depends on the time: the child who does nothing sees everything too.
"""

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

LEFT, RIGHT = 185.0, 535.0  # Limits of the whale
BLOWHOLE = 846.0  # Height, when the whale is at the surface
SINK = 80.0  # When it fills up
FILL = 1.15  # seconds
EMPTY = 3.0  # seconds: duration of a full jet
TRICKLE = 0.3  # The whale always has a bit of water
SMALL, LARGE = 190.0, 620.0  # Heights of the jet
PATIENCE = 4.2  # seconds without any jet: then the whale blows by itself
GRAVITY = 900.0
SEA = 842.0  # Where the friends float
CATCH = 125.0  # Distance between the jet and a friend
BALLOON_Y = 292.0  # Of the basket
NUM_KINDS = 4
# Parts of the story, relative to the duration
ISLAND, VOLCANO, NIGHT, FINALE = 0.27, 0.45, 0.62, 0.845
TRAVEL = 0.045  # The island comes, and leaves
STARS = (  # The whale of the sky: head on the left, then tail
    (128, 292),
    (150, 212),
    (246, 172),
    (350, 196),
    (440, 246),
    (520, 214),
    (600, 138),
    (632, 226),
    (430, 316),
    (300, 348),
    (190, 340),
)
STAR_FLIGHT = 0.75  # seconds
DIVE, LEAP = 1.5, 3.3  # seconds, at the end
# Events of Tale.update
BLOW, CATCH_FRIEND, BOARD, ARRIVE, FALL = "blow", "catch", "board", "arrive", "fall"
BLOOM, CALM, SPARK, STAR, CONSTELLATION = "bloom", "calm", "spark", "star", "whole"
GULP, OUT, CRASH = "gulp", "out", "crash"
FLOATING, RIDING, FALLING, HOPPING, GONE = range(5)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@dataclass
class Friend:
    """A small animal and its balloon"""

    kind: int
    x: float
    y: float = SEA
    vx: float = 0.0
    vy: float = 0.0
    state: int = FLOATING
    angle: float = 0.0
    age: float = 0.0
    hop: float = 0.0  # Progress of the jump into the basket
    start: Tuple[float, float] = (0.0, 0.0)
    balloon_x: float = 360.0
    balloon_y: float = -260.0


class Tale:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = self.clock = 0.0
        self.x = 360.0
        self.fill = 0.5
        self.depth = 0.0  # 1 = under the surface
        self.pressure = 0.0  # Of the jet, 0 to 1
        self.blowing = False
        self.by_itself = 0.0  # seconds
        self.since_blow = 0.0
        self.blows = 0
        self.friends: List[Friend] = []
        self.saved: List[int] = []  # Kinds of the friends in the balloons
        self.next_friend = 0.3  # seconds
        self.water = 0.0  # Of the island
        self.heat = 1.0  # Of the volcano
        self.stars = [0.0] * len(STARS)  # seconds of light, 0 = off
        self.sparks: List[list] = []  # star, age, start x, start y
        self.spark_wait = 0.0
        self.end: Optional[float] = None  # seconds
        self.passed: set = set()

    @property
    def progress(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def base(self) -> float:
        """Height of the blowhole on the screen"""
        return BLOWHOLE + SINK * self.depth

    @property
    def height(self) -> float:
        if self.pressure < 0.02:
            return 0.0
        wave = 9 * math.sin(7 * self.clock) + 6 * math.sin(11.3 * self.clock)
        size = SMALL * ease(self.pressure, 0, 0.3) + (LARGE - SMALL) * self.pressure
        return max(0.0, size + wave * self.pressure)

    @property
    def top(self) -> float:
        return self.base - self.height

    def place(self, start: float, end: float) -> float:
        """Of an island: 1 = on the right, 0 = here, -1 = gone on the left"""
        coming = 1 - ease(self.progress, start, start + TRAVEL)
        return coming - ease(self.progress, end - 0.01, end + TRAVEL - 0.01)

    @property
    def leap(self) -> Optional[float]:
        """Progress of the last leap"""
        if self.end is None or not DIVE <= self.end <= DIVE + LEAP:
            return None
        return (self.end - DIVE) / LEAP

    @property
    def after(self) -> float:
        """seconds since the big splash"""
        return 0.0 if self.end is None else max(0.0, self.end - DIVE - LEAP)

    def update(
        self, dt: float, side=0.0, dive=0.0, up=False, playing=True
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            side: -1 to 1
            dive: 0 to 1, to fill up
            up: the arms are up, or the child has just jumped
        """
        events: List[Tuple[str, object]] = []
        self.clock += dt
        if playing:
            self.time += dt
        else:
            side, dive, up = 0.0, 0.0, False
        if self.progress >= FINALE and (playing or self.end is not None):
            self._finish(dt, events)
            side, dive, up = 0.0, 0.0, False
        target = (LEFT + RIGHT) / 2 + side * (RIGHT - LEFT) / 2
        self.x += (target - self.x) * min(1.0, 5 * dt)
        self._breathe(dt, dive, up, events)
        self._move_friends(dt, playing, events)
        if playing:
            self._tell(dt, events)
        self._move_sparks(dt, events)
        return events

    def _breathe(self, dt: float, dive: float, up: bool, events: list) -> None:
        self.since_blow = 0.0 if self.blowing else self.since_blow + dt
        self.by_itself = max(0.0, self.by_itself - dt)
        if self.since_blow > PATIENCE and self.end is None:
            self.by_itself = 1.7
            self.fill = max(self.fill, 0.62)
            self.since_blow = 0.0
        wish = up or self.by_itself > 0
        if wish and self.end is None:
            if not self.blowing and self.fill > 0.12:
                self.blowing = True
                self.blows += 1
                events.append((BLOW, self.fill))
        else:
            self.blowing = False
        if self.blowing:
            self.fill -= dt / EMPTY * (0.45 + 0.55 * self.fill) * 1.25
            if self.fill <= 0.02:
                self.fill, self.blowing = 0.02, False
        elif dive > 0.35:
            if self.fill < 0.4 and "fill" not in self.passed:
                events.append((GULP, None))
            self.passed.add("fill")
            self.fill = min(1.0, self.fill + dive * dt / FILL)
        elif self.fill < TRICKLE:
            self.fill = min(TRICKLE, self.fill + 0.4 * dt)
        if self.blowing or dive < 0.2:
            self.passed.discard("fill")
        depth = dive if not self.blowing else 0.0
        if self.end is not None:
            depth = (
                2.6
                if self.end < DIVE + LEAP
                else 2.6 - 2.6 * ease(self.after, 1.5, 2.6)
            )
        self.depth += (depth - self.depth) * min(1.0, 6 * dt)
        pressure = 0.25 + 0.75 * self.fill if self.blowing else 0.0
        delay = 0.16 if self.blowing else 0.22
        self.pressure += (pressure - self.pressure) * min(1.0, dt / delay)

    # Friends on the jet

    def _move_friends(self, dt: float, playing: bool, events: list) -> None:
        if playing and self.progress < ISLAND - 0.07 and not self._waiting():
            self.next_friend -= dt
            if self.next_friend < 0:
                self.next_friend = 0.9
                kind = (len(self.saved)) % NUM_KINDS
                side = -1 if self.x > 360 else 1
                friend = Friend(kind, 360 + side * 470, vx=-side * 120)
                friend.balloon_x = 360 - side * 90
                self.friends.append(friend)
                events.append((ARRIVE, friend))
        for friend in self.friends:
            friend.age += dt
            self._move_friend(dt, friend, events)
            hurry = self.progress > ISLAND - 0.035 or friend.age > 15
            if friend.state in (FLOATING, FALLING, RIDING) and hurry:
                self._board(friend, events)  # The balloon comes down
        self.friends = [f for f in self.friends if f.balloon_y > -330 or f.age < 3]

    def _waiting(self) -> bool:
        return any(friend.state < HOPPING for friend in self.friends)

    def _move_friend(self, dt: float, friend: Friend, events: list) -> None:
        wanted = BALLOON_Y if friend.state < GONE else -420.0
        speed = 1.6 if friend.state < GONE else 0.55
        friend.balloon_y += (wanted - friend.balloon_y) * min(1.0, speed * dt)
        if friend.state < HOPPING:  # The balloon comes above the whale
            follow = min(max(self.x, 190), 530)
            friend.balloon_x += (follow - friend.balloon_x) * min(1.0, 0.9 * dt)
        if friend.state == FLOATING:
            # The sea brings it to the whale
            pull = min(max(self.x - friend.x, -160), 160)
            friend.vx += (pull - friend.vx) * min(1.0, 1.6 * dt)
            friend.x += friend.vx * dt
            friend.y = SEA + 7 * math.sin(2.3 * self.clock + friend.kind)
            friend.angle = 7 * math.sin(1.9 * self.clock)
            if self.pressure > 0.2 and abs(friend.x - self.x) < CATCH:
                friend.state = RIDING
                events.append((CATCH_FRIEND, friend))
        elif friend.state == RIDING:
            self._ride(dt, friend, events)
        elif friend.state == FALLING:
            friend.vy += GRAVITY * dt
            friend.y += friend.vy * dt
            friend.x = min(max(friend.x + friend.vx * dt, 60), 660)
            friend.angle *= math.exp(-2 * dt)
            if self.pressure > 0.2 and friend.y > self.top:
                if abs(friend.x - self.x) < CATCH:
                    friend.state = RIDING
            if friend.y > SEA:
                friend.state = FLOATING
                events.append((FALL, friend))
        elif friend.state == HOPPING:
            friend.hop += dt / 0.8
            ratio = min(friend.hop, 1.0)
            a, b = friend.start, (friend.balloon_x, friend.balloon_y)
            friend.x = a[0] + (b[0] - a[0]) * ratio
            arc = 150 * math.sin(math.pi * ratio)
            friend.y = a[1] + (b[1] - a[1]) * ratio - arc
            friend.angle = 360 * ease(ratio)
            if friend.hop >= 1.35:
                friend.state = GONE
        if friend.state == GONE or friend.hop >= 1:
            friend.x, friend.y = friend.balloon_x, friend.balloon_y
            friend.angle = 0.0

    def _ride(self, dt: float, friend: Friend, events: list) -> None:
        """On the top of the water, like a ball on a fountain"""
        if self.pressure < 0.12:
            friend.state = FALLING
            return
        target = self.top - 18
        friend.vy += (38 * (target - friend.y) - 8.5 * friend.vy) * dt
        friend.y = min(friend.y + friend.vy * dt, SEA)
        wobble = 16 * math.sin(5.1 * self.clock)
        friend.vx += (30 * (self.x + wobble - friend.x) - 7 * friend.vx) * dt
        friend.x += friend.vx * dt
        friend.angle = 15 * math.sin(6.3 * self.clock) - 0.06 * friend.vx
        high = friend.y < friend.balloon_y + 210
        if high and abs(friend.x - friend.balloon_x) < 210:
            self._board(friend, events)

    def _board(self, friend: Friend, events: list) -> None:
        friend.state, friend.hop = HOPPING, 0.0
        friend.start = friend.x, friend.y
        self.saved.append(friend.kind)
        events.append((BOARD, friend))

    # Islands and stars

    def _tell(self, dt: float, events: list) -> None:
        progress = self.progress
        rain = self.pressure * dt if self.pressure > 0.25 else 0.0
        if ISLAND + 0.6 * TRAVEL < progress < NIGHT:
            before = self.water
            alone = ease(progress, VOLCANO - 0.07, VOLCANO - 0.015)
            self.water = min(1.0, max(self.water + rain / 2.7, alone))
            for step in (0.25, 0.5, 0.75, 1.0):
                if before < step <= self.water:
                    events.append((BLOOM, step))
        if VOLCANO + 0.6 * TRAVEL < progress < FINALE:
            before = self.heat
            alone = 1 - ease(progress, NIGHT - 0.07, NIGHT - 0.015)
            self.heat = max(0.0, min(self.heat - rain / 2.7, alone))
            if before > 0 and self.heat == 0:
                events.append((CALM, None))
        if progress > NIGHT + 0.02:
            self._light_stars(dt, events)

    def _light_stars(self, dt: float, events: list) -> None:
        self.spark_wait -= dt
        flying = {spark[0] for spark in self.sparks}
        dark = [i for i, age in enumerate(self.stars) if age == 0 and i not in flying]
        if not dark:
            return
        # The last ones come from the smallest jets
        start, end = NIGHT + 0.05, FINALE - 0.045
        expected = (self.progress - start) / (end - start) * len(STARS)
        late = len(STARS) - len(dark) < expected - 1.5 or self.progress > end
        if (self.pressure > 0.45 or late) and self.spark_wait <= 0:
            star = min(dark, key=lambda i: abs(STARS[i][0] - self.x))
            self.sparks.append([star, 0.0, self.x, min(self.top, 700.0)])
            self.spark_wait = 0.3
            events.append((SPARK, star))

    def _move_sparks(self, dt: float, events: list) -> None:
        self.stars = [age + dt if age else 0.0 for age in self.stars]
        for spark in self.sparks:
            spark[1] += dt / STAR_FLIGHT
            if spark[1] >= 1:
                self.stars[spark[0]] = 1e-6
                events.append((STAR, spark[0]))
                if all(self.stars):
                    events.append((CONSTELLATION, None))
        self.sparks = [spark for spark in self.sparks if spark[1] < 1]

    def spark_place(self, spark) -> Tuple[float, float]:
        star, ratio, x, y = spark
        end = STARS[star]
        arc = 120 * math.sin(math.pi * ratio)
        far = ease(ratio)
        return x + (end[0] - x) * far, y + (end[1] - y) * far - arc

    def _finish(self, dt: float, events: list) -> None:
        if self.end is None:
            self.end = 0.0
            self.blowing = False
            events.append((GULP, None))
        before, self.end = self.end, self.end + dt
        if before < DIVE <= self.end:
            events.append((OUT, None))
        if before < DIVE + LEAP <= self.end:
            events.append((CRASH, None))


def leap_place(ratio: float) -> Tuple[float, float, float]:
    """x, y and angle (degrees, up when positive) of the middle of the whale"""
    x = 210 + 270 * ratio
    # Slow at the top
    far = abs(2 * ratio - 1)
    y = 440 + 980 * far**2.3
    angle = 72 * math.copysign(far**1.3, 0.5 - ratio) + 4
    return x, y, angle

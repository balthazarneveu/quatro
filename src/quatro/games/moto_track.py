"""Simulation of the motorcycle race. No graphics here.

The road is a list of short segments, with a curvature and a height. The position along
the road is in world units. x = 0 is the center of the road, positive on the right.
"""

import math
import random
from typing import List, Tuple

SEGMENT = 6.0  # Length
STAGE_SEGMENTS = 270
NUM_STAGES = 4
TRACK_LENGTH = STAGE_SEGMENTS * NUM_STAGES * SEGMENT
ROAD_WIDTH = 12.5  # From the center to the side
MAX_X = 17.0
LANES = (-8.0, 0.0, 8.0)

SPEED = 64.0  # units per second
TURBO_SPEED = 88.0
GRASS_SPEED = 46.0
CAR_SPEED = 34.0
LATERAL_SPEED = 20.0  # With a full lean
LEAN_INERTIA = 0.22  # seconds
CENTRIFUGAL = 65.0  # Lateral speed for a curvature of 1, at normal speed
MAX_CURVE = 0.06

START_TIME = 38.0
STAGE_TIME = 29.0  # Added at each checkpoint
COINS_FOR_TURBO = 10
TURBO_DURATION = 4.0
SAFE_DURATION = 3.0  # After a crash
COLLISION_X, COLLISION_Z = 3.8, 5.0
COIN_X = 5.5

# Events returned by Race.update
COIN, TURBO, CRASH, CHECKPOINT, FINISH, TIME_OUT = (
    "coin",
    "turbo",
    "crash",
    "checkpoint",
    "finish",
    "time_out",
)


class Car:
    def __init__(self, position: float, x: float, kind: int):
        self.position, self.x, self.kind = position, x, kind


class Race:
    def __init__(self):
        self.curves: List[float] = []
        self.heights: List[float] = []
        self._build_road()
        self.position = 0.0
        self.x = 0.0
        self.lean = 0.0  # From -1 to 1, with some inertia
        self.speed = 0.0
        self.turbo = 0.0  # Remaining time
        self.safe = 0.0
        self.time = 0.0
        self.time_left = START_TIME
        self.coins = 0  # Before the next turbo
        self.finished = False
        self.lost = False
        self.cars = []
        position = 260.0
        while position < TRACK_LENGTH * 0.75:
            self.cars.append(
                Car(position, random.choice(LANES), random.randrange(1000))
            )
            # More and more cars, but never a lot
            position += random.uniform(230, 330) - 60 * position / TRACK_LENGTH
        self.coin_positions: List[Tuple[float, float]] = []
        position = 200.0
        while position < TRACK_LENGTH - 200:
            lane = random.choice(LANES)
            self.coin_positions += [(position + 13 * i, lane) for i in range(5)]
            position += random.uniform(210, 330)

    def _build_road(self) -> None:
        """Straight lines and curves, going up and down"""
        total = STAGE_SEGMENTS * NUM_STAGES
        self.curves += [0.0] * 40
        previous = 1
        while len(self.curves) < total - 30:
            stage = len(self.curves) // STAGE_SEGMENTS
            # Mostly alternating sides. The curves are tighter in the last stages
            previous = -previous if random.random() < 0.75 else previous
            strength = previous * MAX_CURVE * random.uniform(0.45, 0.7 + 0.1 * stage)
            enter, hold = random.randint(14, 20), random.randint(15, 45)
            ramp = [math.sin(math.pi / 2 * i / enter) ** 2 for i in range(enter)]
            self.curves += [strength * ratio for ratio in ramp]
            self.curves += [strength] * hold
            self.curves += [strength * ratio for ratio in reversed(ramp)]
            self.curves += [0.0] * random.randint(5, 25)
        del self.curves[total - 30 :]
        self.curves += [0.0] * 230  # Visible after the finish line
        phases = [random.uniform(0, 2 * math.pi) for _ in range(2)]
        for index in range(len(self.curves)):
            hills = 15 * math.sin(index / 24 + phases[0])
            hills += 9 * math.sin(index / 13 + phases[1])
            self.heights.append(hills * min(1.0, index / 60))

    def height(self, position: float) -> float:
        index, ratio = divmod(position / SEGMENT, 1.0)
        low, high = self.heights[int(index)], self.heights[int(index) + 1]
        return low + (high - low) * ratio

    def curve(self, position: float) -> float:
        return self.curves[int(position / SEGMENT)]

    @property
    def stage(self) -> int:
        return min(int(self.position / SEGMENT) // STAGE_SEGMENTS, NUM_STAGES - 1)

    @property
    def over(self) -> bool:
        return self.finished or self.lost

    def update(self, dt: float, steering: float, racing: bool = True) -> List[str]:
        """Move everything.

        Args:
            steering: from -1 (left) to 1 (right)
            racing: False to stay stopped
        """
        events = []
        stage = self.stage
        self.turbo = max(0.0, self.turbo - dt)
        self.safe = max(0.0, self.safe - dt)
        target = TURBO_SPEED if self.turbo > 0 else SPEED
        if abs(self.x) > ROAD_WIDTH and self.turbo == 0:
            target = GRASS_SPEED
        if not racing or self.lost:
            target = 0.0
        elif self.finished:
            target = SPEED * 0.6
        reactivity = 1.3 if target > self.speed else 2.2
        self.speed += (target - self.speed) * min(1.0, reactivity * dt)
        self._steer(dt, steering)
        previous = self.position
        end = (len(self.curves) - 90) * SEGMENT
        self.position = min(self.position + self.speed * dt, end)
        if racing:
            for car in self.cars:
                car.position += CAR_SPEED * dt
        if not racing or self.over:
            return events
        self.time += dt
        self.time_left -= dt
        events += self._collect_coins(previous)
        events += self._check_cars()
        if self.position >= TRACK_LENGTH:
            self.finished = True
            events.append(FINISH)
        elif self.stage > stage:
            self.time_left += STAGE_TIME
            events.append(CHECKPOINT)
        elif self.time_left <= 0:
            self.time_left = 0.0
            self.lost = True
            events.append(TIME_OUT)
        return events

    def _steer(self, dt: float, steering: float) -> None:
        if self.finished:  # Automatic pilot
            steering = min(max(-self.x / 8, -1.0), 1.0)
        steering = min(max(steering, -1.0), 1.0)
        self.lean += (steering - self.lean) * min(1.0, dt / LEAN_INERTIA)
        ratio = min(self.speed / SPEED, 1.0)
        # The curves push the motorcycle outside
        drift = self.curve(self.position) * CENTRIFUGAL * ratio**2
        self.x += (self.lean * LATERAL_SPEED * ratio - drift) * dt
        self.x = min(max(self.x, -MAX_X), MAX_X)

    def _collect_coins(self, previous: float) -> List[str]:
        events = []
        for coin in list(self.coin_positions):
            if coin[0] > self.position:
                break
            self.coin_positions.remove(coin)
            if coin[0] > previous - 1 and abs(coin[1] - self.x) < COIN_X:
                self.coins += 1
                events.append(COIN)
                if self.coins >= COINS_FOR_TURBO:
                    self.coins = 0
                    self.turbo = TURBO_DURATION
                    events.append(TURBO)
        return events

    def _check_cars(self) -> List[str]:
        if self.safe > 0:
            return []
        for car in self.cars:
            dx, dz = car.x - self.x, car.position - self.position
            if abs(dx) < COLLISION_X and abs(dz) < COLLISION_Z:
                self.safe = SAFE_DURATION
                self.speed *= 0.55
                self.turbo = 0.0
                return [CRASH]
        return []

"""Journey of the young tiger in the palace. Nothing is drawn here"""

import random
from typing import List, Optional, Tuple

ROOM = 240.0  # Units between two arches
SPEED = 46.0  # Units per second
MAX_X = 34.0
PARTY = 9.0  # seconds on the terrace, at the end
REACH = 620.0  # The roar lights the lamps up to there
WAVE = 430.0  # Speed of the light, units per second
REST = 1.7  # seconds between two roars
JUMP = 0.95  # seconds
CUSHIONS, CURTAIN, FOUNTAIN = range(3)
# Events
BELL, ROARED, JUMPED, LANDED, CLEARED, BOUNCED, SNEAKED, TANGLED, ARRIVED = (
    "bell",
    "roared",
    "jumped",
    "landed",
    "cleared",
    "bounced",
    "sneaked",
    "tangled",
    "arrived",
)


class Obstacle:
    def __init__(self, position: float, kind: int):
        self.position, self.kind = position, kind
        self.done = False


class Bell:
    def __init__(self, position: float, x: float):
        self.position, self.x = position, x
        self.taken = False


class Journey:
    def __init__(self, duration: float, seed: int = 3):
        self.length = SPEED * (duration - PARTY)
        self.position = self.x = 0.0
        self.time = 0.0
        self.jump: Optional[float] = None  # seconds since the beginning
        self.high = 1.0  # Of this jump
        self.crouch = 0.0
        self.tangled = 0.0  # Time left with the silk on the head
        self.front = self.target = 0.0  # Of the light: the lamps before are lit
        self.roar_time = 9.0  # Since the last one
        self.party: Optional[float] = None
        self.roars = self.bells_taken = self.cleared = 0
        rng = random.Random(seed)
        self.obstacles: List[Obstacle] = []
        self.bells: List[Bell] = []
        for room in range(1, int(self.length / ROOM) + 1):
            kind = (room - 1) % 3
            place = room * ROOM + (0 if kind == CURTAIN else 0.5 * ROOM)
            if place < self.length - 90:
                self.obstacles.append(Obstacle(place, kind))
        x = 0.0
        for room in range(int(self.length / ROOM)):
            x = rng.choice([side for side in (-25.0, 0.0, 25.0) if side != x])
            for index in range(3):
                self.bells.append(Bell(room * ROOM + 165 + 22 * index, x))
        self.bells = [bell for bell in self.bells if bell.position < self.length - 40]

    @property
    def progress(self) -> float:
        return min(self.position / self.length, 1.0)

    @property
    def finished(self) -> bool:
        return self.party is not None and self.party >= PARTY - 1

    @property
    def height(self) -> float:
        """Of the paws"""
        if self.jump is None:
            return 0.0
        ratio = self.jump / JUMP
        return 4 * 30 * self.high * ratio * (1 - ratio)

    def next_obstacle(self, distance: float) -> Optional[Obstacle]:
        for obstacle in self.obstacles:
            if not obstacle.done and obstacle.position - self.position < distance:
                return obstacle
        return None

    def update(
        self, dt: float, steering=0.0, roar=False, jump=False, crouch=0.0, moving=True
    ) -> List[Tuple[str, object]]:
        """steering: -1 to 1"""
        events: List[Tuple[str, object]] = []
        self.time += dt
        self.roar_time += dt
        self.tangled = max(0.0, self.tangled - dt)
        self.front = min(self.front + WAVE * dt, self.target)
        aim = min(max(steering, -1.0), 1.0) * MAX_X
        if self.party is not None:
            aim = 0.0
            self.party += dt
        self.x += (aim - self.x) * min(1.0, 5 * dt)
        self.crouch += (min(crouch, 1.0) - self.crouch) * min(1.0, 12 * dt)
        alone = self.position > self.target + 130  # Nobody roars: the tiger yawns
        if (roar and self.roar_time > REST) or alone:
            self._roar(events, not alone)
        if self.jump is not None:
            self.jump += dt
            if self.jump > JUMP:
                self.jump = None
                events.append((LANDED, None))
        elif jump and self.party is None:
            self.jump, self.high = 0.0, 1.0
            events.append((JUMPED, None))
        if moving and self.party is None:
            self.position += SPEED * (0.55 if self.tangled else 1.0) * dt
            self._meet(events)
            if self.position >= self.length:
                self.position = self.length
                self.party = 0.0
                events.append((ARRIVED, None))
                self._roar(events, False)
        return events

    def _roar(self, events: list, wanted: bool) -> None:
        self.front = max(self.front, self.position)
        self.target = max(self.target, self.position + REACH)
        self.roar_time = 0.0
        self.roars += wanted
        events.append((ROARED, wanted))

    def _meet(self, events: list) -> None:
        for bell in self.bells:
            if not bell.taken and abs(bell.position - self.position) < 9:
                if abs(bell.x - self.x) < 15:
                    bell.taken = True
                    self.bells_taken += 1
                    events.append((BELL, bell))
        for obstacle in self.obstacles:
            if obstacle.done or obstacle.position > self.position:
                continue
            obstacle.done = True
            if obstacle.kind == CURTAIN:
                good = self.crouch > 0.35
                self.tangled = 0.0 if good else 1.0
                events.append((SNEAKED if good else TANGLED, obstacle))
            else:
                good = self.jump is not None
                if not good:  # Soft: it is a trampoline
                    self.jump, self.high = 0.0, 0.7
                events.append((CLEARED if good else BOUNCED, obstacle))
            self.cleared += good

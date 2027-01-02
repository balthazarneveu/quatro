"""Simulation of the magic painting book. No graphics here.

The screen is 720x1280 units. The paper is a grid of cells: what is painted enough comes
alive. Everybody finishes: drops of paint fall when nobody moves, and the end of each page is
completed automatically.
"""

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

import pygame

Vector = pygame.Vector2
Cell = Tuple[int, int]

WIDTH, HEIGHT = 720.0, 1280.0
PAPER = pygame.Rect(26, 44, 668, 1192)  # On the screen
CELL = 34.0
BRUSH, SPLASH = 88.0, 50.0  # Radius
DUO_BRUSH = 64.0  # Four hands are fast
MIN_MOVE = 5.0  # The brush does not paint more when the hand does not move
SPLASH_SPEED = 850.0  # units / s
ALIVE_RATIO = 0.5  # Of the cells of a drawing
ENOUGH = 0.82  # Of the page: the rest is completed
FLOOD_TIME = 0.66  # Relative to the duration of a page: the rest is completed
FLOOD_DURATION = 2.2
LAZY_DELAY, DROP_INTERVAL = 2.5, 1.5  # seconds
DROP_DURATION = 0.7
TURN_DURATION = 1.7
ENJOY_DURATION = 4.0, 9.0  # Everything moves: longer when the painters were fast
FINALE_DURATION = 8.0, 15.0  # On the last page

# Events
ALIVE, COMPLETE, TURN, SPLAT, DROP = "alive", "complete", "turn", "splat", "drop"


@dataclass(frozen=True)
class Spot:
    """Drawing which can come alive: an ellipse on the screen"""

    name: str
    x: float
    y: float
    width: float
    height: float

    def contains(self, x: float, y: float) -> bool:
        dx, dy = (x - self.x) / self.width, (y - self.y) / self.height
        return dx * dx + dy * dy < 0.25


@dataclass
class Stamp:
    """Paint on the paper. hand: index of the color"""

    x: float
    y: float
    radius: float
    hand: int = 4


class Page:
    def __init__(self, name: str, spots: Sequence[Spot]):
        self.name, self.spots = name, list(spots)
        self.cells: Set[Cell] = {
            (column, row)
            for column in range(math.ceil(WIDTH / CELL))
            for row in range(math.ceil(HEIGHT / CELL))
            if PAPER.collidepoint(*center(column, row))
        }
        self.count = len(self.cells)
        self.spot_cells: Dict[str, Set[Cell]] = {
            spot.name: {cell for cell in self.cells if spot.contains(*center(*cell))}
            for spot in spots
        }
        self.alive: Dict[str, float] = {}  # Time since the wake up

    @property
    def painted(self) -> float:
        """Part of the page, from 0 to 1"""
        return 1 - len(self.cells) / self.count

    def paint(self, x: float, y: float, radius: float) -> None:
        """self.cells only keeps what is still white"""
        reach = int(radius / CELL) + 1
        column, row = int(x / CELL), int(y / CELL)
        for i in range(column - reach, column + reach + 1):
            for j in range(row - reach, row + reach + 1):
                if (i, j) in self.cells:
                    cx, cy = center(i, j)
                    if math.hypot(cx - x, cy - y) < 0.9 * radius:
                        self.cells.discard((i, j))

    def coverage(self, spot: Spot) -> float:
        cells = self.spot_cells[spot.name]
        return 1 - len(cells & self.cells) / max(len(cells), 1)


def center(column: int, row: int) -> Tuple[float, float]:
    return (column + 0.5) * CELL, (row + 0.5) * CELL


class PaintWorld:
    def __init__(self, duration: float, pages: Dict[str, Sequence[Spot]]):
        self.pages = [Page(name, spots) for name, spots in pages.items()]
        self.index = 0
        self.page_duration = (duration - FINALE_DURATION[0]) / len(pages)
        self.duration = duration
        self.total = 0.0  # Time since the first page
        self.time = 0.0  # On this page
        self.complete_time = 0.0  # Since everything is alive
        self.turning = 0.0  # Progress of the page which turns, from 0 to 1
        self.lazy = 0.0  # Time without painting
        self.drops: List[list] = []  # [x, y, age]
        self.stamps: List[Stamp] = []  # New ones, for the view
        self.brushes: Dict[int, Vector] = {}  # Last stamp of each hand
        self.waiting: List[Cell] = []  # Cells to fill around what comes alive
        self.brush = BRUSH
        self.finished = False

    @property
    def page(self) -> Page:
        return self.pages[self.index]

    @property
    def last(self) -> bool:
        return self.index == len(self.pages) - 1

    @property
    def complete(self) -> bool:
        return len(self.page.alive) == len(self.page.spots)

    def update(
        self, dt: float, strokes: Sequence[tuple] = (), playing: bool = True
    ) -> List[tuple]:
        """
        Args:
            strokes: (start, end, index) of the move of each hand
        Returns:
            (name, spot or position) of what happens. Look at `stamps` too
        """
        self.stamps, events = [], []
        for name in self.page.alive:
            self.page.alive[name] += dt
        if not playing or dt <= 0:
            return events
        self.total += dt
        if self.turning > 0:
            self._turn(dt)
            return events
        self.time += dt
        self.lazy += dt
        for start, end, hand in strokes:
            events += self._brush(Vector(start), Vector(end), hand, dt)
        self._drip(dt, events)
        self._flood(dt)
        for spot in self.page.spots:
            if spot.name in self.page.alive:
                continue
            if self.page.coverage(spot) >= ALIVE_RATIO:
                self.page.alive[spot.name] = 0.0
                cells = self.page.spot_cells[spot.name] & self.page.cells
                self.waiting += sorted(cells)
                events.append((ALIVE, spot))
        if self.complete:
            if self.complete_time == 0:
                events.append((COMPLETE, None))
            self.complete_time += dt
            if self.complete_time > self._get_rest():
                if self.last:
                    self.finished = True
                else:
                    self.turning = 0.001
                    events.append((TURN, None))
        return events

    def _get_rest(self) -> float:
        """Time to look at the page which moves"""
        if self.last:
            low, high = FINALE_DURATION
            left = self.duration - self.total
        else:
            low, high = ENJOY_DURATION
            left = self.page_duration - self.time
        return max(low, min(high, left + self.complete_time))

    def _turn(self, dt: float) -> None:
        self.turning += dt / TURN_DURATION
        if self.turning >= 1:
            self.index += 1
            self.turning = self.time = self.complete_time = self.lazy = 0.0
            self.brushes, self.drops, self.waiting = {}, [], []

    def _stamp(self, x: float, y: float, radius: float, hand: int = 4) -> None:
        self.stamps.append(Stamp(x, y, radius, hand))
        self.page.paint(x, y, radius)

    def _brush(self, start: Vector, end: Vector, hand: int, dt: float) -> List[tuple]:
        """A continuous line, with a splash at the end when it is fast"""
        last = self.brushes.get(hand)
        if last is None or last.distance_to(start) > 250:
            last = Vector(start)
        move = end - last
        length = move.length()
        if length < MIN_MOVE:
            return []
        self.lazy = 0.0
        step = 0.45 * self.brush
        if length > step:
            for k in range(1, int(length / step) + 1):
                point = last + move * (k * step / length)
                self._stamp(point.x, point.y, self.brush, hand)
            self.brushes[hand] = point
        else:
            self.brushes.setdefault(hand, last)
        speed = start.distance_to(end) / dt
        if speed < SPLASH_SPEED or random.random() > 16 * dt:
            return []
        for _ in range(4):  # Thrown ahead
            forward = (end - start).normalize().rotate(random.uniform(-38, 38))
            point = end + forward * random.uniform(90, 260)
            self._stamp(*point, SPLASH * random.uniform(0.7, 1.25), hand)
        return [(SPLAT, (end, hand))]

    def _choose_target(self) -> Optional[Cell]:
        """First what can come alive"""
        page = self.page
        for spot in page.spots:
            cells = page.spot_cells[spot.name] & page.cells
            if spot.name not in page.alive and cells:
                return random.choice(sorted(cells))
        return random.choice(sorted(page.cells)) if page.cells else None

    def _drip(self, dt: float, events: List[tuple]) -> None:
        """Magic drops when the player does not move"""
        for drop in self.drops:
            drop[2] += dt
        for x, y, _ in [drop for drop in self.drops if drop[2] > DROP_DURATION]:
            self._stamp(x, y, 1.15 * BRUSH)
            for k in range(5):
                around = Vector(random.uniform(70, 120), 0).rotate(72 * k)
                self._stamp(x + around.x, y + around.y, SPLASH)
            events.append((DROP, Vector(x, y)))
        self.drops = [drop for drop in self.drops if drop[2] <= DROP_DURATION]
        if self.lazy > LAZY_DELAY:
            self.lazy -= DROP_INTERVAL
            target = self._choose_target()
            if target:
                self.drops.append([*center(*target), 0.0])

    def _flood(self, dt: float) -> None:
        """Completes what is alive, then the page"""
        cells = self.page.cells
        for _ in range(3):
            if self.waiting:
                cell = self.waiting.pop(random.randrange(len(self.waiting)))
                if cell in cells:
                    self._stamp(*center(*cell), 0.8 * BRUSH)
        late = self.time > FLOOD_TIME * self.page_duration
        if cells and (late or self.page.painted > ENOUGH or self.complete):
            speed = self.page.count / 7 / FLOOD_DURATION  # Stamps per second
            count = int(speed * dt + random.random())
            for cell in random.sample(sorted(cells), min(count, len(cells))):
                self._stamp(*center(*cell), 0.9 * BRUSH)

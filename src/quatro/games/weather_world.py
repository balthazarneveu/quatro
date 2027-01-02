"""Simulation of the little island and of its weather. No graphics here.

The gestures of the player give the levels of the weathers, from 0 to 1. The island makes
wishes: when the right weather comes, it gets richer and the season changes. The weather
comes by itself when the player does not find the gesture.
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

SPRING, SUMMER, AUTUMN, WINTER = range(4)
SUN, RAIN, WIND, SNOW, RAINBOW = WEATHERS = ("sun", "rain", "wind", "snow", "rainbow")

# What is asked, the weather which is needed, the season which comes with it
WISHES = {
    "flowers": (SUN, SPRING),
    "field": (RAIN, SUMMER),
    "boat": (WIND, AUTUMN),
    "sledge": (SNOW, WINTER),
    "orchard": (SUN, SPRING),
    "pond": (RAIN, SUMMER),
    "kite": (WIND, AUTUMN),
    "snowman": (SNOW, WINTER),
    "harvest": (SUN, SUMMER),
    "rainbow": (RAINBOW, SUMMER),
}
SHORT_WISHES = ("flowers", "field", "boat", "sledge", "orchard", "rainbow")

START_DELAY = 1.0  # seconds
# Seconds of the right weather, then to look at what has changed
NEED, REST = 2.4, 2.5
LONG_SLOT = 9.0  # Everything is slower when there is more time for each wish
LONG_NEED, LONG_REST = 3.0, 3.8
FINALE, RAINBOW_TIME = 14.0, 6.5  # The double rainbow comes in the middle of the finale
TURN_SPEED = 0.55  # Turns per second of a season which comes
SWIRL, FAST_SWIRL = 0.2, 0.42  # In the finale: alone, and with the hands
RISE, FALL = 0.3, 1.1  # seconds, of a weather
ENOUGH = 0.3  # Level
HELP_LEVEL = 0.85

# Events
WISH, GRANTED, SEASONS, DOUBLE = "wish", "granted", "seasons", "double"


def limit(value: float) -> float:
    return min(max(value, 0.0), 1.0)


class Gestures:
    """From the moves of the player to the weathers"""

    def __init__(self):
        self.previous: List[Optional[Tuple[float, float]]] = [None, None]
        self.side = 0.0
        self.sweep = 0.0  # Common speed of the hands, to the right
        self.flutter = 0.0  # Vertical speed of the hands
        self.bloom = 0.0  # After standing up
        self.low = 0.0  # Crouched a moment ago

    def update(self, dt: float, motion, wish: Optional[str] = None) -> Dict[str, float]:
        """What the player does, from 0 to 1. wind is between -1 and 1"""
        self._measure(dt, motion)
        hands = [hand for hand in motion.hands if hand is not None]
        height = sum(-hand.y for hand in hands) / len(hands) if hands else -1.0
        flutter, sweep = self.flutter / 2.2, abs(self.sweep) / 1.8
        calm = limit(1.3 - 0.8 * max(flutter, sweep))
        found = {
            SUN: limit((height + 0.15) / 0.8) * calm,
            RAIN: flutter if flutter > 0.8 * sweep else 0.0,
            WIND: max(sweep if sweep > flutter else 0.0, 0.8 * abs(motion.lean)),
            SNOW: max(1.2 * motion.crouch, self.bloom),
            RAINBOW: motion.spread * limit(1.4 - 1.2 * abs(height)) * calm,
        }
        if found[SNOW] > 0.4:  # The hands often move at the same time
            found[RAIN] = found[WIND] = 0.0
        for name in WEATHERS:  # Generous with what the island asks
            generosity = 1.5 if name == wish else (0.5 if wish else 0.8)
            found[name] = limit(found[name] * generosity)
        return found

    def _measure(self, dt: float, motion) -> None:
        moves = []
        for side, hand in enumerate(motion.hands):
            previous = self.previous[side]
            self.previous[side] = None if hand is None else (hand.x, hand.y)
            if hand is not None and previous is not None:
                moves.append((hand.x - previous[0], hand.y - previous[1]))
        count = max(len(moves), 1)
        # The hands only move when there is a new pose: averaged on a longer time
        weight = min(1.0, dt / 0.45)
        sweep = sum(move[0] for move in moves) / count + 1.5 * (motion.side - self.side)
        flutter = sum(abs(move[1]) for move in moves) / count
        self.side = motion.side
        change = sweep / dt if dt > 0 else 0.0
        self.sweep += (change - self.sweep) * weight
        self.flutter += ((flutter / dt if dt > 0 else 0.0) - self.flutter) * weight
        self.low = 0.8 if motion.crouch > 0.5 else self.low - dt
        self.bloom = max(self.bloom - dt / 1.8, 0.0)
        if (self.low > 0 and motion.crouch < 0.3) or motion.jumped:
            self.low, self.bloom = 0.0, 1.0


class Seasons:
    """They turn around the island. Angles in turns: 0 = at the back, 0.25 = on the right"""

    def __init__(self, season: int = SPRING):
        self.base = season
        self.fronts: List[List[float]] = []  # [season, angle], the last one is behind

    @property
    def last(self) -> int:
        return int(self.fronts[-1][0]) if self.fronts else self.base

    def launch(self, season: int) -> None:
        if season != self.last:
            self.fronts.append([season, 0.0])

    def move(self, turn: float) -> None:
        for front in self.fronts:
            front[1] += turn
        while self.fronts and self.fronts[0][1] >= 1:
            self.base = int(self.fronts.pop(0)[0])

    def at(self, angle: float) -> int:
        for season, front in reversed(self.fronts):
            if angle < front:
                return int(season)
        return self.base


def get_angle(x: float, y: float) -> float:
    """x, y: on the ground of the island, -1 to 1, y goes to the front"""
    return (math.atan2(x, -y) / (2 * math.pi)) % 1.0


class WeatherWorld:
    def __init__(self, duration: float, wishes: Sequence[str]):
        self.wishes = list(wishes)
        self.index = -1
        self.time = self.wish_time = 0.0
        slot = (duration - FINALE - START_DELAY) / len(wishes)
        slow = slot > LONG_SLOT
        self.need, self.pause = (LONG_NEED, LONG_REST) if slow else (NEED, REST)
        self.help_delay = slot - self.pause - self.need - 0.5
        self.gift = 0.0  # Progress of the wish
        self.rest = START_DELAY
        self.levels = {name: 0.0 for name in WEATHERS}
        self.wind = 1.0  # Direction
        self.drift = 0.0  # Integral of the wind
        self.seasons = Seasons()
        self.grown: Dict[str, float] = {}  # Time since each wish was granted
        self.finale = -1.0  # Time since its beginning
        self.finished = False

    @property
    def wish(self) -> Optional[str]:
        """Name of what is asked now"""
        waiting = self.rest > 0 or self.index >= len(self.wishes) or self.index < 0
        return None if waiting else self.wishes[self.index]

    @property
    def weather(self) -> Optional[str]:
        return WISHES[self.wish][0] if self.wish else None

    @property
    def helping(self) -> bool:
        return self.wish is not None and self.wish_time > self.help_delay

    @property
    def double(self) -> float:
        """The second rainbow, from 0 to 1"""
        return limit((self.finale - RAINBOW_TIME) / 2.5)

    def update(
        self,
        dt: float,
        found: Dict[str, float],
        direction: float = 1.0,
        energy: float = 0.0,
        playing: bool = True,
    ) -> List[tuple]:
        """
        Args:
            found: weathers of the gestures
            direction: of the wind, its sign
            energy: of the hands, for the finale
        Returns:
            (name, wish) of what happens
        """
        events: List[tuple] = []
        self.time += dt
        self._move_levels(dt, found if playing else {}, direction)
        for name in self.grown:
            self.grown[name] += dt
        if self.finale < 0:
            self.seasons.move(TURN_SPEED * dt)
        if not playing:
            return events
        if self.finale >= 0:
            self._play_finale(dt, energy, events)
        elif self.rest > 0:
            self.rest -= dt
            if self.rest <= 0:
                self.index += 1
                self.gift = self.wish_time = 0.0
                if self.index < len(self.wishes):
                    events.append((WISH, self.wish))
                else:
                    self.finale = 0.0
                    events.append((SEASONS, None))
        else:
            self._listen(dt, events)
        return events

    def _move_levels(self, dt: float, found: Dict[str, float], direction) -> None:
        for name in WEATHERS:
            goal = found.get(name, 0.0)
            if found and self.helping and name == self.weather:
                goal = max(goal, HELP_LEVEL)
            if self.finale >= 0 and name == RAINBOW:
                goal = 1.0
            if name == self.weather and self.gift > 0.25:
                goal = max(goal, 0.45)  # What has begun does not stop at once
            delay = RISE if goal > self.levels[name] else FALL
            self.levels[name] += (goal - self.levels[name]) * min(1.0, dt / delay)
        if found.get(WIND, 0.0) > 0.3 and direction:
            goal = math.copysign(1.0, direction)
            self.wind += (goal - self.wind) * min(1.0, dt / 0.4)
        self.drift += self.wind * self.levels[WIND] * dt

    def _listen(self, dt: float, events: List[tuple]) -> None:
        self.wish_time += dt
        level = self.levels[self.weather]
        if level > ENOUGH:
            self.gift += dt * min(1.0, 0.4 + level) / self.need
        if self.gift >= 1:
            wish = self.wish
            self.grown[wish] = 0.0
            self.seasons.launch(WISHES[wish][1])
            self.rest = self.pause
            events.append((GRANTED, wish))

    def _play_finale(self, dt: float, energy: float, events: List[tuple]) -> None:
        before = self.double
        self.finale += dt
        for name in WISHES:  # Nothing is missing
            self.grown.setdefault(name, 0.0)
        speed = SWIRL + FAST_SWIRL * limit(energy)
        seasons = self.seasons
        seasons.move(speed * dt)
        if not seasons.fronts or seasons.fronts[-1][1] > 0.25:
            seasons.launch((seasons.last + 1) % 4)
        if before == 0 < self.double:
            events.append((DOUBLE, None))
        self.finished = self.finale > FINALE

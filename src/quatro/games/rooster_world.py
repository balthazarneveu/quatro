"""Simulation of the rooster: it climbs on the barn, then raises the sun. No graphics here.

Nobody loses: without any gesture, everything happens too, more slowly.
"""

from typing import List, Optional, Tuple

NUM_PERCHES = 8
CLIMB_SHARE = 0.5  # Of the duration, at most
HOP = 0.95  # seconds
CROW = 1.25  # seconds on each perch, at least
TURN = 2.0  # seconds: the camera looks at the valley
STROKES = 0.27  # Needed to raise the sun, for each second of the game
UP, DOWN = -0.3, 0.45  # Heights of the hands, y goes down
RAISE_SHARE = 0.6  # Of a stroke: raising the hands counts more than lowering them
SLIP = 0.008  # The sun is heavy and sleepy, per second
PARTY = 2.5  # seconds
IDLE = 0.12  # Without any gesture, the sun starts slowly
# Events
HOPPED, LANDED, FLUTTER, TOP = "hop", "land", "flutter", "top"
RAISED, LOWERED, SUNRISE = "raised", "lowered", "sunrise"


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    """0 before the start, 1 after the end"""
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class Farm:
    def __init__(self, duration: float):
        self.duration = duration
        self.time = 0.0
        self.perch = 0  # 0 = on the ground, NUM_PERCHES = on the top of the barn
        self.hop: Optional[float] = None  # Time in the air
        self.rest = 0.0  # Time on this perch
        self.top_time: Optional[float] = None
        self.sun = 0.0  # 0 = under the horizon, 1 = high in the sky
        self.target = 0.0
        self.strokes = 0  # Hands raised
        self.hops = 0  # Asked by the child
        self.hands_up: Optional[bool] = None
        self.sunrise: Optional[float] = None
        self.stroke = 1 / (STROKES * duration)
        self.patience = CLIMB_SHARE * duration / NUM_PERCHES - HOP

    @property
    def climb(self) -> float:
        """Place between the perches: 2.5 = in the air between the third and the fourth"""
        return self.perch + (0.0 if self.hop is None else min(self.hop / HOP, 1.0))

    @property
    def raising(self) -> bool:
        """Time to raise the sun"""
        return self.top_time is not None and self.time > self.top_time + TURN

    @property
    def view(self) -> float:
        """0 = the barn, 1 = the whole valley"""
        if self.top_time is None:
            return 0.0
        return ease(self.time - self.top_time, 0.2, TURN + 0.4)

    @property
    def party(self) -> float:
        return 0.0 if self.sunrise is None else self.time - self.sunrise

    @property
    def finished(self) -> bool:
        return self.party > PARTY

    def update(
        self,
        dt: float,
        flapping: bool = False,
        hands: Optional[float] = None,
        playing: bool = True,
    ) -> List[Tuple[str, int]]:
        """
        Args:
            flapping: the arms are moving up and down
            hands: their height compared to the shoulders, y goes down
        """
        events: List[Tuple[str, int]] = []
        if not playing:
            return events
        self.time += dt
        if self.perch < NUM_PERCHES:
            self._climb(dt, flapping, events)
        elif self.raising:
            self._raise(dt, hands, events)
        return events

    def _climb(self, dt: float, flapping: bool, events: list) -> None:
        if self.hop is not None:
            self.hop += dt
            if flapping:
                self.hop += 0.35 * dt
            if self.hop >= HOP:
                self.hop, self.rest = None, 0.0
                self.perch += 1
                events.append((LANDED, self.perch))
                if self.perch == NUM_PERCHES:
                    self.top_time = self.time
                    events.append((TOP, self.perch))
            return
        self.rest += dt
        ready = self.rest > (CROW if self.perch else 0.3)
        if (flapping and ready) or self.rest > self.patience:
            self.hop = 0.0
            self.hops += flapping
            events.append((HOPPED, self.perch + 1))

    def _raise(self, dt: float, hands: Optional[float], events: list) -> None:
        start = self.top_time + TURN
        ratio = (self.time - start) / max(self.duration - PARTY - start, 1.0)
        slow = max(0.0, IDLE * ratio + (1 - IDLE) * ratio * ratio)
        if self.sunrise is None and hands is not None:
            up = self.hands_up
            if hands < UP:
                up = True
            elif hands > DOWN:
                up = False
            if up != self.hands_up:
                first, self.hands_up = self.hands_up is None, up
                if up:
                    self.strokes += 1
                    self.target += RAISE_SHARE * self.stroke
                    events.append((RAISED, self.strokes))
                elif not first:
                    self.target += (1 - RAISE_SHARE) * self.stroke
                    events.append((LOWERED, self.strokes))
        self.target = max(self.target - SLIP * dt, min(slow, 1.0))
        self.sun += (min(self.target, 1.05) - self.sun) * min(1.0, dt / 0.35)
        if self.sunrise is None and self.sun > 0.985:
            self.sunrise = self.time
            events.append((SUNRISE, self.strokes))
        if self.sunrise is not None:
            self.sun, self.target = 1.0, 1.0

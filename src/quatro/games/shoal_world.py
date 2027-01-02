"""A shoal shows a pose, the child copies it, and the fishes become something alive.

No graphics here. The positions are in pixels, for a screen of 720 x 1280.
"""

import math
import random
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

import numpy as np

from quatro.control.pose_control import BodyPose
from quatro.games.pose_world import Pose, arm_matches

COUNT = 620  # Fishes
WIDTH, HEIGHT = 720.0, 1280.0
SHOW = np.array([360.0, 520.0])  # Middle of the shapes
SHOULDERS = np.array([360.0, 395.0])  # Of the child made of fishes
FIGURE_SCALE = 2.1
SCHOOL = np.array([360.0, 560.0])  # Where the fishes play before the poses
TURN = 2 * math.pi

FLOW, POSE, ALIVE, AWAY, DANCE, WHALE = range(6)
GATHER = 1.0  # seconds, before looking at the pose of the child
TOLERANCE, MORE_TOLERANCE = 36.0, 24.0  # degrees
PATIENCE = 6.0  # seconds. Then the fishes change anyway
MIN_CROUCH = 0.4
DANCE_START, WHALE_START = 0.84, 0.94  # Relative to the duration
# Events
SHOWN, CHANGED, HELPED, LEFT, DANCING, GIANT, GOOD_ARM = (
    "shown",
    "changed",
    "helped",
    "left",
    "dancing",
    "giant",
    "good_arm",
)


class Figure(NamedTuple):
    """Places of the fishes, relative to the middle of the picture"""

    points: np.ndarray  # (COUNT, 2)
    colors: np.ndarray  # (COUNT,)
    headings: np.ndarray  # (COUNT, 2): unit vectors
    eyes: np.ndarray  # (number, 3): x, y, size


class Body(NamedTuple):
    """Child made of fishes. Relative to the shoulders"""

    points: np.ndarray  # (COUNT, 2), only valid for the trunk
    headings: np.ndarray
    part: np.ndarray  # 0 = trunk, 1 = left arm, 2 = right arm
    along: np.ndarray  # 0 to 2: upper arm, then forearm
    across: np.ndarray  # -1 to 1


class Asana(NamedTuple):
    pose: Pose
    shape: str
    crouch: bool = False


ASANAS = (
    Asana(Pose("wide", ((90, 90), (90, 90))), "manta"),
    Asana(Pose("cactus", ((90, 175), (90, 175))), "crab"),
    Asana(Pose("up", ((172, 178), (172, 178))), "seahorse"),
    Asana(Pose("scarecrow", ((90, 8), (90, 8))), "octopus"),
    Asana(Pose("one", ((16, 10), (165, 172))), "elephant"),
    Asana(Pose("crouch", ((48, 20), (48, 20))), "turtle", True),
    Asana(Pose("circle", ((130, 222), (130, 222))), "heart"),
    Asana(Pose("y", ((130, 130), (130, 130))), "star"),
)


def ease(value: float, start: float = 0.0, end: float = 1.0) -> float:
    ratio = min(max((value - start) / (end - start), 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def assign(origins: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """Index of the target of each fish: not too far, without comparing all of them"""
    strips = 20
    ranks = []
    for points in (origins, targets):
        order = np.argsort(points[:, 0], kind="stable")
        strip = np.empty(len(points), int)
        strip[order] = np.arange(len(points)) * strips // len(points)
        ranks.append(np.lexsort((points[:, 1], strip)))
    result = np.empty(len(origins), int)
    result[ranks[0]] = ranks[1]
    return result


def arm_directions(arms: Sequence[Tuple[float, float]]) -> np.ndarray:
    """(side, part of the arm, 2). Angles: 0 = down, 90 = outside, 180 = up"""
    angles = np.radians(np.array(arms, float))
    signs = np.array([[-1.0], [1.0]])
    return np.stack([signs * np.sin(angles), np.cos(angles)], axis=-1)


def animate(name: str, points: np.ndarray, time: float) -> np.ndarray:
    """The shapes are alive"""
    x, y = points[:, 0].copy(), points[:, 1].copy()
    if name == "manta":
        wing = np.abs(x) / 285
        flap = math.sin(3.4 * time)
        y += -74 * wing**1.7 * np.sin(3.4 * time - 1.5 * wing)
        x *= 1 - 0.1 * abs(flap) * wing
        tail = np.maximum(y - 120, 0)
        x += 0.16 * tail * np.sin(3 * time - 0.02 * y)
    elif name == "crab":
        up = np.maximum(-y - 40, 0) / 200
        x += np.sign(x) * 34 * up * math.sin(5 * time)
        y += 9 * np.abs(np.sin(5 * time + 0.03 * x)) + 14 * up * math.sin(10 * time)
        x += 24 * math.sin(2.5 * time)
    elif name == "seahorse":
        x += 20 * np.sin(2.2 * time + 0.008 * y)
        y += 16 * math.sin(2.6 * time)
    elif name == "octopus":
        low = np.maximum(y - 20, 0) / 250
        x += 58 * low * np.sin(3.2 * time - 3.4 * low + np.sign(x) * 0.8)
        y += -30 * low * (1 + math.sin(3.2 * time))
        y += 16 * math.sin(3.2 * time)
        x *= 1 + 0.07 * math.sin(3.2 * time + 1)
    elif name == "elephant":
        trunk = np.maximum(x - 150, 0) / 130
        y += 22 * trunk * np.sin(4 * time - 2 * trunk)
        low = np.maximum(y - 110, 0) / 140
        x += 22 * low * np.sin(4.4 * time + 0.035 * x)
        y += 5 * np.sin(4.4 * time)
    elif name == "turtle":
        out = np.maximum(np.abs(x) - 110, 0) / 160
        y += np.sign(-y) * -46 * out * np.sin(3 * time - out)
        y += 8 * math.sin(3 * time)
        x *= 1 - 0.08 * out * (1 + math.sin(3 * time))
    elif name == "heart":
        beat = max(math.sin(5.5 * time), 0.0) ** 3 + 0.4 * max(
            math.sin(5.5 * time - 1.0), 0.0
        )
        x, y = x * (0.94 + 0.13 * beat), y * (0.94 + 0.13 * beat)
    elif name == "star":
        angle = 0.3 * math.sin(1.6 * time)
        radius = np.hypot(x, y)
        bend = angle + 0.0011 * radius * math.sin(3.2 * time)
        c, s = np.cos(bend), np.sin(bend)
        x, y = c * x - s * y, s * x + c * y
    elif name == "whale":
        back = np.maximum(-x - 20, 0) / 300
        y += 64 * back**1.6 * np.sin(2.4 * time - 1.2 * back)
        y += 14 * math.sin(2.4 * time + 1)
    return np.stack([x, y], axis=1)


# Way followed by each shape when it leaves: x, y, growth
WAYS = {
    "manta": (0, -420, 0.5),
    "crab": (-420, 60, 0.0),
    "seahorse": (60, -380, -0.2),
    "octopus": (0, -460, 0.1),
    "elephant": (430, -30, 0.1),
    "turtle": (120, -430, 0.3),
    "heart": (0, 0, 0.9),
    "star": (0, -340, -0.4),
}


class Shoal:
    def __init__(
        self,
        duration: float,
        figures: Dict[str, Figure],
        bodies: Sequence[Body],
        seed: Optional[int] = None,
    ):
        """bodies: standing, then crouching"""
        self.duration, self.figures, self.bodies = duration, figures, bodies
        self.rng = np.random.default_rng(
            random.randrange(1 << 30) if seed is None else seed
        )
        rng = self.rng
        self.long = duration > 80
        self.hold = 2.2 if self.long else 1.1
        self.life = 5.0 if self.long else 3.3
        self.time = self.clock = 0.0  # clock: never stops
        self.stage, self.stage_time = FLOW, 0.0
        self.flow_duration = 4.2
        self.positions = rng.uniform((-60, 100), (780, 1000), (COUNT, 2))
        self.velocities = rng.normal(0, 60, (COUNT, 2))
        self.headings = np.tile([1.0, 0.0], (COUNT, 1))
        self.free_colors = rng.choice([0, 0, 1, 1, 2, 3, 4, 5], COUNT)
        self.colors = self.free_colors.copy()
        self.paint = self.colors.copy()  # Wanted
        self.glow = np.zeros(COUNT)  # 0 to 1
        self.orbits = rng.uniform(0.25, 1.0, COUNT) ** 0.6
        self.angles = rng.uniform(0, TURN, COUNT)
        self.pace = rng.uniform(0.85, 1.2, COUNT)
        self.team = np.arange(COUNT) % 2  # Of the left or of the right hand
        self.target = np.arange(COUNT)
        first = [0, int(rng.integers(1, 5))]
        others = [i for i in range(len(ASANAS)) if i not in first]
        self.order = first + list(rng.permutation(others))
        self.done = 0  # Poses
        self.copied = 0  # By the child, without help
        self.asana: Optional[Asana] = None
        self.progress = 0.0  # Of the pose, 0 to 1
        self.matching = False
        self.good = [False, False]  # Each arm
        self.hands = np.array([[250.0, 560.0], [470.0, 560.0]])
        self.reach = 0.0  # 0 = a single ball, 1 = one around each hand
        self.live_arms = arm_directions(((30, 20), (30, 20)))

    # The story

    @property
    def story(self) -> float:
        return min(self.time / self.duration, 1.0)

    @property
    def depth(self) -> float:
        """0 = lagoon, 1 = night of the deep"""
        return ease(self.story, 0.06, 0.8)

    @property
    def night(self) -> float:
        return ease(self.depth, 0.6, 0.88)

    @property
    def finished(self) -> bool:
        return self.stage == WHALE and self.story >= 1

    @property
    def pose_visible(self) -> bool:
        return self.stage == POSE

    def _start(self, stage: int) -> None:
        self.stage, self.stage_time = stage, 0.0

    def update(
        self,
        dt: float,
        body: BodyPose,
        crouch: float = 0.0,
        hands: Sequence = (None, None),
        energy: float = 0.0,
        playing: bool = True,
        cheat: bool = False,
    ) -> List[Tuple[str, object]]:
        """Returns a list of (event, detail).

        Args:
            hands: relative to the shoulders, see BodyMotion
            cheat: the pose is always right (keyboard)
        """
        events: List[Tuple[str, object]] = []
        self.clock += dt
        self._follow(dt, body, hands)
        if playing:
            self.time += dt
            self.stage_time += dt
            self._tell(dt, body, crouch, cheat, events)
        self._swim(dt, energy)
        return events

    def _follow(self, dt: float, body: BodyPose, hands) -> None:
        """Live arms, smooth"""
        ratio = min(1.0, 7 * dt)
        reach = 0.0
        for side, hand in enumerate(hands):
            place = SCHOOL + ((side - 0.5) * 120, 0)
            if hand is not None:
                place = SCHOOL + (150 * hand[0], 40 + 210 * hand[1])
                reach += 0.5
            place = np.clip(place, (165, 230), (555, 800))
            self.hands[side] += (place - self.hands[side]) * 0.6 * ratio
        self.reach += (reach - self.reach) * 0.5 * ratio
        for side, arm in enumerate(body.arms):
            for part, vector in enumerate((arm.upper, arm.fore or arm.upper)):
                if vector is not None:
                    wanted = np.array([vector[0], vector[1]])
                    self.live_arms[side, part] += (
                        wanted - self.live_arms[side, part]
                    ) * ratio
        norms = np.linalg.norm(self.live_arms, axis=2, keepdims=True)
        self.live_arms /= np.maximum(norms, 0.05)

    def _tell(self, dt, body, crouch, cheat, events) -> None:
        stage, time = self.stage, self.stage_time
        if stage == FLOW and time > self.flow_duration:
            # There must be time for the whole shape before the dance
            minimum = GATHER + self.hold + self.life
            if self.time + minimum > DANCE_START * self.duration:
                self._dance(events)
            else:
                self._show(events)
        elif stage == POSE:
            self._look(dt, body, crouch, cheat, events)
        elif stage == ALIVE and time > self.life:
            self._start(AWAY)
            events.append((LEFT, self.asana.shape))
        elif stage == AWAY and time > 1.0:
            self._start(FLOW)
            self.flow_duration = 1.2 if self.long else 0.25
            self.paint = self.free_colors.copy()
        elif stage == DANCE and self.story > WHALE_START:
            self._start(WHALE)
            self._aim(self.figures["whale"])
            events.append((GIANT, None))

    def _show(self, events) -> None:
        self.asana = ASANAS[self.order[self.done % len(self.order)]]
        self.progress, self.good = 0.0, [False, False]
        self._start(POSE)
        self._stand(self.asana.crouch)
        events.append((SHOWN, self.asana.shape))

    def _dance(self, events) -> None:
        self._start(DANCE)
        self.asana = None
        self._stand(False)
        events.append((DANCING, None))

    def _stand(self, crouching: bool) -> None:
        self.body = self.bodies[int(crouching)]
        places, _ = self._place_body()
        self.target = assign(self.positions, places)
        part = self.body.part[self.target]
        self.paint = np.array([7, 2, 2])[part]  # White and gold

    def _aim(self, figure: Figure) -> None:
        self.target = assign(self.positions, figure.points + SHOW)
        self.paint = figure.colors[self.target]

    def _look(self, dt, body, crouch, cheat, events) -> None:
        asana, waiting = self.asana, self.stage_time - GATHER
        if waiting < 0:
            return
        tolerance = TOLERANCE + MORE_TOLERANCE * ease(waiting, 1.5, PATIENCE)
        if asana.crouch:
            good = [cheat or crouch > MIN_CROUCH] * 2
        else:
            good = [
                cheat or arm_matches(arm, side, asana.pose, tolerance)
                for side, arm in enumerate(body.arms)
            ]
        for side in range(2):
            if good[side] and not self.good[side]:
                events.append((GOOD_ARM, side))
        self.good = good
        self.matching = all(good)
        if self.matching:
            self.progress += dt / self.hold
        else:
            self.progress = max(0.0, self.progress - 0.5 * dt / self.hold)
        helped = waiting > PATIENCE
        if self.progress < 1 and not helped:
            return
        self.copied += not helped
        self.done += 1
        self.matching = False
        self._start(ALIVE)
        self._aim(self.figures[asana.shape])
        events.append((HELPED if helped else CHANGED, asana.shape))

    # The fishes

    def _place_body(self) -> Tuple[np.ndarray, np.ndarray]:
        """Places and directions, for each target"""
        body = self.body
        if self.asana is not None:
            arms = arm_directions(self.asana.pose.arms)
        else:
            arms = self.live_arms
        places, headings = body.points.copy(), body.headings.copy()
        for side in range(2):
            chosen = body.part == side + 1
            along, across = body.along[chosen], body.across[chosen]
            sign = 1 if side else -1
            shoulder = np.array([sign * 32.0, 6.0])
            upper, fore = arms[side]
            first = np.minimum(along, 1.0)[:, None] * 54 * upper
            second = np.maximum(along - 1.0, 0.0)[:, None] * 54 * fore
            direction = np.where((along < 1)[:, None], upper, fore)
            normal = np.stack([-direction[:, 1], direction[:, 0]], axis=1)
            hand = 1 + 0.35 * (along > 1.8)
            width = (13 * hand * across)[:, None]
            places[chosen] = shoulder + first + second + width * normal
            headings[chosen] = direction
        if self.asana is None:  # Dances
            sway = 7 * math.sin(4.2 * self.clock)
            places[:, 0] += sway * (places[:, 1] + 90) / 120
            places[:, 1] += 5 * abs(math.sin(4.2 * self.clock))
        return places * FIGURE_SCALE + SHOULDERS, headings

    @property
    def shape(self) -> Optional[str]:
        """What the fishes are making"""
        if self.stage == WHALE:
            return "whale"
        return self.asana.shape if self.stage in (ALIVE, AWAY) else None

    def find_eyes(self) -> List[Tuple[float, float, float]]:
        """x, y, size. They appear when the shape is ready"""
        if self.shape is None:
            return []
        size = ease(self.stage_time, 0.7, 1.2)
        if self.stage == AWAY:
            size = 1 - ease(self.stage_time, 0.3, 0.9)
        eyes = self.figures[self.shape].eyes
        if size <= 0 or not len(eyes):
            return []
        # The fishes are a bit late
        places = self._place_shape(self.shape, eyes[:, :2], 0.17)
        return [(x, y, size * s) for (x, y), s in zip(places.tolist(), eyes[:, 2])]

    def _place_shape(self, name: str, points: np.ndarray, late=0.0) -> np.ndarray:
        points = animate(name, points, self.clock - late)
        offset, size = np.zeros(2), 1.0
        if name == "whale":
            offset[0] = 22 * self.stage_time - 42
            size = 0.92
        elif self.stage == AWAY or self.stage_time > 0.6 * self.life:
            age = self.stage_time - 0.6 * self.life
            if self.stage == AWAY:
                age = self.stage_time + 0.4 * self.life
            ratio = (age / (0.4 * self.life + 1.0)) ** 2
            x, y, growth = WAYS[name]
            offset, size = ratio * np.array([x, y]), 1 + growth * ratio
        return points * size + offset + SHOW

    def _flow(self, dt: float, energy: float) -> np.ndarray:
        """Two balls of fishes turning around the hands, or a large one"""
        radius = (250 - 105 * self.reach) * (0.35 + 0.75 * self.orbits)
        speed = (1.25 + 1.6 * min(energy, 1.0)) * self.pace * 170 / (60 + radius)
        sign = np.where(self.team == 0, 1, -1)
        sign = np.where(self.reach > 0.5, sign, 1)
        self.angles = (self.angles + sign * speed * dt) % TURN
        center = SCHOOL * (1 - self.reach) + self.hands[self.team] * self.reach
        time = self.clock
        wave = 22 * np.sin(3 * self.angles + 1.3 * time + self.orbits * 5)
        x = np.cos(self.angles) * (radius + wave)
        y = np.sin(self.angles) * (radius + wave) * 0.62
        tilt = 0.35 * math.sin(0.5 * time)
        places = np.stack([x + tilt * y, y + tilt * x], axis=1) + center
        places += (26 * math.sin(0.9 * time), 20 * math.sin(1.3 * time))
        return places

    def _swim(self, dt: float, energy: float) -> None:
        stage = self.stage
        rest = None
        if stage == FLOW:
            places = self._flow(dt, energy)
            strength, limit = 3.0, 620.0
        elif stage in (POSE, DANCE):
            places, rest = self._place_body()
            places, rest = places[self.target], rest[self.target]
            strength, limit = (7.0 if stage == DANCE else 4.6), 1000.0
        else:
            figure = self.figures[self.shape]
            places = self._place_shape(self.shape, figure.points)
            places, rest = places[self.target], figure.headings[self.target]
            strength, limit = 5.0, 1000.0
        if rest is not None:  # Each fish trembles
            time = 5 * self.pace * self.clock
            tremble = 3.2 if self.matching else 5.0
            places = places + tremble * np.stack(
                [np.sin(time + 9 * self.angles), np.cos(1.3 * time + self.angles)], 1
            )
        wanted = strength * self.pace[:, None] * (places - self.positions)
        far = np.linalg.norm(wanted, axis=1, keepdims=True)
        wanted *= np.minimum(1.0, limit / np.maximum(far, 1.0))
        if rest is not None and stage not in (DANCE, AWAY):
            # A large whirl at the beginning
            swirl = 0.95 * max(0.0, 1 - self.stage_time / 0.8)
            c, s = math.cos(swirl), math.sin(swirl)
            wanted = wanted @ np.array([[c, s], [-s, c]])
        self.velocities += (wanted - self.velocities) * min(1.0, 7 * dt)
        self.positions += self.velocities * dt
        speed = np.linalg.norm(self.velocities, axis=1, keepdims=True)
        heading = self.velocities / np.maximum(speed, 1.0)
        if rest is not None:
            moving = np.clip((speed - 70) / 120, 0, 1)
            heading = heading * moving + rest * (1 - moving)
        self.headings += (heading - self.headings) * min(1.0, 9 * dt)
        self._shine(dt)

    def _shine(self, dt: float) -> None:
        change = self.rng.random(COUNT) < 3.5 * dt
        self.colors[change] = self.paint[change]
        wanted = np.zeros(COUNT)
        if self.stage == POSE:
            part = self.body.part[self.target]
            for side in range(2):
                wanted[part == side + 1] = self.good[side]
            if self.matching:  # From the feet to the head
                height = self.positions[:, 1]
                wanted[height > 850 - 750 * self.progress] = 1.0
        elif self.stage == ALIVE:
            wanted[:] = max(0.0, 1 - self.stage_time / 1.2)
        elif self.stage in (DANCE, WHALE):
            wanted[:] = 0.5
        self.glow += (wanted - self.glow) * min(1.0, 6 * dt)

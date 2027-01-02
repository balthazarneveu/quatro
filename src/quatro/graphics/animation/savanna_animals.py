"""The lion and the animals of the savanna, sculpted in 3D for every step of their moves.

Only used by script/create_savanna_sprites.py. 1 unit = 6 cm, the feet are at y = 0.
"""

import math
import random
from typing import Sequence, Tuple

import numpy as np

from quatro.graphics.sculptor import Sculpture, turn

COAT, BELLY, DARK_COAT = (232, 168, 84), (250, 218, 160), (196, 128, 62)
MANE = ((112, 54, 34), (168, 84, 40), (222, 134, 58), (246, 184, 96))
NOSE, MOUTH, TONGUE = (122, 66, 62), (126, 44, 48), (238, 138, 140)
EAR = (112, 66, 44)
DARK, EYE, IVORY = (58, 40, 44), (44, 28, 26), (250, 240, 216)
RUN, WALK, STAND, DRINK, LEAP = "run", "walk", "stand", "drink", "leap"

Vector = np.ndarray


def vector(*values) -> Vector:
    return np.array(values, dtype=float)


def smooth(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def find_knee(hip: Vector, foot: Vector, upper: float, lower: float, bend: float):
    """Joint of a leg made of two bones. bend: 1 = toward the front"""
    line = foot - hip
    distance = min(float(np.linalg.norm(line)), 0.995 * (upper + lower))
    line = line / (np.linalg.norm(line) + 1e-9)
    along = (upper**2 - lower**2 + distance**2) / (2 * distance)
    aside = math.sqrt(max(upper**2 - along**2, 0.0))
    front = vector(0, 0, bend) - line * line[2] * bend
    front /= np.linalg.norm(front) + 1e-9
    return hip + line * along + front * aside


def find_step(phase: float, reach: float, lift: float, stance: float):
    """Move of a foot: forward, up, and 0 to 1 in the air"""
    phase %= 1.0
    if phase < stance:
        return reach * (1 - 2 * phase / stance), 0.0, 0.0
    ratio = (phase - stance) / (1 - stance)
    return -reach + 2 * reach * smooth(ratio), lift * math.sin(math.pi * ratio), ratio


class Body:
    """Turns with the spine: gives the places of the joints"""

    def __init__(self, center: Vector, pitch: float, roll: float = 0.0):
        self.center, self.frame = center, turn(pitch, 0, roll)

    def __call__(self, x, y, z) -> Vector:
        return self.center + self.frame @ vector(x, y, z)


class Gait:
    """Feet and moves of the body for each gait"""

    # Phases of the left and right front feet, then of the back ones
    PHASES = {RUN: (0.0, 0.12, 0.5, 0.6), WALK: (0.0, 0.5, 0.75, 0.25)}

    def __init__(self, name: str, phase: float, size: float, strength: float = 1.0):
        """size: length of the legs"""
        self.name, self.phase, self.size = name, phase, size
        angle = 2 * math.pi * phase
        self.stretch = 0.0  # 1 = long body, -1 = the back feet are close to the front
        self.pitch = self.lift = 0.0
        if name == RUN:
            self.stretch = math.sin(angle + 1.4)
            self.pitch = 7 * strength * math.sin(angle - 0.4)
            self.lift = size * 0.1 * (0.5 - math.cos(2 * angle - 0.8))
        elif name == WALK:
            self.lift = size * 0.015 * math.cos(2 * angle)

    def foot(self, index: int) -> Tuple[float, float, float]:
        front = index < 2
        if self.name == RUN:
            reach = self.size * (0.72 if front else 0.8)
            lift = self.size * (0.42 if front else 0.34)
            return find_step(self.phase + self.PHASES[RUN][index], reach, lift, 0.3)
        if self.name == WALK:
            return find_step(
                self.phase + self.PHASES[WALK][index],
                0.34 * self.size,
                0.13 * self.size,
                0.62,
            )
        return (0.05 - 0.1 * (index % 2)) * self.size, 0.0, 0.0


# The lion


def _add_paw(shape: Sculpture, foot: Vector, air: float, color, scale=1.0) -> None:
    frame = turn(-55 * math.sin(math.pi * air))
    size = vector(1.9, 1.3, 2.4) * scale
    shape.blob(foot + (0, 1.2 * scale, 0.7 * scale), size, color, frame)
    for toe in (-1, 0, 1):
        place = foot + frame @ vector(1.05 * toe * scale, -0.2, 2.1 * scale)
        place = place + (0, 1.1 * scale, 0.5 * scale)
        shape.blob(place, 0.72 * scale, BELLY)


class LionPose:
    """Everything which changes between two pictures of the lion"""

    def __init__(
        self,
        gait: str = RUN,
        phase: float = 0.0,
        roar: float = 0.0,
        leap: float = 0.0,
        gaze: Tuple[float, float] = (0.0, 0.0),
        wind: float = 1.0,
        tail: float = 0.0,
    ):
        """
        Args:
            roar: -0.5 = breathes in, 0 = mouth closed, 1 = head up and mouth open
            leap: 0 = takes off, 1 = lands
            gaze: turn of the head, up and to the right, in degrees
            wind: strength of the wind in the mane
            tail: phase
        """
        self.gait, self.phase, self.roar, self.leap = gait, phase, roar, leap
        self.gaze, self.wind, self.tail = gaze, wind, tail


def create_lion(pose: LionPose) -> Sculpture:
    shape = Sculpture()
    gait = Gait(pose.gait, pose.phase, 13.0)
    lift, pitch, stretch = gait.lift, gait.pitch, gait.stretch
    feet = [gait.foot(index) for index in range(4)]
    if pose.gait == LEAP:
        way = pose.leap
        pitch = 24 * math.cos(math.pi * way)
        stretch = 1.0 - 1.3 * smooth((way - 0.5) / 0.5) * 0.7
        lift = 1.0
        front = (9.5 - 3 * smooth(way * 1.4) + 4.5 * smooth(way * 2 - 1),)
        front = (front[0], 7.5 * (1 - smooth(way * 1.5 - 0.5)) + 1.5)
        back = (-15 + 15 * smooth(way * 1.3 - 0.1), 1.0 + 5 * math.sin(math.pi * way))
        feet = [
            (front[0] + 1.6, front[1] + 1.0, 0.25),
            (front[0] - 1.2, front[1] - 0.6, 0.25),
            (back[0] - 1.0, back[1], 0.8 * (1 - way)),
            (back[0] + 1.6, back[1] + 0.8, 0.8 * (1 - way)),
        ]
    chest_up = 3.0 * max(pose.roar, 0.0) if pose.gait == STAND else 0.0
    body = Body(vector(0, 14.4 + lift + 0.4 * chest_up, 0), pitch + 2.2 * chest_up)
    arch = 1.3 * max(-stretch, 0.0) - 0.5 * max(stretch, 0.0)
    rump = body(0, 0.1, -9.6 - 1.2 * stretch)
    middle = body(0, arch, -1.0)
    chest = body(0, 0.5, 8.2 + 0.7 * stretch)
    _add_lion_legs(shape, body, feet, stretch, pose)
    # Trunk
    shape.limb(
        [rump + (0, -0.5, -1.6), rump, middle, chest, chest + (0, 0.6, 3.2)],
        [3.4, 4.9, 4.6, 5.5, 4.6],
        [COAT, COAT, COAT, COAT, DARK_COAT],
        flat=0.9,
    )
    low = [point + (0, -1.5, 0) for point in (rump, middle, chest)]
    shape.limb(low, [3.2, 3.5, 4.3], BELLY, flat=0.86)
    _add_lion_tail(shape, rump + (0, 2.2, -4.4), pose)
    # Neck and head
    up, side = pose.gaze
    raised = max(pose.roar, 0.0)
    breath = max(-pose.roar, 0.0)
    neck = vector(0, 5.6 + 2.0 * raised - 1.6 * breath, 6.6 - 1.2 * raised)
    if pose.gait != STAND:
        neck = vector(0, 4.4, 8.0)
    frame = turn(0.45 * (pitch if pose.gait != STAND else 0))
    nape = chest + (0, 2.2, 1.6)
    head = nape + frame @ turn(yaw=0.6 * side) @ neck
    shape.limb([chest + (0, 1, 0), nape, head], [5.2, 4.8, 3.6], MANE[1])
    tilt = up + 34 * raised - 12 * breath + 0.3 * pitch * (pose.gait != STAND)
    look = turn(tilt, side)
    _add_lion_head(shape, head, look, raised)
    _add_mane(shape, chest, nape, head, look, pose)
    return shape


def _add_lion_legs(shape, body, feet, stretch: float, pose: LionPose) -> None:
    for index, (forward, height, air) in enumerate(feet):
        side = 1 if index % 2 else -1
        front = index < 2
        bend = math.sin(math.pi * air)
        if front:
            top = body(side * 3.5, -0.5, 7.4 + 0.7 * stretch)
            foot = vector(side * 3.2, height, top[2] + 0.6 + forward)
            wrist = foot + (0, 2.6 - 0.6 * bend, -0.6 - 2.4 * bend)
            elbow = find_knee(top, wrist, 5.9, 5.9, -1)
            sizes = [3.5, 2.5, 1.75, 1.6]
            points = [top, elbow, wrist, foot + (0, 1.0, 0)]
        else:
            top = body(side * 2.9, -0.5, -8.2 - 1.2 * stretch)
            foot = vector(side * 3.9, height, top[2] - 0.4 + forward)
            heel = foot + (0, 4.6 - 1.0 * bend, -2.4 - 2.2 * bend)
            knee = find_knee(top, heel, 5.6, 5.8, 1)
            sizes = [3.9, 3.3, 1.8, 1.55]
            points = [top, knee, heel, foot + (0, 1.0, 0)]
        shape.limb(points, sizes, [COAT, COAT, COAT, BELLY], flat=0.86)
        _add_paw(shape, foot, air, COAT)


def _add_lion_tail(shape: Sculpture, root: Vector, pose: LionPose) -> None:
    wave = 2 * math.pi * pose.tail
    running = pose.gait != STAND
    points, width = [root], 13.0
    for step in range(1, 6):
        far = step / 5
        swing = math.sin(wave - 2.0 * far) * (1.2 + 4.4 * far)
        if running:
            place = (swing, 1.4 + 4.6 * far + math.cos(wave - 2 * far), -width * far)
        else:
            drop = -9 * math.sin(math.pi * 0.62 * far) + 7.5 * max(far - 0.5, 0)
            place = (swing * 1.3, drop, -2 - 7 * far)
        points.append(root + place)
    shape.limb(points, [1.3, 1.0, 0.85, 0.75, 0.7, 0.7], COAT)
    rng = random.Random(4)
    end, before = points[-1], points[-2]
    way = (end - before) / np.linalg.norm(end - before)
    for _ in range(14):
        side = vector(*(rng.gauss(0, 0.9) for _ in range(3)))
        tip = end + way * rng.uniform(3, 5) + side * 1.4 + (0, -0.5, 0)
        color = rng.choice(MANE[:3])
        points = [end - way * 0.6, end + way * 1.6 + side, tip]
        shape.limb(points, [0.6, 1.0, 0.15], color, steps=5)


def _add_lion_head(shape: Sculpture, head: Vector, look, roar: float) -> None:
    def put(x, y, z, radii, color, pitch=0.0, yaw=0.0, roll=0.0, shine=0.0):
        frame = look @ turn(pitch, yaw, roll)
        shape.blob(head + look @ vector(x, y, z), radii, color, frame, shine)

    put(0, 0.5, 0, (3.9, 3.7, 4.1), COAT)
    put(0, 1.3, 2.3, (2.5, 2.3, 2.4), COAT)  # Forehead
    put(0, 0.3, 4.3, (1.55, 1.45, 2.9), COAT, pitch=-12)  # Nose
    for side in (-1, 1):
        put(side * 2.2, -0.5, 2.0, (1.9, 1.9, 2.1), COAT)  # Cheeks
        put(side * 1.15, -0.95, 5.3, (1.55, 1.3, 1.85), BELLY)
        put(side * 1.85, 1.25, 3.4, (0.95, 0.85, 0.7), BELLY)
        closed = roar > 0.4
        size = (0.75, 0.2, 0.5) if closed else (0.62, 0.72, 0.5)
        put(side * 1.9, 1.3, 3.95, size, EYE, yaw=side * 28, shine=0.9)
        # Ears: dark behind, light inside
        put(side * 3.9, 4.5, -0.6, (2.1, 1.9, 0.9), COAT, 8, side * 20)
        put(side * 4.0, 5.0, -1.15, (1.05, 0.95, 0.5), EAR, 8, side * 20)
        put(side * 3.8, 4.6, 0.0, (1.4, 1.35, 0.6), BELLY, 8, side * 20)
    put(0, 0.35, 6.9, (1.0, 0.72, 0.6), NOSE, shine=0.5)
    # Jaw: opens around its back
    opening = 34 * roar
    jaw = look @ turn(-opening)
    hinge = head + look @ vector(0, -1.6, 1.6)
    if roar > 0.1:
        shape.blob(hinge + jaw @ vector(0, 0.35, 2.4), (1.5, 0.75, 2.5), MOUTH, jaw)
        shape.blob(hinge + jaw @ vector(0, 0.75, 2.9), (0.95, 0.5, 2.0), TONGUE, jaw)
        inside = look @ turn(-0.4 * opening)
        place = hinge + inside @ vector(0, 0.5, 1.6)
        shape.blob(place, (1.5, 1.5 * roar + 0.3, 2.2), MOUTH, inside)
    shape.blob(hinge + jaw @ vector(0, -0.5, 2.3), (1.6, 0.95, 2.6), BELLY, jaw)


def _add_mane(shape, chest, nape, head, look, pose: LionPose) -> None:
    """Locks around the face, on the neck and on the chest, flying in the wind"""
    rng = random.Random(12)
    wave = 2 * math.pi * pose.tail
    locks = []
    for ring, (along, count, size, length) in enumerate(
        (
            (1.0, 20, 4.0, 3.5),
            (0.72, 24, 4.7, 4.4),
            (0.35, 24, 5.1, 4.8),
            (0, 21, 5.2, 4.6),
        )
    ):
        center = nape + (head - nape) * along
        if ring == 3:
            center = chest + (0, 1.0, 1.0)
        for index in range(count):
            angle = 2 * math.pi * (index + 0.5 * (ring % 2)) / count
            angle += rng.uniform(-0.12, 0.12)
            around = vector(math.sin(angle), math.cos(angle), 0)
            # The head turns, the chest does not
            turned = look @ around
            around = around + (turned - around) * along
            axis = look @ vector(0, 0, 1) * along + vector(0, 0.2, 1) * (1 - along)
            locks.append((center, around, axis, size, length, angle, ring))
    rng.shuffle(locks)
    for center, around, axis, size, length, angle, ring in locks:
        length *= rng.uniform(0.8, 1.25)
        sway = math.sin(wave + 2.2 * angle + 0.9 * ring + rng.uniform(-0.5, 0.5))
        fall = vector(0, -1.0 - 0.6 * (1 - pose.wind), 0)
        back = -axis * (0.5 + 0.75 * pose.wind)
        root = center + around * (size - 1.9) + axis * 0.6
        first = root + around * 2.2 + back * 0.25 * length
        second = first + back * 0.45 * length + around * 0.16 * length
        second = second + fall * 0.14 * length + around * sway * 0.5
        side = np.cross(axis, around)
        tip = second + back * 0.4 * length + fall * 0.22 * length
        tip = tip + (around * 0.9 + side * 0.9) * sway * 1.1 * (0.5 + 0.5 * pose.wind)
        tone = min(max(rng.gauss(1.15 + 0.28 * ring * -1 + 0.5, 0.45), 0.0), 2.0)
        base = int(min(tone, 1.99))
        ratio = tone - base
        root_color = (
            np.array(MANE[base]) * (1 - ratio) + np.array(MANE[base + 1]) * ratio
        )
        tip_color = root_color * 0.62 + np.array(MANE[3]) * 0.38
        shape.limb(
            [root, first, second, tip],
            [1.3, 1.35, 0.95, 0.12],
            [root_color * 0.8, root_color, root_color, tip_color],
            steps=6,
        )


# The other animals


class Kind:
    """Shape of an animal on four legs"""

    def __init__(
        self,
        height: float,
        length: float,
        trunk: Sequence[float],
        legs: Sequence[float],
        neck: Tuple[float, float],
        necks: Sequence[float],
        colors: Sequence,
        hoof=DARK,
        strength: float = 1.0,
    ):
        """
        Args:
            height: of the joints of the legs
            length: between the front and the back legs
            trunk: radius of the back, of the belly and of the chest
            legs: radius at the hip, the knee, the ankle and the foot
            neck: up and forward
            necks: radius at the bottom and at the top
            colors: coat, belly, legs
            strength: of the moves of the body when it runs
        """
        self.height, self.length, self.trunk = height, length, trunk
        self.legs, self.neck, self.necks = legs, neck, necks
        self.coat, self.belly, self.leg = colors
        self.hoof, self.strength = hoof, strength


TAN, CREAM = (206, 136, 78), (250, 232, 200)
WHITE, BLACK = (250, 246, 240), (54, 46, 58)
GOLD, PATCH = (248, 214, 142), (186, 104, 52)
GRAY, LIGHT_GRAY = (150, 142, 152), (172, 162, 168)
IMPALA = Kind(
    14,
    14,
    (3.2, 3.3, 3.5),
    (2.6, 1.5, 0.75, 0.7),
    (8, 4.5),
    (2.2, 1.4),
    (TAN, CREAM, TAN),
)
ZEBRA = Kind(
    17,
    17,
    (5, 5.2, 5),
    (4, 2.5, 1.3, 1.25),
    (9.5, 7),
    (3.8, 2.5),
    (WHITE, WHITE, WHITE),
)
GIRAFFE = Kind(
    33,
    19,
    (6, 6.4, 7),
    (4.4, 2.8, 1.6, 1.5),
    (33, 11),
    (5, 2.4),
    (GOLD, CREAM, GOLD),
    (110, 76, 60),
    0.5,
)
ELEPHANT = Kind(
    22,
    20,
    (10, 11.5, 11),
    (6, 5, 4.2, 4.3),
    (6, 9),
    (8, 7),
    (GRAY, LIGHT_GRAY, GRAY),
    (120, 112, 122),
    0.3,
)
KINDS = {"impala": IMPALA, "zebra": ZEBRA, "giraffe": GIRAFFE, "elephant": ELEPHANT}


def stripes(period: float, ratio: float = 0.46, bend: float = 0.5, start=0.0):
    """Of the zebras, around the limbs"""

    def paint(along, angle):
        wave = along + bend * np.cos(2 * angle) + 0.5 * np.sin(3 * angle + along * 0.4)
        dark = np.abs((wave / period + start) % 1.0 - 0.5) * 2 < ratio
        return np.where(dark[:, None], np.array(BLACK, float), np.array(WHITE, float))

    return paint


def patches(size: float, seed: int, radius: float):
    """Of the giraffes: large cells with light lines between them"""
    rng = np.random.default_rng(seed)
    grid = rng.uniform(0.2, 0.8, (24, 24, 2))

    def paint(along, angle):
        u = along / size + 5
        v = np.abs(angle) * radius / size + 5
        nearest = np.full(len(u), 9.0)
        second = nearest.copy()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                column = np.floor(u).astype(int) + dx
                row = np.floor(v).astype(int) + dy
                place = grid[column % 24, row % 24]
                far = np.hypot(column + place[:, 0] - u, row + place[:, 1] - v)
                second = np.minimum(second, np.maximum(far, nearest))
                nearest = np.minimum(nearest, far)
        dark = second - nearest > 0.16
        return np.where(dark[:, None], np.array(PATCH, float), np.array(GOLD, float))

    return paint


def create_animal(name: str, gait: str = RUN, phase: float = 0.0, seed: int = 0):
    kind = KINDS[name]
    shape = Sculpture()
    moves = Gait(gait, phase, kind.height, kind.strength)
    stretch = moves.stretch * kind.strength
    drinking = gait == DRINK
    body = Body(vector(0, kind.height + moves.lift, 0), moves.pitch - 9 * drinking)
    half = kind.length / 2
    back, belly, front = kind.trunk
    slope = 3.5 if name == "giraffe" else 0.0  # Higher shoulders
    rump = body(0, 0, -half - 0.06 * kind.length * stretch)
    middle = body(0, 0.3 * slope + 0.25 * back, 0)
    chest = body(0, slope + 0.1 * back, half + 0.04 * kind.length * stretch)
    pattern = None
    if name == "zebra":
        pattern = stripes(3.1)
    elif name == "giraffe":
        pattern = patches(5.0, 3, 6.5)
    _add_legs(shape, kind, name, body, moves, stretch, slope)
    points = [rump + (0, -0.1 * back, -0.3 * back), rump, middle, chest]
    points.append(chest + (0, 0.1 * front, 0.45 * front))
    sizes = [0.7 * back, back, belly, front, 0.85 * front]
    shape.limb(points, sizes, kind.coat, flat=0.84, pattern=pattern)
    if name != "zebra":
        low = [point + (0, -0.26 * belly, 0) for point in (rump, middle, chest)]
        sizes = [0.7 * back, 0.82 * belly, 0.78 * front]
        shape.limb(low, sizes, kind.belly, flat=0.82)
    _add_tail(shape, name, rump + (0, 0.5 * back, -0.9 * back), phase, gait)
    # Neck and head
    up, forward = kind.neck
    sway = math.sin(2 * math.pi * phase + 0.8) * (gait == RUN)
    nape = chest + (0, 0.35 * front, 0.4 * front)
    bow = 0.06 * up * sway
    head = nape + vector(0, up - bow, forward + bow)
    if gait == RUN:  # The neck goes down a little
        head += vector(0, -0.1 * up, 0.14 * up)
    if drinking and name != "elephant":
        reach = math.hypot(up, forward)
        down = min(nape[1] - 3.2, 0.96 * reach)
        head = nape + vector(0, -down, math.sqrt(max(reach**2 - down**2, 9.0)))
    between = (nape + head) / 2 + vector(0, -0.02 * up, 0.05 * up)
    bottom, top = kind.necks
    neck = pattern
    if name == "zebra":
        neck = stripes(2.4, 0.5)
    elif name == "giraffe":
        neck = patches(4.2, 8, 3.6)
    points = [chest, nape, between, head]
    sizes = [0.9 * front, 1.1 * bottom, (bottom + top) / 2, top]
    shape.limb(points, sizes, kind.coat, flat=0.8, pattern=neck)
    HEADS[name](shape, kind, nape, head, phase, gait)
    return shape


def _add_legs(shape, kind, name, body, moves, stretch, slope) -> None:
    half = kind.length / 2
    hoof = kind.hoof
    for index in range(4):
        side = 1 if index % 2 else -1
        front = index < 2
        forward, lift, air = moves.foot(index)
        bend = math.sin(math.pi * air)
        apart = 0.56 * (kind.trunk[2] if front else kind.trunk[0])
        place = half + 0.04 * kind.length * stretch
        if not front:
            place = -half - 0.06 * kind.length * stretch
        top = body(side * apart, slope * front - 0.12 * kind.trunk[0], place)
        foot = vector(side * apart * 0.95, lift, top[2] + forward)
        size = kind.height
        ankle = foot + (0, 0.25 * size - 0.06 * size * bend, -0.16 * size * bend)
        if not front and name != "elephant":
            ankle = ankle + (0, 0.05 * size, -0.07 * size)
        bone = (0.42 if moves.name == RUN else 0.387) * size
        knee = find_knee(top, ankle, bone, bone, -1 if front else 1)
        sizes = np.array(kind.legs) * (0.85 if front else 1.0)
        points = [top, knee, ankle, foot + (0, sizes[3] * 0.8, 0)]
        colors = [kind.coat, kind.leg, kind.leg, kind.leg]
        pattern = None
        if name == "zebra":
            pattern = stripes(1.9, 0.44, 0.2)
        elif name == "giraffe":
            colors = [PATCH, GOLD, CREAM, CREAM]
        elif name == "impala":
            colors = [TAN, TAN, CREAM, CREAM]
        shape.limb(points, sizes, colors, flat=0.84, pattern=pattern)
        frame = turn(-50 * bend)
        width = sizes[3] * 1.12
        shape.blob(foot + (0, 0.5 * width, 0), (width, 0.8 * width, width), hoof, frame)


def _add_tail(shape, name, root, phase: float, gait: str) -> None:
    running = gait == RUN
    wave = math.sin(2 * math.pi * phase)
    length = {"impala": 4.5, "zebra": 9, "giraffe": 14, "elephant": 12}[name]
    back = 0.75 if running else 0.25
    middle = root + vector(0.1 * length * wave, -0.25 * length, -back * length * 0.6)
    end = root + vector(0.3 * length * wave, -0.75 * length, -back * length)
    size = {"impala": 1.0, "zebra": 0.9, "giraffe": 0.8, "elephant": 0.9}[name]
    color = {"impala": WHITE, "zebra": WHITE, "giraffe": GOLD, "elephant": GRAY}[name]
    shape.limb([root, middle, end], [size, 0.8 * size, 0.6 * size], color)
    if name != "impala":
        way = (end - middle) / np.linalg.norm(end - middle)
        tuft = [end, end + way * 2.2, end + way * 4.5]
        shape.limb(tuft, [0.7, 1.3, 0.2], BLACK)
    else:  # White rump
        shape.blob(root + (0, -1.6, 1.1), (2.1, 2.4, 1.3), WHITE)


def _head_frame(nape, head, gait: str, tilt: float) -> np.ndarray:
    if gait == DRINK:
        return turn(-62)
    return turn(tilt)


def _add_ears(shape, head, frame, places, size, color, inside) -> None:
    x, y, z = places
    for side in (-1, 1):
        center = head + frame @ vector(side * x, y, z)
        ear = frame @ turn(roll=side * 52)
        shape.blob(center, (0.5 * size, size, 0.3 * size), color, ear)
        center = center + frame @ vector(0, 0, 0.16 * size)
        shape.blob(center, (0.3 * size, 0.75 * size, 0.2 * size), inside, ear)


def _add_eyes(shape, head, frame, x, y, z, size) -> None:
    for side in (-1, 1):
        place = head + frame @ vector(side * x, y, z)
        shape.blob(place, size, EYE, frame @ turn(yaw=side * 60), 0.9)


def _add_impala_head(shape, kind, nape, head, phase, gait) -> None:
    frame = _head_frame(nape, head, gait, -24)
    points = [
        head + frame @ vector(0, y, z) for y, z in ((0.2, -0.6), (0, 2), (-0.5, 5))
    ]
    shape.limb(points, [1.9, 1.7, 0.95], [TAN, TAN, CREAM], flat=0.85)
    shape.blob(points[2] + frame @ vector(0, 0.2, 0.8), 0.5, DARK)
    _add_eyes(shape, head, frame, 1.25, 0.7, 1.6, 0.5)
    _add_ears(shape, head, frame, (2.2, 1.7, -0.7), 2.0, TAN, CREAM)
    for side in (-1, 1):  # Horns shaped like a lyre
        line = ((0.7, 1.4, 0), (1.9, 4.6, -1.8), (2.9, 7.6, -3), (1.9, 10.4, -2.4))
        points = [head + frame @ vector(side * x, y, z) for x, y, z in line]
        shape.limb(points, [0.6, 0.5, 0.4, 0.12], (84, 62, 62))


def _add_zebra_head(shape, kind, nape, head, phase, gait) -> None:
    frame = _head_frame(nape, head, gait, -28)
    line = ((0.2, -0.8), (0, 3.2), (-0.5, 6.4))
    points = [head + frame @ vector(0, y, z) for y, z in line]
    shape.limb(points, [2.8, 2.4, 1.6], WHITE, flat=0.8, pattern=stripes(1.5, 0.42))
    shape.blob(points[2] + frame @ vector(0, 0, 0.9), (1.4, 1.5, 1.5), BLACK, frame)
    _add_eyes(shape, head, frame, 1.9, 0.9, 2.0, 0.6)
    _add_ears(shape, head, frame, (1.7, 3.0, -0.9), 2.0, WHITE, BLACK)
    for step in range(11):  # Short mane
        place = nape + (head - nape) * (step / 10) ** 0.9
        way = (head - nape) / np.linalg.norm(head - nape)
        up = np.cross(way, vector(1, 0, 0))
        up = up if up[1] > 0 or up[2] < 0 else -up
        root = place + up * (3.0 - 0.9 * step / 10)
        color = BLACK if step % 2 else WHITE
        shape.limb([root, root + up * 2.0 + way * 0.5], [0.8, 0.5], color, flat=0.6)


def _add_giraffe_head(shape, kind, nape, head, phase, gait) -> None:
    frame = _head_frame(nape, head, gait, -22)
    line = ((0, -0.8), (0, 3.0), (-0.6, 6.8))
    points = [head + frame @ vector(0, y, z) for y, z in line]
    shape.limb(points, [2.8, 2.4, 1.6], [GOLD, GOLD, CREAM], flat=0.85)
    _add_eyes(shape, head, frame, 2.0, 0.9, 1.6, 0.65)
    _add_ears(shape, head, frame, (3.6, 1.3, -1.0), 2.4, GOLD, CREAM)
    for side in (-1, 1):
        line = ((1.1, 2.0, -0.4), (1.3, 5.0, -1.2))
        points = [head + frame @ vector(side * x, y, z) for x, y, z in line]
        shape.limb(points, [0.6, 0.5], GOLD)
        shape.blob(points[1], 0.85, DARK)
    line = [nape + (head - nape) * r + (0, 0.6, -3.9 + 1.9 * r) for r in (0, 0.5, 1)]
    shape.limb(line, [1.2, 1.1, 0.8], (150, 84, 48), flat=0.5)


def _add_elephant_head(shape, kind, nape, head, phase, gait) -> None:
    wave = 2 * math.pi * phase
    frame = turn(-6)

    def put(x, y, z):
        return head + frame @ vector(x, y, z)

    shape.blob(put(0, 0, 0), (7.2, 8.0, 7.2), GRAY, frame)
    for side in (-1, 1):
        shape.blob(put(side * 2.6, 4.2, 0.5), (4, 4, 4.4), GRAY, frame)
        flap = 26 + 16 * math.sin(wave + 0.5)
        ear = frame @ turn(yaw=side * flap)
        center = put(side * 5.8, 1.0, -1.2) + ear @ vector(side * 5.0, -1.5, 0)
        shape.blob(center, (6.6, 9.2, 1.0), GRAY, ear)
        center = center + ear @ vector(0, 0, 0.35)
        shape.blob(center, (5.4, 7.8, 0.9), (190, 158, 162), ear)
        line = ((3.3, -4.6, 5), (4.2, -8, 9), (4.0, -8.2, 13.5))
        points = [put(side * x, y, z) for x, y, z in line]
        shape.limb(points, [1.2, 0.95, 0.3], IVORY)
    _add_eyes(shape, head, frame, 5.6, 1.0, 4.4, 0.75)
    swing = 2.2 * math.sin(wave)
    line = [(0, -1, 5), (0, -7, 9.5), (swing * 0.5, -15, 9.5), (swing, -21, 11)]
    line.append((swing, -22, 14))
    if gait == STAND:  # The trunk goes up to say hello, and to splash water
        line = [(0, -1, 5), (0, -5, 11), (0, 0, 17), (0, 8, 18), (0, 13, 15)]
    points = [put(*place) for place in line]
    shape.limb(points, [4.2, 3.0, 2.2, 1.7, 1.5], GRAY)


HEADS = {
    "impala": _add_impala_head,
    "zebra": _add_zebra_head,
    "giraffe": _add_giraffe_head,
    "elephant": _add_elephant_head,
}


# Birds and small animals


PINK, DEEP_PINK, PALE = (255, 150, 160), (236, 92, 116), (255, 206, 206)


def create_flamingo(flying: bool, phase: float = 0.0, bowed: bool = False):
    shape = Sculpture()
    angle = 2 * math.pi * phase
    if not flying:
        shape.limb([(0, 16, -5), (0, 16, 0), (0, 17, 4)], [0.8, 3.4, 2.2], PINK, 0.8)
        shape.limb([(0, 16.5, -7), (0, 16.6, -2)], [0.5, 2.4], DEEP_PINK, 0.9)
        for side, foot in ((-1, 0.5), (1, -0.5)):
            line = [(side * 0.9, 14, 0), (side * 0.9, 7, -0.6), (side * 0.9, 0, foot)]
            shape.limb(line, [0.6, 0.45, 0.4], DEEP_PINK)
        neck = [(0, 17, 3.5), (0, 21, 7), (0, 26, 4.5), (0, 30, 5), (0, 31.5, 7.5)]
        if bowed:
            neck = [(0, 17, 3.5), (0, 20, 8), (0, 14, 11), (0, 6, 9), (0, 3, 10.5)]
        shape.limb(neck, [1.5, 1.05, 0.9, 0.95, 1.2], PINK)
        end = vector(*neck[-1])
        way = vector(0, -1, 0.3) if bowed else vector(0, -0.75, 1)
        beak = [end + (0, 0, 0.8), end + way * 1.6, end + way * 2.8]
        shape.limb(beak, [0.8, 0.7, 0.3], [PALE, WHITE, DARK])
        return shape
    lift = 1.0 * math.sin(angle + math.pi)
    shape.limb([(0, lift, -5), (0, lift, 0), (0, lift, 4)], [0.8, 2.4, 1.6], PINK)
    shape.limb([(0, lift, 3), (0, lift + 0.6, 9), (0, lift, 14)], [1.3, 0.7, 1.0], PINK)
    shape.limb([(0, lift, 14.5), (0, lift - 0.8, 17)], [0.8, 0.3], DARK)
    for side in (-1, 1):
        line = [(side * 0.5, lift, -4), (side * 0.5, lift - 0.4, -15)]
        shape.limb(line, [0.5, 0.35], DEEP_PINK)
        up = math.sin(angle)
        late = math.sin(angle - 0.9)
        wrist = vector(side * 7.5, lift + 5 * up + 0.8, 1.4)
        tip = vector(side * 15.5, lift + 5 * up + 7 * late, -1.5)
        root = vector(side * 1.4, lift + 0.8, 0.6)
        for back, size, tint in (
            (-2.0, 0.9, DARK),
            (-0.9, 1.3, DEEP_PINK),
            (0.4, 1.3, PINK),
        ):
            move = vector(0, -0.1, back * 1.2)
            line = [root + move, wrist + move, tip + move * 0.4]
            colors = [DEEP_PINK if tint is DARK else tint, tint, tint]
            shape.limb(line, [size, 0.8 * size, 0.3], colors, steps=6)
    return shape


def create_meerkat(alert: bool) -> Sculpture:
    """Standing on its back legs"""
    shape = Sculpture()
    fur, light = (206, 158, 104), (246, 222, 180)
    shape.limb([(0, 1.5, 0), (0, 5, 0.2), (0, 9, 0)], [1.9, 2.1, 1.4], fur)
    shape.limb([(0, 2.5, 0.9), (0, 5, 1.1), (0, 8, 0.7)], [1.2, 1.4, 0.9], light)
    shape.limb([(0, 1.5, -1.5), (0, 0.6, -4), (1, 1.4, -7)], [0.6, 0.5, 0.3], fur)
    look = turn(20 if alert else -4, 24 if alert else -28)
    head = vector(0, 11.2, 0.2)

    def put(x, y, z, radii, color, shine=0.0):
        shape.blob(head + look @ vector(x, y, z), radii, color, look, shine)

    put(0, 0, 0, (1.75, 1.6, 1.7), fur)
    put(0, -0.3, 1.6, (0.8, 0.7, 1.2), light)
    put(0, -0.1, 2.8, (0.35, 0.3, 0.3), DARK)
    for side in (-1, 1):
        put(side * 0.85, 0.3, 1.2, (0.55, 0.6, 0.45), (110, 74, 58))
        put(side * 0.9, 0.35, 1.5, (0.28, 0.32, 0.25), EYE, 0.9)
        put(side * 1.6, 0.7, -0.3, (0.5, 0.65, 0.3), (120, 82, 62))
        shape.limb([(side, 0.8, 0), (side, 0.4, 1.6)], [0.8, 0.6], fur)
        drop = [(side * 1.5, 7.8, 0.3), (side * 1.6, 5.8, 1.3), (side * 0.6, 5.2, 2)]
        shape.limb(drop, [0.6, 0.5, 0.45], fur)
    return shape

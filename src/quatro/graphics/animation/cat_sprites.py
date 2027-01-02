"""Cats seen from the side: run, jump, walk on a rope, sit. Posed like puppets, by code."""

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import List, Sequence, Tuple

import numpy as np
import pygame

from quatro.graphics.animation.unicorn_sprites import mix

Vector = pygame.Vector2
Point = Tuple[float, float]

SMOOTH = 3
SIZE = (250, 200)  # Of the images, for the mother
ORIGIN = (128, 158)  # Ground below the middle of the body
OUTLINE = (52, 38, 74)
RUN_FRAMES, JUMP_FRAMES, WALK_FRAMES, SIT_FRAMES, TAIL_FRAMES = 16, 14, 12, 7, 12
RUN_CYCLE, WALK_CYCLE = 132.0, 92.0  # Distance covered by the mother
RED, GOLD = (226, 62, 86), (255, 210, 90)


@dataclass(frozen=True)
class Coat:
    """Colors and proportions of a cat"""

    fur: Sequence[int]
    shade: Sequence[int]
    belly: Sequence[int]
    marks: Sequence[int]  # Tip of the tail, ears, stripes
    paws: Sequence[int]
    size: float = 1.0
    head: float = 1.0
    legs: float = 1.0
    striped: bool = False
    collar: Sequence[int] = RED


MOTHER = Coat(
    (255, 248, 238), (206, 196, 222), (255, 255, 255), (240, 190, 140), (255, 255, 255)
)
KITTENS = (
    Coat(
        (250, 172, 92),
        (206, 122, 88),
        (255, 236, 206),
        (222, 124, 62),
        (255, 244, 226),
        *(0.64, 1.42, 0.86),
        striped=True,
        collar=(70, 190, 210),
    ),
    Coat(
        (134, 142, 172),
        (94, 98, 136),
        (226, 230, 244),
        (92, 98, 134),
        (240, 242, 250),
        *(0.6, 1.45, 0.84),
        striped=True,
        collar=(255, 206, 84),
    ),
    Coat(
        (250, 228, 196),
        (204, 174, 176),
        (255, 246, 230),
        (136, 92, 92),
        (150, 106, 104),
        *(0.57, 1.48, 0.84),
        collar=(250, 120, 160),
    ),
)
COATS = (MOTHER, *KITTENS)


@dataclass
class Pose:
    """Positions relative to the ground below the body. x goes forward, y goes up"""

    hip: Point = (-33, 50)
    chest: Point = (31, 53)
    arch: float = 0.0  # Of the back
    head: Point = (26, 24)  # From the chest
    look: float = 0.0  # Angle of the head in degrees, up is positive
    # Back far, back near, front far, front near
    feet: List[Point] = field(
        default_factory=lambda: [(-40, 0), (-30, 0), (26, 0), (36, 0)]
    )
    tail: Tuple[Point, Point, Point] = ((-26, 6), (-46, 20), (-56, 44))  # From the hip
    sitting: float = 0.0


def blend(a: Pose, b: Pose, ratio: float) -> Pose:
    def between(p, q):
        if isinstance(p, (list, tuple)):
            return tuple(between(x, y) for x, y in zip(p, q))
        return p + (q - p) * ratio

    names = ("hip", "chest", "arch", "head", "look", "feet", "tail", "sitting")
    return Pose(*(between(getattr(a, name), getattr(b, name)) for name in names))


def _ease(ratio: float) -> float:
    return ratio * ratio * (3 - 2 * ratio)


# ---------------------------------------------------------------------- poses


def _step(phase: float, center: float, stride: float, lift: float, contact: float):
    """Position of a paw: on the ground, then in the air"""
    phase %= 1.0
    if phase < contact:
        return center + stride * (1 - 2 * phase / contact), 0.0
    ratio = (phase - contact) / (1 - contact)
    x = center - stride * math.cos(math.pi * ratio)
    return x, lift * math.sin(math.pi * ratio) ** 0.8


def run_pose(phase: float) -> Pose:
    """Bounding: the body gathers, then stretches"""
    turn = 2 * math.pi * phase
    stretch = math.cos(turn)
    bob = 3.5 * math.sin(2 * turn + 0.6)
    pitch = 5 * math.sin(turn + 0.5)
    front = [_step(phase - start, 37, 27, 19, 0.36) for start in (0.16, 0.06)]
    back = [_step(phase - start, -33, 29, 17, 0.36) for start in (0.56, 0.47)]
    wave = math.sin(turn - 0.9)
    return Pose(
        hip=(-31 - 6 * stretch, 49 + bob - pitch * 0.7),
        chest=(29 + 6 * stretch, 51 + bob + pitch * 0.7),
        arch=3.5 - 5.5 * stretch,
        head=(27 + 2 * stretch, 21 - pitch * 0.5),
        look=-4 + 3 * stretch,
        feet=back + front,
        tail=(
            (-26, 8 + 3 * wave),
            (-52, 12 + 9 * wave),
            (-76, 24 + 15 * math.sin(turn - 1.9)),
        ),
    )


STAND = Pose(tail=((-22, 12), (-36, 34), (-28, 62)))
JUMP_KEYS = (  # (moment, pose)
    (
        0.0,
        Pose(
            (-34, 36),
            (28, 54),
            2,
            (25, 26),
            12,
            [(-46, 0), (-36, 0), (44, 26), (54, 34)],
            ((-24, 2), (-48, 2), (-70, 12)),
        ),
    ),
    (
        0.2,
        Pose(
            (-36, 44),
            (34, 68),
            -5,
            (28, 22),
            14,
            [(-82, 8), (-76, 2), (66, 62), (76, 72)],
            ((-28, -4), (-54, -12), (-80, -10)),
        ),
    ),
    (
        0.5,
        Pose(
            (-36, 56),
            (36, 60),
            1,
            (28, 20),
            2,
            [(-72, 42), (-60, 34), (66, 40), (78, 48)],
            ((-28, 6), (-54, 10), (-80, 24)),
        ),
    ),
    (
        0.8,
        Pose(
            (-33, 64),
            (32, 50),
            4,
            (28, 17),
            -12,
            [(-52, 46), (-40, 38), (58, 10), (68, 16)],
            ((-22, 16), (-42, 36), (-58, 62)),
        ),
    ),
    (
        1.0,
        Pose(
            (-28, 56),
            (28, 40),
            7,
            (28, 19),
            -6,
            [(-34, 14), (-22, 8), (40, 0), (50, 0)],
            ((-20, 18), (-36, 42), (-44, 70)),
        ),
    ),
)


def jump_pose(ratio: float) -> Pose:
    for (start, first), (end, second) in zip(JUMP_KEYS, JUMP_KEYS[1:]):
        if ratio <= end:
            return blend(first, second, _ease((ratio - start) / (end - start)))
    return JUMP_KEYS[-1][1]


def walk_pose(phase: float) -> Pose:
    """One paw in front of the other one, the tail keeps the balance"""
    turn = 2 * math.pi * phase
    starts = ((-31, 0.5), (-31, 0.0), (33, 0.75), (33, 0.25))
    return Pose(
        hip=(-33, 47 + 1.5 * math.sin(2 * turn)),
        chest=(31, 49 + 1.5 * math.sin(2 * turn + 1.5)),
        arch=2,
        head=(27, 17 + math.sin(2 * turn)),
        look=-5,
        feet=[_step(phase - start, x, 21, 11, 0.62) for x, start in starts],
        tail=(
            (-15, 22),
            (-20 + 7 * math.sin(turn), 52),
            (-14 + 20 * math.sin(turn - 0.6), 82),
        ),
    )


def sit_pose(wave: float = 0.0) -> Pose:
    """Looking at the moon. wave: -1 to 1, of the tail which hangs over the roof"""
    return Pose(
        hip=(-17, 24),
        chest=(13, 54),
        arch=3,
        head=(8, 30),
        look=12,
        feet=[(4, 0), (10, 0), (20, 0), (27, 0)],
        tail=(
            (-26, -18),
            (-44 - 5 * wave, -26 + 3 * wave),
            (-60 - 12 * wave, -14 + 15 * wave),
        ),
        sitting=1.0,
    )


# -------------------------------------------------------------------- drawing


class CatPainter:
    def __init__(self, coat: Coat, zoom: float):
        self.coat = coat
        self.scale = coat.size * zoom * SMOOTH
        self.border = 2.1 * zoom * SMOOTH
        self.size = [round(side * self.scale) for side in SIZE]

    def put(self, point: Point) -> Vector:
        return Vector(ORIGIN[0] + point[0], ORIGIN[1] - point[1]) * self.scale

    def chain(self, points, radii, color, outlined=True) -> None:
        """Smooth shape going through the points, with a changing thickness"""
        path = np.array([(*point, radius) for point, radius in zip(points, radii)])
        path = create_smoothing(len(path)) @ path * self.scale
        left, top = self.put((0, 0))
        discs = [(Vector(left + x, top - y), r) for x, y, r in path.tolist()]
        if outlined:
            self.discs += discs
        for tint, grow in ((OUTLINE, self.border), (color, 0))[not outlined :]:
            for (start, r0), (end, r1) in zip(discs, discs[1:]):
                pygame.draw.circle(self.image, tint, start, r0 + grow)
                move = end - start
                if move.length() > 0.1:
                    across = move.normalize().rotate(90)
                    a, b = across * (r0 + grow), across * (r1 + grow)
                    sides = [start + a, end + b, end - b, start - a]
                    pygame.draw.polygon(self.image, tint, sides)
            pygame.draw.circle(self.image, tint, discs[-1][0], discs[-1][1] + grow)

    @property
    def box(self) -> pygame.Rect:
        """Around the last drawing"""
        margin = self.border + 1
        left = min(p.x - r for p, r in self.discs) - margin
        top = min(p.y - r for p, r in self.discs) - margin
        right = max(p.x + r for p, r in self.discs) + margin
        bottom = max(p.y + r for p, r in self.discs) + margin
        rect = pygame.Rect(left, top, right - left, bottom - top)
        return rect.clip(self.image.get_rect())

    def leg(self, pose: Pose, index: int) -> None:
        """Two bones, and the paw"""
        coat, back, far = self.coat, index < 2, index % 2 == 0
        root = pose.hip if back else pose.chest
        root = Vector(root) + ((-1, -2) if back else (1, -6))
        foot = Vector(pose.feet[index]) + (0, 4)
        if back:
            lean = 1 - 0.8 * pose.sitting
            ankle = foot + Vector(-9 * lean, 13 * lean)
        else:
            ankle = foot + Vector(-2, 9)
        length = (25 if back else 24) * (0.92 if coat.legs < 1 else 1)
        joint = _bend(root, ankle, length, 1 if back else -1)
        color = mix(coat.fur, coat.shade, 0.85) if far else coat.fur
        thick = (13.5, 8.2, 5.4, 5.0) if back else (9.5, 7.0, 5.2, 5.0)
        points = [root, joint, ankle, foot]
        self.chain(points, thick, color)
        paw = mix(coat.paws, coat.shade, 0.5) if far else coat.paws
        self.chain([foot, foot + Vector(5, -0.6)], (5.0, 4.4), paw)

    def draw(self, pose: Pose) -> pygame.Surface:
        coat = self.coat
        self.image = pygame.Surface(self.size, pygame.SRCALPHA)
        self.discs = [
            (self.put(Vector(pose.chest) + pose.head), 34 * self.coat.head * self.scale)
        ]
        hip, chest = Vector(pose.hip), Vector(pose.chest)
        if coat.legs < 1:  # Kittens have short legs
            low = Vector(0, (coat.legs - 1) * 50 * (1 - pose.sitting))
            hip, chest = hip + low, chest + low
            pose = replace(pose, hip=tuple(hip), chest=tuple(chest))
        self._draw_tail(pose, hip)
        self.leg(pose, 0)
        self.leg(pose, 2)
        middle = (hip + chest) / 2 + Vector(0, pose.arch + 1)
        if pose.sitting:
            middle += Vector(-3, 2) * pose.sitting
        body = [hip, middle, chest]
        radii = (17.5 + 3 * pose.sitting, 16.0, 17.5)
        head = chest + Vector(pose.head)
        neck = [chest + Vector(2, 4), head - Vector(3, 4)]
        self.chain(neck, (14, 12), coat.shade)
        self.chain(body, radii, coat.shade)
        up = Vector(0, 3)
        self.chain([p + up for p in body], [r - 3 for r in radii], coat.fur, False)
        self.chain(neck, (13, 11.5), coat.fur, False)
        self._draw_marks(pose, hip, middle, chest)
        self.leg(pose, 3)
        self.leg(pose, 1)
        # The thigh and the shoulder melt into the body
        self.chain([hip, hip + Vector(3, 2)], (13, 13), coat.fur, False)
        self.chain([chest + (-2, 0), chest + (1, -3)], (12, 9.5), coat.fur, False)
        collar = [head + Vector(-15, -9), head + Vector(-5, -17), head + Vector(5, -18)]
        self.chain(collar, (3.0, 3.2, 3.0), coat.collar, False)
        bell = self.put(head + Vector(5, -21))
        pygame.draw.circle(self.image, GOLD, bell, 3.6 * self.scale)
        self._draw_head(pose, head)
        return self.image

    def _draw_tail(self, pose: Pose, hip: Vector) -> None:
        coat = self.coat
        root = hip + Vector(-10, 7)
        points = [root] + [hip + Vector(point) for point in pose.tail]
        self.chain(points, (6.5, 6.0, 5.4, 4.2), coat.fur)
        self.chain(points[2:], (5.2, 4.0), coat.marks, False)

    def _draw_marks(self, pose, hip, middle, chest) -> None:
        coat = self.coat
        if coat.striped:
            for ratio in (0.1, 0.34, 0.58):
                spine = hip.lerp(chest, ratio) + Vector(0, 15 + pose.arch * 0.9)
                side = Vector(-2, -12)
                self.chain([spine, spine + side], (2.6, 1.2), coat.marks, False)
        elif coat is MOTHER:
            spot = hip.lerp(chest, 0.22) + Vector(0, 9 + 0.5 * pose.arch)
            self.chain([spot, spot + Vector(12, 2)], (7.5, 5), coat.marks, False)
        bib = [chest + Vector(8, 6), chest + Vector(7, -7)]
        self.chain(bib, (6.5, 6), coat.belly, False)

    def _draw_head(self, pose: Pose, center: Vector) -> None:
        coat, size = self.coat, self.coat.head

        def at(x: float, y: float) -> Vector:
            return center + Vector(x, y).rotate(pose.look) * size

        def polygon(points, color, outlined=False):
            points = [self.put(at(*point)) for point in points]
            if outlined:
                for start, end in zip(points, points[1:] + points[:1]):
                    width = round(2 * self.border)
                    pygame.draw.line(self.image, OUTLINE, start, end, width)
                    pygame.draw.circle(self.image, OUTLINE, start, self.border)
            pygame.draw.polygon(self.image, color, points)

        def oval(x, y, a, b, color, outlined=False):
            points = [
                (x + a * math.cos(k * math.pi / 16), y + b * math.sin(k * math.pi / 16))
                for k in range(32)
            ]
            polygon(points, color, outlined)

        far = mix(coat.fur, coat.shade, 0.7)
        polygon([(3, 10), (11, 27), (15, 8)], far, True)
        oval(0, 0, 17, 14.5, coat.fur, True)
        oval(10, -5, 9.5, 7.5, coat.belly, True)  # Muzzle
        oval(0, 0, 17, 14.5, coat.fur)
        oval(10, -5, 9.5, 7.5, coat.belly)
        ear = mix(coat.fur, coat.marks, 0.0 if coat.striped else 0.9)
        polygon([(-14, 6), (-9, 28), (4, 12)], ear, True)
        polygon([(-10, 9), (-8, 22), (0, 12)], (246, 168, 176))
        polygon([(-15, 2), (-10, 9), (2, 13), (8, 8), (-4, 0)], coat.fur)
        if coat.striped:
            for x in (-3, 3):
                polygon([(x - 1.4, 13.5), (x + 1.4, 13.5), (x + 1, 7.5)], coat.marks)
        polygon([(18, -1), (21, -3.4), (17.5, -4.6)], (236, 120, 134))  # Nose
        mouth = [self.put(at(*point)) for point in ((18, -5), (15, -8.4), (11.5, -7.4))]
        width = max(1, round(1.2 * self.scale))
        pygame.draw.lines(self.image, OUTLINE, False, mouth, width)
        oval(7.4, 2.2, 3.5, 4.5, (44, 36, 62))
        oval(8.5, 3.9, 1.3, 1.6, (255, 255, 255))
        oval(0.5, -5, 3.6, 2.2, mix(coat.fur, (250, 130, 140), 0.42))
        for k in (-1, 1):  # Whiskers
            start, end = self.put(at(8, -5)), self.put(at(-7, -6 + 4 * k))
            pygame.draw.line(self.image, mix(coat.shade, OUTLINE, 0.2), start, end, 2)


@lru_cache(maxsize=None)
def create_smoothing(count: int, steps: int = 4) -> np.ndarray:
    """Matrix adding points between `count` points, on a curve (Catmull-Rom)"""
    t = np.arange(steps)[:, None] / steps
    powers = np.concatenate([t**0, t, t**2, t**3], axis=1)
    matrix = [[0, 2, 0, 0], [-1, 0, 1, 0], [2, -5, 4, -1], [-1, 3, -3, 1]]
    weights = 0.5 * powers @ np.array(matrix)
    points = np.eye(count)
    first, last = 2 * points[0] - points[1], 2 * points[-1] - points[-2]
    around = np.vstack([first, points, last])
    parts = [weights @ around[k : k + 4] for k in range(count - 1)]
    return np.vstack(parts + [points[-1:]])


def _bend(root: Vector, end: Vector, length: float, side: int) -> Vector:
    """Joint between two bones of the same length. side: 1 = forward"""
    half = (end - root) / 2
    distance = half.length()
    if distance < 0.1 or distance >= length:
        return root + half
    across = Vector(-half.y, half.x).normalize() * side
    return root + half + across * math.sqrt(length**2 - distance**2) * 0.85


class CatSprites:
    """All the images of a cat. They are drawn with the paws at the given position"""

    def __init__(self, coat: Coat, zoom: float):
        self.coat = coat
        self.painter = CatPainter(coat, zoom)
        self.zoom = zoom
        self.run = self._create(run_pose(k / RUN_FRAMES) for k in range(RUN_FRAMES))
        self.jump = self._create(
            jump_pose(k / (JUMP_FRAMES - 1)) for k in range(JUMP_FRAMES)
        )
        self.walk = self._create(walk_pose(k / WALK_FRAMES) for k in range(WALK_FRAMES))
        self.sit = self._create(
            blend(STAND, sit_pose(), _ease((k + 1) / SIT_FRAMES))
            for k in range(SIT_FRAMES)
        )
        self.tail = self._create(
            sit_pose(math.sin(2 * math.pi * k / TAIL_FRAMES))
            for k in range(TAIL_FRAMES)
        )

    def _create(self, poses) -> List[tuple]:
        """Images and their offset from the paws"""
        frames = []
        for pose in poses:
            image = self.painter.draw(pose)
            box = self.painter.box
            # On a multiple of the smoothing, to be sharp
            left, top = box.left // SMOOTH * SMOOTH, box.top // SMOOTH * SMOOTH
            width, height = ((side // SMOOTH + 2) * SMOOTH for side in box.size)
            part = pygame.Surface((width, height), pygame.SRCALPHA)
            part.blit(image, (-left, -top))
            size = width // SMOOTH, height // SMOOTH
            part = pygame.transform.smoothscale(part, size).convert_alpha()
            part.set_alpha(255, pygame.RLEACCEL)
            origin = Vector(ORIGIN) * self.painter.scale
            frames.append(
                (part, ((left - origin.x) / SMOOTH, (top - origin.y) / SMOOTH))
            )
        return frames

    @staticmethod
    def draw(screen: pygame.Surface, frame: tuple, x: float, y: float) -> None:
        image, (left, top) = frame
        screen.blit(image, (round(x + left), round(y + top)))

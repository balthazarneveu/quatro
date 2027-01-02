"""Images of the elephant, its friends and the plains at the foot of Kilimanjaro."""

import math
import random
from typing import List, Sequence, Tuple

import numpy as np
import pygame

from quatro.graphics.animation.dolphin_sprites import (
    WideSky,
    draw_shape,
    gradient,
    to_surface,
)
from quatro.graphics.animation.race_sprites import WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.land_painter import create_noise

Color = Sequence[int]
INK = (66, 54, 88)
SKIN, SHADE, LIGHT = (150, 160, 190), (120, 128, 164), (186, 196, 218)
BABY_SKIN, BABY_SHADE = (172, 180, 208), (142, 150, 186)
PINK, CHEEK = (240, 176, 184), (244, 166, 172)
IVORY = (255, 246, 222)
NORMAL, HAPPY, OPEN = range(3)  # Faces
HEAD_SIZE, EAR_SIZE, BODY_SIZE = (360, 360), (310, 380), (470, 620)
EAR_ROOT = (24, 130)  # In its image
BABY_SIZE, FRIENDS_SIZE = (270, 300), (240, 320)
EVENING_TINT = (255, 158, 120)
DAY_SKY = ((70, 158, 226), (138, 200, 238), (226, 234, 226), (255, 232, 190))
RED_SKY = ((66, 32, 92), (168, 48, 88), (244, 104, 62), (255, 196, 92))


def _flip(points: Sequence, side: int) -> List[tuple]:
    return [(side * x, y) for x, y in points]


def _eye(canvas, x: float, y: float, size: float, face: int, side: int = 0) -> None:
    if face == HAPPY:
        arc = [(x - size * 0.6, y + 4), (x, y - size * 0.45), (x + size * 0.6, y + 4)]
        stroke(canvas, smooth_curve(arc, 8), INK, 1.5)
        return
    canvas.ellipse(x, y, size, 1.2 * size, WHITE)
    canvas.ellipse(x - side * 2, y + 2, 0.74 * size, 0.92 * size, INK, outlined=False)
    light = x - 0.14 * size, y - 0.22 * size
    canvas.ellipse(*light, 0.3 * size, 0.34 * size, WHITE, outlined=False)
    canvas.ellipse(x + 3, y + 0.3 * size, 5, 5, (150, 130, 190), outlined=False)


# The large elephant


def create_body(step: float) -> pygame.Surface:
    """Seen from the front. step: -1 to 1, one foot then the other one is lifted"""
    width, height = BODY_SIZE
    canvas = create_soft_canvas(width, height, SKIN, outline=INK, border=5)
    ground = height / 2 - 14
    for side in (-1, 1):  # Hind legs
        canvas.box(side * 82, ground - 110, 92, 200, SHADE, 34)
        canvas.box(side * 82, ground - 110, 80, 190, mix(SHADE, INK, 0.16), 30, False)
    canvas.ellipse(0, -30, 400, 470, SKIN)
    canvas.ellipse(0, 60, 320, 260, mix(SKIN, SHADE, 0.55), outlined=False)
    canvas.ellipse(0, -130, 330, 190, mix(SKIN, LIGHT, 0.4), outlined=False)
    for side in (-1, 1):
        lift = 44 * max(0.0, side * step)
        x = side * 118
        leg = [(x - 52, 20), (x - 56, ground - 70 - lift), (x - 62, ground - lift)]
        leg += [(x + 62, ground - lift), (x + 56, ground - 70 - lift), (x + 52, 20)]
        draw_shape(canvas, leg, SKIN)
        canvas.ellipse(x, 22, 104, 90, SKIN, outlined=False)
        shade = [(x + 20, 30), (x + 54, 30), (x + 58, ground - lift)]
        canvas.polygon(shade + [(x + 26, ground - lift)], SHADE, outlined=False)
        for toe in (-38, -13, 13, 38):
            canvas.ellipse(x + toe, ground - 8 - lift, 21, 19, IVORY)
        for row in range(3):  # Folds of the knee
            y = ground - 130 + 20 * row - lift
            canvas.line((x - 26, y), (x + 8, y + 4), SHADE, 4)
    return canvas.get()


def create_ear() -> pygame.Surface:
    """The right one on the screen, wide open. Its root is on the left"""
    width, height = EAR_SIZE
    canvas = create_soft_canvas(width, height, SKIN, outline=INK, border=5)
    left = EAR_ROOT[0] - width / 2
    shape = [(left, -96), (left + 70, -164), (30, -176), (112, -132), (141, -44)]
    shape += [(124, 56), (82, 140), (38, 174), (14, 128), (-44, 92), (left, 64)]
    points = smooth_curve(shape, 8, closed=True)
    draw_shape(canvas, points, SKIN)
    center = pygame.Vector2(-10, -14)
    inner = [center + (pygame.Vector2(p) - center) * 0.8 for p in points]
    canvas.polygon(inner, mix(PINK, SKIN, 0.25), outlined=False)
    inner = [center + (pygame.Vector2(p) - center) * 0.66 for p in points]
    canvas.polygon(inner, PINK, outlined=False)
    vein = mix(PINK, SHADE, 0.35)
    for end in ((70, -100), (96, -20), (66, 76)):
        line = [(left + 46, -20), (-20, 0.35 * end[1] - 8), end]
        for start, stop in zip(*(lambda c: (c, c[1:]))(smooth_curve(line, 8))):
            canvas.line(start, stop, vein, 4)
    return canvas.get()


def create_ears() -> List[pygame.Surface]:
    """From almost closed to wide open. The root does not move in a wider image"""
    ear = create_ear()
    images = []
    for index in range(NUM_EARS):
        opened = index / (NUM_EARS - 1)
        size = round(EAR_SIZE[0] * (0.56 + 0.44 * opened)), EAR_SIZE[1]
        image = pygame.transform.smoothscale(ear, size)
        images.append(image)
    return images


NUM_EARS = 7


def create_head(face: int) -> pygame.Surface:
    """The trunk is drawn by the game: its root is under the eyes"""
    canvas = create_soft_canvas(*HEAD_SIZE, SKIN, outline=INK, border=5)
    for side in (-1, 1):  # Tusks
        tusk = [(side * 62, 82), (side * 74, 128), (side * 98, 158), (side * 122, 164)]
        points = smooth_curve(tusk, 8)
        for grow, color in ((5, INK), (0, IVORY)):
            for index, (x, y) in enumerate(points):
                size = 34 - 20 * index / len(points) + 2 * grow
                canvas.ellipse(x, y, size, size, color, outlined=False)
    shape = [(0, -158), (62, -150), (112, -96), (124, -20), (108, 46), (74, 104)]
    shape += [(0, 124)]
    shape = shape + [(-x, y) for x, y in reversed(shape[1:-1])]
    draw_shape(canvas, smooth_curve(shape, 8, closed=True), SKIN)
    for side in (-1, 1):  # Two bumps on the forehead
        canvas.ellipse(side * 42, -104, 84, 74, mix(SKIN, LIGHT, 0.55), outlined=False)
    canvas.ellipse(0, 46, 150, 130, mix(SKIN, SHADE, 0.35), outlined=False)
    for side in (-1, 1):
        _eye(canvas, side * 74, -16, 38, face, side)
        canvas.ellipse(side * 84, 34, 42, 26, CHEEK, outlined=False)
        if face != HAPPY:
            lash = [(side * 92, -34), (side * 104, -42)]
            stroke(canvas, lash, INK, 1)
        brow = [(side * 54, -58), (side * 74, -66), (side * 94, -56)]
        for start, end in zip(brow, brow[1:]):
            canvas.line(start, end, SHADE, 6)
    for x, top in ((-16, -176), (0, -179), (15, -175)):  # Hair
        stroke(canvas, [(0.5 * x, -156), (x, top)], INK, 1)
    return canvas.get()


def create_crown(colors: Sequence[Color]) -> pygame.Surface:
    canvas = create_soft_canvas(300, 110, colors[0], outline=INK, border=3)
    for index in range(11):
        angle = math.pi * (0.08 + 0.84 * index / 10)
        x, y = -118 * math.cos(angle), 34 - 58 * math.sin(angle)
        if index % 2:
            leaf = [(x - 18, y + 4), (x, y - 20), (x + 18, y + 4), (x, y + 14)]
            canvas.polygon(leaf, (104, 176, 92))
    for index in range(7):
        angle = math.pi * (0.06 + 0.88 * index / 6)
        x, y = -118 * math.cos(angle), 34 - 58 * math.sin(angle)
        draw_flower(canvas, x, y, 17, colors[index % len(colors)])
    return canvas.get()


def draw_flower(canvas, x, y, radius: float, color: Color) -> None:
    for grow, tint in ((3, canvas.outline), (0, color)):
        for index in range(5):
            petal = pygame.Vector2(0, -0.62 * radius).rotate(72 * index)
            size = 0.95 * radius + 2 * grow
            canvas.ellipse(x + petal.x, y + petal.y, size, size, tint, outlined=False)
    canvas.ellipse(x, y, 0.66 * radius, 0.66 * radius, (255, 230, 120), outlined=False)


# Friends


def create_baby(face: int) -> pygame.Surface:
    canvas = create_soft_canvas(*BABY_SIZE, BABY_SKIN, outline=INK, border=4)
    for side in (-1, 1):
        canvas.box(side * 36, 116, 52, 50, BABY_SKIN, 18)
        for toe in (-13, 0, 13):
            canvas.ellipse(side * 36 + toe, 134, 11, 10, IVORY, outlined=False)
    canvas.ellipse(0, 72, 150, 124, BABY_SKIN)
    canvas.ellipse(0, 90, 96, 76, mix(BABY_SKIN, BABY_SHADE, 0.5), outlined=False)
    for side in (-1, 1):
        ear = [(40, -70), (88, -104), (126, -66), (118, 0), (82, 32), (44, 0)]
        points = smooth_curve(_flip(ear, side), 8, closed=True)
        draw_shape(canvas, points, BABY_SKIN)
        center = pygame.Vector2(side * 76, -38)
        points = [center + (pygame.Vector2(p) - center) * 0.66 for p in points]
        canvas.polygon(points, PINK, outlined=False)
    canvas.ellipse(0, -44, 150, 148, BABY_SKIN)
    canvas.ellipse(0, -84, 96, 44, mix(BABY_SKIN, WHITE, 0.3), outlined=False)
    if face == OPEN:  # Under the trunk, which is lifted
        canvas.ellipse(-4, 14, 50, 44, (150, 62, 88))
        canvas.ellipse(-4, 24, 32, 20, (242, 128, 142), outlined=False)
    trunk = [(0, -24), (4, 10), (24, 24), (42, 8)]
    if face == OPEN:
        trunk = [(0, -26), (20, -18), (46, -28), (52, -62)]
    elif face == HAPPY:
        trunk = [(0, -24), (-2, 12), (-26, 22), (-44, -4)]
    points = smooth_curve(trunk, 10)
    for grow, color in ((4, INK), (0, BABY_SKIN)):
        for index, (x, y) in enumerate(points):
            size = 42 - 18 * index / len(points) + 2 * grow
            canvas.ellipse(x, y, size, size, color, outlined=False)
    canvas.ellipse(0, -32, 44, 26, BABY_SKIN, outlined=False)
    for index in (10, 16, 22):
        (x, y), (dx, dy) = points[index], points[index + 1]
        across = pygame.Vector2(dy - y, x - dx)
        if across.length():
            across.scale_to_length(10)
            canvas.line((x - across.x, y - across.y), (x, y), BABY_SHADE, 3)
    canvas.ellipse(*points[-1], 12, 9, CHEEK, outlined=False)
    for side in (-1, 1):
        _eye(canvas, side * 44, -42, 28, face, side)
        canvas.ellipse(side * 52, -12, 28, 18, CHEEK, outlined=False)
    for x in (-10, 0, 10):
        stroke(canvas, [(0.5 * x, -116), (1.4 * x, -134)], INK, 1)
    return canvas.get()


def create_friends(face: int) -> pygame.Surface:
    """A warthog, with a meerkat on its head"""
    canvas = create_soft_canvas(*FRIENDS_SIZE, INK, outline=INK, border=4)
    brown, dark, mane = (186, 128, 106), (150, 96, 88), (110, 66, 72)
    for side in (-1, 1):
        canvas.box(side * 34, 130, 32, 46, dark, 10)
        canvas.box(side * 34, 148, 34, 12, INK, 5, False)
    canvas.ellipse(0, 92, 150, 104, brown)
    for side in (-1, 1):
        ear = _flip([(36, 8), (82, -26), (74, 24)], side)
        canvas.polygon(ear, dark)
    canvas.ellipse(0, 44, 130, 112, brown)
    hair = [(-28, -4), (-36, -26), (-14, -14), (0, -34), (12, -14), (34, -28), (28, -2)]
    canvas.polygon(hair, mane)
    if face == OPEN:
        canvas.ellipse(0, 96, 62, 42, (140, 54, 74))
        canvas.ellipse(0, 106, 40, 18, (240, 126, 136), outlined=False)
    canvas.ellipse(0, 70, 92, 50, mix(brown, WHITE, 0.25))
    for side in (-1, 1):
        canvas.ellipse(side * 16, 68, 13, 17, dark, outlined=False)
        tusk = [(side * 42, 86), (side * 62, 80), (side * 66, 60)]
        stroke(canvas, smooth_curve(tusk, 6), IVORY, 9)
        _eye(canvas, side * 30, 26, 22, face, side)
    _meerkat(canvas, 0, -72, face)
    return canvas.get()


def _meerkat(canvas, x: float, y: float, face: int) -> None:
    """Standing, seen from the front"""
    fur, belly, mask = (224, 176, 120), (255, 232, 192), (122, 82, 74)
    canvas.ellipse(x, y + 32, 50, 84, fur)
    canvas.ellipse(x, y + 36, 30, 60, belly, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(x + side * 30, y - 34, 18, 18, mask)
    canvas.ellipse(x, y - 34, 62, 56, fur)
    for side in (-1, 1):
        canvas.ellipse(x + side * 14, y - 36, 22, 26, mask, outlined=False)
        if face == HAPPY:
            arc = [(-6, 2), (0, -5), (6, 2)]
            arc = [(x + side * 14 + a, y - 36 + b) for a, b in arc]
            for start, end in zip(arc, arc[1:]):
                canvas.line(start, end, WHITE, 3)
        else:
            canvas.ellipse(x + side * 13, y - 36, 11, 13, WHITE, outlined=False)
            canvas.ellipse(x + side * 12, y - 35, 7, 9, INK, outlined=False)
    canvas.ellipse(x, y - 20, 24, 17, belly, outlined=False)
    canvas.ellipse(x, y - 24, 11, 8, INK, outlined=False)
    lift = -26 if face != NORMAL else 8
    for side in (-1, 1):
        arm = [(x + side * 20, y + 12), (x + side * 34, y + lift)]
        stroke(canvas, arm, fur, 9)


def create_meerkat(phase: float) -> pygame.Surface:
    """Running to the left, upright and in a hurry. phase: 0 to 1"""
    canvas = create_soft_canvas(130, 150, INK, outline=INK, border=3)
    fur, belly, mask = (224, 176, 120), (255, 232, 192), (122, 82, 74)
    swing = math.sin(2 * math.pi * phase)
    tail = smooth_curve([(16, 36), (40, 30), (50, 4 + 8 * swing)], 8)
    stroke(canvas, tail, fur, 7)
    for side in (-1, 1):
        foot = -2 + side * 22 * swing, 64 - 8 * max(0.0, side * swing)
        stroke(canvas, [(2, 38), foot, (foot[0] - 9, foot[1])], mask, 8)
    canvas.ellipse(2, 14, 40, 66, fur, angle=-8)
    canvas.ellipse(-8, 18, 22, 46, belly, angle=-8, outlined=False)
    canvas.ellipse(-4, -34, 50, 46, fur)
    canvas.ellipse(-28, -28, 28, 20, fur)
    canvas.ellipse(-28, -24, 22, 12, belly, outlined=False)
    canvas.ellipse(-40, -32, 10, 9, INK, outlined=False)
    canvas.ellipse(-16, -38, 20, 20, mask, outlined=False)
    canvas.ellipse(-18, -39, 11, 12, WHITE, outlined=False)
    canvas.ellipse(-20, -38, 7, 8, INK, outlined=False)
    canvas.ellipse(14, -44, 15, 16, mask)
    stroke(canvas, [(-6, 4), (-24, 12 - 10 * swing)], fur, 8)
    return canvas.get()


def create_giraffe(kiss: bool) -> pygame.Surface:
    """Long neck coming from the right, the head looks to the left. Nose at (60, 150)"""
    canvas = create_soft_canvas(420, 760, INK, outline=INK, border=5)
    fur, spot, muzzle = (250, 206, 122), (202, 128, 76), (255, 236, 200)
    neck = [(6, -240), (70, -90), (130, 130), (300, 370)]
    points = smooth_curve(neck, 20)
    for grow, color in ((5, INK), (0, fur)):
        for index, (x, y) in enumerate(points):
            size = 92 + 74 * index / len(points) + 2 * grow
            canvas.ellipse(x, y, size, size, color, outlined=False)
    rng = random.Random(3)
    for index in range(4, len(points), 5):
        x, y = points[index]
        for shift in (-24, 22):
            size = rng.uniform(24, 36)
            place = x + shift + rng.uniform(-6, 6), y + rng.uniform(-10, 10)
            canvas.ellipse(*place, size, 1.2 * size, spot, rng.uniform(0, 90), False)
    for index, (x, y) in enumerate(points[2:46:4]):  # Mane
        canvas.ellipse(x + 48 + 0.9 * index, y - 6, 20, 34, (168, 92, 70), 20, False)
    for x in (4, 44):  # Horns
        stroke(canvas, [(x - 4, -290), (x + 4, -334)], fur, 11)
        canvas.ellipse(x + 4, -340, 25, 25, (122, 76, 76))
    canvas.polygon([(56, -286), (112, -318), (92, -262)], fur)
    canvas.polygon([(66, -284), (98, -302), (88, -272)], PINK, outlined=False)
    canvas.ellipse(6, -256, 124, 112, fur)
    canvas.ellipse(-72, -232, 130, 78, fur)
    canvas.ellipse(-44, -242, 90, 62, fur, outlined=False)
    canvas.ellipse(-108, -226, 78, 66, muzzle)
    canvas.ellipse(-126, -240, 11, 8, spot, outlined=False)
    smile = [(-136, -208), (-112, -200), (-84, -210)]
    for start, end in zip(smile, smile[1:]):
        canvas.line(start, end, INK, 4)
    canvas.ellipse(34, -228, 34, 26, spot, 20, False)
    canvas.ellipse(-44, -210, 32, 18, CHEEK, outlined=False)
    _eye(canvas, -14, -264, 34, HAPPY if kiss else NORMAL, 1)
    for index in range(3):
        angle = [(4 + 6 * index, -284 + 5 * index), (12 + 8 * index, -296 + 6 * index)]
        canvas.line(*angle, INK, 3)
    return canvas.get()


def create_herd(raised: bool, color: Color, young: bool = False) -> pygame.Surface:
    """Silhouette seen from the side, looking to the left"""
    canvas = create_soft_canvas(330, 260, color, border=0)
    light = mix(color, (255, 150, 90), 0.35)
    for x in (-34, 8, 62, 98):
        canvas.box(x, 74, 34, 104, color, 10)
    canvas.ellipse(36, 4, 190, 128, color)
    canvas.ellipse(80, 20, 110, 110, color)
    canvas.ellipse(-66, -20 if not raised else -34, 102, 100, color)
    stroke(canvas, [(126, 0), (142, 34), (138, 58)], color, 6)
    y = -20 if not raised else -34
    ear = [(-70, y - 36), (-34, y - 40), (-10, y - 6), (-26, y + 38), (-54, y + 30)]
    canvas.polygon(smooth_curve(ear, 6, closed=True), light)
    trunk = [(-98, y + 8), (-122, y + 50), (-118, y + 92), (-134, y + 108)]
    if raised:
        trunk = [(-98, y + 8), (-134, y + 14), (-148, y - 30), (-132, y - 76)]
    points = smooth_curve(trunk, 10)
    for index, (x, y_now) in enumerate(points):
        size = 46 - 30 * index / len(points)
        canvas.ellipse(x, y_now, size, size, color, outlined=False)
    if not young:
        stroke(canvas, [(-104, y + 36), (-132, y + 40)], mix(color, IVORY, 0.6), 7)
    return canvas.get()


# Things


def create_fruit() -> pygame.Surface:
    canvas = create_soft_canvas(84, 96, INK, outline=INK, border=4)
    canvas.line((0, -24), (4, -42), (120, 80, 70), 6)
    leaf = [(4, -36), (20, -46), (36, -36), (20, -26)]
    canvas.polygon(leaf, (112, 184, 92))
    canvas.ellipse(0, 8, 62, 68, (255, 150, 66))
    canvas.ellipse(8, 18, 42, 44, (244, 110, 70), outlined=False)
    canvas.ellipse(-4, 6, 48, 52, (255, 164, 76), outlined=False)
    canvas.ellipse(-13, -6, 16, 20, (255, 226, 160), 20, False)
    return canvas.get()


def create_log() -> pygame.Surface:
    canvas = create_soft_canvas(570, 150, INK, outline=INK, border=5)
    bark, dark, light = (158, 108, 84), (120, 78, 74), (196, 146, 106)
    for start, end in (((90, -20), (136, -66)), ((-120, 20), (-158, 58))):
        stroke(canvas, [start, end], bark, 24)
    canvas.box(0, 6, 530, 82, bark, 38)
    canvas.box(0, 28, 500, 32, dark, 16, False)
    for x, y, length in ((-170, -16, 130), (-20, -20, 90), (110, -8, 120), (0, 8, 150)):
        canvas.line((x, y), (x + length, y + 3), light, 5)
    canvas.ellipse(-236, 6, 56, 84, light)
    for size in (0.7, 0.4):
        canvas.ellipse(-236, 6, 56 * size, 84 * size, bark, outlined=False)
        canvas.ellipse(-236, 6, 44 * size, 70 * size, (232, 190, 140), outlined=False)
    for x in (150, 176, 204):  # Moss
        canvas.ellipse(x, -34, 46, 22, (132, 176, 92), outlined=False)
    return canvas.get()


def create_fly(up: bool) -> pygame.Surface:
    canvas = create_soft_canvas(44, 38, INK, outline=INK, border=2)
    for side in (-1, 1):
        y = -11 if up else 2
        canvas.ellipse(side * 11, y, 17, 12, (226, 244, 255), -side * 24)
    canvas.ellipse(0, 4, 17, 20, (92, 84, 120))
    canvas.ellipse(-3, 0, 5, 6, WHITE, outlined=False)
    canvas.ellipse(4, 0, 5, 6, WHITE, outlined=False)
    return canvas.get()


def create_dust(size: int, color: Color, seed: int) -> pygame.Surface:
    """Curly cloud of sand"""
    width, height = size, round(0.62 * size)
    canvas = create_soft_canvas(width, height, color, border=0)
    rng = random.Random(seed)
    puffs = []
    for index in range(9):
        x = width * (index / 8 - 0.5) * 0.66
        high = math.cos(math.pi * (index / 8 - 0.5))
        y = height * (0.16 - 0.3 * high * rng.uniform(0.5, 1))
        puffs.append((x, y, size * (0.16 + 0.17 * high) * rng.uniform(0.85, 1.1)))
    shade, light = mix(color, (176, 120, 86), 0.4), mix(color, WHITE, 0.45)
    for shift, scale, tone in (
        (0.06, 1.0, shade),
        (0, 0.95, color),
        (-0.13, 0.6, light),
    ):
        for x, y, puff in puffs:
            grown = puff * scale
            canvas.ellipse(x, y + shift * puff, grown, grown, tone, outlined=False)
    for x, y, turn in ((-0.16, 0.1, 1), (0.15, 0.06, -1), (0.0, -0.1, 1)):  # Curls
        curl = []
        for step in range(15):
            angle, radius = 0.55 * step, size * (0.012 + 0.0042 * step)
            place = x * width + turn * radius * math.cos(angle)
            curl.append((place, y * height + radius * math.sin(angle)))
        for start, end in zip(curl, curl[1:]):
            canvas.line(start, end, shade, max(2, 0.011 * size))
    image = canvas.get()
    image.fill((255, 255, 255, 226), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def create_butterfly(color: Color, opened: float) -> pygame.Surface:
    canvas = create_soft_canvas(64, 56, color, outline=INK, border=2)
    for side in (-1, 1):
        wide = 22 * opened + 3
        canvas.ellipse(side * 0.62 * wide, -7, wide, 27, color, -side * 24)
        light = mix(color, WHITE, 0.45)
        canvas.ellipse(side * 0.55 * wide, 11, 0.76 * wide, 19, light, side * 20)
        canvas.ellipse(side * 0.7 * wide, -9, 0.4 * wide, 10, WHITE, outlined=False)
        canvas.line((0, -12), (side * 7, -23), INK, 2)
    canvas.ellipse(0, 0, 6, 27, INK, outlined=False)
    return canvas.get()


def create_heart(size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size + 12, size + 12, INK, outline=WHITE, border=3)
    half = size / 2
    points = []
    for step in range(28):
        t = 2 * math.pi * step / 28
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
        points.append((half * x / 17, -half * y / 17))
    draw_shape(canvas, points, (255, 104, 130))
    canvas.ellipse(
        -0.22 * size, -0.2 * size, 0.18 * size, 0.14 * size, WHITE, 30, False
    )
    return canvas.get()


# Landscape


def create_sky(evening: bool, width: int, height: int, zoom: float) -> pygame.Surface:
    """Its bottom is the horizon, with Kilimanjaro"""
    colors = RED_SKY if evening else DAY_SKY
    sky = WideSky(zoom, colors, colors[-1], 9)
    middle = 0.5 * 360 / 900
    if evening:
        sky.glow(middle, 40, 360, (255, 206, 110), 0.95)
        sky.clouds((120, 34, 90), 210, 520, 0.3, 6.0)
        sky.clouds((255, 150, 96), 70, 300, 0.32, 6.0)
    else:
        sky.glow(middle - 0.08, 330, 200, (255, 255, 236), 0.8)
        sky.clouds((255, 255, 255), 90, 430, 0.3, 3.4)
    pixels = sky.pixels[: sky.horizon, : round(360 * zoom)]
    image = to_surface(pixels, (width, height))
    scale = width / 720
    if evening:
        sun = create_sun(round(470 * scale))
        image.blit(sun, sun.get_rect(center=(width / 2, height - 236 * scale)))
    mountain = _create_mountain(evening, colors[-1])
    size = [max(1, round(side * scale)) for side in mountain.get_size()]
    mountain = pygame.transform.smoothscale(mountain, size)
    image.blit(mountain, (0, height - size[1]))
    return image


def _create_mountain(evening: bool, haze: Color) -> pygame.Surface:
    canvas = create_soft_canvas(720, 330, INK, border=0)
    blue = (104, 40, 92) if evening else (124, 148, 190)
    bottom = 165
    slope = [(-420, bottom), (-300, 112), (-190, 40), (-96, -58), (-62, -84)]
    slope += [(-10, -76), (34, -88), (78, -72), (120, -30), (210, 50), (330, 116)]
    slope += [(430, bottom)]
    for index in range(6):  # Hidden by the haze at the bottom
        ratio = index / 5
        far = 0.06 + 0.6 * ratio if evening else 0.25 + 0.55 * ratio
        color = mix(blue, haze, far)
        level = -100 + 265 * ratio
        part = [(x, max(y, level)) for x, y in slope]
        canvas.polygon(part, color, outlined=False)
    snow = (255, 190, 150) if evening else (250, 250, 255)
    cap = [(-96, -58), (-62, -84), (-10, -76), (34, -88), (78, -72), (120, -30)]
    cap += [(98, -38), (84, -12), (64, -42), (40, -8), (18, -40), (-8, 2), (-26, -36)]
    cap += [(-50, -14), (-66, -42), (-84, -34)]
    canvas.polygon(cap, snow, outlined=False)
    shade = mix(snow, blue, 0.3)
    canvas.polygon([(34, -88), (78, -72), (120, -30), (98, -38), (64, -60)], shade, 0)
    return canvas.get()


def create_sun(size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, WHITE, border=0)
    for ratio, color in (
        (0.97, (255, 142, 70)),
        (0.9, (255, 176, 84)),
        (0.8, (255, 206, 104)),
    ):
        canvas.ellipse(0, 0, ratio * size, ratio * size, color, outlined=False)
    return canvas.get()


def _paint_ground(colors: Sequence[Color], width, height, seed, strength=0.1):
    """Repeated on the sides"""
    rows, columns = height // 2, width // 2
    rng = np.random.default_rng(seed)
    noise = create_noise(rng, rows, columns, 40) + 0.5 * create_noise(
        rng, rows, columns, 9
    )
    blend = np.linspace(0, 1, 60)[None] ** 1.0
    noise[:, -60:] = noise[:, -60:] * (1 - blend) + noise[:, :1] * blend
    image = gradient(colors, rows)[:, None].repeat(columns, 1)
    image *= (1 + strength * noise)[..., None]
    return to_surface(image, (width, height))


def create_plain(width: int, height: int) -> pygame.Surface:
    """Far away: dry grass"""
    image = _paint_ground(
        ((246, 218, 160), (236, 200, 124), (222, 180, 98)), width, height, 2
    )
    rng = random.Random(5)
    for _ in range(150):
        y = rng.uniform(10, height)
        x = rng.uniform(20, width - 40)
        color = mix((206, 158, 84), (160, 156, 84), rng.random())
        size = 3 + 9 * y / height
        for dx in (-0.6, 0, 0.6):
            start, end = (x + 3 * dx, y), (x + size * dx, y - size)
            pygame.draw.line(image, color, start, end, 2)
    return image


def create_trees(width: int, height: int) -> pygame.Surface:
    """Acacias in the distance. Repeated on the sides"""
    canvas = create_soft_canvas(width, height, INK, border=0)
    rng = random.Random(8)
    bottom = height / 2
    for index in range(6):
        x = -width / 2 + width * (index + 0.5) / 6
        x = min(max(x + rng.uniform(-30, 30), 100 - width / 2), width / 2 - 100)
        size = rng.uniform(0.5, 1.0)
        haze = (236, 214, 170)
        far = 0.55 - 0.4 * size
        bark = mix((116, 84, 78), haze, far)
        top = bottom - 128 * size
        for lean in (-34, 4, 38):
            branch = [(x, bottom), (x + 3, bottom - 52 * size), (x + lean * size, top)]
            points = smooth_curve(branch, 6)
            stroke(canvas, points, bark, 7 * size)
        for dx, dy, w in ((0, 0, 150), (-46, 12, 86), (48, 9, 94), (8, -14, 92)):
            color = mix((112, 146, 84), haze, far + 0.1)
            place = x + dx * size, top + dy * size
            canvas.ellipse(*place, w * size, 30 * size, color, outlined=False)
            color = mix((158, 184, 98), haze, far)
            place = place[0] - 4, place[1] - 6 * size
            canvas.ellipse(*place, 0.8 * w * size, 15 * size, color, outlined=False)
    return canvas.get()


def create_path(width: int, height: int) -> pygame.Surface:
    """Red earth under the feet. Repeated on the sides"""
    image = _paint_ground(
        ((228, 168, 104), (222, 146, 92), (196, 112, 80)), width, height, 4, 0.08
    )
    rng = random.Random(2)
    for _ in range(46):
        x, y = rng.uniform(30, width - 30), rng.uniform(30, height)
        size = rng.uniform(5, 15) * (0.5 + y / height)
        rect = pygame.Rect(0, 0, 2 * size, size)
        rect.center = x, y
        pygame.draw.ellipse(image, (176, 100, 78), rect.move(2, 3))
        pygame.draw.ellipse(image, (240, 184, 128), rect)
    return image


def create_grass(width: int, height: int, colors, seed: int) -> pygame.Surface:
    """Tufts, repeated on the sides"""
    canvas = create_soft_canvas(width, height, INK, border=0)
    rng = random.Random(seed)
    bottom = height / 2
    for _ in range(width // 34):
        center = rng.uniform(-width / 2 + 36, width / 2 - 36)
        size = rng.uniform(0.45, 0.95) * height
        for blade in range(9):
            lean = (blade - 4) / 4
            tip = center + 32 * lean + rng.uniform(-4, 4)
            top = bottom - size * (1 - 0.35 * abs(lean)) * rng.uniform(0.8, 1)
            color = mix(*colors, rng.random())
            foot = center + 9 * lean
            blade = [(foot - 4, bottom), (tip, top), (foot + 4, bottom)]
            canvas.polygon(blade, color, outlined=False)
    return canvas.get()


def create_baobab() -> pygame.Surface:
    """Huge, 900 x 1000: the crown is above the elephant"""
    canvas = create_soft_canvas(900, 1000, INK, outline=(104, 70, 82), border=5)
    bark, dark, light = (190, 142, 120), (158, 110, 104), (222, 180, 148)
    trunk = [(-190, 500), (-150, 300), (-166, 60), (-120, -110), (-60, -170)]
    trunk += [(60, -170), (124, -106), (166, 60), (150, 300), (196, 500)]
    branches = (
        ((-90, -110), (-190, -190), (-290, -220), (-370, -290)),
        ((-60, -130), (-120, -260), (-190, -340)),
        ((0, -130), (-10, -270), (30, -390)),
        ((60, -130), (130, -260), (200, -350)),
        ((90, -110), (200, -190), (300, -210), (380, -280)),
    )
    for grow, color in ((5, canvas.outline), (0, bark)):
        for branch in branches:
            points = smooth_curve(branch, 12)
            for index, (x, y) in enumerate(points):
                size = 88 - 58 * index / len(points) + 2 * grow
                canvas.ellipse(x, y, size, size, color, outlined=False)
    draw_shape(canvas, smooth_curve(trunk, 8), bark)
    canvas.ellipse(0, -130, 230, 110, bark, outlined=False)
    for x in (-110, -60, -14, 40, 84):
        line = [(x * 0.8, -150), (x * 1.1, 60), (x, 300), (1.25 * x, 490)]
        points = smooth_curve(line, 8)
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, dark, 8)
            canvas.line((start[0] - 9, start[1]), (end[0] - 9, end[1]), light, 4)
    rng = random.Random(1)
    clumps = ((-370, -300), (-280, -250), (-200, -360), (-100, -330), (-10, -410))
    clumps += ((90, -350), (200, -370), (290, -240), (376, -300), (30, -260))
    for shift, tint, scale in (
        (10, (74, 122, 84), 1.0),
        (0, (112, 166, 88), 0.92),
        (-16, (158, 202, 104), 0.6),
    ):
        for x, y in clumps:
            for dx, dy, size in ((-44, 10, 92), (0, -16, 112), (46, 10, 96)):
                place = x + dx + rng.uniform(-4, 4), y + dy + shift
                grown = scale * size
                canvas.ellipse(*place, grown, 0.7 * grown, tint, outlined=False)
    return canvas.get()


def create_water(width: int, height: int) -> pygame.Surface:
    """Waterhole with the reflection of the red sun"""
    rows, columns = height // 2, width // 2
    colors = ((255, 190, 104), (230, 110, 84), (132, 62, 110), (84, 46, 104))
    image = gradient(colors, rows)[:, None].repeat(columns, 1)
    rng = np.random.default_rng(6)
    waves = create_noise(rng, rows, columns * 4, 8)[:, ::4][:, :columns]
    x = (np.arange(columns) - columns / 2) / columns
    path = np.exp(-((x / 0.17) ** 2))[None]
    glints = np.clip(waves * 0.9 + path * 1.3 - 0.75, 0, 1) * (0.25 + 0.75 * path)
    image += (np.array((255, 226, 140)) - image) * glints[..., None]
    image *= (1 + 0.06 * waves)[..., None]
    surface = to_surface(image, (width, height)).convert_alpha()
    mask = pygame.Surface((width * 2, height * 2), pygame.SRCALPHA)
    shore = [(-10, 0), (width * 2 + 10, 0), (width * 2 + 10, 1.5 * height)]
    shore += [(1.7 * width, 1.85 * height), (width, 1.97 * height)]
    shore += [(0.3 * width, 1.85 * height), (-10, 1.5 * height)]
    pygame.draw.polygon(mask, WHITE, smooth_curve(shore[2:], 10) + shore[:2])
    mask = pygame.transform.smoothscale(mask, (width, height))
    surface.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return surface


def tint(image: pygame.Surface, ratio: float) -> pygame.Surface:
    """ratio: 0 = day, 1 = evening"""
    image = image.copy()
    color = mix(WHITE, EVENING_TINT, ratio)
    image.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def trunk_colors() -> Tuple[Color, Color, Color, Color]:
    return INK, SKIN, SHADE, mix(SKIN, LIGHT, 0.7)

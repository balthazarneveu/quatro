"""Images of the prehistoric jungle: the small dinosaurs, the plants and the giants."""

import math
import random
from dataclasses import dataclass
from typing import Sequence, Tuple

import pygame

from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import vertical_gradient

Color = Sequence[int]
MIST = (196, 226, 178)
DINO_SIZE, DINO_FEET = (290, 236), 212  # Feet: from the top of the image
PHASES = 8  # Of the run
RUN, LEAP, ROAR = range(3)
TRICERATOPS, PLATES, CREST, CLUB, FEATHERS = range(5)


@dataclass
class Skin:
    body: Tuple[int, int, int]
    belly: Tuple[int, int, int]
    extra: Tuple[int, int, int]


SKINS = (
    Skin((255, 150, 92), (255, 222, 170), (72, 196, 190)),
    Skin((112, 190, 110), (222, 238, 168), (255, 140, 110)),
    Skin((240, 190, 80), (255, 238, 184), (214, 92, 110)),
    Skin((150, 140, 220), (222, 214, 250), (255, 202, 104)),
    Skin((92, 176, 224), (226, 244, 250), (250, 120, 150)),
)


# Small dinosaurs, going to the right


def _draw_legs(canvas, skin: Skin, phase: float, pose: int, far: bool, two: bool):
    color = mix(skin.body, OUTLINE, 0.3) if far else skin.body
    for index, x in enumerate((8,) if two else (-44, 34)):
        angle = 2 * math.pi * phase + (math.pi if far else 0) + 1.3 * index
        if pose == LEAP:
            swing, lift = (30 if index or two else -30) * (0.7 if far else 1), 20
        elif pose == ROAR:
            swing, lift = (6 if far else -2), 0
        else:
            swing, lift = 25 * math.cos(angle), max(0.0, 17 * math.sin(angle))
        x += 9 if far else 0
        foot = (x + swing, 72 - lift)
        knee = (x + 0.5 * swing + 6, 48 - 0.4 * lift)
        stroke(canvas, [(x, 28), knee, foot], color, 25 if not two else 21)
        canvas.ellipse(foot[0] + 4, foot[1] + 5, 33, 19, color)
        for toe in (-4, 5, 13):
            canvas.ellipse(foot[0] + toe, foot[1] + 11, 7, 6, skin.belly, 0, False)


def _draw_eye(canvas, x: float, y: float, happy: bool) -> None:
    if happy:
        for dx in (-7, 0):
            points = (
                (x + dx, y + 2 - 5 * (dx == 0)),
                (x + dx + 7, y - 3 + 5 * (dx == 0)),
            )
            canvas.line(*points, OUTLINE, 4)
        return
    canvas.ellipse(x, y, 15, 19, OUTLINE, outlined=False)
    canvas.ellipse(x + 2, y - 4, 6, 7, WHITE, outlined=False)


def _draw_mouth(canvas, x: float, y: float, roar: bool) -> None:
    if roar:
        canvas.ellipse(x - 3, y + 4, 34, 27, (150, 52, 72), -12)
        canvas.ellipse(x - 4, y + 11, 20, 10, (255, 138, 138), -12, False)
    else:
        curve = smooth_curve([(x - 17, y - 2), (x - 5, y + 5), (x + 11, y)], 5)
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, OUTLINE, 3.5)


def _draw_triceratops_head(canvas, skin, x, y, pose) -> None:
    roar = pose == ROAR
    frill = []
    for index in range(9):
        angle = math.radians(92 + 27 * index)
        frill.append((x - 20 + 50 * math.cos(angle), y - 8 + 54 * math.sin(angle)))
    for fx, fy in frill[1:-1]:
        canvas.ellipse(fx, fy, 19, 19, (255, 236, 170))
    canvas.polygon(smooth_curve(frill, 4, True), skin.extra)
    inner = [
        (x - 20 + (fx - x + 20) * 0.68, y - 8 + (fy - y + 8) * 0.68) for fx, fy in frill
    ]
    canvas.polygon(smooth_curve(inner, 4, True), mix(skin.extra, WHITE, 0.35), False)
    for dx, dy in ((2, -36), (20, -32)):
        horn = [
            (x + dx - 9, y + dy + 12),
            (x + dx + 24, y + dy - 30),
            (x + dx + 9, y + dy + 12),
        ]
        canvas.polygon(horn, (255, 246, 216))
    canvas.ellipse(x + 4, y - 2, 74, 64, skin.body)
    canvas.ellipse(x + 34, y + 12, 50, 40, skin.body)
    canvas.ellipse(x + 5, y, 68, 58, skin.body, outlined=False)
    canvas.polygon(
        [(x + 38, y - 4), (x + 52, y - 24), (x + 54, y + 1)], (255, 246, 216)
    )
    canvas.ellipse(x + 32, y + 23, 36, 15, skin.belly, outlined=False)
    _draw_eye(canvas, x + 14, y - 8, roar)
    canvas.ellipse(x + 2, y + 9, 17, 11, (255, 128, 120), outlined=False)
    _draw_mouth(canvas, x + 36, y + 19, roar)


def _draw_friend_head(canvas, kind, skin, x, y, pose) -> None:
    roar = pose == ROAR
    if kind == CREST:
        crest = smooth_curve([(x + 8, y - 22), (x - 26, y - 50), (x - 62, y - 54)], 6)
        stroke(canvas, crest, skin.extra, 19)
    if kind == FEATHERS:
        for dx, dy in ((-16, -46), (-2, -52), (-28, -36)):
            canvas.ellipse(x + dx * 1.1, y + dy * 0.9, 15, 36, skin.extra, -dx * 1.5)
    canvas.ellipse(x, y - 4, 62, 56, skin.body)
    canvas.ellipse(x + 26, y + 7, 50, 34, skin.body)
    canvas.ellipse(x + 2, y - 3, 56, 50, skin.body, outlined=False)
    canvas.ellipse(x + 26, y + 15, 38, 15, skin.belly, outlined=False)
    if kind == CLUB:
        for dx in (-16, 2):
            points = [(x + dx - 9, y - 24), (x + dx, y - 42), (x + dx + 9, y - 24)]
            canvas.polygon(points, skin.extra)
    canvas.ellipse(x + 44, y - 1, 5, 5, OUTLINE, outlined=False)
    _draw_eye(canvas, x + 11, y - 10, roar)
    canvas.ellipse(x - 2, y + 6, 15, 10, (255, 138, 130), outlined=False)
    _draw_mouth(canvas, x + 30, y + 13, roar)


def create_dino(kind: int, phase: float, pose: int = RUN) -> pygame.Surface:
    """Going to the right. phase: 0 to 1"""
    skin = SKINS[kind]
    shift = DINO_FEET - DINO_SIZE[1] / 2 - 80
    canvas = create_soft_canvas(
        *DINO_SIZE, skin.body, outline=OUTLINE, offset=(3, shift)
    )
    bob = 5 * math.cos(4 * math.pi * phase) if pose == RUN else 0
    two = kind in (CREST, FEATHERS)
    swing = 9 * math.sin(2 * math.pi * phase)
    _draw_legs(canvas, skin, phase, pose, True, two)
    tail = [(-44, 8 + bob), (-78, -2 + 0.5 * swing), (-106, -16 + swing)]
    points = smooth_curve(tail, 8)
    for border in (canvas.border, 0):
        for index, (x, y) in enumerate(points):
            size = 46 - 34 * index / len(points) + 2 * border
            color = canvas.outline if border else skin.body
            canvas.ellipse(x, y, size, size, color, outlined=False)
    if kind == CLUB:
        canvas.ellipse(-104, -18 + swing, 34, 30, skin.extra)
    if kind == FEATHERS:
        for turn in (-24, 0, 24):
            canvas.ellipse(-106, -18 + swing + 0.3 * turn, 34, 13, skin.extra, turn)
    if kind == PLATES:
        for x, size in ((-54, 30), (-28, 40), (2, 44), (30, 34)):
            y = -20 - 0.012 * (30 - x) + bob
            leaf = [(x - size / 2, y), (x, y - size), (x + size / 2, y)]
            canvas.polygon(smooth_curve(leaf, 4, True), skin.extra)
    body = (-2, 12 + bob)
    canvas.ellipse(*body, 128, 78, skin.body)
    canvas.ellipse(body[0] + 6, body[1] + 21, 92, 30, skin.belly, outlined=False)
    spot = mix(skin.body, OUTLINE, 0.18)
    for x, y, size in ((-38, -8, 18), (-14, -16, 22), (12, -12, 15), (-24, 6, 12)):
        canvas.ellipse(x, y + 10 + bob, size, 0.8 * size, spot, outlined=False)
    if kind == CLUB:
        for x in (-46, -24, -2, 20):
            canvas.ellipse(x, -20 + bob + 0.006 * (x + 10) ** 2, 21, 17, skin.extra)
    _draw_legs(canvas, skin, phase, pose, False, two)
    lift = -14 if pose == ROAR else (-6 if pose == LEAP else 0.6 * bob)
    if kind == TRICERATOPS:
        _draw_triceratops_head(canvas, skin, 58, -16 + lift, pose)
    else:
        neck = [(40, 2 + bob), (58, -20 + lift), (66, -34 + lift)]
        stroke(canvas, neck, skin.body, 34)
        canvas.ellipse(32, 10 + bob, 48, 42, skin.body, outlined=False)
        _draw_friend_head(canvas, kind, skin, 70, -42 + lift, pose)
    return canvas.get()


# Giants


def giant_colors(far: float) -> tuple:
    """Skin, light and shade. far: 0 to 1, in the mist"""
    colors = (108, 164, 132), (176, 214, 150), (62, 112, 112)
    return tuple(mix(color, MIST, far) for color in colors)


def create_giant_body(width: int, far: float, seed: int) -> pygame.Surface:
    """A hill, with its grass and its trees. Lit from above"""
    skin, light, shade = giant_colors(far)
    height = int(0.72 * width)
    canvas = create_soft_canvas(width, height, skin, border=0)
    rng = random.Random(seed)
    w, base = width, 0.5 * height
    shape = [
        (-0.49 * w, base - 0.03 * w),
        (-0.44 * w, 0.14 * w),
        (-0.28 * w, -0.03 * w),
    ]
    shape += [(-0.02 * w, -0.11 * w), (0.24 * w, -0.03 * w), (0.42 * w, 0.13 * w)]
    shape += [(0.47 * w, base - 0.03 * w), (0.2 * w, base), (-0.2 * w, base)]
    for index in range(5):  # Trees on its back
        x = (-0.24 + 0.115 * index + rng.uniform(-0.02, 0.02)) * w
        y = -0.1 * w + 1.1 * (x / w) ** 2 * w + 0.02 * w
        size = rng.uniform(0.09, 0.14) * w
        trunk = mix(shade, OUTLINE, 0.12)
        canvas.line((x, y + 0.02 * w), (x, y - 0.5 * size), trunk, 0.1 * size)
        for dx, dy, ratio in ((-0.3, -0.7, 0.7), (0.32, -0.72, 0.66), (0, -1.05, 0.9)):
            place = x + dx * size, y + dy * size
            _draw_puff(canvas, *place, ratio * size, 0.8 * ratio * size, shade, light)
    curve = smooth_curve(shape, 10, True)
    canvas.polygon(curve, shade, False)
    inner = [(0.97 * x, y - 0.012 * w - 0.07 * max(y, 0)) for x, y in curve]
    canvas.polygon(inner, skin, False)
    for _ in range(46):  # Grass and moss on the back
        x = rng.uniform(-0.36, 0.34) * w
        y = -0.105 * w + 1.15 * (x / w) ** 2 * w + rng.uniform(0.004, 0.07) * w
        size = rng.uniform(0.03, 0.085) * w
        tint = mix(skin, light, rng.uniform(0.35, 1.0))
        canvas.ellipse(x, y, size, 0.42 * size, tint, -70 * x / w, False)
    for _ in range(16):  # Spots
        x, y = rng.uniform(-0.33, 0.33) * w, rng.uniform(0.08, 0.26) * w
        size = rng.uniform(0.025, 0.06) * w
        canvas.ellipse(x, y, size, 0.75 * size, mix(skin, shade, 0.45), 0, False)
    return canvas.get()


def create_giant_leg(width: int, length: int, far: float, back: bool) -> pygame.Surface:
    """Its top is in the middle of the image: turns around it"""
    skin, light, shade = giant_colors(far)
    color = mix(skin, shade, 0.75) if back else mix(skin, shade, 0.2)
    canvas = create_soft_canvas(2 * width, 2 * length, color, border=0)
    points = [(-0.5 * width, -0.1 * length), (-0.42 * width, 0.55 * length)]
    points += [(-0.5 * width, 0.97 * length), (0.52 * width, 0.97 * length)]
    points += [(0.4 * width, 0.55 * length), (0.5 * width, -0.1 * length)]
    canvas.polygon(smooth_curve(points, 6, True), color, False)
    for index in range(3):
        x = (-0.26 + 0.28 * index) * width
        canvas.ellipse(x, 0.945 * length, 0.2 * width, 0.05 * length, light, 0, False)
    return canvas.get()


def create_giant_head(width: int, far: float, mood: int) -> pygame.Surface:
    """Looks to the right. mood: 0 = asleep, 1 = awake, 2 = sings. The neck joins on the left"""
    skin, light, shade = giant_colors(far)
    line = mix(OUTLINE, MIST, far * 0.85)
    border = max(1.0, 0.016 * width)
    canvas = create_soft_canvas(
        width, int(0.7 * width), skin, outline=line, border=border
    )
    w = width
    canvas.ellipse(-0.17 * w, 0.0, 0.5 * w, 0.44 * w, skin)
    canvas.ellipse(0.17 * w, 0.045 * w, 0.52 * w, 0.37 * w, skin)
    canvas.ellipse(-0.16 * w, 0.0, 0.48 * w, 0.42 * w, skin, 0, False)
    canvas.ellipse(0.17 * w, 0.14 * w, 0.42 * w, 0.14 * w, light, 0, False)
    canvas.ellipse(
        -0.2 * w, -0.14 * w, 0.3 * w, 0.1 * w, mix(skin, light, 0.7), 8, False
    )
    for dx in (0.3, 0.37):
        canvas.ellipse(dx * w, -0.045 * w, 0.035 * w, 0.03 * w, shade, 0, False)
    for dx, dy, size in ((-0.28, 0.02, 0.07), (-0.2, 0.1, 0.05), (-0.32, 0.1, 0.04)):
        canvas.ellipse(
            dx * w, dy * w, size * w, 0.8 * size * w, mix(skin, shade, 0.4), 0, False
        )
    eye = -0.03 * w, -0.05 * w
    if mood == 1:
        canvas.ellipse(*eye, 0.085 * w, 0.11 * w, line, outlined=False)
        canvas.ellipse(
            eye[0] + 0.012 * w, eye[1] - 0.025 * w, 0.034 * w, 0.04 * w, WHITE, 0, False
        )
    else:
        up = -1 if mood == 2 else 1
        curve = [(-0.06, 0.0), (-0.03, 0.025 * up), (0.03, 0.025 * up), (0.06, 0.0)]
        curve = [(eye[0] + x * w, eye[1] + y * w) for x, y in curve]
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, line, 0.022 * w)
    canvas.ellipse(
        -0.08 * w,
        0.075 * w,
        0.1 * w,
        0.06 * w,
        mix((255, 150, 130), MIST, far),
        0,
        False,
    )
    if mood == 2:
        canvas.ellipse(
            0.3 * w, 0.15 * w, 0.2 * w, 0.13 * w, mix((150, 52, 72), MIST, far)
        )
    else:
        mouth = smooth_curve(
            [(0.06 * w, 0.13 * w), (0.2 * w, 0.17 * w), (0.38 * w, 0.12 * w)], 6
        )
        for start, end in zip(mouth, mouth[1:]):
            canvas.line(start, end, line, 0.016 * w)
    return canvas.get()


# Plants


def _leaf_color(rng, green: Color, light: float) -> tuple:
    shift = rng.uniform(-12, 12)
    color = [min(255, max(0, c + shift)) for c in green]
    return mix(color, (236, 250, 150), light)


def _draw_frond(canvas, rng, x, y, angle, length, green, width=0.16) -> None:
    """Long curved leaf with its leaflets. angle: 0 = to the right, 90 = up"""
    turn = math.radians(angle)
    bend = math.copysign(0.9, math.cos(turn))
    previous = x, y
    for index in range(13):
        ratio = (index + 1) / 13
        direction = turn - bend * ratio
        point = (
            previous[0] + length / 13 * math.cos(direction),
            previous[1] - length / 13 * math.sin(direction),
        )
        size = length * (0.34 * math.sin(math.pi * min(1, 0.16 + 0.86 * ratio)))
        for side in (-1, 1):
            leaf = direction + side * 1.0
            tip = (
                point[0] + size * math.cos(leaf),
                point[1] - size * math.sin(leaf) + 0.25 * size,
            )
            up = side * bend > 0
            color = _leaf_color(rng, green, 0.28 if up else 0.0)
            across = (
                width * 0.3 * length * math.cos(direction) * 0.4,
                -width * 0.3 * length * math.sin(direction) * 0.4,
            )
            base = [(point[0] - across[0], point[1] - across[1])]
            base += [tip, (point[0] + across[0], point[1] + across[1])]
            canvas.polygon(base, color, False)
        canvas.line(
            previous, point, mix(green, (236, 250, 150), 0.35), max(1, length * 0.018)
        )
        previous = point


def create_fern(size: int, green: Color, seed: int, shake: float = 0.0):
    """Anchor: the middle of its base"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(int(1.9 * size), int(1.05 * size), green)
    for angle in (172, 8, 150, 30, 125, 58, 92):
        angle += rng.uniform(-7, 7) + shake * 9
        length = size * rng.uniform(0.75, 0.95)
        _draw_frond(canvas, rng, 0, 0.5 * size, angle, length, green)
    return canvas.get()


def create_palm(height: int, trunk: Color, green: Color, seed: int) -> pygame.Surface:
    """Tree fern. Anchor: the middle of its base"""
    rng = random.Random(seed)
    width = int(0.95 * height)
    canvas = create_soft_canvas(width, height, green)
    lean = rng.uniform(-0.1, 0.1) * height
    line = [(0, 0.5 * height), (0.2 * lean, 0.1 * height), (lean, -0.22 * height)]
    points = smooth_curve(line, 9)
    for index, (x, y) in enumerate(points):
        size = height * (0.085 - 0.035 * index / len(points))
        canvas.ellipse(x, y, size, 0.075 * height, trunk, 0, False)
        ring = mix(trunk, (255, 232, 170), 0.25)
        canvas.ellipse(x - 0.15 * size, y, 0.55 * size, 0.018 * height, ring, 0, False)
    x, y = points[-1]
    for angle in (200, -20, 168, 12, 140, 40, 112, 70, 90):
        length = height * rng.uniform(0.34, 0.42)
        angle += rng.uniform(-8, 8)
        _draw_frond(canvas, rng, x, y, angle, length, green, 0.2)
    return canvas.get()


def create_big_trunk(width: int, height: int, color: Color, green: Color, seed: int):
    """Goes up to the canopy, with its roots and its vines"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(2 * width, height, color)
    h = height / 2
    shape = [
        (-0.95 * width, h),
        (-0.5 * width, h - 0.35 * width),
        (-0.36 * width, 0.3 * h),
    ]
    shape += [(-0.33 * width, -h - 9), (0.33 * width, -h - 9), (0.38 * width, 0.3 * h)]
    shape += [(0.52 * width, h - 0.3 * width), (0.95 * width, h)]
    canvas.polygon(smooth_curve(shape, 6), color, False)
    light, dark = mix(color, (255, 230, 160), 0.28), mix(color, (20, 30, 50), 0.3)
    for index in range(9):
        x = (-0.28 + 0.07 * index) * width
        tint = light if index < 3 else dark
        points = [(x, -h), (x + rng.uniform(-5, 5), 0), (x * 1.3, h - 0.3 * width)]
        points = smooth_curve(points, 6)
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, tint, rng.uniform(1.5, 5))
    for index in range(4):  # Vines and moss
        y = rng.uniform(-0.8, 0.6) * h
        points = [
            (-0.36 * width, y),
            (0, y + 0.18 * width),
            (0.37 * width, y - 0.1 * width),
        ]
        for px, py in smooth_curve(points, 9):
            size = rng.uniform(9, 20)
            canvas.ellipse(
                px, py, size, 0.7 * size, _leaf_color(rng, green, 0.1), 0, False
            )
    return canvas.get()


def create_flower(color: Color, size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, color, border=2)
    for index in range(6):
        angle = math.tau * index / 6
        place = 0.24 * size * math.cos(angle), 0.24 * size * math.sin(angle)
        canvas.ellipse(*place, 0.34 * size, 0.34 * size, color)
    canvas.ellipse(0, 0, 0.3 * size, 0.3 * size, (255, 226, 110), 0, False)
    return canvas.get()


def create_log() -> pygame.Surface:
    """Anchor: the middle of its base"""
    canvas = create_soft_canvas(170, 84, (150, 98, 66), outline=OUTLINE)
    canvas.box(-4, 8, 140, 52, (150, 98, 66), 24)
    for y, width in ((-4, 84), (10, 104), (22, 70)):
        canvas.line((-width / 2 - 8, y), (width / 2 - 8, y), (116, 72, 56), 4)
    canvas.ellipse(62, 8, 34, 54, (226, 178, 118))
    canvas.ellipse(62, 8, 20, 34, (190, 136, 88), 0, False)
    canvas.ellipse(62, 8, 8, 16, (226, 178, 118), 0, False)
    for x, size in ((-58, 30), (-38, 38), (-14, 32), (8, 24)):
        canvas.ellipse(x, -18, size, 0.5 * size, (124, 190, 84), 0, False)
    for x, size in ((-24, 20), (24, 26)):  # Mushrooms
        canvas.box(x, -22, 0.35 * size, 16, (255, 240, 214), 3)
        canvas.ellipse(x, -30, size, 0.6 * size, (255, 112, 104))
        canvas.ellipse(x - 3, -32, 0.25 * size, 0.2 * size, WHITE, 0, False)
    return canvas.get()


def create_stream(width: int, height: int) -> pygame.Surface:
    """Water which crosses the path. Anchor: the middle of its top"""
    canvas = create_soft_canvas(width, height, (96, 206, 214))
    half, h = width / 2, height / 2
    bank = [(-0.62 * half, -h), (-0.8 * half, -0.1 * h), (-half, h)]
    bank += [(half, h), (0.8 * half, -0.1 * h), (0.62 * half, -h)]
    canvas.polygon(bank, (60, 132, 128), False)
    water = [(0.88 * x, y) for x, y in bank]
    canvas.polygon(water, (84, 196, 214), False)
    rng = random.Random(4)
    for _ in range(16):
        y = rng.uniform(-0.85, 0.9) * h
        x = rng.uniform(-0.4, 0.4) * half
        tint = rng.choice(((196, 244, 238), (130, 222, 226)))
        canvas.ellipse(x, y, rng.uniform(16, 50), rng.uniform(3, 7), tint, 0, False)
    return canvas.get()


def create_dragonfly(up: bool, color: Color) -> pygame.Surface:
    canvas = create_soft_canvas(64, 54, WHITE, outline=OUTLINE, border=2)
    side = -1 if up else 1
    for dx in (-4, 7):
        layer = (222, 250, 255)
        canvas.ellipse(dx, 11 * side, 10, 27, layer, (16 if dx > 0 else -12) * side)
    canvas.line((-28, 1), (12, 0), OUTLINE, 9)
    canvas.line((-26, 1), (12, 0), color, 5)
    canvas.ellipse(17, 0, 14, 13, color)
    return canvas.get()


def create_glider(phase: float) -> pygame.Surface:
    """Flying reptile, far away: to the right"""
    color, light = (226, 124, 112), (255, 196, 150)
    canvas = create_soft_canvas(190, 130, color, outline=OUTLINE, border=3)
    wave = 26 * math.sin(math.tau * phase)
    for side, tint in ((-1, mix(color, OUTLINE, 0.2)), (1, color)):
        tip = (-38 + 10 * side, -18 * side - 1.5 * wave * (1 if side > 0 else 0.8))
        wing = [
            (20, 0),
            (4 + 6 * side, tip[1] * 0.75 - 6),
            tip,
            (-16, tip[1] * 0.4 + 6),
            (-22, 4),
        ]
        canvas.polygon(smooth_curve(wing, 4, True), tint)
    canvas.ellipse(0, 2, 62, 22, light)
    canvas.polygon([(34, -6), (6, -30), (28, -12)], light)
    canvas.polygon([(36, -8), (78, 2), (36, 8)], (255, 214, 120))
    canvas.ellipse(36, -1, 26, 22, light)
    canvas.ellipse(40, -4, 6, 7, OUTLINE, outlined=False)
    return canvas.get()


# Landscapes


def _add_light(image: pygame.Surface, center, radius: float, color: Color) -> None:
    """Soft halo added to a small image, then to the large one"""
    small = pygame.Surface((96, 96))
    for step in range(48, 0, -1):
        level = (1 - step / 48) ** 2
        pygame.draw.circle(small, [int(c * level) for c in color], (48, 48), step)
    halo = pygame.transform.smoothscale(small, (2 * radius, 2 * radius))
    place = center[0] - radius, center[1] - radius
    image.blit(halo, place, special_flags=pygame.BLEND_RGB_ADD)


def _draw_puff(canvas, x, y, width, height, color, light) -> None:
    """Ball of leaves, lit from above on its edge"""
    canvas.ellipse(x, y, width, height, light, 0, False)
    middle = mix(color, light, 0.35)
    canvas.ellipse(x + 0.02 * width, y + 0.07 * height, width, height, middle, 0, False)
    canvas.ellipse(x + 0.04 * width, y + 0.2 * height, width, height, color, 0, False)


def _tree_line(canvas, rng, y, color, light, size, count, width) -> None:
    """Round trees, the same on the left and on the right ends"""
    for index in range(count):
        x = (index + 0.5) / count * width - width / 2
        big = size * rng.uniform(0.7, 1.25)
        for shift in (-width, 0, width):
            for dx, dy, ratio in (
                (-0.42, 0.1, 0.8),
                (0.42, 0.12, 0.8),
                (0, -0.28, 1.0),
            ):
                place = x + shift + dx * big, y + dy * big
                _draw_puff(
                    canvas, *place, ratio * big, 0.85 * ratio * big, color, light
                )


def create_jungle_sky(width: int, height: int) -> pygame.Surface:
    """Light coming through the mist, between the trees"""
    colors = ((58, 132, 122), (104, 176, 142), (188, 222, 164), (250, 244, 186))
    colors += ((232, 240, 182), (176, 214, 158))
    image = vertical_gradient(width, height, colors)
    unit = width / 720
    _add_light(image, (0.7 * width, 0.42 * height), 430 * unit, (40, 30, 4))
    rays = pygame.Surface((width // 4, height // 4))
    for index, x in enumerate((0.1, 0.34, 0.52, 0.78, 1.02)):
        x *= width / 4
        wide = (16 + 9 * (index % 3)) * unit
        points = [(x, -4), (x + wide, -4)]
        points += [(x - 62 * unit + 2 * wide, 0.95 * height / 4)]
        points += [(x - 100 * unit, 0.95 * height / 4)]
        ray = pygame.Surface(rays.get_size())
        pygame.draw.polygon(ray, (24, 24, 8), points)
        rays.blit(ray, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    rays = pygame.transform.gaussian_blur(rays, 5)
    rays = pygame.transform.smoothscale(rays, (width, height))
    image.blit(rays, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return image


def create_tree_strip(width: int, height: int, color: Color, light: Color, seed: int):
    """Far trees, in the mist: can be repeated"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(width, height, color)
    size = 0.4 * height
    for index in range(7):  # Trunks of taller trees
        x = (index + rng.random()) / 7 * width - width / 2
        y = -0.16 * height + rng.uniform(-0.1, 0.1) * height
        canvas.line((x, y), (x, 0.5 * height), color, 0.035 * height)
        for shift in (-width, 0, width):
            for dx, dy, big in ((0, 0, 1.0), (-0.5, 0.18, 0.6), (0.5, 0.15, 0.66)):
                place = x + shift + dx * size, y + dy * size
                _draw_puff(canvas, *place, big * size, 0.42 * big * size, color, light)
    _tree_line(canvas, rng, 0.27 * height, color, light, 0.34 * height, 11, width)
    canvas.box(0, 0.45 * height, width, 0.3 * height, color, 0, False)
    return canvas.get()


def create_ground(width: int, height: int) -> pygame.Surface:
    """Path of earth with moss: can be repeated"""
    image = vertical_gradient(
        width, height, ((120, 176, 82), (74, 128, 70), (26, 66, 62))
    )
    rng = random.Random(6)
    path = vertical_gradient(
        width, int(0.3 * height), ((226, 184, 120), (184, 132, 92))
    )
    image.blit(path, (0, 0.14 * height))
    unit = height / 260
    for row, count in ((0.13, 60), (0.45, 60)):  # Edges of grass
        for index in range(count):
            x = (index + rng.random()) / count * width
            size = rng.uniform(14, 30) * unit
            tint = mix((120, 176, 82), (82, 146, 74), rng.random())
            if row > 0.3:
                tint = mix(tint, (46, 104, 66), 0.4)
            y = row * height + rng.uniform(-4, 4) * unit
            for shift in (-width, 0, width):
                rect = pygame.Rect(0, 0, 1.6 * size, 0.7 * size)
                rect.center = x + shift, y
                pygame.draw.ellipse(image, tint, rect)
    for _ in range(60):
        x, y = rng.uniform(0, width), rng.uniform(0.19, 0.4) * height
        size = rng.uniform(4, 13) * unit
        tint = rng.choice(((206, 158, 104), (240, 208, 150), (168, 120, 88)))
        pygame.draw.ellipse(image, tint, (x, y, 1.6 * size, 0.6 * size))
    return image


def create_leaves(width: int, height: int, colors, seed: int, top=False, bottom=False):
    """Thick leaves. top, bottom: the edge is uneven on this side, otherwise opaque"""
    rng = random.Random(seed)
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    dark, green = colors
    image.fill((*dark, 0))
    unit = width / 720
    margin = int(70 * unit)
    solid = pygame.Rect(0, margin * top, width, height - margin * (top + bottom))
    image.fill(dark, solid)
    count = int(width * height / (900 * unit**2))
    for index in range(count):
        ratio = index / count
        x, y = rng.uniform(0, width), rng.uniform(solid.top, solid.bottom)
        size = rng.uniform(26, 62) * unit
        tint = _leaf_color(rng, mix(dark, green, 0.2 + 0.8 * ratio), 0.24 * ratio**2)
        angle = rng.uniform(0, math.tau)
        along = pygame.Vector2(size, 0).rotate_rad(angle)
        across = pygame.Vector2(0, 0.3 * size).rotate_rad(angle)
        rows = (0,) if top or bottom else (-height, 0, height)
        for shift, row in ((a, b) for a in (-width, 0, width) for b in rows):
            base = pygame.Vector2(x + shift, y + row)
            if not image.get_rect().inflate(2 * size, 2 * size).collidepoint(base):
                continue
            points = [base - along, base - 0.2 * along + across]
            points += [base + along, base - 0.2 * along - across]
            pygame.draw.polygon(image, tint, points)
            pygame.draw.line(
                image, mix(tint, dark, 0.35), base - along, base + along, 2
            )
    return image


def create_valley(width: int, height: int) -> pygame.Surface:
    """What can be seen above the trees: the whole valley, at the end of the day"""
    colors = ((70, 92, 176), (128, 128, 204), (224, 150, 190), (255, 190, 150))
    colors += ((255, 226, 164), (255, 236, 190), (226, 214, 170))
    image = vertical_gradient(width, height, colors)
    unit = width / 720
    rng = random.Random(12)
    sun = 0.68 * width, 0.405 * height
    _add_light(image, sun, 420 * unit, (110, 76, 34))
    pygame.draw.circle(image, (255, 250, 220), sun, 50 * unit)
    for _ in range(9):  # Long thin clouds
        x, y = rng.uniform(0, width), rng.uniform(0.06, 0.34) * height
        for step in range(5):
            rect = pygame.Rect(0, 0, (230 - 34 * step) * unit, (15 - 1.5 * step) * unit)
            rect.center = x + 20 * step * unit, y - 3 * step * unit
            tint = mix((226, 160, 200), (255, 226, 190), y / (0.34 * height))
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.ellipse(layer, (*tint, 62), layer.get_rect())
            image.blit(layer, rect)
    horizon = 0.455 * height

    def ridge(level, peaks, color):
        points = [(0, height)]
        for index in range(61):
            x = index / 60
            y = sum(h * math.sin(f * x + p) for h, f, p in peaks)
            points.append((x * width, horizon + (level - y) * unit))
        pygame.draw.polygon(image, color, points + [(width, height)])

    ridge(-16, ((16, 7, 1), (9, 17, 0), (4, 43, 2)), (214, 158, 178))
    # Calm volcano with its snow and its small cloud
    x, top = 0.27 * width, horizon - 150 * unit
    slope = [
        (-190, 180),
        (-104, 84),
        (-34, 0),
        (-14, 8),
        (12, 6),
        (34, 0),
        (96, 76),
        (190, 180),
    ]
    points = [(x + a * unit, top + b * unit) for a, b in slope]
    pygame.draw.polygon(image, (172, 124, 170), points)
    lit = [(0, 6), (12, 6), (34, 0), (96, 76), (190, 180), (60, 180), (26, 70)]
    points = [(x + a * unit, top + b * unit) for a, b in lit]
    pygame.draw.polygon(image, (226, 156, 166), points)
    snow = [(-34, 0), (-14, 8), (12, 6), (34, 0), (50, 20), (34, 34), (20, 22), (2, 42)]
    snow += [(-16, 24), (-36, 40), (-52, 22)]
    points = [(x + a * unit, top + b * unit) for a, b in snow]
    pygame.draw.polygon(image, (255, 236, 230), points)
    smoke = pygame.Surface((width, height), pygame.SRCALPHA)
    for index in range(16):
        size = (11 + 2.6 * index) * unit
        place = x + (9 * index + 14 * math.sin(1.9 * index)) * unit
        place = place, top - (8 + 9 * index) * unit
        pygame.draw.circle(smoke, (255, 224, 214), place, size)
    smoke = pygame.transform.smoothscale(smoke, (width // 8, height // 8))
    smoke = pygame.transform.smoothscale(smoke, (width, height))
    smoke.set_alpha(140)
    image.blit(smoke, (0, 0))
    ridge(26, ((20, 5, 3), (8, 13, 1)), (150, 142, 158))
    ridge(58, ((14, 6, 0.4), (6, 19, 1)), (128, 158, 134))
    ridge(96, ((10, 4, 2), (5, 23, 0)), (110, 158, 116))
    for index in range(260):  # Trees of the valley
        ratio = math.sqrt(rng.random())
        y = horizon + (70 + 330 * ratio) * unit
        size = (7 + 30 * ratio) * unit
        x = rng.uniform(0, width)
        tint = mix((134, 168, 126), (58, 124, 100), ratio * rng.uniform(0.7, 1))
        light = mix(tint, (255, 224, 140), 0.5)
        rect = pygame.Rect(x - size, y - 0.6 * size, 2 * size, 1.3 * size)
        pygame.draw.ellipse(image, light, rect)
        pygame.draw.ellipse(image, tint, rect.move(-0.1 * size, 0.18 * size))
    # River which shines
    left, right = [], []
    for index in range(40):
        ratio = index / 39
        y = horizon + (62 + 330 * ratio) * unit
        x = (0.64 + 0.15 * math.sin(6.5 * ratio**0.7) * (0.35 + ratio)) * width
        half = (3 + 34 * ratio**1.5) * unit
        left.append((x - half, y))
        right.append((x + half, y))
    pygame.draw.polygon(image, (255, 226, 172), left + right[::-1])
    for (a, y), (b, _) in zip(left[::3], right[::3]):
        line = a + 0.25 * (b - a), a + 0.7 * (b - a)
        pygame.draw.line(image, (255, 250, 224), (line[0], y), (line[1], y), 2)
    return image


def create_canopy(width: int, height: int, color, light, seed: int) -> pygame.Surface:
    """Top of the trees, lit by the sun: can be repeated"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(width, height, color)
    canvas.box(0, 0.3 * height, width, 0.6 * height, color, 0, False)
    for row in range(3):
        y = (-0.24 + 0.24 * row) * height
        tint = mix(light, color, 0.3 * row)
        base = mix(color, (30, 60, 76), 0.12 * row)
        _tree_line(canvas, rng, y, base, tint, 0.36 * height, 7 + row, width)
    return canvas.get()


def create_mist(width: int, height: int, color: Color) -> pygame.Surface:
    """Bank of clouds, seen from above"""
    rng = random.Random(3)
    small = pygame.Surface((width // 4, height // 4), pygame.SRCALPHA)
    small.fill((*color, 0))
    for _ in range(46):
        size = rng.uniform(0.18, 0.34) * height / 4
        x, y = rng.uniform(0, width / 4), rng.uniform(0.42, 0.56) * height / 4
        for shift in (-width / 4, 0, width / 4):
            layer = pygame.Surface((4 * size, 2 * size), pygame.SRCALPHA)
            pygame.draw.ellipse(layer, (*color, 74), layer.get_rect())
            small.blit(layer, (x + shift - 2 * size, y - size))
    small = pygame.transform.smoothscale(small, (width // 24, height // 24))
    return pygame.transform.smoothscale(small, (width, height)).convert_alpha()

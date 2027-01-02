"""Images of the desert: the camel and its friends, dunes, rocks, oasis, and the night."""

import math
import random
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Sequence

import cv2
import numpy as np
import pygame

from quatro.games import camel_world as world
from quatro.graphics.animation.dolphin_sprites import WideSky, draw_shape, to_surface
from quatro.graphics.animation.race_sprites import WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.land_painter import create_noise

Color = Sequence[int]
INK = (74, 42, 50)
COAT, LIGHT, SHADE = (222, 164, 100), (246, 206, 146), (178, 116, 76)
RED, TEAL, GOLD, CREAM = (214, 62, 72), (34, 158, 162), (255, 200, 70), (255, 240, 214)
BODY_SIZE, FEET = (400, 360), 30  # Feet: above the bottom of the image
NECK_SIZE = 440  # The neck turns around the middle of its image
CHEST = (92, -38)  # Start of the neck, from the middle of the body
PHASES = 8
SIT, FLY = -1, -2  # Instead of a phase
HAUGHTY, CHEW, SHUT, HAPPY, DRINK, SURPRISED = range(6)  # Faces
HUMPS = 6
DAWN, DAY, DUSK = range(3)
DEPTH = 640  # Of the sand under the hollows
SKIES = (
    ((112, 122, 196), (206, 158, 204), (255, 196, 178), (255, 232, 190)),
    ((40, 140, 206), (104, 190, 222), (190, 226, 222), (255, 240, 208)),
    ((66, 52, 134), (170, 84, 148), (250, 132, 108), (255, 206, 128)),
)
SANDS = {  # Light, shade, deep
    "gold": ((255, 210, 134), (206, 122, 98), (240, 170, 104)),
    "red": ((244, 150, 100), (160, 70, 80), (206, 104, 80)),
}


def rgb(color: Color) -> np.ndarray:
    return np.array(color, np.float32)


def shrink(pixels: np.ndarray, alpha: np.ndarray, size) -> pygame.Surface:
    """RGB and alpha (0 to 1) -> transparent image"""
    rows, columns = alpha.shape
    data = np.empty((rows, columns, 4), np.uint8)
    data[..., :3] = np.clip(pixels, 0, 255)
    data[..., 3] = np.clip(255 * alpha, 0, 255)
    if (columns, rows) != tuple(size):
        data = cv2.resize(data, tuple(size), interpolation=cv2.INTER_LINEAR)
    return pygame.image.frombuffer(data.tobytes(), tuple(size), "RGBA").convert_alpha()


# The camel


def _draw_leg(canvas, hip, knee, foot, color) -> None:
    points = [hip, knee, foot]
    for tint, grow in ((INK, 7), (color, 0)):
        for (a, b), sizes in zip(zip(points, points[1:]), ((40, 22), (21, 17))):
            for step in range(25):
                t = step / 24
                size = sizes[0] + (sizes[1] - sizes[0]) * t + grow
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                canvas.ellipse(x, y, size, size, tint, outlined=False)
        canvas.ellipse(*knee, 27 + grow, 25 + grow, tint, outlined=False)
        x, y = foot
        canvas.ellipse(x + 5, y + 2, 40 + grow, 20 + grow, tint, outlined=False)
    canvas.line((foot[0] + 12, foot[1] - 2), (foot[0] + 14, foot[1] + 9), INK, 3)


def _walk(phase: float, back: bool) -> tuple:
    """Shift of a foot and its height"""
    turn = phase % 1.0
    if turn < 0.58:  # On the ground
        return 40 - 80 * turn / 0.58, 0.0
    ratio = (turn - 0.58) / 0.42
    return -40 + 80 * ratio, 30 * math.sin(math.pi * ratio)


def _draw_legs(canvas, pose: float, near: bool, ground: float, lift: float) -> None:
    color = COAT if near else SHADE
    side = 0 if near else 16
    for back in (True, False):
        x = (-82 if back else 66) + side
        hip = (x, 22 + lift)
        if pose == SIT:
            knee = (x + 44, ground - 34)
            foot = (x + (84 if not back else 26), ground - 10)
        elif pose == FLY:
            way = -1 if back else 1
            knee = (x + 34 * way, 72)
            foot = (x + 82 * way, 104 - 12 * (near + 0))
        else:
            # Both legs of the same side go together: it sways
            shift, up = _walk(pose + (0.0 if near else 0.5) + 0.08 * back, back)
            foot = (x + shift, ground - 10 - up)
            bend = 0.55 * up * (1 if not back else -0.4)
            knee = (x + 0.45 * shift + bend, 84 + lift - 0.3 * up)
        _draw_leg(canvas, hip, knee, foot, color)


def _draw_pompom(canvas, x, y, size, color) -> None:
    canvas.ellipse(x, y, size, size, color)
    canvas.ellipse(
        x - size / 6,
        y - size / 6,
        size / 2,
        size / 2,
        mix(color, WHITE, 0.35),
        0,
        False,
    )


def create_body(pose: float, hump: int = 2, baby: bool = False) -> pygame.Surface:
    """pose: phase of the walk from 0 to 1, SIT or FLY. hump: how much it has drunk"""
    canvas = create_soft_canvas(*BODY_SIZE, COAT, outline=INK, border=4)
    ground = BODY_SIZE[1] / 2 - FEET + 6
    lift = 4 * math.cos(4 * math.pi * pose) if pose >= 0 else 0.0
    lift = 46 if pose == SIT else lift
    swing = 10 * math.sin(2 * math.pi * pose) if pose >= 0 else -26
    tail = [(-112, lift - 24), (-136, lift + 6), (-140 - swing / 2, lift + 40)]
    stroke(canvas, smooth_curve(tail, 6), SHADE, 9)
    canvas.ellipse(-141 - swing / 2, lift + 50, 19, 32, (120, 72, 60), swing)
    _draw_legs(canvas, pose, False, ground, lift)
    size = 34 + 15 * hump
    left, right = -74 - 4 * hump, 56 + 3 * hump
    top = -58 - size
    back = [(100, -26), (84, -52), (right, -60), (22 + hump, top + 18), (-8, top)]
    back += [(-40 - hump, top + 14), (left, -58), (-104, -44), (-122, -12)]
    under = [(-116, 26), (-76, 42), (-10, 46), (50, 46), (96, 32), (110, 4)]
    outline = [(x, y + lift) for x, y in smooth_curve(back + under, 6, True)]
    draw_shape(canvas, outline, COAT)
    canvas.ellipse(-8, 32 + lift, 150, 22, mix(COAT, SHADE, 0.5), 0, False)
    shine = [(-34, top + 24), (-14, top + 9), (8, top + 15), (-8, top + 22)]
    canvas.polygon(
        [(x, y + lift) for x, y in smooth_curve(shine, 5, True)], LIGHT, False
    )
    for index, x in enumerate((-90, -98, 74, 84)):
        canvas.ellipse(x, -16 + 15 * (index % 2) + lift, 13, 8, LIGHT, -30, False)
    _draw_legs(canvas, pose, True, ground, lift)
    if not baby:
        _draw_blanket(canvas, top, lift, hump)
    return canvas.get()


def _draw_blanket(canvas, top: float, lift: float, hump: int) -> None:
    """On the hump, with pompoms"""
    wide = 50 + 2.2 * hump
    shape = [(-8 - wide * 0.55, top + 26), (-8, top + 7), (-8 + wide * 0.55, top + 26)]
    shape += [(-4 + wide, 10), (-12 - wide, 10)]
    shape = [(x, y + lift) for x, y in shape]
    draw_shape(canvas, shape, RED)
    low = lift + 10

    def row(height: float, size: float) -> tuple:
        ratio = (height - top - 26) / (10 - top - 26)
        half = wide * (0.55 + 0.45 * ratio) - size
        return (-9 - half, height + lift), (-7 + half, height + lift)

    canvas.line(*row(-2, 1), GOLD, 9)
    canvas.line(*row(-34, 2), TEAL, 13)
    canvas.line(*row(-48, 2), GOLD, 4)
    left, right = row(-34, 9)
    for step in range(5):
        x = left[0] + (right[0] - left[0]) * step / 4
        points = [(x, low - 51), (x + 5, low - 44), (x, low - 37), (x - 5, low - 44)]
        canvas.polygon(points, CREAM, False)
    for step in range(5):
        x = -10 - wide + (2 * wide + 6) * step / 4
        _draw_pompom(canvas, x, low + 7, 16, (TEAL, GOLD)[step % 2])


def create_neck(face: int, jaw: float = 0.0, baby: bool = False) -> pygame.Surface:
    """Neck and head. jaw: -1 to 1, the lower lip goes from one side to the other"""
    canvas = create_soft_canvas(NECK_SIZE, NECK_SIZE, COAT, outline=INK, border=4)
    path = [(-20, 14), (28, 24), (68, 6), (80, -48), (82, -104), (90, -136)]
    sizes = [50, 58, 52, 43, 38, 36]
    line = smooth_curve(path, 10)
    count = len(line) - 1
    widths = [
        np.interp(i / count, np.linspace(0, 1, 6), sizes) for i in range(count + 1)
    ]
    for tint, grow in ((INK, 8), (COAT, 0)):
        for (x, y), width in zip(line[9 if grow else 0 :], widths[9 if grow else 0 :]):
            canvas.ellipse(x, y, width + grow, width + grow, tint, outlined=False)
    for (x, y), width in list(zip(line, widths))[8:]:  # Woolly throat
        size = 0.36 * width
        canvas.ellipse(x + 0.24 * width, y + 0.2 * width, size, size, LIGHT, 0, False)
    if not baby:
        for index, t in enumerate((0.5, 0.58, 0.66)):  # Necklace
            x, y = line[round(t * count)]
            _draw_pompom(canvas, x - 16 + 17 * index, y + 8 - 5 * index, 20, RED)
        x, y = line[round(0.58 * count)]
        canvas.ellipse(x + 4, y + 23, 18, 20, GOLD)
    _draw_head(canvas, face, jaw, baby)
    return canvas.get()


def _draw_head(canvas, face: int, jaw: float, baby: bool) -> None:
    ear = [(74, -160), (58, -180), (52, -196), (70, -190), (84, -172)]
    draw_shape(canvas, smooth_curve(ear, 4, True), SHADE)
    opened = face in (HAPPY, SURPRISED)
    chin = 9 if opened else 3 + 3 * abs(jaw)
    lip = [(108, -132), (134, -122), (160 + 5 * jaw, -116 + chin), (170, -124 + chin)]
    lip += [(164, -134), (130, -140)]
    draw_shape(canvas, smooth_curve(lip, 4, True), mix(COAT, SHADE, 0.35))
    if opened:
        canvas.ellipse(150, -126, 34, 14, (196, 60, 78), 0, False)
    head = [(72, -150), (82, -174), (106, -182), (128, -172), (152, -162), (176, -156)]
    head += [(185, -142), (176, -130), (150, -131), (122, -131), (98, -124), (78, -132)]
    draw_shape(canvas, smooth_curve(head, 6, True), COAT)
    muzzle = [(146, -161), (174, -154), (183, -142), (174, -132), (152, -133)]
    canvas.polygon(smooth_curve(muzzle, 5, True), LIGHT, False)
    canvas.ellipse(174, -149, 9, 5, INK, 25, False)
    for start, end in zip(
        smooth_curve([(180, -137), (160, -132), (138, -136)], 5),
        smooth_curve([(180, -137), (160, -132), (138, -136)], 5)[1:],
    ):
        canvas.line(start, end, INK, 3)
    near = [(84, -164), (70, -186), (70, -206), (88, -192), (98, -174)]
    draw_shape(canvas, smooth_curve(near, 4, True), COAT)
    for index in range(4):  # Tuft
        canvas.ellipse(88 + 9 * index, -184 - 5 * (index % 2), 17, 15, (146, 88, 62), 0)
    for index in range(4):
        canvas.ellipse(
            88 + 9 * index, -184 - 5 * (index % 2), 17, 15, (146, 88, 62), 0, False
        )
    if not baby:
        for start, end in (((136, -168), (132, -130)), ((134, -150), (84, -150))):
            canvas.line(start, end, RED, 7)
        _draw_pompom(canvas, 84, -147, 17, TEAL)
        _draw_pompom(canvas, 133, -150, 12, GOLD)
    canvas.ellipse(122, -139, 17, 9, (246, 140, 120), 0, False)
    _draw_eye(canvas, face, 116, -161)


def _draw_eye(canvas, face: int, x: float, y: float) -> None:
    lashes = [(12, 3), (17, -2), (19, -8)]
    if face in (SHUT, HAPPY, DRINK):
        way = -1 if face == HAPPY else 1
        curve = smooth_curve([(x - 12, y), (x, y + 7 * way), (x + 12, y)], 5)
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, INK, 5)
        if face != HAPPY:
            for dx, length in ((-8, 9), (0, 12), (8, 12), (13, 10)):
                start = (x + dx, y + 5 - abs(dx) / 4)
                canvas.line(start, (start[0] + 4, start[1] + length), INK, 3)
        return
    canvas.ellipse(x, y, 29, 29, INK, 0, False)
    canvas.ellipse(x, y, 23, 23, WHITE, 0, False)
    canvas.ellipse(x + 3, y + 1, 15, 17, INK, 0, False)
    canvas.ellipse(x + 6, y - 2, 6, 6, WHITE, 0, False)
    if face != SURPRISED:  # Heavy eyelid: it looks down at us
        lid = [(x - 15, y - 1), (x - 11, y - 13), (x, y - 16), (x + 11, y - 13)]
        lid += [(x + 15, y - 3), (x, y - 1)]
        canvas.polygon(lid, mix(COAT, SHADE, 0.5), False)
        canvas.line((x - 15, y - 1), (x + 15, y - 3), INK, 4)
        for dx, dy in lashes:
            canvas.line((x + 9, y - 3), (x + dx + 6, y + dy - 4), INK, 3)


# Friends


def create_fennec(phase: float) -> pygame.Surface:
    """Running. Its ears are larger than itself"""
    canvas = create_soft_canvas(190, 170, (250, 214, 150), outline=INK, border=3)
    fur, pale = (246, 200, 132), (255, 242, 216)
    swing = math.sin(2 * math.pi * phase)
    tail = smooth_curve([(-34, 22), (-62, 8 - 8 * swing), (-82, 12 - 12 * swing)], 6)
    stroke(canvas, tail, fur, 24)
    canvas.ellipse(-82, 12 - 12 * swing, 22, 20, (120, 74, 62), 0, False)
    for side, x in ((-1, -24), (1, 20), (1, -30), (-1, 14)):
        foot = (x + 20 * swing * side, 66 - 7 * max(0.0, side * swing))
        stroke(canvas, [(x, 36), foot], mix(fur, INK, 0.12), 11)
    canvas.ellipse(-6, 26, 74, 42, fur)
    canvas.ellipse(2, 38, 46, 16, pale, 0, False)
    for x, lean in ((20, -16), (58, 14)):
        ear = [(x - 13, -12), (x + lean - 4, -72), (x + lean + 6, -70), (x + 15, -12)]
        draw_shape(canvas, smooth_curve(ear, 4, True), fur)
        inner = [(x - 6, -14), (x + 0.9 * lean, -60), (x + 8, -14)]
        canvas.polygon(inner, (250, 168, 150), False)
    canvas.ellipse(40, 4, 62, 50, fur)
    canvas.ellipse(50, 15, 40, 24, pale, 0, False)
    canvas.ellipse(69, 9, 11, 9, INK, 0, False)
    for x in (34, 56):
        canvas.ellipse(x, 0, 11, 13, INK, 0, False)
        canvas.ellipse(x + 2, -3, 4, 4, WHITE, 0, False)
    return canvas.get()


def create_jerboa(up: float) -> pygame.Surface:
    """Standing, very proud of its tail"""
    canvas = create_soft_canvas(120, 120, (236, 190, 140), outline=INK, border=3)
    fur, pale = (232, 178, 122), (255, 240, 216)
    tail = smooth_curve([(-14, 36), (-40, 34), (-46, 8 - 10 * up), (-36, -12)], 6)
    stroke(canvas, tail, fur, 5)
    canvas.ellipse(-35, -15, 13, 19, CREAM)
    for x, lean in ((-4, -8), (20, 8)):
        canvas.ellipse(x + lean, -33 - 4 * up, 15, 38, fur, -lean)
        canvas.ellipse(x + lean, -32 - 4 * up, 7, 26, (250, 168, 156), -lean, False)
    canvas.ellipse(0, 24, 42, 46, fur)
    canvas.ellipse(6, 28, 24, 32, pale, 0, False)
    canvas.ellipse(8, -5, 46, 38, fur)
    canvas.ellipse(30, 1, 9, 7, (240, 120, 130), 0, False)
    for x in (6, 22):
        canvas.ellipse(x, -7, 9, 11, INK, 0, False)
        canvas.ellipse(x + 2, -10, 4, 4, WHITE, 0, False)
    stroke(canvas, [(12, 16), (26, 12 - 14 * up)], fur, 6)
    canvas.ellipse(8, 48, 34, 10, fur)
    return canvas.get()


def create_tortoise() -> pygame.Surface:
    """With a scarf, it has never been so fast"""
    canvas = create_soft_canvas(150, 110, (150, 180, 100), outline=INK, border=3)
    skin, shell = (168, 190, 112), (176, 118, 70)
    for x in (-30, 24):
        canvas.ellipse(x, 32, 24, 18, skin)
    stroke(canvas, smooth_curve([(26, 20), (44, 10), (48, -6)], 5), skin, 17)
    scarf = [(38, 2), (10, -8), (-4, -24), (16, -18), (44, -10)]
    points = [(-50, 26)]
    points += [
        (50 * math.cos(a) - 6, 26 - 50 * math.sin(a)) for a in np.linspace(3.1, 0, 14)
    ]
    draw_shape(canvas, points, shell)
    for x, y, size in ((-6, -2, 24), (-32, 10, 17), (20, 10, 17)):
        canvas.ellipse(x, y, size, size * 0.85, (222, 166, 96), 0, False)
    draw_shape(canvas, scarf, TEAL)
    canvas.ellipse(52, -12, 34, 28, skin)
    canvas.ellipse(56, -15, 9, 11, INK, 0, False)
    canvas.ellipse(58, -18, 4, 4, WHITE, 0, False)
    canvas.line((58, -4), (67, -7), INK, 3)
    return canvas.get()


def create_date() -> pygame.Surface:
    canvas = create_soft_canvas(60, 64, GOLD, outline=INK, border=3)
    for side in (-1, 1):
        stroke(canvas, [(0, -22), (side * 10, -2)], (96, 150, 76), 4)
    for side in (-1, 1):
        canvas.ellipse(side * 11, 10, 20, 32, (216, 104, 50), side * 12)
        canvas.ellipse(side * 11 - 4, 2, 6, 12, (255, 190, 110), side * 12, False)
    return canvas.get()


# Dunes


def _mix_rows(a, b, ratio: np.ndarray) -> np.ndarray:
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    return a + (b - a) * ratio[..., None]


def create_tile(kind: int) -> pygame.Surface:
    """Ground with its dunes. The surface touches the top of the image, minus 6 pixels"""
    heights = world.SHAPES[kind][::2].astype(np.float32) / 2
    high = heights.max()
    columns, rows = len(heights), round(high + DEPTH / 2) + 3
    rng = np.random.default_rng(kind)
    y = np.arange(rows, dtype=np.float32)[:, None]
    x = np.arange(columns, dtype=np.float32)[None]
    surface = 3 + high - heights[None]
    deep = y - surface
    noise = create_noise(rng, rows, columns, 60)
    fine = create_noise(rng, rows, columns, 9)
    # The same at both ends: no visible joint
    edge = np.clip(np.minimum(x, columns - 1 - x) / 60, 0, 1)
    noise, fine = noise * edge, fine * edge
    shadow = np.zeros((rows, columns), np.float32)
    tops = [top / 2 for top in world.TOPS[kind]]
    ends = [*tops[1:], columns]
    for top, end in zip(tops, ends):
        size = heights[int(top)] / 165
        # The crest comes down towards us, like an S
        line = top + size * (26 * np.sin(deep / 42) - 0.38 * deep) + 7 * noise
        inside = np.clip((x - line) / 2.0, 0, 1)
        far = np.clip(1.5 * (end - x) / (end - top + 1), 0, 1)
        far = far * far * (3 - 2 * far)
        low = np.clip(1.15 - deep / (70 + 190 * size), 0, 1)
        shadow = np.maximum(shadow, inside * far * low * min(1.0, 0.45 + 0.6 * size))
    red = {world.TO_RED: x / columns, world.RED: x * 0 + 1}
    red[world.TO_GOLD] = 1 - x / columns
    red = np.broadcast_to(red.get(kind, x * 0), (rows, columns))
    red = red * red * (3 - 2 * red)
    light, shade, low = (
        _mix_rows(a, b, red) for a, b in zip(SANDS["gold"], SANDS["red"])
    )
    fall = np.clip(deep / 260, 0, 1)[..., None]
    image = light + (low - light) * fall
    waves = np.sin((deep * 0.9 + 0.16 * x + 9 * noise) / (1.7 + 0.014 * y))
    image *= (1 + 0.032 * waves * edge * np.clip(deep / 20, 0, 1) + 0.02 * fine)[
        ..., None
    ]
    image += (shade - image) * (0.92 * shadow)[..., None]
    crest = np.clip(1 - np.abs(deep - 1.5) / 3, 0, 1) * (1 - 0.6 * shadow)
    image += (rgb((255, 244, 206)) - image) * (0.75 * crest)[..., None]
    alpha = np.clip(deep + 1, 0, 1)
    picture = shrink(image, alpha, (2 * columns - 1, 2 * rows))
    _add_details(picture, kind, 2 * high)
    return picture


def _add_details(picture, kind: int, high: float) -> None:
    """Dry grass and stones"""
    rng = random.Random(10 + kind)
    heights = world.SHAPES[kind]
    for _ in range(3 if kind != world.GREEN else 9):
        x = rng.randrange(60, len(heights) - 60)
        y = 6 + high - heights[x] + rng.uniform(40, 260)
        if rng.random() < 0.6 or kind == world.GREEN:
            green = (150, 140, 80) if kind != world.GREEN else (92, 158, 84)
            for step in range(9):
                lean = (step - 4) * 5 + rng.uniform(-3, 3)
                end = x + 1.6 * lean, y - rng.uniform(18, 34) + abs(lean)
                tint = mix(green, (240, 220, 130), rng.random() * 0.6)
                pygame.draw.line(picture, tint, (x + lean / 4, y), end, 3)
        else:
            tint = mix((150, 84, 74), (214, 150, 110), rng.random())
            size = rng.randrange(16, 34)
            shade = mix(tint, INK, 0.3)
            pygame.draw.ellipse(picture, shade, (x, y, 1.6 * size, size))
            pygame.draw.ellipse(picture, tint, (x, y, 1.45 * size, 0.75 * size))


def create_far_dunes(width: int, height: int, colors, seed: int) -> pygame.Surface:
    """Strip of dunes, repeated on the sides. colors: light, shade, mist at the bottom"""
    columns, rows = width // 2, height // 2
    rng = np.random.default_rng(seed)
    x = np.arange(columns, dtype=np.float32)
    y = np.arange(rows, dtype=np.float32)[:, None]
    image = np.zeros((rows, columns, 3), np.float32) + rgb(colors[0])
    alpha = np.zeros((rows, columns), np.float32)
    count = 7
    for index in range(count):
        middle = columns * (index * 0.382 % 1.0)
        size = rng.uniform(0.2, 0.34) * columns
        top = rows * (0.06 + 0.46 * index / count + 0.14 * rng.random())
        away = (x - middle + columns / 2) % columns - columns / 2
        hill = np.where(away < 0, 1 + away / size, 1 - away / (0.72 * size))
        hill = np.clip(hill, 0, 1)
        hill = hill * hill * (3 - 2 * hill)
        surface = rows - (rows - top) * hill
        deep = y - surface[None]
        line = 10 * np.sin(deep / 15) - 0.5 * deep
        shade = np.clip((away[None] - line) / 1.5, 0, 1)
        shade = shade * np.clip(1.1 - deep / (0.8 * rows), 0, 1)
        tint = _mix_rows(colors[0], colors[1], shade)
        fog = np.clip(y / rows * 1.15, 0, 1) ** 1.5
        tint += (rgb(colors[2]) - tint) * fog[..., None]
        cover = np.clip(deep + 0.5, 0, 1)
        image += (tint - image) * cover[..., None]
        alpha = np.maximum(alpha, cover)
    return shrink(image, alpha, (width, height))


def create_rock(
    width: int, height: int, seed: int, arch: bool = False, far: float = 0.0
) -> pygame.Surface:
    """Red mountain with layers. far: 0 to 1, in the mist"""
    columns, rows = width // 2, height // 2
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    rough = create_noise(rng, rows, columns, 34)
    steps = create_noise(rng, rows, 8, 22)[:, :1]
    half = 0.5 * columns * (0.72 + 0.26 * y / rows) * (1 + 0.1 * steps + 0.06 * rough)
    away = np.abs(x - columns / 2)
    top = rows * 0.05 + 7 * np.round(1.4 * create_noise(rng, 1, columns, 40))
    inside = np.minimum(half - away, y - top)
    if arch:
        hole = ((x - 0.47 * columns) / (0.25 * columns)) ** 2
        hole += ((y - rows) / (0.68 * rows)) ** 2
        hole = (np.sqrt(hole) - 1 - 0.09 * rough) * 0.25 * columns
        inside = np.minimum(inside, hole)
    bands = np.sin((y + 5 * rough) / 7.5) + 0.7 * np.sin((y + 5 * rough) / 17 + seed)
    image = _mix_rows((206, 92, 70), (246, 150, 98), np.clip(0.5 + 0.3 * bands, 0, 1))
    side = (x - columns / 2) / (half + 1) + 0.55 * rough
    shade = np.clip(1.4 * side - 0.05, 0, 1)
    if arch:  # Shade inside the hole
        shade = np.maximum(
            shade,
            np.clip(1 - hole / 16, 0, 1)
            * np.clip((0.55 * columns - x) / (0.2 * columns), 0, 1),
        )
    image += (rgb((126, 48, 74)) - image) * (0.72 * shade)[..., None]
    edge = np.clip(1 - np.abs(y - top - 2) / 5, 0, 1)
    image += (rgb((255, 206, 140)) - image) * (0.6 * edge)[..., None]
    dust = np.clip((y / rows - 0.55) * 1.6, 0, 1) * 0.55
    image += (rgb((240, 150, 104)) - image) * dust[..., None]
    image += (rgb((250, 196, 168)) - image) * far
    return shrink(image, np.clip(inside + 0.5, 0, 1), (width, height))


def create_sky(hour: int, width: int, height: int, zoom: float) -> pygame.Surface:
    sky = WideSky(zoom, SKIES[hour], SKIES[hour][-1], 3 + hour)
    left = 360 / 900
    if hour == DAWN:
        sky.glow(0.72 * left, 60, 260, (255, 244, 190), 0.95)
        sky.disc(0.72 * left, 110, 40, (255, 250, 222))
        sky.clouds((255, 206, 206), 60, 330, 0.3, 6.0)
    elif hour == DAY:
        sky.glow(0.66 * left, 270, 190, (255, 255, 236), 0.85)
        sky.disc(0.66 * left, 275, 34, (255, 255, 244))
        sky.clouds((255, 252, 240), 20, 150, 0.22, 8.0)
    else:
        sky.glow(0.3 * left, 60, 330, (255, 214, 120), 0.95)
        sky.disc(0.3 * left, 95, 62, (255, 244, 196))
        sky.clouds((140, 62, 140), 120, 420, 0.3, 7.0)
        sky.clouds((255, 170, 130), 20, 200, 0.3, 7.0)
    rows = round(height * 360 * zoom / width)
    pixels = sky.pixels[sky.horizon - rows : sky.horizon, : round(360 * zoom)]
    return to_surface(pixels, (width, height))


# The storm, and what it reveals


def create_dust(width: int, height: int, seed: int, power: float) -> pygame.Surface:
    """Clouds of sand, repeated on the sides"""
    columns, rows = width // 8, height // 8
    rng = np.random.default_rng(seed)
    noise = (
        create_noise(rng, rows, columns, 15)
        + 0.6 * create_noise(rng, 3 * rows, columns, 9)[: 3 * rows : 3]
    )
    image = _mix_rows((214, 140, 86), (255, 214, 146), np.clip(0.5 + 0.4 * noise, 0, 1))
    alpha = np.clip(power + 0.34 * noise, 0, 1)
    if power < 1:  # No visible edge at the top and at the bottom
        alpha *= np.sin(np.linspace(0, math.pi, rows))[:, None] ** 0.7
    # A few columns more, then cut: no visible line between two repetitions
    image = np.concatenate((image[:, -4:], image, image[:, :4]), 1)
    alpha = np.concatenate((alpha[:, -4:], alpha, alpha[:, :4]), 1)
    picture = shrink(image, alpha, (width + 64, height))
    return picture.subsurface((32, 0, width, height)).copy()


def create_palace() -> pygame.Surface:
    """Two giant cats made of stone in front of a palace, half buried"""
    canvas = create_soft_canvas(
        980, 700, (222, 164, 120), outline=(132, 72, 74), border=5
    )
    stone, dark, pale = (232, 176, 126), (184, 116, 94), (255, 218, 164)
    for width, y, height in ((520, 190, 420), (400, -60, 130), (250, -165, 110)):
        canvas.box(0, y, width, height, mix(stone, dark, 0.25), 8)
        canvas.box(0, y - height / 2 + 9, width + 30, 24, pale, 6)
        count = width // 62
        for index in range(count):
            x = (index - (count - 1) / 2) * 62
            canvas.box(x, y + 18, 26, height - 60, stone, 10)
            canvas.box(x - 7, y + 18, 7, height - 64, pale, 3, False)
    canvas.polygon([(-95, -222), (0, -310), (95, -222)], stone)
    canvas.polygon([(-95, -222), (0, -310), (0, -222)], pale, False)
    canvas.ellipse(0, -248, 34, 34, GOLD)
    canvas.box(0, 210, 130, 300, (96, 50, 74), 60)
    canvas.box(0, 222, 96, 290, (64, 34, 66), 46, False)
    for side in (-1, 1):
        _draw_statue(canvas, side, stone, dark, pale)
    image = canvas.get()
    # The sand at the bottom
    rng = np.random.default_rng(2)
    line = 300 + 16 * create_noise(rng, 1, 980, 130)[0]
    pixels = pygame.surfarray.pixels3d(image)
    alpha = pygame.surfarray.pixels_alpha(image)
    deep = np.arange(700)[None] - line[:, None] - 350
    sand = np.clip(deep / 3, 0, 1)[..., None]
    pixels[:] = pixels + (rgb((250, 196, 124)) - pixels) * sand
    alpha[:] = np.maximum(alpha, 255 * np.clip(1.0 * (deep > 0), 0, 1))
    fade = np.clip((np.minimum(np.arange(980), 979 - np.arange(980))) / 90, 0, 1)
    alpha[:] = alpha * np.where(deep > -8, fade[:, None], 1)
    del pixels, alpha
    return image


def _draw_statue(canvas, side: int, stone, dark, pale) -> None:
    """Sitting cat, with a golden collar"""

    def at(points) -> list:
        return [(side * (330 + x), y) for x, y in points]

    body = [(-64, -60), (-92, 60), (-100, 340), (104, 340), (112, 180), (76, 40)]
    body += [(50, -60)]
    draw_shape(canvas, at(smooth_curve(body, 6, True)), stone)
    shade = [(40, -40), (70, 40), (104, 180), (98, 340), (44, 340), (50, 120)]
    canvas.polygon(at(smooth_curve(shade, 6, True)), dark, False)
    canvas.box(side * 284, 230, 56, 240, stone, 22)
    canvas.box(side * 350, 240, 50, 240, stone, 22)
    for x in (-62, 52):
        ear = [(x - 30, -196), (x + (-12 if x < 0 else 12), -290), (x + 32, -206)]
        draw_shape(canvas, at(ear), stone)
        canvas.polygon(
            at([(x - 12, -208), (x + (-9 if x < 0 else 9), -262), (x + 14, -208)]),
            dark,
            False,
        )
    canvas.ellipse(side * 325, -140, 200, 168, stone)
    canvas.ellipse(side * 325 - 30, -172, 90, 60, pale, 0, False)
    for x in (-42, 34):
        eye = [(x - 26, -142), (x, -158), (x + 26, -142), (x, -128)]
        canvas.polygon(at(smooth_curve(eye, 4, True)), (70, 40, 66), False)
        canvas.ellipse(side * (330 + x), -143, 15, 22, GOLD, 0, False)
    canvas.polygon(at([(-14, -112), (6, -112), (-4, -100)]), dark, False)
    for x in (-18, 10):
        canvas.line(*at([(-4, -100), (x, -88)]), dark, 4)
    canvas.box(side * 324, -44, 150, 30, GOLD, 12)
    for x in range(-50, 56, 25):
        canvas.ellipse(side * (324 + x), -44, 13, 16, TEAL, 0, False)
    crack = [(-50, 30), (-38, 66), (-52, 90), (-36, 128)]
    for start, end in zip(crack, crack[1:]):
        canvas.line(*at([start, end]), dark, 5)


# Oasis


def create_palm(height: int, seed: int, sway: float) -> pygame.Surface:
    """sway: -1 to 1"""
    canvas = create_soft_canvas(360, height + 130, (84, 160, 96), outline=INK, border=3)
    rng = random.Random(seed)
    bottom, top = (height + 130) / 2 - 6, -(height + 130) / 2 + 130
    lean = rng.uniform(-40, 40) + 9 * sway
    line = smooth_curve(
        [(0, bottom), (-0.3 * lean, (bottom + top) / 2), (lean, top)], 12
    )
    for index, (x, y) in enumerate(line):
        size = 30 - 12 * index / len(line)
        canvas.ellipse(x, y, size, 18, (168, 112, 78))
        canvas.ellipse(x - 5, y - 2, size / 3, 8, (214, 162, 112), 0, False)
    x, y = lean, top
    greens = (52, 128, 92), (88, 172, 96), (150, 206, 104)
    angles = (200, 340, 170, 10, 225, 315, 250, 290)
    for index, angle in enumerate(angles):
        turn = math.radians(angle + 6 * sway)
        far = rng.uniform(112, 140)
        tip = x + far * math.cos(turn), y + 0.55 * far * math.sin(turn) + 42
        middle = x + 0.55 * far * math.cos(turn), y + 0.8 * far * math.sin(turn) - 16
        curve = smooth_curve([(x, y), middle, tip], 8)
        green = greens[0 if index < 2 else 1 + (index > 5)]
        for step, (px, py) in enumerate(curve[1:-1], 1):
            size = 34 * math.sin(math.pi * (0.2 + 0.75 * step / len(curve)))
            for way in (-0.55, 0.55):
                end = px + size * way + 8 * math.cos(turn), py + size
                canvas.line((px, py), end, mix(green, INK, 0.2 * (way > 0)), 9)
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, mix(green, WHITE, 0.25), 5)
    for side in (-1, 0, 1):
        canvas.ellipse(x + 13 * side, y + 16 + 5 * (side == 0), 15, 19, (216, 104, 50))
    return canvas.get()


def create_tent(color: Color, seed: int) -> pygame.Surface:
    canvas = create_soft_canvas(300, 210, color, outline=INK, border=4)
    pale, dark = mix(color, WHITE, 0.7), mix(color, INK, 0.35)
    tops = [(-70, -62), (30, -86)]
    roof = [(-136, 30), (-100, -18), tops[0], (-20, -50), tops[1], (84, -30), (138, 34)]
    wall = [(-120, 24), (-112, 92), (112, 92), (122, 26)]
    draw_shape(canvas, wall, dark)
    draw_shape(canvas, [(-30, 92), (-18, 10), (30, 2), (44, 92)], (255, 206, 110))
    canvas.polygon([(-8, 92), (0, 24), (18, 20), (24, 92)], (255, 240, 180), False)
    draw_shape(canvas, smooth_curve(roof, 5) + [(0, 40)], color)
    for index in range(5):
        x = -104 + 50 * index
        top = -18 - 24 * (index in (1, 3)) - 14 * (index == 2)
        points = [(x, top), (x + 14, top - 4), (x + 22, 36), (x - 6, 36)]
        canvas.polygon(points, pale, False)
    for index in range(10):
        _draw_pompom(canvas, -130 + 29 * index, 38, 13, (GOLD, TEAL, RED)[index % 3])
    for x, y in tops:
        canvas.line((x, y), (x, y - 20), INK, 6)
        canvas.ellipse(x, y - 21, 13, 13, GOLD)
    return canvas.get()


def create_pond(width: int, height: int) -> pygame.Surface:
    """Turquoise water, with the reflections of the palms"""
    columns, rows = width // 2, height // 2
    rng = np.random.default_rng(8)
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    rough = create_noise(rng, rows, columns, 50)
    away = np.sqrt((2 * x / columns - 1) ** 2 + (2 * y / rows - 1) ** 2) + 0.05 * rough
    edge = 1 - away
    image = _mix_rows((150, 236, 214), (16, 132, 160), np.clip(edge * 2.1, 0, 1))
    for place, size in ((0.28, 14), (0.5, 20), (0.7, 16)):  # Trunks and leaves
        wave = 5 * np.sin(y / 3.0)
        trunk = np.abs(x - place * columns - wave) < 3
        leaves = ((x - place * columns - wave) / (2.6 * size)) ** 2
        leaves = leaves + ((y - 0.55 * rows) / size) ** 2 < 1
        cover = (trunk & (y < 0.5 * rows)) | leaves
        cover = cv2.GaussianBlur(cover.astype(np.float32), (0, 0), 1.6) * 0.4
        image += (rgb((20, 92, 96)) - image) * cover[..., None]
    lines = create_noise(rng, rows * 3, columns, 13)[: 3 * rows : 3]
    glints = np.clip(lines * 3 - 1.7, 0, 1) * 0.8
    image += (255 - image) * glints[..., None]
    shore = np.clip(1 - np.abs(edge - 0.02) / 0.035, 0, 1)
    image += (rgb((255, 250, 226)) - image) * shore[..., None]
    wet = np.clip((edge + 0.1) / 0.1, 0, 1)
    sand = (edge < 0)[..., None]
    image = np.where(sand, np.array((196, 136, 92), np.float32), image)
    alpha = np.where(edge < 0, 0.55 * wet, 1.0)
    return shrink(image, alpha, (width, height))


def create_mirage() -> pygame.Surface:
    """A small oasis in the distance. Too beautiful..."""
    image = pygame.Surface((600, 460), pygame.SRCALPHA)
    image.fill((150, 220, 210, 0))
    for x, height, seed, size in (
        (60, 260, 1, 0.75),
        (300, 300, 2, 0.8),
        (190, 220, 3, 0.7),
    ):
        palm = create_palm(height, seed, 0.0)
        palm = pygame.transform.smoothscale_by(palm, size)
        image.blit(palm, (x - 70, 400 - palm.get_height()))
    image.blit(create_pond(480, 110), (20, 340))
    return image


# Night


def create_night(width: int, height: int) -> pygame.Surface:
    """Milky way above the dunes"""
    columns, rows = width // 2, height // 2
    rng = np.random.default_rng(6)
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    stops = np.array(((8, 12, 44), (20, 28, 86), (54, 58, 138), (120, 92, 160)), float)
    steps = np.linspace(0, 0.8, 4)
    ratio = np.arange(rows) / rows
    sky = np.stack([np.interp(ratio, steps, stops[:, k]) for k in range(3)], -1)
    image = sky[:, None].repeat(columns, 1).astype(np.float32)
    cloud = create_noise(rng, rows, columns, 60) + 0.6 * create_noise(
        rng, rows, columns, 24
    )
    cloud += 0.35 * create_noise(rng, rows, columns, 9)
    zoom = columns / 360
    across = (0.72 * x + 0.69 * (y - 250 * zoom) + 12 * cloud) / (62 * zoom)
    band = np.exp(-(across**2)) * np.clip(0.75 + 0.4 * cloud, 0, 1.3)
    image += (rgb((236, 196, 246)) - image) * (0.5 * band)[..., None]
    core = np.exp(-((across * 2.3) ** 2)) * np.clip(0.5 + 0.5 * cloud, 0, 1)
    image += (rgb((255, 236, 226)) - image) * (0.45 * core)[..., None]
    lane = np.exp(-(((across - 0.12) * 5) ** 2)) * np.clip(cloud + 0.2, 0, 1)
    image += (rgb((46, 34, 92)) - image) * (0.6 * lane)[..., None]
    picture = to_surface(image, (width, height))
    for _ in range(420):
        px, py = rng.uniform(0, width), rng.uniform(0, 0.72 * height)
        near = abs(0.72 * px / 2 + 0.69 * (py / 2 - 250 * zoom)) / (62 * zoom)
        if near > 1.3 and rng.random() < 0.45:
            continue
        light = rng.uniform(0.35, 1.0)
        under = picture.get_at((int(px), int(py)))[:3]
        color = mix(under, (255, 250, 236), light)
        size = 1 if light < 0.85 else 2
        pygame.draw.circle(picture, color, (px, py), size * zoom + 0.4)
    return picture


def create_moon(size: int) -> pygame.Surface:
    """With a wide halo: the moon is a third of the image"""
    half = size // 2
    rng = np.random.default_rng(1)
    y, x = np.mgrid[:half, :half].astype(np.float32) - half / 2
    distance = np.sqrt(x * x + y * y)
    radius = half / 3
    spots = create_noise(rng, half, half, 0.16 * half)
    spots += 0.5 * create_noise(rng, half, half, 0.06 * half)
    image = _mix_rows((255, 248, 220), (232, 206, 176), np.clip(0.9 * spots, 0, 1))
    limb = np.clip(distance / radius, 0, 1) ** 4
    image += (rgb((255, 226, 170)) - image) * (0.35 * limb)[..., None]
    inside = np.clip(radius - distance + 0.5, 0, 1)
    halo = np.clip(1 - (distance - radius) / (half / 2 - radius), 0, 1) ** 2.4
    glow = np.array((255, 224, 190), np.float32)
    image = glow + (image - glow) * inside[..., None]
    return shrink(image, np.maximum(inside, 0.5 * halo), (size, size))


def ridge_height(x):
    """Of the last dune, from 0 to 1. x in pixels: number or array"""
    wave = 0.5 + 0.5 * np.sin(x / 420 + 0.4)
    return 0.72 * wave + 0.12 * np.sin(x / 150)


def create_ridge(width: int, height: int) -> pygame.Surface:
    """Blue sand at night"""
    columns, rows = width // 2, height // 2
    x = np.arange(columns, dtype=np.float32)[None]
    y = np.arange(rows, dtype=np.float32)[:, None]
    surface = 75 * (1 - ridge_height(2 * x)) + 12
    deep = y - surface
    noise = create_noise(np.random.default_rng(4), rows, columns, 70)
    waves = np.sin((deep + 0.14 * x + 10 * noise) / (2.0 + 0.012 * y))
    image = _mix_rows((70, 62, 132), (20, 20, 62), np.clip(deep / 220, 0, 1))
    image *= (1 + 0.07 * waves * np.clip(deep / 30, 0, 1))[..., None]
    folds = np.clip(np.sin(x / 130 + deep / 90 + 1) * 2, 0, 1) * np.clip(
        deep / 60, 0, 1
    )
    image *= (1 - 0.25 * folds)[..., None]
    rim = np.clip(1 - np.abs(deep - 1) / 2.5, 0, 1)
    image += (rgb((255, 226, 200)) - image) * (0.8 * rim)[..., None]
    return shrink(image, np.clip(deep + 1, 0, 1), (width, height))


def create_silhouette(image: pygame.Surface, size: float) -> pygame.Surface:
    """Dark blue, with a bit of the real colors"""
    image = image.copy()
    image.fill((52, 44, 90, 255), special_flags=pygame.BLEND_RGBA_MULT)
    image.fill((14, 10, 40, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return pygame.transform.smoothscale_by(image, size)


def create_glow(size: int, color: Color, power: float = 0.7) -> pygame.Surface:
    y, x = np.mgrid[:64, :64].astype(np.float32) - 31.5
    light = np.clip(1 - np.sqrt(x * x + y * y) / 31, 0, 1) ** 1.8
    image = np.broadcast_to(np.array(color, np.float32), (64, 64, 3))
    return shrink(image, power * light, (size, size))


def create_fire(phase: float) -> pygame.Surface:
    canvas = create_soft_canvas(110, 130, (255, 170, 60), outline=INK, border=3)
    for lean in (-16, 16):
        stroke(canvas, [(-30, 50 + lean / 4), (30, 50 - lean / 4)], (110, 66, 60), 12)
    for size, color in ((1.0, (250, 110, 50)), (0.68, (255, 180, 60)), (0.36, CREAM)):
        sway = 9 * math.sin(2 * math.pi * phase + 3 * size)
        points = [(-30 * size, 36), (-26 * size, 6), (-8 * size + sway / 2, -22 * size)]
        points += [(sway, 42 - 92 * size), (16 * size, -12 * size), (30 * size, 12)]
        points += [(26 * size, 38)]
        canvas.polygon(smooth_curve(points, 5, True), color, False)
    return canvas.get()


def create_together(works: Sequence[Callable]) -> List[pygame.Surface]:
    """Numpy and OpenCV can use several processors at the same time"""
    with ThreadPoolExecutor(3) as pool:
        return [work.result() for work in [pool.submit(work) for work in works]]

"""Young royal tiger, and a palace of Bengal from the late afternoon to the night"""

import math
import random
from typing import List

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.unicorn_sprites import draw_stroke, mix, smooth_curve
from quatro.graphics.canvas import Canvas
from quatro.graphics.flight_view import Ground, Sky

INK = (64, 34, 44)
ORANGE, LIGHT, CREAM = (246, 146, 48), (255, 182, 88), (255, 242, 218)
STRIPE = (58, 34, 40)
GOLD, SHINE = (250, 192, 62), (255, 236, 150)
TERRACOTTA, BRICK, DEEP = (206, 104, 68), (176, 78, 56), (132, 52, 50)
MARBLE = (252, 236, 212)
MARIGOLDS = ((255, 158, 28), (255, 206, 52), (244, 112, 30))
CLEAR = (0, 0, 0, 0)
# Golden afternoon, dusk, night
HAZES = ((255, 212, 150), (226, 138, 152), (44, 48, 116))
TINTS = ((255, 246, 228), (238, 190, 206), (132, 138, 208))
TIGER_SIZE = 300, 360
TIGER_FEET = 150  # Below the middle of the picture
PHASES = 8
RESOLUTION, GROUND_START = 1.5, -240.0


# Tiger


def _tail(canvas, x, y, wave: float, up: float) -> None:
    points = smooth_curve(
        [
            (x, y),
            (x + 34 + 8 * wave, y - 2 - 20 * up),
            (x + 58 + 12 * wave, y - 42 - 24 * up),
            (x + 44 + 30 * wave, y - 88 - 28 * up),
        ],
        7,
    )
    draw_stroke(canvas, points, INK, 25)
    draw_stroke(canvas, points, ORANGE, 18)
    for index in (5, 9, 13, 17):
        draw_stroke(canvas, points[index : index + 2], STRIPE, 18)
    draw_stroke(canvas, points[-3:], STRIPE, 19)


def _garland(canvas, x, y, width, drop, size=12) -> None:
    count = max(4, int(width / size * 1.25))
    for index in range(count + 1):
        ratio = index / count
        px = x + (ratio - 0.5) * width
        py = y + 4 * drop * ratio * (1 - ratio)
        canvas.ellipse(px, py, size, size, MARIGOLDS[index % 3], outlined=False)
        canvas.ellipse(
            px - 1, py - 2, size / 2.6, size / 2.6, (255, 232, 120), 0, False
        )


def _back_head(canvas, x, y) -> None:
    for side in (-1, 1):
        canvas.ellipse(x + side * 42, y - 40, 42, 44, STRIPE)
        canvas.ellipse(x + side * 42, y - 43, 19, 20, CREAM, outlined=False)
        canvas.polygon(
            [(x + side * 40, y + 2), (x + side * 76, y + 22), (x + side * 34, y + 40)],
            CREAM,
        )
    canvas.ellipse(x, y, 122, 106, ORANGE)
    canvas.ellipse(x, y - 16, 86, 54, LIGHT, outlined=False)
    for side in (-1, 1):
        for dy, length in ((-26, 22), (-6, 28), (14, 24)):
            start = (x + side * 56, y + dy + 4)
            points = [
                start,
                (x + side * (56 - length), y + dy),
                (x + side * 22, y + dy),
            ]
            canvas.polygon(
                [(start[0], start[1] - 6), *points[1:], start], STRIPE, False
            )
    for dy in (-44, -30, -16):
        canvas.ellipse(x, y + dy, 24 - abs(dy + 30) / 3, 7, STRIPE, outlined=False)


def create_tiger(phase: float, pose: str = "run") -> pygame.Surface:
    """Seen from behind. pose: run, jump, sneak or roar"""
    canvas = Canvas(*TIGER_SIZE, INK, 4)
    angle = math.tau * phase
    bob = -7 * abs(math.sin(angle)) if pose == "run" else 0
    low = 42 if pose == "sneak" else 0
    wide = 1.16 if low else 1.0
    body = 52 + bob + low
    for front in (True, False):
        for side in (-1, 1):
            shift = angle + (0 if side > 0 else math.pi) + (math.pi if front else 0)
            lift = 30 * max(0.0, math.sin(shift))
            x = side * (40 if front else 52) * wide
            if pose == "jump":
                lift, x = (58, side * 74) if front else (4, side * 46)
            elif pose == "roar":
                lift = 0
            elif low:
                lift *= 0.35
            foot = TIGER_FEET - 16 - lift - (10 if front else 0)
            top = body + (-26 if front else 20)
            color = (222, 122, 40) if front else ORANGE
            points = smooth_curve([(x * 0.8, top), (x * 1.08, foot - 24), (x, foot)], 5)
            draw_stroke(canvas, points, INK, 48 if not front else 38)
            draw_stroke(canvas, points, color, 40 if not front else 30)
            canvas.ellipse(x, foot + 6, 50, 27, CREAM if not front else LIGHT)
            for step in (4, 7):
                px, py = points[step]
                canvas.ellipse(px + side * 11, py, 20, 7, STRIPE, side * 18, False)
            if pose == "jump" and not front:  # Pads
                canvas.ellipse(x, foot + 7, 20, 13, (236, 140, 140), outlined=False)
        if front:
            head = -58 + 1.4 * bob + 1.25 * low - (20 if pose == "roar" else 0)
            canvas.ellipse(0, body - 46 + low * 0.3, 128 * wide, 128, ORANGE)
            _back_head(canvas, 0, head)
            _garland(canvas, 0, head + 42, 128, 15, 17)
    canvas.ellipse(0, body, 162 * wide, 138 - low * 0.5, ORANGE)
    canvas.ellipse(0, body - 20, 112 * wide, 76, LIGHT, outlined=False)
    for side in (-1, 1):
        for dy, length in ((-40, 34), (-18, 44), (6, 42), (30, 32)):
            edge = 79 * wide * math.sqrt(max(0.1, 1 - (dy / 70) ** 2))
            canvas.polygon(
                [
                    (side * edge, body + dy - 6),
                    (side * (edge - length), body + dy + 7),
                    (side * edge, body + dy + 7),
                ],
                STRIPE,
                False,
            )
    for dy in (-46, -30, -14):
        canvas.ellipse(0, body + dy, 34, 8, STRIPE, outlined=False)
    canvas.ellipse(0, body + 44, 62, 40, CREAM, outlined=False)
    _tail(canvas, 0, body + 12, math.sin(angle), 1.0 if pose == "roar" else 0.3)
    return canvas.get()


def create_resting(happy: bool) -> pygame.Surface:
    """Facing us, on a pile of cushions"""
    canvas = Canvas(560, 420, INK, 4)
    for x, y, width, color in (
        (-120, 160, 250, (196, 50, 96)),
        (120, 160, 250, (34, 132, 140)),
        (0, 118, 330, (250, 180, 54)),
        (0, 84, 400, (132, 62, 156)),
    ):
        canvas.box(x, y, width, 62, color, 29)
        canvas.box(x, y - 14, width - 60, 7, mix(color, CREAM, 0.5), 3, False)
        for side in (-1, 1):
            canvas.ellipse(x + side * width / 2, y, 17, 17, GOLD)
    _tail(canvas, 134, 46, 0.5, 0.2)
    canvas.ellipse(50, 18, 250, 106, ORANGE)
    for x in (20, 54, 88, 122, 150):
        canvas.polygon([(x - 8, -32), (x + 8, -30), (x + 4, 16)], STRIPE, False)
    for x in (-104, 22):
        canvas.ellipse(x, 56, 92, 42, ORANGE)
        canvas.ellipse(x - 16, 60, 52, 32, CREAM, outlined=False)
    x, y = -40, -50
    for side in (-1, 1):
        canvas.ellipse(x + side * 62, y - 62, 56, 58, ORANGE)
        canvas.ellipse(x + side * 62, y - 58, 30, 32, (255, 198, 190), outlined=False)
        canvas.ellipse(x + side * 74, y + 28, 60, 56, CREAM)
    canvas.ellipse(x, y, 178, 154, ORANGE)
    for side in (-1, 1):
        canvas.ellipse(x + side * 38, y - 22, 44, 40, CREAM, outlined=False)
        canvas.ellipse(x + side * 24, y + 36, 62, 50, CREAM, outlined=False)
        for dy in (-16, 6, 28):
            edge = x + side * 86
            canvas.polygon(
                [(edge, y + dy), (edge - side * 32, y + dy + 5), (edge, y + dy + 12)],
                STRIPE,
                False,
            )
        eye = x + side * 37
        if happy:
            curve = [(eye - 15, y - 8), (eye, y - 20), (eye + 15, y - 8)]
            draw_stroke(canvas, smooth_curve(curve, 5), STRIPE, 6)
        else:
            canvas.ellipse(eye, y - 13, 27, 32, STRIPE, outlined=False)
            canvas.ellipse(eye - 5, y - 20, 10, 11, CREAM, outlined=False)
        canvas.ellipse(x + side * 62, y + 24, 26, 15, (255, 170, 140), outlined=False)
    for dy, width in ((-62, 50), (-48, 36), (-35, 20)):
        canvas.ellipse(x, y + dy, width, 8, STRIPE, outlined=False)
    canvas.polygon([(x - 15, y + 14), (x + 15, y + 14), (x, y + 30)], (232, 104, 112))
    smile = [(x - 26, y + 40), (x - 10, y + 48), (x, y + 32), (x + 10, y + 48)]
    draw_stroke(canvas, smooth_curve(smile + [(x + 26, y + 40)], 4), STRIPE, 4)
    _garland(canvas, x, y + 66, 150, 15, 20)
    return canvas.get()


def create_monkey(up: bool) -> pygame.Surface:
    canvas = Canvas(170, 210, INK, 4)
    fur, face = (160, 110, 82), (250, 212, 176)
    tail = smooth_curve([(30, 70), (70, 60), (66, 10), (48, 14)], 6)
    draw_stroke(canvas, tail, INK, 15)
    draw_stroke(canvas, tail, fur, 9)
    for side in (-1, 1):
        hand = (side * 62, -58) if up else (side * 44, 62)
        draw_stroke(canvas, [(side * 26, 20), hand], INK, 21)
        draw_stroke(canvas, [(side * 26, 20), hand], fur, 14)
        canvas.ellipse(side * 26, 88, 40, 22, face)
    canvas.ellipse(0, 46, 78, 88, fur)
    canvas.ellipse(0, 52, 46, 58, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 44, -26, 32, 34, face)
    canvas.ellipse(0, -30, 86, 80, fur)
    canvas.ellipse(0, -18, 62, 52, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 14, -26, 11, 15, STRIPE, outlined=False)
    smile = smooth_curve([(-14, -8), (0, 2), (14, -8)], 5)
    draw_stroke(canvas, smile, STRIPE, 4)
    _garland(canvas, 0, 10, 62, 10, 12)
    return canvas.get()


# Palace


def _rosette(canvas, x, y, size, color, heart) -> None:
    for index in range(8):
        turn = math.tau * index / 8
        px, py = x + 0.32 * size * math.cos(turn), y + 0.32 * size * math.sin(turn)
        canvas.ellipse(px, py, 0.32 * size, 0.32 * size, color, outlined=False)
    canvas.ellipse(x, y, 0.34 * size, 0.34 * size, heart, outlined=False)


def _bangla_roof(canvas, y, width, height, color) -> None:
    """Curved like the roof of a cottage: the corners hang down"""
    half = width / 2

    def curve(shift, rise):
        return [
            (half * i / 12, y + shift - rise * (1 - (i / 12) ** 2))
            for i in range(-12, 13)
        ]

    top = curve(-height * 0.25, height)
    bottom = curve(height * 0.25, height * 0.62)
    canvas.polygon(top + bottom[::-1], color)
    for ratio in (0.3, 0.55, 0.8):
        line = [
            (a[0], a[1] + (b[1] - a[1]) * ratio) for a, b in zip(top[1:-1], bottom[1:])
        ]
        draw_stroke(canvas, line, mix(color, DEEP, 0.4), 3)
    draw_stroke(canvas, bottom, GOLD, 7)
    draw_stroke(canvas, top, mix(color, CREAM, 0.4), 5)
    for x in (-0.3, 0, 0.3):
        peak = y - height * 0.25 - height * (1 - (2 * x) ** 2)
        canvas.ellipse(x * width, peak - 8, 20, 20, GOLD)
        canvas.polygon(
            [
                (x * width - 5, peak - 16),
                (x * width + 5, peak - 16),
                (x * width, peak - 38),
            ],
            GOLD,
        )


def _scallops(canvas, x, half, spring, rise, floor, color) -> None:
    """Opening of an arcade, with its lobes"""
    curve = []
    for index in range(9):
        turn = math.pi * index / 8
        curve.append((x - half * math.cos(turn), spring - rise * math.sin(turn) ** 0.9))
    lobe = half * 0.47
    for grow, tint in ((0.1 * half, MARBLE), (0.04 * half, GOLD), (0, color)):
        shape = [(x - half - grow, floor), *curve, (x + half + grow, floor)]
        if grow == 0:
            shape[0], shape[-1] = (x - half, floor), (x + half, floor)
        canvas.polygon(shape, tint, outlined=False)
        canvas.box(
            x, (floor + spring) / 2, 2 * (half + grow), floor - spring, tint, 0, False
        )
        for px, py in curve:
            size = lobe + 2 * grow
            canvas.ellipse(px * 0.94 + x * 0.06, py, size, size, tint, outlined=False)


def create_arch(style: int) -> pygame.Surface:
    """3 pixels per unit: 200 x 260 units"""
    canvas = Canvas(600, 780, INK, 3)
    wall = (TERRACOTTA, (222, 142, 92))[style]
    canvas.box(0, 90, 560, 604, wall, 0)
    for side in (-1, 1):
        for row in range(11):  # Reliefs
            y = -176 + 52 * row
            canvas.box(side * 254, y, 42, 42, mix(wall, DEEP, 0.45), 5, False)
            _rosette(canvas, side * 254, y, 38, mix(wall, CREAM, 0.4), GOLD)
        canvas.box(side * 207, 190, 40, 400, MARBLE, 6)
        for y in (30, 120, 210, 300):
            canvas.box(side * 207, y, 50, 13, GOLD, 5, False)
    for index in range(-4, 5):
        _rosette(canvas, index * 54, -182, 44, mix(wall, CREAM, 0.5), GOLD)
    canvas.box(0, -148, 548, 8, GOLD, 2, False)
    _scallops(canvas, 0, 174, 36, 130, 390, CLEAR)
    _bangla_roof(canvas, -215, 596, 110, (BRICK, (60, 128, 134))[style])
    return canvas.get()


def create_pavilion(style: int) -> pygame.Surface:
    canvas = Canvas(420, 400, INK, 3)
    wall = (MARBLE, TERRACOTTA)[style]
    canvas.box(0, 90, 360, 220, wall, 0)
    canvas.box(0, 192, 400, 18, BRICK, 2)
    for x in (-116, 0, 116):
        _scallops(canvas, x, 38, 70, 36, 182, (112, 52, 66))
        canvas.ellipse(x, 120, 22, 30, (255, 214, 110), outlined=False)
    for index in range(-5, 6):
        _rosette(canvas, index * 32, 4, 26, mix(wall, DEEP, 0.4), GOLD)
    _bangla_roof(canvas, -24, 416, 84, (BRICK, (54, 122, 130))[style])
    canvas.box(0, -122, 130, 42, wall, 0)
    _bangla_roof(canvas, -134, 170, 36, (BRICK, (54, 122, 130))[style])
    return canvas.get()


def create_column() -> pygame.Surface:
    canvas = Canvas(70, 420, INK, 3)
    canvas.box(0, 0, 32, 380, MARBLE, 4)
    canvas.box(-8, 0, 7, 360, (255, 252, 240), 3, False)
    for y in (-198, 198):
        canvas.box(0, y, 60, 20, TERRACOTTA, 4)
    for y in (-176, -60, 60, 172):
        canvas.box(0, y, 42, 14, GOLD, 5)
    return canvas.get()


def create_tree(kind: int) -> pygame.Surface:
    """Mango or banana"""
    canvas = Canvas(400, 480, (38, 72, 52), 3)
    rng = random.Random(kind)
    if kind == 0:
        canvas.polygon([(-20, 236), (-12, 20), (14, 20), (26, 236)], (132, 88, 66))
        greens = (44, 112, 66), (72, 150, 74), (126, 186, 86)
        for layer, green in enumerate(greens):
            for index in range(13):
                turn = index * 2.4
                far = 130 * math.sqrt(index / 13) * (1 - 0.12 * layer)
                x, y = far * math.cos(turn), -80 + 0.8 * far * math.sin(turn)
                size = 105 - 26 * layer
                shift = 15 * layer
                canvas.ellipse(
                    x - shift, y - shift, size, size * 0.8, green, 0, layer == 0
                )
        for _ in range(15):
            x, y = rng.uniform(-130, 130), rng.uniform(-130, 10)
            canvas.ellipse(x, y, 19, 27, (255, 184, 60), 15, outlined=False)
            canvas.ellipse(x + 3, y + 4, 9, 13, (246, 112, 66), 15, outlined=False)
        return canvas.get()
    canvas.polygon([(-18, 236), (-12, -40), (12, -40), (20, 236)], (152, 170, 92))
    for angle in (200, 340, 225, 315, 250, 290, 270):
        turn = math.radians(angle)
        tip = 180 * math.cos(turn), -40 + 180 * math.sin(turn) + 46 * abs(
            math.cos(turn)
        )
        middle = 100 * math.cos(turn), -60 + 140 * math.sin(turn)
        across = -math.sin(turn) * 30, math.cos(turn) * 30
        left = (middle[0] - across[0], middle[1] - across[1])
        right = (middle[0] + across[0], middle[1] + across[1])
        shape = smooth_curve([(0, -40), left, tip, right], 6, True)
        canvas.polygon(shape, (78, 158, 82) if angle % 2 else (104, 184, 88))
        draw_stroke(
            canvas, smooth_curve([(0, -40), middle, tip], 6), (186, 222, 120), 5
        )
    for index in range(7):
        canvas.ellipse(-22 + 7 * index, 2 + 7 * (index % 3), 13, 34, (255, 214, 70), 12)
    return canvas.get()


def create_peacock(opening: float) -> pygame.Surface:
    """Facing us. opening: 0 to 1, of the tail"""
    canvas = Canvas(320, 260, (22, 52, 84), 3)
    foot = 84
    for length, count in ((172, 13), (136, 11), (98, 9)):
        length *= 0.45 + 0.55 * opening
        for index in range(count):
            turn = (index / (count - 1) - 0.5) * math.pi * 1.06 * max(opening, 0.05)
            x, y = math.sin(turn) * length, foot - math.cos(turn) * length
            canvas.line((0, foot - 20), (x, y), (36, 142, 104), 9)
            size = 15 + 16 * opening
            canvas.ellipse(x, y, size * 1.25, size * 1.45, (58, 174, 106), 0, False)
            canvas.ellipse(x, y, size * 0.95, size, (250, 200, 76), 0, False)
            canvas.ellipse(x, y + 1, size * 0.66, size * 0.7, (34, 180, 208), 0, False)
            canvas.ellipse(x, y + 2, size * 0.36, size * 0.38, (34, 44, 130), 0, False)
    for side in (-1, 1):
        canvas.line((side * 9, 90), (side * 10, 124), (226, 160, 80), 5)
    canvas.ellipse(0, 70, 56, 68, (30, 92, 196))
    neck = smooth_curve([(0, 58), (-4, 20), (0, -14)], 6)
    draw_stroke(canvas, neck, (22, 52, 84), 29)
    draw_stroke(canvas, neck, (38, 112, 220), 23)
    canvas.ellipse(0, -18, 36, 34, (38, 112, 220))
    for side in (-1, 1):
        canvas.ellipse(side * 9, -20, 12, 13, CREAM, outlined=False)
        canvas.ellipse(side * 9, -19, 6, 8, INK, outlined=False)
    canvas.polygon([(-5, -12), (5, -12), (0, 0)], GOLD, outlined=False)
    for dx in (-12, 0, 12):
        canvas.line((0, -34), (dx, -52), (38, 112, 220), 3)
        canvas.ellipse(dx, -54, 8, 8, (34, 200, 208), outlined=False)
    return canvas.get()


def create_lamp(lit: bool) -> pygame.Surface:
    """Small oil lamp"""
    canvas = Canvas(90, 100, INK, 3)
    if lit:
        canvas.polygon(
            smooth_curve([(-12, 14), (-8, -12), (0, -40), (8, -12), (12, 14)], 5),
            (255, 176, 60),
            False,
        )
        canvas.ellipse(0, 2, 12, 24, (255, 252, 214), outlined=False)
    bowl = [(-38, 12), (38, 12), (22, 42), (-22, 42)]
    canvas.polygon(bowl, (214, 110, 62))
    canvas.ellipse(0, 13, 74, 12, GOLD if lit else (150, 84, 66), outlined=False)
    return canvas.get()


def create_bell() -> pygame.Surface:
    canvas = Canvas(110, 120, (150, 84, 40), 4)
    canvas.ellipse(0, 40, 24, 22, (236, 150, 50))
    shape = [(-44, 34), (-30, 8), (-25, -24), (0, -42), (25, -24), (30, 8), (44, 34)]
    canvas.polygon(smooth_curve(shape, 6), GOLD)
    canvas.box(-11, -6, 9, 40, SHINE, 4, False)
    canvas.ellipse(0, -46, 18, 16, GOLD)
    _garland(canvas, 0, 26, 76, 5, 11)
    return canvas.get()


def create_cushions() -> pygame.Surface:
    canvas = Canvas(420, 170, INK, 4)
    for x, y, width, color in (
        (-100, 48, 200, (206, 52, 98)),
        (100, 48, 200, (30, 138, 146)),
        (0, 2, 230, (252, 184, 58)),
        (0, -38, 150, (142, 66, 166)),
    ):
        canvas.box(x, y, width, 52, color, 25)
        canvas.box(x, y - 11, width - 50, 7, mix(color, CREAM, 0.5), 3, False)
        for side in (-1, 1):
            canvas.ellipse(x + side * width / 2, y, 16, 16, GOLD)
    return canvas.get()


def create_fountain() -> pygame.Surface:
    canvas = Canvas(420, 230, INK, 4)
    canvas.ellipse(0, 72, 390, 74, MARBLE)
    canvas.ellipse(0, 62, 340, 46, (74, 190, 206), outlined=False)
    canvas.box(0, 34, 34, 60, MARBLE, 8)
    canvas.ellipse(0, 6, 140, 32, MARBLE)
    for side in (-1, 1):
        for far in (36, 70, 110):
            arc = [(0, -40), (side * far * 0.6, -86 + far * 0.3), (side * far, 56)]
            draw_stroke(canvas, smooth_curve(arc, 8), (196, 240, 255), 7)
    for index in range(9):
        x = -150 + 37 * index
        canvas.ellipse(x, 90, 17, 17, MARIGOLDS[index % 3], outlined=False)
    return canvas.get()


def create_curtain(side: int) -> pygame.Surface:
    """Half of it: 60 x 105 units"""
    canvas = Canvas(240, 420, (110, 24, 70), 3)
    colors = ((214, 46, 104), (238, 84, 126), (186, 34, 92))
    for index in range(6):
        x = -100 + 40 * index
        low = 178 + 12 * math.sin(index * 2.1)
        fold = [
            (x - 21, -204),
            (x + 21, -204),
            (x + 23, low),
            (x, low + 11),
            (x - 23, low),
        ]
        canvas.polygon(fold, colors[index % 3], outlined=False)
        canvas.ellipse(x, low + 6, 15, 17, GOLD, outlined=False)
        for y in range(-150, 150, 62):
            _rosette(canvas, x, y + 30 * (index % 2), 25, (255, 196, 90), CREAM)
    canvas.box(0, 158, 236, 9, GOLD, 3, False)
    canvas.box(0, -200, 240, 16, GOLD, 5)
    return pygame.transform.flip(canvas.get(), side > 0, False)


def create_swag() -> pygame.Surface:
    """Marigolds hanging between the columns"""
    canvas = Canvas(480, 170, INK, 2)
    for x in (-160, 0, 160):
        _garland(canvas, x, -70, 160, 62, 20)
    for x in (-236, -80, 80, 236):
        for index in range(6):
            color = MARIGOLDS[index % 3]
            canvas.ellipse(x * 0.97, -70 + 20 * index, 20, 20, color, outlined=False)
    return canvas.get()


def create_lotus() -> pygame.Surface:
    canvas = Canvas(130, 90, (150, 60, 110), 2)
    canvas.ellipse(0, 28, 124, 30, (62, 150, 96), outlined=False)
    for angle in (-62, 62, -36, 36, 0):
        x = 30 * math.sin(math.radians(angle))
        color = (255, 178, 208) if angle else (255, 214, 228)
        canvas.ellipse(x, 2 + abs(angle) / 6, 23, 56, color, -angle)
    return canvas.get()


def create_glow(size=128, strength=150) -> pygame.Surface:
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    half = size // 2
    for radius in range(half, 0, -1):
        alpha = int(strength * (1 - radius / half) ** 2)
        pygame.draw.circle(image, (255, 184, 84, alpha), (half, half), radius)
    return image


# Ground and sky


def _bgr(color) -> tuple:
    return color[2], color[1], color[0], 255


def _paint_room(rows: int, columns: int) -> np.ndarray:
    """Floor between two arches: repeated"""
    tile = np.zeros((rows, columns, 4), np.uint8)
    tile[:] = _bgr((136, 168, 84))
    r, middle = RESOLUTION, columns / 2
    noise = np.random.default_rng(2).integers(-9, 9, (rows // 4, columns // 4))
    noise = cv2.resize(noise.astype(np.float32), (columns, rows))[..., None]
    tile[..., :3] = np.clip(tile[..., :3] + noise, 0, 255)

    def box(x, z, width, depth, color):
        for side in (-1, 1):
            a = round(middle + (side * x - width / 2) * r), round(z * r)
            b = round(middle + (side * x + width / 2) * r), round((z + depth) * r)
            cv2.rectangle(tile, a, b, _bgr(color), -1)

    def flower(x, z, size, color=(255, 255, 250)):
        """Alpona: painted with rice"""
        for side in (-1, 1):
            center = middle + side * x * r, z * r
            for index in range(8):
                turn = math.tau * index / 8
                place = [
                    round(c + 0.6 * size * r * f(turn))
                    for c, f in zip(center, (math.cos, math.sin))
                ]
                axes = round(0.36 * size * r), round(0.16 * size * r)
                turn = math.degrees(turn)
                cv2.ellipse(
                    tile, place, axes, turn, 0, 360, _bgr(color), 1, cv2.LINE_AA
                )
            center = [round(c) for c in center]
            for radius in (0.18, 1.05):
                radius = round(radius * size * r)
                cv2.circle(tile, center, radius, _bgr(color), 1, cv2.LINE_AA)

    box(0, 0, 148, 240, (214, 160, 112))
    box(64, 0, 6, 240, (176, 92, 70))
    box(0, 0, 116, 240, (190, 84, 62))
    box(0, 0, 92, 240, (244, 226, 200))
    for row in range(8):
        for column in range(-1, 2):
            if (row + column) % 2:
                tint = (232, 202, 172)
                x = middle + 30 * column * r
                a = round(x - 15 * r), round(row * 30 * r)
                b = round(x + 15 * r), round((row * 30 + 30) * r)
                cv2.rectangle(tile, a, b, _bgr(tint), -1)
    for z in range(10, 240, 20):
        flower(52, z, 5)
    box(0, 84, 70, 72, (190, 84, 62))
    flower(0, 120, 30)
    flower(0, 120, 16, (255, 220, 130))
    for z in (20, 220):
        flower(0, z, 12, (200, 96, 66))
    box(124, 34, 92, 172, (250, 232, 206))
    box(124, 40, 80, 160, (46, 150, 168))
    box(124, 48, 66, 144, (62, 176, 188))
    for index in range(12):
        z = 50 + 12 * index
        for side in (-1, 1):
            x = middle + (side * 124 + 24 * math.sin(index * 2.3)) * r
            a, b = (round(x - 12), round(z * r)), (round(x + 12), round(z * r))
            cv2.line(tile, a, b, _bgr((150, 222, 220)), 1, cv2.LINE_AA)
    return tile


def get_mood(progress):
    """0: golden afternoon, 1: dusk, 2: night"""
    return np.interp(progress, (0.14, 0.42, 0.52, 0.78), (0, 1, 1, 2))


def create_ground(length: float) -> Ground:
    room, columns = round(240 * RESOLUTION), round(600 * RESOLUTION)
    tile = _paint_room(room, columns)
    count = math.ceil((length + 1500 - GROUND_START) / 240)
    image = np.tile(tile, (count, 1, 1))
    for index in range(0, len(image), 24):
        z = GROUND_START + index / RESOLUTION
        mood = get_mood(z / length)
        tint = [np.interp(mood, (0, 1, 2), [t[k] for t in TINTS]) for k in (2, 1, 0)]
        part = image[index : index + 24]
        cv2.multiply(part, (*[t / 255 for t in tint], 1.0), dst=part)
    return Ground(image, GROUND_START, RESOLUTION)


def create_sky() -> Sky:
    """At half the resolution of the screen"""
    width, horizon, height = 720, 330, 420
    panoramas: List[np.ndarray] = []
    colors = (
        ((104, 176, 214), (255, 222, 156), (255, 196, 116)),
        ((86, 76, 166), (238, 128, 150), (255, 184, 128)),
        ((14, 18, 66), (36, 44, 116), (92, 84, 160)),
    )
    rng = random.Random(4)
    stars = [(rng.randrange(width), rng.randrange(290)) for _ in range(230)]
    for index, stops in enumerate(colors):
        rows = np.arange(height)
        sky = np.zeros((height, width, 4), np.float32)
        for channel, k in enumerate((2, 1, 0)):
            values = np.interp(rows, (0, 220, horizon), [c[k] for c in stops])
            sky[..., channel] = values[:, None]
        x, y = np.meshgrid(np.arange(width), rows)
        sun = (360, 262), (360, 300), (440, 130)
        far = np.hypot(x - sun[index][0], y - sun[index][1])
        glow = np.exp(-far / (80, 90, 42)[index])[..., None]
        light = ((190, 240, 255), (150, 200, 255), (255, 226, 200))[index]
        sky[..., :3] += (np.array(light) - sky[..., :3]) * glow * (0.9, 0.8, 0.6)[index]
        sky[..., 3] = 255
        picture = np.ascontiguousarray(np.clip(sky, 0, 255).astype(np.uint8))
        disc = ((244, 252, 255), (190, 226, 255), (222, 246, 255))[index]
        radius = (26, 32, 21)[index]
        cv2.circle(picture, sun[index], radius, (*disc, 255), -1, cv2.LINE_AA)
        if index == 2:
            for number, place in enumerate(stars):
                size = 2 if number % 9 == 0 else 1
                cv2.circle(picture, place, size, (255, 250, 236, 255), -1, cv2.LINE_AA)
        haze = HAZES[index]
        for layer, ratio in enumerate((0.45, 0.25)):  # Domes of the city far away
            dark = mix(
                haze, ((196, 120, 90), (110, 60, 120), (18, 22, 74))[index], 1 - ratio
            )
            for number in range(9):
                cx, size = 40 + 80 * number + 40 * layer, 17 + (number * 7 + layer) % 13
                top = horizon - 20 - size
                cv2.rectangle(
                    picture, (cx - size, top), (cx + size, horizon), _bgr(dark), -1
                )
                cv2.ellipse(
                    picture,
                    (cx, top),
                    (size, size),
                    0,
                    180,
                    360,
                    _bgr(dark),
                    -1,
                    cv2.LINE_AA,
                )
                cv2.line(picture, (cx, top - size - 8), (cx, top), _bgr(dark), 2)
        fade = np.clip((rows - horizon) / 58, 0, 1)
        picture[horizon:, :, :3] = (haze[2], haze[1], haze[0])
        picture[horizon:, :, 3] = (255 * (1 - fade[horizon:]) ** 1.5)[:, None]
        panoramas.append(picture)
    return Sky(panoramas, horizon, list(HAZES))

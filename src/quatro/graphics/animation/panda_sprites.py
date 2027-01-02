"""Images of the panda, and of the things along its way: bamboos, foxes, houses, lanterns."""

import math
import random
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.games.panda_world import BRIDGE, GATES, TOWN, Walk
from quatro.graphics.animation.unicorn_sprites import draw_stroke, mix, smooth_curve
from quatro.graphics.canvas import Canvas
from quatro.graphics.flight_view import Ground, Sky
from quatro.graphics.land_painter import Land, Panorama

Vector = pygame.Vector2
Color = Sequence[int]
WHITE, INK = (255, 255, 255), (44, 36, 62)
FUR = ((196, 186, 210), (244, 238, 238), (255, 255, 255))
BLACK = ((32, 28, 48), (56, 50, 76), (98, 90, 124))
EDGE = (40, 34, 58)
PINK = (255, 160, 172)
PANDA_SIZE = (330, 360)
PANDA_FEET = 160  # Below the middle of the image
PANDA_WIDTH = 210  # Of the body
WALK_FRAMES, ROLL_FRAMES, WAVE_FRAMES = 8, 12, 6
NONE, LEFT, RIGHT, BOTH = range(4)  # Raised arms
VERMILION = ((166, 42, 44), (228, 74, 46), (255, 128, 82))
ROOF = ((52, 62, 92), (78, 92, 128), (122, 138, 172))
WARM = (255, 216, 130)
BLOSSOM = ((232, 132, 170), (250, 176, 200), (255, 222, 232))


def _limb(canvas: Canvas, points: Sequence, width: float) -> None:
    """Black arm or leg, with a soft light"""
    curve = smooth_curve(points, 8)
    draw_stroke(canvas, curve, EDGE, width + 8)
    draw_stroke(canvas, curve, BLACK[1], width)
    light = [(x - 0.17 * width, y - 0.1 * width) for x, y in curve[2:-3]]
    draw_stroke(canvas, light, BLACK[2], 0.2 * width)


def _soft(canvas: Canvas, x, y, width, height, angle=0.0) -> None:
    """Round and white, lit from the top left"""
    canvas.ellipse(x, y, width, height, FUR[0], angle)
    size = 0.93 * width, 0.92 * height
    place = x - 0.03 * width, y - 0.035 * height
    canvas.ellipse(*place, *size, FUR[1], angle, outlined=False)
    place = x - 0.13 * width, y - 0.16 * height
    canvas.ellipse(*place, 0.58 * width, 0.5 * height, FUR[2], angle, outlined=False)


def _head(canvas: Canvas, x: float, y: float) -> None:
    for side in (-1, 1):
        canvas.ellipse(x + side * 62, y - 50, 56, 56, BLACK[1])
        canvas.ellipse(x + side * 62 - 5, y - 55, 30, 28, BLACK[2], outlined=False)
    _soft(canvas, x, y, 184, 148)
    for lock in (-9, 0, 9):  # A few hairs
        points = [(x + 0.3 * lock, y - 70), (x + lock, y - 84)]
        canvas.line(*points, EDGE, 4)


def _draw_face(canvas: Canvas, x: float, y: float, happy: bool, look=0.0) -> None:
    """look: -1 = to the left, 1 = to the right"""
    shift = 30 * look
    for side in (-1, 1):
        near = 1 - 0.34 * max(0.0, side * look)
        eye = x + shift + side * 36 * near
        canvas.ellipse(
            eye + side * 3, y + 2, 42 * near, 50, BLACK[0], side * -24, False
        )
        if happy:
            points = [(eye - 10 * near, y + 1), (eye, y - 9), (eye + 10 * near, y + 1)]
            draw_stroke(canvas, smooth_curve(points, 6), WHITE, 5)
        else:
            canvas.ellipse(eye, y - 2, 19 * near, 22, WHITE, outlined=False)
            canvas.ellipse(eye + 3 * look, y, 13 * near, 16, INK, outlined=False)
            canvas.ellipse(eye - 3, y - 5, 5, 6, WHITE, outlined=False)
        cheek = x + 0.8 * shift + side * 57 * near
        canvas.ellipse(cheek, y + 27, 24 * near, 15, PINK, outlined=False)
    nose = x + 1.45 * shift
    canvas.ellipse(nose, y + 24, 25, 17, INK, outlined=False)
    canvas.ellipse(nose - 4, y + 20, 8, 5, (140, 130, 160), outlined=False)
    if happy:
        points = [
            (nose - 17, y + 35),
            (nose, y + 38),
            (nose + 17, y + 35),
            (nose, y + 57),
        ]
        canvas.polygon(smooth_curve(points, 6, True), (168, 44, 70), outlined=False)
        canvas.ellipse(nose, y + 47, 15, 9, (255, 130, 142), outlined=False)
    else:
        for side in (-1, 1):
            points = [
                (nose, y + 33),
                (nose + side * 8, y + 40),
                (nose + side * 16, y + 35),
            ]
            draw_stroke(canvas, smooth_curve(points, 5), INK, 4)


def _face_layer(x, y, happy, look=0.0) -> pygame.Surface:
    canvas = Canvas(*PANDA_SIZE, INK, 3)
    _draw_face(canvas, x, y, happy, look)
    return canvas.image


def create_pandas() -> dict:
    """Seen from behind, unless it looks at us.

    "walk": frames, for each raised arm. "munch": left and right. "roll": frames.
    "wave": sitting, facing us. "cub": its friend
    """
    walk = {}
    for arms in (NONE, LEFT, RIGHT, BOTH):
        frames = range(WALK_FRAMES)
        walk[arms] = [_draw_walk(frame / WALK_FRAMES, arms) for frame in frames]
    waves = [frame / WAVE_FRAMES for frame in range(WAVE_FRAMES)]
    return {
        "walk": walk,
        "munch": {
            side: [_draw_walk(frame / 4, NONE, side) for frame in range(4)]
            for side in (-1, 1)
        },
        "roll": [_draw_roll(frame / ROLL_FRAMES) for frame in range(ROLL_FRAMES)],
        "wave": [_draw_sitting(phase, False) for phase in waves],
        "cub": [_draw_sitting(phase, True) for phase in waves],
    }


def _draw_walk(phase: float, arms: int, munch: int = 0) -> pygame.Surface:
    canvas = Canvas(*PANDA_SIZE, EDGE, 4)
    swing = math.sin(math.tau * phase)
    bob = 6 * abs(math.cos(math.tau * phase))
    sway = 7 * swing
    for side in (-1, 1):  # Legs, and the pink soles when they are lifted
        lift = max(0.0, side * swing)
        x, y = side * 52 + 0.4 * sway, 140 - 22 * lift
        canvas.ellipse(x, y - 16, 84, 66, BLACK[1])
        canvas.ellipse(x - 12, y - 30, 32, 18, BLACK[2], outlined=False)
        if lift > 0.35:
            canvas.ellipse(x, y - 2, 48 * lift, 30 * lift, PINK, outlined=False)
    raised = (arms in (LEFT, BOTH), arms in (RIGHT, BOTH))
    for side, up in zip((-1, 1), raised):
        shoulder = side * 74 + sway, -18 - bob
        if up:
            elbow = side * 120 + sway, -64 - bob
            hand = side * 118 + sway, -138 - bob
        elif munch == side:
            elbow, hand = (side * 124, -14), (side * 116, -62)
        else:
            elbow = side * 106 + sway, 20 - bob
            hand = side * (108 - 10 * side * swing) + sway, 62 - 16 * side * swing
        _limb(canvas, (shoulder, elbow, hand), 50)
    y = 46 - bob
    _soft(canvas, 0.6 * sway, y, 218, 196, -2 * swing)
    # Black fur over the shoulders
    edge = smooth_curve(
        [
            (-104, y - 22),
            (-92, y - 56),
            (-58, y - 86),
            (0, y - 97),
            (58, y - 86),
            (92, y - 56),
            (104, y - 22),
            (52, y - 34),
            (0, y - 24),
            (-52, y - 34),
        ],
        8,
        True,
    )
    edge = [(x + 0.6 * sway, b) for x, b in edge]
    canvas.polygon(edge, BLACK[1], outlined=False)
    canvas.ellipse(0.6 * sway - 44, y - 62, 56, 20, BLACK[2], 28, outlined=False)
    _soft(canvas, 0.5 * sway, 112 - bob, 52, 46)  # Tail
    x, y = 1.3 * sway, -74 - 1.3 * bob
    _head(canvas, x, y)
    if munch:
        # The face turns toward us
        _draw_face(canvas, x + munch * 14, y + 4, phase > 0.45, 0.85 * munch)
        end = x + munch * (104 - 20 * phase), y + 30
        canvas.ellipse(*end, 54 - 24 * phase, 25, (214, 186, 110), munch * 12)
        canvas.ellipse(
            end[0], end[1] - 3, 26 - 10 * phase, 9, (246, 228, 166), munch * 12, False
        )
        _limb(canvas, ((munch * 126, -10), (munch * 124, -38)), 46)
    return canvas.get()


def _draw_roll(phase: float) -> pygame.Surface:
    """A ball: the black parts go up, and hide behind"""
    canvas = Canvas(*PANDA_SIZE, EDGE, 4)
    center, radius = 54, 104
    _soft(canvas, 0, center, 2 * radius, 2 * radius)
    parts = (  # Angle around the ball, x, width, height, color
        (20, 0, 210, 74, BLACK[1]),
        (28, -30, 100, 20, BLACK[2]),
        (76, -62, 54, 56, BLACK[1]),
        (76, 62, 54, 56, BLACK[1]),
        (134, -36, 46, 56, BLACK[1]),
        (134, 36, 46, 56, BLACK[1]),
        (132, -34, 18, 20, WHITE),
        (132, 34, 18, 20, WHITE),
        (158, 0, 28, 20, BLACK[0]),
        (226, -58, 76, 72, BLACK[1]),
        (226, 58, 76, 72, BLACK[1]),
        (226, -58, 40, 34, PINK),
        (226, 58, 40, 34, PINK),
        (296, 0, 54, 52, FUR[0]),
        (297, 0, 42, 40, WHITE),
    )
    for angle, x, width, height, color in parts:
        turn = math.radians(angle) + math.tau * phase
        front = math.cos(turn)
        if front > 0.08:
            y = center - (radius - 8) * math.sin(turn)
            limit = math.sqrt(max(0.0, 1 - ((y - center) / radius) ** 2))
            width = min(width, 2 * radius * limit - 2)
            x *= 0.45 + 0.55 * limit
            canvas.ellipse(x, y, width, height * front, color, 0, False)
    for side in (-1, 1):  # Wind
        points = [
            (side * 128, center + 50),
            (side * 136, center),
            (side * 126, center - 52),
        ]
        draw_stroke(canvas, smooth_curve(points, 8), (255, 255, 255, 170), 6)
    return canvas.get()


def _draw_sitting(phase: float, cub: bool) -> pygame.Surface:
    """Facing us"""
    canvas = Canvas(*PANDA_SIZE, EDGE, 4)
    wave = math.sin(math.tau * phase)
    side = 1 if cub else -1
    hand = Vector(0, -70).rotate(side * (16 + 14 * wave))
    elbow = Vector(side * 116, -34)
    _limb(canvas, ((side * 74, -4), elbow, elbow + hand), 50)
    _soft(canvas, 0, 56, 220, 196)
    edge = [
        (-100, 28),
        (-88, -8),
        (-50, -34),
        (0, -42),
        (50, -34),
        (88, -8),
        (100, 28),
        (50, 4),
        (0, 12),
        (-50, 4),
    ]
    canvas.polygon(smooth_curve(edge, 8, True), BLACK[1], outlined=False)
    _limb(canvas, ((-side * 84, 0), (-side * 112, 44), (-side * 74, 76)), 48)
    for foot in (-1, 1):
        canvas.ellipse(foot * 78, 124, 88, 80, BLACK[1])
        canvas.ellipse(foot * 79, 131, 42, 33, PINK, outlined=False)
        for toe in (-17, 0, 17):
            canvas.ellipse(
                foot * 79 + toe, 107 + 0.02 * toe**2, 14, 13, PINK, outlined=False
            )
    x, y = 3 * wave, -66
    _head(canvas, x, y)
    _draw_face(canvas, x, y + 4, True)
    if cub:  # Cherry blossom behind the ear
        for step in range(5):
            petal = Vector(0, -14).rotate(72 * step) + (-54, y - 46)
            canvas.ellipse(*petal, 23, 23, BLOSSOM[1], 0)
        canvas.ellipse(-54, y - 46, 14, 14, (255, 220, 110), 0, False)
    else:  # Headband of the festival
        points = [(x - 80, y - 32), (x, y - 48), (x + 80, y - 32)]
        draw_stroke(canvas, smooth_curve(points, 9), EDGE, 23)
        draw_stroke(canvas, smooth_curve(points, 9), WHITE, 16)
        canvas.ellipse(x, y - 48, 16, 16, (232, 62, 62), outlined=False)
    return canvas.get()


# ------------------------------------------------------------------ the bamboos


def _leaf(canvas, x, y, angle: float, length: float, color) -> None:
    """angle: 0 = to the right, 90 = down"""
    along = Vector(length, 0).rotate(angle)
    across = Vector(0, 0.1 * length).rotate(angle)
    start = Vector(x, y)
    points = [
        start,
        start + 0.35 * along + across,
        start + along,
        start + 0.35 * along - across,
    ]
    canvas.polygon(smooth_curve(points, 4, True), color, outlined=False)


def create_leaves(seed: int, colors=None) -> pygame.Surface:
    """A branch with many thin leaves, hanging"""
    rng = random.Random(seed)
    canvas = Canvas(420, 300, INK, 0)
    greens = colors or ((54, 116, 74), (84, 154, 80), (128, 190, 92), (176, 222, 118))
    for layer, color in enumerate(greens):
        for _ in range(8 - layer):
            x, y = rng.uniform(-130, 130), rng.uniform(-110, 10) - 8 * layer
            for _ in range(5):
                angle = rng.gauss(90, 42) + 0.28 * x * -1
                tone = mix(color, WHITE, rng.uniform(0, 0.12))
                _leaf(canvas, x, y, angle, rng.uniform(62, 112), tone)
    return canvas.get()


def create_fern(seed: int) -> pygame.Surface:
    """Small plants on the ground"""
    rng = random.Random(seed)
    canvas = Canvas(300, 150, INK, 0)
    for layer, color in enumerate(((40, 98, 74), (70, 138, 80), (116, 182, 92))):
        for _ in range(16):
            x = rng.uniform(-90, 90)
            angle = -90 + 0.42 * x + rng.uniform(-22, 22)
            _leaf(canvas, x * 0.7, 70, angle, rng.uniform(56, 118) - 12 * layer, color)
    return canvas.get()


def create_rays() -> pygame.Surface:
    """Sun between the bamboos"""
    image = pygame.Surface((300, 400), pygame.SRCALPHA)
    for x, width, alpha in ((120, 44, 42), (190, 26, 34), (236, 54, 30)):
        points = [(x, 0), (x + width, 0), (x + width - 100, 400), (x - 130, 400)]
        layer = pygame.Surface(image.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(layer, (255, 250, 200, alpha), points)
        image.blit(layer, (0, 0))
    for row in range(400):
        keep = int(255 * min(1.0, (400 - row) / 220) * min(1.0, row / 60))
        rect = (0, row, 300, 1)
        image.fill((255, 255, 255, keep), rect, pygame.BLEND_RGBA_MULT)
    return pygame.transform.gaussian_blur(image, 5)


def create_shoot() -> pygame.Surface:
    """What a panda likes: hanging from a green stem"""
    canvas = Canvas(150, 220, INK, 4)
    canvas.line((0, -108), (0, -40), INK, 14)
    canvas.line((0, -108), (0, -40), (122, 176, 84), 7)
    for side in (-1, 1):
        points = smooth_curve(
            [(0, -60), (side * 34, -64), (side * 62, -38), (side * 30, -46)], 5, True
        )
        canvas.polygon(points, (128, 196, 92))
    points = [(0, 100), (-34, 50), (-38, -6), (-16, -46), (16, -46), (38, -6), (34, 50)]
    canvas.polygon(smooth_curve(points, 6, True), (214, 186, 110))
    for index, (y, color) in enumerate(
        ((-8, (184, 148, 84)), (28, (200, 168, 96)), (62, (222, 198, 126)))
    ):
        size = 34 - 7 * index
        canvas.polygon(
            [(-size, y - 14), (size, y - 14), (0, y + 30)], color, outlined=False
        )
        canvas.line((-size, y - 14), (0, y + 30), (140, 104, 66), 3)
        canvas.line((size, y - 14), (0, y + 30), (140, 104, 66), 3)
    canvas.ellipse(-14, -14, 10, 30, (246, 228, 166), 12, outlined=False)
    return canvas.get()


def create_stone_lantern() -> pygame.Surface:
    canvas = Canvas(150, 230, INK, 4)
    gray, light, moss = (150, 152, 166), (192, 194, 202), (122, 166, 92)
    canvas.box(0, 92, 96, 26, gray, 6)
    canvas.box(0, 42, 32, 82, gray, 5)
    canvas.box(0, -4, 92, 18, light, 5)
    canvas.box(0, -36, 62, 48, gray, 4)
    canvas.box(0, -36, 34, 32, WARM, 4)
    canvas.polygon([(-66, -58), (66, -58), (30, -88), (-30, -88)], light)
    canvas.ellipse(0, -96, 22, 24, gray)
    canvas.ellipse(-24, -74, 44, 11, moss, -14, outlined=False)
    canvas.ellipse(20, 80, 52, 10, moss, 0, outlined=False)
    return canvas.get()


def create_fox(mirror: bool) -> pygame.Surface:
    """White guardian of the gates, with a red bib"""
    canvas = Canvas(190, 250, INK, 4)
    white, shade = (252, 248, 250), (220, 212, 228)
    canvas.box(0, 104, 130, 34, (150, 152, 166), 5)
    tail = smooth_curve(
        [(44, 74), (84, 46), (74, -24), (60, -48), (48, -4), (28, 46)], 7, True
    )
    canvas.polygon(tail, white)
    canvas.polygon(
        smooth_curve([(76, 4), (74, -24), (60, -48), (52, -14)], 6, True),
        (232, 96, 72),
        False,
    )
    points = [(-30, 88), (-36, 24), (-20, -14), (14, -14), (46, 40), (52, 88)]
    canvas.polygon(smooth_curve(points, 6, True), white)
    for x in (-20, 8):
        canvas.box(x, 64, 22, 52, white, 10)
        canvas.line((x, 84), (x, 90), shade, 4)
    canvas.polygon([(-42, -2), (30, -2), (18, 32), (-8, 42), (-32, 30)], (226, 62, 58))
    for side in (-1, 1):
        canvas.polygon(
            [(-6 + side * 12, -62), (-6 + side * 40, -106), (-6 + side * 46, -40)],
            white,
        )
        canvas.polygon(
            [(-6 + side * 22, -62), (-6 + side * 36, -88), (-6 + side * 39, -48)],
            (240, 140, 130),
            outlined=False,
        )
    canvas.polygon(
        smooth_curve(
            [(-58, -46), (-6, -76), (46, -46), (20, -10), (-6, 4), (-32, -10)], 6, True
        ),
        white,
    )
    for side in (-1, 1):
        points = [(-6 + side * 13, -36), (-6 + side * 23, -43), (-6 + side * 34, -40)]
        draw_stroke(canvas, smooth_curve(points, 5), INK, 5)
        canvas.ellipse(-6 + side * 32, -24, 15, 9, (255, 150, 140), outlined=False)
    canvas.ellipse(-6, -10, 15, 11, INK, outlined=False)
    image = canvas.get()
    return pygame.transform.flip(image, True, False) if mirror else image


# -------------------------------------------------------------------- the garden


def create_cherry(seed: int) -> pygame.Surface:
    """Tree covered with pink flowers"""
    rng = random.Random(seed)
    canvas = Canvas(420, 430, (110, 62, 92), 3)
    trunk, dark = (108, 74, 82), (78, 52, 70)
    side = rng.choice((-1, 1))
    for points, width in (
        ([(0, 212), (-10 * side, 130), (16 * side, 60), (-6 * side, 0)], 40),
        ([(10 * side, 84), (64 * side, 34), (104 * side, -20)], 23),
        ([(2 * side, 60), (-50 * side, 16), (-100 * side, -24)], 21),
    ):
        curve = smooth_curve(points, 12)
        for grow, color in ((6, (70, 44, 64)), (0, trunk)):
            for index, (x, y) in enumerate(curve):
                size = width * (1.15 - 0.5 * index / len(curve)) + grow
                canvas.ellipse(x, y, size, size, color, outlined=False)
    canvas.line((-4, 200), (4, 90), dark, 6)
    clouds = [
        (0, -84, 190),
        (-98, -46, 150),
        (98, -52, 156),
        (-58, -128, 140),
        (62, -130, 144),
        (-140, 0, 96),
        (142, -4, 100),
        (0, -30, 130),
    ]
    for grow, shift, color in ((7, 0, (186, 92, 138)), (0, 0, BLOSSOM[0])):
        for x, y, size in clouds:
            canvas.ellipse(
                x, y + shift, size + grow, 0.8 * size + grow, color, outlined=False
            )
    for color, shift, scale in ((BLOSSOM[1], -10, 0.84), (BLOSSOM[2], -24, 0.52)):
        for x, y, size in clouds:
            canvas.ellipse(
                x - 0.06 * size,
                y + shift,
                scale * size,
                0.72 * scale * size,
                color,
                0,
                False,
            )
    for _ in range(150):
        x, y, size = rng.choice(clouds)
        turn, far = rng.uniform(0, math.tau), 0.52 * size * math.sqrt(rng.random())
        color = rng.choice((BLOSSOM[1], BLOSSOM[2], WHITE, BLOSSOM[0]))
        dot = rng.uniform(7, 13)
        canvas.ellipse(
            x + far * math.cos(turn),
            y - 6 + 0.8 * far * math.sin(turn),
            dot,
            dot,
            color,
            0,
            False,
        )
    return canvas.get()


def create_lotus() -> pygame.Surface:
    canvas = Canvas(230, 90, (60, 90, 90), 3)
    for x, y, width in ((-56, 20, 110), (54, 24, 96), (0, 8, 90)):
        canvas.ellipse(x, y, width, 0.28 * width, (98, 172, 112))
        canvas.ellipse(
            x - 6, y - 3, 0.6 * width, 0.13 * width, (150, 208, 132), 0, False
        )
    for angle, color in (
        (-58, BLOSSOM[0]),
        (58, BLOSSOM[0]),
        (-28, BLOSSOM[1]),
        (28, BLOSSOM[1]),
        (0, BLOSSOM[2]),
    ):
        tip = Vector(0, -46).rotate(angle)
        across = Vector(10, 0).rotate(angle)
        points = [(0, 8), 0.5 * tip - across, tip, 0.5 * tip + across]
        canvas.polygon(smooth_curve(points, 5, True), color)
    return canvas.get()


def create_petal(size: int, turn: int, color) -> pygame.Surface:
    image = pygame.Surface((4 * size, 4 * size), pygame.SRCALPHA)
    pygame.draw.ellipse(image, color, (0.5 * size, 1.2 * size, 3 * size, 1.6 * size))
    image = pygame.transform.rotozoom(image, turn, 0.25)
    return image


# ---------------------------------------------------------------------- the town


def _curved_roof(canvas: Canvas, x, y, width, height, lift=14.0) -> None:
    """Tiles, with corners pointing at the sky. y: of the bottom"""
    half, top = width / 2, 0.52 * width / 2
    edge = [
        (x - half - 12, y - lift - 6),
        (x - 0.55 * half, y),
        (x + 0.55 * half, y),
        (x + half + 12, y - lift - 6),
    ]
    low = smooth_curve(edge, 9)
    left = smooth_curve(
        [
            (x - half - 12, y - lift - 6),
            (x - 0.74 * half, y - 0.42 * height),
            (x - top, y - height),
        ],
        7,
    )
    right = [(2 * x - a, b) for a, b in left]
    canvas.polygon(low + right + left[::-1], ROOF[1])
    count = max(5, int(width / 17))
    for index in range(1, count):  # Rows of tiles
        ratio = index / count
        start = x - top + 2 * top * ratio, y - height + 2
        bottom = low[round(ratio * (len(low) - 1))]
        canvas.line(start, (bottom[0], bottom[1] - 6), ROOF[0], 3)
        shine = Vector(start).lerp(bottom, 0.15), Vector(start).lerp(bottom, 0.55)
        canvas.line(shine[0] + Vector(4, 0), shine[1] + Vector(5, 0), ROOF[2], 2.5)
    draw_stroke(canvas, [(a, b - 2) for a, b in low], ROOF[2], 8)
    canvas.box(x, y - height, 2 * top + 22, 13, ROOF[0], 6)
    for side in (-1, 1):
        canvas.ellipse(x + side * (top + 10), y - height - 3, 17, 19, ROOF[1])


def _screen_window(canvas, x, y, width, height, lit: bool, columns=3, rows=3) -> None:
    """Paper window"""
    wood = (92, 58, 56)
    paper = (255, 222, 140) if lit else (186, 176, 196)
    canvas.box(x, y, width, height, wood, 3)
    canvas.box(x, y, width - 9, height - 9, paper, 1, outlined=False)
    if lit:
        canvas.ellipse(
            x, y, 0.66 * width, 0.66 * height, (255, 242, 190), outlined=False
        )
    for index in range(1, columns):
        place = x - width / 2 + width * index / columns
        canvas.line((place, y - height / 2 + 3), (place, y + height / 2 - 3), wood, 3)
    for index in range(1, rows):
        place = y - height / 2 + height * index / rows
        canvas.line((x - width / 2 + 3, place), (x + width / 2 - 3, place), wood, 3)


def _noren(canvas, x, y, width, color, shape: int) -> None:
    """Curtain of a shop"""
    part = width / 4
    for index in range(4):
        place = x - width / 2 + part * (index + 0.5)
        canvas.box(place, y, part - 2, 36, color, 2)
    if shape == 0:
        canvas.ellipse(x, y, 22, 22, WHITE, outlined=False)
    elif shape == 1:  # Fish
        canvas.ellipse(x - 3, y, 30, 17, WHITE, outlined=False)
        canvas.polygon(
            [(x + 9, y), (x + 22, y - 9), (x + 22, y + 9)], WHITE, outlined=False
        )
    else:  # Waves
        for dx in (-22, 0, 22):
            canvas.ellipse(x + dx, y + 5, 21, 21, WHITE, outlined=False)
            canvas.ellipse(x + dx, y + 8, 12, 12, color, outlined=False)


def create_house(design: int, lit: bool) -> pygame.Surface:
    """For the left side of the street: its right wall is seen too"""
    canvas = Canvas(460, 440, INK, 4)
    wood = ((132, 84, 72), (112, 78, 84), (148, 98, 70))[design]
    wall = ((236, 222, 206), (222, 206, 196), (244, 232, 210))[design]
    if not lit:
        wall = mix(wall, (120, 110, 160), 0.3)
        wood = mix(wood, (80, 70, 120), 0.3)
    side_wood = mix(wood, INK, 0.28)
    base = 212
    tall = design != 1
    top = 20 if tall else 74
    # Wall along the street
    canvas.polygon(
        [(112, base), (184, base - 30), (184, top + 20), (112, top)], side_wood
    )
    for step in (0.34, 0.68):
        x = 112 + 72 * step
        canvas.line(
            (x, base - 30 * step), (x, top + 20 * step), mix(side_wood, INK, 0.4), 4
        )
    paper = (255, 212, 126) if lit else (150, 142, 176)
    canvas.polygon(
        [(122, base - 52), (176, base - 68), (176, base - 120), (122, base - 118)],
        paper,
    )
    # Front
    canvas.box(-36, (base + top) / 2, 296, base - top, wall, 2)
    for x in (-180, -84, 12, 108):
        canvas.box(x, (base + top) / 2, 13, base - top, wood, 2)
    canvas.box(-36, base - 8, 300, 20, wood, 2)
    _screen_window(canvas, -132, base - 66, 76, 86, lit, 3, 4)
    canvas.box(-36, base - 54, 80, 108, (82, 50, 54) if not lit else (255, 196, 104), 2)
    _screen_window(canvas, 60, base - 66, 76, 86, lit, 3, 4)
    colors = ((52, 76, 150), (196, 62, 66), (58, 128, 112))
    _noren(canvas, -36, base - 98, 88, colors[design], design)
    if tall:  # Small roof, and a second floor behind a balcony
        _curved_roof(canvas, -26, base - 128, 360, 42, 10)
        canvas.box(-34, 0, 262, 74, wall, 2)
        for x in (-130, -34, 62):
            _screen_window(canvas, x, -2, 74, 58, lit, 3, 2)
        canvas.box(-34, 32, 290, 8, (198, 66, 58), 2)
        for index in range(13):
            canvas.box(-172 + 23 * index, 42, 5, 24, (198, 66, 58), 1, outlined=False)
        canvas.box(-34, 54, 290, 7, (198, 66, 58), 2)
        _curved_roof(canvas, -26, -32, 372, 96, 18)
    else:
        _curved_roof(canvas, -26, 84, 390, 118, 20)
    # Lanterns of the door
    for x in (-92, 22):
        color = (255, 120, 84) if lit else (150, 70, 90)
        canvas.ellipse(x, base - 84, 24, 32, color)
        if lit:
            canvas.ellipse(x, base - 84, 12, 20, (255, 226, 150), outlined=False)
    return canvas.get()


def create_pagoda() -> pygame.Surface:
    """Five roofs, all lit"""
    canvas = Canvas(420, 900, INK, 5)
    y = 440
    canvas.box(0, y - 16, 300, 32, (150, 146, 162), 3)
    y -= 32
    for floor in range(5):
        width = 236 - 27 * floor
        height = 84 - 4 * floor
        canvas.box(0, y - height / 2, width, height, VERMILION[1], 2)
        canvas.box(
            0, y - height / 2 + 4, width - 18, height - 24, (255, 234, 206), 2, False
        )
        windows = 3 if floor < 4 else 1
        for index in range(windows):
            x = (index - (windows - 1) / 2) * width / 3.3
            _screen_window(
                canvas, x, y - height / 2 + 4, width / 4.6, height - 34, True, 2, 2
            )
        canvas.box(0, y - 8, width + 30, 9, VERMILION[0], 3)
        for index in range(9):
            canvas.box(
                (index - 4) * (width + 20) / 8, y - 17, 5, 16, VERMILION[1], 1, False
            )
        y -= height
        _curved_roof(canvas, 0, y + 14, width + 104, 64, 20)
        y -= 42
    for index in range(7):
        canvas.ellipse(0, y - 14 - 15 * index, 34 - 3 * index, 9, (236, 190, 90))
    canvas.box(0, y - 62, 7, 122, (236, 190, 90), 2)
    canvas.ellipse(0, y - 126, 20, 22, (255, 222, 120))
    return canvas.get()


def create_lantern(lit: bool, color=(244, 82, 62)) -> pygame.Surface:
    """Round paper lantern. Its glow is drawn with it"""
    canvas = Canvas(190, 250, INK, 4)
    main = color if lit else mix(color, (92, 76, 122), 0.55)
    canvas.line((0, -122), (0, -76), INK, 5)
    canvas.ellipse(0, 0, 128, 132, main)
    if lit:
        canvas.ellipse(0, 4, 102, 112, mix(main, (255, 200, 100), 0.55), outlined=False)
        canvas.ellipse(0, 8, 66, 84, (255, 240, 170), outlined=False)
    else:
        canvas.ellipse(-18, -14, 64, 74, mix(main, WHITE, 0.12), outlined=False)
    for index in range(-2, 3):  # Ribs
        y = 25 * index
        half = 64 * math.sqrt(1 - (y / 67) ** 2)
        points = smooth_curve([(-half, y - 2), (0, y + 7), (half, y - 2)], 7)
        draw_stroke(canvas, points, mix(main, INK, 0.3), 3)
    for y in (-68, 68):
        canvas.box(0, y, 66, 15, (64, 46, 60), 4)
    for x in (-10, 0, 10):
        canvas.line((x, 78), (x * 1.3, 114), (255, 204, 96), 6)
    return canvas.get()


def create_sky_lantern() -> pygame.Surface:
    """Small paper balloon with a flame, in its own light"""
    size = 120
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    for radius in range(60, 0, -1):
        alpha = int(125 * (1 - radius / 60) ** 2)
        pygame.draw.circle(image, (255, 178, 88, alpha), (60, 60), radius)
    canvas = Canvas(size, size, (214, 96, 60), 2)
    shape = [(-17, 22), (-22, -8), (-13, -26), (13, -26), (22, -8), (17, 22)]
    canvas.polygon(smooth_curve(shape, 5, True), (255, 172, 88))
    canvas.ellipse(0, 4, 28, 36, (255, 220, 130), outlined=False)
    canvas.ellipse(0, 13, 17, 19, (255, 252, 214), outlined=False)
    image.blit(canvas.get(), (0, 0))
    return image


def create_glow(color, size=128, strength=150) -> pygame.Surface:
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    half = size // 2
    for radius in range(half, 0, -1):
        alpha = int(strength * (1 - radius / half) ** 2)
        pygame.draw.circle(image, (*color, alpha), (half, half), radius)
    return image


def create_moon(radius: float) -> pygame.Surface:
    size = round(2 * radius) + 6
    canvas = Canvas(size, size, INK, 0)
    canvas.ellipse(0, 0, 2 * radius, 2 * radius, (255, 246, 212), outlined=False)
    for x, y, part in ((-0.4, -0.2, 0.34), (0.3, 0.34, 0.42), (0.34, -0.42, 0.22)):
        part *= radius
        place = x * radius, y * radius
        canvas.ellipse(*place, part, part, (246, 230, 190), outlined=False)
    return canvas.get()


def create_villager(kind: int, up: bool) -> pygame.Surface:
    """Rabbit, tanuki, cat or frog, in a summer kimono"""
    canvas = Canvas(150, 210, INK, 4)
    fur, light = (
        ((252, 246, 248), (255, 220, 226)),
        ((166, 128, 104), (240, 218, 188)),
        ((250, 244, 236), (246, 170, 92)),
        ((138, 200, 104), (226, 240, 180)),
    )[kind]
    cloth, belt = (
        ((92, 130, 214), (255, 206, 100)),
        ((230, 104, 92), (255, 236, 190)),
        ((150, 108, 204), (255, 166, 180)),
        ((246, 168, 82), (92, 120, 190)),
    )[kind]
    if kind == 0:
        for side in (-1, 1):
            canvas.ellipse(side * 18, -82, 20, 62, fur, side * -9)
            canvas.ellipse(side * 18, -80, 9, 42, PINK, side * -9, outlined=False)
    elif kind in (1, 2):
        for side in (-1, 1):
            if kind == 1:
                canvas.ellipse(side * 31, -62, 25, 27, (104, 76, 76))
            else:
                canvas.polygon(
                    [(side * 8, -60), (side * 40, -86), (side * 42, -40)], fur
                )
    for side in (-1, 1):  # Sleeves and hands
        if up:
            canvas.polygon(
                [(side * 18, -4), (side * 52, -46), (side * 68, -28), (side * 30, 30)],
                cloth,
            )
            canvas.ellipse(side * 62, -42, 20, 20, fur)
        else:
            canvas.polygon(
                [(side * 18, -4), (side * 48, 34), (side * 36, 54), (side * 16, 34)],
                cloth,
            )
            canvas.ellipse(side * 42, 46, 19, 19, fur)
    for side in (-1, 1):
        canvas.ellipse(side * 15, 96, 29, 15, (92, 62, 62))
    canvas.polygon([(-26, -10), (26, -10), (38, 90), (-38, 90)], cloth)
    for x, y in ((-18, 62), (14, 74), (20, 46), (-4, 50)):  # Flowers
        canvas.ellipse(x, y, 10, 10, mix(cloth, WHITE, 0.65), outlined=False)
    canvas.polygon([(-13, -12), (13, -12), (0, 14)], light, outlined=False)
    canvas.box(0, 26, 66, 20, belt, 3)
    canvas.ellipse(0, -36, 86, 72, fur)
    if kind == 1:
        for side in (-1, 1):
            canvas.ellipse(
                side * 20, -36, 32, 24, (104, 76, 76), side * 22, outlined=False
            )
    if kind == 2:
        canvas.ellipse(24, -56, 32, 24, light, 20, outlined=False)
    for side in (-1, 1):
        y = -38
        if kind == 3:
            canvas.ellipse(side * 23, -66, 32, 32, fur)
            y = -66
        if up:
            points = [
                (side * 20 - 8, y + 2),
                (side * 20, y - 7),
                (side * 20 + 8, y + 2),
            ]
            draw_stroke(canvas, smooth_curve(points, 5), INK, 4.5)
        else:
            canvas.ellipse(side * 20, y, 11, 14, INK, outlined=False)
            canvas.ellipse(side * 20 - 2, y - 3, 4, 5, WHITE, outlined=False)
        canvas.ellipse(side * 31, -24, 14, 9, PINK, outlined=False)
    if kind != 3:
        canvas.ellipse(0, -27, 11, 8, INK if kind == 1 else PINK, outlined=False)
    if up:
        canvas.ellipse(0, -13, 18, 14, (168, 44, 70), outlined=False)
    else:
        draw_stroke(canvas, smooth_curve([(-8, -18), (0, -13), (8, -18)], 5), INK, 3.5)
    return canvas.get()


def koi_shape(length: float, bend: float) -> List[Tuple[float, float]]:
    """Seen from above: across, along"""
    points = []
    for along, width in (
        (0.5, 0.05),
        (0.32, 0.16),
        (0.05, 0.18),
        (-0.25, 0.09),
        (-0.5, 0.17),
    ):
        shift = bend * (0.5 - along) ** 2
        points.append((length * (shift - width), length * along))
    for along, width in (
        (-0.5, 0.17),
        (-0.25, 0.09),
        (0.05, 0.18),
        (0.32, 0.16),
        (0.5, 0.05),
    ):
        shift = bend * (0.5 - along) ** 2
        points.append((length * (shift + width), length * along))
    return points


# ----------------------------------------------------------- the ground and the sky

FOREST, SHRINE, POND, STREET, NIGHT = range(5)
HAZES = (
    (214, 232, 176),
    (240, 222, 168),
    (255, 206, 168),
    (206, 142, 168),
    (92, 80, 146),
)
TINTS = (  # Of the sprites
    (255, 255, 240),
    (255, 246, 226),
    (255, 236, 228),
    (226, 204, 236),
    (196, 180, 228),
)
GROUND_START = -120.0
GROUND_WIDTH = 760.0
RESOLUTION = 0.75
ROAD = 48.0  # Half width of the street


def get_region(progress: float) -> int:
    for region, end in enumerate((GATES[0] - 0.02, GATES[1] + 0.015, TOWN - 0.01)):
        if progress < end:
            return region
    return STREET


def get_mood(progress: float, party: float) -> float:
    """Of the sky: one for each region"""
    places = (
        GATES[0] - 0.1,
        GATES[0] + 0.04,
        GATES[1] - 0.03,
        BRIDGE[0],
        TOWN,
        TOWN + 0.12,
    )
    mood = float(np.interp(progress, places, (0, 1, 1, 2, 2.4, 3)))
    return max(mood, 3 + min(party, 1.0) if party > 0 else 0.0)


def create_ground(walk: Walk) -> Ground:
    length = walk.length
    land = Land(GROUND_WIDTH, GROUND_START, length + 1700, RESOLUTION, seed=4)
    grass = (
        (-200, (104, 148, 76)),
        ((GATES[0] - 0.03) * length, (112, 146, 78)),
        (GATES[0] * length, (126, 142, 86)),
        (GATES[1] * length, (130, 146, 88)),
        ((GATES[1] + 0.02) * length, (134, 168, 96)),
        ((TOWN - 0.015) * length, (150, 160, 104)),
        ((TOWN + 0.005) * length, (132, 110, 132)),
        (length + 1700, (112, 92, 128)),
    )
    rows, columns = land.image.shape[:2]
    z = land.start + (np.arange(rows) + 0.5) / RESOLUTION
    base = np.stack(
        [
            np.interp(z, [p for p, _ in grass], [c[k] for _, c in grass])
            for k in (2, 1, 0)
        ],
        axis=1,
    )
    noise = 0.11 * land.noise(44) + 0.08 * land.noise(13)
    light = cv2.resize(1 + noise, (columns, rows), interpolation=cv2.INTER_LINEAR)
    image = base[:, None].astype(np.float32) * light[..., None]
    land.image[..., :3] = np.clip(image, 0, 255)
    land.image[..., 3] = 255
    rng = random.Random(5)
    _paint_forest(land, rng, length)
    _paint_shrine(land, rng, length)
    _paint_pond(land, rng, length)
    _paint_street(land, rng, length)
    return Ground(land.image, land.start, RESOLUTION)


def _paint_forest(land: Land, rng, length: float) -> None:
    end = GATES[0] * length
    for side in range(2):  # Soft edge, then the path
        width, color = ((52, (150, 152, 92)), (43, (188, 168, 118)))[side]
        left = [
            (-width + 4 * math.sin(z / 37 + side), z)
            for z in range(-120, int(end) + 20, 14)
        ]
        right = [
            (width + 4 * math.sin(z / 29 + 2 * side), z)
            for z, _ in ((p[1], 0) for p in left)
        ]
        land.polygon(left + right[::-1], color)
    for _ in range(int(end / 2.6)):  # Dead leaves
        x, z = rng.gauss(0, 40), rng.uniform(-100, end)
        turn = rng.uniform(0, math.pi)
        half = Vector(rng.uniform(2, 5), 0).rotate_rad(turn)
        color = rng.choice(
            ((222, 204, 138), (206, 178, 108), (158, 150, 88), (236, 222, 160))
        )
        land.line([(x - half.x, z - half.y), (x + half.x, z + half.y)], color, 1.4)
    z = -60.0
    while z < end - 20:  # Stepping stones
        x = 13 * math.sin(z / 46)
        _add_stone(land, rng, x, z, rng.uniform(13, 17), (172, 172, 168))
        z += 33


def _add_stone(land, rng, x, z, size, color) -> None:
    shape = [
        Vector(size * rng.uniform(0.86, 1.1), 0).rotate(40 * step) for step in range(9)
    ]
    for shift, grow, tone in (
        (-2.2, 1.06, mix(color, (60, 70, 50), 0.5)),
        (0, 1.0, color),
    ):
        points = [(x + grow * p.x, z + shift + 0.8 * grow * p.y) for p in shape]
        land.polygon(points, tone)
    points = [(x - 2 + 0.6 * p.x, z + 1.5 + 0.45 * p.y) for p in shape]
    land.polygon(points, mix(color, WHITE, 0.22))


def _paint_shrine(land: Land, rng, length: float) -> None:
    """Gray slabs between the red gates"""
    start, end = (GATES[0] - 0.006) * length, (GATES[1] + 0.012) * length
    land.polygon([(-46, start), (46, start), (46, end), (-46, end)], (118, 116, 110))
    z = start
    while z < end:
        cuts = [-44, rng.uniform(-22, -8), rng.uniform(10, 24), 44]
        for left, right in zip(cuts, cuts[1:]):
            tone = mix((186, 182, 172), (150, 150, 150), rng.random())
            corners = [
                (left + 1, z + 1),
                (right - 1, z + 1),
                (right - 1, z + 20),
                (left + 1, z + 20),
            ]
            land.polygon(corners, tone)
        z += 22
    for side in (-1, 1):  # Moss
        for _ in range(60):
            place = side * rng.uniform(46, 60), rng.uniform(start, end)
            land.circle(*place, rng.uniform(4, 9), (126, 166, 86))


def _paint_pond(land: Land, rng, length: float) -> None:
    """Around the bridge"""
    start, end = (limit * length for limit in BRIDGE)
    gravel = (214, 200, 176)
    land.polygon(
        [
            (-40, (GATES[1] + 0.01) * length),
            (40, (GATES[1] + 0.01) * length),
            (34, start + 20),
            (-34, start + 20),
        ],
        gravel,
    )
    land.polygon(
        [(-34, end - 20), (34, end - 20), (46, TOWN * length), (-46, TOWN * length)],
        gravel,
    )
    half = GROUND_WIDTH / 2
    edges = (
        (34, (150, 146, 140)),
        (28, (190, 186, 178)),
        (21, (76, 142, 160)),
        (6, (88, 166, 180)),
    )
    for grow, color in edges:
        top = [
            (x, end - 28 + grow + 9 * math.sin(x / 47))
            for x in range(-int(half), int(half) + 1, 10)
        ]
        low = [
            (x, start + 28 - grow + 9 * math.sin(x / 39 + 1))
            for x in range(-int(half), int(half) + 1, 10)
        ]
        land.polygon(low + top[::-1], color)
    for _ in range(170):  # Evening sky in the water
        x, z = rng.uniform(-half, half), rng.uniform(start + 30, end - 32)
        size = rng.uniform(8, 26)
        color = rng.choice(
            ((255, 206, 176), (150, 204, 206), (240, 166, 168), (120, 190, 196))
        )
        land.line([(x - size, z), (x + size, z)], color, 1.6)


def _paint_street(land: Land, rng, length: float) -> None:
    start, end = TOWN * length, length + 1700
    land.polygon(
        [(-ROAD - 8, start), (ROAD + 8, start), (ROAD + 8, end), (-ROAD - 8, end)],
        (96, 80, 112),
    )
    z = start
    row = 0
    while z < end:
        x = -ROAD - (12 if row % 2 else 0)
        while x < ROAD:
            right = min(x + 24, ROAD)
            tone = mix((178, 156, 170), (144, 126, 152), rng.random())
            left = max(x, -ROAD)
            if right - left > 3:
                corners = [
                    (left + 0.8, z + 0.8),
                    (right - 0.8, z + 0.8),
                    (right - 0.8, z + 14),
                    (left + 0.8, z + 14),
                ]
                land.polygon(corners, tone)
            x += 24
        z += 15
        row += 1
    for _ in range(900):  # Petals
        x, z = rng.uniform(-110, 110), rng.uniform(0.52 * length, length + 900)
        land.circle(x, z, rng.uniform(0.9, 1.8), rng.choice(BLOSSOM[1:]))


class _HighPanorama(Panorama):
    ABOVE = 380


def _add_mountain(sky: Panorama, color, snow, mist: float) -> None:
    """The large volcano, in front of us"""
    height, half = 158 * sky.zoom, 250 * sky.zoom
    middle = 0.5 * 360 * sky.zoom
    columns = np.arange(sky.width)
    far = np.abs(columns - middle - 20 * sky.zoom)
    ratio = np.clip(1 - far / half, 0, 1)
    tops = height * np.minimum(ratio**1.75 * 1.12, 0.93)
    wobble = 7 * np.sin(columns / (5.0 * sky.zoom)) + 5 * np.sin(
        columns / (2.3 * sky.zoom)
    )
    above = np.arange(int(height) + 2, 0, -1, dtype=np.float32)[:, None]
    cover = np.clip(tops[None] - above + 0.5, 0, 1)
    white = np.clip((above - (0.6 * height + wobble[None] * sky.zoom)) / 2, 0, 1)
    light = np.clip(0.5 - (columns - middle - 20 * sky.zoom) / (70 * sky.zoom), 0, 1)
    color, snow, haze = (np.array(c, np.float32) for c in (color, snow, sky.haze))
    image = color * (0.9 + 0.2 * light[None, :, None])
    image = (
        image + (snow * (0.86 + 0.14 * light[None, :, None]) - image) * white[..., None]
    )
    fade = mist * np.clip(1 - above / (0.75 * height), 0, 1)[..., None]
    image = image + (haze - image) * fade
    rows = len(above)
    part = sky.pixels[sky.horizon - rows : sky.horizon]
    part += (image - part) * cover[..., None]


def _add_far_bamboos(sky: Panorama, color, light, seed: int) -> None:
    rng = random.Random(seed)
    zoom = sky.zoom
    for depth, count in ((0.75, 90), (0.5, 64), (0.25, 40)):
        tone = [float(c) for c in mix(color, light, depth)]
        for _ in range(count):
            x = rng.uniform(0, sky.width)
            near = abs(x - 180 * zoom) / (180 * zoom)
            if near < 0.2 * (1.2 - depth):
                continue
            size = rng.uniform(2.4, 5.0) * (1.5 - depth) * zoom
            top = rng.uniform(-8, 8) * zoom
            points = np.array(
                [
                    (x, 0),
                    (x + size, 0),
                    (x + size + top * 0, sky.horizon),
                    (x, sky.horizon),
                ]
            )
            cv2.fillPoly(sky.pixels, [points.astype(np.int32)], tone, cv2.LINE_AA)
        for _ in range(count * 5):  # Leaves, mostly high
            x, y = rng.uniform(0, sky.width), abs(rng.gauss(0, 95)) * zoom
            angle = rng.uniform(20, 160)
            size = (int(rng.uniform(9, 20) * zoom), max(1, int(2.6 * zoom)))
            if y < sky.horizon:
                cv2.ellipse(
                    sky.pixels,
                    (int(x), int(y)),
                    size,
                    angle,
                    0,
                    360,
                    tone,
                    -1,
                    cv2.LINE_AA,
                )


def create_sky(zoom: float) -> Sky:
    panoramas = []
    for region, colors in (
        (FOREST, ((120, 176, 92), (176, 214, 120), (250, 250, 196))),
        (SHRINE, ((136, 170, 96), (212, 206, 126), (255, 238, 178))),
        (POND, ((104, 138, 214), (250, 176, 178), (255, 222, 170))),
        (STREET, ((62, 62, 148), (178, 104, 168), (255, 168, 140))),
        (NIGHT, ((16, 18, 66), (44, 40, 112), (130, 92, 158))),
    ):
        sky = _HighPanorama(zoom, colors, HAZES[region], seed=region)
        if region in (FOREST, SHRINE):
            sky.glow(0.2, 120, 150, (255, 255, 226), 0.9)
            dark = ((74, 128, 72), (122, 126, 66))[region]
            _add_far_bamboos(sky, dark, colors[2], region)
            sky.glow(0.2, 40, 90, (255, 255, 220), 0.75)
        elif region == POND:
            sky.glow(0.2, 20, 190, (255, 236, 176), 0.8)
            sky.clouds((255, 232, 226), 150, 330, 0.5, 7)
            _add_mountain(sky, (126, 128, 190), (255, 246, 244), 0.75)
            sky.ridge(34, (132, 156, 150), 60)
        elif region == STREET:
            sky.glow(0.2, 10, 200, (255, 190, 140), 0.75)
            sky.clouds((246, 150, 170), 130, 320, 0.45, 7)
            _add_mountain(sky, (92, 78, 150), (252, 214, 224), 0.6)
            sky.ridge(36, (98, 72, 128), 50)
        else:
            sky.glow(0.2, 0, 190, (232, 140, 150), 0.6)
            rng = random.Random(3)
            for _ in range(170):
                x, y = rng.uniform(0, 1), rng.uniform(120, 372)
                light = rng.uniform(0.3, 1.0)
                sky.disc(
                    x,
                    y,
                    rng.choice((0.5, 0.6, 0.9)),
                    mix((70, 66, 140), (255, 250, 226), light),
                )
            _add_mountain(sky, (58, 54, 122), (206, 196, 238), 0.45)
            sky.ridge(36, (52, 42, 98), 50)
        panoramas.append(sky.get())
    return Sky(panoramas, round(_HighPanorama.ABOVE * zoom), list(HAZES))

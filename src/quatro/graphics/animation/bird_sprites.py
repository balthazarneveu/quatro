"""Images of the stork and of its valley, soft and without outline."""

import math
from typing import Sequence, Tuple

import numpy as np
import pygame

from quatro.graphics.canvas import Canvas
from quatro.graphics.model import Model

WHITE, CREAM = (255, 253, 248), (246, 238, 228)
BLACK, GRAY = (46, 46, 62), (70, 70, 92)
RED, ORANGE = (236, 84, 58), (250, 130, 70)
WRIST, TIP = 9.5, 21.0  # Along the wing
WING_LEVELS, BENDS = 9, 3  # Images: height of the wings, and of their ends


def mix(color, other, ratio: float):
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def _add_wing(model: Model, side: int, lift: float, bend: float) -> None:
    """lift, bend: angles in degrees, of the arm then of the hand"""

    def place(span: float, z: float, up: float = 0.0):
        """Point of the wing, curved"""
        x, y = 1.2, 0.9
        for k in range(8):  # Small straight pieces
            start, end = TIP * k / 8, TIP * (k + 1) / 8
            part = min(span, end) - start if span < end or k < 7 else span - start
            if part <= 0:
                break
            ratio = min(max((start - 0.5 * WRIST) / (0.8 * WRIST), 0.0), 1.0)
            angle = math.radians(lift + bend * ratio)
            x += part * math.cos(angle)
            y += part * math.sin(angle)
        # The leading edge goes forward up to the wrist, then backward
        return side * x, y + up, z

    def edge(span: float) -> float:
        if span < WRIST:
            return 2.6 + 2.0 * math.sin(0.5 * math.pi * span / WRIST)
        return 4.6 - 3.4 * ((span - WRIST) / (TIP - WRIST)) ** 1.6

    def feather(start, angle, length, width, color, layer) -> None:
        """angle: 0 = backward, 90 = to the end of the wing"""
        turn = math.radians(angle)
        along = math.sin(turn), -math.cos(turn)
        across = -along[1], along[0]
        points = []
        for a, b in (
            (0, -0.4), (0.6, -0.5), (0.9, -0.34), (1.0, 0), (0.9, 0.34), (0.6, 0.5), (0, 0.4)
        ):  # fmt: skip
            span = start[0] + along[0] * a * length + across[0] * b * width
            z = start[1] + along[1] * a * length + across[1] * b * width
            points.append(place(span, z))
        model.face(points, color, layer=layer)

    for k in range(8):  # Along the arm
        span = 0.6 + 1.25 * k
        color = BLACK if k % 2 else GRAY
        feather((span, 0.6), 4 + 2.5 * k, 5.6 - 0.04 * k, 2.0, color, 0.02 * k)
    for k in range(8):  # Fingers
        ratio = k / 7
        start = WRIST + 0.3 + 4.6 * ratio, 1.6 + 1.1 * math.sin(2.4 * ratio)
        length = 6.4 + 1.8 * math.sin(math.pi * (0.25 + 0.6 * ratio))
        color = GRAY if k % 2 else BLACK
        feather(start, 20 + 66 * ratio, length, 1.85, color, 0.2 + 0.02 * k)
    steps = [0, 2.5, 5, 7.5, WRIST, 11.5, 13.5, 15.2]
    low = [-1.9, -2.0, -2.0, -1.9, -1.4, -0.4, 0.9, 2.2]
    for index in range(len(steps) - 1):  # White part, two rows of small feathers
        a, b = steps[index : index + 2]
        for up, back, color, layer in ((0.15, 0, CREAM, 1.0), (0.3, 0.45, WHITE, 1.4)):
            za = low[index] + back * (edge(a) - low[index])
            zb = low[index + 1] + back * (edge(b) - low[index + 1])
            points = [place(a, edge(a), up), place(b, edge(b), up)]
            points += [place(b, zb, up), place((a + b) / 2, (za + zb) / 2 - 0.5, up)]
            model.face(points + [place(a, za, up)], color, layer=layer)


def _add_body(model: Model) -> None:
    for k in range(-3, 4):  # Tail
        turn = math.radians(11 * k)
        x, z = math.sin(turn), -math.cos(turn)
        points = [(0.3 * k, 0.5, -5.2), (x * 5 - 0.9, 0.3, -5 + z * 5)]
        points += [(x * 5.6, 0.3, -5 + z * 5.6), (x * 5 + 0.9, 0.3, -5 + z * 5)]
        model.face(points, WHITE if k % 2 else CREAM)
    for x in (-0.55, 0.55):  # Legs behind
        model.rod((x, -0.4, -5), (0.8 * x, -0.2, -14), 0.5, RED)
    body = [(-6.5, 0.4, 0.9, 0.8), (-4.5, 0.3, 2.8, 2.5), (-1.5, 0.2, 4.2, 3.9)]
    body += [(2, 0.2, 4.4, 4.2), (4.6, 0.4, 3.4, 3.3), (6.5, 0.6, 2.2, 2.1)]
    body += [(9, 0.8, 1.6, 1.5), (12.5, 1.0, 1.35, 1.35), (13.8, 1.2, 2.0, 2.0)]
    body += [(15.2, 1.2, 1.9, 1.8), (16.2, 1.1, 0.9, 0.9)]
    model.tube(body, WHITE, 12)
    beak = [(16.0, 1.1, 0.95, 0.95), (18.5, 1.0, 0.6, 0.6), (21.5, 0.9, 0.12, 0.12)]
    model.tube(beak, RED, 8)


def create_stork(lift: float, bend: float, scale: float) -> pygame.Surface:
    """Flying, seen from behind"""
    model = Model()
    for side in (-1, 1):
        _add_wing(model, side, lift, bend)
    _add_body(model)
    size = round(50 * scale), round(44 * scale)
    return model.render(size, scale, outline=(112, 104, 128), border=0.9 * scale / 7.8)


def create_poses(scale: float) -> dict:
    """(level of the wings, bend of their ends)"""
    poses = {}
    for level in range(WING_LEVELS):
        lift = 4 + 46 * (2 * level / (WING_LEVELS - 1) - 1)
        for bend in range(BENDS):
            angle = (-34, -7, 18)[bend]
            poses[level, bend] = create_stork(lift, angle, scale)
    return poses


def create_perched_stork(scale: float) -> pygame.Surface:
    """Standing in the nest, seen from behind, wings folded"""
    canvas = Canvas(240, 330)
    for x in (-15, 15):
        canvas.line((x, 90), (x * 1.1, 160), RED, 7)
    canvas.polygon([(-9, -40), (9, -40), (15, -118), (-15, -118)], WHITE, False)
    canvas.ellipse(0, -126, 42, 42, WHITE, 0, False)
    canvas.polygon([(16, -134), (16, -118), (82, -112)], RED, False)
    canvas.ellipse(12, -130, 7, 8, BLACK, 0, False)
    canvas.ellipse(0, 20, 108, 168, CREAM, 0, False)
    canvas.ellipse(0, 14, 96, 156, WHITE, 0, False)
    for side in (-1, 1):
        for k in range(5):
            color = BLACK if k % 2 else GRAY
            x = side * (36 - 6.5 * k)
            canvas.ellipse(x, 66 + 6 * k, 15, 96, color, side * -7, False)
        canvas.ellipse(side * 36, 2, 42, 104, mix(CREAM, GRAY, 0.12), side * -9, False)
        canvas.ellipse(side * 35, -3, 36, 96, WHITE, side * -9, False)
    image = canvas.get()
    size = round(24 * scale), round(33 * scale)
    return pygame.transform.smoothscale(image, size)


def create_chick(open_beak: bool) -> pygame.Surface:
    """Only the top: it looks out of the nest"""
    canvas = Canvas(90, 120)
    down, light = (226, 224, 230), (250, 249, 250)
    canvas.ellipse(0, 46, 50, 80, down, 0, False)
    canvas.ellipse(0, -8, 52, 50, down, 0, False)
    canvas.ellipse(-3, -11, 44, 41, light, 0, False)
    for x in (-11, 11):
        canvas.ellipse(x, -12, 7, 9, BLACK, 0, False)
    if open_beak:
        canvas.polygon([(-9, -4), (9, -4), (0, -44)], (80, 74, 84), False)
        canvas.polygon([(-9, 0), (9, 0), (0, 18)], (250, 150, 110), False)
        canvas.polygon([(-5, -4), (5, -4), (0, -30)], (250, 150, 110), False)
    else:
        canvas.polygon([(-7, -4), (7, -4), (0, 20)], (80, 74, 84), False)
    return canvas.get()


def create_nest(front: bool) -> pygame.Surface:
    """Made of sticks. Only its closest part when it is in the front"""
    canvas = Canvas(420, 150)
    rng = np.random.default_rng(3)
    if not front:
        canvas.ellipse(0, -14, 360, 76, (104, 78, 62), 0, False)
        canvas.ellipse(0, -8, 320, 58, (74, 56, 52), 0, False)
        return canvas.get()
    colors = ((150, 112, 78), (176, 136, 94), (122, 90, 68), (196, 158, 112))
    for k in range(330):
        angle = rng.uniform(0, math.pi)
        row = (k / 330) ** 0.8
        width = 192 - 62 * (1 - row)
        x = width * math.cos(angle)
        y = 62 - 62 * row + 20 * math.sin(angle) * (0.3 + row) - 12
        turn = rng.uniform(-0.28, 0.28) - 0.2 * math.cos(angle)
        half = rng.uniform(20, 42)
        dx, dy = half * math.cos(turn), half * math.sin(turn)
        color = mix(colors[rng.integers(4)], (70, 50, 60), 0.35 * (1 - row))
        canvas.line((x - dx, y - dy), (x + dx, y + dy), color, rng.uniform(3, 6))
    return canvas.get()


def create_bell_tower() -> pygame.Surface:
    """Old stone tower, the nest is on the top"""
    canvas = Canvas(240, 460)
    stone, dark, light = (232, 196, 158), (184, 138, 124), (250, 222, 184)
    canvas.polygon([(-74, 226), (-64, -190), (64, -190), (74, 226)], stone, False)
    canvas.polygon([(20, 226), (18, -190), (64, -190), (74, 226)], dark, False)
    rng = np.random.default_rng(1)
    for row in range(19):
        y = -170 + 21 * row
        half = 64 + 10 * (y + 190) / 416
        for k in range(5):
            if rng.random() < 0.5:
                continue
            x = -half + 12 + 25 * k + 12 * (row % 2)
            if x > half - 14:
                continue
            base = dark if x > 16 else stone
            shade = mix(base, light if rng.random() < 0.5 else dark, 0.3)
            canvas.box(x, y, 21, 15, shade, 3, False)
    canvas.box(0, -196, 156, 20, light, 4, False)
    canvas.box(48, -196, 60, 20, mix(dark, light, 0.3), 4, False)
    canvas.box(0, -182, 140, 10, dark, 2, False)
    for x in (-26, 30):  # Arches with a bell
        canvas.ellipse(x, -130, 32, 34, (92, 66, 92), 0, False)
        canvas.box(x, -108, 32, 46, (92, 66, 92), 0, False)
        canvas.ellipse(x, -112, 20, 22, (224, 170, 80), 0, False)
        canvas.box(x, -102, 25, 7, (246, 196, 96), 2, False)
    canvas.box(0, -74, 152, 9, light, 2, False)
    return canvas.get()


def _soften(image: pygame.Surface, top, bottom) -> pygame.Surface:
    """Light coming from above"""
    column = pygame.Surface((1, 2))
    column.set_at((0, 0), top)
    column.set_at((0, 1), bottom)
    light = pygame.transform.smoothscale(column, image.get_size())
    image.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return image


def create_fir(seed: int) -> pygame.Surface:
    """Tall, with irregular branches, lit from the left"""
    rng = np.random.default_rng(seed)
    canvas = Canvas(110, 220)
    dark, light = (70, 116, 98), (122, 168, 118)
    canvas.box(0, 98, 9, 22, (110, 80, 72), 1, False)
    for step in range(9):
        ratio = step / 8
        bottom = 94 - 168 * ratio
        half = 46 * (1 - ratio) ** 0.85 + 7
        top = bottom - 44 + 10 * ratio
        for side, color in ((1, dark), (-1, light)):
            color = mix(color, dark, 0.45 * (step % 2))
            reach = half * rng.uniform(0.84, 1.08)
            points = [(0, top), (side * reach * 0.5, bottom - 14)]
            points += [(side * reach, bottom + 2), (side * reach * 0.55, bottom - 3)]
            points += [(side * reach * 0.3, bottom + 5), (0, bottom)]
            canvas.polygon(points, color, False)
    return _soften(canvas.get(), (255, 255, 250), (176, 186, 210))


def create_leafy_tree(seed: int, colors: Sequence[Tuple[int, int, int]]):
    """Foliage made of many small touches, like a painting. colors: dark, middle, light"""
    rng = np.random.default_rng(seed)
    canvas = Canvas(190, 200)
    trunk = (112, 84, 78)
    canvas.polygon([(-9, 96), (-5, 10), (5, 10), (9, 96)], trunk, False)
    canvas.line((0, 40), (-32, 0), trunk, 6)
    canvas.line((0, 34), (34, -8), trunk, 6)
    blobs = [(-42, -6, 40), (40, -10, 42), (0, -44, 50), (-6, 8, 40)]
    blobs += [(-26, -38, 36), (30, -42, 34)]
    for depth, color in enumerate(colors):
        for x, y, radius in blobs:
            for _ in range(20):
                angle = rng.uniform(0, 2 * math.pi)
                far = radius * math.sqrt(rng.uniform(0, 1)) * (1 - 0.14 * depth)
                px = x + far * math.cos(angle) - 7 * depth
                py = y + far * math.sin(angle) - 9 * depth
                size = rng.uniform(13, 24) * (1 - 0.24 * depth)
                tint = mix(color, colors[min(depth + 1, 2)], rng.uniform(0, 0.4))
                canvas.ellipse(px, py, size, 0.8 * size, tint, 0, False)
    return canvas.get()


def create_cottage() -> pygame.Surface:
    """Of the village, with a light in the evening"""
    canvas = Canvas(150, 120)
    canvas.polygon([(-50, 56), (-50, 2), (12, 2), (12, 56)], (255, 230, 196), False)
    canvas.polygon(
        [(12, 56), (12, 2), (36, -30), (58, 2), (58, 56)], (214, 168, 150), 0
    )
    canvas.polygon([(-60, 8), (-34, -36), (38, -36), (10, 8)], (214, 116, 92), False)
    canvas.polygon([(38, -36), (64, 8), (58, 10), (34, -28)], (160, 84, 88), False)
    canvas.box(-36, -40, 14, 26, (190, 140, 126), 1, False)
    for x in (-32, -8):
        canvas.box(x, 28, 13, 17, (255, 214, 110), 2, False)
    canvas.box(36, 38, 15, 34, (128, 84, 84), 2, False)
    return canvas.get()


def create_bush(color, flowers=None) -> pygame.Surface:
    rng = np.random.default_rng(5)
    canvas = Canvas(140, 80)
    for depth in range(3):
        for _ in range(34):
            x = rng.uniform(-50, 50) * (1 - 0.12 * depth) - 3 * depth
            y = 22 - rng.uniform(0, 44) * (1 - (x / 62) ** 2) - 3 * depth
            tint = mix(color, (255, 250, 190), 0.16 * depth + rng.uniform(0, 0.1))
            size = 24 - 5 * depth
            canvas.ellipse(x, y, size, 0.75 * size, tint, 0, False)
    if flowers:
        for _ in range(22):
            x = rng.uniform(-50, 50)
            y = 20 - rng.uniform(0, 46) * (1 - (x / 62) ** 2)
            canvas.ellipse(x, y, 7, 7, flowers, 0, False)
    return canvas.get()


def create_light(color, size: int = 96) -> pygame.Surface:
    """Small light flying in the air"""
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    half = size // 2
    for radius in range(half, 0, -1):
        ratio = 1 - radius / half
        alpha = int(min(255, 170 * ratio**2 + (255 if ratio > 0.7 else 0)))
        tint = mix(color, (255, 255, 255), min(1.0, 1.25 * ratio**2))
        pygame.draw.circle(image, (*tint, alpha), (half, half), radius)
    return image


def create_thermal(color, size=(150, 420)) -> pygame.Surface:
    """Column of warm air"""
    width, height = size
    x = np.linspace(-1, 1, width)[:, None]
    y = np.linspace(0, 1, height)[None, :]
    wave = 0.12 * np.sin(9 * y + 1)
    light = np.clip(1 - np.abs(x - wave) / (0.55 + 0.25 * (1 - y)), 0, 1) ** 1.3
    light = light * np.minimum(1, 3.5 * y) * np.minimum(1, 4 * (1 - y))
    image = pygame.Surface(size, pygame.SRCALPHA)
    image.fill((*color, 0))
    alpha = pygame.surfarray.pixels_alpha(image)
    alpha[:] = 130 * light
    del alpha
    return image


def create_mist(seed: int, color, size=(420, 110)) -> pygame.Surface:
    """Flat and very soft"""
    width, height = size
    rng = np.random.default_rng(seed)
    x = np.linspace(-1, 1, width)[:, None]
    y = np.linspace(-1, 1, height)[None, :]
    light = np.zeros((width, height))
    for _ in range(9):
        cx, cy = rng.uniform(-0.55, 0.55), rng.uniform(-0.3, 0.3)
        far = ((x - cx) / rng.uniform(0.25, 0.42)) ** 2
        far = far + ((y - cy) / rng.uniform(0.35, 0.6)) ** 2
        light += rng.uniform(0.4, 0.8) * np.exp(-1.6 * far)
    light *= np.clip(3 * (1 - np.abs(x)), 0, 1) * np.clip(3 * (1 - np.abs(y)), 0, 1)
    image = pygame.Surface(size, pygame.SRCALPHA)
    image.fill((*color, 0))
    alpha = pygame.surfarray.pixels_alpha(image)
    alpha[:] = 160 * (1 - np.exp(-1.1 * light))
    del alpha
    return image


def create_shadow(pose: pygame.Surface) -> pygame.Surface:
    """Of the bird, on the ground"""
    width, height = pose.get_size()
    image = pygame.transform.smoothscale(
        pose, (round(0.8 * width), round(0.3 * height))
    )
    image.fill((0, 0, 0, 74), special_flags=pygame.BLEND_RGBA_MULT)
    image.fill((30, 34, 70, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return image

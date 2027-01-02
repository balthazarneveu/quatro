"""Images of the whale, its jet of water, and its friends."""

import math
import random
from typing import List, Sequence

import numpy as np
import pygame

from quatro.graphics.animation.dolphin_sprites import (
    INK,
    WideSky,
    draw_shape,
    gradient,
    paint_sea,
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
MORNING, NOON, EVENING, NIGHT = range(4)
BACK, SIDE, LIGHT = (54, 96, 172), (78, 130, 206), (222, 238, 252)
DARK = (38, 66, 134)
WHALE_SIZE = (580, 480)
WATERLINE = 330  # From the top of the image of the whale
HOLE = 76  # Same thing: the blowhole
REST, GULP, BLOW = range(3)  # Faces
LEVELS = 6  # Of the cheeks
SKIES = (  # From the top to the horizon
    ((84, 178, 226), (150, 214, 236), (222, 242, 232), (255, 244, 220)),
    ((60, 150, 232), (128, 198, 246), (196, 230, 250), (240, 248, 246)),
    ((92, 74, 168), (196, 110, 180), (255, 150, 140), (255, 212, 150)),
    ((10, 14, 54), (22, 32, 92), (40, 66, 134), (74, 124, 168)),
)
SEAS = (
    ((196, 234, 226), (74, 178, 206), (26, 120, 180)),
    ((150, 220, 240), (40, 150, 214), (18, 98, 176)),
    ((255, 196, 150), (176, 104, 160), (66, 58, 138)),
    ((64, 112, 160), (26, 50, 112), (12, 22, 66)),
)
SUNS = ((255, 250, 226), (255, 255, 246), (255, 230, 160), (170, 240, 230))
FRONT = ((30, 128, 186), (22, 110, 186), (78, 62, 142), (16, 30, 82))


def create_sky(hour: int, width: int, height: int, zoom: float) -> pygame.Surface:
    """Its bottom is the horizon"""
    sky = WideSky(zoom, SKIES[hour], SKIES[hour][-1], 21)
    left = 360 / 900  # Right side of the visible part
    if hour == MORNING:
        sky.glow(0.28 * left, 170, 230, (255, 250, 216), 0.8)
        sky.clouds((255, 255, 255), 20, 260, 0.32, 3.0)
    elif hour == NOON:
        sky.glow(0.8 * left, 290, 150, (255, 255, 240), 0.7)
        sky.clouds((255, 255, 255), 10, 300, 0.3, 2.6)
    elif hour == EVENING:
        sky.glow(0.5 * left, 20, 260, (255, 220, 140), 0.9)
        sky.clouds((255, 176, 160), 30, 330, 0.34, 5.0)
        sky.clouds((140, 84, 170), 180, 345, 0.3, 6.0)
    else:
        sky.glow(0.5 * left, 0, 190, (96, 176, 180), 0.6)
        rng = random.Random(4)
        for _ in range(230):
            x, y = rng.uniform(0, 0.4), rng.uniform(70, 345)
            light = rng.uniform(0.6, 1.0) ** 2
            color = mix(SKIES[NIGHT][1], (240, 246, 255), light)
            sky.disc(x, y, rng.uniform(0.35, 0.95), color)
    sky.ridge(16, mix(SKIES[hour][-1], FRONT[hour], 0.45), 70, 0.2, 0.4)
    rows = height * 360 * zoom / width
    pixels = sky.pixels[round(sky.horizon - rows) : sky.horizon, : round(360 * zoom)]
    return to_surface(pixels, (width, height))


def create_sea(hour: int, width: int, height: int) -> pygame.Surface:
    power = (0.5, 0.35, 1.2, 0.55)[hour]
    return paint_sea(SEAS[hour], SUNS[hour], power, width, height, 30 + hour)


def create_front(hour: int, width: int, height: int) -> pygame.Surface:
    """Water in front of the whale: clear at the top, then opaque"""
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    top, bottom = mix(SEAS[hour][1], FRONT[hour], 0.5), mix(FRONT[hour], INK, 0.2)
    for row in range(height):
        ratio = row / height
        color = mix(top, bottom, ratio)
        alpha = round(255 * min(1.0, 4 * ratio, 0.3 + 0.95 * ratio))
        pygame.draw.line(image, (*color, alpha), (0, row), (width, row))
    return image.convert_alpha()


def create_aurora(width: int, height: int, seed: int, colors) -> pygame.Surface:
    """Curtain of light, to add to the sky. Repeated on the sides"""
    rows, columns = height // 4, width // 4
    rng = np.random.default_rng(seed)
    x = np.arange(columns) / columns * 2 * math.pi
    edge = 0.72 + 0.12 * np.sin(x + seed) + 0.07 * np.sin(3 * x + 2 * seed)
    folds = 0.5 + 0.5 * create_noise(rng, 1, columns, 5)[0]
    folds *= 0.7 + 0.3 * np.sin(2 * x + 1.3 * seed)
    y = np.arange(rows)[:, None] / rows
    below = np.clip((edge[None] - y) / 0.2, 0, 1) ** 1.5
    above = np.exp(-np.clip(edge[None] - y, 0, 1) * 2.6)
    below = below * np.clip(y / 0.3, 0, 1)
    light = np.clip(1.5 * below * above * folds[None], 0, 1)
    ratio = np.clip((edge[None] - y) * 1.9, 0, 1)[..., None]
    color = np.array(colors[0], float) * (1 - ratio) + np.array(colors[1]) * ratio
    return to_surface(light[..., None] * color, (width, height))


# The whale, in front of us


def create_whale(level: int, face: int) -> pygame.Surface:
    """level: 0 to LEVELS - 1, how much water is in its cheeks"""
    full = level / (LEVELS - 1)
    shift = WHALE_SIZE[1] / 2
    canvas = create_soft_canvas(
        *WHALE_SIZE, SIDE, outline=INK, border=4, offset=(0, -shift)
    )
    wide = 168 + 42 * full
    for side in (-1, 1):  # Flippers
        fin = [(130, 300), (200, 268), (262, 290), (276, 330), (236, 348), (150, 372)]
        shape = [(side * (x + 12 * full), y) for x, y in fin]
        draw_shape(canvas, smooth_curve(shape, 6, True), BACK)
    half = [(0, 62), (52, 66), (104, 92), (146, 146), (wide, 222), (wide + 12, 300)]
    half += [(wide - 6, 380), (110, 452), (0, 470)]
    outline = half + [(-x, y) for x, y in reversed(half[1:-1])]
    body = smooth_curve(outline, 7, True)
    if full > 0.1 and face != BLOW:  # Cheeks full of water
        for side in (-1, 1):
            size = 96 + 66 * full
            canvas.ellipse(side * (wide - 30), 272, size * 1.1, size, SIDE)
    draw_shape(canvas, body, SIDE)
    top = [(0, 64), (50, 68), (100, 94), (138, 142), (118, 152), (72, 126), (0, 116)]
    top += [(-x, y) for x, y in reversed(top[1:-1])]
    canvas.polygon(smooth_curve(top, 6, True), BACK, False)
    for side in (-1, 1):  # Light from the sky
        shine = [(34, 78), (76, 92), (112, 128), (100, 126), (68, 102), (34, 88)]
        shape = [(side * x, y) for x, y in shine]
        color = mix(BACK, WHITE, 0.34 if side < 0 else 0.16)
        canvas.polygon(smooth_curve(shape, 5, True), color, False)
    # Throat, with its folds
    low = 236 + 14 * full
    belly = [(0, low), (76, low + 4), (wide - 34, low - 26), (wide - 14, low + 30)]
    belly += [(wide - 26, 380), (104, 444), (0, 462)]
    belly += [(-x, y) for x, y in reversed(belly[1:-1])]
    canvas.polygon(smooth_curve(belly, 7, True), LIGHT, False)
    shade = mix(LIGHT, SIDE, 0.4)
    for index in range(-4, 5):
        x = index * (30 + 6 * full)
        fold = [(x * 0.9, low + 32 - 2.2 * abs(index)), (x * 1.08, 360), (x * 0.8, 446)]
        points = smooth_curve(fold, 8)
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, shade, 4)
    for side in (-1, 1):
        if full > 0.1 and face != BLOW:
            size = 96 + 66 * full
            color = mix(SIDE, WHITE, 0.12)
            x = side * (wide - 30)
            canvas.ellipse(x, 272, 1.1 * size - 8, size - 8, color, 0, False)
            shine = 0.26 * size, 0.17 * size, (190, 226, 250)
            canvas.ellipse(x - 0.14 * size, 272 - 0.24 * size, *shine, 20, False)
        canvas.ellipse(side * (wide - 40), 274, 44, 24, (255, 150, 170), 0, False)
    _draw_face(canvas, face, full, wide, low)
    # Blowhole
    for side in (-1, 1):
        canvas.ellipse(side * 12, 79, 19, 9, DARK, 14 * side, False)
    rng = random.Random(6)
    for _ in range(13):  # Freckles
        x = rng.choice((-1, 1)) * rng.uniform(20, 120)
        size = rng.uniform(4, 9)
        y = 134 + abs(x) * 0.24 + rng.uniform(-16, 12)
        canvas.ellipse(x, y, size, 0.8 * size, mix(SIDE, WHITE, 0.45), 0, False)
    return canvas.get()


def _draw_face(canvas, face: int, full: float, wide: float, low: float) -> None:
    for side in (-1, 1):
        x = side * (96 + 12 * full)
        if face == REST:
            canvas.ellipse(x, 206, 36, 42, WHITE)
            canvas.ellipse(x - side * 3, 208, 27, 34, (24, 30, 72), 0, False)
            canvas.ellipse(x - side * 3 - 6, 199, 11, 13, WHITE, 0, False)
            canvas.ellipse(x - side * 3 + 6, 217, 5, 6, (150, 200, 240), 0, False)
        else:
            rise = -11 if face == BLOW else 8
            lid = [(x - 20, 210), (x, 210 + rise), (x + 20, 210)]
            points = smooth_curve(lid, 6)
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, INK, 7)
        brow = [
            (x - 18, 174 - 5 * (side < 0)),
            (x, 167),
            (x + 18, 174 - 5 * (side > 0)),
        ]
        points = smooth_curve(brow, 5)
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, DARK, 6)
    if face == GULP:  # Small closed mouth
        canvas.ellipse(0, low + 2, 40, 28, INK, 0, False)
        canvas.ellipse(0, low - 2, 30, 17, (255, 160, 170), 0, False)
        return
    mouth = [(-96, low - 10), (-60, low + 4), (0, low + 9)]
    mouth += [(60, low + 4), (96, low - 10)]
    points = smooth_curve(mouth, 9)
    if face == BLOW:
        smile = [(-70, low + 2), (0, low + 7), (70, low + 2), (44, low + 48)]
        smile += [(0, low + 62), (-44, low + 48)]
        draw_shape(canvas, smooth_curve(smile, 6, True), (150, 48, 84))
        canvas.ellipse(0, low + 46, 56, 24, (255, 128, 146), 0, False)
    for start, end in zip(points, points[1:]):
        canvas.line(start, end, INK, 7)


LEAPER_SIZE = (860, 520)


def create_leaper() -> pygame.Surface:
    """The whole whale, going to the right"""
    canvas = create_soft_canvas(*LEAPER_SIZE, SIDE, outline=INK, border=4)
    far = [(120, 60), (70, 150), (20, 214), (0, 206), (20, 130), (50, 50)]
    draw_shape(canvas, smooth_curve(far, 6, True), DARK)
    fluke = [(-318, 24), (-346, -24), (-404, -92), (-418, -66), (-376, 16)]
    fluke += [(-420, 66), (-410, 92), (-352, 66)]
    draw_shape(canvas, smooth_curve(fluke, 6, True), BACK)
    body = [(392, 10), (372, -52), (300, -102), (190, -128), (60, -130), (-70, -102)]
    body += [(-190, -48), (-290, 6), (-344, 26), (-340, 52), (-270, 58), (-150, 88)]
    body += [(0, 130), (140, 146), (270, 124), (366, 72)]
    draw_shape(canvas, smooth_curve(body, 8, True), SIDE)
    top = [(372, -50), (300, -100), (190, -126), (60, -128), (-70, -100), (-190, -46)]
    top += [(-290, 8), (-342, 28), (-280, 34), (-170, 4), (-50, -42), (70, -66)]
    top += [(190, -66), (300, -46)]
    canvas.polygon(smooth_curve(top, 7, True), BACK, False)
    hump = [(-130, -76), (-152, -116), (-186, -120), (-184, -52)]
    draw_shape(canvas, smooth_curve(hump, 5, True), BACK)
    shine = [(290, -84), (190, -112), (60, -114), (-50, -90), (60, -102), (190, -98)]
    canvas.polygon(smooth_curve(shine, 6, True), mix(BACK, WHITE, 0.4), False)
    belly = [(386, 22), (300, 26), (200, 40), (90, 62), (-30, 72), (-160, 74)]
    belly += [(-250, 56), (-150, 86), (0, 128), (140, 144), (270, 122), (362, 72)]
    canvas.polygon(smooth_curve(belly, 7, True), LIGHT, False)
    for index in range(6):
        y = 50 + 15 * index
        fold = [(352 - 14 * index, y - 6), (210, y + 10), (40, y + 22 + 3 * index)]
        points = smooth_curve(fold, 8)
        for start, end in zip(points, points[1:]):
            if end[1] < 138:
                canvas.line(start, end, mix(LIGHT, SIDE, 0.4), 4)
    mouth = smooth_curve([(388, 18), (310, 22), (236, 24), (196, 4)], 8)
    for start, end in zip(mouth, mouth[1:]):
        canvas.line(start, end, INK, 7)
    eye = smooth_curve([(196, -24), (214, -40), (234, -26)], 7)
    for start, end in zip(eye, eye[1:]):
        canvas.line(start, end, INK, 8)
    canvas.ellipse(184, 16, 44, 26, (255, 150, 170), 0, False)
    near = [(150, 72), (96, 96), (28, 190), (-18, 238), (0, 250), (70, 214), (160, 120)]
    draw_shape(canvas, smooth_curve(near, 7, True), mix(BACK, SIDE, 0.4))
    rng = random.Random(3)
    for _ in range(24):
        x, y = rng.uniform(-120, 300), rng.uniform(-92, -30)
        size = rng.uniform(4, 11)
        if y > -96 + abs(x - 130) * 0.28:
            canvas.ellipse(x, y, size, size, mix(SIDE, WHITE, 0.5), 0, False)
    return canvas.get()


def create_tail() -> pygame.Surface:
    """Out of the water. Its base is at the bottom"""
    canvas = create_soft_canvas(470, 400, BACK, outline=INK, border=4)
    stem = [(-46, 200), (-26, 70), (-15, -18), (15, -18), (26, 70), (46, 200)]
    draw_shape(canvas, stem, BACK)
    for side in (-1, 1):
        wing = [(0, -36), (50, -100), (130, -148), (206, -150), (190, -96), (128, -44)]
        wing = smooth_curve(wing + [(56, -8), (0, 14)], 6)
        draw_shape(canvas, [(side * x, y) for x, y in wing], BACK)
    canvas.polygon([(-24, 80), (24, 80), (14, -24), (-14, -24)], BACK, False)
    for side in (-1, 1):
        line = smooth_curve([(side * 12, -30), (side * 80, -92), (side * 172, -130)], 7)
        for start, end in zip(line, line[1:]):
            canvas.line(start, end, mix(BACK, WHITE, 0.35), 8)
    return canvas.get()


# Water


def create_column(width: int, height: int, tint: Color) -> pygame.Surface:
    """Texture of the jet, repeated vertically"""
    rng = np.random.default_rng(12)
    rows, columns = height, width
    flow = create_noise(rng, columns, rows, 90).T * 0.5
    fine = create_noise(rng, 4 * columns, rows, 44)[::4].T
    flow = flow[:rows, :columns] + 0.7 * fine[:rows, :columns]
    x = np.abs(np.arange(columns) - columns / 2 + 0.5) / (columns / 2)
    light = np.clip(0.62 + 0.55 * flow - 0.25 * x[None] ** 2, 0, 1)
    dark = np.array(mix(tint, (40, 130, 200), 0.3), float)
    pixels = dark + (np.array((250, 254, 255), float) - dark) * light[..., None]
    edge = 0.86 + 0.13 * flow
    alpha = np.clip((edge - x[None]) * 9, 0, 1) * (0.8 + 0.2 * light)
    return _with_alpha(pixels, alpha)


def _with_alpha(pixels: np.ndarray, alpha: np.ndarray) -> pygame.Surface:
    image = np.empty((*alpha.shape, 4), np.uint8)
    image[..., :3] = np.clip(pixels, 0, 255)
    image[..., 3] = np.clip(255 * alpha, 0, 255)
    size = alpha.shape[1], alpha.shape[0]
    return pygame.image.frombuffer(image.copy(), size, "RGBA").convert_alpha()


CROWN_SIZE = (460, 330)  # The top of the jet is 120 pixels below the top of the image
CROWN_TOP = 120
CROWN_FRAMES = 10


def create_crown(tint: Color, glowing: bool) -> List[pygame.Surface]:
    """Mushroom at the top of the jet: the water goes up, then falls on the sides"""
    shade = mix(tint, (50, 140, 210), 0.35)
    white = (230, 255, 250) if glowing else (250, 254, 255)
    rng = random.Random(9)
    streams = []
    for index in range(38):
        side = -1 if index % 2 else 1
        reach = rng.uniform(0.15, 1.0)
        streams.append((side, reach, rng.random(), rng.uniform(0.75, 1.2)))
    images = []
    for frame in range(CROWN_FRAMES):
        phase = frame / CROWN_FRAMES
        canvas = create_soft_canvas(*CROWN_SIZE, white, border=0)
        zero = CROWN_TOP - CROWN_SIZE[1] / 2
        for layer, (tone, grow) in enumerate(((shade, 7), (tint, 2), (white, -4))):
            for index in range(9):  # Boiling dome
                turn = math.pi * (index / 8)
                wave = 6 * math.sin(2 * math.pi * (phase + index * 0.37))
                x = 66 * math.cos(turn)
                y = zero - 30 * math.sin(turn) - wave + 6 - 3 * layer
                size = 62 + 12 * math.sin(index * 2.1) + grow - 9 * layer
                canvas.ellipse(x, y, size, 0.86 * size, tone, outlined=False)
            for side, reach, start, speed in streams:
                for step in range(7):  # Drops following each other
                    time = ((phase + start) % 1.0 + step) / 7
                    x = side * (26 + 186 * reach * time**0.85)
                    y = zero - 92 * speed * time * (1 - 1.15 * time) * (1.5 - reach)
                    y += 205 * time**2.3
                    size = (30 - 17 * time) * (1.1 - 0.3 * reach) + grow
                    size *= min(1.0, 3.5 * (1 - time))
                    if size > 1:
                        long = size * (1 + 0.8 * time)
                        canvas.ellipse(x, y, size, long, tone, outlined=False)
        images.append(canvas.get())
    return images


def create_mist(size: int, color: Color) -> pygame.Surface:
    y, x = np.mgrid[:size, :size].astype(np.float32)
    far = np.hypot(x - size / 2, y - size / 2) / (size / 2)
    alpha = 0.55 * np.clip(1 - far, 0, 1) ** 1.5
    pixels = np.empty((size, size, 3))
    pixels[:] = color
    return _with_alpha(pixels, alpha)


def create_rainbow(radius: int) -> pygame.Surface:
    """Soft arc of a circle"""
    height = round(0.8 * radius)
    y, x = np.mgrid[:height, : 2 * radius].astype(np.float32)
    far = np.hypot(x - radius, y - radius) / radius
    place = np.clip((0.99 - far) / 0.16, 0, 1)
    colors = [(255, 90, 100), (255, 170, 80), (255, 236, 110), (120, 226, 140)]
    colors += [(90, 180, 255), (170, 130, 250)]
    pixels = gradient(colors, 256)[(255 * place).astype(int)]
    alpha = (
        np.clip(np.sin(math.pi * place), 0, 1) ** 0.7
        * 0.62
        * np.clip((height - y) / 90, 0, 1)
    )
    return _with_alpha(pixels, alpha)


def create_foam(width: int, phase: float, tint: Color) -> pygame.Surface:
    """Around the whale, on the water"""
    height = round(0.3 * width)
    canvas = create_soft_canvas(width, height, WHITE, border=0)
    for index in range(44):
        turn = 2 * math.pi * index / 44
        wave = math.sin(3 * turn + 2 * math.pi * phase) + math.sin(7 * turn)
        x = 0.45 * width * math.cos(turn) * (1 + 0.02 * wave)
        y = 0.34 * height * math.sin(turn)
        size = 15 + 5 * math.sin(5 * index + 2 * math.pi * phase) + 5 * math.sin(turn)
        if math.sin(turn) > -0.35:
            canvas.ellipse(x, y + 4, 1.7 * size, size, tint, outlined=False)
    for index in range(44):
        turn = 2 * math.pi * index / 44
        wave = math.sin(3 * turn + 2 * math.pi * phase) + math.sin(7 * turn)
        x = 0.45 * width * math.cos(turn) * (1 + 0.02 * wave)
        y = 0.34 * height * math.sin(turn)
        size = 13 + 5 * math.sin(5 * index + 2 * math.pi * phase) + 5 * math.sin(turn)
        if math.sin(turn) > -0.35:
            canvas.ellipse(x, y, 1.6 * size, 0.9 * size, WHITE, outlined=False)
    return canvas.get()


# Friends


def create_friend(kind: int, happy: bool) -> pygame.Surface:
    """The bottom of the image is the bottom of their boat"""
    canvas = create_soft_canvas(190, 220, WHITE, outline=INK, border=3)

    def eyes(x, y, gap, size=11):
        for side in (-1, 1):
            if happy:
                arc = [(x + side * gap - 7, y + 3), (x + side * gap, y - 4)]
                arc += [(x + side * gap + 7, y + 3)]
                stroke_line(canvas, arc, INK, 4)
            else:
                canvas.ellipse(x + side * gap, y, size, size + 3, INK, 0, False)
                canvas.ellipse(x + side * gap - 2, y - 3, 4, 5, WHITE, 0, False)

    if kind == 0:  # Penguin on a beach ball
        _draw_ball(canvas, 0, 62, 86)
        for side in (-1, 1):
            canvas.ellipse(side * 17, 20, 26, 13, (255, 170, 60))
            up = -62 if happy else -14
            stroke(canvas, [(side * 30, -26), (side * 56, up)], (44, 58, 104), 17)
        canvas.ellipse(0, -24, 78, 90, (44, 58, 104))
        canvas.ellipse(0, -14, 52, 66, WHITE, outlined=False)
        canvas.ellipse(0, -62, 66, 58, (44, 58, 104))
        for side in (-1, 1):
            canvas.ellipse(side * 13, -58, 28, 32, WHITE, outlined=False)
        canvas.polygon([(-9, -52), (9, -52), (0, -40)], (255, 170, 60))
        eyes(0, -62, 13)
        stroke(canvas, [(-27, -37), (0, -31), (27, -37)], (255, 92, 92), 10)
    elif kind == 1:  # Crab in a bucket
        for side in (-1, 1):
            up = -64 if happy else -30
            arm = [(side * 40, 12), (side * 64, -6), (side * 62, up + 12)]
            stroke(canvas, arm, (240, 92, 72), 13)
            canvas.ellipse(side * 62, up, 44, 38, (255, 112, 84))
            notch = [(side * 62, up), (side * 54, up - 24), (side * 72, up - 24)]
            canvas.polygon(notch, INK, False)
            canvas.line((side * 15, -12), (side * 17, -44), INK, 11)
            canvas.line((side * 15, -12), (side * 17, -44), (255, 112, 84), 6)
            canvas.ellipse(side * 17, -46, 25, 26, WHITE)
        canvas.ellipse(0, 8, 98, 62, (255, 112, 84))
        canvas.ellipse(-16, -8, 34, 13, (255, 160, 130), 12, False)
        eyes(0, -46, 17, 10)
        smile = [(-12, 8), (0, 16), (12, 8)]
        stroke_line(canvas, smile, INK, 4)
        bucket = [(-58, 22), (58, 22), (44, 102), (-44, 102)]
        draw_shape(canvas, bucket, (255, 210, 74))
        canvas.polygon(
            [(-53, 50), (53, 50), (49, 72), (-49, 72)], (90, 200, 220), False
        )
        canvas.box(0, 24, 124, 13, (255, 228, 120), 6)
    elif kind == 2:  # Duck in a paper boat
        for side in (-1, 1):
            up = -44 if happy else 10
            stroke(canvas, [(side * 32, 6), (side * 58, up)], (255, 196, 60), 21)
        canvas.ellipse(0, 12, 84, 84, (255, 222, 90))
        canvas.ellipse(0, -40, 74, 68, (255, 222, 90))
        stroke(canvas, [(0, -74), (6, -88)], (255, 222, 90), 6)
        canvas.ellipse(0, -30, 36, 18, (255, 140, 50))
        canvas.line((-15, -30), (15, -30), (200, 90, 40), 3)
        eyes(0, -48, 18)
        for side in (-1, 1):
            canvas.ellipse(side * 27, -32, 13, 9, (255, 160, 130), 0, False)
        hull = [
            (-86, 32),
            (-30, 52),
            (0, 20),
            (30, 52),
            (86, 32),
            (52, 102),
            (-52, 102),
        ]
        draw_shape(canvas, hull, (250, 250, 255))
        canvas.polygon([(0, 22), (29, 52), (0, 100), (-29, 52)], (214, 226, 246), False)
        canvas.polygon(
            [(-70, 62), (70, 62), (64, 74), (-64, 74)], (255, 120, 130), False
        )
    else:  # Kitten in a cup
        fur, light = (244, 160, 92), (255, 238, 214)
        for side in (-1, 1):
            ear = [(side * 12, -66), (side * 37, -94), (side * 42, -52)]
            draw_shape(canvas, ear, fur)
            canvas.polygon(
                [(side * 20, -66), (side * 34, -82), (side * 36, -60)],
                (255, 170, 170),
                False,
            )
        canvas.ellipse(0, -36, 90, 76, fur)
        canvas.ellipse(0, -20, 44, 32, light, outlined=False)
        for x in (-11, 0, 11):
            canvas.line((x, -72), (x, -58), (206, 116, 60), 5)
        canvas.ellipse(0, -28, 11, 8, (240, 110, 120), 0, False)
        stroke_line(canvas, [(-10, -20), (0, -14), (10, -20)], INK, 3)
        eyes(0, -38, 22)
        stroke(canvas, [(54, 40), (84, 44), (78, 74), (46, 82)], (120, 200, 190), 11)
        cup = [(-62, 10), (62, 10), (54, 70), (32, 102), (-32, 102), (-54, 70)]
        draw_shape(canvas, cup, (150, 224, 210))
        for x in (-32, 0, 32):
            canvas.ellipse(x, 52, 20, 20, WHITE, outlined=False)
        canvas.ellipse(0, 11, 128, 17, (206, 246, 236))
        for side in (-1, 1):
            up = -62 if happy else 4
            stroke(canvas, [(side * 38, 2), (side * 50, up)], fur, 19)
            canvas.ellipse(side * 50, up, 25, 23, light)
    return canvas.get()


def stroke_line(canvas, points, color, width) -> None:
    points = smooth_curve(points, 5)
    for start, end in zip(points, points[1:]):
        canvas.line(start, end, color, width)


def _draw_ball(canvas, x: float, y: float, size: float) -> None:
    canvas.ellipse(x, y, size, size, WHITE)
    colors = ((255, 96, 104), (80, 180, 240), (255, 210, 80))
    for index, color in enumerate(colors):
        start = 2 * math.pi * index / 3 + 0.4
        points = [(x - 8, y - 12)]
        for step in range(7):
            turn = start + step / 6 * math.pi / 3
            points.append(
                (x + 0.5 * size * math.cos(turn), y + 0.5 * size * math.sin(turn))
            )
        canvas.polygon(points, color, False)
    canvas.ellipse(x - 8, y - 12, 15, 14, WHITE, outlined=False)


BALLOON_SIZE = (270, 400)
BASKET = 350  # Middle of the basket, from the top


def create_balloon(kind: int, lit: bool) -> pygame.Surface:
    palette = (
        ((255, 106, 110), (255, 232, 200)),
        ((88, 190, 226), (255, 246, 220)),
        ((255, 196, 76), (255, 140, 100)),
        ((168, 134, 236), (255, 214, 236)),
    )[kind]
    if lit:
        palette = tuple(mix(color, (255, 214, 120), 0.35) for color in palette)
    canvas = create_soft_canvas(*BALLOON_SIZE, palette[0], outline=INK, border=3)
    zero = -BALLOON_SIZE[1] / 2
    for x in (-34, 34):
        canvas.line((1.5 * x, zero + 236), (x, zero + 330), INK, 4)
    shape = [(0, 14), (74, 34), (112, 98), (98, 168), (52, 236), (36, 250)]
    outline = shape + [(-x, y) for x, y in reversed(shape[1:])]
    envelope = smooth_curve([(x, zero + y) for x, y in outline], 7, True)
    draw_shape(canvas, envelope, palette[0])
    for index, ratio in enumerate((0.62, 0.22)):
        part = [(x * ratio, y) for x, y in envelope]
        canvas.polygon(part, palette[1 - index], False)
    shine = smooth_curve([(-76, 74), (-52, 46), (-44, 54), (-66, 88)], 5, True)
    canvas.polygon(
        [(x, zero + y) for x, y in shine], mix(palette[0], WHITE, 0.6), False
    )
    canvas.box(0, zero + 250, 78, 11, mix(palette[0], INK, 0.3), 5)
    return canvas.get()


def create_basket() -> pygame.Surface:
    """In front of the friend"""
    canvas = create_soft_canvas(120, 80, (196, 138, 84), outline=INK, border=3)
    draw_shape(canvas, [(-46, -22), (46, -22), (36, 32), (-36, 32)], (196, 138, 84))
    for row in range(3):
        for column in range(-3, 4):
            x = 12 * column + 6 * (row % 2)
            canvas.box(x, -8 + 14 * row, 8, 5, (230, 178, 116), 2, False)
    canvas.box(0, -22, 102, 12, (226, 170, 104), 6)
    return canvas.get()


# Islands

ISLAND_SIZE = (640, 300)


def create_island(green: float) -> pygame.Surface:
    """Land without its plants. green: 0 = dry, 1 = covered with grass"""
    width, height = ISLAND_SIZE
    sand = mix((226, 176, 120), (244, 220, 160), green)
    land = mix((206, 142, 92), (116, 196, 104), green)
    canvas = create_soft_canvas(width, height, land, outline=INK, border=4)
    base = height / 2 - 14
    shore = [(-300, base), (-262, base - 34), (-160, base - 56), (0, base - 64)]
    shore += [(170, base - 54), (268, base - 30), (300, base), (0, base + 12)]
    draw_shape(canvas, smooth_curve(shore, 7, True), sand)
    hill = [(-236, base - 34), (-168, base - 92), (-60, base - 130), (60, base - 122)]
    hill += [(160, base - 96), (238, base - 34), (0, base - 18)]
    draw_shape(canvas, smooth_curve(hill, 8, True), land)
    light = [(-150, base - 88), (-60, base - 122), (50, base - 114), (-40, base - 104)]
    canvas.polygon(smooth_curve(light, 6, True), mix(land, WHITE, 0.25), False)
    rng = random.Random(5)
    if green < 0.5:  # Cracks
        for _ in range(9):
            x, y = rng.uniform(-170, 170), base - rng.uniform(36, 90)
            points = [(x, y)]
            for _ in range(3):
                x, y = x + rng.uniform(-24, 24), y + rng.uniform(4, 12)
                points.append((x, y))
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, mix(land, INK, 0.45), 4)
    else:
        for _ in range(40):
            x = rng.uniform(-190, 190)
            y = base - 28 - rng.uniform(0, 1) * (88 - 0.0016 * x * x)
            for dx in (-5, 0, 5):
                canvas.line((x, y), (x + dx, y - 11), mix(land, INK, 0.25), 3)
    return canvas.get()


def create_plant(kind: int) -> pygame.Surface:
    """0: palm, 1 to 3: flowers, 4: flamingo, 5: bush with fruits"""
    if kind == 0:
        canvas = create_soft_canvas(260, 290, (70, 170, 96), outline=INK, border=3)
        trunk = smooth_curve([(6, 140), (-4, 70), (8, 0), (26, -58)], 7)
        stroke(canvas, trunk, (186, 128, 84), 19)
        for index, (x, y) in enumerate(trunk[2:-2:3]):
            canvas.line((x - 8, y + 3), (x + 8, y - 2), (140, 92, 66), 4)
        for index, angle in enumerate((200, 158, 232, -18, 22, -52, 268)):
            turn = math.radians(angle)
            tip = (26 + 98 * math.cos(turn), -62 + 58 * math.sin(turn) + 34)
            middle = (26 + 58 * math.cos(turn), -78 + 42 * math.sin(turn))
            low = (26 + 52 * math.cos(turn), -48 + 36 * math.sin(turn))
            color = ((70, 176, 96), (104, 206, 108), (54, 150, 92))[index % 3]
            leaf = smooth_curve([(26, -62), middle, tip, low], 5, True)
            draw_shape(canvas, leaf, color)
        for x, y in ((14, -48), (34, -46)):
            canvas.ellipse(x, y, 23, 23, (196, 122, 70))
        return canvas.get()
    if kind in (1, 2, 3):
        color = ((255, 112, 140), (255, 206, 80), (186, 134, 250))[kind - 1]
        canvas = create_soft_canvas(90, 120, color, outline=INK, border=3)
        stroke(canvas, [(0, 56), (3, 20), (0, -14)], (74, 168, 90), 8)
        canvas.ellipse(17, 30, 30, 14, (104, 206, 108), 25)
        for index in range(6):
            turn = 2 * math.pi * index / 6
            x, y = 17 * math.cos(turn), -24 + 17 * math.sin(turn)
            canvas.ellipse(x, y, 25, 25, color)
        canvas.ellipse(0, -24, 42, 42, color, outlined=False)
        canvas.ellipse(0, -24, 21, 21, (255, 244, 190), outlined=False)
        return canvas.get()
    if kind == 4:
        pink = (255, 140, 168)
        canvas = create_soft_canvas(150, 210, pink, outline=INK, border=3)
        stroke(canvas, [(8, 30), (6, 66), (8, 100)], (240, 110, 130), 6)
        stroke(canvas, [(-6, 30), (-22, 56), (4, 64)], (240, 110, 130), 6)
        canvas.ellipse(4, 14, 84, 54, pink, 12)
        canvas.ellipse(16, 12, 52, 28, (255, 176, 196), 18, False)
        neck = smooth_curve([(-30, 6), (-50, -28), (-22, -50), (-30, -80)], 8)
        stroke(canvas, neck, pink, 15)
        canvas.ellipse(-36, -84, 36, 30, pink)
        canvas.polygon([(-50, -88), (-68, -74), (-58, -64), (-48, -76)], (60, 54, 90))
        canvas.ellipse(-38, -87, 7, 9, INK, outlined=False)
        return canvas.get()
    canvas = create_soft_canvas(150, 110, (64, 160, 92), outline=INK, border=3)
    for x, y, size in ((-36, 20, 58), (36, 20, 58), (0, 2, 76)):
        canvas.ellipse(x, y, size, size, (74, 176, 98))
    canvas.ellipse(-8, -6, 50, 34, (116, 208, 116), outlined=False)
    for x, y in ((-34, 22), (-8, 14), (22, 4), (36, 26), (4, 34)):
        canvas.ellipse(x, y, 14, 14, (255, 92, 100), outlined=False)
    return canvas.get()


VOLCANO_SIZE = (560, 520)


def create_volcano(hot: bool, mood: int) -> pygame.Surface:
    """mood: 0 = angry, 1 = surprised, 2 = happy"""
    rock = (150, 74, 76) if hot else (104, 122, 168)
    canvas = create_soft_canvas(*VOLCANO_SIZE, rock, outline=INK, border=4)
    base = VOLCANO_SIZE[1] / 2 - 16
    top = base - 400
    shape = [(-250, base), (-196, base - 70), (-128, base - 220), (-84, top + 18)]
    shape += [(-40, top + 4), (40, top + 4), (84, top + 18), (128, base - 220)]
    shape += [(196, base - 70), (250, base), (0, base + 12)]
    draw_shape(canvas, smooth_curve(shape, 7, True), rock)
    lit = [(-226, base - 26), (-176, base - 88), (-112, base - 226), (-76, top + 30)]
    lit += [(-56, top + 40), (-84, base - 210), (-130, base - 90), (-170, base - 20)]
    canvas.polygon(smooth_curve(lit, 6, True), mix(rock, WHITE, 0.2), False)
    fire = (255, 150, 60) if hot else (150, 214, 236)
    for x, long in ((-52, 70), (-8, 116), (44, 84)):  # Lava, or small waterfalls
        flow = [(x - 17, top + 14), (x + 17, top + 14), (x + 15, top + long)]
        flow += [(x, top + long + 20), (x - 15, top + long)]
        canvas.polygon(smooth_curve(flow, 5, True), fire, False)
        inner = [(0.6 * (a - x) + x, b - 7) for a, b in flow]
        color = (255, 222, 110) if hot else (226, 248, 255)
        canvas.polygon(smooth_curve(inner, 5, True), color, False)
    canvas.ellipse(0, top + 12, 158, 34, mix(rock, INK, 0.35))
    canvas.ellipse(0, top + 14, 126, 20, fire, outlined=False)
    if not hot:
        rng = random.Random(8)
        for index in range(15):  # Flowers
            side = -1 if index % 2 else 1
            high = rng.uniform(0, 1)
            x = side * (220 - 105 * high + rng.uniform(-22, 6))
            y = base - 24 - 190 * high
            color = ((255, 140, 170), (255, 216, 100), WHITE)[index % 3]
            for step in range(5):
                turn = 2 * math.pi * step / 5
                place = x + 8 * math.cos(turn), y + 8 * math.sin(turn)
                canvas.ellipse(*place, 12, 12, color, outlined=False)
            canvas.ellipse(x, y, 9, 9, (255, 170, 60), outlined=False)
        canvas.polygon(
            smooth_curve(
                [(-240, base), (-190, base - 44), (0, base - 30), (190, base - 44)]
                + [(240, base), (0, base + 8)],
                6,
                True,
            ),
            (116, 196, 120),
            False,
        )
    _draw_volcano_face(canvas, base - 190, mood)
    return canvas.get()


def _draw_volcano_face(canvas, y: float, mood: int) -> None:
    for side in (-1, 1):
        x = side * 46
        if mood == 2:
            stroke_line(canvas, [(x - 17, y + 6), (x, y - 11), (x + 17, y + 6)], INK, 8)
        else:
            canvas.ellipse(x, y, 42, 46, WHITE)
            canvas.ellipse(x - side * 4, y + 3, 21, 27, INK, outlined=False)
            canvas.ellipse(x - side * 4 - 4, y - 4, 8, 9, WHITE, outlined=False)
        if mood == 0:
            canvas.line((x + side * 28, y - 42), (x - side * 20, y - 20), INK, 13)
        canvas.ellipse(side * 84, y + 36, 36, 21, (255, 140, 140), outlined=False)
    if mood == 0:
        mouth = [(-27, y + 66), (0, y + 50), (27, y + 66)]
        stroke_line(canvas, mouth, INK, 9)
    elif mood == 1:
        canvas.ellipse(0, y + 58, 26, 31, INK, outlined=False)
    else:
        smile = [(-34, y + 40), (34, y + 40), (20, y + 70), (-20, y + 70)]
        draw_shape(canvas, smooth_curve(smile, 6, True), (150, 48, 84))
        canvas.ellipse(0, y + 66, 32, 14, (255, 128, 146), outlined=False)


def create_puff(size: int, color: Color) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, color, border=0)
    shade = mix(color, INK, 0.18)
    for tone, shift in ((shade, 0), (color, -0.05)):
        for index in range(6):
            turn = 2 * math.pi * index / 6
            x, y = 0.2 * size * math.cos(turn), (0.2 * math.sin(turn) + shift) * size
            canvas.ellipse(x, y, 0.46 * size, 0.46 * size, tone, outlined=False)
        canvas.ellipse(0, shift * size, 0.5 * size, 0.5 * size, tone, outlined=False)
    return canvas.get()


def create_glow(size: int, color: Color) -> pygame.Surface:
    """To add"""
    y, x = np.mgrid[:size, :size].astype(np.float32)
    far = np.hypot(x - size / 2 + 0.5, y - size / 2 + 0.5) / (size / 2)
    light = np.clip(1 - far, 0, 1) ** 2.2
    return to_surface(light[..., None] * np.array(color, float))

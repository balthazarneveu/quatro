"""Images of the mountain river: the fox, its friends, the autumn forest, the waterfalls."""

import math
import random
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.race_sprites import stroke
from quatro.graphics.animation.unicorn_sprites import (
    RAINBOW,
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import vertical_gradient

WHITE, INK = (255, 255, 255), (58, 34, 52)
FUR, LIGHT_FUR, DARK_FUR = (240, 112, 44), (255, 158, 80), (196, 76, 36)
CREAM, SOCK = (255, 244, 226), (74, 44, 52)
FOX_SIZE, FOX_FEET = (440, 260), 226  # Feet: from the top of the image
PHASES = 8  # Of the run
WATER, DEEP, FOAM = (64, 166, 182), (30, 112, 146), (232, 250, 248)
GRASS, MOSS = (150, 160, 74), (116, 150, 72)
LEAF_COLORS = ((236, 92, 46), (250, 158, 48), (255, 206, 82), (206, 62, 52))
STONE_SIZES = (186, 166, 200)
TILE = 640  # Height of the images of the river which are repeated


# ------------------------------ the fox ------------------------------


def taper(canvas, points, sizes: Sequence[float], color, outlined=True) -> None:
    """Shape of varying thickness around a curve: tail, leg, neck"""
    curve = [pygame.Vector2(p) for p in smooth_curve(points, 8)]
    places = np.linspace(0, len(sizes) - 1, len(curve))
    widths = np.interp(places, range(len(sizes)), sizes)
    left, right = [], []
    for index, point in enumerate(curve):
        before, after = curve[max(index - 1, 0)], curve[min(index + 1, len(curve) - 1)]
        direction = after - before
        if direction.length() == 0:
            continue
        normal = direction.normalize().rotate(90) * widths[index] / 2
        left.append(tuple(point + normal))
        right.append(tuple(point - normal))
    layers = ((canvas.outline, 2 * canvas.border), (color, 0))
    for tint, grow in layers if outlined else layers[1:]:
        for point, width in ((curve[0], widths[0]), (curve[-1], widths[-1])):
            canvas.ellipse(*point, width + grow, width + grow, tint, outlined=False)
    canvas.polygon(left + right[::-1], color, outlined)
    for point, width in ((curve[0], widths[0]), (curve[-1], widths[-1])):
        canvas.ellipse(*point, width, width, color, outlined=False)


def _draw_tail(canvas, points, size: float = 1.0) -> None:
    sizes = [size * s for s in (15, 34, 52, 50, 30, 8)]
    taper(canvas, points, sizes, FUR)
    curve = smooth_curve(points, 8)
    tip = curve[int(0.66 * len(curve)) :]
    points = [tip[0], tip[len(tip) // 3], tip[2 * len(tip) // 3], tip[-1]]
    taper(canvas, points, [size * s for s in (40, 44, 26, 7)], CREAM, False)
    under = [curve[int(r * (len(curve) - 1))] for r in (0.14, 0.32, 0.5)]
    under = [(x, y - 7 * size) for x, y in under]
    taper(canvas, under, [size * s for s in (5, 12, 7)], LIGHT_FUR, False)


def _draw_fox_head(canvas, x, y, turn=0.0, ears=1.0, eyes="open") -> None:
    """Looking to the right. ears: 1 = up, 0 = lying back"""

    def place(*points) -> list:
        return [tuple(pygame.Vector2(point).rotate(turn) + (x, y)) for point in points]

    for dx, color in ((16, DARK_FUR), (-14, FUR)):
        back = -26 * (1 - ears)
        tip = dx + 2 + 1.6 * back, -70 + 30 * (1 - ears)
        ear = place((dx - 17, -18), tip, (dx + 17, -20))
        canvas.polygon(ear, color)
        mid = (dx + tip[0]) / 2, (-19 + tip[1]) / 2
        top = place(
            (mid[0] - 9, mid[1] - 2), (tip[0], tip[1] + 2), (mid[0] + 9, mid[1] - 2)
        )
        canvas.polygon(top, SOCK, False)
    face = [(-36, 2), (-28, -24), (2, -34), (30, -24), (48, -4), (76, 10), (74, 20)]
    face += [(44, 26), (10, 33), (-22, 26)]
    canvas.polygon(smooth_curve(place(*face), 5, True), FUR)
    cheek = [(-34, 8), (-8, 2), (20, 8), (46, 8), (72, 14), (70, 20), (42, 25)]
    cheek += [(10, 32), (-22, 26)]
    canvas.polygon(smooth_curve(place(*cheek), 5, True), CREAM, False)
    brow = place((-10, -27), (14, -28), (28, -20), (6, -20))
    canvas.polygon(brow, LIGHT_FUR, False)
    nose = place((76, 11))[0]
    canvas.ellipse(*nose, 15, 12, INK, turn, False)
    if eyes == "open":
        eye = place((20, -4))[0]
        canvas.ellipse(*eye, 13, 18, INK, turn, False)
        shine = place((23, -8))[0]
        canvas.ellipse(*shine, 5, 6, WHITE, turn, False)
    else:
        for a, b in (((11, -4), (19, 1)), ((19, 1), (29, -4))):
            canvas.line(*place(a, b), INK, 4)
    for a, b in (((50, 23), (62, 21)), ((62, 21), (70, 17))):
        canvas.line(*place(a, b), INK, 3)


def _draw_leg(canvas, hip, knee, foot, far: bool, width=23.0) -> None:
    color = DARK_FUR if far else FUR
    taper(canvas, [hip, knee, foot], (width + 6, width - 3, 13), color)
    low = pygame.Vector2(knee).lerp(foot, 0.35)
    taper(canvas, [low, foot], (width - 7, 12), SOCK, False)
    canvas.ellipse(foot[0] + 5, foot[1] + 2, 24, 12, SOCK, 0, False)


def create_running_fox(phase: float, leap: float = -1.0) -> pygame.Surface:
    """Gallop to the right. leap: 0 to 1, in the air"""
    canvas = create_soft_canvas(*FOX_SIZE, FUR, outline=INK, border=4, offset=(24, 0))
    turn = 2 * math.pi * phase
    ground = FOX_FEET - FOX_SIZE[1] / 2 - 6
    jumping = leap >= 0
    flex = math.cos(turn) if not jumping else 0.9 - 1.3 * leap
    lift = -10 - 9 * math.sin(turn + 0.6) if not jumping else -22
    hips, chest = (-66 - 6 * flex, 20 + lift), (48 + 8 * flex, 16 + lift)
    wave = 15 * math.sin(turn - 1.0)
    if jumping:
        wave = 34 * leap - 18
    tail = [(hips[0] - 10, hips[1] - 8), (hips[0] - 48, hips[1] - 24 + 0.4 * wave)]
    tail += [(hips[0] - 96, hips[1] - 34 + wave)]
    tail += [(hips[0] - 146, hips[1] - 24 + 1.4 * wave)]

    def legs(far: bool):
        shift = 0.75 if far else 0.0
        for base, offset in ((chest, 0.0), (hips, 2.5)):
            angle = turn + offset + shift
            if jumping:
                forward = base is chest
                reach = (64 if forward else -62) * (1 - 0.35 * leap)
                up = (26 + 20 * leap) if forward else 22 - 16 * leap
                foot = (base[0] + reach + (12 if far else 0), ground - up)
            else:
                foot = (
                    base[0] + 54 * math.cos(angle) + (4 if base is chest else -4),
                    ground - 34 * max(0.0, math.sin(angle)),
                )
            bend = 12 if base is chest else -16
            knee = (
                (base[0] + foot[0]) / 2 + bend,
                (base[1] + foot[1]) / 2 + 8,
            )
            x = base[0] + (8 if base is hips else -4)
            _draw_leg(canvas, (x, base[1] + 6), knee, foot, far)
            if not far:  # No line between the leg and the body
                canvas.ellipse(x, base[1] - 4, 42, 36, FUR, 0, False)

    legs(True)
    _draw_tail(canvas, tail)
    back = [(hips[0] - 22, hips[1] + 4), (hips[0] - 6, hips[1] - 26)]
    back += [(-10, -12 + lift - 7 * flex), (chest[0], chest[1] - 30)]
    back += [(chest[0] + 26, chest[1] - 56), (chest[0] + 54, chest[1] - 40)]
    back += [(chest[0] + 38, chest[1])]
    back += [(chest[0] + 8, chest[1] + 25), (-14, 30 + lift - 5 * flex)]
    back += [(hips[0] + 12, hips[1] + 22), (hips[0] - 16, hips[1] + 20)]
    canvas.polygon(smooth_curve(back, 6, True), FUR)
    chest_fur = [(chest[0] + 46, chest[1] - 36), (chest[0] + 37, chest[1] + 1)]
    chest_fur += [(chest[0] + 8, chest[1] + 24), (chest[0] - 30, chest[1] + 24)]
    chest_fur += [(chest[0] + 2, chest[1] + 4)]
    canvas.polygon(smooth_curve(chest_fur, 5, True), CREAM, False)
    shine = [(hips[0] + 4, hips[1] - 18), (-8, -4 + lift - 7 * flex)]
    shine += [(chest[0] - 8, chest[1] - 22)]
    taper(canvas, shine, (5, 9, 5), LIGHT_FUR, False)
    legs(False)
    head = chest[0] + 50, chest[1] - 50 + 4 * math.sin(turn)
    tilt = -14 if jumping and leap < 0.5 else (12 if jumping else 2)
    _draw_fox_head(canvas, *head, tilt, 0.55)
    return canvas.get()


def create_sitting_fox(
    wag: float, eyes: str = "open", shaking: float = 0.0, low: float = 0.0
) -> pygame.Surface:
    """wag: -1 to 1, of the tail. shaking: -1 to 1. low: 1 = hiding from the rain"""
    canvas = create_soft_canvas(*FOX_SIZE, FUR, outline=INK, border=4)
    ground = FOX_FEET - FOX_SIZE[1] / 2 - 4
    down = 42 * low
    puff = abs(shaking)
    tail = [(-42, ground - 20), (-78, ground - 22 - 12 * wag)]
    tail += [(-112, ground - 46 - 34 * wag), (-128, ground - 88 - 34 * wag)]
    if low > 0.5:  # Around the body
        tail = [(-66, ground - 30), (-84, ground - 10), (-50, ground - 2)]
        tail += [(14, ground - 4)]
    else:
        _draw_tail(canvas, tail)
    shift = 9 * shaking
    for x in (34, 18):
        knee = x + 4 + 0.5 * shift, ground - 32 + 0.3 * down
        hip = x - 4 + shift, ground - 72 + down
        _draw_leg(canvas, hip, knee, (x + 8, ground), x == 34, 20)
    neck = ground - 118 + down
    body = [(-60, ground - 6), (-62, ground - 48), (-34, ground - 86 + 0.7 * down)]
    body += [(-2 + shift, neck), (34 + shift, neck + 4), (42 + shift, neck + 36)]
    body += [(28, ground - 30), (0, ground - 2)]
    if puff:  # Fur in all directions
        curve = smooth_curve(body, 4, True)
        body = []
        for index, (x, y) in enumerate(curve):
            far = 1.0 + (0.2 * puff if index % 2 else 0.0)
            body.append((x * far, ground - 60 + (y - ground + 60) * far))
        canvas.polygon(body, FUR)
    else:
        canvas.polygon(smooth_curve(body, 6, True), FUR)
    bib = [(38 + shift, neck + 14), (40 + shift, neck + 44), (24, ground - 32)]
    bib += [(8 + shift, neck + 42), (12 + shift, neck + 14)]
    canvas.polygon(smooth_curve(bib, 5, True), CREAM, False)
    thigh = [(-52, ground - 8), (-50, ground - 46), (-18, ground - 54)]
    thigh += [(6, ground - 26), (0, ground - 4)]
    curve = smooth_curve(thigh, 6, True)
    for a, b in zip(curve[14:26], curve[15:27]):
        canvas.line(a, b, DARK_FUR, 4)
    canvas.ellipse(4, ground, 36, 14, SOCK, 0, False)
    if low > 0.5:
        _draw_tail(canvas, tail, 0.7)
    _draw_fox_head(
        canvas,
        16 + 2.4 * shift,
        neck - 18 + 4 * puff,
        18 * shaking + 8 * low,
        1 - 0.9 * max(low, puff),
        eyes,
    )
    return canvas.get()


def darken(image: pygame.Surface) -> pygame.Surface:
    """Wet fur"""
    image = image.copy()
    image.fill((196, 176, 196), special_flags=pygame.BLEND_RGB_MULT)
    return image


# ------------------------------ its friends ------------------------------
FRIEND_SIZE, FRIEND_FEET = (150, 140), 122


def _draw_small_eye(canvas, x, y, size=11.0) -> None:
    canvas.ellipse(x, y, size, 1.3 * size, INK, outlined=False)
    canvas.ellipse(x + 2, y - 0.3 * size, 0.4 * size, 0.45 * size, WHITE, 0, False)


def create_friend(kind: int, hop: bool) -> pygame.Surface:
    """Frog, hedgehog, squirrel, duckling. Looking to the right"""
    canvas = create_soft_canvas(*FRIEND_SIZE, INK, outline=INK, border=3)
    ground = FRIEND_FEET - FRIEND_SIZE[1] / 2
    up = 8 if hop else 0
    if kind == 0:
        green, belly = (104, 190, 84), (222, 242, 160)
        for side in (-1, 1):
            foot = (side * 42 - (18 if hop else 0), ground - 3 + (8 if hop else 0))
            stroke(canvas, [(side * 24, ground - 24), foot], green, 13)
        canvas.ellipse(0, ground - 28 - up, 74, 56, green)
        canvas.ellipse(6, ground - 19 - up, 48, 32, belly, outlined=False)
        for side in (-1, 1):
            canvas.ellipse(8 + side * 18, ground - 58 - up, 28, 28, green)
            _draw_small_eye(canvas, 10 + side * 18, ground - 59 - up, 12)
        smile = smooth_curve(
            [(-8, ground - 38 - up), (9, ground - 31 - up), (26, ground - 38 - up)], 5
        )
        for a, b in zip(smile, smile[1:]):
            canvas.line(a, b, INK, 3)
    elif kind == 1:
        spikes, skin = (136, 98, 84), (250, 214, 170)
        for x in (-18, 20):
            canvas.ellipse(x, ground - 3 - up / 2, 20, 12, skin)
        points = []
        for index in range(26):
            angle = math.pi * (1.06 - 1.16 * index / 25)
            far = 1.0 if index % 2 else 1.2
            points.append(
                (
                    -6 + 42 * far * math.cos(angle),
                    ground - 20 - up - 42 * far * math.sin(angle),
                )
            )
        canvas.polygon(points, spikes)
        for index in range(7):
            angle = math.pi * (0.95 - 0.13 * index)
            x, y = 27 * math.cos(angle) - 6, ground - 24 - up - 26 * math.sin(angle)
            canvas.line((x, y), (x - 5, y - 9), mix(spikes, WHITE, 0.3), 3)
        face = [(12, ground - 44 - up), (40, ground - 34 - up), (58, ground - 18 - up)]
        face += [(36, ground - 6 - up), (8, ground - 8 - up)]
        canvas.polygon(smooth_curve(face, 5, True), skin)
        canvas.ellipse(58, ground - 19 - up, 11, 10, INK, outlined=False)
        _draw_small_eye(canvas, 32, ground - 29 - up)
        canvas.ellipse(13, ground - 40 - up, 15, 17, skin)
    elif kind == 2:
        red, belly = (196, 92, 56), (255, 232, 204)
        tail = [(-16, ground - 10), (-52, ground - 30), (-46, ground - 82)]
        tail += [(-14, ground - 104), (-4, ground - 86)]
        taper(canvas, tail, (16, 34, 38, 28, 12), red)
        taper(canvas, tail[1:4], (8, 14, 8), mix(red, WHITE, 0.28), False)
        canvas.ellipse(2, ground - 26 - up, 44, 52, red)
        canvas.ellipse(10, ground - 23 - up, 24, 36, belly, outlined=False)
        canvas.ellipse(-2, ground - 3 - up / 2, 32, 11, red)
        for x in (8, 24):
            canvas.polygon(
                [
                    (x - 8, ground - 72 - up),
                    (x - 1, ground - 97 - up),
                    (x + 8, ground - 72 - up),
                ],
                red,
            )
        canvas.ellipse(17, ground - 61 - up, 46, 38, red)
        canvas.ellipse(28, ground - 53 - up, 26, 17, belly, outlined=False)
        canvas.ellipse(41, ground - 58 - up, 7, 6, INK, outlined=False)
        _draw_small_eye(canvas, 23, ground - 66 - up, 9)
        canvas.ellipse(24, ground - 34 - up, 16, 17, (150, 96, 54))  # Nut
        canvas.ellipse(24, ground - 41 - up, 18, 9, (110, 70, 48), outlined=False)
    else:
        yellow, beak = (255, 216, 84), (255, 142, 56)
        for x in (-8, 12):
            canvas.line((x, ground - 14 - up), (x + 2, ground - 2), beak, 5)
            canvas.ellipse(x + 6, ground - 1, 17, 7, beak, outlined=False)
        body = [
            (-44, ground - 38 - up),
            (-20, ground - 38 - up),
            (18, ground - 42 - up),
        ]
        body += [(28, ground - 22 - up), (4, ground - 7 - up), (-24, ground - 12 - up)]
        canvas.polygon(smooth_curve(body, 5, True), yellow)
        canvas.ellipse(16, ground - 60 - up, 46, 43, yellow)
        canvas.polygon(
            [
                (35, ground - 64 - up),
                (57, ground - 55 - up),
                (35, ground - 48 - up),
            ],
            beak,
        )
        _draw_small_eye(canvas, 23, ground - 65 - up, 9)
        wing = -26 if hop else 8
        canvas.ellipse(-10, ground - 27 - up, 34, 19, mix(yellow, beak, 0.24), wing)
    return canvas.get()


# ------------------------------ the river ------------------------------


def _noise(rng, rows: int, columns: int, cell_y: int, cell_x: int) -> np.ndarray:
    """Smooth, repeated vertically"""
    grid = rng.normal(0, 1, (rows // cell_y, columns // cell_x + 3)).astype(np.float32)
    grid = np.concatenate([grid[-2:], grid, grid[:2]])
    high = len(grid) * cell_y
    image = cv2.resize(grid, (columns, high), interpolation=cv2.INTER_CUBIC)
    return image[2 * cell_y : 2 * cell_y + rows]


def _to_surface(picture: np.ndarray) -> pygame.Surface:
    picture = np.clip(picture, 0, 255).astype(np.uint8)
    size = picture.shape[1::-1]
    return pygame.image.frombuffer(picture.tobytes(), size, "RGB").convert()


def create_water(width: int) -> pygame.Surface:
    """Flowing down, repeated vertically"""
    rng = np.random.default_rng(3)
    shape = TILE, width
    flow = _noise(rng, *shape, 80, 26) + 0.6 * _noise(rng, *shape, 40, 12)
    x = np.linspace(-1, 1, width)
    deep = np.exp(-((x / 0.62) ** 2))[None, :] * 0.75 + 0.13 * flow
    deep = np.clip(deep, 0, 1)[..., None]
    picture = np.array(WATER) + (np.array(DEEP, float) - WATER) * deep
    lines = np.clip(1 - np.abs(flow + 0.25 * _noise(rng, *shape, 32, 30)) * 7, 0, 1)
    picture += (np.array(FOAM) - picture) * (0.46 * lines**2)[..., None]
    return _to_surface(picture)


def create_curtain(width: int, height: int, seed: int = 5) -> pygame.Surface:
    """Water falling, repeated vertically"""
    rng = np.random.default_rng(seed)
    shape = height, width
    fall = _noise(rng, *shape, height // 4, 9) + 0.8 * _noise(
        rng, *shape, height // 2, 26
    )
    light = np.clip(0.52 + 0.24 * fall, 0, 1)[..., None]
    picture = (
        np.array((92, 178, 198))
        + (np.array((240, 254, 252.0)) - (92, 178, 198)) * light
    )
    return _to_surface(picture)


def create_foam(width: int, height: int, seed: int) -> pygame.Surface:
    """Boiling water at the foot of a waterfall"""
    rng = random.Random(seed)
    image = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    image.fill((*FOAM, 0))
    for shade, low in ((mix(FOAM, WATER, 0.45), 14), (FOAM, 0)):
        for x in range(0, 2 * width + 30, 30):
            size = rng.uniform(0.34, 0.62) * height
            y = height + low + rng.uniform(-0.2, 0.2) * height
            pygame.draw.circle(image, shade, (x, y), size)
    return pygame.transform.smoothscale(image, (width, height)).convert_alpha()


def create_mist(width: int, height: int) -> pygame.Surface:
    """To be added to the image"""
    y = np.linspace(-1, 1, height)[:, None]
    x = np.linspace(-1, 1, width)[None, :]
    light = np.clip(1 - x * x - y * y, 0, 1) ** 1.6
    return _to_surface(light[..., None] * np.array([76, 88, 88]))


def create_stone(index: int) -> pygame.Surface:
    """Round stone with moss on top, in its ring of foam. The top is at 42%"""
    rng = random.Random(index + 4)
    width = STONE_SIZES[index]
    canvas = create_soft_canvas(width + 40, 128, FOAM, outline=(62, 62, 88), border=4)
    canvas.ellipse(0, 22, width + 34, 70, mix(FOAM, WATER, 0.5), 0, False)
    canvas.ellipse(0, 19, width + 22, 62, FOAM, 0, False)
    gray = mix((132, 134, 152), (164, 144, 132), 0.4 * index)
    points = []
    for step in range(12):
        angle = 2 * math.pi * step / 12
        far = rng.uniform(0.92, 1.04)
        x, y = 0.5 * width * far * math.cos(angle), 31 * far * math.sin(angle)
        points.append((x, y + (13 if y > 0 else 0)))
    canvas.polygon(smooth_curve(points, 5, True), mix(gray, INK, 0.28))
    top = [(0.95 * x, 0.72 * y - 9) for x, y in points]
    canvas.polygon(smooth_curve(top, 5, True), gray, False)
    for side in (-1, 1):
        x = side * 0.24 * width
        canvas.ellipse(x, -12, 0.42 * width, 26, mix(MOSS, gray, 0.1), 6 * side, False)
    canvas.ellipse(
        -0.1 * width, -18, 0.34 * width, 13, mix(MOSS, WHITE, 0.24), 0, False
    )
    for _ in range(4):
        x, y = rng.uniform(-0.3, 0.3) * width, rng.uniform(-18, 2)
        _draw_fallen_leaf(canvas, x, y, 9, rng.choice(LEAF_COLORS), rng.uniform(0, 360))
    return canvas.get()


def _draw_fallen_leaf(canvas, x, y, size, color, angle) -> None:
    points = []
    for step in range(10):
        far = size * (1.25 if step % 2 == 0 else 0.55)
        vector = pygame.Vector2(0, -far).rotate(36 * step + angle)
        points.append((x + vector.x, y + 0.72 * vector.y))
    canvas.polygon(points, color, False)


def create_bank(width: int, side: int, seed: int) -> pygame.Surface:
    """Grass with fallen leaves on a side of the river, repeated vertically.

    side: -1 = on the left
    """
    rng = random.Random(seed)
    high = 2 * TILE
    image = pygame.Surface((width, high), pygame.SRCALPHA)
    image.fill((*FOAM, 0))

    def edge(y: float, shift: float) -> float:
        turn = 2 * math.pi * y / high
        x = width - 62 + 17 * math.sin(2 * turn + seed) + 11 * math.sin(5 * turn)
        return x + 5 * math.sin(13 * turn + 2 * seed) + shift

    rows = range(-20, high + 21, 10)
    layers = ((30, (*mix(FOAM, WATER, 0.3), 255)), (22, (*FOAM, 255)))
    layers += ((12, (*mix((128, 104, 88), INK, 0.3), 255)), (4, (150, 122, 92, 255)))
    layers += ((-9, (*mix(GRASS, INK, 0.28), 255)), (-15, (*GRASS, 255)))
    layers += ((-52, (*mix(GRASS, (232, 170, 70), 0.3), 255)),)
    for shift, color in layers:
        points = [(-5, -30)] + [(edge(y, shift), y) for y in rows] + [(-5, high + 30)]
        pygame.draw.polygon(image, color, points)
    for _ in range(width * 3 // 2):  # Grass and leaves
        y = rng.uniform(0, high)
        x = rng.uniform(0, edge(y, -24))
        if rng.random() < 0.4:
            color = mix(GRASS, rng.choice(((232, 190, 90), INK)), rng.uniform(0.1, 0.3))
            for copy in (y, y - high, y + high):
                for bend in (-6, 0, 6):
                    end = x + bend, copy - rng.uniform(9, 17)
                    pygame.draw.line(image, color, (x, copy), end, 3)
        else:
            color = rng.choice(LEAF_COLORS)
            size = rng.uniform(4, 9)
            for copy in (y, y - high, y + high):
                box = pygame.Rect(0, 0, 2 * size, 1.2 * size)
                box.center = x, copy
                pygame.draw.ellipse(image, color, box)
                line = (x - size, copy), (x + size, copy)
                pygame.draw.line(image, mix(color, INK, 0.3), *line, 1)
    if side > 0:
        image = pygame.transform.flip(image, True, False)
    return image.convert_alpha()


def create_tree(kind: int, seed: int) -> pygame.Surface:
    """Maple, birch or fir in autumn"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(380, 430, INK, outline=(70, 42, 62), border=4)
    ground = 200
    if kind == 2:
        green = (48, 104, 92)
        canvas.box(0, ground - 24, 26, 52, (112, 76, 66), 5)
        for index in range(5):
            y, half = ground - 36 - 72 * index, 132 - 23 * index
            points = [(0, y - 124)]
            for step in range(9):
                x = half * (1 - step / 4)
                points.append((x, y - 10 * (abs(x) / half) + (11 if step % 2 else 0)))
            color = mix(green, (150, 190, 120), 0.09 * index)
            canvas.polygon(points, color)
            canvas.polygon(
                [(-4, y - 112), (-0.6 * half, y - 16), (-0.25 * half, y - 22)],
                mix(color, WHITE, 0.14),
                False,
            )
        return canvas.get()
    bark = (236, 228, 218) if kind == 1 else (118, 76, 64)
    lean = rng.uniform(-14, 14)
    top = (lean, ground - 200)
    taper(canvas, [(0, ground), (0.3 * lean, ground - 90), top], (40, 26, 20), bark)
    for side in (-1, 1):
        branch = [(0.4 * lean, ground - 120), (side * 64, ground - 196)]
        taper(canvas, branch, (17, 9), bark)
    if kind == 1:
        for index in range(6):
            y = ground - 18 - 25 * index
            canvas.line((-12, y), (rng.uniform(-4, 4), y - 3), (90, 74, 86), 5)
    base = ((250, 186, 52), (255, 222, 104)) if kind == 1 else None
    if base is None:
        base = (((226, 78, 44), (255, 146, 64)), ((240, 130, 40), (255, 196, 84)))[
            seed % 2
        ]
    dark, light = base
    clumps = [(0, -96, 176), (-82, -56, 140), (82, -62, 144), (-48, -142, 128)]
    clumps += [(54, -146, 128), (0, -30, 150)]
    clumps = [
        (x + lean + rng.uniform(-8, 8), y + rng.uniform(-8, 8), s) for x, y, s in clumps
    ]
    shade = mix(dark, INK, 0.3)
    for grow, color in ((8, canvas.outline), (0, shade)):
        for x, y, size in clumps:
            for step in range(9):  # Edges like leaves
                angle = 2 * math.pi * step / 9 + x
                dx, dy = 0.4 * size * math.cos(angle), 0.34 * size * math.sin(angle)
                box = 0.38 * size + grow, 0.34 * size + grow
                canvas.ellipse(x + dx, y + dy, *box, color, 0, False)
            canvas.ellipse(x, y, size, 0.84 * size, color, 0, False)
    for ratio, color in ((0.8, dark), (0.5, mix(dark, light, 0.6)), (0.26, light)):
        for x, y, size in clumps:
            shift = (1 - ratio) * 0.2 * size
            width = ratio * size
            for dx, dy in ((0, 0), (-0.3, 0.12), (0.28, 0.1), (0.02, -0.2)):
                canvas.ellipse(
                    x - shift + dx * width,
                    y - shift + dy * width,
                    0.66 * width,
                    0.56 * width,
                    color,
                    0,
                    False,
                )
    for _ in range(46):
        x, y, size = rng.choice(clumps)
        angle, far = rng.uniform(0, 2 * math.pi), rng.uniform(0.1, 0.5) * size
        place = x + far * math.cos(angle), y + 0.84 * far * math.sin(angle)
        color = rng.choice((light, mix(light, WHITE, 0.3), dark))
        canvas.ellipse(*place, 13, 8, color, rng.uniform(0, 180), False)
    return canvas.get()


def create_fern(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    canvas = create_soft_canvas(150, 110, INK, outline=(74, 66, 52), border=2)
    color = ((176, 150, 58), (120, 150, 72), (214, 124, 56))[seed % 3]
    for index in range(7):
        angle = -1.25 + 2.5 * index / 6
        far = rng.uniform(46, 64)
        tip = far * 1.1 * math.sin(angle), 42 - far * math.cos(angle) + 10 * abs(angle)
        middle = 0.5 * tip[0], 42 - 0.66 * far * math.cos(angle)
        tint = mix(color, WHITE if index % 2 else INK, 0.1)
        taper(canvas, [(0, 42), middle, tip], (8, 15, 2), tint)
    return canvas.get()


def create_mushrooms() -> pygame.Surface:
    canvas = create_soft_canvas(110, 90, INK, outline=(84, 42, 54), border=3)
    for x, y, size in ((-20, 26, 1.0), (22, 32, 0.7)):
        canvas.box(x, y - 14 * size, 15 * size, 32 * size, CREAM, 6)
        cap = [(x - 30 * size, y - 26 * size), (x - 20 * size, y - 50 * size)]
        cap += [(x, y - 58 * size), (x + 20 * size, y - 50 * size)]
        cap += [(x + 30 * size, y - 26 * size), (x, y - 21 * size)]
        canvas.polygon(smooth_curve(cap, 5, True), (226, 62, 56))
        for dx, dy in ((-12, -38), (8, -46), (14, -32)):
            spot = 9 * size
            canvas.ellipse(
                x + dx * size, y + dy * size, spot, 0.8 * spot, WHITE, 0, False
            )
    return canvas.get()


def create_rocks(height: int, side: int) -> pygame.Surface:
    """Cliff next to a waterfall. side: -1 = on the left"""
    rng = random.Random(height + side)
    width = 250
    canvas = create_soft_canvas(width, height + 90, INK, outline=(58, 48, 74), border=4)
    y = height / 2 + 30
    row = 0
    while y > -height / 2 - 20:
        size = rng.uniform(64, 84)
        reach = 196 - 22 * (row % 2) + rng.uniform(-14, 10)
        x = -width / 2
        while x < reach - width / 2:
            wide = rng.uniform(70, 110)
            tint = mix((124, 112, 130), (164, 132, 112), rng.uniform(0, 0.8))
            canvas.box(x + wide / 2, y, wide, size, tint, 20)
            light = mix(tint, WHITE, 0.2)
            canvas.box(x + wide / 2 - 4, y - size / 3, 0.66 * wide, 9, light, 4, False)
            x += wide - 8
        y -= size - 12
        row += 1
    for _ in range(5):
        x, y = rng.uniform(-120, 50), rng.uniform(-0.45, 0.45) * height
        canvas.ellipse(x, y, rng.uniform(50, 90), 18, MOSS, 0, False)
    image = canvas.get()
    return pygame.transform.flip(image, True, False) if side > 0 else image


def create_shelter() -> pygame.Surface:
    """Huge leaf, like an umbrella. Its stem comes from the bank on the left"""
    canvas = create_soft_canvas(560, 360, INK, outline=(44, 74, 56), border=5)
    green, light = (92, 168, 78), (150, 208, 104)
    stem = [(-262, 168), (-238, 40), (-150, -50), (-10, -84)]
    taper(canvas, stem, (26, 20, 17, 14), (150, 170, 84))
    edge = []
    for step in range(28):
        angle = 2 * math.pi * step / 28
        far = 1.0 + (0.05 if step % 2 else -0.03)
        y = 82 * far * math.sin(angle)
        edge.append(
            (18 + 226 * far * math.cos(angle), -84 + y * (0.72 if y > 0 else 1))
        )
    canvas.polygon(smooth_curve(edge, 4, True), mix(green, INK, 0.25))
    canvas.polygon(smooth_curve([(x, y - 9) for x, y in edge], 4, True), green, False)
    for step in range(11):
        angle = 2 * math.pi * step / 11
        end = 18 + 196 * math.cos(angle), -96 + 62 * math.sin(angle)
        canvas.line((0, -100), end, light, 5)
    canvas.ellipse(-60, -130, 120, 24, mix(light, WHITE, 0.3), -8, False)
    return canvas.get()


def create_gold_leaf(frame: int, count: int = 8) -> pygame.Surface:
    """Maple leaf made of gold, turning"""
    canvas = create_soft_canvas(70, 74, INK, outline=(190, 104, 30), border=3)
    wide = math.cos(2 * math.pi * frame / count)
    wide = math.copysign(max(abs(wide), 0.18), wide)
    shape = [(0, -30), (7, -16), (18, -20), (15, -6), (30, -4), (20, 6), (22, 15)]
    shape += [(6, 13), (2, 15)]
    points = shape + [(-x, y) for x, y in reversed(shape) if x]
    canvas.line((0, 10), (0, 32), (214, 130, 40), 5)
    canvas.polygon([(wide * x, y) for x, y in points], (255, 206, 66))
    for x in (-13, 0, 13):
        end = wide * x, -12 if x else -20
        canvas.line((0, 10), end, (255, 242, 180), 3)
    return canvas.get()


def create_leaf(color, angle: int) -> pygame.Surface:
    canvas = create_soft_canvas(34, 34, color, outline=mix(color, INK, 0.3), border=1)
    _draw_fallen_leaf(canvas, 0, 0, 12, color, angle)
    return canvas.get()


def create_rainbow(width: int, height: int) -> pygame.Surface:
    """Soft arch, to be added"""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    radius = np.hypot((x - width / 2) / (width / 2), (height - y) / height)
    position = (0.98 - radius) / 0.24
    colors = np.array(RAINBOW, float)
    picture = np.stack(
        [
            np.interp(position, np.linspace(0, 1, len(colors)), colors[:, k])
            for k in range(3)
        ],
        axis=-1,
    )
    fade = np.clip(1 - np.abs(position - 0.5) * 2, 0, 1) ** 0.7
    fade *= np.clip((height - y) / (0.45 * height), 0, 1)
    return _to_surface(picture * (0.42 * fade)[..., None])


def create_beam(width: int, height: int) -> pygame.Surface:
    """Ray of sun, to be added"""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    y /= height
    middle, half = width * (0.85 - 0.62 * y), width * (0.08 + 0.1 * y)
    light = np.clip(1 - np.abs(x - middle) / half, 0, 1) ** 1.2 * (1 - y) ** 0.8
    return _to_surface(light[..., None] * np.array([92, 74, 36]))


# ------------------------------ the secret ------------------------------
CAVE_SIZE = (470, 560)


def create_cave() -> pygame.Surface:
    """Full of crystals, behind the large waterfall"""
    width, height = CAVE_SIZE
    image = pygame.Surface(CAVE_SIZE)
    grid_y, grid_x = np.mgrid[0:height, 0:width].astype(np.float32)
    far = np.hypot((grid_x - width / 2) / width * 2, (grid_y - 0.62 * height) / height)
    light = np.clip(1 - far * 0.95, 0, 1)[..., None] ** 1.3
    picture = (
        np.array((30, 24, 70)) + (np.array((255, 196, 150.0)) - (30, 24, 70)) * light
    )
    image.blit(_to_surface(picture), (0, 0))
    rng = random.Random(6)
    colors = ((120, 226, 240), (196, 140, 255), (255, 150, 214), (150, 250, 200))

    def crystal(x, y, size, angle, color):
        """From the wall toward the middle"""
        up = pygame.Vector2(0, -size).rotate(angle)
        side = pygame.Vector2(0.17 * size, 0).rotate(angle)
        foot = pygame.Vector2(x, y)
        points = [foot - side, foot - side + 0.74 * up, foot + up]
        points += [foot + side + 0.74 * up, foot + side]
        pygame.draw.polygon(image, mix(color, INK, 0.1), points)
        half = [points[0], points[1], points[2], foot + 0.2 * side]
        pygame.draw.polygon(image, mix(color, WHITE, 0.45), half)
        pygame.draw.lines(image, mix(color, INK, 0.5), True, points, 3)
        glow = create_glow(round(1.5 * size), color, 0.16)
        place = glow.get_rect(center=foot + 0.5 * up)
        image.blit(glow, place, special_flags=pygame.BLEND_RGB_ADD)

    for index in range(15):  # Hanging
        x = 10 + 32 * index
        size = rng.uniform(50, 110) + 60 * abs(index - 7) / 7
        crystal(x, -8, size, 180 + rng.uniform(-12, 12), rng.choice(colors))
    for index in range(7):  # On the sides
        for side in (0, width):
            size = rng.uniform(70, 130)
            angle = (60 if side == 0 else -60) + rng.uniform(-22, 16)
            y = 130 + 64 * index
            crystal(side, y, size, angle, rng.choice(colors))
    pygame.draw.ellipse(image, (116, 84, 110), (20, height - 120, width - 40, 190))
    pygame.draw.ellipse(image, (176, 130, 130), (36, height - 112, width - 72, 190))
    return image.convert()


def create_glow(size: int, color, power: float) -> pygame.Surface:
    """To be added"""
    grid = np.linspace(-1, 1, max(size, 4))
    light = np.clip(1 - np.hypot(grid[:, None], grid[None, :]), 0, 1) ** 1.8
    return _to_surface(power * light[..., None] * np.array(color, float))


def create_cliff(width: int, height: int) -> pygame.Surface:
    """Sunset, then the mountain from which the river comes, with a hole in the middle"""
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill((0, 0, 0, 0))
    sky = vertical_gradient(
        width, 300, ((96, 110, 190), (244, 150, 150), (255, 216, 150))
    )
    image.blit(sky, (0, 0))
    glow = create_glow(460, (255, 220, 130), 0.9)
    place = glow.get_rect(center=(width / 2, 190))
    image.blit(glow, place, special_flags=pygame.BLEND_RGB_ADD)
    rng = random.Random(9)
    for base, color in ((150, (206, 130, 150)), (196, (160, 92, 130))):  # Mountains
        points = [(0, 320)]
        for index in range(13):
            high = rng.uniform(10, 84) if index % 2 else 0
            points.append((index * width / 12, base + 40 - high))
        pygame.draw.polygon(image, color, points + [(width, 320)])
    rock = (112, 96, 122)
    points = [(0, 236), (90, 214), (150, 226), (width - 150, 226), (width - 80, 210)]
    points += [(width, 232), (width, height), (0, height)]
    pygame.draw.polygon(image, rock, points)
    y = 240.0
    while y < height + 40:
        size = rng.uniform(60, 92)
        x = -rng.uniform(0, 60)
        while x < width:
            wide = rng.uniform(80, 140)
            tint = mix(rock, (176, 134, 112), rng.uniform(0, 0.75))
            box = pygame.Rect(x, y, wide, size)
            pygame.draw.rect(image, (58, 46, 72), box, border_radius=22)
            box = box.inflate(-8, -8)
            pygame.draw.rect(image, tint, box, border_radius=18)
            top = pygame.Rect(box.x + 12, box.y + 8, 0.62 * wide, 9)
            pygame.draw.rect(image, mix(tint, WHITE, 0.18), top, border_radius=4)
            x += wide - 4
        y += size - 6
    for _ in range(26):
        x, y = rng.uniform(0, width), rng.uniform(250, height - 60)
        box = pygame.Rect(0, 0, rng.uniform(60, 130), 22)
        box.center = x, y
        pygame.draw.ellipse(image, MOSS, box)
        pygame.draw.ellipse(image, mix(MOSS, WHITE, 0.2), box.inflate(-26, -12))
    return image


def create_ripple(ratio: float) -> pygame.Surface:
    """Drop of rain on the water"""
    size = round(12 + 40 * ratio)
    image = pygame.Surface((4 * size, 2 * size), pygame.SRCALPHA)
    image.fill((*FOAM, 0))
    color = (*FOAM, int(220 * (1 - ratio)))
    pygame.draw.ellipse(image, color, image.get_rect(), 7)
    return pygame.transform.smoothscale(image, (size, size // 2)).convert_alpha()


def sheet_of_frames() -> Tuple[List[pygame.Surface], ...]:
    """Run, leap, sit, hide, shake"""
    runs = [create_running_fox(index / PHASES) for index in range(PHASES)]
    leaps = [create_running_fox(0.0, index / 3) for index in range(4)]
    wags = [0.0, 0.5, 1.0, 0.5, 0.0, -0.5]
    sits = [create_sitting_fox(wag) for wag in wags]
    hides = [create_sitting_fox(0, eyes, 0, 1) for eyes in ("open", "closed")]
    shakes = [create_sitting_fox(0.3, "closed", s) for s in (-1, -0.3, 1, 0.3)]
    return runs, leaps, sits, hides, shakes

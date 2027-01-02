"""Images of a flowering eucalyptus after the rain, seen from very close.

The raindrop is a lens: it shows what is behind it, upside down.
"""

import math
import random
from functools import lru_cache
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.koala_sprites import (
    FUR,
    FUR_DARK,
    FUR_LIGHT,
    draw_koala_head,
    draw_paw,
    fluff,
)
from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)

Color = Sequence[int]
LEAF_WIDTH = 58.0  # Half of it
TEXTURE = (640, 96)
CORAL, ROSE, CREAM = range(3)
# Deep, middle and light color of the threads
THREADS = (
    ((176, 22, 62), (250, 74, 88), (255, 156, 130)),
    ((170, 34, 110), (246, 104, 158), (255, 190, 212)),
    ((214, 138, 80), (255, 224, 158), (255, 250, 222)),
)
FLOWER_SIZE = (340, 380)
FLOWER_MIDDLE = 176  # Of the pompom, from the top of the image
BARK, BARK_LIGHT = (150, 92, 92), (226, 166, 142)


def to_surface(pixels: np.ndarray) -> pygame.Surface:
    """RGBA"""
    pixels = np.clip(pixels, 0, 255).astype(np.uint8)
    size = pixels.shape[1], pixels.shape[0]
    return pygame.image.frombuffer(pixels.tobytes(), size, "RGBA").convert_alpha()


def _noise(rng, rows: int, columns: int, cell: float) -> np.ndarray:
    shape = int(rows / cell) + 3, int(columns / cell) + 3
    grid = rng.uniform(-1, 1, shape).astype(np.float32)
    return cv2.resize(grid, (columns, rows), interpolation=cv2.INTER_CUBIC)


# Far away


def _add_light(image, x, y, radius, color, strength, ring=0.0) -> None:
    """Blurred spot of light, like through a lens"""
    left, top = max(int(x - radius - 2), 0), max(int(y - radius - 2), 0)
    part = image[top : int(y + radius + 3), left : int(x + radius + 3)]
    if part.size == 0:
        return
    rows, columns = np.ogrid[: part.shape[0], : part.shape[1]]
    far = np.hypot(columns + left - x, rows + top - y)
    light = np.clip((radius - far) / 1.6 + 0.5, 0, 1)
    light = light * (1 - ring + ring * (far / radius) ** 4) * strength
    part += (np.array(color, np.float32) - part) * light[..., None].astype(np.float32)


def create_backdrop(height: int) -> pygame.Surface:
    """Blurred garden, from the morning sky down to the golden evening. 720 pixels wide"""
    w, h = 240, height // 3
    stops = (0, 0.13, 0.3, 0.46, 0.62, 0.76, 0.88, 1)
    colors = ((255, 240, 178), (190, 222, 150), (70, 158, 128), (24, 104, 118))
    colors += ((70, 74, 128), (176, 84, 128), (250, 144, 108), (255, 196, 112))
    ratio = np.linspace(0, 1, h)
    image = np.stack(
        [np.interp(ratio, stops, [c[k] for c in colors]) for k in range(3)], 1
    )
    image = np.repeat(image[:, None], w, 1).astype(np.float32)
    rng = random.Random(6)
    nrng = np.random.default_rng(6)
    clouds = _noise(nrng, h, w, 46)[..., None]
    image *= 1 + 0.12 * clouds
    for _ in range(int(h / 7)):  # Dark and light masses of leaves
        y = rng.uniform(0, h)
        base = image[min(int(y), h - 1), w // 2]
        color = base * rng.choice((0.72, 0.84, 1.12, 1.2)) * (0.92, 1.05, 0.96)
        place = rng.randint(0, w), int(y)
        axes = rng.randint(16, 52), rng.randint(5, 13)
        color = [float(min(c, 255)) for c in color]
        cv2.ellipse(image, place, axes, rng.randint(20, 160), 0, 360, color, -1)
    image = cv2.GaussianBlur(image, (0, 0), 8)
    spots = ((255, 250, 214), (255, 232, 150), (214, 250, 206), (255, 168, 176))
    for index in range(int(h / 3.1)):
        y = rng.uniform(0, h)
        size = rng.choice((5, 7, 9, 12, 16, 22))
        color = rng.choice(spots)
        if index % 9 == 0:
            color = (246, 96, 120)
        strength = rng.uniform(0.14, 0.42) * (1.25 - size / 30)
        _add_light(image, rng.uniform(0, w), y, size, color, strength, 0.35)
    # Rays of the sun, from the top on the left
    ys, xs = np.mgrid[:h, :w].astype(np.float32)
    across = (xs - 0.42 * ys + 130) / 34
    rays = np.clip(np.sin(across) + 0.35 * np.sin(2.7 * across + 1), 0, 1.3)
    rays *= np.exp(-ys / (0.34 * h))
    image += (np.array((255, 246, 200)) - image) * (0.42 * rays)[..., None]
    image = cv2.resize(image, (720, height), interpolation=cv2.INTER_CUBIC)
    data = np.clip(image, 0, 255).astype(np.uint8).tobytes()
    return pygame.image.frombuffer(data, (720, height), "RGB").convert()


# Leaves


@lru_cache(maxsize=8)
def paint_leaf(seed: int, round_one=False) -> np.ndarray:
    """BGRA texture of a flat leaf: the stem is on the left, the tip on the right"""
    columns, rows = TEXTURE
    rng = np.random.default_rng(seed)
    s = np.linspace(0, 1, columns, dtype=np.float32)[None]
    t = np.linspace(-1, 1, rows, dtype=np.float32)[:, None]
    clouds = _noise(rng, rows, columns, 70)
    fine = _noise(rng, rows, columns, 7)
    silver = np.array((196, 226, 204), np.float32)
    green = np.array((66, 148, 112), np.float32)
    amount = np.clip(0.48 + 0.3 * clouds + 0.3 * (s - 0.5), 0, 1)[..., None]
    image = silver + (green - silver) * amount
    if seed % 3 == 1:
        image *= np.array((0.94, 0.98, 1.06))  # A bit bluer
    # The front half turns away from the sun
    fold = np.clip((t + 0.1) / 0.4, 0, 1)
    image *= (1.12 - 0.42 * fold + 0.05 * fine)[..., None]
    glow = np.exp(-(((t - 0.55) / 0.3) ** 2)) * (0.65 + 0.35 * clouds)
    image += (np.array((206, 232, 128)) - image) * (0.62 * glow)[..., None]
    # Veins
    bend = 2.6 if not round_one else 1.2
    wave = s * (34 if not round_one else 22) - bend * np.abs(t)
    near = np.abs(wave - np.round(wave))
    veins = np.exp(-((near / 0.07) ** 2)) * (0.9 - 0.55 * np.abs(t))
    image += (np.array((232, 246, 212)) - image) * (0.34 * veins)[..., None]
    # A reflection of the sky
    shine = np.exp(-(((t + 0.52) / 0.17) ** 2)) * np.clip(0.55 + 0.9 * clouds, 0, 1)
    image += (np.array((248, 255, 250)) - image) * (0.42 * shine)[..., None]
    middle = np.exp(-(((t + 0.1) / (0.055 * (1.5 - s))) ** 2))
    image += (np.array((246, 226, 170)) - image) * (0.85 * middle)[..., None]
    below = np.exp(-(((t - 0.02) / 0.06) ** 2))
    image *= (1 - 0.2 * below)[..., None]
    # Pink edges, and pink tip
    edge = np.clip((np.abs(t) - 0.8) / 0.12, 0, 1)
    tip = np.clip((s - 0.84) / 0.16, 0, 1)
    pink = np.clip(0.75 * edge + 0.8 * tip * tip, 0, 1)
    image += (np.array((236, 120, 124)) - image) * pink[..., None]
    alpha = np.clip((0.97 - np.abs(t)) / 0.06, 0, 1) * np.ones_like(s) * 255
    return np.dstack([np.clip(image[..., ::-1], 0, 255), alpha]).astype(np.uint8)


def leaf_profile(s: np.ndarray, round_one: bool) -> np.ndarray:
    """Half width, in pixels"""
    if round_one:
        return 66 * np.sqrt(np.clip(1 - (2 * s - 1) ** 2, 1e-4, 1))
    blade = np.clip((s - 0.035) / 0.965, 0, 1)
    shape = blade**0.55 * (1 - blade) ** 0.72 * 2.02
    return np.maximum(LEAF_WIDTH * shape, 4.5 * (1 - s) ** 0.3 + 0.6)


class LeafPainter:
    """Draws a bent leaf: each column goes up or down.

    The straight leaf is enlarged in height: smooth moves without any interpolation.
    """

    CHUNK = 100  # Columns
    FINE = 4

    def __init__(self, texture: np.ndarray, length: int, round_one=False, zoom=1.0):
        columns, rows = TEXTURE
        self.width = max(2, round(length * zoom))
        s = np.linspace(0, 1, self.width, dtype=np.float32)
        self.half = leaf_profile(s, round_one).astype(np.float32) * zoom
        self.middle = int(self.half.max()) + 2
        size = 2 * self.middle * self.FINE
        ys = (
            np.arange(size, dtype=np.float32)[:, None] + 0.5
        ) / self.FINE - self.middle
        map_y = ((ys / self.half + 1) * 0.5 * (rows - 1)).astype(np.float32)
        map_x = np.repeat((s * (columns - 1))[None], size, 0)
        image = cv2.remap(texture, map_x, map_y, cv2.INTER_LINEAR)
        image[[0, -1]] = 0
        # One column after the other in the memory
        image = np.ascontiguousarray(image.transpose(1, 0, 2))
        self.pixels = image.view(np.uint32).reshape(-1)
        self.size = size
        self.starts = (np.arange(self.width) * size).astype(np.int32)

    def draw(self, depths: np.ndarray, flip: bool) -> List[tuple]:
        """depths: of the middle of each column, in pixels of the screen, below the stem.

        Returns small pictures, with their positions: (image, (x, y))
        """
        parts = []
        for start in range(0, self.width, self.CHUNK):
            columns = slice(start, start + self.CHUNK)
            middle, half = depths[columns], self.half[columns]
            top = int(np.floor((middle - half).min())) - 1
            height = int((middle + half).max() - top) + 2
            first = self.FINE * (top + 0.5 + self.middle - middle)
            rows = self.FINE * np.arange(height, dtype=np.int32)[:, None]
            rows = rows + first.astype(np.int32)
            np.clip(rows, 0, self.size - 1, out=rows)
            rows += self.starts[columns]
            x = start
            if flip:
                rows = rows[:, ::-1]
                x = self.width - start - len(middle)
            image = self.pixels.take(rows)
            size = len(middle), height
            image = pygame.image.frombuffer(image.tobytes(), size, "BGRA")
            parts.append((image, (x, top)))
        return parts

    def create(self, depths: np.ndarray) -> Tuple[pygame.Surface, float]:
        """In a single picture. Returns it, and the position of its top"""
        parts = self.draw(depths, False)
        top = min(place[1] for _, place in parts)
        bottom = max(place[1] + image.get_height() for image, place in parts)
        result = pygame.Surface((self.width, int(bottom - top)), pygame.SRCALPHA)
        for image, (x, y) in parts:
            result.blit(image, (x, y - top))
        return result, top


def create_far_leaves(seed: int, blur: float, tint: Color, strength: float):
    """Bunch of hanging leaves, out of focus. 620 x 640"""
    rng = random.Random(seed)
    layer = pygame.Surface((620, 640), pygame.SRCALPHA)
    layer.fill((150, 200, 170, 0))
    middle = 310 + rng.randint(-30, 30)
    for index in range(7):
        long = rng.randint(230, 300)
        painter = LeafPainter(paint_leaf(1 + (seed + index) % 3), long)
        curve = 0.3 * long * np.linspace(0, 1, painter.width) ** 2 * rng.choice((-1, 1))
        leaf, _ = painter.create(curve)
        angle = -rng.uniform(50, 130)
        leaf = pygame.transform.rotozoom(leaf, angle, 1.0)
        direction = pygame.Vector2(0.5 * long, 0).rotate(-angle)
        start = middle + rng.randint(-50, 50), 70 + 26 * index
        layer.blit(leaf, leaf.get_rect(center=start + direction))
    small = pygame.transform.smoothscale(layer, (206, 213))
    image = np.frombuffer(pygame.image.tobytes(small, "RGBA"), np.uint8)
    image = image.reshape(213, 206, 4).astype(np.float32)
    image[..., :3] *= image[..., 3:] / 255
    image = cv2.GaussianBlur(image, (0, 0), blur / 3)
    image[..., :3] /= np.maximum(image[..., 3:] / 255, 0.02)
    image[..., :3] += (np.array(tint, np.float32) - image[..., :3]) * strength
    image = cv2.resize(image, (620, 640), interpolation=cv2.INTER_LINEAR)
    return to_surface(image)


def create_stem(height: int, seed: int) -> pygame.Surface:
    """Red bark of the branch, on the left edge: 130 x height, repeated"""
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[:height, :130].astype(np.float32)
    turn = 2 * np.pi * ys / height
    middle = 16 + 24 * np.sin(turn) + 9 * np.sin(2 * turn + 1)
    half = 23 + 3 * np.sin(3 * turn) + 9 * np.exp(-(((ys % 220) - 110) ** 2) / 260)
    across = (xs - middle) / half
    grid = rng.uniform(-1, 1, (height // 60, 5)).astype(np.float32)
    grid = np.concatenate([grid, grid[:1]])
    marks = cv2.resize(grid, (130, height), interpolation=cv2.INTER_CUBIC)
    light = np.clip(0.55 + 0.5 * across + 0.3 * marks, 0, 1)[..., None]
    image = (
        np.array((136, 74, 86)) + (np.array((240, 176, 150)) - (136, 74, 86)) * light
    )
    rim = np.exp(-(((across - 0.82) / 0.12) ** 2))[..., None]
    image += (np.array((255, 232, 190)) - image) * 0.7 * rim
    alpha = np.clip((1 - np.abs(across)) * half + 0.5, 0, 1) * 255
    return to_surface(np.dstack([image, alpha]))


# Flowers


def create_flower(kind: int, seed: int) -> pygame.Surface:
    """Pompom of a few hundred threads, above its green cup"""
    rng = random.Random(seed)
    w, h = FLOWER_SIZE
    k = 2
    deep, middle, light = THREADS[kind]
    image = np.zeros((h * k, w * k, 4), np.uint8)
    image[..., :3] = middle
    shift = 4  # Bits: positions between the pixels
    unit = k * (1 << shift)
    cx, cy = w / 2, FLOWER_MIDDLE + 76

    def point(x, y) -> Tuple[int, int]:
        return int(x * unit), int(y * unit)

    stem = np.array(
        [point(cx, cy + 30), point(cx + 5, cy + 80), point(cx - 3, cy + 130)]
    )
    cv2.polylines(image, [stem], False, (*BARK, 255), 15 * k, cv2.LINE_AA, shift)
    cv2.polylines(
        image,
        [stem - (5 * unit // 2, 0)],
        False,
        (*BARK_LIGHT, 255),
        5 * k,
        cv2.LINE_AA,
        shift,
    )
    threads = []
    for _ in range(560):
        around = rng.uniform(0, 2 * math.pi)
        up = math.radians(-14 + 104 * rng.random() ** 0.8)
        x = math.cos(up) * math.cos(around)
        depth = math.cos(up) * math.sin(around)  # Positive: toward us
        threads.append((depth, x, math.sin(up), rng.uniform(0.84, 1.08)))
    threads.sort()
    cup_drawn = False
    for depth, x, up, long in threads:
        if depth > 0.05 and not cup_drawn:
            cup_drawn = True
            _draw_cup(image, cx, cy, k)
        radius = 128 * long
        tip_x = cx + 1.06 * radius * x
        tip_y = cy - 1.34 * radius * up + 30 * depth
        start = cx + 24 * x, cy - 10 + 7 * depth
        # They go up, then open
        bend = cx + 0.52 * radius * x, cy - 0.98 * radius * up - 15
        curve = []
        for step in range(7):
            t = step / 6
            a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
            curve.append(
                point(
                    a * start[0] + b * bend[0] + c * tip_x,
                    a * start[1] + b * bend[1] + c * tip_y,
                )
            )
        shade = 0.5 + 0.32 * depth + 0.3 * up + rng.uniform(-0.22, 0.22)
        if shade < 0.55:
            color = mix(deep, middle, max(shade, 0) / 0.55)
        else:
            color = mix(middle, light, min((shade - 0.55) / 0.5, 1))
        color = tuple(int(c) for c in color)
        root = mix(color, deep, 0.45)
        cv2.polylines(
            image, [np.array(curve[:4])], False, (*root, 255), 3, cv2.LINE_AA, shift
        )
        cv2.polylines(
            image, [np.array(curve[3:])], False, (*color, 255), 3, cv2.LINE_AA, shift
        )
        gold = mix((230, 160, 50), (255, 244, 150), min(max(shade + 0.15, 0), 1))
        size = int(rng.uniform(2.1, 3.3) * unit)
        cv2.circle(
            image, point(tip_x, tip_y), size, (*gold, 255), -1, cv2.LINE_AA, shift
        )
    image = cv2.resize(image.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    return to_surface(image)


def _draw_cup(image, cx: float, cy: float, k: int) -> None:
    """Green and pink nut under the flower"""
    shape = [
        (-37, -6),
        (-36, 14),
        (-24, 36),
        (-9, 48),
        (9, 48),
        (24, 36),
        (36, 14),
        (37, -6),
    ]
    shape = smooth_curve(shape, 5)
    for scale, dx, color in (
        (1.0, 0, (96, 128, 96)),
        (0.84, -4, (152, 186, 128)),
        (0.5, -11, (206, 222, 168)),
    ):
        points = [
            ((cx + dx + scale * x) * k, (cy + 14 + scale * (y - 14)) * k)
            for x, y in shape
        ]
        cv2.fillPoly(image, [np.array(points, np.int32)], (*color, 255), cv2.LINE_AA)
    place, axes = (int(cx * k), int((cy - 6) * k)), (38 * k, 9 * k)
    cv2.ellipse(image, place, axes, 0, 0, 360, (224, 120, 116, 255), -1, cv2.LINE_AA)


def create_buds(seed: int) -> pygame.Surface:
    """Small caps which are not open yet, hanging. 220 x 190"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(220, 190, (230, 130, 120), border=0)
    for index, angle in enumerate((-48, -16, 20, 52)):
        direction = pygame.Vector2(0, 1).rotate(angle)
        start = pygame.Vector2(0, -90)
        end = start + direction * rng.uniform(70, 92)
        canvas.line(tuple(start), tuple(end), (176, 112, 96), 6)
        cup = end + direction * 10
        cap = end + direction * 30
        canvas.ellipse(*cup, 31, 36, (122, 158, 112), -angle, False)
        canvas.ellipse(cup.x - 5, cup.y, 12, 24, (186, 212, 150), -angle, False)
        canvas.ellipse(*cap, 27, 36, (228, 84, 96), -angle, False)
        canvas.ellipse(cap.x - 5, cap.y - 2, 9, 22, (255, 172, 160), -angle, False)
        tip = cap + direction * 21
        canvas.ellipse(*tip, 9, 14, (200, 60, 84), -angle, False)
    return canvas.get()


# Water


def _water(size: int, golden: bool, light: float = 0.0) -> np.ndarray:
    """Small dew drop on something green"""
    rows, columns = np.mgrid[:size, :size].astype(np.float32)
    u, v = (columns + 0.5) / size * 2 - 1, (rows + 0.5) / size * 2 - 1
    far = np.hypot(u, v)
    down = np.clip(0.5 + 0.55 * (v + 0.35 * u), 0, 1)[..., None]
    dark = np.array((206, 150, 40) if golden else (74, 128, 122), np.float32)
    bright = np.array((255, 246, 176) if golden else (232, 252, 232), np.float32)
    image = dark + (bright - dark) * down**1.3
    image *= (1 - 0.35 * np.clip(far, 0, 1) ** 7)[..., None]
    spot = np.exp(-(((u + 0.36) / 0.2) ** 2) - ((v + 0.44) / 0.15) ** 2)
    image += (255 - image) * np.clip(1.5 * spot, 0, 1)[..., None]
    alpha = np.clip((0.96 - far) * size / 2, 0, 1) * 245
    return np.dstack([image, alpha])


@lru_cache(maxsize=None)
def create_bead(size: int, golden: bool) -> pygame.Surface:
    """size: diameter"""
    big = cv2.resize(
        _water(max(4, 2 * size), golden).astype(np.float32),
        (max(2, size), max(2, size)),
        interpolation=cv2.INTER_AREA,
    )
    return to_surface(big)


class Lens:
    """The hero. Call `create` with what is already on the screen"""

    SMALL, UNIT = 72, 120  # Pixels: of what it sees, and of the round drop
    VIEW = 3.6  # Radius of what it sees, relative to its own radius

    def __init__(self):
        n = self.UNIT
        rows, columns = np.mgrid[:n, :n].astype(np.float32)
        u, v = (columns + 0.5) / n * 2 - 1, (rows + 0.5) / n * 2 - 1
        u, v = 1.04 * u, 1.04 * v
        far = np.hypot(u, v)
        # Upside down, and more and more bent toward the edge
        reach = 0.26 + 0.62 * np.clip(far, 0, 1) ** 2.4
        half = self.SMALL / 2
        self.map_x = (half - u * reach * half).astype(np.float32)
        self.map_y = (half - v * reach * half).astype(np.float32)
        shade = 1.12 - 0.86 * np.clip(far, 0, 1) ** 7
        shade *= 0.84 + 0.26 * np.clip(0.5 + 0.5 * v, 0, 1)
        self.shade = np.dstack([180 * shade] * 3).clip(0, 255).astype(np.uint8)
        light = np.zeros((n, n, 3), np.float32)
        # Light gathered at the bottom, on the side which is opposite to the sun
        bottom = np.exp(-(((far - 0.74) / 0.17) ** 2))
        bottom *= np.clip(0.6 * u + 0.9 * v, 0, 1) ** 1.6
        light += bottom[..., None] * np.array((150, 134, 74))
        rim = np.exp(-(((far - 0.95) / 0.045) ** 2)) * np.clip(
            0.55 - 0.5 * v - 0.4 * u, 0, 1
        )
        light += rim[..., None] * np.array((110, 130, 130))
        # The window of the sky
        window = np.hypot((u + 0.37) / 0.25, (v + 0.47) / 0.17)
        light += (np.clip((1.05 - window) * 5, 0, 1) * 245)[..., None]
        spot = np.hypot(u - 0.42, v - 0.55)
        light += (np.exp(-((spot / 0.07) ** 2)) * 190)[..., None]
        self.light = light.clip(0, 255).astype(np.uint8)
        alpha = np.clip((1 - far) * n / 2.2, 0, 1)
        self.alpha = (255 * alpha * (0.9 + 0.1 * far.clip(0, 1) ** 2)).astype(np.uint8)

    def create(self, screen, x, y, radius: float, squeeze: float, angle: float):
        """squeeze: positive = flat. angle: degrees. Returns a picture to put in the middle"""
        side = max(8, int(2 * self.VIEW * radius))
        around = pygame.Surface((side // 2, side // 2))
        corner = int(x - side / 2), int(y - side / 2)
        view = pygame.Rect(corner, (side, side)).clip(screen.get_rect())
        small = (self.SMALL, self.SMALL)
        if view.width < 4 or view.height < 4:
            around = pygame.Surface(small)
        else:
            # What is out of the screen looks like its edge
            part = screen.subsurface(view)
            around = pygame.transform.scale(part, (2 * self.SMALL, 2 * self.SMALL))
            around = pygame.transform.smoothscale(around.convert(24), small)
        seen = np.frombuffer(pygame.image.tobytes(around, "RGB"), np.uint8)
        seen = seen.reshape(self.SMALL, self.SMALL, 3)
        image = cv2.remap(seen, self.map_x, self.map_y, cv2.INTER_LINEAR)
        image = cv2.multiply(image, self.shade, scale=1 / 165)
        image = cv2.add(image, self.light)
        image = np.dstack([image[..., ::-1], self.alpha])
        # Flat and wide, or long and thin: same quantity of water
        wide, high = radius * (1 + 0.6 * squeeze), radius * (1 - 0.6 * squeeze)
        half = int(1.1 * max(wide, high)) + 2
        turn = math.radians(angle)
        cos, sin = math.cos(turn), math.sin(turn)
        k = self.UNIT / 2
        inverse = np.array(
            [
                [cos / wide * k, sin / wide * k, 0],
                [-sin / high * k, cos / high * k, 0],
            ],
            np.float32,
        )
        inverse[:, 2] = k - inverse[:, :2] @ (half, half)
        size = 2 * half, 2 * half
        flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        image = cv2.warpAffine(image, inverse, size, flags=flags)
        return pygame.image.frombuffer(image.tobytes(), size, "BGRA")


OPEN, HAPPY, AMAZED = range(3)


@lru_cache(maxsize=40)
def create_face(size: int, mood: int) -> pygame.Surface:
    """Discreet: two eyes and a smile. size: radius of the drop"""
    s = size / 50
    canvas = create_soft_canvas(
        int(84 * s) + 2, int(64 * s) + 2, (30, 46, 70), border=0
    )
    dark = (30, 46, 70)
    for side in (-1, 1):
        x = side * 19 * s
        if mood == HAPPY:
            curve = [(x - 8 * s, -4 * s), (x, -13 * s), (x + 8 * s, -4 * s)]
            stroke(canvas, smooth_curve(curve, 4), dark, 4 * s)
        else:
            big = 1.25 if mood == AMAZED else 1
            canvas.ellipse(x, -8 * s, 13 * s * big, 17 * s * big, dark, 0, False)
            canvas.ellipse(
                x + 2 * s, -12 * s, 5 * s * big, 6 * s * big, WHITE, 0, False
            )
        canvas.ellipse(side * 32 * s, 4 * s, 13 * s, 7 * s, (255, 140, 150), 0, False)
    if mood == AMAZED:
        canvas.ellipse(0, 10 * s, 11 * s, 14 * s, dark, 0, False)
    else:
        curve = [(-9 * s, 4 * s), (0, 11 * s), (9 * s, 4 * s)]
        stroke(canvas, smooth_curve(curve, 4), dark, 3.6 * s)
    return canvas.get()


def create_light(color: Color, size: int = 64, power: float = 2.0) -> pygame.Surface:
    """Round glow"""
    rows, columns = np.mgrid[:size, :size].astype(np.float32)
    far = np.hypot(columns - size / 2 + 0.5, rows - size / 2 + 0.5) / (size / 2)
    alpha = np.clip(1 - far, 0, 1) ** power * 255
    pixels = np.empty((size, size, 4), np.float32)
    pixels[..., :3] = color
    pixels[..., 3] = alpha
    return to_surface(pixels)


def create_caustic(width: int) -> pygame.Surface:
    """Light which went through the drop, on the leaf"""
    h = int(0.42 * width)
    rows, columns = np.mgrid[:h, :width].astype(np.float32)
    u, v = columns / width * 2 - 1, rows / h * 2 - 1
    far = np.hypot(u, v)
    ring = np.exp(-(((far - 0.5) / 0.17) ** 2)) * np.clip(0.7 + u, 0, 1)
    alpha = np.clip(1 - far, 0, 1) * 130 + 150 * ring
    alpha *= np.clip((1 - far) * 5, 0, 1)
    pixels = np.empty((h, width, 4), np.float32)
    pixels[..., :3] = (255, 252, 196)
    pixels[..., 3] = alpha
    return to_surface(pixels)


# Small passengers


def create_insect(kind: int) -> pygame.Surface:
    """Seen from the side, going to the right. Its feet are at the bottom"""
    canvas = create_soft_canvas(86, 62, (200, 60, 60), border=2)
    if kind == 2:  # Caterpillar
        for index in range(5):
            x, y = -28 + 12 * index, 14 - 9 * math.sin(math.pi * index / 4)
            color = (150, 206, 92) if index % 2 else (190, 228, 116)
            canvas.ellipse(x, y, 20, 21, color)
            canvas.ellipse(x, y + 12, 6, 7, (220, 130, 80), 0, False)
        head = (26, 4)
        canvas.ellipse(*head, 27, 27, (255, 206, 96))
    else:
        shell, light = (
            ((232, 62, 58), (255, 130, 112)),
            ((50, 130, 200), (126, 214, 236)),
        )[kind]
        for x in (-16, -2, 12):
            canvas.line((x, 16), (x - 3, 27), OUTLINE, 4)
        head = (25, 10)
        canvas.ellipse(*head, 26, 25, (60, 50, 76))
        dome = [(-32, 19), (-30, -2), (-14, -19), (6, -19), (20, -4), (23, 19)]
        canvas.polygon(smooth_curve(dome, 5), shell)
        canvas.ellipse(-12, -9, 20, 8, light, 24, False)
        if kind == 0:
            for x, y, size in ((-18, 6, 11), (-2, -5, 11), (8, 9, 10), (-7, 14, 8)):
                canvas.ellipse(x, y, size, size, (60, 40, 60), 0, False)
    for dx in (-4, 6):
        x = head[0] + dx
        canvas.line((x, head[1] - 10), (x + 4, head[1] - 21), OUTLINE, 2.5)
        canvas.ellipse(x + 4, head[1] - 22, 6, 6, OUTLINE, 0, False)
    canvas.ellipse(head[0] + 4, head[1] - 2, 12, 14, WHITE, 0, False)
    canvas.ellipse(head[0] + 6, head[1] - 1, 7, 9, (30, 26, 50), 0, False)
    return canvas.get()


# The end


def create_rainbow() -> pygame.Surface:
    """Soft arch: 720 x 560"""
    rows, columns = np.mgrid[:280, :360].astype(np.float32)
    far = np.hypot((columns - 180) / 1.02, rows - 300)
    place = (far - 168) / 92  # 0 = inside, violet
    colors = ((170, 110, 255), (90, 130, 255), (70, 220, 220), (120, 236, 120))
    colors += ((255, 240, 110), (255, 170, 80), (255, 90, 110))
    stops = np.linspace(0.06, 0.94, len(colors))
    image = np.dstack(
        [np.interp(place, stops, [c[k] for c in colors]) for k in range(3)]
    )
    alpha = np.clip(place / 0.2, 0, 1) * np.clip((1 - place) / 0.2, 0, 1)
    alpha *= np.clip((280 - rows) / 150, 0, 1) * 165
    image = cv2.resize(
        np.dstack([image, alpha]), (720, 560), interpolation=cv2.INTER_LINEAR
    )
    return to_surface(image)


SLEEPER_SIZE = (720, 830)
SLEEPER_NOSE = 268  # From the top of the image


def create_sleeper(eyes: Tuple[float, float], mouth: int) -> pygame.Surface:
    """Koala lying on its branch, very close"""
    w, h = SLEEPER_SIZE
    canvas = create_soft_canvas(w, h, FUR, border=4)
    top = -h / 2
    canvas.polygon(fluff(0, top + 610, 570, 640, 38, 0.03), FUR)
    canvas.ellipse(0, top + 650, 350, 500, (248, 244, 240), outlined=False)
    branch = [(-380, top + 566), (-120, top + 548), (140, top + 560), (380, top + 536)]
    branch = smooth_curve(branch, 9)
    stroke(canvas, branch, (222, 190, 178), 112)
    for (a, b), (c, d) in zip(branch, branch[1:]):
        canvas.line((a, b + 33), (c, d + 33), (174, 130, 140), 38)
        canvas.line((a, b - 34), (c, d - 34), (248, 226, 208), 20)
    for side in (-1, 1):
        points = [
            (side * 232, top + 400),
            (side * 246, top + 470),
            (side * 186, top + 536),
        ]
        stroke(canvas, smooth_curve(points), mix(FUR, FUR_LIGHT, 0.15), 96)
        draw_paw(canvas, side * 178, top + 544, 104, FUR_DARK)
    draw_koala_head(canvas, 0, top + SLEEPER_NOSE - 32, 1.72, eyes, mouth)
    return canvas.get()


def flatten(image: pygame.Surface, ratios: Sequence[float]) -> List[pygame.Surface]:
    """Flower pushed down by the drop: only the top moves"""
    w, h = image.get_size()
    foot = round(h * (FLOWER_MIDDLE + 90) / FLOWER_SIZE[1])
    top, bottom = image.subsurface((0, 0, w, foot)), image.subsurface(
        (0, foot, w, h - foot)
    )
    images = []
    for ratio in ratios:
        high, wide = round(foot * ratio), round(w * (1 + 0.45 * (1 - ratio)))
        result = pygame.Surface((wide, h), pygame.SRCALPHA)
        result.fill((240, 120, 140, 0))
        result.blit(pygame.transform.smoothscale(top, (wide, high)), (0, foot - high))
        result.blit(bottom, ((wide - w) // 2, foot))
        images.append(result.convert_alpha())
    return images

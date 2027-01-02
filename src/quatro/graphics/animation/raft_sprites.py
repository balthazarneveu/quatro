"""Images of the natural waterslide: painted water and rocks, jungle, crews of the rafts."""

import math
import random
from functools import lru_cache, partial
from typing import Callable, Dict, List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.race_sprites import stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas

WHITE, OUTLINE = (255, 255, 255), (44, 40, 66)
CHEEK = (255, 150, 150)

# ------------------------------ the water and the rocks ------------------------------
JUNGLE, GROTTO, GOLDEN, LAGOON, ROOF, ROCK = THEMES = range(6)
BLOCK = 512  # Pixels across the slide
LENGTH, RESOLUTION = 192, 6  # Units before the repetition, pixels per unit
ROWS = LENGTH * RESOLUTION
PAD = 64  # Repeated rows above and below each block
BLOCK_ROWS = ROWS + 2 * PAD
ACROSS, CENTER_HALF, LAND_HALF = 14.0, 162.0, 90.0  # Pixels per unit near the middle
LAND_SCALE = 32.0  # The jungle on both sides is compressed
LEVEL_DEPTHS = (40.0, 95.0, 210.0)  # Where the blurred versions begin
BLURS = ((3, 9), (5, 31), (11, 111))
ROCK_BLURS = ((3, 5), (9, 11), (21, 25))
LEVELS = 1 + len(BLURS)


def texture_column(x: np.ndarray) -> np.ndarray:
    """Column of the texture for a place across the slide"""
    far = np.maximum(np.abs(x) - ACROSS, 0.0)
    land = (LAND_HALF - 5) * (1 - np.exp(-far / LAND_SCALE))
    near = np.minimum(np.abs(x), ACROSS) * CENTER_HALF / ACROSS
    return BLOCK / 2 + np.sign(x) * (near + land)


def _places() -> np.ndarray:
    """Opposite of texture_column, for each column"""
    shift = np.arange(BLOCK) - BLOCK / 2 + 0.5
    size = np.abs(shift)
    ratio = np.clip((size - CENTER_HALF) / (LAND_HALF - 5), 0, 0.97)
    x = np.where(
        size < CENTER_HALF,
        size * ACROSS / CENTER_HALF,
        ACROSS - LAND_SCALE * np.log(1 - ratio),
    )
    return (np.sign(shift) * x).astype(np.float32)


@lru_cache(maxsize=None)
def _noise(seed: int, along: int, across: int) -> np.ndarray:
    """0 to 1, smooth, repeated along the slide. along, across: number of waves"""
    rng = np.random.default_rng(1000 * seed + along + 7 * across)
    cells = rng.random((along, across)).astype(np.float32)
    margin = 2
    cells = np.concatenate([cells[-margin:], cells, cells[:margin]])
    height = round(ROWS / along)
    size = BLOCK, height * (along + 2 * margin)
    image = cv2.resize(cells, size, interpolation=cv2.INTER_CUBIC)
    image = image[margin * height : margin * height + height * along]
    return cv2.resize(image, (BLOCK, ROWS)) if len(image) != ROWS else image


def _blend(image: np.ndarray, color, amount: np.ndarray) -> None:
    image += (np.array(color, np.float32) - image) * amount[..., None]


def _step(value: np.ndarray, start: float, end: float) -> np.ndarray:
    return np.clip((value - start) / (end - start), 0, 1)


class Palette:
    def __init__(self, deep, water, shallow, streak, rocks, moss, land):
        self.deep, self.water, self.shallow = deep, water, shallow
        self.streak = streak
        self.rocks, self.moss, self.land = rocks, moss, land


PALETTES = {
    JUNGLE: Palette(
        (10, 128, 162),
        (24, 178, 192),
        (120, 236, 220),
        (226, 255, 250),
        ((240, 198, 150), (222, 162, 118), (190, 122, 96)),
        ((156, 206, 84), (96, 168, 72)),
        ((34, 104, 74), (52, 134, 76), (92, 172, 82), (150, 206, 96)),
    ),
    GROTTO: Palette(
        (20, 40, 128),
        (26, 84, 184),
        (60, 190, 240),
        (150, 250, 255),
        ((128, 98, 190), (92, 68, 156), (62, 44, 116)),
        ((90, 240, 210), (70, 150, 200)),
        ((34, 24, 74), (44, 32, 92), (58, 42, 112), (74, 54, 132)),
    ),
    GOLDEN: Palette(
        (22, 116, 156),
        (40, 166, 180),
        (158, 232, 204),
        (255, 246, 216),
        ((255, 186, 130), (238, 142, 104), (196, 98, 92)),
        ((212, 204, 88), (150, 162, 70)),
        ((32, 96, 90), (70, 138, 84), (134, 178, 86), (234, 212, 104)),
    ),
}


def _paint_slide(theme: int, x: np.ndarray) -> np.ndarray:
    palette = PALETTES[theme]
    size = np.abs(x)[None, :] * np.ones((ROWS, 1), np.float32)
    image = np.empty((ROWS, BLOCK, 3), np.float32)
    image[:] = palette.deep
    wobble = _noise(1, 16, 9) - 0.5
    _blend(image, palette.water, _step(size + 3 * wobble, 1.5, 4.5))
    _blend(image, palette.shallow, 0.75 * _step(size + 2 * wobble, 6.0, 9.5))
    # Net of light, then long threads of water
    net = 1 - np.abs(2 * _noise(1, 48, 34) - 1)
    _blend(image, palette.shallow, 0.5 * _step(net, 0.9, 0.96))
    threads = 0.65 * _noise(1, 8, 74) + 0.35 * _noise(1, 32, 110)
    _blend(image, palette.shallow, 0.8 * _step(threads, 0.56, 0.6))
    _blend(image, palette.streak, _step(threads, 0.66, 0.7))
    dark = 0.7 * _noise(1, 6, 60) + 0.3 * _noise(1, 24, 90)
    _blend(image, palette.deep, 0.5 * _step(dark, 0.64, 0.68))
    # Foam, smooth rocks in layers, then moss
    edge = size + 2.6 * (_noise(1, 32, 5) - 0.5) + 1.0 * (_noise(1, 96, 9) - 0.5)
    layers = 1.3 * size + 2.2 * (_noise(1, 12, 7) - 0.5)
    rock = np.empty_like(image)
    rock[:] = palette.rocks[0]
    _blend(rock, palette.rocks[1], _step(np.sin(3.1 * layers), 0.0, 0.25))
    _blend(rock, palette.rocks[2], _step(np.sin(5.3 * layers + 1), 0.8, 0.92))
    _blend(rock, palette.water, 0.5 * (1 - _step(edge, 10.3, 11.4)))
    mask = _step(edge, 9.9, 10.05)[..., None]
    image += (rock - image) * mask
    _blend(image, palette.streak, _step(edge, 9.3, 9.5) * (1 - _step(edge, 9.9, 10.1)))
    moss = size + 2.4 * (_noise(1, 72, 11) - 0.5) + 1.2 * (_noise(1, 180, 30) - 0.5)
    _blend(image, palette.moss[1], _step(moss, 12.1, 12.25))
    _blend(image, palette.moss[0], _step(moss, 12.5, 12.7))
    # Jungle seen from above: heads of the trees
    land = np.empty_like(image)
    land[:] = palette.land[1]
    leaves = 0.6 * _noise(1, 64, 60) + 0.4 * _noise(1, 180, 120)
    for color, start in zip((palette.land[2], palette.land[3]), (0.52, 0.66)):
        _blend(land, color, _step(leaves, start, start + 0.03))
    _blend(land, palette.land[0], 1 - _step(leaves, 0.34, 0.38))
    image += (land - image) * _step(moss, 14.0, 14.3)[..., None]
    if theme == GROTTO:  # Glowing mushrooms and crystals
        spots = _noise(1, 110, 84)
        rocky = _step(edge, 10.2, 10.6)
        _blend(image, (120, 255, 226), rocky * _step(spots, 0.86, 0.9))
        _blend(image, (255, 150, 240), rocky * (1 - _step(spots, 0.08, 0.12)))
    light = 1 - 0.011 * np.clip(x, -14, 14)  # The sun is on the right
    return image * light[None, :, None]


def _paint_lagoon() -> np.ndarray:
    image = np.empty((ROWS, BLOCK, 3), np.float32)
    image[:] = (40, 172, 190)
    _blend(image, (90, 216, 208), _step(_noise(1, 20, 24), 0.45, 0.7))
    _blend(image, (28, 138, 176), 0.8 * _step(_noise(1, 12, 7), 0.55, 0.75))
    net = 1 - np.abs(2 * _noise(1, 64, 50) - 1)
    _blend(image, (190, 250, 232), 0.8 * _step(net, 0.9, 0.95))
    _blend(image, (255, 226, 180), 0.7 * _step(_noise(1, 90, 30), 0.84, 0.88))
    return image


def _paint_roof(inside: bool) -> np.ndarray:
    """Layers of rock, glowing in the cave, with moss outside"""
    image = np.empty((ROWS, BLOCK, 3), np.float32)
    image[:] = (104, 78, 142) if inside else (232, 170, 122)
    turns = round(0.16 * LENGTH) / LENGTH
    layers = 2 * np.pi * turns * np.arange(ROWS)[:, None] / RESOLUTION
    wave = np.sin(layers + 5 * _noise(1, 24, 12))
    dark, light = ((78, 56, 116), (140, 108, 170))
    if not inside:
        dark, light = (206, 138, 104), (252, 206, 156)
    _blend(image, dark, _step(wave, 0.1, 0.3))
    _blend(image, light, _step(wave, 0.88, 0.95))
    spots = _noise(1, 120, 84)
    if inside:
        _blend(image, (58, 42, 94), _step(_noise(1, 60, 40), 0.7, 0.74))
        _blend(image, (110, 250, 230), _step(spots, 0.88, 0.92))
        _blend(image, (255, 160, 240), 1 - _step(spots, 0.07, 0.1))
    else:
        moss = 0.7 * _noise(1, 32, 24) + 0.3 * spots
        _blend(image, (84, 154, 76), _step(moss, 0.6, 0.62))
        _blend(image, (146, 200, 92), _step(moss, 0.68, 0.7))
    return image


# Number of waves of all the noises: prepared together
NOISES = (
    *((16, 9), (48, 34), (8, 74), (32, 110), (6, 60), (24, 90), (32, 5), (96, 9)),
    *((12, 7), (72, 11), (180, 30), (64, 60), (180, 120), (110, 84), (20, 24)),
    *((64, 50), (90, 30), (24, 12), (12, 7), (60, 40), (120, 84), (32, 24)),
)


def paint_textures(run_all: Callable) -> List[np.ndarray]:
    """One BGR picture for each theme.

    Args:
        run_all: calls several functions, possibly at the same time. Returns their results
    """
    x = _places()

    def paint(theme: int) -> np.ndarray:
        if theme == LAGOON:
            image = _paint_lagoon()
        elif theme in (ROOF, ROCK):
            image = _paint_roof(theme == ROOF)
        else:
            image = _paint_slide(theme, x)
        image = np.clip(image, 0, 255, out=image).astype(np.uint8)
        return np.ascontiguousarray(image[..., ::-1])

    run_all([partial(_noise, 1, *waves) for waves in NOISES])
    images = run_all([partial(paint, theme) for theme in THEMES])
    _noise.cache_clear()
    return images


def create_slide_atlas(images: Sequence[np.ndarray], run_all: Callable) -> np.ndarray:
    """BGRA. Blocks below each other: for each theme, one for each level of blur"""
    atlas = np.empty((len(THEMES) * LEVELS * BLOCK_ROWS, BLOCK, 4), np.uint8)
    margin = 2 * PAD

    def add(theme: int) -> None:
        image = images[theme]
        image = np.concatenate([image[-margin:], image, image[:margin]])
        image = cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
        blurs = ROCK_BLURS if theme in (ROOF, ROCK) else BLURS
        for level in range(LEVELS):
            part = cv2.blur(image, blurs[level - 1]) if level else image
            first = (theme * LEVELS + level) * BLOCK_ROWS
            atlas[first : first + BLOCK_ROWS] = part[PAD:-PAD]

    run_all([partial(add, theme) for theme in THEMES])
    return atlas


# ------------------------------ the valley ------------------------------
PANORAMA = (1440, 940)
HORIZON = 330


class Hour:
    def __init__(self, sky, mist, mountains, forest, sun, clouds):
        self.sky, self.mist, self.mountains = sky, mist, mountains
        self.forest, self.sun, self.clouds = forest, sun, clouds


HOURS = (
    Hour(
        ((58, 158, 232), (112, 200, 244), (206, 240, 246)),
        (214, 242, 240),
        ((150, 206, 222), (104, 178, 190), (66, 148, 142)),
        ((40, 118, 88), (62, 148, 92), (110, 186, 104)),
        (255, 252, 226),
        WHITE,
    ),
    Hour(
        ((92, 108, 204), (236, 150, 176), (255, 222, 160)),
        (255, 212, 190),
        ((232, 160, 168), (184, 112, 150), (122, 84, 128)),
        ((74, 128, 120), (98, 152, 118), (150, 180, 122)),
        (255, 244, 196),
        (255, 214, 206),
    ),
)


def _add_mountains(image, rng, color, mist, level: float, falls: int) -> None:
    """Round and tall towers of rock, as in the Chinese paintings"""
    width = PANORAMA[0]
    base = HORIZON + 46
    light = mix(color, WHITE, 0.2)
    x = 0.0
    spots = []
    while x < width:
        half, height = rng.uniform(34, 84), rng.uniform(0.45, 1.0) * level
        spots.append((x + half, half, height))
        x += half * rng.uniform(1.0, 1.9)
    for center, half, height in spots:
        points, lit = [], []
        for step in range(21):
            a = step / 10 - 1
            y = base - height * (1 - abs(a) ** 2.6) ** 0.8
            y += 4 * math.sin(9 * a + center)
            points.append((center + a * half, y))
            if a < 0.1:
                lit.append((center + a * half * 0.9 - 3, y + 7))
        lit += [(center - 0.1 * half, base), (center - half * 0.8, base)]
        for shift in (-width, 0, width):
            moved = [(a + shift, b) for a, b in points]
            pygame.draw.polygon(image, color, moved)
            pygame.draw.polygon(image, light, [(a + shift, b) for a, b in lit])
    for center, half, height in rng.sample(spots, min(falls, len(spots))):
        top = base - height * 0.72
        size = rng.uniform(5, 9)
        rect = (center + 0.2 * half, top, size, base - top)
        pygame.draw.rect(image, mix(WHITE, mist, 0.2), rect, border_radius=4)
        pygame.draw.rect(image, WHITE, (rect[0] + 1, top, size * 0.4, base - top))
    veil = pygame.Surface((width, 150), pygame.SRCALPHA)
    for row in range(150):
        veil.fill((*mist, int(215 * (row / 149) ** 1.5)), (0, row, width, 1))
    image.blit(veil, (0, base - 149))


def _paint_forest(hour: Hour, rng) -> np.ndarray:
    """The valley seen from above, with a river"""
    rows, columns = PANORAMA[1] - HORIZON, PANORAMA[0]
    depth = np.linspace(0, 1, rows, dtype=np.float32)[:, None]
    image = np.empty((rows, columns, 3), np.float32)
    image[:] = hour.forest[0]
    for color, limit in zip(hour.forest[1:], (0.46, 0.66)):
        total = np.zeros((rows, columns), np.float32)
        for cells, share in ((70, 0.55), (150, 0.45)):
            cell = rng.random((cells, cells)).astype(np.float32)
            cell[:, -1] = cell[:, 0]
            layer = cv2.resize(cell, (columns, rows), interpolation=cv2.INTER_CUBIC)
            total += share * layer
        _blend(image, color, _step(total, limit, limit + 0.05))
    x = np.arange(columns)[None, :]
    path = columns * (0.5 + 0.11 * np.sin(13 * depth**0.5) * (0.3 + depth))
    width = 10 + 74 * depth
    distance = np.abs(x - path) / width
    _blend(image, (240, 224, 176), 1 - _step(distance, 1.2, 1.35))
    _blend(image, (60, 190, 204), 1 - _step(distance, 0.9, 1.0))
    _blend(image, (170, 240, 232), 1 - _step(distance, 0.22, 0.34))
    mist = (1 - depth) ** 2.2 * np.ones((1, columns), np.float32)
    _blend(image, hour.mist, np.clip(1.05 * mist, 0, 1))
    return image


def create_panorama(index: int) -> np.ndarray:
    """BGRA, repeated on the sides"""
    hour, rng = HOURS[index], random.Random(index + 2)
    width, height = PANORAMA
    small = pygame.Surface((1, 3))
    for row, color in enumerate(hour.sky):
        small.set_at((0, row), color)
    image = pygame.Surface((width, height))
    image.blit(pygame.transform.smoothscale(small, (width, HORIZON + 50)), (0, 0))
    sun = 1000, 120 if index == 0 else 232
    halo = pygame.Surface((420, 420), pygame.SRCALPHA)
    for radius in range(210, 44, -6):
        pygame.draw.circle(
            halo, (*hour.sun, 9 + (210 - radius) // 9), (210, 210), radius
        )
    image.blit(halo, halo.get_rect(center=sun))
    pygame.draw.circle(image, hour.sun, sun, 42)
    for _ in range(13):
        x, y = rng.uniform(0, width), rng.uniform(24, 210)
        size = rng.uniform(26, 54)
        tint = mix(hour.clouds, hour.sky[1], 0.32)
        for color, lift in ((tint, 6), (hour.clouds, 0)):
            for k in range(-3, 4):
                radius = size * (0.62 - 0.11 * abs(k)) * (0.85 + 0.2 * (k % 2))
                for shift in (-width, 0, width):
                    place = x + shift + k * size * 0.55, y + lift - 0.4 * radius
                    pygame.draw.circle(image, color, place, radius)
    for layer, (color, level) in enumerate(zip(hour.mountains, (210, 170, 120))):
        _add_mountains(image, rng, color, hour.mist, level, (0, 7, 5)[layer])
    pixels = pygame.surfarray.array3d(image).swapaxes(0, 1).astype(np.float32)
    forest = _paint_forest(hour, np.random.default_rng(index))
    fade = _step(np.arange(len(forest), dtype=np.float32), 10, 46)[:, None, None]
    below = pixels[HORIZON:]
    below += (forest - below) * fade
    result = np.empty((height, width, 4), np.uint8)
    result[..., 3] = 255
    result[..., :3] = np.clip(pixels, 0, 255)[..., ::-1]
    return result


# ------------------------------ the jungle ------------------------------
GREENS = ((28, 104, 78), (58, 156, 84), (134, 208, 96))
WARM = ((28, 102, 96), (84, 162, 92), (250, 214, 112))
Color = Tuple[int, int, int]


def _leaf(canvas: Canvas, start, angle, length, width, color, light) -> None:
    """Large leaf with a clear line in the middle. 0 = to the right, 90 = up"""
    direction = pygame.Vector2(1, 0).rotate(-angle)
    across = pygame.Vector2(-direction.y, direction.x)
    droop = pygame.Vector2(0, 0.28 * length)
    upper, lower, middle = [], [], []
    for step in range(13):
        t = step / 12
        point = pygame.Vector2(start) + direction * length * t + droop * t * t
        size = width * math.sin(math.pi * min(t**0.75, 1)) / 2
        upper.append(tuple(point - across * size))
        lower.append(tuple(point + across * size))
        middle.append(tuple(point))
    canvas.polygon(upper + lower[::-1], color, outlined=False)
    canvas.polygon(upper + middle[::-1], light, outlined=False)
    for a, b in zip(middle, middle[1:]):
        canvas.line(a, b, mix(light, WHITE, 0.3), 2.5)


def create_palm(greens: Sequence[Color], seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    dark, medium, light = greens
    canvas = create_soft_canvas(300, 420, medium)
    lean = rng.choice((-1, 1)) * 26
    trunk = smooth_curve([(0, 210), (lean * 0.2, 90), (lean, -60)], 10)
    for index, (x, y) in enumerate(trunk):
        size = 30 - 0.7 * index
        canvas.ellipse(x, y, size, 18, (150, 104, 84), outlined=False)
        canvas.ellipse(x - 4, y - 2, size * 0.55, 9, (196, 146, 106), outlined=False)
    for color, tint, shift in ((dark, mix(dark, medium, 0.4), 14), (medium, light, 0)):
        for k in range(8):
            angle = -18 + k * 31 + shift
            length = rng.uniform(116, 142)
            _leaf(canvas, (lean, -64), angle, length, 44, color, tint)
    for dx, dy in ((-10, -50), (9, -48), (0, -42)):
        canvas.ellipse(lean + dx, dy, 19, 19, (255, 176, 74), outlined=False)
    return canvas.get()


def create_tree(greens: Sequence[Color], seed: int = 0) -> pygame.Surface:
    """Tall tree of the jungle, with lianas and flowers"""
    rng = random.Random(seed)
    dark, medium, light = greens
    canvas = create_soft_canvas(320, 460, medium)
    trunk, shade = (142, 104, 92), (106, 78, 84)
    canvas.polygon(
        [(-34, 230), (34, 230), (13, 130), (11, -60), (-13, -60), (-13, 130)],
        trunk,
        False,
    )
    canvas.polygon([(4, 230), (34, 230), (13, 130), (11, -60), (2, -60)], shade, False)
    puffs = [
        (-84, -40, 62),
        (82, -48, 64),
        (-52, -112, 70),
        (48, -120, 72),
        (0, -160, 62),
        (0, -70, 74),
    ]
    for color, lift, size in ((dark, 0, 1.0), (medium, -10, 0.86)):
        for x, y, radius in puffs:
            canvas.ellipse(
                x, y + lift, 2.1 * radius * size, 1.8 * radius * size, color, 0, False
            )
    for x, y, radius in puffs:
        for _ in range(9):
            a, r = rng.uniform(0, 6.3), radius * rng.uniform(0, 0.7)
            place = x + r * math.cos(a) - 8, y + r * math.sin(a) - 22
            size = rng.uniform(15, 27)
            canvas.ellipse(
                *place, size, size * 0.55, light, rng.uniform(-30, 30), False
            )
    for x in (-104, -66, 70, 108):
        length = rng.uniform(70, 130)
        points = smooth_curve([(x, -10), (x + 7, 20 + length / 2), (x - 3, length)], 8)
        for a, b in zip(points, points[1:]):
            canvas.line(a, b, medium, 6)
        for px, py in points[2::4]:
            canvas.ellipse(px + 6, py, 17, 10, light, 30, False)
        canvas.ellipse(*points[-1], 20, 20, (255, 116, 150), outlined=False)
        canvas.ellipse(*points[-1], 8, 8, (255, 230, 120), outlined=False)
    return canvas.get()


def create_plant(
    greens: Sequence[Color], flower: Color, seed: int = 0
) -> pygame.Surface:
    """Banana tree: large leaves from the ground, with a few big flowers"""
    rng = random.Random(seed)
    dark, medium, light = greens
    canvas = create_soft_canvas(300, 200, medium)
    for color, tint, scale, shift in (
        (dark, mix(dark, medium, 0.5), 1.0, 10),
        (medium, light, 0.86, 0),
    ):
        for k in range(7):
            angle = 12 + k * 26 + shift
            length = scale * rng.uniform(112, 142)
            _leaf(canvas, (0, 96), angle, length, 46, color, tint)
    for x, y in ((-62, 10), (54, -6), (4, 42)):
        for k in range(5):
            a = 2 * math.pi * k / 5 + x
            place = x + 13 * math.cos(a), y + 13 * math.sin(a)
            canvas.ellipse(*place, 22, 22, flower, outlined=False)
        canvas.ellipse(x, y, 14, 14, (255, 236, 130), outlined=False)
    return canvas.get()


def create_crystals(color: Color, seed: int = 0) -> pygame.Surface:
    """Glowing in the cave"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(260, 260, color)
    for radius in range(126, 20, -7):
        glow = (*color, 5 + (126 - radius) // 9)
        layer = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(layer, glow, (260, 300), 2 * radius)
        canvas.image.blit(layer, (0, 0))
    for angle in (-44, 40, -22, 20, 0):
        length = rng.uniform(70, 96) * (1.25 if angle == 0 else 1)
        up = pygame.Vector2(0, -1).rotate(angle)
        side = pygame.Vector2(1, 0).rotate(angle)
        foot = pygame.Vector2(angle * 0.7, 118)
        tip, half = foot + up * length * 1.6, 17
        neck = foot + up * length * 1.25
        left = [foot - side * half, neck - side * half, tip, foot]
        right = [foot, tip, neck + side * half, foot + side * half]
        canvas.polygon([tuple(p) for p in left], mix(color, WHITE, 0.55), False)
        canvas.polygon(
            [tuple(p) for p in right], mix(color, (70, 40, 140), 0.25), False
        )
    return canvas.get()


def create_mushroom(color: Color) -> pygame.Surface:
    canvas = create_soft_canvas(200, 220, color)
    for radius in range(90, 20, -7):
        layer = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(layer, (*color, 9), (200, 170), 2 * radius)
        canvas.image.blit(layer, (0, 0))
    canvas.polygon([(-14, 108), (14, 108), (9, -20), (-9, -20)], (222, 226, 255), False)
    dome = [
        (70 * math.cos(a), -18 - 62 * math.sin(a)) for a in np.linspace(0, math.pi, 20)
    ]
    canvas.polygon(dome, color, outlined=False)
    canvas.ellipse(0, -18, 140, 26, mix(color, (60, 40, 140), 0.35), outlined=False)
    for x, y, size in ((-34, -42, 18), (4, -58, 22), (38, -38, 15)):
        canvas.ellipse(x, y, size, size * 0.8, WHITE, outlined=False)
    return canvas.get()


def create_branch(greens: Sequence[Color]) -> pygame.Surface:
    """A low trunk across the whole slide, with leaves hanging"""
    rng = random.Random(5)
    dark, medium, light = greens
    canvas = create_soft_canvas(720, 210, medium)
    points = smooth_curve([(-360, -50), (-150, -62), (120, -46), (360, -66)], 14)
    for grow, color in ((36, (104, 74, 78)), (28, (158, 112, 92))):
        for a, b in zip(points, points[1:]):
            canvas.line(a, b, color, grow)
    for a, b in zip(points, points[1:]):
        canvas.line((a[0], a[1] - 9), (b[0], b[1] - 9), (200, 156, 116), 6)
    for index in range(20):
        x = -340 + 36 * index + rng.uniform(-8, 8)
        length = rng.uniform(64, 118)
        color, tint = ((dark, medium), (medium, light))[index % 2]
        _leaf(canvas, (x, -48), -90 + rng.uniform(-22, 22), length, 30, color, tint)
    for x in (-250, -60, 130, 290):
        for k in range(5):
            a = 2 * math.pi * k / 5
            place = x + 15 * math.cos(a), -40 + 15 * math.sin(a)
            canvas.ellipse(*place, 25, 25, (255, 110, 150), outlined=False)
        canvas.ellipse(x, -40, 16, 16, (255, 232, 120), outlined=False)
    return canvas.get()


def create_flower(petal: Color = (255, 92, 136)) -> pygame.Surface:
    """Hibiscus, to catch: with an outline and a halo"""
    canvas = create_soft_canvas(150, 150, WHITE, outline=(140, 30, 84), border=4)
    layer = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
    for radius in range(146, 90, -7):
        pygame.draw.circle(
            layer, (255, 250, 190, 14 + (146 - radius)), (150, 150), radius
        )
    canvas.image.blit(layer, (0, 0))
    places = [pygame.Vector2(0, -27).rotate(72 * k) for k in range(5)]
    for outlined in (True, False):
        for k, place in enumerate(places):
            canvas.ellipse(*place, 42, 48, petal, -72 * k, outlined)
    for k, place in enumerate(places):
        canvas.ellipse(*(0.95 * place), 17, 32, mix(petal, WHITE, 0.45), -72 * k, False)
    canvas.ellipse(0, 0, 25, 25, (255, 214, 74))
    canvas.ellipse(-3, -3, 10, 10, (255, 248, 190), outlined=False)
    return canvas.get()


def create_rainbow(width: int) -> pygame.Surface:
    colors = (
        (255, 110, 120),
        (255, 170, 100),
        (255, 228, 120),
        (140, 226, 140),
        (110, 200, 250),
        (170, 140, 250),
    )
    image = pygame.Surface((2 * width, width), pygame.SRCALPHA)
    step = width * 0.028
    for index, color in enumerate(colors):
        radius = width - 4 - index * step
        pygame.draw.circle(
            image, (*color, 128), (width, width), radius, math.ceil(step) + 1
        )
    small = pygame.transform.smoothscale_by(image, 0.5)
    rows = small.get_height()
    for row in range(rows // 2, rows):  # Vanishes in the mist
        light = round(255 * min(1.0, 2.1 * (rows - 1 - row) / rows))
        area = 0, row, small.get_width(), 1
        small.fill((255, 255, 255, light), area, pygame.BLEND_RGBA_MULT)
    return small.convert_alpha()


def create_lens_drop(size: int, seed: int = 0) -> pygame.Surface:
    """Water on the lens"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(size, size, WHITE)
    wide = size * rng.uniform(0.66, 0.8)
    canvas.ellipse(0, 0, wide, size * 0.84, (214, 246, 255, 84), outlined=False)
    canvas.ellipse(
        0, size * 0.08, wide * 0.8, size * 0.6, (150, 222, 244, 50), 0, False
    )
    canvas.ellipse(
        -wide * 0.2,
        -size * 0.2,
        wide * 0.3,
        size * 0.16,
        (255, 255, 255, 210),
        30,
        False,
    )
    canvas.ellipse(
        wide * 0.18,
        size * 0.25,
        wide * 0.3,
        size * 0.08,
        (255, 255, 255, 120),
        20,
        False,
    )
    return canvas.get()


# ------------------------------ the crews ------------------------------
RAFT_SIZE = (330, 360)
RAFT_WATER = 138  # Of the water line, below the center
SIT, PADDLE, UP, DUCK = "sit", "paddle", "up", "duck"
CAPYBARA, DUCKS, SLOTH = range(3)
RED, CREAM, CHOCOLATE = (214, 96, 52), (255, 240, 220), (78, 46, 50)


def _add_logs(canvas: Canvas, y: float) -> None:
    """Five trunks tied together, seen from behind and above"""
    for index in range(5):
        a = index - 2
        far, near = a * 38, a * 53
        points = [
            (far - 19, y - 66),
            (far + 19, y - 66),
            (near + 27, y),
            (near - 27, y),
        ]
        canvas.polygon(points, ((214, 156, 98), (198, 138, 86))[index % 2])
        canvas.line((far - 6, y - 62), (near - 8, y - 4), (238, 190, 130), 5)
    for row, half in ((y - 48, 98), (y - 16, 122)):
        canvas.line((-half, row), (half, row), (252, 232, 186), 8)
        canvas.line((-half, row + 4), (half, row + 4), (206, 170, 124), 2)
    for index in range(5):
        x = (index - 2) * 53
        canvas.ellipse(x, y + 3, 52, 44, (246, 210, 156))
        canvas.ellipse(x, y + 3, 32, 26, (222, 172, 116), outlined=False)
        canvas.ellipse(x, y + 3, 14, 11, (246, 210, 156), outlined=False)


def _add_toucan(canvas: Canvas, x: float, y: float, wings: bool) -> None:
    """The lookout"""
    black = (50, 48, 78)
    if wings:
        for side in (-1, 1):
            points = [
                (x + side * 10, y - 6),
                (x + side * 46, y - 40),
                (x + side * 40, y + 2),
            ]
            canvas.polygon(points, black)
    canvas.ellipse(x, y, 36, 48, black)
    canvas.polygon([(x - 8, y + 20), (x + 8, y + 20), (x, y + 42)], (226, 64, 76))
    canvas.ellipse(x + 2, y - 32, 35, 33, black)
    canvas.ellipse(x + 9, y - 30, 19, 21, WHITE, outlined=False)
    beak = smooth_curve(
        [
            (x + 15, y - 41),
            (x + 42, y - 42),
            (x + 54, y - 22),
            (x + 34, y - 27),
            (x + 15, y - 25),
        ],
        5,
    )
    canvas.polygon(beak, (255, 170, 46))
    canvas.ellipse(x + 50, y - 27, 9, 12, black, outlined=False)
    canvas.ellipse(x + 8, y - 33, 8, 9, OUTLINE, outlined=False)


def _add_leaf_hat(canvas: Canvas, x: float, y: float, scale=1.0) -> None:
    points = [(-54, 6), (-30, -20), (0, -34), (32, -20), (56, 8), (0, 16)]
    points = smooth_curve([(x + a * scale, y + b * scale) for a, b in points], 5, True)
    canvas.polygon(points, (122, 200, 90))
    canvas.line((x - 40 * scale, y + 3), (x + 42 * scale, y + 4), (186, 234, 130), 4)
    canvas.line((x, y - 32 * scale), (x + 9, y - 50 * scale), (86, 160, 76), 6)


def _add_ringed_tail(canvas: Canvas, points: Sequence, width: float) -> None:
    """Of a red panda"""
    points = smooth_curve(points, 9)
    for grow in (canvas.border, 0):
        for index, (x, y) in enumerate(points):
            t = index / (len(points) - 1)
            size = width * (0.62 + 0.5 * math.sin(math.pi * min(0.2 + 0.7 * t, 1)))
            color = (244, 158, 92) if int(t * 7) % 2 else RED
            if t > 0.9:
                color = CHOCOLATE
            if grow:
                color = canvas.outline
            canvas.ellipse(x, y, size + 2 * grow, size + 2 * grow, color, 0, False)


def create_player(pose: str, swing: int = 0, garland: int = 0) -> pygame.Surface:
    """A red panda seen from behind on its raft, with a toucan. swing: -1, 0 or 1"""
    canvas = create_soft_canvas(*RAFT_SIZE, WHITE, outline=OUTLINE, border=4)
    water = RAFT_WATER
    _add_logs(canvas, water - 24)
    low = 40 if pose == DUCK else 0
    _add_toucan(canvas, 84, water - 104 + 0.4 * low, pose == UP)
    bottom = water - 62
    body = bottom - 48 + 0.6 * low
    arms = {
        SIT: [
            ((-36, body - 14), (-66, body + 8), (-88, body + 26)),
            ((36, body - 14), (62, body + 10), (84, body + 30)),
        ],
        UP: [
            ((-34, body - 18), (-62, body - 62), (-70, body - 106)),
            ((34, body - 18), (62, body - 62), (70, body - 106)),
        ],
        DUCK: [
            ((-34, body - 8), (-62, body - 22), (-40, body - 52)),
            ((34, body - 8), (62, body - 22), (40, body - 52)),
        ],
    }
    if pose == PADDLE:
        side = swing or 1
        hands = (side * 30, body + 4), (side * 92, body + 20)
        top = (side * 8, body - 44)
        end = (side * 126, body + 66)
        stroke(canvas, [top, end], (246, 206, 140), 9)
        canvas.ellipse(end[0], end[1] + 8, 32, 56, (250, 120, 90), -side * 24)
        for start, hand in zip(((-34, body - 14), (34, body - 14)), sorted(hands)):
            stroke(canvas, [start, hand], CHOCOLATE, 19)
    for arm in arms.get(pose, ()):
        stroke(canvas, arm, CHOCOLATE, 19)
    canvas.ellipse(0, body, 92, 104 - 0.5 * low, RED)
    canvas.ellipse(-16, body - 10, 40, 62 - 0.4 * low, (236, 124, 72), 0, False)
    lean = 12 * swing if pose != PADDLE else 8
    head = body - 74 + 0.35 * low
    for side in (-1, 1):  # Ears
        canvas.polygon(
            [(side * 18, head - 24), (side * 54, head - 54), (side * 50, head - 2)],
            CREAM,
        )
        canvas.polygon(
            [(side * 24, head - 24), (side * 46, head - 42), (side * 44, head - 8)],
            RED,
            False,
        )
    canvas.ellipse(0, head, 104, 84, RED)
    for side in (-1, 1):  # Cheeks
        canvas.ellipse(side * 45, head + 14, 20, 32, CREAM, side * 12, False)
    canvas.ellipse(-16, head - 8, 46, 30, (238, 130, 78), 0, False)
    _add_leaf_hat(canvas, 0, head - 30, 0.95)
    tail = [
        (0, bottom - 4),
        (-22 - lean, bottom + 12),
        (-52 - lean, bottom + 40),
        (-74 - 2 * lean, bottom + 88),
    ]
    _add_ringed_tail(canvas, tail, 32)
    for index in range(garland):  # Caught flowers
        x = (index - 4) * 30 if index < 9 else 0
        y = water - 46 + 6 * math.cos(index * 2.4)
        color = ((255, 104, 146), (255, 196, 84), (255, 255, 255))[index % 3]
        for k in range(5):
            a = 2 * math.pi * k / 5 + index
            canvas.ellipse(
                x + 7 * math.cos(a), y + 7 * math.sin(a), 12, 12, color, 0, False
            )
        canvas.ellipse(x, y, 8, 8, (255, 224, 100), outlined=False)
    return canvas.get()


def _face(canvas, x, y, gap, size, happy=False) -> None:
    for side in (-1, 1):
        if happy:
            points = [(-0.6, 0.2), (0, -0.5), (0.6, 0.2)]
            points = [(x + side * gap + a * size, y + b * size) for a, b in points]
            for a, b in zip(points, points[1:]):
                canvas.line(a, b, OUTLINE, 5)
        else:
            canvas.ellipse(x + side * gap, y, size, size * 1.25, OUTLINE, 0, False)
            canvas.ellipse(
                x + side * gap - 2,
                y - size * 0.3,
                size * 0.4,
                size * 0.4,
                WHITE,
                0,
                False,
            )


def _smile(canvas, x, y, width, opened: bool) -> None:
    if opened:
        points = [
            (x + width * math.cos(a), y + 1.1 * width * math.sin(a))
            for a in np.linspace(0, math.pi, 12)
        ]
        canvas.polygon(points, (150, 50, 70), outlined=False)
        canvas.ellipse(
            x, y + 0.7 * width, width, 0.55 * width, (255, 120, 130), 0, False
        )
        return
    points = smooth_curve([(x - width, y), (x, y + 0.5 * width), (x + width, y)], 6)
    for a, b in zip(points, points[1:]):
        canvas.line(a, b, OUTLINE, 4)


def create_player_front(up: bool) -> pygame.Surface:
    """On the podium"""
    canvas = create_soft_canvas(300, 340, WHITE, outline=OUTLINE, border=4)
    _add_ringed_tail(canvas, [(20, 110), (70, 116), (106, 84), (104, 30)], 34)
    for side in (-1, 1):
        stroke(canvas, [(side * 24, 108), (side * 28, 134)], CHOCOLATE, 28)
        hand = (side * 84, -56) if up else (side * 82, 62)
        elbow = (side * 68, -8) if up else (side * 66, 32)
        stroke(canvas, [(side * 36, 26), elbow, hand], CHOCOLATE, 22)
    canvas.ellipse(0, 62, 104, 120, RED)
    canvas.ellipse(0, 72, 62, 84, CHOCOLATE, outlined=False)
    for side in (-1, 1):
        canvas.polygon([(side * 24, -72), (side * 74, -108), (side * 68, -36)], CREAM)
        canvas.polygon(
            [(side * 34, -72), (side * 62, -94), (side * 60, -48)], RED, False
        )
    canvas.ellipse(0, -36, 142, 114, RED)
    for side in (-1, 1):
        canvas.ellipse(side * 48, -20, 38, 44, CREAM, side * 20, False)
        canvas.ellipse(side * 27, -62, 26, 15, CREAM, -side * 14, False)
        canvas.line((side * 30, -30), (side * 42, 0), (170, 66, 44), 10)
        canvas.ellipse(side * 50, -6, 20, 13, CHEEK, 0, False)
    canvas.ellipse(0, -14, 56, 42, CREAM, outlined=False)
    _face(canvas, 0, -36, 28, 17, up)
    canvas.ellipse(0, -24, 20, 14, CHOCOLATE, outlined=False)
    _smile(canvas, 0, -12, 14, up)
    _add_leaf_hat(canvas, 0, -84, 1.1)
    return canvas.get()


def _draw_capybara(canvas: Canvas, water: float, up: bool) -> None:
    """Perfectly calm in a wooden tub, with a mandarin on the head"""
    fur, light = (184, 126, 84), (214, 160, 112)
    y = water - 84
    if up:
        for side in (-1, 1):
            stroke(canvas, [(side * 42, y - 8), (side * 74, y - 44)], fur, 24)
    canvas.ellipse(0, y, 124, 120, fur)
    head = y - 74
    for side in (-1, 1):
        canvas.ellipse(side * 44, head - 38, 26, 28, fur)
        canvas.ellipse(side * 44, head - 36, 12, 14, (130, 82, 66), outlined=False)
    canvas.box(0, head, 116, 96, fur, 42)
    canvas.box(0, head + 20, 84, 56, light, 26, False)
    _face(canvas, 0, head - 12, 38, 13, True)
    for side in (-1, 1):
        canvas.ellipse(side * 13, head + 8, 10, 13, CHOCOLATE, side * 20, False)
        canvas.ellipse(side * 44, head + 12, 20, 13, CHEEK, outlined=False)
    _smile(canvas, 0, head + 27, 13, up)
    canvas.ellipse(0, head - 62, 38, 34, (255, 160, 50))
    canvas.ellipse(-7, head - 69, 11, 8, (255, 214, 130), outlined=False)
    canvas.ellipse(9, head - 80, 20, 10, (110, 190, 90), -24, False)
    tub = [(-112, water - 74), (112, water - 74), (92, water), (-92, water)]
    canvas.polygon(tub, (206, 140, 92))
    for x in range(-3, 4):
        canvas.line((x * 30, water - 70), (x * 25, water - 4), (168, 106, 74), 4)
    canvas.box(0, water - 76, 236, 16, (236, 180, 120), 8)
    canvas.line((-106, water - 42), (106, water - 42), (250, 206, 84), 10)
    canvas.line((-98, water - 14), (98, water - 14), (250, 206, 84), 10)


def _draw_ducks(canvas: Canvas, water: float, up: bool) -> None:
    """Three ducklings on a banana leaf"""
    leaf = [
        (-142, water - 46),
        (-92, water - 10),
        (0, water + 2),
        (92, water - 10),
        (142, water - 46),
        (72, water - 36),
        (0, water - 32),
        (-72, water - 36),
    ]
    places = ((-64, 0.84, 4), (64, 0.84, 4), (0, 1.1, 0))
    for index, (x, scale, shift) in enumerate(places):
        y = water - 66 * scale + shift
        color = (255, 218, 70)
        for side in (-1, 1):
            lift = -42 if up else 8
            points = [
                (x + side * 28 * scale, y - 10),
                (x + side * 62 * scale, y + lift * scale),
                (x + side * 28 * scale, y + 20),
            ]
            canvas.polygon(points, (255, 196, 50))
        canvas.ellipse(x, y, 74 * scale, 72 * scale, color)
        canvas.ellipse(x, y + 8, 44 * scale, 44 * scale, (255, 238, 150), 0, False)
        top = y - 52 * scale
        for a in (-20, 0, 20):
            canvas.line(
                (x, top - 24 * scale), (x + a * 0.6, top - 44 * scale), OUTLINE, 5
            )
        canvas.ellipse(x, top, 64 * scale, 60 * scale, color)
        _face(canvas, x, top - 4, 16 * scale, 10 * scale)
        beak = 30 * scale, (22 if up else 15) * scale
        canvas.ellipse(x, top + 13 * scale, *beak, (255, 130, 50))
        for side in (-1, 1):
            canvas.ellipse(x + side * 23 * scale, top + 10, 11, 8, CHEEK, 0, False)
        if index == 2:  # Captain
            canvas.box(x, top - 30 * scale, 52, 17, WHITE, 6)
            canvas.box(x, top - 42 * scale, 34, 16, (70, 120, 220), 5)
    canvas.polygon(smooth_curve(leaf, 5, True), (110, 196, 92))
    canvas.line((-120, water - 32), (120, water - 32), (196, 238, 140), 5)


def _draw_sloth(canvas: Canvas, water: float, up: bool) -> None:
    """Enjoys everything very slowly, in a striped swim ring"""
    fur, face = (160, 134, 116), (244, 224, 196)
    y = water - 78
    for side in (-1, 1):
        points = [(side * 42, y - 6), (side * 92, y + 20), (side * 112, y + 6)]
        if up:
            points = [(side * 38, y - 10), (side * 84, y - 66), (side * 78, y - 124)]
        stroke(canvas, points, fur, 25)
        x, top = points[-1]
        for k in (-1, 0, 1):
            canvas.line((x + 7 * k, top), (x + 8 * k, top - 20), (250, 240, 220), 6)
    canvas.ellipse(0, y, 110, 120, fur)
    head = y - 68
    canvas.ellipse(0, head, 116, 100, fur)
    canvas.ellipse(0, head + 5, 92, 72, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 27, head + 4, 40, 23, (112, 86, 80), side * 24, False)
        canvas.ellipse(side * 38, head + 24, 18, 12, CHEEK, outlined=False)
    _face(canvas, 0, head + 1, 23, 12, not up)
    canvas.ellipse(0, head + 13, 22, 15, CHOCOLATE, outlined=False)
    _smile(canvas, 0, head + 23, 15, up)
    for a, b in ((-14, -54), (4, -60), (18, -52)):
        canvas.line((0, head - 42), (a, head + b), fur, 9)
    for outlined in (True, False):
        canvas.ellipse(0, water - 32, 236, 70, WHITE, outlined=outlined)
    for k in range(6):
        a = -2.9 + 0.53 * k * 1.06
        x, row = 96 * math.cos(a), water - 32 - 22 * math.sin(a)
        canvas.ellipse(x, row, 34, 30, (250, 92, 110), 0, False)
    canvas.ellipse(0, water - 46, 128, 24, mix(fur, OUTLINE, 0.2), outlined=False)


def create_rival(kind: int, up: bool = False) -> pygame.Surface:
    """They look back at the player. Same size and same water line as the player"""
    canvas = create_soft_canvas(*RAFT_SIZE, WHITE, outline=OUTLINE, border=4)
    draw = (_draw_capybara, _draw_ducks, _draw_sloth)[kind]
    draw(canvas, RAFT_WATER, up)
    return canvas.get()


def create_wake(frame: int) -> pygame.Surface:
    """Foam around the raft"""
    rng = random.Random(frame)
    canvas = create_soft_canvas(330, 110, WHITE)
    for side in (-1, 1):
        for index in range(11):
            t = index / 10
            size = rng.uniform(20, 38) * (0.6 + 0.7 * t)
            x = side * (106 + 30 * t + rng.uniform(-5, 5))
            color = (255, 255, 255, 235) if index % 3 else (190, 240, 238, 220)
            canvas.ellipse(x, -38 + 80 * t, size, size * 0.72, color, 0, False)
    for index in range(13):
        x = -110 + 18 * index + rng.uniform(-6, 6)
        size = rng.uniform(18, 30)
        canvas.ellipse(
            x, 30 + rng.uniform(-6, 8), size, size * 0.6, (255, 255, 255, 220), 0, False
        )
    return canvas.get()


def create_lily(width: int) -> pygame.Surface:
    """Giant water lily: a podium"""
    canvas = create_soft_canvas(320, 120, (80, 170, 90), outline=(36, 84, 78), border=4)
    canvas.ellipse(0, 20, 300, 74, (54, 132, 84))
    canvas.ellipse(0, 4, 306, 78, (224, 110, 130), outlined=True)
    canvas.ellipse(0, 1, 292, 68, (128, 206, 104), outlined=False)
    for k in range(12):
        a = 2 * math.pi * k / 12
        canvas.line(
            (0, 1), (136 * math.cos(a), 1 + 29 * math.sin(a)), (176, 232, 136), 3
        )
    image = canvas.get()
    return pygame.transform.smoothscale_by(image, width / 320)


def create_pool(size: Tuple[int, int]) -> pygame.Surface:
    """Background of the podium: the last waterfall behind the lagoon"""
    width, height = size
    zoom = height / 1280
    panorama = create_panorama(1)
    part = panorama[: HORIZON + 40, 800:1180]
    line = round(0.56 * height)
    part = np.ascontiguousarray(part)
    part = cv2.resize(part, (width, line), interpolation=cv2.INTER_LINEAR)
    image = pygame.Surface(size).convert()
    image.blit(pygame.image.frombuffer(part.tobytes(), (width, line), "BGRA"), (0, 0))
    rng = random.Random(8)
    colors = ((188, 96, 104), (238, 150, 112), (255, 186, 134), (222, 128, 104))
    for side in (-1, 1):  # Cliffs, in layers
        for index in range(15):
            top = (0.13 + 0.03 * index + 0.008 * math.sin(3 * index)) * height
            edge = 0.17 + 0.02 * math.sin(1.3 * index + side) + 0.005 * index
            x = width * (0.5 + side * edge)
            rect = pygame.Rect(0, 0, 0.5 * width, line - top)
            rect.topleft = (x, top) if side > 0 else (x - rect.width, top)
            radius = round(16 * zoom)
            pygame.draw.rect(image, colors[0], rect, border_radius=radius)
            rect.inflate_ip(-10 * zoom, -8 * zoom)
            color = colors[1 + index % 3]
            pygame.draw.rect(image, color, rect, border_radius=radius)
        for index in range(7):  # Trees on the top
            tree = create_tree(WARM, index)
            tree = pygame.transform.smoothscale_by(tree, rng.uniform(0.3, 0.42) * zoom)
            x = width * (0.5 + side * (0.2 + 0.05 * index))
            image.blit(tree, tree.get_rect(midbottom=(x, 0.145 * height)))
    for row in range(line, height):
        t = (row - line) / (height - line)
        color = mix((255, 222, 170), (38, 168, 186), min(1.0, 2.6 * t))
        image.fill(mix(color, (20, 112, 156), 0.6 * t), (0, row, width, 1))
    for _ in range(150):
        t = rng.random() ** 1.4
        x, y = rng.uniform(0, width), line + 6 + t * (height - line)
        length = (18 + 70 * t) * zoom
        color = rng.choice(((255, 240, 200), (140, 232, 222), (90, 206, 212)))
        pygame.draw.ellipse(image, color, (x, y, length, (2 + 5 * t) * zoom))
    for side in (-1, 1):
        for index in range(3):
            tree = create_palm(WARM, index + (side > 0) * 3)
            tree = pygame.transform.smoothscale_by(tree, (0.66 + 0.24 * index) * zoom)
            x = width / 2 + side * (0.38 + 0.09 * index) * width
            image.blit(
                tree, tree.get_rect(midbottom=(x, line + (16 + 22 * index) * zoom))
            )
            bush = create_plant(WARM, (255, 104, 146), index)
            bush = pygame.transform.smoothscale_by(bush, (0.7 + 0.2 * index) * zoom)
            x -= side * 46 * zoom
            image.blit(
                bush, bush.get_rect(midbottom=(x, line + (28 + 30 * index) * zoom))
            )
    return image


def create_islet(seed: int = 0) -> pygame.Surface:
    """Sand, palms and flowers in the lagoon"""
    canvas = create_soft_canvas(420, 130, (255, 232, 184))
    canvas.ellipse(0, 22, 400, 70, (150, 240, 226), outlined=False)
    canvas.ellipse(0, 14, 350, 62, (255, 224, 166), outlined=False)
    canvas.ellipse(-10, 4, 290, 42, (255, 240, 200), outlined=False)
    base = canvas.get()
    image = pygame.Surface((420, 420), pygame.SRCALPHA)
    image.fill((*WARM[1], 0))
    image.blit(base, (0, 290))
    for x, scale in ((150, 0.72), (270, 0.9)):
        palm = pygame.transform.smoothscale_by(create_palm(WARM, seed + x), scale)
        image.blit(palm, palm.get_rect(midbottom=(x, 362)))
    for x, scale in ((90, 0.5), (215, 0.62), (335, 0.5)):
        plant = create_plant(WARM, (255, 110, 150), seed + x)
        plant = pygame.transform.smoothscale_by(plant, scale)
        image.blit(plant, plant.get_rect(midbottom=(x, 372)))
    return image


def create_lotus() -> pygame.Surface:
    """Water lily leaf with an open flower"""
    image = pygame.Surface((300, 190), pygame.SRCALPHA)
    image.fill((128, 206, 104, 0))
    lily = create_lily(290)
    image.blit(lily, lily.get_rect(midbottom=(150, 190)))
    canvas = create_soft_canvas(170, 130, (255, 190, 214))
    for color, lift, size in (((255, 150, 190), 0, 1.0), ((255, 214, 230), 8, 0.72)):
        for angle in (-62, 62, -32, 32, 0):
            up = 46 * size * pygame.Vector2(0, -1).rotate(angle)
            oval = 34 * size, 92 * size
            canvas.ellipse(up.x, 34 + lift + up.y, *oval, color, -angle, False)
    canvas.ellipse(0, 34, 30, 22, (255, 220, 100), outlined=False)
    flower = canvas.get()
    image.blit(flower, flower.get_rect(midbottom=(150, 150)))
    return image


def create_sprites() -> Dict[str, pygame.Surface]:
    """Everything standing along the slide"""
    sprites: Dict[str, pygame.Surface] = {}
    flowers: List[Color] = [(255, 110, 150), (255, 190, 80)]
    for name, greens in (("", GREENS), ("warm_", WARM)):
        sprites[name + "palm"] = create_palm(greens, 1)
        sprites[name + "tree"] = create_tree(greens, 2)
        sprites[name + "tree2"] = create_tree(greens, 5)
        sprites[name + "plant"] = create_plant(greens, flowers[0], 3)
        sprites[name + "plant2"] = create_plant(greens, flowers[1], 4)
    sprites["islet"] = create_islet(1)
    sprites["lotus"] = create_lotus()
    sprites["crystal"] = create_crystals((110, 236, 255), 1)
    sprites["crystal2"] = create_crystals((240, 130, 250), 2)
    sprites["mushroom"] = create_mushroom((100, 240, 210))
    return sprites

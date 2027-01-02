"""A little island like a toy, in the four seasons, and what lives on it.

Coordinates of the screen: 720x1280. The ground is an ellipse seen from above.
"""

import math
import random
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pygame

from quatro.games.weather_world import (
    AUTUMN,
    RAIN,
    RAINBOW,
    SNOW,
    SPRING,
    SUMMER,
    SUN,
    WIND,
    WINTER,
)
from quatro.graphics.animation.cat_sprites import create_smoothing
from quatro.graphics.animation.snow_sprites import blur, create_light, finish, scaled
from quatro.graphics.animation.unicorn_sprites import mix
from quatro.graphics.canvas import vertical_gradient

Vector = pygame.Vector2
Color = Sequence[int]

SMOOTH = 3
WIDTH, HEIGHT = 720, 1280
CENTER_X, CENTER_Y = 360, 800
RADIUS_X, RADIUS_Y = 334, 176
HORIZON = 540
GROUND_TOP, GROUND_BOTTOM = 556, 1064  # Of the image of the island
HILL_X, HILL_BASE, HILL_HEIGHT, HILL_WIDTH = 236, 716, 138, 104
WHITE = (255, 255, 255)
SHADOW = (40, 60, 110)
NUM_BENDS = 7  # Of the trees, from the left to the right
RAINBOW_COLORS = (
    (255, 92, 104),
    (255, 160, 70),
    (255, 226, 84),
    (110, 220, 120),
    (84, 190, 255),
    (110, 120, 250),
    (196, 120, 250),
)
SKIES = {  # Colors of the sky, then of the sea
    "calm": (
        ((120, 184, 240), (176, 218, 248), (232, 242, 250)),
        ((120, 196, 224), (50, 126, 190)),
    ),
    SUN: (
        ((58, 156, 246), (126, 206, 255), (255, 240, 206)),
        ((110, 220, 232), (28, 136, 206)),
    ),
    RAIN: (
        ((104, 118, 176), (146, 160, 206), (206, 212, 234)),
        ((120, 168, 204), (54, 98, 158)),
    ),
    WIND: (
        ((84, 168, 214), (152, 212, 226), (255, 226, 196)),
        ((116, 204, 212), (36, 118, 172)),
    ),
    SNOW: (
        ((136, 158, 214), (190, 206, 240), (246, 240, 252)),
        ((160, 200, 232), (74, 126, 188)),
    ),
    RAINBOW: (
        ((84, 128, 236), (168, 176, 255), (255, 214, 236)),
        ((140, 206, 244), (62, 122, 208)),
    ),
}
GRASS = {  # Light, dark, details
    SPRING: ((168, 226, 112), (108, 190, 92)),
    SUMMER: ((142, 208, 84), (72, 164, 76)),
    AUTUMN: ((236, 196, 98), (206, 140, 66)),
    WINTER: ((250, 253, 255), (198, 218, 246)),
}
LEAVES = {  # Round trees
    SPRING: (255, 168, 204),
    SUMMER: (84, 182, 92),
    AUTUMN: (244, 128, 56),
    WINTER: (232, 242, 255),
}


class Toy:
    """Drawing without outlines. x = 0 in the middle, y = 0 on the ground, going down"""

    def __init__(self, width: float, height: float, below: float = 8):
        size = round(width * SMOOTH), round(height * SMOOTH)
        self.image = pygame.Surface(size, pygame.SRCALPHA)
        self.origin = Vector(width / 2, height - below)

    def put(self, point) -> Vector:
        return (Vector(point) + self.origin) * SMOOTH

    def polygon(self, points, color) -> None:
        pygame.draw.polygon(self.image, color, [self.put(point) for point in points])

    def blob(self, points, color) -> None:
        around = [*points[-2:], *points, *points[:2]]
        path = create_smoothing(len(around), 8) @ [tuple(point) for point in around]
        self.polygon(path[16:-16].tolist(), color)

    def oval(self, x, y, width, height, color) -> None:
        corner = self.put((x - width / 2, y - height / 2))
        pygame.draw.ellipse(
            self.image, color, (*corner, width * SMOOTH, height * SMOOTH)
        )

    def box(self, x, y, width, height, color, radius=0.0) -> None:
        """x, y: middle of the bottom"""
        rect = (*self.put((x - width / 2, y - height)), width * SMOOTH, height * SMOOTH)
        pygame.draw.rect(self.image, color, rect, border_radius=round(radius * SMOOTH))

    def line(self, points, color, width: float) -> None:
        points = [self.put(point) for point in points]
        for start, end in zip(points, points[1:]):
            across = end - start
            if across.length() > 0.1:
                across = across.normalize().rotate(90) * width * SMOOTH / 2
                corners = start + across, end + across, end - across, start - across
                pygame.draw.polygon(self.image, color, corners)
        for point in points:
            pygame.draw.circle(self.image, color, point, width * SMOOTH / 2)

    def shadow(self, width: float, height: float, x: float = 0.0) -> None:
        self.oval(x, 0, width, height, (*SHADOW, 60))

    def get(self, zoom: float) -> pygame.Surface:
        return finish(self.image, zoom / SMOOTH)


# ------------------------------------------------------------------ scenery


def create_backdrop(mood: str, zoom: float) -> pygame.Surface:
    """Sky and sea"""
    sky, sea = SKIES[mood]
    size = WIDTH, HEIGHT
    image = pygame.Surface(size)
    image.blit(vertical_gradient(WIDTH, HORIZON, sky), (0, 0))
    image.blit(vertical_gradient(WIDTH, HEIGHT - HORIZON, sea), (0, HORIZON))
    rng = random.Random(2)
    layer = pygame.Surface(size, pygame.SRCALPHA)
    far = mix(sky[2], sea[1], 0.4)
    for x, width, height in ((70, 200, 30), (170, 150, 18), (640, 240, 38)):  # Islands
        area = (x - width / 2, HORIZON - height, width, 2 * height)
        pygame.draw.ellipse(layer, (*far, 150), area)
    layer.fill((0, 0, 0, 0), (0, HORIZON, *size))
    for _ in range(90):  # Waves, longer when they are closer
        depth = rng.random() ** 0.7
        y = HORIZON + 8 + depth * (HEIGHT - HORIZON - 20)
        length = 14 + 70 * depth
        x = rng.uniform(-30, WIDTH)
        color = (*mix(sea[0], WHITE, 0.55), round(50 + 70 * depth))
        area = (x, y, length, 1.5 + 3 * depth)
        pygame.draw.ellipse(layer, color, area)
    shallow = pygame.Surface(size, pygame.SRCALPHA)
    for grow, alpha in ((70, 60), (44, 80), (20, 110)):
        area = pygame.Rect(0, 0, 2 * (RADIUS_X + grow), 2 * (RADIUS_Y + 0.6 * grow))
        area.center = CENTER_X, CENTER_Y + 44
        pygame.draw.ellipse(shallow, (*mix(sea[0], (190, 255, 240), 0.5), alpha), area)
    image.blit(blur(shallow, 9), (0, 0))
    image.blit(layer, (0, 0))
    return scaled(image, (WIDTH * zoom, HEIGHT * zoom)).convert()


def _noise(rng, shape, size: int) -> np.ndarray:
    """Smooth, between 0 and 1"""
    small = rng.random((shape[0] // size + 3, shape[1] // size + 3))
    gray = np.repeat((255 * small)[..., None], 3, axis=2).astype(np.uint8)
    image = pygame.transform.smoothscale(pygame.surfarray.make_surface(gray), shape)
    return pygame.surfarray.array3d(image)[..., 0] / 255.0


def _rim(angle):
    """Shape of the coast"""
    return 0.955 + 0.03 * np.sin(3 * angle + 1) + 0.022 * np.sin(5 * angle + 0.4)


def _hill(x):
    return HILL_BASE - HILL_HEIGHT * np.exp(-(((x - HILL_X) / HILL_WIDTH) ** 2))


def get_hill_height(x: float) -> float:
    """y of the ridge on the screen"""
    return float(_hill(x))


def create_ground(season: int, zoom: float) -> pygame.Surface:
    """The island alone, from GROUND_TOP to GROUND_BOTTOM"""
    rng = np.random.default_rng(3)
    shape = WIDTH, GROUND_BOTTOM - GROUND_TOP
    x, y = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), indexing="ij")
    y = y + GROUND_TOP
    gx, gy = (x - CENTER_X) / RADIUS_X, (y - CENTER_Y) / RADIUS_Y
    angle, radius = np.arctan2(gy, gx), np.hypot(gx, gy)
    inside = np.clip((_rim(angle) - radius) * 190, 0, 1)
    light, dark = (np.array(color, dtype=float) for color in GRASS[season])
    coarse, fine = _noise(rng, shape, 60), _noise(rng, shape, 9)
    shade = np.clip(0.32 + 0.9 * (coarse - 0.5) + 0.3 * (fine - 0.5) + 0.3 * gy, 0, 1)
    color = light + (dark - light) * shade[..., None]
    # Sand on the coast
    sand = np.array(
        (255, 232, 176) if season != WINTER else (226, 232, 246), dtype=float
    )
    beach = np.clip((radius - _rim(angle) + 0.075) * 40, 0, 1)[..., None]
    color = color + (sand - color) * beach
    # Hill, lit from the left
    above = y - _hill(x)
    height = HILL_BASE + 24 - _hill(x)
    part = np.clip(above / np.maximum(height, 1), 0, 1)
    slope = np.clip(0.5 + (x - HILL_X) / 260, 0, 1)
    tint = (
        light
        + (dark - light) * np.clip(slope * 0.9 + 0.25 * (fine - 0.5), 0, 1)[..., None]
    )
    tint = tint + (255 - tint) * (0.35 * np.clip(1 - above / 26, 0, 1))[..., None]
    near = np.exp(-(((x - HILL_X) / (1.5 * HILL_WIDTH)) ** 4))
    weight = np.clip(above, 0, 1) * (1 - part**2) * near * (part < 1)
    hill_alpha = np.clip(above + 0.5, 0, 1) * (np.abs(x - HILL_X) < 1.9 * HILL_WIDTH)
    hill_alpha = (
        hill_alpha * (y < HILL_BASE) * (inside < 1) * (_hill(x) < HILL_BASE - 8)
    )
    color = color + (tint - color) * np.maximum(weight, hill_alpha)[..., None]
    alpha = np.maximum(inside, hill_alpha)
    # Cliff below the front
    ys = np.where(inside > 0.5, y, 0).max(axis=1)
    depth = y - ys[:, None]
    tall = 40 * np.sqrt(np.clip(1 - ((x - CENTER_X) / (RADIUS_X * 0.99)) ** 2, 0, 1))
    tall = tall + 7 * np.sin(x / 17) + 5 * np.sin(x / 7.3)
    cliff = (depth > 0) & (depth < tall) & (ys[:, None] > 0) & (gy > 0)
    bands = 0.5 + 0.5 * np.sin(depth / 5 + np.sin(x / 40) * 2)
    rock = np.array((206, 150, 112), dtype=float) * (0.8 + 0.2 * bands)[..., None]
    rock = rock * (1 - 0.35 * np.clip(depth / 46, 0, 1))[..., None]
    color = np.where(cliff[..., None], rock, color)
    alpha = np.where(cliff, 1.0, alpha)
    foam = (
        (depth >= tall) & (depth < tall + 5) & (gy > 0) & (tall > 6) & (ys[:, None] > 0)
    )
    color = np.where(foam[..., None], 255.0, color)
    alpha = np.where(foam, 0.75, alpha)
    image = pygame.Surface(shape, pygame.SRCALPHA)
    pygame.surfarray.blit_array(image, np.clip(color, 0, 255).astype(np.uint8))
    pygame.surfarray.pixels_alpha(image)[:] = (255 * alpha).astype(np.uint8)
    _draw_ground_details(image, season)
    image = scaled(image, (shape[0] * zoom, shape[1] * zoom)).convert_alpha()
    return image


def _draw_ground_details(image, season: int) -> None:
    rng = random.Random(8)
    top = GROUND_TOP
    layer = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    path = [(560, 840), (470, 800), (380, 806), (300, 770), (262, 700), (250, 640)]
    points = create_smoothing(len(path), 14) @ path
    color = (246, 222, 166) if season != WINTER else (222, 232, 250)
    for index, (x, y) in enumerate(points.tolist()):
        size = 15 - 9 * index / len(points)
        pygame.draw.ellipse(
            layer, color, (x - 1.4 * size, y - top - size / 2, 2.8 * size, size)
        )
    image.blit(blur(layer, 2.5), (0, 0))
    light, dark = GRASS[season]
    details = {
        SPRING: ((255, 255, 255), (255, 236, 120), (255, 170, 210)),
        SUMMER: (mix(dark, (20, 90, 40), 0.35), mix(light, WHITE, 0.3)),
        AUTUMN: ((226, 96, 48), (250, 176, 60), (184, 92, 50)),
        WINTER: (WHITE, (220, 234, 255)),
    }[season]
    for _ in range(330):
        angle, radius = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * 0.86
        x = CENTER_X + RADIUS_X * radius * math.cos(angle)
        y = CENTER_Y + RADIUS_Y * radius * math.sin(angle) - top
        tint = rng.choice(details)
        if season == SUMMER:
            for dx in (-2, 0, 2):
                pygame.draw.aaline(image, tint, (x + dx, y), (x + 2 * dx, y - 6))
        else:
            size = rng.uniform(1.6, 3.4)
            pygame.draw.ellipse(
                image, tint, (x - size, y - size * 0.6, 2 * size, 1.2 * size)
            )


def create_sun(radius: float) -> pygame.Surface:
    size = round(5.6 * radius)
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    for grow, alpha in ((2.6, 26), (2.0, 34), (1.5, 60)):
        pygame.draw.circle(
            image, (255, 236, 150, alpha), (size / 2, size / 2), grow * radius
        )
    image = blur(image, 0.3 * radius)
    disk = pygame.Surface((3 * size, 3 * size), pygame.SRCALPHA)
    middle = Vector(1.5 * size, 1.5 * size)
    for k in range(16):
        ray = Vector(radius * 3 * (1.75 if k % 2 else 1.5), 0).rotate(22.5 * k)
        side = ray.normalize().rotate(90) * radius * 0.3
        base = ray.normalize() * radius * 3 * 1.14
        pygame.draw.polygon(
            disk,
            (255, 226, 110),
            [middle + base + 1.6 * side, middle + ray, middle + base - 1.6 * side],
        )
    pygame.draw.circle(disk, (255, 206, 66), middle, 3 * radius)
    pygame.draw.circle(
        disk, (255, 224, 104), middle - Vector(0.2, 0.2) * radius, 2.6 * radius
    )
    pygame.draw.circle(
        disk, (255, 240, 164), middle - Vector(0.6, 0.6) * radius, 1.7 * radius
    )
    image.blit(scaled(disk, (size, size)), (0, 0))
    return finish(image)


def create_cloud(seed: int, width: float, colors, zoom: float) -> pygame.Surface:
    """colors: top, bottom"""
    rng = random.Random(seed)
    height = 0.62 * width
    size = round(width * 2), round(height * 2)
    mask = pygame.Surface(size, pygame.SRCALPHA)
    mask.fill((255, 255, 255, 0))
    base = 0.82 * size[1]
    for k in range(9):
        ratio = k / 8
        radius = (0.12 + 0.17 * math.sin(math.pi * ratio) ** 0.8) * size[0]
        radius *= rng.uniform(0.78, 1.05)
        x = size[0] * (0.14 + 0.72 * ratio)
        pygame.draw.circle(mask, WHITE, (x, base - 0.72 * radius), 0.86 * radius)
    mask.fill((255, 255, 255, 0), (0, base, *size))
    image = vertical_gradient(*size, colors).convert_alpha()
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    image = blur(image, 3)
    return finish(image, zoom / 2)


def create_rainbow(radius: float, thickness: float, zoom: float, reverse=False):
    """Half circle, the middle of its base is at the bottom"""
    size = round(2 * radius * zoom), round(radius * zoom)
    image = pygame.Surface((2 * size[0], 2 * size[1]), pygame.SRCALPHA)
    colors = RAINBOW_COLORS[::-1] if reverse else RAINBOW_COLORS
    center = size[0], 2 * size[1]
    for index, color in enumerate((*colors, None)):
        ring = (radius - 6 - thickness * index / len(colors)) * 2 * zoom
        tint = (0, 0, 0, 0) if color is None else (*mix(color, WHITE, 0.12), 205)
        pygame.draw.circle(image, tint, center, ring)
    return blur(scaled(image, size), 1.6 * zoom).convert_alpha()


# ------------------------------------------------------------- on the ground


def _shear(image: pygame.Surface, bend: float) -> pygame.Surface:
    """The foot does not move. bend: move of the top, in pixels"""
    width, height = image.get_size()
    result = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        ratio = 1 - y / height
        result.blit(image, (round(bend * ratio * ratio), y), (0, y, width, 1))
    return result


def _round_tree(season: int, fruits: bool) -> Toy:
    toy = Toy(120, 128)
    toy.shadow(64, 16, 6)
    trunk = (150, 100, 76)
    toy.polygon([(-6, 0), (-3, -44), (4, -44), (7, 0)], trunk)
    color = LEAVES[season]
    if fruits and season == SPRING:
        color = (255, 240, 248)
    if season == WINTER:
        for x, y in (
            (-26, -76),
            (-12, -96),
            (8, -100),
            (27, -78),
            (-34, -58),
            (32, -56),
        ):
            toy.line([(0, -36), (x * 0.45, y * 0.72), (x, y)], trunk, 4)
            toy.line([(x * 0.45, y * 0.72 - 2), (x, y - 2.6)], WHITE, 3)
            toy.oval(x, y - 2, 11, 8, WHITE)
        return toy
    dark = mix(color, (60, 50, 110), 0.25)
    for x, y, size in ((-20, -54, 42), (20, -52, 42), (0, -50, 46)):
        toy.oval(x, y, size, size * 0.86, dark)
    for x, y, size in ((-16, -68, 48), (17, -66, 46), (0, -84, 50)):
        toy.oval(x, y, size, size * 0.9, color)
    light = mix(color, WHITE, 0.35)
    for x, y, size in ((-20, -76, 22), (-4, -96, 24), (10, -72, 15)):
        toy.oval(x, y, size, size * 0.7, light)
    rng = random.Random(4)
    dots = {SPRING: WHITE, SUMMER: (255, 92, 84), AUTUMN: (255, 216, 90)}[season]
    if fruits or season != SUMMER:
        for _ in range(13):
            turn, far = rng.uniform(0, 360), rng.uniform(6, 31)
            out = Vector(far, 0).rotate(turn)
            size = 8 if fruits and season != SPRING else 5
            toy.oval(out.x, -72 + out.y * 0.8, size, size, dots)
    return toy


def _fir(season: int) -> Toy:
    toy = Toy(110, 140)
    toy.shadow(54, 14, 6)
    toy.box(0, 0, 10, 22, (140, 94, 74))
    color = {SPRING: (76, 176, 126), SUMMER: (50, 148, 108), AUTUMN: (80, 146, 96)}
    color = color.get(season, (92, 158, 158))
    for y, half, height in ((-16, 34, 50), (-42, 28, 46), (-68, 20, 46)):
        shape = [(-half, y), (0, y + 7), (half, y), (0, y - height)]
        toy.polygon(shape, color)
        toy.polygon([(0, y + 7), (half, y), (0, y - height)], mix(color, SHADOW, 0.25))
        if season == WINTER:
            k = 0.62
            lower = y - height * (1 - k)
            toy.blob(
                [
                    (-half * k, lower),
                    (-half * 0.3, lower - 2),
                    (0, lower + 6),
                    (half * 0.3, lower - 2),
                    (half * k, lower),
                    (0, y - height - 2),
                ],
                WHITE,
            )
    return toy


def create_trees(zoom: float) -> Dict[tuple, List[pygame.Surface]]:
    """(kind, season): images from bent to the left to bent to the right"""
    result = {}
    for season in (SPRING, SUMMER, AUTUMN, WINTER):
        drawings = {
            "round": _round_tree(season, False),
            "apple": _round_tree(season, True),
            "fir": _fir(season),
        }
        for kind, toy in drawings.items():
            image = scaled(toy.image, [s * zoom / SMOOTH for s in toy.image.get_size()])
            images = []
            for k in range(NUM_BENDS):
                bend = (2 * k / (NUM_BENDS - 1) - 1) * (30 if kind != "fir" else 22)
                images.append(finish(_shear(image, bend * zoom)))
            result[kind, season] = images
    return result


def create_house(wall: Color, roof: Color, snowy: bool, zoom: float) -> pygame.Surface:
    toy = Toy(104, 100)
    toy.shadow(96, 18, 2)
    side = mix(wall, SHADOW, 0.28)
    toy.polygon([(-34, -2), (14, 2), (14, -38), (-34, -42)], wall)
    toy.polygon([(14, 2), (38, -6), (38, -44), (14, -38)], side)
    toy.polygon([(14, -38), (38, -44), (27, -70)], side)
    toy.polygon([(20, -62), (10, -62), (10, -84), (20, -84)], mix(roof, SHADOW, 0.4))
    color = (246, 250, 255) if snowy else roof
    toy.polygon([(-40, -38), (18, -34), (29, -72), (-26, -76)], color)
    toy.polygon(
        [(18, -34), (29, -72), (44, -42), (39, -38), (29, -62)],
        mix(color, SHADOW, 0.25),
    )
    if snowy:
        for x in range(-38, 18, 8):
            toy.oval(x, -38 + (x + 38) * 0.07, 10, 8, color)
        toy.oval(15, -85, 15, 7, WHITE)
    toy.box(-2, 0.5, 14, 25, mix(roof, (90, 50, 60), 0.5), 6)
    toy.box(-21, -14, 13, 14, (255, 236, 150), 2)
    toy.line([(-21, -14), (-21, -28)], wall, 1.6)
    toy.polygon([(23, -14), (32, -17), (32, -31), (23, -28)], (255, 226, 130))
    return toy.get(zoom)


def create_mill(snowy: bool, zoom: float) -> pygame.Surface:
    toy = Toy(90, 126)
    toy.shadow(62, 15)
    toy.polygon([(-25, 0), (-15, -76), (15, -76), (25, 0)], (255, 246, 228))
    toy.polygon([(6, 0), (4, -76), (15, -76), (25, 0)], (224, 208, 212))
    roof = (246, 250, 255) if snowy else (226, 92, 88)
    toy.blob([(-20, -74), (-14, -92), (0, -104), (14, -92), (20, -74), (0, -70)], roof)
    toy.box(0, 0, 15, 26, (150, 96, 80), 7)
    for y in (-38, -58):
        toy.oval(0, y, 9, 11, (120, 180, 230))
    return toy.get(zoom)


def create_sails(zoom: float, count: int = 16) -> List[pygame.Surface]:
    """A quarter of a turn"""
    frames = []
    for index in range(count):
        toy = Toy(150, 150, 75)
        for k in range(4):
            turn = 90 * (k + index / count)

            def at(x, y, turn=turn):
                return Vector(x, y).rotate(turn)

            toy.polygon([at(14, 2), at(68, 2), at(68, 18), at(14, 15)], (255, 238, 206))
            for x in (26, 40, 54):
                toy.line([at(x, 2), at(x, 17)], (216, 166, 128), 1.3)
            toy.line([at(0, 0), at(70, 0)], (156, 100, 78), 3.4)
        toy.oval(0, 0, 13, 13, (226, 92, 88))
        frames.append(toy.get(zoom))
    return frames


FIELD_STATES = ("dry", "sprout", "green", "gold", "snow")


def create_field(state: str, sway: float, zoom: float) -> pygame.Surface:
    toy = Toy(250, 150, 20)
    rng = random.Random(6)
    soil = {"dry": (222, 186, 140), "snow": (232, 240, 252)}.get(state, (150, 104, 82))
    corners = [(-112, -4), (78, 6), (112, -66), (-66, -78)]
    toy.polygon([(x, y + 5) for x, y in corners], mix(soil, SHADOW, 0.3))
    toy.polygon(corners, soil)
    if state == "dry":
        for _ in range(17):  # Cracks
            x, y = rng.uniform(-70, 70), rng.uniform(-66, -8)
            turn = rng.uniform(-16, 16)
            points = [
                (x - 15, y + turn * 0.3),
                (x - 3, y - 3),
                (x + 4, y + 4),
                (x + 15, y),
            ]
            toy.line(points, (176, 134, 104), 1.7)
    for row in range(7):
        ratio = row / 6
        left = Vector(-62, -72).lerp((-104, -8), ratio)
        right = Vector(104, -62).lerp((74, 2), ratio)
        if state in ("dry", "snow"):
            toy.line(
                [left, right], mix(soil, WHITE if state == "snow" else SHADOW, 0.14), 2
            )
            continue
        for k in range(23):
            point = left.lerp(right, (k + rng.uniform(0.2, 0.8)) / 23)
            lean = sway * 6 + rng.uniform(-2, 2)
            if state == "sprout":
                for dx in (-4, 4):
                    toy.line([point, point + (dx, -8)], (132, 210, 96), 2.6)
                continue
            height = rng.uniform(19, 25) * (1.25 if state == "gold" else 1)
            stem = (110, 190, 80) if state == "green" else (232, 184, 74)
            tip = point + (lean, -height)
            toy.line([point, tip], mix(stem, SHADOW, 0.1 + 0.02 * row), 2)
            if state == "gold":
                toy.line([tip, tip + (lean * 0.6, -9)], (255, 214, 96), 5)
            else:
                toy.line(
                    [point, point + (5, -height * 0.6)], mix(stem, WHITE, 0.2), 2.4
                )
    return toy.get(zoom)


def create_pond(state: str, zoom: float) -> pygame.Surface:
    """dry, full or ice"""
    toy = Toy(170, 80, 34)
    shape = [(-70, 2), (-44, -24), (6, -28), (58, -18), (72, 6), (34, 24), (-34, 24)]
    toy.blob([(1.1 * x, 1.14 * y) for x, y in shape], (236, 214, 164))
    color = {"dry": (206, 172, 130), "full": (88, 190, 236), "ice": (206, 236, 255)}[
        state
    ]
    toy.blob([(x, y + 1) for x, y in shape], mix(color, SHADOW, 0.25))
    toy.blob([(0.97 * x, 0.92 * y + 3) for x, y in shape], color)
    if state == "dry":
        toy.oval(4, 4, 42, 13, (122, 194, 226))
    else:
        for x, y, width in ((-26, -8, 34), (22, 2, 44), (-8, 13, 30)):
            toy.oval(x, y, width, 3.4, mix(color, WHITE, 0.6))
    return toy.get(zoom)


PETALS = (
    (255, 104, 134),
    (255, 196, 66),
    (176, 120, 246),
    (255, 142, 74),
    (255, 158, 208),
)


def create_flowers(color: Color, opening: float, zoom: float) -> pygame.Surface:
    """Three of them. opening: 0 = closed"""
    toy = Toy(70, 60)
    for x, height, size in ((-16, 26, 11), (15, 23, 10), (0, 38, 13)):
        height *= 0.62 + 0.38 * opening
        toy.line([(x * 0.5, 0), (x, -height)], (76, 168, 84), 2.6)
        toy.oval(x * 0.7 + 5, -height * 0.4, 11, 5, (104, 196, 96))
        if opening < 0.3:
            toy.oval(x, -height - 3, 8, 12, mix(color, (110, 180, 90), 0.45))
            continue
        for k in range(6):
            out = Vector(size * 0.62 * opening, 0).rotate(60 * k + 15)
            toy.oval(x + out.x, -height + out.y, size * 0.8, size * 0.8, color)
        toy.oval(x, -height, size * 0.66, size * 0.66, (255, 240, 150))
    return toy.get(zoom)


def create_sheep(step: int, zoom: float) -> pygame.Surface:
    """Facing right"""
    toy = Toy(64, 50)
    toy.shadow(40, 9)
    for k, x in enumerate((-11, -4, 7, 13)):
        toy.line([(x, -10), (x + (2 if (k + step) % 2 else -2), -1)], (92, 76, 96), 3.4)
    for x, y, size in ((-12, -18, 19), (0, -21, 22), (10, -17, 18), (-3, -13, 21)):
        toy.oval(x, y, size, size * 0.86, (255, 252, 246))
    toy.oval(19, -23, 13, 15, (98, 82, 104))
    toy.oval(12, -25, 9, 5, (98, 82, 104))
    toy.oval(16, -30, 11, 8, (255, 252, 246))
    toy.oval(21, -25, 3, 3, WHITE)
    return toy.get(zoom)


def create_duck(color: Color, zoom: float) -> pygame.Surface:
    toy = Toy(44, 36)
    toy.blob([(-15, -12), (-6, -9), (6, -10), (12, -6), (5, 0), (-9, 0)], color)
    toy.oval(8, -15, 12, 12, color)
    toy.polygon([(13, -17), (21, -14), (13, -12)], (255, 150, 50))
    toy.oval(10, -17, 2.6, 2.6, (50, 40, 70))
    toy.oval(-3, -6, 11, 5, mix(color, WHITE, 0.5))
    return toy.get(zoom)


def create_child(coat: Color, hat: Color, pose: str, zoom: float) -> pygame.Surface:
    """pose: wait, cheer or sit (on a sledge, which goes to the right)"""
    toy = Toy(74, 84, 12)
    skin, dark = (255, 214, 178), (70, 64, 110)
    body = -12 if pose != "sit" else -9
    if pose == "sit":
        toy.line([(-22, 2), (18, 2), (26, -6)], (190, 110, 70), 3.4)
        toy.line([(-20, -5), (16, -5)], (226, 70, 76), 4.4)
        for x in (-14, 10):
            toy.line([(x, -5), (x, 2)], (190, 110, 70), 2.6)
        toy.line([(-4, -10), (12, -9), (17, -12)], dark, 7)
    else:
        toy.shadow(28, 8)
        for x in (-5, 5):
            toy.line([(x, -14), (x, -2)], dark, 6)
    toy.polygon([(-12, body), (12, body), (8, body - 23), (-8, body - 23)], coat)
    hands = {
        "wait": ((-14, body - 7), (14, body - 7)),
        "cheer": ((-19, body - 36), (19, body - 36)),
        "sit": ((8, body - 30), (23, body - 30)),
    }[pose]
    for side, hand in zip((-1, 1), hands):
        toy.line([(side * 7, body - 19), hand], mix(coat, WHITE, 0.15), 6)
        toy.oval(*hand, 7, 7, skin)
    y = body - 32
    toy.oval(0, y, 24, 23, skin)
    toy.blob(
        [
            (-13, y - 2),
            (-10, y - 13),
            (0, y - 17),
            (10, y - 13),
            (13, y - 2),
            (0, y - 5),
        ],
        hat,
    )
    toy.oval(0, y - 17, 7, 7, WHITE)
    for x in (-4, 5):
        toy.oval(x, y + 2, 3, 3.6, (50, 40, 70))
    for x in (-8, 9):
        toy.oval(x, y + 6, 5, 3, (255, 160, 150))
    if pose == "wait":
        toy.line([(-2, y + 7), (3, y + 7)], (190, 90, 90), 1.5)
    else:
        toy.oval(0.5, y + 7, 7, 5, (210, 80, 90))
    return toy.get(zoom)


def create_boat(wind: float, zoom: float) -> pygame.Surface:
    """wind: 0 = the sail hangs down. Goes to the right"""
    toy = Toy(150, 160, 18)
    toy.line([(0, -10), (0, -122)], (156, 100, 78), 4)
    full = 38 * wind
    toy.blob(
        [(3, -116), (8 + full, -84), (14 + 1.1 * full, -46), (5, -30), (3, -70)],
        (255, 104, 96),
    )
    toy.blob(
        [(4, -96), (7 + 0.9 * full, -76), (9 + full, -66), (4, -74)], (255, 240, 220)
    )
    back = 24 * wind
    toy.blob(
        [(-3, -106), (-8 - back, -66), (-12 - back, -36), (-4, -32)], (255, 214, 96)
    )
    toy.polygon(
        [(0, -122), (18 * wind + 3, -117 + 7 * (1 - wind)), (0, -111)], (84, 140, 240)
    )
    toy.polygon([(-50, -22), (54, -24), (36, 2), (-36, 2)], (72, 118, 206))
    toy.polygon([(-50, -22), (54, -24), (49, -15), (-46, -14)], WHITE)
    toy.oval(0, 3, 96, 7, (255, 255, 255, 150))
    return toy.get(zoom)


def create_kite(angle: float, zoom: float) -> pygame.Surface:
    toy = Toy(110, 110, 55)

    def at(x, y):
        return Vector(x, y).rotate(angle)

    top, right, low, left = at(0, -42), at(28, -8), at(0, 44), at(-28, -8)
    middle = at(0, -8)
    for points, color in (
        ((top, right, middle), (255, 196, 66)),
        ((right, low, middle), (255, 104, 134)),
        ((low, left, middle), (110, 120, 250)),
        ((left, top, middle), (84, 206, 190)),
    ):
        toy.polygon(points, color)
    return toy.get(zoom)


def create_snowman(size: float, zoom: float) -> pygame.Surface:
    """size: 0 to 1, a third for each ball"""
    toy = Toy(90, 110)
    toy.shadow(52, 12)
    toy.oval(0, -18, 48, 42, (240, 247, 255))
    toy.oval(-5, -22, 32, 26, WHITE)
    if size > 0.34:
        toy.oval(0, -48, 36, 32, (240, 247, 255))
        for side in (-1, 1):
            toy.line([(side * 15, -50), (side * 32, -62)], (150, 100, 76), 2.6)
    if size > 0.67:
        toy.oval(0, -73, 27, 25, WHITE)
        toy.polygon([(-16, -60), (16, -60), (14, -54), (-14, -54)], (236, 84, 92))
        toy.polygon([(8, -58), (15, -58), (18, -40), (11, -40)], (236, 84, 92))
        for x in (-5, 5):
            toy.oval(x, -76, 3.4, 3.8, (50, 40, 70))
        toy.polygon([(-1, -73), (13, -70), (-1, -68)], (255, 150, 50))
        toy.box(0, -82, 30, 4, (70, 64, 110), 2)
        toy.box(0, -84, 19, 15, (70, 64, 110), 2)
    return toy.get(zoom)


def create_haystack(snowy: bool, zoom: float) -> pygame.Surface:
    toy = Toy(70, 56)
    toy.shadow(54, 12)
    color = (246, 250, 255) if snowy else (250, 206, 96)
    toy.blob([(-24, 0), (-22, -22), (0, -42), (22, -22), (24, 0), (0, 4)], color)
    for x in (-14, -5, 5, 14):
        toy.line([(x, -2), (x * 0.5, -30)], mix(color, SHADOW, 0.16), 1.8)
    return toy.get(zoom)


def create_garland(zoom: float) -> pygame.Surface:
    """Flags between two houses"""
    toy = Toy(220, 60, 10)
    for k in range(11):
        ratio = k / 10
        x, y = -100 + 200 * ratio, -42 + 90 * ratio * (1 - ratio)
        color = RAINBOW_COLORS[k % 7]
        toy.polygon([(x - 8, y), (x + 8, y), (x, y + 15)], color)
    return toy.get(zoom)


def create_pier(zoom: float) -> pygame.Surface:
    toy = Toy(150, 90, 40)
    for x, y in ((-34, -10), (-12, 12), (10, 32), (-4, -18), (20, 4), (44, 24)):
        toy.line([(x, y - 10), (x, y + 6)], (126, 84, 72), 5)
    toy.polygon([(-48, -28), (-14, -38), (50, 14), (8, 28)], (206, 152, 108))
    for k in range(8):
        a = Vector(-48, -28).lerp((8, 28), k / 7)
        b = Vector(-14, -38).lerp((50, 14), k / 7)
        toy.line([a, b], (164, 112, 84), 1.8)
    return toy.get(zoom)


# ------------------------------------------------------------------- wishes


def draw_icon(toy: Toy, weather: str) -> None:
    """Around (0, 0)"""
    if weather == SUN:
        for k in range(10):
            out = Vector(1, 0).rotate(36 * k)
            toy.line([out * 27, out * 36], (255, 176, 50), 6)
        toy.oval(0, 0, 42, 42, (255, 206, 66))
        toy.oval(-5, -5, 23, 23, (255, 234, 140))
    elif weather == RAIN:
        for x, y, size in ((-17, -8, 30), (2, -16, 38), (19, -6, 28)):
            toy.oval(x, y, size, size * 0.9, (134, 152, 206))
        toy.box(0, 8, 60, 16, (134, 152, 206), 8)
        for x, y in ((-18, 22), (0, 30), (18, 22)):
            toy.polygon([(x - 5, y), (x, y - 13), (x + 5, y)], (64, 160, 250))
            toy.oval(x, y + 1, 11, 11, (64, 160, 250))
    elif weather == WIND:
        for y, length, size in ((-12, 24, 11), (4, 32, 11), (19, 14, 8)):
            side = -1 if y < 10 else 1
            points = [(-34, y), (length - 14, y)]
            for k in range(8):
                out = Vector(0, -side * size).rotate(side * -34 * k * -1)
                points.append((length - 14 + out.x, y + side * size + out.y))
            toy.line(points, (70, 186, 200), 6)
    elif weather == SNOW:
        for k in range(6):
            out = Vector(0, -34).rotate(60 * k)
            toy.line([(0, 0), out], (96, 180, 250), 5.5)
            for turn in (-42, 42):
                branch = out * 0.58 + Vector(0, -12).rotate(60 * k + turn)
                toy.line([out * 0.58, branch], (96, 180, 250), 4.4)
    else:
        for index, color in enumerate(RAINBOW_COLORS):
            radius = 38 - 4.2 * index
            points = [Vector(-radius, 0).rotate(9 * k) + (0, 17) for k in range(21)]
            toy.line(points, color, 5)


def create_wish(weather: str, zoom: float) -> pygame.Surface:
    """White bubble. Its tip is in the middle of the bottom"""
    toy = Toy(150, 170, 6)
    for x, y, size in ((0, -6, 11), (4, -22, 18)):
        toy.oval(x, y + 2, size + 3, size + 3, (*SHADOW, 50))
        toy.oval(x, y, size, size, WHITE)
    toy.oval(0, -92, 126, 122, (*SHADOW, 50))
    toy.oval(0, -95, 122, 118, WHITE)
    toy.origin = toy.origin + Vector(0, -96)
    draw_icon(toy, weather)
    return toy.get(zoom)


def create_leaf(color: Color, turn: float, zoom: float) -> pygame.Surface:
    toy = Toy(24, 24, 12)
    shape = [(-9, 0), (-2, -5), (9, 0), (-2, 5)]
    toy.blob([Vector(point).rotate(turn) for point in shape], color)
    return toy.get(zoom)


def create_flake(radius: float, zoom: float) -> pygame.Surface:
    toy = Toy(3 * radius, 3 * radius, 1.5 * radius)
    toy.oval(0, 0, 2.6 * radius, 2.6 * radius, (255, 255, 255, 90))
    toy.oval(0, 0, 1.7 * radius, 1.7 * radius, WHITE)
    return toy.get(zoom)


def create_orbs(zoom: float) -> Dict[str, pygame.Surface]:
    """Light of the hands"""
    colors = {
        SUN: (255, 190, 60),
        RAIN: (70, 140, 255),
        WIND: (60, 220, 200),
        SNOW: (170, 210, 255),
        RAINBOW: (240, 120, 230),
    }
    size = round(130 * zoom)
    return {
        name: create_light(size, mix((0, 0, 0), color, 0.7), 1.6)
        for name, color in colors.items()
    }


Interval = Tuple[float, float, int]


def split_row(seasons, dy: float, half: float) -> List[Interval]:
    """Seasons along a row of the ground: [(x start, x end, season)]

    Args:
        dy: of the row, relative to the center of the island (1 = front)
        half: the row goes from -half to half, in the same unit
    """
    breaks = [-half, half] + ([0.0] if dy < 0 else [])
    for _, front in seasons.fronts:
        x, y = math.sin(2 * math.pi * front), -math.cos(2 * math.pi * front)
        if y * dy > 1e-6:
            place = x * dy / y
            if abs(place) < half:
                breaks.append(place)
    breaks.sort()
    result: List[Interval] = []
    for start, end in zip(breaks, breaks[1:]):
        middle = (start + end) / 2
        angle = (math.atan2(middle, -dy) / (2 * math.pi)) % 1.0
        season = seasons.at(angle)
        if result and result[-1][2] == season:
            result[-1] = (result[-1][0], end, season)
        else:
            result.append((start, end, season))
    return result

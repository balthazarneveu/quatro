"""Scenery of the bunny game: a dirt path through a wheat field, at night."""

import math
import random
from functools import lru_cache
from typing import List, Tuple

import pygame

from quatro.engine.planes import Floor, WallElement
from quatro.graphics.depth_sprite import (
    DepthSprite,
    add_fog,
    apply_fog,
    create_glow,
    SCALE_STEP,
)

WHEAT_HEIGHT = 20.0
EDGE_WIDTH = 5.0  # Part of the rows visible down to the ground
VISIBLE_HEIGHT = 0.42  # Part of the height visible for the remaining part of the rows
TILE_WIDTH = 60.0
TILE_RESOLUTION = 14  # pixels per unit
WHEAT_COLORS = [(214, 164, 92), (196, 142, 74), (230, 186, 116), (176, 122, 66)]
WHEAT_SHADE = (52, 36, 44)
PATH_COLOR = (74, 82, 96)
PATH_EDGE_COLOR = (40, 42, 56)


class Path(Floor):
    """Slice of the path, darker along the wheat."""

    EDGE = 0.13  # Width of the shaded part, relative to the path

    def draw(self, screen: pygame.Surface) -> None:
        """Many slices: both sides are projected once, without any intermediate shape"""
        min_distance = self.get_min_distance()
        back = max(self.z + self.z_size / 2, min_distance)
        front = max(self.z - self.z_size / 2, min_distance)
        self.back, self.front = back, front
        half = self.xy_size[0] / 2
        sides = []
        for x in (self.x - half, self.x + half):
            for z in (back, front):
                point = self.camera.project(pygame.Vector3(x, self.y, z))
                if point is None:
                    return
                sides.append(point)
        left_back, left_front, right_back, right_front = sides
        # self.color only carries a random intensity: keep the variations subtle
        light = 0.82 + 0.18 * self.color[0] / 255
        color = apply_fog([c * light for c in PATH_COLOR], self.z)
        edge_color = apply_fog([c * light for c in PATH_EDGE_COLOR], self.z)
        corners = (left_back, right_back, right_front, left_front)
        pygame.draw.polygon(screen, edge_color, corners)
        # All the points of one end are at the same distance: linear
        edge_back = (right_back - left_back) * self.EDGE
        edge_front = (right_front - left_front) * self.EDGE
        corners = (
            left_back + edge_back,
            right_back - edge_back,
            right_front - edge_front,
            left_front + edge_front,
        )
        pygame.draw.polygon(screen, color, corners)


class Pebble(Floor):
    """Small stones, they make the speed visible."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.size = random.uniform(0.5, 1.5)
        self.light = random.uniform(0.9, 1.5)

    def draw(self, screen: pygame.Surface) -> None:
        self.back = max(self.z + self.z_size / 2, self.get_min_distance())
        center = pygame.Vector3(self.x, self.y, self.back)
        projection = self.camera.project_with_scale(center)
        if projection is None:
            return
        x, y, scale = projection
        size = self.size * scale
        color = apply_fog([min(c * self.light, 255) for c in PATH_COLOR], self.z)
        shade = apply_fog(PATH_EDGE_COLOR, self.z)
        for width, height, shift, tint in (
            (1.15 * size, 0.5 * size, 0.15 * size, shade),
            (size, 0.45 * size, 0.0, color),
        ):
            rect = pygame.Rect(x - width / 2, y + shift - height / 2, width, height)
            pygame.draw.ellipse(screen, tint, rect)


@lru_cache(maxsize=None)
def create_wheat_tile(variant: int) -> pygame.Surface:
    """Draw a band of wheat, seen from the front. The left side is irregular."""
    rng = random.Random(variant)
    width, height = int(TILE_WIDTH * TILE_RESOLUTION), int(
        WHEAT_HEIGHT * TILE_RESOLUTION * 1.15
    )
    tile = pygame.Surface((width, height), pygame.SRCALPHA)
    # Dark background, getting lighter towards the top
    for y in range(int(height * 0.3), height):
        depth = (y - height * 0.3) / (height * 0.7)
        color = [
            int(a + (b - a) * min(1, depth * 1.3))
            for a, b in zip((150, 104, 64), WHEAT_SHADE)
        ]
        left = rng.randint(4, 14)
        pygame.draw.line(tile, color, (left, y), (width, y))
    stalks = [(rng.uniform(0, width), rng.uniform(0.66, 0.92)) for _ in range(420)]
    stalks += [(rng.uniform(0, 30), rng.uniform(0.45, 0.9)) for _ in range(30)]
    for x, size in sorted(stalks, key=lambda stalk: -stalk[1]):
        color = rng.choice(WHEAT_COLORS)
        light = 1.25 - 0.45 * (size - 0.45) / 0.47
        color = [min(255, int(c * light)) for c in color]
        top = height * (1 - size)
        bend = rng.uniform(-14, 14)
        base = [int(c * 0.45) for c in color]
        middle = (x + bend * 0.3, top + height * 0.25)
        pygame.draw.line(tile, base, (x, top + height * 0.5), middle, 2)
        pygame.draw.line(tile, color, middle, (x + bend, top), 2)
        # Grains on both sides of the bending head
        for grain in range(6):
            grain_x = x + bend * (1 + grain * 0.13)
            grain_y = top - grain * 5 + grain * grain * 0.5
            for side in (-3, 3):
                rect = (grain_x + side - 2, grain_y - 4, 5, 8)
                pygame.draw.ellipse(tile, color, rect)
    return tile


_WHEAT_CACHE = {}


def _get_wheat(variant: int, left: bool, scale: float, camera, inner_edge: float):
    """Band of wheat going from the path to the side of the screen, at a given scale.

    Returns the part along the path, and the top of the remaining part.
    """
    level = round(math.log(scale) / SCALE_STEP)
    key = (variant, left, level, camera.w, camera.focal_length)
    if key not in _WHEAT_CACHE:
        scale = math.exp(level * SCALE_STEP)
        tile = create_wheat_tile(variant)
        ratio = scale / TILE_RESOLUTION
        # Do not waste time on what's out of the screen (with a margin to turn the camera)
        needed = int(max(camera.w / 2 - inner_edge * scale, 0) + 60)
        tile_width = max(1, int(tile.get_width() * ratio))
        height = max(1, int(tile.get_height() * ratio))
        scaled = pygame.transform.smoothscale(tile, (tile_width, height))
        band = pygame.Surface((needed, height), pygame.SRCALPHA)
        for x in range(0, needed, max(1, int(tile_width * 0.97))):
            band.blit(scaled, (x, 0))
        add_fog(band, camera.focal_length / scale)
        # The bottom is hidden by the next row, except along the path
        edge_width = min(needed, int(EDGE_WIDTH * scale) + 1)
        edge = band.subsurface((0, 0, edge_width, height))
        top = band.subsurface(
            (edge_width, 0, needed - edge_width, int(height * VISIBLE_HEIGHT))
        )
        parts = []
        for part in (edge, top):
            part = pygame.transform.flip(part, left, False).convert_alpha()
            part.set_alpha(255, pygame.RLEACCEL)
            part.copy().blit(part, (0, 0))  # Triggers the compression
            parts.append(part)
        _WHEAT_CACHE[key] = parts
    return _WHEAT_CACHE[key]


class WheatRow(WallElement):
    """Row of wheat facing the camera, x being the side of the path."""

    time = 0.0  # Shared by all the rows, for the wind

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.variant = random.randint(0, 2)
        self.offset = random.uniform(-0.8, 0.8)

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        wind = 0.35 * math.sin(WheatRow.time * 1.6 + self.z * 0.05)
        point = pygame.Vector3(self.x + self.offset + wind, self.y, self.z)
        projection = self.camera.project_with_scale(point)
        if projection is None:
            return
        x, y, scale = projection
        left = self.x < 0
        if (x < 0) if left else (x > self.camera.w):
            return
        edge, top = _get_wheat(self.variant, left, scale, self.camera, abs(self.x))
        x, y = round(x), round(y) - edge.get_height()
        if left:
            screen.blit(edge, (x - edge.get_width(), y))
            screen.blit(top, (x - edge.get_width() - top.get_width(), y))
        else:
            screen.blit(edge, (x, y))
            screen.blit(top, (x + edge.get_width(), y))


def preload_wheat(camera, inner_edge: float, scale_range: Tuple[float, float]) -> None:
    """Prepare all the sizes in advance to avoid slowdowns at the beginning of the game."""
    first, last = (round(math.log(scale) / SCALE_STEP) for scale in scale_range)
    for level in range(first, last + 1):
        for variant in range(3):
            for left in (False, True):
                scale = math.exp(level * SCALE_STEP)
                _get_wheat(variant, left, scale, camera, inner_edge)


class Firefly(WallElement):
    """Blinking light flying above the field"""

    sprites: List[DepthSprite] = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.phase = random.uniform(0, 2 * math.pi)
        self.height = random.uniform(8, 32)
        if not Firefly.sprites:
            Firefly.sprites = [
                DepthSprite(
                    create_glow([int(c * light) for c in (220, 255, 120)]), 5.0, False
                )
                for light in (0.25, 0.5, 0.75, 1.0)
            ]

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        phase = self.phase + WheatRow.time
        position = pygame.Vector3(
            self.x + 3 * math.sin(phase * 0.9),
            self.height + 2 * math.sin(phase * 1.7),
            self.z,
        )
        light = int(2 + 1.99 * math.sin(phase * 2.5))
        Firefly.sprites[light].draw(
            screen, self.camera, position, centered=True, flags=pygame.BLEND_RGB_ADD
        )

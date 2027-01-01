"""Sprites standing in the 3D world: scaled with the distance, and fading in the night fog."""

import math
from collections import OrderedDict
from typing import Optional, Sequence, Tuple

import pygame

from quatro.engine.pinhole_camera import Camera

FOG_COLOR = (104, 150, 148)  # Matches the horizon of the night background
FOG_START = 70.0
FOG_END = 400.0
FOG_MAX = 0.85
SCALE_STEP = math.log(1.02)  # Sprites are rescaled by steps of 2%
CACHE_SIZE = 256


def fog_amount(distance: float) -> float:
    """0 = clear, 1 = fully hidden by the fog"""
    ratio = (distance - FOG_START) / (FOG_END - FOG_START)
    return FOG_MAX * min(max(ratio, 0.0), 1.0) ** 0.8


def apply_fog(color: Sequence[float], distance: float) -> Tuple[int, int, int]:
    fog = fog_amount(distance)
    return tuple(int(c + (f - c) * fog) for c, f in zip(color, FOG_COLOR))


def add_fog(
    surface: pygame.Surface, distance: float, color: Sequence[int] = FOG_COLOR
) -> None:
    """Fade a sprite in place, without changing its transparency."""
    fog = fog_amount(distance)
    if fog > 0:
        keep = int(255 * (1 - fog))
        surface.fill((keep, keep, keep, 255), special_flags=pygame.BLEND_RGBA_MULT)
        surface.fill([int(c * fog) for c in color], special_flags=pygame.BLEND_RGB_ADD)


class DepthSprite:
    """Image with a known size in the 3D world. Scaled versions are cached."""

    def __init__(
        self,
        image: pygame.Surface,
        width: float,
        foggy: bool = True,
        anchor: Tuple[float, float] = (0.5, 1.0),
        cache_size: int = CACHE_SIZE,
        fog_color: Sequence[int] = FOG_COLOR,
    ):
        """
        :param image: High resolution picture
        :param width: Width of the image, in world units
        :param anchor: Point of the image placed at the requested position, from 0 to 1.
            Defaults to the middle of the bottom side.
        """
        self.image = image.convert_alpha()
        self.resolution = image.get_width() / width  # pixels per unit
        self.foggy = foggy
        self.anchor = anchor
        self.cache_size = cache_size
        self.fog_color = fog_color
        self._cache = OrderedDict()

    def get(self, scale: float, focal_length: float) -> pygame.Surface:
        """Image at a given scale (pixels per unit)."""
        level = round(math.log(scale) / SCALE_STEP)
        if level in self._cache:
            self._cache.move_to_end(level)
            return self._cache[level]
        scale = math.exp(level * SCALE_STEP)
        ratio = scale / self.resolution
        size = [max(1, round(side * ratio)) for side in self.image.get_size()]
        surface = pygame.transform.smoothscale(self.image, size)
        if self.foggy:
            add_fog(surface, focal_length / scale, self.fog_color)
        if self.foggy:  # Not compatible with additive blending
            surface.set_alpha(255, pygame.RLEACCEL)
        self._cache[level] = surface
        if len(self._cache) > self.cache_size:
            self._cache.popitem(last=False)
        return surface

    def preload(self, min_scale: float, max_scale: float, focal_length: float) -> None:
        """Prepare a range of sizes in advance, to avoid slowdowns while playing."""
        first, last = (math.log(s) / SCALE_STEP for s in (min_scale, max_scale))
        for level in range(round(first), round(last) + 1):
            self.get(math.exp(level * SCALE_STEP), focal_length)

    def draw(
        self,
        screen: pygame.Surface,
        camera: Camera,
        position: pygame.Vector3,
        centered: bool = False,
        flags: int = 0,
    ) -> Optional[pygame.Rect]:
        """Draw the sprite standing at position (or centered on it)."""
        projection = camera.project_with_scale(position)
        if projection is None:
            return None
        x, y, scale = projection
        surface = self.get(scale, camera.focal_length)
        anchor_x, anchor_y = (0.5, 0.5) if centered else self.anchor
        width, height = surface.get_size()
        rect = surface.get_rect(
            topleft=(round(x - anchor_x * width), round(y - anchor_y * height))
        )
        screen.blit(surface, rect, special_flags=flags)
        return rect


def create_glow(color: Sequence[int], size: int = 64) -> pygame.Surface:
    """Soft light, to be drawn with BLEND_RGB_ADD"""
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    for radius in range(size // 2, 0, -1):
        light = (1 - 2 * radius / size) ** 2
        pygame.draw.circle(
            surface, [int(c * light) for c in color], (size // 2, size // 2), radius
        )
    return surface


def create_soft_shadow(width: int = 160, height: int = 64) -> pygame.Surface:
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    steps = height // 2
    for step in range(steps):
        rect = pygame.Rect(0, 0, width - step * width // steps, height - 2 * step)
        rect.center = (width // 2, height // 2)
        alpha = int(150 * min(1.0, 1.6 * step / steps))
        pygame.draw.ellipse(surface, (8, 12, 24, alpha), rect)
    return surface

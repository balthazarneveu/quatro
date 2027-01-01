"""Small stars of all the colors, left behind by something magic."""

import math
import random
from functools import lru_cache
from typing import List

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    RAINBOW,
    WHITE,
    create_twinkle,
    mix,
)


def scaled(image: pygame.Surface, zoom: float) -> pygame.Surface:
    size = [max(1, round(side * zoom)) for side in image.get_size()]
    return pygame.transform.smoothscale(image, size)


@lru_cache(maxsize=None)
def create_twinkles(size: int) -> List[pygame.Surface]:
    return [create_twinkle(size, mix(c, WHITE, 0.25)) for c in RAINBOW]


class Sparkles:
    """Small stars of all the colors flying away"""

    def __init__(self, zoom: float):
        self.zoom = zoom
        self.sparkles: List[list] = []
        for size in range(1, 7):  # Prepared
            create_twinkles(self.size_of(size))

    def size_of(self, size: int) -> int:
        return max(4, round(7 * size * self.zoom))

    def add(self, x: float, y: float, spread: float, color: int = -1) -> None:
        angle = random.uniform(0, 2 * math.pi)
        speed = spread * random.uniform(0.3, 1.0) * self.zoom
        life = random.uniform(0.45, 0.95)
        color = random.randrange(len(RAINBOW)) if color < 0 else color
        velocity = math.cos(angle) * speed, math.sin(angle) * speed
        self.sparkles.append([x, y, *velocity, life, color])

    def update(self, dt: float) -> None:
        for sparkle in self.sparkles:
            sparkle[0] += sparkle[2] * dt
            sparkle[1] += sparkle[3] * dt
            sparkle[3] += 260 * self.zoom * dt
            sparkle[4] -= dt
        self.sparkles = [s for s in self.sparkles if s[4] > 0]

    def draw(self, screen: pygame.Surface) -> None:
        for x, y, _, _, life, color in self.sparkles:
            size = min(6, max(1, round(7.5 * life)))
            image = create_twinkles(self.size_of(size))[color]
            screen.blit(image, image.get_rect(center=(x, y)))

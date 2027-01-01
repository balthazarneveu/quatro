"""Images of the obstacles of the bunny game: moles and hay bales."""

import math
import random
from functools import lru_cache

import pygame

from quatro.engine.primitives import draw_rotated_ellipse

SMOOTHING = 2  # Drawn bigger, then reduced
MOLE_FRAMES = 16  # From hidden to fully out
MOLE_W, MOLE_H = 300, 330
MOLE_OUTLINE = (34, 28, 44)
BALE_SIZE = 256


@lru_cache(maxsize=None)
def create_mole_frame(frame: int) -> pygame.Surface:
    """Mole with a miner helmet coming out of its molehill. Frame 0: only the molehill."""
    out = frame / (MOLE_FRAMES - 1)
    image = pygame.Surface((MOLE_W * SMOOTHING, MOLE_H * SMOOTHING), pygame.SRCALPHA)

    def ellipse(x, y, width, height, color, angle=0.0, border=0):
        """x is relative to the center, y to the bottom of the image"""
        center = ((MOLE_W / 2 + x) * SMOOTHING, (MOLE_H - y) * SMOOTHING)
        for tint, grow in ((MOLE_OUTLINE, border), (color, 0)):
            if grow == border or tint is color:
                size = [(side + 2 * grow) * SMOOTHING for side in (width, height)]
                rect = pygame.Rect(0, 0, *size)
                rect.center = center
                draw_rotated_ellipse(image, tint, rect, angle)

    # Back of the molehill
    ellipse(0, 52, 250, 70, (84, 64, 60), border=5)
    ellipse(0, 62, 170, 40, (26, 18, 28))

    # The mole is hidden behind the front of the molehill when it goes down
    base = 40 - 210 * (1 - out)
    if out > 0:
        ellipse(0, base + 90, 136, 190, (92, 78, 104), border=5)
        ellipse(0, base + 66, 92, 120, (128, 112, 138))
        for side in (-1, 1):
            # Hands with their claws, waving
            hand_y = base + 78 + side * 14 * math.sin(out * 2 * math.pi)
            ellipse(side * 78, hand_y, 46, 38, (240, 168, 172), side * 24, border=5)
            ellipse(side * 27, base + 136, 32, 38, (250, 250, 255), border=3)
            ellipse(side * 23, base + 133, 15, 20, (24, 20, 32))
            ellipse(side * 20, base + 138, 6, 7, (255, 255, 255))
        ellipse(0, base + 92, 46, 22, (60, 34, 52))  # Laughing mouth
        ellipse(-7, base + 99, 13, 14, (255, 255, 255))
        ellipse(7, base + 99, 13, 14, (255, 255, 255))
        ellipse(0, base + 114, 44, 30, (255, 130, 150), border=4)
        ellipse(-7, base + 120, 13, 8, (255, 205, 215))
        # Helmet and its lamp
        ellipse(0, base + 184, 124, 66, (246, 190, 44), border=5)
        ellipse(-18, base + 196, 50, 22, (255, 226, 120))
        ellipse(0, base + 164, 148, 22, (222, 156, 30), border=5)
        ellipse(0, base + 190, 40, 40, (255, 255, 224), border=5)

    # Hide what is under the ground, then add the front of the molehill
    ground = (MOLE_H - 44) * SMOOTHING
    image.fill((0, 0, 0, 0), (0, ground, image.get_width(), image.get_height()))
    ellipse(0, 31, 262, 46, (104, 80, 72), border=5)
    for x, y, size in ((-88, 36, 44), (-40, 28, 52), (18, 30, 48), (74, 34, 50)):
        ellipse(x, y, size, size * 0.6, (128, 100, 88))
    return pygame.transform.smoothscale(image, (MOLE_W, MOLE_H))


@lru_cache(maxsize=None)
def create_hay_bale() -> pygame.Surface:
    """Round bale seen from its flat side. To be rotated."""
    rng = random.Random(0)
    size = BALE_SIZE * SMOOTHING
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = pygame.Vector2(size / 2, size / 2)
    radius = size / 2 - 6
    pygame.draw.circle(image, (92, 60, 40), center, radius)
    pygame.draw.circle(image, (214, 164, 82), center, radius - 12)

    def straw_point(angle: float, distance: float) -> pygame.Vector2:
        return center + pygame.Vector2(distance, 0).rotate_rad(angle)

    # Pieces of straw rolled around the center
    for _ in range(900):
        distance = rng.uniform(0.05, 0.9) * radius
        angle = rng.uniform(0, 2 * math.pi)
        light = rng.uniform(0.75, 1.2)
        color = [min(255, int(c * light)) for c in (222, 172, 92)]
        length = min(40 / distance, 1.0)
        points = [
            straw_point(angle + step * length / 3, distance + step * 2)
            for step in range(4)
        ]
        pygame.draw.lines(image, color, False, points, 4)
    spiral = [
        straw_point(step * 0.15, radius * (0.06 + 0.84 * step / 190))
        for step in range(190)
    ]
    pygame.draw.lines(image, (142, 96, 50), False, spiral, 7)
    return pygame.transform.smoothscale(image, (BALE_SIZE, BALE_SIZE))

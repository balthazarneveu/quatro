"""Gauge of the balance: an arc above the character, with a needle."""

import math
from typing import Sequence

import pygame

from quatro.games.balance import SAFE, WARNING
from quatro.graphics.animation.unicorn_sprites import compress, create_soft_canvas
from quatro.graphics.sparkles import scaled

SPAN = 56.0  # degrees, from the middle to each end
RADIUS, THICKNESS = 190, 26  # pixels, for a screen of 1280 lines
GREEN, YELLOW, ORANGE = (92, 214, 120), (255, 218, 84), (255, 146, 62)
OUTLINE, WHITE = (52, 42, 78), (255, 255, 255)
NEEDLE_RADIUS = RADIUS + THICKNESS / 2 - 40
NEEDLE_STEP = 2.0  # degrees
POP_STEPS = 6
POP_DURATION = 0.25  # seconds


def _arc(inner: float, outer: float, start: float, end: float) -> list:
    """Part of a ring. Angles in degrees: 0 = up, positive on the right"""
    steps = max(2, round(abs(end - start) / 2))
    angles = [start + (end - start) * step / steps for step in range(steps + 1)]
    points = [pygame.Vector2(0, -outer).rotate(angle) for angle in angles]
    points += [pygame.Vector2(0, -inner).rotate(angle) for angle in reversed(angles)]
    return [tuple(point) for point in points]


def _create_dial() -> pygame.Surface:
    size = 2 * (RADIUS + 30)
    canvas = create_soft_canvas(size, size, OUTLINE)
    inner, outer = RADIUS - THICKNESS / 2, RADIUS + THICKNESS / 2
    for border, color in ((9, OUTLINE), (5, WHITE)):
        band = _arc(inner - border, outer + border, -SPAN, SPAN)
        canvas.polygon(band, color, False)
        for side in (-1, 1):  # Round ends
            x, y = pygame.Vector2(0, -RADIUS).rotate(side * SPAN)
            width = THICKNESS + 2 * border
            canvas.ellipse(x, y, width, width, color, outlined=False)
    for side in (-1, 1):
        x, y = pygame.Vector2(0, -RADIUS).rotate(side * SPAN)
        canvas.ellipse(x, y, THICKNESS, THICKNESS, ORANGE, outlined=False)
    for limit, color in ((1.0, ORANGE), (WARNING, YELLOW), (SAFE, GREEN)):
        canvas.polygon(_arc(inner, outer, -SPAN * limit, SPAN * limit), color, False)
    # Light on the upper side
    layer = create_soft_canvas(size, size)
    layer.polygon(_arc(outer - 7, outer - 3, -SPAN, SPAN), (*WHITE, 90), False)
    canvas.image.blit(layer.image, (0, 0))
    return canvas.get()


def _create_needle() -> pygame.Surface:
    """Pointing up. The center of the image is NEEDLE_RADIUS above the pivot"""
    canvas = create_soft_canvas(50, 112, OUTLINE, outline=OUTLINE, border=4)
    canvas.polygon([(-11, 16), (0, -44), (11, 16)], WHITE)
    canvas.ellipse(0, 18, 24, 24, WHITE)
    canvas.ellipse(0, 18, 11, 11, OUTLINE, outlined=False)
    return canvas.get()


def _create_arrow() -> pygame.Surface:
    """Towards the right"""
    canvas = create_soft_canvas(90, 90, OUTLINE, outline=OUTLINE, border=4)
    points = [(-26, -10), (2, -10), (2, -28), (32, 0), (2, 28), (2, 10), (-26, 10)]
    canvas.polygon(points, GREEN)
    return canvas.get()


class BalanceGauge:
    """Call `update` at each frame, then `draw`"""

    def __init__(self, zoom: float, size: float = 1.0):
        """
        Args:
            zoom: of the screen
            size: 1 = the needle turns 190 pixels below the arc
        """
        self.size = zoom * size
        self.visibility = 0.0  # 0 to 1
        self.time = 0.0
        dial, needle = _create_dial(), _create_needle()
        self.dials = [
            self._prepare(dial, 0.4 + 0.6 * step / POP_STEPS)
            for step in range(1, POP_STEPS + 1)
        ]
        self.needles = {}
        last = round(SPAN / NEEDLE_STEP)
        for step in range(-last, last + 1):
            angle = step * NEEDLE_STEP
            image = compress(pygame.transform.rotozoom(needle, -angle, self.size))
            shift = pygame.Vector2(0, -NEEDLE_RADIUS * self.size).rotate(angle)
            self.needles[step] = (image, shift)
        arrow = _create_arrow()
        self.arrows = {
            1: compress(scaled(arrow, self.size)),
            -1: compress(pygame.transform.flip(scaled(arrow, self.size), True, False)),
        }

    def _prepare(self, image: pygame.Surface, ratio: float):
        """Image without its transparent borders, and its place"""
        image = scaled(image, self.size * ratio)
        area = image.get_bounding_rect()
        shift = pygame.Vector2(area.center) - image.get_rect().center
        return compress(image.subsurface(area).copy()), shift

    def update(self, dt: float, visible: bool) -> None:
        self.time += dt
        step = dt / POP_DURATION
        change = step if visible else -step
        self.visibility = min(max(self.visibility + change, 0.0), 1.0)

    def draw(self, screen: pygame.Surface, pivot: Sequence[float], value: float):
        """pivot: center of the arc, usually in the middle of the character"""
        level = math.ceil(self.visibility * POP_STEPS)
        if level == 0:
            return
        image, shift = self.dials[level - 1]
        screen.blit(image, image.get_rect(center=shift + pivot))
        if level < POP_STEPS:
            return
        image, shift = self.needles[round(value * SPAN / NEEDLE_STEP)]
        screen.blit(image, image.get_rect(center=shift + pivot))
        if abs(value) > SAFE:  # Lean to the other side
            side = -1 if value > 0 else 1
            place = pygame.Vector2(0, -RADIUS * self.size).rotate(side * (SPAN + 19))
            place.x += side * 8 * self.size * math.sin(9 * self.time)
            image = self.arrows[side]
            screen.blit(image, image.get_rect(center=place + pivot))

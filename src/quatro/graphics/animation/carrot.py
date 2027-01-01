import colorsys
from functools import lru_cache

import pygame

from quatro.engine.primitives import draw_rotated_ellipse

ORANGE_HUE = 0.075
RAINBOW_HUES = (0.0, 0.14, 0.5, 0.62, 0.78, 0.9)
WIDTH, HEIGHT = 180, 480
SMOOTHING = 2  # Drawn bigger, then reduced


def _color(hue: float, saturation: float, value: float):
    return [int(255 * c) for c in colorsys.hsv_to_rgb(hue, saturation, value)]


@lru_cache(maxsize=None)
def create_carrot(hue: float = ORANGE_HUE) -> pygame.Surface:
    """Shaded carrot with its leaves. The color is lit from the left by the moon."""
    w, h = WIDTH * SMOOTHING, HEIGHT * SMOOTHING
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    top = int(h * 0.42)
    outline = _color(hue, 0.9, 0.42)

    for angle, length, green in (
        (-34, 0.34, 110),
        (34, 0.34, 120),
        (-15, 0.42, 150),
        (16, 0.42, 160),
        (0, 0.44, 185),
    ):
        offset = pygame.Vector2(0, -h * length / 2).rotate(-angle)
        center = pygame.Vector2(w / 2, top + h * 0.03) + offset
        for color, grow in (((18, 62, 38), 16), ((50, green, 62), 0)):
            rect = pygame.Rect(0, 0, w * 0.15 + grow, h * length + grow)
            rect.center = center
            draw_rotated_ellipse(image, color, rect, angle)

    def half_width(ratio: float) -> float:
        """Rounded shoulders, then a cone with a round tip"""
        shoulder = min(1.0, ratio / 0.1)
        shoulder = (1 - (1 - shoulder) ** 2) ** 0.5
        return w * 0.4 * shoulder * (1 - ratio) ** 0.75

    length = h - top - 12
    for border, x_shift, width_ratio, color in (
        (8, 0, 1.0, outline),
        (0, 0, 1.0, _color(hue, 0.95, 0.82)),
        (0, -0.1, 0.78, _color(hue, 0.88, 1.0)),
        (0, -0.38, 0.22, _color(hue, 0.5, 1.0)),
    ):
        for y in range(length):
            half = half_width(y / length)
            center = w / 2 + half * x_shift
            half = half * width_ratio + border
            line_y = top + y
            pygame.draw.line(
                image, color, (center - half, line_y), (center + half, line_y)
            )
    for ratio, side in ((0.2, -1), (0.34, 1), (0.5, -1), (0.66, 1)):
        half = half_width(ratio)
        y = top + ratio * length
        start = w / 2 + side * half * 0.95
        end = w / 2 + side * half * 0.35
        pygame.draw.line(image, outline, (start, y), (end, y + 6), 7)
    return pygame.transform.smoothscale(image, (WIDTH, HEIGHT))


def create_carrot_icons(height: int = 74):
    """Carrot icon, and its dark version when it has not been collected yet"""
    size = (height * WIDTH // HEIGHT, height)
    icon = pygame.transform.smoothscale(create_carrot(), size).convert_alpha()
    empty = icon.copy()
    empty.fill((45, 60, 80, 150), special_flags=pygame.BLEND_RGBA_MULT)
    return icon, empty

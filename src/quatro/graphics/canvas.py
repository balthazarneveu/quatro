"""Helpers to draw smooth cartoon images: drawn twice bigger with an outline, then reduced."""

import pygame

from quatro.engine.primitives import draw_rotated_ellipse

SMOOTHING = 2


class Canvas:
    """Coordinates are relative to the center of the image, in pixels of the final image."""

    def __init__(self, width, height, outline=(40, 34, 70), border=4, offset=(0, 0)):
        self.size = (width, height)
        self.offset = offset
        self.outline = outline
        self.border = border
        self.image = pygame.Surface(
            (width * SMOOTHING, height * SMOOTHING), pygame.SRCALPHA
        )

    def _point(self, x, y):
        x, y = x + self.offset[0], y + self.offset[1]
        return (self.size[0] / 2 + x) * SMOOTHING, (self.size[1] / 2 + y) * SMOOTHING

    def _rect(self, x, y, width, height, grow):
        size = ((width + 2 * grow) * SMOOTHING, (height + 2 * grow) * SMOOTHING)
        rect = pygame.Rect((0, 0), size)
        rect.center = self._point(x, y)
        return rect

    def _layers(self, color, outlined):
        return ([(self.outline, self.border)] if outlined else []) + [(color, 0)]

    def ellipse(self, x, y, width, height, color, angle=0.0, outlined=True):
        for tint, grow in self._layers(color, outlined):
            rect = self._rect(x, y, width, height, grow)
            draw_rotated_ellipse(self.image, tint, rect, angle)

    def box(self, x, y, width, height, color, radius, outlined=True):
        for tint, grow in self._layers(color, outlined):
            rect = self._rect(x, y, width, height, grow)
            radius_px = int((radius + grow) * SMOOTHING)
            pygame.draw.rect(self.image, tint, rect, border_radius=radius_px)

    def polygon(self, points, color, outlined=True):
        points = [self._point(x, y) for x, y in points]
        if outlined:
            border = self.border * SMOOTHING
            for start, end in zip(points, points[1:] + points[:1]):
                pygame.draw.line(self.image, self.outline, start, end, 2 * border)
                pygame.draw.circle(self.image, self.outline, start, border)
        pygame.draw.polygon(self.image, color, points)

    def line(self, start, end, color, width):
        pygame.draw.line(
            self.image,
            color,
            self._point(*start),
            self._point(*end),
            int(width * SMOOTHING),
        )

    def get(self):
        return pygame.transform.smoothscale(self.image, self.size).convert_alpha()


def vertical_gradient(width, height, colors):
    """Smooth background going through the colors, from top to bottom"""
    small = pygame.Surface((1, len(colors)))
    for index, color in enumerate(colors):
        small.set_at((0, index), color)
    return pygame.transform.smoothscale(small, (width, height)).convert()

"""Pseudo-3D road with curves and soft hills, shared by the scooter and the train races."""

import math
from functools import lru_cache
from typing import Callable, List, Optional, Sequence, Tuple

import pygame

from quatro.graphics.animation.unicorn_sprites import FadingSprite, mix

SEGMENT = 6.0  # Length of the pieces of the road
DRAW_SEGMENTS = 56
NEAREST = 10.0
FOG_START, FOG_END = 90.0, 330.0  # Distance to the camera
FOG_STEPS = 24
WINDOWS_END, FRAMES_END = 135.0, 80.0  # Distance: too small to be seen after that
SKY_FADE = 2.5  # seconds, between two landscapes
WHITE = (255, 255, 255)

Point = Tuple[float, float]


@lru_cache(maxsize=6000)
def fade(color: tuple, haze: tuple, step: int) -> tuple:
    return mix(color, haze, step / FOG_STEPS)


def fog_step(distance: float) -> int:
    ratio = min(max((distance - FOG_START) / (FOG_END - FOG_START), 0.0), 1.0)
    return round(FOG_STEPS * ratio)


class RaceView:
    """The horizon is fixed. Call `look` first, then draw the ground, then the sprites"""

    def __init__(
        self,
        screen: pygame.Surface,
        skies: Sequence[pygame.Surface],
        hazes: Sequence[tuple],
        horizon: float,
        focal: float = 700.0,
    ):
        """
        Args:
            skies: panoramas, wider than the screen. Their bottom is the horizon
            hazes: color of the distance in each landscape
            horizon: relative to the height of the screen
        """
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = focal * self.zoom
        self.horizon = round(horizon * self.height)
        self.skies, self.hazes = skies, hazes
        self.haze = hazes[0]
        self.sky = self.previous_sky = 0
        self.sky_age = SKY_FADE
        self.turn = 0.0  # Of the landscape, in pixels
        self.time = 0.0
        self.base = 0
        self.camera_x = 0.0
        self.camera_z = 24.0  # Distance between the camera and the player
        self.limits: List[Tuple[float, float, float]] = []

    def update(self, dt: float, sky: int, turn: float) -> None:
        """turn: how much the road turns, in pixels"""
        self.time += dt
        self.turn -= turn
        self.sky_age += dt
        if sky != self.sky and self.sky_age > SKY_FADE:
            self.previous_sky, self.sky = self.sky, sky
            self.sky_age = 0.0
        ratio = min(self.sky_age / SKY_FADE, 1.0)
        ratio = round(16 * ratio) / 16
        haze = mix(self.hazes[self.previous_sky], self.hazes[self.sky], ratio)
        self.haze = tuple(round(c / 3) * 3 for c in haze)  # Fewer colors to prepare

    def look(
        self, position: float, camera_height: float, curve: Callable, ground: Callable
    ) -> None:
        """Project the limits of the segments, from the closest one: (x, y, scale)"""
        camera = position - self.camera_z
        self.base = math.floor(camera / SEGMENT)
        ratio = camera / SEGMENT - self.base
        camera_y = ground(position) + camera_height
        x = dx = 0.0
        center = self.width / 2
        self.limits = []
        highest = math.inf
        for n in range(DRAW_SEGMENTS + 1):
            place = (self.base + n) * SEGMENT
            z = (n - ratio) * SEGMENT
            scale = self.focal / max(z, NEAREST)
            y = self.horizon + (camera_y - ground(place)) * scale
            highest = min(highest, y)  # Nothing is hidden behind a hill
            self.limits.append((center + (x - self.camera_x) * scale, highest, scale))
            # The road is straight around the player
            weight = min(max((z - self.camera_z) / SEGMENT, 0.0), 1.0)
            dx += curve(place) * weight
            x += dx

    def project(self, position: float, x: float = 0.0, height: float = 0.0):
        """(x, y, scale) on the screen, None if it's not visible"""
        index, ahead = divmod(position / SEGMENT - self.base, 1.0)
        if not 1 <= index < DRAW_SEGMENTS:
            return None
        x1, y1, scale1 = self.limits[int(index)]
        x2, y2, scale2 = self.limits[int(index) + 1]
        # Perspective: the inverse of the scale is linear
        scale = 1 / ((1 - ahead) / scale1 + ahead / scale2)
        ratio = (scale - scale1) / ((scale2 - scale1) or 1.0)
        return (
            x1 + (x2 - x1) * ratio + x * scale,
            y1 + (y2 - y1) * ratio - height * scale,
            scale,
        )

    @property
    def first(self) -> float:
        """Closest visible position"""
        return (self.base + 2) * SEGMENT

    @property
    def last(self) -> float:
        return (self.base + DRAW_SEGMENTS) * SEGMENT

    def color(self, color: tuple, scale: float) -> tuple:
        """In the haze of the distance"""
        return fade(color, self.haze, fog_step(self.focal / scale))

    # Drawing

    def draw_sky(self) -> None:
        top = self.horizon  # The ground goes down before the horizon: haze between them
        bottom = math.ceil(self.limits[-1][1] + 45 * self.zoom)
        if bottom > top:
            self.screen.fill(self.haze, (0, top, self.width, bottom - top))
        ratio = self.sky_age / SKY_FADE
        if ratio >= 1:
            self._blit_sky(self.skies[self.sky])
            return
        self._blit_sky(self.skies[self.previous_sky])
        sky = self.skies[self.sky]
        sky.set_alpha(int(255 * ratio))
        self._blit_sky(sky)
        sky.set_alpha(None)

    def _blit_sky(self, image: pygame.Surface) -> None:
        width, height = image.get_size()
        x = int(self.turn) % width
        for left in (x - width, x):
            if left < self.width:
                self.screen.blit(image, (left, self.horizon - height))

    def merged_segments(self, min_height: float = 3.0) -> List[Tuple[int, int]]:
        """(near, far) limits of the segments, the furthest first. The thin ones are merged"""
        pieces = []
        top = DRAW_SEGMENTS
        for n in range(DRAW_SEGMENTS - 1, 0, -1):
            tall = self.limits[n][1] - self.limits[top][1] >= min_height * self.zoom
            if tall or n == 1:
                pieces.append((n, top))
                top = n
        return pieces

    def fill_ground(self, near: int, far: int, color: tuple, depth: float = 0.0):
        """The whole width of the screen. depth: below the road"""
        _, y1, scale1 = self.limits[near]
        _, y2, scale2 = self.limits[far]
        top = math.floor(y2 + depth * scale2)
        bottom = math.ceil(y1 + depth * scale1) + 1
        if top < self.height:
            self.screen.fill(color, (0, top, self.width, max(bottom - top, 1)))

    def strip(self, near: int, far: int, left: float, right: float, color) -> None:
        """Band along the road"""
        x1, y1, scale1 = self.limits[near]
        x2, y2, scale2 = self.limits[far]
        points = (
            (x1 + left * scale1, y1 + 1),
            (x1 + right * scale1, y1 + 1),
            (x2 + right * scale2, y2),
            (x2 + left * scale2, y2),
        )
        pygame.draw.polygon(self.screen, color, points)

    def quad(self, corners: Sequence[tuple], color: tuple, outline=None) -> None:
        """Polygon in the 3D world: (position, x, height) of its corners"""
        points = [self.project(*corner) for corner in corners]
        if None in points:
            return
        if max(p[0] for p in points) < 0 or min(p[0] for p in points) > self.width:
            return
        color = self.color(color, points[0][2])
        flat = [point[:2] for point in points]
        pygame.draw.polygon(self.screen, color, flat)
        if outline:
            width = max(1, round(0.14 * points[0][2]))
            outline = self.color(outline, points[0][2])
            pygame.draw.lines(self.screen, outline, True, flat, width)

    def paint(self, points: Sequence[tuple], start: float, end: float, color: tuple):
        """Detailed shape between two positions: (position, x, height) of its points.

        Faster than `quad`, for a short straight part of the road
        """
        near, far = self.project(start), self.project(end)
        if near is None or far is None:
            return
        x1, y1, scale1 = near
        x2, y2, scale2 = far
        inverse, change = 1 / scale1, (1 / scale2 - 1 / scale1) / (end - start)
        slope = 1 / ((scale2 - scale1) or 1.0)
        flat = []
        for position, x, height in points:
            scale = 1 / (inverse + change * max(position - start, 0.0))
            ratio = (scale - scale1) * slope
            flat.append(
                (
                    x1 + (x2 - x1) * ratio + x * scale,
                    y1 + (y2 - y1) * ratio - height * scale,
                )
            )
        pygame.draw.polygon(self.screen, self.color(color, scale1), flat)

    def draw_sprite(
        self, sprite: FadingSprite, position: float, x=0.0, height=0.0, nearest=17.0
    ) -> None:
        projection = self.project(position, x, height)
        if projection and projection[2] < self.focal / nearest:
            sprite.draw(self.screen, *projection, self.focal)

    def draw_house(self, house: "House", position: float, lit: bool) -> None:
        """Along the road: a real volume, to feel the speed"""
        start = max(position, self.first + 1)
        end = min(position + house.length, self.last - 1)
        if end - start < 1:
            return
        side, inner, wall, top = house.side, house.x, house.color, house.height
        outer = inner + side * house.depth
        middle = (inner + outer) / 2
        ridge = top + house.roof_height
        distance = start - self.base * SEGMENT
        shade = mix(wall, (70, 60, 120), 0.22)
        if start == position:  # Gable
            corners = [(start, inner, 0), (start, inner, top), (start, middle, ridge)]
            corners += [(start, outer, top), (start, outer, 0)]
            self.quad(corners, shade)
        roof = [(start, inner - side * 0.8, top - 0.5), (end, inner - side * 0.8, top)]
        roof += [(end, middle, ridge), (start, middle, ridge)]
        self.quad(roof, house.roof)
        facade = [(start, inner, 0), (end, inner, 0), (end, inner, top)]
        self.quad([*facade, (start, inner, top)], wall)
        if distance > WINDOWS_END:
            return
        glass = (255, 226, 140) if lit else (150, 196, 226)
        step = house.length / house.columns
        for column in range(house.columns):
            a = position + (column + 0.25) * step
            b = a + 0.5 * step
            if a < start:
                continue
            near, far = self.project(a, inner), self.project(b, inner)
            if near is None or far is None:
                continue
            if max(near[0], far[0]) < 0 or min(near[0], far[0]) > self.width:
                continue
            for row in range(house.floors - bool(house.shop)):
                self._draw_window(near, far, top - 4.2 - 5 * row, glass)
        if house.shop:
            self._draw_shop(house, position, start, glass, distance)

    def _draw_window(self, near: tuple, far: tuple, height: float, glass) -> None:
        """near, far: projections of its sides, on the ground"""
        x1, y1, scale1 = near
        x2, y2, scale2 = far
        layers = [(0.0, glass)]
        if scale1 > self.focal / FRAMES_END:
            layers.insert(0, (0.3, (255, 250, 240)))
        for border, color in layers:
            low, high = height - border, height + 2.5 + border
            dx = border * (x2 - x1) / 2.5
            points = [(x1 - dx, y1 - low * scale1), (x2 + dx, y2 - low * scale2)]
            points += [(x2 + dx, y2 - high * scale2), (x1 - dx, y1 - high * scale1)]
            pygame.draw.polygon(self.screen, self.color(color, scale1), points)

    def _draw_shop(self, house, position, start, glass, distance: float) -> None:
        """Window of the shop, under a striped awning"""
        a, b = max(position + 1.5, start), position + house.length - 1.5
        if b <= a:
            return
        x, out = house.x, house.x - 2.2 * house.side
        self.quad([(a, x, 0.8), (b, x, 0.8), (b, x, 4.2), (a, x, 4.2)], glass)
        stripes = 6 if distance < 85 else 1
        for index in range(stripes):
            c = a + (b - a) * index / stripes
            d = a + (b - a) * (index + 1) / stripes
            color = WHITE if index % 2 else house.shop
            self.quad([(c, out, 4.3), (d, out, 4.3), (d, x, 6), (c, x, 6)], color)


class House:
    def __init__(self, side: int, x: float, length: float, rng, colors, roofs, shops):
        """x: distance between the facade and the center of the road"""
        self.side, self.x = side, side * x
        self.length = length
        self.depth = rng.uniform(11, 14)
        self.floors = rng.choice((2, 3, 3))
        self.height = 2.2 + 5 * self.floors
        self.roof_height = rng.uniform(3.5, 6)
        self.color = rng.choice(colors)
        self.roof = rng.choice(roofs)
        self.columns = max(2, round(length / 5))
        self.shop: Optional[tuple] = rng.choice(shops) if shops else None

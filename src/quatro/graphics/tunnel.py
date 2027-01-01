"""Magic tunnel between two worlds, and the little star who travels with the player."""

import math
import random
from functools import lru_cache
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.canvas import Canvas

NUM_RINGS = 15
NUM_STARS = 70
DEPTH = 1.27  # Ratio between the sizes of two rings
LIGHT = (255, 250, 236)
HOLE = (255, 0, 254)  # Transparent color of the masks
STAR_COLORS = [(255, 255, 255), (255, 236, 150), (255, 190, 236), (170, 230, 255)]


def rainbow(angle: float, light: float = 1.0) -> Tuple[int, int, int]:
    """Soft color. angle: in turns"""
    return tuple(
        int(light * (168 + 87 * math.cos(2 * math.pi * (angle - shift))))
        for shift in (0.0, 1 / 3, 2 / 3)
    )


PALETTE = [(112, 72, 214), (196, 84, 214), (255, 122, 184), (110, 130, 246)]


def tunnel_color(position: float, depth: float) -> Tuple[int, int, int]:
    """Goes through the palette, darker on the sides and bright at the end"""
    index, ratio = divmod(position % 1.0 * len(PALETTE), 1.0)
    first, second = (PALETTE[(int(index) + k) % len(PALETTE)] for k in (0, 1))
    light = max(depth, 0.0) ** 1.6
    shade = 0.34 + 0.75 * min(max(depth, 0.0) * 1.5, 1.0)
    return tuple(
        int(min(255, shade * (a + (b - a) * ratio)) * (1 - light) + white * light)
        for a, b, white in zip(first, second, LIGHT)
    )


@lru_cache(maxsize=360)
def flower(angle: int) -> List[Tuple[float, float]]:
    """Outline with 8 petals, radius close to 1"""
    points = []
    for step in range(0, 360, 5):
        radius = 0.93 + 0.085 * abs(math.sin(math.radians(4 * step)))
        point = pygame.Vector2(radius, 0).rotate(step + angle % 45)
        points.append((point.x, point.y))
    return points


class Tunnel:
    def __init__(self, size: Sequence[int]):
        self.width, self.height = size
        self.zoom = self.height / 1280
        self.time = 0.0
        self.position = 0.0
        self.speed = 1.0
        # Direction, distance from 0 to 1, color
        self.stars: List[list] = [
            [
                random.uniform(0, 2 * math.pi),
                random.random(),
                random.choice(STAR_COLORS),
            ]
            for _ in range(NUM_STARS)
        ]

    @property
    def center(self) -> pygame.Vector2:
        return pygame.Vector2(self.width / 2, 0.47 * self.height)

    def update(self, dt: float, speed: float) -> None:
        """speed: 1 when nothing happens"""
        self.time += dt
        self.speed += (speed - self.speed) * min(1.0, 2.5 * dt)
        self.position += 1.6 * self.speed * dt
        for star in self.stars:
            star[1] += (0.05 + 0.5 * star[1]) * self.speed * dt
            if star[1] > 1:
                star[0], star[1] = random.uniform(0, 2 * math.pi), 0.06

    def draw(self, screen: pygame.Surface, hidden: float = 0.0) -> None:
        """hidden: radius of the middle, when something else covers it"""
        turn, ahead = divmod(self.position, 1.0)
        largest = 0.62 * math.hypot(self.width, self.height)
        center = self.center
        for index in range(NUM_RINGS):
            radius = largest * DEPTH ** (ahead - index)
            if radius < 0.8 * hidden:
                break
            # The rings are further and further: they move more on the sides
            sway = 0.055 * (1 - radius / largest) * self.width if index else 0.0
            x = center.x + sway * math.sin(self.time * 0.7 + index * 0.35)
            y = center.y + sway * math.cos(self.time * 0.5 + index * 0.3)
            color = tunnel_color((index - turn) * 0.11, (index - ahead) / NUM_RINGS)
            if index == 0:
                screen.fill(color)
                continue
            # Flowers, which turn slowly
            angle = 9 * (index - turn) + 8 * self.time
            points = [
                (x + radius * px, y + radius * py) for px, py in flower(round(angle))
            ]
            pygame.draw.polygon(screen, color, points)
        self._draw_stars(screen, largest)

    def _draw_stars(self, screen: pygame.Surface, largest: float) -> None:
        for angle, distance, color in self.stars:
            direction = pygame.Vector2(math.cos(angle), math.sin(angle))
            far = distance**2 * largest * 1.3 + 60 * self.zoom
            point = self.center + direction * far
            length = (4 + 26 * distance * self.speed) * self.zoom
            width = max(1, round((2 + 6 * distance) * self.zoom))
            pygame.draw.line(screen, color, point, point + direction * length, width)


class Iris:
    """Draws an image around a circular hole, with a bright border"""

    def __init__(self, size: Sequence[int]):
        self.layer = pygame.Surface(size)
        self.layer.set_colorkey(HOLE)

    def cover(self, screen: pygame.Surface, center, radius: float, color) -> None:
        """Only keep the circle of the screen, the layer is drawn around it"""
        pygame.draw.circle(self.layer, HOLE, center, max(radius, 1))
        screen.blit(self.layer, (0, 0))
        zoom = screen.get_height() / 1280
        for grow, tint in ((16, color), (4, LIGHT)):
            width = max(2, round(13 * zoom))
            pygame.draw.circle(screen, tint, center, radius + grow * zoom, width)


@lru_cache(maxsize=40)
def create_star(size: int, angle: int, happy: bool = False) -> pygame.Surface:
    """Little star with a face"""
    canvas = Canvas(2 * size, 2 * size, (150, 84, 30), max(2, size // 16))
    points = []
    for index in range(10):
        radius = 0.86 * size if index % 2 == 0 else 0.5 * size
        point = pygame.Vector2(0, -radius).rotate(36 * index + angle)
        points.append((point.x, point.y))
    canvas.polygon(points, (255, 222, 84))
    canvas.ellipse(
        -0.12 * size, -0.12 * size, 0.7 * size, 0.6 * size, (255, 240, 150), 0, False
    )
    for side in (-1, 1):
        x = side * 0.17 * size
        canvas.ellipse(x, -0.03 * size, 0.12 * size, 0.2 * size, (60, 40, 60), 0, False)
        canvas.ellipse(
            x + 0.02 * size, -0.07 * size, 0.05 * size, 0.07 * size, LIGHT, 0, False
        )
        canvas.ellipse(
            1.8 * x, 0.13 * size, 0.14 * size, 0.08 * size, (255, 160, 130), 0, False
        )
    height = 0.2 if happy else 0.09
    canvas.ellipse(0, 0.17 * size, 0.18 * size, height * size, (190, 70, 70), 0, False)
    return canvas.get()


class Companion:
    """The star follows the player, with sparkles behind it"""

    def __init__(self, size: Sequence[int]):
        self.width, self.height = size
        self.zoom = self.height / 1280
        # Immediately visible: starting the camera may freeze the first image
        self.position = pygame.Vector2(self.width / 2, 0.8 * self.height)
        self.time = 0.0

    def update(self, dt: float, target: Sequence[float]) -> None:
        self.time += dt
        move = pygame.Vector2(target) - self.position
        self.position += move * min(1.0, 4 * dt)

    def draw(self, screen: pygame.Surface, happy: bool = False) -> None:
        angle = 4 * round(3 * math.sin(self.time * 2.6))
        image = create_star(round(92 * self.zoom), angle, happy)
        y = self.position.y + 12 * self.zoom * math.sin(self.time * 3.4)
        screen.blit(image, image.get_rect(center=(self.position.x, y)))

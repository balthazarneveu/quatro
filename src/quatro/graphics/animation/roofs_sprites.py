"""Images of the old town: sky, distant monuments, houses, things between the roofs."""

import math
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.animation.snow_sprites import blur, create_light, finish, scaled
from quatro.graphics.animation.unicorn_sprites import mix
from quatro.graphics.canvas import vertical_gradient

Vector = pygame.Vector2
Color = Sequence[int]

WIDTH, HEIGHT = 720, 1280
SMOOTH = 2
WHITE = (255, 255, 255)
GLOW = (255, 206, 120)  # Light of the windows


@dataclass(frozen=True)
class Mood:
    """Colors of a moment of the evening"""

    sky: Tuple[Color, ...]
    cloud: Color
    cloud_light: Color
    stars: float
    far: Tuple[Color, Color]  # Top and bottom of the silhouettes
    near: Tuple[Color, Color]
    windows: float  # Part of them which is lit
    light: Color  # Multiplies the colors of the houses


SUNSET, DUSK, NIGHT, PARTY = range(4)
MOODS = (
    Mood(
        (
            (84, 72, 150),
            (176, 92, 156),
            (246, 122, 112),
            (255, 176, 96),
            (255, 222, 140),
        ),
        (214, 106, 142),
        (255, 190, 140),
        0.0,
        ((214, 112, 124), (250, 168, 126)),
        ((136, 72, 118), (196, 104, 122)),
        0.18,
        (255, 218, 200),
    ),
    Mood(
        ((28, 30, 92), (72, 54, 138), (152, 80, 158), (232, 128, 148), (255, 180, 140)),
        (112, 70, 146),
        (214, 128, 168),
        0.45,
        ((118, 76, 146), (190, 112, 156)),
        ((74, 50, 112), (122, 76, 138)),
        0.42,
        (206, 172, 214),
    ),
    Mood(
        ((7, 10, 44), (14, 22, 76), (28, 42, 114), (54, 72, 152), (96, 110, 186)),
        (32, 44, 108),
        (70, 86, 158),
        1.0,
        ((42, 52, 122), (70, 84, 160)),
        ((24, 28, 82), (42, 50, 118)),
        0.5,
        (132, 138, 206),
    ),
    Mood(
        ((9, 12, 50), (20, 26, 86), (44, 48, 126), (96, 80, 160), (190, 120, 156)),
        (38, 46, 112),
        (96, 90, 164),
        1.0,
        ((54, 56, 128), (120, 92, 158)),
        ((30, 30, 86), (74, 58, 122)),
        1.0,
        (150, 146, 206),
    ),
)
SKY_HEIGHT = 1000
FAR_TOP, NEAR_TOP = 640, 790  # Of the silhouettes on the screen
STREET_TOP = 156  # Of the near ones: no more sky below
CITY_WIDTH = 1440  # Then they repeat


# ------------------------------------------------------------------------ sky


def create_sky(mood: Mood, width: int, height: int) -> pygame.Surface:
    rng = random.Random(6)
    image = pygame.Surface((2 * WIDTH, 2 * SKY_HEIGHT))
    image.blit(vertical_gradient(2 * WIDTH, 2 * SKY_HEIGHT, mood.sky), (0, 0))
    for _ in range(260):
        x, y = rng.uniform(0, 2 * WIDTH), rng.uniform(0, 1500)
        size, light = rng.choice((1.5, 1.5, 2, 2, 3, 4)), rng.uniform(0.3, 1)
        if mood.stars:
            light *= mood.stars * (1 - 0.6 * y / 1500)
            color = mix(image.get_at((int(x), int(y))), (255, 250, 226), light)
            pygame.draw.circle(image, color, (x, y), size)
    for _ in range(11):  # Long thin clouds, lit from below
        x, y = rng.uniform(0, 2 * WIDTH), rng.uniform(420, 1400)
        length = rng.uniform(260, 620)
        sky = image.get_at((0, int(y)))[:3]
        for dy, tint in ((0, mood.cloud), (9, mood.cloud_light)):
            for k in range(7):
                ratio = (k + 0.5) / 7
                thick = 34 * math.sin(math.pi * ratio) * (0.6 if dy else 1) + 6
                center = x + (ratio - 0.5) * length, y + dy + 5 * math.sin(k * 2.1 + x)
                rect = pygame.Rect(0, 0, length * 0.34, thick)
                rect.center = center
                pygame.draw.ellipse(image, mix(sky, tint, 0.62), rect)
    return pygame.transform.smoothscale(image, (width, height)).convert()


def create_moon(radius: float) -> pygame.Surface:
    """Full moon, and its halo"""
    size = round(2.9 * radius)
    image = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)
    steps = 40
    for step in range(steps):
        ratio = 1 - step / steps
        alpha = round(92 * (1 - ratio) ** 2)
        reach = 2 * radius * (0.98 + 0.45 * ratio)
        pygame.draw.circle(image, (255, 236, 190, alpha), (size, size), reach)
    center, full = Vector(size, size), 2 * radius
    disc = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(disc, (255, 246, 216), center, full)
    for x, y, r in (
        (-0.34, -0.3, 0.3),
        (-0.06, -0.42, 0.2),
        (0.24, -0.22, 0.24),
        (0.4, 0.06, 0.17),
        (-0.44, 0.1, 0.2),
        (-0.16, 0.42, 0.15),
        (0.12, 0.52, 0.1),
        (0.02, -0.08, 0.13),
    ):
        pygame.draw.circle(
            disc, (240, 224, 190), center + Vector(x, y) * full, r * full
        )
    soft = blur(disc, 0.035 * full)
    soft.set_alpha(255)
    image.blit(soft, (0, 0))
    # Sharp edge
    edge = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(edge, WHITE, center, full)
    edge.blit(image, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    image.blit(edge, (0, 0))
    return finish(image, 0.5)


def create_sun(radius: float) -> pygame.Surface:
    size = round(5.2 * radius)
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    for step in range(46):
        ratio = 1 - step / 46
        alpha = round(78 * (1 - ratio) ** 2)
        reach = radius * (0.9 + 1.7 * ratio)
        pygame.draw.circle(image, (255, 236, 160, alpha), (size / 2, size / 2), reach)
    pygame.draw.circle(image, (255, 248, 214), (size / 2, size / 2), radius)
    return finish(image)


# ----------------------------------------------------------------------- city


class Skyline:
    """Silhouettes drawn twice bigger, with windows. y goes down from the top"""

    def __init__(self, height: int, colors: Tuple[Color, Color], lit: float, seed=0):
        self.size = CITY_WIDTH, height
        self.mask = pygame.Surface((2 * CITY_WIDTH, 2 * height), pygame.SRCALPHA)
        self.lights = []
        self.rng, self.lit, self.colors = random.Random(seed), lit, colors
        # Another one: the houses are the same whatever the lights
        self.window_rng = random.Random(seed)

    def polygon(self, points) -> None:
        for shift in (-CITY_WIDTH, 0, CITY_WIDTH):
            moved = [(2 * (x + shift), 2 * y) for x, y in points]
            pygame.draw.polygon(self.mask, WHITE, moved)

    def box(self, x, top, width, bottom=None) -> None:
        bottom = self.size[1] if bottom is None else bottom
        right = x + width
        self.polygon([(x, top), (right, top), (right, bottom), (x, bottom)])

    def windows(self, x, top, width, rows, step, size) -> None:
        columns = int((width - size) / step)
        margin = (width - (columns - 1) * step) / 2
        for row in range(rows):
            for column in range(columns):
                luck = self.window_rng.random()
                light = self.window_rng.uniform(0.45, 1)
                if luck < self.lit:
                    point = x + margin + column * step, top + row * step * 1.35
                    self.lights.append((*point, size, light))

    def house(self, x, top, width, roof, windows=4, size=5) -> None:
        """Pointed or flat roof, with a chimney"""
        edge = top + roof
        self.box(x, edge, width)
        kind = self.rng.randrange(3)
        if kind == 0:
            self.polygon([(x - 4, edge), (x + width / 2, top), (x + width + 4, edge)])
        else:
            inset = width * 0.2
            points = [(x - 4, edge), (x + inset, top), (x + width - inset, top)]
            self.polygon(points + [(x + width + 4, edge)])
        chimney = x + width * self.rng.uniform(0.2, 0.7)
        self.box(chimney, top - 12, width * 0.1, edge)
        self.windows(x, edge + 14, width, windows, 3.2 * size, size)

    def finish(self, zoom: float) -> pygame.Surface:
        width, height = self.mask.get_size()
        shade = vertical_gradient(width, height, self.colors).convert_alpha()
        self.mask.blit(shade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        top = self.colors[0]
        for x, y, size, light in self.lights:
            color = mix(top, GLOW, light)
            rect = pygame.Rect(2 * x - size, 2 * y, 2 * size, 2.7 * size)
            pygame.draw.rect(self.mask, color, rect, border_radius=round(0.6 * size))
        size = round(CITY_WIDTH * zoom), round(self.size[1] * zoom)
        return scaled(self.mask, size).convert_alpha()


def create_far_city(mood: Mood, zoom: float) -> pygame.Surface:
    """Monuments on the horizon"""
    city = Skyline(300, mood.far, 0.75 * mood.windows, 2)
    rng = city.rng
    x = -10
    while x < CITY_WIDTH:
        width = rng.uniform(44, 84)
        city.house(x, rng.uniform(150, 196), width, rng.uniform(14, 30), 5, 3.4)
        x += width * 0.94
    _add_cathedral(city, 250)
    _add_dome(city, 700)
    _add_bell_tower(city, 980)
    _add_iron_tower(city, 1240)
    return city.finish(zoom)


def _add_cathedral(city: Skyline, x: float) -> None:
    for side in (-1, 1):
        left = x + side * 34 - 15
        city.box(left, 78, 30)
        city.polygon([(left - 3, 78), (left + 15, 14), (left + 33, 78)])
        city.windows(left, 96, 30, 2, 13, 4)
    city.box(x - 40, 112, 190)
    city.polygon([(x - 26, 114), (x + 16, 86), (x + 128, 86), (x + 150, 114)])
    city.polygon([(x + 84, 88), (x + 90, 34), (x + 96, 88)])
    city.windows(x + 24, 124, 124, 1, 16, 6)


def _add_dome(city: Skyline, x: float) -> None:
    points = [
        (x + 58 * math.cos(k * math.pi / 20), 104 - 66 * math.sin(k * math.pi / 20))
        for k in range(21)
    ]
    city.polygon(points)
    city.box(x - 62, 102, 124)
    city.box(x - 90, 134, 180)
    city.box(x - 11, 20, 22, 42)
    city.polygon([(x - 13, 21), (x, 0), (x + 13, 21)])
    city.windows(x - 62, 110, 124, 1, 15, 5)
    city.windows(x - 90, 146, 180, 2, 18, 5)


def _add_bell_tower(city: Skyline, x: float) -> None:
    city.box(x - 19, 62, 38)
    city.box(x - 24, 58, 48, 66)
    city.polygon([(x - 21, 58), (x, 4), (x + 21, 58)])
    if city.lit > 0.3:  # Clock
        city.lights.append((x, 78, 9, 1.0))
    city.windows(x - 19, 112, 38, 3, 14, 4)


def _add_iron_tower(city: Skyline, x: float) -> None:
    """Curved legs"""
    for side in (-1, 1):
        outer, inner = [], []
        for step in range(13):
            ratio = step / 12
            y = 22 + 200 * ratio
            half = 4 + 54 * ratio**2.2
            outer.append((x + side * half, y))
            inner.append((x + side * max(half - 5 - 13 * ratio, 0), y))
        city.polygon(outer + inner[::-1])
    for y, half in ((96, 14), (150, 27)):
        city.box(x - half, y, 2 * half, y + 8)
    for k in range(9):  # Lattice
        y = 30 + 20 * k
        half = 4 + 54 * ((y - 22) / 200) ** 2.2
        city.box(x - half, y, 2 * half, y + 2)
    city.polygon([(x - 3, 26), (x, 0), (x + 3, 26)])


def create_near_city(mood: Mood, zoom: float) -> pygame.Surface:
    """Roofs of the next streets"""
    city = Skyline(HEIGHT - NEAR_TOP, mood.near, 0.8 * mood.windows, 9)
    rng = city.rng
    x = -20
    while x < CITY_WIDTH:
        width = rng.uniform(104, 176)
        city.house(x, rng.uniform(18, 92), width, rng.uniform(30, 58), 8, 9)
        x += width * 0.97
    return city.finish(zoom)


# --------------------------------------------------------------------- houses

ROOM = 190  # Above the roof, in the images: chimneys, weather vanes
ROOF_HEIGHT, OVERHANG = 124, 20
HOUSE_BOTTOM = 470  # Below the top of the roof
WALLS = (
    (250, 222, 180),
    (240, 176, 150),
    (176, 204, 210),
    (246, 206, 130),
    (226, 190, 204),
)
ROOFS = ((206, 98, 74), (116, 116, 156), (186, 84, 84), (98, 134, 146), (214, 122, 76))
SHUTTERS = (
    (70, 136, 150),
    (122, 88, 130),
    (70, 120, 92),
    (172, 76, 76),
    (74, 100, 160),
)
BRICK, STONE, METAL = (190, 104, 84), (226, 212, 200), (84, 84, 112)


class HouseDrawing:
    """Two layers: the house in the light of the day, and its lights.

    x = 0 on the left of the roof, y = 0 on the top of the roof, going down
    """

    def __init__(self, width: float, design: int):
        self.width, self.design = width, design
        size = (width + 2 * OVERHANG + 8) * SMOOTH, (ROOM + HOUSE_BOTTOM) * SMOOTH
        self.image = pygame.Surface(size, pygame.SRCALPHA)
        self.lights = []  # Panes: (points, luck)
        self.rng = random.Random(design)
        self.roof = ROOFS[design % len(ROOFS)]
        self.wall = WALLS[design % len(WALLS)]
        self.shutter = SHUTTERS[design % len(SHUTTERS)]

    def put(self, x: float, y: float) -> Tuple[float, float]:
        return (x + OVERHANG + 4) * SMOOTH, (y + ROOM) * SMOOTH

    def polygon(self, points, color) -> None:
        pygame.draw.polygon(self.image, color, [self.put(*point) for point in points])

    def box(self, x, y, width, height, color, radius=0.0) -> None:
        rect = pygame.Rect(self.put(x, y), (width * SMOOTH, height * SMOOTH))
        pygame.draw.rect(self.image, color, rect, border_radius=round(radius * SMOOTH))

    def circle(self, x, y, radius, color) -> None:
        pygame.draw.circle(self.image, color, self.put(x, y), radius * SMOOTH)

    def line(self, points, color, width) -> None:
        points = [self.put(*point) for point in points]
        pygame.draw.lines(self.image, color, False, points, round(width * SMOOTH))

    def pane(self, points) -> None:
        """Part of a window"""
        self.polygon(points, (92, 112, 156))
        self.lights.append(([self.put(*point) for point in points], self.rng.random()))

    # Parts

    def draw(self) -> None:
        self._draw_wall()
        self._draw_chimneys()
        self._draw_roof()

    def _draw_wall(self) -> None:
        top, width, dark = ROOF_HEIGHT, self.width, mix(self.wall, (120, 80, 130), 0.5)
        height = HOUSE_BOTTOM - top
        for step in range(40):  # Darker near the street
            y = top + height * step / 40
            color = mix(self.wall, dark, (step / 40) ** 1.2)
            self.box(0, y, width, height / 40 + 1, color)
        for _ in range(round(width / 26)):  # A few visible bricks
            x, y = self.rng.uniform(10, width - 30), self.rng.uniform(
                top + 30, top + 320
            )
            self.box(x, y, self.rng.uniform(12, 20), 6, mix(self.wall, BRICK, 0.3), 2)
        self.box(0, top, width, 20, mix(self.wall, (110, 70, 120), 0.45))  # Shadow
        for x in (0, width - 12):  # Stones of the corners
            for k in range(11):
                wide = 18 if k % 2 else 12
                left = x if x == 0 else width - wide
                self.box(
                    left, top + 22 + k * 30, wide, 27, mix(self.wall, STONE, 0.6), 3
                )
        count = round(width / 132)
        step = width / count
        for row in range(2):
            for index in range(count):
                x = step * (index + 0.5)
                self._draw_window(x, top + 52 + 148 * row, (index + row) % 3)
        self.box(-4, top + 186, width + 8, 8, mix(self.wall, STONE, 0.7), 2)

    def _draw_window(self, x: float, y: float, style: int) -> None:
        frame = mix(self.wall, WHITE, 0.65)
        self.box(x - 27, y - 6, 54, 86, frame, 5)
        for side in (-1, 1):
            for row in range(2):
                left = x - 20 if side < 0 else x + 2
                top = y + 37 * row
                points = [(left, top), (left + 18, top)]
                self.pane(points + [(left + 18, top + 33), (left, top + 33)])
            left = x - 54 if side < 0 else x + 29
            self.box(left, y - 4, 25, 82, mix(self.shutter, (40, 30, 70), 0.3), 3)
            self.box(left + 1, y - 3, 22, 79, self.shutter, 3)
            for k in range(8):
                line = mix(self.shutter, (40, 30, 70), 0.28)
                self.box(left + 4, y + 4 + 9 * k, 16, 3, line)
        self.box(x - 32, y + 79, 64, 7, frame, 2)
        if style == 0:  # Flowers
            self.box(x - 27, y + 70, 54, 13, (168, 96, 78), 3)
            for k in range(9):
                leaf = self.rng.choice(((94, 158, 98), (70, 132, 92)))
                self.circle(x - 25 + 6.2 * k, y + 67 + self.rng.uniform(-3, 3), 6, leaf)
            for k in range(8):
                color = self.rng.choice(((255, 110, 130), (255, 214, 110), WHITE))
                self.circle(
                    x - 23 + 6.6 * k, y + 64 + self.rng.uniform(-5, 4), 3.4, color
                )
        elif style == 1:  # Small balcony
            for k in range(8):
                self.box(x - 29 + 8 * k, y + 52, 2.4, 29, METAL)
            self.box(x - 33, y + 50, 66, 4, METAL, 2)

    def _draw_roof(self) -> None:
        width, roof, rng = self.width, self.roof, self.rng
        dark = mix(roof, (70, 40, 90), 0.42)

        def edge(y):
            return OVERHANG * y / ROOF_HEIGHT

        outline = [(0, 0), (width, 0), (width + OVERHANG, ROOF_HEIGHT)]
        self.polygon(outline + [(-OVERHANG, ROOF_HEIGHT)], dark)
        rows = 7
        for row in reversed(range(rows)):  # Round tiles, one row above the other
            y = 4 + row * (ROOF_HEIGHT - 6) / rows
            high = ROOF_HEIGHT / rows
            left, right = -edge(y + high), width + edge(y + high)
            size = 21.0
            count = round((right - left) / size)
            size = (right - left) / count
            for k in range(count):
                x = left + k * size
                tone = rng.uniform(-0.16, 0.14) - 0.1 * (row / rows)
                target = (70, 40, 90) if tone < 0 else (255, 226, 180)
                color = mix(roof, target, abs(tone))
                self.box(x + 0.5, y - 5, size - 1, high + 6, dark, 7)
                self.box(x + 1, y - 5, size - 2, high + 4, color, 7)
        # Ridge, lit by the sky: this is where the cats run
        light = mix(roof, (255, 236, 206), 0.42)
        self.box(-7, -3, width + 14, 15, dark, 6)
        count = round(width / 34)
        for k in range(count):
            size = (width + 10) / count
            self.box(-5 + k * size, -3, size - 1.5, 11, light, 5)
            self.box(-5 + k * size + 2, -2, size - 6, 3.4, mix(light, WHITE, 0.45), 2)
        gutter = mix(METAL, WHITE, 0.25)
        self.box(-OVERHANG - 3, ROOF_HEIGHT - 3, width + 2 * OVERHANG + 6, 8, gutter, 4)
        x = 60 + rng.uniform(0, 30)
        style = self.design
        while x < width - 70:
            if style % 2:
                self._draw_skylight(x)
            else:
                self._draw_dormer(x)
            style += 1
            x += rng.uniform(128, 190)

    def _draw_skylight(self, x: float) -> None:
        for grow, color in ((5, METAL), (2.5, mix(METAL, WHITE, 0.5))):
            points = [(x - 20 - grow, 34 - grow), (x + 20 + grow, 34 - grow)]
            points += [(x + 23 + grow, 84 + grow), (x - 23 - grow, 84 + grow)]
            self.polygon(points, color)
        for left, right, low_left, low_right in ((-20, -1, -23, -1), (1, 20, 1, 23)):
            points = [(x + left, 34), (x + right, 34)]
            self.pane(points + [(x + low_right, 84), (x + low_left, 84)])

    def _draw_dormer(self, x: float) -> None:
        """Small window with its own roof"""
        front = mix(self.wall, WHITE, 0.3)
        self.box(x - 24, 42, 48, 62, mix(front, (110, 70, 120), 0.35))
        self.box(x - 24, 42, 44, 62, front)
        self.pane([(x - 14, 54), (x - 1, 54), (x - 1, 94), (x - 14, 94)])
        self.pane([(x + 1, 54), (x + 14, 54), (x + 14, 94), (x + 1, 94)])
        self.polygon(
            [(x - 34, 48), (x, 20), (x + 34, 48), (x + 26, 50), (x - 26, 50)],
            mix(self.roof, (70, 40, 90), 0.35),
        )
        self.line([(x - 33, 46), (x, 20), (x + 33, 46)], mix(self.roof, WHITE, 0.35), 4)
        self.box(x - 28, 102, 56, 5, mix(front, WHITE, 0.5), 2)

    def _draw_chimneys(self) -> None:
        """Behind the ridge: the cats run in front of them"""
        width, design = self.width, self.design
        for index, ratio in enumerate((0.16, 0.56, 0.84)):
            x = width * (ratio + 0.03 * ((design * 7 + index * 3) % 5 - 2) / 2)
            kind = (design + index) % 5
            if kind in (0, 2):
                self._draw_chimney(x, 62 if kind else 46, 2 + kind // 2)
            elif kind == 1:
                self._draw_vane(x)
            elif kind == 3:
                self._draw_antenna(x)
            else:
                self._draw_tank(x)

    def _draw_chimney(self, x: float, height: float, pots: int) -> None:
        half = 11 * pots
        self.box(x - half, -height, 2 * half, height + 10, BRICK)
        for row in range(int(height / 8) + 1):
            for k in range(pots * 2):
                left = x - half + 11 * k + (5 if row % 2 else 0)
                if left + 9 <= x + half:
                    tone = mix(BRICK, (255, 200, 160), self.rng.uniform(0.05, 0.3))
                    self.box(left + 1, -height + 8 * row + 1, 9, 6, tone, 1)
        self.box(x + half - 7, -height, 7, height + 10, mix(BRICK, (70, 40, 90), 0.35))
        self.box(x - half - 4, -height - 6, 2 * half + 8, 9, STONE, 2)
        for k in range(pots):
            left = x - half + 22 * k + 4
            self.box(left, -height - 24, 14, 20, (206, 122, 92), 3)
            self.box(left - 2, -height - 26, 18, 6, (226, 148, 112), 3)

    def _draw_vane(self, x: float) -> None:
        """Rooster above an arrow"""
        self.box(x - 2, -104, 4, 110, METAL)
        self.line([(x - 26, -78), (x + 26, -78)], METAL, 3.4)
        self.polygon([(x + 24, -86), (x + 38, -78), (x + 24, -70)], METAL)
        self.polygon([(x - 24, -78), (x - 36, -87), (x - 36, -69)], METAL)
        bird = [(-24, -128), (-15, -113), (-3, -116), (7, -134), (13, -137), (20, -130)]
        bird += [(15, -127), (12, -110), (2, -101), (-12, -101), (-21, -110)]
        self.polygon([(x + a, b) for a, b in bird], METAL)
        self.circle(x, -92, 4.5, METAL)

    def _draw_antenna(self, x: float) -> None:
        self.box(x - 1.6, -92, 3.2, 98, METAL)
        for k, half in enumerate((24, 20, 16, 12)):
            self.line([(x - half, -88 + 11 * k), (x + half, -88 + 11 * k)], METAL, 2.6)

    def _draw_tank(self, x: float) -> None:
        """Water tower made of wood"""
        for side in (-1, 1):
            self.line([(x + side * 30, 4), (x + side * 22, -48)], METAL, 4)
            self.line([(x + side * 28, -4), (x - side * 24, -42)], METAL, 2.4)
        wood = (176, 126, 96)
        for k in range(8):
            tone = mix(wood, (70, 40, 90), 0.06 * k)
            self.box(x - 36 + 9 * k, -116, 9.5, 70, tone)
            self.box(x - 36 + 9 * k, -116, 1.4, 70, mix(wood, (70, 40, 90), 0.4))
        for y in (-104, -60):
            self.box(x - 38, y, 76, 4, METAL)
        self.box(x - 40, -50, 80, 6, METAL, 2)
        self.polygon([(x - 44, -114), (x, -150), (x + 44, -114)], (122, 96, 126))
        self.polygon([(x - 44, -114), (x, -150), (x - 10, -114)], (162, 130, 150))


@lru_cache(maxsize=6)
def draw_house(width: int, design: int, zoom: float) -> Tuple[pygame.Surface, list]:
    """In the light of the day, and its windows"""
    drawing = HouseDrawing(width, design)
    drawing.draw()
    scale = zoom / SMOOTH
    size = [side * scale for side in drawing.image.get_size()]
    windows = [
        ([(x * scale, y * scale) for x, y in points], luck)
        for points, luck in drawing.lights
    ]
    return scaled(drawing.image, size).convert_alpha(), windows


def create_house(
    width: int, design: int, light: Color, lit: float, zoom: float
) -> pygame.Surface:
    """A house at some moment of the evening. lit: part of the windows with a light"""
    image, windows = draw_house(width, design, zoom)
    image = image.copy()
    size = image.get_size()
    image.fill((*light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    lights = pygame.Surface(size, pygame.SRCALPHA)
    for index, (points, _) in enumerate(windows):
        luck = windows[index // 4 * 4][1]  # The same for the whole window
        if luck < lit:
            pygame.draw.polygon(lights, GLOW, points)
            top = [(x, y + (points[-1][1] - y) * 0.55) for x, y in points]
            pygame.draw.polygon(lights, (255, 232, 168), top)
    halo = blur(lights, 13 * zoom)
    halo.fill((255, 190, 100, 130), special_flags=pygame.BLEND_RGBA_MULT)
    mask = image.copy()  # No light outside the house
    image.blit(halo, (0, 0))
    image.blit(lights, (0, 0))
    mask.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    # Darkness of the street
    shade = mix(light, (40, 30, 90), 0.5)
    low = round(150 * zoom)
    fade = vertical_gradient(size[0], low, (WHITE, mix(shade, (0, 0, 0), 0.25)))
    rect = (0, size[1] - low)
    image.blit(fade.convert(), rect, special_flags=pygame.BLEND_RGB_MULT)
    image = image.convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


# --------------------------------------------------------- between the houses

STRIPES = (((236, 84, 92), (255, 244, 230)), ((70, 156, 176), (255, 246, 226)))
STRIPES += (((250, 176, 70), (255, 248, 232)),)


def create_awning(width: float, design: int, light: Color, zoom: float):
    """Striped cloth stretched between two houses. The top is at y = 20"""
    colors = STRIPES[design % len(STRIPES)]
    image = pygame.Surface((width * SMOOTH, 130 * SMOOTH), pygame.SRCALPHA)
    count = 10

    def top(x):
        return 20 + 88 * (x / width) * (1 - x / width)

    for k in range(count):
        xs = [width * (k + step / 6) / count for step in range(7)]
        color = colors[k % 2]
        points = [(x, top(x)) for x in xs] + [(x, top(x) + 44) for x in xs[::-1]]
        pygame.draw.polygon(image, color, [(SMOOTH * x, SMOOTH * y) for x, y in points])
        middle = xs[3], top(xs[3]) + 43
        radius = width / count / 2
        center = [SMOOTH * side for side in middle]
        pygame.draw.circle(image, color, center, SMOOTH * radius)
        upper = [(x, top(x)) for x in xs] + [(x, top(x) + 12) for x in xs[::-1]]
        upper = [(SMOOTH * x, SMOOTH * y) for x, y in upper]
        pygame.draw.polygon(image, mix(color, WHITE, 0.45), upper)
    image.fill((*light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return finish(image, zoom / SMOOTH)


def create_laundry(width: float, design: int, light: Color, zoom: float):
    """A large sheet and clothes on a line. The top is at y = 20"""
    image = pygame.Surface((width * SMOOTH, 150 * SMOOTH), pygame.SRCALPHA)

    def top(x):
        return 20 + 76 * (x / width) * (1 - x / width)

    def draw(points, color):
        pygame.draw.polygon(image, color, [(SMOOTH * x, SMOOTH * y) for x, y in points])

    line = [(SMOOTH * x, SMOOTH * top(x)) for x in range(0, round(width) + 1, 6)]
    pygame.draw.lines(image, (90, 80, 110), False, line, 2 * SMOOTH)
    left, right = width * 0.3, width * 0.72
    xs = [left + (right - left) * k / 10 for k in range(11)]
    sheet = [(x, top(x)) for x in xs]
    sheet += [(x, top(x) + 74 + 5 * math.sin(k * 1.3)) for k, x in enumerate(xs)][::-1]
    draw(sheet, (250, 246, 255))
    for k in (2, 5, 8):  # Folds
        x = xs[k]
        draw(
            [(x, top(x) + 4), (x + 5, top(x) + 70), (x - 3, top(x) + 72)],
            (214, 214, 238),
        )
    color = STRIPES[design % 3][0]
    x = width * 0.14
    y = top(x)
    shirt = [(-16, 0), (-28, 14), (-20, 22), (-14, 16), (-14, 48), (14, 48), (14, 16)]
    shirt += [(20, 22), (28, 14), (16, 0), (6, 5), (-6, 5)]
    draw([(x + a, y + b) for a, b in shirt], color)
    x = width * 0.86
    y = top(x)
    for dx in (-13, 3):  # Socks
        sock = [(0, 0), (10, 0), (10, 26), (18, 32), (14, 38), (2, 36), (0, 28)]
        draw([(x + dx + a, y + b) for a, b in sock], (255, 204, 96))
    for x in (
        left + 4,
        right - 4,
        width * 0.1,
        width * 0.18,
        width * 0.83,
        width * 0.9,
    ):
        draw(
            [
                (x, top(x) - 5),
                (x + 4, top(x) - 5),
                (x + 4, top(x) + 7),
                (x, top(x) + 7),
            ],
            BRICK,
        )
    image.fill((*light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return finish(image, zoom / SMOOTH)


def create_lantern(color: Color, lit: bool, zoom: float) -> pygame.Surface:
    """Made of paper, hanging below the rope. The top is in the middle of the image"""
    size = 72 * SMOOTH
    image = pygame.Surface((size, 2 * size), pygame.SRCALPHA)
    center = Vector(size / 2, size + 27 * SMOOTH)
    body = color if lit else mix(color, (70, 66, 120), 0.62)
    pygame.draw.line(image, (70, 60, 96), (size / 2, size), center, SMOOTH * 2)
    for k in range(7):
        ratio = k / 7
        rect = pygame.Rect(0, 0, 38 * SMOOTH * (1 - 0.86 * ratio), 34 * SMOOTH)
        rect.center = center
        light = (1 - abs(ratio - 0.5)) if not lit else ratio
        tint = mix(body, (255, 250, 214), 0.9 * light if lit else 0.12 * (k % 2))
        pygame.draw.ellipse(image, tint, rect)
    for side in (-1, 1):
        rect = pygame.Rect(0, 0, 16 * SMOOTH, 5 * SMOOTH)
        rect.center = center + Vector(0, side * 17 * SMOOTH)
        pygame.draw.rect(image, mix(body, (60, 40, 80), 0.5), rect, border_radius=4)
    return finish(image, zoom / SMOOTH)


def create_star(size: float) -> List[pygame.Surface]:
    """Golden star turning on itself"""
    images = []
    for step in range(6):
        side = round(2 * size * SMOOTH)
        image = pygame.Surface((side, side), pygame.SRCALPHA)
        for radius, color in (
            (1.0, (255, 250, 214)),
            (0.82, (255, 214, 92)),
            (0.44, (255, 244, 180)),
        ):
            points = []
            for k in range(10):
                reach = 0.94 * size * SMOOTH * radius * (1 if k % 2 == 0 else 0.5)
                point = Vector(0, -reach).rotate(36 * k + 12 * step)
                points.append(point + (side / 2, side / 2))
            pygame.draw.polygon(image, color, points)
        images.append(finish(image, 1 / SMOOTH))
    return images


def create_bird(flap: float, light: Color, zoom: float) -> pygame.Surface:
    """Pigeon flying away to the right. flap: -1 to 1, None when it is sitting"""
    image = pygame.Surface((90 * SMOOTH, 80 * SMOOTH), pygame.SRCALPHA)

    def polygon(points, color):
        points = [((45 + x) * SMOOTH, (40 + y) * SMOOTH) for x, y in points]
        pygame.draw.polygon(image, color, points)

    def oval(x, y, a, b, color):
        rect = pygame.Rect(0, 0, 2 * a * SMOOTH, 2 * b * SMOOTH)
        rect.center = (45 + x) * SMOOTH, (40 + y) * SMOOTH
        pygame.draw.ellipse(image, color, rect)

    gray, dark = (222, 220, 236), (150, 148, 180)
    if flap is None:
        polygon([(-12, 2), (-32, 9), (-30, 14), (-8, 12)], dark)
        oval(-2, 5, 16, 10.5, gray)
        oval(-6, 5, 12, 7, dark)
        oval(11, -6, 7.5, 7.5, gray)
        polygon([(17, -8), (24, -5), (17, -3)], (255, 176, 90))
        oval(13, -7, 1.6, 1.8, (40, 34, 60))
        for x in (-4, 3):
            polygon([(x, 14), (x + 2, 14), (x + 2, 21), (x, 21)], (236, 130, 110))
    else:
        tip = -34 * flap
        polygon([(-4, 0), (-16, tip * 0.8), (4, tip * 0.5), (10, 0)], dark)
        polygon([(-12, 0), (-34, 4), (-33, 11), (-10, 6)], dark)
        oval(0, 2, 18, 8, gray)
        oval(17, -4, 7, 6.5, gray)
        polygon([(23, -5), (30, -3), (23, -1)], (255, 176, 90))
        oval(19, -5, 1.5, 1.7, (40, 34, 60))
        polygon([(-8, 2), (-20, tip), (-4, tip * 0.94), (12, 1)], WHITE)
    image.fill((*light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return finish(image, zoom / SMOOTH)


def create_halo(size: float, color: Color, strength: float) -> pygame.Surface:
    """Drawn with BLEND_RGB_ADD"""
    return create_light(round(size), mix((0, 0, 0), color, strength))


def choose_design(index: int) -> int:
    """Of a house. The same ones come back, with the same width: see WIDTHS"""
    return index if index < 3 else 3 + index % 3

"""Images of the valley: the mossy giant, its arms made of fur, the tiny town."""

import math
import random
from typing import Callable, List, Sequence, Tuple

import pygame

from quatro.graphics.animation.butterfly_sprites import (
    INK,
    WHITE,
    create_cloud,
    interpolate,
    mix,
    smooth_loop,
)
from quatro.graphics.canvas import SMOOTHING, Canvas, vertical_gradient
from quatro.graphics.depth_sprite import create_glow

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
EDGE = (28, 62, 78)  # Outline of the fur
FUR = ((36, 104, 110), (72, 160, 152), (150, 218, 186))  # Shadow to light
MOSS = ((62, 118, 58), (118, 176, 78), (196, 222, 112))
CREAM = ((196, 178, 140), (240, 226, 186), (255, 248, 222))
GOLD = (255, 214, 110)

# The time goes from the morning to the night
NUM_TIMES = 13
SKIES = (
    (0.0, ((96, 168, 226), (176, 216, 236), (255, 226, 196))),
    (0.25, ((70, 160, 236), (140, 206, 250), (222, 242, 246))),
    (0.5, ((84, 118, 206), (244, 156, 150), (255, 214, 140))),
    (0.75, ((34, 40, 112), (104, 76, 158), (226, 128, 150))),
    (1.0, ((12, 18, 62), (30, 44, 110), (70, 84, 156))),
)
LIGHTS = (  # Multiply the colors
    (0.0, (255, 246, 232)),
    (0.25, (255, 255, 255)),
    (0.5, (255, 214, 190)),
    (0.75, (168, 146, 206)),
    (1.0, (122, 136, 206)),
)
SKY_HEIGHT, LAND_TOP = 900, 740
CLIFF_TOP, CLIFF_WIDTH = 604, 92
BODY_SIZE, HEAD_SIZE = (540, 560), (370, 400)
NUM_BALLS = 7  # Sizes of the balls of fur of the arms
BALL_SIZES = (70, 48)  # Radius at the shoulder, at the wrist
FIELD, LAKE = (560, 896), (176, 876)
VILLAGE = (  # x, y of the ground, size, color of the roof
    (236, 1010, 0.9, 0),
    (300, 984, 0.84, 1),
    (432, 990, 0.86, 2),
    (494, 1018, 0.94, 0),
    (196, 1078, 1.06, 2),
    (268, 1092, 1.12, 3),
    (452, 1090, 1.1, 1),
    (532, 1086, 1.06, 3),
    (120, 1030, 0.92, 1),
    (610, 1040, 0.94, 2),
    (634, 1124, 1.16, 0),
    (88, 1126, 1.16, 3),
)
ROOFS = ((226, 92, 72), (240, 152, 62), (84, 134, 190), (190, 84, 120))
CHURCH = (364, 1030)


def time_color(stops, time: float) -> tuple:
    return interpolate(stops, time)


def tint(image: pygame.Surface, color) -> pygame.Surface:
    """Same picture in another light"""
    result = image.copy()
    result.fill(color, special_flags=pygame.BLEND_RGB_MULT)
    return result


def outline(image: pygame.Surface, width: float, color=EDGE) -> pygame.Surface:
    """Dark line around a picture, twice bigger than its final size"""
    dark = image.copy()
    dark.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    dark.fill((*color, 0), special_flags=pygame.BLEND_RGBA_ADD)
    result = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    for step in range(12):
        result.blit(dark, Vector(width, 0).rotate(30 * step))
    result.blit(image, (0, 0))
    return result


# -------------------------------------------------------------------- the giant


def paint_fur(
    size: Tuple[int, int],
    shapes: Sequence[Tuple[float, float, float, float]],
    palette_at: Callable[[float, float], tuple],
    tuft: float,
    seed: int = 1,
) -> pygame.Surface:
    """Rows of tufts, from the bottom to the top: each one covers the next.

    Args:
        shapes: ellipses (x, y, width, height) from the center of the image
        palette_at: colors (shadow, middle, light) at this place
    Returns: picture twice bigger than `size`
    """
    rng = random.Random(seed)
    image = pygame.Surface([side * SMOOTHING for side in size], pygame.SRCALPHA)
    left = min(x - w / 2 for x, _, w, _ in shapes)
    right = max(x + w / 2 for x, _, w, _ in shapes)
    top = min(y - h / 2 for _, y, _, h in shapes)
    bottom = max(y + h / 2 for _, y, _, h in shapes)
    middle = (left + right) / 2, (top + bottom) / 2
    y = bottom
    row = 0
    while y > top:
        x = left + (tuft * 0.36 if row % 2 else 0)
        while x < right:
            px, py = x + rng.uniform(-6, 6), y + rng.uniform(-5, 5)
            inside = any(
                ((px - a) / (w / 2)) ** 2 + ((py - b) / (h / 2)) ** 2 < 1
                for a, b, w, h in shapes
            )
            if inside:
                dark, normal, light = palette_at(px, py)
                across = (px - middle[0]) / (right - left) * 2
                down = (py - middle[1]) / (bottom - top) * 2
                shine = 0.52 - 0.3 * across - 0.42 * down + rng.uniform(-0.07, 0.07)
                if shine < 0.5:
                    color = mix(dark, normal, max(2 * shine, 0))
                else:
                    color = mix(normal, light, min(2 * shine - 1, 1))
                bend = across + rng.uniform(-1.3, 1.3)
                long = tuft * rng.uniform(0.95, 1.25)
                _draw_tuft(image, size, px, py, long, color, dark, bend)
            x += tuft * 0.72
        y -= tuft * 0.52
        row += 1
    return image


def _draw_tuft(image, size, x, y, tuft, color, dark, across) -> None:
    """A lock pointing down, and a bit outside"""
    x, y = (size[0] / 2 + x) * SMOOTHING, (size[1] / 2 + y) * SMOOTHING
    w, h = tuft * SMOOTHING, tuft * 1.45 * SMOOTHING
    lean = 0.22 * across * h
    for grow, tone in ((0, mix(color, dark, 0.24)), (0.13, color)):
        k = 1 - grow
        lift = -0.1 * h * (grow > 0)
        points = [
            (x - w / 2 * k, y - 0.3 * h + lift),
            (x - w * 0.3 * k, y - 0.55 * h * k + lift),
            (x + w * 0.3 * k, y - 0.55 * h * k + lift),
            (x + w / 2 * k, y - 0.3 * h + lift),
            (x + w * 0.36 * k + lean * 0.5, y + 0.2 * h * k + lift),
            (x + lean, y + 0.55 * h * k + lift),
            (x - w * 0.36 * k + lean * 0.5, y + 0.2 * h * k + lift),
        ]
        pygame.draw.polygon(image, tone, points)


def _shrink(image: pygame.Surface, width: float = 7) -> pygame.Surface:
    image = outline(image, width)
    size = [side // SMOOTHING for side in image.get_size()]
    return pygame.transform.smoothscale(image, size).convert_alpha()


def create_body() -> pygame.Surface:
    """Shoulders at 90 pixels from the top of the image. Waist-high behind the hills"""

    def palette(x, y):
        belly = (x / 128) ** 2 + ((y - 70) / 210) ** 2 < 1
        mossy = y < -150 + 46 * abs(x / 200) ** 2 + 10 * math.sin(x / 13)
        return CREAM if belly else MOSS if mossy and abs(x) > 60 else FUR

    shapes = ((0, -110, 360, 250), (0, 60, 440, 420), (0, 200, 470, 300))
    image = paint_fur(BODY_SIZE, shapes, palette, 30)
    canvas = Canvas(*BODY_SIZE, EDGE, 2)
    for x, y, color in (
        (-142, -172, (255, 150, 180)),
        (-118, -184, WHITE),
        (-164, -148, (255, 220, 110)),
        (146, -170, (190, 160, 255)),
        (122, -184, (255, 220, 110)),
    ):
        draw_flower(canvas, x, y, 7, color)
    for x, y, size in ((164, -138, 1.0), (184, -122, 0.7)):  # Mushrooms
        canvas.box(x, y, 9 * size, 18 * size, (255, 244, 224), 4)
        canvas.ellipse(x, y - 10 * size, 30 * size, 19 * size, (230, 78, 70))
        canvas.ellipse(x - 5, y - 11 * size, 6 * size, 5 * size, WHITE, 0, False)
        canvas.ellipse(x + 6, y - 9 * size, 5 * size, 4 * size, WHITE, 0, False)
    image.blit(canvas.image, (0, 0))
    return _shrink(image)


def draw_flower(canvas: Canvas, x, y, radius: float, color) -> None:
    for step in range(5):
        petal = Vector(0, -radius * 0.8).rotate(72 * step) + (x, y)
        canvas.ellipse(*petal, radius * 1.1, radius * 1.1, color, outlined=False)
    canvas.ellipse(x, y, radius, radius, (255, 206, 80), outlined=False)


HEAD_Y = 62  # Center of the head, below the center of the image
EYES = (46, 44)  # Distance to the middle, height from the center of the image


def create_head(happy: bool, blink: bool = False) -> pygame.Surface:
    """The pupils are drawn by the game. A small forest grows on its head"""

    def palette(x, y):
        face = (x / 106) ** 2 + ((y - HEAD_Y - 16) / 76) ** 2 < 1
        mossy = y < HEAD_Y - 66 + 9 * math.sin(x / 11) + 0.0016 * x * x
        return CREAM if face else MOSS if mossy else FUR

    image = pygame.Surface([side * SMOOTHING for side in HEAD_SIZE], pygame.SRCALPHA)
    behind = Canvas(*HEAD_SIZE, EDGE, 4)
    for side in (-1, 1):  # Branches, like antlers, and ears
        wood = (150, 104, 74)
        points = [(side * 82, -14), (side * 112, -58), (side * 106, -106)]
        twig = [(side * 112, -58), (side * 146, -84)]
        for color, width in ((EDGE, 21), (wood, 13)):
            for line in (points, twig):
                for start, end in zip(line, line[1:]):
                    behind.line(start, end, color, width)
                for point in line:
                    behind.ellipse(*point, width, width, color, outlined=False)
        for x, y, angle in ((106, -116, 0), (152, -92, -50), (122, -84, -30)):
            behind.ellipse(side * x, y, 20, 34, (130, 196, 84), side * angle)
            behind.ellipse(
                side * x - 2, y - 3, 8, 20, (186, 226, 120), side * angle, False
            )
        behind.ellipse(side * 138, HEAD_Y - 18, 62, 48, FUR[1], side * 24)
        behind.ellipse(
            side * 138, HEAD_Y - 16, 36, 26, (240, 178, 160), side * 24, False
        )
    for x, size, color in (  # Fir trees
        (-62, 0.8, (52, 120, 84)),
        (58, 0.72, (60, 132, 84)),
        (-20, 1.12, (44, 108, 80)),
        (22, 0.9, (66, 142, 88)),
    ):
        draw_fir(behind, x, -34 + 0.004 * x * x, size, color)
    image.blit(behind.image, (0, 0))
    shapes = ((0, HEAD_Y, 292, 226),)
    image.blit(outline(paint_fur(HEAD_SIZE, shapes, palette, 25, 4), 7), (0, 0))
    front = Canvas(*HEAD_SIZE, EDGE, 3)
    for side in (-1, 1):
        x = side * EYES[0]
        front.ellipse(side * 84, EYES[1] + 40, 42, 26, (250, 168, 150), 0, False)
        if happy or blink:
            lift = -11 if happy else 7
            points = [(x - 23, EYES[1]), (x - 12, EYES[1] + lift)]
            points += [(x + 12, EYES[1] + lift), (x + 23, EYES[1])]
            for start, end in zip(points, points[1:]):
                front.line(start, end, INK, 8)
            for point in points:
                front.ellipse(*point, 8, 8, INK, outlined=False)
        else:
            front.ellipse(x, EYES[1], 50, 58, WHITE)
        for step in range(-2, 3):  # Mossy eyebrows
            place = x + 11 * step, EYES[1] - 43 + 2.2 * step * step
            front.ellipse(*place, 17, 24, MOSS[1 + step % 2], side * 10, False)
    front.ellipse(0, EYES[1] + 34, 58, 42, (74, 84, 106))
    front.ellipse(-10, EYES[1] + 25, 20, 11, (150, 164, 188), 10, outlined=False)
    y = EYES[1] + 66
    if happy:
        mouth = [(-38, y - 6), (38, y - 6), (28, y + 14), (0, y + 23), (-28, y + 14)]
        front.polygon(smooth_loop(mouth), (136, 52, 72))
        front.ellipse(0, y + 13, 34, 16, (246, 134, 134), outlined=False)
    else:
        points = [(-34, y - 6), (-20, y + 6), (0, y + 10), (20, y + 6), (34, y - 6)]
        for start, end in zip(points, points[1:]):
            front.line(start, end, INK, 6)
        for point in points:
            front.ellipse(*point, 6, 6, INK, outlined=False)
    image.blit(front.image, (0, 0))
    size = [side // SMOOTHING for side in image.get_size()]
    return pygame.transform.smoothscale(image, size).convert_alpha()


def draw_fir(canvas: Canvas, x, y, size: float, color) -> None:
    """y: of the ground"""
    canvas.box(x, y - 4 * size, 9 * size, 22 * size, (120, 78, 62), 2)
    for level in range(3):
        half, base = (27 - 6 * level) * size, y - (10 + 20 * level) * size
        points = [(x - half, base), (x + half, base), (x, base - 34 * size)]
        canvas.polygon(points, color)
        light = [(x - half * 0.7, base - 3), (x - 2, base - 3), (x, base - 30 * size)]
        canvas.polygon(light, mix(color, (190, 226, 130), 0.28), outlined=False)


def create_pupil() -> pygame.Surface:
    canvas = Canvas(34, 40, INK, 0)
    canvas.ellipse(0, 0, 31, 37, (60, 40, 44), outlined=False)
    canvas.ellipse(0, 4, 23, 25, (122, 78, 50), outlined=False)
    canvas.ellipse(0, 2, 15, 18, (34, 22, 34), outlined=False)
    canvas.ellipse(-5, -8, 11, 12, WHITE, outlined=False)
    canvas.ellipse(6, 8, 6, 6, (255, 240, 220), outlined=False)
    return canvas.get()


def create_arm_balls() -> List[Tuple[pygame.Surface, pygame.Surface]]:
    """Balls of fur from the shoulder to the wrist, and the dark ones behind them"""
    balls = []
    for index in range(NUM_BALLS):
        ratio = index / (NUM_BALLS - 1)
        radius = BALL_SIZES[0] + (BALL_SIZES[1] - BALL_SIZES[0]) * ratio
        side = round(2 * radius + 34)

        def palette(x, y):
            mossy = index < 3 and y < -radius * (0.15 + 0.25 * index)
            return MOSS if mossy else FUR

        shapes = ((0, -3, 2 * radius - 10, 2 * radius - 14),)
        image = paint_fur((side, side), shapes, palette, 25, index)
        dark = outline(image, 7)
        size = side, side
        balls.append(
            (
                pygame.transform.smoothscale(image, size).convert_alpha(),
                pygame.transform.smoothscale(dark, size).convert_alpha(),
            )
        )
    return balls


def create_hand(right: bool, closed: bool) -> pygame.Surface:
    """Big soft paw, fingers up. Seen from the front"""
    canvas = Canvas(190, 190, EDGE, 4)
    sign = -1 if right else 1  # The thumb is inside
    pad, skin = (246, 190, 166), FUR[1]
    length = 0.55 if closed else 1.0
    fingers = ((-37, -30, -16), (-13, -42, -4), (13, -42, 7), (36, -28, 20))
    for x, y, angle in fingers:
        place = x * 1.02, y * length - 6
        canvas.ellipse(*place, 33, 62 * (0.7 + 0.3 * length), skin, -angle)
    canvas.ellipse(sign * 50, 12, 34, 58, skin, -sign * 52)
    canvas.ellipse(0, 18, 104, 94, skin)
    for x, y, angle in fingers:
        place = x * 1.05, y * length - 15 * length
        canvas.ellipse(*place, 18, 23, pad, -angle, outlined=False)
    canvas.ellipse(sign * 58, 4, 17, 22, pad, -sign * 52, outlined=False)
    canvas.ellipse(0, 20, 58, 47, pad, outlined=False)
    canvas.ellipse(-8, 12, 26, 15, mix(pad, WHITE, 0.4), 15, outlined=False)
    return canvas.get()


# ------------------------------------------------------------------- the valley


def create_sky(time: float) -> pygame.Surface:
    colors = [time_color([(t, c[k]) for t, c in SKIES], time) for k in range(3)]
    image = vertical_gradient(WIDTH, SKY_HEIGHT, colors)
    rng = random.Random(6)
    if time > 0.55:  # Stars
        for _ in range(150):
            x, y = rng.uniform(0, WIDTH), rng.uniform(0, 620) ** 1.0
            strength = (time - 0.55) / 0.45 * rng.uniform(0.3, 1) * (1 - y / 800)
            color = mix(image.get_at((int(x), int(y)))[:3], (255, 250, 225), strength)
            pygame.draw.circle(image, color, (x, y), rng.choice((1, 1, 1.6, 2.2)))
    light = time_color(LIGHTS, time)
    haze = colors[2]
    if time < 0.6:  # Sun going down behind the mountains
        x, y = 610 - 380 * time, 230 + 560 * time
        glow = create_glow(mix((90, 80, 50), (120, 60, 40), 2 * time), 620)
        image.blit(
            glow, glow.get_rect(center=(x, y)), special_flags=pygame.BLEND_RGB_ADD
        )
        pygame.draw.aacircle(image, (255, 250, 222), (round(x), round(y)), 44)
    for base, size, color, peaks, seed in (
        (640, 170, (150, 168, 206), 1.0, 1),
        (720, 120, (122, 168, 176), 0.5, 2),
        (790, 90, (112, 172, 134), 0.0, 3),
    ):
        color = tuple(a * b // 255 for a, b in zip(color, light))
        _draw_ridge(image, base, size, mix(color, haze, 0.42), peaks, seed, light)
    return image


def _draw_ridge(image, base, size, color, peaks, seed, light) -> None:
    big = pygame.Surface((WIDTH * SMOOTHING, SKY_HEIGHT * SMOOTHING), pygame.SRCALPHA)
    points, tops = [(0, SKY_HEIGHT * SMOOTHING)], []
    for x in range(-10, WIDTH + 11, 5):
        wave = math.sin(x / 97 + 2.3 * seed) + 0.5 * math.sin(x / 41 + seed)
        sharp = 1 - 1.5 * abs(math.sin(x / 118 + 1.9 * seed)) + 0.25 * math.sin(x / 15)
        height = size * (0.55 * wave * (1 - peaks) + 0.75 * sharp * peaks)
        # Lower in the middle, where the giant stands
        height *= 0.7 + 0.3 * abs(x - 360) / 360
        points.append((x * SMOOTHING, (base - height) * SMOOTHING))
        tops.append((x, base - height))
    points.append((WIDTH * SMOOTHING, SKY_HEIGHT * SMOOTHING))
    pygame.draw.polygon(big, color, points)
    if peaks == 1.0:  # Snow
        snow = tuple(c * 250 // 255 for c in light)
        for (x0, y0), (x1, y1) in zip(tops, tops[1:]):
            depth = 46 + 15 * math.sin(x0 / 7)
            limit = base - 60 + 9 * math.sin(x0 / 6)
            if y0 < limit:
                cap = [(x0, y0), (x1, y1), (x1, min(y1 + depth, limit))]
                cap.append((x0, min(y0 + depth, limit)))
                cap = [(x * SMOOTHING, y * SMOOTHING) for x, y in cap]
                pygame.draw.polygon(big, mix(color, snow, 0.75), cap)
    image.blit(pygame.transform.smoothscale(big, (WIDTH, SKY_HEIGHT)), (0, 0))


def hill_top(x: float) -> float:
    """Of the hill in front of the giant"""
    return 802 + 32 * math.sin(math.pi * min(max(x / 720, 0), 1)) + 5 * math.sin(x / 37)


class _Land:
    """Front of the scene, twice bigger. Coordinates of the screen"""

    def __init__(self):
        size = WIDTH * SMOOTHING, (HEIGHT - LAND_TOP) * SMOOTHING
        self.canvas = Canvas(WIDTH, HEIGHT - LAND_TOP, INK, 2)
        self.image = self.canvas.image
        assert self.image.get_size() == size

    def place(self, x, y):
        """In the coordinates of the canvas"""
        return x - WIDTH / 2, y - LAND_TOP - (HEIGHT - LAND_TOP) / 2

    def polygon(self, points, color, outlined=False):
        self.canvas.polygon([self.place(*p) for p in points], color, outlined)

    def ellipse(self, x, y, w, h, color, angle=0.0, outlined=False):
        self.canvas.ellipse(*self.place(x, y), w, h, color, angle, outlined)

    def box(self, x, y, w, h, color, radius=2, outlined=True):
        self.canvas.box(*self.place(x, y), w, h, color, radius, outlined)

    def line(self, start, end, color, width):
        self.canvas.line(self.place(*start), self.place(*end), color, width)

    def path(self, points, color, width):
        for start, end in zip(points, points[1:]):
            self.line(start, end, color, width)
        for x, y in points:
            self.ellipse(x, y, width, width, color)


def create_land() -> pygame.Surface:
    land, rng = _Land(), random.Random(12)
    step = range(-10, WIDTH + 11, 10)
    for shift, color in (
        (0, (176, 214, 108)),
        (6, (134, 192, 92)),
        (74, (122, 184, 90)),
        (150, (108, 172, 86)),
    ):
        wave = shift / 9
        points = [
            (x, hill_top(x) + shift + wave * math.sin(x / 80 + shift)) for x in step
        ]
        land.polygon(points + [(WIDTH, HEIGHT), (0, HEIGHT)], color)
    _draw_lake(land)
    _draw_field(land)
    road = [(360 + 200 * math.sin(k / 7), 918 + 9.2 * k) for k in range(38)]
    land.path(road, (168, 148, 110), 25)
    land.path(road, (236, 214, 164), 19)
    for _ in range(90):  # Grass and flowers
        x, y = rng.uniform(10, 710), rng.uniform(850, 1230)
        color = rng.choice(((196, 226, 120), (80, 146, 74), (255, 240, 170)))
        land.ellipse(x, y, 7, 3.4, color)
    for x, y, size, kind in (
        (44, 842, 0.7, 0),
        (352, 866, 0.55, 1),
        (326, 880, 0.6, 0),
        (398, 880, 0.55, 0),
        (680, 842, 0.66, 1),
        (40, 1000, 0.9, 1),
        (690, 1010, 0.9, 0),
        (352, 1106, 0.8, 0),
    ):
        _draw_tree(land, x, y, size, kind)
    for x, y, size, roof in sorted(VILLAGE, key=lambda house: house[1]):
        if y > CHURCH[1] and x == 196:
            _draw_church(land)
        _draw_house(land, x, y, size, ROOFS[roof])
    for x in range(-20, WIDTH + 30, 58):  # Large trees in the foreground
        y = 1262 - 46 * (abs(x - 360) / 360) ** 2
        _draw_tree(land, x + rng.uniform(-9, 9), y + 40, 1.9, rng.choice((0, 1, 1)))
    return land.canvas.get()


def _draw_lake(land: _Land) -> None:
    x, y = LAKE
    land.ellipse(x, y + 3, 306, 92, (224, 206, 150))
    land.ellipse(x, y, 288, 80, (64, 158, 206))
    land.ellipse(x - 4, y - 6, 262, 60, (104, 196, 228))
    for dx, dy, width in ((-70, -12, 60), (40, 4, 74), (-20, 20, 50), (76, -16, 34)):
        land.ellipse(x + dx, y + dy, width, 4, (186, 232, 244))


FIELD_SIZE = (236, 108)


def _draw_field(land: _Land) -> None:
    """Dry: nothing grows"""
    x, y = FIELD
    w, h = FIELD_SIZE
    land.ellipse(x, y, w + 14, h + 10, (150, 156, 84))
    land.ellipse(x, y, w, h, (206, 168, 112))
    for row in range(-3, 4):
        half = w / 2 * math.sqrt(1 - (row * 15 / (h / 2)) ** 2) - 8
        land.line((x - half, y + 15 * row), (x + half, y + 15 * row), (172, 130, 86), 5)


def create_crops(growth: float = 1.0) -> pygame.Surface:
    """What grows in the field after the rain. growth: from 0 to 1"""
    w, h = FIELD_SIZE
    canvas = Canvas(w + 30, h + 60, INK, 2)
    canvas.ellipse(0, 0, w, h, (122, 178, 84), outlined=False)
    rng = random.Random(3)
    for row in range(-3, 4):
        half = w / 2 * math.sqrt(1 - (row * 15 / (h / 2)) ** 2) - 12
        x, y = -half, 15 * row
        color = ((255, 214, 80), (255, 130, 150), (255, 255, 255))[row % 3]
        while x < half:
            canvas.line((x, y), (x, y - 16 * growth), (60, 130, 66), 4)
            canvas.ellipse(
                x - 5, y - 6 * growth, 12 * growth, 6, (90, 168, 76), 30, outlined=False
            )
            top = y - 18 * growth + rng.uniform(-2, 2)
            if growth > 0.5:
                draw_flower(canvas, x, top, 6.5 * growth, color)
            x += 17
    return canvas.get()


def _draw_tree(land: _Land, x, y, size: float, kind: int) -> None:
    if kind == 0:
        green = (70, 140, 84)
        land.box(x, y - 6 * size, 8 * size, 18 * size, (126, 84, 62))
        for level in range(3):
            half, base = (24 - 5 * level) * size, y - (10 + 17 * level) * size
            points = [(x - half, base), (x + half, base), (x, base - 30 * size)]
            land.polygon(points, green, True)
            points = [
                (x - half * 0.7, base - 2),
                (x - 1, base - 2),
                (x, base - 25 * size),
            ]
            land.polygon(points, mix(green, (180, 220, 120), 0.35))
        return
    green = (98, 170, 78)
    land.box(x, y - 8 * size, 9 * size, 28 * size, (126, 84, 62))
    puffs = ((-15, -32, 30), (15, -32, 30), (0, -46, 38), (0, -30, 34))
    for outlined in (True, False):
        for dx, dy, radius in puffs:
            r = radius * size
            land.ellipse(x + dx * size, y + dy * size, r, r, green, 0, outlined)
    for dx, dy, radius in puffs[:3]:
        r = radius * 0.6 * size
        light = mix(green, (214, 236, 130), 0.42)
        land.ellipse(x + (dx - 4) * size, y + (dy - 5) * size, r, r, light)


def house_windows(x, y, size) -> List[Tuple[float, float]]:
    return [(x - 11 * size, y - 16 * size), (x + 11 * size, y - 16 * size)]


def _draw_house(land: _Land, x, y, size: float, roof) -> None:
    wall = (255, 244, 222)
    w, h = 46 * size, 30 * size
    land.ellipse(x + 6, y + 1, w + 18, 11 * size, (84, 138, 76))
    land.box(x + 13 * size, y - h - 18 * size, 8 * size, 17 * size, (196, 120, 96))
    land.box(x, y - h / 2, w, h, wall, 3)
    land.polygon(
        [
            (x + w / 2 - 9 * size, y - h),
            (x + w / 2, y - h),
            (x + w / 2, y),
            (x + w / 2 - 9 * size, y),
        ],
        mix(wall, (190, 160, 160), 0.35),
    )
    top = y - h
    points = [(x - w / 2 - 6, top), (x + w / 2 + 6, top)]
    points += [
        (x + w / 2 - 8 * size, top - 23 * size),
        (x - w / 2 + 8 * size, top - 23 * size),
    ]
    land.polygon(points, roof, True)
    points = [(x - w / 2 - 2, top - 2), (x + 2, top - 2)]
    points += [(x + 2, top - 20 * size), (x - w / 2 + 9 * size, top - 20 * size)]
    land.polygon(points, mix(roof, WHITE, 0.2))
    land.box(x, y - 8 * size, 9 * size, 16 * size, (150, 92, 70), 2)
    for wx, wy in house_windows(x, y, size):
        land.box(wx, wy, 8 * size, 9 * size, (134, 178, 204), 1)


CHURCH_WINDOWS = ((0, -24), (0, -58), (-14, -14), (14, -14))


def _draw_church(land: _Land) -> None:
    x, y = CHURCH
    wall = (250, 236, 214)
    land.ellipse(x + 8, y + 1, 92, 14, (84, 138, 76))
    land.box(x, y - 20, 62, 40, wall, 3)
    land.polygon([(x - 38, y - 38), (x + 38, y - 38), (x, y - 66)], ROOFS[2], True)
    land.box(x, y - 50, 27, 66, wall, 2)
    land.polygon([(x - 18, y - 82), (x + 18, y - 82), (x, y - 130)], ROOFS[2], True)
    land.polygon([(x - 12, y - 84), (x - 1, y - 84), (x, y - 122)], (130, 176, 222))
    land.ellipse(x, y - 134, 8, 8, GOLD, 0, True)
    for dx, dy in CHURCH_WINDOWS:
        land.box(x + dx, y + dy, 8, 12, (134, 178, 204), 4)
    land.ellipse(x, y - 73, 14, 14, WHITE, 0, True)
    land.line((x, y - 73), (x, y - 78), INK, 2)
    land.line((x, y - 73), (x + 4, y - 73), INK, 2)


def window_places() -> List[Tuple[float, float]]:
    """To be lit at night, from the closest to the church to the furthest one"""
    places = [(CHURCH[0] + dx, CHURCH[1] + dy) for dx, dy in CHURCH_WINDOWS]
    for x, y, size, _ in VILLAGE:
        places += house_windows(x, y, size)
    return sorted(places, key=lambda p: Vector(p).distance_to(CHURCH))


def create_cliff(right: bool) -> pygame.Surface:
    """The railway comes out of a tunnel, high above the valley"""
    height = 250
    canvas = Canvas(CLIFF_WIDTH + 40, height, INK, 3, offset=(0, -height / 2))
    sign = -1 if right else 1
    rock, half = (168, 146, 138), (CLIFF_WIDTH + 40) / 2

    def spot(x, y):  # x from the side of the screen
        return sign * (x - half), y

    shape = [(-20, 18), (84, 18), (90, 40), (78, 84), (96, 130), (84, 190), (104, 260)]
    shape.append((-20, 260))
    canvas.polygon([spot(*p) for p in shape], rock)
    for points, color in (
        (
            [(0, 30), (52, 30), (40, 90), (54, 150), (30, 250), (0, 250)],
            (196, 176, 162),
        ),
        ([(66, 90), (84, 132), (70, 180), (58, 130)], (138, 118, 120)),
        ([(50, 190), (80, 200), (92, 250), (44, 250)], (138, 118, 120)),
    ):
        canvas.polygon([spot(*p) for p in points], color, outlined=False)
    grass = [(-20, 12), (90, 12), (94, 24), (80, 34), (62, 28), (44, 38), (24, 28)]
    canvas.polygon([spot(*p) for p in grass + [(-20, 36)]], (126, 186, 86))
    canvas.line(spot(-20, 9), spot(92, 9), INK, 9)
    canvas.line(spot(-20, 8), spot(92, 8), (196, 190, 200), 4)
    return canvas.get()


# ------------------------------------------------------------- the tiny things


def create_villager(color: Sequence[int], hair: Sequence[int], up: bool):
    """Seen from the front or from behind: too small to see a face"""
    canvas = Canvas(34, 46, INK, 2)
    skin = (255, 214, 180)
    for side in (-1, 1):
        canvas.line((side * 4, 8), (side * 4, 19), (70, 66, 110), 5)
        end = (side * 13, -13) if up else (side * 11, 7)
        canvas.line((side * 5, -2), end, INK, 7)
        canvas.line((side * 5, -2), end, color, 4)
        canvas.ellipse(*end, 5, 5, skin, outlined=False)
    canvas.box(0, 3, 13, 17, color, 5)
    canvas.ellipse(0, -11, 14, 14, skin)
    canvas.ellipse(0, -15, 14, 8, hair, outlined=False)
    return canvas.get()


def create_boat() -> pygame.Surface:
    canvas = Canvas(150, 150, INK, 3)
    canvas.line((-4, 34), (-4, -62), INK, 8)
    canvas.line((-4, 34), (-4, -62), (176, 120, 78), 4)
    canvas.polygon([(2, -58), (52, 22), (2, 22)], WHITE)
    canvas.polygon([(3, -18), (28, -16), (40, 4), (3, 4)], (255, 120, 110), False)
    canvas.polygon([(-10, -44), (-10, 22), (-42, 22)], (255, 232, 196))
    canvas.polygon([(0, -66), (24, -60), (0, -54)], (255, 120, 110))
    hull = [(-60, 30), (62, 30), (44, 58), (-42, 58)]
    canvas.polygon(hull, (222, 84, 76))
    canvas.polygon([(-58, 31), (60, 31), (56, 38), (-54, 38)], WHITE, outlined=False)
    return canvas.get()


def create_hot_balloon() -> pygame.Surface:
    canvas = Canvas(150, 210, INK, 3, offset=(0, -6))
    for side in (-1, 1):
        canvas.line((side * 32, 20), (side * 15, 76), INK, 3)
    canvas.ellipse(0, -32, 128, 134, (255, 120, 96))
    for width, color in ((92, (255, 214, 96)), (52, (90, 190, 200)), (18, WHITE)):
        canvas.ellipse(0, -32, width, 133, color, outlined=False)
    canvas.ellipse(-36, -62, 16, 38, (255, 236, 220), -24, outlined=False)
    canvas.box(0, 88, 38, 27, (190, 126, 74), 6)
    canvas.line((-16, 84), (16, 84), (140, 84, 54), 3)
    return canvas.get()


def create_wagon(index: int) -> pygame.Surface:
    """0: locomotive, going to the right. Wheels at 26 pixels below the center"""
    canvas = Canvas(86, 92, INK, 3)
    if index == 0:
        red = (226, 70, 70)
        canvas.box(-18, -6, 34, 44, red, 5)
        canvas.box(-18, -30, 42, 8, (60, 60, 96), 4)
        canvas.box(-18, -12, 18, 16, (190, 232, 246), 3)
        canvas.box(14, 3, 42, 26, red, 10)
        canvas.box(22, -18, 11, 18, (60, 60, 96), 3)
        canvas.ellipse(34, 2, 9, 9, GOLD, outlined=False)
        canvas.box(0, 17, 72, 7, GOLD, 3)
    else:
        color = ((255, 190, 70), (80, 180, 150), (110, 140, 230))[index % 3]
        canvas.box(0, -2, 68, 36, color, 7)
        canvas.box(0, -22, 74, 8, mix(color, WHITE, 0.45), 4)
        for x in (-21, 0, 21):
            canvas.box(x, -5, 14, 15, (255, 250, 220), 3)
            canvas.ellipse(
                x, -2, 8, 8, ((255, 206, 170), (214, 160, 120))[x == 0], 0, False
            )
    for x in (-21, 21):
        canvas.ellipse(x, 22, 17, 17, (70, 66, 104))
        canvas.ellipse(x, 22, 7, 7, (200, 200, 220), outlined=False)
    return canvas.get()


def create_bird(color: Sequence[int], flap: int) -> pygame.Surface:
    """flap: 0 = sitting, 1 and 2 = flying. Looks to the right"""
    canvas = Canvas(74, 66, INK, 3)
    light = mix(color, WHITE, 0.55)
    canvas.polygon([(-14, 6), (-32, 2), (-30, 14)], mix(color, INK, 0.2))
    if flap == 0:
        for x in (-3, 5):
            canvas.line((x, 18), (x, 27), (255, 170, 70), 3)
    canvas.ellipse(0, 6, 36, 30, color)
    canvas.ellipse(4, 11, 22, 17, light, outlined=False)
    canvas.ellipse(12, -7, 25, 24, color)
    canvas.polygon([(23, -9), (33, -5), (23, -1)], (255, 176, 70))
    canvas.ellipse(15, -9, 6, 7, INK, outlined=False)
    wing = mix(color, INK, 0.16)
    if flap == 0:
        canvas.ellipse(-5, 7, 23, 15, wing, -18)
    elif flap == 1:
        canvas.polygon(smooth_loop([(-10, 4), (6, 4), (-6, -28), (-18, -24)]), wing)
    else:
        canvas.polygon(smooth_loop([(-10, 4), (6, 4), (-8, 27), (-20, 22)]), wing)
    return canvas.get()


def create_rain_cloud(dark: float) -> pygame.Surface:
    image = create_cloud(4, 250)
    color = mix(WHITE, (150, 166, 206), dark)
    return tint(image, color)


def create_star(size: int, lit: bool = True) -> pygame.Surface:
    canvas = Canvas(size, size, (196, 132, 44), 3)
    points = [
        Vector(0, -(0.42 if step % 2 == 0 else 0.22) * size).rotate(36 * step)
        for step in range(10)
    ]
    canvas.polygon(smooth_loop(points, 4), (255, 222, 100))
    points = [point * 0.62 - (size * 0.02, size * 0.04) for point in points]
    canvas.polygon(smooth_loop(points, 4), (255, 244, 180), outlined=False)
    return canvas.get()


MOON = 76  # Radius


def create_moon() -> pygame.Surface:
    side = 2 * MOON + 10
    canvas = Canvas(side, side, (226, 190, 110), 3)
    canvas.ellipse(0, 0, 2 * MOON, 2 * MOON, (255, 240, 184))
    canvas.ellipse(-8, -8, 1.72 * MOON, 1.72 * MOON, (255, 250, 216), outlined=False)
    for x, y, size in (
        (26, -22, 30),
        (-28, 12, 38),
        (22, 32, 22),
        (-14, -40, 18),
        (48, 14, 15),
    ):
        canvas.ellipse(x, y, size, size * 0.9, (246, 222, 158), outlined=False)
        canvas.ellipse(
            x + 2, y + 2, size * 0.76, size * 0.66, (255, 236, 182), 0, False
        )
    return canvas.get()


def create_lantern() -> pygame.Surface:
    """Flying paper lantern"""
    canvas = Canvas(44, 56, (196, 92, 50), 2)
    canvas.polygon([(-14, -18), (14, -18), (10, 18), (-10, 18)], (255, 176, 84))
    canvas.polygon([(-9, -4), (9, -4), (8, 17), (-8, 17)], (255, 238, 150), False)
    return canvas.get()


def create_heart() -> pygame.Surface:
    canvas = Canvas(40, 40, INK, 2)
    for outlined in (True, False):
        for side in (-1, 1):
            canvas.ellipse(side * 6.5, -5, 16, 16, (255, 96, 120), 0, outlined)
        canvas.polygon([(-13, -1), (13, -1), (0, 14)], (255, 96, 120), outlined)
    canvas.ellipse(-7, -7, 6, 5, (255, 200, 210), outlined=False)
    return canvas.get()


def create_sheep() -> pygame.Surface:
    canvas = Canvas(78, 66, INK, 3)
    for x in (-13, -4, 9, 16):
        canvas.line((x, 10), (x, 25), INK, 5)
    wool = ((-18, 2, 24), (-10, -9, 26), (5, -11, 26), (17, -2, 24), (2, 6, 34))
    for outlined in (True, False):
        for x, y, size in wool:
            canvas.ellipse(x, y, size, size, (255, 252, 244), 0, outlined)
    canvas.ellipse(23, -9, 19, 22, (92, 78, 104))
    canvas.ellipse(13, -12, 13, 7, (92, 78, 104), 24)
    canvas.ellipse(22, -20, 17, 11, (255, 252, 244), outlined=False)
    canvas.ellipse(26, -10, 6, 7, WHITE, outlined=False)
    canvas.ellipse(27, -10, 3, 4, INK, outlined=False)
    return canvas.get()

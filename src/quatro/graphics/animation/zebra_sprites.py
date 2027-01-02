"""Drawings of the world of stripes: paper, ink, and a single color.

The large sceneries are pictures of 256 colors. Each index is a position across the stripes:
changing the palette is enough to move the stripes, or to paint them.
"""

import math
from functools import lru_cache
from typing import List, Optional, Sequence

import cv2
import numpy as np
import pygame

from quatro.games.zebra_world import FALLING, HORIZONTAL, RISING, VERTICAL, WAVES
from quatro.graphics.animation.train_sprites import draw_figure
from quatro.graphics.animation.unicorn_sprites import compress, mix

Vector = pygame.Vector2
INK, PAPER = (40, 44, 72), (248, 242, 228)  # Softer than black and white
ACCENT = (255, 104, 84)
PHASES = 250  # Indices of the stripes. The last ones have a fixed color
STRIPES = 4  # Pairs of stripes in the palette
LINE, BLANK, SPOT, NOTHING = 250, 251, 252, 255
PERIOD = 84.0  # Pixels, of the large stripes
RAINBOW = ((255, 98, 92), (255, 170, 60), (255, 222, 84), (92, 208, 130))
RAINBOW += ((70, 186, 232), (122, 126, 244), (214, 112, 226))
FRAMES = 8
ZEBRA_SIZE, ZEBRA_FEET = (440, 400), 376
LION_SIZE, LION_FEET = (400, 360), 342
BODY, HEAD, LEG, FAR_LEG = (255, 0, 255), (0, 255, 255), (255, 255, 0), (0, 255, 0)


def rainbow(position: float) -> tuple:
    """position: 1 = a whole turn"""
    place = (position % 1.0) * len(RAINBOW)
    index = int(place)
    return mix(RAINBOW[index], RAINBOW[(index + 1) % len(RAINBOW)], place - index)


# ------------------------------ stripes ------------------------------


def across(direction: int, x, y):
    """Distance across the stripes, in pixels. Works with arrays"""
    half = math.sqrt(0.5)
    if direction == VERTICAL:
        return x + 0.0 * y
    if direction == HORIZONTAL:
        return y + 0.0 * x
    if direction == RISING:
        return (x + y) * half
    if direction == FALLING:
        return (x - y) * half
    return y + 30 * np.sin(x / 62)


def create_palette(
    shift: float, ink, paper, softness: float = 2.2, colors: Optional[Sequence] = None
) -> np.ndarray:
    """256 colors.

    Args:
        shift: moves the stripes, 1 = a pair of stripes
        colors: of the dark stripes, one for each pair
    """
    turn = np.arange(PHASES) * STRIPES / PHASES + shift
    wave = np.sin(2 * math.pi * turn) * PHASES / STRIPES / (2 * math.pi) / softness
    light = np.clip(wave + 0.5, 0, 1)[:, None]
    dark = np.array([ink], float)
    if colors is not None:
        dark = np.array(colors, float)[np.floor(turn).astype(int) % len(colors)]
    palette = np.zeros((256, 3))
    palette[:PHASES] = dark * (1 - light) + np.array(paper, float) * light
    palette[LINE], palette[BLANK], palette[SPOT] = INK, PAPER, ACCENT
    return palette


class Stripes:
    """Picture of 256 colors, with its memory"""

    def __init__(self, distance: np.ndarray, period: float, inside=None, edges=None):
        """
        Args:
            distance: across the stripes, in pixels, (height, width)
            inside: where there is something, None = everywhere
            edges: where to draw a line
        """
        indices = (distance * (PHASES / STRIPES / period)).astype(np.int32)
        pixels = (indices % PHASES).astype(np.uint8)
        if edges is not None:
            pixels[edges] = LINE
        if inside is not None:
            pixels[~inside] = NOTHING
        size = pixels.shape[::-1]
        self.image = pygame.image.frombuffer(pixels.tobytes(), size, "P")
        self.paint(create_palette(0.0, INK, PAPER))
        if inside is not None:
            self.image.set_colorkey(NOTHING)

    def paint(self, palette: np.ndarray) -> pygame.Surface:
        self.image.set_palette(palette.astype(int).tolist())
        return self.image


def _grid(width: int, height: int):
    x, y = np.meshgrid(np.arange(width), np.arange(height))
    return x.astype(np.float32), y.astype(np.float32)


def _half_grid(width: int, height: int, zoom: float):
    """Coordinates of one pixel out of 2: enough for smooth shapes"""
    x, y = _grid((width + 1) // 2, (height + 1) // 2)
    return (2 * x + 0.5) / zoom, (2 * y + 0.5) / zoom


def _enlarge(distance: np.ndarray, width: int, height: int) -> np.ndarray:
    picture = cv2.resize(distance.astype(np.float32), None, fx=2, fy=2)
    return picture[:height, :width]


def _bulge(x, y, balls):
    """The stripes swell on large balls: x, y, radius, strength"""
    new_x, new_y = x.copy(), y.copy()
    for bx, by, radius, strength in balls:
        dx, dy = x - bx, y - by
        ratio = np.clip(1 - (dx * dx + dy * dy) / radius**2, 0, 1)
        new_x -= dx * strength * ratio
        new_y -= dy * strength * ratio
    return new_x, new_y


def create_sky(width: int, height: int, zoom: float) -> Stripes:
    """Wide rings around the sun"""
    x, y = _half_grid(width, height, zoom)
    dx, dy = x - SUN[0], y - SUN[1]
    angle = np.arctan2(dy, dx)
    distance = np.sqrt(dx * dx + dy * dy)
    distance += 9 * np.sin(5 * angle) * np.clip(distance / 400, 0, 1)
    return Stripes(_enlarge(distance, width, height), 190)


SUN = (528, 236)  # Middle of the sun, for 1280 lines


def create_hills(
    length: int, height: int, zoom: float, seed: int, period: float
) -> Stripes:
    """Round hills one behind the other. Repeated every `length` pixels"""
    width, rows = round(length * zoom), round(height * zoom)
    x, y = _grid(width, rows)
    x, y = x / zoom, y / zoom
    rng = np.random.default_rng(seed)
    distance = np.zeros_like(x)
    inside, edges = np.zeros(x.shape, bool), np.zeros(x.shape, bool)
    count = max(3, length // 230)
    for row in range(2):
        for index in range(count):
            middle = (index + 0.5 * row + rng.uniform(-0.1, 0.1)) * length / count
            radius = rng.uniform(0.72, 0.95) * length / count
            tall = height * (rng.uniform(0.75, 0.98) - 0.36 * row)
            dx = (x[0] - middle + length / 2) % length - length / 2
            columns = np.flatnonzero(np.abs(dx) < radius)
            dx = dx[columns]
            top = height - tall * np.cos(dx / radius * 1.45)
            level = y[:, columns] - top
            here = level > 0
            # Alternately: lines following the shape, or going down from the top
            value = level
            if (index + row) % 2 == 0:
                value = dx / (0.35 + 0.65 * np.sqrt(np.clip(level / tall, 0.02, 1)))
            distance[:, columns] = np.where(here, value, distance[:, columns])
            inside[:, columns] |= here
            edges[:, columns] = np.where(here, level < 5, edges[:, columns])
    return Stripes(distance, period, inside, edges)


def create_panel(direction: int, zoom: float) -> Stripes:
    """Large hill of stripes, with balls inside"""
    width, height = PANEL_SIZE
    columns, rows = round(width * zoom), round(height * zoom)
    dx = (np.arange(columns) / zoom - width / 2) / (width / 2)
    top = height * 0.96 * np.sqrt(np.clip(1 - np.abs(dx) ** 2.6, 0, 1))
    top *= 1 - 0.05 * np.cos(9 * dx)
    level = np.arange(rows)[:, None] / zoom - (height - top)
    inside = level > 0
    balls = (
        (0.24 * width, 0.36 * height, 165, 0.55),
        (0.56 * width, 0.25 * height, 130, 0.55),
        (0.82 * width, 0.55 * height, 150, 0.5),
    )
    distance = across(direction, *_bulge(*_half_grid(columns, rows, zoom), balls))
    distance = _enlarge(distance, columns, rows)
    return Stripes(distance, PERIOD, inside, inside & (level < 7))


PANEL_SIZE = (1180, 690)


def create_tree(kind: int, zoom: float) -> Stripes:
    """Lollipop: a ball with its own stripes"""
    width, height = 230, 400 + 50 * (kind % 2)
    x, y = _grid(round(width * zoom), round(height * zoom))
    x, y = x / zoom, y / zoom
    radius = 100
    dx, dy = x - width / 2, y - radius - 6
    far = np.sqrt(dx * dx + dy * dy)
    ball = far < radius
    depth = np.sqrt(np.clip(1 - (far / radius) ** 2, 0.02, 1))
    if kind == 0:  # Spiral
        value = far * 0.9 + np.arctan2(dy, dx) * 54 / (2 * math.pi)
    elif kind == 1:  # Like a globe
        value = 62 * np.arcsin(
            np.clip(
                dx / radius / np.sqrt(np.clip(1.02 - (dy / radius) ** 2, 0.02, 1)),
                -1,
                1,
            )
        )
    else:
        value = 66 * np.arcsin(np.clip((dy + 0.35 * dx) / radius / 1.06, -1, 1))
    value = value + 0 * depth
    trunk = (np.abs(dx) < 13 + 10 * (y / height) ** 4) & (y > radius) & ~ball
    distance = np.where(ball, value, 0.8 * y + 0.5 * dx)
    edge = trunk & (np.abs(dx) > 9 + 10 * (y / height) ** 4)
    return Stripes(distance, 54, ball | trunk, edge | (ball & (far > radius - 5)))


# ------------------------------ animals ------------------------------


def _limb(surface, points, sizes, color, grow: float = 0.0) -> None:
    """Chain of discs"""
    points = [Vector(point) for point in points]
    for a, b, start, end in zip(points, points[1:], sizes, sizes[1:]):
        steps = max(2, int((b - a).length() / 5))
        for step in range(steps + 1):
            ratio = step / steps
            size = start + (end - start) * ratio + grow
            pygame.draw.circle(surface, color, a.lerp(b, ratio), size)


def _fields(size, period_scale: float):
    """Natural stripes of a zebra for each part: body, head, legs"""
    x, y = _grid(*size)
    x, y = x / 2, y / 2
    body = (x - 200 + 0.0016 * (y - 205) ** 2 * np.sign(x - 200)) / (30 * period_scale)
    along = (x - 262) * 0.55 - (y - 190) * 0.83
    bend = (x - 262) * 0.83 + (y - 190) * 0.55
    head = (along + 0.006 * bend * bend) / (27 * period_scale)
    legs = (y + 0.12 * x) / (19 * period_scale)
    return body, head, legs


def _color_stripes(distance, colored: bool):
    """RGB for a distance in pairs of stripes"""
    steps = 64  # For each pair
    place = np.arange(7 * steps) / steps
    light = np.clip(np.sin(2 * math.pi * place) * 3.4 + 0.5, 0, 1)[:, None]
    dark = np.array([INK], float)
    if colored:
        table = np.array([rainbow(i / 7 + 0.02) for i in range(7)], float)
        dark = table[np.floor(place + 0.25).astype(int) % 7]
    table = (dark * (1 - light) + np.array(PAPER, float) * light).astype(np.uint8)
    return table[(distance * steps).astype(np.int32) % len(table)]


@lru_cache(maxsize=None)
def _paint_parts(direction: Optional[int], colored: bool) -> tuple:
    """Stripes of each part on the whole picture, (rows, columns, RGB)"""
    size = 2 * ZEBRA_SIZE[0], 2 * ZEBRA_SIZE[1]
    if direction is None:
        fields = _fields(size, 1.0)
    else:
        x, y = _grid(*size)
        fields = (across(direction, x / 2, y / 2) / PERIOD,)
    parts = [_color_stripes(field, colored) for field in fields]
    parts = parts * 3 if len(parts) == 1 else parts
    parts.append(cv2.convertScaleAbs(parts[2], alpha=0.82))
    return tuple(parts)


def _leg_points(hip, phase: float, front: bool, gallop: bool):
    """Hip, knee, ankle, hoof"""
    if not gallop:
        x, y = hip
        back = 4 if front else -8
        return [hip, (x + back, y + 52), (x, y + 104), (x + 3, ZEBRA_FEET - 8)]
    turn = 2 * math.pi * phase
    swing = 46 * math.sin(turn)
    lift = max(0.0, math.cos(turn))
    thigh = Vector(0, 56).rotate(-swing)
    bend = (62 if not front else -58) * lift + (8 if not front else -4)
    knee = Vector(hip) + thigh
    shin = Vector(0, 82 - 12 * lift).rotate(-swing + bend)
    return [hip, knee, knee + shin * 0.6, knee + shin]


def create_zebra(phase: Optional[float] = None, direction: Optional[int] = None):
    """Black and white. direction: of the stripes, None = its own ones"""
    return create_zebras(phase, direction, (False,))[0]


def create_zebras(
    phase: Optional[float] = None,
    direction: Optional[int] = None,
    versions: Sequence[bool] = (False, True),
) -> List[pygame.Surface]:
    """Seen from the side, going to the right. Childish: large head, small body.

    Args:
        phase: of the gallop, 0 to 1. None = standing
        versions: False = black and white, True = rainbow
    """
    width, height = ZEBRA_SIZE
    image = pygame.Surface((2 * width, 2 * height))
    empty = (1, 2, 3)
    image.fill(empty)
    gallop = phase is not None
    turn = 2 * math.pi * (phase or 0.0)
    hop = 9 * math.sin(turn + 0.6) if gallop else 0.0
    tilt = 5 * math.sin(turn + 1.9) if gallop else 0.0

    def place(x, y):
        point = Vector(x - 200, y - 215).rotate(-tilt) + (200, 215 - hop)
        return 2 * point

    def limb(points, sizes, color, turned=True):
        points = [place(*p) if turned else 2 * Vector(p) for p in points]
        _limb(image, points, [2 * s for s in sizes], INK, 7)
        _limb(image, points, [2 * s for s in sizes], color)

    def leg(hip, offset, front, color):
        hip = place(*hip) / 2
        points = _leg_points(hip, (phase or 0.0) + offset, front, gallop)
        limb(points, (25, 17, 13, 13), color, False)
        _limb(
            image,
            [2 * Vector(points[3]), 2 * Vector(points[3]) + (8, 2)],
            (29, 27),
            INK,
        )

    # Far legs, tail
    leg((262, 238), 0.13, True, FAR_LEG)
    leg((150, 236), 0.62, False, FAR_LEG)
    wave = 10 * math.sin(turn + 1) if gallop else 0
    tail = [
        (104, 186),
        (76, 196 - wave),
        (58, 226 - 1.6 * wave),
        (44, 250 - 2.4 * wave),
    ]
    limb(tail[:3], (9, 8, 7), BODY)
    limb(tail[2:], (11, 17), INK)
    # Body: a bean
    limb([(138, 208), (200, 214), (262, 206)], (52, 55, 54), BODY)
    # Mane behind the neck
    for index in range(7):
        ratio = index / 6
        root = Vector(248, 168).lerp((318, 62), ratio)
        point = place(root.x - 10, root.y - 5)
        color = INK if index % 2 == 0 else PAPER
        pygame.draw.circle(image, INK, point, 48 - 10 * abs(ratio - 0.4))
        pygame.draw.circle(image, color, point, 39 - 10 * abs(ratio - 0.4))
    limb([(268, 200), (300, 150), (334, 112)], (48, 42, 50), HEAD)
    # Far ear, head, muzzle
    limb([(318, 72), (312, 44)], (13, 8), HEAD)
    limb([(336, 108), (366, 128), (388, 138)], (52, 42, 34), HEAD)
    limb([(388, 140), (396, 143)], (32, 30), (74, 76, 108))
    leg((244, 244), 0.0, True, LEG)
    leg((134, 240), 0.5, False, LEG)
    # Joins the legs and the body, without any line
    _limb(image, [place(140, 214), place(260, 212)], (88, 88), BODY)
    limb([(346, 70), (348, 38)], (15, 9), HEAD)
    _limb(image, [place(347, 64), place(348, 46)], (13, 7), (255, 176, 164))
    _limb(image, [place(320, 128), place(350, 118)], (70, 76), HEAD)
    for dx, dy, big in ((338, 62, 30), (356, 62, 24)):  # Fringe
        pygame.draw.circle(image, INK, place(dx, dy), big)

    size = image.get_size()
    pixels = np.frombuffer(pygame.image.tobytes(image, "RGB"), np.uint8)
    pixels = pixels.reshape(size[1], size[0], 3)
    masks = [cv2.inRange(pixels, color, color) for color in (BODY, HEAD, LEG, FAR_LEG)]
    alpha = cv2.bitwise_not(cv2.inRange(pixels, empty, empty))
    images = []
    for colored in versions:
        result = pixels.copy()
        for part, mask in zip(_paint_parts(direction, colored), masks):
            cv2.copyTo(part, mask, result)
        result = cv2.merge([*cv2.split(result), alpha])
        big = pygame.image.frombuffer(result.tobytes(), size, "RGBA")
        _draw_zebra_face(big, place, gallop)
        small = pygame.transform.smoothscale(big, ZEBRA_SIZE)
        images.append(small.convert_alpha())
    return images


def _draw_zebra_face(image, place, happy: bool, closed: bool = False) -> None:
    eye = place(352, 104)
    if closed:
        rect = pygame.Rect(0, 0, 50, 36)
        rect.center = eye
        pygame.draw.arc(image, INK, rect, math.pi, 2 * math.pi, 8)
    else:
        pygame.draw.circle(image, INK, eye, 35)
        pygame.draw.circle(image, (255, 255, 255), eye, 30)
        pygame.draw.circle(image, INK, eye + Vector(5, 2), 23)
        pygame.draw.circle(image, (255, 255, 255), eye + Vector(13, -8), 9)
        pygame.draw.circle(image, (255, 255, 255), eye + Vector(-3, 11), 4)
    blush = pygame.Surface((60, 40), pygame.SRCALPHA)
    pygame.draw.ellipse(blush, (*ACCENT, 130), blush.get_rect())
    image.blit(blush, blush.get_rect(center=place(338, 140)))
    pygame.draw.circle(image, INK, place(408, 130), 6)
    mouth = place(390, 150)
    points = [
        mouth + Vector(x, 7 * math.sin(math.pi * (x + 22) / 44))
        for x in range(-22, 24, 4)
    ]
    pygame.draw.lines(image, PAPER, False, points, 6)
    if happy:
        pygame.draw.circle(image, PAPER, mouth + Vector(0, 8), 6)


def create_hidden_zebra() -> pygame.Surface:
    """What is left when it melts in the stripes: the eyes and a thin contour"""
    width, height = ZEBRA_SIZE
    full = create_zebra()
    mask = pygame.mask.from_surface(full, 128)
    image = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    for outline in (mask.outline(4),):
        points = [(2 * x, 2 * y) for x, y in outline]
        for index in range(0, len(points) - 1, 4):  # Dotted
            pygame.draw.line(image, (*ACCENT, 235), points[index], points[index + 1], 9)

    def place(x, y):
        return 2 * Vector(x, y)

    _draw_zebra_face(image, place, True)
    return pygame.transform.smoothscale(image, (width, height)).convert_alpha()


def create_lion(phase: float = 0.0, mood: int = 0) -> pygame.Surface:
    """Old lion with thick glasses, going to the left. mood: 0 = walks, 1 = looks at us
    with huge eyes, 2 = shrugs"""
    width, height = LION_SIZE
    image = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    turn = 2 * math.pi * phase
    bob = 4 * math.sin(2 * turn) if mood == 0 else 0
    fur, shade = PAPER, (214, 206, 198)

    def place(x, y):
        return 2 * Vector(x, y + bob)

    def limb(points, sizes, color, still=False):
        points = [2 * Vector(p) if still else place(*p) for p in points]
        _limb(image, points, [2 * s for s in sizes], INK, 7)
        _limb(image, points, [2 * s for s in sizes], color)

    def leg(x, offset, color):
        angle = 24 * math.sin(turn + offset) if mood == 0 else 0
        lift = 14 * max(0.0, math.cos(turn + offset)) if mood == 0 else 0
        foot = Vector(x, 232) + Vector(0, 96).rotate(angle) + (0, -lift)
        knee = Vector(x, 232).lerp(foot, 0.5) + (-6 - 0.4 * lift, 0)
        limb([(x, 228), knee, foot], (27, 20, 18), color, True)
        limb([foot, foot + (-12, 3)], (16, 14), color, True)

    leg(196, 0.6, shade)
    leg(306, math.pi + 0.6, shade)
    wave = 12 * math.sin(turn)
    limb(
        [(338, 190), (366, 172), (372, 136 + wave), (358, 112 + wave)],
        (8, 7, 7, 7),
        fur,
    )
    limb([(358, 112 + wave), (350, 100 + wave)], (17, 13), ACCENT)
    limb([(190, 206), (250, 212), (316, 206)], (54, 52, 48), fur)
    leg(172, math.pi, fur)
    leg(290, 0.0, fur)
    _limb(image, [place(184, 210), place(300, 210)], (80, 76), fur)
    for x in (232, 262, 292):  # Worn out jumper: three stripes
        points = [place(x + 6 * math.sin(0.45 * k), 156 + 17 * k) for k in range(7)]
        pygame.draw.lines(image, mix(INK, PAPER, 0.25), False, points, 17)
    head = Vector(128, 140) if mood != 1 else Vector(138, 142)
    for color, grow in ((INK, 7), (ACCENT, 0)):  # Mane
        for index in range(13):
            petal = head + Vector(76, 0).rotate(360 * index / 13 + 4 * math.sin(turn))
            pygame.draw.circle(image, color, place(*petal), 52 + grow)
        pygame.draw.circle(image, color, place(*head), 150 + grow)
    light = mix(ACCENT, PAPER, 0.35)
    for index in range(13):
        angle = 360 * index / 13 + 14
        a, b = (head + Vector(far, 0).rotate(angle) for far in (66, 86))
        pygame.draw.line(image, light, place(*a), place(*b), 9)
    for side in (-1, 1):
        ear = head + (side * 50, -54)
        pygame.draw.circle(image, INK, place(*ear), 47)
        pygame.draw.circle(image, fur, place(*ear), 40)
        pygame.draw.circle(image, (255, 190, 176), place(*ear), 22)
    limb([head, head + (0, 8)], (60, 58), fur)
    look = -14 if mood == 0 else 0
    face = head + (look, 0)
    limb([face + (-10, 34), face + (10, 34)], (23, 23), (255, 252, 244))
    nose = [face + (-14, 12), face + (14, 12), face + (0, 28)]
    pygame.draw.polygon(image, INK, [place(*p) for p in nose])
    smile = pygame.Rect(0, 0, 64, 30)
    smile.center = place(*(face + (0, 40)))
    if mood == 2:
        pygame.draw.circle(image, INK, smile.center, 13)
    else:
        pygame.draw.arc(image, INK, smile, math.pi, 2 * math.pi, 7)
    for side in (-1, 1):  # Glasses
        eye = face + (side * 29, -12)
        size = 58 if mood == 1 else 48
        center = place(*eye)
        pygame.draw.circle(image, INK, center, size + 7)
        pygame.draw.circle(image, (222, 240, 246), center, size - 3)
        if mood == 1:  # Huge behind the glass
            pygame.draw.circle(image, INK, center, 37)
            pygame.draw.circle(image, (255, 255, 255), center + Vector(12, -12), 13)
            pygame.draw.circle(image, (255, 255, 255), center + Vector(-9, 13), 6)
        elif mood == 0:
            pygame.draw.circle(image, INK, center + Vector(-10, 4), 13)
            brow = [center + Vector(-34, -16), center + Vector(34, -16)]
            pygame.draw.line(image, INK, *brow, 8)
        else:
            pygame.draw.circle(image, INK, center + Vector(side * 14, -16), 12)
    bridge = place(*(face + (-6, -14))), place(*(face + (6, -14)))
    pygame.draw.line(image, INK, *bridge, 10)
    for side in (-1, 1):
        for shift in (-7, 5):  # Whiskers
            start = face + (side * 30, 34 + 0.5 * shift)
            end = start + (side * 34, shift)
            pygame.draw.line(image, INK, place(*start), place(*end), 5)
    return pygame.transform.smoothscale(image, LION_SIZE).convert_alpha()


# ------------------------------ small things ------------------------------


def create_sun(mood: int, color) -> pygame.Surface:
    """0 = asleep, 1 = awake and happy"""
    size = 250
    image = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)
    image.fill((*PAPER, 0))
    middle = Vector(size, size)
    for index in range(16):  # Rays
        ray = [Vector(0, -far).rotate(22.5 * index + shift) for far, shift in RAY]
        shade = color if index % 2 else INK
        pygame.draw.polygon(image, shade, [middle + p for p in ray])
    pygame.draw.circle(image, INK, middle, 178)
    pygame.draw.circle(image, color, middle, 170)
    pygame.draw.circle(image, mix(color, PAPER, 0.35), middle + (-18, -22), 138)
    pygame.draw.circle(image, mix(color, PAPER, 0.18), middle + (4, 4), 140)
    for side in (-1, 1):
        eye = middle + (side * 62, -6)
        rect = pygame.Rect(0, 0, 58, 44)
        rect.center = eye
        if mood:
            pygame.draw.circle(image, INK, eye, 21)
            pygame.draw.circle(image, (255, 255, 255), eye + (7, -7), 8)
        else:
            pygame.draw.arc(image, INK, rect, math.pi, 2 * math.pi, 9)
        pygame.draw.circle(
            image, mix(color, (255, 70, 90), 0.4), middle + (side * 96, 40), 20
        )
    rect = pygame.Rect(0, 0, 84 if mood else 40, 60 if mood else 24)
    rect.center = middle + (0, 34)
    pygame.draw.arc(image, INK, rect, math.pi, 2 * math.pi, 9)
    return pygame.transform.smoothscale(image, (size, size)).convert_alpha()


RAY = ((184, -8), (238, 0), (184, 8))


def create_cloud(size: float, seed: int, colored: bool = False) -> pygame.Surface:
    """Paper cut-out, with stripes"""
    width, height = 260, 130
    shape = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    rng = np.random.default_rng(seed)
    balls = [
        (70 + 95 * i + rng.uniform(-14, 14), 168 - 50 * math.sin(math.pi * i / 4))
        for i in range(5)
    ]
    for color, grow in ((INK, 7), ((255, 255, 255), 0)):
        for index, (x, y) in enumerate(balls):
            radius = (46, 62, 76, 62, 46)[index]
            pygame.draw.circle(shape, color, (x, y), radius + grow)
        pygame.draw.rect(shape, color, (120, 130, 280, 60))
        base = pygame.Rect(70, 168, 380, 46).inflate(2 * grow, 2 * grow)
        pygame.draw.rect(shape, color, base, border_radius=40)
    pixels = pygame.surfarray.pixels3d(shape)
    white = (pixels > 250).all(axis=2).T
    x, y = _grid(2 * width, 2 * height)
    distance = (y + 16 * np.sin(x / 46 + seed)) / 54
    painted = _color_stripes(distance[white], colored)
    if not colored:  # Lighter than the rest
        painted = (painted + (np.array(PAPER) - painted) * 0.45).astype(np.uint8)
    pixels[white.T] = _swap(white, painted)
    del pixels
    target = round(width * size), round(height * size)
    return compress(pygame.transform.smoothscale(shape, target).convert_alpha())


def _swap(mask, values):
    """Values of the rows of a mask, for the same mask with swapped axes"""
    picture = np.zeros((*mask.shape, 3))
    picture[mask] = values
    return picture.swapaxes(0, 1)[mask.T]


NUM_KEYS = 7
KEY_HEIGHT, BLACK_KEY = 168, (64, 104)


def create_keys(key_width: int, colored: bool) -> pygame.Surface:
    """An octave of the piano, seen from the front"""
    image = pygame.Surface((NUM_KEYS * key_width, KEY_HEIGHT + 22))
    image.fill(INK)
    for index in range(NUM_KEYS):
        draw_key(image, index * key_width, key_width, index, colored)
    for index in (0, 1, 3, 4, 5):
        draw_black_key(image, (index + 1) * key_width)
    return image.convert()


def draw_key(image, x: float, width: float, index: int, colored, pressed=0) -> None:
    color = mix(rainbow(index / NUM_KEYS), PAPER, 0.12) if colored else PAPER
    if pressed and not colored:
        color = ACCENT
    rect = pygame.Rect(x + 3, 6 + pressed, width - 6, KEY_HEIGHT)
    side = dict(border_bottom_left_radius=16, border_bottom_right_radius=16)
    pygame.draw.rect(image, mix(color, INK, 0.3), rect, **side)
    rect.height -= 16
    pygame.draw.rect(image, color, rect, **side)


def draw_black_key(image, x: float) -> None:
    width, height = BLACK_KEY
    rect = pygame.Rect(x - width / 2, 0, width, height)
    pygame.draw.rect(image, INK, rect, border_radius=12)
    shine = rect.inflate(-30, -34).move(-6, -4)
    pygame.draw.rect(image, mix(INK, PAPER, 0.2), shine, border_radius=8)


def create_hint(direction: int, size: int) -> List[pygame.Surface]:
    """A child whose arms follow the stripes behind"""
    side = 2 * size
    x, y = _grid(side, side)
    stripes = Stripes(across(direction, x, y) - 20, side / 3.2)
    palette = create_palette(0.0, (150, 156, 190), PAPER, 1.6)
    back = stripes.paint(palette).convert()
    mask = pygame.Surface((side, side), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255), (size, size), size - 6)
    images = []
    for step in range(4):
        image = mask.copy()
        image.blit(back, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        wave = math.sin(2 * math.pi * step / 4)
        angles = {
            VERTICAL: (160, 160),
            HORIZONTAL: (90, 90),
            RISING: (45, 135),
            FALLING: (135, 45),
            WAVES: (92 + 44 * wave, 92 + 44 * wave),
        }[direction]
        if direction != WAVES:
            angles = [a + 3 * wave for a in angles]
        arms = [
            [Vector(0, 1).rotate(-sign * angle)] * 2
            for sign, angle in zip((-1, 1), angles)
        ]
        scale = side / 420
        for color, grow in ((INK, 7), (ACCENT, 0)):
            center = size, 0.43 * side
            draw_figure(image, center, scale, arms, color, grow=grow)
        pygame.draw.circle(image, INK, (size, size), size - 4, 12)
        pygame.draw.circle(image, PAPER, (size, size), size - 14, 8)
        images.append(compress(pygame.transform.smoothscale(image, (size, size))))
    return images

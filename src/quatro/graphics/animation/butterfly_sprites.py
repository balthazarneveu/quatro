"""Images of the butterfly world: big butterfly, flowers with a face, garden and hills."""

import math
import random
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.canvas import SMOOTHING, Canvas

Vector = pygame.Vector2

WHITE, INK = (255, 255, 255), (54, 30, 86)
GREEN, DARK_GREEN = (96, 190, 90), (52, 138, 84)
CHEEK = (255, 150, 170)
# Color of the wings next to the body, in the middle, at the end
PLAYER_COLORS = ((255, 244, 140), (255, 120, 120), (190, 70, 220))
FRIEND_COLORS = (
    ((255, 250, 190), (255, 196, 60), (255, 130, 50)),
    ((220, 250, 255), (90, 200, 255), (60, 110, 240)),
    ((255, 226, 244), (255, 130, 190), (220, 60, 150)),
    ((240, 255, 200), (140, 226, 110), (40, 170, 120)),
    ((246, 226, 255), (190, 140, 255), (120, 80, 230)),
    ((255, 255, 255), (255, 244, 220), (255, 180, 160)),
)
# kind: petals, number, length, width, heart
FLOWERS = {
    "daisy": ((255, 255, 255), 13, 62, 25, (255, 206, 70)),
    "gerbera": ((255, 110, 170), 12, 62, 28, (255, 226, 120)),
    "sunflower": ((255, 200, 50), 15, 60, 23, (196, 120, 60)),
    "poppy": ((246, 84, 76), 6, 60, 62, (255, 220, 130)),
    "star": ((106, 140, 255), 8, 66, 40, (255, 236, 150)),
    "dahlia": ((186, 110, 246), 11, 62, 32, (255, 206, 120)),
}
UPPER_WING = (
    (0, 2),
    (16, -46),
    (58, -112),
    (118, -154),
    (172, -156),
    (190, -120),
    (172, -66),
    (122, -18),
    (54, 6),
)
LOWER_WING = (
    (0, -4),
    (56, 0),
    (112, 18),
    (140, 62),
    (126, 108),
    (98, 122),
    (88, 156),
    (66, 128),
    (36, 84),
)
WING_SIZE = 470  # The hinge is at the center of the image
WING_STEPS = 17
BODY_SIZE = (150, 250)
FLOWER_SIZE = 250


def mix(first: Sequence[float], second: Sequence[float], ratio: float) -> tuple:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(first, second))


def smooth_loop(points: Sequence[Sequence[float]], steps: int = 8) -> List[Vector]:
    """Closed curve going through the points"""
    points = [Vector(point) for point in points]
    count, curve = len(points), []
    for index in range(count):
        a, b, c, d = (points[(index + shift) % count] for shift in (-1, 0, 1, 2))
        for step in range(steps):
            t = step / steps
            curve.append(
                0.5
                * (
                    2 * b
                    + (c - a) * t
                    + (2 * a - 5 * b + 4 * c - d) * t * t
                    + (3 * b - a - 3 * c + d) * t**3
                )
            )
    return curve


def finish(image: pygame.Surface, zoom: float = 1.0) -> pygame.Surface:
    """Final size, and fast to draw"""
    if zoom != 1.0:
        size = [max(1, round(side * zoom)) for side in image.get_size()]
        image = pygame.transform.smoothscale(image, size)
    image = image.convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


# ----------------------------------------------------------------- butterflies


def _draw_wing(canvas: Canvas, outline, colors, spots: bool) -> None:
    curve = smooth_loop(outline)
    center = sum(curve, Vector()) / len(curve)
    focus = center * 0.45

    def shrink(ratio: float) -> List[Vector]:
        return [focus + (point - focus) * ratio for point in curve]

    canvas.polygon(shrink(1.0), INK)
    inner, middle, outer = colors
    layers = 16
    for layer in range(layers):
        ratio = layer / (layers - 1)
        if ratio < 0.5:
            color = mix(outer, middle, 2 * ratio)
        else:
            color = mix(middle, inner, 2 * ratio - 1)
        canvas.polygon(shrink(0.88 - 0.66 * ratio), color, outlined=False)
    if not spots:
        return
    for point in outline[2:-1]:  # Veins
        end = focus + (Vector(point) - focus) * 0.88
        bend = end * 0.5 + Vector(-end.y, end.x) * 0.06
        canvas.line((0, 0), bend, INK, 2.5)
        canvas.line(bend, end, INK, 2.5)
    border = shrink(0.94)
    for index in range(8, len(border) - 6, 4):
        canvas.ellipse(*border[index], 8, 8, WHITE, outlined=False)
    eye = focus + (center - focus) * 1.75
    size = (outline[4][0] - outline[0][0]) * 0.27
    light = mix(outer, WHITE, 0.25)
    for ratio, color in ((1, INK), (0.8, (90, 220, 250)), (0.48, INK)):
        canvas.ellipse(*eye, size * ratio, size * ratio, color, outlined=False)
    canvas.ellipse(eye.x - 4, eye.y - 5, size * 0.2, size * 0.2, WHITE, outlined=False)
    canvas.ellipse(*(eye * 0.52), size * 0.42, size * 0.3, light, outlined=False)


def create_wings(
    colors=PLAYER_COLORS, spots: bool = True
) -> Tuple[pygame.Surface, ...]:
    """Upper and lower wings on the right side. The hinge is at the center"""
    images = []
    for outline in (UPPER_WING, LOWER_WING):
        canvas = Canvas(WING_SIZE, WING_SIZE, INK, 5)
        _draw_wing(canvas, outline, colors, spots)
        images.append(canvas.get())
    return tuple(images)


def pose_wing(wings: Tuple[pygame.Surface, ...], opening: float) -> pygame.Surface:
    """Right wing. Opening: -1 = down, 0 = wide open, 1 = up"""
    upper, lower = wings
    if opening > 0:
        angles, width = (26 * opening, 50 * opening), 1 - 0.2 * opening
    else:
        angles, width = (88 * opening, 34 * opening), 1 + 0.25 * opening
    image = pygame.Surface((WING_SIZE, WING_SIZE), pygame.SRCALPHA)
    for wing, angle in zip((lower, upper), reversed(angles)):
        turned = pygame.transform.rotozoom(wing, angle, 1)
        image.blit(turned, turned.get_rect(center=(WING_SIZE / 2, WING_SIZE / 2)))
    return pygame.transform.smoothscale(image, (round(WING_SIZE * width), WING_SIZE))


def draw_eyes(canvas: Canvas, x: float, y: float, gap: float, mood: str, size=1.0):
    for side in (-1, 1):
        eye = x + side * gap
        if mood in ("asleep", "blink", "laugh"):
            curve = -1 if mood == "laugh" else 1
            points = [(-8, 0), (-4, 5 * curve), (4, 5 * curve), (8, 0)]
            points = [(eye + px * size, y + py * size) for px, py in points]
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, INK, 4 * size)
        else:
            canvas.ellipse(eye, y, 17 * size, 23 * size, INK, outlined=False)
            canvas.ellipse(
                eye + 3 * size, y - 5 * size, 7 * size, 8 * size, WHITE, outlined=False
            )
            canvas.ellipse(
                eye - 3 * size, y + 6 * size, 4 * size, 4 * size, WHITE, outlined=False
            )


def draw_smile(canvas: Canvas, x: float, y: float, mood: str, size=1.0) -> None:
    if mood in ("laugh", "happy"):
        points = [(-12, 0), (12, 0), (8, 10), (0, 14), (-8, 10)]
        points = [(x + px * size, y + py * size) for px, py in points]
        canvas.polygon(points, (170, 40, 80), outlined=False)
        canvas.ellipse(x, y + 10 * size, 11 * size, 6 * size, (255, 130, 140), 0, False)
    elif mood == "oops":
        canvas.ellipse(x, y + 5 * size, 11 * size, 12 * size, (170, 40, 80), 0, False)
    else:
        points = [(-9, 0), (-4, 5), (4, 5), (9, 0)]
        points = [(x + px * size, y + py * size) for px, py in points]
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, INK, 3.5 * size)


def create_body(mood: str) -> pygame.Surface:
    """Of the player, seen from the front"""
    canvas = Canvas(*BODY_SIZE, INK, 5, offset=(0, 20))
    fur, stripe = (255, 236, 200), (255, 176, 90)
    for side in (-1, 1):  # Antennas
        points = [(side * 12, -66), (side * 24, -100), (side * 44, -122)]
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, INK, 6)
        canvas.ellipse(side * 46, -124, 19, 19, (255, 214, 80))
    canvas.ellipse(0, 46, 46, 96, fur)
    for y, width in ((34, 42), (56, 43), (76, 32)):
        canvas.ellipse(0, y, width, 10, stripe, outlined=False)
    canvas.ellipse(0, 4, 56, 44, (255, 250, 236))  # Collar
    canvas.ellipse(0, -44, 92, 82, fur)
    canvas.ellipse(0, -66, 56, 22, mix(fur, WHITE, 0.6), outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 32, -28, 18, 12, CHEEK, outlined=False)
    draw_eyes(canvas, 0, -44, 19, mood)
    draw_smile(canvas, 0, -28, mood)
    return canvas.get()


def create_friend(colors, opening: float) -> pygame.Surface:
    """Small butterfly with both wings, flying to the right. Opening: 0 to 1"""
    upper, lower = create_wings(colors, spots=False)
    half = pygame.Surface((WING_SIZE // 2, WING_SIZE), pygame.SRCALPHA)
    for wing in (lower, upper):
        half.blit(wing, (-WING_SIZE // 2, 0))
    size = (round(WING_SIZE / 2 * (0.34 + 0.66 * opening)), WING_SIZE)
    half = pygame.transform.smoothscale(half, size)
    image = pygame.Surface((WING_SIZE, WING_SIZE), pygame.SRCALPHA)
    center = WING_SIZE // 2
    image.blit(half, (center, 0))
    image.blit(pygame.transform.flip(half, True, False), (center - size[0], 0))
    body = pygame.Rect(0, 0, 34, 170)
    body.center = center, center
    pygame.draw.ellipse(image, INK, body)
    pygame.draw.circle(image, INK, (center, center - 88), 30)
    return pygame.transform.rotozoom(image, -24, 0.5)


# -------------------------------------------------------------------- flowers


def create_flower(kind: str) -> pygame.Surface:
    """Open, looking at the player"""
    color, count, length, width, heart = FLOWERS[kind]
    outline = mix(color, INK, 0.72)
    canvas = Canvas(FLOWER_SIZE, FLOWER_SIZE, outline, 4)
    for layer, scale in enumerate((1.0, 0.72)):
        tint = mix(color, INK, 0.12) if layer == 0 else color
        light = mix(tint, WHITE, 0.45)
        for index in range(count):
            angle = 360 * (index + 0.5 * layer) / count
            direction = Vector(0, -1).rotate(angle)
            middle = direction * (30 + length / 2 * 1.05) * scale
            size = width * scale, (length + 26) * scale
            canvas.ellipse(*middle, *size, tint, -angle)
        for index in range(count):
            angle = 360 * (index + 0.5 * layer) / count
            tip = Vector(0, -1).rotate(angle) * (40 + length / 2) * scale
            size = width * 0.36 * scale, length * 0.55 * scale
            canvas.ellipse(*tip, *size, light, -angle, outlined=False)
    canvas.ellipse(0, 0, 74, 74, heart)
    canvas.ellipse(0, -5, 62, 58, mix(heart, WHITE, 0.28), outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 23, 8, 13, 9, CHEEK, outlined=False)
    draw_eyes(canvas, 0, -5, 13, "awake", 0.75)
    draw_smile(canvas, 0, 7, "happy", 0.8)
    return canvas.get()


def create_bud(kind: str) -> pygame.Surface:
    """Sleeping flower"""
    color = FLOWERS[kind][0]
    outline = mix(color, INK, 0.72)
    canvas = Canvas(150, 180, outline, 4, offset=(0, 10))
    for side in (-1, 1):
        canvas.ellipse(side * 20, -22, 46, 88, mix(color, INK, 0.14), -side * 16)
    canvas.ellipse(0, -18, 52, 98, color)
    canvas.ellipse(-8, -36, 14, 46, mix(color, WHITE, 0.5), 8, outlined=False)
    canvas.outline = mix(GREEN, INK, 0.7)
    for side in (-1, 1):
        canvas.ellipse(side * 25, 20, 30, 66, GREEN, side * 24)
    canvas.ellipse(0, 28, 62, 50, mix(GREEN, WHITE, 0.15))
    draw_eyes(canvas, 0, 20, 13, "asleep", 0.7)
    draw_smile(canvas, 0, 32, "asleep", 0.6)
    return canvas.get()


def create_leaf() -> pygame.Surface:
    """The stem is at the left of the image"""
    canvas = Canvas(130, 80, mix(DARK_GREEN, INK, 0.5), 3)
    points = smooth_loop([(-60, 24), (-30, -14), (14, -28), (58, -22), (20, 14)])
    canvas.polygon(points, GREEN)
    canvas.line((-54, 20), (36, -14), mix(GREEN, WHITE, 0.35), 3)
    return canvas.get()


def create_pollen() -> pygame.Surface:
    canvas = Canvas(64, 64)
    for size, alpha in ((56, 40), (46, 60), (36, 90)):
        canvas.ellipse(0, 0, size, size, (255, 226, 90, alpha), outlined=False)
    canvas.ellipse(0, 0, 26, 26, (240, 140, 30), outlined=False)
    canvas.ellipse(0, 0, 20, 20, (255, 222, 70), outlined=False)
    canvas.ellipse(-3, -3, 8, 8, WHITE, outlined=False)
    return canvas.get()


def create_petal(color, angle: float) -> pygame.Surface:
    canvas = Canvas(40, 40, mix(color, INK, 0.45), 2)
    canvas.ellipse(0, 0, 28, 17, color)
    canvas.ellipse(-3, -2, 14, 6, mix(color, WHITE, 0.5), outlined=False)
    return pygame.transform.rotozoom(canvas.get(), angle, 1)


def create_progress_petal(color, index: int, count: int, full: bool) -> pygame.Surface:
    """One petal of the big flower showing the progress. Same center for all"""
    angle = 360 * index / count
    canvas = Canvas(170, 170, INK, 4)
    middle = Vector(0, -46).rotate(angle)
    if full:
        canvas.ellipse(*middle, 32, 54, color, -angle)
        light = Vector(0, -54).rotate(angle)
        canvas.ellipse(*light, 12, 26, mix(color, WHITE, 0.55), -angle, outlined=False)
    else:
        canvas.ellipse(*middle, 32, 54, (236, 240, 255), -angle)
    return canvas.get()


def create_progress_heart() -> pygame.Surface:
    canvas = Canvas(90, 90, INK, 4)
    canvas.ellipse(0, 0, 50, 50, (255, 210, 80))
    draw_eyes(canvas, 0, -4, 9, "awake", 0.6)
    draw_smile(canvas, 0, 6, "happy", 0.6)
    return canvas.get()


# -------------------------------------------------------------------- scenery


def create_cloud(seed: int, width: int = 330, face: bool = False) -> pygame.Surface:
    rng = random.Random(seed)
    height = round(width * 0.55)
    canvas = Canvas(width, height)
    puffs = []
    for index in range(7):
        x = (index / 6 - 0.5) * width * 0.68
        size = width * (0.24 + 0.17 * math.cos(x / width * 3.4)) * rng.uniform(0.9, 1.1)
        puffs.append((x, height * 0.2 - size * 0.42, size))
    shade = (206, 222, 246)
    for x, y, size in puffs:
        canvas.ellipse(x, y + 8, size, size, shade, outlined=False)
    canvas.box(0, height * 0.24, width * 0.84, height * 0.24, shade, 22, False)
    for x, y, size in puffs:
        canvas.ellipse(x, y, size * 0.96, size * 0.94, WHITE, outlined=False)
    canvas.box(0, height * 0.2, width * 0.8, height * 0.2, WHITE, 18, False)
    if face:
        for side in (-1, 1):
            canvas.ellipse(side * 42, 24, 22, 13, (255, 196, 210), outlined=False)
        draw_eyes(canvas, 0, 10, 24, "awake", 0.9)
        draw_smile(canvas, 0, 24, "happy", 0.9)
    return canvas.get()


def create_balloon(colors) -> pygame.Surface:
    """Hot-air balloon far away"""
    canvas = Canvas(150, 220, INK, 3)
    for side in (-1, 1):
        canvas.line((side * 30, 26), (side * 13, 74), INK, 3)
    canvas.ellipse(0, -36, 120, 128, colors[0])
    canvas.ellipse(0, -36, 78, 127, colors[1], outlined=False)
    canvas.ellipse(0, -36, 34, 127, colors[0], outlined=False)
    canvas.ellipse(-30, -66, 18, 34, mix(colors[1], WHITE, 0.6), -30, outlined=False)
    canvas.box(0, 84, 34, 26, (190, 126, 74), 6)
    return canvas.get()


def create_rainbow(radius: int = 430) -> pygame.Surface:
    colors = (
        (255, 110, 110),
        (255, 176, 90),
        (255, 236, 110),
        (130, 230, 140),
        (110, 190, 255),
        (186, 140, 255),
    )
    image = pygame.Surface((2 * radius, radius), pygame.SRCALPHA)
    for index, color in enumerate(colors):
        size = radius - 17 * index
        pygame.draw.circle(image, (*color, 150), (radius, radius), size)
    inside = radius - 17 * len(colors)
    pygame.draw.circle(image, (0, 0, 0, 0), (radius, radius), inside)
    small = pygame.transform.smoothscale(image, (radius, radius // 2))  # Soft edges
    return pygame.transform.smoothscale(small, (2 * radius, radius))


def create_sun() -> pygame.Surface:
    size = 340
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    for step in range(60):
        radius = size / 2 * (1 - step / 90)
        alpha = int(110 * (step / 60) ** 2)
        pygame.draw.circle(image, (255, 244, 190, alpha), (size / 2,) * 2, radius)
    pygame.draw.aacircle(image, (255, 250, 224), (size // 2,) * 2, 56)
    return image


def _wave(x: float, seed: int, lengths: Sequence[float]) -> float:
    """-1 to 1, smooth"""
    phases = [1.7 * seed + 2.1 * index for index in range(len(lengths))]
    waves = [
        math.sin(2 * math.pi * x / length + phase)
        for length, phase in zip(lengths, phases)
    ]
    return sum(waves) / len(waves)


def interpolate(stops, ratio: float) -> tuple:
    """Color at a given ratio, from a sorted list (ratio, color)"""
    if ratio <= stops[0][0]:
        return tuple(stops[0][1])
    for (start, first), (end, second) in zip(stops, stops[1:]):
        if ratio < end:
            return mix(first, second, (ratio - start) / (end - start))
    return tuple(stops[-1][1])


class Strip:
    """Long piece of landscape, in pixels of the screen"""

    def __init__(self, width: float, height: float, zoom: float):
        self.zoom = zoom
        size = math.ceil(width * zoom), math.ceil(height * zoom)
        self.image = pygame.Surface(size, pygame.SRCALPHA)

    def circle(self, color, x, y, radius) -> None:
        zoom = self.zoom
        center = round(x * zoom), round(y * zoom)
        pygame.draw.aacircle(self.image, color, center, max(1, round(radius * zoom)))

    def polygon(self, color, points) -> None:
        points = [(x * self.zoom, y * self.zoom) for x, y in points]
        pygame.draw.polygon(self.image, color, points)
        pygame.draw.aalines(self.image, color, True, points)

    def hill(self, top, colors, grow: float = 0.0) -> None:
        """Ground below the curve `top`, lighter at its top"""
        width, height = self.image.get_size()
        zoom = self.zoom
        step = 6
        xs = range(0, width + step, step)
        curve = [(x, (top(x / zoom) + grow) * zoom) for x in xs]
        bands = 14
        for band in range(bands):
            shift = 9 * zoom * band * (1 + band / 8)
            points = [(x, y + shift) for x, y in curve]
            color = mix(*colors, band / (bands - 1))
            pygame.draw.polygon(
                self.image, color, points + [(width, height), (0, height)]
            )
            if band == 0:
                pygame.draw.aalines(self.image, color, False, points)

    def chunks(self, width: int) -> List[pygame.Surface]:
        """Only the visible ones are drawn"""
        total, height = self.image.get_size()
        return [
            finish(self.image.subsurface((x, 0, min(width, total - x), height)).copy())
            for x in range(0, total, width)
        ]


def _round_tree(strip: Strip, x, y, size, color, rng) -> None:
    trunk = [(x - size * 0.09, y), (x + size * 0.09, y)]
    top = y - size
    strip.polygon((140, 100, 90), trunk + [(x + 3, top), (x - 3, top)])
    puffs = [
        (0, -1.15, 0.5),
        (-0.36, -0.86, 0.42),
        (0.36, -0.86, 0.42),
        (0, -0.75, 0.5),
    ]
    for shift, tint in ((0.05, mix(color, INK, 0.22)), (0, color)):
        for dx, dy, radius in puffs:
            strip.circle(tint, x + dx * size, y + (dy + shift) * size, radius * size)
    light = mix(color, (255, 255, 190), 0.3)
    for dx, dy, radius in (
        (-0.1, -1.28, 0.26),
        (-0.44, -0.98, 0.18),
        (0.2, -0.98, 0.2),
    ):
        strip.circle(light, x + dx * size, y + dy * size, radius * size)
    if rng.random() < 0.5:
        fruit = rng.choice(((255, 120, 110), (255, 200, 90), (255, 170, 200)))
        for _ in range(7):
            angle, far = rng.uniform(0, 6.28), rng.uniform(0.1, 0.55) * size
            fx, fy = x + far * math.cos(angle), y - 0.9 * size + far * math.sin(angle)
            strip.circle(fruit, fx, fy, size * 0.06)


def _pointed_tree(strip: Strip, x, y, size, color) -> None:
    for side, tint in ((-1, mix(color, (255, 255, 190), 0.16)), (1, color)):
        for level in range(3):
            top = y - size * (1.5 - 0.4 * level)
            half = size * (0.26 + 0.1 * level)
            bottom = top + size * 0.68
            strip.polygon(tint, [(x, top), (x + side * half, bottom), (x, bottom + 4)])


def _house(strip: Strip, x, y, size, roof) -> None:
    wall = (255, 244, 222)
    strip.polygon(
        wall, [(x - size, y), (x - size, y - size), (x + size, y - size), (x + size, y)]
    )
    strip.polygon(
        roof,
        [
            (x - 1.25 * size, y - 0.9 * size),
            (x, y - 2 * size),
            (x + 1.25 * size, y - 0.9 * size),
        ],
    )
    for dx in (-0.55, 0.55):
        strip.circle((120, 190, 230), x + dx * size, y - 0.55 * size, 0.2 * size)
    door = [(x - 0.2 * size, y), (x - 0.2 * size, y - 0.5 * size)]
    door += [(x + 0.2 * size, y - 0.5 * size), (x + 0.2 * size, y)]
    strip.polygon((190, 110, 80), door)
    strip.circle((190, 110, 80), x, y - 0.5 * size, 0.2 * size)


def _windmill(strip: Strip, x, y, size) -> None:
    tower = [(x - 0.34 * size, y), (x - 0.2 * size, y - 1.4 * size)]
    tower += [(x + 0.2 * size, y - 1.4 * size), (x + 0.34 * size, y)]
    strip.polygon((255, 246, 230), tower)
    strip.circle((236, 110, 100), x, y - 1.4 * size, 0.24 * size)
    center = Vector(x, y - 1.35 * size)
    for index in range(4):
        direction = Vector(0, -1).rotate(25 + 90 * index)
        side = direction.rotate(90)
        points = [direction * 0.2 * size, direction * size]
        points += [direction * size + side * 0.26 * size]
        points += [direction * 0.2 * size + side * 0.26 * size]
        strip.polygon((255, 226, 170), [center + point for point in points])
        strip.polygon(
            (150, 100, 90), [center, center + direction * size, center + side * 3]
        )


def _castle(strip: Strip, x, y, size) -> None:
    wall = (246, 226, 246)
    for dx, width, height in ((-0.8, 0.3, 1.3), (0.8, 0.3, 1.3), (0, 0.42, 1.9)):
        left, right = x + (dx - width) * size, x + (dx + width) * size
        top = y - height * size
        strip.polygon(wall, [(left, y), (left, top), (right, top), (right, y)])
        roof = [(left - 5, top), (x + dx * size, top - 0.9 * size), (right + 5, top)]
        strip.polygon((220, 120, 190), roof)
        strip.circle((255, 220, 120), x + dx * size, top + 0.3 * size, 0.11 * size)
    strip.polygon(
        wall,
        [
            (x - size, y),
            (x - size, y - 0.8 * size),
            (x + size, y - 0.8 * size),
            (x + size, y),
        ],
    )
    strip.circle((170, 110, 150), x, y - 0.24 * size, 0.24 * size)


def create_far_hills(width: float, zoom: float) -> Strip:
    """Blue mountains. The height of the strip is 520"""
    strip = Strip(width, 520, zoom)
    strip.hill(
        lambda x: 110 + 70 * _wave(x, 1, (610, 330, 170)),
        ((176, 206, 236), (196, 226, 236)),
    )
    strip.hill(
        lambda x: 200 + 50 * _wave(x, 2, (480, 270)), ((150, 206, 206), (176, 226, 200))
    )
    return strip


def create_middle_hills(width: float, zoom: float) -> Strip:
    """Round hills with small trees and houses. The height of the strip is 680"""
    rng = random.Random(4)
    strip = Strip(width, 680, zoom)

    def back(x):
        return 175 + 45 * _wave(x, 3, (560, 350))

    def front(x):
        return 285 + 46 * _wave(x, 5, (640, 300))

    strip.hill(back, ((146, 214, 130), (110, 190, 130)))
    x = 40.0
    index = 0
    while x < width:
        y = back(x) + 12
        if index % 7 == 3:
            _windmill(strip, x, y, 62)
        elif index % 7 == 6:
            _castle(strip, x, y, 50)
        elif rng.random() < 0.5:
            _pointed_tree(strip, x, y, rng.uniform(50, 74), (74, 160, 126))
        else:
            _round_tree(strip, x, y, rng.uniform(34, 50), (104, 186, 110), rng)
        x += rng.uniform(70, 150)
        index += 1
    strip.hill(front, ((166, 224, 116), (104, 188, 108)))
    x = 120.0
    index = 0
    while x < width:
        y = front(x) + 16
        if index % 3 == 0:
            roof = rng.choice(((240, 110, 96), (110, 150, 236), (250, 170, 90)))
            _house(strip, x, y, 32, roof)
        else:
            _round_tree(strip, x, y, rng.uniform(40, 62), (90, 176, 96), rng)
        x += rng.uniform(110, 190)
        index += 1
    for _ in range(round(width / 9)):  # Flowers in the fields
        x, depth = rng.uniform(0, width), rng.uniform(40, 300)
        color = rng.choice(((255, 240, 150), (255, 190, 210), (250, 250, 255)))
        strip.circle(color, x, front(x) + depth, rng.uniform(2, 3.5))
    return strip


def create_near_trees(width: float, zoom: float) -> Strip:
    """Big bushes and trees behind the garden. The height of the strip is 480"""
    rng = random.Random(8)
    strip = Strip(width, 480, zoom)
    colors = ((74, 166, 96), (92, 184, 92), (62, 150, 104))
    x = -40.0
    while x < width + 100:  # Trees
        _round_tree(strip, x, 250, rng.uniform(96, 140), rng.choice(colors), rng)
        x += rng.uniform(190, 330)
    for row, (y, size) in enumerate(((210, 62), (268, 70))):  # Bushes
        color = mix((64, 156, 92), (110, 200, 96), row)
        dark = mix(color, INK, 0.2)
        x = -30.0
        while x < width + 60:
            radius = size * rng.uniform(0.75, 1.15)
            strip.circle(dark, x, y + 9, radius)
            strip.circle(color, x, y, radius * 0.97)
            light = mix(color, (255, 255, 180), 0.26)
            strip.circle(light, x - 0.25 * radius, y - 0.34 * radius, radius * 0.42)
            for _ in range(3):
                flower = rng.choice(((255, 170, 200), (255, 250, 240), (255, 226, 120)))
                spot = Vector(rng.uniform(0, 0.8) * radius, 0).rotate(
                    rng.uniform(180, 360)
                )
                strip.circle(flower, x + spot.x, y + spot.y, 6)
                strip.circle((250, 190, 70), x + spot.x, y + spot.y, 2.4)
            x += radius * 1.1
        rect = pygame.Rect(0, (y + 20) * zoom, strip.image.get_width(), 480 * zoom)
        strip.image.fill(color, rect)
    return strip


GROUND_SIZE = (720, 260)  # The top of the grass is at 60


def create_ground(night: bool, zoom: float) -> pygame.Surface:
    """Grass with small flowers. Repeated along the travel"""
    rng = random.Random(3)
    width, height = GROUND_SIZE
    strip = Strip(width, height, zoom)
    light, dark = (150, 220, 90), (62, 152, 84)
    if night:
        light, dark = (130, 120, 190), (54, 56, 130)
    for index in range(150):  # Blades, behind then in front
        x, depth = rng.uniform(0, width), index / 150
        y = 76 + 80 * depth
        color = mix(mix(dark, light, 0.35 + 0.65 * rng.random()), dark, 0.3 * depth)
        tall, bend = rng.uniform(34, 62), rng.uniform(-16, 16)
        for shift in (-width, 0, width):  # No visible seam
            left = x + shift
            blade = [(left - 6, y), (left + bend, y - tall), (left + 6, y)]
            strip.polygon(color, blade)
        if index % 30 == 0:
            rect = (0, y * zoom, width * zoom + 1, height * zoom)
            strip.image.fill(mix(light, dark, 0.35 + 0.65 * depth), rect)
    strip.image.fill(dark, (0, 210 * zoom, width * zoom + 1, height * zoom))
    for index in range(26):
        x, y = rng.uniform(20, width - 20), rng.uniform(84, 220)
        color = rng.choice(((255, 255, 255), (255, 180, 210), (255, 230, 110)))
        if night:
            color = rng.choice(((150, 240, 255), (255, 170, 250), (255, 240, 150)))
        size = 4 + (y - 84) / 26
        for petal in range(5):
            spot = Vector(size, 0).rotate(72 * petal)
            strip.circle(color, x + spot.x, y + spot.y, size * 0.72)
        strip.circle((255, 190, 60), x, y, size * 0.6)
    return finish(strip.image)


def create_cloud_sea(zoom: float) -> pygame.Surface:
    """Soft ground of the sky. Same size as the grass"""
    rng = random.Random(6)
    width, height = GROUND_SIZE
    strip = Strip(width, height, zoom)
    for row, color in enumerate(((214, 226, 250), (234, 240, 255), (255, 255, 255))):
        top = 66 + 46 * row
        count = 8
        for index in range(count):
            x = (index + 0.5 * (row % 2)) * width / count
            radius = rng.uniform(50, 74)
            for shift in (-width, 0, width):
                strip.circle(color, x + shift, top + radius * 0.75, radius)
        rect = (0, (top + 56) * zoom, width * zoom + 1, height * zoom)
        strip.image.fill(color, rect)
    return finish(strip.image)


def create_foreground(seed: int, night: bool) -> pygame.Surface:
    """Big leaves passing just in front of the camera"""
    rng = random.Random(seed)
    canvas = Canvas(300, 240, offset=(0, 120))
    dark, light = ((34, 104, 74), (60, 140, 80))
    if night:
        dark, light = (40, 32, 96), (74, 54, 140)
    for index in range(9):
        x = (index - 4) * 26 + rng.uniform(-8, 8)
        lean, tall = (index - 4) * 13 + rng.uniform(-10, 10), rng.uniform(120, 215)
        color = mix(dark, light, rng.random())
        points = [(x - 15, 6), (x + lean * 0.4 - 12, -tall * 0.5), (x + lean, -tall)]
        points += [(x + lean * 0.4 + 14, -tall * 0.5), (x + 15, 6)]
        canvas.polygon(smooth_loop(points, 5), color, outlined=False)
    assert canvas.image.get_width() == 300 * SMOOTHING
    return canvas.get()

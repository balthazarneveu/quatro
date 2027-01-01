"""Images of the penguin going down the snowy hills."""

import math
import random
from typing import List, Sequence, Tuple

import numpy as np
import pygame

from quatro.graphics.canvas import Canvas, vertical_gradient

OUTLINE = (40, 34, 70)
WHITE, SNOW_SHADE = (255, 255, 255), (206, 224, 246)
NAVY, NAVY_LIGHT = (54, 62, 108), (84, 96, 156)
WING = (70, 80, 134)
ORANGE, CHEEK = (255, 164, 50), (255, 170, 176)
RED, YELLOW = (236, 74, 84), (255, 206, 72)
HATS = ((255, 120, 150), (90, 190, 240), (255, 196, 60), (130, 210, 110))
HATS += ((190, 130, 250), (255, 146, 70))

BACK, LEFT, RIGHT, FACE = range(4)  # Where the penguin looks
DOWN, OPEN, UP = range(3)  # Wings
SIZE = (380, 372)  # Of the penguin on its sledge
WING_ANGLES = (24, 84, 142)  # 0 = down, 180 = up


def _wing(canvas: Canvas, x, y, side: int, angle: float, size, color) -> None:
    """The shoulder is at (x, y)"""
    width, length = size
    direction = pygame.Vector2(0, 1).rotate(-side * angle)
    center = pygame.Vector2(x, y) + direction * length * 0.38
    canvas.ellipse(*center, width, length, color, side * angle)


def _smile(canvas: Canvas, x, y, scale: float, happy: bool = True) -> None:
    """Face seen from the front"""
    for side in (-1, 1):
        canvas.ellipse(
            x + side * 21 * scale, y, 50 * scale, 56 * scale, WHITE, outlined=False
        )
    canvas.ellipse(x, y + 20 * scale, 76 * scale, 44 * scale, WHITE, outlined=False)
    for side in (-1, 1):
        eye = x + side * 21 * scale
        if happy:  # Closed eyes, like arches
            points = []
            for step in range(7):
                angle = math.pi * step / 6
                dx, dy = 10 * math.cos(angle), 9 * math.sin(angle)
                points.append((eye + dx * scale, y + 4 * scale - dy * scale))
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, OUTLINE, 5.5 * scale)
        else:
            canvas.ellipse(eye, y, 15 * scale, 19 * scale, OUTLINE, outlined=False)
            dx, dy = -3 * scale, -4 * scale
            canvas.ellipse(
                eye + dx, y + dy, 6 * scale, 6 * scale, WHITE, outlined=False
            )
        cheek = x + side * 35 * scale
        size = 17 * scale, 11 * scale
        canvas.ellipse(cheek, y + 18 * scale, *size, CHEEK, outlined=False)
    points = [(-15, 10), (15, 10), (0, 28)]
    canvas.polygon([(x + a * scale, y + b * scale) for a, b in points], ORANGE)


def _hat(canvas: Canvas, y: float, color, scale: float = 1.0) -> None:
    light = [int(c + (255 - c) * 0.35) for c in color]
    canvas.ellipse(0, y - 62 * scale, 40 * scale, 40 * scale, WHITE)
    points = []
    for step in range(13):
        angle = math.pi * step / 12
        dx, dy = 58 * math.cos(angle), 54 * math.sin(angle)
        points.append((dx * scale, y - dy * scale))
    canvas.polygon(points, color)
    for x in (-26, 0, 26):
        top = y - (44 - abs(x) * 0.5) * scale
        canvas.line((x * scale, y), (x * 0.7 * scale, top), light, 7 * scale)
    canvas.box(0, y, 126 * scale, 24 * scale, WHITE, 11 * scale)


def _head(canvas: Canvas, look: int) -> None:
    y = -92
    if look in (LEFT, RIGHT):  # The beak goes out of the head
        side = -1 if look == LEFT else 1
        points = [(side * 48, y - 2), (side * 88, y + 14), (side * 48, y + 22)]
        canvas.polygon(points, ORANGE)
    canvas.ellipse(0, y, 124, 112, NAVY)
    if look in (LEFT, RIGHT):
        canvas.ellipse(side * 38, y + 8, 42, 60, WHITE, outlined=False)
        canvas.ellipse(side * 40, y + 2, 14, 20, OUTLINE, outlined=False)
        canvas.ellipse(side * 42, y - 2, 5, 6, WHITE, outlined=False)
        canvas.ellipse(side * 28, y + 24, 18, 11, CHEEK, outlined=False)
    elif look == FACE:
        _smile(canvas, 0, y + 8, 1.0)
    else:
        canvas.ellipse(-22, y + 16, 46, 40, NAVY_LIGHT, 20, outlined=False)
    _hat(canvas, y - 24, RED)


def _scarf(canvas: Canvas, flutter: int) -> None:
    dark = (206, 150, 40)
    shift = 10 if flutter else -8
    points = [(40, -48), (92, -62 + shift), (132, -50 - shift)]
    points += [(128, -22 - shift), (88, -32 + shift), (42, -24)]
    canvas.polygon(points, YELLOW)
    canvas.line((112, -56), (108, -28 - shift), dark, 8)
    canvas.box(0, -40, 128, 28, YELLOW, 14)
    for x in (-38, -8, 22):
        canvas.line((x, -51), (x + 6, -29), dark, 8)


def _sledge(canvas: Canvas) -> None:
    wood, dark = (214, 142, 78), (160, 96, 56)
    for side in (-1, 1):
        canvas.box(side * 74, 130, 16, 46, dark, 6)
        canvas.box(side * 74, 152, 26, 12, (150, 166, 200), 6)
    canvas.box(0, 112, 202, 26, wood, 12)
    for x in (-50, 0, 50):
        canvas.line((x, 102), (x, 123), dark, 5)
    canvas.box(0, 98, 150, 16, RED, 8)


def create_penguin(look: int, wings: int, flutter: int = 0) -> pygame.Surface:
    """Seen from behind, sitting on the sledge. The snow is at the bottom of the image"""
    canvas = Canvas(*SIZE, offset=(0, 22))
    _sledge(canvas)
    for side in (-1, 1):
        canvas.ellipse(side * 74, 88, 56, 32, ORANGE, -side * 18)
    if wings != DOWN:
        for side in (-1, 1):
            _wing(canvas, side * 62, -14, side, WING_ANGLES[wings], (44, 118), WING)
    canvas.ellipse(0, 24, 168, 156, NAVY)
    canvas.ellipse(-10, 14, 110, 112, NAVY_LIGHT, 10, outlined=False)
    canvas.ellipse(4, 24, 112, 112, NAVY, 10, outlined=False)
    canvas.polygon([(-20, 88), (20, 88), (0, 112)], NAVY)
    if wings == DOWN:
        for side in (-1, 1):
            _wing(canvas, side * 74, -14, side, WING_ANGLES[DOWN], (42, 112), WING)
    _head(canvas, look)
    _scarf(canvas, flutter)
    return canvas.get()


def create_tucked_penguin(flutter: int) -> pygame.Surface:
    """Lying on the belly: small, and fast"""
    canvas = Canvas(*SIZE, offset=(0, 22))
    _sledge(canvas)
    for side in (-1, 1):
        _wing(canvas, side * 66, 52, side, 62, (40, 104), WING)
    canvas.ellipse(0, 12, 112, 96, NAVY)
    _hat(canvas, -6, RED, 0.92)
    _scarf_y = 14 if flutter else 6
    points = [(36, 22), (96, _scarf_y), (128, 30 - _scarf_y), (98, 36), (40, 44)]
    canvas.polygon(points, YELLOW)
    canvas.ellipse(0, 66, 160, 92, NAVY)
    canvas.ellipse(-12, 54, 104, 46, NAVY_LIGHT, 8, outlined=False)
    canvas.polygon([(-18, 88), (18, 88), (0, 64)], NAVY)
    for side in (-1, 1):
        canvas.ellipse(side * 46, 102, 54, 34, ORANGE, side * 20)
    return canvas.get()


def create_hero() -> pygame.Surface:
    """Seen from the front, for the party in the village"""
    canvas = Canvas(*SIZE, offset=(0, 22))
    for side in (-1, 1):
        canvas.ellipse(side * 40, 146, 66, 30, ORANGE)
        _wing(canvas, side * 66, -6, side, 138, (46, 122), WING)
    canvas.ellipse(0, 50, 172, 196, NAVY)
    canvas.ellipse(0, 66, 124, 154, WHITE, outlined=False)
    _head(canvas, FACE)
    _scarf(canvas, 0)
    return canvas.get()


def create_baby(hat: Sequence[int], wings_up: bool) -> pygame.Surface:
    """Waiting along the slope, and waving"""
    canvas = Canvas(190, 190, offset=(0, 8))
    grey, light = (150, 164, 196), (226, 234, 248)
    for side in (-1, 1):
        canvas.ellipse(side * 22, 74, 34, 18, ORANGE)
        angle = 140 if wings_up else 60
        _wing(canvas, side * 36, 16, side, angle, (26, 56), grey)
    canvas.ellipse(0, 34, 92, 84, grey)
    canvas.ellipse(0, 42, 62, 60, light, outlined=False)
    canvas.ellipse(0, -18, 88, 78, NAVY)
    _smile(canvas, 0, -12, 0.74, happy=wings_up)
    _hat(canvas, -38, hat, 0.66)
    return canvas.get()


def create_sliding_baby(hat: Sequence[int], wings_up: bool) -> pygame.Surface:
    """On the belly, seen from behind"""
    canvas = Canvas(190, 150, offset=(0, 14))
    grey, light = (150, 164, 196), (184, 196, 222)
    for side in (-1, 1):
        angle = 128 if wings_up else 76
        _wing(canvas, side * 34, 14, side, angle, (26, 58), grey)
    canvas.ellipse(0, -8, 74, 66, NAVY)
    _hat(canvas, -24, hat, 0.62)
    canvas.ellipse(0, 26, 96, 62, grey)
    canvas.ellipse(-8, 18, 58, 32, light, 8, outlined=False)
    canvas.polygon([(-10, 38), (10, 38), (0, 22)], light, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 26, 48, 32, 20, ORANGE, side * 24)
    return canvas.get()


def create_fish() -> pygame.Surface:
    canvas = Canvas(130, 100, outline=(150, 70, 30))
    canvas.polygon([(30, 0), (56, -28), (50, 0), (56, 28)], (255, 130, 50))
    canvas.polygon([(-8, -22), (20, -40), (24, -14)], (255, 130, 50))
    canvas.ellipse(-8, 0, 86, 54, (255, 176, 60))
    canvas.ellipse(-12, 9, 62, 26, (255, 220, 130), outlined=False)
    for x in (2, 16):
        canvas.ellipse(x, -4, 7, 24, (255, 140, 60), -12, outlined=False)
    canvas.ellipse(-30, -6, 17, 19, WHITE, outlined=False)
    canvas.ellipse(-31, -5, 9, 12, OUTLINE, outlined=False)
    return canvas.get()


def create_snowman() -> pygame.Surface:
    canvas = Canvas(230, 330, offset=(0, 4))
    for side in (-1, 1):
        elbow = (side * 88, -28)
        canvas.line((side * 46, 8), elbow, (130, 84, 62), 8)
        canvas.line(elbow, (side * 98, -56), (130, 84, 62), 6)
        canvas.line(elbow, (side * 108, -34), (130, 84, 62), 6)
    for y, size in ((84, 148), (-34, 108)):
        canvas.ellipse(0, y, size, size * 0.92, WHITE)
        canvas.ellipse(
            size * 0.1, y + size * 0.1, size * 0.72, size * 0.66, SNOW_SHADE, 0, False
        )
        canvas.ellipse(-size * 0.06, y - 4, size * 0.78, size * 0.74, WHITE, 0, False)
    for y in (50, 82, 112):
        canvas.ellipse(0, y, 12, 12, OUTLINE, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 20, -46, 12, 15, OUTLINE, outlined=False)
        canvas.ellipse(side * 34, -26, 17, 11, CHEEK, outlined=False)
    canvas.polygon([(-4, -38), (-2, -24), (-46, -24)], ORANGE)
    for step in range(5):
        canvas.ellipse(
            -16 + step * 8, -12 + 4 * math.sin(step * 0.8), 6, 6, OUTLINE, 0, False
        )
    canvas.box(0, 14, 88, 20, (80, 180, 130), 10)
    canvas.box(28, 40, 20, 48, (80, 180, 130), 6)
    _draw_top_hat(canvas, -88)
    return canvas.get()


def _draw_top_hat(canvas: Canvas, y: float) -> None:
    canvas.box(0, y - 30, 66, 54, (72, 66, 118), 6)
    canvas.box(0, y - 14, 66, 14, RED, 2, outlined=False)
    canvas.box(0, y, 104, 13, (72, 66, 118), 6)


def create_top_hat() -> pygame.Surface:
    canvas = Canvas(120, 90)
    _draw_top_hat(canvas, 24)
    return canvas.get()


def create_heap() -> pygame.Surface:
    canvas = Canvas(190, 130, outline=(120, 150, 204), offset=(0, 4))
    lumps = ((-46, 30, 74, 60), (44, 26, 84, 68), (0, 4, 96, 92))
    for x, y, width, height in lumps:
        canvas.ellipse(x, y, width, height, WHITE)
    for x, y, width, height in lumps:
        canvas.ellipse(x, y, width, height, WHITE, outlined=False)
    canvas.ellipse(50, 34, 62, 46, SNOW_SHADE, outlined=False)
    canvas.ellipse(12, 16, 62, 62, SNOW_SHADE, outlined=False)
    canvas.ellipse(-8, 8, 74, 74, WHITE, outlined=False)
    canvas.ellipse(38, 26, 56, 46, WHITE, outlined=False)
    for x, y in ((-30, 34), (20, 44), (-8, -20)):
        canvas.ellipse(x, y, 11, 8, SNOW_SHADE, outlined=False)
    return canvas.get()


def create_fir(variant: int, garland: bool = False) -> pygame.Surface:
    """With a lot of snow"""
    canvas = Canvas(260, 400, offset=(0, 6))
    rng = random.Random(variant)
    canvas.box(0, 168, 34, 44, (140, 92, 70), 4)
    green, dark = (
        ((58, 140, 118), (44, 112, 104))
        if variant
        else (
            (74, 152, 108),
            (54, 122, 96),
        )
    )
    for y, half in ((150, 112), (82, 92), (16, 70), (-44, 48)):
        top = y - 116
        points = [(-half, y), (0, top), (half, y)]
        points += [(half * 0.5, y + 12), (0, y), (-half * 0.5, y + 12)]
        canvas.polygon(points, green)
        right = [(0, top), (half, y), (half * 0.5, y + 12), (0, y)]
        canvas.polygon(right, dark, outlined=False)
        # Snow on the branches, dripping
        edge = half * 0.62
        snow = [(0, top)]
        for step in range(7):
            x = edge - step * edge / 3
            drip = 22 if step % 2 else 2
            snow.append((x, top + 116 * abs(x) / half * 0.95 + drip + 18))
        snow[1] = (edge, top + 116 * 0.62 + 2)
        snow[-1] = (-edge, top + 116 * 0.62 + 2)
        canvas.polygon(snow, WHITE, outlined=False)
        canvas.polygon(
            [(0, top + 8), snow[1], snow[2], (edge * 0.2, top + 52)],
            SNOW_SHADE,
            outlined=False,
        )
        if garland:
            for step in range(5):
                x = half * (-0.72 + step * 0.36)
                color = rng.choice((YELLOW, (255, 110, 120), (120, 220, 255)))
                light = [int(c + (255 - c) * 0.6) for c in color]
                canvas.ellipse(x, y - 8, 20, 20, color, outlined=False)
                canvas.ellipse(x, y - 8, 9, 9, light, outlined=False)
    if garland:
        canvas.polygon(star_points(0, -164, 30, 13), YELLOW)
    return canvas.get()


def star_points(x, y, outer, inner) -> List[Tuple[float, float]]:
    points = []
    for step in range(10):
        radius, angle = (inner if step % 2 else outer), step * math.pi / 5
        points.append((x + radius * math.sin(angle), y - radius * math.cos(angle)))
    return points


def create_igloo(lit: bool) -> pygame.Surface:
    canvas = Canvas(330, 210, offset=(0, 8))
    ice, line = (236, 246, 255), (176, 204, 238)

    def dome(x, width, height, color, outlined=True):
        points = []
        for step in range(25):
            angle = math.pi * step / 24
            points.append((x + width * math.cos(angle), 88 - height * math.sin(angle)))
        canvas.polygon(points, color, outlined)

    dome(0, 140, 158, ice)
    dome(34, 100, 130, (214, 230, 250), outlined=False)
    dome(-10, 118, 146, ice, outlined=False)
    for height in (38, 78, 116):
        half = 138 * math.sqrt(max(0.0, 1 - (height / 158) ** 2))
        canvas.line((-half, 88 - height), (half, 88 - height), line, 4)
        shift = 24 if height == 78 else 0
        for x in range(-4, 5):
            x = x * 48 + shift
            if abs(x) < half - 14:
                canvas.line((x, 88 - height), (x * 0.94, 50 - height), line, 4)
    dome(-30, 60, 82, ice)
    dome(-30, 41, 62, (255, 214, 110) if lit else (92, 116, 170))
    if lit:
        dome(-30, 24, 40, (255, 240, 180), outlined=False)
    return canvas.get()


def create_cabin() -> pygame.Surface:
    canvas = Canvas(330, 300, offset=(0, 6))
    wood, dark = (176, 112, 76), (140, 84, 62)
    canvas.box(76, -84, 36, 80, (150, 140, 160), 4)
    canvas.box(76, -126, 46, 16, WHITE, 7)
    canvas.polygon([(-108, 132), (-108, 0), (0, -92), (108, 0), (108, 132)], wood)
    for y in (16, 44, 72, 100):
        canvas.line((-106, y), (106, y), dark, 4)
    canvas.box(-44, 52, 54, 50, (255, 220, 120), 5)
    canvas.line((-44, 28), (-44, 76), dark, 6)
    canvas.line((-70, 52), (-18, 52), dark, 6)
    canvas.box(46, 84, 50, 92, (112, 66, 60), 6)
    canvas.ellipse(0, -34, 34, 34, (255, 220, 120))
    roof = [(-146, 18), (0, -128), (146, 18), (130, 40), (0, -88), (-130, 40)]
    canvas.polygon(roof, WHITE)
    canvas.polygon([(0, -120), (140, 20), (130, 34), (0, -94)], SNOW_SHADE, False)
    return canvas.get()


def create_bear() -> pygame.Surface:
    """A white bear, saying hello"""
    canvas = Canvas(240, 290, offset=(0, 6))
    fur, shade = (250, 250, 255), (220, 230, 246)
    canvas.ellipse(70, -66, 42, 96, fur, -28)
    canvas.ellipse(-76, 30, 42, 88, fur, -18)
    canvas.ellipse(0, 54, 158, 168, fur)
    canvas.ellipse(0, 72, 104, 112, shade, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 46, 128, 64, 34, fur)
        canvas.ellipse(side * 44, -106, 36, 36, fur)
        canvas.ellipse(side * 44, -104, 18, 18, CHEEK, outlined=False)
    canvas.ellipse(0, -66, 126, 106, fur)
    canvas.ellipse(0, -48, 54, 40, shade, outlined=False)
    canvas.ellipse(0, -60, 24, 16, OUTLINE, outlined=False)
    canvas.line((-12, -38), (0, -32), OUTLINE, 5)
    canvas.line((12, -38), (0, -32), OUTLINE, 5)
    for side in (-1, 1):
        canvas.ellipse(side * 28, -76, 12, 15, OUTLINE, outlined=False)
        canvas.ellipse(side * 42, -54, 20, 12, CHEEK, outlined=False)
    canvas.box(0, -12, 104, 24, (90, 180, 230), 12)
    canvas.box(34, 16, 24, 50, (90, 180, 230), 8)
    return canvas.get()


def create_lantern() -> pygame.Surface:
    """Paper lantern on a pole, in a halo"""
    canvas = Canvas(200, 330, offset=(0, 0))
    for size, alpha in ((180, 26), (140, 40), (104, 60)):
        canvas.ellipse(14, -70, size, size, (255, 214, 120, alpha), outlined=False)
    canvas.box(-44, 26, 11, 270, (110, 84, 110), 4)
    canvas.box(-16, -110, 70, 10, (110, 84, 110), 4)
    canvas.ellipse(-44, -110, 26, 14, WHITE, outlined=False)
    canvas.ellipse(14, -70, 56, 64, (255, 150, 80))
    canvas.ellipse(14, -70, 34, 60, (255, 200, 110), outlined=False)
    canvas.ellipse(14, -68, 16, 40, (255, 240, 190), outlined=False)
    canvas.box(14, -102, 26, 9, (110, 84, 110), 3)
    canvas.ellipse(-44, 158, 60, 20, WHITE, outlined=False)
    return canvas.get()


def create_flag(color) -> pygame.Surface:
    """Of a slalom"""
    canvas = Canvas(110, 210)
    canvas.box(-30, 6, 10, 180, (240, 240, 250), 4)
    canvas.polygon([(-26, -84), (40, -58), (-26, -30)], color)
    return canvas.get()


def create_crystal(color) -> pygame.Surface:
    canvas = Canvas(190, 210, outline=(60, 70, 130), offset=(0, 4))
    light = [int(c + (255 - c) * 0.55) for c in color]
    for x, top, half, lean in ((-46, -20, 22, -18), (48, -40, 22, 20), (0, -86, 32, 0)):
        tip = (x + lean, top)
        points = [(x - half, 88), (x - half + lean, top + 36), tip]
        points += [(x + half + lean, top + 36), (x + half, 88)]
        canvas.polygon(points, color)
        facet = [(x - half, 88), (x - half + lean, top + 36), tip, (x + lean / 2, 88)]
        canvas.polygon(facet, light, outlined=False)
    return canvas.get()


def create_star() -> pygame.Surface:
    canvas = Canvas(90, 90, outline=(190, 120, 30), border=3)
    canvas.polygon(star_points(0, 2, 36, 16), (255, 226, 110))
    return canvas.get()


def _create_range(
    image: pygame.Surface, rng, base: float, height: float, width: float, colors
) -> None:
    """Snowy mountains. The same on both sides of the panorama"""
    light, shade, rock = colors
    total = image.get_width()
    x = 0.0
    while x < total:
        w, h = rng.uniform(0.7, 1.25) * width, rng.uniform(0.55, 1.0) * height
        jags = [rng.uniform(-0.04, 0.04) for _ in range(8)]
        for left in (x - total, x):
            top = (left + w / 2, base - h)
            ridge = [top]
            for step in range(1, 5):
                shift = (0.1 if step % 2 else -0.06) + jags[step]
                ridge.append((left + w * (0.5 + shift), base - h * (1 - step / 4)))
            start, end = (left - w * 0.12, base), (left + w * 1.12, base)
            pygame.draw.polygon(image, light, [start, *ridge])
            pygame.draw.polygon(image, shade, [end, *ridge])
            # Rocks without snow
            for index, (a, b) in enumerate(((-0.17, 0.42), (0.2, 0.55), (-0.3, 0.7))):
                spot = pygame.Vector2(left + w * (0.5 + a), base - h * (1 - b - 0.05))
                size = w * (0.05 + jags[index + 5] * 0.4)
                points = [(0, -1.2), (1, 1), (0.2, 0.5), (-0.6, 1.1)]
                points = [spot + pygame.Vector2(p) * size for p in points]
                pygame.draw.polygon(image, rock, points)
        x += w * 0.8


MOUNTAINS = (  # Far then near range: light, shade, rock
    (
        ((226, 240, 252), (178, 206, 240), (196, 216, 240)),
        ((246, 250, 255), (160, 190, 230), (150, 172, 210)),
    ),
    (
        ((255, 206, 190), (206, 150, 190), (214, 160, 186)),
        ((255, 224, 206), (176, 124, 180), (160, 116, 168)),
    ),
    (
        ((66, 92, 156), (42, 60, 120), (46, 66, 124)),
        ((96, 124, 186), (46, 62, 124), (44, 56, 110)),
    ),
)
SKIES = (
    [(58, 148, 232), (128, 198, 246), (206, 234, 252), (232, 244, 254)],
    [(88, 76, 164), (206, 104, 158), (255, 168, 130), (255, 222, 170)],
    [(8, 10, 44), (20, 28, 84), (40, 66, 130), (72, 110, 164)],
)
VALLEYS = (  # Forests below the mountains, from the top to the bottom
    [(206, 228, 248), (190, 218, 242), (226, 240, 252)],
    [(250, 190, 176), (222, 156, 184), (196, 140, 190)],
    [(50, 74, 138), (26, 40, 92), (18, 26, 70)],
)
FORESTS = ((126, 172, 196), (168, 112, 164), (28, 46, 92))


def create_landscape(mood: int, width: int, height: int, horizon: int):
    """Mountains and valley, without the sky. Transparent at the top"""
    rng = random.Random(mood + 5)
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    below = height - horizon
    image.blit(vertical_gradient(width, below, VALLEYS[mood]), (0, horizon))
    far, near = MOUNTAINS[mood]
    _create_range(image, rng, horizon + 4, horizon * 0.95, width * 0.3, far)
    _create_range(image, rng, horizon + 14, horizon * 0.6, width * 0.2, near)
    forest = FORESTS[mood]
    haze = VALLEYS[mood][0]
    for row in range(12):
        ratio = row / 11
        y = horizon + 10 + below * 0.9 * ratio**1.5
        size = (10 + 34 * ratio) * height / 900
        color = [int(h + (f - h) * (0.25 + 0.6 * ratio)) for h, f in zip(haze, forest)]
        x = rng.uniform(0, size)
        while x < width:
            if rng.random() < 0.62:
                tall = size * rng.uniform(1.4, 2.4)
                for left in (x, x - width):
                    points = [(left - size / 2, y), (left, y - tall)]
                    pygame.draw.polygon(image, color, [*points, (left + size / 2, y)])
            elif mood == 2 and rng.random() < 0.5:  # Windows of the villages
                radius = max(1, round(size * 0.13))
                light = rng.choice(((255, 214, 120), (255, 190, 100), (255, 236, 180)))
                halo = [(c + 2 * d) // 3 for c, d in zip(light, VALLEYS[mood][1])]
                pygame.draw.circle(image, halo, (x, y - size * 0.3), 2.2 * radius)
                pygame.draw.circle(image, light, (x, y - size * 0.3), radius)
            x += size * rng.uniform(0.6, 1.3)
    image = image.convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def create_sky(mood: int, width: int, height: int) -> pygame.Surface:
    sky = vertical_gradient(width, height, SKIES[mood])
    rng = random.Random(mood)
    sun = (int(width * 0.3), int(height * (0.4 if mood == 0 else 0.64)))
    if mood == 2:
        return sky
    halos = ((0.34, 0.12), (0.25, 0.25), (0.17, 1.0))
    for radius, strength in halos:
        radius = int(radius * height)
        layer = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
        color = (255, 250, 214, int(255 * strength))
        pygame.draw.circle(layer, color, (radius, radius), radius)
        sky.blit(layer, layer.get_rect(center=sun))
    for _ in range(7):
        canvas = Canvas(300, 120)
        color = WHITE if mood == 0 else (255, 206, 196)
        for x, y, size in ((-80, 16, 76), (-30, -6, 104), (36, -2, 96), (90, 18, 70)):
            canvas.ellipse(x, y, size, size * 0.6, color, outlined=False)
        canvas.box(0, 32, 250, 24, color, 12, outlined=False)
        scale = rng.uniform(0.45, 0.9) * height / 320
        size = int(300 * scale), int(120 * scale)
        cloud = pygame.transform.smoothscale(canvas.get(), size)
        cloud.set_alpha(235 if mood == 0 else 190)
        x, y = rng.randint(0, width), rng.randint(0, int(height * 0.5))
        for left in (x, x - width):
            sky.blit(cloud, (left, y))
    return sky.convert()


def create_aurora(width: int, height: int, count: int) -> List[pygame.Surface]:
    """Opaque pictures of the night sky, played in a loop"""
    columns, rows = 120, 90
    u = np.linspace(0, 1, columns)[:, None]
    v = np.linspace(0, 1, rows)[None, :]
    rng = np.random.default_rng(4)
    frames = []
    background = vertical_gradient(width, height, SKIES[2])
    for _ in range(170):
        x, y = rng.integers(0, width), rng.integers(0, height)
        light = int(rng.integers(110, 255))
        radius = rng.choice((1, 1, 2)) * max(height / 420, 0.5)
        pygame.draw.circle(background, (light, light, 255), (x, y), radius)
    curtains = (  # Height, phase, strength, colors of the bottom and of the top
        (0.5, 0.0, 1.1, (70, 255, 160), (110, 90, 255)),
        (0.34, 2.1, 0.8, (80, 240, 200), (230, 90, 240)),
        (0.64, 4.0, 0.7, (150, 255, 120), (40, 170, 220)),
    )
    for frame in range(count):
        phase = 2 * math.pi * frame / count
        light = np.zeros((columns, rows, 3))
        for level, shift, strength, bottom, top in curtains:
            edge = level + 0.11 * np.sin(5 * u + shift + phase)
            edge = edge + 0.05 * np.sin(11 * u - 2 * shift - phase)
            above = edge - v
            glow = np.where(
                above > 0, np.exp(-np.abs(above) / 0.24), np.exp(above / 0.025)
            )
            rays = 0.7 + 0.3 * np.sin(38 * u + 3 * np.sin(6 * u + phase) + shift)
            rays = rays * (0.75 + 0.25 * np.sin(4 * u - phase + 2 * shift))
            ratio = np.clip(above / 0.45, 0, 1)[..., None]
            color = np.array(bottom) * (1 - ratio) + np.array(top) * ratio
            light += strength * 0.8 * (glow * rays)[..., None] * color
        small = pygame.surfarray.make_surface(np.clip(light, 0, 255).astype(np.uint8))
        image = pygame.transform.smoothscale(small, (width, height))
        image.blit(background, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        frames.append(image.convert())
    return frames


def darken(image: pygame.Surface, color: Sequence[int]) -> pygame.Surface:
    image = image.copy()
    image.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image

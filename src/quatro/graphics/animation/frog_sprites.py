"""Images of the frog jumping on the pond."""

import math
import random
from typing import Sequence

import pygame

from quatro.graphics.canvas import Canvas, vertical_gradient

OUTLINE = (34, 50, 62)
WHITE = (255, 255, 255)
GREEN, GREEN_LIGHT, GREEN_DARK = (104, 206, 84), (176, 236, 120), (70, 166, 74)
CHEEK, MOUTH, TONGUE = (255, 150, 150), (150, 44, 72), (255, 120, 140)
GOLD, GOLD_LIGHT = (255, 206, 64), (255, 238, 150)
FRIENDS = ((255, 138, 178), (96, 186, 250), (255, 204, 72), (184, 140, 250))
FRIENDS += ((255, 152, 84), (80, 214, 190), (236, 110, 110), (150, 210, 80))

MORNING, RAIN, SUNSET, NIGHT = range(4)
WATERS = (  # From the top to the bottom of the screen
    [(188, 236, 214), (104, 208, 196), (52, 168, 182), (34, 132, 168)],
    [(150, 186, 196), (98, 148, 176), (66, 118, 158), (48, 92, 138)],
    [(255, 206, 150), (250, 150, 130), (202, 102, 142), (118, 70, 142)],
    [(72, 92, 170), (40, 56, 130), (24, 34, 96), (16, 20, 68)],
)
GRASSES = ((120, 200, 96), (92, 158, 104), (186, 178, 96), (36, 66, 92))
TINTS = (None, (214, 226, 240), (255, 222, 204), (150, 164, 228))


def mix(color, other, ratio: float):
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def _crown(canvas: Canvas, x: float, y: float, scale: float = 1.0) -> None:
    points = [(-24, 14), (-28, -16), (-12, 0), (0, -24), (12, 0), (28, -16), (24, 14)]
    canvas.polygon([(x + a * scale, y + b * scale) for a, b in points], GOLD)
    for a, b in ((-28, -16), (0, -24), (28, -16)):
        size = 9 * scale
        canvas.ellipse(
            x + a * scale, y + b * scale, size, size, GOLD_LIGHT, outlined=False
        )


def _foot(canvas: Canvas, x: float, y: float, side: int, color) -> None:
    for toe in (-1, 0, 1):
        canvas.ellipse(x + side * 4 + toe * 15, y + 6 - 5 * abs(toe), 17, 24, color)
    canvas.ellipse(x, y - 4, 40, 22, color, outlined=False)


def _back(canvas: Canvas, blink: bool) -> None:
    """Body and head, seen from behind and above"""
    canvas.ellipse(0, 26, 142, 136, GREEN)
    canvas.ellipse(0, -36, 146, 100, GREEN)
    canvas.ellipse(0, 8, 132, 110, GREEN, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 27, 26, 17, 96, GREEN_LIGHT, -side * 8, outlined=False)
        canvas.ellipse(side * 52, 30, 20, 24, GREEN_DARK, outlined=False)
        canvas.ellipse(side * 48, 62, 14, 16, GREEN_DARK, outlined=False)
        canvas.ellipse(side * 60, -30, 22, 15, CHEEK, outlined=False)
        canvas.ellipse(side * 44, -78, 58, 56, GREEN)
        canvas.ellipse(side * 42, -56, 50, 40, GREEN, outlined=False)
        if blink:
            canvas.line((side * 44 - 17, -78), (side * 44 + 17, -78), OUTLINE, 6)
        else:
            canvas.ellipse(side * 44, -84, 40, 38, WHITE, outlined=False)
            canvas.ellipse(side * 42, -89, 22, 24, OUTLINE, outlined=False)
            canvas.ellipse(side * 42 - 4, -94, 8, 8, WHITE, outlined=False)
    canvas.ellipse(0, 6, 15, 17, GREEN_DARK, outlined=False)
    _crown(canvas, 0, -66)


def create_frog(blink: bool = False) -> pygame.Surface:
    """Sitting, seen from behind. Centered on its belly"""
    canvas = Canvas(280, 270, OUTLINE, offset=(0, 4))
    for side in (-1, 1):
        canvas.ellipse(side * 70, -6, 28, 56, GREEN, side * 40)
        canvas.ellipse(side * 94, 12, 26, 20, GREEN_LIGHT)
        _foot(canvas, side * 92, 92, side, GREEN_LIGHT)
        canvas.ellipse(side * 74, 60, 62, 92, GREEN, side * 24)
        canvas.ellipse(side * 80, 52, 28, 50, GREEN_DARK, side * 24, outlined=False)
    _back(canvas, blink)
    return canvas.get()


def create_leaping_frog() -> pygame.Surface:
    """Stretched in the air"""
    canvas = Canvas(280, 420, OUTLINE, offset=(0, -26))
    for side in (-1, 1):
        canvas.ellipse(side * 78, -74, 28, 84, GREEN, side * 138)
        canvas.ellipse(side * 104, -106, 30, 24, GREEN_LIGHT)
        canvas.ellipse(side * 50, 166, 24, 84, GREEN, -side * 10)
        _foot(canvas, side * 44, 200, side, GREEN_LIGHT)
        canvas.ellipse(side * 56, 102, 44, 104, GREEN, side * 14)
    _back(canvas, False)
    return canvas.get()


def create_singer(color: Sequence[int], singing: bool, crown=False) -> pygame.Surface:
    """Seen from the front"""
    canvas = Canvas(230, 230, OUTLINE, offset=(0, 14))
    light, dark = mix(color, WHITE, 0.55), mix(color, (0, 0, 40), 0.18)
    for side in (-1, 1):
        canvas.ellipse(side * 64, 48, 52, 76, color, side * 22)
        canvas.ellipse(side * 74, 84, 58, 22, light)
    canvas.ellipse(0, 40, 120, 104, color)
    canvas.ellipse(0, 50, 84, 78, light, outlined=False)
    canvas.ellipse(0, -18, 142, 98, color)
    for side in (-1, 1):
        canvas.ellipse(side * 42, -60, 56, 54, color)
        canvas.ellipse(side * 40, -38, 48, 36, color, outlined=False)
        canvas.ellipse(side * 42, -62, 39, 38, WHITE, outlined=False)
        canvas.ellipse(side * 40, -60, 21, 24, OUTLINE, outlined=False)
        canvas.ellipse(side * 40 - 5, -66, 9, 9, WHITE, outlined=False)
        canvas.ellipse(side * 52, -10, 24, 15, CHEEK, outlined=False)
        canvas.ellipse(side * 32, 88, 32, 18, light)
        canvas.ellipse(side * 9, -30, 5, 5, dark, outlined=False)
    if singing:
        canvas.ellipse(0, 32, 76, 46, light)
        canvas.ellipse(0, 2, 58, 40, MOUTH)
        canvas.ellipse(0, 12, 36, 18, TONGUE, outlined=False)
    else:
        points = []
        for step in range(9):
            angle = math.pi * (0.15 + 0.7 * step / 8)
            points.append((40 * math.cos(angle), -14 + 22 * math.sin(angle)))
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, OUTLINE, 6)
    if crown:
        _crown(canvas, 0, -76)
    return canvas.get()


def create_umbrella() -> pygame.Surface:
    """A leaf against the rain"""
    canvas = Canvas(230, 150, OUTLINE)
    canvas.line((18, 10), (34, 72), (90, 140, 70), 9)
    points = [(-104, 22), (-84, -24), (-34, -56), (20, -58), (74, -34), (104, 14)]
    points += [(66, 6), (34, 20), (0, 8), (-34, 24), (-66, 10)]
    canvas.polygon(points, (132, 214, 96))
    for end in ((-82, -2), (-34, 10), (34, 8), (80, -8)):
        canvas.line((0, -52), end, (92, 176, 82), 5)
    return canvas.get()


def create_pad(variant: int) -> pygame.Surface:
    """Leaf of a water lily, seen in perspective"""
    canvas = Canvas(270, 180, OUTLINE, offset=(0, -4))
    color = ((112, 200, 92), (92, 186, 104), (146, 208, 84))[variant % 3]
    dark, light = mix(color, (20, 80, 70), 0.45), mix(color, WHITE, 0.3)
    notch = (60, 118, 250)[variant % 3]

    def leaf(size, shift=0.0, opening=13):
        points = [(0, shift)]
        for step in range(33):
            angle = math.radians(notch + opening + step * (360 - 2 * opening) / 32)
            points.append(
                (124 * size * math.cos(angle), shift + 74 * size * math.sin(angle))
            )
        return points

    canvas.polygon(leaf(1.0, 11), dark)
    canvas.polygon(leaf(1.0), color)
    canvas.polygon(leaf(0.9), light, outlined=False)
    canvas.polygon(leaf(0.84), color, outlined=False)
    for step in range(9):
        angle = math.radians(notch + 36 + step * 36)
        end = 98 * math.cos(angle), 58 * math.sin(angle)
        canvas.line((0, 0), end, mix(color, dark, 0.45), 4)
    canvas.ellipse(0, 0, 18, 11, light, outlined=False)
    if variant % 3 == 2:  # Dew
        for x, y in ((-70, -18), (48, 34), (66, -24)):
            canvas.ellipse(x, y, 15, 10, (220, 250, 255), outlined=False)
            canvas.ellipse(x - 2, y - 2, 6, 4, WHITE, outlined=False)
    return canvas.get()


def _petal(canvas: Canvas, x, y, size, angle: float, color) -> None:
    """Pointed, going outside from (x, y). 0 = up"""
    width, length = size
    points = []
    for a, b in ((0, 0), (-0.5, 0.35), (-0.42, 0.7), (0, 1), (0.42, 0.7), (0.5, 0.35)):
        point = pygame.Vector2(a * width, -b * length).rotate(angle)
        points.append((x + point.x, y + point.y))
    canvas.polygon(points, color)
    inner = []
    for a, b in ((0, 0.12), (-0.24, 0.4), (0, 0.8), (0.24, 0.4)):
        point = pygame.Vector2(a * width, -b * length).rotate(angle)
        inner.append((x + point.x, y + point.y))
    canvas.polygon(inner, mix(color, WHITE, 0.45), outlined=False)


PINK, PINK_DARK = (255, 168, 206), (240, 120, 176)


def create_lotus_bud(color=PINK_DARK) -> pygame.Surface:
    canvas = Canvas(150, 170, OUTLINE, offset=(0, 60))
    for angle in (-34, 34):
        _petal(canvas, 0, 0, (54, 84), angle, mix(color, (150, 60, 140), 0.25))
    for angle in (-15, 15):
        _petal(canvas, 0, 0, (58, 106), angle, color)
    _petal(canvas, 0, 2, (62, 112), 0, mix(color, WHITE, 0.3))
    return canvas.get()


def create_lotus(front: bool, color=PINK) -> pygame.Surface:
    """Open. The frog sits between the back and the front"""
    canvas = Canvas(330, 290, OUTLINE, offset=(0, 30))
    dark = mix(color, PINK_DARK, 0.6)
    if front:
        for angle in (-118, 118, -148, 148, 180):
            _petal(canvas, 0, 14, (70, 86), angle, color)
        return canvas.get()
    for angle in (-92, 92, -64, 64, -36, 36, -12, 12):
        _petal(canvas, 0, 6, (74, 138), angle, dark)
    for angle in (-78, 78, -50, 50, -24, 24, 0):
        _petal(canvas, 0, 12, (70, 112), angle, color)
    canvas.ellipse(0, 16, 124, 66, GOLD)
    canvas.ellipse(0, 12, 92, 44, GOLD_LIGHT, outlined=False)
    return canvas.get()


def create_mushroom() -> pygame.Surface:
    """A trampoline on a small island"""
    canvas = Canvas(290, 290, OUTLINE, offset=(0, 0))
    canvas.ellipse(0, 96, 250, 84, (84, 150, 90))
    canvas.ellipse(0, 88, 226, 66, (126, 200, 104), outlined=False)
    for x in (-98, -76, 80, 102):
        for lean in (-6, 0, 7):
            canvas.line((x, 92), (x + lean, 66), (80, 164, 84), 5)
    canvas.box(0, 52, 66, 84, (255, 240, 214), 24)
    canvas.box(16, 56, 18, 70, (234, 208, 186), 9, outlined=False)
    canvas.ellipse(0, 2, 232, 60, (214, 176, 166))
    points = []
    for step in range(25):
        angle = math.pi * step / 24
        points.append((120 * math.cos(angle), 4 - 116 * math.sin(angle)))
    canvas.polygon(points, (240, 78, 88))
    canvas.ellipse(0, 4, 238, 34, (240, 78, 88), outlined=False)
    canvas.ellipse(-46, -66, 60, 32, (255, 130, 124), 26, outlined=False)
    spots = ((-76, -18, 40, 34), (-14, -40, 54, 42), (54, -62, 38, 30))
    for x, y, width, height in (*spots, (82, -10, 40, 32), (22, 6, 42, 20)):
        canvas.ellipse(x, y, width, height, WHITE, outlined=False)
    return canvas.get()


def create_turtle(stroke: bool) -> pygame.Surface:
    """Swimming away from us"""
    canvas = Canvas(330, 290, OUTLINE, offset=(0, 14))
    skin, shell, line = (126, 206, 160), (190, 134, 84), (142, 92, 66)
    angle = 64 if stroke else 24
    for side in (-1, 1):
        canvas.ellipse(side * 112, -34 + angle * 0.3, 44, 98, skin, side * angle)
        canvas.ellipse(side * 92, 78 - angle * 0.2, 38, 64, skin, -side * angle)
    canvas.ellipse(0, -102, 88, 80, skin)
    for side in (-1, 1):
        canvas.ellipse(side * 30, -118, 26, 28, WHITE)
        canvas.ellipse(side * 30, -123, 14, 16, OUTLINE, outlined=False)
        canvas.ellipse(side * 36, -94, 16, 10, CHEEK, outlined=False)
    canvas.ellipse(0, 18, 218, 176, line)
    canvas.ellipse(0, 6, 206, 160, shell, outlined=False)
    canvas.ellipse(0, 2, 168, 124, mix(shell, GOLD_LIGHT, 0.28), outlined=False)
    hexagon = [(44 * math.cos(a), 34 * math.sin(a)) for a in _angles(6)]
    canvas.polygon(hexagon, mix(shell, GOLD_LIGHT, 0.5), outlined=False)
    for x, y in hexagon:
        canvas.line((x, y), (2.1 * x, 2.05 * y), line, 6)
    for start, end in zip(hexagon, hexagon[1:] + hexagon[:1]):
        canvas.line(start, end, line, 6)
    return canvas.get()


def _angles(count: int) -> Sequence[float]:
    return [2 * math.pi * index / count for index in range(count)]


def create_crocodile(happy: bool) -> pygame.Surface:
    """A long friend looking like a log"""
    canvas = Canvas(760, 220, OUTLINE, offset=(0, 20))
    skin, belly, dark = (116, 176, 96), (196, 222, 138), (84, 140, 84)
    canvas.polygon([(250, -16), (354, -44), (330, 16), (250, 40)], skin)
    canvas.box(40, 10, 520, 104, skin, 48)
    canvas.box(40, 44, 470, 28, belly, 14, outlined=False)
    for x in range(-150, 290, 54):
        canvas.ellipse(x, -34, 32, 17, dark, outlined=False)
        canvas.ellipse(x + 26, -10, 28, 14, dark, outlined=False)
    canvas.ellipse(-236, 14, 220, 100, skin)
    canvas.ellipse(-236, 42, 178, 36, belly, outlined=False)
    for x in (-290, -262):
        canvas.ellipse(x - 30, -8, 9, 7, dark, outlined=False)
    for x in (-214, -152):
        canvas.ellipse(x, -44, 56, 54, skin)
        canvas.ellipse(x, -22, 48, 36, skin, outlined=False)
        if happy:
            points = []
            for step in range(7):
                angle = math.pi * step / 6
                points.append((x + 15 * math.cos(angle), -38 - 13 * math.sin(angle)))
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, OUTLINE, 6)
        else:
            canvas.ellipse(x, -46, 37, 36, WHITE, outlined=False)
            canvas.ellipse(x + 3, -48, 19, 22, OUTLINE, outlined=False)
            canvas.ellipse(x, -53, 8, 8, WHITE, outlined=False)
    points = [(-326, 20), (-290, 34), (-240, 36), (-190, 28), (-158, 10)]
    for start, end in zip(points, points[1:]):
        canvas.line(start, end, OUTLINE, 6)
    canvas.ellipse(-160, 20, 30, 18, CHEEK, outlined=False)
    return canvas.get()


def create_dragonfly(wings_up: bool) -> pygame.Surface:
    canvas = Canvas(150, 130, OUTLINE, border=3)
    wing = (206, 244, 255)
    angle = 18 if wings_up else -14
    for side in (-1, 1):
        canvas.ellipse(side * 36, -14, 62, 19, wing, side * angle)
        canvas.ellipse(side * 32, 10, 52, 17, wing, -side * angle)
    for step in range(5):
        canvas.ellipse(0, 46 - step * 9, 11, 13, (90, 160, 250))
    canvas.ellipse(0, -6, 22, 32, (90, 160, 250))
    canvas.ellipse(0, -28, 26, 22, (120, 190, 255))
    for side in (-1, 1):
        canvas.ellipse(side * 10, -32, 14, 14, WHITE)
        canvas.ellipse(side * 10, -33, 7, 8, OUTLINE, outlined=False)
    return canvas.get()


def create_firefly(wings_up: bool) -> pygame.Surface:
    canvas = Canvas(150, 150, OUTLINE, border=3)
    for size, alpha in ((136, 34), (104, 56), (76, 90)):
        canvas.ellipse(0, 12, size, size, (255, 244, 130, alpha), outlined=False)
    angle = 40 if wings_up else 8
    for side in (-1, 1):
        canvas.ellipse(side * 23, -8, 38, 19, (226, 240, 255), side * angle)
    canvas.ellipse(0, 14, 33, 38, (255, 240, 110))
    canvas.ellipse(0, 18, 18, 20, (255, 255, 220), outlined=False)
    canvas.ellipse(0, -12, 30, 26, (116, 80, 96))
    for side in (-1, 1):
        canvas.ellipse(side * 8, -14, 10, 11, WHITE, outlined=False)
        canvas.ellipse(side * 8, -14, 5, 6, OUTLINE, outlined=False)
    return canvas.get()


def create_koi(color: Sequence[int], bend: int) -> pygame.Surface:
    """Under the water, swimming to the right"""
    canvas = Canvas(190, 100, OUTLINE, border=0)
    white = (255, 244, 234)
    tail = -14 if bend else 14
    canvas.polygon([(-50, 0), (-88, tail - 18), (-76, tail), (-88, tail + 18)], white)
    for side in (-1, 1):
        canvas.ellipse(22, side * 24, 32, 17, white, side * 30, outlined=False)
    canvas.ellipse(0, 0, 120, 38, white, outlined=False)
    canvas.ellipse(34, 0, 46, 32, color, outlined=False)
    canvas.ellipse(-16, -3, 40, 27, color, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(48, side * 11, 7, 7, OUTLINE, outlined=False)
    image = canvas.get()
    image.fill((255, 255, 255, 150), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def create_note(kind: int, color: Sequence[int]) -> pygame.Surface:
    canvas = Canvas(90, 100, (50, 40, 84))
    if kind:
        for x in (-22, 20):
            canvas.box(x + 10, -6, 8, 56, color, 2)
            canvas.ellipse(x, 24, 27, 21, color, 20)
        canvas.polygon([(-16, -36), (34, -36), (34, -20), (-16, -20)], color)
    else:
        canvas.box(8, -8, 9, 64, color, 3)
        canvas.polygon([(6, -40), (34, -18), (30, 4), (8, -14)], color)
        canvas.ellipse(-4, 24, 31, 24, color, 20)
    return canvas.get()


def create_reeds(variant: int) -> pygame.Surface:
    canvas = Canvas(220, 330, OUTLINE, offset=(0, 10))
    rng = random.Random(variant)
    for step in range(9):
        x = -72 + step * 18
        height = rng.uniform(120, 230)
        bend = (x + rng.uniform(-30, 30)) * 0.45
        color = rng.choice(((96, 176, 88), (74, 150, 82), (130, 196, 92)))
        points = [(x - 9, 146), (x + bend * 0.4 - 7, 146 - height * 0.5)]
        points += [(x + bend, 146 - height), (x + bend * 0.4 + 7, 146 - height * 0.5)]
        canvas.polygon([*points, (x + 9, 146)], color)
    for x, top in ((-34, -92), (22, -116), (56, -66)):
        canvas.box(x, (146 + top) / 2, 6, 146 - top, (112, 160, 84), 2)
        canvas.box(x, top, 24, 66, (150, 96, 62), 12)
        canvas.box(x - 4, top - 4, 5, 46, (190, 130, 86), 2, outlined=False)
    return canvas.get()


def create_bush(variant: int) -> pygame.Surface:
    canvas = Canvas(330, 250, OUTLINE, offset=(0, 16))
    color = ((92, 176, 96), (116, 190, 86))[variant % 2]
    lumps = ((-90, 30, 130, 110), (90, 34, 130, 104), (0, -14, 180, 164))
    for x, y, width, height in lumps:
        canvas.ellipse(x, y, width, height, color)
    for x, y, width, height in lumps:
        canvas.ellipse(x, y, width, height, color, outlined=False)
    for x, y, width, height in lumps:
        light = mix(color, WHITE, 0.22)
        canvas.ellipse(x - 12, y - 18, width * 0.6, height * 0.5, light, 0, False)
    petals = (((255, 250, 250), GOLD), ((255, 160, 200), WHITE))[variant % 2]
    for x, y in ((-98, 20), (-38, -46), (20, 12), (52, -40), (104, 30), (-44, 42)):
        for angle in _angles(5):
            dx, dy = 11 * math.cos(angle), 11 * math.sin(angle)
            canvas.ellipse(x + dx, y + dy, 15, 15, petals[0], outlined=False)
        canvas.ellipse(x, y, 11, 11, petals[1], outlined=False)
    return canvas.get()


def create_willow() -> pygame.Surface:
    canvas = Canvas(430, 520, OUTLINE, offset=(0, 10))
    canvas.polygon([(-34, 236), (-20, 20), (26, 20), (40, 236)], (150, 108, 82))
    color, light = (108, 186, 100), (150, 214, 116)
    for x, y, size in ((-100, -60, 190), (100, -56, 190), (0, -120, 240)):
        canvas.ellipse(x, y, size, size * 0.86, color)
    canvas.ellipse(0, -70, 290, 170, color, outlined=False)
    for step in range(13):  # Hanging branches
        x = -180 + step * 30
        length = 130 + 46 * math.sin(step * 2.2)
        canvas.box(x, -60 + length / 2, 19, length, light if step % 2 else color, 9)
    canvas.ellipse(-30, -150, 130, 60, light, outlined=False)
    return canvas.get()


def create_wavelet(alpha: int) -> pygame.Surface:
    image = Canvas(150, 44, border=0)
    for x, y, width in ((-16, -6, 96), (30, 8, 64)):
        image.ellipse(x, y, width, 6, (255, 255, 255, alpha), outlined=False)
    return image.get()


def create_duckweed() -> pygame.Surface:
    canvas = Canvas(130, 70, border=0)
    rng = random.Random(3)
    for _ in range(15):
        x, y = rng.uniform(-50, 50), rng.uniform(-22, 22)
        color = rng.choice(((130, 206, 110), (100, 184, 100), (160, 220, 120)))
        canvas.ellipse(x, y, 17, 11, color, outlined=False)
    return canvas.get()


def create_perch(width: int, height: int, count: int) -> pygame.Surface:
    """Branch of the choir in the foliage, on top of the screen"""
    canvas = Canvas(720, 180, OUTLINE, offset=(0, -90))
    rng = random.Random(1)
    for color, y, size in (((50, 128, 92), 62, 120), ((70, 156, 98), 28, 116)):
        for index in range(9):
            x = -352 + index * 88 + rng.uniform(-12, 12)
            shift = rng.uniform(-8, 12)
            canvas.ellipse(x, y + shift, size, size * 0.9, color, 0, y > 40)
        canvas.box(0, y - 60, 760, 124, color, 0, outlined=False)
        for index in range(9):
            x = -352 + index * 88
            canvas.ellipse(x, y, size * 0.9, size * 0.7, color, outlined=False)
    for index in range(16):  # Lighter leaves
        x, y = -345 + index * 46, 24 + 46 * rng.random()
        angle = rng.choice((-35, 25, 50))
        canvas.ellipse(x, y, 34, 15, (104, 186, 112), angle, outlined=False)
    canvas.box(0, 104, 676, 22, (166, 116, 80), 11)
    canvas.box(-10, 99, 620, 6, (206, 156, 108), 3, outlined=False)
    for x, angle in ((-326, 30), (326, -30), (-300, -24), (304, 26)):
        canvas.ellipse(x, 98, 54, 24, (134, 212, 100), angle)
    for index in range(count + 1):
        x = -300 + 600 * index / count
        canvas.ellipse(x, 124, 20, 27, (134, 212, 100), 20 - 40 * (index % 2))
    return pygame.transform.smoothscale(canvas.get(), (width, height))


def create_small_flower(color: Sequence[int]) -> pygame.Surface:
    """Floats between the big leaves"""
    canvas = Canvas(120, 80, OUTLINE, border=3, offset=(0, 8))
    for x, y in ((-28, 6), (26, 10)):
        canvas.ellipse(x, y, 44, 25, (96, 184, 104))
    for angle in (-80, 80, -48, 48, -16, 16):
        _petal(canvas, 0, 4, (20, 36), angle, color)
    canvas.ellipse(0, 4, 18, 11, GOLD, outlined=False)
    return canvas.get()


def create_moon(size: int) -> pygame.Surface:
    canvas = Canvas(size, size, border=0)
    for radius, alpha in ((1.0, 26), (0.86, 40), (0.74, 64)):
        canvas.ellipse(0, 0, radius * size, radius * size, (255, 246, 200, alpha))
    canvas.ellipse(0, 0, 0.6 * size, 0.6 * size, (255, 248, 214), outlined=False)
    for x, y, r in ((-0.12, -0.08, 0.11), (0.1, 0.05, 0.15), (-0.06, 0.15, 0.08)):
        canvas.ellipse(x * size, y * size, r * size, r * size, (240, 224, 176), 0, 0)
    return canvas.get()


def create_moon_reflection() -> pygame.Surface:
    """Disk of light cut by the waves"""
    canvas = Canvas(700, 430, border=0)
    for radius, alpha in ((1.0, 30), (0.86, 46), (0.72, 80)):
        color = (255, 244, 190, alpha)
        canvas.ellipse(0, 0, 690 * radius, 410 * radius, color, outlined=False)
    canvas.ellipse(0, 0, 430, 250, (255, 248, 214, 235), outlined=False)
    for step in range(9):
        y = -104 + 26 * step
        half = 215 * math.sqrt(max(0.0, 1 - (y / 125) ** 2))
        x = half * (1 if step % 2 else -1)
        canvas.ellipse(x, y, 130, 9, (150, 160, 210, 255), outlined=False)
        canvas.ellipse(-x * 1.25, y + 10, 110, 9, (255, 248, 214), outlined=False)
    return canvas.get()


def create_night_sky(width: int, height: int) -> pygame.Surface:
    """With the trees of the other side of the pond at the bottom"""
    colors = [(10, 12, 52), (26, 34, 98), (64, 76, 156), (128, 120, 190)]
    sky = vertical_gradient(width, height, colors)
    rng = random.Random(2)
    for _ in range(130):
        light = rng.randint(130, 255)
        position = rng.randint(0, width), rng.randint(0, int(height * 0.8))
        radius = rng.choice((1, 1, 2)) * max(height / 400, 0.5)
        pygame.draw.circle(sky, (light, light, 255), position, radius)
    for color, size in (((48, 58, 124), 0.2), ((30, 40, 92), 0.12)):
        x = -20.0
        while x < width:
            tall = height * size * rng.uniform(0.5, 1.0)
            wide = height * 0.1 * rng.uniform(0.8, 1.6)
            pygame.draw.ellipse(sky, color, (x, height - tall, wide, 2 * tall))
            x += wide * 0.55
    return sky

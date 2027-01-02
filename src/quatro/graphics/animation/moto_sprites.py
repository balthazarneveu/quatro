"""The three motorcyclists: a lion, a unicorn and a dinosaur, from behind and from the front.

The wheel touches the bottom of the images.
"""

import math
from typing import NamedTuple

import pygame

from quatro.graphics.canvas import Canvas

LION, UNICORN, DINO = RIDERS = range(3)
SIZE = (250, 380)
WHITE, BLACK = (255, 255, 255), (44, 42, 58)
CHROME = (196, 202, 218)
TROUSERS = (50, 56, 84)
CHEEK = (255, 150, 160)
RAINBOW = ((255, 110, 130), (255, 190, 80), (255, 236, 110), (120, 220, 150))
RAINBOW += ((110, 190, 255), (190, 140, 250))


class Style(NamedTuple):
    bike: tuple
    dark: tuple  # Lower part of the motorcycle
    light: tuple
    jacket: tuple
    belt: tuple
    badge: tuple
    fur: tuple
    helmet: tuple
    stripe: tuple


STYLES = (
    Style(
        bike=(232, 60, 66),
        dark=(170, 34, 54),
        light=(255, 210, 190),
        jacket=(62, 84, 150),
        belt=(44, 62, 116),
        badge=(255, 214, 70),
        fur=(246, 186, 92),
        helmet=(232, 60, 66),
        stripe=WHITE,
    ),
    Style(
        bike=(255, 124, 190),
        dark=(206, 74, 150),
        light=(255, 222, 240),
        jacket=(150, 116, 232),
        belt=(112, 80, 190),
        badge=(255, 236, 130),
        fur=(252, 246, 255),
        helmet=(255, 150, 206),
        stripe=(255, 236, 130),
    ),
    Style(
        bike=(52, 170, 220),
        dark=(28, 116, 172),
        light=(206, 242, 255),
        jacket=(255, 150, 60),
        belt=(214, 106, 36),
        badge=(255, 246, 190),
        fur=(112, 200, 96),
        helmet=(52, 170, 220),
        stripe=(255, 214, 70),
    ),
)
MANE = (190, 104, 44)  # Of the lion
SPIKES = (255, 206, 80)  # Of the dinosaur


def _mix(color, other, ratio: float) -> tuple:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def _draw_star(canvas: Canvas, x, y, radius: float, color) -> None:
    points = []
    for step in range(10):
        angle, length = math.pi * step / 5, radius * (0.48 if step % 2 else 1)
        points.append((x + length * math.sin(angle), y - length * math.cos(angle)))
    canvas.polygon(points, color, outlined=False)


def _draw_badge(canvas: Canvas, kind: int, y: float) -> None:
    """On the jacket: a lightning, a star or a footprint"""
    color = STYLES[kind].badge
    if kind == LION:
        points = [(-7, -26), (16, -26), (4, -4), (20, -4), (-10, 32), (-2, 6), (-18, 6)]
        canvas.polygon([(a, b + y) for a, b in points], color, outlined=False)
    elif kind == UNICORN:
        _draw_star(canvas, 0, y + 2, 28, color)
    else:
        canvas.ellipse(0, y + 12, 30, 26, color, outlined=False)
        for x, angle in ((-17, -24), (0, 0), (17, 24)):
            canvas.ellipse(x, y - 10 + abs(x) / 3, 11, 22, color, angle, False)


def _draw_sides(canvas: Canvas, kind: int, front: bool) -> None:
    """Mirrors, handlebars, arms and legs"""
    style = STYLES[kind]
    hand = style.fur
    for side in (-1, 1):
        canvas.line((side * 56, -40), (side * 84, -74), canvas.outline, 9)
        canvas.ellipse(side * 90, -82, 30, 22, CHROME, side * 15)
        if front:
            canvas.ellipse(side * 90, -82, 18, 11, (150, 206, 240), side * 15, False)
        canvas.box(side * 82, -34, 42, 14, BLACK, 6)
        if kind == UNICORN:  # Ribbons in the wind
            for index, color in enumerate(RAINBOW[::2]):
                end = side * (116 - 5 * index), -16 + 12 * index
                canvas.line((side * 100, -33), end, color, 6)
    for side in (-1, 1):
        canvas.ellipse(side * 58, -58, 38, 78, style.jacket, side * 32)
        canvas.ellipse(side * 78, -32, 28, 26, hand)
        canvas.ellipse(side * 50, 52, 48, 92, TROUSERS, -side * 16)
        canvas.ellipse(side * 66, 98, 40, 26, BLACK)


def _draw_wheel(canvas: Canvas) -> None:
    canvas.box(0, 124, 46, 108, BLACK, 20)
    for groove in range(5):
        canvas.box(0, 96 + groove * 19, 34, 5, (74, 74, 94), 2, outlined=False)


def create_motorcycle(kind: int = LION) -> pygame.Surface:
    """Seen from behind, while riding"""
    style = STYLES[kind]
    canvas = Canvas(*SIZE, offset=(0, 10))
    if kind == DINO:  # Its tail goes out on the side
        points = [(20, 30), (70, 18), (112, 34), (120, 62), (98, 52), (64, 52)]
        canvas.polygon([*points, (20, 66)], style.fur)
        for x, y in ((66, 14), (90, 18), (110, 30)):
            canvas.polygon([(x - 9, y + 8), (x + 9, y + 8), (x + 3, y - 10)], SPIKES)
    _draw_sides(canvas, kind, False)
    _draw_wheel(canvas)
    for side in (-1, 1):  # Exhaust pipes
        canvas.ellipse(side * 44, 112, 30, 34, CHROME)
        canvas.ellipse(side * 44, 112, 17, 20, BLACK, outlined=False)
    canvas.polygon([(-44, 24), (44, 24), (34, 92), (-34, 92)], style.bike)
    canvas.polygon([(-34, 74), (34, 74), (32, 92), (-32, 92)], style.dark, False)
    canvas.box(0, 46, 54, 18, (255, 96, 70), 8)
    canvas.box(0, 46, 40, 8, (255, 210, 190), 4, outlined=False)
    canvas.box(0, 78, 40, 20, WHITE, 3)
    canvas.box(0, 78, 24, 5, (80, 90, 130), 2, outlined=False)
    canvas.ellipse(0, -24, 110, 116, style.jacket)
    canvas.ellipse(0, 26, 92, 34, style.belt, outlined=False)
    _draw_badge(canvas, kind, -24)
    if kind == LION:  # Mane going out of the helmet
        for step in range(11):
            angle = math.radians(-20 + step * 22)
            x, y = 50 * math.cos(angle), -104 + 42 * math.sin(angle)
            canvas.ellipse(x, y, 32, 32, MANE)
        canvas.ellipse(0, -104, 92, 78, MANE, outlined=False)
        for side in (-1, 1):
            canvas.ellipse(side * 38, -152, 26, 26, style.fur)
    elif kind == UNICORN:
        _draw_horn_and_ears(canvas, False)
        for index, color in enumerate(RAINBOW):  # Long hair on the back
            x = -25 + 10 * index
            canvas.ellipse(x, -72 - abs(x) / 3, 17, 74, color, -x / 2)
        for index, color in enumerate(RAINBOW):
            x = -25 + 10 * index
            canvas.ellipse(x, -72 - abs(x) / 3, 15, 70, color, -x / 2, False)
    else:
        canvas.ellipse(0, -104, 96, 82, style.fur)
    canvas.ellipse(0, -124, 92, 86, style.helmet)
    if kind == DINO:
        for y, size in ((-162, 17), (-136, 20), (-106, 20), (-78, 16)):
            points = [(-size * 0.7, y + 10), (size * 0.7, y + 10), (0, y - size)]
            canvas.polygon(points, SPIKES)
    else:
        canvas.box(0, -126, 16, 78, style.stripe, 6, outlined=False)
    light = _mix(style.helmet, WHITE, 0.5)
    canvas.ellipse(-26, -144, 18, 24, light, 25, outlined=False)
    return canvas.get()


def _draw_horn_and_ears(canvas: Canvas, front: bool) -> None:
    fur = STYLES[UNICORN].fur
    for side in (-1, 1):
        points = [(side * 20, -154), (side * 46, -184), (side * 48, -142)]
        canvas.polygon(points, fur)
        if front:
            inside = [(side * 29, -155), (side * 42, -172), (side * 43, -148)]
            canvas.polygon(inside, (255, 190, 214), outlined=False)
    canvas.polygon([(-11, -160), (11, -160), (0, -196)], (255, 214, 90))
    for y, half in ((-168, 7), (-178, 4)):
        canvas.line((-half, y), (half, y - 4), (255, 246, 190), 3)


def _draw_face(canvas: Canvas, kind: int) -> None:
    """In the helmet, looking at the player"""
    fur = STYLES[kind].fur

    def dot(x, y, width, height, color, angle=0.0) -> None:
        canvas.ellipse(x, y, width, height, color, angle, outlined=False)

    canvas.ellipse(0, -102, 84, 66, fur)
    if kind == LION:
        dot(0, -86, 46, 30, (255, 240, 214))
        canvas.polygon([(-9, -99), (9, -99), (0, -89)], (150, 74, 60), False)
    elif kind == UNICORN:
        dot(0, -84, 52, 28, (255, 214, 232))
        for side in (-1, 1):
            dot(side * 9, -87, 6, 8, (214, 130, 170))
        for index, color in enumerate(RAINBOW[:4]):  # Lock of hair
            dot(-26 + 9 * index, -130 + 3 * index, 13, 30, color, 42)
    else:
        canvas.ellipse(0, -84, 72, 36, _mix(fur, WHITE, 0.25))
        for side in (-1, 1):
            dot(side * 11, -93, 6, 7, (50, 110, 60))
            canvas.polygon(
                [(side * 12, -79), (side * 20, -79), (side * 16, -70)], WHITE, False
            )
    for side in (-1, 1):
        dot(side * 23, -109, 16, 22, BLACK)
        dot(side * 23 - 3, -114, 6, 8, WHITE)
        dot(side * 35, -91, 15, 10, CHEEK)
    smile = [(-13, -81), (-7, -75), (0, -73), (7, -75), (13, -81)]
    for start, end in zip(smile, smile[1:]):
        canvas.line(start, end, BLACK, 4)


def create_motorcycle_front(kind: int) -> pygame.Surface:
    """Parked, looking at the player"""
    style = STYLES[kind]
    canvas = Canvas(*SIZE, offset=(0, 10))
    _draw_sides(canvas, kind, True)
    for side in (-1, 1):  # Fork
        canvas.line((side * 30, 40), (side * 30, 128), canvas.outline, 17)
        canvas.line((side * 30, 40), (side * 30, 128), CHROME, 9)
    _draw_wheel(canvas)
    canvas.box(0, 78, 60, 26, style.dark, 12)  # Mudguard
    canvas.ellipse(0, -24, 110, 116, style.jacket)
    _draw_badge(canvas, kind, -36)
    points = [(-60, 2), (0, -14), (60, 2), (46, 62), (0, 82), (-46, 62)]
    canvas.polygon(points, style.bike)
    canvas.polygon(
        [(-46, 62), (0, 82), (46, 62), (44, 52), (0, 68), (-44, 52)], style.dark, 0
    )
    for side in (-1, 1):
        points = [(side * 54, 6), (side * 24, -2), (side * 40, 20)]
        canvas.polygon(points, style.light, False)
    canvas.ellipse(0, 30, 52, 48, CHROME)
    canvas.ellipse(0, 30, 38, 34, (255, 232, 130), outlined=False)
    canvas.ellipse(-7, 24, 15, 12, WHITE, outlined=False)
    if kind == LION:
        for side in (-1, 1):
            canvas.ellipse(side * 40, -152, 28, 28, style.fur)
        for step in range(13):
            angle = math.radians(-32 + step * 20.3)
            x, y = 54 * math.cos(angle), -104 + 44 * math.sin(angle)
            canvas.ellipse(x, y, 32, 32, MANE)
    elif kind == UNICORN:
        for index, color in enumerate(RAINBOW[:3]):
            for side in (-1, 1):
                x = side * (52 - 5 * index)
                canvas.ellipse(x, -82 + 9 * index, 18, 50, color, side * 12)
        _draw_horn_and_ears(canvas, True)
    else:
        for y, x in ((-158, -24), (-166, 0), (-158, 24)):
            canvas.polygon([(x - 13, y + 12), (x + 13, y + 12), (x, y - 16)], SPIKES)
    canvas.ellipse(0, -118, 104, 96, style.helmet)
    if kind != UNICORN:
        canvas.box(0, -148, 16, 28, style.stripe, 6, outlined=False)
    light = _mix(style.helmet, WHITE, 0.5)
    canvas.ellipse(-32, -146, 16, 22, light, 35, outlined=False)
    _draw_face(canvas, kind)
    return canvas.get()

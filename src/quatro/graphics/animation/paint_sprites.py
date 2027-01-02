"""Pictures of the magic painting book: each one exists in ink and in colour.

Coordinates are those of the screen (720x1280) for the scenery, and relative to the middle of
the image for what comes alive.
"""

import math
import random
from functools import lru_cache
from typing import Callable, Dict, List, Sequence, Tuple

import pygame

from quatro.games.paint_world import HEIGHT, PAPER, WIDTH, Spot
from quatro.graphics.animation.cat_sprites import create_smoothing
from quatro.graphics.animation.snow_sprites import finish, scaled
from quatro.graphics.animation.unicorn_sprites import mix
from quatro.graphics.canvas import vertical_gradient

Vector = pygame.Vector2
Color = Sequence[int]

SMOOTH = 2
INK, WHITE = (52, 46, 74), (255, 255, 255)
SHEET = (253, 250, 243)
RED, ORANGE, YELLOW = (240, 74, 84), (255, 150, 60), (255, 212, 72)
GREEN, TEAL, BLUE = (96, 196, 108), (48, 190, 190), (72, 142, 240)
VIOLET, PINK = (150, 100, 226), (255, 128, 178)
CANDY = (RED, ORANGE, YELLOW, GREEN, BLUE, VIOLET)


class Pen:
    """Draws with outlines. ink: True = without any colour"""

    def __init__(self, width: float, height: float, ink: bool, origin=None):
        self.ink = ink
        self.size = width, height
        self.origin = Vector(origin or (width / 2, height / 2))
        size = round(width * SMOOTH), round(height * SMOOTH)
        self.image = pygame.Surface(size, pygame.SRCALPHA)
        self.line_width = 3.4

    def put(self, point) -> Vector:
        return (Vector(point) + self.origin) * SMOOTH

    def fill(self, color: Color) -> Color:
        return SHEET if self.ink else color

    def polygon(self, points, color=None, outline=True) -> None:
        points = [self.put(point) for point in points]
        if color is not None and (outline or not self.ink):
            pygame.draw.polygon(self.image, self.fill(color), points)
        if outline:
            self._stroke(points + points[:1], self.line_width)

    def _stroke(self, points, width: float, color=INK) -> None:
        width *= SMOOTH
        for start, end in zip(points, points[1:]):
            across = end - start
            if across.length() > 0.1:
                across = across.normalize().rotate(90) * width / 2
                corners = [start + across, end + across, end - across, start - across]
                pygame.draw.polygon(self.image, color, corners)
        for point in points:
            pygame.draw.circle(self.image, color, point, width / 2)

    def line(self, points, width=None, color=INK, smooth=False) -> None:
        """Coloured lines are ink in the ink version"""
        if smooth:
            path = create_smoothing(len(points), 8) @ [tuple(p) for p in points]
            points = path.tolist()
        color = INK if self.ink else color
        if self.ink and width:
            width = min(width, self.line_width)
        points = [self.put(point) for point in points]
        self._stroke(points, width or self.line_width, color)

    def tube(self, points, widths, color) -> None:
        """Thick smooth line with an outline"""
        path = create_smoothing(len(points), 8) @ [
            (*point, width) for point, width in zip(points, widths)
        ]
        for grow, tint in ((self.line_width, INK), (0, self.fill(color))):
            previous = None
            for x, y, width in path.tolist():
                center, radius = self.put((x, y)), (width / 2 + grow) * SMOOTH
                pygame.draw.circle(self.image, tint, center, radius)
                if previous and center.distance_to(previous[0]) > 0.5:
                    across = (center - previous[0]).normalize().rotate(90)
                    a, b = across * previous[1], across * radius
                    sides = [previous[0] + a, center + b, center - b, previous[0] - a]
                    pygame.draw.polygon(self.image, tint, sides)
                previous = center, radius

    def blob(self, points, color, outline=True) -> None:
        """Smooth closed shape"""
        around = [*points[-2:], *points, *points[:2]]
        path = create_smoothing(len(around), 8) @ [tuple(point) for point in around]
        self.polygon(path[16:-16].tolist(), color, outline)

    def oval(self, x, y, width, height, color, angle=0.0, outline=True) -> None:
        points = []
        for k in range(40):
            turn = math.pi * k / 20
            point = Vector(width / 2 * math.cos(turn), height / 2 * math.sin(turn))
            points.append(point.rotate(angle) + (x, y))
        self.polygon(points, color, outline)

    def box(self, x, y, width, height, color, outline=True) -> None:
        """x, y: top left corner"""
        right, bottom = x + width, y + height
        self.polygon([(x, y), (right, y), (right, bottom), (x, bottom)], color, outline)

    def eye(self, x: float, y: float, size: float) -> None:
        for dx, dy, r, color in (
            (0, 0, 1, INK),
            (0.25, -0.35, 0.42, WHITE),
        ):
            center = self.put((x + dx * size, y + dy * size))
            pygame.draw.circle(self.image, color, center, r * size * SMOOTH)

    def smile(self, x: float, y: float, size: float) -> None:
        points = [(x - size, y), (x - 0.4 * size, y + 0.6 * size)]
        points += [(x + 0.4 * size, y + 0.6 * size), (x + size, y)]
        self.line(points, 2.6, smooth=True)

    def cheek(self, x: float, y: float, size: float, color=(255, 130, 150)) -> None:
        self.oval(x, y, 2 * size, 1.4 * size, color, outline=False)


# ------------------------------------------------------------------- alive

Draw = Callable[[Pen, float], None]  # phase: 0 to 1, a cycle


def draw_sun(pen: Pen, phase: float) -> None:
    for k in range(12):
        turn = 30 * (k + phase)
        side = Vector(0, 1).rotate(turn) * (14 if k % 2 else 18)
        base = Vector(58, 0).rotate(turn)
        tip = Vector(88 if k % 2 else 104, 0).rotate(turn)
        pen.polygon([base + side, tip, base - side], ORANGE if k % 2 else YELLOW)
    pen.oval(0, 0, 122, 122, YELLOW)
    pen.oval(-12, -12, 78, 78, (255, 236, 140), outline=False)


def draw_balloon(pen: Pen, phase: float) -> None:
    """Hot air balloon"""
    turn = 4 * math.sin(2 * math.pi * phase)
    for x in (-24, 24):
        pen.line([(x * 1.7, 62), (x + turn, 122)], 2.4)
    pen.box(-28 + turn, 118, 56, 40, (196, 134, 84))
    for y in (130, 144):
        pen.line([(-28 + turn, y), (28 + turn, y)], 2, (146, 92, 62))

    def edge(ratio: float):
        """Vertical lines on the sphere"""
        points = []
        for k in range(17):
            y = k / 16
            half = math.sin(math.pi * min(0.02 + 0.98 * y, 1)) ** 0.62 * 92
            half = half if y < 0.55 else half * 0.72 + 26
            points.append((ratio * half, -126 + 196 * y))
        return points

    steps = (-1, -0.68, -0.25, 0.25, 0.68, 1)
    for index, color in enumerate((RED, YELLOW, BLUE, YELLOW, RED)):
        left, right = edge(steps[index]), edge(steps[index + 1])
        pen.polygon(left + right[::-1], color)
    pen.line([(-54, 72), (54, 72)], 6, ORANGE)
    pen.line([(-50, -70), (-64, -34), (-62, 4)], 7, (255, 170, 160), smooth=True)


def draw_sails(pen: Pen, phase: float) -> None:
    for k in range(4):
        turn = 90 * (k + phase) + 20

        def at(x, y, turn=turn):
            return Vector(x, y).rotate(turn)

        pen.polygon([at(18, 2), at(128, 2), at(128, 38), at(26, 34)], (255, 244, 220))
        for x in (48, 74, 100):
            pen.line([at(x, 2), at(x, 36)], 2.2, (206, 160, 120))
        pen.line([at(24, 19), at(128, 19)], 2.2, (206, 160, 120))
        pen.line([at(0, 0), at(130, 0)], 7, (150, 92, 66))
    pen.oval(0, 0, 34, 34, RED)


def draw_butterfly(pen: Pen, phase: float) -> None:
    """Seen from above"""
    opening = 0.62 + 0.38 * math.cos(2 * math.pi * phase)
    for side in (-1, 1):

        def wing(points, side=side):
            return [(side * x * opening, y) for x, y in points]

        low = [(8, 12), (52, 20), (92, 52), (86, 96), (46, 112), (16, 66)]
        pen.blob(wing(low), (255, 110, 160))
        high = [(6, 6), (34, -66), (96, -104), (136, -72), (126, -12), (64, 22)]
        pen.blob(wing(high), ORANGE)
        inner = [(20, -6), (44, -56), (90, -80), (108, -60), (98, -18), (56, 6)]
        pen.blob(wing(inner), YELLOW)
        for x, y, size, color in (
            (74, -44, 32, BLUE),
            (112, -76, 14, WHITE),
            (118, -40, 12, WHITE),
            (62, 68, 30, VIOLET),
        ):
            pen.oval(side * x * opening, y, size * max(opening, 0.3), size, color)
        pen.line([(side * 4, -42), (side * 20, -82), (side * 40, -98)], smooth=True)
        pen.oval(side * 42, -100, 11, 11, VIOLET)
    pen.tube([(0, -34), (0, 10), (0, 72)], (22, 26, 8), (112, 74, 160))
    for y in (4, 22, 40):
        pen.line([(-11, y), (11, y)], 4, (255, 200, 110))
    pen.oval(0, -44, 38, 36, (134, 92, 184))
    for side in (-1, 1):
        pen.eye(side * 9, -46, 5.5)
    pen.smile(0, -37, 6)


def draw_rabbit(pen: Pen, phase: float) -> None:
    """Facing right. phase: of the hop"""
    jump = math.sin(math.pi * min(phase / 0.6, 1)) if phase < 0.6 else 0.0
    stretch = 16 * jump
    fur, light = (214, 170, 140), (255, 242, 226)
    pen.oval(-62 - stretch * 0.4, 10, 34, 34, WHITE)
    pen.blob(
        [
            (-58, 10),
            (-30 - stretch, -28),
            (22, -26 - 6 * jump),
            (48, 6),
            (30, 38),
            (-36, 42),
        ],
        fur,
    )
    pen.oval(-28 - stretch, 26 - 4 * jump, 66, 48, fur, -12 * jump)
    pen.oval(-26 - 2.4 * stretch, 48 - 2 * jump, 54, 20, light, 24 * jump)
    pen.oval(30 + 1.6 * stretch, 46 - 10 * jump, 34, 18, light, -26 * jump)
    lean = -18 - 34 * jump
    for dx, tint in ((-2, mix(fur, INK, 0.15)), (14, fur)):
        root = Vector(44 + dx, -52)
        middle = root + Vector(0, -44).rotate(lean + dx)
        pen.oval(*middle, 24, 84, tint, lean + dx)
        pen.oval(*middle, 10, 58, PINK, lean + dx, outline=False)
    pen.oval(54, -34, 66, 58, fur)
    pen.oval(74, -24, 30, 24, light, outline=False)
    pen.oval(84, -31, 10, 8, PINK)
    pen.eye(62, -40, 6.5)
    pen.cheek(54, -24, 7)
    pen.smile(77, -20, 5)


def draw_flowers(pen: Pen, phase: float) -> None:
    sway = math.sin(2 * math.pi * phase)
    for x, height, size, petal, heart, shift in (
        (-66, 128, 40, PINK, YELLOW, 0.6),
        (64, 110, 42, VIOLET, ORANGE, 1.2),
        (0, 182, 52, RED, YELLOW, 0.0),
    ):
        move = 11 * (
            sway * math.cos(shift) + math.cos(2 * math.pi * phase + shift) * 0.4
        )
        top = Vector(x + move, 104 - height)
        pen.tube([(x * 0.5, 108), (x * 0.9, 50), tuple(top)], (9, 8, 7), GREEN)
        for side in (-1, 1):
            leaf = Vector(x * 0.7 + side * 20, 70)
            pen.oval(*leaf, 44, 17, (76, 172, 96), side * -32)
        for k in range(8):
            out = Vector(size * 0.72, 0).rotate(45 * k + 5 * sway)
            pen.oval(*(top + out), size * 0.92, size * 0.56, petal, 45 * k + 5 * sway)
        pen.oval(*top, size * 0.84, size * 0.84, heart)
        pen.oval(top.x - 4, top.y - 4, size * 0.4, size * 0.4, WHITE, outline=False)


def draw_boat(pen: Pen, phase: float) -> None:
    swell = 5 * math.sin(2 * math.pi * phase)
    pen.line([(0, 46), (0, -104)], 7, (150, 92, 66))
    pen.blob([(8, -94), (52 + swell, -40), (74 + swell, 24), (8, 28), (7, -30)], RED)
    for y, half in ((-44, 36), (-10, 52)):
        pen.line([(10, y), (half + swell, y)], 10, WHITE)
    pen.blob([(-8, -76), (-44 - swell, -22), (-56, 26), (-8, 28)], YELLOW)
    pen.polygon([(-2, -104), (-34, -116 + swell), (-2, -126)], BLUE)
    hull = [(-84, 40), (88, 40), (62, 82), (-58, 82)]
    pen.polygon(hull, (62, 112, 206))
    pen.polygon([(-84, 40), (88, 40), (82, 52), (-77, 52)], WHITE)
    for x in (-36, 0, 36):
        pen.oval(x, 66, 14, 14, YELLOW)


def draw_whale(pen: Pen, phase: float) -> None:
    """Facing left"""
    wave = math.sin(2 * math.pi * phase)
    late = math.sin(2 * math.pi * phase - 1.1)
    blue, belly = (72, 132, 222), (214, 236, 255)
    tail = Vector(146, -28 + 16 * late)
    for side in (-1, 1):
        tip = tail + Vector(50, side * 44 - 10 * late)
        fluke = [tail + (-8, -4 * side), tail + (26, side * 36), tip, tail + (34, 2)]
        pen.blob(fluke, mix(blue, INK, 0.12))
    body = [(-164, 14), (-142, -54), (-66, -84), (30, -64), (102, -36 + 8 * wave)]
    body += [(150, -42 + 16 * late), (158, -18 + 16 * late), (106, 22 + 8 * wave)]
    body += [(20, 64), (-86, 76), (-146, 54)]
    pen.blob(body, blue)
    under = [(-160, 26), (-96, 22), (-10, 30), (78, 24 + 6 * wave), (14, 62), (-86, 74)]
    pen.blob(under + [(-144, 54)], belly)
    for k in range(5):
        x = -116 + 34 * k
        pen.line([(x, 34), (x + 10, 64 - abs(k - 2) * 3)], 2.2, (140, 180, 220))
    pen.blob([(-36, 36), (4, 42), (26, 86 + 12 * wave), (-20, 74 + 6 * wave)], blue)
    pen.eye(-106, -4, 9)
    pen.cheek(-88, 14, 10)
    pen.line([(-160, 24), (-134, 24), (-116, 14)], smooth=True)
    for x, y, r in ((-40, -56, 16), (4, -48, 11), (-16, -34, 8), (44, -32, 9)):
        pen.oval(x, y, r, r * 0.8, (126, 178, 244), outline=False)


def draw_fish(pen: Pen, phase: float) -> None:
    """Three of them, facing right"""
    for x, y, size, body, stripe, shift in (
        (-52, -44, 0.78, TEAL, YELLOW, 0.3),
        (-40, 48, 0.7, PINK, WHITE, 0.6),
        (40, 2, 1.0, ORANGE, WHITE, 0.0),
    ):
        wave = math.sin(2 * math.pi * (phase + shift))

        def at(dx, dy, x=x, y=y, size=size):
            return x + dx * size, y + dy * size

        pen.blob(
            [at(-34, 0), at(-66, -26 + 9 * wave), at(-58, 0), at(-66, 26 + 9 * wave)],
            body,
        )
        pen.blob([at(-14, -26), at(-2, -48), at(20, -26)], stripe)
        pen.blob(
            [at(-42, 0), at(-6, -33), at(36, -18), at(48, 2), at(34, 20), at(-6, 33)],
            body,
        )
        for dx in (-14, 12):
            pen.blob(
                [at(dx - 6, -27), at(dx + 7, -26), at(dx + 9, 26), at(dx - 6, 27)],
                stripe,
            )
        pen.oval(*at(-2, 6 + 3 * wave), 22 * size, 13 * size, body, 24)
        pen.eye(*at(31, -6), 5.6 * size)


def draw_turtle(pen: Pen, phase: float) -> None:
    """Facing right"""
    wave = math.sin(2 * math.pi * phase)
    skin, shell = (134, 206, 120), (232, 158, 76)
    pen.oval(-58, 24 - 6 * wave, 44, 20, skin, 30 - 18 * wave)
    pen.oval(74, -10, 52, 44, skin)
    pen.eye(84, -16, 6)
    pen.smile(90, -2, 6)
    pen.cheek(74, -2, 6)
    pen.blob([(-72, 22), (-54, -26), (0, -50), (48, -26), (62, 20), (0, 32)], shell)
    for x, y in ((-28, -12), (20, -14), (-4, 12)):
        points = [Vector(17, 0).rotate(60 * k) + (x, y) for k in range(6)]
        pen.polygon(points, (186, 112, 62))
    front = [(24, 18), (50, 22), (34 - 26 * wave, 74), (10 - 30 * wave, 66)]
    pen.blob(front, skin)


def draw_octopus(pen: Pen, phase: float) -> None:
    color = (196, 104, 214)
    for k in (0, 7, 1, 6, 2, 5, 3, 4):
        side = (k - 3.5) / 3.5
        points = []
        for step in range(5):
            ratio = step / 4
            curl = math.sin(2 * math.pi * (phase - 0.5 * ratio) + k * 1.3)
            x = side * (40 + 76 * ratio) + 15 * ratio * curl
            points.append((x, 26 + (88 - 34 * abs(side)) * ratio + 8 * curl * ratio))
        pen.tube(points, (27, 24, 19, 14, 8), mix(color, INK, 0.08 * (k % 2)))
    breath = 4 * math.sin(2 * math.pi * phase)
    head = [(-58, 30), (-66, -30), (-38, -86 - breath), (38, -86 - breath)]
    pen.blob(head + [(66, -30), (58, 30), (0, 44)], color)
    for x, y, r in ((-34, -62, 15), (28, -72, 12), (44, -44, 9)):
        pen.oval(x, y, r, r, (232, 160, 240), outline=False)
    for side in (-1, 1):
        pen.oval(side * 22, -12, 32, 36, WHITE)
        pen.eye(side * 20, -9, 10)
        pen.cheek(side * 44, 12, 9)
    pen.smile(0, 14, 10)


def draw_jellyfish(pen: Pen, phase: float) -> None:
    pulse = math.sin(2 * math.pi * phase)
    half = 56 + 7 * pulse
    for k in range(5):
        x = (k - 2) * 20
        points = [
            (x + 8 * math.sin(2 * math.pi * (phase - 0.18 * step) + k), 10 + 24 * step)
            for step in range(5)
        ]
        pen.tube(points, (9, 8, 7, 6, 4), (PINK, VIOLET)[k % 2])
    bell = [(-half, 12), (-half * 0.86, -38), (0, -66 - 6 * pulse), (half * 0.86, -38)]
    pen.blob(bell + [(half, 12), (half * 0.4, 20), (-half * 0.4, 20)], (255, 150, 200))
    pen.oval(-20, -34, 30, 18, (255, 210, 232), -28, outline=False)
    for side in (-1, 1):
        pen.eye(side * 15, -12, 5.5)
    pen.smile(0, -4, 6)


def draw_wheel(pen: Pen, phase: float) -> None:
    """Of the fair, without its cabins. phase: between two cabins"""
    for radius, width in ((150, 8), (118, 4)):
        points = [Vector(radius, 0).rotate(6 * k) for k in range(61)]
        pen.line(points, width, (255, 196, 84))
    for k in range(8):
        turn = 45 * (k + phase)
        pen.line([(0, 0), Vector(150, 0).rotate(turn)], 5, (255, 120, 140))
        a, b = Vector(118, 0).rotate(turn), Vector(150, 0).rotate(turn + 22.5)
        c = Vector(118, 0).rotate(turn + 45)
        pen.line([a, b, c], 3, (120, 200, 255))
        pen.oval(*b, 13, 13, WHITE)
    pen.oval(0, 0, 54, 54, VIOLET)
    points = [Vector(20 if k % 2 else 9, 0).rotate(36 * k) for k in range(10)]
    pen.polygon(points, YELLOW)


def draw_cabin(pen: Pen, color: Color) -> None:
    """Hangs below its middle"""
    pen.line([(0, 0), (-17, 20)], 2.6)
    pen.line([(0, 0), (17, 20)], 2.6)
    pen.polygon([(-26, 20), (0, 6), (26, 20)], mix(color, WHITE, 0.4))
    pen.box(-21, 20, 42, 13, (200, 232, 255))
    pen.blob([(-24, 32), (24, 32), (18, 54), (-18, 54)], color)


def draw_horse(pen: Pen, color: Color) -> None:
    """Of the carousel, facing right"""
    pen.line([(2, -76), (2, 70)], 6, (255, 214, 110))
    pen.blob([(-38, -14), (-58, -6), (-60, 22), (-50, 28), (-44, 6)], color)
    for x, y, angle in ((-24, 26, 24), (24, 22, -38), (-14, 28, -6), (16, 27, -8)):
        end = Vector(0, 30).rotate(angle) + (x, y - 6)
        pen.tube([(x, y - 12), tuple(end)], (13, 9), WHITE)
    pen.blob([(-40, -12), (0, -14), (34, -18), (38, 8), (0, 20), (-36, 18)], WHITE)
    pen.blob([(14, -6), (26, -46), (46, -56), (64, -36), (44, -30), (38, 0)], WHITE)
    pen.blob([(10, -14), (18, -50), (36, -64), (34, -50), (24, -16)], color)
    pen.polygon([(36, -52), (40, -66), (46, -54)], WHITE)
    pen.blob([(-16, -18), (16, -18), (14, 2), (-14, 2)], color)
    pen.eye(48, -44, 3.4)


def draw_carousel_base(pen: Pen) -> None:
    pen.blob([(-150, 92), (0, 78), (150, 92), (150, 112), (0, 130), (-150, 112)], RED)
    for k in range(7):
        pen.oval(-120 + 40 * k, 108 + 7 * math.cos((k - 3) * 0.5), 15, 15, YELLOW)
    pen.box(-26, -60, 52, 146, (255, 226, 170))
    for y in (-30, 6, 42):
        pen.oval(0, y, 30, 24, TEAL)


def draw_carousel_roof(pen: Pen) -> None:
    for k in range(8):
        left, right = -156 + 39 * k, -117 + 39 * k
        color = WHITE if k % 2 else RED
        pen.polygon([(0, -150), (left, -78), (right, -78)], color)
        pen.blob([(left, -79), (right, -79), (right - 5, -52), (left + 5, -52)], color)
    pen.line([(0, -150), (0, -180)], 5, YELLOW)
    pen.polygon([(2, -184), (38, -172), (2, -160)], BLUE)


def draw_firework(pen: Pen, color: Color) -> None:
    for k in range(12):
        reach = 96 if k % 2 else 72
        out = Vector(reach, 0).rotate(30 * k)
        pen.line([out * 0.3, out * 0.82], 6, color)
        pen.oval(*out, 15, 15, YELLOW if k % 2 else color)
    pen.oval(0, 0, 22, 22, WHITE)


def draw_party_balloons(pen: Pen, _) -> None:
    for x, y, color in (
        (-40, -38, BLUE),
        (36, -50, YELLOW),
        (-6, -84, RED),
        (-54, -92, GREEN),
        (52, -106, VIOLET),
    ):
        pen.line([(x, y + 30), (x * 0.4, 50), (0, 118)], 2.2, smooth=True)
        pen.oval(x, y, 54, 66, color)
        pen.polygon([(x - 5, y + 40), (x, y + 32), (x + 5, y + 40)], color)
        pen.oval(x - 11, y - 14, 12, 20, mix(color, WHITE, 0.6), 24, outline=False)


def draw_train(pen: Pen, phase: float) -> None:
    """Facing right"""
    bump = 2 * math.sin(2 * math.pi * phase)
    for x, color in ((-112, BLUE), (-36, YELLOW)):
        pen.box(x - 32, 2 + bump, 64, 34, color)
        for dx in (-14, 14):
            pen.oval(x + dx, -8 + bump, 24, 24, (255, 214, 184))
            pen.eye(x + dx + 4, -9 + bump, 2.6)
        pen.line([(x + 32, 30), (x + 44, 30)], 5)
    pen.box(22, -42 + bump, 44, 76, RED)
    pen.box(30, -32 + bump, 28, 26, (200, 236, 255))
    pen.polygon(
        [(14, -42 + bump), (74, -42 + bump), (66, -56 + bump), (22, -56 + bump)], VIOLET
    )
    pen.box(66, -6 + bump, 62, 40, GREEN)
    pen.polygon([(100, -6), (94, -36 + bump), (122, -36 + bump), (116, -6)], ORANGE)
    pen.oval(128, 14 + bump, 14, 14, YELLOW)
    for x in (-128, -96, -52, -20, 36, 74, 112):
        pen.oval(x, 42, 25, 25, WHITE)
        spoke = Vector(10, 0).rotate(360 * phase)
        pen.line([(x - spoke.x, 42 - spoke.y), (x + spoke.x, 42 + spoke.y)], 3)


# ----------------------------------------------------------------- scenery


def _cloud(pen: Pen, x: float, y: float, size: float, color=WHITE) -> None:
    points = [(-70, 18), (-62, -10), (-32, -18), (-8, -40), (26, -30), (40, -12)]
    points += [(68, -6), (70, 18), (0, 22)]
    pen.blob([(x + a * size, y + b * size) for a, b in points], color)


def _tree(pen: Pen, x: float, y: float, size: float, color: Color) -> None:
    pen.polygon(
        [
            (x - 7 * size, y),
            (x - 4 * size, y - 50 * size),
            (x + 4 * size, y - 50 * size),
            (x + 7 * size, y),
        ],
        (166, 108, 78),
    )
    points = [(-38, -48), (-40, -84), (-14, -116), (20, -112), (42, -80), (34, -46)]
    pen.blob([(x + a * size, y + b * size) for a, b in points], color)
    pen.oval(
        x - 10 * size,
        y - 88 * size,
        30 * size,
        22 * size,
        mix(color, WHITE, 0.3),
        -20,
        outline=False,
    )


def _sky(pen: Pen, colors, bottom: float) -> None:
    if not pen.ink:
        size = pen.image.get_width(), round(bottom * SMOOTH)
        pen.image.blit(vertical_gradient(*size, colors), (0, 0))


def _tufts(pen: Pen, rng, count: int, top: float, bottom: float, color) -> None:
    for _ in range(count):
        x, y = rng.uniform(40, 680), rng.uniform(top, bottom)
        for dx in (-7, 0, 7):
            pen.line([(x + dx * 0.5, y), (x + dx, y - 15 + abs(dx))], 2.6, color)


def draw_meadow(pen: Pen) -> None:
    rng = random.Random(4)
    _sky(pen, ((88, 176, 255), (152, 214, 255), (232, 246, 255)), 720)
    for x, y, size in ((350, 130, 0.9), (610, 330, 0.8), (60, 420, 0.9)):
        _cloud(pen, x, y, size)
    hills = [(-60, 640), (80, 570), (230, 610), (380, 560), (560, 620), (800, 560)]
    pen.blob(hills + [(820, 800), (-80, 800)], (150, 216, 160))
    for x, y, size in (
        (60, 618, 0.55),
        (118, 624, 0.7),
        (300, 616, 0.6),
        (676, 634, 0.8),
    ):
        _tree(pen, x, y, size, (88, 182, 120))
    near = [(-80, 760), (100, 690), (300, 720), (500, 660), (700, 690), (820, 740)]
    pen.blob(near + [(820, 1400), (-80, 1400)], (126, 208, 104))
    # Mill
    pen.polygon([(496, 720), (512, 540), (588, 540), (604, 720)], (255, 232, 200))
    pen.blob(
        [(504, 544), (520, 496), (550, 482), (580, 496), (596, 544)], (224, 108, 88)
    )
    pen.box(534, 660, 32, 58, (166, 108, 78))
    pen.oval(550, 604, 28, 34, (160, 214, 250))
    # Path and pond
    path = [(534, 720), (566, 720), (520, 800), (600, 900), (480, 1010), (560, 1290)]
    pen.blob(path + [(370, 1290), (380, 1010), (480, 890), (450, 790)], (250, 222, 160))
    low = [(-80, 1060), (120, 1010), (330, 1050), (560, 1020), (820, 1060)]
    pen.blob(low + [(820, 1400), (-80, 1400)], (96, 190, 96))
    for _ in range(16):
        x, y = rng.uniform(50, 670), rng.uniform(1090, 1210)
        color = rng.choice((WHITE, YELLOW, PINK))
        for k in range(5):
            out = Vector(8, 0).rotate(72 * k)
            pen.oval(x + out.x, y + out.y, 10, 10, color, outline=pen.ink)
        pen.oval(x, y, 8, 8, ORANGE, outline=False)
    _tufts(pen, rng, 20, 790, 1000, (76, 168, 84))
    _tufts(pen, rng, 12, 1080, 1210, (60, 146, 76))


def draw_sea(pen: Pen) -> None:
    rng = random.Random(7)
    _sky(pen, ((120, 200, 255), (214, 240, 255), (255, 240, 214)), 360)
    _cloud(pen, 180, 130, 0.9)
    _cloud(pen, 600, 110, 0.7)
    # Lighthouse on its island
    pen.blob(
        [(40, 330), (70, 282), (150, 266), (226, 290), (262, 336), (150, 350)],
        (126, 190, 110),
    )
    for k in range(4):
        top, bottom = 168 + 28 * k, 196 + 28 * k
        a, b = 18 + 2.4 * k, 20.4 + 2.4 * k
        corners = [(150 - a, top), (150 + a, top), (150 + b, bottom), (150 - b, bottom)]
        pen.polygon(corners, WHITE if k % 2 else RED)
    pen.box(134, 142, 32, 26, YELLOW)
    pen.polygon([(128, 142), (150, 118), (172, 142)], RED)
    waves = [
        (x, 322 + (12 if k % 2 else -4)) for k, x in enumerate(range(-60, 800, 44))
    ]
    water = waves + [(820, 1400), (-80, 1400)]
    if pen.ink:
        pen.blob(water, WHITE)
    else:
        layer = Pen(*pen.size, False, (0, 0))
        layer.blob(water, WHITE, outline=False)
        depth = ((92, 206, 226), (52, 160, 214), (38, 110, 190), (38, 74, 150))
        shade = vertical_gradient(pen.image.get_width(), 2 * 980, depth)
        full = pygame.Surface(pen.image.get_size(), pygame.SRCALPHA)
        full.blit(shade, (0, 2 * 310))
        full.blit(layer.image, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        pen.image.blit(full, (0, 0))
        pen.blob(water, None)
    for _ in range(9):
        x, y = rng.uniform(60, 640), rng.uniform(370, 440)
        pen.line(
            [(x - 22, y), (x - 8, y - 6), (x + 8, y), (x + 22, y - 6)], 3, WHITE, True
        )
    for x, y, r in (
        (90, 690, 20),
        (116, 654, 12),
        (620, 600, 18),
        (646, 560, 11),
        (340, 880, 14),
        (360, 850, 9),
        (600, 860, 12),
    ):
        pen.oval(x, y, 2 * r, 2 * r, (150, 214, 244))
        pen.oval(x - r * 0.3, y - r * 0.35, r * 0.6, r * 0.4, WHITE, outline=False)
    sand = [(-80, 1130), (120, 1090), (320, 1128), (540, 1098), (820, 1130)]
    pen.blob(
        [(20, 1180), (70, 1040), (130, 1020), (190, 1060), (250, 1180)], (112, 120, 176)
    )
    for x, height, color in ((60, 150, GREEN), (610, 190, TEAL), (654, 130, GREEN)):
        points = [(x + 13 * math.sin(k * 1.5), 1140 - height * k / 4) for k in range(5)]
        pen.tube(points, (24, 26, 22, 17, 6), color)
    for x, y, color in ((310, 1130, PINK), (236, 1120, ORANGE)):  # Corals
        pen.tube([(x, y), (x, y - 40), (x - 26, y - 84)], (22, 18, 12), color)
        pen.tube([(x, y - 30), (x + 24, y - 66), (x + 20, y - 96)], (16, 14, 11), color)
    pen.blob(sand + [(820, 1400), (-80, 1400)], (255, 224, 160))
    for x, y, turn in ((140, 1180, 10), (560, 1176, 30), (400, 1196, 0)):
        points = [
            Vector(26 if k % 2 == 0 else 12, 0).rotate(36 * k + turn) for k in range(10)
        ]
        pen.polygon(
            [point + (x, y) for point in points], (RED, ORANGE, PINK)[int(x) % 3]
        )
    for _ in range(26):
        x, y = rng.uniform(40, 680), rng.uniform(1150, 1225)
        pen.oval(x, y, 6, 4, (226, 180, 116), outline=False)


def draw_fair(pen: Pen) -> None:
    rng = random.Random(5)
    _sky(pen, ((40, 40, 120), (76, 62, 168), (160, 92, 190), (255, 150, 170)), 960)
    for _ in range(34):
        x, y = rng.uniform(40, 680), rng.uniform(60, 620)
        size = rng.choice((5, 7, 10))
        points = [
            Vector(size if k % 2 == 0 else size * 0.4, 0).rotate(45 * k)
            for k in range(8)
        ]
        pen.polygon(
            [p + (x, y) for p in points], (255, 244, 190), outline=pen.ink and size > 6
        )
    pen.oval(110, 140, 110, 110, (255, 240, 190))
    for x, y, r in ((90, 124, 24), (130, 156, 18), (122, 112, 12)):
        pen.oval(x, y, r, r, (238, 214, 160), outline=pen.ink)
    hills = [(-60, 800), (120, 740), (360, 780), (560, 730), (820, 790)]
    pen.blob(hills + [(820, 1400), (-80, 1400)], (72, 84, 160))
    # Feet of the big wheel
    for side in (-1, 1):
        pen.polygon(
            [
                (216 - 6, 450),
                (216 + 6, 450),
                (216 + side * 96 + 10, 762),
                (216 + side * 96 - 10, 762),
            ],
            (110, 120, 210),
        )
    pen.box(96, 756, 240, 22, VIOLET)
    ground = [(-80, 850), (160, 800), (420, 830), (820, 800)]
    pen.blob(ground + [(820, 1400), (-80, 1400)], (98, 176, 130))
    # Striped tent
    for k in range(6):
        left, right = 44 + 36 * k, 80 + 36 * k
        color = WHITE if k % 2 else BLUE
        pen.polygon([(left, 890), (right, 890), (right, 990), (left, 990)], color)
        pen.polygon([(152, 800), (left - 4, 892), (right + 2, 892)], color)
    pen.blob(
        [(128, 992), (132, 930), (152, 910), (172, 930), (176, 992)], (250, 190, 90)
    )
    pen.line([(152, 800), (152, 770)], 5, YELLOW)
    pen.polygon([(154, 766), (190, 778), (154, 790)], RED)
    path = [
        (-80, 1100),
        (160, 1084),
        (420, 1096),
        (820, 1080),
        (820, 1170),
        (400, 1186),
    ]
    pen.blob(path + [(-80, 1176)], (250, 216, 170))  # Railway
    for y in (1142, 1160):
        pen.line([(0, y), (720, y - 4)], 4, (150, 110, 130))
    for start, end in (((26, 690), (350, 660)), ((350, 660), (694, 560))):
        for k in range(9):  # Flags
            ratio = (k + 0.5) / 9
            x = start[0] + (end[0] - start[0]) * ratio
            y = start[1] + (end[1] - start[1]) * ratio + 130 * ratio * (1 - ratio)
            pen.polygon([(x - 13, y), (x + 13, y), (x, y + 26)], CANDY[k % 6])


# ------------------------------------------------------------------- pages


SPRITES = {  # size of the image, drawing, number of images of its cycle
    "sun": ((220, 220), draw_sun, 6),
    "balloon": ((220, 340), draw_balloon, 8),
    "sails": ((280, 280), draw_sails, 15),
    "butterfly": ((290, 240), draw_butterfly, 8),
    "rabbit": ((240, 310), draw_rabbit, 10),
    "flowers": ((270, 300), draw_flowers, 12),
    "boat": ((200, 270), draw_boat, 8),
    "whale": ((430, 230), draw_whale, 14),
    "fish": ((230, 210), draw_fish, 10),
    "turtle": ((220, 180), draw_turtle, 12),
    "octopus": ((280, 280), draw_octopus, 12),
    "jellyfish": ((150, 230), draw_jellyfish, 10),
    "wheel": ((330, 330), draw_wheel, 10),
    "base": ((350, 290), lambda pen, _: draw_carousel_base(pen), 1),
    "roof": ((340, 390), lambda pen, _: draw_carousel_roof(pen), 1),
    "firework": ((230, 230), lambda pen, _: draw_firework(pen, RED), 1),
    "rocket": ((230, 230), lambda pen, _: draw_firework(pen, TEAL), 1),
    "balloons": ((190, 300), draw_party_balloons, 1),
    "train": ((310, 130), draw_train, 6),
}
for _index, _color in enumerate(CANDY):
    SPRITES[f"cabin_{_index}"] = (
        (64, 120),
        lambda pen, _, color=_color: draw_cabin(pen, color),
        1,
    )
    SPRITES[f"horse_{_index}"] = (
        (150, 160),
        lambda pen, _, color=_color: draw_horse(pen, color),
        1,
    )
SCENERY = {"meadow": draw_meadow, "sea": draw_sea, "fair": draw_fair}
SPOTS = {
    "meadow": (
        Spot("sun", 560, 180, 220, 220),
        Spot("balloon", 190, 290, 210, 320),
        Spot("sails", 550, 540, 250, 250),
        Spot("butterfly", 250, 790, 270, 230),
        Spot("rabbit", 190, 1060, 210, 170),
        Spot("flowers", 540, 1010, 200, 260),
    ),
    "sea": (
        Spot("boat", 440, 264, 200, 220),
        Spot("whale", 330, 540, 360, 190),
        Spot("turtle", 190, 800, 200, 150),
        Spot("fish", 520, 740, 210, 180),
        Spot("octopus", 450, 1000, 240, 220),
        Spot("jellyfish", 150, 980, 140, 210),
    ),
    "fair": (
        Spot("fireworks", 530, 210, 280, 260),
        Spot("wheel", 216, 450, 320, 350),
        Spot("carousel", 500, 860, 310, 330),
        Spot("balloons", 130, 1010, 150, 190),
        Spot("train", 420, 1110, 300, 120),
    ),
}


def create_frames(name: str, zoom: float, ink=False) -> List[pygame.Surface]:
    size, draw, count = SPRITES[name]
    frames = []
    for index in range(1 if ink else count):
        pen = Pen(*size, ink)
        draw(pen, index / count)
        frames.append(finish(pen.image, zoom / SMOOTH))
    return frames


def create_scenery(name: str, ink: bool, zoom: float) -> pygame.Surface:
    """Of the size of the paper"""
    pen = Pen(WIDTH, HEIGHT, ink, (0, 0))
    pen.image.fill(SHEET)
    SCENERY[name](pen)
    area = [SMOOTH * side for side in PAPER]
    image = pen.image.subsurface(area)
    return scaled(image, [side * zoom for side in PAPER.size]).convert()


def create_desk(width: int, height: int, zoom: float) -> pygame.Surface:
    """Wood, and the shadow of the paper"""
    rng = random.Random(3)
    image = vertical_gradient(width, height, ((206, 156, 112), (178, 124, 90)))
    for x in range(0, width, max(2, round(3 * zoom))):
        tint = rng.choice(((150, 98, 72), (226, 178, 130)))
        line = pygame.Surface((max(1, round(2 * zoom)), height), pygame.SRCALPHA)
        line.fill((*tint, rng.randint(10, 60)))
        image.blit(line, (x, 0))
    area = pygame.Rect([round(side * zoom) for side in PAPER])
    for step in range(9):
        grow = round((18 - 2 * step) * zoom)
        shadow = pygame.Surface(area.inflate(grow, grow).size, pygame.SRCALPHA)
        shadow.fill((60, 30, 40, 20))
        place = shadow.get_rect(center=(area.centerx, area.centery + 5 * zoom))
        image.blit(shadow, place)
    return image.convert()


@lru_cache(maxsize=None)
def create_splat(radius: int, variant: int) -> pygame.Surface:
    """Shape of a stain: white, multiplied with the picture"""
    rng = random.Random(variant)
    size = 2 * round(1.3 * radius)
    image = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)
    image.fill((255, 255, 255, 0))
    center = Vector(size, size)
    points = []
    for k in range(18):
        reach = 2 * radius * rng.uniform(0.84, 1.06)
        points.append(tuple(Vector(reach, 0).rotate(20 * k)))
    around = [*points[-2:], *points, *points[:2]]
    path = create_smoothing(len(around), 5) @ around
    pygame.draw.polygon(image, WHITE, [center + p for p in path[10:-10].tolist()])
    for _ in range(7):  # Small drops around
        point = center + Vector(2 * radius * rng.uniform(1.02, 1.2), 0).rotate(
            rng.uniform(0, 360)
        )
        pygame.draw.circle(image, WHITE, point, 2 * radius * rng.uniform(0.03, 0.09))
    return scaled(image, (size, size)).convert_alpha()


def create_brush(color: Color, zoom: float) -> pygame.Surface:
    """The tip is in the middle of the image"""
    pen = Pen(260, 260, False)

    def at(x, y):
        return Vector(x, y).rotate(38)

    pen.polygon([at(-9, -60), at(-6, -150), at(6, -150), at(9, -60)], (250, 190, 90))
    pen.polygon([at(-15, -38), at(-12, -66), at(12, -66), at(15, -38)], (206, 212, 230))
    pen.blob([at(-16, -38), at(16, -38), at(21, -12), at(0, 22), at(-21, -12)], color)
    pen.oval(*at(-7, -16), 9, 20, mix(color, WHITE, 0.6), 38, outline=False)
    return finish(pen.image, zoom / SMOOTH)


def wave(time: float, period: float, shift: float = 0.0) -> float:
    return math.sin(2 * math.pi * (time / period + shift))


Part = Tuple[str, float, float, float]  # name of the sprite, phase, x, y


def pose(spot: Spot, time: float) -> List[Part]:
    """What to draw when a drawing is alive since `time`. The same as on the paper at 0"""
    name, x, y = spot.name, spot.x, spot.y
    start = min(time / 1.5, 1.0) ** 2  # Moves are larger and larger
    if name == "balloon":  # Goes up, above the paper
        x += 90 * start * math.sin(0.5 * time)
        return [(name, time / 3, x, y - 110 * start * (1 - math.cos(0.42 * time)))]
    if name == "butterfly":
        x += start * (160 * math.sin(0.9 * time) + 120 * math.sin(0.53 * time))
        y -= start * (250 * math.sin(0.62 * time) + 60 * math.sin(1.9 * time))
        return [(name, time * 1.9, x, y)]
    if name == "rabbit":
        hops = time / 0.75
        ratio = min(hops % 1 / 0.6, 1)
        x = (x + 115 * (int(hops) + ratio) + 130) % 980 - 130
        return [(name, hops, x, y - 70 * math.sin(math.pi * ratio))]
    if name == "boat":
        x += 150 * start * math.sin(0.5 * time)
        return [(name, time / 2.4, x, y + 7 * start * wave(time, 2.4))]
    if name == "whale":  # Swims out of the page, and comes back on the other side
        x = (x - 74 * max(time - 0.6, 0) * start + 260) % 1240 - 260
        return [(name, time / 2.2, x, y + 26 * start * wave(time, 4.4))]
    if name == "fish":
        x = (x + 105 * time * start + 130) % 980 - 130
        return [(name, time / 0.9, x, y + 24 * start * wave(time, 3.2))]
    if name == "turtle":
        x = (x + 58 * time * start + 130) % 980 - 130
        return [(name, time / 2.0, x, y - 30 * start * wave(time, 5))]
    if name == "jellyfish":
        return [
            (
                name,
                time / 1.5,
                x + 16 * start * wave(time, 5),
                y - 70 * start * (1 - math.cos(0.9 * time)),
            )
        ]
    if name == "octopus":
        return [
            (
                name,
                time / 2.0,
                x + 22 * start * wave(time, 4),
                y + 18 * start * wave(time, 2),
            )
        ]
    if name == "sun":
        return [(name, time / 2.0, x, y)]
    if name == "sails":
        return [(name, time * start / 1.6, x, y)]
    if name == "flowers":
        return [(name, time / 2.2, x, y)]
    if name == "wheel":
        turn = time * start * 0.32  # In cabins
        parts = [(name, turn, x, y)]
        for k in range(8):
            place = Vector(150, 0).rotate(45 * (k + turn) + 22.5)
            parts.append((f"cabin_{k % 6}", 0, x + place.x, y + place.y + 30))
        return [(n, p, a, b if n == "wheel" else b - 30) for n, p, a, b in parts]
    if name == "carousel":
        horses = []
        for k in range(6):
            turn = 2 * math.pi * (k / 6 + 0.12 * time * start) + 0.5
            depth = math.sin(turn)
            bob = 9 * start * wave(time, 1.5, k / 3)
            place = x + 108 * math.cos(turn), y + 24 + 13 * depth + bob
            horses.append((depth, (f"horse_{k}", 0, *place)))
        horses.sort()
        back = [horse for depth, horse in horses if depth < 0]
        front = [horse for depth, horse in horses if depth >= 0]
        return back + [("base", 0, x, y + 24)] + front + [("roof", 0, x, y + 24)]
    if name == "balloons":  # Fly away, then other ones
        height = (62 * time * start) % 1500
        height = height if height < 1160 else height - 1500
        return [(name, 0, x + 40 * start * wave(time, 5), y - height)]
    if name == "train":
        x = (x + 125 * time * start + 180) % 1080 - 180
        return [(name, time * start * 1.4, x, y)]
    if name == "fireworks" and time == 0:  # Then real ones, see the scene
        return [("firework", 0, x - 50, y - 20), ("rocket", 0, x + 62, y + 46)]
    return []


def list_sprites(spots: Sequence[Spot]) -> List[str]:
    return sorted({name for spot in spots for name, *_ in pose(spot, 0.0)})


def create_page(name: str, zoom: float) -> Dict[str, object]:
    """Pictures of a page: in ink, in colour, and without what can come alive"""
    spots = SPOTS[name]
    names = list_sprites(spots)
    frames = {key: create_frames(key, zoom) for key in names}
    ink_frames = {key: create_frames(key, zoom, True) for key in names}
    page = {"frames": frames}
    for key, images, is_ink in (("ink", ink_frames, True), ("colour", frames, False)):
        image = create_scenery(name, is_ink, zoom)
        if not is_ink:
            page["empty"] = image.copy()
        for spot in spots:
            draw_parts(image, images, pose(spot, 0.0), zoom, PAPER.topleft)
        page[key] = image
    return page


def draw_parts(surface, frames, parts: Sequence[Part], zoom, origin=(0, 0)) -> None:
    for name, phase, x, y in parts:
        images = frames[name]
        image = images[int(phase * len(images)) % len(images)]
        center = (x - origin[0]) * zoom, (y - origin[1]) * zoom
        surface.blit(image, image.get_rect(center=center))

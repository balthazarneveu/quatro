"""Images of the farm: the rooster, its sleepy friends, the barn, the valley and the sun."""

import math
import random
from typing import List, Sequence

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    draw_stroke,
    mix,
    smooth_curve,
    star_points,
)
from quatro.graphics.canvas import Canvas

Vector = pygame.Vector2
WIDTH = 720
INK, WHITE = (52, 34, 58), (255, 255, 255)
RED, DARK_RED, CREAM = (214, 62, 58), (158, 38, 54), (255, 244, 222)
GOLD, BEAK = (255, 200, 72), (255, 184, 60)
WOOD, DARK_WOOD, STRAW = (170, 112, 70), (116, 72, 56), (246, 204, 100)
WARM = (255, 214, 120)
ROOSTER_SIZE = (360, 330)
ROOSTER_FEET = 132  # Below the middle of the image
WING_LEVELS = 9  # From the lowest wings to the highest ones
ANIMAL_SIZE = (230, 250)
ANIMAL_FEET = 112
ASLEEP, AWAKE, CHEERING = range(3)
PIG, SHEEP, CHICKS, COW, CAT, DONKEY, DOG, OWL = range(8)
# Sleepy, then really awake
SUN_MOODS = 5
SUN_RADIUS = 190
SUN_SIZE = 600
ROOF_TOP = 2080  # Height of the ridge above the ground, in pixels
ROOF_LOW = 1700
BARN_LEFT = 250
VALLEY_HEIGHT = 820
VALLEY_TOP = 150  # Transparent rows above the average horizon

SKIES = (  # From the night to the morning: top to horizon
    (0.0, ((9, 12, 44), (20, 28, 82), (46, 54, 122))),
    (0.25, ((26, 24, 84), (78, 50, 130), (176, 86, 140))),
    (0.5, ((62, 62, 148), (196, 98, 142), (255, 146, 104))),
    (0.75, ((96, 146, 222), (244, 176, 158), (255, 216, 132))),
    (1.0, ((74, 164, 242), (152, 214, 252), (255, 242, 200))),
)
LIGHTS = (  # Multiply the colors
    (0.0, (96, 106, 176)),
    (0.25, (138, 112, 176)),
    (0.5, (208, 146, 152)),
    (0.75, (252, 216, 188)),
    (1.0, (255, 255, 255)),
)


def blend(stops: Sequence, ratio: float) -> tuple:
    """Color, or several ones, at this moment of the dawn"""
    ratio = min(max(ratio, 0.0), 1.0)
    for (start, first), (end, second) in zip(stops, stops[1:]):
        if ratio <= end:
            part = (ratio - start) / (end - start)
            if isinstance(first[0], tuple):
                return tuple(mix(a, b, part) for a, b in zip(first, second))
            return mix(first, second, part)
    return stops[-1][1]


def tinted(image: pygame.Surface, color: Sequence[int]) -> pygame.Surface:
    result = image.copy()
    result.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return result


def draw_eye(canvas: Canvas, x, y, size: float, mood: int, side=0) -> None:
    """Closed like a smile upside down, wide open, or laughing"""
    if mood == AWAKE:
        canvas.ellipse(x, y, size, 1.25 * size, WHITE, outlined=True)
        canvas.ellipse(x + side, y + 1, 0.66 * size, 0.85 * size, INK, outlined=False)
        light = 0.28 * size
        canvas.ellipse(
            x - 0.14 * size, y - 0.24 * size, light, light, WHITE, outlined=False
        )
        return
    bend = 0.42 * size * (1 if mood == ASLEEP else -1)
    half = 0.62 * size
    points = smooth_curve([(x - half, y), (x, y + bend), (x + half, y)], 6)
    draw_stroke(canvas, points, INK, 4.5)


def create_rooster(wing: float, singing: bool) -> pygame.Surface:
    """Facing us. wing: from 0 (along the body) to 1 (high in the air)"""
    canvas = Canvas(*ROOSTER_SIZE, INK, 4)
    plumes = ((40, 130, 128), (28, 92, 128), (70, 62, 142), (190, 64, 98))
    for index in range(7):  # Large tail, behind
        angle = -66 + 22 * index
        color = plumes[min(index, 6 - index)]
        tip = Vector(0, -128 - 12 * math.cos(math.radians(angle))).rotate(angle)
        side = Vector(1, 0).rotate(angle)
        root = Vector(0, 26)
        middle = root + 0.62 * tip
        points = smooth_curve(
            (root, middle - 17 * side, root + tip, middle + 17 * side), 6, True
        )
        canvas.polygon(points, color)
        shine = [root + 0.4 * tip, root + 0.9 * tip]
        canvas.line(*shine, mix(color, WHITE, 0.32), 4)
    for side in (-1, 1):  # Legs
        canvas.line((side * 20, 92), (side * 22, 126), INK, 15)
        canvas.line((side * 20, 92), (side * 22, 126), BEAK, 8)
        for toe in (-1, 0, 1):
            foot = side * 22, 125
            end = side * 22 + 15 * toe, 133
            canvas.line(foot, end, INK, 13)
            canvas.line(foot, end, BEAK, 7)
        canvas.ellipse(side * 22, 117, 17, 11, CREAM)
    _draw_wing(canvas, -1, wing)
    _draw_wing(canvas, 1, wing)
    canvas.ellipse(0, 48, 138, 118, (226, 112, 58))  # Body
    canvas.ellipse(0, 62, 96, 82, (250, 158, 78), outlined=False)
    for row, count in enumerate((3, 4, 3)):  # Feathers of the breast
        for index in range(count):
            x, y = 22 * (index - (count - 1) / 2), 44 + 18 * row
            arc = smooth_curve([(x - 8, y), (x, y + 8), (x + 8, y)], 5)
            draw_stroke(canvas, arc, (226, 118, 58), 3.5)
    lift = -12 if singing else 0
    # Neck: golden feathers like a skirt
    points = [(-34, -28 + lift), (-58, 24)]
    for index in range(7):
        x = -48 + 16 * index
        points += [(x, 40 if index % 2 == 0 else 24)]
    points += [(58, 24), (34, -28 + lift)]
    canvas.polygon(points, GOLD)
    for x in (-30, -10, 10, 30):
        start = (0.7 * x, -10 + lift), (x, 20)
        canvas.line(*start, (232, 160, 48), 4)
    y = -46 + lift
    for x, height, turn in ((-26, 40, 24), (0, 54, 0), (26, 40, -24)):  # Comb
        canvas.ellipse(0.72 * x, y - 42, 30, height, RED, turn)
    canvas.ellipse(0, y - 32, 48, 26, RED, outlined=False)
    canvas.ellipse(0, y, 88, 84, GOLD)
    canvas.ellipse(0, y - 22, 54, 26, mix(GOLD, WHITE, 0.35), outlined=False)
    for side in (-1, 1):  # Wattles
        canvas.ellipse(side * 11, y + 38 + 6 * singing, 20, 32, RED, side * -8)
    if singing:
        points = [(-24, y + 8), (0, y - 12), (24, y + 8), (0, y + 42)]
        canvas.polygon(points, BEAK)
        canvas.ellipse(0, y + 15, 27, 31, (150, 32, 52), outlined=False)
        canvas.ellipse(0, y + 23, 17, 13, (255, 124, 130), outlined=False)
    else:
        canvas.polygon([(-20, y + 6), (20, y + 6), (0, y + 32)], BEAK)
        canvas.line((-13, y + 12), (13, y + 12), (226, 140, 40), 4)
    for side in (-1, 1):
        mood = CHEERING if singing else AWAKE
        draw_eye(canvas, side * 24, y - 7, 19, mood, -2 * side)
        canvas.ellipse(side * 35, y + 13, 15, 10, (255, 140, 96), outlined=False)
    return canvas.get()


def _draw_wing(canvas: Canvas, side: int, wing: float) -> None:
    """Five large feathers, opening like a fan"""
    angle = 28 + 122 * wing
    shoulder = Vector(side * 50, 22)
    colors = ((36, 92, 124), (44, 128, 128), (206, 92, 56), (236, 130, 60))
    spread = 7 + 13 * math.sin(math.pi * min(wing + 0.15, 1.0))
    for index in range(5):
        turn = angle + spread * (2 - index)
        long = 118 - 13 * abs(index - 1.4) + 14 * wing
        direction = Vector(0, 1).rotate(-side * turn)
        across = Vector(direction.y, -direction.x)
        end = shoulder + long * direction
        middle = shoulder + 0.6 * long * direction
        points = smooth_curve(
            (shoulder, middle - 17 * across, end, middle + 17 * across), 6, True
        )
        color = colors[min(index, 3)]
        canvas.polygon(points, color)
        canvas.line(middle, end, mix(color, WHITE, 0.3), 3.5)
    direction = Vector(0, 1).rotate(-side * angle)
    place = shoulder + 30 * direction
    canvas.ellipse(
        *place, 84, 56, (232, 124, 60), 90 - side * angle if side > 0 else 90 + angle
    )


# ------------------------------------------------------------------ the friends


def create_animal(kind: int, mood: int) -> pygame.Surface:
    """Sitting, facing us"""
    canvas = Canvas(*ANIMAL_SIZE, INK, 4)
    up = mood == CHEERING
    if kind == CHICKS:
        _draw_chicks(canvas, mood)
        return canvas.get()
    if kind == OWL:
        _draw_owl(canvas, mood)
        return canvas.get()
    colors = {
        PIG: ((255, 170, 178), (255, 200, 204), (238, 128, 146)),
        SHEEP: ((255, 250, 240), (255, 250, 240), (92, 74, 92)),
        COW: ((255, 252, 246), (255, 198, 196), (84, 62, 78)),
        CAT: ((244, 156, 78), (255, 234, 206), (212, 112, 52)),
        DONKEY: ((150, 146, 168), (236, 230, 234), (100, 94, 122)),
        DOG: ((232, 178, 112), (255, 240, 216), (134, 84, 62)),
    }
    main, light, dark = colors[kind]
    tail = mood != ASLEEP
    if kind in (CAT, DOG):
        bend = (62, 84), (100, 70), (98, 26 if tail else 92)
        points = smooth_curve(bend, 9)
        draw_stroke(canvas, points, INK, 27)
        draw_stroke(canvas, points, main, 19)
    if up:  # Front legs in the air
        for side in (-1, 1):
            arm = smooth_curve(((side * 44, 40), (side * 78, 12), (side * 82, -32)), 8)
            draw_stroke(canvas, arm, INK, 33)
            draw_stroke(canvas, arm, dark if kind == SHEEP else main, 25)
            hoof = light if kind in (CAT, DOG) else dark
            canvas.ellipse(side * 82, -36, 27, 24, hoof)
    if kind == SHEEP:
        for index in range(11):
            turn = math.tau * index / 11
            x, y = 54 * math.cos(turn), 56 + 42 * math.sin(turn)
            canvas.ellipse(x, y, 48, 46, main)
        canvas.ellipse(0, 56, 126, 104, main, outlined=False)
    else:
        canvas.ellipse(0, 56, 132, 112, main)
        canvas.ellipse(0, 66, 80, 82, light, outlined=False)
    if kind == COW:
        canvas.ellipse(-46, 36, 32, 42, dark, 20, outlined=False)
        canvas.ellipse(50, 72, 26, 36, dark, -12, outlined=False)
    for side in (-1, 1):  # Feet
        foot = dark if kind in (PIG, SHEEP, COW, DONKEY) else light
        canvas.ellipse(side * 40, 104, 46, 24, foot)
        if not up:
            leg = dark if kind == SHEEP else main
            canvas.ellipse(side * 20, 80, 27, 50, leg)
            canvas.ellipse(side * 20, 100, 30, 19, foot)
    shift = 12 if mood == ASLEEP else 0
    _draw_head(canvas, kind, mood, shift, main, light, dark)
    return canvas.get()


def _draw_head(canvas, kind, mood, shift, main, light, dark) -> None:
    y = -36 + shift
    droop = 18 if mood == ASLEEP else 0
    face, pink = main, (255, 150, 150)
    if kind in (COW, DONKEY, SHEEP, DOG, PIG):
        for side in (-1, 1):  # Ears
            if kind == DONKEY:
                top = (side * (34 + droop), y - 92 + 1.5 * droop)
                points = smooth_curve(
                    (
                        (side * 12, y - 30),
                        (side * 16 + droop * side, y - 74),
                        top,
                        (side * 48, y - 62 + droop),
                        (side * 38, y - 22),
                    ),
                    6,
                    True,
                )
                canvas.polygon(points, main)
                inside = [Vector(p).lerp((side * 28, y - 52), 0.42) for p in points]
                canvas.polygon(inside, (255, 190, 190), outlined=False)
            elif kind == PIG:
                points = [
                    (side * 16, y - 38),
                    (side * 52, y - 62 + droop),
                    (side * 54, y - 14),
                ]
                canvas.polygon(points, dark)
            elif kind == DOG:
                canvas.ellipse(side * 54, y + 2 + droop / 2, 30, 66, dark, side * 14)
            else:
                size = (46, 23) if kind == COW else (40, 20)
                color = dark
                canvas.ellipse(
                    side * 60, y - 12 + droop, *size, color, side * (14 + droop)
                )
    if kind == COW:
        for side in (-1, 1):
            horn = smooth_curve(
                ((side * 22, y - 40), (side * 38, y - 52), (side * 36, y - 72)), 6
            )
            draw_stroke(canvas, horn, INK, 20)
            draw_stroke(canvas, horn, (246, 226, 180), 12)
    if kind == CAT:
        for side in (-1, 1):
            canvas.polygon(
                [(side * 12, y - 36), (side * 46, y - 72), (side * 54, y - 12)], main
            )
            canvas.polygon(
                [(side * 24, y - 38), (side * 42, y - 58), (side * 47, y - 24)],
                pink,
                outlined=False,
            )
    if kind == SHEEP:
        face = (122, 98, 112)
        canvas.ellipse(0, y, 84, 92, face)
        for index in range(5):
            x = 19 * (index - 2)
            canvas.ellipse(x, y - 40 + 0.018 * x * x, 36, 32, main)
        canvas.ellipse(0, y - 32, 66, 20, main, outlined=False)
    else:
        canvas.ellipse(0, y, 110, 96 if kind != DONKEY else 104, main)
    if kind == COW:
        canvas.ellipse(30, y - 16, 42, 48, dark, 20, outlined=False)
    if kind == DOG:
        canvas.ellipse(-26, y - 12, 42, 46, dark, -12, outlined=False)
    if kind == CAT:
        for x in (-14, 0, 14):
            canvas.line((x, y - 44), (0.8 * x, y - 28), dark, 6)
    if kind == DONKEY:
        for index, x in enumerate((-14, 0, 14)):
            canvas.ellipse(x, y - 50 + 4 * (index % 2), 22, 34, dark, -x)
    awake = mood != ASLEEP
    nose = y + 20
    if kind in (COW, DONKEY):
        canvas.ellipse(0, nose + 3, 88, 48, light)
    elif kind == PIG:
        canvas.ellipse(0, nose - 4, 48, 34, dark)
    elif kind in (DOG, CAT):
        canvas.ellipse(0, nose + 3, 54, 36, light, outlined=False)
    if kind in (COW, DONKEY, PIG):
        for side in (-1, 1):
            canvas.ellipse(
                side * 13, nose - 4, 8, 11, mix(dark, INK, 0.5), outlined=False
            )
    elif kind == SHEEP:
        canvas.ellipse(0, nose - 2, 20, 12, (255, 180, 184), outlined=False)
    else:
        canvas.ellipse(0, nose - 8, 20, 13, INK, outlined=False)
    low = nose + (17 if kind in (COW, DONKEY) else 20 if kind == PIG else 13)
    if mood == CHEERING:
        canvas.ellipse(0, low + 2, 32, 27, (150, 34, 56))
        canvas.ellipse(0, low + 8, 19, 12, (255, 124, 134), outlined=False)
    else:
        bend = 7 if awake else 2
        draw_stroke(
            canvas, smooth_curve([(-11, low), (0, low + bend), (11, low)], 5), INK, 4
        )
    for side in (-1, 1):
        draw_eye(canvas, side * 25, y - 11, 21, mood, -2 * side)
        canvas.ellipse(side * 42, y + 10, 18, 11, (255, 140, 150), outlined=False)
    if mood == ASLEEP:  # Nightcap
        color = {
            PIG: (96, 150, 226),
            SHEEP: (240, 110, 120),
            COW: (118, 190, 130),
            CAT: (130, 118, 214),
            DONKEY: (250, 180, 80),
            DOG: (92, 180, 196),
        }[kind]
        draw_nightcap(canvas, 0, y - 34, 0.9, color)


def draw_nightcap(canvas: Canvas, x, y, size: float, color) -> None:
    """Falling on the right"""
    shape = [
        (-42, 4),
        (-30, -34),
        (2, -52),
        (40, -40),
        (72, -6),
        (58, 2),
        (38, -14),
        (42, 4),
    ]
    points = smooth_curve([(x + a * size, y + b * size) for a, b in shape], 6, True)
    canvas.polygon(points, color)
    for a, b in ((-12, -28), (16, -34), (44, -22)):
        place = x + a * size, y + b * size
        canvas.ellipse(
            *place, 9 * size, 9 * size, mix(color, WHITE, 0.6), outlined=False
        )
    canvas.ellipse(x + 68 * size, y + 2 * size, 24 * size, 24 * size, CREAM)
    canvas.box(x, y + 2 * size, 92 * size, 19 * size, CREAM, 9 * size)


def _draw_chicks(canvas: Canvas, mood: int) -> None:
    """Three of them in a nest"""
    yellow, light = (255, 220, 92), (255, 240, 166)
    for index, x in enumerate((-50, 50, 0)):
        y = 50 + 10 * (index == 2) - (26 if mood == CHEERING else 0)
        y += (5, -4, 0)[index]
        if mood == CHEERING:
            for side in (-1, 1):
                canvas.ellipse(x + side * 33, y - 14, 18, 36, yellow, side * 36)
        canvas.ellipse(x, y, 66, 68, yellow)
        canvas.ellipse(x, y + 14, 42, 32, light, outlined=False)
        for lock in (-7, 0, 7):
            canvas.line((x, y - 32), (x + lock, y - 46), (236, 170, 50), 5)
        for side in (-1, 1):
            draw_eye(canvas, x + side * 15, y - 7, 12, mood, 0)
            canvas.ellipse(x + side * 23, y + 5, 10, 7, (255, 160, 110), outlined=False)
        if mood == CHEERING:
            points = [(x - 11, y + 2), (x, y - 5), (x + 11, y + 2), (x, y + 17)]
            canvas.polygon(points, (244, 120, 50), outlined=False)
            canvas.ellipse(x, y + 5, 11, 10, (150, 34, 56), outlined=False)
        else:
            canvas.polygon(
                [(x - 9, y + 1), (x + 9, y + 1), (x, y + 12)],
                (244, 130, 50),
                outlined=False,
            )
    canvas.ellipse(0, 94, 190, 46, (196, 138, 74))
    rng = random.Random(4)
    for _ in range(46):
        x = rng.uniform(-84, 84)
        y = 94 + rng.uniform(-15, 15) * math.sqrt(1 - (x / 95) ** 2)
        color = rng.choice(((246, 204, 110), (226, 172, 86), (166, 108, 62)))
        canvas.line(
            (x - 14, y + rng.uniform(-5, 5)), (x + 14, y + rng.uniform(-5, 5)), color, 4
        )


def _draw_owl(canvas: Canvas, mood: int) -> None:
    """Awake during the night: it is the only one who goes to bed in the morning"""
    brown, light, dark = (150, 104, 92), (240, 214, 180), (110, 72, 74)
    lift = 30 if mood == CHEERING else 0
    for side in (-1, 1):
        canvas.ellipse(
            side * (54 + 0.5 * lift), 42 - lift, 38, 88, dark, side * (16 + 1.6 * lift)
        )
        canvas.ellipse(side * 24, 105, 30, 16, BEAK)
    canvas.ellipse(0, 42, 118, 130, brown)
    canvas.ellipse(0, 62, 78, 80, light, outlined=False)
    for row in range(3):
        for index in range(3):
            x, y = 20 * (index - 1), 48 + 18 * row
            draw_stroke(
                canvas, smooth_curve([(x - 7, y), (x, y + 7), (x + 7, y)], 5), brown, 4
            )
    for side in (-1, 1):
        canvas.polygon([(side * 18, -34), (side * 54, -62), (side * 52, -14)], dark)
        canvas.ellipse(side * 27, -4, 56, 58, light)
        if mood == ASLEEP:  # Its friends are
            canvas.ellipse(side * 25, -2, 40, 42, GOLD)
            canvas.ellipse(side * 23, 0, 24, 27, INK, outlined=False)
            canvas.ellipse(side * 23 - 5, -7, 9, 9, WHITE, outlined=False)
        else:
            eyes = ASLEEP if mood == AWAKE else CHEERING
            draw_eye(canvas, side * 25, -2, 30, eyes)
    if mood == AWAKE:
        draw_nightcap(canvas, 0, -36, 0.9, (196, 110, 200))
    canvas.polygon([(-10, 12), (10, 12), (0, 31)], BEAK)


def create_letter_z(size: int, color=(220, 230, 255)) -> pygame.Surface:
    """Sleeping, like in the comics"""
    canvas = Canvas(size, size, (70, 76, 150), 2)
    half = 0.28 * size
    points = [(-half, -half), (half, -half), (-half, half), (half, half)]
    draw_stroke(canvas, points, (70, 76, 150), 0.26 * size)
    draw_stroke(canvas, points, color, 0.15 * size)
    return canvas.get()


def create_feather(color: Sequence[int]) -> pygame.Surface:
    canvas = Canvas(40, 18, mix(color, INK, 0.5), 1)
    canvas.polygon(smooth_curve([(-15, 0), (0, -6), (16, 0), (0, 6)], 5, True), color)
    canvas.line((-16, 0), (10, 0), WHITE, 1.5)
    return canvas.get()


# --------------------------------------------------------------------- the barn


class _Wall:
    """Coordinates from the ground: x from 0 to 720, heights going up"""

    def __init__(self, low: float, high: float):
        self.low, self.high = low, high
        self.canvas = Canvas(WIDTH, int(high - low), INK, 4)

    def at(self, x: float, height: float) -> tuple:
        return x - WIDTH / 2, (self.high + self.low) / 2 - height

    def box(self, x, low, width, height, color, radius=4, outlined=True) -> None:
        """x: middle"""
        center = self.at(x, low + height / 2)
        self.canvas.box(*center, width, height, color, radius, outlined)

    def hole(self, x, low, width, height) -> None:
        """Open window: somebody may look through it"""
        center = self.at(x, low + height / 2)
        rect = self.canvas._rect(*center, width, height, 0)
        self.canvas.image.fill((0, 0, 0, 0), rect)

    def shape(self, points, color, outlined=True) -> None:
        self.canvas.polygon([self.at(*p) for p in points], color, outlined)

    def line(self, start, end, color, width) -> None:
        self.canvas.line(self.at(*start), self.at(*end), color, width)

    def ellipse(self, x, height, width, tall, color, angle=0.0, outlined=True) -> None:
        self.canvas.ellipse(*self.at(x, height), width, tall, color, angle, outlined)


def _add_hay(wall: _Wall, x, low, width, height, rng, count=90) -> None:
    for _ in range(count):
        a = x + rng.uniform(-0.48, 0.48) * width
        b = low + rng.uniform(0.06, 0.94) * height
        color = rng.choice(((255, 228, 140), (226, 172, 74), (206, 148, 62)))
        turn = rng.uniform(-0.5, 0.5)
        wall.line((a - 13, b - 13 * turn), (a + 13, b + 13 * turn), color, 3)


def _add_bale(wall: _Wall, x, low, width, height, rng) -> None:
    wall.box(x, low, width, height, STRAW, 16)
    wall.box(x, low, width - 8, 0.3 * height, (230, 178, 82), 10, False)
    _add_hay(wall, x, low, width - 14, height, rng, int(width * height / 260))
    for side in (-1, 1):
        wall.box(x + side * 0.24 * width, low, 8, height, (190, 90, 76), 2, False)


def create_barn() -> pygame.Surface:
    """Everything the rooster climbs on, below the roof"""
    wall = _Wall(-330, ROOF_LOW + 40)
    rng = random.Random(8)
    # Wall made of planks
    wall.box(500, -40, 500, ROOF_LOW + 80, RED, 2)
    for index in range(9):
        x = BARN_LEFT + 52 * index + 26
        color = mix(RED, DARK_RED, 0.16 + 0.34 * (index % 2) + 0.12 * (index % 3))
        wall.box(x, -40, 50, ROOF_LOW + 76, color, 1, False)
        for _ in range(16):  # Veins of the wood
            y, size = rng.uniform(0, ROOF_LOW), rng.uniform(20, 70)
            place = x + rng.uniform(-18, 18)
            wall.line((place, y), (place, y + size), mix(color, DARK_RED, 0.5), 3)
    wall.box(BARN_LEFT + 11, -40, 26, ROOF_LOW + 80, CREAM, 3)
    for height in (640, 1180):
        wall.box(500, height, 500, 24, CREAM, 3)
    # Large door with a cross
    wall.box(600, -20, 300, 560, CREAM, 6)
    wall.box(600, -20, 256, 520, mix(RED, DARK_RED, 0.6), 3)
    for start, end in (((480, 0), (720, 480)), ((720, 0), (480, 480))):
        wall.line(start, end, INK, 32)
        wall.line(start, end, CREAM, 24)
    # Window of the cow
    wall.box(560, 770, 260, 250, CREAM, 8)
    wall.box(560, 790, 218, 210, (96, 58, 66), 4)
    wall.hole(560, 794, 202, 200)
    for x in (372, 712):  # Shutters
        wall.box(x, 776, 78, 236, (70, 128, 132), 5)
        for step in range(6):
            wall.box(x, 796 + 34 * step, 54, 12, (50, 98, 110), 3, False)
    # Door of the loft, with a beam and a pulley
    wall.box(520, 1290, 300, 300, CREAM, 8)
    wall.hole(520, 1302, 244, 262)
    _add_hay(wall, 520, 1300, 230, 46, rng, 70)
    wall.box(520, 1276, 330, 26, WOOD, 4)
    # Dovecote on a pole
    wall.box(130, -60, 34, 940, WOOD, 6)
    for height in range(20, 860, 70):
        wall.line((122, height), (136, height + 30), DARK_WOOD, 3)
    wall.box(130, 870, 210, 26, DARK_WOOD, 5)
    wall.box(130, 896, 160, 130, (236, 226, 206), 6)
    for x in (92, 168):
        wall.ellipse(x, 960, 44, 52, (70, 48, 66))
        wall.box(x, 920, 58, 12, WOOD, 3)
    wall.shape([(22, 1018), (238, 1018), (200, 1100), (60, 1100)], (70, 128, 132))
    for x in (76, 112, 148, 184):
        wall.line((x, 1094), (x + 0.28 * (x - 130), 1024), (50, 98, 110), 4)
    # Bales
    _add_bale(wall, 170, 440, 250, 130, rng)
    _add_bale(wall, 130, 150 + 145, 240, 140, rng)
    _add_bale(wall, 240, 150, 250, 140, rng)
    _add_bale(wall, 40, 150, 180, 140, rng)
    _add_bale(wall, 150, 5, 260, 140, rng)
    # Cart full of hay
    points = [
        (382, 300),
        (400, 400),
        (470, 440),
        (560, 420),
        (640, 436),
        (704, 380),
        (712, 290),
    ]
    wall.shape(points, STRAW)
    _add_hay(wall, 548, 300, 270, 120, rng, 130)
    wall.shape([(360, 300), (734, 300), (716, 190), (384, 190)], (74, 146, 142))
    for height in (226, 262):
        wall.line((374, height), (726, height), (52, 110, 118), 5)
    for x in (440, 660):
        wall.ellipse(x, 130, 172, 172, DARK_WOOD)
        wall.ellipse(x, 130, 130, 130, (110, 72, 88), 0, False)
        for step in range(4):
            spoke = Vector(64, 0).rotate(45 * step)
            a = (x + spoke.x, 130 + spoke.y), (x - spoke.x, 130 - spoke.y)
            wall.line(*a, WOOD, 11)
        wall.ellipse(x, 130, 38, 38, WOOD)
    # Ground
    top = smooth_curve([(-40, 44), (140, 52), (360, 40), (560, 50), (760, 42)], 10)
    wall.shape(top + [(760, -400), (-40, -400)], (96, 168, 84))
    wall.shape(
        [(x, y - 46) for x, y in top] + [(760, -400), (-40, -400)], (78, 146, 78), False
    )
    for _ in range(150):
        x, y = rng.uniform(0, 720), rng.uniform(-300, 36)
        color = rng.choice(((130, 196, 96), (66, 130, 74), (112, 180, 88)))
        for lean in (-7, 0, 7):
            wall.line((x, y), (x + lean, y + 18), color, 3.5)
    # Barrel of the first hop
    wall.ellipse(96, 26, 170, 40, (60, 110, 66), 0, False)
    points = smooth_curve(
        [(30, 30), (16, 95), (30, 160), (162, 160), (176, 95), (162, 30)], 6, True
    )
    wall.shape(points, WOOD)
    for x in (56, 84, 110, 138):
        wall.line((x, 30), (96 + 1.1 * (x - 96), 156), DARK_WOOD, 3)
    for height in (56, 126):
        wall.box(96, height, 158, 13, (112, 116, 140), 4)
    wall.ellipse(96, 164, 134, 24, (206, 152, 100))
    return wall.canvas.get()


def create_roof() -> pygame.Surface:
    """Long side of the roof: the ridge is where everybody meets"""
    wall = _Wall(ROOF_LOW - 48, ROOF_TOP + 20)
    low = ROOF_LOW
    wall.shape(
        [(-60, low), (780, low), (780, ROOF_TOP), (-60, ROOF_TOP)], (150, 74, 70)
    )
    rows = 9
    size = (ROOF_TOP - low) / rows
    rng = random.Random(3)
    for row in range(rows):
        height = low + row * size
        for index in range(-1, 15):
            x = 54 * index + 27 * (row % 2)
            color = rng.choice(
                ((196, 92, 78), (184, 82, 74), (208, 106, 84), (172, 74, 72))
            )
            points = [
                (x, height + size + 6),
                (x + 54, height + size + 6),
                (x + 54, height + 12),
                (x + 44, height + 2),
                (x + 27, height - 3),
                (x + 10, height + 2),
                (x, height + 12),
            ]
            wall.shape(points, color, False)
            wall.line((x + 10, height + 2), (x + 27, height - 3), (122, 52, 60), 4)
            wall.line((x + 27, height - 3), (x + 44, height + 2), (122, 52, 60), 4)
            wall.line((x, height + 12), (x, height + size), (140, 60, 64), 3)
    for index in range(-1, 11):  # Ridge tiles
        wall.ellipse(72 * index + 36, ROOF_TOP - 16, 84, 34, (222, 124, 92))
    wall.box(360, low - 24, 800, 30, CREAM, 4)  # Gutter
    wall.box(360, low - 50, 800, 26, mix(RED, DARK_RED, 0.8), 0, False)
    return wall.canvas.get()


def create_pole() -> pygame.Surface:
    """Of the weathercock, with the arrow"""
    canvas = Canvas(250, 170, INK, 4)
    canvas.box(0, 24, 12, 130, (96, 100, 130), 4)
    canvas.line((-86, 0), (86, 0), INK, 17)
    canvas.line((-86, 0), (86, 0), GOLD, 9)
    canvas.polygon([(84, -18), (116, 0), (84, 18)], GOLD)
    canvas.polygon([(-82, 0), (-112, -20), (-98, 0), (-112, 20)], GOLD)
    canvas.ellipse(0, 0, 26, 26, GOLD)
    canvas.ellipse(0, -52, 84, 14, GOLD)
    return canvas.get()


# ------------------------------------------------------------------- the valley


def _ridge(rng, base: float, size: float, steps=9) -> List[tuple]:
    points = []
    for index in range(steps + 1):
        x = -380 + 760 * index / steps
        points.append((x, base - size * rng.uniform(0.15, 1.0)))
    return smooth_curve(points, 12)


def create_valley() -> pygame.Surface:
    """In the light of the day. The average horizon is VALLEY_TOP below the top"""
    canvas = Canvas(WIDTH, VALLEY_HEIGHT, INK, 2)
    rng = random.Random(21)
    zero = VALLEY_TOP - VALLEY_HEIGHT / 2
    bottom = [(400, VALLEY_HEIGHT), (-400, VALLEY_HEIGHT)]

    def hill(points, color, light) -> None:
        canvas.polygon(list(points) + bottom, color, outlined=False)
        for (x, y), (a, b) in zip(points, points[1:]):
            canvas.line((x, y + 2), (a, b + 2), light, 4)

    hill(_ridge(rng, zero + 30, 110), (168, 186, 226), (206, 214, 240))
    hill(_ridge(rng, zero + 62, 86), (136, 176, 196), (186, 212, 210))
    _ = [_add_fir_line(canvas, rng, zero + 66, 90, (96, 150, 148), 17)]
    hill(_ridge(rng, zero + 120, 66, 7), (132, 190, 142), (184, 222, 156))
    # Fields, rows after rows
    fields = (
        (236, 204, 104),
        (160, 204, 104),
        (204, 150, 104),
        (122, 184, 98),
        (240, 222, 142),
        (190, 214, 112),
    )
    for row in range(5):
        y, tall = zero + 112 + 13 * row * (row + 3) / 2, 24 + 17 * row
        for index in range(-3, 4):
            scale = 1 + 0.5 * row
            left = (index * 150 + 70 * (row % 2)) * scale * 0.62
            right = left + 150 * scale * 0.62
            slope = 0.12 * tall
            corners = [
                (left + 9, y + slope),
                (right + 9, y - slope),
                (right - 16, y + tall - slope),
                (left - 16, y + tall + slope),
            ]
            color = fields[(index * 3 + row * 2) % len(fields)]
            canvas.polygon(corners, color, outlined=False)
            for step in range(1, 6):
                a = Vector(corners[0]).lerp(corners[1], step / 6)
                b = Vector(corners[3]).lerp(corners[2], step / 6)
                canvas.line(a, b, mix(color, (110, 130, 60), 0.2), 2.5)
            edge = mix(color, (60, 120, 70), 0.7)
            canvas.line(corners[3], corners[2], edge, 5)
            if rng.random() < 0.6:
                _add_tree(canvas, rng, *corners[2], 0.5 + 0.2 * row)
    # River
    low = VALLEY_HEIGHT / 2
    middle = [
        (60, zero + 108),
        (20, zero + 128),
        (90, zero + 158),
        (-30, zero + 210),
        (-70, zero + 290),
        (40, zero + 400),
        (-60, low + 20),
    ]
    widths = (3, 7, 12, 22, 36, 62, 90)
    for grow, color in ((6, (226, 226, 160)), (0, (126, 206, 244))):
        left = [(x - w - grow, y) for (x, y), w in zip(middle, widths)]
        right = [(x + w + grow, y) for (x, y), w in zip(middle, widths)]
        points = smooth_curve(left, 9) + smooth_curve(right, 9)[::-1]
        canvas.polygon(points, color, outlined=False)
    for _ in range(40):
        k = rng.uniform(1, 5.9)
        i = int(k)
        place = Vector(middle[i]).lerp(middle[i + 1], k - i)
        size = widths[i] * 0.4
        x = place.x + rng.uniform(-0.5, 0.5) * widths[i]
        canvas.line(
            (x - size / 2, place.y), (x + size / 2, place.y), (214, 242, 255), 3
        )
    _add_village(canvas, zero)
    front = [
        (-400, zero + 330),
        (-250, zero + 352),
        (-90, zero + 440),
        (60, zero + 470),
        (220, zero + 380),
        (400, zero + 322),
    ]
    hill(smooth_curve(front, 10), (104, 172, 92), (164, 212, 112))
    for x, y, size in (
        (-300, 352, 2.0),
        (-226, 372, 1.6),
        (290, 366, 2.1),
        (338, 352, 1.5),
        (-330, 470, 2.4),
        (200, 430, 1.4),
    ):
        _add_tree(canvas, rng, x, zero + y, size)
    for _ in range(60):
        x, y = rng.uniform(-360, 360), zero + rng.uniform(480, 640)
        canvas.ellipse(
            x, y, 8, 6, rng.choice((WHITE, (255, 220, 110), (255, 160, 180))), 0, False
        )
    return canvas.get()


def _add_fir_line(canvas, rng, y, count, color, size) -> None:
    for _ in range(count):
        x = rng.uniform(-370, 370)
        tall = size * rng.uniform(0.7, 1.3)
        base = y + rng.uniform(-6, 12)
        points = [(x - 0.3 * tall, base), (x, base - tall), (x + 0.3 * tall, base)]
        canvas.polygon(points, mix(color, WHITE, rng.uniform(0, 0.15)), outlined=False)


def _add_tree(canvas, rng, x, y, size) -> None:
    green = rng.choice(((74, 142, 86), (96, 160, 82), (62, 128, 92)))
    canvas.ellipse(x + 6 * size, y + 1, 36 * size, 9 * size, (70, 120, 76), 0, False)
    canvas.box(x, y - 8 * size, 6 * size, 18 * size, (120, 82, 66), 2, outlined=False)
    for dx, dy, r in ((-9, -20, 22), (9, -21, 23), (0, -32, 25)):
        canvas.ellipse(
            x + dx * size, y + dy * size, r * size, r * size, green, 0, False
        )
    light = mix(green, (230, 240, 130), 0.35)
    canvas.ellipse(x - 4 * size, y - 35 * size, 14 * size, 11 * size, light, 0, False)


VILLAGE = (
    (-250, 186, 1.0),
    (-206, 196, 1.15),
    (-292, 204, 1.2),
    (-236, 220, 1.3),
    (222, 176, 0.9),
    (262, 186, 1.05),
)


def _add_village(canvas: Canvas, zero: float) -> None:
    for index, (x, y, size) in enumerate(VILLAGE):
        y += zero
        roof = ((222, 104, 84), (236, 150, 80), (196, 84, 96))[index % 3]
        canvas.box(x, y - 10 * size, 30 * size, 22 * size, (255, 244, 222), 1, False)
        points = [
            (x - 20 * size, y - 19 * size),
            (x + 20 * size, y - 19 * size),
            (x + 11 * size, y - 35 * size),
            (x - 11 * size, y - 35 * size),
        ]
        canvas.polygon(points, roof, outlined=False)
        for side in (-1, 1):
            canvas.box(
                x + 7 * side * size,
                y - 10 * size,
                7 * size,
                9 * size,
                (110, 130, 170),
                1,
                False,
            )
    x, y = -176, zero + 186  # Church
    canvas.box(x, y - 26, 17, 56, (255, 246, 228), 1, False)
    canvas.polygon(
        [(x - 12, y - 53), (x + 12, y - 53), (x, y - 90)], (92, 116, 176), False
    )
    canvas.ellipse(x, y - 42, 9, 9, GOLD, 0, False)
    x, y = 300, zero + 166  # Mill
    canvas.polygon(
        [(x - 13, y), (x + 13, y), (x + 8, y - 44), (x - 8, y - 44)],
        (250, 236, 214),
        False,
    )
    canvas.polygon(
        [(x - 12, y - 43), (x + 12, y - 43), (x, y - 60)], (196, 84, 96), False
    )
    for turn in range(4):
        end = Vector(0, 36).rotate(90 * turn + 24)
        canvas.line((x, y - 44), (x + end.x, y - 44 + end.y), (168, 120, 96), 4)


def window_lights() -> List[tuple]:
    """Lit windows of the village: x, y from the corner of the valley"""
    places = []
    for x, y, size in VILLAGE:
        for side in (-1, 1):
            places.append((x + 7 * side * size + WIDTH / 2, y - 10 * size + VALLEY_TOP))
    return places


# ------------------------------------------------------------------------ the sky


def sky_colors(dawn: float) -> tuple:
    return blend(SKIES, dawn)


def create_sun(mood: int) -> pygame.Surface:
    """0: fast asleep with its nightcap... 4: laughing"""
    ratio = mood / (SUN_MOODS - 1)
    main = mix((255, 128, 74), (255, 214, 66), ratio)
    light = mix((255, 176, 104), (255, 244, 150), ratio)
    edge = mix((206, 70, 70), (244, 160, 40), ratio)
    canvas = Canvas(SUN_SIZE, SUN_SIZE, edge, 7)
    size = 2 * SUN_RADIUS
    canvas.ellipse(0, 0, size, size, main)
    canvas.ellipse(
        -6, -10, 0.9 * size, 0.88 * size, mix(main, light, 0.45), outlined=False
    )
    canvas.ellipse(
        -16, -28, 0.72 * size, 0.66 * size, mix(main, light, 0.8), outlined=False
    )
    canvas.outline, canvas.border = (112, 44, 62), 5
    ink = canvas.outline
    for side in (-1, 1):
        x = side * 66
        canvas.ellipse(
            side * 112, 46, 62, 40, mix((240, 84, 84), (255, 150, 90), ratio), 0, False
        )
        if mood == 0:
            draw_stroke(
                canvas, smooth_curve([(x - 32, -6), (x, 12), (x + 32, -6)], 8), ink, 9
            )
        elif mood == 4:
            draw_stroke(
                canvas, smooth_curve([(x - 32, 4), (x, -26), (x + 32, 4)], 8), ink, 10
            )
        else:
            opening = (0, 0.42, 0.72, 1.0)[mood]
            lid = -45 + 74 * (1 - opening)  # Heavy eyelids
            bow = 13 if mood < 3 else 0  # Round: it is sleepy, not angry

            def eyelid(dx: float) -> float:
                return lid + 6 - bow * (1 - (dx / 36) ** 2)

            for grow, color in ((5, ink), (0, WHITE)):
                points = []
                for step in range(48):
                    dx = (31 + grow) * math.cos(math.tau * step / 48)
                    dy = -8 + (37 + grow) * math.sin(math.tau * step / 48)
                    points.append((x + dx, max(dy, eyelid(dx) - grow)))
                canvas.polygon(points, color, outlined=False)
            canvas.ellipse(x - 4 * side, 4, 36, 40, ink, outlined=False)
            canvas.ellipse(x - 4 * side - 9, -6, 13, 14, WHITE, outlined=False)
            if mood < 3:
                edge = [(x + dx, eyelid(dx) - 2) for dx in range(-36, 37, 6)]
                draw_stroke(canvas, edge, ink, 8)
    if mood == 1:  # Yawns
        canvas.ellipse(0, 76, 76, 88, (150, 38, 60))
        canvas.ellipse(0, 102, 48, 32, (255, 124, 124), outlined=False)
    elif mood == 4:
        points = smooth_curve(
            [(-64, 48), (0, 62), (64, 48), (44, 98), (0, 116), (-44, 98)], 8, True
        )
        canvas.polygon(points, (150, 38, 60))
        canvas.ellipse(0, 100, 56, 26, (255, 124, 124), outlined=False)
    else:
        half, bend = ((22, 5), 0, (42, 20), (54, 30))[mood]
        draw_stroke(
            canvas, smooth_curve([(-half, 66), (0, 66 + bend), (half, 66)], 8), ink, 8
        )
    if mood < 3:
        canvas.outline = (60, 54, 120)
        draw_nightcap(canvas, 4, -142 - 4 * mood, 2.15, (92, 110, 206))
    return canvas.get()


def create_sun_cap() -> pygame.Surface:
    """Alone, when it flies away"""
    canvas = Canvas(360, 190, (60, 54, 120), 5)
    draw_nightcap(canvas, -48, 48, 2.15, (92, 110, 206))
    return canvas.get()


def create_moon() -> pygame.Surface:
    """It sleeps too"""
    canvas = Canvas(150, 150, (122, 126, 190), 3)
    canvas.ellipse(0, 0, 112, 112, (250, 244, 214))
    for x, y, size in ((-26, -30, 20), (32, -18, 14), (14, 36, 18), (-34, 20, 12)):
        canvas.ellipse(x, y, size, size, (232, 222, 190), 0, False)
    for side in (-1, 1):
        draw_stroke(
            canvas,
            smooth_curve([(side * 20 - 9, 0), (side * 20, 6), (side * 20 + 9, 0)], 5),
            (120, 104, 150),
            4,
        )
    draw_stroke(
        canvas, smooth_curve([(-8, 20), (0, 25), (8, 20)], 5), (120, 104, 150), 4
    )
    return canvas.get()


def create_cloud(seed: int) -> pygame.Surface:
    """Flat and long, white: colored by the dawn"""
    rng = random.Random(seed)
    canvas = Canvas(330, 90, WHITE, 0)
    for index in range(9):
        x = -116 + 29 * index
        size = 62 * (1 - (x / 190) ** 2) * rng.uniform(0.7, 1.1)
        canvas.ellipse(x, 14 - 0.28 * size, 1.5 * size, size, WHITE, outlined=False)
    canvas.box(0, 20, 290, 24, WHITE, 12, outlined=False)
    return canvas.get()


def create_star(size: int) -> pygame.Surface:
    canvas = Canvas(size, size, WHITE, 0)
    canvas.polygon(star_points(0.46 * size, 0.34), (255, 250, 214), outlined=False)
    return canvas.get()


def create_bird(up: bool) -> pygame.Surface:
    """Far away in the morning"""
    canvas = Canvas(44, 30, INK, 0)
    tip = -10 if up else 8
    points = smooth_curve(
        [(-19, tip), (-9, -2 if up else -5), (0, 2), (9, -2 if up else -5), (19, tip)],
        6,
    )
    draw_stroke(canvas, points, (70, 64, 110), 4)
    return canvas.get()

"""Images of the concert hall: organ, curtains, musicians, conductor, audience."""

import math
import random
from typing import List, Sequence, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.graphics.animation.butterfly_sprites import (
    CHEEK,
    INK,
    WHITE,
    draw_eyes,
    draw_smile,
    mix,
    smooth_loop,
)
from quatro.graphics.animation.guitar_sprites import _draw_hand as draw_hand
from quatro.graphics.animation.statue_sprites import COLORS, LAUGH, SHOULDER, SIZE
from quatro.graphics.animation.statue_sprites import _draw_ears as draw_ears
from quatro.graphics.animation.statue_sprites import create_dancer
from quatro.graphics.animation.train_sprites import draw_figure
from quatro.graphics.canvas import SMOOTHING, Canvas, vertical_gradient

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
GOLD, PALE_GOLD, BRONZE = (246, 190, 84), (255, 232, 166), (168, 104, 48)
RED, DARK_RED = (176, 32, 54), (104, 14, 40)
JACKET, JACKET_LIGHT = (50, 46, 84), (78, 72, 122)
# Strings, winds, brass, drums
SECTION_COLORS = ((255, 120, 110), (110, 230, 190), (255, 206, 84), (200, 140, 255))
SECTION_CENTERS = ((176, 640), (544, 640), (178, 412), (542, 412))
# Of each section: animal, instrument, x, y of the seat, size
SEATS = (
    (
        ("fox", "violin", 286, 700, 0.74),
        ("mouse", "violin", 184, 722, 0.76),
        ("deer", "cello", 78, 754, 0.8),
    ),
    (
        ("squirrel", "flute", 434, 700, 0.74),
        ("owl", "clarinet", 536, 722, 0.76),
        ("panda", "bassoon", 642, 754, 0.8),
    ),
    (
        ("frog", "trumpet", 284, 458, 0.62),
        ("hedgehog", "horn", 190, 474, 0.64),
        ("bear", "tuba", 90, 496, 0.68),
    ),
    (
        ("koala", "cymbals", 434, 458, 0.62),
        ("fox", "snare", 530, 474, 0.64),
        ("bear", "timpani", 632, 496, 0.68),
    ),
)
HARPIST = ("cat", "harp", 360, 622, 0.68)
LOOKS = {
    **COLORS,
    "panda": ((250, 248, 252), (255, 255, 255), "round"),
    "koala": ((168, 176, 196), (226, 230, 240), "big"),
    "cat": ((240, 226, 214), (255, 250, 244), "pointy"),
}
MUSICIAN_SIZE = (276, 336)  # The seat is at SEAT
SEAT = 104  # Below the center of the image
PIPES_BOTTOM = 424
NUM_PIPES = 19
SIGN_SIZE = 210
SIGN_RADIUS = 122  # Of the lights around it
NUM_FIGURES = 12  # Images of the moving figure
MOON, SUN, STAR = "moon", "sun", "star"


# --------------------------------------------------------------------- the hall


def pipe_places() -> List[Tuple[float, float, float]]:
    """x, top, width of the pipes of the organ. The tallest ones are in three towers"""
    places = []
    step = 21
    for index in range(NUM_PIPES):
        rank = index - NUM_PIPES // 2
        tower = math.cos(2 * math.pi * rank / (NUM_PIPES - 1) * 1.5)
        top = 232 - 62 * tower + 2.2 * abs(rank)
        places.append((360 + rank * step, top, step - 2))
    return places


def _draw_wall(image: pygame.Surface) -> None:
    """Curved panels of warm wood"""
    edges = [-40, 26, 88, 146, 200, 250, 470, 520, 574, 632, 694, 760]
    for index, (left, right) in enumerate(zip(edges, edges[1:])):
        depth = 1 - abs((left + right) / 2 - 360) / 400
        for y in range(0, 620, 4):
            light = 0.35 + 0.65 * math.sin(math.pi * min(y / 560, 1.0)) ** 0.8
            color = mix((96, 44, 42), (214, 136, 78), light * (0.45 + 0.45 * depth))
            if index % 2:
                color = mix(color, (70, 30, 40), 0.16)
            pygame.draw.rect(image, color, (left, y, right - left, 4))
        pygame.draw.line(image, (84, 40, 42), (left, 0), (left, 620), 3)
        pygame.draw.line(image, (232, 164, 102), (left + 3, 90), (left + 3, 560), 1)


def _draw_pipe(image, x, top, width, colors) -> None:
    """colors: on the side, in the middle, of the mouth"""
    side, middle, mouth = colors
    for column in range(round(width)):
        ratio = column / (width - 1)
        light = max(0.0, 1 - abs(ratio - 0.36) / 0.5) ** 1.4
        left = x - width / 2 + column
        arch = 4 * (2 * ratio - 1) ** 2
        pygame.draw.line(
            image, mix(side, middle, light), (left, top + arch), (left, PIPES_BOTTOM)
        )
    points = [(x - 5, PIPES_BOTTOM - 34), (x + 5, PIPES_BOTTOM - 34)]
    points += [(x + 7, PIPES_BOTTOM - 18), (x - 7, PIPES_BOTTOM - 18)]
    pygame.draw.polygon(image, mouth, points)


def create_lit_pipes() -> List[pygame.Surface]:
    """Full of light: the lower part is drawn on the dark ones, like a gauge"""
    pipes = []
    for x, top, width in pipe_places():
        image = pygame.Surface((WIDTH, PIPES_BOTTOM + 1))
        colors = (255, 170, 60), (255, 250, 214), (255, 120, 50)
        _draw_pipe(image, x, top, width, colors)
        rect = (x - width / 2, top, width, PIPES_BOTTOM - top)
        pipes.append(image.subsurface(rect).copy())
    return pipes


def _draw_organ(image: pygame.Surface) -> None:
    case = pygame.Rect(0, 0, 440, 70)
    case.midtop = 360, PIPES_BOTTOM - 8
    back = [(146, PIPES_BOTTOM), (146, 214), (190, 168), (246, 196), (300, 148)]
    back += [(360, 122), (420, 148), (474, 196), (530, 168), (574, 214)]
    back.append((574, PIPES_BOTTOM))
    pygame.draw.polygon(image, (70, 32, 40), smooth_loop(back)[:])
    for x, top, width in pipe_places():
        _draw_pipe(image, x, top, width, ((112, 70, 44), (226, 168, 92), (74, 40, 40)))
    pygame.draw.rect(image, (110, 56, 46), case, border_radius=8)
    pygame.draw.rect(image, GOLD, (case.x, case.y, case.width, 6), border_radius=3)
    for index in range(9):
        panel = pygame.Rect(case.x + 12 + 47 * index, case.y + 16, 38, 40)
        pygame.draw.rect(image, (138, 74, 54), panel, border_radius=6)
        pygame.draw.rect(image, (84, 40, 42), panel, 2, border_radius=6)


def _draw_risers(image: pygame.Surface) -> None:
    """Steps in half circles around the conductor: the furthest one is the highest"""
    # Half width, half height, height of the step behind it, color
    steps = (
        (660, 606, 0, (150, 84, 60)),
        (470, 392, 40, (184, 108, 68)),
        (268, 222, 30, (216, 142, 88)),
    )
    for half, height, face, color in steps:
        layers = [(0, color)]
        if face:
            dark = mix(color, (64, 26, 42), 0.72)
            layers = [(-face - 5, PALE_GOLD), (-face, dark), (-5, (60, 26, 38))]
            layers.append((0, color))
        for shift, tint in layers:
            rect = pygame.Rect(0, 0, 2 * half, 2 * height)
            rect.center = 360, 1040 + shift
            pygame.draw.ellipse(image, tint, rect)
        for step in range(-16, 17):  # Boards
            direction = Vector(0, -1).rotate(6.5 * step)
            outer = Vector(direction.x * half * 0.985, direction.y * height * 0.985)
            dark = mix(color, (90, 40, 40), 0.22)
            pygame.draw.line(
                image, dark, (360, 1040) + outer * 0.3, (360, 1040) + outer, 2
            )
    for size in range(40):  # Light around the conductor
        rect = pygame.Rect(0, 0, 430 - 9 * size, 350 - 7.5 * size)
        rect.center = 360, 1000
        light = pygame.Surface(rect.size)
        pygame.draw.ellipse(light, (2, 2, 1), light.get_rect())
        image.blit(light, rect, special_flags=pygame.BLEND_RGB_ADD)


def _draw_podium(image: pygame.Surface) -> None:
    for shift, half, color in (
        (26, 124, (66, 22, 38)),
        (18, 120, DARK_RED),
        (4, 120, GOLD),
        (0, 116, RED),
        (-3, 100, mix(RED, WHITE, 0.12)),
    ):
        rect = pygame.Rect(0, 0, 2 * half, 0.56 * half)
        rect.center = 360, 1052 + shift
        pygame.draw.ellipse(image, color, rect)


def _draw_curtain(image: pygame.Surface, side: int) -> None:
    """Folds of red velvet, tied with a golden rope"""
    for x in range(0, 74):
        for y in range(0, 1240, 4):
            tied = math.exp(-(((y - 690) / 120) ** 2))
            width = (74 - 34 * tied) * (1 - 0.1 * math.sin(y / 300))
            if x > width:
                continue
            fold = 0.5 + 0.5 * math.sin(2 * math.pi * x / width * 2.6 + 0.6)
            color = mix(DARK_RED, (214, 52, 66), fold**1.3)
            color = mix(color, (60, 8, 30), 0.35 * (y / 1240))
            place = x if side == LEFT else WIDTH - 1 - x
            pygame.draw.rect(image, color, (place, y, 1, 4))
    x = 18 if side == LEFT else WIDTH - 18
    pygame.draw.ellipse(image, BRONZE, (x - 26, 678, 52, 24))
    pygame.draw.ellipse(image, GOLD, (x - 24, 676, 48, 18))
    pygame.draw.line(image, GOLD, (x, 690), (x, 744), 6)
    pygame.draw.ellipse(image, PALE_GOLD, (x - 8, 736, 16, 26))


def create_valance() -> pygame.Surface:
    """Top of the curtains, in front of the ropes of the signs"""
    image = pygame.Surface((WIDTH, 130), pygame.SRCALPHA)
    count = 5
    width = WIDTH / count
    for index in range(count):
        middle = (index + 0.5) * width
        for ring in range(26):
            ratio = ring / 25
            fold = 0.5 + 0.5 * math.cos(ring * 1.25)
            color = mix(DARK_RED, (214, 52, 66), fold)
            rect = pygame.Rect(0, 0, width * (1.06 - 0.8 * ratio), 210 - 190 * ratio)
            rect.center = middle, 0
            if ring == 0:
                pygame.draw.ellipse(image, BRONZE, rect.inflate(6, 20))
                pygame.draw.ellipse(image, GOLD, rect.inflate(4, 12))
            pygame.draw.ellipse(image, color, rect)
    for index in range(count + 1):
        x = index * width
        pygame.draw.circle(image, BRONZE, (x, 22), 21)
        pygame.draw.circle(image, GOLD, (x, 20), 18)
        pygame.draw.circle(image, PALE_GOLD, (x - 4, 15), 7)
        pygame.draw.line(image, GOLD, (x, 38), (x, 92), 7)
        pygame.draw.ellipse(image, PALE_GOLD, (x - 9, 84, 18, 30))
    pygame.draw.rect(image, BRONZE, (0, 0, WIDTH, 14))
    pygame.draw.rect(image, GOLD, (0, 0, WIDTH, 9))
    return image


def create_hall() -> pygame.Surface:
    """Everything which does not move, fully lit"""
    image = vertical_gradient(WIDTH, HEIGHT, [(90, 40, 46), (160, 92, 62)])
    _draw_wall(image)
    _draw_organ(image)
    _draw_risers(image)
    _draw_podium(image)
    for side in (LEFT, RIGHT):
        _draw_curtain(image, side)
    return image


def create_night(hall: pygame.Surface, ratio: float) -> pygame.Surface:
    """Same hall in the light of the moon. ratio: 0 to 1"""
    night = pygame.transform.grayscale(hall)
    night.fill((104, 128, 226), special_flags=pygame.BLEND_RGB_MULT)
    night.fill((0, 4, 34), special_flags=pygame.BLEND_RGB_ADD)
    warm = hall.copy()
    warm.fill((120, 92, 120), special_flags=pygame.BLEND_RGB_MULT)
    warm.set_alpha(50)
    night.blit(warm, (0, 0))
    night.set_alpha(round(255 * ratio))
    image = hall.copy()
    image.blit(night, (0, 0))
    return image


def create_audience(arms_up: bool) -> pygame.Surface:
    """Two rows seen from behind, in the dark, on the edge of the light"""
    image = pygame.Surface((WIDTH, 236), pygame.SRCALPHA)
    rng = random.Random(11)
    for row, (y, size, color) in enumerate(
        ((96, 0.8, (92, 36, 62)), (160, 1.05, (52, 20, 48)))
    ):
        seats = pygame.Rect(-10, y + 52 * size, WIDTH + 20, 236)
        step = 92 * size
        x = -10 if row else 24
        while x < WIDTH + 40:
            kind = rng.choice(("long", "pointy", "round", "big", "none", "pointy"))
            shade = mix(color, rng.choice(((150, 60, 70), (70, 50, 110))), 0.25)
            _draw_listener(image, x, y, size, kind, shade, arms_up, rng)
            x += step * rng.uniform(0.95, 1.1)
        pygame.draw.rect(image, mix(color, (190, 40, 60), 0.35), seats)
        pygame.draw.rect(
            image, mix(color, (255, 150, 110), 0.5), (*seats.topleft, seats.width, 5)
        )
    return image


def _draw_listener(image, x, y, size, kind, color, arms_up, rng) -> None:
    edge = mix(color, (255, 196, 130), 0.55)
    raised = arms_up and rng.random() < 0.6
    for grow, tint in ((3, edge), (0, color)):
        if raised:
            for side in (-1, 1):
                hand = x + side * 42 * size, y - 74 * size
                start = x + side * 36 * size, y + 50 * size
                pygame.draw.line(
                    image, tint, start, hand, round((14 + 2 * grow) * size)
                )
                pygame.draw.circle(image, tint, hand, (10 + grow) * size)
        for side in (-1, 1):
            if kind == "long":
                rect = pygame.Rect(0, 0, (17 + 2 * grow) * size, (64 + grow) * size)
                rect.center = x + side * 15 * size, y - 50 * size
                pygame.draw.ellipse(image, tint, rect)
            elif kind == "pointy":
                points = [(6, -26), (32, -54 - grow), (38 + grow, -8)]
                points = [(x + side * a * size, y + b * size) for a, b in points]
                pygame.draw.polygon(image, tint, points)
            elif kind in ("round", "big"):
                radius = 13 if kind == "round" else 19
                center = x + side * 30 * size, y - 27 * size
                pygame.draw.circle(image, tint, center, (radius + grow) * size)
        pygame.draw.circle(image, tint, (x, y), (39 + grow) * size)


# ------------------------------------------------------------------ the lights


def create_spot(side: int, height: int, half: int) -> pygame.Surface:
    """Cone of a projector hanging above the opposite side, to be added"""
    image = pygame.Surface((420, height))
    sign = 1 if side == LEFT else -1
    top, foot = Vector(210 + sign * 130, 0), Vector(210, height - 58)
    for step in range(10):
        width = half * (1 - 0.075 * step)
        tint = mix((0, 0, 0), (120, 96, 54), 0.05 * (step + 1))
        ends = [foot + (width, 0), foot - (width, 0)]
        pygame.draw.polygon(image, tint, [top - (5, 0), top + (5, 0), *ends])
        rect = pygame.Rect(0, 0, 2 * width, 2 * width * 0.36)
        rect.center = foot
        pygame.draw.ellipse(image, mix(tint, (120, 96, 54), 0.12), rect)
    return image


def create_call() -> List[pygame.Surface]:
    """Put your hand here: left, right"""
    images = []
    for side in (LEFT, RIGHT):
        canvas = Canvas(130, 130, INK, 4)
        canvas.ellipse(0, 0, 112, 112, WHITE)
        canvas.ellipse(0, 0, 96, 96, (255, 176, 50), outlined=False)
        canvas.ellipse(0, -8, 78, 66, (255, 200, 92), outlined=False)
        draw_hand(canvas, side, 0.95, WHITE)
        images.append(canvas.get())
    return images


def create_sign(kind: str, frame: int) -> pygame.Surface:
    """Hung on ropes: how to play now. The figure shows the size of the gestures"""
    side = SIGN_SIZE * SMOOTHING
    canvas = Canvas(SIGN_SIZE, SIGN_SIZE, INK, 4)
    phase = 2 * math.pi * frame / NUM_FIGURES
    swing = math.sin(phase)
    if kind == MOON:
        canvas.ellipse(0, 0, 190, 190, (250, 240, 200))
        canvas.ellipse(13, -7, 160, 160, (54, 74, 150), outlined=False)
        canvas.ellipse(15, -7, 146, 146, (66, 92, 176), outlined=False)
        angles, color = (34 + 11 * swing, 34 - 11 * swing), (226, 236, 255)
    elif kind == SUN:
        canvas.ellipse(0, 0, 190, 190, (255, 170, 50))
        canvas.ellipse(0, 0, 170, 170, (255, 206, 84), outlined=False)
        canvas.ellipse(0, -6, 146, 140, (255, 224, 120), outlined=False)
        angles, color = (100 + 62 * swing, 100 + 62 * swing), (168, 52, 58)
    else:
        points = [
            Vector(0, -(102 if step % 2 == 0 else 74)).rotate(18 * step)
            for step in range(20)
        ]
        canvas.polygon(points, (255, 200, 70))
        canvas.ellipse(0, 0, 138, 138, (190, 44, 72), outlined=False)
        angles = (150 + 18 * swing,) * 2
        color = (255, 246, 220)
    arms = [
        [Vector(0, 1).rotate(-sign * angle)] * 2 for sign, angle in zip((-1, 1), angles)
    ]
    center = side / 2 + (6 if kind == MOON else 0), side / 2 - 2
    draw_figure(canvas.image, center, 0.46 * SMOOTHING, arms, color)
    return canvas.get()


def create_light(kind: str, lit: bool) -> pygame.Surface:
    """Around the signs: stars of the moon, rays of the sun"""
    canvas = Canvas(60, 60, INK, 3)
    bright = (255, 240, 150) if kind == MOON else (255, 190, 50)
    color = bright if lit else mix((66, 60, 104), bright, 0.12)
    if lit:
        canvas.ellipse(0, 0, 58, 58, (*bright, 60), outlined=False)
    count, inner = (10, 0.45) if kind == MOON else (8, 0.6)
    points = [
        Vector(0, -21 * (inner if step % 2 else 1)).rotate(360 / count * step)
        for step in range(count)
    ]
    canvas.polygon(points, color)
    if lit:
        canvas.ellipse(-2, -3, 9, 9, WHITE, outlined=False)
    return canvas.get()


def create_rose() -> pygame.Surface:
    canvas = Canvas(64, 84, INK, 3)
    canvas.line((0, 0), (4, 38), (40, 110, 70), 6)
    canvas.ellipse(13, 18, 20, 10, (80, 170, 90), 30)
    canvas.ellipse(0, -16, 36, 34, (230, 40, 76))
    canvas.ellipse(-3, -20, 24, 20, (255, 96, 120), 20, outlined=False)
    canvas.ellipse(-3, -21, 11, 9, (200, 24, 66), 20, outlined=False)
    return canvas.get()


# --------------------------------------------------------------- the musicians


def _draw_head(canvas: Canvas, name: str, mood: str, tilt: float = 0.0) -> None:
    """mood: awake, laugh, asleep"""
    fur, face, ears = LOOKS[name]
    dark = (74, 66, 84)
    inside = {"fox": (110, 66, 80), "panda": dark}.get(name, (255, 190, 200))
    draw_ears(canvas, ears, dark if name == "panda" else fur, inside)
    eyes_y, gap = -40, 26
    if name == "frog":
        eyes_y, gap = -84, 30
        for side in (-1, 1):
            canvas.ellipse(side * 30, -82, 48, 48, fur)
    canvas.ellipse(0, -36, 126, 102, fur)
    if name == "frog":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -82, 40, 40, mix(fur, WHITE, 0.5), 0, False)
    elif name in ("owl", "fox"):
        for side in (-1, 1):
            y = -40 if name == "owl" else -24
            canvas.ellipse(side * 28, y, 54, 50, face, outlined=False)
    elif name == "hedgehog":
        canvas.ellipse(0, -34, 100, 74, face, outlined=False)
    elif name == "panda":
        for side in (-1, 1):
            canvas.ellipse(side * 27, -38, 40, 44, (200, 196, 214), side * 25, False)
    if name not in ("frog", "owl", "fox"):
        canvas.ellipse(0, -20, 64, 42, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 43, -20, 20, 13, CHEEK, outlined=False)
    draw_eyes(canvas, 0, eyes_y, gap, mood, 1.25)
    if name == "owl":
        canvas.polygon([(-10, -32), (10, -32), (0, -14)], (255, 176, 70))
        return
    if name == "koala":
        canvas.ellipse(0, -30, 24, 30, dark, outlined=False)
    elif name != "frog":
        canvas.ellipse(0, -28, 17, 12, dark, outlined=False)
    smile = "calm" if mood == "asleep" else "happy"
    draw_smile(canvas, 0, -15 if name == "koala" else -19, smile, 1.0)


def _draw_jacket(canvas: Canvas) -> None:
    """Black tie event"""
    canvas.ellipse(0, 58, 104, 104, JACKET)
    canvas.polygon([(-22, 12), (22, 12), (0, 74)], WHITE, outlined=False)
    for side in (-1, 1):
        lapel = [(side * 24, 10), (side * 34, 30), (side * 3, 80)]
        canvas.polygon(lapel, JACKET_LIGHT, outlined=False)
        canvas.polygon([(0, 22), (side * 17, 13), (side * 17, 31)], (226, 50, 76))
    canvas.ellipse(0, 22, 9, 9, (255, 110, 130), outlined=False)


def _draw_sleeve(canvas: Canvas, shoulder, hand, fur) -> None:
    start, end = Vector(shoulder), Vector(hand)
    for color, width in ((INK, 30), (JACKET, 22)):
        canvas.line(start, end, color, width)
        for point in (start, end):
            canvas.ellipse(*point, width, width, color, outlined=False)
    cuff = end + (start - end).normalize() * 6
    canvas.ellipse(*cuff, 24, 24, WHITE, outlined=False)
    canvas.ellipse(*end, 22, 22, fur)


def _tube(canvas: Canvas, points, color, width: float) -> None:
    """Shiny, with an outline"""
    for tint, size in ((INK, width + 8), (color, width)):
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, tint, size)
        for point in points:
            canvas.ellipse(*point, size, size, tint, outlined=False)
    for start, end in zip(points, points[1:]):
        light = Vector(-width * 0.2, -width * 0.2)
        canvas.line(light + start, light + end, mix(color, WHITE, 0.6), width * 0.25)


def _ring(canvas: Canvas, x, y, radius, color, width) -> None:
    points = [Vector(0, radius).rotate(20 * k) + (x, y) for k in range(19)]
    _tube(canvas, points, color, width)


def _draw_violin(canvas: Canvas, fur, bow: float) -> None:
    wood = (206, 110, 54)
    neck = Vector(-96, 4)
    canvas.line((-26, 30), neck, INK, 15)
    canvas.line((-26, 30), neck, (92, 50, 48), 8)
    for x, y, size in ((-44, 22, 34), (-20, 33, 44)):
        canvas.ellipse(x, y, size, size * 0.86, wood, 24)
    canvas.ellipse(-31, 28, 38, 28, wood, 24, outlined=False)
    canvas.ellipse(-26, 26, 30, 14, mix(wood, WHITE, 0.3), 24, outlined=False)
    canvas.line((-12, 37), (-60, 16), (70, 40, 46), 3)
    _draw_sleeve(canvas, (-40, 44), (-82, 16), fur)
    middle = Vector(-34, 24) + Vector(6, -16) * (bow / 2)
    way = Vector(0.5, 0.86)
    tip, frog = middle - way * (52 - 24 * bow), middle + way * (48 + 24 * bow)
    canvas.line(tip, frog, INK, 7)
    canvas.line(tip, frog, (255, 240, 214), 3)
    _draw_sleeve(canvas, (42, 42), frog, fur)


def _draw_cello(canvas: Canvas, fur, bow: float) -> None:
    wood = (190, 92, 46)
    canvas.line((26, 60), (40, -62), INK, 17)
    canvas.line((26, 60), (40, -62), (92, 50, 48), 9)
    for x, y, width, height in ((27, 52, 62, 54), (20, 98, 82, 70)):
        canvas.ellipse(x, y, width, height, wood, -6)
    canvas.ellipse(24, 76, 48, 52, wood, outlined=False)
    canvas.ellipse(14, 70, 24, 66, mix(wood, WHITE, 0.25), -6, outlined=False)
    for side in (-1, 1):
        canvas.line((23 + side * 17, 70), (21 + side * 18, 92), INK, 4)
    canvas.line((20, 112), (31, 30), (70, 40, 46), 4)
    _draw_sleeve(canvas, (44, 40), (40, 2), fur)
    shift = 22 * bow
    canvas.line((-62 + shift, 84), (62 + shift, 78), INK, 8)
    canvas.line((-62 + shift, 84), (62 + shift, 78), (255, 240, 214), 3)
    _draw_sleeve(canvas, (-42, 46), (-58 + shift, 84), fur)


def _draw_flute(canvas: Canvas, fur, move: float) -> None:
    lift = 3 * move
    _tube(canvas, [(-22, -6 + lift), (102, 10 - lift)], (214, 222, 240), 9)
    _draw_sleeve(canvas, (-40, 46), (26, 14 + lift), fur)
    _draw_sleeve(canvas, (42, 44), (78, 16 - lift), fur)


def _draw_reed(canvas: Canvas, fur, move: float, tall: bool) -> None:
    """Clarinet or bassoon"""
    if tall:
        color, points = (176, 62, 50), [(38 + 4 * move, -78), (-14, 106)]
        canvas.line((0, -8), (16, 4), (230, 200, 120), 5)
    else:
        color, points = (64, 58, 86), [(0, -8), (20 + 9 * move, 82)]
    _tube(canvas, points, color, 15 if tall else 11)
    start, end = Vector(points[0]), Vector(points[1])
    for ratio in (0.3, 0.45, 0.6, 0.75):
        canvas.ellipse(*(start + (end - start) * ratio), 9, 9, PALE_GOLD, 0, False)
    bell = end + (end - start).normalize() * 2
    if not tall:
        canvas.ellipse(*bell, 32, 18, color, -12 - 5 * move)
    first, second = (0.62, 0.84) if tall else (0.42, 0.68)
    _draw_sleeve(canvas, (-42, 46), start + (end - start) * second, fur)
    _draw_sleeve(canvas, (42, 44), start + (end - start) * first, fur)


def _draw_trumpet(canvas: Canvas, fur, move: float) -> None:
    lift = -14 - 9 * move
    _tube(canvas, [(0, -8), (-74, lift + 12)], GOLD, 9)
    _ring(canvas, -34, 10 + lift / 2, 13, GOLD, 6)
    bell = [(-66, lift + 4), (-104, lift - 14), (-110, lift + 36), (-68, lift + 20)]
    canvas.polygon(bell, GOLD)
    canvas.ellipse(-107, lift + 11, 20, 54, PALE_GOLD, 6)
    canvas.ellipse(-107, lift + 11, 10, 36, BRONZE, 6, outlined=False)
    _draw_sleeve(canvas, (-40, 44), (-52, 24 + lift / 2), fur)
    _draw_sleeve(canvas, (42, 44), (-18, 20 + lift / 3), fur)


def _draw_horn(canvas: Canvas, fur, move: float) -> None:
    y = 48 - 4 * move
    _tube(canvas, [(0, -8), (-16, 14), (-26, y - 8)], GOLD, 7)
    _ring(canvas, -8, y + 8, 30, GOLD, 9)
    _ring(canvas, -8, y + 8, 16, GOLD, 5)
    canvas.ellipse(38, y + 34, 68, 62, GOLD)
    canvas.ellipse(40, y + 36, 52, 46, PALE_GOLD, outlined=False)
    canvas.ellipse(42, y + 38, 28, 24, BRONZE, outlined=False)
    _draw_sleeve(canvas, (-44, 46), (-34, y + 4), fur)
    _draw_sleeve(canvas, (46, 42), (30, y + 10), fur)


def _draw_tuba(canvas: Canvas, fur, move: float) -> None:
    grow = 5 * move
    canvas.polygon([(34, 70), (74, 74), (98, -66), (34, -74)], GOLD)
    canvas.ellipse(68, -72 - grow / 2, 104 + grow, 40, PALE_GOLD, 5)
    canvas.ellipse(68, -72 - grow / 2, 72 + grow, 22, BRONZE, 5, outlined=False)
    canvas.line((52, -40), (48, 60), PALE_GOLD, 8)
    _ring(canvas, 14, 68, 36, GOLD, 15)
    _tube(canvas, [(0, -6), (-20, 20), (-18, 50)], GOLD, 7)
    _draw_sleeve(canvas, (-44, 46), (-12, 66), fur)
    _draw_sleeve(canvas, (46, 44), (46, 54), fur)


def _draw_cymbals(canvas: Canvas, fur, move: float) -> None:
    gap = 14 + 34 * (0.5 - 0.5 * move)
    for side in (-1, 1):
        canvas.ellipse(side * gap, 30 - 6 * side * move, 26, 92, GOLD, side * 10)
        canvas.ellipse(side * (gap + 3), 30, 11, 66, PALE_GOLD, side * 10, False)
        _draw_sleeve(canvas, (side * 46, 48), (side * (gap + 20), 34), fur)


def _draw_drum(canvas: Canvas, fur, move: float, large: bool) -> None:
    """Snare drum or timpani, with two sticks"""
    if large:
        canvas.ellipse(0, 92, 168, 96, (226, 134, 70))
        canvas.ellipse(-24, 104, 84, 50, mix((226, 134, 70), WHITE, 0.25), 0, False)
        canvas.ellipse(0, 70, 176, 44, GOLD)
        canvas.ellipse(0, 68, 156, 32, (255, 246, 230), outlined=False)
    else:
        canvas.box(0, 88, 116, 50, (214, 48, 74), 10)
        for x in range(-48, 49, 24):
            canvas.line((x - 8, 70), (x + 4, 108), PALE_GOLD, 3)
        canvas.ellipse(0, 64, 124, 32, GOLD)
        canvas.ellipse(0, 62, 106, 22, (255, 246, 230), outlined=False)
    for side in (-1, 1):
        up = max(0.0, side * move)
        hand = Vector(side * (66 if large else 56), 40 - 26 * up)
        tip = Vector(side * 24, 60 - 50 * up)
        canvas.line(hand, tip, INK, 9)
        canvas.line(hand, tip, (236, 190, 130), 4)
        size = 20 if large else 10
        canvas.ellipse(*tip, size, size, WHITE)
        _draw_sleeve(canvas, (side * 44, 44), hand, fur)


def _draw_harp(canvas: Canvas, fur, move: float) -> None:
    _draw_sleeve(canvas, (-40, 46), (22 - 8 * move, 44), fur)
    base, top, far = Vector(34, 112), Vector(22, -62), Vector(104, -84)
    for index in range(8):
        ratio = (index + 1) / 9
        start = top + (far - top) * ratio + (0, 14 * math.sin(math.pi * ratio))
        end = base + (top - base) * (0.85 - 0.8 * ratio) + (6, 0)
        canvas.line(start, end, (255, 250, 230), 2)
    _tube(canvas, [far, base + (40, 0)], GOLD, 11)
    _tube(canvas, [top, base], GOLD, 14)
    curve = [top, (44, -50), (68, -58), (88, -84), far]
    _tube(canvas, curve, GOLD, 12)
    canvas.ellipse(*far, 26, 26, PALE_GOLD)
    canvas.box(54, 114, 74, 16, BRONZE, 7)
    _draw_sleeve(canvas, (42, 42), (62 + 8 * move, 26), fur)


INSTRUMENTS = {
    "violin": _draw_violin,
    "cello": _draw_cello,
    "flute": _draw_flute,
    "clarinet": lambda canvas, fur, move: _draw_reed(canvas, fur, move, False),
    "bassoon": lambda canvas, fur, move: _draw_reed(canvas, fur, move, True),
    "trumpet": _draw_trumpet,
    "horn": _draw_horn,
    "tuba": _draw_tuba,
    "cymbals": _draw_cymbals,
    "snare": lambda canvas, fur, move: _draw_drum(canvas, fur, move, False),
    "timpani": lambda canvas, fur, move: _draw_drum(canvas, fur, move, True),
    "harp": _draw_harp,
}


def create_musician(
    name: str, instrument: str, move: float, mood: str
) -> pygame.Surface:
    """Seated, facing the conductor. move: -1 to 1"""
    fur = LOOKS[name][0]
    canvas = Canvas(*MUSICIAN_SIZE, INK, 4, offset=(0, 20))
    canvas.box(0, 88, 96, 30, (150, 40, 56), 12)  # Chair
    if name == "hedgehog":
        for step in range(-7, 8):
            direction = Vector(0, -1).rotate(17 * step)
            points = [
                direction.rotate(shift) * radius + (0, -32)
                for shift, radius in ((-9, 58), (0, 84), (9, 58))
            ]
            canvas.polygon(points, (150, 104, 104))
    _draw_jacket(canvas)
    _draw_head(canvas, name, mood)
    INSTRUMENTS[instrument](canvas, fur, move)
    return canvas.get()


def create_conductor(front: bool = False) -> pygame.Surface:
    """A white rabbit in a tailcoat, without the arms"""
    image = create_dancer("bunny", LAUGH if front else "back")
    canvas = Canvas(*SIZE, INK, 4, offset=(0, 14))
    if front:
        _draw_jacket(canvas)
    else:
        for side in (-1, 1):  # Tails of the coat
            tail = [(side * 2, 70), (side * 48, 70), (side * 40, 114), (side * 20, 124)]
            canvas.polygon(tail, JACKET)
        canvas.ellipse(0, 52, 104, 104, JACKET)
        canvas.ellipse(-12, 42, 54, 58, JACKET_LIGHT, outlined=False)
        canvas.line((0, 20), (0, 112), INK, 4)
        for side in (-1, 1):
            canvas.ellipse(side * 12, 76, 8, 8, GOLD, outlined=False)
        canvas.box(0, 8, 58, 12, WHITE, 6)
    image.blit(canvas.get(), (0, 0))
    # The head is in front of the collar
    head = create_dancer("bunny", LAUGH if front else "back")
    limit = SIZE[1] // 2 + 14 + 10
    image.blit(head, (0, 0), (0, 0, SIZE[0], limit))
    return image


def create_sleeve(length: float, baton: bool) -> pygame.Surface:
    """Hanging from the center of the image, to be rotated, like statue_sprites.create_arm"""
    size = round(2 * length) + 42 + (130 if baton else 0)
    canvas = Canvas(size, size, INK, 4)
    if baton:
        canvas.line((0, length - 12), (-16, length + 74), INK, 8)
        canvas.line((0, length - 12), (-16, length + 74), (255, 250, 236), 4)
    canvas.ellipse(0, length / 2 - 8, 32, length + 8, JACKET)
    canvas.ellipse(0, length - 22, 29, 14, WHITE)
    canvas.ellipse(0, length - 10, 25, 25, COLORS["bunny"][0])
    return canvas.get()


def create_desk() -> pygame.Surface:
    """The score, in front of the conductor"""
    canvas = Canvas(150, 220, INK, 4, offset=(0, -44))
    canvas.line((0, 20), (0, 146), INK, 13)
    canvas.line((0, 20), (0, 146), BRONZE, 6)
    canvas.polygon([(-66, 26), (-56, -34), (56, -34), (66, 26)], BRONZE)
    for side in (-1, 1):
        page = [(0, 18), (side * 58, 14), (side * 50, -42), (0, -36)]
        canvas.polygon(page, (255, 250, 234))
        for row in range(4):
            y = -28 + 11 * row
            canvas.line((side * 8, y), (side * 46, y - 1), (150, 130, 160), 2)
            canvas.ellipse(side * (14 + 9 * row), y - 2, 8, 6, INK, outlined=False)
    return canvas.get()


def sheet(names: Sequence[str] = ()) -> pygame.Surface:
    """All the musicians, to check the drawings"""
    image = pygame.Surface((1500, 920))
    image.fill((150, 100, 80))
    seats = [seat for section in SEATS for seat in section] + [HARPIST]
    for index, (name, instrument, *_) in enumerate(seats):
        row, column = divmod(index, 6)
        move = (-1) ** index
        picture = create_musician(name, instrument, move, "awake")
        image.blit(picture, (column * 250 - 13, row * 300 - 20))
    image.blit(create_conductor(), (250, 610))
    image.blit(create_conductor(True), (500, 610))
    return image


assert SHOULDER[0] == 40  # The sleeves are attached there

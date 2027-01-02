"""Images of the concert: stage, band, crowd, and the two lanes of the notes."""

import math
import random
from typing import List, Sequence, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.graphics.animation.butterfly_sprites import INK, WHITE, mix
from quatro.graphics.animation.statue_sprites import (
    COLORS,
    FACE,
    LAUGH,
    SIZE,
    create_dancer,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
LANE_COLORS = ((255, 110, 150), (90, 200, 255))  # Left, right
GOLD = (255, 220, 100)
# The highway, in perspective. A note is at its place when its scale is 1
VANISHING = Vector(360, 372)
HIT_Y = 960
LANE_X = 138  # Distance from the middle
LANE_WIDTH = 218
STAGE_Y = 500  # Front of the stage
FAR, NEAR = 0.222, 1.55  # Scales of both ends of the highway
SPOT_COLORS = ((255, 90, 150), (90, 190, 255), (255, 200, 80), (170, 110, 255))
# Name, x, y of the feet, size
BAND = (
    ("bear", 360, 400, 0.72),
    ("fox", 176, 462, 0.74),
    ("bunny", 548, 462, 0.74),
    ("frog", 262, 480, 0.66),
)
CROWD_ROWS = ((590, 0.4), (668, 0.52), (770, 0.68), (896, 0.86), (1040, 1.04))


def road_x(offset: float, scale: float) -> float:
    return VANISHING.x + offset * scale


def road_y(scale: float) -> float:
    return VANISHING.y + (HIT_Y - VANISHING.y) * scale


def lane_offset(side: int) -> float:
    return LANE_X if side == RIGHT else -LANE_X


# ------------------------------------------------------------------- background


def create_background() -> pygame.Surface:
    """Night sky, stage, and highway"""
    image = vertical_gradient(
        WIDTH, HEIGHT, [(18, 14, 62), (64, 32, 120), (120, 44, 130), (40, 22, 78)]
    )
    rng = random.Random(5)
    for _ in range(90):
        x, y = rng.uniform(0, WIDTH), rng.uniform(0, 150)
        light = rng.randint(130, 255)
        pygame.draw.circle(image, (light, light, 255), (x, y), rng.choice((1, 1, 2)))
    _draw_stage(image)
    image.fill((34, 20, 66), (0, STAGE_Y + 34, WIDTH, HEIGHT))
    _draw_highway(image)
    return image


def _draw_stage(image: pygame.Surface) -> None:
    """Round shell, like a sun made of light strips"""
    center = Vector(360, 436)
    rings = ((392, (44, 30, 96)), (366, (72, 44, 136)), (312, (96, 52, 158)))
    rings += ((256, (126, 60, 176)), (200, (160, 70, 186)), (142, (204, 92, 184)))
    for radius, color in rings:
        rect = pygame.Rect(0, 0, 2 * radius, 1.9 * radius)
        rect.center = center
        pygame.draw.ellipse(image, color, rect)
    for step in range(-6, 7):  # Rays
        direction = Vector(0, -1).rotate(14 * step)
        start, end = center + direction * 120, center + direction * 352
        pygame.draw.line(image, (150, 84, 196), start, end, 4)
    floor = [(0, 470), (70, 418), (650, 418), (WIDTH, 470), (WIDTH, 502), (0, 502)]
    pygame.draw.polygon(image, (92, 58, 120), floor)
    for step in range(-7, 8):  # Boards
        start, end = (360 + 42 * step, 420), (360 + 62 * step, 500)
        pygame.draw.line(image, (78, 48, 108), start, end, 2)
    platform = pygame.Rect(238, 388, 244, 30)
    pygame.draw.rect(image, (60, 36, 92), platform, border_radius=8)
    pygame.draw.rect(image, GOLD, platform.move(0, 22).inflate(0, -24))
    for x in (44, WIDTH - 44):  # Loudspeakers
        for y, size in ((430, 88), (352, 72)):
            box = pygame.Rect(0, 0, size, 78)
            box.center = x, y
            pygame.draw.rect(image, (30, 24, 52), box, border_radius=8)
            pygame.draw.rect(image, (84, 70, 120), box, 3, border_radius=8)
            pygame.draw.circle(image, (70, 60, 104), (x, y + 6), 27)
            pygame.draw.circle(image, (30, 24, 52), (x, y + 6), 20)
            pygame.draw.circle(image, (110, 96, 150), (x, y + 6), 8)
    pygame.draw.rect(image, (58, 34, 88), (0, STAGE_Y, WIDTH, 36))
    pygame.draw.rect(image, (255, 190, 90), (0, STAGE_Y - 2, WIDTH, 5))


def _draw_highway(image: pygame.Surface) -> None:
    half = LANE_X + LANE_WIDTH / 2
    bottom, top = road_y(NEAR), road_y(FAR)

    def strip(first: float, last: float, color):
        points = [(road_x(first, FAR), top), (road_x(last, FAR), top)]
        points += [(road_x(last, NEAR), bottom), (road_x(first, NEAR), bottom)]
        pygame.draw.polygon(image, color, points)

    strip(-half - 14, half + 14, (255, 236, 190))
    strip(-half - 6, half + 6, (26, 18, 54))
    for side in (LEFT, RIGHT):
        middle, color = lane_offset(side), LANE_COLORS[side]
        edge = LANE_WIDTH / 2 - 7
        strip(middle - edge, middle + edge, mix((34, 24, 70), color, 0.2))
        strip(middle - 62, middle + 62, mix((34, 24, 70), color, 0.27))
        strip(middle - 4, middle + 4, mix((34, 24, 70), color, 0.75))  # String


def create_lane_light(side: int) -> pygame.Surface:
    """Added to the lane of a raised arm. Same size as the lower part of the screen"""
    top = int(road_y(FAR))
    image = pygame.Surface((WIDTH // 2, HEIGHT - top))
    color = LANE_COLORS[side]
    middle, edge = lane_offset(side), LANE_WIDTH / 2 - 7
    shift = 0 if side == LEFT else WIDTH // 2
    steps = 60
    for step in range(steps):
        scales = [FAR + (1.0 - FAR) * (step + k) / steps for k in (0, 1)]
        ratio = (step + 1) / steps
        points = [
            (road_x(middle + sign * edge, scale) - shift, road_y(scale) - top)
            for scale, signs in zip(scales, ((-1, 1), (1, -1)))
            for sign in signs
        ]
        pygame.draw.polygon(image, mix((0, 0, 0), color, 0.5 * ratio**2), points)
    return image


def create_beam(color, angle: float) -> pygame.Surface:
    """Light of a projector hanging from the top of the image, to be added"""
    image = pygame.Surface((420, 470))
    top = Vector(210, 0)
    for step in range(9):
        half = 15 - 1.6 * step
        tint = mix((0, 0, 0), color, 0.045 * (step + 1))
        ends = [top + Vector(0, 470).rotate(angle + k * half) for k in (-1, 1)]
        pygame.draw.polygon(image, tint, [top - (4, 0), top + (4, 0), *ends[::-1]])
    fade = vertical_gradient(420, 470, [(255, 255, 255), (150, 150, 150), (0, 0, 0)])
    image.blit(fade, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return image


# ------------------------------------------------------------------ the notes


def _draw_hand(canvas: Canvas, side: int, scale: float, color) -> None:
    """Open hand, like in a mirror"""
    sign = 1 if side == LEFT else -1

    def place(x, y):
        return sign * x * scale, y * scale

    fingers = ((-17, -14, -21, -40), (-6, -18, -8, -49), (6, -18, 7, -48))
    fingers += ((17, -12, 21, -38), (20, 12, 40, -6))
    width = 11.5 * scale
    for x0, y0, x1, y1 in fingers:
        start, end = place(x0, y0), place(x1, y1)
        canvas.line(start, end, color, width)
        canvas.ellipse(*end, width, width, color, outlined=False)
        canvas.ellipse(*start, width, width, color, outlined=False)
    canvas.ellipse(0, 6 * scale, 48 * scale, 54 * scale, color, outlined=False)


def create_gem(side: int) -> pygame.Surface:
    """A note: shiny button with a hand"""
    color = LANE_COLORS[side]
    canvas = Canvas(190, 150, INK, 5)
    canvas.ellipse(0, 14, 168, 112, mix(color, INK, 0.45))
    canvas.ellipse(0, 0, 168, 112, WHITE)
    canvas.ellipse(0, 0, 146, 94, color, outlined=False)
    canvas.ellipse(0, -12, 118, 60, mix(color, WHITE, 0.28), outlined=False)
    _draw_hand(canvas, side, 0.86, WHITE)
    return canvas.get()


def create_target(side: int, pressed: bool) -> pygame.Surface:
    """Where the note is caught"""
    color = LANE_COLORS[side]
    canvas = Canvas(250, 190, INK, 5)
    if pressed:
        for size, alpha in ((1.0, 50), (0.9, 80)):
            canvas.ellipse(0, 0, 248 * size, 186 * size, (*color, alpha), 0, False)
    canvas.ellipse(0, 0, 204, 138, WHITE if pressed else mix(color, WHITE, 0.25))
    canvas.ellipse(0, 0, 180, 118, color if pressed else (40, 28, 80), outlined=False)
    tint = WHITE if pressed else mix(color, (40, 28, 80), 0.35)
    _draw_hand(canvas, side, 1.0, tint)
    return canvas.get()


def create_star(color, size: int) -> pygame.Surface:
    canvas = Canvas(size, size, INK, 3)
    points = [
        Vector(0, -(0.42 if step % 2 == 0 else 0.19) * size).rotate(36 * step)
        for step in range(10)
    ]
    canvas.polygon(points, color)
    return canvas.get()


# -------------------------------------------------------------------- the band


def _add_guitar(canvas: Canvas, color, x: float, strum: bool, bass: bool) -> None:
    neck_end = (-92, 2) if bass else (-84, -6)
    canvas.line((x + 10, 66), neck_end, INK, 17)
    canvas.line((x + 10, 66), neck_end, (190, 126, 80), 9)
    canvas.box(*neck_end, 24, 20, mix(color, INK, 0.3), 5)
    if bass:
        canvas.ellipse(x + 20, 74, 84, 56, color, -12)
        canvas.ellipse(x + 20, 74, 44, 26, mix(color, WHITE, 0.5), -12, False)
    else:
        canvas.ellipse(x + 30, 76, 62, 58, color)
        canvas.ellipse(x, 68, 50, 46, color)
        canvas.ellipse(x + 24, 73, 52, 42, color, outlined=False)
        points = [(x + 48, 50), (x + 72, 32), (x + 62, 62)]
        canvas.polygon(points, color)
        canvas.ellipse(x + 20, 72, 24, 24, WHITE, outlined=False)
    fur = (255, 255, 255)
    canvas.ellipse(x + 22, 62 if strum else 84, 24, 22, fur)


def create_musician(name: str, frame: int) -> pygame.Surface:
    """Two frames. The instruments are in front of the animals"""
    look = LAUGH if frame else FACE
    fur, face, _ = COLORS[name]
    if name == "bear":  # Drums
        arms = (150, 52) if frame else (52, 150)
        canvas = Canvas(360, 320, INK, 4, offset=(0, 14))
        for side in (-1, 1):  # Cymbals
            canvas.line((side * 116, 120), (side * 116, -14), (190, 190, 210), 6)
            lift = 5 if (side > 0) == bool(frame) else 0
            canvas.ellipse(side * 116, -18 + lift, 84, 16, GOLD, side * 2 * lift)
        body = create_dancer(name, look, arms)
        image = canvas.get()
        image.blit(body, body.get_rect(center=(180, 150)))
        front = Canvas(360, 320, INK, 4, offset=(0, 14))
        for side in (-1, 1):
            front.box(side * 84, 74, 72, 46, (255, 96, 120), 8)
            front.ellipse(side * 84, 52, 78, 24, WHITE)
        front.ellipse(0, 92, 118, 112, (255, 96, 120))
        front.ellipse(0, 92, 94, 88, WHITE, outlined=False)
        points = [
            Vector(0, -34 if step % 2 == 0 else -15).rotate(36 * step) + (0, 92)
            for step in range(10)
        ]
        front.polygon(points, GOLD, outlined=False)
        image.blit(front.get(), (0, 0))
        return image
    if name == "bunny":  # Keyboard
        arms = (70, 30) if frame else (30, 70)
        image = create_dancer(name, look, arms)
        canvas = Canvas(*SIZE, INK, 4, offset=(0, 14))
        for side in (-1, 1):
            canvas.line((side * 60, 74), (-side * 44, 126), INK, 9)
        canvas.box(0, 62, 196, 30, (90, 200, 250), 8)
        canvas.box(0, 56, 180, 15, WHITE, 3, outlined=False)
        for x in range(-80, 81, 16):
            canvas.line((x, 49), (x, 57), INK, 6)
        for side in (-1, 1):
            lift = 8 if (side > 0) == bool(frame) else 0
            canvas.ellipse(side * 44, 52 - lift, 30, 24, fur)
        image.blit(canvas.get(), (0, 0))
        return image
    image = create_dancer(name, look, (70, 30))
    canvas = Canvas(*SIZE, INK, 4, offset=(0, 14))
    color = (255, 90, 110) if name == "fox" else (255, 214, 80)
    _add_guitar(canvas, color, 0, bool(frame), name == "frog")
    image.blit(canvas.get(), (0, 0))
    return image


def silhouette(image: pygame.Surface, color=(50, 30, 88)) -> pygame.Surface:
    """Waiting in the dark"""
    dark = image.copy()
    dark.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    dark.fill((*color, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return dark


# ------------------------------------------------------------------- the crowd


def crowd_top(row: int) -> float:
    """Top of the picture of a row, on the screen"""
    y, size = CROWD_ROWS[row]
    return y - 180 * size


def create_crowd(row: int, arms_up: bool) -> pygame.Surface:
    """A row of animals seen from behind, in the dark, on both sides of the highway"""
    y, size = CROWD_ROWS[row]
    bottom, top = round(220 * size), crowd_top(row)
    last = row == len(CROWD_ROWS) - 1  # The others are hidden by the next row
    below = HEIGHT + 30 if last else CROWD_ROWS[row + 1][0] + 40 * size
    height = round(below - top)
    image = pygame.Surface((WIDTH, height), pygame.SRCALPHA)
    rng = random.Random(row + 10)
    half = LANE_X + LANE_WIDTH / 2 + 14
    color = mix((96, 58, 150), (52, 32, 98), row / 4)
    for side in (-1, 1):
        scale = (y - VANISHING.y) / (HIT_Y - VANISHING.y)
        x = 360 + side * (half * scale + 46 * size)
        while -60 * size < x < WIDTH + 60 * size:
            kind = rng.choice(("long", "pointy", "round", "pointy", "big", "none"))
            stick = rng.choice(LANE_COLORS + (GOLD, (150, 240, 140)))
            tint = rng.choice(((190, 90, 170), (90, 100, 200), (60, 40, 110)))
            shade = mix(color, tint, rng.uniform(0.05, 0.3))
            foot = bottom + rng.uniform(-14, 14) * size
            _draw_fan(image, x, foot, size, kind, shade, stick, arms_up, rng)
            x += side * 102 * size * rng.uniform(0.94, 1.15)
    edges = []  # Nobody stands on the highway
    for place, sign in ((0, -1), (0, 1), (height, 1), (height, -1)):
        scale = (top + place - VANISHING.y) / (HIT_Y - VANISHING.y)
        edges.append((road_x(sign * half, scale), place))
    pygame.draw.polygon(image, (0, 0, 0, 0), edges)
    return image


def _draw_fan(image, x, bottom, size, kind, color, stick, arms_up, rng) -> None:
    def circle(dx, dy, radius, tint):
        center = x + dx * size, bottom - dy * size
        pygame.draw.circle(image, tint, center, radius * size)

    edge = mix(color, (255, 190, 220), 0.45)  # Light of the stage
    head = 84
    for grow, tint in ((4, edge), (0, color)):
        lift = 0 if grow else -3
        for side in (-1, 1):
            if kind == "long":
                rect = pygame.Rect(0, 0, (20 + 2 * grow) * size, (70 + grow) * size)
                rect.center = x + side * 18 * size, bottom - (head + 56 + lift) * size
                pygame.draw.ellipse(image, tint, rect)
            elif kind == "pointy":
                points = [(8, 32), (36, 62 + grow), (42 + grow, 10)]
                points = [
                    (x + side * a * size, bottom - (head + b + lift) * size)
                    for a, b in points
                ]
                pygame.draw.polygon(image, tint, points)
            elif kind in ("round", "big"):
                radius = 15 if kind == "round" else 22
                circle(side * 33, head + 32 + lift, radius + grow, tint)
        circle(0, head + lift, 44 + grow, tint)
    for grow, tint in ((3, edge), (0, color)):
        rect = pygame.Rect(0, 0, (116 + 2 * grow) * size, 340 * size)
        rect.midtop = x, bottom - (48 + grow) * size
        radius = round(52 * size)
        pygame.draw.rect(image, tint, rect, border_radius=radius)
    raised = rng.random() < 0.75
    if raised and arms_up:
        side = rng.choice((-1, 1))
        shoulder = x + side * 36 * size, bottom - 34 * size
        hand = x + side * 58 * size, bottom - 126 * size
        pygame.draw.line(image, color, shoulder, hand, round(19 * size))
        circle(side * 58, 126, 11, color)
        tip = hand[0] + side * 8 * size, hand[1] - 46 * size
        pygame.draw.line(image, mix(stick, INK, 0.3), hand, tip, round(13 * size))
        pygame.draw.line(image, mix(stick, WHITE, 0.4), hand, tip, round(7 * size))


# ------------------------------------------------------------------- the lamps


def lamp_places(count: int) -> List[Tuple[float, float]]:
    """On the arch of the stage"""
    places = []
    for index in range(count):
        direction = Vector(0, -1).rotate(-80 + 160 * index / (count - 1))
        places.append((360 + 380 * direction.x, 436 + 361 * direction.y))
    return places


def create_lamp(color: Sequence[int], lit: bool) -> pygame.Surface:
    canvas = Canvas(64, 64, INK, 3)
    if lit:
        for size, alpha in ((62, 50), (50, 80)):
            canvas.ellipse(0, 0, size, size, (*color, alpha), outlined=False)
    canvas.ellipse(0, 0, 28, 28, color if lit else (74, 62, 110))
    light = mix(color, WHITE, 0.7) if lit else (104, 92, 140)
    canvas.ellipse(-2, -2, 14, 14, light, outlined=False)
    return canvas.get()


def firework(age: float) -> float:
    """Radius, from 0 to 1"""
    return 1 - math.exp(-3.2 * age)

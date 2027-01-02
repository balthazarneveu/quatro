"""Images of the disco of the seventies: wall, floor, star of the evening, pictures."""

import math
from typing import Dict, List, Sequence, Tuple

import pygame

from quatro.games.dance_world import (
    ARMS_UP,
    ARMS_WIDE,
    CROUCH,
    LEFT_ARM,
    MOVES,
    RIGHT_ARM,
    STEP_LEFT,
    STEP_RIGHT,
    WAVE,
)
from quatro.graphics.animation.butterfly_sprites import INK, WHITE, mix
from quatro.graphics.animation.statue_sprites import BACK, LAUGH, SIZE, create_dancer
from quatro.graphics.animation.train_sprites import draw_limb
from quatro.graphics.canvas import SMOOTHING, Canvas

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
HORIZON = 612  # Top of the floor
GOLD, CREAM, PLUM = (255, 206, 84), (255, 240, 208), (74, 28, 92)
BANDS = ((30, 158, 160), (255, 236, 190), (255, 196, 60), (255, 134, 62))
BANDS += ((240, 78, 104),)
TILES = ((255, 84, 130), (255, 170, 50), (255, 226, 90), (70, 214, 160))
TILES += ((70, 180, 255), (176, 110, 255))
MOVE_COLORS = {
    ARMS_UP: (246, 166, 30),
    ARMS_WIDE: (38, 176, 130),
    LEFT_ARM: (240, 76, 130),
    RIGHT_ARM: (48, 150, 236),
    WAVE: (150, 92, 230),
    CROUCH: (236, 104, 56),
    STEP_LEFT: (240, 76, 130),
    STEP_RIGHT: (48, 150, 236),
}
COLUMNS, ROWS = 10, 7
FAR_TILE, TILE_GROWTH = 78.0, 0.15  # Width of a tile, and its growth with y
CARD = 132
# Star of the evening. Origin: middle of the image, feet at STAR_FEET
STAR_SIZE, STAR_FEET = (330, 480), 222
SHOULDERS = (50, -62)  # When standing
CROUCH_DEPTH = 74
NUM_CROUCHES = 5
UPPER_ARM, FOREARM = 66, 64
BALL = 84  # Radius
NUM_BALLS, NUM_RAYS = 6, 4


# --------------------------------------------------------------------- the disco


def create_wall(shift: int) -> pygame.Surface:
    """Rainbow arches around the stage. shift: of the colors"""
    size = WIDTH * SMOOTHING, HORIZON * SMOOTHING
    image = pygame.Surface(size)
    image.fill((232, 92, 92))
    center = Vector(size[0] / 2, size[1])
    for step in range(24):  # Sun rays
        if step % 2:
            continue
        ends = [
            center + Vector(-2200, 0).rotate(7.5 * (step + side)) for side in (0, 1)
        ]
        pygame.draw.polygon(image, (244, 116, 88), [center, *ends])
    count = len(BANDS)
    for index in range(count + 1):
        radius = (466 - 47 * index) * SMOOTHING
        color = PLUM if index == count else BANDS[(index + shift) % count]
        pygame.draw.circle(image, (120, 34, 84), center, radius + 5 * SMOOTHING)
        pygame.draw.circle(image, color, center, radius)
    for step in range(12):  # Light behind the star
        color = mix(PLUM, (186, 64, 150), step / 11)
        pygame.draw.circle(image, color, center, (222 - 13 * step) * SMOOTHING)
    return pygame.transform.smoothscale(image, (WIDTH, HORIZON))


def tile_width(y: float) -> float:
    return FAR_TILE + TILE_GROWTH * (y - HORIZON)


def row_y(row: float) -> float:
    """Top of a row of tiles, in perspective"""
    far, near = 1 / FAR_TILE, 1 / tile_width(HEIGHT + 10)
    width = 1 / (far + (near - far) * row / ROWS)
    return HORIZON + (width - FAR_TILE) / TILE_GROWTH


def tile_points(column: int, row: int, margin: float = 0.05) -> List[Vector]:
    points = []
    for down, across in ((0, 0), (0, 1), (1, 1), (1, 0)):
        y = row_y(row + margin + down * (1 - 2 * margin))
        side = column - COLUMNS / 2 + margin + across * (1 - 2 * margin)
        points.append(Vector(WIDTH / 2 + side * tile_width(y), y))
    return points


def find_tile(x: float, y: float) -> Tuple[int, int]:
    """Column and row under this point"""
    row = next((r for r in range(ROWS) if row_y(r + 1) > y), ROWS - 1)
    return math.floor((x - WIDTH / 2) / tile_width(y) + COLUMNS / 2), row


def create_floor(pattern: int) -> pygame.Surface:
    """Colored tiles: some of them are lit"""
    size = WIDTH * SMOOTHING, (HEIGHT - HORIZON) * SMOOTHING
    image = pygame.Surface(size)
    image.fill((34, 14, 54))
    for row in range(ROWS):
        for column in range(COLUMNS):
            lit = (row + column + pattern) % 2 == 0
            color = TILES[(2 * row + column + 3 * (pattern // 2)) % len(TILES)]
            color = mix((58, 26, 84), color, 0.72 if lit else 0.2)
            for margin, tint in (
                (0.04, color),
                (0.12, mix(color, WHITE, 0.12 if lit else 0.04)),
            ):
                points = [
                    ((p.x) * SMOOTHING, (p.y - HORIZON) * SMOOTHING)
                    for p in tile_points(column, row, margin)
                ]
                pygame.draw.polygon(image, tint, points)
    pygame.draw.rect(image, GOLD, (0, 0, size[0], 5 * SMOOTHING))
    return pygame.transform.smoothscale(image, (WIDTH, HEIGHT - HORIZON))


def create_ball(frame: int) -> pygame.Surface:
    """Mirror ball. The last image is followed by the first one"""
    side = 2 * BALL + 8
    canvas = Canvas(side, side, INK, 4)
    canvas.ellipse(0, 0, 2 * BALL, 2 * BALL, (84, 84, 128))
    rows, columns = 12, 22
    for row in range(rows):
        low, high = (math.pi * ((row + k) / rows - 0.5) for k in (0.06, 0.94))
        for column in range(-columns // 4 - 1, columns // 4 + 1):
            angles = [
                2 * math.pi * (column + k + frame / NUM_BALLS) / columns
                for k in (0.06, 0.94)
            ]
            left, right = (min(max(a, -math.pi / 2), math.pi / 2) for a in angles)
            if right - left < 0.02:
                continue
            points = [
                (math.sin(a) * math.cos(b) * BALL, math.sin(b) * BALL)
                for a, b in ((left, low), (right, low), (right, high), (left, high))
            ]
            middle = (left + right) / 2
            shine = 0.5 + 0.5 * math.sin(5.1 * middle + 2.7 * row)
            shine *= 0.45 + 0.55 * math.cos(middle + 0.5) * math.cos(low + 0.5)
            tint = TILES[(row * 5 + int(6 + 3 * middle)) % len(TILES)]
            color = mix((120, 124, 176), mix(tint, WHITE, 0.65), max(shine, 0.0))
            canvas.polygon(points, color, outlined=False)
    canvas.ellipse(-BALL * 0.36, -BALL * 0.4, 30, 22, WHITE, 35, outlined=False)
    canvas.box(0, -BALL - 1, 26, 10, GOLD, 4)
    return canvas.get()


def create_rays(frame: int) -> pygame.Surface:
    """Light coming from the ball (in the middle of the top third), to be added"""
    image = pygame.Surface((WIDTH, 820))
    center = Vector(WIDTH / 2, 300)
    for index in range(12):
        angle = 30 * index + 30 * frame / NUM_RAYS
        color = TILES[index % len(TILES)]
        for step in range(4):
            half = 4.6 - 1.1 * step
            tint = mix((0, 0, 0), color, 0.05 * (step + 1))
            ends = [center + Vector(0, 900).rotate(angle + k * half) for k in (-1, 1)]
            pygame.draw.polygon(image, tint, [center, *ends])
    return image


def create_light_dot(color) -> pygame.Surface:
    """Reflection of the ball on the walls and on the floor, to be added"""
    image = pygame.Surface((46, 30))
    for step in range(5):
        rect = pygame.Rect(0, 0, 46 - 7 * step, 30 - 5 * step)
        rect.center = 23, 15
        pygame.draw.ellipse(image, mix((0, 0, 0), color, 0.13 * (step + 1)), rect)
    return image


# ------------------------------------------------------------------ the pictures

# Angles of the arms (left then right: shoulder, elbow): 0 = down, 90 = outside, 180 = up
HIP = (42, -42)
POSES: Dict[str, Tuple[Sequence[float], Sequence[float]]] = {
    ARMS_UP: ((140, 166), (140, 166)),
    ARMS_WIDE: ((92, 92), (92, 92)),
    LEFT_ARM: ((142, 166), HIP),
    RIGHT_ARM: (HIP, (142, 166)),
    WAVE: ((122, 138), (122, 138)),
    CROUCH: ((52, 118), (52, 118)),
    STEP_LEFT: ((84, 92), HIP),
    STEP_RIGHT: (HIP, (84, 92)),
}


def _draw_figure(image, center, scale: float, move: str, color, hands) -> None:
    """The silhouette to copy"""
    low = 30 if move == CROUCH else 0

    def place(x, y):
        return Vector(center) + Vector(x, y) * scale

    for side in (-1, 1):
        knee = place(side * (16 + low), 74 + low * 0.8)
        points = [place(side * 11, 44 + low), knee, place(side * 17, 112)]
        draw_limb(image, points, color, 18 * scale)
    body = [place(0, 2 + low), place(0, 38 + low)]
    draw_limb(image, body, color, 42 * scale)
    pygame.draw.circle(image, color, place(0, -38 + low), 23 * scale)
    for side, angles in zip((-1, 1), POSES[move]):
        points = [Vector(side * 20, -4 + low)]
        for angle, length in zip(angles, (34, 36)):
            points.append(points[-1] + Vector(0, length).rotate(-side * angle))
        points = [place(*point) for point in points]
        draw_limb(image, points, color, 14 * scale)
        pygame.draw.circle(image, hands, points[-1], 11 * scale)


def create_card(move: str) -> pygame.Surface:
    """One of the next moves"""
    canvas = Canvas(CARD + 8, CARD + 8, INK, 4)
    color = MOVE_COLORS[move]
    canvas.box(0, 0, CARD, CARD, WHITE, 26)
    canvas.box(0, 0, CARD - 14, CARD - 14, color, 20, outlined=False)
    canvas.ellipse(0, 0, 100, 100, mix(color, WHITE, 0.2), outlined=False)
    yellow = (255, 232, 110)
    shift = {STEP_LEFT: -14, STEP_RIGHT: 14}.get(move, 0)
    center = canvas._point(shift, -14)
    _draw_figure(canvas.image, center, 0.62 * SMOOTHING, move, WHITE, yellow)
    arrows = []  # Middle and direction
    if shift:
        sign = 1 if shift > 0 else -1
        arrows = [((sign * 2, 54), (sign, 0))]
    elif move == CROUCH:
        arrows = [((side * 50, 12), (0, 1)) for side in (-1, 1)]
    elif move == WAVE:
        for side in (-1, 1):
            arrows += [((side * 51, 22), (0, 1)), ((side * 51, 6), (0, -1))]
    for middle, direction in arrows:
        way, across = Vector(direction), Vector(direction).rotate(90)
        half = 22 if shift else 12 if move == CROUCH else 5
        tip, start = Vector(middle) + way * half, Vector(middle) - way * half
        canvas.line(start, tip, yellow, 7)
        for side in (-1, 1):
            canvas.line(tip + way * 3, tip - way * 8 + across * side * 10, yellow, 7)
    return canvas.get()


def create_frame() -> pygame.Surface:
    """Around the move to make now"""
    side = CARD + 44
    canvas = Canvas(side, side, INK, 4)
    canvas.box(0, 0, side - 12, side - 12, GOLD, 40)
    canvas.box(0, 0, side - 26, side - 26, (255, 246, 214), 34, outlined=False)
    canvas.box(0, 0, CARD + 2, CARD + 2, PLUM, 26, outlined=False)
    return canvas.get()


def create_banner() -> pygame.Surface:
    """Behind the next moves"""
    image = pygame.Surface((WIDTH * SMOOTHING, 190 * SMOOTHING), pygame.SRCALPHA)
    for y, height, color in ((0, 190, INK), (0, 184, GOLD), (0, 175, (54, 20, 74))):
        rect = (0, y, WIDTH * SMOOTHING, height * SMOOTHING)
        pygame.draw.rect(image, color, rect)
    return pygame.transform.smoothscale(image, (WIDTH, 190)).convert_alpha()


def create_bulb(color, lit: bool) -> pygame.Surface:
    canvas = Canvas(30, 30, INK, 2)
    canvas.ellipse(0, 0, 16, 16, color if lit else mix(color, PLUM, 0.65))
    if lit:
        canvas.ellipse(0, 0, 28, 28, (*color, 70), outlined=False)
        canvas.ellipse(-1, -1, 8, 8, WHITE, outlined=False)
    return canvas.get()


def create_star(size: int) -> pygame.Surface:
    """Won with a move"""
    canvas = Canvas(size, size, INK, 3)
    points = [
        Vector(0, -(0.44 if step % 2 == 0 else 0.21) * size).rotate(36 * step)
        for step in range(10)
    ]
    canvas.polygon(points, GOLD)
    canvas.ellipse(-size * 0.06, -size * 0.1, size * 0.16, size * 0.12, WHITE, 0, False)
    return canvas.get()


# ------------------------------------------------------------------- the dancers

FUR, SKIN = (136, 82, 58), (255, 212, 170)
SUIT, SUIT_SHADE, SHIRT = (255, 250, 244), (222, 212, 236), (246, 72, 140)


def create_star_body(crouch: float) -> pygame.Surface:
    """The monkey in its white suit, without the arms. crouch: 0 to 1"""
    canvas = Canvas(*STAR_SIZE, INK, 5)
    down = CROUCH_DEPTH * crouch
    hips = 66 + down
    # Tail, making an S
    tail = [(-20, hips), (-76, hips + 26), (-112, hips - 10), (-96, hips - 52)]
    tail += [(-116, hips - 84)]
    for color, width in ((INK, 23), (FUR, 13)):
        curve = [Vector(p) for p in tail]
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, color, width)
        for point in curve:
            canvas.ellipse(*point, width, width, color, outlined=False)
    for side in (-1, 1):  # Flared trousers, platform shoes
        knee = Vector(side * (34 + 44 * crouch), (hips + 204) / 2 + 8 * crouch)
        foot = Vector(side * (44 + 14 * crouch), 200)
        canvas.ellipse(foot.x + side * 8, 210, 62, 24, GOLD)
        leg = [(side * 2, hips - 16), (side * 42, hips - 16)]
        leg += [(knee.x + side * 20, knee.y), (foot.x + side * 34, 204)]
        leg += [(foot.x - side * 28, 204), (knee.x - side * 17, knee.y)]
        canvas.polygon(leg, SUIT)
        stripe = [(side * 36, hips - 4), (knee.x + side * 14, knee.y)]
        stripe.append((foot.x + side * 24, 198))
        for start, end in zip(stripe, stripe[1:]):
            canvas.line(start, end, GOLD, 6)
    top = -72 + down
    jacket = [(-54, top + 6), (54, top + 6), (42, hips - 8), (-42, hips - 8)]
    canvas.polygon(jacket, SUIT)
    canvas.polygon([(-26, top), (26, top), (0, hips - 40)], SHIRT, outlined=False)
    canvas.polygon([(-13, top), (13, top), (0, top + 46)], SKIN, outlined=False)
    for side in (-1, 1):  # Large collar
        collar = [(side * 8, top - 6), (side * 50, top - 2), (side * 36, top + 36)]
        canvas.polygon(collar, SHIRT)
        canvas.line((side * 42, top + 52), (side * 36, hips - 22), SUIT_SHADE, 5)
    canvas.box(0, hips - 14, 88, 15, GOLD, 6)
    canvas.ellipse(0, hips - 14, 24, 21, CREAM)
    points = [
        Vector(0, -15 if step % 2 == 0 else -7).rotate(36 * step) + (0, top + 54)
        for step in range(10)
    ]
    canvas.polygon(points, GOLD)
    _draw_star_head(canvas, -132 + down)
    return canvas.get()


def _draw_star_head(canvas: Canvas, y: float) -> None:
    for side in (-1, 1):
        canvas.ellipse(side * 70, y + 4, 50, 54, FUR)
        canvas.ellipse(side * 71, y + 5, 30, 34, SKIN, outlined=False)
    for x, lift, size in ((-26, -52, 44), (26, -52, 44), (0, -62, 56)):  # Hair
        canvas.ellipse(x, y + lift, size, size, (84, 46, 44))
    canvas.ellipse(0, y, 132, 116, FUR)
    for x, lift, size in ((-24, -48, 38), (24, -48, 38), (0, -54, 46)):
        canvas.ellipse(x, y + lift, size, size * 0.8, (84, 46, 44), outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 25, y - 6, 58, 56, SKIN, outlined=False)
    canvas.ellipse(0, y + 26, 98, 60, SKIN, outlined=False)
    for side in (-1, 1):  # Glasses shaped like stars
        points = [
            Vector(0, -33 if step % 2 == 0 else -18).rotate(36 * step)
            + (side * 31, y - 8)
            for step in range(10)
        ]
        canvas.polygon(points, SHIRT)
        canvas.ellipse(side * 31 - 5, y - 14, 12, 8, (255, 190, 220), 30, False)
        canvas.ellipse(side * 44, y + 26, 18, 12, (255, 150, 150), outlined=False)
    canvas.line((-8, y - 10), (8, y - 10), INK, 8)
    canvas.ellipse(0, y + 17, 15, 9, (120, 62, 60), outlined=False)
    smile = [(-25, y + 27), (25, y + 27), (16, y + 43), (0, y + 49), (-16, y + 43)]
    canvas.polygon(smile, (150, 36, 70), outlined=False)
    canvas.polygon(
        [(-22, y + 27), (22, y + 27), (18, y + 34), (-18, y + 34)], WHITE, False
    )


def create_star_arm(upper: bool) -> pygame.Surface:
    """Hanging from the center of the image, to be rotated"""
    length = UPPER_ARM if upper else FOREARM
    size = 2 * length + 70
    canvas = Canvas(size, size, INK, 5)
    if upper:
        canvas.ellipse(0, length / 2, 36, length + 24, SUIT)
        return canvas.get()
    canvas.ellipse(0, length + 4, 34, 36, FUR)
    canvas.ellipse(0, length + 7, 18, 18, SKIN, outlined=False)
    sleeve = [(-15, -4), (15, -4), (25, length - 10), (-25, length - 10)]
    canvas.polygon(sleeve, SUIT)
    canvas.line((-24, length - 13), (24, length - 13), GOLD, 6)
    canvas.ellipse(0, 0, 30, 30, SUIT, outlined=False)
    return canvas.get()


def create_player() -> pygame.Surface:
    """The mouse of the player, seen from behind, without the arms"""
    image = create_dancer("mouse", BACK)
    canvas = Canvas(*SIZE, INK, 4, offset=(0, 14))
    canvas.ellipse(0, 50, 102, 92, GOLD)
    canvas.ellipse(0, 54, 84, 74, mix(GOLD, WHITE, 0.2), outlined=False)
    points = [
        Vector(0, -25 if step % 2 == 0 else -11).rotate(36 * step) + (0, 56)
        for step in range(10)
    ]
    canvas.polygon(points, SHIRT, outlined=False)
    image.blit(canvas.get(), (0, 0))
    limit = SIZE[1] // 2 + 14 + 8  # The head is in front of the shirt
    image.blit(create_dancer("mouse", BACK), (0, 0), (0, 0, SIZE[0], limit))
    band = Canvas(*SIZE, INK, 3, offset=(0, 14))
    band.box(0, -52, 122, 15, SHIRT, 7)
    image.blit(band.get(), (0, 0))
    return image


FRIENDS = ("bunny", "bear", "frog", "fox", "owl", "deer")
# Arms of the friends, for each picture
FRIEND_POSES = {
    ARMS_UP: (136, 136),
    ARMS_WIDE: (92, 92),
    LEFT_ARM: (136, 25),
    RIGHT_ARM: (25, 136),
    "wave0": (122, 122),
    "wave1": (62, 62),
    "groove0": (70, 25),
    "groove1": (25, 70),
}


def create_friend(name: str, pose: str) -> pygame.Surface:
    return create_dancer(name, LAUGH, FRIEND_POSES[pose])


assert set(POSES) == set(MOVE_COLORS) == set(MOVES)

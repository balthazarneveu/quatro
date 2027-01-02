"""Images of the fruit slicing game."""

import math
import random
from typing import Tuple

import pygame

from quatro.graphics.canvas import Canvas

SIZE = 270  # Of the images of the fruits. They can rotate without being cropped
WHITE = (255, 255, 255)
JUICE = {
    "watermelon": (244, 62, 84),
    "pineapple": (255, 214, 64),
    "orange": (255, 150, 30),
    "apple": (206, 232, 110),
    "lemon": (255, 236, 70),
    "plum": (186, 66, 190),
    "kiwi": (140, 212, 50),
    "strawberry": (236, 36, 70),
    "golden": (255, 226, 120),
}
# Width and height of the fruits
SIZES = {
    "watermelon": (196, 176),
    "pineapple": (128, 156),
    "orange": (142, 138),
    "apple": (144, 134),
    "lemon": (154, 118),
    "plum": (126, 128),
    "kiwi": (134, 120),
    "strawberry": (128, 140),
    "golden": (150, 140),
}
# From the outside to the inside of the sliced fruits: (size, color)
FLESH = {
    "watermelon": ((1, (60, 150, 70)), (0.93, (226, 246, 200)), (0.84, (250, 78, 96))),
    "pineapple": ((1, (214, 144, 40)), (0.88, (255, 226, 96)), (0.3, (255, 242, 170))),
    "orange": ((1, (255, 140, 20)), (0.92, (255, 240, 200)), (0.84, (255, 168, 50))),
    "apple": ((1, (226, 48, 52)), (0.92, (255, 250, 220)), (0.4, (244, 232, 180))),
    "lemon": ((1, (250, 216, 40)), (0.92, (255, 252, 220)), (0.84, (255, 240, 110))),
    "plum": ((1, (116, 50, 150)), (0.92, (246, 170, 90)), (0.4, (150, 84, 60))),
    "kiwi": ((1, (150, 110, 60)), (0.92, (150, 214, 60)), (0.36, (240, 250, 200))),
    "strawberry": ((1, (226, 30, 56)), (0.9, (255, 120, 130)), (0.5, (255, 214, 210))),
    "golden": ((1, (255, 190, 40)), (0.9, (255, 250, 200)), (0.5, (255, 226, 110))),
}


def _circle_points(count, radius_x, radius_y, start=0.0):
    for step in range(count):
        angle = start + 2 * math.pi * step / count
        yield math.cos(angle) * radius_x, math.sin(angle) * radius_y


def _leaf(canvas, x, y, angle, size=1.0, color=(104, 190, 76)):
    canvas.ellipse(x, y, 54 * size, 24 * size, color, angle)


def create_fruit(kind: str) -> pygame.Surface:
    canvas = Canvas(SIZE, SIZE, border=5)
    width, height = SIZES[kind]
    color = FLESH[kind][0][1]
    light = [int(c + (255 - c) * 0.45) for c in color]
    dark = [int(c * 0.82) for c in color]
    if kind == "pineapple":
        for angle in (-50, 50, -26, 26, 0):
            x = 60 * math.sin(math.radians(angle))
            y = -74 - 22 * math.cos(math.radians(angle))
            canvas.ellipse(x * 0.7, y, 22, 64, (84, 176, 90), -angle)
    elif kind in ("apple", "golden"):
        canvas.line((0, -50), (8, -92), canvas.outline, 15)
        canvas.line((0, -50), (7, -88), (140, 90, 50), 7)
        _leaf(canvas, 34, -84, 22)
    elif kind == "lemon":
        for side in (-1, 1):
            canvas.ellipse(side * 74, 0, 34, 32, color)
    elif kind == "plum":
        canvas.line((0, -50), (-6, -86), canvas.outline, 13)
        _leaf(canvas, 20, -76, 18, 0.9)
    if kind == "strawberry":
        points = []
        for step in range(40):
            angle = 2 * math.pi * step / 40
            narrow = 1 - 0.32 * max(math.sin(angle), 0) ** 2
            points.append((66 * math.cos(angle) * narrow, 70 * math.sin(angle)))
        canvas.polygon(points, color)
    else:
        canvas.ellipse(0, 0, width, height, color)
    # Shadow at the bottom: the light comes from the top
    if kind not in ("watermelon", "strawberry"):
        canvas.ellipse(0, 0, width, height, dark, outlined=False)
        canvas.ellipse(-3, -6, width * 0.94, height * 0.9, color, outlined=False)
    if kind == "watermelon":
        for x, size in ((-62, 0.66), (-22, 0.9), (22, 0.9), (62, 0.66)):
            half = height / 2 * size
            points = [(x - 7, -half), (x + 9, -half / 2), (x - 9, 0)]
            points += [(x + 9, half / 2), (x - 7, half), (x + 8, half)]
            points += [(x + 22, half / 2), (x + 5, 0), (x + 22, -half / 2)]
            points += [(x + 6, -half)]
            canvas.polygon(points, (32, 104, 56), outlined=False)
    elif kind == "pineapple":
        for row in range(-3, 4):
            for column in range(-3, 4):
                x = column * 32 + (row % 2) * 16
                y = row * 21
                if (x / 56) ** 2 + (y / 68) ** 2 < 1:
                    points = [(x - 12, y), (x, y - 9), (x + 12, y), (x, y + 9)]
                    canvas.polygon(points, (246, 186, 60), outlined=False)
                    canvas.ellipse(x, y, 5, 5, (150, 90, 30), outlined=False)
    elif kind in ("orange", "lemon"):
        for x, y in _circle_points(9, width * 0.3, height * 0.3, 0.3):
            canvas.ellipse(x, y, 5, 5, dark, outlined=False)
        if kind == "orange":
            _leaf(canvas, 20, -66, 20, 0.9)
    elif kind == "kiwi":
        for index in range(26):
            angle, radius = index * 2.4, 0.43 * math.sqrt(index / 26)
            x, y = math.cos(angle) * radius * width, math.sin(angle) * radius * height
            canvas.line((x, y), (x + 3, y + 7), (116, 80, 44), 2)
    elif kind == "strawberry":
        for x, y in ((-34, -18), (0, -12), (34, -18), (-18, 14), (18, 14), (0, 42)):
            canvas.ellipse(x, y, 7, 11, (255, 224, 120), outlined=False)
        for angle in (-64, 64, -32, 32, 0):
            x = 48 * math.sin(math.radians(angle))
            canvas.ellipse(x, -58 - abs(angle) / 9, 44, 20, (96, 186, 80), 90 - angle)
    x, y = -width * 0.25, -height * 0.27
    canvas.ellipse(x, y, width * 0.24, height * 0.14, light, 35, outlined=False)
    if kind == "golden":
        for x, y, size in ((36, 20, 20), (-34, 34, 13), (30, -28, 11)):
            points = []
            for index, (px, py) in enumerate(_circle_points(8, size, size)):
                scale = 0.3 if index % 2 else 1
                points.append((x + px * scale, y + py * scale))
            canvas.polygon(points, WHITE, outlined=False)
    return canvas.get()


def create_halves(kind: str) -> Tuple[pygame.Surface, pygame.Surface]:
    """Upper and lower parts of a fruit cut horizontally, showing the flesh"""
    whole = create_fruit(kind)
    width = SIZES[kind][0]
    squash = 0.46  # Perspective
    face = Canvas(SIZE, SIZE, border=5)
    for size, color in FLESH[kind]:
        face.ellipse(
            0, 0, width * size, width * size * squash, color, outlined=size == 1
        )
    radius = width / 2
    if kind in ("orange", "lemon"):
        for x, y in _circle_points(9, radius * 0.84, radius * 0.84 * squash, 0.2):
            face.line((0, 0), (x, y), (255, 246, 214), 3.5)
        face.ellipse(0, 0, 14, 8, (255, 246, 214), outlined=False)
    elif kind == "pineapple":
        for x, y in _circle_points(14, radius * 0.8, radius * 0.8 * squash):
            face.line((x * 0.5, y * 0.5), (x, y), (246, 196, 60), 3)
    seeds = {
        "watermelon": ((40, 30, 40), 9, 0.56, 9),
        "kiwi": ((40, 40, 30), 16, 0.5, 6),
        "apple": ((110, 66, 40), 5, 0.22, 11),
        "golden": ((190, 120, 30), 5, 0.26, 11),
    }
    if kind in seeds:
        color, count, distance, size = seeds[kind]
        points = _circle_points(
            count, radius * distance, radius * distance * squash, 0.3
        )
        for x, y in points:
            face.ellipse(x, y, size, size * 0.7, color, outlined=False)
    face = face.get()
    halves = []
    for top in (0, SIZE // 2):
        half = whole.copy()
        half.fill((0, 0, 0, 0), (0, SIZE // 2 - top, SIZE, SIZE // 2 + 1))
        half.blit(face, (0, 0))
        halves.append(half)
    return halves[0], halves[1]


def create_bomb() -> pygame.Surface:
    canvas = Canvas(SIZE, SIZE, border=5, outline=(240, 70, 60))
    canvas.line((0, -50), (30, -96), (230, 200, 150), 9)
    canvas.box(0, -62, 42, 22, (96, 96, 122), 5)
    canvas.ellipse(0, 0, 128, 128, (52, 50, 72))
    canvas.ellipse(-30, -32, 34, 20, (130, 130, 160), 35, outlined=False)
    for radius, color in ((20, (255, 120, 40)), (11, (255, 236, 130))):
        canvas.ellipse(32, -98, radius * 2, radius * 2, color, outlined=False)
    for side in (-1, 1):  # Grumpy face
        canvas.ellipse(side * 24, 2, 28, 30, WHITE, outlined=False)
        canvas.ellipse(side * 20, 5, 12, 14, (30, 28, 44), outlined=False)
        canvas.polygon(
            [(side * 6, -8), (side * 44, -24), (side * 44, -8), (side * 8, 2)],
            (52, 50, 72),
            outlined=False,
        )
    canvas.line((-16, 36), (0, 30), WHITE, 5)
    canvas.line((0, 30), (16, 36), WHITE, 5)
    return canvas.get()


def create_splash(color, rng: random.Random) -> pygame.Surface:
    """Juice on the wall: a stain, droplets around it, and drips"""
    canvas = Canvas(360, 400, offset=(0, -40))
    dark = tuple(int(c * 0.84) for c in color)
    light = tuple(int(c + (255 - c) * 0.35) for c in color)
    for shift, tint in ((5, dark), (0, color)):
        state = rng.getstate()
        canvas.ellipse(0, shift, 150, 130, tint, outlined=False)
        for index in range(13):
            angle = math.radians(index * 360 / 13 + rng.uniform(-12, 12))
            dx, dy = math.cos(angle), math.sin(angle)
            reach = rng.uniform(70, 125)
            size = rng.uniform(16, 42)
            canvas.line((0, shift), (dx * reach, dy * reach + shift), tint, size * 0.45)
            canvas.ellipse(
                dx * reach, dy * reach + shift, size, size, tint, outlined=False
            )
            if rng.random() < 0.6:
                far = reach + rng.uniform(20, 42)
                canvas.ellipse(
                    dx * far,
                    dy * far + shift,
                    size * 0.4,
                    size * 0.4,
                    tint,
                    outlined=False,
                )
        for _ in range(3):
            x, length = rng.uniform(-55, 55), rng.uniform(90, 190)
            canvas.box(x, length / 2, 9, length, tint, 4, outlined=False)
            canvas.ellipse(x, length + shift, 16, 20, tint, outlined=False)
        if shift:
            rng.setstate(state)  # Same shape
    canvas.ellipse(-28, -30, 44, 20, light, 30, outlined=False)
    canvas.ellipse(14, -44, 15, 9, light, 10, outlined=False)
    image = canvas.get()
    image.fill((255, 255, 255, 215), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def create_wall(width: int, height: int) -> pygame.Surface:
    """Wooden planks"""
    rng = random.Random(3)
    wall = pygame.Surface((width, height))
    count = 6
    step = width / count
    for index in range(count):
        shade = rng.uniform(0.9, 1.08)
        color = [int(c * shade) for c in (128, 82, 58)]
        dark, light = ([int(c * r) for c in color] for r in (0.9, 1.09))
        left = round(index * step)
        plank = pygame.Surface((round(step) + 1, height))
        plank.fill(color)
        for _ in range(16):  # Grain of the wood
            x, phase = rng.uniform(0, step), rng.uniform(0, 6)
            amplitude, length = rng.uniform(1, 5), rng.uniform(90, 240)
            points = [
                (x + amplitude * math.sin(y / length + phase), y)
                for y in range(0, height + 20, 20)
            ]
            tint = rng.choice((dark, dark, light))
            pygame.draw.lines(plank, tint, False, points, rng.choice((1, 2, 3)))
        for _ in range(2):  # Knots
            x, y = rng.uniform(0.3, 0.7) * step, rng.uniform(0, height)
            for size in (26, 18, 10, 4):
                rect = pygame.Rect(0, 0, size, size * 2)
                rect.center = (x, y)
                pygame.draw.ellipse(plank, dark, rect, 2)
        wall.blit(plank, (left, 0))
        pygame.draw.line(wall, (74, 44, 36), (left, 0), (left, height), 5)
        pygame.draw.line(wall, light, (left + 4, 0), (left + 4, height), 2)
    # Darker borders
    shadow = pygame.Surface((9, 16), pygame.SRCALPHA)
    for x in range(9):
        for y in range(16):
            distance = math.hypot((x - 4) / 4, (y - 7.5) / 7.5)
            alpha = int(min(max(distance - 0.55, 0) * 150, 130))
            shadow.set_at((x, y), (40, 16, 30, alpha))
    wall.blit(pygame.transform.smoothscale(shadow, (width, height)), (0, 0))
    # Warm light of a lantern on the middle of the wall
    light = pygame.Surface((18, 32))
    for x in range(18):
        for y in range(32):
            glow = max(0.0, 1 - math.hypot((x - 8.5) / 9, (y - 12) / 15)) ** 1.5
            light.set_at((x, y), (int(84 * glow), int(56 * glow), int(18 * glow)))
    light = pygame.transform.smoothscale(light, (width, height))
    wall.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    _bamboo_frame(wall, rng)
    return wall.convert()


def _bamboo_frame(wall: pygame.Surface, rng: random.Random) -> None:
    """Bamboo canes along both sides, with a few leaves"""
    width, height = wall.get_size()
    outline, green = (52, 34, 44), (104, 146, 78)
    light, dark = (146, 182, 102), (74, 112, 64)
    for side in (0, 1):
        for index, thickness in enumerate((30, 20)):
            x = 12 + index * 30 if side == 0 else width - 12 - index * 30
            cane = pygame.Rect(0, -10, thickness, height + 20)
            cane.centerx = x
            pygame.draw.rect(wall, outline, cane.inflate(8, 0))
            pygame.draw.rect(wall, green, cane)
            pygame.draw.rect(
                wall, dark, (cane.right - thickness // 3, 0, thickness // 3, height)
            )
            pygame.draw.rect(wall, light, (cane.x + 4, 0, 4, height))
            y = rng.uniform(40, 160)
            while y < height:  # Knots
                knot = pygame.Rect(0, 0, thickness + 12, 12)
                knot.center = (x, y)
                pygame.draw.rect(wall, outline, knot.inflate(6, 6), border_radius=8)
                pygame.draw.rect(wall, light, knot, border_radius=6)
                if index == 1 and rng.random() < 0.6:  # Leaves toward the middle
                    way = 1 if side == 0 else -1
                    for angle in (20, -25):
                        tip = pygame.Vector2(way * 74, 0).rotate(way * angle)
                        across = tip.rotate(90) * 0.15
                        start = pygame.Vector2(x + way * thickness / 2, y)
                        leaf = [start, start + tip / 2 + across, start + tip]
                        leaf.append(start + tip / 2 - across)
                        pygame.draw.polygon(wall, (88, 136, 74), leaf)
                        pygame.draw.polygon(wall, outline, leaf, 4)
                y += rng.uniform(170, 250)


GLASS_SIZE = (150, 216)
GLASS_INSIDE = pygame.Rect(19, 46, 112, 154)


def create_glass() -> Tuple[pygame.Surface, pygame.Surface]:
    """Back and front of the glass: the juice is between them"""
    back = Canvas(*GLASS_SIZE)
    x, y = GLASS_INSIDE.centerx - 75, GLASS_INSIDE.centery - 108
    width, height = GLASS_INSIDE.size
    back.line((20, 60), (46, -98), back.outline, 17)
    back.line((20, 60), (45, -94), (255, 110, 130), 10)
    back.box(x, y, width, height, (92, 66, 74), 14)
    front = Canvas(*GLASS_SIZE)
    front.box(x - 40, y, 9, height - 40, (255, 255, 255, 150), 4, outlined=False)
    front.box(x - 26, y - 20, 5, 60, (255, 255, 255, 110), 2, outlined=False)
    front = front.get()
    border = pygame.Surface(GLASS_SIZE, pygame.SRCALPHA)
    for grow, color in ((8, (40, 34, 70)), (4, (224, 244, 255))):
        rect = GLASS_INSIDE.inflate(grow, grow)
        pygame.draw.rect(border, color, rect, 4, border_radius=16)
    border.blit(front, (0, 0))
    return back.get(), border

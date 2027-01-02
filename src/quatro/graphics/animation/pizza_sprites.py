"""Images of the pizzeria: terrace, wood oven, toppings, and the sky up to the moon."""

import math
import random
from typing import List, Sequence, Tuple

import numpy as np
import pygame

from quatro.graphics.animation.butterfly_sprites import (
    INK,
    WHITE,
    mix,
    smooth_loop,
)
from quatro.graphics.canvas import SMOOTHING, Canvas

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
SKY_HEIGHT = 5300  # Above the top of the screen
SKY = (  # Ratio from the top to the town
    (0.0, (10, 12, 44)),
    (0.2, (20, 24, 78)),
    (0.42, (52, 62, 148)),
    (0.6, (104, 128, 214)),
    (0.76, (170, 176, 232)),
    (0.9, (255, 196, 170)),
    (1.0, (255, 222, 158)),
)
COUNTER_TOP = 770
DOUGH = ((238, 206, 150), (255, 238, 200), (255, 250, 232))
CRUST = ((186, 112, 52), (240, 180, 92), (255, 220, 142))
SAUCE = ((196, 44, 36), (232, 74, 48), (255, 128, 84))
CHEESE = ((255, 222, 110), (255, 240, 170), (255, 250, 220))
TERRACOTTA = ((226, 112, 74), (206, 88, 66), (240, 140, 84))
WALLS = ((255, 226, 176), (255, 204, 160), (246, 190, 150), (255, 238, 206))
WOOD = (186, 120, 74)
SLEEVES = ((226, 64, 66), (40, 150, 96))  # One color for each player


# ----------------------------------------------------------------- the sky


def create_sky(zoom: float) -> pygame.Surface:
    """From the moon to the town. The bottom is at the middle of the screen"""
    height = SKY_HEIGHT + 700
    size = round(WIDTH * zoom), round(height * zoom)
    ratios = np.linspace(0, 1, size[1])
    stops = [ratio for ratio, _ in SKY]
    colors = [np.interp(ratios, stops, [c[k] for _, c in SKY]) for k in range(3)]
    pixels = np.stack(colors, axis=1)[:, None]
    # Without visible bands
    noise = np.random.default_rng(0).random((64, size[0], 1), np.float32)
    image = pygame.Surface(size)
    for top in range(0, size[1], 64):
        part = pixels[top : top + 64]
        part = (part + noise[: len(part)]).astype(np.uint8)
        chunk = pygame.image.frombytes(part.tobytes(), (size[0], len(part)), "RGB")
        image.blit(chunk, (0, top))
    rng = random.Random(8)
    for _ in range(420):
        x, ratio = rng.uniform(0, WIDTH), rng.random() ** 1.3 * 0.52
        y = ratio * height
        strength = (1 - ratio / 0.56) * rng.uniform(0.35, 1)
        place = round(x * zoom), round(y * zoom)
        place = min(place[0], image.get_width() - 1), place[1]
        color = mix(image.get_at(place)[:3], (255, 250, 226), strength)
        pygame.draw.circle(image, color, place, rng.choice((1, 1.5, 2, 3)) * zoom)
    return image.convert()


def create_town() -> pygame.Surface:
    """Roofs of the old town on its hills, behind the terrace: 720 x 760"""
    canvas = Canvas(WIDTH, 760, INK, 2)
    rng = random.Random(5)

    def at(x, y):  # From the top left
        return x - WIDTH / 2, y - 380

    for base, size, color in (
        (330, 60, (206, 170, 196)),
        (400, 46, (176, 168, 156)),
    ):
        points = [
            at(x, base - size * (math.sin(x / 105 + base) + 0.4 * math.sin(x / 43)))
            for x in range(-10, 731, 10)
        ]
        canvas.polygon([*points, at(730, 760), at(-10, 760)], color, outlined=False)
    _draw_bell_tower(canvas, *at(132, 420))
    _draw_leaning_tower(canvas, *at(594, 420))
    _draw_dome(canvas, *at(250, 430))
    for row in range(4):
        x = -20.0 - 20 * (row % 2)
        while x < 740:
            width = rng.uniform(66, 104)
            height = rng.uniform(50, 104)
            ground = 452 + 64 * row
            tone = 0.34 - 0.11 * row
            _draw_house(canvas, *at(x + width / 2, ground), width, height, tone, rng)
            if rng.random() < 0.3:
                _draw_cypress(canvas, *at(x, ground), 0.8 + 0.1 * row, tone)
            x += width * 0.94
    return canvas.get()


HAZE = (255, 204, 176)


def _draw_house(canvas, x, y, width, height, tone, rng) -> None:
    wall = mix(rng.choice(WALLS), HAZE, tone)
    roof = mix(rng.choice(TERRACOTTA), HAZE, tone)
    canvas.box(x, y - height / 2 + 40, width, height + 80, wall, 1)
    shade = mix(wall, (190, 130, 130), 0.28)
    canvas.box(
        x + width * 0.36,
        y - height / 2 + 40,
        width * 0.28,
        height + 80,
        shade,
        1,
        False,
    )
    top = y - height
    points = [(x - width / 2 - 6, top), (x + width / 2 + 6, top)]
    points += [(x + width * 0.32, top - 24), (x - width * 0.32, top - 24)]
    canvas.polygon(points, roof)
    for k in range(-3, 4):  # Tiles
        start = x + k * width * 0.1, top - 22
        canvas.line(start, (x + k * width * 0.14, top - 1), mix(roof, INK, 0.16), 2)
    for k in (-1, 1):
        place = x + k * width * 0.22, top + 24
        lit = rng.random() < 0.45
        window = (255, 236, 150) if lit else mix((112, 132, 168), HAZE, tone)
        canvas.box(*place, 12, 18, window, 5)
        for side in (-1, 1):
            shutter = mix((72, 148, 120), HAZE, tone)
            canvas.box(place[0] + side * 11, place[1], 6, 19, shutter, 1, False)


def _draw_cypress(canvas, x, y, size, tone) -> None:
    green = mix((62, 122, 84), HAZE, tone * 0.8)
    canvas.ellipse(x, y - 44 * size, 25 * size, 104 * size, green)
    light = mix(green, (200, 220, 120), 0.3)
    canvas.ellipse(x - 4 * size, y - 50 * size, 9 * size, 74 * size, light, 0, False)


def _draw_bell_tower(canvas, x, y) -> None:
    wall, roof = (246, 190, 150), (222, 124, 92)
    canvas.box(x, y - 90, 54, 220, wall, 1)
    canvas.box(x + 18, y - 90, 18, 220, mix(wall, (190, 130, 130), 0.3), 1, False)
    canvas.box(x, y - 170, 30, 44, (126, 96, 120), 14)
    canvas.ellipse(x, y - 166, 18, 18, (255, 214, 110))
    canvas.box(x, y - 202, 66, 10, (255, 226, 190), 2)
    canvas.polygon([(x - 32, y - 207), (x + 32, y - 207), (x, y - 264)], roof)


def _draw_leaning_tower(canvas, x, y) -> None:
    wall = (255, 242, 222)
    for level in range(6):
        lean = 7 * level
        cy = y - 16 - 34 * level
        canvas.box(x + lean, cy, 62 - 2 * level, 32, wall, 3)
        for k in range(-2, 3):
            canvas.box(x + lean + 11 * k, cy + 3, 6, 18, (206, 170, 170), 3, False)
        canvas.box(x + lean + 1, cy - 16, 68 - 2 * level, 5, (240, 214, 190), 2)
    canvas.box(x + 43, y - 214, 36, 26, wall, 4)
    canvas.ellipse(x + 46, y - 230, 38, 14, (222, 124, 92))


def _draw_dome(canvas, x, y) -> None:
    canvas.box(x, y - 40, 120, 120, (255, 226, 190), 2)
    canvas.ellipse(x, y - 104, 116, 104, (222, 124, 92))
    for side in (-1, 0, 1):
        canvas.ellipse(x + side * 30, y - 104, 8, 92, (246, 176, 130), side * 12, False)
    canvas.box(x, y - 96, 128, 12, (255, 242, 222), 2)
    canvas.box(x, y - 166, 18, 24, (255, 242, 222), 4)
    canvas.ellipse(x, y - 180, 24, 13, (222, 124, 92))


def create_moon() -> pygame.Surface:
    """Made of cheese, of course"""
    radius = 250
    canvas = Canvas(540, 540, (232, 176, 70), 5)
    canvas.ellipse(0, 0, 2 * radius, 2 * radius, (255, 224, 120))
    canvas.ellipse(-18, -20, 450, 444, (255, 236, 156), outlined=False)
    rng = random.Random(3)
    for x, y, size in (
        (-120, -80, 90),
        (70, -130, 62),
        (130, 20, 100),
        (-40, 40, 70),
        (-150, 90, 56),
        (40, 150, 84),
        (-60, -180, 40),
        (190, -80, 44),
        (-70, 180, 46),
        (30, -30, 36),
    ):
        size *= rng.uniform(0.95, 1.1)
        canvas.ellipse(x, y, size, size * 0.92, (226, 168, 66), outlined=False)
        canvas.ellipse(x + 5, y + 7, size * 0.84, size * 0.74, (248, 200, 96), 0, False)
    return canvas.get()


# ------------------------------------------------------------- the terrace


OVEN_SIZE = (400, 500)
MOUTH = (0, 92)  # From the center of the image


def create_oven() -> pygame.Surface:
    """Dome of bricks, its chimney and its mouth"""
    canvas = Canvas(*OVEN_SIZE, INK, 4)
    brick, light = (206, 104, 76), (232, 140, 98)
    canvas.box(0, -190, 62, 110, (196, 96, 72), 4)
    canvas.box(0, -240, 84, 20, (255, 226, 190), 5)
    for x, y in ((-14, -214), (16, -200), (-16, -182), (14, -166)):
        canvas.box(x, y, 25, 11, (222, 128, 94), 2, False)
    dome = [(-184, 220), (-184, 40), (-150, -70), (-82, -132), (0, -150)]
    dome += [(82, -132), (150, -70), (184, 40), (184, 220)]
    canvas.polygon(smooth_loop(dome, 6), (255, 232, 200))
    canvas.polygon(
        smooth_loop([(90, -116), (150, -60), (178, 40), (178, 214), (120, 214)], 6),
        (240, 200, 168),
        outlined=False,
    )
    rng = random.Random(2)
    for _ in range(24):  # Some bricks are visible
        angle, size = rng.uniform(math.pi, 2 * math.pi), rng.uniform(130, 164)
        x, y = size * math.cos(angle), 40 + 1.05 * size * math.sin(angle)
        canvas.box(x, y, 26, 11, mix(brick, light, rng.random()), 3, False)
    # Arch of bricks around the mouth
    x, y = MOUTH
    for step in range(13):
        angle = math.pi * (1 + step / 12)
        place = x + 134 * math.cos(angle), y + 118 * math.sin(angle)
        color = brick if step % 2 else light
        canvas.ellipse(*place, 42, 42, color)
    for side in (-1, 1):
        for level in range(3):
            color = light if level % 2 else brick
            canvas.box(x + side * 134, y + 18 + 36 * level, 40, 34, color, 7)
    canvas.ellipse(x, y, 230, 200, (64, 30, 40))
    canvas.box(x, y + 50, 230, 100, (64, 30, 40), 4)
    canvas.ellipse(x, y + 10, 190, 160, (120, 44, 36), outlined=False)
    canvas.box(x, y + 50, 190, 92, (120, 44, 36), 2, False)
    canvas.ellipse(x, y + 84, 196, 44, (226, 92, 40), outlined=False)
    canvas.ellipse(x, y + 90, 150, 26, (255, 164, 62), outlined=False)
    canvas.box(x, y + 112, 300, 22, (255, 226, 190), 6)
    return canvas.get()


def create_flame(size: int, step: int) -> pygame.Surface:
    canvas = Canvas(size, size, INK, 0)
    sway = size * 0.1 * math.sin(2 * math.pi * step / 6)
    for ratio, color in (
        (1, (255, 122, 40)),
        (0.68, (255, 186, 60)),
        (0.38, (255, 246, 170)),
    ):
        w, h = 0.32 * size * ratio, 0.86 * size * ratio
        y = 0.44 * size
        points = [(-w, y - 0.3 * h), (-w * 0.6, y), (w * 0.6, y), (w, y - 0.3 * h)]
        points += [(w * 0.45 + sway * 0.5, y - 0.62 * h), (sway * ratio, y - h)]
        points += [(-w * 0.5 + sway * 0.4, y - 0.56 * h)]
        canvas.polygon(smooth_loop(points), color, outlined=False)
    return canvas.get()


def create_terrace() -> pygame.Surface:
    """Posts covered with vine, strings of lights, herbs: in front of the town"""
    canvas = Canvas(WIDTH, 800, INK, 3)
    rng = random.Random(9)

    def at(x, y):
        return x - WIDTH / 2, y - 400

    for x in range(14, 720, 62):  # Low wall
        for row in range(4):
            place = at(x + 31 * (row % 2), 690 + 26 * row)
            canvas.box(
                *place, 58, 23, mix((214, 124, 92), HAZE, rng.uniform(0, 0.35)), 4
            )
    canvas.box(*at(360, 672), 740, 18, (255, 232, 200), 4)
    for side in (-1, 1):
        x = 360 + side * 346
        canvas.box(*at(x, 420), 24, 700, WOOD, 4)
        canvas.box(*at(x - 6, 420), 6, 690, (222, 160, 104), 2, False)
        for _ in range(52):  # Vine
            y = rng.uniform(70, 600)
            place = at(x + 20 * math.sin(y / 30) - side * rng.uniform(0, 26), y)
            green = mix((74, 146, 72), (170, 206, 90), rng.random())
            canvas.ellipse(*place, 30, 22, green, rng.uniform(-60, 60), y % 3 < 2)
        for cluster in (190, 420):
            for k in range(9):
                place = at(
                    x - side * 32 + 11 * (k % 3 - 1),
                    cluster + 11 * (k // 3) + 4 * (k % 3),
                )
                canvas.ellipse(*place, 14, 14, (136, 78, 160))
                canvas.ellipse(place[0] - 3, place[1] - 3, 4, 4, WHITE, 0, False)
    return canvas.get()


def light_places() -> List[Tuple[float, float]]:
    """Bulbs of the two strings above the terrace"""
    places = []
    for start, end, y, fall in ((20, 700, 96, 66), (20, 700, 190, 78)):
        for k in range(1, 9):
            ratio = k / 9
            places.append(
                (start + (end - start) * ratio, y + 4 * fall * ratio * (1 - ratio))
            )
    return places


def create_bulb(color) -> pygame.Surface:
    canvas = Canvas(26, 36, INK, 2)
    canvas.box(0, -11, 9, 9, (80, 76, 100), 2)
    canvas.ellipse(0, 3, 17, 20, color)
    canvas.ellipse(-3, 0, 6, 8, WHITE, outlined=False)
    return canvas.get()


def create_counter() -> pygame.Surface:
    """Marble and flour, 720 x 510, from COUNTER_TOP"""
    height = HEIGHT - COUNTER_TOP
    canvas = Canvas(WIDTH, height, INK, 4)

    def at(x, y):
        return x - WIDTH / 2, y - COUNTER_TOP - height / 2

    canvas.polygon(
        [at(-10, 774), at(730, 774), at(730, 1196), at(-10, 1196)], (250, 240, 232)
    )
    rng = random.Random(6)
    for _ in range(13):  # Veins
        x, y = rng.uniform(0, 720), rng.uniform(790, 1180)
        points = [(x, y)]
        for _ in range(5):
            x, y = x + rng.uniform(16, 44), y + rng.uniform(-16, 16)
            points.append((x, y))
        for start, end in zip(points, points[1:]):
            canvas.line(at(*start), at(*end), (226, 212, 214), 3)
    for x, y, w, h in ((360, 984, 600, 330), (150, 1120, 130, 40), (560, 850, 190, 46)):
        canvas.ellipse(*at(x, y), w, h, (255, 252, 246), outlined=False)
    canvas.box(*at(360, 784), 740, 14, WHITE, 0, False)
    canvas.box(*at(360, 1208), 740, 22, (222, 204, 206), 2)
    canvas.box(*at(360, 1262), 740, 84, (74, 150, 126), 2)
    for k in range(12):  # Tiles
        x = 30 + 60 * k
        color = (255, 236, 200) if k % 2 else (230, 92, 70)
        canvas.polygon(
            [at(x - 28, 1250), at(x, 1224), at(x + 28, 1250), at(x, 1276)], color
        )
        canvas.ellipse(*at(x, 1250), 15, 15, (255, 206, 96), outlined=False)
    return canvas.get()


def create_crate(kinds: Sequence[str]) -> pygame.Surface:
    canvas = Canvas(150, 130, INK, 4)
    for k, kind in enumerate(kinds):
        image = pygame.transform.smoothscale(create_topping(kind), (64, 64))
        big = pygame.transform.scale_by(image, SMOOTHING)
        x, y = ((-34, -22), (4, -32), (38, -20), (-12, -12), (20, -10))[k % 5]
        canvas.image.blit(big, big.get_rect(center=canvas._point(x, y)))
    for row in range(3):
        color = mix(WOOD, (232, 176, 116), 0.25 + 0.25 * (row % 2))
        canvas.box(0, 8 + 21 * row, 132, 18, color, 4)
    for side in (-1, 1):
        canvas.box(side * 56, 28, 15, 64, WOOD, 4)
        for y in (8, 50):
            canvas.ellipse(side * 56, y, 5, 5, INK, outlined=False)
    return canvas.get()


# --------------------------------------------------------------- the pizza


def round_shape(radius: float, squash: float, seed: int, wave=0.014, count=90):
    """Not a perfect circle"""
    points = []
    for step in range(count):
        angle = 2 * math.pi * step / count
        size = radius * (
            1
            + wave * math.sin(3 * angle + seed)
            + wave * math.sin(7 * angle + 2 * seed)
        )
        points.append((size * math.cos(angle), size * squash * math.sin(angle)))
    return points


def create_base(radius: float, squash: float, cooked: bool) -> pygame.Surface:
    """Dough or crust, without anything on it"""
    dark, normal, light = CRUST if cooked else DOUGH
    size = round(2 * radius + 50), round(2 * radius * squash + 74)
    canvas = Canvas(*size, INK, 4)
    shape = round_shape(radius, squash, 2)
    canvas.polygon([(x, y + 15) for x, y in shape], dark)
    canvas.polygon(shape, normal)
    upper = [(x * 0.975, y * 0.965 - 2) for x, y in shape]
    canvas.polygon(upper, mix(normal, light, 0.6), outlined=False)
    canvas.polygon(
        [(x * 0.89, y * 0.87) for x, y in shape], mix(normal, dark, 0.45), False
    )
    canvas.polygon(
        [(x * 0.87, y * 0.85 + 3) for x, y in shape], mix(normal, light, 0.25), False
    )
    rng = random.Random(4)
    for _ in range(34):
        angle = rng.uniform(0, 2 * math.pi)
        if cooked:  # Brown bubbles on the crust
            place = Vector(
                0.94 * radius * math.cos(angle),
                0.94 * radius * squash * math.sin(angle),
            )
            w = rng.uniform(8, 24)
            canvas.ellipse(
                *place, w, w * 0.6, mix(dark, normal, rng.uniform(0, 0.6)), 0, False
            )
        else:  # Flour
            reach = radius * rng.uniform(0.1, 0.84)
            place = reach * math.cos(angle), reach * squash * math.sin(angle)
            w = rng.uniform(4, 13)
            canvas.ellipse(*place, w, w * 0.6, WHITE, outlined=False)
    return canvas.get()


def create_sauce_blob(radius: float, squash: float, seed: int) -> pygame.Surface:
    dark, normal, light = SAUCE
    size = round(2.4 * radius), round(2.4 * radius * squash) + 6
    canvas = Canvas(*size, INK, 0)
    canvas.polygon(round_shape(radius, squash, seed, 0.05), normal, outlined=False)
    rng = random.Random(seed)
    for _ in range(2 if seed % 3 == 0 else 0):
        x, y = rng.uniform(-0.5, 0.5) * radius, rng.uniform(-0.5, 0.5) * radius * squash
        canvas.ellipse(x, y, 0.3 * radius, 0.13 * radius, light, 0, False)
        canvas.ellipse(-y, x * squash, 0.12 * radius, 0.07 * radius, dark, 0, False)
    return canvas.get()


def create_cheese_flake(seed: int, moon: bool = False) -> pygame.Surface:
    canvas = Canvas(46, 34, (232, 176, 70), 2)
    rng = random.Random(seed)
    color = CHEESE[seed % 2]
    if moon:  # Small stars
        points = [
            Vector(0, -14 if k % 2 == 0 else -7).rotate(36 * k + 20 * seed)
            for k in range(10)
        ]
        canvas.polygon([(x, 0.8 * y) for x, y in points], (255, 232, 120))
        return canvas.get()
    angle = rng.uniform(-50, 50)
    canvas.ellipse(0, 0, 30, 9, color, angle)
    canvas.ellipse(-2, -2, 18, 3, CHEESE[2], angle, outlined=False)
    return canvas.get()


TOPPING_SIZE = 96


def create_topping(kind: str) -> pygame.Surface:
    canvas = Canvas(TOPPING_SIZE, TOPPING_SIZE, INK, 3)
    ellipse, polygon = canvas.ellipse, canvas.polygon
    if kind == "tomato":
        ellipse(0, 0, 66, 62, (226, 56, 48))
        ellipse(0, 0, 52, 48, (255, 110, 84), outlined=False)
        for k in range(5):
            spot = Vector(0, 15).rotate(72 * k)
            ellipse(*spot, 15, 17, (255, 170, 110), 72 * k, False)
            ellipse(*spot, 5, 6, (255, 236, 170), outlined=False)
    elif kind == "mushroom":
        canvas.box(0, 15, 24, 32, (255, 240, 220), 8)
        cap = [(-36, 6), (-32, -18), (0, -33), (32, -18), (36, 6), (0, 11)]
        polygon(smooth_loop(cap), (226, 178, 132))
        ellipse(-10, -14, 24, 11, (246, 214, 176), -14, False)
    elif kind == "basil":
        for angle, x, y in ((-50, -17, 2), (50, 17, 2), (0, 0, -14)):
            ellipse(x, y, 28, 46, (76, 166, 74), -angle)
            ellipse(x - 3, y - 2, 8, 32, (146, 212, 108), -angle, False)
    elif kind == "olive":
        ellipse(0, 0, 50, 46, (74, 66, 96))
        ellipse(0, 0, 22, 20, (196, 90, 76))
        ellipse(-14, -12, 11, 7, (160, 150, 190), 30, False)
    elif kind == "pepper":
        ring = [Vector(0, -31 if k % 2 else -24).rotate(36 * k) for k in range(10)]
        polygon(smooth_loop(ring), (255, 194, 58))
        polygon(smooth_loop([p * 0.62 for p in ring]), (255, 236, 170))
        ellipse(-15, -20, 14, 6, (255, 240, 180), 30, False)
    elif kind == "banana":
        shape = [
            (-36, -12),
            (-22, 12),
            (6, 24),
            (34, 12),
            (38, -2),
            (28, 2),
            (4, 6),
            (-16, -4),
            (-26, -20),
        ]
        polygon(smooth_loop(shape), (255, 220, 76))
        canvas.line((-20, 6), (22, 14), (226, 176, 50), 3)
        ellipse(-32, -18, 9, 9, (120, 86, 54), outlined=False)
    elif kind == "fish":
        polygon([(18, 0), (40, -18), (34, 0), (40, 18)], (90, 170, 224))
        ellipse(-4, 0, 58, 36, (116, 196, 240))
        ellipse(-6, 7, 40, 15, (226, 246, 250), outlined=False)
        ellipse(-20, -5, 11, 12, WHITE, outlined=False)
        ellipse(-21, -5, 5, 7, INK, outlined=False)
        polygon([(0, -18), (16, -28), (14, -14)], (90, 170, 224))
    elif kind == "donut":
        ellipse(0, 3, 66, 60, (226, 166, 98))
        polygon(round_shape(29, 0.9, 3, 0.05), (255, 140, 184), outlined=False)
        ellipse(0, 0, 20, 17, (255, 246, 230))
        for k in range(9):
            spot = Vector(0, -20).rotate(40 * k)
            color = ((120, 220, 240), (255, 236, 110), WHITE)[k % 3]
            ellipse(*spot, 9, 4, color, 77 * k, False)
    elif kind == "strawberry":
        shape = [(-26, -14), (0, -22), (26, -14), (20, 12), (0, 34), (-20, 12)]
        polygon(smooth_loop(shape), (240, 62, 84))
        for x, y in ((-12, -4), (4, -8), (14, 2), (-4, 8), (4, 20)):
            ellipse(x, y, 4, 6, (255, 220, 130), outlined=False)
        for angle in (-60, 0, 60):
            leaf = Vector(0, -10).rotate(angle) + (0, -16)
            ellipse(*leaf, 12, 24, (90, 180, 84), -angle)
    elif kind == "duck":
        ellipse(2, 12, 62, 40, (255, 216, 64))
        ellipse(-14, -14, 38, 36, (255, 216, 64))
        polygon([(-30, -14), (-46, -8), (-30, -4)], (255, 138, 50))
        ellipse(-20, -19, 6, 8, INK, outlined=False)
        ellipse(12, 10, 32, 19, (255, 188, 40), 14, False)
    elif kind == "sock":
        shape = [(-16, -36), (14, -36), (16, 4), (36, 18), (32, 34), (8, 34), (-16, 20)]
        polygon(shape, (110, 170, 240))
        polygon([(-16, -36), (14, -36), (14, -24), (-16, -24)], WHITE)
        for y in (-16, -2):
            canvas.line((-15, y), (14, y), (255, 120, 120), 7)
        ellipse(28, 26, 16, 15, (255, 206, 90), outlined=False)
    return canvas.get()


# -------------------------------------------------------- hands and guests


def create_hand(right: bool, player: int) -> pygame.Surface:
    """White glove of the cook, fingers up"""
    canvas = Canvas(150, 176, INK, 4)
    sign = -1 if right else 1
    color = SLEEVES[player % 2]
    canvas.box(0, 62, 62, 42, color, 8)
    canvas.box(0, 46, 72, 18, WHITE, 8)
    for x, y, angle in ((-30, -28, -16), (-10, -40, -5), (11, -40, 6), (30, -27, 18)):
        canvas.ellipse(x, y, 25, 54, WHITE, -angle)
    canvas.ellipse(sign * 42, 8, 27, 50, WHITE, -sign * 46)
    canvas.ellipse(0, 10, 82, 74, WHITE)
    for x in (-15, 0, 15):
        canvas.line((x, 18), (x * 0.9, 32), (206, 204, 226), 4)
    canvas.ellipse(-14, -2, 26, 15, (255, 255, 255), 0, False)
    return canvas.get()


def create_peel() -> pygame.Surface:
    """Wooden shovel, seen with the same angle as the counter"""
    canvas = Canvas(520, 620, INK, 4)
    canvas.box(0, 170, 34, 280, (196, 132, 82), 12)
    canvas.box(-7, 170, 8, 268, (232, 178, 122), 4, False)
    canvas.polygon(round_shape(232, 0.62, 1, 0.006), (214, 152, 98))
    canvas.polygon(
        [(x * 0.96, y * 0.95 - 2) for x, y in round_shape(232, 0.62, 1, 0.006)],
        (236, 184, 128),
        outlined=False,
    )
    return canvas.get()


def create_bubble(kind: str) -> pygame.Surface:
    """Wish of a guest. The tip is at the bottom"""
    canvas = Canvas(150, 170, INK, 4)
    canvas.polygon([(-16, 44), (16, 44), (0, 74)], WHITE)
    canvas.box(0, -12, 126, 122, WHITE, 42)
    canvas.polygon([(-13, 42), (13, 42), (0, 68)], WHITE, outlined=False)
    # A slice with the topping on it
    canvas.polygon([(-44, -44), (44, -44), (0, 42)], CHEESE[0])
    canvas.box(0, -46, 102, 20, CRUST[1], 10)
    image = pygame.transform.smoothscale(create_topping(kind), (132, 132))
    canvas.image.blit(image, image.get_rect(center=canvas._point(0, -14)))
    return canvas.get()


def create_cloud_puff(size: int, color, strength: int) -> pygame.Surface:
    """Flour, steam, smoke"""
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    for step in range(14):
        radius = size / 2 * (1 - step / 15)
        alpha = int(strength * ((step + 1) / 14) ** 1.3)
        pygame.draw.circle(image, (*color, alpha), (size / 2,) * 2, radius)
    return image


def create_hat() -> pygame.Surface:
    """Paper hat of the guests of the gigantic pizza"""
    canvas = Canvas(60, 70, INK, 3)
    canvas.polygon([(-20, 24), (20, 24), (0, -24)], (255, 110, 120))
    for y in (2, 15):
        canvas.line((-y * 0.5 - 6, y), (y * 0.5 + 6, y), (255, 226, 110), 5)
    canvas.ellipse(0, -25, 14, 14, (255, 236, 130))
    return canvas.get()


def create_melted_cheese(seed: int) -> pygame.Surface:
    canvas = Canvas(70, 48, INK, 0)
    shape = round_shape(24 + 3 * (seed % 3), 0.6, seed, 0.09)
    canvas.polygon([(x, y + 2) for x, y in shape], (232, 168, 62), outlined=False)
    canvas.polygon(shape, CHEESE[seed % 2], outlined=False)
    canvas.ellipse(-6, -4, 16, 5, CHEESE[2], -10, outlined=False)
    return canvas.get()


def create_heart() -> pygame.Surface:
    canvas = Canvas(44, 44, INK, 3)
    for outlined in (True, False):
        for side in (-1, 1):
            canvas.ellipse(side * 7, -5, 17, 17, (255, 96, 120), 0, outlined)
        canvas.polygon([(-14, -1), (14, -1), (0, 15)], (255, 96, 120), outlined)
    canvas.ellipse(-8, -7, 6, 5, (255, 210, 216), outlined=False)
    return canvas.get()


def create_bird(flap: int) -> pygame.Surface:
    """White dove, looking to the right"""
    canvas = Canvas(90, 80, INK, 3)
    canvas.polygon([(-20, 4), (-40, -4), (-38, 12)], (226, 226, 242))
    canvas.ellipse(0, 6, 46, 27, WHITE)
    canvas.ellipse(20, -6, 23, 22, WHITE)
    canvas.polygon([(30, -8), (40, -3), (30, 0)], (255, 176, 70))
    canvas.ellipse(23, -8, 5, 6, INK, outlined=False)
    tip = (-34, -20, 30)[flap]
    wing = [(-12, 2), (10, 2), (-2, tip), (-18, tip * 0.8)]
    canvas.polygon(smooth_loop(wing), (232, 234, 248))
    return canvas.get()

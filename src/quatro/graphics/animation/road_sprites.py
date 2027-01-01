"""Images of the motorcycle race."""

import math
import random

import pygame

from quatro.graphics.canvas import Canvas, vertical_gradient

WHITE, BLACK = (255, 255, 255), (34, 32, 48)
CAR_COLORS = ((236, 74, 84), (70, 140, 236), (255, 196, 60), (90, 196, 120))


def create_motorcycle() -> pygame.Surface:
    """Seen from behind, ridden by a lion. The wheel touches the bottom of the image."""
    canvas = Canvas(250, 380, offset=(0, 10))
    red, dark_red = (232, 60, 66), (170, 34, 54)
    jacket, mane, fur = (62, 84, 150), (190, 104, 44), (246, 186, 92)
    chrome = (196, 202, 218)
    # Mirrors and handlebars
    for side in (-1, 1):
        canvas.line((side * 56, -40), (side * 84, -74), canvas.outline, 9)
        canvas.ellipse(side * 90, -82, 30, 22, chrome, side * 15)
        canvas.box(side * 82, -34, 42, 14, BLACK, 6)
    # Arms and legs
    for side in (-1, 1):
        canvas.ellipse(side * 58, -58, 38, 78, jacket, side * 32)
        canvas.ellipse(side * 78, -32, 28, 26, fur)
        canvas.ellipse(side * 50, 52, 48, 92, (50, 56, 84), -side * 16)
        canvas.ellipse(side * 66, 98, 40, 26, BLACK)
    # Wheel, exhaust pipes
    canvas.box(0, 124, 46, 108, BLACK, 20)
    for groove in range(5):
        canvas.box(0, 96 + groove * 19, 34, 5, (74, 74, 94), 2, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 44, 112, 30, 34, chrome)
        canvas.ellipse(side * 44, 112, 17, 20, BLACK, outlined=False)
    # Body of the motorcycle
    canvas.polygon([(-44, 24), (44, 24), (34, 92), (-34, 92)], red)
    canvas.polygon([(-34, 74), (34, 74), (32, 92), (-32, 92)], dark_red, False)
    canvas.box(0, 46, 54, 18, (255, 96, 70), 8)
    canvas.box(0, 46, 40, 8, (255, 210, 190), 4, outlined=False)
    canvas.box(0, 78, 40, 20, WHITE, 3)
    canvas.box(0, 78, 24, 5, (80, 90, 130), 2, outlined=False)
    # Back of the rider
    canvas.ellipse(0, -24, 110, 116, jacket)
    canvas.ellipse(0, 26, 92, 34, (44, 62, 116), outlined=False)
    canvas.polygon(
        [(-7, -50), (16, -50), (4, -28), (20, -28), (-10, 8), (-2, -18), (-18, -18)],
        (255, 214, 70),
        outlined=False,
    )
    # Mane going out of the helmet
    for step in range(11):
        angle = math.radians(-20 + step * 22)
        x, y = 50 * math.cos(angle), -104 + 42 * math.sin(angle)
        canvas.ellipse(x, y, 32, 32, mane)
    canvas.ellipse(0, -104, 92, 78, mane, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 38, -152, 26, 26, fur)
    canvas.ellipse(0, -124, 92, 86, red)
    canvas.box(0, -126, 16, 78, WHITE, 6, outlined=False)
    canvas.ellipse(-26, -144, 18, 24, (255, 150, 140), 25, outlined=False)
    return canvas.get()


def create_car(color) -> pygame.Surface:
    canvas = Canvas(250, 190, offset=(0, 4))
    dark = [int(c * 0.7) for c in color]
    light = [int(c + (255 - c) * 0.4) for c in color]
    for side in (-1, 1):
        canvas.box(side * 76, 66, 42, 42, BLACK, 10)
    canvas.polygon([(-78, -18), (-56, -80), (56, -80), (78, -18)], color)
    canvas.polygon([(-60, -22), (-45, -66), (45, -66), (60, -22)], (110, 176, 216))
    canvas.polygon([(-34, -26), (-22, -62), (-4, -62), (-16, -26)], (176, 220, 240), 0)
    canvas.box(0, 18, 216, 76, color, 22)
    canvas.box(0, -10, 176, 9, light, 4, outlined=False)
    canvas.box(0, 52, 212, 22, dark, 9)
    for side in (-1, 1):
        canvas.box(side * 82, 14, 36, 26, (255, 84, 70), 8)
        canvas.box(side * 82, 9, 22, 7, (255, 190, 170), 3, outlined=False)
    canvas.box(0, 22, 62, 24, WHITE, 4)
    canvas.box(0, 22, 42, 6, (80, 90, 130), 2, outlined=False)
    return canvas.get()


def create_truck() -> pygame.Surface:
    canvas = Canvas(270, 330)
    for side in (-1, 1):
        canvas.box(side * 82, 132, 48, 52, BLACK, 10)
    canvas.box(0, -24, 240, 260, (250, 244, 230), 12)
    for side in (-1, 1):
        canvas.box(side * 56, -32, 102, 222, (255, 250, 240), 6)
        canvas.line((side * 12, -60), (side * 12, 10), (150, 156, 176), 7)
    # A big carrot on the doors
    canvas.polygon([(-32, -74), (32, -74), (0, 40)], (255, 146, 50))
    for angle in (-28, 0, 28):
        x = 34 * math.sin(math.radians(angle))
        canvas.ellipse(x, -96, 18, 50, (96, 190, 90), -angle)
    canvas.box(0, 116, 244, 26, (90, 98, 126), 6)
    for side in (-1, 1):
        canvas.box(side * 98, 116, 32, 16, (255, 84, 70), 5, outlined=False)
    return canvas.get()


def create_coin() -> pygame.Surface:
    canvas = Canvas(90, 90, outline=(150, 90, 20))
    canvas.ellipse(0, 0, 74, 74, (255, 200, 50))
    canvas.ellipse(0, 0, 54, 54, (255, 226, 110), outlined=False)
    points = []
    for step in range(10):
        radius, angle = (22 if step % 2 == 0 else 10), step * math.pi / 5
        points.append((radius * math.sin(angle), -radius * math.cos(angle)))
    canvas.polygon(points, (236, 160, 30), outlined=False)
    return canvas.get()


def create_turn_sign(side: int) -> pygame.Surface:
    """Arrow showing the direction of the curve: -1 = left"""
    canvas = Canvas(150, 190)
    for x in (-34, 34):
        canvas.box(x, 56, 10, 70, (130, 136, 156), 2)
    canvas.box(0, -24, 128, 100, (255, 206, 60), 10)
    for shift in (-24, 20):
        points = [(-16, -34), (4, -34), (26, 0), (4, 34), (-16, 34), (6, 0)]
        canvas.polygon(
            [(side * (x + shift), y - 24) for x, y in points], BLACK, outlined=False
        )
    return canvas.get()


def create_gate(text: str, color) -> pygame.Surface:
    """Arch above the road"""
    canvas = Canvas(1000, 560, border=6)
    for side in (-1, 1):
        for step in range(7):
            tint = WHITE if step % 2 else color
            canvas.box(side * 470, 244 - step * 62, 36, 62, tint, 2)
    canvas.box(0, -208, 976, 124, color, 16)
    for row in range(2):
        for column in range(40):
            if (row + column) % 2 == 0:
                x = -468 + column * 24
                canvas.box(x, -259 + row * 10 + 8, 24, 10, WHITE, 0, outlined=False)
    image = canvas.get()
    label = pygame.font.SysFont(None, 110).render(text, True, WHITE)
    image.blit(label, label.get_rect(center=(500, 82)))
    return image


def create_palm() -> pygame.Surface:
    canvas = Canvas(260, 400)
    for step in range(10):
        ratio = step / 9
        size = 30 - 12 * ratio
        x, y = 24 * ratio**2, 180 - 270 * ratio
        canvas.ellipse(x, y, size, 38, (178, 124, 76))
    for angle in (195, -15, -165, -130, -50, 15, -90):
        dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        shade = 150 + int(40 * abs(dx))
        center = 24 + 52 * dx, -98 + 42 * dy
        canvas.ellipse(*center, 112, 30, (60, shade, 84), -angle)
    for side in (-1, 1):
        canvas.ellipse(24 + side * 11, -88, 20, 22, (130, 84, 50))
    return canvas.get()


def create_parasol() -> pygame.Surface:
    canvas = Canvas(260, 220)
    canvas.box(0, 20, 9, 170, WHITE, 3)
    canvas.box(50, 92, 110, 14, (90, 190, 230), 6)
    for index in range(6):
        points = [(0, -98)]
        for step in range(4):
            angle = math.radians(180 - (index + step / 3) * 30)
            points.append((112 * math.cos(angle), -18 - 46 * math.sin(angle) * 0.5))
        color = (240, 90, 90) if index % 2 else WHITE
        canvas.polygon(points, color)
    return canvas.get()


def create_cactus() -> pygame.Surface:
    canvas = Canvas(190, 270)
    green, light = (84, 160, 92), (130, 196, 120)
    for side, y in ((-1, 10), (1, -24)):
        canvas.box(side * 44, y + 26, 62, 28, green, 14)
        canvas.box(side * 64, y - 8, 28, 88, green, 14)
    canvas.box(0, 16, 54, 226, green, 27)
    for x in (-12, 8):
        canvas.box(x, 12, 6, 180, light, 3, outlined=False)
    canvas.ellipse(0, -98, 30, 20, (255, 130, 170))
    return canvas.get()


def create_rock() -> pygame.Surface:
    canvas = Canvas(330, 250)
    points = [(-150, 120), (-132, 20), (-80, -60), (-20, -76), (30, -112)]
    points += [(90, -60), (120, 24), (150, 120)]
    canvas.polygon(points, (206, 112, 72))
    light = [(-110, 20), (-70, -44), (-22, -58), (24, -92), (40, -30), (-40, 10)]
    canvas.polygon(light, (232, 146, 96), outlined=False)
    canvas.polygon(
        [(-144, 82), (146, 82), (150, 118), (-148, 118)], (172, 84, 60), outlined=False
    )
    return canvas.get()


def create_pine() -> pygame.Surface:
    canvas = Canvas(230, 370)
    canvas.box(0, 148, 34, 70, (142, 94, 62), 4)
    for index, (y, half) in enumerate(((120, 100), (54, 82), (-12, 62))):
        green = (44 + index * 10, 124 + index * 16, 84 + index * 6)
        canvas.polygon([(-half, y), (0, y - 150), (half, y)], green)
    return canvas.get()


def create_tree() -> pygame.Surface:
    canvas = Canvas(270, 330)
    canvas.box(0, 104, 36, 110, (150, 100, 64), 6)
    green, light = (106, 180, 84), (150, 212, 110)
    for x, y, size in ((-60, 0, 120), (60, 0, 120), (0, -62, 156)):
        canvas.ellipse(x, y, size, size, green)
    canvas.ellipse(0, -10, 170, 110, green, outlined=False)
    canvas.ellipse(-26, -88, 62, 42, light, 20, outlined=False)
    for x, y in ((-62, 10), (34, -30), (66, 20), (-10, 24)):
        canvas.ellipse(x, y, 20, 20, (240, 80, 80), outlined=False)
    return canvas.get()


def create_lamp() -> pygame.Surface:
    canvas = Canvas(150, 430)
    canvas.box(-36, 40, 12, 340, (96, 104, 140), 4)
    canvas.box(6, -134, 96, 12, (96, 104, 140), 5)
    canvas.ellipse(44, -116, 110, 96, (255, 230, 130, 60), outlined=False)
    canvas.box(44, -122, 50, 18, (255, 240, 170), 8)
    return canvas.get()


def create_building(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    canvas = Canvas(300, 560, border=5)
    color = rng.choice(((74, 70, 130), (98, 62, 122), (52, 84, 134)))
    canvas.box(0, 10, 270, 530, color, 8)
    for row in range(9):
        for column in range(5):
            lit = rng.random() < 0.6
            tint = rng.choice(((255, 224, 120), (255, 196, 110), (160, 226, 255)))
            dark = [int(c * 0.6) for c in color]
            x, y = -100 + column * 50, -214 + row * 54
            canvas.box(x, y, 28, 34, tint if lit else dark, 4, outlined=False)
    neon = rng.choice(((255, 90, 170), (90, 240, 220)))
    canvas.box(0, 246, 220, 12, neon, 5, outlined=False)
    return canvas.get()


def _create_mountains(sky, color, rng, height, width, kind) -> None:
    """Silhouettes on the horizon. Repeated at the end of the panorama"""
    sky_width, bottom = sky.get_size()
    x = 0
    while x < sky_width:
        w = rng.uniform(0.6, 1.3) * width
        h = rng.uniform(0.5, 1.0) * height
        for left in (x, x - sky_width):
            if kind == "mesa":
                points = [
                    (0, 0),
                    (0.15, 0.75),
                    (0.2, 1),
                    (0.75, 1),
                    (0.82, 0.7),
                    (1, 0),
                ]
            elif kind == "city":
                points = [(0, 0), (0, 1), (0.9, 1), (0.9, 0)]
            else:
                points = [(i / 12, math.sin(math.pi * i / 12)) for i in range(13)]
            points = [(left + px * w, bottom - py * h) for px, py in points]
            pygame.draw.polygon(sky, color, points)
        x += w * 0.72


def create_sky(theme: str, width: int, height: int) -> pygame.Surface:
    """360 degrees panorama of one of the stages"""
    rng = random.Random(theme)
    colors = {
        "beach": [(54, 146, 230), (120, 200, 244), (206, 236, 246)],
        "desert": [(94, 62, 140), (236, 112, 104), (255, 190, 110), (255, 222, 160)],
        "forest": [(92, 170, 220), (164, 214, 226), (222, 238, 220)],
        "city": [(18, 14, 52), (54, 32, 104), (140, 62, 138)],
    }[theme]
    sky = vertical_gradient(width, height, colors)
    sun = (width // 4, int(height * 0.45))
    if theme == "city":
        for _ in range(140):
            light = rng.randint(120, 255)
            x, y = rng.randint(0, width), rng.randint(0, int(height * 0.7))
            pygame.draw.circle(sky, (light, light, 255), (x, y), rng.choice((1, 1, 2)))
        pygame.draw.circle(sky, (250, 244, 214), sun, height // 11)
        for dx, dy, size in ((-12, -8, 8), (14, 6, 10), (-4, 18, 6)):
            pygame.draw.circle(sky, (226, 218, 190), (sun[0] + dx, sun[1] + dy), size)
        _create_mountains(sky, (58, 36, 104), rng, height * 0.34, 90, "city")
        _create_mountains(sky, (38, 26, 80), rng, height * 0.22, 70, "city")
        for _ in range(260):
            x, y = rng.randint(0, width - 4), rng.randint(int(height * 0.82), height)
            pygame.draw.rect(sky, (255, 214, 120), (x, y, 4, 5))
        return sky
    if theme == "desert":
        sun = (width // 4, int(height * 0.72))
        for radius, color in ((0.27, (255, 206, 120)), (0.22, (255, 236, 160))):
            pygame.draw.circle(sky, color, sun, int(height * radius))
        _create_mountains(sky, (206, 104, 96), rng, height * 0.26, 330, "mesa")
        _create_mountains(sky, (178, 78, 78), rng, height * 0.14, 250, "mesa")
        return sky
    pygame.draw.circle(sky, (255, 250, 210), sun, height // 9)
    for _ in range(9):
        canvas = Canvas(300, 130)
        for x, y, size in ((-80, 20, 80), (-30, -4, 110), (36, 0, 100), (90, 22, 76)):
            canvas.ellipse(x, y, size, size * 0.7, WHITE, outlined=False)
        scale = rng.uniform(0.5, 1.0)
        size = int(300 * scale), int(130 * scale)
        cloud = pygame.transform.smoothscale(canvas.get(), size)
        x, y = rng.randint(0, width), rng.randint(10, int(height * 0.6))
        for left in (x, x - width):
            sky.blit(cloud, (left, y))
    if theme == "forest":
        _create_mountains(sky, (150, 190, 190), rng, height * 0.36, 420, "hill")
        _create_mountains(sky, (104, 162, 132), rng, height * 0.18, 300, "hill")
    else:
        sea = pygame.Rect(0, int(height * 0.9), width, height)
        pygame.draw.rect(sky, (52, 156, 206), sea)
        _create_mountains(sky, (134, 190, 196), rng, height * 0.15, 480, "hill")
    return sky

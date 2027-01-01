"""Images of the rocket, of the planets and of the constellations."""

import math
import random
from dataclasses import dataclass
from typing import Callable, List, Sequence, Tuple

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    WHITE,
    create_soft_canvas,
    draw_stroke,
    mix,
    smooth_curve,
    star_points,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

INK = (34, 26, 84)
RED, DARK_RED = (255, 82, 108), (206, 44, 92)
METAL, METAL_SHADE = (246, 248, 255), (196, 206, 244)
CYAN, YELLOW, PINK = (84, 232, 255), (255, 216, 84), (255, 130, 190)
FUR, LIGHT_FUR = (255, 168, 84), (255, 232, 200)
STAR_COLORS = (YELLOW, (120, 244, 220), (255, 150, 210), (176, 170, 255))
HAPPY, WOW, BLINK = "happy", "wow", "blink"
ROCKET_SIZE = (230, 320)
NOZZLE = 122  # Below the center


def _cat_smile(x: float, y: float, half: float) -> list:
    """Two arcs under the nose. y: of the top"""
    ratios = [step / 16 - 1 for step in range(33)]
    return [
        (x + half * ratio, y + half * 0.62 * abs(math.sin(math.pi * ratio)))
        for ratio in ratios
    ]


def _draw_cat(canvas: Canvas, x: float, y: float, mood: str) -> None:
    """Pilot behind the window"""
    for side in (-1, 1):
        ear = [(x + side * 32, y - 8), (x + side * 29, y - 43), (x + side * 6, y - 26)]
        canvas.polygon(ear, FUR, outlined=False)
        ear = [
            (x + side * 27, y - 18),
            (x + side * 26, y - 34),
            (x + side * 14, y - 25),
        ]
        canvas.polygon(ear, PINK, outlined=False)
    canvas.ellipse(x, y + 2, 72, 60, FUR, outlined=False)
    for dx in (-9, 0, 9):
        canvas.line((x + dx, y - 27), (x + dx * 0.8, y - 17), (224, 124, 50), 4)
    canvas.ellipse(x, y + 14, 42, 28, LIGHT_FUR, outlined=False)
    for side in (-1, 1):
        eye = x + side * 18
        if mood == BLINK:
            points = smooth_curve([(eye - 7, y), (eye, y - 5), (eye + 7, y)], 5)
            draw_stroke(canvas, points, INK, 4)
        else:
            size = 1.2 if mood == WOW else 1.0
            canvas.ellipse(eye, y - 1, 13 * size, 17 * size, INK, outlined=False)
            canvas.ellipse(eye - 2, y - 5, 6, 6, WHITE, outlined=False)
        canvas.ellipse(x + side * 28, y + 12, 12, 8, PINK, outlined=False)
    canvas.ellipse(x, y + 8, 9, 6, (230, 90, 120), outlined=False)
    if mood == WOW:
        canvas.ellipse(x, y + 20, 15, 15, (190, 50, 90), outlined=False)
        canvas.ellipse(x, y + 24, 9, 6, PINK, outlined=False)
    else:
        draw_stroke(canvas, _cat_smile(x, y + 13, 9), INK, 3)


def create_rocket(mood: str) -> pygame.Surface:
    canvas = Canvas(*ROCKET_SIZE, outline=INK, border=5)
    for side in (-1, 1):
        fin = [(side * 46, 22), (side * 84, 62), (side * 96, 124), (side * 74, 112)]
        fin.append((side * 40, 100))
        canvas.polygon(smooth_curve(fin, 6, closed=True), RED if side < 0 else DARK_RED)
    canvas.box(0, 110, 62, 24, (120, 124, 176), 7)
    body = [(0, -142), (34, -104), (60, -40), (64, 30), (46, 92), (22, 106)]
    body += [(-x, y) for x, y in reversed(body[1:])]
    outline = smooth_curve(body, 8, closed=True)
    canvas.polygon(outline, METAL)

    def inside(points, color) -> None:
        canvas.polygon(points, color, outlined=False)

    shade = [(0, -138), (34, -104), (60, -40), (64, 30), (46, 92), (22, 104)]
    shade += [(34, 60), (42, 0), (34, -60)]
    inside(smooth_curve(shade, 8, closed=True), METAL_SHADE)
    nose = [point for point in outline if point[1] < -84]
    inside(nose, RED)
    dark = [(x, y) for x, y in nose if x >= 4] + [(18, -86), (8, -120)]
    inside(dark, DARK_RED)
    canvas.ellipse(-14, -108, 9, 24, (255, 180, 190), 25, outlined=False)
    for x, y in ((-42, 66), (-20, 76), (0, 79), (20, 76), (42, 66)):  # Rivets
        canvas.ellipse(x, y, 8, 8, (164, 172, 226), outlined=False)
    canvas.ellipse(0, -12, 94, 94, YELLOW)
    canvas.ellipse(0, -12, 78, 78, (54, 70, 168), outlined=False)
    window = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
    scene = Canvas(*ROCKET_SIZE)
    _draw_cat(scene, 0, -2, mood)
    mask = Canvas(*ROCKET_SIZE)
    mask.ellipse(0, -12, 78, 78, WHITE, outlined=False)
    window.blit(scene.image, (0, 0))
    window.blit(mask.image, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    canvas.image.blit(window, (0, 0))
    points = smooth_curve([(-29, -22), (-22, -36), (-9, -43)], 6)
    draw_stroke(canvas, points, WHITE, 6)
    points = [(x, y + 52) for x, y in star_points(13, 0.5)]
    canvas.polygon(points, YELLOW, outlined=False)
    return canvas.get()


# Planets


def _draw_planet_face(canvas: Canvas, mood: str, scale: float) -> None:
    for side in (-1, 1):
        x = side * 34 * scale
        if mood == BLINK:  # Asleep
            points = [(x - 14 * scale, 0), (x, 8 * scale), (x + 14 * scale, 0)]
            draw_stroke(canvas, smooth_curve(points, 6), INK, 6 * scale)
        elif mood == HAPPY:
            points = [(x - 14 * scale, 4), (x, -11 * scale), (x + 14 * scale, 4)]
            draw_stroke(canvas, smooth_curve(points, 6), INK, 7 * scale)
        else:
            canvas.ellipse(x, 0, 22 * scale, 29 * scale, INK, outlined=False)
            canvas.ellipse(
                x - 4 * scale, -6 * scale, 9 * scale, 10 * scale, WHITE, 0, 0
            )
            canvas.ellipse(x + 4 * scale, 7 * scale, 5 * scale, 5 * scale, WHITE, 0, 0)
        cheek = side * 58 * scale, 22 * scale
        canvas.ellipse(*cheek, 27 * scale, 17 * scale, PINK, outlined=False)
    if mood == HAPPY:
        mouth = [(-20 * scale, 20 * scale), (20 * scale, 20 * scale)]
        mouth += [(13 * scale, 38 * scale), (0, 44 * scale), (-13 * scale, 38 * scale)]
        canvas.polygon(mouth, (164, 40, 92), outlined=False)
        canvas.ellipse(0, 37 * scale, 18 * scale, 10 * scale, PINK, outlined=False)
    else:
        points = [(-12 * scale, 24 * scale), (0, 32 * scale), (12 * scale, 24 * scale)]
        draw_stroke(canvas, smooth_curve(points, 6), INK, 5 * scale)


def _stripes(canvas: Canvas, radius: float) -> None:
    for y, height, color in (
        (-62, 26, (255, 190, 120)),
        (-22, 18, (255, 226, 150)),
        (40, 30, (255, 176, 112)),
        (84, 22, (255, 226, 150)),
    ):
        canvas.ellipse(0, y, 2.3 * radius, height, color, outlined=False)


def _sprinkles(canvas: Canvas, radius: float) -> None:
    """Like a doughnut"""
    icing = []
    for step in range(24):
        angle = math.pi * step / 12
        length = radius * (0.86 + 0.07 * math.sin(6 * angle))
        icing.append((length * math.cos(angle), length * math.sin(angle) - 8))
    canvas.polygon(smooth_curve(icing, 4, closed=True), (255, 122, 190), outlined=False)
    generator = random.Random(3)
    colors = (YELLOW, CYAN, WHITE, (150, 255, 170), (170, 130, 255))
    for index in range(26):
        angle = 2.4 * index
        length = radius * (0.45 + 0.34 * (index % 5) / 4)
        x, y = length * math.cos(angle), length * math.sin(angle) - 8
        if abs(x) < 76 and -22 < y < 50:
            continue  # The face
        turn = generator.uniform(0, math.pi)
        dx, dy = 8 * math.cos(turn), 8 * math.sin(turn)
        color = colors[index % len(colors)]
        draw_stroke(canvas, [(x - dx, y - dy), (x + dx, y + dy)], color, 7)


def _continents(canvas: Canvas, radius: float) -> None:
    green = (104, 228, 150)
    for points in (
        [(-110, -50), (-66, -92), (-20, -84), (-30, -50), (-72, -34), (-92, 6)],
        [(40, -104), (94, -70), (112, -24), (74, -34), (52, -64)],
        [(-70, 70), (-22, 58), (36, 72), (22, 104), (-36, 112)],
        [(84, 34), (116, 20), (100, 74), (74, 66)],
    ):
        canvas.polygon(smooth_curve(points, 6, closed=True), green, outlined=False)
    for x, y, width in ((-60, -66, 62), (70, -52, 54), (10, 88, 70)):
        canvas.ellipse(x, y, width, 15, WHITE, outlined=False)
        canvas.ellipse(x + 12, y - 8, width * 0.5, 15, WHITE, outlined=False)


def _craters(canvas: Canvas, radius: float) -> None:
    for x, y, size in (
        (-66, -56, 44),
        (42, -80, 30),
        (84, -20, 36),
        (-88, 26, 28),
        (52, 78, 46),
        (-36, 84, 30),
        (-8, -92, 20),
    ):
        canvas.ellipse(x, y, size, size * 0.9, (132, 112, 232), outlined=False)
        canvas.ellipse(x + 3, y + 3, size * 0.8, size * 0.7, (150, 132, 246), 0, 0)


def _swirls(canvas: Canvas, radius: float) -> None:
    for index in range(7):
        y = -96 + index * 32
        points = [
            (-130 + 20 * i, y + 12 * math.sin(i * 0.9 + index)) for i in range(14)
        ]
        color = (80, 244, 214) if index % 2 else (26, 168, 190)
        draw_stroke(canvas, smooth_curve(points, 5), color, 11)


def _watermelon(canvas: Canvas, radius: float) -> None:
    canvas.ellipse(0, 0, 1.82 * radius, 1.82 * radius, (226, 255, 190), outlined=False)
    canvas.ellipse(0, 0, 1.68 * radius, 1.68 * radius, (255, 96, 120), outlined=False)
    for index in range(13):
        angle = 2 * math.pi * index / 13
        x, y = 0.66 * radius * math.cos(angle), 0.66 * radius * math.sin(angle)
        canvas.ellipse(x, y, 9, 15, (90, 24, 60), 90 - math.degrees(angle), False)


@dataclass(frozen=True)
class Planet:
    color: Tuple[int, int, int]
    glow: Tuple[int, int, int]
    details: Callable
    ring: bool = False
    sleepy: bool = False


PLANETS = (
    Planet((255, 206, 112), (255, 180, 90), _stripes, ring=True),
    Planet((240, 180, 110), (255, 130, 210), _sprinkles),
    Planet((66, 150, 255), (90, 200, 255), _continents),
    Planet((166, 148, 255), (170, 130, 255), _craters, sleepy=True),
    Planet((34, 204, 206), (60, 255, 220), _swirls),
    Planet((74, 200, 110), (130, 255, 150), _watermelon),
)
PLANET_RADIUS = 122


def create_planet(planet: Planet, happy: bool) -> pygame.Surface:
    width = 430 if planet.ring else 330
    canvas = create_soft_canvas(width, 330, planet.glow)
    radius = PLANET_RADIUS
    for grow, alpha in ((38, 26), (26, 44), (14, 70)):
        size = 2 * radius + grow
        canvas.ellipse(0, 0, size, size, (*planet.glow, alpha), outlined=False)
    ring_colors = ((255, 120, 190), (255, 170, 214), (160, 140, 255))
    if planet.ring:
        _draw_ring(canvas, ring_colors, back=True)
    # The details are cut by the border of the planet
    ball = Canvas(width, 330)
    ball.ellipse(0, 0, 2 * radius, 2 * radius, planet.color, outlined=False)
    planet.details(ball, radius)
    shadow = Canvas(width, 330)
    shadow.ellipse(0, 0, 2 * radius, 2 * radius, (176, 160, 226), outlined=False)
    light = 2 * radius * 0.98
    shadow.ellipse(-14, -16, light, light, WHITE, outlined=False)
    mask = Canvas(width, 330)
    mask.ellipse(0, 0, 2 * radius, 2 * radius, WHITE, outlined=False)
    for image in (shadow.image, mask.image):
        ball.image.blit(image, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    canvas.image.blit(ball.image, (0, 0))
    canvas.ellipse(-58, -84, 46, 22, mix(planet.color, WHITE, 0.75), 35, False)
    if planet.ring:
        _draw_ring(canvas, ring_colors, back=False)
    mood = HAPPY if happy else BLINK if planet.sleepy else WOW
    _draw_planet_face(canvas, mood, 1.15)
    if planet.sleepy:  # Night cap
        cap = [(-88, -84), (-50, -138), (26, -156), (104, -120), (122, -70)]
        cap += [(82, -96), (62, -92), (0, -116)]
        canvas.polygon(smooth_curve(cap, 6, closed=True), (84, 110, 240), False)
        band = smooth_curve([(-92, -80), (-10, -114), (72, -90)], 8)
        draw_stroke(canvas, band, WHITE, 20)
        canvas.ellipse(122, -62, 34, 34, WHITE, outlined=False)
    return canvas.get()


def _draw_ring(canvas: Canvas, colors: Sequence, back: bool) -> None:
    tilt = math.radians(-14)
    for color, size in zip(colors, (196, 176, 158)):
        points = []
        for step in range(41):
            angle = math.pi * step / 40 + (math.pi if back else 0)
            x, y = size * math.cos(angle), size * 0.26 * math.sin(angle) + 22
            points.append(
                (
                    x * math.cos(tilt) - y * math.sin(tilt),
                    x * math.sin(tilt) + y * math.cos(tilt),
                )
            )
        draw_stroke(canvas, points, color, 13)


# Friends


def create_alien(wave: int) -> pygame.Surface:
    """Flying saucer. The alien waves its hands: two images"""
    canvas = create_soft_canvas(300, 250, CYAN)
    green, dark = (140, 246, 130), (80, 196, 110)
    for side in (-1, 1):
        y = -66 - (26 if (side > 0) == bool(wave) else 0)
        points = smooth_curve([(side * 26, -6), (side * 62, -30), (side * 78, y)], 8)
        draw_stroke(canvas, points, dark, 11)
        canvas.ellipse(side * 78, y, 24, 24, green, outlined=False)
    canvas.ellipse(0, -34, 82, 88, green, outlined=False)
    for side in (-1, 1):
        draw_stroke(canvas, [(side * 14, -72), (side * 22, -98)], dark, 6)
        canvas.ellipse(side * 22, -102, 16, 16, YELLOW, outlined=False)
        canvas.ellipse(side * 27, -22, 15, 10, PINK, outlined=False)
    canvas.ellipse(0, -46, 42, 44, WHITE, outlined=False)
    canvas.ellipse(2, -44, 22, 26, INK, outlined=False)
    canvas.ellipse(-3, -50, 9, 9, WHITE, outlined=False)
    points = smooth_curve([(-13, -19), (0, -11), (13, -19)], 6)
    draw_stroke(canvas, points, INK, 5)
    canvas.ellipse(0, 34, 234, 78, (110, 84, 220), outlined=False)
    canvas.ellipse(0, 24, 234, 66, (158, 132, 255), outlined=False)
    canvas.ellipse(0, 14, 150, 32, (206, 190, 255), outlined=False)
    lights = (YELLOW, PINK, CYAN)
    for index in range(7):
        x = (index - 3) * 31
        color = lights[(index + wave) % 3]
        canvas.ellipse(x, 42 - 0.0011 * x * x * 1.3, 17, 17, color, outlined=False)
    return canvas.get()


def create_asteroid(variant: int, dizzy: bool) -> pygame.Surface:
    canvas = create_soft_canvas(190, 190, (150, 130, 190))
    generator = random.Random(variant + 8)
    points = []
    for step in range(9):
        angle = 2 * math.pi * step / 9
        length = 78 * generator.uniform(0.84, 1.08)
        points.append((length * math.cos(angle), length * math.sin(angle)))
    base = ((172, 150, 206), (206, 160, 160))[variant]
    outline = smooth_curve(points, 6, closed=True)
    canvas.polygon(outline, mix(base, INK, 0.35), outlined=False)
    canvas.polygon([(x * 0.9 - 5, y * 0.9 - 6) for x, y in outline], base, False)
    for x, y, size in ((-38, -42, 26), (36, -50, 18), (50, 30, 24), (-42, 46, 20)):
        canvas.ellipse(x, y, size, size, mix(base, INK, 0.2), outlined=False)
    if dizzy:
        for side in (-1, 1):
            for start, end in (((-9, -9), (9, 9)), ((-9, 9), (9, -9))):
                points = [(side * 24 + x, y - 4) for x, y in (start, end)]
                draw_stroke(canvas, points, INK, 6)
        canvas.ellipse(0, 24, 20, 16, INK, outlined=False)
    else:
        _draw_planet_face(canvas, WOW, 0.7)
    return canvas.get()


def create_bird(wing: int) -> pygame.Surface:
    """Flying to the right, 3 positions of the wing"""
    canvas = create_soft_canvas(170, 150, (90, 190, 255))
    blue = (70, 150, 250)
    canvas.polygon([(-44, 4), (-82, -16), (-78, 20)], mix(blue, INK, 0.2), False)
    canvas.ellipse(0, 6, 102, 82, blue, outlined=False)
    canvas.ellipse(8, 22, 70, 46, (214, 240, 255), outlined=False)
    canvas.polygon([(46, -4), (74, 6), (46, 16)], YELLOW, outlined=False)
    canvas.ellipse(28, -8, 15, 20, INK, outlined=False)
    canvas.ellipse(25, -13, 6, 7, WHITE, outlined=False)
    canvas.ellipse(20, 12, 17, 10, PINK, outlined=False)
    tip = (-52, 20, 50)[wing] * 1.1
    feathers = [(-30, 0), (-40, tip * 0.6), (-28, tip), (-4, tip * 0.7), (8, 0)]
    canvas.polygon(smooth_curve(feathers, 6, closed=True), (40, 104, 220), False)
    return canvas.get()


def create_puff(size: int, color) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, color)
    canvas.ellipse(0, 0, size - 2, size - 2, mix(color, INK, 0.14), outlined=False)
    light = size * 0.78
    canvas.ellipse(-size * 0.06, -size * 0.08, light, light, color, outlined=False)
    return canvas.get()


# Landscape


def create_ground() -> pygame.Surface:
    """The garden where the rocket is waiting. Its platform is in the middle"""
    grass = (135, 222, 144)
    canvas = create_soft_canvas(720, 840, grass, offset=(0, -160))
    canvas.box(0, 440, 720, 300, grass, 0, outlined=False)
    for x, y, size, color in (
        (-250, 190, 560, (120, 206, 160)),
        (260, 200, 600, (104, 196, 156)),
        (0, 330, 1100, (112, 216, 124)),
    ):
        canvas.ellipse(x, y, size, size * 0.62, color, outlined=False)
        canvas.ellipse(x - 12, y + 12, size, size * 0.62, mix(color, WHITE, 0.16), 0, 0)
    for x, y, scale in (
        (-292, 24, 1.0),
        (-206, 56, 0.72),
        (288, 34, 1.1),
        (206, 62, 0.7),
    ):
        canvas.box(x, y + 26 * scale, 16 * scale, 66 * scale, (164, 112, 92), 5, False)
        for dx, dy, size in ((-28, -26, 66), (28, -26, 66), (0, -58, 76), (0, -22, 62)):
            color = (52, 168, 124)
            canvas.ellipse(
                x + dx * scale, y + dy * scale, size * scale, size * scale, color, 0, 0
            )
        canvas.ellipse(
            x - 12 * scale, y - 66 * scale, 40 * scale, 30 * scale, (96, 206, 146), 0, 0
        )
    generator = random.Random(5)
    for _ in range(64):
        x, y = generator.uniform(-340, 340), generator.uniform(150, 540)
        color = generator.choice((WHITE, PINK, YELLOW, (255, 170, 120)))
        for dx, dy in ((-6, 0), (6, 0), (0, -6), (0, 6)):
            canvas.ellipse(x + dx, y + dy, 9, 9, color, outlined=False)
        canvas.ellipse(x, y, 7, 7, (255, 190, 60), outlined=False)
    canvas.ellipse(0, 128, 330, 70, (126, 120, 190), outlined=False)
    canvas.ellipse(0, 116, 330, 66, (196, 196, 236), outlined=False)
    canvas.ellipse(0, 114, 250, 46, (150, 148, 210), outlined=False)
    for index in range(10):
        angle = math.pi * (0.06 + 0.88 * index / 9)
        x, y = 148 * math.cos(angle), 118 + 27 * math.sin(angle)
        color = YELLOW if index % 2 else RED
        canvas.ellipse(x, y, 17, 13, color, outlined=False)
    return canvas.get()


SKY = (  # From the top of the travel to the ground
    (18, 6, 62),
    (40, 12, 104),
    (16, 14, 78),
    (8, 12, 58),
    (14, 20, 88),
    (34, 34, 140),
    (62, 72, 200),
    (70, 130, 242),
    (104, 176, 255),
    (146, 210, 255),
    (186, 232, 255),
)


def create_sky(width: int, height: int, zoom: float) -> pygame.Surface:
    """Very tall: from the blue sky, at the bottom, to the nebulas"""
    generator = random.Random(12)
    image = vertical_gradient(width, height, SKY)
    _add_nebulas(image, generator)
    for index in range(1100):
        ratio = generator.random() ** 1.15 * 0.66
        y = ratio * height
        bright = 1 - max(0.0, ratio - 0.42) / 0.24
        x = generator.uniform(0, width)
        size = generator.choice((1, 1, 1.4, 1.8, 2.6)) * zoom
        color = generator.choice((WHITE, WHITE, (190, 226, 255), (255, 214, 240)))
        far = image.get_at((int(x), int(y)))
        color = mix(far, color, bright * generator.uniform(0.35, 1.0))
        pygame.draw.circle(image, color, (x, y), size)
        if index % 28 == 0 and bright > 0.5:  # Bright ones, with a cross
            for dx, dy in ((9, 0), (0, 9)):
                start = x - dx * zoom, y - dy * zoom
                pygame.draw.line(image, color, start, (x + dx * zoom, y + dy * zoom))
    return image


def _add_nebulas(image: pygame.Surface, generator: random.Random) -> None:
    """Soft lights: drawn in a small image"""
    width, height = image.get_size()
    scale = 12
    small = pygame.Surface((width // scale + 1, height // scale + 1))
    unit = width / scale
    clouds = (
        (0.06, 0.3, (120, 20, 110)),
        (0.1, 0.8, (30, 60, 150)),
        (0.17, 0.5, (130, 30, 90)),
        (0.24, 0.15, (20, 90, 130)),
        (0.31, 0.85, (90, 24, 130)),
        (0.39, 0.3, (20, 60, 130)),
        (0.47, 0.7, (80, 30, 120)),
    )
    for level, x, color in clouds:
        for _ in range(26):
            blob = pygame.Surface((unit, unit))
            size = unit * generator.uniform(0.12, 0.34)
            tint = [int(c * 0.034) for c in color]
            for step in range(4):
                circle = pygame.Surface(blob.get_size())
                pygame.draw.circle(
                    circle, tint, (unit / 2, unit / 2), size * (1 - 0.2 * step)
                )
                blob.blit(circle, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            left = (x - 0.5) * unit + generator.gauss(0, 0.26) * unit
            top = level * height / scale - unit / 2 + generator.gauss(0, 0.16) * unit
            small.blit(blob, (left, top), special_flags=pygame.BLEND_RGB_ADD)
    for _ in range(2):  # Smoother
        half = pygame.transform.smoothscale_by(small, 0.5)
        small = pygame.transform.smoothscale(half, small.get_size())
    light = pygame.transform.smoothscale(small, (width, height))
    image.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


# Constellations


@dataclass(frozen=True)
class Constellation:
    """The points of the outline, then the eyes. From -1 to 1"""

    outline: Sequence[Tuple[float, float]]
    eyes: Sequence[Tuple[float, float]]
    nose: Tuple[float, float]
    color: Tuple[int, int, int]
    inside: Sequence[Sequence[Tuple[float, float]]] = ()  # Of the ears
    whiskers: bool = False

    @property
    def points(self) -> List[Tuple[float, float]]:
        return [*self.outline, *self.eyes]


def _mirror(points: Sequence) -> list:
    """Right half, from the top to the bottom, added to the left one"""
    return [*points, *((-x, y) for x, y in reversed(points) if x != 0)]


CONSTELLATIONS = (
    Constellation(  # Cat
        _mirror([(0.3, -0.56), (0.72, -0.98), (0.84, -0.12), (0.62, 0.48), (0, 0.8)]),
        ((-0.36, -0.06), (0.36, -0.06)),
        (0, 0.18),
        (255, 176, 110),
        (((0.46, -0.58), (0.68, -0.8), (0.74, -0.42)),),
        whiskers=True,
    ),
    Constellation(  # Rabbit
        _mirror(
            [
                (0.1, -0.3),
                (0.2, -1.02),
                (0.5, -1.0),
                (0.44, -0.3),
                (0.66, 0.2),
                (0.46, 0.62),
                (0, 0.78),
            ]
        ),
        ((-0.27, 0.12), (0.27, 0.12)),
        (0, 0.3),
        (255, 150, 210),
        (((0.22, -0.4), (0.27, -0.88), (0.42, -0.88), (0.36, -0.38)),),
    ),
    Constellation(  # Bear
        _mirror(
            [(0.3, -0.66), (0.5, -0.95), (0.84, -0.9), (0.86, -0.5)]
            + [(0.9, 0.06), (0.58, 0.58), (0, 0.76)]
        ),
        ((-0.33, -0.06), (0.33, -0.06)),
        (0, 0.2),
        (130, 220, 255),
        (((0.5, -0.66), (0.58, -0.8), (0.74, -0.78), (0.74, -0.6)),),
    ),
)


def create_animal(shape: Constellation, radius: float, awake: bool) -> pygame.Surface:
    """Drawing made of light which appears behind the constellation"""
    size = int(2.5 * radius)
    canvas = create_soft_canvas(size, size, shape.color)

    def place(points):
        return [(x * radius, y * radius) for x, y in points]

    outline = smooth_curve(place(shape.outline), 10, closed=True)
    for width, alpha in ((0.2, 30), (0.13, 50), (0.07, 90)):
        draw_stroke(
            canvas, outline + outline[:1], (*shape.color, alpha), width * radius
        )
    canvas.polygon(outline, (*mix(shape.color, INK, 0.3), 235), outlined=False)
    light = [(x * 0.9, y * 0.9 - 0.02 * radius) for x, y in outline]
    canvas.polygon(light, (*mix(shape.color, INK, 0.08), 240), outlined=False)
    for ear in shape.inside:
        for side in (-1, 1):
            points = place([(side * x, y) for x, y in ear])
            points = smooth_curve(points, 6, closed=True)
            canvas.polygon(points, mix(PINK, WHITE, 0.3), outlined=False)
    x, y = place([shape.nose])[0]
    unit = radius / 100
    canvas.ellipse(x, y + 12 * unit, 62 * unit, 42 * unit, (255, 246, 240), 0, False)
    for side in (-1, 1):
        cheek = x + side * 50 * unit, y + 4 * unit
        canvas.ellipse(*cheek, 24 * unit, 15 * unit, (255, 120, 170), outlined=False)
        if shape.whiskers:
            for dy in (-4, 6, 16):
                start = x + side * 36 * unit, y + (9 + dy * 0.5) * unit
                end = x + side * 74 * unit, y + (6 + dy * 1.4) * unit
                draw_stroke(canvas, [start, end], WHITE, 2.4 * unit)
    canvas.ellipse(x, y, 17 * unit, 12 * unit, (210, 60, 110), outlined=False)
    draw_stroke(canvas, _cat_smile(x, y + 9 * unit, 13 * unit), INK, 3.6 * unit)
    for x, y in place(shape.eyes):
        if awake:
            canvas.ellipse(x, y, 20 * unit, 27 * unit, INK, outlined=False)
            canvas.ellipse(x - 4 * unit, y - 6 * unit, 9 * unit, 9 * unit, WHITE, 0, 0)
            canvas.ellipse(x + 3 * unit, y + 6 * unit, 5 * unit, 5 * unit, WHITE, 0, 0)
        else:
            arc = [(x - 11 * unit, y), (x, y + 6 * unit), (x + 11 * unit, y)]
            draw_stroke(canvas, smooth_curve(arc, 6), INK, 4 * unit)
    return canvas.get()


def create_lens(radius: int) -> pygame.Surface:
    """Piece of night sky where the constellation is drawn"""
    size = 2 * radius + 26
    canvas = create_soft_canvas(size, size, YELLOW)
    canvas.ellipse(0, 0, size - 2, size - 2, INK, outlined=False)
    canvas.ellipse(0, 0, size - 10, size - 10, YELLOW, outlined=False)
    canvas.ellipse(-2, -3, size - 18, size - 18, (255, 240, 170), outlined=False)
    canvas.ellipse(0, 0, 2 * radius, 2 * radius, (18, 16, 74), outlined=False)
    canvas.ellipse(0, 6, 1.9 * radius, 1.84 * radius, (30, 26, 104), outlined=False)
    return canvas.get()

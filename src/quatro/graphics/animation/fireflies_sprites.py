"""Images of the night forest. Everything is drawn in the light, then darkened."""

import math
import random
from typing import Callable, Dict, Optional, Sequence

import pygame

from quatro.graphics.animation.butterfly_sprites import (
    CHEEK,
    DARK_GREEN,
    GREEN,
    INK,
    WHITE,
    Strip,
    create_bud,
    create_flower,
    draw_eyes,
    draw_smile,
    mix,
    smooth_loop,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
NIGHT = (70, 84, 156)  # Multiplies the colors of the sleeping forest
GRAYNESS = 130  # From 0 to 255
ASLEEP, PEEK, AWAKE, WAVE, WAVE_BACK = "asleep", "peek", "awake", "wave", "wave_back"
ANIMAL_SIZE = (280, 284)
# fur, belly and face, ears
ANIMALS = {
    "bunny": ((240, 228, 244), (255, 250, 252), "long"),
    "hedgehog": ((255, 222, 184), (255, 240, 220), "small"),
    "fox": ((250, 146, 72), (255, 244, 228), "pointy"),
    "deer": ((216, 156, 100), (255, 234, 204), "side"),
    "frog": ((136, 214, 104), (214, 244, 170), None),
    "owl": ((176, 136, 206), (246, 226, 240), "tufts"),
    "squirrel": ((186, 110, 86), (255, 226, 196), "tufts"),
    "bear": ((172, 120, 92), (240, 208, 176), "round"),
    "mouse": ((186, 190, 214), (244, 240, 250), "big"),
}
LIGHTS = (
    (255, 214, 90),
    (255, 130, 150),
    (130, 226, 255),
    (170, 240, 130),
    (220, 160, 255),
)


def darken(image: pygame.Surface) -> pygame.Surface:
    """Same picture, at night"""
    dark = image.copy()
    gray = pygame.transform.grayscale(image)
    gray.set_alpha(GRAYNESS)
    dark.blit(gray, (0, 0))
    dark.fill(NIGHT, special_flags=pygame.BLEND_RGB_MULT)
    return dark


# -------------------------------------------------------------------- animals


def _draw_back(canvas: Canvas, name: str, fur, dark) -> None:
    """What is behind the body: tail, spines"""
    if name == "hedgehog":
        spines = (150, 104, 104)
        points = []
        for step in range(34):
            radius = (88, 106)[step % 2]
            direction = Vector(0, 1).rotate(step * 360 / 34)
            points.append((direction.x * radius, 20 + direction.y * radius * 0.94))
        canvas.polygon(points, spines)
        for step in range(15):
            direction = Vector(0, -1).rotate((step - 7) * 17)
            start, end = direction * 78, direction * 92
            start, end = start + Vector(0, 20), end + Vector(0, 20)
            canvas.line(start, end, mix(spines, WHITE, 0.4), 5)
    elif name == "fox":
        tail = [(30, 96), (78, 88), (108, 44), (100, -6), (70, 10), (66, 50)]
        canvas.polygon(smooth_loop(tail), fur)
        tip = [(106, 30), (102, -4), (74, 8), (72, 30), (90, 24)]
        canvas.polygon(smooth_loop(tip), WHITE, outlined=False)
    elif name == "squirrel":
        tail = [
            (24, 104),
            (76, 100),
            (104, 50),
            (96, -20),
            (60, -44),
            (44, -10),
            (62, 30),
        ]
        canvas.polygon(smooth_loop(tail), fur)
        inside = [(44, 90), (72, 82), (88, 44), (82, -6), (66, -22), (74, 30)]
        canvas.polygon(smooth_loop(inside), mix(fur, WHITE, 0.35), outlined=False)
    elif name == "mouse":
        tail = [(30, 100), (72, 104), (96, 76), (84, 50)]
        for start, end in zip(tail, tail[1:]):
            canvas.line(start, end, (240, 170, 180), 8)


def _draw_ears(canvas: Canvas, kind: Optional[str], fur, face) -> None:
    pink = (255, 176, 190)
    for side in (-1, 1):
        if kind == "long":
            canvas.ellipse(side * 26, -94, 30, 84, fur, -side * 10)
            canvas.ellipse(side * 26, -90, 14, 58, pink, -side * 10, outlined=False)
        elif kind == "small":
            canvas.ellipse(side * 48, -56, 26, 26, fur)
        elif kind == "pointy":
            ear = [(side * 16, -76), (side * 52, -116), (side * 62, -50)]
            canvas.polygon(ear, fur)
            inside = [(side * 32, -78), (side * 50, -100), (side * 54, -64)]
            canvas.polygon(inside, (110, 66, 80), outlined=False)
        elif kind == "side":
            canvas.ellipse(side * 66, -62, 54, 26, fur, -side * -18)
            canvas.ellipse(side * 68, -62, 32, 12, pink, -side * -18, outlined=False)
            points = [(side * 20, -80), (side * 30, -112), (side * 46, -122)]
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, INK, 14)
            canvas.line(points[1], (side * 20, -124), INK, 13)
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, (250, 220, 170), 7)
            canvas.line(points[1], (side * 20, -122), (250, 220, 170), 7)
        elif kind == "tufts":
            canvas.polygon([(side * 18, -78), (side * 48, -110), (side * 56, -54)], fur)
        elif kind == "round":
            canvas.ellipse(side * 46, -78, 42, 42, fur)
            canvas.ellipse(side * 46, -76, 22, 22, face, outlined=False)
        elif kind == "big":
            canvas.ellipse(side * 52, -78, 60, 60, fur)
            canvas.ellipse(side * 52, -76, 38, 38, pink, outlined=False)


def _draw_face(canvas: Canvas, name: str, fur, face, pose: str) -> None:
    eyes_y, gap = -40, 26
    if name == "frog":
        eyes_y, gap = -84, 30
        canvas.ellipse(0, -28, 96, 46, mix(fur, face, 0.5), outlined=False)
    elif name == "owl":
        for side in (-1, 1):
            canvas.ellipse(side * 27, -40, 56, 58, face, outlined=False)
    elif name == "fox":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -24, 50, 40, face, outlined=False)
        canvas.ellipse(0, -18, 40, 32, face, outlined=False)
    elif name == "hedgehog":
        canvas.ellipse(0, -34, 100, 74, face, outlined=False)
    else:
        canvas.ellipse(0, -20, 64, 42, face, outlined=False)
    if name == "deer":
        for x, y in ((-10, -76), (8, -70), (-2, -62)):
            canvas.ellipse(x, y, 7, 7, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 43, -20, 20, 13, CHEEK, outlined=False)
    if pose == PEEK:
        pass  # Drawn later, in the light
    elif pose == ASLEEP:
        draw_eyes(canvas, 0, eyes_y, gap, "asleep", 1.25)
    else:
        mood = "awake" if pose == AWAKE else "laugh"
        draw_eyes(canvas, 0, eyes_y, gap, mood, 1.25)
    if name == "owl":
        canvas.polygon([(-10, -32), (10, -32), (0, -14)], (255, 176, 70))
        return
    if name != "frog":
        nose = (240, 110, 130) if name in ("bunny", "mouse") else (70, 40, 60)
        canvas.ellipse(0, -28, 17, 12, nose, outlined=False)
    mood = "asleep" if pose in (ASLEEP, PEEK) else "happy"
    draw_smile(canvas, 0, -19 if name != "frog" else -30, mood, 1.1)


def _draw_arm(canvas: Canvas, side: int, angle: float, fur) -> None:
    """Angle: 0 = down, 180 = up"""
    direction = Vector(0, 1).rotate(-side * angle)
    center = Vector(side * 42, 34) + direction * 26
    canvas.ellipse(*center, 28, 64, fur, side * angle)


def draw_animal(name: str, pose: str) -> pygame.Surface:
    fur, face, ears = ANIMALS[name]
    dark = mix(fur, INK, 0.3)
    canvas = Canvas(*ANIMAL_SIZE, INK, 4, offset=(0, 8))
    _draw_back(canvas, name, fur, dark)
    for side in (-1, 1):  # Feet
        canvas.ellipse(side * 30, 102, 46, 24, fur if name != "owl" else (255, 176, 70))
    canvas.ellipse(0, 54, 98, 108, fur)
    canvas.ellipse(0, 62, 64, 78, face, outlined=False)
    if name == "owl":
        for row in range(3):
            for column in range(3 - row % 2):
                x = (column - 1 + 0.5 * (row % 2)) * 20
                canvas.ellipse(x, 42 + 17 * row, 13, 9, fur, outlined=False)
    waving = {WAVE: 160, WAVE_BACK: 125}.get(pose)
    _draw_arm(canvas, -1, 16 if waving is None else 40, fur)
    _draw_ears(canvas, ears, fur, face)
    if name == "frog":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -82, 48, 48, fur)
    canvas.ellipse(0, -36, 126, 102, fur)
    if name == "frog":
        for side in (-1, 1):
            canvas.ellipse(
                side * 30, -82, 40, 40, mix(fur, WHITE, 0.55), outlined=False
            )
    if waving is None:
        _draw_arm(canvas, 1, 16, fur)
    _draw_face(canvas, name, fur, face, pose)
    if waving is not None:
        direction = Vector(0, 1).rotate(-waving)
        center = Vector(52, 30) + direction * 40
        canvas.ellipse(*center, 30, 84, fur, waving)
        hand = Vector(52, 30) + direction * 74
        canvas.ellipse(*hand, 20, 20, face, outlined=False)
    return canvas.get()


def create_animal(name: str) -> Dict[str, pygame.Surface]:
    """All the poses. The first two are in the dark"""
    images = {pose: draw_animal(name, pose) for pose in (AWAKE, WAVE, WAVE_BACK)}
    images[ASLEEP] = darken(draw_animal(name, ASLEEP))
    peek = darken(draw_animal(name, PEEK))
    eyes = Canvas(*ANIMAL_SIZE, INK, 4, offset=(0, 8))
    y, gap = (-84, 30) if name == "frog" else (-40, 26)
    for side in (-1, 1):  # Shining in the dark
        eyes.ellipse(side * gap, y, 30, 32, (255, 250, 210), outlined=False)
        eyes.ellipse(side * gap, y, 19, 24, INK, outlined=False)
        eyes.ellipse(side * gap + 4, y - 5, 8, 9, WHITE, outlined=False)
    peek.blit(eyes.get(), (0, 0))
    images[PEEK] = peek
    return images


# --------------------------------------------------------------------- things


def create_mushrooms(awake: bool) -> pygame.Surface:
    canvas = Canvas(260, 230, INK, 4, offset=(0, 10))
    for x, y, size, color in (
        (-62, 34, 0.68, (120, 220, 255)),
        (70, 42, 0.6, (255, 200, 90)),
        (4, 0, 1.0, (255, 110, 140)),
    ):
        foot = [(-20, -6), (20, -6), (26, 44), (16, 92), (-16, 92), (-26, 44)]
        foot = [(x + px * size, y + py * size) for px, py in foot]
        canvas.polygon(smooth_loop(foot), (255, 240, 220))
        cap = [(-76, 4), (-62, -46), (0, -84), (62, -46), (76, 4), (0, 16)]
        cap = [(x + px * size, y + py * size) for px, py in cap]
        canvas.polygon(smooth_loop(cap), color)
        for px, py, width in (
            (-34, -34, 24),
            (8, -56, 28),
            (40, -22, 22),
            (-4, -14, 18),
        ):
            dot = x + px * size, y + py * size, width * size, width * 0.8 * size
            canvas.ellipse(*dot, WHITE, outlined=False)
        draw_eyes(
            canvas,
            x,
            y + 34 * size,
            11 * size,
            "awake" if awake else "asleep",
            0.75 * size,
        )
        draw_smile(canvas, x, y + 48 * size, "happy" if awake else "asleep", 0.7 * size)
    return canvas.get()


def create_lantern(color, awake: bool) -> pygame.Surface:
    """Made of paper, with a small face. The cord goes up to the top of the image"""
    canvas = Canvas(150, 220, INK, 4)
    canvas.line((0, -110), (0, -50), INK, 5)
    body = color if awake else mix(color, (150, 150, 170), 0.45)
    light = mix(body, (255, 255, 220), 0.75 if awake else 0.1)
    canvas.ellipse(0, 10, 108, 112, body)
    canvas.ellipse(0, 10, 80, 108, mix(body, light, 0.5), outlined=False)
    canvas.ellipse(0, 10, 46, 106, light, outlined=False)
    for y in (-46, 66):
        canvas.box(0, y, 50, 12, (150, 96, 80), 5)
    for x in (-10, 0, 10):
        canvas.line((x, 74), (x, 96), mix(color, INK, 0.1), 5)
    draw_eyes(canvas, 0, 6, 17, "awake" if awake else "asleep", 1.0)
    draw_smile(canvas, 0, 24, "happy" if awake else "asleep", 0.9)
    return canvas.get()


def create_plant(kind: str, awake: bool) -> pygame.Surface:
    """Flower with a short stem"""
    image = pygame.Surface((250, 330), pygame.SRCALPHA)
    canvas = Canvas(250, 330, mix(DARK_GREEN, INK, 0.5), 4)
    canvas.line((0, -40), (0, 160), mix(DARK_GREEN, INK, 0.5), 20)
    canvas.line((0, -40), (0, 160), GREEN, 11)
    for side in (-1, 1):
        points = [(0, 136), (side * 34, 88), (side * 84, 76), (side * 56, 124)]
        canvas.polygon(smooth_loop(points), GREEN)
    image.blit(canvas.get(), (0, 0))
    flower = create_flower(kind) if awake else create_bud(kind)
    image.blit(flower, flower.get_rect(center=(125, 125 if awake else 112)))
    return image


def create_bulb(color, awake: bool) -> pygame.Surface:
    """Of the garland showing the progress"""
    canvas = Canvas(40, 56, INK, 3)
    canvas.box(0, -16, 14, 12, (120, 90, 100), 3)
    canvas.ellipse(0, 6, 25, 32, color if awake else (112, 118, 156))
    canvas.ellipse(-4, 0, 8, 12, WHITE if awake else (150, 156, 190), 20, False)
    return canvas.get()


def create_firefly(frame: int) -> pygame.Surface:
    """Wings up or down"""
    canvas = Canvas(70, 70, INK, 3)
    for side in (-1, 1):
        angle = -side * (62 if frame else 20)
        wing = (side * 17, -2 if frame else -15)
        canvas.ellipse(*wing, 16, 30, (226, 244, 255), angle)
    canvas.ellipse(0, 9, 24, 30, (255, 240, 96))
    canvas.ellipse(0, 14, 13, 14, (255, 255, 224), outlined=False)
    canvas.ellipse(0, -10, 25, 22, (150, 96, 96))
    draw_eyes(canvas, 0, -10, 6, "awake", 0.42)
    return canvas.get()


def create_orb(color) -> pygame.Surface:
    """Star held by the player"""
    canvas = Canvas(110, 110, mix(color, INK, 0.45), 4)
    points = []
    for step in range(10):
        points.append(Vector(0, -44 if step % 2 == 0 else -22).rotate(36 * step))
    canvas.polygon(points, mix(color, WHITE, 0.25))
    small = [point * 0.62 for point in points]
    canvas.polygon(small, mix(color, WHITE, 0.75), outlined=False)
    return canvas.get()


def create_light_mask(size: int, strength: float = 1.0) -> pygame.Surface:
    """White, its transparency is the one of the light"""
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    mask.fill((255, 255, 255, 0))
    for radius in range(size // 2, 0, -1):
        distance = 2 * radius / size
        light = min(1.0, 1.7 * (1 - distance)) ** 1.3
        color = (255, 255, 255, int(255 * strength * light))
        pygame.draw.circle(mask, color, (size // 2, size // 2), radius)
    return mask


# --------------------------------------------------------------------- forest


def _leaves(strip: Strip, rng, x, y, width, height, color, count: int) -> None:
    """Big mass of leaves, lighter at the top left"""
    for index in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        distance = math.sqrt(rng.random())
        px = x + distance * math.cos(angle) * width / 2
        py = y + distance * math.sin(angle) * height / 2
        light = 0.5 - 0.5 * (py - y) / height - 0.2 * (px - x) / width
        depth = index / count
        tint = mix(
            mix(color, INK, 0.45),
            mix(color, (255, 255, 200), 0.3),
            light * 0.5 + depth * 0.5,
        )
        strip.circle(tint, px, py, rng.uniform(0.6, 1.0) * min(width, height) * 0.17)


def _trunk(strip: Strip, x, width, color, top=0.0, bottom=900.0) -> None:
    for shift, tint in (
        (0, mix(color, INK, 0.3)),
        (-0.16, color),
        (-0.3, mix(color, WHITE, 0.14)),
    ):
        half = width * (0.5 + shift)
        left = x - width / 2
        points = [(left, top), (left + 2 * half * 0.9, top), (left + 2 * half, bottom)]
        strip.polygon(tint, points + [(left - width * 0.1, bottom)])


def _branch(strip: Strip, start, end, width: float, color) -> None:
    start, end = Vector(start), Vector(end)
    middle = (start + end) / 2 + Vector(0, 0.12 * start.distance_to(end))
    for shrink, tint in ((1.0, mix(color, INK, 0.3)), (0.55, color)):
        for step in range(41):
            t = step / 40
            point = start * (1 - t) ** 2 + middle * 2 * t * (1 - t) + end * t * t
            radius = width / 2 * (1 - 0.62 * t) * shrink
            strip.circle(tint, point.x, point.y - (1 - shrink) * width * 0.2, radius)


def _fern(strip: Strip, x, y, size, color) -> None:
    for index in range(7):
        direction = Vector(0, -size).rotate((index - 3) * 24)
        side = direction.rotate(90) * 0.13
        end = Vector(x, y) + direction
        center = Vector(x, y) + direction * 0.5
        tint = mix(color, (255, 255, 190), 0.1 * (index % 3))
        strip.polygon(tint, [(x, y), center + side, end, center - side])


def _grass(strip: Strip, rng, top: Callable, color, count: int, depth: float) -> None:
    for _ in range(count):
        x, deep = rng.uniform(0, WIDTH), rng.uniform(0, depth)
        y = top(x) + deep
        tall, bend = rng.uniform(16, 34) * (1 + deep / 250), rng.uniform(-9, 9)
        tint = mix(color, rng.choice(((255, 255, 160), INK)), rng.uniform(0, 0.28))
        strip.polygon(tint, [(x - 4, y), (x + bend, y - tall), (x + 4, y)])


def _small_flowers(strip: Strip, rng, top: Callable, count: int, depth: float) -> None:
    for _ in range(count):
        x = rng.uniform(0, WIDTH)
        y = top(x) + rng.uniform(20, depth)
        color = rng.choice(
            ((255, 250, 240), (255, 170, 210), (255, 226, 110), (150, 220, 255))
        )
        size = rng.uniform(4, 7)
        for petal in range(5):
            spot = Vector(size, 0).rotate(72 * petal)
            strip.circle(color, x + spot.x, y + spot.y, size * 0.7)
        strip.circle((255, 180, 70), x, y, size * 0.55)


def _start_forest(colors: Sequence, rng, trunks) -> Strip:
    """Sky and trees far away, in the mist"""
    strip = Strip(WIDTH, HEIGHT, 1.5)
    strip.image.blit(vertical_gradient(*strip.image.get_size(), colors), (0, 0))
    mist = colors[2]
    for row, (ratio, count) in enumerate(((0.25, 9), (0.5, 6))):
        for index in range(count):
            x = (index + rng.uniform(0.2, 0.8)) * WIDTH / count
            _trunk(strip, x, rng.uniform(16, 30) * (1 + row), mix(mist, trunks, ratio))
        leaf = mix(mist, (60, 150, 110), ratio + 0.1)
        for index in range(7):
            x = index * 120 + rng.uniform(-20, 20)
            _leaves(strip, rng, x, 70 - 20 * row, 260, 300 - 60 * row, leaf, 22)
    return strip


def _rays(strip: Strip, color) -> None:
    layer = pygame.Surface(strip.image.get_size(), pygame.SRCALPHA)
    zoom = strip.zoom
    for x, width in ((180, 70), (330, 120), (520, 60)):
        points = [(x, 0), (x + width, 0), (x + 2.2 * width - 150, 900), (x - 210, 900)]
        points = [(px * zoom, py * zoom) for px, py in points]
        pygame.draw.polygon(layer, (*color, 34), points)
    strip.image.blit(layer, (0, 0))


def _stones(strip: Strip, places) -> None:
    for x, y, size in places:
        strip.circle((120, 126, 156), x, y, size)
        strip.circle((160, 166, 192), x - size * 0.1, y - size * 0.12, size * 0.84)
        strip.circle((190, 198, 216), x - size * 0.25, y - size * 0.3, size * 0.44)


def _create_clearing() -> Strip:
    rng = random.Random(11)
    colors = (
        (70, 150, 150),
        (110, 200, 170),
        (200, 240, 190),
        (190, 236, 160),
        (120, 190, 120),
    )
    bark = (166, 116, 100)
    strip = _start_forest(colors, rng, (120, 110, 130))
    _rays(strip, (255, 255, 210))
    strip.hill(
        lambda x: 790 + 24 * math.sin(x / 90), ((150, 216, 130), (100, 184, 112))
    )
    for x in range(20, WIDTH, 96):
        _leaves(strip, rng, x, 800, 130, 90, (106, 190, 110), 14)
    _trunk(strip, 60, 110, bark, 0, 1000)
    _trunk(strip, 690, 130, bark, 0, 1010)
    _branch(strip, (70, 560), (330, 555), 44, bark)  # Of the squirrel
    for x, y in ((320, 560), (380, 540), (270, 590)):
        _leaves(strip, rng, x, y, 110, 70, (110, 196, 100), 12)
    for x, width in ((90, 330), (360, 340), (640, 340)):
        _leaves(strip, rng, x, 80, width, 280, (84, 176, 104), 40)

    def front(x):
        return 850 + 22 * math.sin(x / 130 + 1)

    strip.hill(front, ((160, 224, 110), (78, 164, 96)))
    path = [
        (330, 845),
        (400, 845),
        (470, 960),
        (420, 1090),
        (560, 1290),
        (180, 1290),
        (260, 1080),
        (350, 960),
    ]
    strip.polygon((226, 202, 150), smooth_loop(path))
    path = [
        (345, 860),
        (388, 860),
        (440, 965),
        (380, 1090),
        (500, 1290),
        (240, 1290),
        (300, 1080),
        (372, 960),
    ]
    strip.polygon((240, 220, 172), smooth_loop(path))
    _grass(strip, rng, front, (120, 196, 96), 300, 420)
    _small_flowers(strip, rng, front, 40, 400)
    _stones(strip, ((40, 1120, 34), (84, 1140, 22), (660, 940, 26), (440, 1240, 20)))
    for x, y, size in (
        (30, 1010, 90),
        (690, 1150, 110),
        (50, 1260, 120),
        (620, 1270, 90),
    ):
        _fern(strip, x, y, size, (70, 170, 110))
    return strip


def _create_pond() -> Strip:
    rng = random.Random(23)
    colors = (
        (76, 100, 176),
        (120, 150, 214),
        (226, 206, 236),
        (240, 214, 220),
        (150, 190, 200),
    )
    bark = (150, 112, 128)
    strip = _start_forest(colors, rng, (110, 100, 150))
    _rays(strip, (255, 236, 255))
    strip.hill(
        lambda x: 770 + 20 * math.sin(x / 80 + 2), ((140, 206, 150), (96, 180, 130))
    )
    for x in range(0, WIDTH + 60, 104):
        _leaves(strip, rng, x, 770, 130, 100, (110, 186, 150), 14)
    _trunk(strip, 700, 120, bark, 0, 940)
    _trunk(strip, 20, 120, bark, 0, 940)
    _branch(strip, (20, 330), (420, 320), 46, bark)  # Of the lanterns
    _branch(strip, (710, 300), (470, 330), 42, bark)
    for x, width in ((80, 340), (370, 360), (650, 340)):
        _leaves(strip, rng, x, 80, width, 280, (110, 150, 190), 40)
    for x, y in ((420, 320), (280, 345), (480, 318)):
        _leaves(strip, rng, x, y, 110, 60, (130, 170, 200), 12)

    def shore(x):
        return 870 + 16 * math.sin(x / 110)

    strip.hill(shore, ((150, 220, 130), (90, 176, 116)))
    _grass(strip, rng, shore, (120, 200, 120), 130, 60)
    _small_flowers(strip, rng, shore, 16, 60)
    # Water, lighter in the middle
    water = [
        (-60, 990),
        (120, 940),
        (360, 930),
        (600, 940),
        (790, 985),
        (800, 1400),
        (-80, 1400),
    ]
    for index in range(12):
        ratio = index / 11
        points = [
            (360 + (x - 360) * (1 - 0.03 * index), y + 9 * index)
            for x, y in smooth_loop(water)
        ]
        color = mix((226, 244, 236), (70, 160, 200), min(1.0, 3 * ratio))
        strip.polygon(mix(color, (150, 220, 236), ratio * 0.6), points)
    for _ in range(34):
        x, y = rng.uniform(40, 680), rng.uniform(990, 1260)
        half = rng.uniform(16, 60)
        points = [(x - half, y), (x, y - 3), (x + half, y), (x, y + 3)]
        strip.polygon((214, 246, 250), points)
    for x, y, size in (
        (205, 1152, 92),
        (520, 1180, 84),
        (660, 1080, 40),
        (380, 1040, 34),
        (60, 1230, 54),
        (350, 1240, 44),
    ):
        for shift, color in ((7, (50, 130, 120)), (0, (110, 200, 120))):
            points = [Vector(size, 0).rotate(angle) for angle in range(-60, 271, 15)]
            points = [(x + p.x, y + shift + p.y * 0.34) for p in points] + [
                (x, y + shift)
            ]
            strip.polygon(color, points)
        strip.polygon(
            (150, 224, 140),
            [(x + 0.7 * (p[0] - x), y + 0.7 * (p[1] - y)) for p in points[:-1]],
        )
    for x, y in ((36, 1010), (76, 1020), (668, 1010), (700, 1030), (630, 990)):  # Reeds
        for lean in (-14, 4, 20):
            strip.polygon((96, 180, 120), [(x - 5, y), (x + lean, y - 120), (x + 5, y)])
        strip.polygon(
            (120, 150, 90), [(x - 2, y), (x - 2, y - 130), (x + 2, y - 130), (x + 2, y)]
        )
        for step in range(8):
            strip.circle((170, 110, 90), x, y - 126 - 5 * step, 8)
    _stones(strip, ((310, 950, 24), (350, 958, 18), (460, 946, 22), (130, 960, 20)))
    return strip


def _create_great_tree() -> Strip:
    rng = random.Random(37)
    colors = (
        (46, 52, 130),
        (90, 84, 176),
        (190, 140, 206),
        (246, 190, 190),
        (150, 170, 150),
    )
    bark = (176, 120, 110)
    strip = Strip(WIDTH, HEIGHT, 1.5)
    strip.image.blit(vertical_gradient(*strip.image.get_size(), colors), (0, 0))
    for _ in range(90):
        x, y = rng.uniform(0, WIDTH), rng.uniform(0, 700)
        strip.circle((255, 250, 226), x, y, rng.uniform(1, 3))
    for step in range(24):  # Huge moon behind the tree
        glow = mix((126, 96, 176), (255, 226, 200), (step / 23) ** 2)
        strip.circle(glow, 360, 560, 372 - 3.4 * step)
    strip.circle((255, 244, 208), 360, 560, 290)
    for x, y, size in (
        (150, 480, 40),
        (212, 640, 28),
        (560, 430, 30),
        (590, 620, 44),
        (500, 720, 24),
    ):
        strip.circle((250, 228, 180), x, y, size)
    for row, ratio in enumerate((0.3, 0.55)):  # Forest far away
        color = mix((190, 150, 206), (60, 110, 130), ratio)
        for index in range(13):
            x = index * 62 + rng.uniform(-14, 14)
            top = 760 + 60 * row + rng.uniform(-50, 50)
            for level in range(4):
                y = top + level * 44
                half = 22 + 11 * level
                strip.polygon(
                    color, [(x, y - 34), (x + half, y + 48), (x - half, y + 48)]
                )
        strip.polygon(
            color, [(0, 900 + 40 * row), (720, 900 + 40 * row), (720, 1000), (0, 1000)]
        )
    for x, y, width, height in (
        (150, 250, 400, 330),
        (570, 240, 400, 330),
        (360, 150, 560, 320),
    ):
        _leaves(strip, rng, x, y, width, height, (150, 90, 170), 44)
    # Trunk, with its roots
    trunk = [
        (262, 300),
        (458, 300),
        (470, 700),
        (500, 920),
        (610, 1010),
        (110, 1010),
        (220, 920),
        (250, 700),
    ]
    strip.polygon(mix(bark, INK, 0.35), trunk)
    strip.polygon(
        bark,
        [
            (270, 300),
            (420, 300),
            (430, 700),
            (440, 920),
            (480, 1010),
            (150, 1010),
            (236, 920),
            (264, 700),
        ],
    )
    for x in (290, 330, 395):
        for index in range(9):
            y = 380 + index * 66 + rng.uniform(-12, 12)
            bend = rng.uniform(-8, 8)
            points = [
                (x - 3, y),
                (x + bend, y + 24),
                (x - 1, y + 50),
                (x + bend + 5, y + 24),
            ]
            strip.polygon(mix(bark, INK, 0.28), points)
    for start, end, width in (
        ((300, 600), (70, 560), 66),
        ((430, 590), (660, 540), 66),
        ((310, 360), (80, 260), 60),
        ((420, 350), (650, 240), 60),
    ):
        _branch(strip, start, end, width, bark)
    hollow = [
        (360, 440),
        (436, 500),
        (446, 600),
        (400, 676),
        (320, 676),
        (274, 600),
        (284, 500),
    ]
    strip.polygon(mix(bark, INK, 0.5), smooth_loop(hollow))
    hollow = [(360 + (x - 360) * 0.84, 560 + (y - 560) * 0.86) for x, y in hollow]
    strip.polygon((86, 52, 84), smooth_loop(hollow))
    # Small house between the roots
    for grow, color in ((14, (110, 70, 84)), (0, (236, 110, 110))):
        strip.circle(color, 360, 880, 50 + grow)
        box = [
            (310 - grow, 880),
            (410 + grow, 880),
            (410 + grow, 990),
            (310 - grow, 990),
        ]
        strip.polygon(color, box)
    strip.circle((255, 226, 130), 360, 876, 26)
    strip.polygon((110, 70, 84), [(358, 850), (362, 850), (362, 902), (358, 902)])
    strip.polygon((110, 70, 84), [(334, 874), (386, 874), (386, 878), (334, 878)])
    strip.circle((255, 226, 130), 394, 936, 7)
    for x, y in ((268, 800), (448, 806)):
        strip.circle((110, 70, 84), x, y, 30)
        strip.circle((255, 226, 130), x, y, 21)
        strip.polygon(
            (110, 70, 84),
            [(x - 2, y - 22), (x + 2, y - 22), (x + 2, y + 22), (x - 2, y + 22)],
        )
    for x, y, width, height in (
        (70, 200, 320, 260),
        (650, 190, 320, 260),
        (360, 120, 420, 250),
        (360, 290, 220, 130),
        (40, 520, 180, 110),
        (690, 500, 180, 110),
    ):
        _leaves(strip, rng, x, y, width, height, (236, 130, 180), 34)
    for _ in range(90):  # Blossoms
        x, y = rng.uniform(0, WIDTH), rng.uniform(10, 300)
        strip.circle((255, 214, 232), x, y, rng.uniform(4, 8))

    def front(x):
        return 975 + 14 * math.sin(x / 90)

    strip.hill(front, ((150, 216, 130), (76, 150, 110)))
    _grass(strip, rng, front, (120, 196, 110), 240, 290)
    _small_flowers(strip, rng, front, 46, 280)
    for x, y, size in ((20, 1240, 120), (700, 1250, 120)):
        _fern(strip, x, y, size, (80, 170, 130))
    return strip


def create_forest(place: int) -> pygame.Surface:
    """In the light. Opaque"""
    create = (_create_clearing, _create_pond, _create_great_tree)[place]
    return create().image

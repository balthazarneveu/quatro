"""Images of the garden party: the kitten of the player, its friends, the lion, the garden."""

import math
import random
from functools import lru_cache
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.graphics.animation.butterfly_sprites import (
    CHEEK,
    INK,
    WHITE,
    draw_eyes,
    draw_smile,
    mix,
    smooth_loop,
)
from quatro.graphics.animation.fireflies_sprites import ANIMALS
from quatro.graphics.canvas import Canvas, vertical_gradient

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
BACK, FACE, LAUGH, WATCH = "back", "face", "laugh", "watch"
DOWN, UP = 0, 1  # Arms
SIZE = (230, 290)  # Of the dancers. The feet are at FEET
FEET = 126  # Below the center of the image
SHOULDER = (40, 26)  # Of the kitten, from the center of the image
ARM_LENGTH = 74
ARM_STEP = 4  # degrees
SIZE_STEP = 1.03  # The pictures are resized by steps of 3%
KITTEN = "kitten"
COLORS = {KITTEN: ((255, 196, 112), (255, 244, 222), "pointy"), **ANIMALS}
GUESTS = ("bunny", "frog", "bear", "mouse", "fox", "deer", "hedgehog", "squirrel")
GUESTS += ("owl", "bunny", "frog", "bear")
LION_SIZE = (360, 380)
FUR, FUR_LIGHT, MANE = (255, 206, 110), (255, 238, 196), (240, 138, 50)
# Multiplies the colors when the music stops
COLD = (104, 138, 236)
PARTY = ((255, 96, 120), (255, 200, 60), (90, 200, 250), (150, 220, 100))
PARTY += ((200, 140, 250),)


def freeze(image: pygame.Surface, grayness: int = 90) -> pygame.Surface:
    """Same picture, in the cold blue light of the silence"""
    cold = image.copy()
    gray = pygame.transform.grayscale(image)
    gray.set_alpha(grayness)
    cold.blit(gray, (0, 0))
    cold.fill(COLD, special_flags=pygame.BLEND_RGB_MULT)
    return cold


def petrify(image: pygame.Surface, light=(255, 255, 255)) -> pygame.Surface:
    """Marble statue"""
    marble = pygame.transform.grayscale(image)
    marble.fill((150, 156, 170), special_flags=pygame.BLEND_RGB_MULT)
    marble.fill((84, 92, 104), special_flags=pygame.BLEND_RGB_ADD)
    marble.fill(light, special_flags=pygame.BLEND_RGB_MULT)
    return marble


def gild(image: pygame.Surface) -> pygame.Surface:
    """Golden statue"""
    gold = pygame.transform.grayscale(image)
    gold.fill((150, 128, 84), special_flags=pygame.BLEND_RGB_MULT)
    gold.fill((118, 74, 0), special_flags=pygame.BLEND_RGB_ADD)
    return gold


# -------------------------------------------------------------------- dancers


def _draw_ears(canvas: Canvas, kind, fur, inside) -> None:
    """inside: color, same as the fur when seen from behind"""
    for side in (-1, 1):
        if kind == "long":
            canvas.ellipse(side * 26, -94, 30, 84, fur, -side * 10)
            canvas.ellipse(side * 26, -90, 14, 58, inside, -side * 10, outlined=False)
        elif kind == "small":
            canvas.ellipse(side * 48, -56, 26, 26, fur)
        elif kind == "pointy":
            ear = [(side * 14, -76), (side * 50, -118), (side * 62, -50)]
            canvas.polygon(ear, fur)
            ear = [(side * 30, -78), (side * 47, -100), (side * 53, -64)]
            canvas.polygon(ear, inside, outlined=False)
        elif kind == "side":
            canvas.ellipse(side * 66, -62, 54, 26, fur, side * 18)
            canvas.ellipse(side * 68, -62, 32, 12, inside, side * 18, outlined=False)
            horn = [(side * 20, -80), (side * 30, -112), (side * 46, -122)]
            for width, color in ((14, INK), (7, (250, 220, 170))):
                canvas.line(horn[0], horn[1], color, width)
                canvas.line(horn[1], horn[2], color, width)
                canvas.line(horn[1], (side * 20, -123), color, width)
        elif kind == "tufts":
            ear = [(side * 18, -78), (side * 48, -110), (side * 56, -54)]
            canvas.polygon(ear, fur)
        elif kind == "round":
            canvas.ellipse(side * 46, -78, 42, 42, fur)
            canvas.ellipse(side * 46, -76, 22, 22, inside, outlined=False)
        elif kind == "big":
            canvas.ellipse(side * 52, -78, 60, 60, fur)
            canvas.ellipse(side * 52, -76, 38, 38, inside, outlined=False)


def _draw_tail(canvas: Canvas, name: str, fur, face) -> None:
    """Seen from behind"""
    if name == "bunny":
        canvas.ellipse(0, 88, 36, 34, WHITE)
    elif name in ("fox", "squirrel"):
        points = [(-6, 96), (44, 98), (78, 62), (84, 10), (60, 24), (46, 62), (4, 74)]
        canvas.polygon(smooth_loop(points), fur)
        tip = [(82, 34), (84, 8), (62, 22), (56, 44), (70, 48)]
        canvas.polygon(smooth_loop(tip), face, outlined=False)
    elif name in ("mouse", KITTEN):
        color = (240, 170, 180) if name == "mouse" else fur
        points = [(0, 90), (36, 100), (68, 88), (80, 58), (74, 34)]
        for width, tint in ((23, INK), (15, color)):
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, tint, width)
            for x, y in points:
                canvas.ellipse(x, y, width, width, tint, outlined=False)
    elif name in ("bear", "deer"):
        canvas.ellipse(0, 88, 26, 24, mix(fur, WHITE, 0.4))


def _draw_spines(canvas: Canvas, grow: int = 0) -> None:
    spines = (150, 104, 104)
    points = []
    for step in range(34):
        radius = (70, 86)[step % 2] + grow
        direction = Vector(0, 1).rotate(step * 360 / 34) * radius
        points.append((direction.x, 26 - grow + direction.y))
    canvas.polygon(points, spines)
    for x, y in ((-34, 0), (0, -14), (34, 0), (-46, 36), (-14, 28), (18, 28), (46, 36)):
        canvas.line((x, y), (x * 1.06, y + 16), mix(spines, WHITE, 0.4), 5)
        canvas.line((x * 0.8, y + 42), (x * 0.86, y + 56), mix(spines, WHITE, 0.4), 5)


def _draw_backpack(canvas: Canvas) -> None:
    """The player is easy to recognize"""
    red = (236, 74, 96)
    canvas.box(0, 46, 72, 76, red, 24)
    canvas.box(0, 22, 72, 30, mix(red, WHITE, 0.2), 15)
    points = [
        Vector(0, -19 if step % 2 == 0 else -8.5).rotate(step * 36) + (0, 58)
        for step in range(10)
    ]
    canvas.polygon(points, (255, 220, 90), outlined=False)


def _draw_face(canvas: Canvas, name: str, face, look: str) -> None:
    eyes_y, gap = (-84, 30) if name == "frog" else (-40, 26)
    if name == "owl":
        for side in (-1, 1):
            canvas.ellipse(side * 27, -40, 56, 58, face, outlined=False)
    elif name == "fox":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -24, 50, 40, face, outlined=False)
    elif name == "hedgehog":
        canvas.ellipse(0, -34, 100, 74, face, outlined=False)
    elif name != "frog":
        canvas.ellipse(0, -20, 64, 42, face, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 43, -20, 20, 13, CHEEK, outlined=False)
    draw_eyes(canvas, 0, eyes_y, gap, "laugh" if look == LAUGH else "awake", 1.25)
    if name == "owl":
        canvas.polygon([(-10, -32), (10, -32), (0, -14)], (255, 176, 70))
        return
    if name != "frog":
        pink = name in ("bunny", "mouse", KITTEN)
        nose = (240, 110, 130) if pink else (70, 40, 60)
        canvas.ellipse(0, -28, 17, 12, nose, outlined=False)
    draw_smile(canvas, 0, -30 if name == "frog" else -19, "happy", 1.1)


def draw_arm(canvas: Canvas, side: int, angle: float, fur, paw) -> None:
    """Angle: 0 = down, 180 = up"""
    direction = Vector(0, 1).rotate(-side * angle)
    center = Vector(side * SHOULDER[0], SHOULDER[1]) + direction * 30
    canvas.ellipse(*center, 28, 76, fur, side * angle)
    hand = Vector(side * SHOULDER[0], SHOULDER[1]) + direction * 55
    canvas.ellipse(*hand, 18, 18, paw, outlined=False)


def create_dancer(
    name: str, look: str, arms: Sequence[float] = (), lifted: Optional[int] = None
) -> pygame.Surface:
    """Seen from behind or from the front.

    Args:
        arms: angles on the left then on the right, 0 = down, 180 = up. Empty: no arm
        lifted: foot in the air, 0 = left, 1 = right
    """
    fur, face, ears = COLORS[name]
    canvas = Canvas(*SIZE, INK, 4, offset=(0, 14))
    behind = look == BACK
    foot = (255, 176, 70) if name == "owl" else fur
    for side in (-1, 1):
        if lifted is None:
            canvas.ellipse(side * 27, 102, 44, 24, foot)
        elif (side > 0) == (lifted == 1):  # Bent, on the side
            canvas.ellipse(side * 47, 68, 62, 30, foot, side * 24)
            canvas.ellipse(side * 70, 84, 28, 42, foot, side * -14)
        else:  # Straight, below the body
            canvas.ellipse(side * 12, 92, 32, 46, foot)
            canvas.ellipse(side * 15, 104, 46, 24, foot)
    if not behind:
        _draw_tail(canvas, name, fur, face)
        if name == "hedgehog":
            _draw_spines(canvas, 22)
        for side, angle in zip((-1, 1), arms):
            draw_arm(canvas, side, angle, fur, face)
    canvas.ellipse(0, 54, 98, 108, fur)
    if behind:
        _draw_tail(canvas, name, fur, face)
        if name == KITTEN:
            _draw_backpack(canvas)
        elif name == "hedgehog":
            _draw_spines(canvas)
        else:
            light = mix(fur, WHITE, 0.16)
            canvas.ellipse(-10, 42, 54, 56, light, outlined=False)
        for side, angle in zip((-1, 1), arms):
            draw_arm(canvas, side, angle, fur, face)
    else:
        canvas.ellipse(0, 62, 64, 78, face, outlined=False)
    dark_ear = (110, 66, 80) if name == "fox" else (255, 176, 190)
    _draw_ears(canvas, ears, fur, fur if behind else dark_ear)
    eyelid = mix(fur, WHITE, 0.55)
    if name == "frog":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -82, 48, 48, fur)
    canvas.ellipse(0, -36, 126, 102, fur)
    if name == KITTEN:
        stripe = (232, 146, 70)
        for x in (-20, 0, 20):
            end = -66 if behind else -70
            canvas.line((x, -84 + abs(x) * 0.2), (x * 0.9, end), stripe, 8)
        if behind:
            for side in (-1, 1):
                canvas.line((side * 60, -36), (side * 40, -32), stripe, 8)
                canvas.line((side * 56, -18), (side * 40, -16), stripe, 8)
    if behind:
        canvas.ellipse(-20, -52, 46, 34, mix(fur, WHITE, 0.18), 20, outlined=False)
        return canvas.get()
    if name == "frog":
        for side in (-1, 1):
            canvas.ellipse(side * 30, -82, 40, 40, eyelid, outlined=False)
    _draw_face(canvas, name, face, look)
    return canvas.get()


def create_arm(name: str = KITTEN, length: float = ARM_LENGTH) -> pygame.Surface:
    """Hanging from the center of the image, to be rotated"""
    fur, face, _ = COLORS[name]
    size = round(2 * length) + 42
    canvas = Canvas(size, size, INK, 4)
    canvas.ellipse(0, length / 2 - 6, 30, length + 12, fur)
    canvas.ellipse(0, length - 16, 22, 22, face, outlined=False)
    return canvas.get()


@lru_cache(maxsize=240)
def _turn_arm(image: pygame.Surface, step: int, level: int):
    """Small picture, and its place around the shoulder"""
    turned = pygame.transform.rotozoom(image, step * ARM_STEP, SIZE_STEP**level)
    rect = turned.get_bounding_rect()
    place = Vector(rect.topleft) - Vector(turned.get_rect().center)
    small = turned.subsurface(rect).copy()
    small.set_alpha(255, pygame.RLEACCEL)
    return small, place


def blit_arm(screen, image, shoulder: Vector, angle: float, zoom: float) -> None:
    """image: see create_arm. angle: counterclockwise"""
    level = round(math.log(zoom) / math.log(SIZE_STEP))
    small, place = _turn_arm(image, round(angle / ARM_STEP), level)
    screen.blit(small, shoulder + place)


def create_lion(look: str, arms: int = DOWN, sway: int = 0) -> pygame.Surface:
    """The mane looks like a sun. sway: -1 to 1, tail and mane"""
    canvas = Canvas(*LION_SIZE, INK, 5, offset=(0, 22))
    behind = look == BACK

    def draw_tail():
        tail = [(8, 128), (74, 132), (112, 96), (118 + 12 * sway, 50)]
        for width, tint in ((27, INK), (17, FUR)):
            for start, end in zip(tail, tail[1:]):
                canvas.line(start, end, tint, width)
            for x, y in tail:
                canvas.ellipse(x, y, width, width, tint, outlined=False)
        canvas.ellipse(118 + 14 * sway, 36, 36, 48, MANE, -14 * sway)

    def draw_arms():
        for side in (-1, 1):
            angle = 148 + 10 * sway * side if arms == UP else 20
            direction = Vector(0, 1).rotate(-side * angle)
            center = Vector(side * 58, 54) + direction * 44
            canvas.ellipse(*center, 42, 108, FUR, side * angle)
            hand = Vector(side * 58, 54) + direction * 78
            canvas.ellipse(*hand, 26, 26, FUR_LIGHT, outlined=False)

    if not behind:
        draw_tail()
    for side in (-1, 1):
        canvas.ellipse(side * 42, 142, 70, 34, FUR)
    canvas.ellipse(0, 80, 146, 142, FUR)
    if behind:
        canvas.ellipse(-12, 70, 86, 82, mix(FUR, WHITE, 0.2), outlined=False)
        draw_tail()
    else:
        canvas.ellipse(0, 92, 94, 100, FUR_LIGHT, outlined=False)
    draw_arms()
    turn = 7 * sway
    for radius, width, tint in ((94, 62, MANE), (74, 56, (255, 176, 66))):
        for outlined in (True, False):
            for step in range(12):
                direction = Vector(0, -1).rotate(30 * step + turn)
                x, y = direction * radius * 0.86 + (0, -56)
                angle = -(30 * step + turn)
                canvas.ellipse(x, y, width, width * 1.1, tint, angle, outlined)
            turn = -turn if not outlined else turn
    if behind:
        canvas.ellipse(0, -56, 150, 146, (255, 176, 66), outlined=False)
        for step in range(9):  # Tuft of hair
            direction = Vector(0, -1).rotate(40 * step)
            start, end = direction * 20 + (0, -56), direction * 52 + (0, -56)
            canvas.line(start, end, (240, 150, 54), 6)
        return canvas.get()
    for side in (-1, 1):
        canvas.ellipse(side * 52, -112, 44, 44, FUR)
        canvas.ellipse(side * 52, -110, 24, 24, (255, 176, 150), outlined=False)
    canvas.ellipse(0, -52, 138, 124, FUR)
    for side in (-1, 1):
        canvas.ellipse(side * 18, -28, 48, 38, FUR_LIGHT, outlined=False)
        canvas.ellipse(side * 52, -34, 24, 16, CHEEK, outlined=False)
    canvas.polygon([(-16, -52), (16, -52), (0, -36)], (150, 74, 70), outlined=False)
    mood = "laugh" if look == LAUGH else "awake"
    draw_eyes(canvas, 0, -66, 30, mood, 1.6)
    if look == WATCH:
        draw_smile(canvas, 0, -26, "calm", 1.3)
    else:
        draw_smile(canvas, 0, -30, "happy", 1.6)
    return canvas.get()


# ------------------------------------------------------------------ the garden

HORIZON = 470
PATH_TOP, PATH_BOTTOM = 486, HEIGHT
SKIES = (  # From the dawn to the day
    [(92, 96, 190), (214, 128, 190), (255, 176, 150), (255, 220, 170)],
    [(84, 138, 226), (168, 178, 240), (255, 206, 180), (255, 236, 190)],
    [(64, 158, 240), (128, 206, 250), (206, 236, 250), (255, 246, 214)],
    [(40, 150, 244), (100, 200, 255), (176, 230, 255), (240, 252, 240)],
)
SUNS = (372, 300, 226, 168)  # Height of the sun
LIGHTS = ((224, 190, 226), (246, 222, 224), (255, 248, 236), (255, 255, 255))
NUM_LEVELS = len(SKIES)
FLOWER_COLORS = ((255, 120, 150), (255, 210, 70), (255, 255, 255), (190, 140, 255))
FLOWER_COLORS += ((255, 150, 70), (110, 180, 255))


def depth_scale(y: float) -> float:
    """Of the things standing on the lawn: 1 at the bottom of the screen"""
    return 0.34 + 0.66 * (y - HORIZON) / (HEIGHT - 100 - HORIZON)


def path_half_width(y: float) -> float:
    return 128 * depth_scale(y)


def path_center(y: float) -> float:
    """Gentle curves"""
    ratio = (y - PATH_TOP) / (PATH_BOTTOM - PATH_TOP)
    return WIDTH / 2 + 46 * math.sin(2 * math.pi * ratio) * ratio


def create_sky(level: int) -> pygame.Surface:
    sky = vertical_gradient(WIDTH, HORIZON + 60, SKIES[level])
    center = WIDTH // 2, SUNS[level]
    radius = 126
    for size, alpha in ((3.0, 22), (2.3, 30), (1.75, 46), (1.3, 80)):
        layer = pygame.Surface((WIDTH, HORIZON + 60), pygame.SRCALPHA)
        pygame.draw.circle(layer, (255, 248, 200, alpha), center, radius * size)
        sky.blit(layer, (0, 0))
    canvas = Canvas(2 * radius + 8, 2 * radius + 8)
    canvas.ellipse(0, 0, 2 * radius, 2 * radius, (255, 222, 104), outlined=False)
    canvas.ellipse(0, 0, 1.76 * radius, 1.76 * radius, (255, 236, 150), 0, False)
    canvas.ellipse(0, 0, 1.4 * radius, 1.4 * radius, (255, 246, 196), 0, False)
    sun = canvas.get()
    sky.blit(sun, sun.get_rect(center=center))
    rng = random.Random(4)
    cloud_color = mix(SKIES[level][2], WHITE, 0.75)
    for x, y, scale in ((96, 250, 1.0), (640, 300, 0.9), (600, 190, 0.6)):
        canvas = Canvas(300, 130)
        for shift in (-84, -36, 24, 78):
            size = rng.uniform(70, 110)
            canvas.ellipse(shift, 20, size, size * 0.7, cloud_color, outlined=False)
        canvas.box(0, 36, 250, 26, cloud_color, 13, outlined=False)
        cloud = pygame.transform.smoothscale_by(canvas.get(), scale)
        cloud.set_alpha(220)
        sky.blit(cloud, cloud.get_rect(center=(x, y)))
    return sky


def _draw_hills(image: pygame.Surface) -> None:
    rng = random.Random(8)
    for base, height, color, phase in (
        (418, 34, (150, 206, 190), 0.6),
        (446, 26, (118, 192, 148), 2.4),
    ):
        points = [(0, HORIZON + 30), (WIDTH, HORIZON + 30)]
        for x in range(WIDTH, -1, -12):
            wave = math.sin(x / 105 + phase) + 0.5 * math.sin(x / 47 + 2 * phase)
            points.append((x, base - height * 0.6 * wave))
        pygame.draw.polygon(image, color, points)
    for side in (0, 1):  # Trees on both sides of the garden
        for index in range(7):
            x = index * 38 + rng.uniform(-10, 10)
            x = x if side == 0 else WIDTH - x
            radius = 62 - index * 6 + rng.uniform(-5, 5)
            y = 440 + index * 2
            dark = mix((62, 146, 96), (98, 178, 110), index / 7)
            pygame.draw.circle(image, dark, (x, y), radius)
            light = mix(dark, (190, 226, 120), 0.35)
            pygame.draw.circle(image, light, (x - 9, y - 12), radius * 0.66)


def _draw_lawn(image: pygame.Surface) -> None:
    """Stripes of the mower, in perspective, and the path"""
    top = HORIZON
    image.fill((132, 206, 96), (0, top, WIDTH, HEIGHT - top))
    limits, y = [], float(top)
    while y < HEIGHT:
        limits.append(y)
        y += 14 + 74 * (y - top) / (HEIGHT - top)
    for index, start in enumerate(limits):
        if index % 2:
            end = limits[index + 1] if index + 1 < len(limits) else HEIGHT
            pygame.draw.rect(image, (146, 216, 106), (0, start, WIDTH, end - start + 1))
    rng = random.Random(2)
    for _ in range(420):  # Grass
        x, y = rng.uniform(0, WIDTH), rng.uniform(top + 12, HEIGHT)
        size = 13 * depth_scale(y)
        color = rng.choice(((110, 188, 84), (164, 228, 122)))
        for lean in (-0.5, 0, 0.5):
            end = x + lean * size, y - size
            pygame.draw.line(image, color, (x, y), end, 2)
    left, right, border = [], [], []
    for y in range(PATH_TOP, PATH_BOTTOM + 1, 10):
        center, half = path_center(y), path_half_width(y)
        left.append((center - half, y))
        right.append((center + half, y))
        border.append((center, y, half))
    sand = (250, 228, 180)
    pygame.draw.polygon(image, (214, 188, 138), left + right[::-1])
    inside = [(x + 5, y) for x, y in left] + [(x - 5, y) for x, y in right[::-1]]
    pygame.draw.polygon(image, sand, inside)
    for _ in range(90):  # Flat stones
        y = rng.uniform(PATH_TOP + 10, PATH_BOTTOM)
        scale = depth_scale(y)
        x = path_center(y) + rng.uniform(-0.8, 0.8) * path_half_width(y)
        rect = pygame.Rect(0, 0, rng.uniform(16, 34) * scale, 11 * scale)
        rect.center = x, y
        color = rng.choice(((240, 212, 158), (255, 240, 204)))
        pygame.draw.ellipse(image, color, rect)


def create_table(color) -> pygame.Surface:
    """With a cloth, a cake and lemonade"""
    canvas = Canvas(300, 260, INK, 4, offset=(0, 30))
    for side in (-1, 1):
        canvas.box(side * 92, 70, 14, 60, (176, 112, 76), 4)
    cloth = [(-122, 0), (122, 0), (132, 54), (-132, 54)]
    canvas.polygon(cloth, WHITE)
    for step in range(-5, 6, 2):
        points = [(step * 22 - 11, 1), (step * 22 + 11, 1)]
        points += [(step * 24 + 12, 53), (step * 24 - 12, 53)]
        canvas.polygon(points, color, outlined=False)
    canvas.ellipse(0, 0, 250, 34, mix(color, WHITE, 0.72))
    for y, width, tint in ((-20, 96, (255, 236, 214)), (-52, 66, (255, 170, 190))):
        canvas.box(0, y, width, 34, tint, 10)
        canvas.box(0, y - 11, width, 13, WHITE, 6, outlined=False)
    canvas.line((0, -94), (0, -70), (110, 190, 250), 7)
    canvas.ellipse(0, -102, 12, 18, (255, 200, 70), outlined=False)
    for x in (-88, 86):
        canvas.box(x, -22, 30, 40, (255, 224, 110), 7)
        canvas.box(x, -36, 30, 10, (255, 246, 200), 4, outlined=False)
        canvas.line((x + 4, -38), (x + 14, -62), (255, 110, 130), 5)
    return canvas.get()


def create_balloons(colors) -> pygame.Surface:
    canvas = Canvas(170, 280, INK, 4)
    places = ((-42, -58), (40, -66), (0, -98))
    for x, y in places:
        canvas.line((x, y + 36), (0, 132), (240, 240, 250), 3)
    for (x, y), color in zip(places, colors):
        canvas.ellipse(x, y, 68, 82, color)
        canvas.ellipse(x - 14, y - 18, 15, 24, mix(color, WHITE, 0.7), 24, False)
    return canvas.get()


def create_flower(color) -> pygame.Surface:
    """Simple one, standing in the grass"""
    canvas = Canvas(60, 90, mix(color, INK, 0.6), 2)
    green = (70, 160, 80)
    canvas.line((0, -14), (0, 42), green, 6)
    for side in (-1, 1):
        canvas.ellipse(side * 11, 26, 22, 10, green, side * 24, outlined=False)
    for step in range(6):
        x, y = Vector(0, -13).rotate(60 * step)
        canvas.ellipse(x, y - 18, 17, 21, color, -60 * step)
    heart = (255, 214, 80) if color != FLOWER_COLORS[1] else (200, 120, 50)
    canvas.ellipse(0, -18, 15, 15, heart, outlined=False)
    return canvas.get()


def create_mound() -> pygame.Surface:
    """Small round stage of the lion, covered with flowers"""
    canvas = Canvas(420, 130, mix((96, 176, 84), INK, 0.35), 4)
    canvas.ellipse(0, 18, 390, 84, (112, 192, 90))
    canvas.ellipse(0, 4, 344, 62, (166, 222, 112), outlined=False)
    for step in range(15):
        angle = math.pi * (step + 0.5) / 15
        x, y = 184 * math.cos(angle), 22 + 30 * math.sin(angle)
        color = FLOWER_COLORS[step % len(FLOWER_COLORS)]
        for k in range(5):
            dx, dy = Vector(0, -7).rotate(72 * k)
            canvas.ellipse(x + dx, y + dy, 10, 10, color, outlined=False)
        canvas.ellipse(x, y, 7, 7, (255, 220, 90), outlined=False)
    return canvas.get()


def draw_bunting(image: pygame.Surface, start, end, sag: float, size: float) -> None:
    """Small flags on a rope"""
    start, end = Vector(start), Vector(end)
    count = max(3, round((end - start).length() / (size * 1.25)))
    points = []
    for index in range(count + 1):
        ratio = index / count
        drop = 4 * sag * ratio * (1 - ratio)
        points.append(start + (end - start) * ratio + (0, drop))
    for index, (a, b) in enumerate(zip(points, points[1:])):
        middle = (a + b) / 2
        flag = [a + (b - a) * 0.1, b - (b - a) * 0.1, middle + (0, size)]
        pygame.draw.polygon(image, PARTY[index % len(PARTY)], flag)
    pygame.draw.lines(image, (120, 90, 90), False, points, 3)


def create_garden(level: int, tables: Sequence[pygame.Surface]) -> pygame.Surface:
    """Everything which does not move"""
    image = pygame.Surface((WIDTH, HEIGHT))
    sky = create_sky(level)
    ground = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    _draw_hills(ground)
    _draw_lawn(ground)
    for x, top, bottom in ((54, 420, 660), (WIDTH - 54, 420, 660)):
        pygame.draw.line(ground, (168, 112, 84), (x, top), (x, bottom), 9)
        pygame.draw.circle(ground, (255, 214, 90), (x, top), 10)
    for x, top, bottom in ((214, 400, 500), (WIDTH - 214, 400, 500)):
        pygame.draw.line(ground, (168, 112, 84), (x, top), (x, bottom), 5)
        pygame.draw.circle(ground, (255, 214, 90), (x, top), 6)
    draw_bunting(ground, (54, 424), (214, 402), 22, 24)
    draw_bunting(ground, (WIDTH - 214, 402), (WIDTH - 54, 424), 22, 24)
    draw_bunting(ground, (-30, 380), (54, 424), 12, 30)
    draw_bunting(ground, (WIDTH - 54, 424), (WIDTH + 30, 380), 12, 30)
    for (x, y), table in zip(((118, 700), (606, 706)), tables):
        scaled = pygame.transform.smoothscale_by(table, 0.72)
        shadow = pygame.Surface((230, 50), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (40, 90, 50, 70), shadow.get_rect())
        ground.blit(shadow, shadow.get_rect(center=(x, y)))
        ground.blit(scaled, scaled.get_rect(midbottom=(x, y + 8)))
    ground.fill((*LIGHTS[level], 255), special_flags=pygame.BLEND_RGBA_MULT)
    image.blit(sky, (0, 0))
    image.blit(ground, (0, 0))
    _draw_branch(image, level)
    return image


def _draw_branch(image: pygame.Surface, level: int) -> None:
    """A big tree in the foreground, at the top: it holds the three lanterns"""
    bark, leaf = mix((130, 88, 76), LIGHTS[level], 0.1), (76, 164, 92)
    points = [(-10, 40), (200, 62), (430, 44), (WIDTH + 10, 74)]
    points += [(WIDTH + 10, 42), (430, 24), (200, 38), (-10, 4)]
    pygame.draw.polygon(image, bark, points)
    rng = random.Random(3)
    for layer in range(3):
        tint = mix(leaf, (170, 220, 110), 0.28 * layer)
        tint = [c * light // 255 for c, light in zip(tint, LIGHTS[level])]
        for _ in range(70):
            x = rng.uniform(-20, WIDTH + 20)
            edge = abs(x / WIDTH - 0.5) * 2
            y = rng.uniform(-30, 20 + 66 * edge**2) - 9 * layer
            pygame.draw.circle(image, tint, (x, y), rng.uniform(12, 27))


def create_lantern(color, lit: bool) -> pygame.Surface:
    """Round paper lantern"""
    canvas = Canvas(150, 170, INK, 4)
    if lit:
        for size, alpha in ((146, 40), (124, 60), (106, 90)):
            canvas.ellipse(0, 6, size, size, (*mix(color, WHITE, 0.4), alpha), 0, False)
    body = color if lit else mix(color, (110, 110, 140), 0.55)
    canvas.line((0, -84), (0, -40), (110, 84, 90), 4)
    canvas.ellipse(0, 6, 82, 82, body)
    light = mix(body, WHITE, 0.6 if lit else 0.15)
    canvas.ellipse(0, 6, 50, 80, light, outlined=False)
    canvas.ellipse(0, 6, 18, 80, mix(body, WHITE, 0.9 if lit else 0.25), 0, False)
    for y in (-37, 49):
        canvas.box(0, y, 34, 10, (110, 84, 90), 4)
    return canvas.get()


def create_gramophone() -> pygame.Surface:
    """The music comes from there"""
    canvas = Canvas(190, 230, INK, 4)
    wood = (176, 104, 76)
    canvas.box(0, 84, 120, 46, wood, 8)
    canvas.box(0, 84, 92, 20, mix(wood, WHITE, 0.25), 6, outlined=False)
    canvas.ellipse(0, 58, 104, 20, (70, 60, 90))
    canvas.ellipse(0, 58, 32, 7, (255, 110, 130), outlined=False)
    neck = [(40, 56), (52, 20), (34, -4), (10, -6), (12, 8), (30, 14), (34, 30)]
    canvas.polygon(smooth_loop(neck), (230, 170, 70))
    gold = (255, 204, 90)
    for step in range(9):  # Like a big flower
        x, y = Vector(0, -46).rotate(40 * step) + (-12, -38)
        canvas.ellipse(x, y, 40, 40, gold)
    for step in range(9):
        x, y = Vector(0, -44).rotate(40 * step) + (-12, -38)
        canvas.ellipse(x, y, 40, 40, gold, outlined=False)
    canvas.ellipse(-12, -38, 92, 92, mix(gold, WHITE, 0.35), outlined=False)
    canvas.ellipse(-8, -34, 52, 52, (214, 140, 60), outlined=False)
    canvas.ellipse(-4, -30, 26, 26, (120, 70, 60), outlined=False)
    return canvas.get()


def create_note(color) -> pygame.Surface:
    """Of music"""
    canvas = Canvas(64, 76, INK, 3)
    canvas.line((12, 18), (12, -28), INK, 11)
    canvas.polygon([(10, -32), (28, -20), (28, -4), (10, -16)], color)
    canvas.ellipse(0, 20, 30, 23, color, -20)
    canvas.line((12, 16), (12, -26), color, 5)
    return canvas.get()


def flower_places(count: int) -> List[List[Tuple[float, float, int]]]:
    """Groups of flowers on both sides of the path, from the bottom to the top"""
    rng = random.Random(6)
    groups = []
    for index in range(count):
        near = 1210 - 620 * index / max(count - 1, 1)
        group = []
        for k in range(12):
            y = near + rng.uniform(-60, 60)
            scale = depth_scale(y)
            side = 1 if k % 2 else -1
            away = path_half_width(y) + rng.uniform(10, 120) * scale
            color = rng.randrange(len(FLOWER_COLORS))
            group.append((path_center(y) + side * away, y, color))
        groups.append(sorted(group, key=lambda place: place[1]))
    return groups

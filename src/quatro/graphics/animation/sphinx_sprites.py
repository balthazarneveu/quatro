"""Images of the Sphinx, its pyramids, the painted room, and the kittens."""

import math
import random
from typing import List, Sequence

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.camel_sprites import rgb, shrink
from quatro.graphics.animation.dolphin_sprites import to_surface
from quatro.graphics.animation.race_sprites import WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas
from quatro.graphics.land_painter import create_noise

Color = Sequence[int]
INK = (98, 56, 52)
STONE, PALE, DEEP = (236, 190, 128), (255, 226, 172), (196, 136, 96)
BLUE, GOLD, TEAL, RED = (38, 84, 170), (255, 200, 66), (36, 164, 160), (214, 84, 62)
CREAM = (255, 242, 214)
DARK_EYE, MOUTH, TONGUE = (52, 34, 50), (122, 42, 56), (244, 124, 128)
SLEEP, LOOK, HAPPY, YAWN, WONDER, WINK = range(6)  # Faces
HEAD_SIZE = (430, 480)
BODY_SIZE = (460, 420)
UPPER = 96  # Length of this part of the arms
CAP = 46  # Height of the golden stone at the top of the pyramid
LIMB = 250  # Size of their images: they turn around the middle
APEX, BASE, SLOPE = (360, 64), 905, 0.6  # Of the great pyramid
BANDS = ((690, 850), (490, 650), (270, 450))  # Painted friezes of the room
FLOOR = 1060
BEASTS = ("cat", "ibis", "crocodile", "hippo", "gazelle", "beetle")


def carve(image: pygame.Surface, seed: int, relief=0.16, layers=0.05) -> pygame.Surface:
    """Old stone: grain, horizontal layers, light from the upper left"""
    pixels = pygame.surfarray.array3d(image).swapaxes(0, 1).astype(np.float32)
    alpha = pygame.surfarray.array_alpha(image).swapaxes(0, 1)
    rows, columns = alpha.shape
    rng = np.random.default_rng(seed)
    noise = create_noise(rng, rows, columns, 22)
    grain = rng.normal(size=(rows // 2 + 1, columns // 2 + 1)).astype(np.float32)
    grain = cv2.resize(grain, (columns, rows))
    lines = create_noise(rng, rows, 8, 7)[:, :1] + 0.05 * noise
    small = cv2.resize(alpha, (columns // 4, rows // 4)).astype(np.float32) / 255
    soft = cv2.GaussianBlur(small, (0, 0), 7)
    bump = np.roll(soft, (-5, -4), (0, 1)) - np.roll(soft, (5, 4), (0, 1))
    bump = cv2.resize(bump, (columns, rows))
    light = 1 + 0.05 * noise + 0.022 * grain + layers * lines + 2 * relief * bump
    dark = pixels.mean(axis=2, keepdims=True) < 110  # The eyes and the outlines
    pixels *= np.where(dark, 1.0, light[..., None])
    return shrink(pixels, alpha / 255, (columns, rows))


def blend(first, last, count: int) -> List[pygame.Surface]:
    """From the first image to the last one, which have the same shape"""
    size = first.get_size()
    alpha = pygame.surfarray.array_alpha(first).swapaxes(0, 1) / 255
    first, last = [
        pygame.surfarray.array3d(image).swapaxes(0, 1).astype(np.float32)
        for image in (first, last)
    ]
    steps = [index / (count - 1) for index in range(count)]
    return [shrink(first + (last - first) * step, alpha, size) for step in steps]


def draw_path(canvas, points, color, width: float, dark=None) -> None:
    """Line with round ends, outlined when dark is a color"""
    layers = [(color, width)]
    if dark is not None:
        layers.insert(0, (dark, width + 7))
    for tint, size in layers:
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, tint, size)
        for x, y in points:
            canvas.ellipse(x, y, size, size, tint, 0, False)


# The Sphinx


def _nemes_points() -> list:
    half = [(0, -172), (62, -160), (108, -118), (128, -60), (160, 20), (196, 96)]
    half += [(186, 124), (140, 128), (138, 180), (128, 226)]
    inner = [(70, 226), (76, 160), (90, 110)]
    right = smooth_curve(half, 6)
    left = smooth_curve([(-x, y) for x, y in reversed(half)], 6)
    return right + inner + [(-x, y) for x, y in reversed(inner)] + left


def create_nemes(painted: bool) -> pygame.Surface:
    """Striped cloth around the face, with the ears. The face is at the center"""
    canvas = Canvas(*HEAD_SIZE, INK, 5)
    points = _nemes_points()
    for side in (-1, 1):
        ear = [(side * 52, -138), (side * 112, -226), (side * 138, -72)]
        canvas.polygon(ear, STONE)
        ear = [(side * 78, -142), (side * 108, -196), (side * 122, -98)]
        canvas.polygon(ear, (244, 156, 140) if painted else DEEP, False)
    canvas.polygon(points, GOLD if painted else STONE)
    image = canvas.image
    # Stripes: rays around the face, then horizontal on the chest
    stripes = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    center = pygame.Vector2(image.get_size()) / 2
    color = BLUE if painted else mix(STONE, DEEP, 0.75)
    for index in range(-13, 14):
        edges = []
        for radius, shift in ((150, -1), (150, 1), (560, 1), (560, -1)):
            angle = 11.2 * index + 2.4 * shift
            edges.append(center + pygame.Vector2(0, -radius).rotate(angle))
        pygame.draw.polygon(stripes, color, edges)
    width = stripes.get_width()
    stripes.fill((0, 0, 0, 0), (0, center.y + 208, width, 400))
    for y in range(112, 240, 24):
        stripes.fill(color, (0, center.y + 2 * y, width, 24))
    mask = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    shape = [canvas._point(x, y) for x, y in points]
    pygame.draw.polygon(mask, WHITE, shape)
    stripes.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    image.blit(stripes, (0, 0))
    band = [(-104, -70), (-60, -108), (0, -122), (60, -108), (104, -70)]
    stroke(canvas, smooth_curve(band, 6), GOLD if painted else PALE, 17)
    return carve(canvas.get(), 3)


def _closed_eye(canvas, x: float, y: float, way: int, width=27.0) -> None:
    """way: 1 = sleeping, -1 = laughing"""
    points = [(x - width, y), (x, y + 0.55 * width * way), (x + width, y)]
    draw_path(canvas, smooth_curve(points, 7), (70, 40, 46), max(4, 0.28 * width))


def _open_eye(canvas, x: float, y: float, side: int, wide: float) -> None:
    points = [(x - side * 36, y + 9), (x - side * 8, y - 27 * wide)]
    points += [(x + side * 25, y - 15 * wide), (x + side * 37, y - 5)]
    points += [(x + side * 12, y + 24)]
    shape = smooth_curve(points, 6, True)
    canvas.polygon(shape, (255, 250, 232), False)
    canvas.ellipse(x, y + 1, 42, 46 * wide, (255, 186, 50), 0, False)
    canvas.ellipse(x, y + 4, 36, 38 * wide, (255, 214, 92), 0, False)
    canvas.ellipse(x, y + 2, 25, 37 * wide, DARK_EYE, 0, False)
    canvas.ellipse(x - 8, y - 9, 12, 13, WHITE, 0, False)
    canvas.ellipse(x + 7, y + 11, 6, 6, WHITE, 0, False)
    draw_path(canvas, shape + shape[:1], DARK_EYE, 6)


def create_face(face: int) -> pygame.Surface:
    """Without the nose"""
    canvas = Canvas(*HEAD_SIZE, INK, 5)
    half = [(0, -116), (70, -104), (108, -50), (112, 20), (84, 82), (38, 112)]
    half += [(0, 118)]
    points = smooth_curve(half + [(-x, y) for x, y in half[-2:0:-1]], 6, True)
    canvas.polygon(points, STONE)
    yawning = face == YAWN
    for side in (-1, 1):
        canvas.ellipse(side * 70, 34, 52, 34, (246, 166, 124), 0, False)
        lift = 8 if face in (WONDER, YAWN) else 0
        brow = [(22, -54), (50, -72), (84, -58)]
        brow = smooth_curve([(side * x, y - lift) for x, y in brow], 5)
        draw_path(canvas, brow, mix(STONE, DEEP, 0.75), 9)
        # Line of make-up at the corner of the eyes
        draw_path(canvas, [(side * 84, -11), (side * 104, -5)], (70, 50, 70), 7)
    if yawning:
        canvas.ellipse(0, 70, 84, 84, MOUTH)
        canvas.ellipse(0, 92, 54, 38, TONGUE, 0, False)
        for side in (-1, 1):
            tooth = [(side * 27 - 7, 36), (side * 27 + 7, 36), (side * 27, 53)]
            canvas.polygon(tooth, CREAM, False)
    for side in (-1, 1):
        y = 24 if yawning else 44
        canvas.ellipse(side * 25, y, 58, 46, PALE, 0, False)
        for dx, dy in ((18, -5), (29, 4), (17, 9)):
            canvas.ellipse(side * dx, y + dy, 5, 5, DEEP, 0, False)
        for k, rise in enumerate((-9, 4, 17)):  # Whiskers
            start = side * 58, y - 2 + 7 * k
            end = side * (116 + 6 * (k == 1)), y - 4 + rise + 5 * k
            canvas.line(start, end, mix(STONE, INK, 0.5), 4)
        x, y = side * 52, -16
        if face in (SLEEP, YAWN):
            _closed_eye(canvas, x, y + 2, 1)
        elif face == HAPPY or face == WINK and side == 1:
            _closed_eye(canvas, x, y + 6, -1)
        else:
            _open_eye(canvas, x, y, side, 1.15 if face == WONDER else 1.0)
    if face == WONDER:
        canvas.ellipse(0, 76, 24, 26, MOUTH, 0, False)
    elif face == HAPPY:
        mouth = [(-27, 58), (0, 64), (27, 58), (15, 84), (0, 91), (-15, 84)]
        canvas.polygon(smooth_curve(mouth, 5, True), MOUTH, False)
        canvas.ellipse(0, 82, 24, 13, TONGUE, 0, False)
    if not yawning:
        wide = 37 if face in (HAPPY, WINK) else 30
        smile = [(-wide, 54), (-14, 64), (0, 56), (14, 64), (wide, 54)]
        draw_path(canvas, smooth_curve(smile, 5), (98, 52, 54), 6)
    return carve(canvas.get(), 5, 0.12)


def create_nose(healed: bool) -> pygame.Surface:
    canvas = Canvas(90, 70, INK, 3)
    if healed:
        points = [(-19, -12), (0, -16), (19, -12), (8, 7), (0, 12), (-8, 7)]
        canvas.polygon(smooth_curve(points, 5, True), (255, 138, 138))
        canvas.ellipse(-6, -8, 12, 7, (255, 206, 200), 0, False)
        return canvas.get()
    deep = mix(DEEP, INK, 0.5)
    points = [(-23, -19), (-6, -24), (17, -20), (25, -4), (14, 14), (-9, 12)]
    canvas.polygon(points + [(-25, 2)], mix(DEEP, INK, 0.25), False)
    canvas.polygon([(-16, -12), (5, -17), (17, -3), (1, 7)], deep, False)
    for line in ([(20, -14), (34, -25)], [(-18, 6), (-35, 16)], [(4, 11), (8, 24)]):
        canvas.line(*line, deep, 3)
    return canvas.get()


def create_body(painted: bool) -> pygame.Surface:
    """Sitting, seen from the front, without the arms. The shoulders are at the top"""
    canvas = Canvas(*BODY_SIZE, INK, 5)
    for side in (-1, 1):  # Back paws
        canvas.ellipse(side * 142, 92, 150, 200, STONE)
        canvas.ellipse(side * 150, 172, 132, 62, STONE)
        for dx in (-20, 12):
            canvas.line((side * 150 + dx, 168), (side * 150 + dx, 196), INK, 5)
    half = [(0, -196), (84, -190), (142, -140), (146, -40), (128, 80), (118, 190)]
    points = smooth_curve(half, 6)
    canvas.polygon(points + [(-x, y) for x, y in reversed(points)], STONE)
    canvas.ellipse(0, 60, 168, 260, PALE, 0, False)
    # Broad necklace: rows of beads
    plain = [mix(STONE, DEEP, ratio) for ratio in (0.5, 0.15, 0.6, 0.2, 0.5)]
    colors = (GOLD, BLUE, RED, TEAL, GOLD) if painted else plain
    for index, color in enumerate(colors):
        size = 1 - 0.13 * index
        turns = [math.pi * step / 24 for step in range(25)]
        line = [
            (136 * size * math.cos(turn), -172 + 152 * size * math.sin(turn))
            for turn in turns
        ]
        draw_path(canvas, line, INK if painted else mix(DEEP, INK, 0.3), 24)
        for x, y in line:
            canvas.ellipse(x, y, 18, 18, color, 0, False)
        for x, y in line[:: 2 if index % 2 else 30]:
            canvas.ellipse(x, y, 9, 9, mix(color, WHITE, 0.5), 0, False)
    return carve(canvas.get(), 8)


def create_limb(fore: bool) -> pygame.Surface:
    """Pointing down from the middle of the image"""
    canvas = Canvas(LIMB, LIMB, INK, 5)
    if not fore:
        draw_path(canvas, [(0, 0), (0, UPPER - 4)], INK, 80)
        draw_path(canvas, [(0, 0), (0, UPPER - 4)], STONE, 70)
        return carve(canvas.get(), 11, 0.1)
    draw_path(canvas, [(0, 0), (0, 70)], INK, 74)
    canvas.ellipse(0, 84, 102, 74, INK, 0, False)
    draw_path(canvas, [(0, 0), (0, 70)], STONE, 64)
    canvas.ellipse(0, 84, 92, 64, STONE, 0, False)
    for x in (-17, 17):
        canvas.line((x, 96), (x, 114), INK, 5)
    canvas.line((-33, 34), (33, 34), GOLD, 14)  # Bracelet
    canvas.line((-33, 34), (33, 34), TEAL, 5)
    return carve(canvas.get(), 12, 0.1)


def create_paw() -> pygame.Surface:
    """Lying on the sand, towards us"""
    canvas = Canvas(190, 150, INK, 5)
    canvas.box(0, 6, 122, 116, STONE, 54)
    canvas.ellipse(0, 28, 142, 84, STONE)
    for x in (-25, 25):
        canvas.line((x, 32), (x, 66), INK, 5)
    canvas.line((-58, -26), (58, -26), GOLD, 16)
    canvas.line((-58, -26), (58, -26), TEAL, 6)
    return carve(canvas.get(), 14, 0.12)


# The desert


def create_sky(width: int, height: int) -> pygame.Surface:
    """Golden morning, with large rays"""
    columns, rows = 240, 427
    y, x = np.mgrid[:rows, :columns].astype(np.float32) * 3
    stops = ((46, 128, 176), (116, 184, 196), (236, 214, 176), (255, 214, 140))
    places = (0, 330, 640, 900)
    image = np.stack(
        [np.interp(y, places, [color[k] for color in stops]) for k in range(3)], -1
    ).astype(np.float32)
    far = np.hypot(x - 92, y - 330)
    turn = np.arctan2(y - 330, x - 92)
    rng = np.random.default_rng(2)
    line = create_noise(rng, 1, 720, 34)[0] + 0.5 * create_noise(rng, 1, 720, 15)[0]
    rays = np.clip(line[((turn / math.pi + 1) * 359).astype(int)], 0, 1)
    clouds = create_noise(rng, 3 * rows, columns, 26)[::3]
    clouds = clouds + 0.5 * create_noise(rng, 3 * rows, columns, 11)[::3]
    veil = np.clip(clouds - 0.15, 0, 1) * np.clip(1 - np.abs(y - 380) / 330, 0, 1)
    image += (rgb((255, 240, 222)) - image) * (0.75 * veil)[..., None]
    light = 0.95 * np.exp(-far / 190) + 0.4 * rays * np.exp(-far / 520)
    image += (rgb((255, 244, 190)) - image) * np.clip(light, 0, 1)[..., None]
    disc = np.clip((50 - far) / 3, 0, 1)
    image += (rgb((255, 254, 232)) - image) * disc[..., None]
    return to_surface(image, (width, height))


def create_pyramid(
    depth: int = BASE - APEX[1], slope=SLOPE, haze=0.0, seed=1
) -> pygame.Surface:
    """Light on one side, shade on the other one. Its top is at the top of the image, which
    is not wider than the screen"""
    half = min(round(slope * depth), 360)
    rows, columns = depth, 2 * half
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    x -= half
    rng = np.random.default_rng(seed)
    height, length = max(12, round(23 * (1 - 0.6 * haze))), 46.0
    row = (y // height).astype(int)
    along = x + half + rng.uniform(0, 60, 200)[row]
    block = (along // length).astype(int)
    tone = rng.uniform(-1, 1, (200, 97))[row, block % 97].astype(np.float32)
    joint = np.minimum(y % height, along % length)
    ridge = 0.24 * slope * y
    noise = create_noise(rng, rows, columns, 60)
    fine = create_noise(rng, rows, columns, 9)
    lit = (x < ridge)[..., None]
    image = np.where(lit, rgb((255, 214, 138)), rgb((206, 128, 104)))
    warm = np.clip(y / rows, 0, 1)[..., None]
    image = image + (rgb((250, 190, 120)) - image) * 0.28 * warm
    image *= (1 + 0.055 * tone + 0.05 * noise + 0.035 * fine)[..., None]
    image *= np.where(joint < 1.6, 0.84, 1.0)[..., None]
    image += 14 * ((y % height < 4) & (joint >= 1.6))[..., None]
    shine = 0.5 * np.exp(-np.abs(x - ridge) / 3)
    image += (rgb((255, 240, 190)) - image) * shine[..., None]
    image += (rgb((250, 214, 164)) - image) * haze
    alpha = np.clip(slope * y - np.abs(x) + 2.5 * fine, 0, 1)
    return shrink(image, alpha, (columns, rows))


def create_plain(width: int, height: int) -> pygame.Surface:
    """Sand between the pyramids and us. The top of the image is the horizon"""
    columns, rows = 360, 190
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    rng = np.random.default_rng(7)
    deep = y - 12 - 5 * create_noise(rng, 1, columns, 70)[0]
    far = np.clip(deep, 0, None)
    where = (599 * np.linspace(0, 1, rows) ** 0.55).astype(int)
    hills = create_noise(rng, 600, columns, 60)[where]
    light, dark = rgb((255, 216, 146)), rgb((240, 176, 106))
    image = light + (dark - light) * np.clip(deep / 170, 0, 1)[..., None]
    waves = np.sin(60 * np.log1p(far / 30) + 5 * hills + x / 40)
    strength = 0.045 * np.clip(far / 50, 0, 1)
    image *= (1 + 0.1 * hills + strength * waves)[..., None]
    glare = 0.6 * np.exp(-np.abs(deep) / 3) + 0.25 * np.exp(-np.abs(x - 46) / 50)
    image += (rgb((255, 244, 200)) - image) * np.clip(glare, 0, 1)[..., None]
    return shrink(image, np.clip(deep + 1, 0, 1), (width, height))


def create_front_sand(width: int, height: int, night=False) -> pygame.Surface:
    """Between us and the Sphinx, which is buried in it"""
    columns, rows = 360, 150
    y, x = np.mgrid[:rows, :columns].astype(np.float32) * 2
    top = 40 - 22 * np.exp(-(((x - 360) / 210) ** 2)) + 7 * np.sin(x / 90 + 1)
    deep = y - top
    far = np.clip(deep, 0, None)
    noise = create_noise(np.random.default_rng(9), rows, columns, 50)
    waves = np.sin(30 * np.log1p(far / 70) + 2.2 * noise + 0.018 * x)
    light, dark = rgb((255, 218, 142)), rgb((226, 148, 92))
    image = light + (dark - light) * np.clip(far / 330, 0, 1)[..., None]
    waves *= np.clip(far / 40, 0, 1)
    image *= (1 + 0.06 * noise + 0.07 * waves)[..., None]
    image += (rgb((255, 250, 214)) - image) * (0.75 * np.exp(-far / 5))[..., None]
    if night:
        image = image * rgb((0.34, 0.34, 0.62)) + rgb((4, 4, 20))
    return shrink(image, np.clip(deep / 2 + 1, 0, 1), (width, height))


def create_obelisk() -> pygame.Surface:
    canvas = create_soft_canvas(110, 520, STONE, outline=INK, border=4)
    canvas.polygon([(-30, -206), (30, -206), (41, 250), (-41, 250)], STONE)
    canvas.polygon([(14, -206), (30, -206), (41, 250), (21, 250)], DEEP, False)
    canvas.polygon([(-30, -206), (30, -206), (0, -250)], GOLD)
    canvas.polygon([(8, -206), (30, -206), (0, -250)], (226, 150, 50), False)
    return carve(canvas.get(), 21, 0.05)


def create_glyph(kind: int, size: int, color: Color) -> pygame.Surface:
    """Small pictures without any meaning to read: eye, bird, sun, water, flower..."""
    canvas = create_soft_canvas(60, 60, color)

    def line(points, width=5.0) -> None:
        draw_path(canvas, points, color, width)

    kind %= 8
    if kind == 0:  # Eye
        line(smooth_curve([(-22, 0), (0, -13), (22, 0), (0, 10)], 5, True), 4)
        line([(-22, 0), (-18, -4)], 4)
        canvas.ellipse(0, -2, 12, 12, color, 0, False)
        line([(-4, 10), (-8, 24)], 4)
        line(smooth_curve([(4, 10), (16, 22), (22, 16)], 5), 4)
    elif kind == 1:  # Bird
        canvas.ellipse(2, 2, 32, 18, color, 20, False)
        canvas.ellipse(-14, -14, 14, 13, color, 0, False)
        canvas.polygon([(-20, -16), (-29, -11), (-18, -10)], color, False)
        line([(14, 8), (26, 18)], 6)
        line([(0, 10), (0, 24), (-7, 24)], 3.5)
    elif kind == 2:  # Sun
        canvas.ellipse(0, 0, 22, 22, color, 0, False)
        for step in range(8):
            turn = pygame.Vector2(1, 0).rotate(45 * step)
            line([turn * 16, turn * 25], 4)
    elif kind == 3:  # Water
        for y in (-13, 0, 13):
            xs = range(-24, 25, 8)
            line([(x, y + 5 * (-1) ** k) for k, x in enumerate(xs)], 4)
    elif kind == 4:  # Key of life
        line(smooth_curve([(0, -25), (9, -14), (0, -2), (-9, -14)], 5, True), 5)
        line([(0, -25), (4, -23)], 5)
        line([(0, 0), (0, 26)], 6)
        line([(-15, 6), (15, 6)], 6)
    elif kind == 5:  # Flower
        line([(0, 26), (0, 0)], 4)
        for angle in (-50, 0, 50):
            tip = pygame.Vector2(0, -13).rotate(angle)
            canvas.ellipse(tip.x, tip.y, 11, 26, color, angle, False)
    elif kind == 6:  # Fish
        canvas.ellipse(-3, 0, 34, 18, color, 0, False)
        canvas.polygon([(10, 0), (26, -11), (26, 11)], color, False)
    else:  # Paw
        canvas.ellipse(0, 8, 24, 20, color, 0, False)
        for x, y in ((-14, -6), (-5, -14), (6, -14), (15, -6)):
            canvas.ellipse(x, y, 9, 11, color, 0, False)
    return pygame.transform.smoothscale(canvas.get(), (size, size))


def create_tablet(pose: int) -> pygame.Surface:
    """Painted cat showing the pose, as on the walls of the temples"""
    canvas = create_soft_canvas(210, 250, STONE, outline=INK, border=5)
    canvas.box(0, 0, 186, 226, GOLD, 26)
    canvas.box(0, 0, 164, 204, CREAM, 18, False)
    skin, dark = (222, 120, 62), (74, 42, 60)
    bent_down, bent_up = (88, 4), (92, 178)
    arms = (  # Angles of the two parts of each arm. 0 = down, 180 = up
        ((148, 172), (148, 172)),
        ((96, 96), (96, 96)),
        (bent_down, bent_up),
        (bent_up, bent_down),
    )[pose]
    for side in (-1, 1):  # Legs
        draw_path(canvas, [(side * 13, 40), (side * 16, 82)], skin, 15, dark)
        canvas.ellipse(side * 20, 86, 24, 13, skin)
    tail = smooth_curve([(14, 44), (48, 54), (44, 20)], 6)
    draw_path(canvas, tail, skin, 8, dark)
    canvas.polygon([(-28, -12), (28, -12), (14, 46), (-14, 46)], (255, 255, 250))
    canvas.polygon([(-22, 20), (22, 20), (15, 45), (-15, 45)], BLUE, False)
    for side, (upper, fore) in zip((-1, 1), arms):
        start = pygame.Vector2(side * 24, -8)
        middle = start + pygame.Vector2(0, 28).rotate(-side * upper)
        end = middle + pygame.Vector2(0, 30).rotate(-side * fore)
        draw_path(canvas, [start, middle, end], skin, 13, dark)
        canvas.ellipse(end.x, end.y, 21, 21, GOLD)
    canvas.box(0, -13, 60, 13, TEAL, 6, False)
    for side in (-1, 1):
        ear = [(side * 6, -60), (side * 25, -86), (side * 28, -48)]
        canvas.polygon(ear, skin)
    canvas.ellipse(0, -42, 58, 48, skin)
    for side in (-1, 1):
        canvas.ellipse(side * 13, -44, 11, 13, dark, 0, False)
        canvas.line((side * 17, -43), (side * 27, -40), dark, 3)
    canvas.ellipse(0, -33, 8, 6, dark, 0, False)
    return canvas.get()


# The kittens

SANDY, VIOLET = ((246, 196, 120), (255, 240, 210)), ((126, 104, 156), (206, 184, 222))
KITTEN_INK = (84, 48, 56)


def create_kitten(colors, front: bool, wag: float = 0.0, happy=False) -> pygame.Surface:
    """Standing, without the arms. The ground is at the bottom of the image"""
    fur, light = colors
    ink, stripe = KITTEN_INK, mix(fur, KITTEN_INK, 0.35)
    canvas = create_soft_canvas(190, 230, fur, outline=ink, border=4)
    tail = [(20, 78), (58, 84), (74 + 8 * wag, 50), (62 + 16 * wag, 18)]
    tail = smooth_curve(tail, 6)
    draw_path(canvas, tail, fur, 15, ink)
    draw_path(canvas, tail[-4:], stripe, 14)
    for side in (-1, 1):
        canvas.ellipse(side * 20, 100, 36, 22, fur)
    canvas.ellipse(0, 56, 74, 94, fur)
    if front:
        canvas.ellipse(0, 62, 44, 66, light, 0, False)
    else:
        for y in (42, 59, 76):
            canvas.box(0, y, 34 - abs(y - 59) * 0.4, 6, stripe, 3, False)
    for side in (-1, 1):  # Large ears of the cats of the desert
        canvas.polygon([(side * 12, -50), (side * 60, -102), (side * 60, -22)], fur)
        ear = [(side * 30, -52), (side * 55, -86), (side * 54, -34)]
        canvas.polygon(ear, light if front else mix(fur, ink, 0.2), False)
    canvas.ellipse(0, -18, 112, 88, fur)
    for x in (-15, 0, 15):
        canvas.box(x, -46, 6, 22 - abs(x) * 0.5, stripe, 3, False)
    if front:
        canvas.ellipse(0, 4, 56, 34, light, 0, False)
        for side in (-1, 1):
            x = side * 27
            canvas.ellipse(side * 41, 3, 18, 11, (255, 156, 146), 0, False)
            if happy:
                _closed_eye(canvas, x, -11, -1, 12)
            else:
                canvas.ellipse(x, -15, 21, 25, DARK_EYE, 0, False)
                canvas.ellipse(x - 4, -20, 8, 9, WHITE, 0, False)
        canvas.ellipse(0, -2, 12, 8, (236, 112, 120), 0, False)
        line = smooth_curve([(-12, 6), (-5, 11), (0, 5), (5, 11), (12, 6)], 4)
        draw_path(canvas, line, ink, 3.5)
    canvas.box(0, 24, 54, 11, TEAL, 5, False)
    canvas.ellipse(0, 31, 13, 13, GOLD, 0, False)
    return canvas.get()


def create_sleeping_kitten(colors) -> pygame.Surface:
    """Curled up like a croissant"""
    fur, light = colors
    ink = KITTEN_INK
    canvas = create_soft_canvas(170, 120, fur, outline=ink, border=4)
    canvas.ellipse(14, 18, 122, 70, fur)
    for x in (16, 36, 56):
        canvas.line((x, -12), (x + 5, 4), mix(fur, ink, 0.35), 6)
    tail = smooth_curve([(70, 30), (40, 52), (-10, 48)], 6)
    draw_path(canvas, tail, fur, 15, ink)
    for side in (-1, 1):
        x = -38 + side * 22
        canvas.polygon([(x - 15, -10), (x + side * 9, -44), (x + 15, -8)], fur)
    canvas.ellipse(-38, 10, 76, 58, fur)
    canvas.ellipse(-38, 23, 38, 22, light, 0, False)
    for side in (-1, 1):
        _closed_eye(canvas, -38 + side * 17, 8, 1, 9)
        canvas.ellipse(-38 + side * 27, 20, 12, 8, (255, 156, 146), 0, False)
    canvas.ellipse(-38, 18, 9, 6, (236, 112, 120), 0, False)
    return canvas.get()


def create_mummy(wrapped: float, blink: bool) -> pygame.Surface:
    """Of a kitten which was only sleeping. wrapped: 1 to 0"""
    canvas = create_soft_canvas(190, 230, CREAM, outline=(120, 92, 92), border=4)
    cloth, dark = (246, 232, 200), (206, 180, 146)
    fur = VIOLET[0]
    for side in (-1, 1):
        ear = [(side * 12, -50), (side * 56, -96), (side * 58, -22)]
        canvas.polygon(ear, cloth if wrapped > 0.3 else fur)
        canvas.ellipse(side * 20, 100, 36, 22, cloth if wrapped > 0.8 else fur)
    canvas.ellipse(0, 52, 78, 104, cloth if wrapped > 0.6 else fur)
    canvas.ellipse(0, -18, 112, 88, cloth if wrapped > 0.3 else fur)
    for index, y in enumerate(range(-52, 100, 15)):
        if (index * 7) % 10 / 10 >= wrapped:
            continue
        half = 54 * math.sqrt(max(0.0, 1 - ((y + 18) / 47) ** 2)) if y < 20 else 36
        tilt = 5 * (-1) ** index
        canvas.line((-half, y - tilt), (half, y + tilt), cloth, 13)
        canvas.line((-half, y - tilt + 7), (half, y + tilt + 7), dark, 3)
    canvas.box(0, -16, 88, 27, (62, 42, 62), 13, False)
    for side in (-1, 1):
        x = side * 24
        if blink:
            canvas.line((x - 9, -15), (x + 9, -15), WHITE, 5)
        else:
            canvas.ellipse(x, -16, 22, 23, (255, 240, 150), 0, False)
            canvas.ellipse(x, -15, 11, 15, DARK_EYE, 0, False)
    return canvas.get()


def create_coffin(lid: bool) -> pygame.Surface:
    """Upright box shaped like a cat"""
    canvas = create_soft_canvas(190, 270, GOLD, outline=INK, border=5)
    shape = [(-44, -56), (-54, -118), (-20, -92), (20, -92), (54, -118), (44, -56)]
    shape += [(70, -10), (50, 118), (-50, 118), (-70, -10)]
    canvas.polygon(shape, GOLD)
    if not lid:
        inner = [(0.82 * x, 0.88 * y + 4) for x, y in shape]
        canvas.polygon(inner, (62, 34, 62), False)
        return canvas.get()
    for index, y in enumerate(range(2, 112, 16)):
        half = 62 - 0.13 * y
        canvas.line((-half, y), (half, y), (BLUE, TEAL, RED)[index % 3], 8)
    canvas.ellipse(0, -50, 84, 66, (255, 222, 120), 0, False)
    for side in (-1, 1):
        _closed_eye(canvas, side * 19, -52, 1, 12)
        canvas.line((side * 31, -52), (side * 42, -48), (70, 40, 46), 4)
    canvas.ellipse(0, -38, 11, 8, RED, 0, False)
    draw_path(canvas, smooth_curve([(-8, -30), (0, -26), (8, -30)], 4), INK, 4)
    return canvas.get()


# Inside the pyramid


def create_chamber(width: int, height: int) -> List[pygame.Surface]:
    """High room with painted friezes: dark, and in the golden light"""
    columns, rows = 360, 640
    y, x = np.mgrid[:rows, :columns].astype(np.float32) * 2
    rng = np.random.default_rng(13)
    across = np.abs(x - 360)
    half = 110 + 0.29 * y  # The walls are closer to each other at the top
    wall = across < half
    row = (y // 62).astype(int)
    along = x + rng.uniform(0, 90, 40)[row]
    joint = np.minimum(y % 62, along % 104)
    block = (along // 104).astype(int) % 31
    tone = rng.uniform(-1, 1, (40, 31))[row, block].astype(np.float32)
    noise = create_noise(rng, rows, columns, 34)
    image = np.where(wall[..., None], rgb((246, 196, 124)), rgb((196, 128, 92)))
    image *= (1 + 0.05 * tone + 0.06 * noise)[..., None]
    image *= np.where(joint < 3, 0.82, 1.0)[..., None]
    image *= (1 - 0.45 * np.exp(-np.abs(across - half) / 16))[..., None]
    for top, bottom in BANDS:
        inside = ((y > top) & (y < bottom) & wall)[..., None]
        image = np.where(inside, image * 0.35 + rgb(CREAM) * 0.62, image)
        for line, color in ((top, BLUE), (top + 9, GOLD), (bottom, RED)):
            near = ((np.abs(y - line) < 5) & wall)[..., None]
            image = np.where(near, rgb(color), image)
    near = np.maximum(y - 760, 1)  # Distance to the horizon of the floor
    tiles = np.floor((x - 360) / near * 3) + np.floor(1700 / near)
    tile = np.where((tiles % 2 == 0)[..., None], (224, 156, 96), (186, 114, 86))
    tile = tile * (1 + 0.05 * noise)[..., None]
    image = np.where((y > FLOOR)[..., None], tile, image)
    image *= (1 - 0.35 * np.exp(-np.abs(y - FLOOR) / 14))[..., None]
    light = sum(np.exp(-np.hypot(across - 300, y - h) / 130) for h in (900, 840))
    light = (0.6 * light)[..., None] * rgb((0.9, 0.56, 0.24))
    dark = image * (rgb((0.25, 0.21, 0.36)) + light)
    glow = np.exp(-(((x - 360) / 420) ** 2) - ((y - 560) / 700) ** 2)
    image *= (0.74 + 0.38 * glow)[..., None]
    image += (rgb((255, 226, 130)) - image) * 0.08
    size = width, height
    return [to_surface(np.clip(item, 0, 255), size) for item in (dark, image)]


def create_beast(kind: str, phase: float) -> pygame.Surface:
    """Flat painted animal, as on the walls, walking to the right"""
    dark = (88, 46, 58)
    canvas = create_soft_canvas(150, 120, dark, outline=dark, border=3)
    swing = math.sin(2 * math.pi * phase)
    up = -3 * abs(swing)

    def legs(places, color, length, width=9.0) -> None:
        for index, x in enumerate(places):
            move = 13 * swing * (1 if index % 2 else -1)
            path = [(x, 12 + up), (x + move, 12 + length)]
            draw_path(canvas, path, color, width, dark)

    def eye(x, y) -> None:
        canvas.ellipse(x, y, 11, 8, WHITE, 0, False)
        canvas.ellipse(x + 1, y, 5, 6, dark, 0, False)

    if kind == "cat":
        color = (54, 66, 120)
        tail = [(-36, 0), (-58, -12), (-54 + 6 * swing, -42)]
        draw_path(canvas, smooth_curve(tail, 5), color, 7, dark)
        legs((-28, -18, 20, 30), color, 34)
        canvas.ellipse(0, up, 84, 30, color)
        for x in (30, 48):
            ear = [(x - 8, up - 32), (x, up - 52), (x + 8, up - 32)]
            canvas.polygon(ear, color)
        canvas.ellipse(40, up - 24, 34, 28, color)
        canvas.line((22, up - 8), (36, up - 6), GOLD, 6)
        eye(46, up - 27)
    elif kind == "ibis":
        legs((-4, 6), RED, 38, 4)
        canvas.ellipse(-4, up - 4, 62, 32, WHITE, -12)
        canvas.ellipse(-24, up + 2, 34, 18, dark, -18, False)
        neck = [(18, up - 8), (34, up - 22), (28, up - 40)]
        draw_path(canvas, smooth_curve(neck, 6), dark, 10)
        canvas.ellipse(31, up - 42, 20, 17, dark)
        beak = [(38, up - 42), (56, up - 36), (62, up - 18)]
        draw_path(canvas, smooth_curve(beak, 6), dark, 6)
        canvas.ellipse(34, up - 44, 6, 6, GOLD, 0, False)
    elif kind == "crocodile":
        color = (70, 152, 104)
        canvas.polygon([(-70, 20), (-30, up), (-26, up + 24)], color)
        legs((-22, -12, 14, 24), color, 22)
        canvas.ellipse(-4, up + 8, 70, 28, color)
        gape = 7 + 7 * swing
        canvas.polygon([(20, up + 4), (70, up - gape), (24, up + 14)], color)
        canvas.polygon([(20, up + 10), (68, up + 16), (22, up + 22)], color)
        for x in range(-34, 24, 11):
            spike = [(x - 6, up - 3), (x, up - 12), (x + 6, up - 3)]
            canvas.polygon(spike, GOLD, False)
        canvas.ellipse(24, up - 5, 15, 13, color)
        eye(25, up - 6)
    elif kind == "hippo":
        color = (68, 158, 198)
        light = mix(color, WHITE, 0.4)
        legs((-26, -14, 14, 26), color, 26, 15)
        canvas.ellipse(-6, up - 6, 92, 52, color)
        canvas.ellipse(30, up - 32, 12, 14, color)
        canvas.ellipse(42, up - 10, 48, 38, color)
        canvas.ellipse(54, up - 4, 28, 26, light, 0, False)
        for x, y in ((-28, -12), (-8, -20), (-10, 4)):  # Flowers
            canvas.ellipse(x, up + y, 13, 13, light, 0, False)
            canvas.ellipse(x, up + y, 5, 5, GOLD, 0, False)
        eye(42, up - 18)
    elif kind == "gazelle":
        color = (226, 132, 66)
        legs((-26, -18, 18, 26), color, 40, 5)
        canvas.ellipse(0, up - 4, 70, 26, color)
        draw_path(canvas, [(26, up - 8), (36, up - 36)], color, 11, dark)
        for shift in (0, 7):
            horn = [(34 + shift, -44), (27 + shift, -50), (31 + shift, -57)]
            horn = [(x, y + up) for x, y in horn]
            draw_path(canvas, smooth_curve(horn, 4), dark, 4)
        canvas.ellipse(42, up - 38, 30, 16, color, 18)
        eye(42, up - 41)
    else:  # Beetle pushing the sun
        color = (36, 140, 150)
        canvas.ellipse(32, 20, 50, 50, GOLD)
        for step in range(3):
            spoke = pygame.Vector2(14, 0).rotate(120 * step + 120 * phase)
            canvas.ellipse(32 + spoke.x, 20 + spoke.y, 9, 9, (240, 150, 50), 0, False)
        legs((-36, -24, -12), dark, 32, 4)
        canvas.ellipse(-26, up + 18, 54, 36, color)
        canvas.line((-26, up + 2), (-26, up + 34), dark, 3)
        canvas.ellipse(2, up + 18, 18, 24, dark)
    return canvas.get()


def create_mirror(size: int = 120) -> pygame.Surface:
    canvas = create_soft_canvas(120, 120, GOLD, outline=INK, border=4)
    canvas.ellipse(0, 0, 104, 104, GOLD)
    canvas.ellipse(0, 0, 82, 82, (255, 244, 200), 0, False)
    canvas.ellipse(6, 8, 64, 64, (255, 226, 140), 0, False)
    canvas.ellipse(-16, -18, 24, 15, WHITE, 40, False)
    return pygame.transform.smoothscale(canvas.get(), (size, size))


def create_capstone(size: int, glowing: bool = True) -> pygame.Surface:
    """Golden tip, twice as wide as high"""
    canvas = create_soft_canvas(180, 130, GOLD, outline=INK, border=4)
    left, right = (255, 224, 110), (236, 160, 50)
    if not glowing:
        left, right = mix(left, (90, 70, 110), 0.55), mix(right, (90, 70, 110), 0.55)
    canvas.polygon([(0, -58), (80, 52), (-80, 52)], left)
    canvas.polygon([(0, -58), (80, 52), (24, 52)], right, False)
    _closed_eye(canvas, -14, 18, -1, 14)  # It smiles
    canvas.line((-58, 48), (18, 48), mix(left, WHITE, 0.5), 5)
    return pygame.transform.smoothscale(canvas.get(), (size, round(size * 130 / 180)))


def create_torch(phase: float) -> pygame.Surface:
    canvas = create_soft_canvas(100, 190, (255, 190, 80), outline=INK, border=4)
    canvas.polygon([(-13, 10), (13, 10), (5, 88), (-5, 88)], (150, 88, 66))
    canvas.box(0, 8, 42, 16, GOLD, 6)
    for size, color in ((1, (250, 120, 50)), (0.66, (255, 190, 64)), (0.34, CREAM)):
        sway = 9 * math.sin(2 * math.pi * phase + 3 * size)
        points = [(-22, 0), (-25, -24), (sway - 6, -50), (sway, -78), (14, -42)]
        points += [(25, -20), (22, 0)]
        points = [(x * size, y * size) for x, y in points]
        canvas.polygon(smooth_curve(points, 5, True), color, False)
    return canvas.get()


def create_treasure(seed: int) -> pygame.Surface:
    """Heap of gold and gems"""
    canvas = create_soft_canvas(300, 190, GOLD, outline=INK, border=3)
    rng = random.Random(seed)
    for layer in range(9):
        half = 22 + 14 * layer
        for _ in range(3 + 2 * layer):
            x, y = rng.uniform(-half, half), 84 - 15 * (8 - layer) + rng.uniform(-4, 4)
            if rng.random() < 0.13:
                color = rng.choice((TEAL, RED, BLUE, (176, 92, 200)))
                canvas.polygon(
                    [(x - 11, y), (x, y - 13), (x + 11, y), (x, y + 13)], color
                )
                canvas.ellipse(x - 3, y - 4, 6, 5, mix(color, WHITE, 0.6), 0, False)
            else:
                angle = rng.uniform(-25, 25)
                canvas.ellipse(x, y, 31, 15, GOLD, angle)
                canvas.ellipse(x - 2, y - 2, 19, 7, (255, 236, 150), angle, False)
    return canvas.get()


def darken(image: pygame.Surface, light=(104, 104, 168)) -> pygame.Surface:
    """In the light of the stars"""
    image = image.copy()
    image.fill((*light, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def create_sand_heap(width: int, height: int) -> pygame.Surface:
    """Fallen on the Sphinx for centuries"""
    canvas = create_soft_canvas(width + 12, height + 12, (255, 214, 140), border=0)
    half, rise = width / 2, height / 2
    top = [
        (-half, rise),
        (-0.5 * half, -0.35 * rise),
        (0, -rise),
        (0.55 * half, -0.2 * rise),
    ]
    canvas.polygon(smooth_curve(top + [(half, rise)], 7), (255, 214, 140), False)
    return carve(canvas.get(), 31, 0.1)


def create_door() -> pygame.Surface:
    """Full of light"""
    canvas = create_soft_canvas(200, 250, (255, 240, 170), outline=INK, border=5)
    for grow, color in ((0, DEEP), (-20, GOLD), (-36, (255, 250, 214))):
        half = 80 + grow
        points = [(-half, 130), (-half * 0.84, -96 - grow), (half * 0.84, -96 - grow)]
        canvas.polygon(points + [(half, 130)], color, grow == 0)
    return canvas.get()

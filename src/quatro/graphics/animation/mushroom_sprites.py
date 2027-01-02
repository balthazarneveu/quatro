"""Images of the wet forest: the dormouse, the mushrooms, and the trees up to the sky."""

import math
import random
from typing import List, Sequence

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.dino_sprites import create_fern
from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, dome, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)

Color = Sequence[int]
# Light of the four zones: moss, mist, glow, sun
SHADES = ((22, 62, 58), (136, 178, 166), (44, 34, 112), (255, 226, 150))
STRENGTHS = (0.34, 0.3, 0.42, 0.16)
CAP_SIZE, CAP_TOP = (250, 200), 30  # The feet of the hero are there, from the top
GIANT_SIZE, GIANT_TOP = (700, 420), 44
TRUNK_SIZE = (150, 720)
NOTES = ((90, 236, 255), (120, 255, 180), (255, 190, 96), (255, 140, 214))
NOTES += ((186, 150, 255),)
RED, FLAT, BLUE, PUFF, TINY, NOTE, GIANT = range(7)  # Same as in mushroom_world
UP, DOWN, CROUCH, BALL = range(4)  # Poses of the dormouse
FUR, CREAM, LEAF = (226, 156, 92), (255, 238, 208), (112, 196, 84)
PINK = (255, 160, 150)
SKY_SIZE = (720, 4200)


def shade(color: Color, zone: int, strength: float = 1.0) -> tuple:
    return mix(color, SHADES[zone], STRENGTHS[zone] * strength)


# The dormouse


def _draw_face(canvas, x: float, y: float, happy: bool) -> None:
    for side in (-1, 1):  # Dark mask, like the real one
        if not happy:
            mask = x + 21 * side, y - 2, 26, 30
            canvas.ellipse(*mask, (126, 78, 62), 18 * side, False)
        else:
            arc = smooth_curve(
                [(x + 21 * side - 9, y + 2), (x + 21 * side, y - 7)]
                + [(x + 21 * side + 9, y + 2)],
                5,
            )
            for start, end in zip(arc, arc[1:]):
                canvas.line(start, end, OUTLINE, 5)
        if not happy:
            canvas.ellipse(x + 20 * side, y - 1, 18, 22, (30, 22, 40), 0, False)
            canvas.ellipse(x + 23 * side - 2, y - 6, 7, 8, WHITE, 0, False)
        canvas.ellipse(x + 34 * side, y + 15, 17, 11, PINK, 0, False)
    canvas.ellipse(x, y + 12, 32, 22, CREAM, 0, False)
    canvas.ellipse(x, y + 5, 13, 9, (150, 70, 80), 0, False)
    if happy:
        canvas.ellipse(x, y + 19, 17, 13, (150, 50, 70), 0, False)
        canvas.ellipse(x, y + 23, 10, 6, PINK, 0, False)
    else:
        curve = smooth_curve([(x - 9, y + 15), (x, y + 19), (x + 9, y + 15)], 4)
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, OUTLINE, 3)


def _draw_leaf(canvas, x, y, width: float, height: float) -> None:
    """Umbrella: a large round leaf"""
    points = [(x - width / 2, y), (x - 0.36 * width, y - 0.7 * height)]
    points += [(x, y - height), (x + 0.36 * width, y - 0.7 * height)]
    points += [(x + width / 2, y), (x + 0.2 * width, y - 0.2 * height)]
    points += [(x, y - 0.1 * height), (x - 0.2 * width, y - 0.2 * height)]
    canvas.polygon(smooth_curve(points, 5, True), LEAF)
    light = mix(LEAF, (240, 255, 170), 0.5)
    for dx in (-0.32, -0.12, 0.12, 0.32):
        end = x + dx * width, y - (0.88 - 1.3 * abs(dx)) * height
        canvas.line((x + 0.9 * dx * width, y - 0.25 * height), end, light, 4)


def create_hero(pose: int) -> pygame.Surface:
    """230 x 270, the feet are 20 pixels above the bottom"""
    canvas = create_soft_canvas(230, 270, FUR)
    feet = 115.0
    if pose == BALL:
        tail = [(56, 50), (84, 12), (52, -34), (0, -46)]
        stroke(canvas, smooth_curve(tail, 7), mix(FUR, CREAM, 0.25), 34)
        canvas.ellipse(0, 44, 118, 114, FUR)
        canvas.ellipse(4, 62, 74, 62, CREAM, 0, False)
        for side in (-1, 1):
            canvas.ellipse(46 * side, -4, 38, 38, FUR)
            canvas.ellipse(46 * side, -2, 22, 22, PINK, 0, False)
            canvas.ellipse(30 * side, 92, 34, 22, CREAM)
        _draw_face(canvas, 0, 32, True)
        return canvas.get()
    low = 16 if pose == CROUCH else 0
    body_y = feet - (40 if pose == CROUCH else 56)
    head_y = body_y - (44 if pose == CROUCH else 54)
    swing = {UP: 34, DOWN: -30, CROUCH: 6}[pose]
    tail = [(30, body_y + 20), (74, body_y + 18 + 0.5 * swing)]
    tail += [(88, body_y - 20 + swing), (72, body_y - 50 + 1.3 * swing)]
    tail = smooth_curve(tail, 8)
    stroke(canvas, tail, mix(FUR, CREAM, 0.1), 30)
    for index, (x, y) in enumerate(tail[3::4]):
        canvas.ellipse(x - 5, y - 4, 14, 14, mix(FUR, CREAM, 0.5), 0, False)
    if pose == DOWN:
        _draw_leaf(canvas, 0, head_y - 34, 196, 74)
        for side in (-1, 1):
            canvas.line(
                (46 * side, head_y + 18), (16 * side, head_y - 44), (78, 140, 70), 6
            )
    for side in (-1, 1):  # Feet
        spread = {UP: 15, DOWN: 30, CROUCH: 36}[pose]
        drop = {UP: 0, DOWN: -7, CROUCH: 0}[pose]
        canvas.ellipse(spread * side, feet + drop - 6, 34, 21, PINK, 14 * side)
    canvas.ellipse(0, body_y, 92 + low, 88 - low, FUR)
    canvas.ellipse(0, body_y + 9, 62 + low, 62 - low, CREAM, 0, False)
    arms = {UP: (62, -62), DOWN: (50, -40), CROUCH: (64, 14)}[pose]
    for side in (-1, 1):
        shoulder = 34 * side, body_y - 14
        hand = arms[0] * side, body_y + arms[1]
        middle = 54 * side, (shoulder[1] + hand[1]) / 2
        stroke(canvas, smooth_curve([shoulder, middle, hand], 5), FUR, 19)
        canvas.ellipse(*hand, 21, 21, PINK)
    for side in (-1, 1):
        ear = head_y - 30 + (8 if pose == UP else 0)
        canvas.ellipse(44 * side, ear, 46, 48, FUR)
        canvas.ellipse(44 * side, ear + 3, 27, 29, PINK, 0, False)
    canvas.ellipse(0, head_y, 106, 84, FUR)
    canvas.ellipse(0, head_y - 24, 54, 22, mix(FUR, CREAM, 0.3), 0, False)
    _draw_face(canvas, 0, head_y + 2, pose != CROUCH)
    if pose != DOWN:  # The leaf is a hat
        _draw_leaf(canvas, 0, head_y - 26, 84, 32)
        canvas.line((0, head_y - 56), (9, head_y - 68), (78, 140, 70), 6)
    return canvas.get()


# The mushrooms


def _draw_eyes(canvas, x: float, y: float, size: float, happy: bool) -> None:
    for side in (-1, 1):
        place = x + 15 * side * size, y
        if happy:
            canvas.ellipse(*place, 13 * size, 16 * size, OUTLINE, 0, False)
            light = place[0] + 2 * size, y - 3 * size
            canvas.ellipse(*light, 5 * size, 6 * size, WHITE, 0, False)
        else:
            points = [(place[0] - 7 * size, y), (place[0], y + 5 * size)]
            points.append((place[0] + 7 * size, y))
            curve = smooth_curve(points, 4)
            for start, end in zip(curve, curve[1:]):
                canvas.line(start, end, OUTLINE, 3.4 * size)
        cheek = x + 25 * side * size, y + 9 * size
        canvas.ellipse(*cheek, 12 * size, 8 * size, (255, 160, 140), 0, False)
    if happy:
        canvas.ellipse(x, y + 11 * size, 15 * size, 14 * size, (150, 56, 80), 0, False)
    else:
        canvas.ellipse(x, y + 10 * size, 8 * size, 5 * size, OUTLINE, 0, False)


def _draw_cap(canvas, top, width, height, color, zone, dots=None) -> None:
    """Dome with its gills, its light and its wet reflection"""
    y = top + height
    dark = mix(color, (60, 20, 60), 0.34)
    gills = mix((255, 232, 196), SHADES[zone], 0.5 * STRENGTHS[zone])
    canvas.ellipse(0, y, width, 0.42 * height, gills)
    for index in range(-5, 6):
        x = index * width / 12
        tint = mix(gills, (120, 70, 80), 0.35)
        canvas.line((0.45 * x, y - 2), (x, y + 0.15 * height), tint, 2.5)
    shape = dome(0, y, width, height)
    edge = [(-0.5 * width, y), (-0.25 * width, y + 0.13 * height)]
    edge += [(0, y + 0.18 * height), (0.25 * width, y + 0.13 * height)]
    shape = shape + smooth_curve(edge, 5)[1:]
    canvas.polygon(shape, dark)
    light = [(x * 0.97 - 2, y + (py - y) * 0.96 - 5) for x, py in shape]
    canvas.polygon(light, color, False)
    if dots:
        for dx, dy, size in ((-0.27, 0.42, 26), (0.02, 0.68, 30), (0.29, 0.46, 25)) + (
            (-0.06, 0.2, 21),
            (0.4, 0.13, 15),
            (-0.42, 0.12, 15),
        ):
            size *= width / 190
            canvas.ellipse(dx * width, y - dy * height, size, 0.72 * size, dots, 0, 0)
    shine = mix(color, WHITE, 0.72)  # Wet
    arc = [(-0.38 * width, y - 0.5 * height), (-0.27 * width, y - 0.74 * height)]
    arc += [(-0.1 * width, y - 0.9 * height)]
    curve = smooth_curve(arc, 6)
    for start, end in zip(curve, curve[1:]):
        canvas.line(start, end, shine, 0.036 * width)
    canvas.ellipse(-0.01 * width, y - 0.92 * height, 9, 7, shine, 0, False)


def create_mushroom(kind: int, zone: int, note: int, happy: bool) -> pygame.Surface:
    """Cap and top of the stem. CAP_SIZE, the top of the cap is at CAP_TOP"""
    canvas = create_soft_canvas(*CAP_SIZE, (255, 240, 220))
    top = CAP_TOP - CAP_SIZE[1] / 2
    stem = shade((255, 238, 208), zone)
    if kind == PUFF:
        color = shade((250, 236, 226), zone, 0.7)
        canvas.ellipse(0, 72, 44, 60, stem)
        canvas.ellipse(0, top + 62, 158, 128, mix(color, (120, 90, 120), 0.25))
        canvas.ellipse(-4, top + 58, 146, 116, color, 0, False)
        rng = random.Random(3)
        for _ in range(26):
            angle, far = rng.uniform(0, 6.28), rng.uniform(0.5, 1) ** 0.5
            x, y = 64 * far * math.cos(angle), top + 58 + 48 * far * math.sin(angle)
            spot = mix(color, (190, 150, 150), 0.4)
            canvas.ellipse(x, y, 8, 6, spot, 0, False)
        canvas.ellipse(-32, top + 24, 34, 15, WHITE, -24, False)
        _draw_eyes(canvas, 0, top + 62, 1.25, happy)
        return canvas.get()
    if kind == TINY:
        stroke(canvas, [(0, 90), (4, 40), (0, top + 52)], stem, 17)
        _draw_cap(canvas, top, 104, 50, shade((255, 196, 84), zone), zone)
        _draw_eyes(canvas, 0, top + 72, 0.72, happy)
        return canvas.get()
    width, height, color, dots = {
        RED: (196, 92, (236, 70, 66), (255, 246, 228)),
        FLAT: (238, 58, (240, 158, 72), None),
        BLUE: (176, 104, (66, 176, 255), (214, 250, 255)),
        NOTE: (190, 88, NOTES[note], mix(NOTES[note], WHITE, 0.7)),
    }[kind]
    bright = kind in (BLUE, NOTE)
    color = color if bright else shade(color, zone, 0.8)
    dots = dots if bright or not dots else shade(dots, zone, 0.6)
    if kind == NOTE and not happy:  # Lights up when somebody lands
        color = mix(color, (66, 52, 170), 0.36)
    canvas.polygon(
        smooth_curve(
            [(-27, top + height), (-23, 62), (-29, 96), (29, 96), (23, 62)]
            + [(27, top + height)],
            5,
            True,
        ),
        stem,
    )
    _draw_cap(canvas, top, width, height, color, zone, dots)
    _draw_eyes(canvas, 0, top + height + 36, 0.95, happy)
    return canvas.get()


def create_stem(reach: int, zone: int) -> pygame.Surface:
    """From the edge of the screen on the left, up to the cap. Its end: 32 pixels from the
    right, 20 from the top"""
    drop = 90 + int(0.36 * reach)
    width, height = reach + 32, drop + 80
    canvas = create_soft_canvas(width, height, (255, 240, 220))
    color = shade((240, 220, 190), zone)
    right, up = width / 2 - 32, -height / 2 + 20
    points = [(-width / 2 - 20, up + drop + 14), (-width / 2 + 0.45 * reach, up + drop)]
    points += [(right - 0.14 * reach, up + 0.72 * drop), (right, up)]
    curve = smooth_curve(points, 14)
    stroke(canvas, curve, color, 40)
    dark, light = mix(color, OUTLINE, 0.25), mix(color, WHITE, 0.35)
    for shift, tint, size in ((9, dark, 15), (-9, light, 7)):
        line = [(x + 0.4 * shift, y + shift) for x, y in curve]
        for start, end in zip(line, line[1:]):
            canvas.line(start, end, tint, size)
    rng = random.Random(reach + zone)
    for x, y in curve[3:-8:4]:  # Moss
        green = shade((116, 176, 78), zone, 0.9)
        size = rng.uniform(18, 34)
        canvas.ellipse(x, y - 17, size, 0.6 * size, green, 0, False)
        canvas.ellipse(x - 2, y - 20, 0.5 * size, 6, mix(green, WHITE, 0.25), 0, False)
    return canvas.get()


def create_giant_mushroom() -> pygame.Surface:
    canvas = create_soft_canvas(*GIANT_SIZE, (255, 240, 220))
    top = GIANT_TOP - GIANT_SIZE[1] / 2
    stem = (255, 242, 214)
    points = [(-104, top + 160), (-84, 120), (-120, 230), (120, 230), (84, 120)]
    canvas.polygon(smooth_curve(points + [(104, top + 160)], 6, True), stem)
    _draw_cap(canvas, top, 660, 186, (240, 72, 72), 3, (255, 248, 226))
    _draw_eyes(canvas, 0, top + 262, 2.5, True)
    return canvas.get()


# Friends


def create_moth(wings: int) -> pygame.Surface:
    """wings: 0 = up, 1 = down. Carries the dormouse"""
    canvas = create_soft_canvas(300, 190, (250, 220, 200))
    lift = -14 if wings == 0 else 26
    for side in (-1, 1):
        upper = [(12 * side, 2), (62 * side, -44 + 1.5 * lift)]
        upper += [(138 * side, -26 + 1.7 * lift), (116 * side, 26 + lift)]
        upper += [(44 * side, 30)]
        canvas.polygon(smooth_curve(upper, 6, True), (255, 196, 170))
        inner = [(x * 0.8 + 6 * side, y * 0.8 + 3) for x, y in upper]
        canvas.polygon(smooth_curve(inner, 6, True), (255, 228, 196), False)
        spot = 92 * side, -6 + 1.45 * lift
        canvas.ellipse(*spot, 34, 34, (186, 110, 160), 0, False)
        canvas.ellipse(*spot, 17, 17, (255, 240, 150), 0, False)
        canvas.line((9 * side, -32), (38 * side, -66), OUTLINE, 5)
        for step in range(3):
            x, y = (20 + 8 * step) * side, -44 - 9 * step
            canvas.line((x, y), (x + 13 * side, y + 4), OUTLINE, 3)
    canvas.ellipse(0, 14, 50, 72, (255, 244, 224))
    canvas.ellipse(0, -18, 56, 46, (255, 244, 224))
    _draw_eyes(canvas, 0, -20, 0.95, True)
    return canvas.get()


def create_snail() -> pygame.Surface:
    canvas = create_soft_canvas(130, 110, (250, 220, 160))
    skin = (250, 214, 150)
    body = [(-54, 42), (-10, 38), (28, 34), (40, 4)]
    stroke(canvas, smooth_curve(body, 6), skin, 24)
    for dx in (-8, 10):
        canvas.line((42 + dx, 0), (44 + 1.7 * dx, -26), OUTLINE, 6)
        canvas.ellipse(44 + 1.7 * dx, -28, 13, 13, WHITE)
        canvas.ellipse(46 + 1.7 * dx, -28, 6, 7, OUTLINE, 0, False)
    for size, color in ((70, (196, 104, 150)), (48, (240, 150, 170))):
        canvas.ellipse(-16, 8, size, 0.94 * size, color, 0, size == 70)
    canvas.ellipse(-16, 8, 26, 24, (196, 104, 150), 0, False)
    canvas.ellipse(-28, -10, 16, 8, WHITE, -30, False)
    canvas.ellipse(40, 14, 11, 7, PINK, 0, False)
    return canvas.get()


def create_frog(singing: bool) -> pygame.Surface:
    canvas = create_soft_canvas(130, 120, (120, 220, 110))
    green = (116, 214, 104)
    for side in (-1, 1):
        canvas.ellipse(42 * side, 34, 34, 42, mix(green, OUTLINE, 0.12), 24 * side)
        canvas.ellipse(38 * side, 52, 32, 12, (255, 170, 80))
    canvas.ellipse(0, 26, 76, 60, green)
    if singing:
        canvas.ellipse(0, 32, 60, 48, (255, 244, 180))
    else:
        canvas.ellipse(0, 36, 50, 38, (240, 250, 190), 0, False)
    canvas.ellipse(0, -8, 84, 52, green)
    for side in (-1, 1):
        canvas.ellipse(25 * side, -32, 32, 32, green)
        canvas.ellipse(25 * side, -33, 22, 22, (255, 96, 80), 0, False)
        canvas.ellipse(25 * side, -33, 7, 15, OUTLINE, 0, False)
        canvas.ellipse(32 * side, -2, 13, 8, PINK, 0, False)
    curve = smooth_curve([(-20, -4), (0, 5), (20, -4)], 5)
    for start, end in zip(curve, curve[1:]):
        canvas.line(start, end, OUTLINE, 3.5)
    return canvas.get()


def create_beetle() -> pygame.Surface:
    """Plays the drum on its belly"""
    canvas = create_soft_canvas(120, 120, (90, 120, 220))
    for side in (-1, 1):
        canvas.line((30 * side, 26), (52 * side, 46), OUTLINE, 7)
        canvas.line((26 * side, 8), (54 * side, -8), OUTLINE, 7)
        canvas.line((8 * side, -40), (22 * side, -56), OUTLINE, 5)
    canvas.ellipse(0, 18, 72, 70, (78, 120, 226))
    canvas.ellipse(0, 24, 48, 48, (255, 226, 150), 0, False)
    canvas.ellipse(0, -24, 52, 44, (62, 82, 160))
    _draw_eyes(canvas, 0, -24, 0.85, True)
    return canvas.get()


# The forest


def create_light(size: int, color: Color, power: float = 0.9) -> pygame.Surface:
    """Soft halo"""
    line = np.linspace(-1, 1, size, dtype=np.float32)
    far = np.clip(1 - np.hypot(line[:, None], line[None]), 0, 1)
    pixels = np.zeros((size, size, 4), np.uint8)
    pixels[..., :3] = color
    pixels[..., 3] = 255 * power * far**2.2
    return _to_surface(pixels)


def _to_surface(pixels: np.ndarray) -> pygame.Surface:
    size = pixels.shape[1::-1]
    image = pygame.image.frombuffer(pixels.tobytes(), size, "RGBA")
    return image.convert_alpha()


def create_firefly(size: int) -> pygame.Surface:
    image = create_light(size, (255, 236, 120))
    middle = size // 2, size // 2
    pygame.draw.circle(image, (255, 252, 214), middle, max(2, size // 9))
    return image


def create_trunk(zone: int) -> pygame.Surface:
    """Left side of the screen: can be repeated vertically"""
    width, height = TRUNK_SIZE
    rng = random.Random(7)  # Same shape for all the zones
    bark = shade((112, 84, 70), zone, 1.2)
    image = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    image.fill((*bark, 0))

    def edge(y: float) -> float:
        turn = math.tau * y / height
        return 62 + 9 * math.sin(turn) + 6 * math.sin(3 * turn + 1)

    rows = range(0, height + 1, 8)
    outline = [(2 * edge(y), 2 * y) for y in rows]
    dark = mix(bark, (16, 18, 40), 0.55)
    pygame.draw.polygon(
        image, dark, [(x + 8, y) for x, y in outline] + [(0, 2 * height), (0, 0)]
    )
    pygame.draw.polygon(image, bark, outline + [(0, 2 * height), (0, 0)])
    light = mix(bark, SHADES[zone] if zone else (200, 220, 160), 0.35)
    for index in range(11):
        ratio = index / 10
        tint = light if index in (6, 8, 9) else mix(bark, dark, 0.7)
        phase, size = rng.uniform(0, 6), rng.choice((3, 5, 7))
        line = [
            (x * ratio + 7 * math.sin(math.tau * y / 2 / height * 2 + phase), y)
            for x, y in outline
        ]
        pygame.draw.lines(image, tint, False, line, size)
    green = shade((108, 172, 72), zone)
    for index in range(70):  # Moss, hanging on the edge
        y = rng.uniform(0, height)
        near = rng.random() < 0.65
        x = edge(y) - (rng.uniform(-4, 16) if near else rng.uniform(20, 60))
        size = rng.uniform(12, 34)
        tint = mix(green, rng.choice((dark, WHITE)), rng.uniform(0, 0.26))
        for shift in (-height, 0, height):
            rect = pygame.Rect(0, 0, 2 * size, 1.5 * size)
            rect.center = 2 * x, 2 * (y + shift)
            pygame.draw.ellipse(image, tint, rect)
    for y, size in ((130, 62), (172, 46), (510, 56)):  # Small shelves
        x = edge(y)
        color = NOTES[y % 5] if zone == 2 else shade((246, 190, 120), zone)
        for grow, tint in ((5, dark), (0, color)):
            rect = pygame.Rect(0, 0, 2 * (size + grow), size + 2 * grow)
            rect.center = 2 * x + 6, 2 * y
            pygame.draw.ellipse(image, tint, rect)
        rect = pygame.Rect(2 * x - 0.5 * size, 2 * y - 0.35 * size, size, 0.24 * size)
        pygame.draw.ellipse(image, mix(color, WHITE, 0.55), rect)
    return pygame.transform.smoothscale(image, TRUNK_SIZE).convert_alpha()


def create_branches(zone: int) -> pygame.Surface:
    """Trees between the background and the mushrooms: can be repeated vertically"""
    width, height = 720, 900
    color = ((16, 50, 50), (96, 142, 134), (34, 28, 92), (150, 150, 74))[zone]
    leaf = ((30, 86, 70), (122, 168, 148), (48, 48, 134), (190, 196, 92))[zone]
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill((*color, 0))
    rng = random.Random(11)
    for x, size in ((196, 46), (560, 62)):
        points = [
            (x + 9 * math.sin(math.tau * y / height + x), y)
            for y in range(0, height + 1, 20)
        ]
        shape = [(px - size / 2, y) for px, y in points]
        shape += [(px + size / 2, y) for px, y in reversed(points)]
        pygame.draw.polygon(image, color, shape)
        for row in range(3):
            y = (row + rng.uniform(0.2, 0.8)) * height / 3
            side = rng.choice((-1, 1))
            tip = pygame.Vector2(x + 150 * side, y - 70)
            curve = smooth_curve([(x, y), (x + 80 * side, y - 22), tip], 8)
            for index, (px, py) in enumerate(curve):
                pygame.draw.circle(image, color, (px, py), 11 - 0.5 * index)
            for _ in range(9):
                place = tip + (rng.uniform(-56, 56), rng.uniform(-34, 34))
                big = rng.uniform(22, 46)
                for shift in (-height, 0, height):
                    rect = pygame.Rect(0, 0, big, 0.55 * big)
                    rect.center = place + (0, shift)
                    tint = mix(color, leaf, rng.random())
                    pygame.draw.ellipse(image, tint, rect)
    return image.convert_alpha()


def create_ground() -> pygame.Surface:
    """720 x 460, the first mushroom is on it"""
    image = pygame.Surface((720, 460), pygame.SRCALPHA)
    image.fill((20, 56, 48, 0))
    rng = random.Random(2)
    hill = [(0, 120), (180, 78), (360, 62), (560, 86), (720, 120), (720, 460)]
    pygame.draw.polygon(image, (38, 92, 62), smooth_curve(hill[:5], 9) + [(720, 460)])
    pygame.draw.polygon(
        image, (38, 92, 62), [(0, 120), (720, 120), (720, 460), (0, 460)]
    )
    for index in range(330):  # Moss
        y = 74 + 380 * (index / 330) ** 1.2
        x, size = rng.uniform(-20, 740), rng.uniform(16, 46)
        tint = mix((74, 140, 74), (22, 58, 52), y / 430 + rng.uniform(-0.2, 0.2))
        tint = [min(255, max(0, c)) for c in tint]
        if y > 74 + 0.16 * abs(x - 360):
            pygame.draw.ellipse(image, tint, (x - size, y, 2 * size, 0.8 * size))
    for x, y, size in ((180, 190, 250), (566, 250, 220), (300, 340, 320)):  # Puddles
        rect = pygame.Rect(0, 0, size, 0.25 * size)
        rect.center = x, y
        pygame.draw.ellipse(image, (18, 48, 50), rect.inflate(14, 10))
        pygame.draw.ellipse(image, (92, 150, 148), rect)
        shine = rect.inflate(-0.25 * size, -0.12 * size).move(-10, -5)
        pygame.draw.ellipse(image, (150, 204, 192), shine)
    for x, y, size, seed in ((70, 130, 130, 1), (650, 140, 150, 2), (480, 110, 90, 3)):
        fern = create_fern(size, (64, 142, 78), seed)
        image.blit(fern, fern.get_rect(midbottom=(x, y)))
    return image.convert_alpha()


def create_front_leaf(zone: int) -> pygame.Surface:
    """Dark fern, very close, on the left side"""
    color = ((10, 36, 38), (58, 98, 94), (22, 16, 64), (96, 112, 46))[zone]
    fern = create_fern(250, color, 4)
    return pygame.transform.rotozoom(fern, -68, 1.0)


def _add_halo(pixels: np.ndarray, x, y, radius, color, power) -> None:
    """Adds light. Everything for an image of half size"""
    x, y, radius = int(x), int(y), int(radius)
    rows = slice(max(0, y - radius), min(len(pixels), y + radius))
    columns = slice(max(0, x - radius), min(pixels.shape[1], x + radius))
    down = np.arange(rows.start, rows.stop, dtype=np.float32)[:, None] - y
    across = np.arange(columns.start, columns.stop, dtype=np.float32)[None] - x
    level = np.clip(1 - np.hypot(down, across) / radius, 0, 1) ** 2 * power
    pixels[rows, columns] += level[..., None] * np.array(color, np.float32)


def create_forest() -> pygame.Surface:
    """Everything behind: from the dark ground up to the sky, SKY_SIZE"""
    width, height = SKY_SIZE[0] // 2, SKY_SIZE[1] // 2
    rng = random.Random(5)
    stops = (  # Height above the ground, color
        (0, (10, 34, 38)),
        (560, (20, 62, 58)),
        (1120, (104, 158, 142)),
        (1560, (128, 172, 166)),
        (1860, (52, 76, 134)),
        (2060, (28, 28, 92)),
        (2500, (42, 28, 108)),
        (2740, (116, 86, 130)),
        (2900, (196, 176, 96)),
        (3120, (250, 226, 140)),
        (3380, (190, 226, 226)),
        (3700, (120, 192, 244)),
        (4200, (72, 146, 232)),
    )
    heights = 2 * (height - np.arange(height))
    colors = [
        np.interp(heights, [s[0] for s in stops], [s[1][c] for s in stops])
        for c in range(3)
    ]
    column = np.stack(colors, axis=-1).astype(np.float32)
    pixels = np.repeat(column[:, None], width, axis=1)
    top = (height - 3060 // 2, height)  # The trees end below the sky
    for layer, (count, darker) in enumerate(((11, 0.16), (7, 0.3), (4, 0.42))):
        mask = np.zeros((height, width), np.uint8)
        for index in range(count):
            x = (index + rng.random()) / count * width
            size = (5 + 7 * layer) * rng.uniform(0.7, 1.3)
            lean = rng.uniform(-14, 14)
            points = [(x + lean, top[0]), (x + lean + size * 0.6, top[0])]
            points += [(x + 1.3 * size, height), (x - 0.3 * size, height)]
            cv2.fillPoly(mask, [np.array(points, np.int32)], 255, cv2.LINE_AA)
            for _ in range(9):
                y = rng.uniform(top[0], height)
                side = rng.choice((-1, 1))
                end = x + side * rng.uniform(20, 60), y - rng.uniform(10, 40)
                start = int(x + size / 2), int(y)
                cv2.line(mask, start, (int(end[0]), int(end[1])), 255, 2 + layer)
                for _ in range(7):
                    place = end[0] + rng.uniform(-22, 22), end[1] + rng.uniform(-12, 12)
                    axes = int(rng.uniform(6, 15)), int(rng.uniform(3, 7))
                    center = int(place[0]), int(place[1])
                    cv2.ellipse(mask, center, axes, 0, 0, 360, 255, -1)
        mask = cv2.GaussianBlur(mask, (0, 0), 2.6 - layer)
        level = (mask / 255.0 * darker)[..., None].astype(np.float32)
        shadow = column[:, None] * 0.42 + np.array((8, 14, 26), np.float32)
        pixels += (shadow - pixels) * level / 0.5 * 0.8
    _paint_lights(pixels, rng, height)
    _paint_sky(pixels, rng, height)
    image = np.clip(pixels, 0, 255).astype(np.uint8)
    image = cv2.resize(image, SKY_SIZE, interpolation=cv2.INTER_LINEAR)
    return pygame.image.frombuffer(image.tobytes(), SKY_SIZE, "RGB").convert()


def _paint_lights(pixels: np.ndarray, rng, height: int) -> None:
    """Rays in the mist, glowing mushrooms in the dark, sun in the leaves"""
    width = pixels.shape[1]
    for base, color, power in (
        (1400, (210, 240, 200), 30),
        (2960, (255, 236, 150), 74),
    ):
        rays = np.zeros(pixels.shape[:2], np.uint8)
        y = height - base // 2
        for index in range(6):
            x = (index + rng.random()) * width / 6 + 60
            size, fall = rng.uniform(10, 30), rng.uniform(260, 380)
            points = [(x, y - 190), (x + size, y - 190)]
            points += [(x - 90 + 1.6 * size, y + fall), (x - 110, y + fall)]
            cv2.fillPoly(rays, [np.array(points, np.int32)], rng.randint(120, 255))
        rays = cv2.GaussianBlur(rays, (0, 0), 7).astype(np.float32) / 255
        rows = np.arange(height)
        fade = np.clip(1 - np.abs(rows - y - 50) / 290, 0, 1)[:, None] ** 0.8
        pixels += (rays * fade * power)[..., None] * np.array(color, np.float32) / 255
    for _ in range(46):
        x, y = rng.uniform(0, width), height - rng.uniform(1880, 2700) / 2
        color, size = rng.choice(NOTES), rng.uniform(5, 15)
        fade = 1 - abs(y - height + 1145) / 420
        _add_halo(pixels, x, y, 4.5 * size, color, 0.5 * fade)
        center = int(x), int(y)
        axes = int(size), int(0.62 * size)
        tint = [float(c) for c in mix(color, WHITE, 0.15)]
        cv2.ellipse(pixels, center, axes, 0, 180, 360, tint, -1, cv2.LINE_AA)
        stem = center[0], int(y + 1.1 * size)
        tint = [0.6 * c for c in color]
        cv2.line(pixels, center, stem, tint, max(1, int(0.3 * size)), cv2.LINE_AA)
    for _ in range(90):
        x, y = rng.uniform(0, width), height - rng.uniform(1800, 2760) / 2
        _add_halo(pixels, x, y, rng.uniform(3, 7), rng.choice(NOTES), 0.9)
    for _ in range(300):  # Leaves in the sun
        place = rng.gauss(2990, 120)
        x, y = rng.uniform(0, width), height - place / 2
        size = rng.uniform(5, 17)
        light = min(max((place - 2700) / 500, 0), 1)
        tint = mix((74, 112, 62), (226, 232, 110), light * rng.uniform(0.6, 1))
        axes, center = (int(size), int(0.5 * size)), (int(x), int(y))
        turn = rng.uniform(0, 180)
        tint = [float(c) for c in tint]
        cv2.ellipse(pixels, center, axes, turn, 0, 360, tint, -1, cv2.LINE_AA)


def _paint_sky(pixels: np.ndarray, rng, height: int) -> None:
    """Clouds, sun and rainbow above the trees"""
    width = pixels.shape[1]
    _add_halo(pixels, 0.82 * width, height - 3960 / 2, 250, (255, 224, 140), 0.7)
    _add_halo(pixels, 0.82 * width, height - 3960 / 2, 60, (255, 250, 220), 1.5)
    rows = np.arange(height - 2100, height - 1560, dtype=np.float32)[:, None]
    columns = np.arange(width, dtype=np.float32)[None]
    far = np.hypot(rows - (height - 1655), (columns - width / 2) * 1.02)
    colors = ((255, 90, 90), (255, 170, 80), (255, 236, 110), (120, 226, 130))
    colors += ((90, 180, 255), (170, 130, 250))
    part = pixels[height - 2100 : height - 1560]
    for index, color in enumerate(colors):
        level = np.exp(-(((far - 166 + 8.5 * index) / 4.6) ** 2))
        level *= 0.62 * np.clip((height - 1600 - rows) / 60, 0, 1)
        part += (np.array(color, np.float32) - part) * level[..., None]
    clouds = np.zeros((height, width), np.uint8)
    for x, place, size in ((60, 3560, 1.0), (300, 3500, 1.2), (190, 3960, 0.6)):
        for index in range(9):
            dx, big = (index - 4) * 13 * size, (20 - 2.6 * abs(index - 4)) * size
            center = int(x + dx), int(height - place / 2 - 0.4 * big)
            cv2.circle(clouds, center, int(big), 255, -1)
    clouds = cv2.GaussianBlur(clouds, (0, 0), 3).astype(np.float32)[..., None] / 255
    pixels += (np.array((255, 250, 244), np.float32) - pixels) * 0.85 * clouds


def blend(below: pygame.Surface, above: pygame.Surface) -> pygame.Surface:
    """Same trees in two lights, for the limit between two zones"""
    width, height = below.get_size()
    arrays = [
        np.frombuffer(pygame.image.tobytes(image, "RGBA"), np.uint8).reshape(
            height, width, 4
        )
        for image in (below, above)
    ]
    ratio = np.clip(1.1 - 1.2 * np.arange(height) / height, 0, 1)[:, None, None]
    pixels = arrays[0] * (1 - ratio) + arrays[1] * ratio
    return _to_surface(pixels.astype(np.uint8))


def squash(image: pygame.Surface, amount: float) -> pygame.Surface:
    """amount: 1 = flat and wide, negative = tall and thin"""
    width, height = image.get_size()
    size = round(width * (1 + 0.2 * amount)), round(height * (1 - 0.26 * amount))
    return pygame.transform.smoothscale(image, size)


def create_squashes(image: pygame.Surface, levels: Sequence[float]) -> List:
    return [squash(image, level) for level in levels]

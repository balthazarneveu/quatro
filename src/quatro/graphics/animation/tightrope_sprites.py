"""Images of the rope above the magical fairground."""

import math
import random
from typing import Sequence

import pygame

from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, dome, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import SMOOTHING, vertical_gradient

FUR, LIGHT, DARK = (214, 98, 52), (255, 240, 220), (96, 52, 56)  # Red panda
COAT, COAT_LIGHT, GOLD = (70, 84, 200), (112, 132, 240), (255, 206, 84)
HAT, RIBBON = (88, 62, 150), (255, 92, 120)
RED, CREAM, BLUE = (232, 76, 92), (255, 240, 216), (84, 110, 220)
TEAL, PINK = (64, 178, 190), (244, 132, 176)
GLOW = (255, 214, 130)
WALKER_SIZE = (260, 400)
WALKER_FEET = 372  # From the top of the image
WALK_PHASES, WHEEL_PHASES = 8, 6
POLE_LENGTH = 440


# The walker


def _draw_tail(canvas, x: float, y: float, swing: float) -> None:
    """Long tail with rings, which helps to keep the balance. swing: -1 to 1"""
    end = (x + 88 + 8 * swing, y - 22 + 26 * swing)
    points = smooth_curve([(x, y), (x + 44, y + 24), end], 12)
    for border in (canvas.border, 0):
        for index, (a, b) in enumerate(points):
            ratio = index / (len(points) - 1)
            size = 20 + 20 * math.sin(math.pi * min(0.15 + 0.7 * ratio, 1)) + 2 * border
            ring = CREAM if int(ratio * 7.9) % 2 else FUR
            ring = DARK if ratio > 0.92 else mix(ring, FUR, 0.25)
            color = canvas.outline if border else ring
            canvas.ellipse(a, b, size, size, color, outlined=False)


def _draw_hat(canvas, x: float, y: float) -> None:
    canvas.ellipse(x, y, 62, 18, HAT, -8)
    canvas.polygon(
        [(x - 20, y), (x + 18, y - 4), (x + 21, y - 42), (x - 25, y - 38)], HAT
    )
    canvas.polygon(
        [(x - 21, y - 2), (x + 18, y - 6), (x + 19, y - 16), (x - 22, y - 12)],
        RIBBON,
        outlined=False,
    )
    canvas.line((x - 17, y - 34), (x - 14, y - 18), mix(HAT, WHITE, 0.35), 5)


def _draw_head(canvas, x: float, y: float, front: bool = False) -> None:
    for side in (-1, 1):
        canvas.ellipse(x + side * 40, y - 32, 42, 42, LIGHT)
        if front:
            canvas.ellipse(x + side * 39, y - 29, 24, 24, DARK, outlined=False)
        else:
            canvas.ellipse(x + side * 36, y - 27, 32, 32, FUR, outlined=False)
    canvas.ellipse(x, y, 104, 88, FUR)
    if front:
        for side in (-1, 1):
            canvas.ellipse(x + side * 30, y + 12, 38, 42, LIGHT, outlined=False)
            canvas.ellipse(x + side * 27, y - 20, 20, 11, LIGHT, side * -18, False)
            canvas.ellipse(x + side * 23, y + 2, 14, 19, OUTLINE, outlined=False)
            canvas.ellipse(x + side * 23 - 3, y - 3, 5, 6, WHITE, outlined=False)
            canvas.ellipse(x + side * 36, y + 20, 15, 10, (255, 160, 150), 0, False)
        canvas.ellipse(x, y + 22, 42, 32, LIGHT, outlined=False)
        canvas.ellipse(x, y + 12, 15, 10, OUTLINE, outlined=False)
        smile = [(-13, 22), (-7, 28), (0, 23), (7, 28), (13, 22)]
        smile = smooth_curve([(x + a, y + b) for a, b in smile], 5)
        for start, end in zip(smile, smile[1:]):
            canvas.line(start, end, OUTLINE, 3)
    else:
        canvas.ellipse(x - 20, y + 20, 42, 20, mix(FUR, WHITE, 0.2), 15, False)
    _draw_hat(canvas, x - 2, y - 40)


def _draw_coat(canvas, x: float, y: float, wave: float, front: bool = False) -> None:
    """Waistcoat with two tails moving behind"""
    if not front:
        for side in (-1, 1):
            tip = (x + side * 20 + 5 * wave, y + 70 - 3 * side * wave)
            points = [(x + side * 3, y + 24), (x + side * 36, y + 20), tip]
            canvas.polygon(points, COAT)
    canvas.box(x, y, 84, 76, COAT, 30)
    if front:
        canvas.box(x, y + 2, 34, 62, LIGHT, 14, False)
        for dy in (-10, 8, 26):
            canvas.ellipse(x, y + dy, 9, 9, GOLD, outlined=False)
        for side in (-1, 1):  # Bow tie
            wing = [(x, y - 30), (x + side * 20, y - 40), (x + side * 20, y - 20)]
            canvas.polygon(wing, RIBBON)
    else:
        canvas.line((x, y - 30), (x, y + 32), mix(COAT, OUTLINE, 0.3), 3)
        canvas.box(x, y + 20, 72, 9, GOLD, 4, False)
        canvas.ellipse(x - 20, y - 18, 24, 14, COAT_LIGHT, 20, False)
        for side in (-1, 1):
            canvas.ellipse(x + side * 11, y + 20, 11, 11, mix(GOLD, WHITE, 0.4), 0, 0)
    for side in (-1, 1):  # Epaulettes
        canvas.ellipse(x + side * 34, y - 24, 28, 17, GOLD, side * 20)


def create_walker(phase: float, on_wheel: bool = False) -> pygame.Surface:
    """Seen from behind, holding the pole: one foot after the other, or on a unicycle.

    Args:
        phase: 0 to 1, of the walk or of the pedals
    """
    shift = WALKER_FEET - WALKER_SIZE[1] / 2  # y = 0: on the rope
    canvas = create_soft_canvas(*WALKER_SIZE, FUR, outline=OUTLINE, offset=(0, shift))
    angle = 2 * math.pi * phase
    wave = math.sin(angle)
    if on_wheel:
        hips = -138
        canvas.ellipse(0, -48, 25, 96, OUTLINE, outlined=False)
        canvas.ellipse(0, -48, 15, 86, (104, 96, 130), outlined=False)
        canvas.ellipse(0, -48, 7, 60, CREAM, outlined=False)
        pedals = {side: -48 + 20 * side * math.sin(angle) for side in (-1, 1)}
        stroke(canvas, [(-15, -48), (-15, -100), (15, -100), (15, -48)], GOLD, 6)
        stroke(canvas, [(0, -102), (0, -124)], GOLD, 8)
        canvas.ellipse(0, -128, 62, 20, RED)
        for side, y in pedals.items():
            knee = (side * 48, (hips + y) / 2 + 6)
            stroke(canvas, [(side * 20, hips), knee, (side * 32, y - 8)], DARK, 20)
            canvas.ellipse(side * 34, y, 34, 20, DARK)
    else:
        hips = -62 + 2.5 * math.cos(2 * angle)
        for side in (-1, 1):
            step = math.sin(angle + (math.pi if side > 0 else 0))
            speed = math.cos(angle + (math.pi if side > 0 else 0))
            lift = max(0.0, speed)  # This foot goes around the other one
            foot = (side * (4 + 24 * lift), -9 - 9 * step - 20 * lift)
            knee = (side * (20 + 10 * lift), (hips + foot[1]) / 2 - 4)
            stroke(canvas, [(side * 17, hips), knee, foot], DARK, 21)
            canvas.ellipse(foot[0], foot[1] + 1, 32, 20, DARK)
    body = hips - 36
    _draw_tail(canvas, 4, hips + 2, wave * (0.3 if on_wheel else 0.8))
    for side in (-1, 1):
        points = [(side * 34, body - 18), (side * 62, body + 4), (side * 72, body + 2)]
        stroke(canvas, points, COAT, 21)
        canvas.ellipse(side * 75, body + 1, 22, 24, WHITE)
    _draw_coat(canvas, 0, body, wave)
    _draw_head(canvas, 0, body - 78)
    return canvas.get()


def create_tumbler() -> pygame.Surface:
    """In the air, with arms and legs wide open"""
    canvas = create_soft_canvas(300, 320, FUR, outline=OUTLINE, offset=(0, 24))
    _draw_tail(canvas, 6, 46, -0.5)
    for side in (-1, 1):
        leg = [(side * 18, 40), (side * 44, 66), (side * 62, 96)]
        stroke(canvas, leg, DARK, 21)
        canvas.ellipse(side * 66, 102, 34, 24, DARK)
        stroke(canvas, [(side * 32, -8), (side * 66, -26), (side * 92, -56)], COAT, 21)
        canvas.ellipse(side * 96, -62, 25, 25, WHITE)
    _draw_coat(canvas, 0, 12, 0.0, True)
    _draw_head(canvas, 0, -64, True)
    return canvas.get()


def create_bow(up: bool) -> pygame.Surface:
    """Facing the audience. The feet are at the bottom of the image"""
    canvas = create_soft_canvas(300, 340, FUR, outline=OUTLINE, offset=(0, 30))
    _draw_tail(canvas, 10, 74, 0.6 if up else -0.4)
    for side in (-1, 1):
        stroke(canvas, [(side * 18, 84), (side * 20, 116)], DARK, 22)
        canvas.ellipse(side * 24, 126, 42, 22, DARK)
        arm = [(side * 34, 20), (side * 68, 0), (side * 84, -44)]
        if not up:
            arm = [(side * 34, 20), (side * 74, 24), (side * 102, 0)]
        stroke(canvas, arm, COAT, 21)
        canvas.ellipse(*arm[-1], 26, 26, WHITE)
    _draw_coat(canvas, 0, 46, 0.0, True)
    _draw_head(canvas, 0, -34, True)
    return canvas.get()


def create_pole() -> pygame.Surface:
    """Striped pole with a ball at each end. The coat hides its middle"""
    canvas = create_soft_canvas(POLE_LENGTH + 40, 44, CREAM, outline=OUTLINE)
    canvas.box(0, 0, POLE_LENGTH, 10, CREAM, 5)
    for index in range(-7, 8):
        if index % 2:
            canvas.box(index * 28, 0, 28, 10, RED, 1, False)
    canvas.line((-POLE_LENGTH / 2, -3), (POLE_LENGTH / 2, -3), (255, 222, 214), 2)
    for side in (-1, 1):
        canvas.ellipse(side * POLE_LENGTH / 2, 0, 26, 26, GOLD)
        canvas.ellipse(side * POLE_LENGTH / 2 - 4, -5, 8, 7, (255, 240, 190), 0, False)
    return canvas.get()


def create_dove(phase: float, resting: bool = False) -> pygame.Surface:
    """Turned to the right. phase: of the wings"""
    canvas = create_soft_canvas(150, 130, WHITE, outline=(104, 110, 160), border=3)
    shade = (214, 222, 246)
    wave = math.sin(2 * math.pi * phase)
    if not resting:  # Other wing
        tip = (-16, 4 - 44 * wave)
        canvas.polygon([(-14, 4), *smooth_curve([(-6, 0), tip, (18, 4)], 6)], shade)
    canvas.polygon([(-20, 8), (-58, 2), (-60, 14), (-52, 22), (-18, 20)], shade)
    canvas.ellipse(0, 12, 60, 36, WHITE, -8)
    canvas.polygon([(36, -8), (54, -2), (37, 4)], (255, 170, 90))
    canvas.ellipse(24, -6, 32, 30, WHITE)
    canvas.ellipse(4, 10, 46, 28, WHITE, -12, False)
    canvas.ellipse(29, -9, 5, 7, OUTLINE, outlined=False)
    if resting:
        canvas.ellipse(-10, 10, 44, 22, shade, -16)
        for x in (-4, 8):
            canvas.line((x, 28), (x, 42), (240, 130, 90), 4)
    else:
        tip = (-22, 2 - 58 * wave)
        wing = smooth_curve([(-20, 8), tip, (-2, 8 - 34 * wave), (16, 6)], 6)
        canvas.polygon(wing, WHITE)
    return canvas.get()


# The rope


def create_trampoline() -> pygame.Surface:
    """Seen from above, without its balloons"""
    canvas = create_soft_canvas(440, 170, BLUE, outline=OUTLINE)
    canvas.ellipse(0, 12, 420, 128, mix(BLUE, OUTLINE, 0.35))
    canvas.ellipse(0, 0, 420, 128, BLUE)
    for index in range(28):
        angle = 2 * math.pi * index / 28
        x, y = 192 * math.cos(angle), 56 * math.sin(angle)
        canvas.ellipse(x, y, 17, 9, GOLD if index % 2 else CREAM, outlined=False)
    canvas.ellipse(0, 0, 350, 98, (62, 58, 110), outlined=False)
    canvas.ellipse(0, 3, 340, 90, (92, 90, 156), outlined=False)
    star = []
    for step in range(10):
        size = 1.0 if step % 2 == 0 else 0.5
        angle = math.pi * step / 5
        star.append((92 * size * math.sin(angle), 3 - 34 * size * math.cos(angle)))
    canvas.polygon(star, (255, 224, 120), False)
    return canvas.get()


def create_balloon(color) -> pygame.Surface:
    canvas = create_soft_canvas(90, 116, color, outline=OUTLINE)
    canvas.polygon([(-7, 46), (7, 46), (0, 34)], color)
    canvas.ellipse(0, -6, 66, 80, color)
    canvas.ellipse(-14, -22, 14, 24, mix(color, WHITE, 0.6), 24, False)
    return canvas.get()


def create_platform() -> pygame.Surface:
    """Small round stage at the top of a mast: 4 units wide, the floor is at 0.36"""
    canvas = create_soft_canvas(320, 150, RED, outline=OUTLINE)
    canvas.polygon([(-92, 24), (92, 24), (34, 70), (-34, 70)], mix(RED, OUTLINE, 0.3))
    canvas.ellipse(0, 8, 300, 92, mix(GOLD, OUTLINE, 0.25))
    canvas.ellipse(0, -8, 300, 92, GOLD)
    canvas.ellipse(0, -10, 276, 78, RED, outlined=False)
    canvas.ellipse(0, -10, 200, 54, CREAM, outlined=False)
    canvas.ellipse(0, -10, 176, 46, RED, outlined=False)
    return canvas.get()


def create_hoop(paper: bool) -> pygame.Surface:
    """Large ring around the rope, closed by a thin paper with a star"""
    canvas = create_soft_canvas(360, 360, PINK, outline=OUTLINE)
    for radius, color in ((172, OUTLINE), (168, GOLD), (150, OUTLINE), (146, None)):
        fill = color or ((255, 232, 190, 105) if paper else (0, 0, 0, 0))
        center = canvas.image.get_rect().center
        pygame.draw.circle(canvas.image, fill, center, 2 * radius)
    if paper:
        points = []
        for step in range(10):
            size = 92 if step % 2 == 0 else 46
            angle = math.pi * step / 5
            points.append((size * math.sin(angle), -size * math.cos(angle)))
        canvas.polygon(smooth_curve(points, 4, True), (255, 150, 170, 190), False)
    for index in range(24):
        angle = math.pi * index / 12
        x, y = 159 * math.sin(angle), 159 * math.cos(angle)
        color = WHITE if index % 2 else RED
        canvas.ellipse(x, y, 11, 11, color, outlined=False)
    return canvas.get()


def create_unicycle() -> pygame.Surface:
    """Waiting for the walker"""
    canvas = create_soft_canvas(120, 180, GOLD, outline=OUTLINE)
    canvas.ellipse(0, 34, 30, 104, OUTLINE, outlined=False)
    canvas.ellipse(0, 34, 18, 92, (104, 96, 130), outlined=False)
    canvas.ellipse(0, 34, 8, 64, CREAM, outlined=False)
    stroke(canvas, [(-17, 34), (-17, -22), (17, -22), (17, 34)], GOLD, 7)
    stroke(canvas, [(0, -24), (0, -56)], GOLD, 8)
    canvas.ellipse(0, -62, 66, 22, RED)
    for side in (-1, 1):
        canvas.box(side * 32, 34 + 12 * side, 24, 9, CREAM, 3)
    return canvas.get()


def create_lantern(color) -> pygame.Surface:
    """Paper lantern with its glow. Hangs from the top of the image"""
    canvas = create_soft_canvas(120, 130, GLOW)
    for radius in range(58, 24, -4):
        _add_glow(canvas, 0, 8, 2 * radius, 2 * radius, color, 14)
    canvas.line((0, -65), (0, -24), OUTLINE, 3)
    canvas.ellipse(0, 8, 52, 62, color, outlined=False)
    canvas.ellipse(0, 10, 32, 52, mix(color, (255, 250, 210), 0.6), outlined=False)
    for y in (-22, 38):
        canvas.box(0, y, 24, 7, mix(color, OUTLINE, 0.5), 2, False)
    return canvas.get()


def create_wind() -> pygame.Surface:
    """Three curls going to the right"""
    canvas = create_soft_canvas(420, 300, WHITE)
    for dx, dy, size in ((0, -70, 1.0), (-46, 10, 0.8), (20, 86, 0.9)):
        points = [(-190, 8), (-60, -6), (40, 6), (110, -6), (138, -36), (112, -58)]
        points += [(84, -44), (92, -26)]
        curve = smooth_curve([(dx + x * size, dy + y * size) for x, y in points], 10)
        for index, (start, end) in enumerate(zip(curve, curve[1:])):
            ratio = index / len(curve)
            width = 3 + 11 * math.sin(math.pi * min(0.1 + 0.9 * ratio, 1.0))
            canvas.line(start, end, (232, 244, 255, 235), width)
            canvas.ellipse(*end, width, width, (232, 244, 255, 235), outlined=False)
    return canvas.get()


def create_leaf(color) -> pygame.Surface:
    canvas = create_soft_canvas(46, 30, color)
    canvas.polygon(
        smooth_curve([(-20, 0), (0, -11), (20, 0), (0, 11)], 6, True), color, 0
    )
    canvas.line((-18, 0), (14, 0), mix(color, OUTLINE, 0.3), 2)
    return canvas.get()


# The fairground, lit by its lamps


def _add_glow(canvas, x, y, width, height, color, alpha: int) -> None:
    """Transparent ellipse: drawing it directly would make a hole"""
    size = width * SMOOTHING, height * SMOOTHING
    layer = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.ellipse(layer, (*color, alpha), layer.get_rect())
    center = canvas._point(x, y)
    canvas.image.blit(layer, layer.get_rect(center=center))


def _draw_bulbs(canvas, points: Sequence, size: float = 7) -> None:
    for x, y in points:
        _add_glow(canvas, x, y, 2.6 * size, 2.6 * size, GLOW, 90)
        canvas.ellipse(x, y, size, size, (255, 246, 206), outlined=False)


def _draw_flag(canvas, x: float, y: float, color) -> None:
    canvas.line((x, y), (x, y - 34), CREAM, 4)
    canvas.polygon([(x, y - 34), (x + 28, y - 25), (x, y - 16)], color, False)


def create_tent(color, light=CREAM) -> pygame.Surface:
    """Striped big top: dark on the right, lit from the inside"""
    canvas = create_soft_canvas(460, 360, color)
    for radius in range(3):
        size = 440 - 30 * radius
        _add_glow(canvas, 0, 132, size, 76 - 8 * radius, GLOW, 26)
    stripes = 12
    bottom, top, eaves = 130, -150, 8

    def edge(ratio: float, level: float):
        """ratio: -1 to 1 around the tent. level: 0 = eaves, 1 = top"""
        angle = ratio * math.pi / 2
        width = 196 * (1 - level) ** 1.35 + 10 * level
        depth = 26 * (1 - level)
        x = width * math.sin(angle)
        return x, eaves + depth * math.cos(angle) + (top - eaves) * level

    for index in range(stripes):
        a, b = -1 + 2 * index / stripes, -1 + 2 * (index + 1) / stripes
        tint = color if index % 2 else light
        shade = mix(tint, (60, 40, 110), 0.1 + 0.34 * index / stripes)
        wall = [edge(a, 0), edge(b, 0)]
        wall += [(0.94 * x, y + bottom - eaves - 26) for x, y in reversed(wall)]
        canvas.polygon(wall, mix(shade, GLOW, 0.18), False)
        levels = [step / 8 for step in range(9)]
        roof = [edge(a, level) for level in levels]
        roof += [edge(b, level) for level in reversed(levels)]
        canvas.polygon(roof, shade, False)
    for index in range(stripes):  # Scalloped edge
        a, b = edge(-1 + 2 * index / stripes, 0), edge(
            -1 + 2 * (index + 1) / stripes, 0
        )
        tint = light if index % 2 else color
        middle = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        width = max(b[0] - a[0], 4)
        canvas.ellipse(*middle, width, 24, mix(tint, OUTLINE, 0.12), outlined=False)
    door = [(-34, 134), (-26, 62), (0, 48), (26, 62), (34, 134)]
    canvas.polygon(door, (255, 226, 150), False)
    canvas.polygon([(-34, 134), (-26, 62), (0, 48), (-12, 90)], mix(color, RED, 0.3), 0)
    canvas.polygon([(34, 134), (26, 62), (0, 48), (12, 90)], mix(color, RED, 0.3), 0)
    _draw_bulbs(canvas, [edge(-1 + index / 8, 0) for index in range(17)])
    _draw_flag(canvas, 0, top, GOLD)
    return canvas.get()


def create_carousel() -> pygame.Surface:
    canvas = create_soft_canvas(360, 320, PINK)
    canvas.ellipse(0, 112, 330, 84, (*GLOW, 46), outlined=False)
    canvas.ellipse(0, 108, 290, 66, mix(TEAL, OUTLINE, 0.3), outlined=False)
    canvas.ellipse(0, 98, 290, 66, mix(GOLD, CREAM, 0.3), outlined=False)
    canvas.box(0, 20, 70, 150, (255, 226, 160), 10, False)
    for index, x in enumerate((-112, -60, 0, 60, 112)):  # Wooden horses
        y = 62 + 22 * math.cos(x / 110) - 12 * (index % 2)
        color = (CREAM, PINK, WHITE, (160, 190, 255), CREAM)[index]
        canvas.line((x, -30), (x, y + 46), GOLD, 5)
        canvas.ellipse(x, y, 42, 20, color, outlined=False)
        canvas.polygon([(x + 10, y), (x + 20, y - 26), (x + 34, y - 20)], color, False)
        canvas.ellipse(x + 26, y - 22, 20, 12, color, 20, False)
        for dx in (-14, 12):
            canvas.line((x + dx, y + 4), (x + dx + 5, y + 24), color, 5)
        canvas.box(x, y - 8, 14, 7, RED, 2, False)
    stripes = 10
    for index in range(stripes):
        a, b = (
            math.pi * (index / stripes - 0.5),
            math.pi * ((index + 1) / stripes - 0.5),
        )
        tint = PINK if index % 2 else CREAM
        tint = mix(tint, (80, 50, 130), 0.05 + 0.28 * index / stripes)
        left, right = 160 * math.sin(a), 160 * math.sin(b)
        down_a, down_b = -36 + 24 * math.cos(a), -36 + 24 * math.cos(b)
        points = [(0, -134), (left, down_a - 16), (left, down_a), (right, down_b)]
        canvas.polygon([*points, (right, down_b - 16)], tint, False)
    places = [math.pi * (index / 12 - 0.5) for index in range(13)]
    bulbs = [(160 * math.sin(a), -36 + 24 * math.cos(a)) for a in places]
    _draw_bulbs(canvas, bulbs)
    _draw_flag(canvas, 0, -126, TEAL)
    return canvas.get()


def create_wheel(phase: float) -> pygame.Surface:
    """Big wheel. phase: 0 to 1 between two cabins"""
    canvas = create_soft_canvas(420, 480, (170, 150, 230))
    center = (0, -40)
    canvas.ellipse(0, 214, 260, 40, (*GLOW, 40), outlined=False)
    for side in (-1, 1):
        canvas.line(center, (side * 84, 216), (130, 116, 190), 13)
    metal = (196, 180, 246)
    image_center = canvas._point(*center)
    for radius, width in ((176, 7), (150, 4)):
        pygame.draw.circle(canvas.image, metal, image_center, 2 * radius, 2 * width)
    colors = (RED, GOLD, TEAL, PINK)
    cabins = 12
    bulbs = []
    for index in range(cabins):
        angle = 2 * math.pi * (index + phase * 4) / cabins
        x, y = math.sin(angle), math.cos(angle)
        rim = center[0] + 176 * x, center[1] + 176 * y
        canvas.line(center, rim, metal, 3)
        bulbs += [(center[0] + r * x, center[1] + r * y) for r in (60, 105, 150)]
        color = colors[index % 4]
        canvas.box(rim[0], rim[1] + 15, 36, 26, color, 8, False)
        canvas.box(rim[0], rim[1] + 10, 26, 10, (255, 236, 170), 3, False)
    _draw_bulbs(canvas, bulbs)
    canvas.ellipse(*center, 40, 40, GOLD, outlined=False)
    canvas.ellipse(*center, 22, 22, CREAM, outlined=False)
    return canvas.get()


def create_stall(color) -> pygame.Surface:
    canvas = create_soft_canvas(220, 170, color)
    canvas.ellipse(0, 68, 210, 30, (*GLOW, 50), outlined=False)
    canvas.box(0, 30, 150, 80, (255, 222, 150), 4, False)
    canvas.box(0, 52, 166, 40, mix(color, OUTLINE, 0.25), 5, False)
    for index in range(5):  # Toys
        tint = (PINK, TEAL, CREAM, RED, GOLD)[index]
        canvas.ellipse(-56 + 28 * index, 22, 20, 20, tint, outlined=False)
    for index in range(8):
        tint = CREAM if index % 2 else color
        x = -84 + 24 * index
        roof = [(x * 0.72 - 10, -58), (x * 0.72 + 9, -58), (x + 12, -14), (x - 12, -14)]
        canvas.polygon(roof, tint, False)
        canvas.ellipse(x, -14, 24, 16, tint, outlined=False)
    _draw_bulbs(canvas, [(-90 + 30 * index, -4) for index in range(7)], 6)
    return canvas.get()


def create_crowd(seed: int) -> pygame.Surface:
    """Small families looking up, with their lanterns"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(240, 110, (70, 56, 110))
    places = [(rng.uniform(-100, 100), rng.uniform(-24, 34)) for _ in range(15)]
    for x, y in sorted(places, key=lambda place: place[1]):
        color = mix(rng.choice((RED, TEAL, GOLD, PINK, BLUE)), (60, 44, 110), 0.3)
        _add_glow(canvas, x, y + 14, 24, 8, (30, 30, 70), 90)
        canvas.box(x, y, 15, 25, color, 7, False)
        canvas.ellipse(x, y - 17, 14, 14, (255, 220, 190), outlined=False)
        if rng.random() < 0.5:
            _draw_bulbs(canvas, [(x + 12, y - 4)], 8)
    return canvas.get()


def create_night_tree(seed: int = 0) -> pygame.Surface:
    """Round tree with fairy lights"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(170, 210, (38, 62, 96))
    canvas.box(0, 70, 15, 70, (62, 46, 82), 4, False)
    puffs = ((-34, 6, 44), (34, 8, 44), (0, -36, 52), (0, 12, 44))
    for color, shift, size in (
        ((34, 58, 92), 0, 1.0),
        ((46, 84, 110), -7, 0.84),
        ((68, 116, 124), -18, 0.45),
    ):
        for x, y, radius in puffs:
            diameter = 2 * radius * size
            canvas.ellipse(x + 0.5 * shift, y + shift, diameter, diameter, color, 0, 0)
    points = [(rng.uniform(-58, 58), rng.uniform(-66, 36)) for _ in range(13)]
    _draw_bulbs(canvas, points, 6)
    return canvas.get()


def create_air_balloon(color, light=CREAM) -> pygame.Surface:
    """Hot-air balloon, lit by its flame"""
    canvas = create_soft_canvas(260, 400, color)
    for index in range(7):
        ratio = 1 - index / 7
        tint = color if index % 2 == 0 else light
        tint = mix(tint, (70, 50, 130), 0.28 - 0.04 * index)
        canvas.ellipse(0, -62, 236 * ratio, 252, tint, outlined=False)
    canvas.polygon([(-74, 36), (74, 36), (26, 92), (-26, 92)], mix(color, GLOW, 0.3), 0)
    canvas.ellipse(0, 36, 148, 36, mix(color, GLOW, 0.3), outlined=False)
    _add_glow(canvas, 0, 78, 62, 46, GLOW, 110)
    canvas.ellipse(0, 88, 30, 22, (255, 246, 200), outlined=False)
    _add_glow(canvas, -58, -100, 26, 84, WHITE, 50)
    for x in (-22, 22):
        canvas.line((x, 92), (0.8 * x, 142), (120, 90, 110), 3)
    canvas.box(0, 158, 46, 36, (170, 112, 84), 7, False)
    canvas.box(0, 143, 52, 8, (204, 148, 104), 3, False)
    return canvas.get()


def create_pavilion() -> pygame.Surface:
    """The end of the rope: a round theatre in the sky. Its floor is at 0.9"""
    canvas = create_soft_canvas(700, 760, RED, outline=OUTLINE, border=3)
    base = 290
    canvas.ellipse(0, base + 32, 640, 104, mix(GOLD, OUTLINE, 0.35))
    canvas.ellipse(0, base + 10, 640, 104, GOLD)
    canvas.ellipse(0, base + 8, 606, 86, (150, 74, 128), outlined=False)
    canvas.ellipse(0, base + 8, 470, 62, (176, 92, 142), outlined=False)
    canvas.box(0, 90, 470, 400, (110, 40, 84), 20, False)  # Back of the theatre
    for index in range(12):  # Red curtain
        x = -215 + 39 * index
        tint = mix(RED, OUTLINE, 0.12 + 0.2 * (index % 2))
        canvas.polygon(
            [(x - 20, -110), (x + 20, -110), (x + 20, base), (x - 20, base)], tint, 0
        )
        canvas.ellipse(x, base, 40, 18, tint, outlined=False)
        canvas.line((x - 8, -90), (x - 8, base - 4), mix(tint, WHITE, 0.14), 6)
    canvas.box(0, base - 10, 462, 9, GOLD, 3, False)
    star = []
    for step in range(10):
        size = 92 if step % 2 == 0 else 46
        angle = math.pi * step / 5
        star.append((size * math.sin(angle), 60 - size * math.cos(angle)))
    canvas.polygon(smooth_curve(star, 4, True), GOLD)
    canvas.polygon(
        [(0.66 * x, 60 + 0.66 * (y - 60)) for x, y in star], (255, 234, 150), 0
    )
    for side in (-1, 1):
        points = [(side * 236, -110), (side * 160, -110), (side * 196, 60)]
        canvas.polygon([*points, (side * 236, 130)], mix(RED, WHITE, 0.06))
        canvas.box(side * 252, 90, 34, 420, CREAM, 8)
        canvas.box(side * 252 - 7, 90, 8, 400, WHITE, 3, False)
        canvas.box(side * 252, 284, 54, 26, GOLD, 6)
        canvas.box(side * 252, -112, 54, 22, GOLD, 6)
    stripes = 12
    for index in range(stripes):
        a, b = (math.pi * ((index + k) / stripes - 0.5) for k in (0, 1))
        tint = RED if index % 2 else CREAM
        tint = mix(tint, (80, 40, 120), 0.02 + 0.26 * index / stripes)
        roof = []
        for angle, levels in ((a, range(9)), (b, range(8, -1, -1))):
            for level in levels:
                ratio = level / 8
                width = 300 * (1 - ratio) ** 1.3 + 6
                y = -124 + 34 * math.cos(angle) * (1 - ratio) - 196 * ratio
                roof.append((width * math.sin(angle), y))
        canvas.polygon(roof, tint, False)
        x = (roof[0][0] + roof[-1][0]) / 2
        y = (roof[0][1] + roof[-1][1]) / 2
        width = abs(roof[-1][0] - roof[0][0])
        canvas.ellipse(x, y, width, 40, tint, outlined=False)
    places = [math.pi * (index / 18 - 0.5) for index in range(19)]
    bulbs = [(304 * math.sin(a), -112 + 34 * math.cos(a)) for a in places]
    bulbs += [(side * 252, 0 + 44 * k) for side in (-1, 1) for k in range(-1, 6)]
    _draw_bulbs(canvas, bulbs, 10)
    canvas.line((0, -316), (0, -372), CREAM, 6)
    canvas.polygon([(0, -372), (54, -356), (0, -338)], GOLD)
    return canvas.get()


def create_ground(width: int, height: int) -> pygame.Surface:
    """Below the horizon: meadows in the evening, with the lights of the town far away"""
    rng = random.Random(4)
    colors = [
        (150, 104, 160),
        (92, 92, 150),
        (54, 88, 122),
        (40, 82, 104),
        (34, 70, 96),
    ]
    image = vertical_gradient(width, height, colors + [colors[-1]] * 2)
    for _ in range(130):
        y = height * 0.13 * rng.random() ** 1.5
        x = rng.uniform(0, width)
        color = rng.choice(((255, 226, 150), (255, 190, 130), (255, 246, 220)))
        size = 1 + 2 * y / height * 5
        image.fill(color, (x, y + 4, size + 1, size))
    return image


def create_spectators(width: int) -> pygame.Surface:
    """The friends in the first row, seen from behind"""
    rng = random.Random(3)
    canvas = create_soft_canvas(width, 190, (44, 34, 84))
    zoom = width / 720
    x = -width / 2 + 30 * zoom
    index = 0
    while x < width / 2:
        size = rng.uniform(84, 108) * zoom
        y = 20 + rng.uniform(-10, 14)
        color = mix((58, 44, 104), (104, 70, 140), rng.random() * 0.5)
        ears = index % 4
        for side in (-1, 1):
            if ears == 0:
                canvas.ellipse(
                    x + side * 0.2 * size, y - 0.62 * size, 0.2 * size, 0.66 * size,
                    color, side * -10, False,
                )  # fmt: skip
            elif ears == 1:
                ear = 0.36 * size
                canvas.ellipse(x + side * ear, y - ear, ear, ear, color, 0, False)
            elif ears == 2:
                points = [(0.1, -0.4), (0.4, -0.78), (0.48, -0.1)]
                points = [(x + side * a * size, y + b * size) for a, b in points]
                canvas.polygon(points, color, False)
            else:
                end = (x + side * 0.24 * size, y - 0.78 * size)
                canvas.line((x + side * 0.1 * size, y), end, color, 6)
                canvas.ellipse(*end, 15, 15, color, outlined=False)
        canvas.ellipse(x, y, size, 0.9 * size, color, outlined=False)
        canvas.ellipse(x, y + size, 1.3 * size, 1.3 * size, color, outlined=False)
        light = [
            *dome(x, y, size, 0.45 * size),
            *reversed(dome(x, y, size, 0.4 * size)),
        ]
        canvas.polygon(light, mix(color, (255, 180, 170), 0.5), False)
        x += size * 0.98
        index += 1
    return canvas.get()

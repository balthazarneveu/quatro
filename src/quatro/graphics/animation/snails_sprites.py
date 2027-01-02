"""Racing snails, their riders and a giant garden, seen by somebody very small."""

import math
import random
from typing import Sequence, Tuple

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

WHITE, DARK = (255, 255, 255), (58, 34, 62)
OUTLINE = (66, 40, 66)
RED, GOLD = (232, 52, 56), (255, 208, 74)
GREEN = (104, 184, 76)
SNAIL_SIZE = (340, 340)
SNAIL_FEET = 0.9  # Height of the ground in the image
CRAWL_FRAMES, SPIN_FRAMES, FLY_FRAMES = 8, 12, 4
CRAWL, FLY, SPIN = range(3)
PLAYER, PUNK, GRANDPA, DANDY, CATERPILLAR, BEETLE = range(6)
# Body, shell, second color of the shell
SKINS = (
    ((255, 214, 150), (34, 172, 196), (255, 255, 255)),
    ((214, 232, 130), (62, 54, 84), (255, 70, 160)),
    ((226, 204, 190), (170, 122, 84), (240, 214, 164)),
    ((206, 190, 240), (126, 62, 150), (255, 206, 96)),
    ((140, 214, 92), (140, 214, 92), (250, 220, 90)),
    ((110, 92, 170), (206, 160, 104), (236, 200, 150)),
)
Color = Sequence[int]


def _round(canvas: Canvas, x, y, width, height, color, angle=0.0, outlined=True):
    """Ellipse with a soft light from the left"""
    canvas.ellipse(x, y, width, height, mix(color, DARK, 0.2), angle, outlined)
    canvas.ellipse(
        x - 0.03 * width, y - 0.05 * height, 0.9 * width, 0.86 * height, color, angle, 0
    )
    light = mix(color, WHITE, 0.3)
    place = x - 0.14 * width, y - 0.2 * height
    canvas.ellipse(*place, 0.5 * width, 0.36 * height, light, angle, False)


def _path(canvas: Canvas, points, color, width: float, outlined=True) -> None:
    """Smooth thick line"""
    points = smooth_curve(points, 6)
    layers = [(color, 0)]
    if outlined:
        layers.insert(0, (canvas.outline, 2 * canvas.border))
    for tint, more in layers:
        for a, b in zip(points, points[1:]):
            canvas.line(a, b, tint, width + more)
        for x, y in points:
            canvas.ellipse(x, y, width + more, width + more, tint, 0, False)


def _eye(canvas: Canvas, x, y, size, look=(0.0, 0.0), lid=0.0, skin=WHITE) -> None:
    canvas.ellipse(x, y, size, size, WHITE)
    px, py = x + 0.2 * size * look[0], y + 0.2 * size * look[1]
    canvas.ellipse(px, py, 0.56 * size, 0.6 * size, DARK, 0, False)
    shine = px - 0.12 * size, py - 0.14 * size
    canvas.ellipse(*shine, 0.2 * size, 0.2 * size, WHITE, 0, False)
    if lid:
        canvas.ellipse(x, y - 0.3 * size, 1.06 * size, lid * size, skin)


def _spiral(canvas: Canvas, x, y, radius, color, width, turns=2.1, start=0.0) -> None:
    points = []
    for index in range(38):
        ratio = index / 37
        angle = start + turns * math.tau * ratio
        size = radius * (1 - 0.94 * ratio)
        points.append((x + size * math.cos(angle), y + size * math.sin(angle)))
    for index, (a, b) in enumerate(zip(points, points[1:])):
        canvas.line(a, b, color, width * (1 - 0.6 * index / 38))


def star(x, y, radius, turn=0.0) -> list:
    points = []
    for index in range(10):
        size = radius * (0.46 if index % 2 else 1)
        angle = math.pi * index / 5 - math.pi / 2 + turn
        points.append((x + size * math.cos(angle), y + size * math.sin(angle)))
    return points


def _shell(canvas: Canvas, kind: int, x, y, size, turn=0.0) -> None:
    """Seen from behind. turn: 0 to 1, spinning like a top"""
    _, color, second = SKINS[kind]
    _round(canvas, x, y, size, 0.94 * size, color)
    radius = 0.45 * size
    if kind == BEETLE:  # A cardboard box: nobody will notice
        canvas.box(x, y, 0.98 * size, 0.84 * size, color, 8)
        canvas.box(x, y, 0.14 * size, 0.84 * size, mix(color, WHITE, 0.4), 0, False)
        _spiral(canvas, x, y + 4, 0.33 * size, (140, 92, 70), 7, 2.0, 0.6)
        for side in (-1, 1):
            canvas.ellipse(x + side * 0.4 * size, y + 0.46 * size, 38, 38, DARK)
            canvas.ellipse(x + side * 0.4 * size, y + 0.46 * size, 16, 16, second)
        return
    for index in range(3 if turn or kind == PLAYER else 0):  # Racing stripes
        angle = math.tau * (turn + index / 3)
        if kind == PLAYER and not turn:
            angle = (-0.95, 0.0, 0.95)[index]
        if math.cos(angle) < -0.05:
            continue
        points = []
        for step in range(9):
            up = -1 + step / 4
            wide = math.sqrt(max(0.0, 1 - up * up))
            points.append((x + 0.93 * radius * math.sin(angle) * wide, y + radius * up))
        width = max(0.07 * size * math.cos(angle), 2)
        _path(canvas, points, second, 2 * width, False)
    if turn:
        return
    if kind == PLAYER:
        canvas.ellipse(x, y + 0.05 * size, 0.5 * size, 0.5 * size, WHITE)
        canvas.polygon(star(x, y + 0.055 * size, 0.2 * size), GOLD)
        return
    _spiral(canvas, x, y + 0.02 * size, 0.38 * size, mix(color, DARK, 0.45), 9)
    _spiral(canvas, x - 2, y + 0.005 * size, 0.38 * size, second, 5)
    if kind == PUNK:
        for index in range(7):
            angle = math.pi * (1.0 + index / 6)
            px, py = x + radius * math.cos(angle), y + 0.95 * radius * math.sin(angle)
            tip = 1.28
            a = px + 9 * math.sin(angle), py - 9 * math.cos(angle)
            b = px - 9 * math.sin(angle), py + 9 * math.cos(angle)
            end = x + tip * radius * math.cos(angle), y + tip * radius * math.sin(angle)
            canvas.polygon([a, end, b], (226, 226, 240))
    elif kind == GRANDPA:
        for dx, dy in ((-34, 30), (30, 36), (38, -24)):  # Patches
            canvas.box(x + dx, y + dy, 24, 22, (112, 150, 176), 4)


def _foot(canvas: Canvas, color, wave: float, width: float) -> None:
    """Flat and wavy"""
    half = 0.5 * width * (1 + 0.07 * wave)
    points = [(-half, 112), (-0.86 * half, 92), (0, 78), (0.86 * half, 92), (half, 112)]
    points += [(0.6 * half, 126), (0.2 * half, 133 + 5 * wave)]
    points += [(-0.2 * half, 133 + 5 * wave), (-0.6 * half, 126)]
    canvas.polygon(smooth_curve(points, 5, True), mix(color, DARK, 0.14))
    canvas.ellipse(-0.1 * half, 98, 1.5 * half, 22, mix(color, WHITE, 0.22), 0, False)
    for index in range(-3, 4):  # Skirt
        x = half * index / 3.6
        place = x, 121 + 2.5 * math.cos(index + 3 * wave)
        canvas.ellipse(*place, 0.2 * half, 9, mix(color, DARK, 0.3), 0, False)


def _stalks(canvas: Canvas, kind, body, sway: float, look, wide=False) -> None:
    """Eyes on both sides of the rider"""
    for side in (-1, 1):
        x, y = side * 92 + 5 * sway, -72 + 7 * side * sway
        if kind in (DANDY, GRANDPA):
            x = side * 58 + 5 * sway
        points = [(side * 36, 0), (side * 64, -22), (x, y + 8)]
        _path(canvas, points, body, 15)
        size = 42 if wide else 36
        lid = 0.62 if kind == GRANDPA else 0.5 if kind == DANDY else 0.0
        _eye(canvas, x, y, size, look, lid, body)
        if kind == PLAYER:  # A helmet on each eye
            dome = [(x - 21, y - 5), (x - 18, y - 19), (x, y - 27), (x + 18, y - 19)]
            canvas.polygon(smooth_curve([*dome, (x + 21, y - 5)], 4), RED)
            canvas.line((x, y - 25), (x, y - 7), WHITE, 7)
        elif kind == PUNK:
            canvas.ellipse(x, y + 24, 13, 13, (226, 226, 240))


def draw_ladybug(canvas: Canvas, x, y, size, wings=0.0, time=0.0, run=0.0) -> None:
    """From behind. wings: 0 = folded, 1 = open. size: 1 = 92 pixels wide"""

    def at(dx, dy):
        return x + dx * size, y + dy * size

    for side in (-1, 1):  # Legs
        step = 7 * math.sin(math.tau * run + side)
        for dx, dy in ((46, 24), (50, 6)):
            points = [at(side * 34, dy - 8), at(side * dx, dy), at(side * 52, dy + 14)]
            points[2] = points[2][0], points[2][1] + step
            _path(canvas, points, DARK, 7 * size, False)
    flow = 7 * math.sin(math.tau * time)
    scarf = [at(8, -28), at(42, -32 + flow), at(70, -24 - flow), at(96, -36 + flow)]
    _path(canvas, scarf, GOLD, 13 * size)
    if wings > 0.3:  # Soft ones, under the red ones
        beat = 20 * math.sin(math.tau * time)
        for side in (-1, 1):
            place = at(side * 72, -18 - beat)
            angle = side * (18 + 1.2 * beat)
            canvas.ellipse(*place, 104 * size, 46 * size, (206, 236, 250), angle)
            canvas.ellipse(*place, 76 * size, 24 * size, WHITE, angle, False)
    _round(canvas, *at(0, 4), 74 * size, 76 * size, (70, 46, 72))
    for side in (-1, 1):
        shift, angle = side * (21 + 34 * wings), side * 48 * wings
        center = at(shift, 4 - 22 * wings)
        half = 47 * size, 80 * size
        _round(canvas, *center, *half, RED, angle)
        turn = math.radians(-angle)
        for dx, dy, dot in ((4, -20, 15), (-4, 4, 17), (4, 24, 13)):
            dx *= side
            px = center[0] + size * (dx * math.cos(turn) + dy * math.sin(turn))
            py = center[1] + size * (dy * math.cos(turn) - dx * math.sin(turn))
            canvas.ellipse(px, py, dot * size, dot * size, DARK, 0, False)
    if wings < 0.2:
        canvas.line(at(0, -34), at(0, 42), DARK, 4 * size)
    for side in (-1, 1):  # Antennas
        tip = at(side * 32, -86 + 0.4 * flow)
        _path(canvas, [at(side * 12, -58), at(side * 18, -78), tip], DARK, 5, False)
        canvas.ellipse(*tip, 13 * size, 13 * size, GOLD)
    _round(canvas, *at(0, -46), 58 * size, 50 * size, (76, 50, 78))
    dome = [at(-31, -42), at(-28, -62), at(0, -76), at(28, -62), at(31, -42)]
    canvas.polygon(smooth_curve(dome, 5), (34, 172, 196))
    stripe = [at(-7, -73), at(7, -73), at(8, -44), at(-8, -44)]
    canvas.polygon(stripe, WHITE, False)
    canvas.line(at(-30, -40), at(30, -40), (250, 246, 236), 7 * size)


def _hat(canvas: Canvas, kind: int, sway: float) -> None:
    """Above the shell: what we see of the head"""
    body = SKINS[kind][0]
    x = 6 * sway
    if kind == PUNK:
        _round(canvas, x, -66, 62, 58, body)
        colors = ((255, 70, 160), (255, 150, 60), (255, 226, 70))
        for index, angle in enumerate((-50, -25, 0, 25, 50)):
            tip = pygame.Vector2(0, -74 - 10 * (index == 2)).rotate(angle + 5 * sway)
            side = pygame.Vector2(13, 0).rotate(angle)
            base = pygame.Vector2(x, -80)
            points = [tuple(base - side), tuple(base + tip), tuple(base + side)]
            canvas.polygon(points, colors[abs(index - 2)])
    elif kind == GRANDPA:
        _round(canvas, x, -70, 66, 58, body)
        for side in (-1, 1):  # Moustache, large enough to be seen from behind
            points = [(x + side * 22, -56), (x + side * 46, -50), (x + side * 60, -66)]
            _path(canvas, points, (250, 246, 240), 12)
        canvas.ellipse(x, -92, 84, 34, (112, 96, 120))
        canvas.ellipse(x, -100, 62, 34, (136, 118, 144))
        canvas.ellipse(x, -116, 12, 10, (112, 96, 120))
    elif kind == DANDY:
        _round(canvas, x, -68, 60, 56, body)
        canvas.ellipse(x, -92, 92, 20, (66, 44, 84))
        canvas.box(x, -124, 56, 60, (66, 44, 84), 5)
        canvas.box(x, -102, 56, 13, GOLD, 0, False)
        canvas.box(x - 16, -128, 7, 36, (120, 92, 140), 3, False)


def create_snail(
    kind: int, phase: float, pose: int = CRAWL, look=(0.0, -0.3)
) -> pygame.Surface:
    """From behind. phase: 0 to 1, look: where the eyes look, each from -1 to 1"""
    body = SKINS[kind][0]
    canvas = create_soft_canvas(*SNAIL_SIZE, body, outline=OUTLINE, border=3)
    if kind == CATERPILLAR:
        _draw_caterpillar(canvas, phase, pose, look)
        return canvas.get()
    wave = math.sin(math.tau * phase)
    if pose == SPIN:
        canvas.offset = (0, 18 + 3 * wave)
        _shell(canvas, kind, 0, 52, 172, max(phase, 0.001))
        if kind == PLAYER:
            draw_ladybug(canvas, 0, -52, 0.96, 0.25, phase, 3 * phase)
        return canvas.get()
    flying = pose == FLY
    lift = 6 * wave if flying else 3 * wave
    if flying:  # The foot hangs
        points = [(-46, 66), (-52, 100), (-18 + 9 * wave, 134), (16 + 9 * wave, 128)]
        points += [(50, 98), (46, 66)]
        canvas.polygon(smooth_curve(points, 5, True), mix(body, DARK, 0.12))
        place = -8 + 4 * wave, 104
        canvas.ellipse(*place, 44, 36, mix(body, WHITE, 0.25), 0, False)
    else:
        _foot(canvas, body, wave, 214)
    if kind != PLAYER:
        _stalks(canvas, kind, body, wave, look, flying)
        _hat(canvas, kind, wave)
        if kind == BEETLE:
            _draw_beetle(canvas, wave)
        _shell(canvas, kind, 0, 28 - lift, 164)
        return canvas.get()
    _stalks(canvas, kind, body, wave, look, flying)
    _shell(canvas, kind, 0, 28 - lift, 164)
    draw_ladybug(canvas, 0, -70 - lift, 0.98, float(flying), phase)
    return canvas.get()


def _draw_beetle(canvas: Canvas, wave: float) -> None:
    """With false eyes on springs, and a rocket under the cardboard"""
    _round(canvas, 0, -64, 92, 66, (96, 66, 150))
    horn = [(0, -92), (4, -122), (22 + 3 * wave, -138)]
    _path(canvas, horn, (70, 46, 110), 13)
    canvas.line((-34, -66), (34, -66), (250, 90, 70), 9)  # Band of a bandit


def _draw_caterpillar(canvas: Canvas, phase: float, pose: int, look) -> None:
    """A team: each ring has its own hat"""
    hats = ((250, 110, 90), (70, 170, 220), (255, 196, 70), (190, 110, 210))
    body = SKINS[CATERPILLAR][0]
    for index in range(4):
        ratio = index / 3
        wave = math.sin(math.tau * (phase - 0.2 * index))
        x = 30 * (1 - ratio) * math.sin(math.tau * phase + 1.3 * index)
        y = -76 + 142 * ratio**0.9 - 9 * max(0.0, wave)
        size = 86 + 56 * ratio
        if index == 0:
            for side in (-1, 1):
                points = [(x + side * 20, y - 30), (x + side * 38, y - 66)]
                _path(canvas, points, DARK, 7, False)
                _eye(canvas, x + side * 42, y - 70, 30, look)
        for side in (-1, 1):  # Boots
            step = 8 * math.sin(math.tau * phase + 1.6 * index + side)
            place = x + side * 0.44 * size, y + 0.42 * size + step
            canvas.ellipse(*place, 0.3 * size, 0.24 * size, hats[(index + 1) % 4])
        color = body if index % 2 else mix(body, (250, 236, 110), 0.5)
        _round(canvas, x, y, size, 0.9 * size, color)
        top = y - 0.4 * size
        dome = [(x - 0.3 * size, top + 8), (x - 0.24 * size, top - 0.14 * size)]
        dome += [(x, top - 0.26 * size), (x + 0.24 * size, top - 0.14 * size)]
        dome.append((x + 0.3 * size, top + 8))
        canvas.polygon(smooth_curve(dome, 4), hats[index])
        canvas.line(dome[0], dome[-1], WHITE, 7)
        canvas.ellipse(x, top - 0.28 * size, 17, 17, WHITE)


# ------------------------------ the podium ------------------------------
def create_portrait(kind: int, joy: float) -> pygame.Surface:
    """From the front, happy. joy: 0 or 1. Anchor: the middle of its base"""
    body = SKINS[kind][0]
    canvas = create_soft_canvas(300, 400, body, outline=OUTLINE, border=3)
    canvas.offset = (0, 50)
    up = 8 * joy
    if kind == BEETLE:
        body = (122, 92, 186)
    if kind == CATERPILLAR:
        for index in (3, 2, 1):
            size = 90 + 5 * index
            x = 40 * math.sin(2.2 * index + joy)
            _round(canvas, x, 128 - 38 * (3 - index), size, 0.84 * size, body)
    else:
        _shell(canvas, kind, 24, 52, 176)
    if kind not in (CATERPILLAR, BEETLE):
        points = [(-90, 138), (-54, 104), (-44, 10), (-34, -36), (0, -52 - up)]
        points += [(34, -36), (44, 10), (54, 104), (90, 138), (0, 148)]
        canvas.polygon(smooth_curve(points, 5, True), body)
        for index in range(5):  # Belly
            width = 62 + 9 * index
            place = 0, 24 + 23 * index
            canvas.ellipse(*place, width, 13, mix(body, WHITE, 0.35), 0, False)
    else:
        _round(canvas, 0, -10 - up, 122, 108, body)
        if kind == BEETLE:
            _round(canvas, 0, 92, 130, 100, (96, 66, 150))
    y = -18 - up
    if kind == PLAYER:
        colors = (255, 150, 140)
    else:
        colors = mix(body, (255, 110, 110), 0.5)
    for side in (-1, 1):
        x = side * (54 if kind != BEETLE else 26)
        if kind != BEETLE:
            start = side * 22, y - 18
            _path(canvas, [start, (side * 40, y - 54), (x, y - 88)], body, 17)
            place = x, y - 92
        else:
            place = x, y - 8
        lid = 0.5 if kind in (GRANDPA, DANDY) else 0.0
        _eye(canvas, *place, 48, (-0.2 * side, 0.3), lid, body)
        if kind == PLAYER:
            px, py = place
            dome = [(px - 27, py - 6), (px - 23, py - 24), (px, py - 34)]
            dome += [(px + 23, py - 24), (px + 27, py - 6)]
            canvas.polygon(smooth_curve(dome, 4), RED)
            canvas.line((px, py - 32), (px, py - 8), WHITE, 9)
        canvas.ellipse(side * 32, y + 16, 22, 14, colors, 0, False)
    mouth = [(-22, y + 8), (22, y + 8), (15, y + 26 + up), (-15, y + 26 + up)]
    canvas.polygon(smooth_curve(mouth, 4, True), (136, 40, 66))
    canvas.ellipse(0, y + 24 + 0.7 * up, 20, 9, (246, 120, 130), 0, False)
    if kind == PUNK:
        for index, angle in enumerate((-44, -22, 0, 22, 44)):
            tip = pygame.Vector2(0, -62).rotate(angle) + (0, y - 26)
            side = pygame.Vector2(11, 0).rotate(angle) + (0, y - 26)
            other = pygame.Vector2(-11, 0).rotate(angle) + (0, y - 26)
            tint = (255, 70, 160) if index % 2 else (255, 190, 60)
            canvas.polygon([tuple(side), tuple(tip), tuple(other)], tint)
    elif kind == GRANDPA:
        for side in (-1, 1):
            points = [(side * 4, y + 2), (side * 30, y + 6), (side * 54, y - 14)]
            _path(canvas, points, (250, 246, 240), 15)
    elif kind == DANDY:
        canvas.ellipse(0, y - 30, 84, 18, (66, 44, 84))
        canvas.box(0, y - 62, 52, 58, (66, 44, 84), 5)
        canvas.box(0, y - 42, 52, 12, GOLD, 0, False)
        for side in (-1, 1):
            points = [(0, y + 46), (side * 28, y + 32), (side * 28, y + 62)]
            canvas.polygon(points, (250, 90, 120))
    elif kind == CATERPILLAR:
        dome = [(-44, y - 22), (-34, y - 52), (0, y - 66), (34, y - 52), (44, y - 22)]
        canvas.polygon(smooth_curve(dome, 4), (250, 110, 90))
        canvas.line(dome[0], dome[-1], WHITE, 11)
    elif kind == BEETLE:
        horn = [(0, y - 44), (-4, y - 80), (18, y - 104)]
        _path(canvas, horn, (70, 46, 110), 15)
    return canvas.get()


def create_ladybug_front(joy: float) -> pygame.Surface:
    """The winner, arms up. Anchor: the middle of its base"""
    canvas = create_soft_canvas(220, 250, RED, outline=OUTLINE, border=3)
    canvas.offset = (0, 24)
    for side in (-1, 1):
        points = [(side * 34, 18), (side * 66, -12), (side * (70 + 6 * joy), -62)]
        _path(canvas, points, DARK, 12, False)
        canvas.ellipse(*points[-1], 24, 24, WHITE)
        canvas.ellipse(side * 24, 92, 40, 20, DARK)
        _round(canvas, side * 30, 34, 62, 104, RED, side * -12)
        canvas.ellipse(side * 48, 20, 14, 18, DARK, 0, False)
        canvas.ellipse(side * 46, 58, 14, 16, DARK, 0, False)
    _round(canvas, 0, 42, 66, 90, (110, 76, 104))
    scarf = [(-28, 4), (0, 16), (28, 4), (56, 20)]
    _path(canvas, scarf, GOLD, 15)
    for side in (-1, 1):
        points = [(side * 16, -70), (side * 26, -94), (side * 42, -102 - 5 * joy)]
        _path(canvas, points, DARK, 6, False)
        canvas.ellipse(*points[-1], 15, 15, GOLD)
    _round(canvas, 0, -40, 88, 76, (92, 62, 92))
    dome = [(-46, -44), (-40, -72), (0, -90), (40, -72), (46, -44)]
    canvas.polygon(smooth_curve(dome, 5), (34, 172, 196))
    canvas.polygon([(-9, -88), (9, -88), (11, -47), (-11, -47)], WHITE, False)
    for side in (-1, 1):
        _eye(canvas, side * 19, -34, 33, (0, -0.2))
        canvas.ellipse(side * 32, -12, 16, 10, (255, 130, 130), 0, False)
    mouth = [(-14, -16), (14, -16), (8, 0 + 4 * joy), (-8, 4 * joy)]
    canvas.polygon(smooth_curve(mouth, 4, True), (250, 110, 120))
    return canvas.get()


def create_trophy() -> pygame.Surface:
    """A cup full of salad. Anchor: the middle of its base"""
    canvas = create_soft_canvas(250, 290, GOLD, outline=OUTLINE, border=3)
    rng = random.Random(2)
    for row, count in enumerate((5, 6, 5)):  # Curly leaves
        for index in range(count):
            angle = math.radians(-160 + 140 * index / (count - 1))
            way = pygame.Vector2(104 - 26 * row, 0).rotate_rad(angle)
            way.y *= 0.72
            green = mix((70, 164, 66), (214, 244, 130), 0.3 * row + 0.3 * rng.random())
            leaf = []
            for step in range(13):
                turn = math.tau * step / 13
                size = 36 + 6 * (step % 2)
                place = size * math.cos(turn), size * math.sin(turn) - 44
                leaf.append((0.85 * way.x + place[0], 0.9 * way.y + place[1] + 12))
            canvas.polygon(smooth_curve(leaf, 3, True), green)
            rib = 0.85 * way.x, 0.9 * way.y - 52
            canvas.line((0.6 * way.x, -40), rib, mix(green, WHITE, 0.5), 5)
    for side in (-1, 1):
        points = [(side * 66, -28), (side * 104, -24), (side * 92, 16), (side * 46, 36)]
        _path(canvas, points, GOLD, 13)
    bowl = [(-82, -44), (82, -44), (66, 20), (26, 54), (-26, 54), (-66, 20)]
    canvas.polygon(bowl, GOLD)
    canvas.polygon([(-70, -38), (-44, -38), (-36, 20), (-52, 12)], WHITE, False)
    canvas.polygon(star(6, 0, 27), WHITE)
    canvas.box(0, 78, 26, 52, (236, 176, 50), 4)
    canvas.box(0, 116, 110, 30, (160, 96, 74), 7)
    return canvas.get()


# ------------------------------ the garden ------------------------------
def create_grass(size: Tuple[int, int], green: Color, seed: int, count=9):
    """Huge blades. Anchor: the middle of the base"""
    width, height = size
    rng = random.Random(seed)
    canvas = create_soft_canvas(width, height, green)
    for index in range(count):
        ratio = (index + 0.5) / count
        x = (ratio - 0.5) * width * 0.7 + rng.uniform(-8, 8)
        tall = (
            height * rng.uniform(0.55, 0.97) * (0.7 + 0.3 * math.sin(math.pi * ratio))
        )
        bend = (ratio - 0.5) * width * 0.5 + rng.uniform(-0.1, 0.1) * width
        half = width * rng.uniform(0.032, 0.052)
        side = 2 * ratio - 1
        base = height / 2 - 34 * side * side - rng.uniform(0, 10)
        color = mix(green, (226, 246, 130), rng.uniform(0.0, 0.34))
        color = mix(color, (20, 70, 70), rng.uniform(0.0, 0.2))
        left, right = [], []
        for step in range(9):
            t = step / 8
            thick = half * (1 - t) ** 0.7 * (1 + 0.5 * math.sin(math.pi * t))
            px, py = x + bend * t * t, base - tall * t
            left.append((px - thick, py))
            right.append((px + thick, py))
        canvas.polygon(left + right[::-1], color, False)
        middle = [((a[0] + b[0]) / 2, a[1]) for a, b in zip(left, right)]
        half_blade = left + middle[::-1]
        canvas.polygon(half_blade, mix(color, WHITE, 0.16), False)
        if rng.random() < 0.3:  # Dew
            px, py = middle[5]
            canvas.ellipse(px, py, 0.05 * width, 0.055 * width, (222, 246, 252), 0, 0)
            canvas.ellipse(px - 2, py - 3, 0.018 * width, 0.02 * width, WHITE, 0, 0)
    return canvas.get()


def create_daisy(seed: int, petals=WHITE, height=420) -> pygame.Surface:
    """Seen from below. Anchor: the middle of the base"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(250, height, (120, 176, 90), outline=OUTLINE, border=2)
    top, bottom = -height / 2 + 84, height / 2
    bend = rng.uniform(-30, 30)
    stem = [(0, bottom), (bend, 0.3 * height), (0.4 * bend, 0), (0, top)]
    _path(canvas, stem, (108, 176, 84), 15)
    for side in (-1, 1):
        leaf = [(bend, 0.32 * height), (bend + side * 50, 0.18 * height)]
        leaf += [(bend + side * 88, 0.2 * height), (bend + side * 54, 0.3 * height)]
        canvas.polygon(smooth_curve(leaf, 4, True), (96, 168, 82))
    for layer, count in ((1.0, 15), (0.82, 13)):
        for index in range(count):
            angle = math.tau * (index + 0.5 * (layer < 1)) / count
            x = 62 * layer * math.cos(angle)
            y = top + 42 * layer * math.sin(angle)
            color = mix(petals, (190, 170, 220), 0.0 if layer < 1 else 0.24)
            turn = -math.degrees(math.atan2(0.68 * math.sin(angle), math.cos(angle)))
            canvas.ellipse(x, y, 76 * layer, 25, color, turn, layer == 1)
    _round(canvas, 0, top, 62, 44, (255, 200, 60))
    return canvas.get()


def create_mushroom(cap: Color, lit=False, seed=0) -> pygame.Surface:
    canvas = create_soft_canvas(260, 260, cap, outline=OUTLINE, border=3)
    stem = [(-30, 124), (-24, 40), (-34, -6), (34, -6), (24, 40), (32, 124)]
    canvas.polygon(stem, (250, 236, 214))
    canvas.polygon(
        [(4, 124), (4, -6), (34, -6), (24, 40), (32, 124)], (228, 204, 190), 0
    )
    under = (255, 246, 190) if lit else (240, 214, 196)
    canvas.ellipse(0, 2, 196, 50, under)
    for index in range(-4, 5):
        canvas.line((6 * index, 4), (21 * index, 14), mix(under, DARK, 0.25), 3)
    points = [(-122, 2), (-110, -52), (-62, -98), (0, -114), (62, -98), (110, -52)]
    points += [(122, 2), (60, -12), (0, -16), (-60, -12)]
    canvas.polygon(smooth_curve(points, 5, True), cap)
    light = [(-100, -30), (-60, -84), (-6, -104), (-20, -78), (-66, -50)]
    canvas.polygon(smooth_curve(light, 5, True), mix(cap, WHITE, 0.3), False)
    for x, y, size in ((-62, -52, 32), (0, -78, 36), (56, -54, 30), (20, -38, 20)):
        color = (255, 250, 220) if lit else (255, 244, 232)
        canvas.ellipse(x, y, size, 0.76 * size, color, 0, False)
    canvas.ellipse(-94, -18, 18, 13, (255, 250, 236), 0, False)
    return canvas.get()


def create_strawberry(seed: int) -> pygame.Surface:
    """A plant with its giant fruits. Anchor: the middle of the base"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(400, 400, (80, 160, 76), outline=OUTLINE, border=3)
    canvas.offset = (0, 30)
    for x in (-90, 0, 90):
        points = [(0.3 * x, 170), (0.5 * x, 60), (x, -80)]
        _path(canvas, points, (104, 164, 80), 13)
    places = ((-136, 96, -50), (136, 100, 50), (-96, -90, -20), (90, -96, 24))
    for x, y, turn in (*places, (0, -124, 0), (-20, -50, -8)):
        for side in (-46, 0, 46):  # Leaves by three
            angle = math.radians(side + turn - 90)
            px, py = x + 46 * math.cos(angle), y + 36 * math.sin(angle)
            green = mix((70, 156, 78), (170, 214, 90), rng.uniform(0, 0.5))
            _round(canvas, px, py, 86, 62, green, -side - turn + 90)
            end = x + 82 * math.cos(angle), y + 66 * math.sin(angle)
            canvas.line((x, y), end, mix(green, WHITE, 0.35), 3)
    for x, y, size in ((-86, 74, 1.0), (72, 86, 0.9), (4, 34, 0.74)):
        _path(canvas, [(x, y - 60 * size), (0.6 * x, -40)], (130, 176, 84), 7)
        points = [(-46, -34), (0, -50), (46, -34), (48, 2), (20, 50), (0, 62)]
        points += [(-20, 50), (-48, 2)]
        shape = [(x + a * size, y + b * size) for a, b in points]
        canvas.polygon(smooth_curve(shape, 5, True), (228, 44, 58))
        light = [(x + a * size, y + b * size) for a, b in ((-34, -24), (-6, -36))]
        light += [(x - 12 * size, y), (x - 30 * size, y + 16 * size)]
        canvas.polygon(smooth_curve(light, 5, True), (250, 104, 98), False)
        for a, b in ((-24, -8), (4, -16), (28, -4), (-10, 14), (18, 18), (2, 38)):
            seed_at = x + a * size, y + b * size
            canvas.ellipse(*seed_at, 6 * size, 9 * size, (255, 226, 120), 0, False)
        crown = []
        for index in range(11):
            radius = (30 if index % 2 else 12) * size
            angle = math.pi * (1 - index / 10)
            crown.append(
                (x + 1.3 * radius * math.cos(angle), y - 42 * size + radius / 2)
            )
        canvas.polygon([(x, y - 58 * size), *crown], (96, 180, 80))
    return canvas.get()


def create_gnome() -> pygame.Surface:
    canvas = create_soft_canvas(300, 520, (60, 110, 190), outline=OUTLINE, border=3)
    for side in (-1, 1):
        canvas.ellipse(side * 50, 236, 92, 42, (92, 60, 66))
    body = [(-92, 226), (-84, 90), (-50, 30), (50, 30), (84, 90), (92, 226)]
    canvas.polygon(body, (58, 120, 196))
    canvas.box(0, 158, 176, 26, (92, 60, 66), 3)
    canvas.box(0, 158, 40, 34, GOLD, 5)
    for side in (-1, 1):
        points = [(side * 72, 66), (side * 104, 112), (side * 66, 138)]
        _path(canvas, points, (76, 142, 214), 36)
        _round(canvas, side * 58, 138, 44, 40, (255, 212, 184))
    beard = [
        (-74, -16),
        (-62, 62),
        (-22, 112),
        (0, 132),
        (22, 112),
        (62, 62),
        (74, -16),
    ]
    canvas.polygon(smooth_curve(beard, 4, True), (250, 248, 246))
    for x in (-34, -10, 14, 38):
        canvas.line((x, 30), (0.5 * x, 92), (214, 210, 226), 4)
    _round(canvas, 0, -26, 118, 82, (255, 212, 184))
    for side in (-1, 1):
        _eye(canvas, side * 25, -32, 27, (0.3, 0.9), 0.4, (255, 212, 184))
        canvas.ellipse(side * 40, -6, 26, 16, (255, 158, 140), 0, False)
        points = [(0, 10), (side * 26, 20), (side * 48, 6)]
        _path(canvas, points, WHITE, 15)
    _round(canvas, 0, -8, 34, 29, (250, 170, 150))
    hat = [(-82, -52), (-46, -138), (-6, -236), (30, -246), (34, -190), (82, -52)]
    hat.append((0, -66))
    canvas.polygon(smooth_curve(hat, 5, True), (226, 54, 56))
    light = [(-58, -72), (-34, -130), (-4, -200), (-6, -120), (-22, -76)]
    canvas.polygon(smooth_curve(light, 4, True), (248, 110, 100), False)
    return canvas.get()


def create_watering_can() -> pygame.Surface:
    """The rose is at the top on the left"""
    canvas = create_soft_canvas(520, 420, (70, 170, 170), outline=OUTLINE, border=4)
    teal = (66, 176, 178)
    handle = [(100, -60), (130, -176), (220, -150), (226, 20), (200, 90)]
    _path(canvas, handle, mix(teal, DARK, 0.1), 22)
    spout = [(10, 130), (-30, 70), (-178, -128), (-152, -148), (0, 10), (20, 10)]
    canvas.polygon(spout, mix(teal, DARK, 0.08))
    canvas.polygon([(-206, -116), (-142, -178), (-122, -146), (-180, -98)], GOLD)
    for x, y in ((-188, -122), (-172, -138), (-156, -154)):
        canvas.ellipse(x, y, 9, 9, DARK, 0, False)
    canvas.box(100, 70, 216, 250, teal, 22)
    canvas.box(34, 74, 34, 196, mix(teal, WHITE, 0.45), 14, False)
    canvas.box(100, -44, 232, 26, mix(teal, WHITE, 0.2), 10)
    canvas.box(100, 160, 222, 18, mix(teal, DARK, 0.18), 6, False)
    _round(canvas, 128, 60, 70, 66, (255, 226, 120))
    for index in range(7):
        angle = math.tau * index / 7
        place = 128 + 48 * math.cos(angle), 60 + 46 * math.sin(angle)
        canvas.ellipse(*place, 36, 36, WHITE)
    canvas.ellipse(128, 60, 44, 42, GOLD)
    return canvas.get()


def create_boot() -> pygame.Surface:
    canvas = create_soft_canvas(360, 470, (226, 70, 60), outline=OUTLINE, border=4)
    red = (228, 74, 62)
    points = [(-96, -222), (64, -222), (66, 60), (150, 110), (168, 176), (160, 206)]
    points += [(-98, 206)]
    canvas.polygon(points, red)
    canvas.polygon(
        [(-82, -196), (-44, -196), (-46, 150), (-80, 170)], (250, 132, 110), 0
    )
    canvas.ellipse(-16, -222, 160, 36, (120, 34, 50))
    canvas.box(-16, -186, 168, 20, WHITE, 6)
    canvas.box(32, 214, 272, 24, (250, 236, 210), 9)
    for x in (-70, -20, 30, 80, 130):
        canvas.box(x, 226, 24, 14, (206, 180, 160), 3, False)
    return canvas.get()


def create_crowd(phase: int, seed: int) -> pygame.Surface:
    """Ants on a twig, waving leaves and petals"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(440, 230, (150, 84, 80), outline=OUTLINE, border=2)
    colors = ((110, 200, 90), (255, 210, 80), (255, 130, 150), (120, 200, 240))
    for row in (0, 1):
        for index in range(5 - row):
            x = -168 + 84 * index + 42 * row + rng.uniform(-6, 6)
            y = 44 - 58 * (1 - row) - 10 * ((index + row + phase) % 2)
            ant = mix((172, 84, 70), (110, 62, 84), rng.random())
            lean = 12 if (index + phase) % 2 else -12
            for side in (-1, 1):
                hand = x + side * 30 + lean, y - 44
                _path(canvas, [(x, y + 8), (x + side * 24, y - 8), hand], ant, 5, False)
                if side == (-1) ** index:
                    color = colors[(index + row) % 4]
                    _round(canvas, hand[0], hand[1] - 14, 26, 42, color, -lean)
                tip = x + side * 16, y - 50
                _path(canvas, [(x + side * 5, y - 24), tip], ant, 3, False)
            _round(canvas, x, y + 36, 38, 46, ant)
            _round(canvas, x, y - 12, 42, 36, ant)
            for side in (-1, 1):
                _eye(canvas, x + side * 9, y - 15, 15)
            canvas.ellipse(x, y - 1, 13, 9, (90, 30, 50), 0, False)
        canvas.box(0, 52 + 46 * row, 424, 20, (150, 104, 82), 9)
    for x in (-180, 180):
        canvas.box(x, 92, 18, 46, (126, 84, 74), 5)
    return canvas.get()


def create_frog(talking: bool) -> pygame.Surface:
    """The commentator, with its microphone"""
    canvas = create_soft_canvas(300, 300, GREEN, outline=OUTLINE, border=3)
    for side in (-1, 1):
        canvas.ellipse(side * 92, 96, 92, 74, mix(GREEN, DARK, 0.1), side * 30)
        canvas.ellipse(side * 92, 130, 84, 24, GREEN)
    _round(canvas, 0, 70, 176, 140, GREEN)
    canvas.ellipse(0, 86, 116, 98, (236, 246, 170), 0, False)
    _round(canvas, 0, -38, 202, 134, GREEN)
    for side in (-1, 1):
        _round(canvas, side * 56, -98, 70, 66, GREEN)
        _eye(canvas, side * 56, -98, 48, (0, 0.5))
        canvas.ellipse(side * 76, -20, 30, 20, (255, 160, 140), 0, False)
        canvas.box(side * 108, -64, 30, 54, (70, 60, 90), 10)  # Headset
    _path(canvas, [(-108, -86), (-60, -138), (60, -138), (108, -86)], (70, 60, 90), 9)
    if talking:
        canvas.ellipse(0, -14, 96, 62, (130, 36, 62))
        canvas.ellipse(0, 4, 56, 26, (246, 120, 130), 0, False)
    else:
        _path(canvas, [(-54, -20), (0, -4), (54, -20)], (70, 60, 60), 7, False)
    _path(canvas, [(70, 90), (46, 50)], GREEN, 24)
    canvas.line((48, 84), (34, 36), (70, 60, 90), 12)
    _round(canvas, 32, 26, 34, 36, (230, 230, 240))
    canvas.polygon([(-26, 42), (0, 52), (-26, 64)], RED)
    canvas.polygon([(26, 42), (0, 52), (26, 64)], RED)
    return canvas.get()


def create_arch(finish: bool) -> pygame.Surface:
    """Two flowers hold a banner made of a leaf"""
    width, height = 1050, 560
    canvas = create_soft_canvas(width, height, (96, 170, 80), outline=OUTLINE, border=4)
    for side in (-1, 1):
        x = side * 385
        stem = [(x, 280), (x + side * 18, 120), (x - side * 6, -40), (x, -150)]
        _path(canvas, stem, (104, 176, 84), 30)
        leaf = [(x, 160), (x + side * 40, 90), (x + side * 56, 30), (x + side * 8, 90)]
        canvas.polygon(smooth_curve(leaf, 4, True), (120, 194, 92))
    top = [(x, -150 + 46 * (1 - (x / 385) ** 2)) for x in range(-385, 386, 55)]
    low = [(x, y + 128 + 8 * math.sin(x / 50)) for x, y in top]
    canvas.polygon(top + low[::-1], (150, 214, 98))
    if finish:
        for index, (a, b) in enumerate(zip(top[:-1], top[1:])):
            c, d = low[index], low[index + 1]
            for row in range(3):
                part = [(a, c, row / 3), (b, d, row / 3), (b, d, (row + 1) / 3)]
                part.append((a, c, (row + 1) / 3))
                points = [
                    (p[0] + (q[0] - p[0]) * r, p[1] + (q[1] - p[1]) * r)
                    for p, q, r in part
                ]
                color = WHITE if (index + row) % 2 else (60, 46, 76)
                canvas.polygon(points, color, False)
    else:
        for a, b in zip(top[1:-1], low[1:-1]):
            canvas.line((a[0], a[1] + 8), (b[0], b[1] - 8), (182, 232, 126), 5)
        canvas.ellipse(0, -44, 210, 190, (108, 184, 84))
        draw = pygame.Vector2(0, -44)
        _round(canvas, draw.x - 4, draw.y + 8, 110, 104, SKINS[PLAYER][1])
        _spiral(canvas, draw.x - 4, draw.y + 10, 42, WHITE, 9)
    for side in (-1, 1):
        for layer in (1.0, 0.78):
            for index in range(13):
                angle = math.tau * (index + layer) / 13
                place = (
                    side * 385 + 66 * layer * math.cos(angle),
                    -176 + 60 * layer * math.sin(angle),
                )
                turn = -math.degrees(angle)
                color = (255, 150, 176) if layer == 1 else (255, 206, 214)
                canvas.ellipse(*place, 82 * layer, 32, color, turn, layer == 1)
        _round(canvas, side * 385, -176, 66, 62, (255, 204, 70))
    return canvas.get()


def create_berry(lit: bool) -> pygame.Surface:
    """Light of the start"""
    canvas = create_soft_canvas(130, 130, RED, outline=OUTLINE, border=3)
    color = (255, 96, 76) if lit else (110, 74, 92)
    _round(canvas, 0, 8, 96, 92, color)
    for index in range(5):
        angle = math.radians(-90 + 46 * (index - 2))
        tip = 42 * math.cos(angle), -28 + 26 * math.sin(angle)
        canvas.line((0, -32), tip, (96, 170, 80), 9)
    if lit:
        canvas.ellipse(-16, -8, 24, 18, WHITE, 0, False)
    return canvas.get()


def create_drop(high: bool) -> pygame.Surface:
    """Dew, or nectar in the air"""
    color = (255, 206, 70) if high else (96, 204, 240)
    canvas = create_soft_canvas(
        150, 170, color, outline=mix(color, DARK, 0.5), border=3
    )
    points = [(0, -76), (26, -28), (52, 18), (46, 56), (0, 78), (-46, 56), (-52, 18)]
    points.append((-26, -28))
    canvas.polygon(smooth_curve(points, 6, True), color)
    low = [(-34, 46), (0, 62), (36, 44), (42, 16), (20, 36), (-10, 42)]
    canvas.polygon(smooth_curve(low, 5, True), mix(color, WHITE, 0.55), False)
    canvas.ellipse(-20, 4, 20, 36, WHITE, 24, False)
    canvas.ellipse(-22, 34, 11, 12, WHITE, 0, False)
    return canvas.get()


def create_stone(kind: int) -> pygame.Surface:
    """Pebble, acorn or walnut"""
    canvas = create_soft_canvas(220, 170, (150, 140, 160), outline=OUTLINE, border=3)
    if kind == 0:
        points = [(-92, 70), (-80, -8), (-30, -62), (40, -56), (86, 0), (94, 70)]
        canvas.polygon(smooth_curve(points, 4), (150, 146, 172))
        light = [(-64, 0), (-26, -46), (24, -44), (0, -12), (-40, 14)]
        canvas.polygon(smooth_curve(light, 4, True), (200, 196, 216), False)
        canvas.ellipse(34, 30, 40, 16, (122, 118, 150), 0, False)
    elif kind == 1:
        _round(canvas, 14, 20, 156, 108, (206, 142, 74), 10)
        cap = [(-96, 46), (-90, -28), (-46, -50), (-26, 4), (-36, 62)]
        canvas.polygon(smooth_curve(cap, 4, True), (136, 92, 76))
        canvas.line((-88, -6), (-104, -20), (110, 74, 66), 11)
    else:
        _round(canvas, 0, 8, 166, 138, (196, 148, 100))
        _path(canvas, [(0, -58), (-8, 0), (0, 72)], (150, 104, 76), 7, False)
        for side in (-1, 1):
            points = [(side * 24, -42), (side * 50, -10), (side * 34, 42)]
            _path(canvas, points, (160, 114, 82), 6, False)
    return canvas.get()


def create_lotus() -> pygame.Surface:
    canvas = create_soft_canvas(300, 210, (255, 170, 200), outline=OUTLINE, border=2)
    canvas.ellipse(0, 78, 260, 46, (80, 164, 108))
    for layer, count, color in (
        (1.0, 7, (240, 128, 176)),
        (0.8, 6, (255, 176, 206)),
        (0.58, 5, (255, 222, 232)),
    ):
        for index in range(count):
            angle = -90 + (index - (count - 1) / 2) * 150 / (count - 1)
            way = pygame.Vector2(122 * layer, 0).rotate(angle)
            side = pygame.Vector2(26 * layer, 0).rotate(angle + 90)
            base = pygame.Vector2(0, 66)
            points = [
                base,
                base + 0.6 * way + side,
                base + way,
                base + 0.6 * way - side,
            ]
            points = [tuple(point) for point in points]
            canvas.polygon(smooth_curve(points, 4, True), color)
    canvas.ellipse(0, 40, 50, 26, GOLD)
    return canvas.get()


def create_reeds(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    canvas = create_soft_canvas(230, 480, (90, 160, 96))
    for index in range(7):
        x = -74 + 25 * index
        tall = rng.uniform(300, 460)
        bend = rng.uniform(-36, 36)
        color = mix((74, 150, 92), (170, 206, 110), rng.uniform(0, 0.5))
        points = [(x - 9, 240), (x + bend, 240 - tall), (x + 9, 240)]
        canvas.polygon(points, color, False)
        if index in (2, 4):
            canvas.line((x, 240), (x + 0.2 * bend, -130), (126, 160, 84), 6)
            _round(canvas, x + 0.2 * bend, -150, 26, 92, (150, 92, 68), 0, False)
    return canvas.get()


def create_lamp(seed: int) -> pygame.Surface:
    """A glow-worm hanging under a bellflower"""
    canvas = create_soft_canvas(
        230, 420, (120, 110, 190), outline=(44, 34, 84), border=3
    )
    stem = [(56, 210), (70, 40), (40, -140), (-30, -150), (-40, -96)]
    _path(canvas, stem, (76, 130, 130), 11)
    glow = pygame.Surface((400, 400), pygame.SRCALPHA)
    for radius in range(200, 0, -8):
        alpha = int(150 * (1 - radius / 200) ** 2)
        pygame.draw.circle(glow, (255, 240, 150, alpha), (200, 200), radius)
    x, y = canvas._point(-40, -36)
    canvas.image.blit(glow, (x - 200, y - 200))
    bell = [(-62, -92), (-18, -92), (4, -44), (-4, -28), (-22, -40), (-40, -26)]
    bell += [(-58, -40), (-78, -28), (-84, -44)]
    tint = ((190, 130, 230), (110, 150, 240), (240, 130, 190))[seed % 3]
    canvas.polygon(bell, tint)
    canvas.polygon([(-60, -88), (-48, -88), (-62, -42), (-76, -42)], WHITE, False)
    _round(canvas, -40, -14, 30, 34, (255, 246, 150))
    return canvas.get()


def create_cat(eyes: float, size: int) -> pygame.Surface:
    """A giant who watches behind the hedge. eyes: 0 (asleep) to 1. Anchor: bottom"""
    canvas = create_soft_canvas(
        520, 400, (240, 160, 96), outline=(150, 92, 84), border=4
    )
    fur, cream = (240, 164, 100), (255, 236, 212)
    for side in (-1, 1):
        ear = [(side * 84, -96), (side * 168, -190), (side * 206, -20)]
        canvas.polygon(ear, fur)
        inner = [(side * 116, -100), (side * 162, -158), (side * 184, -50)]
        canvas.polygon(inner, (255, 176, 170), False)
    _round(canvas, 0, 50, 440, 320, fur)
    for x in (-44, 0, 44):
        canvas.polygon(
            [(x - 13, -108), (x + 13, -108), (x, -36)], (206, 118, 72), False
        )
    for side in (-1, 1):
        for y in (40, 84):
            points = [(side * 214, y), (side * 156, y + 8), (side * 212, y + 24)]
            canvas.polygon(points, (206, 118, 72), False)
        x = side * 92
        if eyes > 0.5:
            canvas.ellipse(x, 14, 104, 96, (190, 226, 110))
            canvas.ellipse(x + 4, 22, 52, 76, DARK, 0, False)
            canvas.ellipse(x - 10, -2, 24, 24, WHITE, 0, False)
        else:
            points = [(x - 46, 12), (x, 34), (x + 46, 12)]
            _path(canvas, points, (110, 60, 66), 9, False)
    canvas.ellipse(0, 118, 200, 122, cream, 0, False)
    canvas.polygon([(-24, 72), (24, 72), (0, 98)], (250, 130, 140))
    for side in (-1, 1):
        points = [(0, 100), (side * 24, 124), (side * 52, 112)]
        _path(canvas, points, (150, 92, 84), 6, False)
        for y in (92, 116):
            canvas.line((side * 86, y), (side * 236, y - 18), WHITE, 4)
    image = canvas.get()
    return pygame.transform.smoothscale_by(image, size / image.get_width())


def _blur(image: pygame.Surface, radius: int) -> pygame.Surface:
    """Fast, and wraps on the sides"""
    width, height = image.get_size()
    small = pygame.transform.smoothscale_by(image, 1 / 3)
    wide = pygame.Surface((small.get_width() + 80, small.get_height()))
    for x in (40 - small.get_width(), 40, 40 + small.get_width()):
        wide.blit(small, (x, 0))
    wide = pygame.transform.gaussian_blur(wide, max(1, radius // 3))
    small = wide.subsurface((40, 0, *small.get_size()))
    return pygame.transform.smoothscale(small, (width, height))


def create_garden_sky(
    colors, leaves, lights, haze, width: int, height: int, seed: int, night=False
) -> pygame.Surface:
    """Out of focus: large leaves, flowers and round spots of light. Repeated on the sides.

    Args:
        leaves: colors, from the furthest to the closest
        lights: colors of the spots
    """
    rng = random.Random(seed)
    zoom = min(height / 430, 1.35 * width / 1440 + 0.5)
    image = vertical_gradient(width, height, colors)

    def everywhere(x):
        return (x - width, x, x + width)

    for layer, color in enumerate(leaves):
        for _ in range(11 - 2 * layer):
            x = rng.uniform(0, width)
            tall = rng.uniform(0.45, 1.05) * height * (1.1 - 0.12 * layer)
            bend, half = rng.uniform(-140, 140) * zoom, rng.uniform(20, 48) * zoom
            tint = mix(color, colors[0], rng.uniform(0.0, 0.3))
            for px in everywhere(x):
                points = []
                for step in range(13):
                    t = step / 12
                    thick = half * (1 - t) ** 0.6
                    place = pygame.Vector2(px + bend * t * t, height - tall * t)
                    points.insert(0, (place.x - thick, place.y))
                    points.append((place.x + thick, place.y))
                pygame.draw.polygon(image, tint, points)
        for _ in range(4):
            x, y = rng.uniform(0, width), rng.uniform(0.25, 0.8) * height
            radius, tint = rng.uniform(26, 50) * zoom, rng.choice(lights)
            for px in everywhere(x):
                for index in range(8):
                    way = pygame.Vector2(radius, 0).rotate(45 * index)
                    pygame.draw.circle(
                        image, tint, (px + way.x, y + way.y), 0.5 * radius
                    )
                pygame.draw.circle(image, (255, 220, 120), (px, y), 0.5 * radius)
        image = _blur(image, round((15 - 4 * layer) * zoom))
    for _ in range(46):  # Bokeh
        radius = rng.choice((8, 14, 20, 28, 38)) * zoom
        x, y = rng.uniform(0, width), rng.uniform(0, 0.9) * height
        light = mix(rng.choice(lights), WHITE, 0.4)
        spot = pygame.Surface((2 * radius + 2, 2 * radius + 2))
        power = rng.uniform(0.08, 0.3)
        center = radius + 1, radius + 1
        pygame.draw.circle(spot, [int(c * power) for c in light], center, radius)
        pygame.draw.circle(
            spot, [int(1.4 * c * power) for c in light], center, radius, 2
        )
        for px in everywhere(x):
            place = px - radius, y - radius
            image.blit(spot, place, special_flags=pygame.BLEND_RGB_ADD)
    if night:
        for _ in range(70):
            x, y = rng.uniform(0, width), rng.uniform(0, 0.55) * height
            pygame.draw.circle(
                image, (230, 236, 255), (x, y), rng.uniform(0.8, 2) * zoom
            )
        center = 0.3 * width, 0.3 * height
        for radius in range(round(130 * zoom), round(56 * zoom), -4):
            ring = pygame.Surface((2 * radius, 2 * radius))
            pygame.draw.circle(ring, (5, 5, 4), (radius, radius), radius)
            place = center[0] - radius, center[1] - radius
            image.blit(ring, place, special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(image, (255, 246, 214), center, 56 * zoom)
        for dx, dy, size in ((-18, -12, 12), (16, 14, 15), (14, -24, 8)):
            place = center[0] + dx * zoom, center[1] + dy * zoom
            pygame.draw.circle(image, (238, 222, 190), place, size * zoom)
    depth = int(90 * zoom)
    veil = pygame.Surface((width, depth), pygame.SRCALPHA)
    for row in range(depth):
        veil.fill((*haze, int(255 * (row / (depth - 1)) ** 1.4)), (0, row, width, 1))
    image.blit(veil, (0, height - depth))
    return image


def create_curtain(width: int, height: int) -> pygame.Surface:
    """A large salad leaf, its right side is the edge. Used for both sides"""
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    edge = []
    for index in range(40):
        y = height * (index - 1) / 37
        wave = 16 * math.sin(1.9 * index) + 10 * math.sin(0.7 * index + 1)
        edge.append((width - 40 + wave, y))
    points = [(0, -20), *smooth_curve(edge, 4), (0, height + 20)]
    pygame.draw.polygon(image, (190, 234, 120), points)
    inner = [(x - 26, y) for x, y in points]
    pygame.draw.polygon(image, (126, 200, 82), inner)
    middle = height / 2
    for index in range(-7, 8):
        start = 0, middle + 40 * index
        end = width - 76, middle + 110 * index
        pygame.draw.line(image, (160, 220, 110), start, end, 9)
    pygame.draw.line(image, (214, 244, 160), (0, middle), (width - 60, middle), 26)
    return image


def create_podium(width: int, height: int) -> pygame.Surface:
    """Night party: lanterns, moon and a stage made of a cut log"""
    zoom = height / 1280
    colors = [(30, 30, 92), (72, 58, 150), (168, 96, 168), (250, 158, 140)]
    leaves = ((66, 66, 140), (42, 74, 112), (26, 62, 80))
    lights = ((255, 200, 110), (255, 140, 170), (140, 210, 255))
    haze = (120, 92, 140)
    sky = create_garden_sky(
        colors, leaves, lights, haze, width, round(0.86 * height), 4, True
    )
    image = pygame.Surface((width, height))
    image.fill((36, 62, 62))
    image.blit(sky, (0, 0))
    for string in range(3):  # Lanterns
        y0, sag = (150 + 105 * string) * zoom, (64 + 20 * string) * zoom
        points = []
        for index in range(13):
            ratio = index / 12
            y = y0 + sag * 4 * ratio * (1 - ratio) - 46 * zoom * (ratio + string % 2)
            points.append((ratio * width, y))
        pygame.draw.lines(image, (48, 36, 80), False, points, max(1, round(4 * zoom)))
        for index, (x, y) in enumerate(points):
            color = ((255, 210, 90), (255, 130, 120), (130, 220, 200))[index % 3]
            for radius, tint in ((21, mix(color, DARK, 0.35)), (18, color)):
                pygame.draw.circle(image, tint, (x, y + 18 * zoom), radius * zoom)
            shine = x - 5 * zoom, y + 12 * zoom
            pygame.draw.circle(image, (255, 252, 226), shine, 7 * zoom)
    ground = pygame.Rect(-0.2 * width, 0.77 * height, 1.4 * width, 0.5 * height)
    pygame.draw.ellipse(image, (58, 112, 88), ground)
    pygame.draw.ellipse(image, (74, 138, 96), ground.move(0, 26 * zoom))

    def log(x, y, w, h, light):
        rect = pygame.Rect(0, 0, w * zoom, h * zoom)
        rect.midbottom = x * width, y * height
        pygame.draw.rect(image, mix((140, 92, 78), DARK, 0.15), rect)
        for index in range(7):
            left = rect.left + rect.width * index / 7
            color = mix((158, 106, 84), DARK, 0.06 * (index % 3) + 0.03 * index)
            pygame.draw.rect(
                image, color, (left, rect.top, rect.width / 7, rect.height)
            )
        top = pygame.Rect(rect.left, 0, rect.width, 0.2 * rect.width)
        bottom = top.copy()
        top.centery, bottom.centery = rect.top, rect.bottom
        pygame.draw.ellipse(image, (132, 86, 78), bottom)
        for size, color in (
            (1, (250, 214, 160)),
            (0.72, light),
            (0.44, (250, 214, 160)),
        ):
            pygame.draw.ellipse(image, color, top.scale_by(size))

    log(0.19, 0.83, 236, 78, (232, 186, 130))
    log(0.81, 0.83, 236, 54, (232, 186, 130))
    log(0.5, 0.85, 320, 180, (236, 190, 134))
    return image

"""Images of the train race: seen from behind and from above."""

import math
import random
from typing import Sequence

import pygame

from quatro.graphics.animation.race_sprites import (
    BEAR,
    CAT,
    FOX,
    OUTLINE,
    RABBIT,
    WHITE,
    draw_head,
)
from quatro.graphics.animation.unicorn_sprites import create_soft_canvas, mix

GOLD, CREAM = (255, 206, 84), (255, 248, 232)
RED, YELLOW, GREEN = (238, 70, 78), (255, 200, 50), (70, 206, 120)
IRON, DARK = (86, 92, 124), (58, 56, 84)
WOOD, BARK = (206, 146, 92), (150, 98, 66)
ENGINE_COLORS = (RED, (64, 140, 230), (92, 184, 110))  # The player, the others
WAGON_COLORS = ((255, 176, 60), (88, 190, 220), (244, 120, 160))
WAGON_COLORS += ((120, 196, 110), (160, 130, 236), (250, 140, 80))
GREENS = ((74, 146, 96), (108, 182, 104), (168, 214, 120))
SUNSET_GREENS = ((130, 98, 120), (186, 126, 112), (244, 176, 122))
NIGHT_GREENS = ((38, 62, 108), (54, 88, 132), (86, 126, 164))
ENGINE_WIDTH, WAGON_WIDTH = 6.4, 6.0  # World units


def _draw_wheels(canvas, y: float, half: float) -> None:
    for side in (-1, 1):
        canvas.box(side * half, y, 22, 38, DARK, 8)
        canvas.box(side * half, y - 4, 7, 22, IRON, 3, outlined=False)


def create_engine(color, driver: int = FOX) -> pygame.Surface:
    """The ground is at the bottom of the image"""
    canvas = create_soft_canvas(240, 360, color, outline=OUTLINE, offset=(0, 26))
    light, shade = mix(color, WHITE, 0.35), mix(color, OUTLINE, 0.3)
    # Boiler, from the chimney to the cab
    canvas.box(0, -128, 30, 46, DARK, 6)
    canvas.ellipse(0, -152, 54, 24, GOLD)
    canvas.ellipse(0, -153, 36, 12, DARK, outlined=False)
    canvas.polygon([(-54, -30), (54, -30), (46, -112), (-46, -112)], color)
    canvas.polygon([(-30, -30), (-8, -30), (-7, -110), (-26, -110)], light, False)
    canvas.polygon([(36, -30), (53, -30), (45, -111), (31, -111)], shade, False)
    for y, half in ((-100, 47), (-62, 51)):
        canvas.line((-half, y), (half, y), GOLD, 6)
    canvas.ellipse(0, -76, 38, 34, GOLD)
    canvas.ellipse(-6, -82, 14, 10, CREAM, outlined=False)
    # Cab
    _draw_wheels(canvas, 128, 62)
    canvas.box(0, 72, 158, 92, color, 10)
    canvas.box(0, 52, 112, 62, (255, 232, 176), 8)
    draw_head(canvas, driver, 0, 69, 0.56, helmet=False)
    canvas.box(0, 98, 156, 36, color, 6, outlined=False)
    canvas.line((-78, 82), (78, 82), GOLD, 7)
    canvas.ellipse(0, 97, 30, 30, GOLD, outlined=False)
    canvas.ellipse(0, 97, 18, 18, CREAM, outlined=False)
    canvas.box(0, 122, 168, 18, DARK, 6)
    for side in (-1, 1):
        canvas.ellipse(side * 50, 122, 26, 26, IRON)
        canvas.ellipse(side * 62, 92, 15, 15, (255, 236, 160))
    roof = mix(color, OUTLINE, 0.55)
    canvas.polygon([(-90, 20), (90, 20), (80, -36), (-80, -36)], roof)
    canvas.polygon([(-66, 16), (-20, 16), (-18, -32), (-58, -32)], shade, False)
    canvas.box(0, 20, 184, 15, roof, 7)
    return canvas.get()


def _draw_gift(canvas, x, y, size, color, ribbon) -> None:
    canvas.box(x, y, size, size * 0.86, color, 5)
    canvas.box(x, y, size * 0.2, size * 0.84, ribbon, 1, outlined=False)
    canvas.box(x, y - size * 0.3, size, size * 0.18, ribbon, 1, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(x + side * 8, y - size * 0.5, 18, 12, ribbon, side * 25)


def create_wagon(index: int) -> pygame.Surface:
    """Open wagons: a friend, or a present"""
    color = WAGON_COLORS[index]
    canvas = create_soft_canvas(224, 290, color, outline=OUTLINE, offset=(0, 30))
    light, shade = mix(color, WHITE, 0.4), mix(color, OUTLINE, 0.35)
    _draw_wheels(canvas, 92, 58)
    canvas.polygon([(-78, 34), (78, 34), (68, -34), (-68, -34)], shade)
    canvas.polygon([(-64, 34), (64, 34), (57, -24), (-57, -24)], DARK, False)
    if index in (0, 2, 4):
        draw_head(canvas, (RABBIT, BEAR, CAT)[index // 2], 0, -8, 0.95, helmet=False)
    elif index == 1:
        _draw_gift(canvas, -30, -14, 50, (255, 120, 150), CREAM)
        _draw_gift(canvas, 30, -8, 58, (255, 214, 90), RED)
        _draw_gift(canvas, 0, -50, 42, (130, 210, 130), GOLD)
    elif index == 3:
        flowers = ((255, 120, 150), (255, 220, 100), WHITE, (190, 150, 250))
        canvas.ellipse(0, 4, 122, 66, (80, 160, 96))
        rng = random.Random(4)
        for step in range(17):
            x, y = (step % 6 - 2.5) * 20, -24 + 15 * (step // 6) + rng.uniform(-6, 6)
            canvas.ellipse(x, y, 21, 21, flowers[step % 4], outlined=False)
            canvas.ellipse(x, y, 8, 8, (255, 176, 60), outlined=False)
    else:
        balloons = ((-34, -62, RED), (34, -66, (88, 180, 246)), (0, -88, YELLOW))
        for x, y, tint in balloons:
            canvas.line((x, y), (x * 0.3, 30), CREAM, 3)
        for x, y, tint in balloons:
            canvas.ellipse(x, y, 56, 64, tint)
            canvas.ellipse(x - 11, y - 14, 13, 20, mix(tint, WHITE, 0.6), 25, False)
    canvas.box(0, 58, 160, 54, color, 9)
    canvas.box(0, 40, 160, 14, light, 7)
    for x in (-40, 0, 40):
        canvas.line((x, 52), (x, 80), shade, 4)
    canvas.box(0, 90, 150, 13, DARK, 5)
    canvas.ellipse(0, 90, 20, 20, IRON)
    return canvas.get()


def create_barrier(lit: bool) -> pygame.Surface:
    """Red and white: impossible to go there"""
    canvas = create_soft_canvas(250, 200, RED, outline=OUTLINE)
    for side in (-1, 1):
        canvas.box(side * 82, 40, 17, 112, CREAM, 5)
        canvas.box(side * 82, 92, 44, 12, IRON, 5)
    for y, size in ((-8, 46), (48, 34)):
        canvas.box(0, y, 226, size, WHITE, 7)
        half = size / 2 - 1
        for index in range(-2, 3):
            x = index * 45
            points = [(x - 20, y + half), (x + 3, y + half)]
            points += [(x + 21, y - half), (x - 2, y - half)]
            canvas.polygon(points, RED, outlined=False)
    for side in (-1, 1):
        x, y = side * 82, -52
        if lit:
            canvas.ellipse(x, y, 76, 76, (255, 120, 90, 90), outlined=False)
        canvas.ellipse(x, y, 42, 42, (255, 92, 72) if lit else (172, 52, 66))
        canvas.ellipse(x - 7, y - 8, 12, 12, (255, 220, 200), outlined=False)
    return canvas.get()


def create_log(wide: bool) -> pygame.Surface:
    """Low: easy to jump over. The wide one lies across the three tracks"""
    width = 760 if wide else 240
    canvas = create_soft_canvas(width, 130, BARK, outline=OUTLINE)
    half = width / 2 - 34
    if wide:
        for x, y, size in ((half - 20, -14, 74), (half - 66, -28, 56)):
            canvas.ellipse(x, y, size, size * 0.8, (88, 164, 100))
    canvas.box(0, 24, 2 * half, 60, BARK, 20)
    light = mix(BARK, WOOD, 0.7)
    canvas.box(-6, 9, 2 * half - 46, 13, light, 6, outlined=False)
    for index in range(int(width / 75)):
        x = -half + 62 + index * 72
        y = 28 + 9 * (index % 2)
        if x + 50 > half:
            break
        canvas.line((x, y), (x + 34, y), mix(BARK, OUTLINE, 0.35), 5)
    canvas.ellipse(-half + 2, 24, 42, 62, WOOD)
    canvas.ellipse(-half + 2, 24, 24, 38, mix(WOOD, BARK, 0.45), outlined=False)
    canvas.ellipse(-half + 2, 24, 11, 18, WOOD, outlined=False)
    for x in (0.1, 0.55) if wide else (0.35,):
        canvas.ellipse(x * half, -10, 42, 24, (110, 190, 110), -25)
        canvas.ellipse(x * half + 26, -8, 36, 21, (140, 212, 124), 25)
    return canvas.get()


def create_signal(kind: str) -> pygame.Surface:
    """Round light above a track: red cross, green, or yellow arrow to jump"""
    color = {"stop": RED, "go": GREEN, "jump": YELLOW}[kind]
    canvas = create_soft_canvas(140, 140, color, outline=OUTLINE)
    canvas.ellipse(0, 0, 126, 126, (50, 50, 76))
    canvas.ellipse(0, 0, 102, 102, color, outlined=False)
    if kind == "stop":
        canvas.box(0, 0, 66, 20, WHITE, 5, outlined=False)
    elif kind == "jump":
        points = [(-36, 2), (0, -36), (36, 2), (14, 2), (14, 32), (-14, 32), (-14, 2)]
        canvas.polygon(points, OUTLINE, outlined=False)
    else:
        canvas.ellipse(-16, -20, 34, 24, mix(GREEN, WHITE, 0.6), 30, outlined=False)
    return canvas.get()


def create_sailboat(night: bool) -> pygame.Surface:
    canvas = create_soft_canvas(200, 230)
    sail = (255, 222, 190) if night else WHITE
    canvas.box(0, -10, 7, 180, (160, 120, 96), 2, outlined=False)
    canvas.polygon([(8, -96), (78, 54), (8, 54)], sail, False)
    canvas.polygon([(-8, -76), (-56, 54), (-8, 54)], (255, 150, 120), False)
    hull = [(-82, 66), (88, 66), (58, 104), (-58, 104)]
    canvas.polygon(hull, (226, 92, 96), False)
    canvas.polygon([(-82, 66), (88, 66), (82, 76), (-75, 76)], CREAM, False)
    return canvas.get()


def create_lighthouse() -> pygame.Surface:
    canvas = create_soft_canvas(260, 460, (210, 200, 210))
    canvas.ellipse(0, 196, 236, 84, (150, 140, 160), outlined=False)
    canvas.ellipse(-16, 184, 180, 56, (176, 166, 184), outlined=False)
    for index in range(5):
        a, b = 52 - 5 * index, 47 - 5 * index
        y = 180 - 58 * index
        points = [(-a, y), (a, y), (b, y - 58), (-b, y - 58)]
        canvas.polygon(points, WHITE if index % 2 else RED, False)
    canvas.box(0, -118, 72, 12, IRON, 4, False)
    canvas.box(0, -144, 40, 42, (255, 240, 160), 5, False)
    canvas.polygon([(-32, -164), (32, -164), (0, -204)], RED, False)
    return canvas.get()


def create_windmill(angle: float) -> pygame.Surface:
    canvas = create_soft_canvas(340, 460, CREAM)
    canvas.polygon([(-62, 230), (62, 230), (38, -40), (-38, -40)], CREAM, False)
    canvas.polygon([(24, 230), (62, 230), (38, -40), (16, -40)], (232, 214, 206), False)
    canvas.polygon([(-50, -38), (50, -38), (0, -92)], (206, 98, 92), False)
    canvas.box(0, 196, 34, 68, (160, 104, 84), 14, False)
    for y in (40, 110):
        canvas.box(0, y, 22, 28, (130, 180, 214), 6, False)
    for blade in range(4):
        turn = angle + 90 * blade
        tip = pygame.Vector2(0, -158).rotate(turn)
        center = pygame.Vector2(0, -52)
        canvas.line(center, center + tip, (150, 104, 84), 7)
        sail = [(5, -36), (34, -36), (34, -154), (5, -154)]
        sail = [tuple(center + pygame.Vector2(p).rotate(turn)) for p in sail]
        canvas.polygon(sail, (255, 236, 208), False)
    canvas.ellipse(0, -52, 22, 22, (150, 104, 84), outlined=False)
    return canvas.get()


def create_cow() -> pygame.Surface:
    """Eating grass, seen from the side"""
    canvas = create_soft_canvas(200, 140)
    dark = (96, 78, 92)
    for x in (-46, -28, 30, 48):
        canvas.box(x, 42, 12, 46, (236, 228, 232), 4, False)
        canvas.box(x, 62, 12, 9, dark, 3, False)
    canvas.box(0, 0, 124, 62, WHITE, 26, False)
    for x, y, a, b in ((-28, -8, 42, 32), (24, 8, 36, 28), (44, -18, 22, 18)):
        canvas.ellipse(x, y, a, b, dark, 12, outlined=False)
    canvas.ellipse(-72, 22, 40, 48, WHITE, -20, outlined=False)
    canvas.ellipse(-78, 40, 32, 24, (255, 190, 190), outlined=False)
    canvas.ellipse(-56, 2, 26, 12, dark, 20, outlined=False)
    canvas.ellipse(-76, 20, 6, 8, OUTLINE, outlined=False)
    canvas.line((62, -14), (72, 30), dark, 5)
    return canvas.get()


def create_steam(size: int, alpha: int) -> pygame.Surface:
    canvas = create_soft_canvas(size, size)
    for x, y, part in ((-0.14, 0.05, 0.66), (0.16, 0.08, 0.6), (0.0, -0.14, 0.68)):
        diameter = part * size
        color = (255, 255, 255, alpha)
        canvas.ellipse(x * size, y * size, diameter, diameter, color, outlined=False)
    return canvas.get()


def create_bow() -> pygame.Surface:
    """Knot of the ribbon at the end"""
    canvas = create_soft_canvas(200, 150, RED, outline=OUTLINE)
    for side in (-1, 1):
        tail = [(0, 10), (side * 46, 66), (side * 24, 70), (side * 4, 24)]
        canvas.polygon(tail, mix(RED, OUTLINE, 0.15))
        canvas.ellipse(side * 46, -12, 82, 50, RED, side * -16)
        canvas.ellipse(side * 46, -12, 40, 20, mix(RED, OUTLINE, 0.25), side * -16, 0)
    canvas.ellipse(0, -4, 36, 36, mix(RED, WHITE, 0.2))
    return canvas.get()


def create_clock() -> pygame.Surface:
    canvas = create_soft_canvas(180, 180, GOLD)
    canvas.ellipse(0, 0, 170, 170, GOLD, outlined=False)
    canvas.ellipse(0, 0, 142, 142, CREAM, outlined=False)
    for hour in range(12):
        direction = pygame.Vector2(0, -60).rotate(30 * hour)
        canvas.ellipse(*direction, 9, 9, DARK, outlined=False)
    canvas.line((0, 0), (0, -48), DARK, 7)
    canvas.line((0, 0), (28, 18), DARK, 8)
    return canvas.get()


def create_arch_section(points: int = 7) -> Sequence:
    """Of the tunnels, from left to right: (x, height), relative to 1"""
    angles = [math.pi * step / (2 * points) for step in range(2 * points + 1)]
    return [(-math.cos(a), math.sin(a) ** 0.75) for a in angles]

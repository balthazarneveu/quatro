"""Images of the giant wave: the otter on its board, the dolphins and the whale."""

import math
import random

import pygame

from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import SMOOTHING

FUR, CREAM, DARK = (156, 100, 66), (246, 222, 188), (98, 62, 52)
VEST, VEST_LIGHT = (255, 104, 92), (255, 170, 130)
BOARD, STRIPE = (255, 224, 110), (64, 190, 200)
DOLPHIN, BELLY = (92, 138, 190), (222, 236, 248)
GLOW = (90, 236, 255)
SURFER_SIZE = (360, 410)
SURFER_FEET = 322  # Middle of the board, from the top of the image
RIDE, WIDE, HAND, UP, GRAB, CHEER = range(6)  # Poses


def _draw_board(canvas) -> None:
    """Seen from behind: its nose goes away from us"""
    outline = [(0, -66), (30, -40), (45, 2), (42, 42), (24, 66)]
    outline += [(0, 72)] + [(-x, y) for x, y in reversed(outline[1:])]
    shape = smooth_curve(outline, 6, True)
    canvas.polygon([(x, y + 9) for x, y in shape], mix(BOARD, OUTLINE, 0.45))
    canvas.polygon(shape, BOARD)
    canvas.polygon([(-7, -48), (7, -48), (11, 66), (-11, 66)], STRIPE, False)
    canvas.polygon([(-2, -50), (2, -50), (3, 66), (-3, 66)], WHITE, False)
    canvas.ellipse(-27, -2, 8, 60, mix(BOARD, WHITE, 0.6), 8, False)


def _draw_tail(canvas, x: float, y: float, swing: float) -> None:
    points = smooth_curve([(x, y), (x + 34, y + 22), (x + 74, y + 8 + 14 * swing)], 9)
    for border in (canvas.border, 0):
        for index, (a, b) in enumerate(points):
            size = 34 - 20 * index / len(points) + 2 * border
            color = canvas.outline if border else mix(FUR, DARK, 0.25)
            canvas.ellipse(a, b, size, size, color, outlined=False)


def _draw_head(canvas, x: float, y: float, front: bool) -> None:
    for side in (-1, 1):
        canvas.ellipse(x + side * 42, y - 22, 24, 24, FUR)
        canvas.ellipse(x + side * 42, y - 21, 12, 12, DARK, outlined=False)
    canvas.ellipse(x, y, 100, 84, FUR)
    if not front:
        canvas.ellipse(x - 18, y - 22, 46, 20, mix(FUR, WHITE, 0.2), 18, False)
        for dx in (-9, 0, 9):  # Wet hair
            tip = (x + 1.6 * dx, y - 56)
            canvas.line((x + dx, y - 38), tip, OUTLINE, 8)
            canvas.line((x + dx, y - 38), tip, FUR, 4)
        return
    for side in (-1, 1):
        canvas.ellipse(x + side * 17, y + 14, 42, 36, CREAM, outlined=False)
        canvas.ellipse(x + side * 24, y - 7, 14, 19, OUTLINE, outlined=False)
        canvas.ellipse(x + side * 24 - 3, y - 12, 5, 6, WHITE, outlined=False)
        canvas.ellipse(x + side * 38, y + 12, 15, 10, (255, 160, 150), 0, False)
        for dy in (8, 17):  # Whiskers
            start = (x + side * 26, y + dy)
            canvas.line(start, (x + side * 56, y + dy + 3 * (dy - 12) / 4), DARK, 2)
    canvas.ellipse(x, y + 3, 20, 14, OUTLINE, outlined=False)
    canvas.ellipse(x, y + 25, 22, 16, (168, 62, 72), outlined=False)
    canvas.ellipse(x, y + 30, 13, 7, (255, 136, 136), outlined=False)


def create_surfer(pose: int, swing: float = 0.0) -> pygame.Surface:
    """Seen from behind, knees bent on the board. swing: -1 to 1"""
    shift = SURFER_FEET - SURFER_SIZE[1] / 2
    canvas = create_soft_canvas(*SURFER_SIZE, FUR, outline=OUTLINE, offset=(0, shift))
    front = pose == CHEER
    low = {HAND: 10, GRAB: 22, UP: -8, CHEER: -14}.get(pose, 0) + 3 * swing
    _draw_board(canvas)
    hips = -66 + low
    for side, foot in ((1, (20, 30)), (-1, (-18, -26))):  # One foot behind the other
        knee = (side * (46 - 0.3 * low), (hips + foot[1]) / 2 - 2)
        stroke(canvas, [(side * 16, hips), knee, (foot[0], foot[1] - 8)], FUR, 27)
        canvas.ellipse(foot[0] + side * 5, foot[1], 40, 20, DARK)
    if not front:
        _draw_tail(canvas, 10, hips + 12, swing)
    chest = hips - 46
    arms = {
        RIDE: ((-84, chest + 12 + 8 * swing), (88, chest - 2 - 8 * swing)),
        WIDE: ((-124, chest - 22 + 5 * swing), (124, chest - 22 - 5 * swing)),
        HAND: ((-130, chest - 34 + 4 * swing), (78, chest + 22)),
        UP: ((-74, chest - 104), (74, chest - 104)),
        GRAB: ((-36, 12), (104, chest - 66)),
        CHEER: ((-82, chest - 84 - 10 * swing), (82, chest - 84 + 10 * swing)),
    }[pose]
    for side, hand in zip((-1, 1), arms):
        shoulder = pygame.Vector2(side * 30, chest - 14)
        elbow = shoulder.lerp(hand, 0.52) + (0, 12 if pose in (RIDE, HAND) else 3)
        stroke(canvas, [tuple(shoulder), tuple(elbow), hand], FUR, 23)
        canvas.ellipse(*hand, 27, 25, DARK)
    canvas.box(0, (hips + chest) / 2 + 2, 76, 108, FUR, 36)
    if front:
        canvas.ellipse(0, chest + 34, 50, 74, CREAM, outlined=False)
    canvas.box(0, chest, 82, 60, VEST, 24)
    if front:
        canvas.box(0, chest, 12, 56, VEST_LIGHT, 4, False)
    else:
        canvas.box(0, chest + 6, 82, 13, VEST_LIGHT, 3, False)
        canvas.ellipse(0, chest - 12, 22, 22, WHITE, outlined=False)
        canvas.ellipse(0, chest - 12, 14, 14, BOARD, outlined=False)
    _draw_head(canvas, 0, chest - 62, front)
    return canvas.get()


def create_floating_otter() -> pygame.Surface:
    """Only the head, out of the foam"""
    canvas = create_soft_canvas(220, 190, WHITE, outline=OUTLINE)
    for side in (-1, 1):
        stroke(canvas, [(side * 30, 44), (side * 70, 10), (side * 80, -24)], FUR, 22)
        canvas.ellipse(side * 80, -28, 26, 25, DARK)
    _draw_head(canvas, 0, -12, True)
    rng = random.Random(2)
    for index in range(17):
        x = -88 + 11 * index
        size = rng.uniform(30, 48)
        canvas.ellipse(x, 62 + rng.uniform(-8, 8), size, size, WHITE, outlined=False)
    return canvas.get()


def create_dolphin(bend: float, glowing: bool) -> pygame.Surface:
    """Going to the left. bend: -1 to 1, of its tail"""
    color = mix(DOLPHIN, (16, 50, 120), 0.55) if glowing else DOLPHIN
    line = GLOW if glowing else OUTLINE
    belly = (110, 214, 244) if glowing else BELLY
    canvas = create_soft_canvas(300, 180, color, outline=line, border=3)
    tail = 34 * bend
    fin = [(20, -24), (44, -66), (58, -62), (54, -16)]
    canvas.polygon(smooth_curve(fin, 4), color)
    fluke = [(104, 6 + tail), (140, -24 + 1.3 * tail), (134, 4 + 1.3 * tail)]
    fluke += [(146, 34 + 1.2 * tail), (106, 18 + tail)]
    canvas.polygon(fluke, color)
    back = [(-140, 12), (-112, -4), (-92, -26), (-46, -38), (10, -34), (66, -12)]
    back += [(112, 4 + tail), (112, 18 + tail), (58, 20), (0, 32), (-60, 32)]
    back += [(-100, 20), (-138, 20)]
    canvas.polygon(smooth_curve(back, 6, True), color)
    under = [(-128, 18), (-96, 12), (-40, 14), (40, 12), (0, 27), (-60, 28), (-100, 20)]
    canvas.polygon(smooth_curve(under, 6, True), belly, False)
    canvas.polygon([(-40, 20), (-12, 58), (0, 54), (-8, 20)], color)
    canvas.ellipse(-50, -24, 60, 12, mix(color, WHITE, 0.35), 6, False)
    canvas.ellipse(-86, -8, 9, 11, OUTLINE, outlined=False)
    canvas.ellipse(-88, -11, 3, 4, WHITE, outlined=False)
    return canvas.get()


def create_whale() -> pygame.Surface:
    """Drawn with light only, to be added to the water. Its head is at the top"""
    size = (460, 860)
    image = pygame.Surface([side * SMOOTHING for side in size])
    center = image.get_rect().center

    def place(points):
        return [
            (center[0] + x * SMOOTHING, center[1] + y * SMOOTHING) for x, y in points
        ]

    def mirror(points):
        return points + [(-x, y) for x, y in reversed(points)]

    body = [(0, -400), (62, -372), (100, -290), (116, -170), (106, -40), (74, 120)]
    body += [(36, 250), (22, 320)]
    body = smooth_curve(mirror(body[1:]), 8, True)
    fins = []
    for side in (-1, 1):
        fin = [(96, -190), (168, -120), (214, -10), (206, 26), (150, -40), (102, -90)]
        fins.append(smooth_curve([(side * x, y) for x, y in fin], 6, True))
        fluke = [(0, 300), (60, 318), (150, 376), (168, 410), (90, 392), (0, 372)]
        fins.append(smooth_curve([(side * x, y) for x, y in fluke], 6, True))
    for shape in (*fins, body):
        pygame.draw.lines(image, (40, 150, 190), True, place(shape), 14)
    for shape in (*fins, body):
        pygame.draw.polygon(image, (5, 30, 50), place(shape))
    soft = pygame.transform.gaussian_blur(image, 14)
    image.blit(soft, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    rng = random.Random(5)
    for _ in range(150):  # Small lights on its skin
        y = rng.uniform(-370, 290)
        half = 104 * math.sin(math.pi * min((y + 410) / 760, 1) ** 0.7)
        x = rng.uniform(-half, half)
        light = rng.uniform(0.3, 1.0)
        color = [int(c * light) for c in (150, 240, 255)]
        pygame.draw.circle(image, color, place([(x, y)])[0], rng.uniform(1.5, 5) * 1.6)
    for side in (-1, 1):  # Lines along the body
        for k in (30, 62):
            line = [(side * k * s, y) for s, y in ((0.7, -350), (1, -180), (0.9, 40))]
            line.append((side * k * 0.4, 230))
            points = place(smooth_curve(line, 8))
            pygame.draw.lines(image, (50, 170, 205), False, points, 4)
    return pygame.transform.smoothscale(image, size).convert()


def create_whale_tail() -> pygame.Surface:
    """Out of the water, in the light of the moon. Its base is at the bottom"""
    canvas = create_soft_canvas(460, 400, (30, 62, 120), outline=GLOW, border=3)
    color, light = (30, 58, 112), (72, 130, 190)
    stem = [(-34, 200), (-22, 60), (-14, -20), (14, -20), (22, 60), (34, 200)]
    canvas.polygon(stem, color)
    for side in (-1, 1):
        wing = [(0, -36), (50, -100), (130, -148), (206, -150), (190, -96), (128, -44)]
        wing += [(56, -8), (0, 14)]
        canvas.polygon([(side * x, y) for x, y in smooth_curve(wing, 6)], color)
    canvas.polygon([(-16, 60), (16, 60), (13, -24), (-13, -24)], color, False)
    for side in (-1, 1):
        line = [(side * 10, -26), (side * 70, -82), (side * 168, -128)]
        for start, end in zip(line, line[1:]):
            canvas.line(start, end, light, 5)
        for index in range(7):
            x, y = 24 + 24 * index, -46 - 13 * index + 9 * (index % 2)
            canvas.ellipse(side * x, y, 7, 7, GLOW, outlined=False)
    return canvas.get()


def create_drop(glowing: bool) -> pygame.Surface:
    """Ball of light on the water"""
    color = GLOW if glowing else (255, 214, 110)
    canvas = create_soft_canvas(90, 90, color)
    for radius in range(44, 18, -3):
        layer = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
        center = layer.get_rect().center
        pygame.draw.circle(layer, (*color, 20), center, radius * SMOOTHING)
        canvas.image.blit(layer, (0, 0))
    canvas.ellipse(0, 0, 38, 38, WHITE, outlined=False)
    canvas.ellipse(0, 1, 30, 30, mix(color, WHITE, 0.25), outlined=False)
    canvas.ellipse(-6, -6, 10, 8, WHITE, outlined=False)
    return canvas.get()


def create_gull() -> list:
    images = []
    for wave in (-0.6, 0.0, 0.6, 0.0):
        canvas = create_soft_canvas(90, 50, WHITE, outline=(96, 110, 150), border=2)
        for side in (-1, 1):
            wing = [(0, 0), (side * 18, -12 * wave - 6), (side * 40, 10 * wave - 2)]
            stroke(canvas, smooth_curve(wing, 6), WHITE, 5)
        canvas.ellipse(0, 2, 13, 10, WHITE)
        images.append(canvas.get())
    return images

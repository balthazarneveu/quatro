"""Images of the morning warm-up: a hedgehog in pyjamas, its bed, a giant duck."""

import math

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    WHITE,
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import vertical_gradient

OUTLINE = (74, 50, 72)
SKIN, SPINES, TIPS = (255, 220, 184), (132, 92, 84), (186, 138, 112)
PYJAMA, STRIPE = (120, 190, 240), (236, 248, 255)
CHEEK, CAP = (255, 160, 150), (255, 110, 130)
SLEEPY, AWAKE, HAPPY = range(3)
YELLOW, ORANGE = (255, 216, 70), (255, 146, 60)
NIGHT = ((34, 32, 92), (62, 52, 132))
SKY = (
    (84, 160, 236),
    (128, 196, 246),
    (190, 224, 246),
    (255, 226, 196),
    (255, 190, 150),
)
HERO_SIZE, FEET = (260, 300), 288
SHOULDERS = ((-40, 178), (40, 178))  # From the top, x from the middle


def create_sky(width: int, height: int) -> pygame.Surface:
    return vertical_gradient(width, height, SKY)


def create_hero(mood: int) -> pygame.Surface:
    """Without its arms: they follow the ones of the child"""
    canvas = create_soft_canvas(*HERO_SIZE, SPINES, outline=OUTLINE, offset=(0, -150))
    for ring, color in ((0, SPINES), (1, TIPS)):
        points = []
        for step in range(33):
            angle = math.radians(-215 + step * 250 / 32)
            radius = (94 if step % 2 else 74) - 13 * ring
            points.append(
                (radius * math.cos(angle), 118 + radius * 0.98 * math.sin(angle))
            )
        canvas.polygon(points, color, ring == 0)
    for side in (-1, 1):
        canvas.ellipse(side * 27, 282, 48, 24, SKIN)
        canvas.box(side * 25, 262, 38, 34, PYJAMA, 12)
    belly = [
        (-40, 160),
        (40, 160),
        (54, 214),
        (46, 262),
        (0, 272),
        (-46, 262),
        (-54, 214),
    ]
    canvas.polygon(smooth_curve(belly, 6, closed=True), PYJAMA)
    for y, half in ((182, 42), (206, 49), (230, 50), (252, 42)):
        canvas.box(0, y, 2 * half, 9, STRIPE, 4, False)
    for y in (190, 216, 242):
        canvas.ellipse(0, y, 11, 11, CAP, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 50, 74, 30, 30, SKIN)
        canvas.ellipse(side * 50, 76, 17, 17, CHEEK, outlined=False)
    canvas.ellipse(0, 116, 124, 104, SKIN)
    hang = {SLEEPY: 92, AWAKE: 84, HAPPY: 76}[mood]
    cap = [(-52, 84), (-34, 46), (10, 26), (56, 34), (92, hang), (70, 66), (52, 82)]
    canvas.polygon(smooth_curve(cap, 6), CAP)
    canvas.box(0, 82, 118, 20, WHITE, 10)
    canvas.ellipse(92, hang + 6, 30, 30, WHITE)
    canvas.ellipse(0, 128, 24, 18, OUTLINE, outlined=False)
    canvas.ellipse(-4, 124, 8, 5, WHITE, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 42, 136, 22, 14, CHEEK, outlined=False)
        x = side * 27
        if mood == AWAKE:
            canvas.ellipse(x, 112, 17, 22, OUTLINE, outlined=False)
            canvas.ellipse(x - 3, 107, 7, 8, WHITE, outlined=False)
            continue
        bend = 7 if mood == SLEEPY else -9
        eye = smooth_curve([(x - 12, 112), (x, 112 + bend), (x + 12, 112)], 5)
        for start, end in zip(eye, eye[1:]):
            canvas.line(start, end, OUTLINE, 5)
    if mood == SLEEPY:
        canvas.ellipse(0, 150, 12, 14, (170, 70, 84), outlined=False)
    else:
        mouth = [(-16, 141), (16, 141), (9, 156), (-9, 156)]
        canvas.polygon(smooth_curve(mouth, 5, closed=True), (170, 70, 84), False)
        canvas.ellipse(0, 153, 13, 7, (255, 140, 150), outlined=False)
    return canvas.get()


def create_bed(dip: float) -> pygame.Surface:
    """Its mattress is a trampoline. dip: 0 to 1"""
    canvas = create_soft_canvas(440, 220, WHITE, outline=OUTLINE)
    wood, light = (196, 128, 84), (232, 170, 112)
    for side, height in ((-1, 176), (1, 120)):
        canvas.box(side * 192, 96 - height / 2, 26, height, wood, 10)
        canvas.ellipse(side * 192, 96 - height, 36, 34, light)
    for index in range(5):  # Springs
        x = -130 + 65 * index
        depth = dip * 34 * (1 - (x / 190) ** 2)
        points = [
            (x + 13 * (-1) ** k, 22 + depth + (64 - depth) * k / 6) for k in range(7)
        ]
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, (150, 156, 186), 7)
    top = [(-182 + 364 * k / 12, 0) for k in range(13)]
    top = [(x, 46 * dip * (1 - (x / 182) ** 2)) for x, _ in top]
    lower = [(x, y + 30) for x, y in reversed(top)]
    canvas.polygon(top + lower, (255, 250, 240))
    quilt = [p for p in top if p[0] > -70]
    cloth = [(x, y - 7) for x, y in quilt] + [(x, y + 24) for x, y in reversed(quilt)]
    canvas.polygon(cloth, (150, 120, 226))
    for x, y in quilt[1:-1:2]:
        canvas.ellipse(x, y + 9, 15, 15, (255, 226, 120), outlined=False)
    canvas.ellipse(-130, -14 + 24 * dip, 92, 36, WHITE)
    canvas.box(0, 84, 388, 24, wood, 8)
    canvas.box(0, 79, 372, 6, light, 3, False)
    return canvas.get()


def create_duck(size: int) -> pygame.Surface:
    """Inflatable, with a saddle. Looks to the left"""
    canvas = create_soft_canvas(520, 460, YELLOW, outline=OUTLINE, border=5)
    shade, light = (244, 180, 50), (255, 240, 150)
    body = [(-170, 70), (-120, 176), (30, 200), (180, 160), (236, 30), (150, 66)]
    body += [(30, 52), (-60, 40)]
    canvas.polygon(smooth_curve(body, 10, closed=True), YELLOW)
    under = [(-140, 130), (-100, 180), (30, 196), (176, 152), (206, 104), (60, 160)]
    canvas.polygon(smooth_curve(under, 8, closed=True), shade, False)
    wing = [(10, 90), (80, 76), (160, 92), (130, 140), (60, 150), (16, 126)]
    canvas.polygon(smooth_curve(wing, 8, closed=True), light)
    canvas.polygon([(-226, -46), (-170, -76), (-156, -26), (-206, -14)], ORANGE)
    canvas.line((-216, -38), (-168, -44), OUTLINE, 5)
    canvas.ellipse(-100, -56, 190, 184, YELLOW)
    canvas.ellipse(-70, 24, 130, 60, YELLOW, outlined=False)
    canvas.ellipse(-134, -74, 32, 42, OUTLINE, outlined=False)
    canvas.ellipse(-141, -84, 13, 15, WHITE, outlined=False)
    canvas.ellipse(-112, -26, 38, 22, (255, 160, 90), outlined=False)
    canvas.ellipse(-62, -112, 54, 30, light, 32, outlined=False)
    canvas.ellipse(70, 56, 150, 34, CAP)
    canvas.line((-20, 62), (-60, 196), CAP, 10)
    image = canvas.get()
    return pygame.transform.smoothscale(image, (size, round(size * 460 / 520)))


def create_pump(handle: int) -> pygame.Surface:
    """Seen from the front. handle: height, in pixels"""
    canvas = create_soft_canvas(130, 210, WHITE, outline=OUTLINE)
    canvas.line((0, 30), (0, -handle), (190, 196, 216), 10)
    canvas.box(0, -handle, 84, 18, CAP, 8)
    canvas.box(0, 42, 44, 100, (90, 200, 190), 10)
    canvas.box(-9, 42, 8, 78, (180, 240, 230), 4, False)
    canvas.box(0, 94, 92, 16, (70, 84, 130), 6)
    return canvas.get()


def create_curtain(width: int, height: int, folds: int = 7) -> pygame.Surface:
    """Left half of the night, with its stars and its golden border"""
    image = vertical_gradient(width, height, NIGHT)
    shadow = pygame.Surface((width, 1))
    for x in range(width):
        level = 205 + 50 * math.cos(2 * math.pi * folds * x / width)
        shadow.set_at((x, 0), (level, level, min(255, level + 12)))
    shadow = pygame.transform.scale(shadow, (width, height))
    image.blit(shadow, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    for index in range(46):
        x, y = (index * 97 + 31) % width, (index * 211 + 57) % height
        radius = (2, 3, 5)[index % 3] * height / 1280
        pygame.draw.circle(image, (255, 246, 200), (x, y), radius)
    gold = max(3, width // 30)
    pygame.draw.rect(image, (255, 210, 110), (width - gold, 0, gold, height))
    return image


def create_clothes(index: int) -> pygame.Surface:
    """Hanging on the line by the top"""
    canvas = create_soft_canvas(110, 130, WHITE, outline=OUTLINE)
    if index == 0:
        shirt = [(-26, -50), (26, -50), (48, -22), (32, -8), (28, 46), (-28, 46)]
        canvas.polygon([*shirt, (-32, -8), (-48, -22)], (255, 150, 170))
        canvas.ellipse(0, 4, 26, 26, WHITE, outlined=False)
    elif index == 1:
        legs = [(-30, -50), (30, -50), (36, 48), (8, 48), (0, -6), (-8, 48), (-36, 48)]
        canvas.polygon(legs, (110, 170, 240))
    elif index == 2:
        sock = [(-16, -50), (16, -50), (16, 10), (38, 26), (32, 46), (-16, 40)]
        canvas.polygon(sock, (255, 206, 90))
        canvas.box(0, -30, 32, 10, WHITE, 2, False)
    else:
        canvas.polygon([(-40, -50), (40, -50), (44, 30), (-44, 30)], (150, 220, 150))
        for x in (-20, 20):
            canvas.ellipse(x, -10, 18, 18, WHITE, outlined=False)
    return canvas.get()


def create_sun(size: int, awake: bool) -> pygame.Surface:
    canvas = create_soft_canvas(300, 300, (255, 220, 120))
    for radius in range(148, 100, -8):
        glow = (255, 232, 150, 20)
        canvas.ellipse(0, 0, 2 * radius, 2 * radius, glow, outlined=False)
    for index in range(12):
        ray = [
            pygame.Vector2(x, y).rotate(30 * index) for x, y in ((-13, -94), (13, -94))
        ]
        ray.append(pygame.Vector2(0, -128).rotate(30 * index))
        canvas.polygon([tuple(p) for p in ray], (255, 196, 70), False)
    canvas.ellipse(0, 0, 190, 190, (255, 222, 96), outlined=False)
    canvas.ellipse(-24, -30, 90, 70, (255, 238, 150), 30, outlined=False)
    for side in (-1, 1):
        x, bend = side * 34, -12 if awake else 9
        eye = smooth_curve([(x - 15, -4), (x, -4 + bend), (x + 15, -4)], 5)
        for start, end in zip(eye, eye[1:]):
            canvas.line(start, end, (150, 84, 50), 7)
        canvas.ellipse(side * 56, 22, 30, 18, (255, 160, 100), outlined=False)
    if awake:
        smile = smooth_curve([(-24, 26), (0, 44), (24, 26)], 6)
        for start, end in zip(smile, smile[1:]):
            canvas.line(start, end, (150, 84, 50), 7)
    else:  # Yawns
        canvas.ellipse(0, 40, 28, 32, (150, 84, 50), outlined=False)
    return pygame.transform.smoothscale(canvas.get(), (size, size))


def create_hills(width: int, height: int, color, seed: float, village=False):
    """Transparent above the hills"""
    canvas = create_soft_canvas(width, height, color)
    light = mix(color, (255, 236, 170), 0.3)

    def top(x) -> float:
        wave = math.sin(x / 130 + seed) + 0.5 * math.sin(x / 57 + 2 * seed)
        return -height / 2 + 74 + 26 * wave

    for shift, tint in ((0, light), (12, color)):
        points = [(x, top(x) + shift) for x in range(-width // 2, width // 2 + 12, 12)]
        corners = [(width // 2 + 12, height / 2), (-width // 2, height / 2)]
        canvas.polygon(points + corners, tint, False)
    if village:
        roofs = ((236, 110, 96), (250, 160, 84), (190, 110, 170), (90, 150, 200))
        for index in range(7):
            x = -310 + 103 * index
            y = top(x) + 8
            canvas.box(x, y - 14, 42, 34, (255, 244, 224), 3, False)
            roof = [(x - 29, y - 28), (x + 29, y - 28), (x, y - 56)]
            canvas.polygon(roof, roofs[index % 4], False)
            for side in (-10, 10):
                canvas.box(x + side, y - 14, 9, 11, (255, 200, 90), 2, False)
            canvas.ellipse(
                x + 46, y - 22, 34, 46, mix(color, (40, 110, 90), 0.5), outlined=False
            )
    return canvas.get()


def create_bird(up: bool) -> pygame.Surface:
    canvas = create_soft_canvas(90, 70, (255, 130, 120), outline=OUTLINE, border=3)
    canvas.ellipse(0, 6, 54, 34, (255, 130, 120))
    canvas.polygon([(-26, 4), (-42, 8), (-26, 12)], ORANGE)
    canvas.ellipse(-14, 1, 7, 8, OUTLINE, outlined=False)
    tip = -28 if up else 30
    canvas.polygon([(-6, 2), (18, 2), (14, tip)], (255, 176, 150))
    return canvas.get()

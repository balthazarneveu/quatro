"""Images of the sea turtle game."""

import math
import random
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.canvas import SMOOTHING, Canvas, vertical_gradient
from quatro.graphics.depth_sprite import create_glow

OUTLINE = (38, 36, 78)
WHITE, BLACK = (255, 255, 255), (30, 26, 44)
SKIN, SKIN_LIGHT, SKIN_DARK = (150, 216, 118), (196, 240, 150), (98, 176, 98)
SHELL, SHELL_LIGHT, SHELL_RIM = (236, 138, 62), (255, 186, 92), (255, 222, 150)
CHEEK = (255, 150, 150)
BABY_SHELLS = (
    (255, 120, 150),
    (255, 206, 74),
    (150, 130, 255),
    (90, 200, 240),
    (255, 150, 70),
)
JELLIES = ((255, 140, 200), (170, 140, 255), (110, 220, 240))
FISH = (
    ((255, 160, 50), (255, 246, 230)),
    ((255, 222, 80), (70, 130, 220)),
    ((240, 110, 150), (255, 210, 120)),
)
Vector = pygame.Vector2
Points = List[Tuple[float, float]]


def _mix(first, second, ratio: float) -> tuple:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(first, second))


def _rotated(points: Points, angle: float) -> Points:
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(x * cos - y * sin, x * sin + y * cos) for x, y in points]


def _blob(x, y, width, height, count=28) -> Points:
    angles = [2 * math.pi * step / count for step in range(count)]
    return [(x + width / 2 * math.cos(a), y + height / 2 * math.sin(a)) for a in angles]


def _star(x, y, radius, inner=0.45, branches=5) -> Points:
    points = []
    for step in range(2 * branches):
        size = radius * (inner if step % 2 else 1)
        angle = math.pi * step / branches - math.pi / 2
        points.append((x + size * math.cos(angle), y + size * math.sin(angle)))
    return points


def _tube(spine: Points, widths: Sequence[float]) -> Points:
    """Outline of a curved shape, from its middle line"""
    left, right = [], []
    for index, ((x, y), width) in enumerate(zip(spine, widths)):
        before = spine[max(index - 1, 0)]
        after = spine[min(index + 1, len(spine) - 1)]
        dx, dy = after[0] - before[0], after[1] - before[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    return left + right[::-1]


def resized(image: pygame.Surface, zoom: float) -> pygame.Surface:
    size = [max(1, round(side * zoom)) for side in image.get_size()]
    image = pygame.transform.smoothscale(image, size).convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def waving(image: pygame.Surface, frames: int, amplitude: float, vertical: bool):
    """Animation: the image undulates, more and more from one end to the other.

    vertical: for a fish looking to the right, otherwise an algae with its root at the bottom
    """
    width, height = image.get_size()
    margin = math.ceil(amplitude)
    steps = width if vertical else height
    thickness = 3
    images = []
    for frame in range(frames):
        phase = 2 * math.pi * frame / frames
        size = (
            (width, height + 2 * margin) if vertical else (width + 2 * margin, height)
        )
        target = pygame.Surface(size, pygame.SRCALPHA)
        for start in range(0, steps, thickness):
            ratio = 1 - start / steps
            move = amplitude * ratio**1.3 * math.sin(phase - 4.2 * ratio)
            move = margin + round(move)
            if vertical:
                target.blit(image, (start, move), (start, 0, thickness, height))
            else:
                target.blit(image, (move, start), (0, start, width, thickness))
        images.append(target)
    return images


# ------------------------------ turtles ------------------------------
def create_flipper(angle: float, reach: float, scale: float = 1.0):
    """Arm on the right side. angle: 0 = to the right, 90 = downwards.

    Returns: image, position of its center relative to the shoulder
    """
    length = 178 * (0.45 + 0.55 * reach) * scale
    bend = 20 + 52 * (1 - reach)
    spine, widths = [], []
    for step in range(15):
        ratio = step / 14
        # Bent forward, then the tip goes back like a sickle
        y = -bend * math.sin(math.pi * min(ratio * 1.1, 1.0)) + 30 * ratio**2.5
        spine.append((length * ratio, y * scale))
        profile = 36 + 34 * math.sin(math.pi * ratio**0.72) ** 1.5
        profile *= math.sqrt(1 - ratio**5) * (1 - 0.3 * ratio)
        widths.append(profile * scale)
    limb = _rotated(spine, angle)
    shape = _tube(limb, widths)
    border = max(2, round(5 * scale))
    xs, ys = [x for x, _ in shape], [y for _, y in shape]
    center = Vector(min(xs) + max(xs), min(ys) + max(ys)) / 2
    size = [round(max(side) - min(side)) + 2 * border + 2 for side in (xs, ys)]
    canvas = Canvas(*size, OUTLINE, border, offset=-center)
    canvas.polygon(shape, SKIN)
    lower = _rotated([(x, y + 9 * scale) for x, y in spine[2:-1]], angle)
    canvas.polygon(_tube(lower, [w * 0.45 for w in widths[2:-1]]), SKIN_DARK, False)
    upper = _rotated([(x, y - 5 * scale) for x, y in spine[1:-1]], angle)
    canvas.polygon(_tube(upper, [w * 0.6 for w in widths[1:-1]]), SKIN, False)
    for index, size in ((4, 19), (7, 23), (10, 15)):  # Light scales
        x, y = limb[index]
        canvas.ellipse(x, y, size * scale, size * scale * 0.8, SKIN_LIGHT, 0, False)
    return canvas.get(), center


def create_shell() -> pygame.Surface:
    """Seen from above, twice bigger than on the screen"""
    canvas = Canvas(440, 520, OUTLINE, 10)
    for side in (-1, 1):  # Tail
        canvas.polygon([(-16, 196), (16, 196), (0, 246)], SKIN)
    outline = []
    for step in range(48):
        angle = 2 * math.pi * step / 48
        narrow = 1 - 0.1 * math.sin(angle)  # Wider near the head
        outline.append((178 * math.cos(angle) * narrow, 206 * math.sin(angle)))
    canvas.polygon(outline, SHELL_RIM)
    for step in range(0, 48, 3):  # Pattern of the border
        x, y = outline[step]
        canvas.line((x * 0.86, y * 0.86), (x * 0.98, y * 0.98), (226, 160, 92), 6)
    canvas.polygon([(x * 0.86, y * 0.87) for x, y in outline], (180, 88, 52), False)

    def scute(points: Points, color, light) -> None:
        x = sum(p[0] for p in points) / len(points)
        y = sum(p[1] for p in points) / len(points)
        for size, tint, up in ((0.92, color, 0), (0.66, light, 7)):
            shape = [(x + (a - x) * size, y + (b - y) * size - up) for a, b in points]
            canvas.polygon(shape, tint, outlined=False)

    centers = (-112, -20, 72)
    for y in centers:
        scute(
            [
                (-34, y - 44),
                (34, y - 44),
                (64, y),
                (34, y + 44),
                (-34, y + 44),
                (-64, y),
            ],
            SHELL,
            SHELL_LIGHT,
        )
    scute([(-32, 120), (32, 120), (48, 150), (0, 178), (-48, 150)], SHELL, SHELL_LIGHT)
    scute([(-32, -160), (32, -160), (0, -180)], SHELL, SHELL_LIGHT)
    for side in (-1, 1):
        for shape in (
            [(40, -160), (78, -150), (128, -92), (118, -66), (70, -66), (40, -112)],
            [(70, -62), (118, -62), (136, -4), (124, 26), (70, 26), (40, -20)],
            [(70, 30), (122, 30), (112, 82), (92, 118), (70, 118), (40, 72)],
            [(40, 120), (88, 122), (54, 158), (50, 146)],
        ):
            scute(
                [(side * x, y) for x, y in shape],
                _mix(SHELL, (200, 84, 70), 0.3),
                _mix(SHELL_LIGHT, SHELL, 0.3),
            )
    shine = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
    box = pygame.Rect(0, 0, 250, 150)
    box.center = canvas._point(-62, -116)
    pygame.draw.ellipse(shine, (255, 255, 255, 46), box)
    canvas.image.blit(pygame.transform.gaussian_blur(shine, 24), (0, 0))
    return canvas.image


def create_head(eyes: str) -> pygame.Surface:
    """Looking up, twice bigger. eyes: open, closed or happy"""
    canvas = Canvas(260, 330, OUTLINE, 10, offset=(0, -12))
    canvas.box(0, 90, 76, 130, SKIN, 34)
    canvas.ellipse(0, -10, 156, 172, SKIN)
    canvas.ellipse(0, 14, 128, 112, SKIN_DARK, outlined=False)
    canvas.ellipse(0, 2, 132, 118, SKIN, outlined=False)
    for x, y, size in ((0, 52, 34), (-30, 38, 24), (30, 38, 24), (0, 84, 26)):
        canvas.ellipse(x, y, size, size * 0.8, SKIN_LIGHT, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 11, -76, 7, 9, SKIN_DARK, outlined=False)
        canvas.ellipse(side * 40, -58, 26, 15, CHEEK, side * 24, outlined=False)
        x, y = side * 52, -14
        canvas.ellipse(x, y, 62, 66, WHITE if eyes == "open" else SKIN)
        if eyes == "open":
            canvas.ellipse(x - side * 1, y - 9, 40, 45, BLACK, outlined=False)
            canvas.ellipse(x - 7, y - 19, 15, 17, WHITE, outlined=False)
            canvas.ellipse(x + 9, y, 8, 9, (150, 190, 255), outlined=False)
        else:
            height = -14 if eyes == "happy" else 12
            arc = [(x - 20 + 4 * i, math.sin(math.pi * i / 10)) for i in range(11)]
            arc = [(a, y + 4 + height * b) for a, b in arc]
            for start, end in zip(arc, arc[1:]):
                canvas.line(start, end, OUTLINE, 9)
                canvas.ellipse(*end, 8, 8, OUTLINE, outlined=False)
    return canvas.image


def create_baby(variant: int, phase: float, happy: bool = False) -> pygame.Surface:
    """Little turtle looking up, twice bigger than on the screen"""
    canvas = Canvas(176, 190, OUTLINE, 7)
    color = BABY_SHELLS[variant % len(BABY_SHELLS)]
    swing = math.sin(2 * math.pi * phase)
    for side in (-1, 1):
        for x, y, width, height, angle in (
            (52, 2 - 10 * swing, 58, 28, 18 + 34 * swing),
            (34, 60, 34, 20, 48 - 22 * swing),
        ):
            canvas.ellipse(side * x, y, width, height, SKIN, -side * angle)
    canvas.polygon([(-8, 66), (8, 66), (0, 86)], SKIN)
    canvas.ellipse(0, 24, 92, 98, _mix(color, WHITE, 0.55))
    canvas.ellipse(0, 24, 74, 80, color, outlined=False)
    light = _mix(color, WHITE, 0.38)
    canvas.polygon(_star(0, 24, 23, 0.55), light, outlined=False)
    for x, y in ((-26, 0), (26, 0), (-26, 46), (26, 46)):
        canvas.ellipse(x, y, 13, 13, light, outlined=False)
    canvas.ellipse(0, -42, 72, 70, SKIN)
    for side in (-1, 1):
        x, y = side * 21, -47
        canvas.ellipse(side * 15, -66, 13, 8, CHEEK, outlined=False)
        if happy:
            canvas.line((x - 11, y + 4), (x, y - 6), OUTLINE, 6)
            canvas.line((x, y - 6), (x + 11, y + 4), OUTLINE, 6)
        else:
            canvas.ellipse(x, y, 29, 31, WHITE, outlined=False)
            canvas.ellipse(x, y - 3, 21, 24, BLACK, outlined=False)
            canvas.ellipse(x - 4, y - 8, 9, 10, WHITE, outlined=False)
    return canvas.image


def create_bubble(size: int) -> pygame.Surface:
    canvas = Canvas(size + 4, size + 4)
    width = max(2, round(size / 22)) * SMOOTHING
    center = canvas.image.get_rect().center
    radius = size * SMOOTHING // 2
    pygame.draw.circle(canvas.image, (190, 240, 255, 46), center, radius)
    inner = pygame.Surface(canvas.image.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(inner, (226, 250, 255, 210), center, radius, width)
    canvas.image.blit(inner, (0, 0))
    x = -0.24 * size
    canvas.ellipse(x, x, size * 0.26, size * 0.14, (255, 255, 255, 235), 42, False)
    canvas.ellipse(-x, -x, size * 0.12, size * 0.07, (255, 255, 255, 170), 42, False)
    return canvas.get()


def create_egg(variant: int) -> pygame.Surface:
    """Already cracked, somebody looks outside"""
    canvas = Canvas(130, 150, OUTLINE, 5)
    color = BABY_SHELLS[variant % len(BABY_SHELLS)]
    canvas.ellipse(0, 4, 92, 116, (255, 248, 230))
    canvas.ellipse(6, 18, 72, 80, (244, 228, 210), outlined=False)
    canvas.ellipse(-3, 8, 74, 92, (255, 248, 230), outlined=False)
    for x, y, size in ((-26, 34, 17), (22, 40, 21), (-4, 50, 13), (34, 12, 12)):
        canvas.ellipse(x, y, size, size, color, outlined=False)
    hole = [(-36, -12), (-20, -2), (-8, -14), (6, -2), (20, -14), (36, -6)]
    hole += [(28, -34), (12, -44), (-10, -46), (-28, -34)]
    canvas.polygon(hole, (70, 60, 104), outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 14, -21, 21, 23, WHITE, outlined=False)
        canvas.ellipse(side * 13, -22, 13, 16, BLACK, outlined=False)
        canvas.ellipse(side * 13 - 3, -26, 6, 6, WHITE, outlined=False)
    return canvas.get()


def create_chest() -> pygame.Surface:
    """Open treasure chest"""
    canvas = Canvas(190, 190, OUTLINE, 5)
    wood, dark, gold = (190, 112, 62), (142, 78, 52), (255, 210, 74)
    canvas.box(0, -36, 142, 66, wood, 26)
    canvas.box(0, -24, 120, 48, (92, 46, 50), 12, outlined=False)
    rng = random.Random(4)
    for index in range(26):
        x = -54 + 108 * (index % 9) / 8 + rng.uniform(-4, 4)
        y = -4 - 15 * (index // 9) + 0.004 * x * x
        canvas.ellipse(x, y, 22, 18, (196, 130, 40), outlined=False)
        canvas.ellipse(x, y - 2, 19, 15, gold, outlined=False)
        canvas.ellipse(x - 2, y - 4, 9, 6, (255, 242, 170), outlined=False)
    for x, y, color in ((-38, -28, (255, 90, 120)), (40, -24, (110, 220, 255))):
        gem = [(x - 13, y), (x - 6, y - 10), (x + 6, y - 10), (x + 13, y), (x, y + 13)]
        canvas.polygon(gem, color)
        canvas.ellipse(x - 3, y - 4, 7, 5, WHITE, outlined=False)
    canvas.box(0, 32, 146, 68, wood, 10)
    canvas.box(0, 52, 138, 20, dark, 6, outlined=False)
    for x in (-54, 54):
        canvas.box(x, 32, 16, 68, gold, 3)
    canvas.box(0, 14, 34, 34, gold, 8)
    canvas.ellipse(0, 12, 10, 10, OUTLINE, outlined=False)
    canvas.box(0, 20, 5, 12, OUTLINE, 2, outlined=False)
    return canvas.get()


# ------------------------------ inhabitants ------------------------------
def create_jelly(variant: int, phase: float) -> pygame.Surface:
    canvas = Canvas(190, 270, OUTLINE, 4, offset=(0, -30))
    color = JELLIES[variant]
    light = _mix(color, WHITE, 0.5)
    beat = math.sin(2 * math.pi * phase)
    width, height = 124 + 14 * beat, 104 - 12 * beat
    for index, x in enumerate((-42, -25, -9, 9, 25, 42)):
        points = []
        length = 128 + 18 * (index % 3) - 12 * beat
        for step in range(15):
            ratio = step / 14
            wave = 9 * ratio * math.sin(5 * ratio - 2 * math.pi * phase + index)
            points.append((x * (1 - 0.15 * ratio * beat) + wave, 14 + length * ratio))
        tint = (light if index % 2 else color) + (215,)
        widths = [(11 if index % 2 else 7) * (1 - 0.7 * i / 14) for i in range(15)]
        canvas.polygon(_tube(points, widths), tint, outlined=False)
    dome = []
    for step in range(25):
        angle = math.pi * step / 24
        dome.append((-width / 2 * math.cos(angle), 16 - height * math.sin(angle)))
    for step in range(1, 6):
        angle = math.pi * step / 6
        dome.append((width / 2 * math.cos(angle), 18 + 9 * (step % 2)))
    canvas.polygon(dome, color)
    canvas.ellipse(0, -18, width * 0.84, height * 0.66, light, outlined=False)
    canvas.ellipse(0, -10, width * 0.84, height * 0.6, color, outlined=False)
    for x, y, size in ((-34, -50, 17), (-16, -66, 11), (38, -46, 12)):
        canvas.ellipse(x, y, size * 1.3, size, WHITE, 30, outlined=False)
    for side in (-1, 1):  # Sleepy and happy
        canvas.ellipse(side * 23, -14, 15, 19, BLACK, outlined=False)
        canvas.ellipse(side * 23 - 2, -18, 6, 7, WHITE, outlined=False)
        canvas.ellipse(side * 39, -2, 17, 10, CHEEK, outlined=False)
    smile = [(-9, -5), (-5, 0), (0, 2), (5, 0), (9, -5)]
    for start, end in zip(smile, smile[1:]):
        canvas.line(start, end, BLACK, 4)
    return canvas.get()


def create_puffer(size: float) -> pygame.Surface:
    """size: 0 = quiet, 1 = round like a balloon"""
    canvas = Canvas(230, 210, OUTLINE, 4)
    yellow, belly = (255, 206, 84), (255, 246, 222)
    width, height = 92 + 72 * size, 74 + 84 * size
    for index in range(18):
        angle = 2 * math.pi * index / 18
        cos, sin = math.cos(angle), math.sin(angle)
        out = 6 + 15 * size
        base = (width / 2 * cos, height / 2 * sin)
        tip = ((width / 2 + out) * cos, (height / 2 + out) * sin)
        side = (-sin * 6, cos * 6)
        canvas.polygon(
            [
                (base[0] + side[0], base[1] + side[1]),
                tip,
                (base[0] - side[0], base[1] - side[1]),
            ],
            (255, 168, 70),
        )
    for side in (-1, 1):
        canvas.ellipse(side * (width / 2 + 10), 6, 34, 26, (255, 150, 80), side * 28)
    canvas.ellipse(0, 0, width, height, yellow)
    canvas.ellipse(0, height * 0.2, width * 0.84, height * 0.56, belly, outlined=False)
    for x, y in ((-0.26, -0.36), (0, -0.42), (0.26, -0.36)):
        canvas.ellipse(x * width, y * height, 15, 10, (232, 150, 60), outlined=False)
    for side in (-1, 1):
        x, y = side * width * 0.24, -height * 0.1
        canvas.ellipse(x, y, 30 + 8 * size, 32 + 8 * size, WHITE)
        canvas.ellipse(x - side * 2, y, 15, 18, BLACK, outlined=False)
        canvas.ellipse(x - side * 2 - 3, y - 5, 6, 7, WHITE, outlined=False)
        canvas.ellipse(side * width * 0.36, height * 0.12, 18, 11, CHEEK, 0, False)
    canvas.ellipse(0, height * 0.16, 14 + 6 * size, 10 + 10 * size, (220, 90, 90))
    return canvas.get()


def create_fish(variant: int) -> pygame.Surface:
    """Looking to the right"""
    body, stripe = FISH[variant]
    canvas = Canvas(76, 50, OUTLINE, 3)
    canvas.polygon([(-16, 0), (-34, -15), (-29, 0), (-34, 15)], stripe)
    canvas.polygon([(-8, -10), (6, -21), (12, -10)], stripe)
    canvas.ellipse(4, 0, 50, 30, body)
    canvas.box(3, 0, 8, 26, stripe, 4, outlined=False)
    canvas.ellipse(6, 5, 12, 7, _mix(body, BLACK, 0.18), 20, outlined=False)
    canvas.ellipse(18, -4, 10, 11, WHITE, outlined=False)
    canvas.ellipse(19, -4, 6, 7, BLACK, outlined=False)
    return canvas.get()


def create_whale() -> pygame.Surface:
    """Giant and kind, with stars on its back. Looking to the right."""
    canvas = Canvas(1060, 470, (22, 26, 76), 6)
    blue, dark, belly = (78, 122, 214), (58, 92, 184), (206, 226, 250)
    fluke = [(-396, -14), (-440, -50), (-470, -96), (-500, -118), (-522, -116)]
    fluke += [(-514, -70), (-496, -30), (-484, -4), (-500, 24), (-520, 62)]
    fluke += [(-524, 92), (-498, 90), (-462, 66), (-430, 32), (-396, 14)]
    canvas.polygon(fluke, blue)
    spine, top, bottom = [], [], []
    for step in range(41):
        ratio = step / 40  # From the tail to the nose
        x = -420 + 900 * ratio
        thick = math.sin(math.pi * min(0.03 + 0.97 * ratio, 1.0) ** 1.75) ** 0.62
        spine.append(x)
        top.append((x, -12 - 132 * thick))
        bottom.append((x, 10 + 142 * thick))
    canvas.polygon(top + bottom[::-1], blue)
    canvas.ellipse(-418, 0, 64, 20, blue, outlined=False)
    lower = [(x, y - 6) for x, y in bottom[14:-1]]
    upper = [
        (x, y - (y - 30) * min(i / 9, 1) ** 0.6 * (1 - 0.35 * (i / len(lower)) ** 6))
        for i, (x, y) in enumerate(lower)
    ]
    canvas.polygon(upper + lower[::-1], belly, outlined=False)
    for index in range(1, 6):  # Grooves of the throat
        points = [
            (x, a[1] + (b[1] - a[1]) * index / 6)
            for x, a, b in zip(spine[20:-3], upper[6:], lower[6:])
        ]
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, (160, 188, 232), 3)
    for index in range(14, 40):  # Light on the back
        x, y = top[index]
        canvas.ellipse(x, y + 16, 34, 12, (110, 156, 238), outlined=False)
    canvas.polygon(_tube([(90, 70), (50, 140), (-24, 186)], (74, 62, 12)), dark)
    rng = random.Random(3)
    for _ in range(46):
        index = rng.randint(6, 36)
        x, y = top[index]
        y = y + rng.uniform(26, 110) * (0.4 + 0.6 * index / 36)
        size = rng.choice((5, 7, 9, 13))
        if y < 6:
            tint = rng.choice(((190, 232, 255), (255, 244, 190)))
            canvas.polygon(_star(x, y, size, 0.4, 4), tint, outlined=False)
    # Gentle face
    canvas.ellipse(330, 8, 42, 46, (40, 60, 140), outlined=False)
    canvas.ellipse(331, 8, 34, 39, WHITE, outlined=False)
    canvas.ellipse(333, 8, 26, 31, BLACK, outlined=False)
    canvas.ellipse(328, 0, 10, 12, WHITE, outlined=False)
    canvas.ellipse(300, 46, 44, 22, (255, 160, 190), outlined=False)
    smile = [
        (368 + 12 * i, 44 - 2.1 * (i - 1) ** 1.8 if i else 44) for i in range(1, 8)
    ]
    for start, end in zip(smile, smile[1:]):
        canvas.line(start, end, (30, 40, 104), 6)
    return canvas.get()


def create_whale_tail() -> pygame.Surface:
    """Out of the water, far away"""
    canvas = Canvas(300, 250, (22, 26, 76), 5)
    blue = (78, 122, 214)
    for side in (-1, 1):
        lobe = [(0, -58), (40, -92), (92, -108), (132, -96), (112, -66), (66, -36)]
        canvas.polygon([(side * x, y) for x, y in lobe + [(0, -20)]], blue)
    canvas.polygon([(-22, -40), (22, -40), (52, 120), (-52, 120)], blue)
    canvas.polygon([(-16, -52), (16, -52), (24, -24), (-24, -24)], blue, False)
    canvas.line((0, -60), (0, 10), (58, 92, 184), 6)
    return canvas.get()


# ------------------------------ landscapes ------------------------------
CORALS = ((255, 110, 130), (255, 170, 70), (236, 110, 220), (255, 224, 110))
LEDGES = {  # rock, light side of the rock, corals
    "reef": ((116, 104, 160), (160, 142, 196), CORALS),
    "kelp": ((56, 112, 112), (90, 154, 136), ((255, 170, 90), (150, 230, 120))),
    "wreck": ((84, 74, 146), (122, 106, 186), ((255, 130, 170), (255, 200, 90))),
    "abyss": ((44, 44, 110), (74, 72, 156), ((90, 230, 240), (200, 120, 255))),
    "plankton": ((34, 54, 110), (56, 92, 150), ((110, 255, 220), (150, 160, 255))),
}


def _branch(canvas: Canvas, rng, x, y, angle, length, width, color, depth=3) -> None:
    """Coral like a small tree: outline first, then the color"""
    limbs = []

    def grow(x, y, angle, length, width, depth):
        end = (x + length * math.cos(angle), y + length * math.sin(angle))
        limbs.append(((x, y), end, width))
        if depth:
            for turn in (-0.5, 0.45):
                turn += rng.uniform(-0.15, 0.15)
                grow(*end, angle + turn, length * 0.74, width * 0.8, depth - 1)

    grow(x, y, angle, length, width, depth)
    light = _mix(color, WHITE, 0.45)
    for tint, extra in ((canvas.outline, 2 * canvas.border), (color, 0)):
        for start, end, width in limbs:
            canvas.line(start, end, tint, width + extra)
            for point in (start, end):
                canvas.ellipse(*point, width + extra, width + extra, tint, 0, False)
    for _, end, width in limbs[-(2**depth) :]:
        canvas.ellipse(*end, width * 0.8, width * 0.8, light, outlined=False)


def _sponge(canvas: Canvas, x, y, color, scale=1.0) -> None:
    """Group of tubes"""
    hole, light = _mix(color, BLACK, 0.5), _mix(color, WHITE, 0.35)
    for dx, height, width in ((-26, 66, 32), (24, 84, 34), (0, 48, 36)):
        height, width = height * scale, width * scale
        center = x + dx * scale
        canvas.box(center, y - height / 2, width, height, color, width / 2.2)
        stripe = (center - width * 0.24, y - height / 2)
        canvas.box(*stripe, 6 * scale, height * 0.6, light, 3, outlined=False)
        canvas.ellipse(center, y - height + 5, width, 16 * scale, light)
        canvas.ellipse(center, y - height + 5, width * 0.66, 9 * scale, hole, 0, False)


def _anemone(canvas: Canvas, x, y, color, scale=1.0) -> None:
    light = _mix(color, WHITE, 0.55)
    for index in (-4, 4, -3, 3, -2, 2, -1, 1, 0):
        angle = math.radians(-90 + 19 * index)
        end = (x + 52 * scale * math.cos(angle), y + 50 * scale * math.sin(angle))
        middle = (
            x + 30 * scale * math.cos(angle * 1.04),
            y + 30 * scale * math.sin(angle * 1.04),
        )
        tentacle = _tube([(x + 3 * index, y), middle, end], [11 * scale] * 3)
        canvas.polygon(tentacle, color)
        canvas.ellipse(*end, 14 * scale, 14 * scale, light)
    canvas.ellipse(x, y, 54 * scale, 26 * scale, _mix(color, BLACK, 0.2))


def _brain(canvas: Canvas, x, y, color, scale=1.0) -> None:
    canvas.ellipse(x, y - 20 * scale, 92 * scale, 70 * scale, color)
    dark = _mix(color, BLACK, 0.25)
    for row in range(-1, 3):
        for column in range(-2, 3):
            px = x + (17 * column + 8 * (row % 2)) * scale
            py = y + (-28 + 14 * row) * scale
            if abs(px - x) < 36 * scale:
                size = (12 * scale, 6 * scale)
                canvas.ellipse(px, py, *size, dark, 20 * (-1) ** column, False)
    shine = (x - 20 * scale, y - 42 * scale, 22 * scale, 10 * scale)
    canvas.ellipse(*shine, _mix(color, WHITE, 0.5), 25, outlined=False)


def create_ledge(zone: str, seed: int) -> pygame.Surface:
    """Rock covered with corals, on the left side of the screen"""
    rng = random.Random(seed)
    rock, light, corals = LEDGES[zone]
    canvas = Canvas(300, 520, OUTLINE, 5, offset=(0, 36))
    left = -150
    shelves = [(-60, 126, 150), (70, 176, 190), (150, 118, 130)]
    for y, width, height in shelves:
        canvas.ellipse(left, y, 2 * width, height, rock)
    for y, width, height in shelves:
        canvas.ellipse(left, y, 2 * width - 8, height - 8, rock, outlined=False)
        canvas.ellipse(
            left, y - height * 0.2, 2 * width - 34, height * 0.5, light, 0, False
        )
        canvas.ellipse(
            left, y - height * 0.1, 2 * width - 44, height * 0.5, rock, 0, False
        )
        for _ in range(4):
            x = left + rng.uniform(14, width * 0.75)
            size = rng.uniform(7, 15)
            spot = (x, y + rng.uniform(-0.1, 0.25) * height, size * 1.4, size)
            canvas.ellipse(*spot, _mix(rock, light, 0.5), outlined=False)

    colors = [*corals, *corals, *corals]  # Different neighbours

    def color():
        return colors.pop(rng.choice((0, 1)))

    _branch(canvas, rng, left + 42, -112, -1.25, 46, 17, color())
    kinds = [_sponge, _anemone, _brain]
    rng.shuffle(kinds)
    kinds[0](canvas, left + 122, 6, color(), 0.95)
    kinds[1](canvas, left + 50, -4, color(), 0.8)
    _branch(canvas, rng, left + 150, 104, -0.7, 28, 12, color(), 2)
    canvas.polygon(_star(left + 78, 86, 27, 0.5), color())
    for index in range(5):
        canvas.ellipse(
            left + 78 + 11 * math.cos(index * 1.257 - 1.57),
            86 + 11 * math.sin(index * 1.257 - 1.57),
            5,
            5,
            WHITE,
            outlined=False,
        )
    return canvas.get()


def create_kelp(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    canvas = Canvas(130, 760, (20, 74, 76), 3)
    stem, leaf = (64, 150, 92), rng.choice(((104, 196, 104), (142, 206, 92)))
    for index in range(17):
        y = 350 - 43 * index
        side = -1 if index % 2 else 1
        size = 1 - 0.4 * index / 17
        shape = [(0, 10), (22, -22), (42, -36), (64, -40), (54, -12), (34, 8), (14, 18)]
        canvas.polygon([(side * a * size, y + b * size) for a, b in shape], leaf)
        canvas.line(
            (0, y + 4), (side * 42 * size, y - 24 * size), _mix(leaf, stem, 0.6), 3
        )
        canvas.ellipse(side * 7, y + 8, 14, 17, (226, 214, 110))
    canvas.line((0, 380), (0, -352), canvas.outline, 12)
    canvas.line((0, 380), (0, -350), stem, 7)
    return canvas.get()


def create_wreck() -> pygame.Surface:
    """Old sunken ship lying on a rock, with lights in the windows"""
    canvas = Canvas(720, 620, (36, 30, 74), 6)
    wood, dark, light = (150, 98, 84), (108, 70, 78), (190, 132, 100)
    sail = (206, 196, 214)
    rocks = ((-230, 216, 300, 130), (200, 220, 330, 150), (0, 236, 640, 160))
    for grow in (0, -14):
        for x, y, width, height in rocks:
            canvas.ellipse(
                x, y, width + grow, height + grow, (74, 68, 140), 0, not grow
            )
    for x, y, width, height in rocks:
        size = width - 40, height * 0.5
        canvas.ellipse(x, y - height * 0.16, *size, (98, 88, 168), outlined=False)
    ship = Canvas(720, 620, canvas.outline, 6)
    for x, top, width in ((-96, -250, 190), (96, -206, 150)):
        ship.box(x, top / 2 + 20, 20, -top + 40, dark, 6)
        ship.box(x, top + 26, width, 12, dark, 5)
        shape = [(x - width / 2 + 10, top + 34), (x + width / 2 - 10, top + 34)]
        bottom = top + 150
        shape += [(x + width / 2 - 2, bottom - 26), (x + width * 0.3, bottom - 50)]
        shape += [(x + width * 0.14, bottom), (x - width * 0.1, bottom - 30)]
        shape += [(x - width * 0.26, bottom + 8), (x - width / 2, bottom - 18)]
        ship.polygon(shape, sail)
        ship.box(x - width * 0.18, top + 66, 30, 30, (164, 150, 190), 5, False)
    ship.polygon([(-96, -252), (-40, -270), (-96, -292)], (255, 120, 130))
    hull = [(-250, -14), (-186, 26), (150, 26), (176, -40), (262, -52)]
    hull += [(238, 70), (196, 148), (-150, 148), (-214, 90)]
    ship.polygon(hull, wood)
    ship.polygon([(-226, 62), (246, 40), (196, 148), (-150, 148)], dark, False)
    for y in (48, 76, 104, 130):
        half = 226 - 0.5 * (y - 40)
        ship.line((-half, y), (half, y - 6), canvas.outline, 3)
    ship.box(206, -30, 92, 16, light, 6)
    ship.line((-250, -14), (-340, -70), canvas.outline, 20)
    ship.line((-250, -14), (-336, -67), light, 11)
    for x in (-130, -62, 6, 74):
        ship.ellipse(x, 62, 38, 38, light)
        ship.ellipse(x, 62, 25, 25, (255, 230, 130), outlined=False)
        ship.ellipse(x - 5, 57, 9, 7, WHITE, outlined=False)
    ship.polygon([(112, 104), (140, 90), (172, 108), (150, 132), (122, 130)], BLACK)
    for side in (-1, 1):  # Somebody lives in the hole
        ship.ellipse(143 + side * 10, 110, 14, 15, WHITE, outlined=False)
        ship.ellipse(143 + side * 9, 110, 7, 9, BLACK, outlined=False)
    turned = pygame.transform.rotozoom(ship.image, 9, 1.0)
    canvas.image.blit(turned, turned.get_rect(center=canvas._point(0, 20)))
    rng = random.Random(8)
    for x in (-280, 238, 296):
        _branch(canvas, rng, x, 200, -1.5, 40, 14, (255, 130, 170))
    _sponge(canvas, -180, 246, (255, 190, 90))
    _anemone(canvas, 120, 250, (150, 220, 255))
    return canvas.get()


def create_sea_floor() -> pygame.Surface:
    """Where the journey starts"""
    canvas = Canvas(720, 480, OUTLINE, 5)
    sand, shade = (252, 226, 170), (230, 190, 138)
    rng = random.Random(5)
    rock, light, _ = LEDGES["reef"]
    for side, height in ((-1, 300), (1, 240)):
        canvas.ellipse(side * 330, 120, 300, height, rock)
        canvas.ellipse(side * 335, 80, 240, height * 0.6, light, outlined=False)
        canvas.ellipse(side * 335, 104, 236, height * 0.62, rock, outlined=False)
    _branch(canvas, rng, -290, -16, -1.35, 62, 20, CORALS[0])
    _branch(canvas, rng, 312, 10, -1.75, 52, 18, CORALS[2])
    _sponge(canvas, -226, 96, CORALS[1], 1.15)
    _anemone(canvas, 240, 90, (150, 230, 210), 1.1)
    canvas.ellipse(0, 216, 900, 200, sand)
    canvas.ellipse(0, 236, 860, 170, shade, outlined=False)
    canvas.ellipse(0, 246, 850, 172, sand, outlined=False)
    for _ in range(40):
        x, y = rng.uniform(-340, 340), rng.uniform(150, 236)
        canvas.ellipse(x, y, 9, 5, shade, outlined=False)
    for x, y, size, color in (
        (-120, 164, 32, CORALS[1]),
        (150, 196, 26, CORALS[0]),
        (40, 156, 18, CORALS[3]),
    ):
        canvas.polygon(_star(x, y, size, 0.5), color)
    for x, y in ((-250, 190), (276, 178)):
        fan = [(x, y + 20)] + [
            (x + 30 * math.cos(a / 8 * math.pi), y - 26 * math.sin(a / 8 * math.pi))
            for a in range(9)
        ]
        canvas.polygon(fan, (255, 196, 210))
        for a in range(1, 8):
            end = (
                x + 24 * math.cos(a / 8 * math.pi),
                y - 21 * math.sin(a / 8 * math.pi),
            )
            canvas.line((x, y + 15), end, (236, 150, 176), 3)
    return canvas.get()


WATER = (  # From the surface to the bottom
    (46, 132, 160),
    (28, 96, 142),
    (16, 62, 116),
    (14, 42, 96),
    (20, 32, 92),
    (28, 30, 100),
    (52, 48, 136),
    (88, 82, 172),
    (72, 124, 180),
    (50, 148, 158),
    (62, 172, 158),
    (74, 192, 190),
    (88, 208, 220),
    (76, 194, 216),
    (64, 178, 208),
)


def create_water(width: int, height: int, zoom: float) -> pygame.Surface:
    """Whole journey from the coral reef (bottom) to the surface (top)"""
    water = vertical_gradient(width, height, WATER)
    rng = random.Random(1)
    # Far rocks and algae, in the color of the water
    small = pygame.Surface((width // 2, height // 2), pygame.SRCALPHA)
    wide, high = small.get_size()
    unit = zoom / 2
    for index in range(34):
        y = high * (index + rng.random()) / 34
        level = y / high
        if level < 0.06:
            continue
        side = rng.choice((-1, 1))
        edge = 0 if side < 0 else wide
        tint = (10, 30, 80, 44) if level < 0.6 else (10, 70, 110, 40)
        for _ in range(4):
            size = rng.uniform(150, 330) * unit
            rect = pygame.Rect(0, 0, size * 1.3, size)
            rect.center = (edge, y + rng.uniform(-150, 150) * unit)
            pygame.draw.ellipse(small, tint, rect)
        if 0.55 < level < 0.72:  # Forest
            for _ in range(5):
                x = rng.uniform(0, wide)
                length = rng.uniform(300, 600) * unit
                points = [
                    (x + 10 * unit * math.sin(i * 0.9), y - length * i / 12)
                    for i in range(13)
                ]
                sizes = [(20 + 14 * (i % 2)) * unit for i in range(13)]
                pygame.draw.polygon(small, (16, 90, 100, 46), _tube(points, sizes))
    small = pygame.transform.gaussian_blur(small, max(1, round(5 * zoom)))
    water.blit(pygame.transform.smoothscale(small, (width, height)), (0, 0))
    return water.convert()


def create_ray(width: int, height: int, color) -> pygame.Surface:
    """Beam of light coming from the top, a bit inclined"""
    image = pygame.Surface((width // 4, height // 4), pygame.SRCALPHA)
    wide, high = image.get_size()
    for row in range(high):
        ratio = row / high
        light = 46 * math.sin(math.pi * min(ratio + 0.12, 1.0)) ** 1.2
        center = wide * (0.72 - 0.44 * ratio)
        half = wide * (0.09 + 0.13 * ratio)
        for x in range(int(center - half), int(center + half) + 1):
            edge = 1 - min(abs(x - center) / half, 1.0) ** 2
            image.set_at((x, row), (*color, int(light * edge)))
    return pygame.transform.smoothscale(image, (width, height)).convert_alpha()


def create_sky(width: int, height: int, zoom: float) -> pygame.Surface:
    """Night above the sea, with a big moon"""
    colors = [
        (18, 20, 66),
        (38, 34, 98),
        (82, 56, 136),
        (150, 92, 160),
        (232, 150, 160),
    ]
    sky = vertical_gradient(width, height, colors)
    rng = random.Random(6)
    for _ in range(110):
        x, y = rng.uniform(0, width), height * rng.random() ** 1.4 * 0.8
        size = rng.choice((1.2, 1.6, 2.2, 3.2)) * zoom
        pygame.draw.circle(sky, (236, 236, 255), (x, y), size)
    moon = (width * 0.5, height * 0.34)
    glow = create_glow((120, 110, 130), round(620 * zoom))
    sky.blit(glow, glow.get_rect(center=moon), special_flags=pygame.BLEND_RGB_ADD)
    canvas = Canvas(240, 240, border=0)
    canvas.ellipse(0, 0, 214, 214, (255, 244, 206), outlined=False)
    for x, y, size in ((-44, -36, 42), (40, -58, 24), (52, 26, 48), (-22, 50, 30)):
        canvas.ellipse(x, y, size, size, (246, 224, 176), outlined=False)
    for side in (-1, 1):  # It sleeps
        arc = [
            (side * 34 - 14 + 4 * i, 7 * math.sin(math.pi * i / 7)) for i in range(8)
        ]
        for start, end in zip(arc, arc[1:]):
            canvas.line(start, end, (196, 150, 120), 5)
        canvas.ellipse(side * 56, 18, 24, 14, (255, 196, 176), outlined=False)
    smile = [(-16 + 4 * i, 24 + 9 * math.sin(math.pi * i / 8)) for i in range(9)]
    for start, end in zip(smile, smile[1:]):
        canvas.line(start, end, (196, 150, 120), 5)
    image = resized(canvas.get(), zoom)
    sky.blit(image, image.get_rect(center=moon))
    for x, size in ((0.1, 190), (0.24, 120), (0.93, 220)):  # Islands
        box = pygame.Rect(0, 0, size * 1.5 * zoom, size * zoom)
        box.center = (x * width, height + 6 * zoom)
        pygame.draw.ellipse(sky, (88, 60, 128), box)
    return sky.convert()

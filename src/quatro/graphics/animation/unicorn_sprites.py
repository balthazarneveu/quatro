"""Images of the unicorn and of the Rainbow World."""

import math
import random
from collections import OrderedDict
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.canvas import Canvas, vertical_gradient

RAINBOW = (
    (255, 92, 124),
    (255, 158, 84),
    (255, 222, 92),
    (122, 222, 130),
    (94, 200, 250),
    (124, 140, 255),
    (206, 126, 250),
)
WHITE = (255, 255, 255)
COAT, SHADE, DEEP_SHADE = (255, 252, 255), (232, 218, 248), (208, 190, 236)
OUTLINE = (112, 76, 150)
PINK, GOLD, DARK = (255, 158, 190), (255, 208, 84), (74, 46, 106)
Points = List[Tuple[float, float]]
GALLOP_PHASES, FLIGHT_PHASES = 10, 6
UNICORN_SIZE = (320, 470)
UNICORN_GROUND = 196  # Of the hooves
UNICORN_CENTER = UNICORN_SIZE[1] - UNICORN_GROUND - 20  # From the top of the image
HAIR_STEPS = 20  # Between two points of a lock


def mix(color: Sequence[float], other: Sequence[float], ratio: float) -> tuple:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def smooth_curve(points: Sequence, steps: int = 8, closed: bool = False) -> Points:
    """Goes through all the points (Catmull-Rom)"""
    vectors = [pygame.Vector2(point) for point in points]
    if closed:
        vectors = [vectors[-1]] + vectors + vectors[:2]
    else:
        vectors = [vectors[0]] + vectors + [vectors[-1]]
    curve = []
    for a, b, c, d in zip(vectors, vectors[1:], vectors[2:], vectors[3:]):
        for step in range(steps):
            t = step / steps
            point = 2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2
            point += (3 * b - a - 3 * c + d) * t**3
            curve.append((point.x / 2, point.y / 2))
    if not closed:
        curve.append(tuple(vectors[-1]))
    return curve


def draw_stroke(canvas: Canvas, points: Points, color, width: float) -> None:
    """Line with round corners"""
    for start, end in zip(points, points[1:]):
        canvas.line(start, end, color, width)
    for x, y in points:
        canvas.ellipse(x, y, width, width, color, outlined=False)


def draw_locks(
    canvas: Canvas, locks: Sequence[Points], width: float, colors=RAINBOW
) -> None:
    """Locks of hair side by side, thinner at the end"""
    for grow in (canvas.border, 0):
        for index, points in enumerate(locks):
            color = colors[index % len(colors)] if grow == 0 else canvas.outline
            last = len(points) - 1
            for step, (x, y) in enumerate(points):
                ratio = step / last
                size = width * (0.72 + 0.5 * math.sin(math.pi * ratio) - 0.5 * ratio)
                size = max(size, 2) + 2 * grow
                canvas.ellipse(x, y, size, size, color, outlined=False)
    for index, points in enumerate(locks):  # Shine
        light = mix(colors[index % len(colors)], WHITE, 0.45)
        shine = [(x - width * 0.16, y) for x, y in points]
        draw_stroke(canvas, shine[len(points) // 9 : len(points) // 2], light, 3.5)


def _draw_leg(canvas, hip, knee, hoof, color, width, hoof_color=GOLD) -> None:
    for grow, tint in ((canvas.border, canvas.outline), (0, color)):
        points = smooth_curve((hip, knee, hoof), 16)
        for index, (x, y) in enumerate(points):
            size = width * (1.25 - 0.45 * index / len(points)) + 2 * grow
            canvas.ellipse(x, y, size, size, tint, outlined=False)
    x, y = hoof
    canvas.box(x, y + 7, width * 1.15, 17, hoof_color, 7)
    canvas.box(x - 4, y + 3, width * 0.5, 4, (255, 240, 180), 2, outlined=False)


def _draw_heart(canvas: Canvas, x: float, y: float, size: float, color) -> None:
    half = size / 2
    for side in (-1, 1):
        canvas.ellipse(x + side * half * 0.5, y, size * 0.58, half * 1.1, color, 0, 0)
    points = [(x - half, y + 1), (x + half, y + 1), (x, y + size * 0.72)]
    canvas.polygon(points, color, outlined=False)


def _draw_head(canvas: Canvas, y: float, wave: float, colors) -> None:
    """Seen from behind, looking a bit to the left"""
    # Far ear, then the head
    canvas.polygon([(-36, y - 32), (-26, y - 78), (-6, y - 42)], COAT)
    canvas.polygon([(-29, y - 42), (-25, y - 66), (-14, y - 44)], PINK, outlined=False)
    canvas.ellipse(-2, y, 96, 98, COAT)
    canvas.ellipse(-48, y + 20, 60, 46, COAT)
    canvas.ellipse(-26, y + 6, 66, 68, COAT, outlined=False)
    canvas.ellipse(-56, y + 24, 42, 34, (255, 226, 236), outlined=False)
    canvas.ellipse(-68, y + 18, 6, 8, (226, 130, 170), outlined=False)
    canvas.ellipse(-22, y + 24, 22, 14, (255, 190, 212), outlined=False)
    smile = smooth_curve([(-66, y + 32), (-54, y + 37), (-42, y + 33)], 6)
    draw_stroke(canvas, smile, (206, 96, 146), 3)
    canvas.ellipse(-30, y - 2, 18, 25, DARK, outlined=False)
    canvas.ellipse(-33, y - 7, 8, 9, WHITE, outlined=False)
    canvas.ellipse(-27, y + 5, 5, 5, (190, 150, 240), outlined=False)
    for dx, dy in ((-46, -10), (-45, -17), (-39, -22)):  # Eyelashes
        canvas.line((-35, y - 9), (dx, y + dy), DARK, 3)
    # Horn
    tip, left, right = (-26, y - 128), (-18, y - 44), (10, y - 44)
    canvas.polygon([left, tip, right], GOLD)
    for ratio in (0.15, 0.38, 0.6, 0.8):
        start = mix_points(left, tip, ratio)
        end = mix_points(right, tip, ratio + 0.1)
        canvas.line(start, end, (255, 244, 190), 5 * (1.1 - ratio) + 1)
    canvas.polygon([(20, y - 36), (36, y - 82), (48, y - 24)], COAT)
    canvas.polygon([(28, y - 42), (36, y - 68), (42, y - 34)], PINK, outlined=False)
    # The mane falls on the back, and flies to the right
    locks = []
    for index in range(len(colors)):
        side = index - 2
        x = 2 + side * 9
        lift = math.sin(wave - index * 0.5)
        locks.append(
            smooth_curve(
                [
                    (-12 + index * 5, y - 50 + abs(index - 2) * 2),
                    (x + 14, y - 20),
                    (x + 20 + 4 * lift, y + 40),
                    (x + 12 + 12 * lift, y + 92),
                    (x + 30 + 20 * math.sin(wave - 1 - index * 0.5), y + 136),
                ],
                HAIR_STEPS,
            )
        )
    draw_locks(canvas, locks, 19, colors)
    fringe = [
        smooth_curve([(-4, y - 52), (-22, y - 46), (-36 + 9 * i, y - 26 + 5 * i)], 12)
        for i in range(2)
    ]
    draw_locks(canvas, fringe, 15, colors[3:5] + colors[:1])


def mix_points(start, end, ratio: float) -> Tuple[float, float]:
    return tuple(pygame.Vector2(start).lerp(end, min(ratio, 1.0)))


def create_unicorn(phase: float, flying: bool, coat=COAT, colors=RAINBOW):
    """Seen from behind.

    Args:
        phase: 0 to 1, of the gallop, or of the waves of the hair when flying
    """
    shift = UNICORN_CENTER - UNICORN_SIZE[1] / 2
    canvas = Canvas(*UNICORN_SIZE, outline=OUTLINE, offset=(0, shift))
    angle = 2 * math.pi * phase
    bob = -6 * math.sin(angle) if flying else -14 * math.sin(angle)
    legs = []
    for front in (True, False):
        for side in (-1, 1):
            if flying:
                swing = 5 * math.sin(angle + side)
                x, lift = side * (54 if front else 36), (78 if front else 26) + swing
                knee = (side * (64 if front else 46), 96 - lift / 3)
            else:
                shift = angle + (0 if front else math.pi * 0.9) + side * 0.45
                lift = 52 * max(0.0, math.sin(shift))
                x = side * (46 if front else 40) + side * 7 * math.cos(shift)
                knee = (x + side * lift * 0.28, 120 - lift * 0.3 + bob)
            hoof = (x, UNICORN_GROUND - 16 - lift)
            hip = (side * (34 if front else 42), 64 + bob)
            legs.append((hip, knee, hoof))
    for leg in legs[:2]:
        _draw_leg(canvas, *leg, SHADE, 27, (232, 178, 84))
    neck = [(-46, 40 + bob), (50, 40 + bob), (32, -72 + bob), (-24, -72 + bob)]
    canvas.polygon(neck, coat)
    canvas.ellipse(0, 14 + bob, 132, 116, coat)
    _draw_head(canvas, -92 + 1.3 * bob, angle, colors)
    for leg in legs[2:]:
        _draw_leg(canvas, *leg, coat, 34)
    canvas.ellipse(0, 50 + bob, 156, 140, SHADE)
    canvas.ellipse(0, 42 + bob, 150, 122, coat, outlined=False)
    for side in (-1, 1):
        _draw_heart(canvas, side * 54, 34 + bob, 24, PINK)
    # The tail waves from one side to the other
    locks = []
    for index in range(len(colors)):
        offset = index - (len(colors) - 1) / 2
        wave = math.sin(angle - 1 - index * 0.25)
        end = math.sin(angle - 2.4 - index * 0.25)
        if flying:
            tail = [(0, -2), (offset * 9, 34), (offset * 14 + 8 * wave, 84)]
            tail.append((offset * 21 + 24 * end, 150 + 6 * wave))
        else:
            tail = [(0, -4), (offset * 8, 26), (offset * 11 + 12 * wave, 74)]
            tail.append((offset * 13 + 24 * end, 132 - abs(offset) * 5 + 8 * wave))
        locks.append(smooth_curve([(x, y + bob) for x, y in tail], HAIR_STEPS))
    order = sorted(range(len(locks)), key=lambda i: -abs(i - 3))
    draw_locks(canvas, [locks[i] for i in order], 23, [colors[i] for i in order])
    _draw_heart(canvas, 0, 4 + bob, 26, GOLD)  # Bow
    return canvas.get()


WING_SIZE = (300, 450)
WING_PHASES = 8


def create_wing(ratio: float) -> pygame.Surface:
    """Right wing, made of light. Attached to the middle of the left side of the image.

    Args:
        ratio: 0 = down, 1 = up
    """
    canvas = create_soft_canvas(*WING_SIZE, offset=(-WING_SIZE[0] / 2, 0))
    start = -22 + 62 * ratio
    feathers = ((262, 0), (250, 15), (222, 30), (184, 45), (140, 60))
    tints = ((255, 190, 236), (226, 196, 255), (180, 214, 255), (184, 250, 240), WHITE)
    for grow, alpha in ((26, 34), (14, 60), (5, 130), (0, 255)):
        for (length, angle), tint in zip(feathers, tints):
            turn = math.radians(start - angle * 1.05 + 12)
            x, y = math.cos(turn) * length / 2, -math.sin(turn) * length / 2
            color = (*(WHITE if grow else tint), alpha)
            _paint_ellipse(canvas, x, y, length + grow, 52 + grow, color, turn)
            if grow == 0:
                light = (*mix(tint, WHITE, 0.6), 255)
                _paint_ellipse(
                    canvas, x * 0.94, y * 0.94, length * 0.8, 24, light, turn
                )
    return canvas.get()


def _paint_ellipse(canvas, x, y, width, height, color, turn) -> None:
    canvas.ellipse(x, y, width, height, color, math.degrees(turn), outlined=False)


# Landscape. Soft shapes, without outlines


def create_soft_canvas(width: int, height: int, color=WHITE, **kwargs) -> Canvas:
    """The transparent pixels have a color: no dark border when the image is reduced"""
    canvas = Canvas(width, height, **kwargs)
    canvas.image.fill((*color, 0))
    return canvas


def create_cloud(
    width: int, tint: Sequence[int], shade: Sequence[int], seed: int, face=False
) -> pygame.Surface:
    """Flat at the bottom, lit from above"""
    generator = random.Random(seed)
    height = int(width * 0.52)
    canvas = create_soft_canvas(width, height, shade)
    puffs = []
    for index in range(7):
        ratio = index / 6
        bump = math.sin(math.pi * (0.12 + 0.76 * ratio))
        radius = width * (0.1 + 0.11 * bump) * generator.uniform(0.9, 1.1)
        x = (ratio - 0.5) * width * 0.66
        y = height * 0.28 - bump * height * 0.3 * generator.uniform(0.7, 1.1)
        puffs.append((x, y, radius))
    layers = (
        (1.0, 0.0, mix(shade, tint, 0.0)),
        (0.9, -0.1, mix(shade, tint, 0.45)),
        (0.76, -0.22, mix(shade, tint, 0.8)),
        (0.52, -0.36, mix(tint, WHITE, 0.5)),
    )
    for size, shift, color in layers:
        for x, y, radius in puffs:
            y = min(y, height * 0.5 - radius)
            diameter = 2 * radius * size
            canvas.ellipse(
                x, y + shift * radius, diameter, diameter, color, outlined=False
            )
    if face:
        draw_face(canvas, 0, height * 0.02, width / 260)
    return canvas.get()


def draw_face(canvas: Canvas, x: float, y: float, scale: float, color=DARK) -> None:
    """Happy"""
    for side in (-1, 1):
        canvas.ellipse(x + side * 30 * scale, y, 13 * scale, 19 * scale, color, 0, 0)
        light = 5.5 * scale
        canvas.ellipse(
            x + side * 30 * scale - 2 * scale, y - 4 * scale, light, light, WHITE, 0, 0
        )
        cheek = x + side * 48 * scale, y + 14 * scale
        canvas.ellipse(*cheek, 22 * scale, 13 * scale, PINK, outlined=False)
    points = [(x - 13 * scale, y + 9 * scale), (x, y + 19 * scale)]
    points = smooth_curve(points + [(x + 13 * scale, y + 9 * scale)], 6)
    draw_stroke(canvas, points, color, 5 * scale)


def create_heart(size: int = 110) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, outline=WHITE, border=5)
    shape = []
    for step in range(40):
        t = 2 * math.pi * step / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
        shape.append((x * size / 39, -(y - math.cos(4 * t)) * size / 39))
    canvas.polygon(shape, (255, 92, 150))
    canvas.ellipse(
        -size * 0.2, -size * 0.16, size * 0.24, size * 0.16, (255, 190, 214), 35, False
    )
    return canvas.get()


def star_points(radius: float, inner: float = 0.5) -> Points:
    points = []
    for step in range(10):
        length = radius if step % 2 == 0 else radius * inner
        angle = math.pi * step / 5
        points.append((length * math.sin(angle), -length * math.cos(angle)))
    return points


def create_star(size: int = 110, color=(255, 222, 84), edge=WHITE) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, outline=edge, border=size // 20)
    points = [(x, y + size * 0.03) for x, y in star_points(size * 0.42, 0.54)]
    canvas.polygon(points, color)
    inside = [(x * 0.55, y * 0.55 - size * 0.02) for x, y in points]
    canvas.polygon(inside, mix(color, WHITE, 0.5), outlined=False)
    return canvas.get()


def create_twinkle(size: int, color: Sequence[int]) -> pygame.Surface:
    """Thin star with four branches"""
    canvas = create_soft_canvas(size, size)
    half = size / 2
    for radius, tint in ((half, color), (half * 0.6, mix(color, WHITE, 0.7))):
        points = []
        for step in range(8):
            length = radius if step % 2 == 0 else radius * 0.26
            angle = math.pi * step / 4
            points.append((length * math.sin(angle), length * math.cos(angle)))
        canvas.polygon(points, tint, outlined=False)
    return canvas.get()


def create_ring() -> pygame.Surface:
    """Door of light in the sky: stars around a golden circle"""
    canvas = create_soft_canvas(460, 460)
    for radius, color in (
        (206, (255, 255, 255, 60)),
        (196, (255, 240, 180, 255)),
        (184, (255, 206, 84, 255)),
        (172, (255, 246, 214, 255)),
        (162, (255, 255, 255, 50)),
        (150, (255, 255, 255, 0)),
    ):
        canvas.ellipse(0, 0, 2 * radius, 2 * radius, color, outlined=False)
    for index in range(14):
        angle = 2 * math.pi * index / 14
        x, y = 184 * math.sin(angle), -184 * math.cos(angle)
        color = RAINBOW[index % 7]
        for size, tint in ((1.25, WHITE), (1.0, color)):
            points = [(x + a * size, y + b * size) for a, b in star_points(27, 0.55)]
            canvas.polygon(points, tint, outlined=False)
    return canvas.get()


def _draw_castle(canvas: Canvas, x: float, y: float, scale: float, lit: bool) -> None:
    """The bottom is at y"""
    wall, side = (255, 240, 250), (232, 206, 240)
    window = (255, 226, 130) if lit else (150, 130, 214)
    towers = (
        (-62, 30, 100, (255, 140, 180)),
        (62, 30, 100, (120, 200, 250)),
        (-32, 34, 146, (170, 140, 250)),
        (34, 34, 130, (255, 190, 100)),
        (0, 44, 180, (255, 110, 160)),
    )
    for dx, width, height, roof in towers:
        cx, w, h = x + dx * scale, width * scale, height * scale
        canvas.box(cx, y - h / 2, w, h, wall, 3, outlined=False)
        canvas.box(cx + w * 0.3, y - h / 2, w * 0.4, h, side, 3, outlined=False)
        peak = y - h - w * 1.35
        canvas.polygon(
            [(cx - w * 0.72, y - h), (cx, peak), (cx + w * 0.72, y - h)], roof, False
        )
        light = [(cx - w * 0.72, y - h), (cx, peak), (cx - w * 0.1, y - h)]
        canvas.polygon(light, mix(roof, WHITE, 0.35), False)
        canvas.ellipse(cx, peak, 7 * scale, 7 * scale, GOLD, outlined=False)
        flag = [(cx, peak - 14 * scale), (cx + 18 * scale, peak - 8 * scale)]
        canvas.polygon(flag + [(cx, peak - 2 * scale)], GOLD, False)
        canvas.ellipse(cx, y - h * 0.72, w * 0.34, w * 0.5, window, outlined=False)
    canvas.box(x, y - 28 * scale, 128 * scale, 56 * scale, wall, 4, outlined=False)
    for index in range(6):
        cx = x + (index - 2.5) * 23 * scale
        canvas.box(cx, y - 58 * scale, 13 * scale, 12 * scale, wall, 2, outlined=False)
    door = (x, y - 18 * scale, 34 * scale, 46 * scale)
    canvas.ellipse(*door, (180, 120, 210), outlined=False)
    canvas.box(x, y - 8 * scale, 34 * scale, 18 * scale, (180, 120, 210), 1, False)
    for dx in (-40, 40):
        cx, size = x + dx * scale, 15 * scale
        canvas.ellipse(cx, y - 30 * scale, size, size * 1.3, window, outlined=False)


def _draw_island(canvas: Canvas, width: float, y: float, rock, grass) -> None:
    """Floating piece of land. y: of the top"""
    half = width / 2
    under = [(-half * 0.96, y), (-half * 0.7, y + width * 0.17)]
    under += [(-half * 0.34, y + width * 0.25), (-half * 0.08, y + width * 0.46)]
    under += [(half * 0.3, y + width * 0.27), (half * 0.66, y + width * 0.2)]
    under.append((half * 0.96, y))
    canvas.polygon(under, rock, outlined=False)
    lights = [(-half * 0.96, y), (-half * 0.7, y + width * 0.17)]
    lights += [(-half * 0.34, y + width * 0.25), (-half * 0.3, y)]
    canvas.polygon(lights, mix(rock, WHITE, 0.25), outlined=False)
    canvas.ellipse(0, y, width, width * 0.17, mix(grass, rock, 0.35), outlined=False)
    canvas.ellipse(0, y - 4, width, width * 0.14, grass, outlined=False)
    canvas.ellipse(
        -half * 0.2, y - 7, width * 0.6, width * 0.07, mix(grass, WHITE, 0.3), 0, False
    )


def create_castle_island(lit: bool) -> pygame.Surface:
    canvas = create_soft_canvas(420, 520)
    _draw_island(canvas, 370, 92, (176, 140, 206), (150, 226, 190))
    _draw_castle(canvas, 0, 92, 1.5, lit)
    for x in (-150, -126, 132, 154):
        _draw_round_tree(canvas, x, 96, 0.5, (255, 160, 200))
    return canvas.get()


def create_castle() -> pygame.Surface:
    """At the end of the road"""
    canvas = create_soft_canvas(560, 660)
    _draw_castle(canvas, 0, 320, 2.7, True)
    return canvas.get()


def _draw_round_tree(canvas, x, y, scale, color) -> None:
    """Like candy floss"""
    canvas.box(x, y - 26 * scale, 11 * scale, 60 * scale, (214, 170, 200), 4, False)
    for dx, dy, size in ((-20, -66, 48), (20, -66, 48), (0, -88, 58), (0, -62, 44)):
        canvas.ellipse(
            x + dx * scale, y + dy * scale, size * scale, size * scale, color, 0, 0
        )
    light = mix(color, WHITE, 0.45)
    for dx, dy, size in ((-22, -74, 26), (-5, -98, 32)):
        canvas.ellipse(
            x + dx * scale, y + dy * scale, size * scale, size * scale, light, 0, 0
        )


def create_waterfall_island() -> pygame.Surface:
    """A waterfall of light with the colors of the rainbow"""
    canvas = create_soft_canvas(420, 560)
    top = -96
    _draw_island(canvas, 360, top, (160, 146, 216), (160, 232, 190))
    steps = 60
    for index, color in enumerate(RAINBOW):
        x = 26 + (index - 3) * 15
        canvas.ellipse(x, top + 12, 16, 26, mix(color, WHITE, 0.2), outlined=False)
        for step in range(steps):
            ratio = step / steps
            alpha = int(255 * min(1.0, 2 * (1 - ratio)))
            tint = (*mix(color, WHITE, 0.2 + 0.4 * ratio), alpha)
            y = top + 15 + ratio * 350
            rect = canvas._rect(x + 5 * ratio * (index - 3), y, 17, 6, 0)
            canvas.image.fill(tint, rect)
    _draw_round_tree(canvas, -104, top + 4, 1.35, (255, 170, 206))
    _draw_round_tree(canvas, -50, top - 4, 0.9, (190, 170, 255))
    _draw_round_tree(canvas, 126, top + 2, 1.05, (255, 206, 130))
    return canvas.get()


def create_lollipop(index: int) -> pygame.Surface:
    """Candy tree on its small cloud"""
    canvas = create_soft_canvas(190, 330)
    colors = (RAINBOW[0], WHITE), (RAINBOW[4], WHITE), (RAINBOW[6], (255, 230, 150))
    main, other = colors[index]
    canvas.box(0, 60, 15, 190, WHITE, 6, outlined=False)
    for step in range(7):
        canvas.box(0, -20 + step * 27, 15, 11, mix(main, WHITE, 0.2), 0, False)
    canvas.ellipse(0, -72, 168, 168, mix(main, DARK, 0.12), outlined=False)
    for arm in range(8):  # Swirl
        for step in range(30):
            ratio = step / 30
            angle = 2 * math.pi * arm / 8 + 2.2 * ratio
            radius = 76 * ratio
            x, y = radius * math.cos(angle), -72 + radius * math.sin(angle)
            size = 5 + 31 * ratio
            canvas.ellipse(x, y, size, size, main if arm % 2 else other, 0, False)
    canvas.ellipse(-30, -108, 46, 28, mix(other, WHITE, 0.6), 35, False)
    for x, size in ((-44, 62), (42, 66), (0, 78)):
        canvas.ellipse(x, 136, size, 46, (244, 232, 252), outlined=False)
        canvas.ellipse(x - 3, 130, size * 0.8, 32, WHITE, outlined=False)
    return canvas.get()


def create_crystals() -> pygame.Surface:
    """Shining at night"""
    canvas = create_soft_canvas(230, 250)
    shapes = (
        (-62, 120, 24, (255, 130, 210)),
        (62, 138, 26, (110, 230, 240)),
        (0, 196, 36, (176, 150, 255)),
    )
    for x, height, half, color in shapes:
        bottom, top = 104, 104 - height
        lean = x * 0.3
        left = [(x - half, bottom), (x - half + lean, top + 34), (x + lean, top)]
        canvas.polygon(left + [(x, bottom)], mix(color, WHITE, 0.55), outlined=False)
        right = [(x, bottom), (x + lean, top), (x + half + lean, top + 34)]
        canvas.polygon(right + [(x + half, bottom)], color, outlined=False)
        canvas.line(
            (x - half / 2, bottom - 20), (x - half / 2 + lean, top + 50), WHITE, 4
        )
    for x, size in ((-62, 76), (58, 80), (0, 92)):
        canvas.ellipse(x, 102, size, 42, (166, 150, 226), outlined=False)
        canvas.ellipse(x, 96, size * 0.8, 28, (206, 194, 248), outlined=False)
    return canvas.get()


def create_balloon(shift: int) -> pygame.Surface:
    canvas = create_soft_canvas(230, 330)
    for x in (-26, 26):
        canvas.line((x * 1.9, 20), (x, 112), (190, 150, 190), 4)
    canvas.box(0, 128, 62, 44, (224, 166, 110), 10, outlined=False)
    canvas.box(0, 112, 70, 12, (250, 206, 150), 5, outlined=False)
    steps = 7
    for index in range(steps):  # From the outside to the middle
        width = 212 * (1 - index / steps) ** 0.9
        color = RAINBOW[(index + shift) % 7]
        canvas.ellipse(0, -52, width, 212, mix(color, WHITE, 0.12), outlined=False)
    canvas.polygon([(-42, 42), (42, 42), (24, 74), (-24, 74)], RAINBOW[shift], False)
    canvas.ellipse(-52, -104, 34, 56, (255, 255, 255, 255), 30, outlined=False)
    return canvas.get()


def create_puffs(tint, shade) -> pygame.Surface:
    """Soft border of the road, next to the holes"""
    canvas = create_soft_canvas(460, 130, shade)
    for size, shift, color in ((1.0, 6, shade), (0.8, 0, tint)):
        for index in range(9):
            diameter = (62 + 20 * (index * 5 % 3) / 2) * size
            canvas.ellipse(
                (index - 4) * 48, 8 + shift, diameter, diameter * 0.8, color, 0, False
            )
    return canvas.get()


def create_whale() -> pygame.Surface:
    """Flying friend, going to the left"""
    canvas = create_soft_canvas(440, 300)
    blue, belly = (126, 156, 250), (226, 232, 255)
    canvas.polygon([(130, 10), (196, -76), (206, -10)], blue, outlined=False)
    canvas.polygon([(130, 10), (214, 2), (192, 62)], mix(blue, DARK, 0.1), False)
    body = [(-196, 26), (-176, -52), (-96, -92), (10, -72), (150, -8), (160, 24)]
    body += [(60, 76), (-80, 100), (-164, 80)]
    canvas.polygon(smooth_curve(body, 8, closed=True), blue, outlined=False)
    under = [(-190, 42), (-90, 40), (70, 42), (60, 74), (-80, 98), (-160, 80)]
    canvas.polygon(smooth_curve(under, 8, closed=True), belly, outlined=False)
    for index in range(5):
        x = -130 + index * 36
        canvas.line((x, 62), (x + 14, 88), (190, 200, 246), 4)
    canvas.ellipse(0, 78, 46, 92, mix(blue, DARK, 0.12), -35, outlined=False)
    canvas.ellipse(-118, 2, 17, 24, DARK, outlined=False)
    canvas.ellipse(-121, -4, 7, 8, WHITE, outlined=False)
    canvas.ellipse(-96, 22, 28, 16, PINK, outlined=False)
    for x, y, size in ((-40, -50, 20), (-4, -36, 13), (30, -40, 17), (70, -22, 12)):
        points = [(x + a, y + b) for a, b in star_points(size, 0.5)]
        canvas.polygon(points, (255, 236, 150), outlined=False)
    return canvas.get()


def create_arch(radius: int, band: int, colors: Sequence) -> pygame.Surface:
    """Half of a circle, one band for each color, from the outside"""
    canvas = create_soft_canvas(2 * radius, radius, offset=(0, radius / 2))
    for index in range(len(colors) + 1):
        color = colors[index] if index < len(colors) else (255, 255, 255, 0)
        size = 2 * (radius - index * band)
        canvas.ellipse(0, 0, size, size, color, outlined=False)
    return canvas.get()


# The sky


class Theme:
    """Moment of the day"""

    def __init__(self, sky: Sequence, sea: Sequence, night: float = 0.0):
        self.sky = sky  # From the top to the horizon
        self.sea = sea  # Of clouds, from the horizon to the bottom
        self.haze = sky[-1]
        self.night = night


THEMES = (
    Theme(
        ((132, 124, 214), (206, 150, 222), (255, 176, 200), (255, 220, 206)),
        ((255, 220, 206), (250, 190, 212), (214, 158, 220), (170, 130, 214)),
    ),
    Theme(
        ((92, 168, 250), (140, 204, 255), (196, 232, 255), (255, 242, 236)),
        ((255, 242, 236), (214, 232, 255), (160, 200, 250), (122, 166, 240)),
    ),
    Theme(
        ((120, 110, 224), (210, 140, 232), (255, 164, 190), (255, 224, 170)),
        ((255, 224, 170), (255, 178, 186), (220, 138, 214), (150, 104, 212)),
    ),
    Theme(
        ((44, 32, 116), (96, 54, 160), (190, 84, 184), (255, 156, 180)),
        ((255, 156, 180), (190, 96, 190), (110, 64, 170), (64, 40, 130)),
        0.5,
    ),
    Theme(
        ((10, 12, 52), (22, 26, 92), (50, 56, 150), (128, 124, 222)),
        ((128, 124, 222), (76, 76, 180), (40, 42, 130), (20, 22, 84)),
        1.0,
    ),
)


def _add_aurora(sky: pygame.Surface, height: int) -> None:
    """Curtains of light, drawn in a small image to be soft"""
    width = sky.get_width()
    small = (width // 4, height // 6)
    curtains = ((0.34, (30, 200, 150), 1.0), (0.5, (40, 150, 230), 2.2))
    curtains += ((0.2, (190, 60, 190), 4.0),)
    for level, color, phase in curtains:
        image = pygame.Surface(small)
        for x in range(small[0]):
            ratio = x / small[0]
            wave = math.sin(5 * ratio + phase) + 0.5 * math.sin(11 * ratio + 2 * phase)
            bottom = (level + 0.1 * wave + 0.22) * small[1]
            rays = 0.62 + 0.2 * math.sin(46 * ratio + phase)
            rays += 0.18 * math.sin(93 * ratio)
            length = small[1] * 0.42
            for step in range(int(length)):
                light = (1 - step / length) ** 1.6 * min(1.0, step / 4) * rays
                image.set_at((x, int(bottom - step)), [int(c * light) for c in color])
        image = pygame.transform.smoothscale(image, (width, height))
        sky.blit(image, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


def create_background(theme: Theme, width: int, height: int, horizon: int):
    """Sky, then a sea of clouds"""
    generator = random.Random(4)
    zoom = height / 1280
    image = pygame.Surface((width, height)).convert()
    image.blit(vertical_gradient(width, horizon, theme.sky), (0, 0))
    image.blit(vertical_gradient(width, height - horizon, theme.sea), (0, horizon))
    if theme.night == 1:
        _add_aurora(image, horizon)
    for _ in range(int(230 * theme.night)):
        x, y = generator.uniform(0, width), horizon * generator.uniform(0, 0.9)
        size = generator.choice((1, 1, 1.5, 2, 2.6)) * zoom
        color = mix(image.get_at((int(x), int(y))), WHITE, generator.uniform(0.4, 1))
        pygame.draw.circle(image, color, (x, y), size)
    # Rows of clouds, smaller near the horizon. Not too white far away
    for row in range(9):
        depth = row / 8
        y = horizon + (4 + 330 * depth**1.5) * zoom
        radius = (13 + 50 * depth) * zoom
        far = image.get_at((0, min(int(y + radius), height - 1)))
        color = mix(far, mix(WHITE, far, 0.55 * theme.night), 0.3 * (1 - depth))
        x = -radius * generator.random()
        while x < width + radius:
            size = radius * generator.uniform(0.7, 1.25)
            pygame.draw.circle(image, mix(color, far, 0.5), (x, y + size * 0.5), size)
            pygame.draw.circle(image, color, (x, y + size * 0.66), size * 0.94)
            x += size * generator.uniform(1.0, 1.5)
        rect = pygame.Rect(0, y + radius * 0.9, width, height)
        part = vertical_gradient(width, height - horizon, theme.sea)
        image.blit(part, rect.topleft, (0, rect.y - horizon, width, height))
    return image


def compress(image: pygame.Surface) -> pygame.Surface:
    """Faster to draw, and smaller in memory: most of the pixels are transparent or opaque"""
    image.set_alpha(255, pygame.RLEACCEL)
    _BLACKBOARD.blit(image, (0, 0))  # The compression happens at the first use
    return image


_BLACKBOARD = pygame.Surface((1, 1))
SCALE_STEP = math.log(1.045)
FADE_START, FADE_END = 210.0, 330.0


class FadingSprite:
    """Image in the 3D world. Scaled versions are cached, and transparent far away: no need to
    know the color of the sky"""

    def __init__(self, image: pygame.Surface, width: float, anchor: float = 1.0):
        """
        Args:
            width: in world units
            anchor: vertical position of the reference point in the image, from 0 to 1
        """
        self.image = image
        self.width = width
        self.anchor = anchor
        self._cache = OrderedDict()

    def get(self, scale: float, focal: float) -> pygame.Surface:
        level = round(math.log(scale) / SCALE_STEP)
        image = self._cache.get(level)
        if image is None:
            scale = math.exp(level * SCALE_STEP)
            ratio = scale * self.width / self.image.get_width()
            size = [max(1, round(side * ratio)) for side in self.image.get_size()]
            image = pygame.transform.smoothscale(self.image, size)
            fade = (focal / scale - FADE_START) / (FADE_END - FADE_START)
            if fade > 0:
                alpha = int(255 * max(1 - fade, 0.0))
                image.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
            self._cache[level] = compress(image)
            if len(self._cache) > 90:
                self._cache.popitem(last=False)
        return image

    def preload(self, nearest: float, focal: float) -> None:
        """Distances from `nearest` to the end of the visible world"""
        scale = focal / FADE_END
        while scale < focal / nearest:
            self.get(scale, focal)
            scale *= 1.045

    def draw(self, screen: pygame.Surface, x: float, y: float, scale: float, focal):
        half = self.width * scale / 2
        if x + half < 0 or x - half > screen.get_width():
            return
        image = self.get(scale, focal)
        top = y - self.anchor * image.get_height()
        if top < screen.get_height():
            screen.blit(image, (round(x - image.get_width() / 2), round(top)))

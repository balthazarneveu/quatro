"""Images of the scooter race."""

import math
import random
from typing import Optional

import pygame

from quatro.graphics.animation.race_sprites import (
    ANIMALS,
    OUTLINE,
    WHITE,
    draw_head,
    draw_tail,
    stroke,
)
from quatro.graphics.animation.unicorn_sprites import create_soft_canvas, mix
from quatro.graphics.canvas import vertical_gradient

RIDER_SIZE = (290, 400)
RIDER_GROUND = 0.965  # Place of the wheels in the image, from the top
RIDER_WIDTH = 7.4  # World units
KICK_PHASES, SPIN_PHASES = 8, 12
RED, CREAM = (240, 84, 96), (255, 248, 232)
METAL, RUBBER = (206, 214, 232), (64, 60, 88)
GREENS = ((66, 140, 104), (98, 176, 112), (156, 212, 124))
WARM_GREENS = ((112, 138, 84), (164, 178, 92), (222, 206, 116))
PINKS = ((210, 120, 156), (240, 156, 184), (255, 200, 214))  # Cherry tree


def _draw_scooter(canvas, color, yaw: float = 0.0, lift: float = 0.0) -> None:
    """Seen from behind and from above. yaw: in radians, turns around the front wheel"""
    front_x, front_y = 0, 104 - lift
    back_x = front_x + 74 * math.sin(yaw)
    back_y = front_y + 46 * math.cos(yaw)

    def wheel(x, y, size):
        canvas.ellipse(x, y + 6, size * (0.5 + 0.5 * abs(math.sin(yaw))), size, RUBBER)
        canvas.ellipse(x, y + 6, size * 0.2, size * 0.5, METAL, outlined=False)

    rear_last = back_y >= front_y
    for rear in (False, True) if rear_last else (True, False):
        if rear:
            stroke(canvas, [(front_x, front_y), (back_x, back_y)], color, 21)
            light = mix(color, WHITE, 0.4)
            canvas.line((front_x - 3, front_y), (back_x - 3, back_y), light, 6)
            wheel(back_x, back_y + 6, 28)
        else:
            wheel(front_x, front_y, 24)
            stroke(canvas, [(0, 96 - lift), (0, -6 - lift * 0.4)], METAL, 8)
    bar = -6 - lift * 0.4
    stroke(canvas, [(-56, bar), (56, bar)], METAL, 8)
    for side in (-1, 1):
        stroke(canvas, [(side * 48, bar), (side * 64, bar)], color, 13)


def create_rider(
    kind: int, phase: float = 0.0, spin: Optional[float] = None, arms_up: bool = False
) -> pygame.Surface:
    """Seen from behind.

    Args:
        phase: 0 to 1, of the leg pushing the ground
        spin: 0 to 1, in the air: the scooter turns around its handlebars
    """
    animal = ANIMALS[kind]
    flying = spin is not None
    canvas = create_soft_canvas(
        *RIDER_SIZE, animal.helmet, outline=OUTLINE, offset=(0, 10)
    )
    wave = math.sin(2 * math.pi * phase)
    bob = 0 if flying else 3 * wave
    shoe = mix(animal.helmet, WHITE, 0.15)
    _draw_scooter(canvas, animal.helmet, 2 * math.pi * (spin or 0.0))
    for side in (-1, 1):  # Arms
        points = [(side * 32, -14 + bob), (side * 62, 10 + bob), (side * 56, -6)]
        if arms_up:
            points = [(side * 32, -14), (side * 72, -34), (side * 98, -82)]
        stroke(canvas, points, animal.fur, 18)
        shoulder = [points[0], points[0]]
        shoulder[1] = tuple(pygame.Vector2(points[0]).lerp(points[1], 0.5))
        stroke(canvas, shoulder, animal.shirt, 23)
    if flying:
        for side in (-1, 1):
            foot = (side * (74 if arms_up else 34), 88 if arms_up else 92)
            knee = (side * (48 if arms_up else 38), 72)
            stroke(canvas, [(side * 17, 50), knee, foot], animal.fur, 20)
            canvas.ellipse(foot[0] + side * 4, foot[1] + 6, 36, 24, shoe)
    else:
        stroke(
            canvas, [(-14, 56 + bob), (-19, 92 + bob / 2), (-9, 120)], animal.fur, 20
        )
        canvas.ellipse(-9, 126, 27, 24, shoe)
        # The other leg goes back and forth
        lift = max(0.0, math.cos(2 * math.pi * phase))
        foot = (40 + 5 * wave, 138 + 10 * wave - 34 * lift)
        knee = (34 + 6 * lift, 94 - 12 * lift + bob)
        stroke(canvas, [(15, 56 + bob), knee, foot], animal.fur, 20)
        canvas.ellipse(foot[0] + 2, foot[1] + 5, 29, 27, shoe)
    canvas.box(0, 48 + bob, 74, 36, (84, 96, 150), 14)
    canvas.box(0, 10 + bob, 86, 78, animal.shirt, 30)
    # Small backpack
    bag = mix(animal.helmet, OUTLINE, 0.12)
    canvas.box(0, 12 + bob, 52, 54, bag, 16)
    canvas.box(0, 24 + bob, 36, 20, mix(bag, WHITE, 0.3), 7, outlined=False)
    draw_tail(canvas, kind, 4, 56 + bob, wave)
    draw_head(canvas, kind, 0, -68 + 1.4 * bob)
    return canvas.get()


def create_fountain() -> pygame.Surface:
    canvas = create_soft_canvas(380, 300, (214, 240, 252))
    stone, dark = (226, 216, 226), (186, 176, 204)
    canvas.box(0, 20, 30, 150, stone, 8, False)
    canvas.ellipse(0, -14, 170, 34, dark, outlined=False)
    canvas.ellipse(0, -20, 170, 28, (150, 214, 244), outlined=False)
    for side in (-1, 1):
        for reach in (40, 76, 108):
            previous = (0, -110)
            for step in range(1, 11):
                t = step / 10
                point = (side * reach * t, -110 - 90 * t + 250 * t * t)
                canvas.line(previous, point, (240, 252, 255), 6)
                previous = point
    canvas.ellipse(0, 88, 330, 84, dark, outlined=False)
    canvas.ellipse(0, 78, 330, 76, stone, outlined=False)
    canvas.ellipse(0, 76, 294, 56, (120, 196, 236), outlined=False)
    canvas.ellipse(-40, 74, 120, 16, (196, 234, 250), outlined=False)
    canvas.box(0, 36, 34, 70, stone, 6, False)
    return canvas.get()


def create_bench() -> pygame.Surface:
    canvas = create_soft_canvas(220, 120, (196, 132, 88))
    wood, dark = (214, 150, 98), (92, 84, 116)
    for side in (-1, 1):
        canvas.box(side * 78, 22, 10, 70, dark, 3, False)
    for y in (-36, -18):
        canvas.box(0, y, 196, 13, wood, 5, False)
    canvas.box(0, 14, 206, 16, mix(wood, WHITE, 0.2), 6, False)
    return canvas.get()


def create_balloons() -> pygame.Surface:
    """Tied to a post, along the road"""
    canvas = create_soft_canvas(190, 330)
    colors = ((255, 110, 130), (255, 206, 80), (96, 190, 246))
    places = ((-42, -92), (44, -84), (0, -128))
    canvas.box(0, 110, 8, 110, (226, 226, 240), 3, False)
    for (x, y), color in zip(places, colors):
        canvas.line((x, y + 40), (0, 62), (240, 240, 250), 3)
    for (x, y), color in zip(places, colors):
        canvas.polygon([(x - 7, y + 48), (x + 7, y + 48), (x, y + 38)], color, False)
        canvas.ellipse(x, y, 70, 84, color, outlined=False)
        light = mix(color, WHITE, 0.55)
        canvas.ellipse(x - 14, y - 18, 17, 26, light, 25, outlined=False)
    return canvas.get()


def create_arch(finish: bool, color=RED) -> pygame.Surface:
    """Inflatable arch over the whole road: 30 units wide"""
    canvas = create_soft_canvas(600, 400, color)
    for side in (-1, 1):
        for index in range(5):
            tint = color if index % 2 else CREAM
            canvas.box(side * 262, 177 - 44 * index, 58, 46, tint, 10, False)
    stripes = 22
    for index in range(stripes + 1):
        angle = math.pi * index / stripes
        x, y = -262 * math.cos(angle), 30 - 180 * math.sin(angle) ** 0.7
        tint = color if index % 2 else CREAM
        if index in (0, stripes):
            continue
        canvas.ellipse(x, y, 62, 62, tint, outlined=False)
    if finish:  # Checkered banner
        canvas.box(0, -88, 430, 84, WHITE, 8, False)
        for row in range(3):
            for column in range(16):
                if (row + column) % 2:
                    x, y = -196 + 26 * column, -114 + 26 * row
                    canvas.box(x, y, 26, 26, OUTLINE, 1, False)
    return canvas.get()


def create_flag(color) -> pygame.Surface:
    canvas = create_soft_canvas(90, 220, color)
    canvas.box(-28, 20, 7, 178, CREAM, 3, False)
    points = [(-26, -66), (40, -52), (22, -34), (40, -14), (-26, -22)]
    canvas.polygon(points, color, False)
    return canvas.get()


def create_crown(size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, (255, 210, 70), border=2, outline=OUTLINE)
    k = size / 60
    points = [(-22, 14), (-24, -12), (-10, 0), (0, -18), (10, 0), (24, -12), (22, 14)]
    canvas.polygon([(x * k, y * k) for x, y in points], (255, 208, 70))
    for x, y in ((-24, -13), (0, -19), (24, -13)):
        canvas.ellipse(x * k, y * k, 7 * k, 7 * k, (255, 120, 140), outlined=False)
    return canvas.get()


# The podium

# Feet of the winners in the picture of the podium: the last one is in front
PLACES = ((360, 864), (184, 938), (536, 990), (636, 1216))
STEPS = ((0, 250), (-172, 176), (172, 124))  # Place, height


def _draw_facade(image, x, width, top, bottom, color, roof, rng) -> None:
    """Old house of the square, seen from the front"""
    shade = mix(color, (120, 70, 120), 0.14)
    pygame.draw.rect(image, color, (x, top, width, bottom - top))
    pygame.draw.rect(image, shade, (x + width - 7, top, 7, bottom - top))
    pygame.draw.polygon(
        image,
        roof,
        [
            (x - 7, top),
            (x + 14, top - 54),
            (x + width - 14, top - 54),
            (x + width + 7, top),
        ],
    )
    columns = 2 if width < 130 else 3
    step = width / columns
    for row in range(3):
        for column in range(columns):
            a, b = x + (column + 0.5) * step, top + 52 + row * 92
            lit = rng.random() < 0.55
            glass = (255, 226, 140) if lit else (132, 150, 196)
            frame = pygame.Rect(0, 0, 38, 56)
            frame.center = a, b
            pygame.draw.rect(image, CREAM, frame, border_radius=5)
            pygame.draw.rect(image, glass, frame.inflate(-8, -8), border_radius=3)
            shutter = mix(roof, WHITE, 0.15)
            for side in (-1, 1):
                rect = pygame.Rect(0, 0, 11, 54)
                rect.center = a + side * 26, b
                pygame.draw.rect(image, shutter, rect, border_radius=2)
            if row == 1:
                for flower in range(5):
                    tint = rng.choice(
                        ((255, 110, 130), (255, 180, 200), (255, 220, 110))
                    )
                    pygame.draw.circle(image, tint, (a - 16 + 8 * flower, b + 32), 6)


def create_podium_scene(width: int = 720, height: int = 1280) -> pygame.Surface:
    """The square of the old town in the evening light. Fixed size, resized after"""
    rng = random.Random(5)
    colors = [(92, 110, 190), (206, 132, 176), (255, 186, 140), (255, 226, 170)]
    image = vertical_gradient(720, 1280, colors + [colors[-1]] * 3)
    walls = ((250, 212, 160), (244, 172, 150), (238, 196, 190), (252, 226, 186))
    roofs = ((186, 92, 92), (150, 88, 120), (196, 112, 84))
    x, index = -20, 0
    while x < 720:
        size = rng.choice((126, 150, 172))
        top = rng.randint(400, 480)
        color, roof = walls[index % 4], roofs[index % 3]
        _draw_facade(image, x, size, top, 900, color, roof, rng)
        x, index = x + size, index + 1
    # Shops
    for index in range(5):
        left = index * 150 - 10
        pygame.draw.rect(image, (110, 74, 110), (left + 8, 760, 126, 120))
        pygame.draw.rect(image, (255, 232, 160), (left + 16, 782, 110, 78))
        for stripe in range(7):
            tint = CREAM if stripe % 2 else (RED, (70, 170, 180))[index % 2]
            a = left + 2 + stripe * 20
            pygame.draw.rect(image, tint, (a, 744, 20, 34), border_bottom_left_radius=9)
    # Pavement in perspective
    ground = vertical_gradient(720, 420, [(226, 168, 158), (176, 126, 164)])
    image.blit(ground, (0, 860))
    for index in range(-9, 10):
        start = (360 + index * 44, 860)
        end = (360 + index * 170, 1280)
        pygame.draw.aaline(image, (196, 142, 156), start, end)
    for index in range(9):
        y = 860 + 420 * (index / 9) ** 1.7
        pygame.draw.line(image, (196, 142, 156), (0, y), (720, y), 2)
    _draw_bunting(image, (0, 330), (720, 250), 90, rng)
    _draw_bunting(image, (0, 190), (720, 330), 110, rng)
    _draw_podium(image)
    return pygame.transform.smoothscale(image, (width, height)).convert()


def _draw_bunting(image, start, end, sag: float, rng) -> None:
    colors = (RED, (255, 206, 80), (80, 190, 200), CREAM, (150, 130, 236))
    points = []
    for step in range(25):
        t = step / 24
        y = start[1] + (end[1] - start[1]) * t + 4 * sag * t * (1 - t)
        points.append((start[0] + (end[0] - start[0]) * t, y))
    for index, (a, b) in enumerate(zip(points, points[1:])):
        tip = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 36
        flag = [(a[0] + 3, a[1]), (b[0] - 3, b[1]), tip]
        pygame.draw.polygon(image, colors[index % 5], flag)
    pygame.draw.lines(image, CREAM, False, points, 3)


def _draw_podium(image: pygame.Surface) -> None:
    """Three steps, and a round carpet in front"""
    bottom = 1110
    shadow = pygame.Surface((640, 90), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (90, 50, 110, 70), shadow.get_rect())
    image.blit(shadow, (40, bottom - 46))
    medals = ((255, 208, 72), (206, 216, 232), (226, 150, 96))
    for index in (1, 2, 0):
        x, size = STEPS[index]
        rect = pygame.Rect(0, 0, 176, size)
        rect.midbottom = 360 + x, bottom
        pygame.draw.rect(image, CREAM, rect, border_radius=8)
        shade = pygame.Rect(rect.right - 22, rect.top, 22, size)
        pygame.draw.rect(image, (232, 212, 214), shade, border_radius=8)
        top = pygame.Rect(rect.left - 8, rect.top - 4, 192, 24)
        pygame.draw.rect(image, RED, top, border_radius=8)
        center = rect.centerx - 4, rect.top + 74
        pygame.draw.polygon(
            image,
            RED,
            [
                (center[0] - 24, center[1] + 50),
                center,
                (center[0] + 24, center[1] + 50),
            ],
        )
        pygame.draw.circle(image, mix(medals[index], OUTLINE, 0.3), center, 37)
        pygame.draw.circle(image, medals[index], center, 33)
        pygame.draw.circle(image, mix(medals[index], WHITE, 0.45), center, 23)
    x, y = PLACES[3]
    for size, color in ((1.0, mix(RED, OUTLINE, 0.25)), (0.9, RED), (0.62, CREAM)):
        rect = pygame.Rect(0, 0, 170 * size, 56 * size)
        rect.center = x, y
        pygame.draw.ellipse(image, color, rect)

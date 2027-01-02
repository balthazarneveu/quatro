"""Landscapes and friends of the two races: the scooters and the trains.

The scenery has no outline, the friends and the things to reach have one: they stand out.
"""

import math
import random
from typing import List, Sequence, Tuple

import pygame

from quatro.graphics.animation.unicorn_sprites import (
    create_cloud,
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

WHITE, OUTLINE = (255, 255, 255), (52, 42, 78)
CHEEK = (255, 160, 166)
FOX, RABBIT, BEAR, CAT = range(4)


class Animal:
    def __init__(self, fur, light, inside, helmet, shirt, ears: str):
        self.fur, self.light = fur, light  # Color of the muzzle
        self.inside = inside  # Of the ears
        self.helmet, self.shirt = helmet, shirt
        self.ears = ears


ANIMALS = (
    Animal(
        (246, 140, 60),
        (255, 244, 228),
        (92, 56, 60),
        (38, 190, 196),
        (255, 214, 74),
        "pointed",
    ),
    Animal(
        (250, 240, 240),
        WHITE,
        (255, 176, 196),
        (255, 110, 150),
        (140, 120, 236),
        "long",
    ),
    Animal(
        (168, 112, 76),
        (238, 206, 170),
        (232, 178, 140),
        (255, 190, 60),
        (90, 176, 96),
        "round",
    ),
    Animal(
        (150, 156, 186),
        (240, 240, 250),
        (255, 176, 196),
        (110, 120, 240),
        (244, 96, 96),
        "pointed",
    ),
)


def stroke(canvas: Canvas, points: Sequence, color, width: float) -> None:
    """Thick outlined line with round ends"""
    for tint, size in ((canvas.outline, width + 2 * canvas.border), (color, width)):
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, tint, size)
        for x, y in points:
            canvas.ellipse(x, y, size, size, tint, outlined=False)


def dome(x: float, y: float, width: float, height: float) -> List[tuple]:
    """Upper half of an ellipse"""
    angles = [math.pi * step / 16 for step in range(17)]
    return [(x + width / 2 * math.cos(a), y - height * math.sin(a)) for a in angles]


# Friends


def _ears(canvas: Canvas, animal: Animal, x, y, scale: float, front: bool) -> None:
    for side in (-1, 1):

        def place(points):
            return [(x + side * a * scale, y + b * scale) for a, b in points]

        if animal.ears == "long":
            center = place([(20, -84)])[0]
            canvas.ellipse(*center, 25 * scale, 78 * scale, animal.fur, side * -12)
            if front:
                size = 11 * scale, 52 * scale
                canvas.ellipse(
                    *center, *size, animal.inside, side * -12, outlined=False
                )
        elif animal.ears == "round":
            center = place([(40, -44)])[0]
            canvas.ellipse(*center, 38 * scale, 38 * scale, animal.fur)
            if front:
                size = 20 * scale
                canvas.ellipse(*center, size, size, animal.inside, outlined=False)
        else:
            canvas.polygon(place([(10, -46), (40, -88), (52, -22)]), animal.fur)
            inside = [(24, -48), (39, -72), (45, -36)] if front else []
            tip = [(31, -75), (40, -88), (43, -70)]
            color = animal.inside
            canvas.polygon(place(inside or tip), color, outlined=False)


def draw_head(
    canvas: Canvas, kind: int, x, y, scale=1.0, front=False, helmet=True
) -> None:
    """Centered on (x, y), 100 pixels wide"""
    animal = ANIMALS[kind]

    def oval(dx, dy, width, height, color, angle=0.0, outlined=False):
        center = x + dx * scale, y + dy * scale
        canvas.ellipse(*center, width * scale, height * scale, color, angle, outlined)

    _ears(canvas, animal, x, y, scale, front)
    oval(0, 0, 104, 92, animal.fur, outlined=True)
    if front:
        if kind == FOX:
            for side in (-1, 1):
                oval(side * 28, 18, 44, 44, animal.light)
        oval(0, 24, 50, 36, animal.light)
        for side in (-1, 1):
            oval(side * 22, 2, 14, 19, OUTLINE)
            oval(side * 22 - 3, -3, 5, 6, WHITE)
            oval(side * 36, 20, 17, 11, CHEEK)
        nose = (240, 120, 140) if kind in (RABBIT, CAT) else OUTLINE
        oval(0, 15, 14, 10, nose)
        smile = [(-11, 25), (-5, 31), (0, 27), (5, 31), (11, 25)]
        smile = [(x + a * scale, y + b * scale) for a, b in smile]
        for start, end in zip(smile, smile[1:]):
            canvas.line(start, end, OUTLINE, 3.5 * scale)
    else:
        oval(-20, 22, 44, 24, mix(animal.fur, WHITE, 0.25), 15)
    if not helmet:
        return
    top, size = (-14, 42) if front else (6, 56)
    points = dome(x, y + top * scale, 112 * scale, size * scale)
    canvas.polygon(points, animal.helmet)
    light = mix(animal.helmet, WHITE, 0.5)
    oval(-26, top - size * 0.6, 30, 15, light, 28)
    for side in (-1, 0, 1):  # Air vents
        oval(side * 24, top - 15, 9, 17, mix(animal.helmet, OUTLINE, 0.45))


def create_head(kind: int, size: int = 130) -> pygame.Surface:
    """Seen from the front, in a round frame"""
    canvas = create_soft_canvas(size, size, border=3, outline=OUTLINE)
    scale = size / 170
    color = mix(ANIMALS[kind].helmet, WHITE, 0.62)
    canvas.ellipse(0, 18 * scale, 126 * scale, 126 * scale, WHITE)
    canvas.ellipse(0, 18 * scale, 112 * scale, 112 * scale, color, outlined=False)
    draw_head(canvas, kind, 0, 28 * scale, 0.82 * scale, True)
    return canvas.get()


def draw_tail(canvas: Canvas, kind: int, x, y, swing: float) -> None:
    """swing: -1 to 1"""
    animal = ANIMALS[kind]
    if kind == FOX:
        end = (x + 62 + 10 * swing, y - 20 + 8 * swing)
        points = smooth_curve([(x, y), (x + 40, y + 16), end], 7)
        for layer in (1, 0):
            for index, (a, b) in enumerate(points):
                ratio = index / (len(points) - 1)
                size = 14 + 30 * math.sin(math.pi * min(0.15 + 0.72 * ratio, 1))
                color = animal.light if ratio > 0.66 else animal.fur
                if layer:
                    size, color = size + 2 * canvas.border, canvas.outline
                canvas.ellipse(a, b, size, size, color, outlined=False)
    elif kind == CAT:
        points = [(x, y), (x + 42, y + 14), (x + 58, y - 18)]
        points.append((x + 70 + 12 * swing, y - 48))
        stroke(canvas, smooth_curve(points, 5), animal.fur, 14)
    else:
        size = 32 if kind == RABBIT else 22
        color = WHITE if kind == RABBIT else animal.fur
        canvas.ellipse(x + 2 * swing, y, size, size, color)


def create_cheering_friend(kind: int, up: bool, helmet: bool = True) -> pygame.Surface:
    """Standing, seen from the front. The ground is at the bottom of the image"""
    animal = ANIMALS[kind]
    canvas = create_soft_canvas(240, 320, outline=OUTLINE, offset=(0, 24))
    for side in (-1, 1):
        stroke(canvas, [(side * 20, 84), (side * 22, 114)], animal.fur, 20)
        canvas.ellipse(side * 27, 124, 44, 22, animal.helmet)
        points = [(side * 34, 20), (side * 66, -6), (side * 74, -46)]
        if not up:
            points = [(side * 34, 20), (side * 70, 20), (side * 88, -12)]
        stroke(canvas, points, animal.fur, 20)
    canvas.box(0, 76, 76, 32, (84, 96, 150), 12)
    canvas.box(0, 36, 84, 76, animal.shirt, 30)
    canvas.ellipse(0, 34, 30, 30, mix(animal.shirt, WHITE, 0.6), outlined=False)
    draw_head(canvas, kind, 0, -48, 1.0, True, helmet)
    return canvas.get()


# Scenery


def create_tree(greens: Sequence, width: int = 260, seed: int = 0) -> pygame.Surface:
    """Round and leafy. greens: dark, medium, light"""
    rng = random.Random(seed)
    dark, medium, light = greens
    canvas = create_soft_canvas(260, 340, dark)
    trunk = (136, 98, 84)
    canvas.polygon([(-13, 170), (13, 170), (8, 20), (-8, 20)], trunk, False)
    canvas.polygon([(0, 170), (13, 170), (8, 20), (2, 20)], (112, 78, 74), False)
    canvas.line((0, 90), (40, 40), trunk, 10)
    puffs = [(-56, 10, 62), (56, 10, 62), (-40, -60, 66), (42, -58, 64), (0, -94, 62)]
    puffs += [(0, -20, 74)]
    for color, shift, size in ((dark, 0, 1), (medium, -9, 0.88), (light, -24, 0.5)):
        for x, y, radius in puffs:
            if color == light and y > 0:
                continue
            x -= 0.9 * abs(shift) * 0.6
            diameter = 2 * radius * size
            canvas.ellipse(x, y + shift, diameter, diameter, color, outlined=False)
    for _ in range(16):
        x, y = rng.uniform(-80, 70), rng.uniform(-120, 30)
        size = rng.uniform(8, 16)
        color = mix(medium, light, 0.5)
        canvas.ellipse(x, y, size, size * 0.6, color, 25, outlined=False)
    return pygame.transform.smoothscale_by(canvas.get(), width / 260)


def create_poplar(greens: Sequence) -> pygame.Surface:
    dark, medium, light = greens
    canvas = create_soft_canvas(110, 360, dark)
    canvas.box(0, 150, 12, 60, (124, 90, 80), 3, False)
    canvas.ellipse(0, -10, 84, 312, dark, outlined=False)
    canvas.ellipse(-7, -18, 60, 282, medium, outlined=False)
    canvas.ellipse(-16, -50, 24, 180, light, outlined=False)
    return canvas.get()


def create_bush(greens: Sequence, flowers: Sequence, seed: int = 0) -> pygame.Surface:
    rng = random.Random(seed)
    dark, medium, light = greens
    canvas = create_soft_canvas(220, 110, dark)
    for color, shift, size in ((dark, 0, 1), (medium, -6, 0.86), (light, -14, 0.5)):
        for x, radius in ((-62, 38), (0, 50), (60, 40)):
            y = 54 - radius * 0.72
            diameter = 2 * radius * size
            canvas.ellipse(x - 4, y + shift, diameter, diameter, color, outlined=False)
    for _ in range(22 if flowers else 0):
        x = rng.uniform(-84, 84)
        y = rng.uniform(-26, 40) + abs(x) * 0.15
        color = rng.choice(flowers)
        canvas.ellipse(x, y, 13, 12, color, outlined=False)
        canvas.ellipse(x, y, 5, 5, (255, 244, 200), outlined=False)
    canvas.image.fill((0, 0, 0, 0), (0, 2 * 108, 440, 4))
    return canvas.get()


def create_lamp(lit: bool, color=(74, 84, 124)) -> pygame.Surface:
    """Old street lamp"""
    canvas = create_soft_canvas(150, 400, (255, 226, 150) if lit else color)
    if lit:
        for radius in range(74, 20, -6):
            glow = (255, 220, 130, 26 + (74 - radius))
            canvas.ellipse(0, -126, 2 * radius, 2 * radius, glow, outlined=False)
    canvas.box(0, 20, 10, 350, color, 4, False)
    canvas.box(0, 180, 30, 36, color, 6, False)
    canvas.box(0, -80, 40, 9, color, 4, False)
    glass = (255, 246, 200) if lit else (232, 240, 250)
    canvas.polygon([(-15, -98), (15, -98), (22, -146), (-22, -146)], glass, False)
    canvas.polygon([(-28, -146), (28, -146), (0, -172)], color, False)
    canvas.box(0, -95, 34, 8, color, 3, False)
    canvas.line((0, -98), (0, -146), color, 3)
    return canvas.get()


def create_star() -> pygame.Surface:
    """Golden, with a clear border: visible on all the roads"""
    canvas = create_soft_canvas(120, 120, (255, 200, 60))
    for radius, color, dy in (
        (57, (190, 112, 30), 2),
        (50, (255, 206, 62), 0),
        (30, (255, 236, 142), -2),
    ):
        points = []
        for step in range(10):
            length = radius if step % 2 == 0 else radius * 0.56
            angle = math.pi * step / 5
            points.append((length * math.sin(angle), dy - length * math.cos(angle)))
        canvas.polygon(smooth_curve(points, 4, closed=True), color, outlined=False)
    return canvas.get()


# Sky


def _add_hills(sky, rng, color, height: float, width: float, x_shift=0.0) -> None:
    """Soft silhouettes, without any visible joint at the end of the panorama"""
    sky_width, bottom = sky.get_size()
    waves = [(rng.randint(2, 4), 0.5), (rng.randint(5, 8), 0.3)]
    waves.append((rng.randint(10, 15), 0.14))
    phases = [rng.uniform(0, 6.3) for _ in waves]
    points = [(0, bottom)]
    for x in range(0, sky_width + 8, 8):
        angle = 2 * math.pi * x / sky_width
        level = sum(a * math.sin(n * angle + p) for (n, a), p in zip(waves, phases))
        points.append((x, bottom - height * (0.62 + 0.38 * level)))
    points.append((sky_width, bottom))
    pygame.draw.polygon(sky, color, points)


def _add_town(sky, rng, color, lights, scale: float) -> None:
    """Roofs, towers and a dome far away"""
    width, bottom = sky.get_size()
    x = 0.0
    while x < width - 30 * scale:
        w, h = rng.uniform(22, 44) * scale, rng.uniform(26, 62) * scale
        kind = rng.random()
        rect = pygame.Rect(x, bottom - h, w + 1, h)
        pygame.draw.rect(sky, color, rect)
        if kind < 0.6:
            roof = [rect.topleft, (rect.centerx, rect.top - 15 * scale), rect.topright]
            pygame.draw.polygon(sky, color, roof)
        elif kind < 0.72:  # Bell tower
            tower = pygame.Rect(0, 0, 15 * scale, h + 46 * scale)
            tower.midbottom = rect.centerx, bottom
            pygame.draw.rect(sky, color, tower)
            tip = tower.centerx, tower.top - 30 * scale
            pygame.draw.polygon(sky, color, [tower.topleft, tip, tower.topright])
        elif kind < 0.78:
            pygame.draw.circle(sky, color, rect.midtop, w * 0.42)
        if lights:
            for _ in range(5):
                a = rng.uniform(rect.left + 3, max(rect.right - 5, rect.left + 4))
                b = rng.uniform(rect.top + 4, bottom - 6)
                sky.fill(rng.choice(lights), (a, b, 3 * scale, 4 * scale))
        x += w


class Sky:
    def __init__(self, colors, haze, sun=None, hills=(), town=None, lights=(), **more):
        self.colors, self.haze = colors, haze
        self.sun = sun  # (x, y, color) relative to the panorama
        self.hills = hills  # (color, height)
        self.town, self.lights = town, lights
        self.clouds = more.get("clouds", ((255, 255, 255), (214, 232, 248)))
        self.num_clouds = more.get("num_clouds", 7)
        self.stars = more.get("stars", 0)
        self.moon = more.get("moon", False)


def create_sky(sky: Sky, width: int, height: int, seed: int = 0) -> pygame.Surface:
    """Panorama: its bottom is the horizon"""
    rng = random.Random(seed)
    image = vertical_gradient(width, height, sky.colors)
    zoom = height / 400
    for _ in range(sky.stars):
        x, y = rng.randrange(width), rng.randrange(int(0.75 * height))
        light = rng.randint(140, 255)
        size = rng.choice((1, 1, 1.5, 2)) * zoom
        pygame.draw.circle(image, (light, light, 255), (x, y), size)
    if sky.sun:
        x, y, color = sky.sun
        center = x * width, y * height
        radius = 46 * zoom
        size = int(radius * 7)
        glow = pygame.Surface((size, size))  # Added to the sky: no visible border
        for step in range(40, 0, -1):
            light = 0.3 * (1 - step / 40) ** 2
            tint = [int(c * light) for c in color]
            pygame.draw.circle(glow, tint, (size / 2, size / 2), size / 2 * step / 40)
        glow = pygame.transform.box_blur(glow, 5)
        rect = glow.get_rect(center=center)
        image.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
        disc = create_soft_canvas(int(2 * radius) + 4, int(2 * radius) + 4, color)
        disc.ellipse(0, 0, 2 * radius, 2 * radius, color, outlined=False)
        if sky.moon:
            for a, b, size in ((-0.3, -0.2, 0.4), (0.3, 0.3, 0.5), (0.25, -0.45, 0.24)):
                crater = mix(color, (190, 190, 220), 0.5)
                disc.ellipse(
                    a * radius, b * radius, size * radius, size * radius, crater, 0, 0
                )
        image.blit(disc.get(), disc.get().get_rect(center=center))
    for index in range(sky.num_clouds):
        size = int(rng.uniform(110, 250) * zoom)
        cloud = create_cloud(size, *sky.clouds, seed + index)
        x = (index + rng.uniform(0.1, 0.7)) * width / sky.num_clouds
        y = rng.uniform(0.08, 0.5) * height
        for left in (x, x - width):
            image.blit(cloud, (left, y))
    for color, size in sky.hills:
        _add_hills(image, rng, color, size * zoom, width)
    if sky.town:
        _add_town(image, rng, sky.town, sky.lights, zoom)
    # Haze on the horizon
    depth = int(70 * zoom)
    haze = pygame.Surface((width, depth), pygame.SRCALPHA)
    for row in range(depth):
        haze.fill((*sky.haze, int(235 * (row / depth) ** 1.6)), (0, row, width, 1))
    image.blit(haze, (0, height - depth))
    return image


def create_shadow(width: int, height: int, color: Tuple) -> pygame.Surface:
    canvas = create_soft_canvas(width, height, color[:3])
    canvas.ellipse(0, 0, width - 2, height - 2, color, outlined=False)
    return canvas.get()

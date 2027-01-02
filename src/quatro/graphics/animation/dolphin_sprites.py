"""Images of the tropical ocean: dolphins, reefs, fish, skies and splashes."""

import math
import random
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.race_sprites import WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.land_painter import Panorama, create_noise

Color = Sequence[int]
INK = (28, 44, 92)  # Outlines
DAY, GOLD, DUSK = range(3)  # Hours
DOLPHIN_SIZE = (370, 270)
# back, side, belly
SKINS = (
    ((52, 116, 196), (104, 172, 232), (240, 250, 255)),
    ((226, 112, 156), (255, 168, 196), (255, 238, 240)),
    ((40, 158, 166), (112, 216, 208), (236, 255, 246)),
    ((126, 108, 204), (178, 164, 240), (246, 240, 255)),
    ((240, 140, 86), (255, 192, 130), (255, 246, 226)),
)
SKIES = (  # From the top to the horizon
    ((34, 122, 214), (72, 168, 236), (164, 212, 248), (250, 238, 240)),
    ((70, 116, 214), (158, 156, 226), (250, 176, 184), (255, 214, 168)),
    ((62, 48, 130), (150, 74, 160), (244, 116, 128), (255, 190, 116)),
)
SEAS = (  # Above the surface, from the horizon to the near side
    ((120, 206, 232), (44, 150, 208), (20, 118, 186)),
    ((255, 206, 166), (128, 140, 206), (40, 104, 186)),
    ((255, 176, 120), (176, 92, 142), (74, 52, 124)),
)
DEPTHS = (  # Under the surface, going down
    ((126, 236, 226), (38, 184, 212), (18, 128, 190), (16, 84, 156), (18, 60, 126)),
    ((140, 228, 220), (48, 168, 204), (24, 112, 172), (22, 74, 146), (22, 52, 116)),
    ((240, 156, 196), (160, 96, 180), (88, 64, 152), (50, 46, 122), (34, 34, 96)),
)
SUNS = ((255, 252, 226), (255, 248, 206), (255, 244, 190))


def to_surface(pixels: np.ndarray, size=None) -> pygame.Surface:
    """RGB rows -> opaque image"""
    pixels = np.ascontiguousarray(np.clip(pixels, 0, 255).astype(np.uint8))
    rows, columns = pixels.shape[:2]
    image = pygame.image.frombuffer(pixels, (columns, rows), "RGB")
    if size is not None and size != (columns, rows):
        return pygame.transform.smoothscale(image, size).convert()
    return image.convert()


def gradient(stops: Sequence[Color], count: int) -> np.ndarray:
    places = np.linspace(0, 1, len(stops))
    ratios = np.linspace(0, 1, count)
    stops = np.array(stops, float)
    return np.stack([np.interp(ratios, places, stops[:, c]) for c in range(3)], -1)


class WideSky(Panorama):
    """Higher than usual: the dolphin leaps"""

    ABOVE = 560


def create_sky(hour: int, width: int, height: int, zoom: float) -> pygame.Surface:
    """Its bottom is the horizon"""
    haze = SKIES[hour][-1]
    sky = WideSky(zoom, SKIES[hour], haze, 5)
    middle = 0.5 * 360 / 900
    if hour == DAY:
        sky.glow(middle + 0.1, 250, 200, (255, 255, 236), 0.75)
        sky.clouds((255, 255, 255), 30, 330, 0.28, 3.2)
        sky.clouds((250, 253, 255), 20, 130, 0.5, 4.0)
    elif hour == GOLD:
        sky.glow(middle, 120, 330, (255, 226, 150), 0.9)
        sky.clouds((255, 206, 170), 120, 480, 0.35, 5.0)
        sky.clouds((255, 240, 206), 40, 200, 0.35, 4.0)
    else:
        sky.glow(middle, 120, 420, (255, 150, 110), 0.95)
        sky.glow(middle, 110, 250, (255, 214, 130), 0.9)
        sky.clouds((120, 62, 150), 230, 560, 0.32, 6.0)
        sky.clouds((255, 150, 140), 60, 330, 0.3, 6.0)
    sky.ridge(15, mix(haze, (70, 90, 160), 0.35), 90, 0.25, 0.5)
    pixels = sky.pixels[: sky.horizon, : round(360 * zoom)]
    return to_surface(pixels, (width, height))


def create_far_sea(hour: int, width: int, height: int) -> pygame.Surface:
    power = (0.35, 0.9, 1.15)[hour]
    return paint_sea(SEAS[hour], SUNS[hour], power, width, height, 4 + hour)


def paint_sea(
    colors, sun: Color, power: float, width: int, height: int, seed: int
) -> pygame.Surface:
    """Seen from above. The first row is the horizon. power: of the reflections"""
    rows, columns = height // 2, width // 2
    image = gradient(colors, rows)[:, None].repeat(columns, 1)
    rng = np.random.default_rng(seed)
    flat = create_noise(rng, 900, columns, 15)[:, :columns]
    fine = create_noise(rng, 900, columns, 7)[:, :columns]
    # The waves look thinner far away
    where = (880 * np.linspace(0, 1, rows) ** 0.62).astype(int)
    waves = 0.6 * flat[where] + 0.5 * fine[where]
    near = np.linspace(0.25, 1, rows)[:, None]
    image *= (1 + 0.16 * waves * near)[..., None]
    across = np.abs(np.arange(columns) - columns / 2) / columns
    path = np.exp(-((across[None] / (0.1 + 0.16 * near)) ** 2))
    glints = np.clip((waves + 0.32 * path) * 3.2 - 0.9, 0, 1) * path * power
    glints = np.clip(glints, 0, 1)[..., None]
    image += (np.array(sun, float) - image) * glints
    crest = np.clip(waves * 3 - 2.1, 0, 1) * 0.35
    image += (255 - image) * crest[..., None]
    return to_surface(image, (width, height))


def create_depths(hour: int, width: int, height: int) -> pygame.Surface:
    """Open water, with large soft rays of light"""
    rows, columns = height // 4, width // 4
    image = gradient(DEPTHS[hour], rows)[:, None].repeat(columns, 1)
    rng = np.random.default_rng(11)
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    spread = (x - 0.5 * columns) / (rows * 0.55 + y)
    line = create_noise(rng, 1, 1024, 36)[0] + 0.5 * create_noise(rng, 1, 1024, 15)[0]
    rays = line[np.clip((spread * 620 + 512).astype(int), 0, 1023)]
    fade = np.exp(-y / rows * 3.2) * (0.25 + 0.75 * np.clip(y / 30, 0, 1))
    light = np.array(((190, 255, 246), (255, 244, 196), (255, 196, 170))[hour], float)
    image += (light - image) * (np.clip(rays, 0, 1) * fade * 0.42)[..., None]
    murk = create_noise(rng, rows, columns, 50)
    image *= (1 + 0.06 * murk)[..., None]
    return to_surface(cv2.GaussianBlur(image, (0, 0), 1.0), (width, height))


def create_ray(width: int, height: int, lean: float, color: Color) -> pygame.Surface:
    """Light to add to the water. lean: move of the bottom"""
    rows, columns = height // 4, width // 4
    y, x = np.mgrid[:rows, :columns].astype(np.float32)
    ratio = y / rows
    center = columns * (0.5 + lean * (ratio - 0.5))
    half = columns * (0.05 + 0.16 * ratio)
    beam = np.exp(-(((x - center) / half) ** 2) * 1.6)
    beam *= np.clip(y / 12, 0, 1) * (1 - ratio) ** 1.25
    return to_surface(beam[..., None] * np.array(color, float), (width, height))


def create_caustics(width: int, height: int, frames: int, color) -> list:
    """Net of light moving on the sand, to add. Repeated on the sides and in time"""
    rng = np.random.default_rng(8)
    layers = [create_noise(rng, 220, width // 2, cell) for cell in (24, 24, 17, 17)]
    rows = (200 * np.linspace(0, 1, height // 2) ** 0.7).astype(int)
    images = []
    for frame in range(frames):
        turn = 2 * math.pi * frame / frames
        a = math.cos(turn) * layers[0] + math.sin(turn) * layers[1]
        b = math.sin(turn) * layers[2] + math.cos(turn) * layers[3]
        light = np.exp(-np.abs(a + 0.4 * b) * 9) + 0.6 * np.exp(-np.abs(b) * 11)
        light = light[rows] * np.linspace(0.15, 1, len(rows))[:, None]
        pixels = np.clip(light, 0, 1)[..., None] * np.array(color, float)
        images.append(to_surface(pixels, (width, height)))
    return images


# Dolphins, going to the right


def draw_shape(canvas, points: Sequence, color: Color) -> None:
    """Polygon with a round and regular outline"""
    for start, end in zip(points, list(points[1:]) + [points[0]]):
        start, end = pygame.Vector2(start), pygame.Vector2(end)
        steps = max(1, int(start.distance_to(end)))
        for step in range(steps):
            place = canvas._point(*start.lerp(end, step / steps))
            pygame.draw.circle(canvas.image, canvas.outline, place, 2 * canvas.border)
    canvas.polygon(points, color, False)


def create_dolphin(skin: int, bend: float, happy=False) -> pygame.Surface:
    """bend: -1 to 1, the tail is up when positive"""
    back, side, belly = SKINS[skin]
    canvas = create_soft_canvas(*DOLPHIN_SIZE, side, outline=INK, border=3)

    def place(points) -> list:
        """(along the body, above it) -> on the image"""
        result = []
        for s, r in points:
            tail = max(0.0, 26 - s) / 150
            lift = 62 * bend * tail * tail - 9 * bend * max(0.0, s - 30) / 100
            slope = -1.0 * bend * tail * 0.62
            result.append((s + 4 + r * slope * -1, -(lift + r) + 4))
        return result

    far = mix(back, INK, 0.25)
    far_fin = [(52, -18), (30, -58), (14, -72), (10, -60), (22, -20)]
    draw_shape(canvas, place(far_fin), far)
    # Flukes: seen a bit from above
    fluke = [(-116, 4), (-136, 14), (-168, 24), (-170, 16), (-148, 0)]
    fluke += [(-166, -20), (-158, -26), (-128, -10)]
    draw_shape(canvas, place(smooth_curve(fluke, 4, True)), back)
    fin = [(6, 40), (-8, 66), (-34, 86), (-40, 80), (-34, 56), (-40, 34)]
    draw_shape(canvas, place(smooth_curve(fin, 4, True)), back)
    top = [(137, -4), (119, 5), (106, 13), (93, 31), (62, 46), (18, 48), (-36, 36)]
    top += [(-86, 18), (-130, 7)]
    bottom = [(-130, -6), (-84, -12), (-30, -28), (20, -38), (64, -36), (96, -24)]
    bottom += [(118, -20), (134, -18), (141, -11)]
    body = smooth_curve(top + bottom, 6, True)
    draw_shape(canvas, place(body), side)
    upper = [(119, 4), (106, 12), (93, 30), (62, 45), (18, 47), (-36, 35), (-86, 17)]
    upper += [(-130, 6), (-130, -1), (-80, 2), (-30, 12), (20, 20), (60, 20), (92, 9)]
    canvas.polygon(place(smooth_curve(upper, 6, True)), back, False)
    under = [(137, -12), (116, -10), (92, -12), (52, -16), (6, -20), (-50, -18)]
    under += [(-96, -9), (-60, -19), (-30, -27), (20, -37), (64, -35), (96, -23)]
    under += [(118, -19), (133, -17)]
    canvas.polygon(place(smooth_curve(under, 5, True)), belly, False)
    shine = smooth_curve([(84, 29), (50, 39), (8, 40), (-24, 32), (8, 35), (50, 33)], 5)
    canvas.polygon(place(shine), mix(back, WHITE, 0.45), False)
    near = [(44, -22), (24, -40), (4, -72), (-8, -82), (-14, -72), (-4, -44), (10, -20)]
    draw_shape(canvas, place(smooth_curve(near, 4, True)), mix(back, side, 0.25))

    def dot(s, r, width, height, color):
        canvas.ellipse(*place([(s, r)])[0], width, height, color, outlined=False)

    mouth = place(smooth_curve([(135, -10), (116, -9), (98, -9), (82, -2)], 5))
    for start, end in zip(mouth, mouth[1:]):
        canvas.line(start, end, INK, 3)
    dot(66, -7, 20, 12, mix((255, 130, 150), side, 0.25))
    if happy:
        eye = place(smooth_curve([(70, 7), (77, 14), (85, 8)], 5))
        for start, end in zip(eye, eye[1:]):
            canvas.line(start, end, INK, 4)
    else:
        dot(78, 9, 19, 22, WHITE)
        dot(80, 9, 14, 18, INK)
        dot(82, 13, 6, 7, WHITE)
        dot(78, 5, 3, 3, WHITE)
    if skin == 0:  # The flower of the hero
        x, y = place([(52, 41)])[0]
        for index in range(5):
            turn = 2 * math.pi * index / 5
            petal = x + 9 * math.cos(turn), y + 9 * math.sin(turn)
            canvas.ellipse(*petal, 14, 14, (255, 96, 120))
        for index in range(5):
            turn = 2 * math.pi * index / 5
            petal = x + 8 * math.cos(turn), y + 8 * math.sin(turn)
            canvas.ellipse(*petal, 14, 14, (255, 120, 140), outlined=False)
        canvas.ellipse(x, y, 10, 10, (255, 226, 110), outlined=False)
    return canvas.get()


# Reef


def _branch(canvas, rng, x, y, angle, length, width, color, tip) -> None:
    end = x + length * math.cos(angle), y - length * math.sin(angle)
    last = length < 20
    stroke(canvas, [(x, y), end], tip if last else color, width)
    if last:
        return
    for turn in (-0.45, 0.4, rng.uniform(-0.2, 0.2))[: 3 if length > 40 else 2]:
        new = angle + turn + rng.uniform(-0.15, 0.15)
        size = length * rng.uniform(0.66, 0.8)
        _branch(canvas, rng, *end, new, size, max(4, width * 0.78), color, tip)


def draw_coral(kind: int, size: int, color: Color, water: Color, far: float, seed: int):
    """kind: 0 branches, 1 fan, 2 brain, 3 tubes, 4 table, 5 anemone. far: 0 to 1"""
    rng = random.Random(seed)
    line = mix(mix(color, INK, 0.6), water, far)
    light = mix(mix(color, WHITE, 0.4), water, far)
    shade = mix(mix(color, INK, 0.25), water, far)
    color = mix(color, water, far)
    width, height = int(1.5 * size), int(1.2 * size)
    border = 2 if far < 0.5 else 0
    canvas = create_soft_canvas(width, height, color, outline=line, border=border)
    base = height / 2 - 4
    if kind == 0:
        for index, angle in enumerate((2.2, 1.6, 1.0)):
            x = (index - 1) * 0.1 * size
            _branch(canvas, rng, x, base, angle, 0.28 * size, 15, color, light)
    elif kind == 1:
        stroke(canvas, [(0, base), (0, base - 0.3 * size)], shade, 11)
        outline = []
        for index in range(25):
            turn = math.pi * (1.12 * index / 24 - 0.06)
            radius = 0.62 * size * (1 + 0.05 * math.sin(9 * turn + seed))
            outline.append((radius * math.cos(turn), base - 0.22 * size - radius))
            outline[-1] = (
                radius * math.cos(turn),
                base - 0.2 * size - 1.25 * radius * math.sin(turn),
            )
        canvas.polygon(outline + [(0, base - 0.1 * size)], color)
        for index in range(1, 24, 2):
            x, y = outline[index]
            canvas.line((0, base - 0.1 * size), (0.95 * x, y + 6), light, 3)
        for ratio in (0.4, 0.62, 0.82):
            arc = [(ratio * x, base + ratio * (y - base)) for x, y in outline]
            for start, end in zip(arc, arc[1:]):
                canvas.line(start, end, shade, 2)
    elif kind == 2:
        canvas.ellipse(0, base - 0.1 * size, 1.2 * size, 0.9 * size, shade)
        canvas.ellipse(0, base - 0.14 * size, 1.14 * size, 0.8 * size, color, 0, False)
        for row in range(5):
            points = []
            for step in range(14):
                x = (step / 13 - 0.5) * size * (0.95 - 0.09 * row)
                y = base - (0.05 + 0.1 * row) * size + 5 * math.sin(step * 1.9 + row)
                points.append((x, y))
            for start, end in zip(points, points[1:]):
                canvas.line(start, end, light, 4)
    elif kind == 3:
        for index, x in enumerate((-0.36, 0.34, -0.12, 0.13)):
            top = base - size * (0.55, 0.62, 0.98, 0.78)[index]
            x *= size
            canvas.box(x, (base + top) / 2 + 20, 0.22 * size, base - top, color, 10)
            canvas.box(x - 0.05 * size, base - 0.2 * size, 5, 0.4 * size, light, 2, 0)
            canvas.ellipse(x, top + 20, 0.25 * size, 0.13 * size, light)
            canvas.ellipse(x, top + 20, 0.15 * size, 0.06 * size, line, 0, False)
    elif kind == 4:
        for level, half in ((0.25, 0.35), (0.5, 0.62), (0.78, 0.42)):
            y = base - level * size
            x = (level - 0.5) * 0.3 * size
            stroke(canvas, [(0, base), (x, y)], shade, 14)
            canvas.ellipse(x, y, 2 * half * size, 0.17 * size, shade)
            canvas.ellipse(x, y - 4, 1.9 * half * size, 0.11 * size, light, 0, False)
    else:
        for index in range(15):
            ratio = index / 7 - 1
            bend = ratio * 0.5 + 0.12 * math.sin(index * 2.3)
            points = [(0.3 * ratio * size, base)]
            points += [(0.42 * ratio * size, base - 0.3 * size)]
            high = (0.72 - 0.25 * ratio * ratio) * size
            points += [(0.42 * ratio * size + 0.25 * bend * size, base - high)]
            stroke(canvas, smooth_curve(points, 5), color, 10)
            canvas.ellipse(*points[-1], 15, 15, light)
    return canvas.get()


CORALS = ((255, 104, 124), (255, 158, 84), (236, 110, 196), (255, 206, 96))
CORALS += ((160, 120, 236), (104, 214, 170))


def create_reef(
    width: int, height: int, water: Color, far: float, seed: int, count: int, sand=None
) -> pygame.Surface:
    """Repeated on the sides. The corals stand on rocks, or on the sand"""
    rng = random.Random(seed)
    strip = pygame.Surface((width, height), pygame.SRCALPHA)
    ground = sand or mix((70, 92, 128), water, far)
    strip.fill((*ground, 0))

    def paste(image, x, y):
        rect = image.get_rect(midbottom=(x, y))
        for shift in (-width, 0, width):
            strip.blit(image, rect.move(shift, 0))

    level = []
    for index in range(49):
        turn = 2 * math.pi * index / 48
        bump = math.sin(2 * turn + seed) + 0.6 * math.sin(5 * turn + 2 * seed)
        level.append((0.66 if sand is None else 0.52) * height - 0.07 * height * bump)
    if sand is None:
        points = [(width * i / 48, y) for i, y in enumerate(level)]
        pygame.draw.polygon(strip, ground, points + [(width, height), (0, height)])
        light = mix(ground, water, 0.35)
        for index in range(26):  # Rocks
            x = rng.uniform(0, width)
            y = level[int(48 * x / width)] + rng.uniform(5, 0.3 * height)
            size = rng.uniform(40, 120)
            for shift in (-width, 0, width):
                rect = pygame.Rect(0, 0, size, 0.5 * size)
                rect.center = x + shift, y
                pygame.draw.ellipse(strip, light, rect)
                rect.move_ip(4, 8)
                pygame.draw.ellipse(strip, ground, rect)
    else:
        points = [(width * i / 48, y) for i, y in enumerate(level)]
        pygame.draw.polygon(strip, sand, points + [(width, height), (0, height)])
        for row in range(9):  # Ripples of the sand
            for tint, dy in ((mix(sand, WHITE, 0.22), 0), (mix(sand, water, 0.3), 5)):
                line = []
                for index in range(97):
                    x = width * index / 96
                    wave = 5 * math.sin(2 * math.pi * 9 * index / 96 + 1.7 * row)
                    base = level[index // 2] + 14 + row * (11 + 2.4 * row)
                    line.append((x, base + wave + dy))
                pygame.draw.lines(strip, tint, False, line, 3)
    for index in range(count):
        x = (index + rng.uniform(0.2, 0.8)) * width / count
        color = CORALS[(index + seed) % len(CORALS)]
        size = int(rng.uniform(0.28, 0.5) * height)
        y = level[int(48 * x / width) % 48] + 0.1 * height
        coral = draw_coral(index * 5 % 6, size, color, water, far, index + seed)
        paste(coral, x, y)
        if index % 2:
            small = draw_coral(
                (index + 3) % 6, size // 2, CORALS[index % 6], water, far, 9
            )
            paste(small, x + 0.62 * size, y + 12)
    return strip.convert_alpha()


def create_kelp(height: int, color: Color, sway: float) -> pygame.Surface:
    canvas = create_soft_canvas(190, height, color, outline=mix(color, INK, 0.5))
    canvas.border = 0
    for stem, (x, size) in enumerate(((-34, 0.8), (6, 1.0), (40, 0.66))):
        points = []
        for index in range(13):
            ratio = index / 12
            wave = 18 * ratio * math.sin(5 * ratio + sway * 2 * math.pi + stem)
            points.append((x + wave, height / 2 - ratio * size * (height - 20)))
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, mix(color, INK, 0.2), 6)
        for index, (a, b) in enumerate(points[1:]):
            side = 1 if index % 2 else -1
            leaf = [(a, b), (a + side * 24, b - 22), (a + side * 38, b - 8)]
            leaf += [(a + side * 20, b + 2)]
            tint = mix(color, WHITE, 0.14 * (index % 3))
            canvas.polygon(smooth_curve(leaf, 3, True), tint, False)
    return canvas.get()


# Animals


def create_fish(kind: int, tail: int) -> pygame.Surface:
    """Going to the right. tail: -1 to 1"""
    colors = (
        ((255, 206, 70), (255, 244, 180), (36, 60, 130)),
        ((255, 126, 82), (255, 255, 255), (150, 50, 60)),
        ((76, 226, 220), (214, 255, 246), (20, 90, 140)),
        ((240, 128, 220), (255, 226, 250), (110, 50, 150)),
    )[kind]
    canvas = create_soft_canvas(70, 52, colors[0], outline=colors[2], border=2)
    canvas.polygon([(-14, 0), (-29, -12 + 5 * tail), (-29, 12 + 5 * tail)], colors[0])
    canvas.polygon([(-8, -8), (2, -21), (10, -9)], mix(colors[0], colors[2], 0.3))
    tall = (26, 22, 17, 28)[kind]
    canvas.ellipse(2, 0, 42, tall, colors[0])
    canvas.ellipse(3, 0.24 * tall, 32, 0.38 * tall, colors[1], outlined=False)
    for x in ((-3, 7), (-4, 6), (), (0,))[kind]:
        canvas.ellipse(x, 0, 5, 0.86 * tall, colors[1 if kind == 1 else 2], 0, False)
    canvas.ellipse(15, -3, 8, 9, WHITE, outlined=False)
    canvas.ellipse(16, -3, 5, 6, (20, 26, 60), outlined=False)
    return canvas.get()


def create_manta(flap: float, color: Color) -> pygame.Surface:
    """Far away, going to the left, seen from below"""
    canvas = create_soft_canvas(300, 190, color, border=0)
    light = mix(color, WHITE, 0.16)
    stroke(canvas, [(60, 10), (104, 14), (146, 8)], color, 4)
    for side, tint in ((-1, mix(color, INK, 0.15)), (1, color)):
        wing = [(-58, 0), (-20, side * 14), (34, side * (74 + 12 * flap) * 0.9)]
        wing += [(52, side * (78 + 10 * flap)), (48, side * 34), (70, 8)]
        points = [(x, y - 18 * flap * abs(y) / 80) for x, y in smooth_curve(wing, 5)]
        canvas.polygon(points, tint, False)
    canvas.ellipse(0, 4, 136, 36, color, 0, False)
    canvas.ellipse(-4, 0, 96, 16, light, 0, False)
    for dy in (-9, 14):
        canvas.line((-58, dy), (-82, dy + 3), color, 8)
    return canvas.get()


def create_gull(wave: float) -> pygame.Surface:
    canvas = create_soft_canvas(80, 50, WHITE, outline=(90, 100, 150), border=2)
    for side in (-1, 1):
        wing = [(0, 0), (side * 16, -12 * wave - 5), (side * 34, 9 * wave - 2)]
        stroke(canvas, smooth_curve(wing, 5), WHITE, 5)
    canvas.ellipse(0, 1, 15, 9, WHITE)
    return canvas.get()


# Water in movement


def create_bubble(size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size + 6, size + 6, (210, 246, 255))
    side = 2 * (size + 6)
    center = side / 2, side / 2
    pygame.draw.circle(canvas.image, (190, 240, 255, 60), center, size)
    width = max(2, size // 7)
    pygame.draw.circle(canvas.image, (236, 252, 255, 220), center, size, width)
    canvas.ellipse(-0.2 * size, -0.22 * size, 0.24 * size, 0.2 * size, WHITE, 30, False)
    return canvas.get()


def create_ring(width: int, height: int, colors: Sequence, bubbles=False) -> list:
    """Hoop seen from the side: its far half, then its near half"""
    halves = []
    for near in (False, True):
        canvas = create_soft_canvas(width + 50, height + 50, WHITE)
        count = 15 if bubbles else 60
        for layer in range(3):
            for index in range(count + 1):
                turn = math.pi * (index / count - 0.5) + (0 if near else math.pi)
                x = 0.5 * width * math.cos(turn)
                y = 0.5 * height * math.sin(turn)
                if bubbles:
                    size = (26, 20, 7)[layer] * (1.2 if index % 2 else 0.85)
                    tint = ((240, 254, 255), (126, 216, 240), WHITE)[layer]
                    shift = -0.2 * size if layer == 2 else 0
                    canvas.ellipse(x + shift, y + shift, size, size, tint, 0, False)
                else:
                    size = (22, 15, 5)[layer]
                    color = colors[int(index / (count + 1) * len(colors))]
                    tint = (WHITE, color, mix(color, WHITE, 0.6))[layer]
                    canvas.ellipse(x, y, size, size, tint, outlined=False)
        halves.append(canvas.get())
    return halves


def create_star(size: int, angle: float) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, (255, 236, 150), border=0)
    for ratio, color in ((0.48, WHITE), (0.38, (255, 206, 70)), (0.2, (255, 240, 170))):
        points = []
        for index in range(10):
            radius = ratio * size * (1 if index % 2 == 0 else 0.52)
            turn = math.radians(36 * index + angle - 90)
            points.append((radius * math.cos(turn), radius * math.sin(turn)))
        canvas.polygon(smooth_curve(points, 3, True), color, False)
    return canvas.get()


SPLASH_SIZE = (420, 400)  # The surface is 60 pixels above the bottom
SPLASH_FRAMES = 10


def create_splash(tints: Tuple[Color, Color], seed: int = 1) -> List[pygame.Surface]:
    """Crown of water. tints: shade and light"""
    rng = random.Random(seed)
    drops = []
    for _ in range(150):
        side = rng.uniform(-1, 1)
        speed = rng.uniform(0.35, 1.0) * (1 - 0.35 * abs(side))
        drops.append(
            (side * 250, -760 * speed, rng.uniform(5, 15), rng.uniform(0, 0.1))
        )
    images = []
    floor = SPLASH_SIZE[1] / 2 - 60
    for frame in range(SPLASH_FRAMES):
        time = 0.09 * (frame + 0.6)
        canvas = create_soft_canvas(*SPLASH_SIZE, tints[1], border=0)
        for layer, (tint, grow) in enumerate(((tints[0], 4), (tints[1], 0))):
            if frame < 6:  # Sheet of water
                rise = math.sin(math.pi * min(time / 0.58, 1))
                half = 42 + 130 * time
                for spread, tall, wide in (
                    (-1.3, 74, 15),
                    (-0.85, 132, 19),
                    (-0.3, 176, 20),
                    (0.3, 152, 20),
                    (0.8, 178, 19),
                    (1.3, 92, 15),
                ):  # Tongues of water, with a round end
                    foot = 0.6 * spread * half
                    for step in range(25):
                        ratio = step / 24
                        x = foot + 0.75 * spread * half * ratio**1.6
                        y = floor + 8 - tall * rise * ratio
                        size = wide * (1.5 - 1.1 * ratio) + grow
                        canvas.ellipse(x, y, size, 1.4 * size, tint, 0, False)
                    canvas.ellipse(x, y - 3, 1.5 * size, 1.6 * size, tint, 0, False)
            for vx, vy, size, start in drops:
                t = time - start
                y = floor + vy * t + 900 * t * t
                if t < 0 or y > floor + 14:
                    continue
                x = vx * t * 0.75
                radius = (size + grow) * (1 - 0.45 * time)
                stretch = 1 + 0.5 * max(0.0, 1 - 2 * t)
                shift = -0.15 * size * layer
                place = x + shift, y + shift
                canvas.ellipse(*place, radius, radius * stretch, tint, outlined=False)
            fade = 1 - frame / SPLASH_FRAMES
            for index in range(13):  # Foam
                x = (index - 6) * (14 + 120 * time / 6)
                size = (26 + 12 * math.sin(3 * index)) * fade + grow
                canvas.ellipse(x, floor + 10 - layer * 3, 1.4 * size, size, tint, 0, 0)
        images.append(canvas.get())
    return images

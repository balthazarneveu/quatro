"""Images of the polar night: crystalline snowflakes, ice palace, mountains, lake, aurora."""

import math
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.unicorn_sprites import mix
from quatro.graphics.canvas import vertical_gradient

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
SHORE = 940  # Height of the edge of the lake on the screen
SMOOTH = 3
WHITE, FROST = (255, 255, 255), (206, 246, 255)
TURQUOISE, DEEP = (84, 222, 236), (36, 96, 190)
LILAC = (186, 190, 255)
NIGHT = (8, 20, 62)
WINDOW = (255, 240, 200)
SKY = ((4, 10, 40), (7, 20, 66), (12, 42, 104), (28, 84, 150), (74, 146, 196))
LAKE = ((58, 128, 184), (22, 70, 136), (10, 36, 92), (6, 20, 62))

# Of the flakes: side branches (position, length, angle) on each of the 6 arms, and plates
# (radius, filled) in the middle. All relative to the radius
DESIGNS = (
    (((0.32, 0.24, 58), (0.52, 0.34, 58), (0.72, 0.22, 58)), ((0.2, True),)),
    (
        ((0.44, 0.3, 60), (0.66, 0.3, 60), (0.84, 0.15, 60)),
        ((0.3, False), (0.14, True)),
    ),
    (((0.3, 0.16, 50), (0.5, 0.42, 42), (0.78, 0.16, 50)), ((0.16, True),)),
    (((0.56, 0.38, 62), (0.76, 0.24, 62)), ((0.42, False), (0.24, True))),
    (
        ((0.26, 0.14, 60), (0.42, 0.22, 60), (0.58, 0.28, 60), (0.74, 0.2, 60)),
        ((0.12, True),),
    ),
)


def scaled(image: pygame.Surface, size) -> pygame.Surface:
    return pygame.transform.smoothscale(image, [max(1, round(side)) for side in size])


def finish(image: pygame.Surface, scale: float = 1.0) -> pygame.Surface:
    """Final size, fast to draw"""
    image = scaled(image, [side * scale for side in image.get_size()]).convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def blur(image: pygame.Surface, radius: float) -> pygame.Surface:
    """Soft light around a drawing. Computed in a smaller image: much faster"""
    full_size = image.get_size()
    factor = max(1.0, radius / 2.5)
    image = scaled(image, [side / factor for side in full_size])
    size = image.get_size()
    pixels = np.frombuffer(pygame.image.tobytes(image, "RGBA", False), np.uint8)
    pixels = pixels.reshape(size[1], size[0], 4).astype(np.float32)
    pixels[..., :3] *= pixels[..., 3:] / 255  # Transparent pixels have no color
    pixels = cv2.GaussianBlur(pixels, (0, 0), radius / factor)
    pixels[..., :3] *= 255 / np.maximum(pixels[..., 3:], 1)
    pixels = np.clip(pixels, 0, 255).astype(np.uint8)
    small = pygame.image.frombytes(pixels.tobytes(), size, "RGBA").convert_alpha()
    return scaled(small, full_size)


@lru_cache(maxsize=None)
def create_light(size: int, color: Tuple[int, int, int], power: float = 2.0):
    """Round glow, drawn with BLEND_RGB_ADD"""
    axis = np.abs(np.linspace(-1, 1, size))
    distance = np.hypot(axis[:, None], axis[None, :])
    light = np.clip(1 - distance, 0, 1)[..., None] ** power * np.array(color)
    return pygame.surfarray.make_surface(light.astype(np.uint8)).convert()


# ------------------------------------------------------------------ snowflakes


def _draw_arm(image, center, radius, angle, design, width, color) -> None:
    """One of the 6 arms"""
    along = Vector(0, -1).rotate(angle)

    def line(start, end, thickness):
        points = center + start * radius, center + end * radius
        pygame.draw.line(image, color, *points, max(1, round(thickness)))
        for point in points:
            pygame.draw.circle(image, color, point, thickness / 2)

    branches, _ = DESIGNS[design]
    line(along * 0, along, width)
    for position, length, opening in branches:
        start = along * position
        for side in (-1, 1):
            line(start, start + along.rotate(side * opening) * length, width * 0.8)
    across = along.rotate(90) * 0.055  # Diamond at the tip
    tip = [along * 1.06, along * 0.93 + across, along * 0.8, along * 0.93 - across]
    pygame.draw.polygon(image, color, [center + p * radius for p in tip])


def _draw_plates(image, center, radius, design, width) -> None:
    for size, filled in DESIGNS[design][1]:
        points = [
            center + Vector(0, -size * radius).rotate(60 * k + 30) for k in range(6)
        ]
        if filled:
            pygame.draw.polygon(image, (*TURQUOISE, 255), points)
            for k in range(6):  # Facets
                tint = mix(TURQUOISE, WHITE, (0.9, 0.45, 0.15, 0.3, 0.6, 0.8)[k])
                facet = [center, points[k], points[(k + 1) % 6]]
                pygame.draw.polygon(image, tint, facet)
        pygame.draw.polygon(image, WHITE, points, max(1, round(width * 0.8)))


def _light_up(image: pygame.Surface, color, halo: float) -> pygame.Surface:
    """Glow behind a thin white drawing. halo: radius of the blur in pixels"""
    light = image.copy()
    light.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    result = blur(light, halo)
    result.blit(result, (0, 0))
    result.blit(blur(light, halo * 0.3), (0, 0))
    result.blit(image, (0, 0))
    return result


def create_flake(design: int, radius: float, color=TURQUOISE) -> pygame.Surface:
    """Three times bigger than the final image"""
    radius *= SMOOTH
    size = round(2.5 * radius)
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = Vector(size / 2, size / 2)
    width = max(0.062 * radius, 4)
    for k in range(6):
        _draw_arm(image, center, radius, 60 * k, design, width, WHITE)
    _draw_plates(image, center, radius, design, width)
    return _light_up(image, color, 0.1 * radius)


def create_arm(design: int, radius: float) -> pygame.Surface:
    """Falls when a flake is sliced"""
    radius *= SMOOTH
    image = pygame.Surface((round(1.3 * radius), round(1.3 * radius)), pygame.SRCALPHA)
    center = Vector(image.get_width() / 2, 1.18 * radius)
    _draw_arm(image, center, radius, 0, design, max(0.062 * radius, 4), WHITE)
    return _light_up(image, TURQUOISE, 0.08 * radius)


def create_giant_flake(radius: float, steps: int) -> List[pygame.Surface]:
    """Pictures of a flake drawn branch by branch. steps: for each branch"""
    size = round(2.4 * radius)
    image = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)
    center = Vector(size, size)
    for k in range(6):
        _draw_arm(image, center, 2 * radius, 60 * k, 4, 0.06 * radius, WHITE)
    _draw_plates(image, center, 2 * radius, 4, 0.06 * radius)
    complete = scaled(_light_up(image, (90, 200, 255), 0.1 * radius), (size, size))
    center = center / 2
    images = []
    for step in range(1, 6 * steps + 1):
        mask = pygame.Surface((size, size), pygame.SRCALPHA)
        mask.fill((255, 255, 255, 0))
        pygame.draw.circle(mask, WHITE, center, 0.13 * radius)
        for k in range(6):
            length = 1.3 * radius * min(max(step / steps - k, 0), 1)
            corners = [Vector(0, -length).rotate(60 * k + turn) for turn in (-30, 30)]
            tip = Vector(0, -length).rotate(60 * k)
            points = [center, center + corners[0], center + tip, center + corners[1]]
            pygame.draw.polygon(mask, WHITE, points)
        mask.blit(complete, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        images.append(finish(mask))
    return images


def create_crystal(seed: int, radius: float) -> pygame.Surface:
    """Long prism of ice, and two smaller ones"""
    rng = random.Random(seed)
    size = round(2.5 * radius * SMOOTH)
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = Vector(size / 2, size / 2)
    base = (TURQUOISE, LILAC, (120, 200, 255))[seed % 3]
    for angle, length, width in (
        (-34 + rng.uniform(-6, 6), 0.66, 0.15),
        (32 + rng.uniform(-6, 6), 0.72, 0.16),
        (0, 1.0, 0.24),
    ):
        _draw_prism(image, center, angle, length, width, radius * SMOOTH, base)
    light = blur(image, 0.1 * radius * SMOOTH)
    light.fill((*mix(base, DEEP, 0.3), 190), special_flags=pygame.BLEND_RGBA_MULT)
    light.blit(image, (0, 0))
    return light


def _draw_prism(image, center, angle, length, width, scale, base) -> None:
    """Points at both ends, with 3 visible facets"""
    shoulder = length - 1.5 * width

    def put(x, y):
        return center + Vector(x, y).rotate(angle) * scale

    top, bottom = put(0, -length), put(0, length)
    xs = (-width, -0.3 * width, 0.5 * width, width)
    for index, light in enumerate((0.55, 0.92, 0.18)):
        left, right = xs[index], xs[index + 1]
        facet = [put(left, -shoulder), put(right, -shoulder)]
        facet += [put(right, shoulder), put(left, shoulder)]
        pygame.draw.polygon(image, mix(base, WHITE, light), facet)
        for end, y, shade in ((top, -shoulder, 0.25), (bottom, shoulder, -0.12)):
            tint = mix(base, WHITE, min(max(light * 0.7 + shade, 0), 1))
            pygame.draw.polygon(image, tint, [end, put(left, y), put(right, y)])
    outline = [top] + [put(width, y) for y in (-shoulder, shoulder)]
    outline += [bottom] + [put(-width, y) for y in (shoulder, -shoulder)]
    pygame.draw.polygon(image, WHITE, outline, 3)


def create_bubble(radius: float) -> pygame.Surface:
    """Frozen soap bubble: feathers of frost growing on a transparent sphere"""
    size = round(2.3 * radius * SMOOTH)
    rng = random.Random(5)
    axis = np.linspace(-1.15, 1.15, size)
    x, y = axis[:, None], axis[None, :]
    distance = np.hypot(x, y)
    inside = np.clip((1 - distance) * radius * SMOOTH / 2, 0, 1)
    rim = np.clip(distance, 0, 1) ** 5
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    shade = (0.5 + 0.5 * (x + y) / 1.5)[..., None]
    color = np.array((150, 244, 250)) * (1 - shade) + np.array((170, 170, 255)) * shade
    color = color + (255 - color) * (0.6 * rim[..., None])
    pygame.surfarray.blit_array(image, np.clip(color, 0, 255).astype(int))
    alpha = pygame.surfarray.pixels_alpha(image)
    alpha[:] = (inside * (52 + 190 * rim)).astype(np.uint8)
    del alpha
    frost = pygame.Surface((size, size), pygame.SRCALPHA)
    center, scale = Vector(size / 2, size / 2), radius * SMOOTH
    for k in range(7):  # Ferns coming from the bottom
        angle = -64 + 21 * k + rng.uniform(-5, 5)
        root = center + Vector(0, 0.93 * scale).rotate(-angle)
        along = (center + Vector(0, -0.2 * scale) - root).normalize()
        length = scale * rng.uniform(0.5, 0.95) * (1.1 - abs(angle) / 130)
        pygame.draw.line(frost, (*WHITE, 210), root, root + along * length, 5)
        for step in range(1, 8):
            point = root + along * length * step / 8
            leaf = length * 0.3 * (1 - step / 9)
            for side in (-1, 1):
                end = point + along.rotate(side * 48) * leaf
                pygame.draw.line(frost, (*WHITE, 190), point, end, 4)
    image.blit(frost, (0, 0))
    shine = pygame.Rect(0, 0, 0.5 * scale, 0.24 * scale)
    light = pygame.Surface(shine.size, pygame.SRCALPHA)
    pygame.draw.ellipse(light, (255, 255, 255, 220), shine)
    light = pygame.transform.rotate(light, 38)
    image.blit(light, light.get_rect(center=center + Vector(-0.5, -0.55) * scale))
    return _light_up(image, (200, 240, 255), 0.06 * scale)


# --------------------------------------------------------------------- palace


@dataclass
class Part:
    """Of the palace: comes out of the ice"""

    x: float  # Middle
    base: float
    image: pygame.Surface  # Final size
    reflection: pygame.Surface
    height: float


class Ice:
    """Drawing of a piece of the palace. y goes up from the ground, x = 0 in the middle"""

    def __init__(self, width: float, height: float):
        self.size = width, height
        self.image = pygame.Surface(
            (round(width * SMOOTH), round(height * SMOOTH)), pygame.SRCALPHA
        )

    def put(self, x: float, y: float) -> Tuple[float, float]:
        return (self.size[0] / 2 + x) * SMOOTH, (self.size[1] - y) * SMOOTH

    def polygon(self, points, color) -> None:
        pygame.draw.polygon(self.image, color, [self.put(*point) for point in points])

    def lines(self, points, color, width, closed=False) -> None:
        points = [self.put(*point) for point in points]
        pygame.draw.lines(self.image, color, closed, points, round(width * SMOOTH))

    def block(self, x, bottom, width, height, colors, facets=3) -> None:
        """Wall of ice: vertical gradient, lit from the left. colors: top, bottom"""
        steps = 16
        for facet in range(facets):
            left = x - width / 2 + width * facet / facets
            right = left + width / facets + 0.4
            dark = 0.42 * facet / max(facets - 1, 1)
            for step in range(steps):
                y = bottom + height * step / steps
                tint = mix(colors[1], colors[0], (step + 0.5) / steps)
                box = [(left, y), (right, y)]
                box += [(right, y + height / steps + 0.4)]
                box += [(left, y + height / steps + 0.4)]
                self.polygon(box, mix(tint, DEEP, dark))
        self.lines(
            [(x - width / 2, bottom), (x - width / 2, bottom + height)], WHITE, 1
        )

    def spire(self, x, bottom, width, height) -> None:
        """Pointed roof with facets, and a star of ice"""
        half = width / 2
        tip = (x, bottom + height)
        xs = (-half, -0.42 * half, 0.3 * half, half)
        for index, light in enumerate((0.62, 0.95, 0.2)):
            base = [(x + xs[index], bottom), (x + xs[index + 1], bottom)]
            self.polygon([tip] + base, mix((62, 160, 224), WHITE, light))
        for index in range(1, 4):  # Rows of ice
            y = bottom + height * index / 4.6
            part = half * (1 - index / 4.6)
            row = [(x - part, y), (x - 0.1 * part, y - 3), (x + part, y)]
            self.lines(row, (132, 206, 244), 1)
        self.lines([(x - half, bottom), tip], WHITE, 1.4)
        star = []
        for k in range(8):
            point = Vector(0, 11 if k % 2 == 0 else 3).rotate(45 * k)
            star.append((tip[0] + point.x, tip[1] + 5 + point.y))
        self.polygon(star, WHITE)

    def cornice(self, x, y, width) -> None:
        """Snow on an edge, with icicles"""
        half = width / 2
        for index in range(int(width / 7)):
            left = x - half + index * 7
            drop = 5 + 6 * ((index * 7) % 5) / 4
            self.polygon([(left, y), (left + 6, y), (left + 3, y - drop)], FROST)
        box = [
            (x - half, y),
            (x + half, y),
            (x + half - 2, y + 7),
            (x - half + 2, y + 7),
        ]
        self.polygon(box, WHITE)

    def window(self, x, y, width, height) -> None:
        """Pointed arch full of light. y: bottom"""
        for grow, color in ((2.5, (60, 130, 200)), (0, WINDOW)):
            half = width / 2 + grow
            top = y + height + grow
            arch = [(x - half, y - grow), (x + half, y - grow)]
            arch += [(x + half, top - half * 1.1), (x + half * 0.6, top - half * 0.4)]
            arch += [(x, top + half * 0.5), (x - half * 0.6, top - half * 0.4)]
            arch += [(x - half, top - half * 1.1)]
            self.polygon(arch, color)
        self.lines([(x, y), (x, y + height)], (222, 190, 130), 1.2)

    def tower(self, x, bottom, width, height, roof, windows=2) -> None:
        self.block(x, bottom, width, height, ((206, 240, 255), (78, 158, 220)))
        top = bottom + height
        for index in range(windows):
            y = top - 42 - index * 58
            self.window(x, y, width * 0.24, 22)
        # Balcony, wider than the tower
        self.polygon(
            [
                (x - width * 0.5, top - 10),
                (x + width * 0.5, top - 10),
                (x + width * 0.62, top + 6),
                (x - width * 0.62, top + 6),
            ],
            (150, 214, 246),
        )
        self.spire(x, top + 8, width * 1.16, roof)
        self.cornice(x, top + 3, width * 1.28)


def _create_hall() -> Ice:
    ice = Ice(310, 310)
    ice.block(0, 0, 280, 150, ((190, 234, 255), (70, 150, 214)), 5)
    gable = [(-148, 150), (148, 150), (0, 282)]
    ice.polygon(gable, (150, 212, 246))
    ice.polygon([(0, 282), (148, 150), (34, 150)], (88, 164, 226))
    ice.lines([(-148, 152), (0, 283), (148, 152)], WHITE, 5)
    ice.polygon([(-7, 282), (0, 308), (7, 282), (0, 274)], WHITE)
    for x in (-112, -74, 74, 112):
        ice.window(x, 62, 18, 46)
    ice.cornice(0, 146, 296)
    # Rose window, like a snowflake
    center = Vector(ice.put(0, 172))
    pygame.draw.circle(ice.image, (52, 120, 196), center, 43 * SMOOTH)
    pygame.draw.circle(ice.image, WINDOW, center, 38 * SMOOTH)
    for k in range(6):
        args = (ice.image, center, 36 * SMOOTH, 60 * k, 3, 2.4 * SMOOTH)
        _draw_arm(*args, (64, 140, 208))
    pygame.draw.circle(ice.image, WHITE, center, 43 * SMOOTH, 2 * SMOOTH)
    return ice


def _create_gate() -> Ice:
    ice = Ice(190, 110)
    for step in range(5):  # Stairs
        width = 180 - 17 * step
        y = 5.5 * step
        light = 0.25 + 0.13 * step
        box = [(-width / 2, y), (width / 2, y), (width / 2, y + 6), (-width / 2, y + 6)]
        ice.polygon(box, mix((90, 170, 226), WHITE, light))
        ice.lines([(-width / 2, y + 6), (width / 2, y + 6)], WHITE, 1)
    for x in (-42, 42):
        ice.block(x, 26, 14, 62, ((226, 248, 255), (110, 186, 232)))
        ice.polygon([(x - 9, 88), (x + 9, 88), (x, 108)], WHITE)
    ice.window(0, 28, 56, 48)
    return ice


def _create_wall() -> Ice:
    """With arches, between two towers"""
    ice = Ice(190, 96)
    ice.block(0, 0, 184, 74, ((176, 226, 252), (66, 146, 212)), 4)
    for index in range(4):
        ice.window(-66 + 44 * index, 16, 20, 26)
    for index in range(8):  # Battlements
        x = -80 + 23 * index
        ice.polygon(
            [(x - 7, 74), (x + 7, 74), (x + 7, 84), (x, 93), (x - 7, 84)], FROST
        )
    ice.cornice(0, 72, 188)
    return ice


def _create_tower(width, height, roof, windows) -> Ice:
    ice = Ice(width * 1.5, height + roof + 30)
    ice.tower(0, 0, width, height, roof, windows)
    return ice


def _create_grand_tower() -> Ice:
    """In the middle, with two small turrets"""
    ice = Ice(190, 560)
    ice.block(0, 0, 116, 300, ((198, 236, 255), (70, 150, 214)), 4)
    for side in (-1, 1):
        ice.tower(side * 62, 210, 32, 96, 74, 1)
    for side in (-1, 1):
        ice.window(side * 22, 246, 16, 34)
    ice.tower(0, 300, 84, 92, 130, 1)
    ice.cornice(0, 298, 128)
    return ice


def _create_fir(height: float) -> Ice:
    """Tree of ice"""
    ice = Ice(height * 0.8, height + 10)
    ice.block(0, 0, height * 0.07, height * 0.2, ((150, 210, 240), (70, 140, 200)), 2)
    for level in range(4):
        y = height * (0.12 + 0.2 * level)
        half = height * 0.34 * (1 - 0.2 * level)
        top = y + height * 0.34
        ice.polygon([(-half, y), (0, y - 5), (0, top)], (176, 234, 250))
        ice.polygon([(half, y), (0, y - 5), (0, top)], (84, 168, 218))
        ice.lines([(-half, y), (0, top)], WHITE, 1.6)
    return ice


def _create_cluster(height: float, flip: int) -> Ice:
    """Crystals growing on the shore"""
    ice = Ice(height * 1.5, height * 1.05)
    for x, angle, length, width in (
        (-0.3, -30, 0.55, 0.1),
        (0.34, 28, 0.6, 0.1),
        (-0.14, -12, 0.84, 0.13),
        (0.14, 9, 0.98, 0.14),
        (0.0, -2, 0.6, 0.13),
    ):
        along = Vector(0, height * length).rotate(-angle * flip)
        across = Vector(height * width, 0).rotate(-angle * flip)
        foot = Vector(x * height * flip, -4)
        neck = foot + along * 0.78
        left = [foot - across, neck - across, foot + along, neck, foot]
        right = [foot + across, neck + across, foot + along, neck, foot]
        ice.polygon(left, (196, 244, 255))
        ice.polygon(right, (80, 172, 226))
        ice.lines([foot - across, neck - across, foot + along], WHITE, 1.4)
    return ice


def create_palace(zoom: float) -> Tuple[List[Part], List[int]]:
    """Parts from the back to the front, and the order in which they appear"""
    plan = (  # x, height of the ground, drawing, rank
        (360, 0, _create_grand_tower(), 13),
        (238, 0, _create_tower(78, 262, 124, 3), 7),
        (482, 0, _create_tower(78, 262, 124, 3), 8),
        (150, 0, _create_tower(70, 186, 108, 2), 4),
        (570, 0, _create_tower(70, 186, 108, 2), 5),
        (360, 0, _create_hall(), 0),
        (76, 2, _create_tower(56, 124, 88, 1), 9),
        (644, 2, _create_tower(56, 124, 88, 1), 10),
        (152, 4, _create_wall(), 2),
        (568, 4, _create_wall(), 3),
        (360, 8, _create_gate(), 1),
        (34, 12, _create_fir(112), 11),
        (688, 12, _create_fir(126), 12),
        (210, 16, _create_cluster(74, 1), 6),
        (508, 16, _create_cluster(66, -1), 6.5),
    )
    parts = []
    for x, down, ice, _ in plan:
        image = finish(ice.image, zoom / SMOOTH)
        flipped = pygame.transform.flip(ice.image, False, True)
        width, height = image.get_size()
        flipped = scaled(flipped, (width, 0.62 * height))
        # Darker and darker, with small waves
        for y in range(flipped.get_height()):
            alpha = 120 * (1 - y / (400 * zoom)) * (0.86 + 0.14 * math.sin(y * 0.9))
            row = pygame.Rect(0, y, width, 1)
            tint = (150, 200, 255, int(max(alpha, 0)))
            flipped.fill(tint, row, pygame.BLEND_RGBA_MULT)
        reflection = finish(flipped)
        base = (SHORE + down) * zoom
        parts.append(Part(x * zoom, base, image, reflection, height))
    order = sorted(range(len(plan)), key=lambda index: plan[index][3])
    return parts, order


# ----------------------------------------------------------------- landscape


def _ridge(rng, count: int, low: float, high: float) -> List[Tuple[float, float]]:
    """Peaks and valleys"""
    points = []
    for index in range(count * 2 + 1):
        x = WIDTH * (index + rng.uniform(-0.25, 0.25)) / (2 * count)
        peak = index % 2 == 1
        points.append((x, rng.uniform(0.6, 1) * high if peak else low))
    points[0] = (-20, points[0][1])
    points[-1] = (WIDTH + 20, points[-1][1])
    return points


def _draw_mountains(image, rng, bottom, count, low, high, light, dark) -> None:
    """Facets of snow and shade. image: twice bigger"""
    points = _ridge(rng, count, low, high)
    outline = [(x, bottom - y) for x, y in points]
    outline += [(WIDTH + 20, bottom), (-20, bottom)]
    pygame.draw.polygon(image, dark, [(2 * x, 2 * y) for x, y in outline])
    for left, peak, right in zip(points[::2], points[1::2], points[2::2]):
        # The left side is lit by the aurora
        top = Vector(peak[0], bottom - peak[1])
        foot = Vector(left[0], bottom - left[1])
        edge, x = [top], top.x
        steps = 7
        for step in range(1, steps + 1):
            y = top.y + (bottom - top.y) * step / steps
            x = top.x + (right[0] - top.x) * 0.2 * step / steps
            x += rng.uniform(-1, 1) * 9 - (step % 2) * 12
            edge.append(Vector(x, y))
        face = edge + [Vector(foot.x - 10, bottom), foot]
        pygame.draw.polygon(image, light, [2 * point for point in face])
        for step in range(3):  # Ridges in the shade
            start = top + (Vector(right[0], bottom - right[1]) - top) * (
                0.2 + 0.22 * step
            )
            size = (bottom - start.y) * 0.5
            streak = [start, start + (14, size * 0.5), start + (-8, size)]
            pygame.draw.polygon(image, mix(dark, light, 0.35), [2 * p for p in streak])


def create_landscape(width: int, height: int) -> pygame.Surface:
    """Night sky, mountains and frozen lake"""
    rng = random.Random(8)
    image = pygame.Surface((2 * WIDTH, 2 * HEIGHT))
    image.blit(vertical_gradient(2 * WIDTH, 2 * SHORE, SKY), (0, 0))
    for _ in range(330):
        x, y = rng.uniform(0, 2 * WIDTH), 2 * SHORE * rng.uniform(0, 0.75) ** 1.2
        color = mix(image.get_at((int(x), int(y))), WHITE, rng.uniform(0.25, 0.95))
        pygame.draw.circle(image, color, (x, y), rng.choice((1.5, 1.5, 2, 3, 4)))
    far = ((88, 150, 204), (40, 92, 158))
    _draw_mountains(image, rng, SHORE, 4, 120, 330, *far)
    mist = vertical_gradient(2 * WIDTH, 300, ((0, 0, 0), (16, 40, 62)))
    image.blit(mist, (0, 2 * SHORE - 300), special_flags=pygame.BLEND_RGB_ADD)
    near = ((140, 200, 236), (50, 108, 176))
    _draw_mountains(image, rng, SHORE, 5, 40, 160, *near)
    image.blit(mist, (0, 2 * SHORE - 300), special_flags=pygame.BLEND_RGB_ADD)
    _draw_lake(image, rng)
    return pygame.transform.smoothscale(image, (width, height)).convert()


def _draw_lake(image: pygame.Surface, rng) -> None:
    top, depth = 2 * SHORE, 2 * (HEIGHT - SHORE)
    image.blit(vertical_gradient(2 * WIDTH, depth, LAKE), (0, top))
    # Pale mountains upside down
    mirror = image.subsurface((0, top - depth, 2 * WIDTH, depth)).copy()
    mirror = pygame.transform.flip(mirror, False, True)
    mirror.set_alpha(50)
    image.blit(mirror, (0, top))
    for _ in range(26):  # Cracks, flatter far away
        x, y = rng.uniform(0, 2 * WIDTH), top + depth * rng.uniform(0.06, 1) ** 1.3
        near = (y - top) / depth
        points, angle = [(x, y)], rng.uniform(-0.5, 0.5)
        for _ in range(rng.randint(3, 6)):
            length = (40 + 150 * near) * rng.uniform(0.5, 1.2)
            angle += rng.uniform(-0.6, 0.6)
            x += length * math.cos(angle)
            y += length * math.sin(angle) * (0.15 + 0.35 * near)
            points.append((x, max(y, top + 6)))
        color = mix(image.get_at((0, min(int(points[0][1]), 2559))), FROST, 0.34)
        pygame.draw.lines(image, color, False, points, 2 + round(2 * near))
    for _ in range(60):  # Snow blown on the ice
        x, y = rng.uniform(0, 2 * WIDTH), top + depth * rng.uniform(0.02, 1) ** 1.5
        near = (y - top) / depth
        rect = pygame.Rect(0, 0, (60 + 260 * near) * rng.uniform(0.4, 1), 4 + 16 * near)
        rect.center = (x, y)
        color = mix(image.get_at((0, min(int(y), 2559))), FROST, 0.13)
        pygame.draw.ellipse(image, color, rect)
    shore = [(0, top + 20)]  # Snow at the foot of the palace
    for step in range(25):
        wave = 9 * math.sin(step * 1.1) + 6 * math.sin(step * 2.3)
        shore.append((step * 60, top + 18 + wave))
    shore += [(2 * WIDTH, top - 14), (WIDTH, top - 26), (0, top - 14)]
    pygame.draw.polygon(image, (186, 226, 248), shore)
    upper = [(x, y - 10) for x, y in shore]
    pygame.draw.polygon(image, (232, 248, 255), upper)


NUM_LIGHTS = 20


def create_aurora_columns(
    width: int, height: int, bottom: Sequence[int], top: Sequence[int]
) -> List[pygame.Surface]:
    """Vertical rays of light, from dark to bright, drawn with BLEND_RGB_ADD"""
    y = np.linspace(1, 0, height)  # 0 = bottom
    light = np.where(y < 0.1, (y / 0.1) ** 1.6, np.exp(-(y - 0.1) / 0.3))
    light *= np.clip((1 - y) / 0.3, 0, 1)
    ratio = np.clip(y / 0.62, 0, 1)[:, None]
    color = np.array(bottom) * (1 - ratio) + np.array(top) * ratio
    column = light[:, None] * color
    columns = []
    for level in range(NUM_LIGHTS):
        pixels = np.repeat((column * level / (NUM_LIGHTS - 1))[None], width, axis=0)
        image = pygame.surfarray.make_surface(np.clip(pixels, 0, 255).astype(np.uint8))
        columns.append(image.convert())
    return columns

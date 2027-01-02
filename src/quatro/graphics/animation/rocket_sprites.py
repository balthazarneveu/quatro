"""Images of the space shuttle, of the planets and of the space station."""

import math
import random
from typing import Callable, List, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.unicorn_sprites import (
    WHITE,
    create_soft_canvas,
    create_star,
    draw_stroke,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas, vertical_gradient

INK = (30, 34, 66)
TILES, STEEL = (44, 48, 66), (150, 158, 182)
PAPER, PAPER_SHADE = (250, 251, 255), (204, 212, 232)
ORANGE, ORANGE_SHADE, ORANGE_LIGHT = (232, 124, 52), (190, 88, 40), (250, 164, 92)
GOLD = (255, 210, 84)
SHUTTLE_SIZE = (230, 400)
NOZZLE, BOOSTER_NOZZLE = 112, (50, 124)  # Relative to the center
ORBITER, WITH_TANK, FULL = range(3)
LIGHT = np.array((-0.62, -0.42, 0.66), dtype=np.float32)  # From the left, everywhere

# Space shuttle


def _mirror(points: Sequence) -> list:
    """Right half, from the top to the bottom, added to the left one"""
    return [*points, *((-x, y) for x, y in reversed(points) if x != 0)]


def _draw_orbiter(canvas: Canvas) -> None:
    """Seen from above, the nose is at the top"""

    def paint(points, color) -> None:
        canvas.polygon(points, color, outlined=False)

    for x in (-13, 13, 0):
        canvas.box(x, 107, 15, 14, TILES, 4)
        canvas.box(x - 2, 107, 5, 12, STEEL, 2, outlined=False)
    wing = [(18, -42), (30, -8), (66, 56), (72, 66), (72, 84), (20, 94)]
    canvas.polygon(_mirror(wing), PAPER)
    paint([(18, -30), (28, -4), (66, 62), (68, 82), (20, 92)], PAPER_SHADE)
    for side in (-1, 1):
        edge = [(18, -42), (30, -8), (66, 56), (72, 66), (72, 78)]
        edge += [(64, 66), (56, 56), (25, 0)]
        paint([(side * x, y) for x, y in edge], TILES)
        canvas.line((side * 24, 82), (side * 70, 75), STEEL, 2)
        canvas.line((side * 46, 79), (side * 46, 88), STEEL, 2)
    body = [(0, -116), (9, -111), (17, -94), (22, -68), (23, 60), (21, 98)]
    outline = smooth_curve(_mirror(body), 6, closed=True)
    canvas.polygon(outline, PAPER)
    shade = [(0, -112), (9, -108), (17, -94), (22, -68), (23, 60), (21, 98), (12, 98)]
    paint(shade + [(13, 40), (12, -60), (8, -92)], PAPER_SHADE)
    paint([point for point in outline if point[1] < -101], TILES)
    canvas.ellipse(-4, -109, 4, 6, STEEL, 20, outlined=False)
    for side in (-1, 1):  # Windows
        paint(
            [(side * 1.5, -87), (side * 8, -85), (side * 8, -77), (side * 1.5, -78)],
            INK,
        )
        paint(
            [(side * 10, -84), (side * 15, -79), (side * 16, -70), (side * 10, -75)],
            INK,
        )
    canvas.line((-6, -84), (-3, -85), (130, 200, 250), 2)
    canvas.line((-13, -79), (-11, -81), (130, 200, 250), 2)
    line = (176, 186, 212)  # Doors of the cargo bay
    canvas.line((0, -58), (0, 42), line, 2)
    for y in (-58, -33, -8, 17, 42):
        canvas.line((-15, y), (15, y), line, 2)
    for side in (-1, 1):
        canvas.line((side * 15, -58), (side * 15, 42), line, 2)
        canvas.ellipse(side * 14, 76, 17, 46, (236, 240, 250), outlined=False)
        canvas.ellipse(side * 15, 80, 9, 34, PAPER_SHADE, outlined=False)
        canvas.box(side * 14, 96, 9, 7, TILES, 3, outlined=False)
    fin = [(-1.5, 40), (1.5, 40), (4.5, 76), (4.5, 104), (-4.5, 104), (-4.5, 76)]
    canvas.border = 2
    canvas.polygon(fin, PAPER)
    paint([(1, 46), (4.5, 76), (4.5, 104), (1, 104)], STEEL)


def _draw_tank(canvas: Canvas) -> None:
    half = [
        (0, -190),
        (5, -178),
        (20, -152),
        (32, -118),
        (35, -92),
        (35, 78),
        (26, 100),
    ]
    canvas.polygon(smooth_curve(_mirror(half), 6, closed=True), ORANGE)
    shade = [(4, -176), (20, -150), (32, -116), (35, -92), (35, 78), (25, 98), (14, 98)]
    shade += [(19, 60), (19, -90), (12, -140)]
    canvas.polygon(smooth_curve(shade, 5, closed=True), ORANGE_SHADE, outlined=False)
    light = [(-10, -150), (-21, -116), (-25, -86), (-25, 70), (-17, 76), (-16, -90)]
    canvas.polygon(smooth_curve(light, 5, closed=True), ORANGE_LIGHT, outlined=False)
    for y in (-90, -82, -62, -54):
        canvas.line((-34, y), (34, y), ORANGE_SHADE, 2.5)


def _draw_booster(canvas: Canvas, x: float) -> None:
    def place(points):
        return [(x + dx, y) for dx, y in points]

    canvas.polygon(place([(-9, 104), (9, 104), (15, 126), (-15, 126)]), STEEL)
    nose = _mirror([(0, -168), (7, -152), (13, -132), (13, 110)])
    canvas.polygon(place(nose), PAPER)
    shade = [(3, -158), (7, -152), (13, -132), (13, 110), (4, 110)]
    canvas.polygon(place(shade), PAPER_SHADE, outlined=False)
    for y, height in ((-126, 5), (-70, 3), (-10, 3), (50, 3), (96, 7)):
        canvas.box(x, y, 26, height, TILES, 0, outlined=False)


def create_shuttle(stage: int) -> pygame.Surface:
    """The center of the orbiter is in the middle of the image"""
    canvas = create_soft_canvas(*SHUTTLE_SIZE, PAPER_SHADE, outline=INK, border=2)
    if stage == FULL:
        for side in (-1, 1):
            _draw_booster(canvas, side * BOOSTER_NOZZLE[0])
    if stage >= WITH_TANK:
        _draw_tank(canvas)
    _draw_orbiter(canvas)
    return canvas.get()


def create_booster(side: int) -> pygame.Surface:
    canvas = create_soft_canvas(*SHUTTLE_SIZE, PAPER_SHADE, outline=INK, border=2)
    _draw_booster(canvas, side * BOOSTER_NOZZLE[0])
    return canvas.get()


def create_tank() -> pygame.Surface:
    canvas = create_soft_canvas(*SHUTTLE_SIZE, ORANGE, outline=INK, border=2)
    _draw_tank(canvas)
    return canvas.get()


def create_puff(size: int, color) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, color)
    shade = mix(color, (120, 120, 170), 0.22)
    canvas.ellipse(0, 0, size - 2, size - 2, shade, outlined=False)
    light = size * 0.8
    canvas.ellipse(-size * 0.07, -size * 0.07, light, light, color, outlined=False)
    return canvas.get()


def create_glow(size: int, color: Sequence[int], power: float = 2.0) -> pygame.Surface:
    """Soft light, to be drawn with BLEND_RGB_ADD"""
    axis = np.linspace(-1, 1, size, dtype=np.float32)
    distance = np.hypot(axis[:, None], axis[None, :])
    light = np.clip(1 - distance, 0, 1)[..., None] ** power
    return pygame.surfarray.make_surface((light * color).astype(np.uint8)).convert()


def create_gold_star(size: int) -> pygame.Surface:
    """With a dark halo: visible in front of the clouds and of the planets"""
    canvas = create_soft_canvas(size + 24, size + 24, (20, 24, 80))
    for step in range(8):
        width = size * (1.1 - 0.06 * step)
        canvas.ellipse(0, 2, width, width, (20, 24, 80, 14 + 11 * step), 0, False)
    image = canvas.get()
    star = create_star(size, GOLD)
    image.blit(star, star.get_rect(center=image.get_rect().center))
    return image


# Planets: computed with numpy. The arrays are indexed by x, then y


def _create_lattice() -> np.ndarray:
    return np.random.default_rng(7).random((32, 32, 32), dtype=np.float32)


_LATTICE = _create_lattice()


def _sample_noise(x, y, z) -> np.ndarray:
    """One octave, from -1 to 1"""
    corners, ratios = [], []
    for value in (x, y, z):
        floor = np.floor(value)
        ratio = value - floor
        index = floor.astype(np.int32)
        corners.append((index & 31, (index + 1) & 31))
        ratios.append(ratio * ratio * (3 - 2 * ratio))
    (x0, x1), (y0, y1), (z0, z1) = corners
    u, v, w = ratios
    planes = []
    for k in (z0, z1):
        first, second = _LATTICE[x0, y0, k], _LATTICE[x0, y1, k]
        first = first + (_LATTICE[x1, y0, k] - first) * u
        second = second + (_LATTICE[x1, y1, k] - second) * u
        planes.append(first + (second - first) * v)
    return 2 * (planes[0] + (planes[1] - planes[0]) * w) - 1


def noise(x, y, z, octaves: int = 4) -> np.ndarray:
    """Smooth random values around 0, from about -1 to 1.

    The large details are computed in small images, then enlarged: much faster
    """
    axes = [np.asarray(axis, dtype=np.float32) for axis in (x, y, z)]
    shape = np.broadcast_shapes(*(axis.shape for axis in axes))
    axes = [np.broadcast_to(axis, shape) for axis in axes]
    steps = [np.abs(np.diff(axis[::7, ::7], axis=k)) for axis in axes for k in (0, 1)]
    spacing = max(float(np.median(step)) for step in steps) / 7 + 1e-6
    total, weight = np.zeros(shape, np.float32), 0.8
    for octave in range(octaves):
        scale = 2.03**octave
        step = min(max(int(0.3 / (spacing * scale)), 1), 12)
        part = slice(step // 2, None, step)
        points = [axis[part, part] * scale + 11.3 * octave + 200 for axis in axes]
        value = _sample_noise(*points)
        if step > 1:
            value = cv2.resize(value, shape[::-1], interpolation=cv2.INTER_LINEAR)
        total += weight * value
        weight *= 0.5
    return total


def blend(color, other, ratio) -> np.ndarray:
    """Colors or images, mixed by an array"""
    ratio = np.clip(ratio, 0, 1)[..., None]
    first, second = np.asarray(color, np.float32), np.asarray(other, np.float32)
    return first * (1 - ratio) + second * ratio


def to_surface(color: np.ndarray, alpha: np.ndarray) -> pygame.Surface:
    surface = pygame.Surface(alpha.shape, pygame.SRCALPHA)
    pygame.surfarray.pixels3d(surface)[:] = np.clip(color, 0, 255).astype(np.uint8)
    pixels = pygame.surfarray.pixels_alpha(surface)
    pixels[:] = (255 * np.clip(alpha, 0, 1)).astype(np.uint8)
    del pixels
    return surface


def _light_ball(x, y, z, height=None, relief=1.0, light=LIGHT) -> np.ndarray:
    """0 in the night, 1 in front of the sun. height: of the mountains"""
    if height is not None:
        slope_x, slope_y = np.gradient(height)
        x, y = x - relief * slope_x, y - relief * slope_y
        length = np.sqrt(x * x + y * y + z * z) + 1e-6
        x, y, z = x / length, y / length, z / length
    return np.clip(1.12 * (x * light[0] + y * light[1] + z * light[2]) + 0.1, 0, 1)


def _enlarge(image: np.ndarray, shape: Sequence[int]) -> np.ndarray:
    if image.shape[:2] == tuple(shape):
        return image
    return cv2.resize(image.astype(np.float32), shape[::-1])


def create_planet(
    radius: int, paint: Callable, air: Sequence[int], halo: float = 0.05
) -> pygame.Surface:
    """Args:
    paint: gives the color and the height of the points x, y, z of the sphere
    air: color of the atmosphere, its width is halo * radius
    """
    half = int(radius * (1 + 4 * halo)) + 2
    axis = np.arange(-half, half + 1, dtype=np.float32) / radius
    x, y = np.meshgrid(axis, axis, indexing="ij")
    distance = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - distance**2, 0, 1))
    step = 2 if radius > 200 else 1  # Faster
    color, height = paint(*(axis[::step, ::step] for axis in (x, y, z)))
    color = _enlarge(color, x.shape)
    height = None if height is None else _enlarge(height, x.shape)
    light = _light_ball(x, y, z, height, 0.02 * radius)
    image = blend(np.multiply(color, 0.07) + (5, 7, 24), color, light**0.85)
    rim = np.clip(distance, 0, 1) ** 9 * light
    image = blend(image, air, 0.55 * rim)
    inside = np.clip((1 - distance) * radius + 0.5, 0, 1)
    sunny = np.clip(0.75 * (x * LIGHT[0] + y * LIGHT[1]) + 0.5, 0, 1)
    around = np.exp(-np.clip(distance - 1, 0, None) / halo) * sunny**1.5 * 0.5
    edge = np.clip((half / radius - distance) / (2 * halo), 0, 1)
    image = blend(air, image, inside)
    return to_surface(image, np.maximum(inside, around * edge))


def _add_craters(height, x, y, z, count: int, seed: int, sizes) -> None:
    generator = random.Random(seed)
    for _ in range(count):
        angle, length = generator.uniform(0, 2 * math.pi), generator.random() ** 0.5
        cx, cy = 0.96 * length * math.cos(angle), 0.96 * length * math.sin(angle)
        cz = math.sqrt(1 - cx * cx - cy * cy)
        size = sizes[0] + (sizes[1] - sizes[0]) * generator.random() ** 3
        ratio = np.sqrt((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) / size
        bowl = 0.3 * np.clip(ratio**2 - 1, -0.75, 0)
        height += size * (bowl + 0.14 * np.exp(-(((ratio - 1) / 0.2) ** 2)))


def paint_moon(x, y, z):
    seas = noise(1.5 * x + 3, 1.5 * y, 1.5 * z, 4)
    color = blend((226, 226, 232), (136, 142, 164), np.clip(4 * seas - 0.1, 0, 1))
    color *= (1 + 0.14 * noise(7 * x, 7 * y, 7 * z, 3))[..., None]
    height = 0.012 * noise(9 * x, 9 * y, 9 * z, 3)
    craters = np.zeros_like(height)
    _add_craters(craters, x, y, z, 48, 4, (0.04, 0.24))
    height += 2.2 * craters
    color *= (1 + np.clip(6 * craters, -0.3, 0.12))[..., None]
    # Young crater, with its white rays
    dx, dy = x + 0.18, y - 0.52
    angle = np.arctan2(dy, dx)
    rays = np.clip(noise(3.2 * np.cos(angle), 3.2 * np.sin(angle), 0.5, 2), 0, 1)
    color = blend(color, WHITE, 1.3 * rays * np.exp(-np.hypot(dx, dy) / 0.28))
    return color, height


def paint_mars(x, y, z):
    spots = noise(1.7 * x + 7, 2.6 * y + 2, 1.7 * z, 5)
    color = blend((236, 136, 84), (146, 70, 58), 2.4 * spots)
    color = blend(color, (250, 178, 122), -1.6 * spots)
    canyon = np.abs(y - 0.08 + 0.1 * x + 0.08 * noise(4 * x, 4 * y, 1, 3))
    length = np.clip(1.5 - np.abs(x + 0.05) / 0.36, 0, 1)
    color = blend(color, (112, 50, 46), np.clip(1 - canyon / 0.03, 0, 1) * length)
    pole = y + 0.1 * x + 0.05 * noise(6 * x, 6 * y, 6 * z, 3)
    color = blend(color, (255, 250, 246), np.clip((-0.84 - pole) * 30, 0, 1))
    color = blend(color, (255, 250, 246), np.clip((pole - 0.92) * 30, 0, 1))
    height = 0.02 * noise(5 * x, 5 * y, 5 * z, 4)
    _add_craters(height, x, y, z, 12, 9, (0.03, 0.1))
    return color, height


JUPITER_BANDS = (
    (-1.0, (150, 132, 128)),
    (-0.72, (196, 172, 152)),
    (-0.55, (236, 218, 190)),
    (-0.43, (196, 146, 110)),
    (-0.33, (248, 236, 214)),
    (-0.2, (186, 112, 76)),
    (-0.08, (206, 134, 92)),
    (0.0, (252, 242, 222)),
    (0.1, (244, 226, 196)),
    (0.18, (190, 122, 88)),
    (0.32, (214, 160, 120)),
    (0.42, (248, 232, 206)),
    (0.56, (206, 166, 134)),
    (0.7, (226, 204, 178)),
    (1.0, (150, 130, 126)),
)
SATURN_BANDS = (
    (-1.0, (190, 160, 116)),
    (-0.6, (226, 196, 144)),
    (-0.35, (246, 222, 172)),
    (-0.1, (232, 198, 142)),
    (0.1, (250, 230, 186)),
    (0.4, (222, 186, 132)),
    (1.0, (184, 150, 110)),
)


def _bands(bands: Sequence, latitude: np.ndarray) -> np.ndarray:
    levels = [level for level, _ in bands]
    channels = zip(*(color for _, color in bands))
    return np.stack([np.interp(latitude, levels, c) for c in channels], axis=-1)


def paint_jupiter(x, y, z):
    tilt = math.radians(-9)
    x, y = (
        x * math.cos(tilt) - y * math.sin(tilt),
        x * math.sin(tilt) + y * math.cos(tilt),
    )
    swirl = noise(3 * x, 11 * y, 3 * z, 4)
    wave = 0.045 * swirl + 0.02 * np.sin(13 * x + 9 * swirl)
    dx, dy = (x + 0.3) / 0.25, (y - 0.3) / 0.13  # Great red spot
    spot = np.hypot(dx, dy)
    color = _bands(JUPITER_BANDS, y + wave * np.clip(spot - 0.6, 0.2, 1))
    color *= (1 + 0.07 * noise(5 * x, 34 * y + 4 * swirl, 5 * z, 3))[..., None]
    color = blend(color, (252, 236, 212), np.clip((1.32 - spot) * 5, 0, 1))
    red = blend((206, 84, 58), (232, 130, 92), 0.5 + 0.5 * np.sin(9 * spot))
    return blend(color, red, np.clip((1 - spot) * 7, 0, 1)), None


def create_saturn(radius: int) -> pygame.Surface:
    """With its rings, seen a bit from above"""
    lean, opening = math.radians(-17), 0.3
    half_x, half_y = int(2.34 * radius), int(1.3 * radius)
    x, y = np.meshgrid(
        np.arange(-half_x, half_x + 1, dtype=np.float32) / radius,
        np.arange(-half_y, half_y + 1, dtype=np.float32) / radius,
        indexing="ij",
    )
    u = x * math.cos(lean) + y * math.sin(lean)
    v = y * math.cos(lean) - x * math.sin(lean)
    distance = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - distance**2, 0, 1))
    latitude = v - 0.24 * z + 0.012 * noise(3 * u, 12 * v, z, 3)
    color = _bands(SATURN_BANDS, latitude)
    ring = np.hypot(u, v / opening)
    # Shadow of the rings on the planet
    shadow = np.hypot(u - 0.1, (v + 0.1) / opening)
    dark = np.clip(1 - np.abs(shadow - 1.5) * 3, 0, 1) * (v > -0.1)
    light = _light_ball(x, y, z) * (1 - 0.35 * dark)
    ball = blend(np.multiply(color, 0.07) + (5, 7, 24), color, light**0.85)
    inside = np.clip((1 - distance) * radius + 0.5, 0, 1)
    # Rings: radius, opacity, color
    levels = (1.2, 1.24, 1.5, 1.54, 1.93, 1.95, 2.01, 2.03, 2.25, 2.28)
    alphas = (0.0, 0.3, 0.45, 0.95, 0.95, 0.06, 0.06, 0.8, 0.7, 0.0)
    alpha = np.interp(ring, levels, alphas)
    profile = np.linspace(1, 2.4, 400, dtype=np.float32)
    middle = np.full_like(profile, 0.5)
    grooves = _sample_noise(26 * profile, middle, middle)
    grooves += 0.5 * _sample_noise(61 * profile, middle, middle)
    grooves = 0.5 + 0.45 * np.interp(ring, profile, grooves)
    rings = blend((178, 150, 118), (255, 236, 196), grooves)
    # Shadow of the planet on the rings: behind, on the right
    hidden = (np.hypot(u - 0.55, v + 0.12) < 1.0) & (v < 0) & (u > 0)
    rings[hidden] *= 0.25
    front = alpha * (v > 0)
    image = blend(rings, ball, inside)
    image = blend(image, rings, front * inside)
    return to_surface(image, np.maximum(inside, alpha))


def create_comet(size: int) -> pygame.Surface:
    """Flying down to the left: its tails are on the other side. Centered on the head"""
    axis = np.linspace(-1, 1, size, dtype=np.float32)
    x, y = np.meshgrid(axis, axis, indexing="ij")
    image, alpha = np.zeros((size, size, 3), np.float32), np.zeros((size, size))
    for degrees, spread, length, color in (
        (-58, 0.10, 0.62, (110, 190, 255)),
        (-42, 0.24, 0.5, (255, 236, 206)),
    ):
        angle = math.radians(degrees)
        along = x * math.cos(angle) + y * math.sin(angle)
        across = y * math.cos(angle) - x * math.sin(angle)
        across = across - 0.16 * np.clip(along, 0, 1) ** 2
        width = 0.022 + spread * np.clip(along, 0, 2)
        light = np.exp(-((across / width) ** 2)) * np.exp(
            -np.clip(along, 0, 2) / length
        )
        light *= np.clip(along * 30 + 1, 0, 1)
        light *= 0.85 + 0.3 * noise(26 * across / (width + 0.1), along, 0.5, 3)
        light *= np.clip((1 - np.maximum(np.abs(x), np.abs(y))) * 5, 0, 1)
        image += light[..., None] * np.array(color, np.float32)
        alpha += light
    distance = np.hypot(x, y)
    head = np.exp(-((distance / 0.07) ** 2)) + 0.5 * np.exp(-distance / 0.08)
    image += head[..., None] * np.array((225, 250, 255), np.float32)
    alpha += head
    image /= np.maximum(alpha, 1e-3)[..., None]
    return to_surface(image, np.clip(alpha, 0, 1) * (alpha > 0.02))


def create_asteroids(
    radius: int, variant: int, angles: Sequence[float]
) -> List[pygame.Surface]:
    """Turned, but always lit from the left"""
    half = int(1.3 * radius) + 2
    axis = np.arange(-half, half + 1, dtype=np.float32) / radius
    x, y = np.meshgrid(axis, axis, indexing="ij")
    distance = np.hypot(x, y) + 1e-6
    edge = 1 + 0.42 * noise(1.1 * x / distance + 5 * variant, 1.1 * y / distance, 1, 2)
    edge *= np.sqrt(1 - 0.3 * (y / distance) ** 2)
    ratio = distance / edge
    x, y, z = x / edge, y / edge, np.sqrt(np.clip(1 - ratio**2, 0, 1))
    height = 0.1 * noise(2.6 * x + 9 * variant, 2.6 * y, 2.6 * z, 4)
    _add_craters(height, x, y, z, 9, 20 + variant, (0.1, 0.34))
    base = ((172, 152, 140), (160, 150, 158), (186, 156, 128))[variant]
    color = np.multiply(base, (1 + 2.0 * height)[..., None])
    dark = np.multiply(color, 0.16) + (8, 10, 30)
    alpha = np.clip((1 - ratio) * radius + 0.5, 0, 1)
    images = []
    for angle in angles:
        direction = pygame.Vector2(float(LIGHT[0]), float(LIGHT[1])).rotate(-angle)
        light = (direction.x, direction.y, LIGHT[2])
        light = _light_ball(x, y, z, height, 0.5 * radius, light)
        image = to_surface(blend(dark, color, light), alpha)
        images.append(pygame.transform.rotozoom(image, -angle, 1))
    return images


# Earth


def _sea_and_land(x, y, z, seed: float):
    land = noise(2.4 * x + seed, 3.4 * y, 2.4 * z, 5)
    warp = noise(4 * x, 4 * y + seed, 4 * z, 3)
    clouds = noise(4.5 * x + 1.3 * warp, 9 * y + 1.3 * warp, 4.5 * z + seed, 5)
    return land, clouds


def create_horizon(
    width: int, height: int, radius: float, margin: int, sun: float = -1.0
) -> pygame.Surface:
    """Top of the Earth, with its thin blue air.

    Args:
        margin: pixels above the top of the Earth
        sun: when positive, place of the rising sun on the image, from 0 to 1. Night below
    """
    size = width, height
    width, height, radius, margin = width // 2, height // 2, radius / 2, margin / 2
    x, y = np.meshgrid(
        np.arange(width, dtype=np.float32) - width / 2,
        np.arange(height, dtype=np.float32) - margin - radius,
        indexing="ij",
    )
    x, y = x / radius, y / radius
    distance = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - distance**2, 0, 1))
    depth = (1 - distance) * radius / (width / 720)  # In pixels of the reference screen
    land, clouds = _sea_and_land(x, y, z, 3.0 if sun < 0 else 5.0)
    if sun < 0:
        sea = blend((24, 92, 190), (40, 150, 214), 2 * land + 1)
        ground = blend((92, 158, 92), (206, 178, 118), 3.0 * land - 0.3)
        color = blend(sea, ground, 22 * (land - 0.08))
        color = blend(color, WHITE, 2.6 * clouds)
        color = blend(color, (120, 196, 255), 0.85 * np.exp(-depth / 42))
        color *= np.clip(1.0 - 0.38 * (x * radius / width + 0.5), 0, 1)[..., None]
        air, glow = (110, 196, 255), np.full_like(x, 0.85)
    else:
        color = blend((10, 18, 52), (26, 32, 62), 22 * (land - 0.02))
        color = blend(color, (62, 74, 122), 1.7 * clouds)
        gap = (x * radius / width + 0.5 - sun) / 0.3
        glow = 0.35 + 0.65 * np.exp(-(gap**2))
        air = blend((60, 130, 255), (255, 190, 120), np.exp(-((gap * 1.1) ** 2)))
        color = blend(color, air, glow * np.exp(-depth / 20) * 0.9)
        color = blend(color, (255, 150, 90), 0.5 * (glow - 0.35) * np.exp(-depth / 90))
    inside = np.clip((1 - distance) * radius + 0.5, 0, 1)
    above = np.clip(-depth, 0, None)
    light = glow * (0.75 * np.exp(-above / 9) + 0.5 * np.exp(-above / 34))
    light *= np.clip((margin / (width / 720) - above) / 40, 0, 1)
    image = to_surface(blend(air, color, inside), np.maximum(inside, light))
    image = pygame.transform.smoothscale(image, size)
    if sun >= 0:
        cities = noise(6 * x, 6 * y, 6 * z + 4, 3) + 0.7 * land - 0.9 * clouds
        _add_cities(image, cities, depth, size[0] / 720)
    return image


def _add_cities(image, density: np.ndarray, depth: np.ndarray, zoom: float) -> None:
    """Golden lights in the night, close to each other in the cities"""
    generator = random.Random(6)
    width, height = density.shape
    for _ in range(9000):
        x, y = generator.randrange(width), generator.randrange(height)
        chance = (density[x, y] - 0.12) * min(depth[x, y] / 60, 1.0)
        if depth[x, y] < 0 or generator.random() > 1.7 * chance:
            continue
        x, y = 2 * x + generator.random(), 2 * y + generator.random()
        size = generator.choice((0.8, 1.0, 1.0, 1.4, 1.8)) * zoom
        color = mix((214, 130, 60), (255, 232, 170), generator.random())
        pygame.draw.circle(image, color, (x, y), size)


# Skies


def create_day_sky(width: int, height: int, zoom: float) -> pygame.Surface:
    """Morning light at the bottom, above the sea"""
    colors = [(24, 74, 176), (44, 112, 214), (84, 158, 238), (136, 198, 248)]
    colors += [(190, 224, 248), (255, 220, 180), (255, 190, 134), (255, 190, 134)]
    image = vertical_gradient(width, height, colors)
    center = int(0.2 * width), int(height - 560 * zoom)
    glow = create_glow(int(760 * zoom), (50, 42, 20), 1.8)
    image.blit(glow, glow.get_rect(center=center), special_flags=pygame.BLEND_RGB_ADD)
    pygame.draw.circle(image, (255, 253, 238), center, 46 * zoom)
    return image


SPACE = ((7, 8, 34), (8, 9, 38), (10, 10, 44), (8, 12, 46), (8, 16, 58), (14, 34, 92))
NEBULA_Y = 1060  # Of its center in the image of the space


def create_space(width: int, height: int, zoom: float) -> pygame.Surface:
    """Very tall: the travel goes from the bottom to the top"""
    image = vertical_gradient(width, height, SPACE)
    _add_nebula(image, zoom)
    generator = random.Random(12)
    for index in range(round(height / zoom * 0.34)):
        x, y = generator.uniform(0, width - 1), generator.uniform(0, height - 1)
        size = generator.choice((1, 1, 1.3, 1.6, 2.4)) * zoom
        color = generator.choice((WHITE, WHITE, (190, 220, 255), (255, 232, 200)))
        color = mix(image.get_at((int(x), int(y))), color, generator.uniform(0.3, 1.0))
        pygame.draw.circle(image, color, (x, y), size)
        if index % 34 == 0:  # Bright ones, with a cross
            for dx, dy in ((8, 0), (0, 8)):
                start = x - dx * zoom, y - dy * zoom
                pygame.draw.line(image, color, start, (x + dx * zoom, y + dy * zoom))
    return image


def _add_nebula(image: pygame.Surface, zoom: float) -> None:
    """Glowing gas and dark dust, computed in a small image"""
    step = 4 * zoom
    columns, rows = int(image.get_width() / step), int(image.get_height() / step)
    x, y = np.meshgrid(
        np.arange(columns, dtype=np.float32) * 4 / 720,
        np.arange(rows, dtype=np.float32) * 4 / 720,
        indexing="ij",
    )
    warp = noise(1.6 * x, 1.6 * y, 3.5, 4)
    gas = noise(2.1 * x + 1.5 * warp, 2.1 * y + 0.8 * warp, 7.5, 5)
    dust = noise(2.7 * x - 1.2 * warp, 2.7 * y + 1.4 * warp, 1.5, 5)
    across = (y - NEBULA_Y / 720) + 0.5 * (x - 0.5)
    shape = np.exp(-((across / 0.5) ** 2))
    heart = np.exp(-((across / 0.32) ** 2) - ((x - 0.56) / 0.36) ** 2)
    light = np.clip(0.62 * shape + 0.9 * gas * shape + 0.25 * heart, 0, 1.2)
    color = blend((54, 44, 150), (206, 62, 140), 0.5 + 1.6 * gas + 0.3 * shape)
    color = blend(color, (70, 190, 210), 1.5 * heart + 1.2 * warp - 0.2)
    color = blend(color, (255, 214, 170), 1.3 * heart * (0.5 + gas) - 0.12)
    color *= (light * np.clip(1 - 1.7 * np.clip(dust, 0, 1), 0.12, 1))[..., None] * 0.8
    faint = np.clip(0.3 + gas, 0, 1)[..., None] * np.array((16, 14, 44))
    small = pygame.surfarray.make_surface(
        np.clip(color + faint, 0, 255).astype(np.uint8)
    )
    large = pygame.transform.smoothscale(small.convert(), image.get_size())
    image.blit(large, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


def create_deck(width: int, height: int) -> pygame.Surface:
    """Thick clouds on the whole width: opaque in the middle"""
    canvas = create_soft_canvas(width, height, (206, 222, 246))
    generator = random.Random(3)
    rows = 9
    for row in range(rows):  # From the top to the bottom
        ratio = row / (rows - 1)
        y = (ratio - 0.5) * (height - 250)
        color = mix((250, 250, 255), (176, 202, 240), ratio)
        shade = mix(color, (130, 164, 222), 0.25)
        puffs = []
        for index in range(7):
            x = (index / 6 - 0.5) * (width + 60) + generator.uniform(-40, 40)
            puffs.append(
                (x, y + generator.uniform(-34, 34), generator.uniform(190, 250))
            )
        for x, top, size in puffs:
            canvas.ellipse(x, top + 8, size, size * 0.86, shade, outlined=False)
        for x, top, size in puffs:
            canvas.ellipse(x - 6, top, size * 0.94, size * 0.78, color, outlined=False)
    return canvas.get()


# Launch pad

PAD_IMAGE_TOP = 430  # On the screen, before the take-off
TOWER_X, TOWER_TOP, TOWER_BOTTOM = 148, 560, 884  # x relative to the center
ARM_Y = 690


def _draw_palm(canvas: Canvas, x: float, y: float, scale: float) -> None:
    trunk = [(x, y), (x + 6 * scale, y - 50 * scale), (x + 16 * scale, y - 96 * scale)]
    draw_stroke(canvas, smooth_curve(trunk, 8), (150, 108, 82), 9 * scale)
    top_x, top_y = trunk[-1]
    for angle, color in (
        (-160, (46, 132, 96)),
        (-20, (46, 132, 96)),
        (-200, (66, 164, 108)),
        (20, (66, 164, 108)),
        (-125, (88, 188, 120)),
        (-55, (88, 188, 120)),
    ):
        turn = math.radians(angle)
        dx, dy = math.cos(turn), math.sin(turn)
        leaf = [(top_x, top_y)]
        leaf.append((top_x + 30 * scale * dx, top_y + (30 * dy - 12) * scale))
        leaf.append((top_x + 60 * scale * dx, top_y + (44 * dy + 12) * scale))
        leaf.append((top_x + 28 * scale * dx, top_y + (26 * dy + 2) * scale))
        canvas.polygon(smooth_curve(leaf, 6, closed=True), color, outlined=False)


def create_launch_pad() -> pygame.Surface:
    """Sea, beach, and the tower. Transparent above the sea"""
    height = 1290 - PAD_IMAGE_TOP
    canvas = create_soft_canvas(
        720, height, (120, 190, 220), offset=(0, -PAD_IMAGE_TOP - height / 2)
    )
    sea = vertical_gradient(
        1440, 260, [(150, 206, 226), (64, 160, 206), (40, 128, 188)]
    )
    canvas.image.blit(sea, canvas._point(-360, 764))
    generator = random.Random(8)
    for _ in range(70):  # Sun on the waves
        y = 768 + 92 * generator.random() ** 1.5
        x = -216 + generator.gauss(0, 30 + 0.5 * (y - 764))
        length = generator.uniform(6, 26)
        canvas.line((x - length, y), (x + length, y), (255, 238, 204), 2)
    sand = [(-380, 868), (-200, 850), (-40, 860), (140, 846), (380, 858)]
    frame = [(380, 1300), (-380, 1300)]
    foam = [(x, y - 6) for x, y in smooth_curve(sand, 10)]
    canvas.polygon(foam + frame, (236, 248, 250), outlined=False)
    canvas.polygon(smooth_curve(sand, 10) + frame, (246, 220, 170), outlined=False)
    grass = [(-380, 902), (-230, 884), (-60, 892), (150, 882), (380, 894)]
    for shift, color in ((0, (112, 184, 112)), (70, (128, 200, 120))):
        points = [(x, y + shift) for x, y in smooth_curve(grass, 10)]
        canvas.polygon(points + frame, color, outlined=False)
    for _ in range(60):
        x, y = generator.uniform(-350, 350), generator.uniform(930, 1280)
        size = 10 + (y - 900) * 0.09
        color = generator.choice(((98, 172, 104), (148, 214, 132)))
        canvas.ellipse(x, y, 2.4 * size, 0.8 * size, color, outlined=False)
    # Road, and the platform in concrete
    canvas.polygon(
        [(-92, 950), (92, 950), (230, 1300), (-230, 1300)], (214, 206, 196), 0
    )
    canvas.polygon([(-22, 950), (22, 950), (56, 1300), (-56, 1300)], (150, 196, 124), 0)
    base = [(-196, 918), (226, 918), (262, 976), (-232, 976)]
    canvas.polygon(base, (206, 208, 218), outlined=False)
    canvas.polygon(
        [(-232, 976), (262, 976), (258, 998), (-228, 998)], (164, 168, 186), 0
    )
    canvas.polygon([(-52, 930), (52, 930), (66, 976), (-66, 976)], (70, 70, 92), 0)
    for x, y, scale in ((-318, 906, 0.95), (-262, 930, 1.25), (322, 926, 1.3)):
        _draw_palm(canvas, x, y, scale)
    _draw_tower(canvas)
    canvas.box(0, 902, 176, 34, (110, 116, 142), 5, outlined=False)
    canvas.box(0, 890, 184, 11, (164, 170, 194), 4, outlined=False)
    for x in range(-76, 77, 19):
        canvas.line((x, 898), (x + 10, 917), (84, 90, 116), 3)
    return canvas.get()


def _draw_tower(canvas: Canvas) -> None:
    left, right = TOWER_X - 26, TOWER_X + 26
    back, front, light = (150, 74, 66), (204, 98, 78), (236, 146, 118)
    canvas.line((TOWER_X, TOWER_TOP), (TOWER_X, TOWER_TOP - 100), (236, 240, 250), 5)
    canvas.line((TOWER_X, TOWER_TOP - 60), (TOWER_X, TOWER_TOP - 84), front, 5)
    step = (TOWER_BOTTOM + 36 - TOWER_TOP) / 8
    for index in range(8):
        top, bottom = TOWER_TOP + index * step, TOWER_TOP + (index + 1) * step
        canvas.line((left, top), (right, bottom), back, 4)
        canvas.line((right, top), (left, bottom), back, 4)
    for x in (left, right):
        canvas.line((x, TOWER_TOP), (x, TOWER_BOTTOM + 36), front, 8)
        canvas.line((x - 2, TOWER_TOP), (x - 2, TOWER_BOTTOM + 36), light, 2)
    for index in range(9):
        y = TOWER_TOP + index * step
        canvas.box(TOWER_X, y, 66, 7, front, 2, outlined=False)
        canvas.line((TOWER_X - 32, y - 2), (TOWER_X + 32, y - 2), light, 2)


def create_arm() -> pygame.Surface:
    """Bridge between the tower and the shuttle. It goes back before the take-off"""
    canvas = create_soft_canvas(110, 30, STEEL)
    canvas.box(0, 0, 106, 20, (220, 226, 240), 4, outlined=False)
    canvas.box(0, 6, 106, 7, STEEL, 2, outlined=False)
    for x in range(-44, 45, 15):
        canvas.box(x, -3, 7, 7, (90, 106, 150), 1, outlined=False)
    return canvas.get()


def create_gull(wing: int) -> pygame.Surface:
    """Far away. 3 positions of the wings"""
    canvas = create_soft_canvas(70, 50, WHITE)
    tip = (-15, -3, 10)[wing]
    for side in (-1, 1):
        points = [(0, 0), (side * 13, -7 + tip * 0.3), (side * 29, tip)]
        curve = smooth_curve(points, 8)
        for index, (x, y) in enumerate(curve):
            size = 7 * (1 - 0.7 * index / len(curve))
            color = (110, 124, 156) if index > 0.8 * len(curve) else WHITE
            canvas.ellipse(x, y, size, size, color, outlined=False)
    canvas.ellipse(0, 1, 10, 9, WHITE, outlined=False)
    return canvas.get()


# Satellites and astronaut


def _draw_panel(canvas, x, y, width, height, cells, color, frame=PAPER) -> None:
    canvas.box(x, y, width, height, frame, 2, outlined=False)
    columns, rows = cells
    size = (width - 3) / columns, (height - 3) / rows
    for column in range(columns):
        for row in range(rows):
            left = x - (width - 3) / 2 + (column + 0.5) * size[0]
            top = y - (height - 3) / 2 + (row + 0.5) * size[1]
            tint = mix(color, WHITE, 0.3 * (1 - (column + row) / (columns + rows)))
            canvas.box(left, top, size[0] - 1.6, size[1] - 1.6, tint, 0, outlined=False)


def create_satellite(variant: int, lamp: bool) -> pygame.Surface:
    """With a golden body, or a space telescope"""
    canvas = create_soft_canvas(290, 190, STEEL)
    blue = (36, 84, 190)
    if variant == 0:
        canvas.box(0, 0, 210, 6, STEEL, 2, outlined=False)
        for side in (-1, 1):
            _draw_panel(canvas, side * 88, 0, 100, 48, (5, 2), blue)
        canvas.box(0, 2, 50, 62, (238, 178, 66), 6, outlined=False)
        canvas.box(14, 2, 20, 62, (200, 136, 48), 6, outlined=False)
        canvas.line((-20, -12), (20, -12), (255, 224, 140), 2.5)
        canvas.line((-20, 14), (20, 14), (255, 224, 140), 2.5)
        canvas.line((0, 30), (0, 52), STEEL, 5)
        canvas.ellipse(0, 54, 62, 26, PAPER_SHADE, outlined=False)
        canvas.ellipse(0, 50, 62, 24, PAPER, outlined=False)
        canvas.line((0, 50), (0, 72), STEEL, 3)
        light = 0, -40
        canvas.line((0, -28), light, STEEL, 3)
    else:
        for side in (-1, 1):
            _draw_panel(canvas, 0, side * 58, 92, 34, (5, 2), blue)
        canvas.box(0, 0, 6, 90, STEEL, 2, outlined=False)
        canvas.box(6, 0, 168, 56, (186, 196, 218), 8, outlined=False)
        canvas.box(6, -9, 168, 30, (232, 238, 250), 8, outlined=False)
        canvas.box(6, -17, 160, 6, WHITE, 3, outlined=False)
        for x in (-38, 2, 42):
            canvas.box(x, 0, 4, 56, STEEL, 0, outlined=False)
        canvas.box(-84, 0, 14, 60, TILES, 5, outlined=False)
        lid = [(-90, -28), (-122, -54), (-126, -48), (-94, -20)]
        canvas.polygon(lid, PAPER_SHADE, outlined=False)
        light = 98, 0
        canvas.box(92, 0, 8, 26, STEEL, 2, outlined=False)
    if lamp:
        canvas.ellipse(*light, 22, 22, (255, 90, 90, 90), outlined=False)
    canvas.ellipse(*light, 10, 10, (255, 120, 110) if lamp else (140, 50, 60), 0, 0)
    return canvas.get()


def _draw_limb(canvas, points, width: float, joint) -> None:
    for grow, color in ((2.5, INK), (0, PAPER)):
        draw_stroke(canvas, points, color, width + 2 * grow)
    (x, y), (end_x, end_y) = points[0], points[-1]
    dx, dy = end_x - x, end_y - y
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * width * 0.48, dx / length * width * 0.48
    for ratio, color in ((0.45, PAPER_SHADE), (0.78, joint)):
        cx, cy = x + dx * ratio, y + dy * ratio
        canvas.line((cx - nx, cy - ny), (cx + nx, cy + ny), color, 4)


def create_astronaut(wave: int) -> pygame.Surface:
    """Floating, waving one arm: 3 positions. Golden visor"""
    canvas = create_soft_canvas(220, 250, PAPER_SHADE, outline=INK, border=2)
    red = (232, 84, 76)
    canvas.box(0, 2, 96, 104, (196, 204, 224), 16)
    _draw_limb(canvas, [(-17, 52), (-25, 76), (-20, 100)], 29, red)
    _draw_limb(canvas, [(17, 52), (32, 70), (42, 92)], 29, red)
    canvas.ellipse(-22, 107, 36, 22, STEEL, 5)
    canvas.ellipse(48, 99, 36, 22, STEEL, -25)
    _draw_limb(canvas, [(-36, -4), (-60, 14), (-70, 36)], 24, red)
    canvas.ellipse(-73, 43, 24, 22, STEEL)
    angle = math.radians((-38, -62, -86)[wave])
    elbow = 64, -14
    hand = elbow[0] + 40 * math.cos(angle), elbow[1] + 40 * math.sin(angle)
    _draw_limb(canvas, [(34, -6), elbow, hand], 24, red)
    for turn in (-0.6, 0, 0.6):
        x = hand[0] + 15 * math.cos(angle + turn)
        y = hand[1] + 15 * math.sin(angle + turn)
        canvas.ellipse(x, y, 10, 10, STEEL)
    canvas.ellipse(*hand, 24, 24, STEEL, outlined=False)
    canvas.box(0, 20, 72, 78, PAPER, 22)
    canvas.box(26, 22, 14, 62, PAPER_SHADE, 7, outlined=False)
    canvas.box(0, 22, 40, 26, (182, 192, 216), 6, outlined=False)
    for x, color in ((-11, red), (0, GOLD), (11, (90, 190, 240))):
        canvas.ellipse(x, 18, 7, 7, color, outlined=False)
    canvas.box(0, 28, 28, 5, TILES, 2, outlined=False)
    canvas.ellipse(0, -50, 88, 84, PAPER)
    canvas.ellipse(0, -47, 70, 60, TILES, outlined=False)
    canvas.ellipse(0, -47, 64, 54, (214, 140, 48), outlined=False)
    canvas.ellipse(-4, -53, 54, 38, (250, 192, 82), outlined=False)
    canvas.ellipse(-12, -60, 28, 15, (255, 240, 190), 20, outlined=False)
    return canvas.get()


# Space station. The parts are in the order of the construction

STATION_SIZE = (680, 420)
DOCK_Y = 156  # Bottom of the station, relative to its center
TRUSS_Y = -22


def _module(
    canvas, x, y, width, height, windows: Sequence[Tuple[float, float]]
) -> None:
    """Cylinder, vertical or horizontal"""
    radius = min(width, height) * 0.28
    canvas.box(x, y, width, height, (232, 236, 246), radius)
    if width < height:
        canvas.box(x + width * 0.3, y, width * 0.34, height - 6, PAPER_SHADE, 7, False)
        for dy in (-0.36, 0.36):
            canvas.box(x, y + dy * height, width, 4, STEEL, 0, outlined=False)
    else:
        canvas.box(x, y + height * 0.3, width - 6, height * 0.34, PAPER_SHADE, 7, False)
        for dx in (-0.36, 0.36):
            canvas.box(x + dx * width, y, 4, height, STEEL, 0, outlined=False)
    for dx, dy in windows:
        canvas.ellipse(x + dx, y + dy, 17, 17, (120, 92, 60), outlined=False)
        canvas.ellipse(x + dx, y + dy, 13, 13, (255, 222, 120), outlined=False)
        canvas.ellipse(x + dx - 2, y + dy - 2, 6, 6, (255, 250, 220), outlined=False)


def _truss(canvas, side: int) -> None:
    start, end = 20, 316
    for dy in (-8, 8):
        canvas.line((side * start, TRUSS_Y + dy), (side * end, TRUSS_Y + dy), PAPER, 4)
    for x in range(start, end - 10, 20):
        canvas.line((side * x, TRUSS_Y - 8), (side * (x + 10), TRUSS_Y + 8), STEEL, 3)
        canvas.line(
            (side * (x + 10), TRUSS_Y + 8), (side * (x + 20), TRUSS_Y - 8), STEEL, 3
        )


def _solar_panels(canvas, x: float) -> None:
    for side in (-1, 1):
        y = TRUSS_Y + side * 88
        canvas.line((x, TRUSS_Y), (x, y), STEEL, 5)
        for dx in (-17, 17):
            color = (224, 140, 46)
            _draw_panel(canvas, x + dx, y, 31, 142, (2, 9), color, (255, 226, 160))


def _dock(canvas) -> None:
    _module(canvas, 0, 118, 42, 48, ((0, 0),))
    canvas.box(0, 148, 34, 14, TILES, 4)
    canvas.box(0, 148, 24, 5, GOLD, 2, outlined=False)


def _antenna(canvas) -> None:
    canvas.line((0, -118), (0, -150), STEEL, 5)
    canvas.ellipse(0, -158, 66, 30, PAPER_SHADE)
    canvas.ellipse(0, -163, 62, 20, PAPER, outlined=False)
    canvas.line((0, -162), (0, -184), STEEL, 3)
    canvas.ellipse(0, -186, 9, 9, (255, 110, 100), outlined=False)


STATION_PARTS: Tuple[Callable, ...] = (
    lambda canvas: _module(canvas, 0, 32, 56, 124, ((0, -34), (0, 0), (0, 34))),
    lambda canvas: _module(canvas, 0, -76, 50, 84, ((0, -16), (0, 16))),
    lambda canvas: _module(canvas, -77, 44, 92, 42, ((-20, 0), (10, 0))),
    lambda canvas: _module(canvas, 77, 44, 92, 42, ((-10, 0), (20, 0))),
    lambda canvas: _truss(canvas, -1),
    lambda canvas: _truss(canvas, 1),
    lambda canvas: _solar_panels(canvas, -182),
    lambda canvas: _solar_panels(canvas, 182),
    _dock,
    lambda canvas: _solar_panels(canvas, -278),
    lambda canvas: _solar_panels(canvas, 278),
    _antenna,
)
STATION_LAYERS = (4, 5, 6, 7, 9, 10, 11, 2, 3, 8, 0, 1)  # Parts from back to front


def create_station_parts() -> List[Tuple[pygame.Surface, Tuple[float, float]]]:
    """Images, and their centers relative to the center of the station"""
    parts = []
    for draw in STATION_PARTS:
        canvas = create_soft_canvas(*STATION_SIZE, STEEL, outline=INK, border=2)
        draw(canvas)
        image = canvas.get()
        rect = image.get_bounding_rect()
        x = rect.centerx - STATION_SIZE[0] / 2
        y = rect.centery - STATION_SIZE[1] / 2
        parts.append((image.subsurface(rect).copy(), (x, y)))
    return parts


def create_silhouette(image: pygame.Surface, color: Sequence[int]) -> pygame.Surface:
    """Part of the station still to build"""
    image = image.copy()
    image.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    image.fill((*color, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return image


def create_hud_panel(width: int, height: int) -> pygame.Surface:
    """Window where the station is built"""
    canvas = create_soft_canvas(width, height, (12, 18, 58))
    canvas.box(0, 0, width - 2, height - 2, (150, 180, 240, 150), 30, outlined=False)
    canvas.box(0, 0, width - 8, height - 8, (14, 20, 62, 225), 27, outlined=False)
    return canvas.get()

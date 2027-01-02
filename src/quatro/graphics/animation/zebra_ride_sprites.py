"""Zebra seen from behind, and striped volumes for the zebra ride."""

import math
from collections import OrderedDict

import numpy as np
import pygame

from quatro.graphics.animation.unicorn_sprites import mix, smooth_curve
from quatro.graphics.animation.zebra_sprites import INK, PAPER, RAINBOW, across

FOG = (180, 184, 204)  # The stripes vanish in this color, far away
FOG_START, FOG_END = 26.0, 112.0
COLORS = (*RAINBOW, (110, 150, 255))
FRAMES = 8
ZEBRA_SIZE, ZEBRA_FEET = (300, 400), 372
Vector = pygame.Vector2


def fog_amount(distance: float) -> float:
    ratio = min(max((distance - FOG_START) / (FOG_END - FOG_START), 0.0), 1.0)
    return ratio * (2 - ratio)


class FarSprite:
    """Picture standing in the world. The scaled versions are kept"""

    def __init__(self, image: pygame.Surface, width: float):
        self.image = image.convert_alpha()
        self.ratio = width / image.get_width()  # Meters per pixel
        self.cache: OrderedDict = OrderedDict()

    def get(self, scale: float, focal: float) -> pygame.Surface:
        level = round(math.log(scale) / 0.05)
        if level in self.cache:
            self.cache.move_to_end(level)
            return self.cache[level]
        scale = math.exp(0.05 * level)
        size = [max(1, round(s * scale * self.ratio)) for s in self.image.get_size()]
        image = pygame.transform.smoothscale(self.image, size)
        fog = fog_amount(focal / scale)
        keep = int(255 * (1 - fog))
        image.fill((keep, keep, keep, 255), special_flags=pygame.BLEND_RGBA_MULT)
        image.fill([int(c * fog) for c in FOG], special_flags=pygame.BLEND_RGB_ADD)
        image.set_alpha(255, pygame.RLEACCEL)
        self.cache[level] = image
        if len(self.cache) > 90:
            self.cache.popitem(last=False)
        return image


def _grid(width: int, height: int):
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    return x + 0.5, y + 0.5


def _stripes(distance, period: float, dark, softness: float):
    """Colors of an image. distance: across the stripes, in pixels"""
    wave = np.sin(2 * math.pi * distance / period) * period / (2 * math.pi)
    light = np.clip(wave / softness + 0.5, 0, 1)[..., None]
    return np.array(dark, np.float32) * (1 - light) + np.array(PAPER) * light


def _to_surface(color, alpha) -> pygame.Surface:
    height, width = alpha.shape
    data = np.empty((height, width, 4), np.uint8)
    data[..., :3] = np.clip(color, 0, 255)
    data[..., 3] = 255 * np.clip(alpha, 0, 1)
    return pygame.image.frombuffer(data.tobytes(), (width, height), "RGBA").copy()


def tint(create, colors) -> list:
    """The same picture with several dark colors. create(color) gives the picture"""
    pictures = [create((c, c, c)) for c in (0, 255)]
    size = pictures[0].get_size()
    black, white = (
        np.frombuffer(pygame.image.tobytes(picture, "RGBA"), np.uint8)
        for picture in pictures
    )
    black, white = (d.reshape(-1, 4).astype(np.float32) for d in (black, white))
    images = []
    for color in colors:
        ratio = np.array((*color, 0), np.float32) / 255
        data = (black + (white - black) * ratio).astype(np.uint8).tobytes()
        images.append(pygame.image.frombuffer(data, size, "RGBA").copy())
    return images


def create_ball(size: int, dark, tilt: float = 0.5, bands: float = 3.5):
    """Sphere with stripes around a tilted axis"""
    x, y = _grid(size, size)
    radius = size / 2 - 1
    x, y = (x - size / 2) / radius, (y - size / 2) / radius
    far = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - far * far, 0, 1))
    axis = (math.sin(tilt), -0.8 * math.cos(tilt), 0.6 * math.cos(tilt))
    pole = np.arcsin(np.clip(x * axis[0] + y * axis[1] + z * axis[2], -1, 1))
    color = _stripes(pole * bands, math.pi, dark, 0.14)
    light = np.clip(0.5 * z - 0.35 * y - 0.3 * x + 0.5, 0, 1)[..., None]
    shade = np.array((70, 74, 120)) * 0.45 + color * 0.55
    return _to_surface(shade * (1 - light) + color * light, (1 - far) * radius + 0.5)


def create_tree(kind: int, dark) -> pygame.Surface:
    """0 = one ball, 1 = three balls, 2 = fir tree"""
    width, height = 300, 460
    x, y = _grid(width, height)
    bend = 20 * np.sin(y / 90)
    half = 15 + 16 * np.clip((y - 380) / 80, 0, 1) ** 2
    across_trunk = (x - 150 - bend) / half
    if kind == 2:
        half = 12 + 0.36 * np.clip(y - 10, 0, 400)
        half = half * (1 - 0.94 * np.clip((y - 400) / 8, 0, 1)) + 14 * (y > 404)
        across_trunk = (x - 150) / half
    bulge = np.sqrt(np.clip(1 - across_trunk**2, 0, 1))
    color = _stripes(y + 18 * bulge, 62, dark, 2)
    color *= (0.72 + 0.28 * np.clip(bulge - 0.4 * across_trunk, 0, 1))[..., None]
    alpha = (1 - np.abs(across_trunk)) * half + 0.5
    image = _to_surface(color, alpha * (y > (12 if kind == 2 else 150)))
    places = {
        0: [(150, 140, 270)],
        1: [(80, 190, 150), (224, 170, 140), (150, 84, 166)],
    }
    for index, (cx, cy, size) in enumerate(places.get(kind, ())):
        ball = create_ball(size, dark, (0.5, -0.6, 0.1)[index])
        image.blit(ball, ball.get_rect(center=(cx, cy)))
    return image


def create_paint_ball(color) -> pygame.Surface:
    image = create_ball(120, color, 0.6, 2.5)
    pygame.draw.ellipse(image, (255, 255, 255), (30, 20, 26, 18))
    return image


def _zebra_mask(phase: float):
    """Silhouette with its outline. Red = stripes, green = plain paper, blue = ink"""
    width, height = ZEBRA_SIZE
    image = pygame.Surface((2 * width, 2 * height), pygame.SRCALPHA)
    wave = math.sin(2 * math.pi * phase)
    bob = -10 * wave
    stripes, paper, ink = (255, 0, 0), (0, 255, 0), (0, 0, 255)

    def curve(points, sizes, color, grow=0):
        points = smooth_curve([2 * Vector(p) for p in points], 14)
        for index, point in enumerate(points):
            place = index / max(1, len(points) - 1) * (len(sizes) - 1)
            low = min(int(place), len(sizes) - 2)
            size = sizes[low] + (sizes[low + 1] - sizes[low]) * (place - low)
            pygame.draw.circle(image, color, point, 2 * (size + grow))

    def both(points, sizes, color):
        curve(points, sizes, ink, 5)
        curve(points, sizes, color)

    # Front legs, mostly hidden
    for side in (-1, 1):
        lift = 30 * max(0.0, math.sin(2 * math.pi * phase + 2.4 + 0.5 * side))
        x = 150 + 34 * side
        both([(x, 250 + bob), (x, 300 + bob), (x, 345 - lift)], (17, 13, 12), stripes)
        curve([(x, 346 - lift), (x, 354 - lift)], (13, 14), ink)
    # Neck, ears, head
    sway = 5 * math.sin(2 * math.pi * phase + 1)
    for side in (-1, 1):
        ear = [(150 + sway + 20 * side, 62 + bob), (150 + sway + 41 * side, 22 + bob)]
        both(ear, (15, 7), paper)
        curve([(a * 0.98 + 3, b) for a, b in ear], (5, 2), ink)
    both([(150 + sway, 78 + bob), (150 + sway, 104 + bob)], (38, 32), stripes)
    both([(150 + sway, 96 + bob), (150, 180 + bob)], (34, 50), stripes)
    mane = [(150 + sway, 36 + bob), (150 + sway, 90 + bob), (150, 160 + bob)]
    both(mane, (8, 13, 9), paper)
    for index in range(5):
        x, y = Vector(mane[0]).lerp(mane[2], 0.1 + 0.2 * index)
        curve([(x - 7, y), (x + 7, y)], (4, 4), ink)
    # Hind legs, then the large round back
    for side in (-1, 1):
        lift = 46 * max(0.0, math.sin(2 * math.pi * phase + 0.6 * side))
        x = 150 + 50 * side
        leg = [(x, 250 + bob), (x + 8 * side, 305 + bob - 0.3 * lift)]
        both([*leg, (x + 2 * side, 356 - lift)], (37, 21, 15), stripes)
        curve([(x + 2 * side, 357 - lift), (x + 2 * side, 366 - lift)], (16, 18), ink)
    both([(150, 184 + bob), (150, 222 + bob)], (76, 86), stripes)
    swing = 20 * math.sin(2 * math.pi * phase + 2)
    tail = [(150, 168 + bob), (150 + 0.4 * swing, 215 + bob), (150 + swing, 262 + bob)]
    both(tail, (9, 7, 7), paper)
    curve([tail[2], (150 + 1.4 * swing, 296 + bob)], (13, 7), ink)
    image = pygame.transform.smoothscale(image, ZEBRA_SIZE)
    data = np.frombuffer(pygame.image.tobytes(image, "RGBA"), np.uint8)
    return data.reshape(height, width, 4).astype(np.float32) / 255


def create_zebras(directions, colored: bool = False) -> dict:
    """Frames of the gallop, for each direction of the stripes. None = its own stripes"""
    width, height = ZEBRA_SIZE
    x, y = _grid(width, height)
    dx, dy = (x - 150) / 110, (y - 215) / 120
    round_ = 1 + 0.35 * np.clip(dx * dx + dy * dy, 0, 1.4)  # Volume of the back
    bx, by = 110 * dx * round_, 120 * dy * round_
    light = np.clip(1.08 - 0.3 * np.clip(dx + 0.5 * dy, 0, 1), 0, 1)[..., None]
    looks = {}
    for direction in directions:
        if direction is None:
            distance: np.ndarray = by + 0.5 * np.abs(bx)
        else:
            distance = across(direction, bx, by)
        dark = np.array(INK, np.float32)
        if colored:
            bands = np.floor(distance / 38 + 0.25).astype(int) % len(COLORS)
            dark = np.array(COLORS, np.float32)[bands]
        looks[direction] = _stripes(distance, 38, dark, 2) * light
    frames: dict = {direction: [] for direction in directions}
    plain, ink = np.array(PAPER, np.float32), np.array(INK, np.float32)
    for index in range(FRAMES):
        mask = _zebra_mask(index / FRAMES)
        total = np.maximum(mask[..., :3].sum(axis=2, keepdims=True), 0.01)
        part = mask[..., :3] / total
        rest = plain * light * part[..., 1:2] + ink * part[..., 2:3]
        for direction, look in looks.items():
            color = look * part[..., :1] + rest
            frames[direction].append(_to_surface(color, mask[..., 3]))
    return frames


def create_sky(width: int, height: int, center, colored: bool) -> pygame.Surface:
    """Wide soft rays around the sun, vanishing in the fog"""
    x, y = _grid(width // 3, height // 3)
    down = y * 3 / height
    x, y = 3 * x - center[0], 3 * y - center[1]
    far, angle = np.hypot(x, y), np.arctan2(y, x)
    turn = angle * 16 / (2 * math.pi) + 0.9 * np.sin(far / (0.2 * width))
    light = np.clip(np.sin(2 * math.pi * turn) * far / 22 + 0.5, 0, 1)[..., None]
    top = np.array((132, 140, 176), np.float32)
    if colored:
        bands = np.floor(turn).astype(int) % len(COLORS)
        top = 0.62 * np.array(COLORS, np.float32)[bands] + 0.38 * 255
    image = top * (1 - light) + np.array((226, 224, 226)) * light
    fade = (np.clip(down, 0, 1) ** 2.2)[..., None]
    image = image * (1 - fade) + np.array(FOG) * fade
    surface = _to_surface(image, np.ones(far.shape))
    return pygame.transform.smoothscale(surface, (width, height)).convert()


def create_shadow(size) -> pygame.Surface:
    image = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.ellipse(image, (*INK, 110), image.get_rect())
    return image


def paint(color, amount: float, fog: float, light: float = 1.0) -> tuple:
    """Dark stripe, painted or not, seen from far away"""
    color = mix(INK, color, amount) if amount > 0 else color if amount < 0 else INK
    return tuple(
        min(255, int(c * light * (1 - fog) + f * fog)) for c, f in zip(color, FOG)
    )

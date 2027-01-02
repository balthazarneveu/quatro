"""Images of the shoal: hundreds of small fishes, the shapes they make, the reef, the diver."""

import math
import random
from functools import lru_cache
from typing import Dict, List, Tuple

import cv2
import numpy as np
import pygame

from quatro.games.shoal_world import COUNT, Body, Figure
from quatro.graphics.animation.race_sprites import stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)

WHITE, INK = (255, 255, 255), (22, 40, 92)
ANGLES, TAILS = 32, 4
# Back and belly of the fishes
COLORS = (
    ((96, 156, 232), (226, 244, 255)),  # 0 silver blue
    ((32, 190, 200), (206, 255, 240)),  # 1 turquoise
    ((255, 190, 40), (255, 246, 176)),  # 2 gold
    ((255, 122, 50), (255, 220, 160)),  # 3 orange
    ((246, 70, 110), (255, 200, 210)),  # 4 pink
    ((150, 96, 236), (230, 206, 255)),  # 5 violet
    ((70, 196, 90), (222, 255, 170)),  # 6 green
    ((236, 244, 255), (255, 255, 255)),  # 7 white
    ((40, 74, 176), (140, 190, 250)),  # 8 deep blue
    ((40, 36, 84), (110, 104, 170)),  # 9 dark
)
TRAVEL = 2400  # Pixels of water, from the lagoon to the bottom
LAND = 1280 + TRAVEL


# ------------------------------ the fishes ------------------------------


def _draw_fish(color: int, tail: float) -> pygame.Surface:
    """Large, swimming to the right"""
    back, belly = COLORS[color]
    image = pygame.Surface((288, 288), pygame.SRCALPHA)
    image.fill((*mix(back, INK, 0.45), 0))
    line = mix(back, INK, 0.62)
    middle = 144
    y = middle + 20 * tail
    fin = [(70, middle), (14, y - 42), (34, y), (14, y + 42)]
    pygame.draw.polygon(image, line, fin)
    pygame.draw.polygon(
        image, back, [(66, middle), (26, y - 30), (43, y), (26, y + 30)]
    )
    top = [(118, middle - 36), (136, middle - 70), (186, middle - 34)]
    pygame.draw.polygon(image, line, top)
    shape = pygame.Rect(54, middle - 46, 220, 92)
    pygame.draw.ellipse(image, line, shape)
    shape = shape.inflate(-18, -18)
    pygame.draw.ellipse(image, back, shape)
    image.set_clip((0, middle + 2, 288, 90))
    pygame.draw.ellipse(image, belly, shape)
    image.set_clip(None)
    pygame.draw.ellipse(image, mix(back, WHITE, 0.55), (110, middle - 32, 100, 17))
    pygame.draw.circle(image, WHITE, (226, middle - 8), 16)
    pygame.draw.circle(image, INK, (231, middle - 7), 10)
    return image


def create_fishes(size: float) -> List[pygame.Surface]:
    """Index: ((color * 2 + bright) * TAILS + tail) * ANGLES + angle.

    size: length in pixels
    """
    images = []
    for color in range(len(COLORS)):
        for bright in (False, True):
            for tail in range(TAILS):
                large = _draw_fish(color, math.sin(2 * math.pi * tail / TAILS))
                if bright:
                    large.fill((60, 60, 50), special_flags=pygame.BLEND_RGB_ADD)
                small = pygame.transform.smoothscale(large, (96, 96))
                for index in range(ANGLES):
                    angle = 360 * index / ANGLES
                    fish = small
                    if 90 < angle < 270:  # The belly stays below
                        fish = pygame.transform.flip(small, False, True)
                    image = pygame.transform.rotozoom(fish, -angle, size / 92)
                    images.append(_crop(image))
    return images


def _crop(image: pygame.Surface) -> pygame.Surface:
    """Without the empty borders, the middle stays in the middle: faster to draw"""
    width, height = image.get_size()
    used = image.get_bounding_rect(8)
    x = min(used.left, width - used.right)
    y = min(used.top, height - used.bottom)
    image = image.subsurface((x, y, width - 2 * x, height - 2 * y)).copy()
    return image.convert_alpha()


def create_halos(size: int) -> List[pygame.Surface]:
    """Light around the fishes, to be added. One for each color"""
    half = size / 2
    grid = (np.arange(size) + 0.5 - half) / half
    far = np.hypot(grid[:, None], grid[None, :])
    light = np.clip(1 - far, 0, 1) ** 1.7
    halos = []
    for back, belly in COLORS:
        color = np.array(mix(back, belly, 0.25)) * 0.62
        pixels = (light[..., None] * color).astype(np.uint8)
        image = pygame.image.frombuffer(pixels.tobytes(), (size, size), "RGB")
        halos.append(image.convert())
    return halos


# ------------------------------ the shapes ------------------------------
SIDE = 720  # Of the masks


class _Mask:
    """Picture where each value is a color + 1. The origin is in the middle"""

    def __init__(self):
        self.pixels = np.zeros((SIDE, SIDE), np.uint8)
        self.eyes: List[tuple] = []

    def polygon(self, points, color: int, curve: bool = True) -> None:
        points = smooth_curve(points, 8, True) if curve else points
        points = np.round(np.array(points) + SIDE / 2).astype(np.int32)
        cv2.fillPoly(self.pixels, [points], color + 1)

    def ellipse(self, x, y, width, height, color: int, angle=0.0) -> None:
        center = round(x + SIDE / 2), round(y + SIDE / 2)
        axes = round(width / 2), round(height / 2)
        cv2.ellipse(self.pixels, center, axes, angle, 0, 360, color + 1, -1)

    def limb(self, points, sizes, color: int) -> None:
        points = smooth_curve(points, 14)
        places = np.linspace(0, len(sizes) - 1, len(points))
        for (x, y), size in zip(points, np.interp(places, range(len(sizes)), sizes)):
            self.ellipse(x, y, size, size, color)

    def eye(self, x, y, size) -> None:
        """A hole: the eye is drawn on its own"""
        self.ellipse(x, y, size + 8, 1.12 * size + 8, -1)
        self.eyes.append((x, y, size))


def _spread(mask: np.ndarray, count: int, share: float, seed: int):
    """Points on the border (share), then regularly inside"""
    filled = (mask > 0).astype(np.uint8)
    contours, _ = cv2.findContours(filled, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    border = []
    total = sum(len(c) for c in contours)
    wanted = round(count * share)
    for contour in contours:
        number = max(3, round(wanted * len(contour) / total))
        index = np.linspace(0, len(contour), number, endpoint=False).astype(int)
        border.append(contour[index, 0].astype(float))
    border = np.concatenate(border)[:count]
    inside = cv2.erode(filled, np.ones((9, 9), np.uint8))
    missing = count - len(border)
    low, high = 4.0, 80.0
    points = np.zeros((0, 2))
    for _ in range(22):  # Distance giving the right number
        step = (low + high) / 2
        rows = np.arange(0, SIDE, step * 0.866)
        columns = np.arange(0, SIDE, step)
        x = columns[None, :] + (np.arange(len(rows)) % 2)[:, None] * step / 2
        y = np.broadcast_to(rows[:, None], x.shape)
        grid = np.stack([x.ravel(), y.ravel()], axis=1)
        grid = grid[(grid < SIDE - 1).all(axis=1)]
        kept = grid[inside[grid[:, 1].astype(int), grid[:, 0].astype(int)] > 0]
        if len(kept) >= missing:
            low, points = step, kept
        else:
            high = step
    rng = np.random.default_rng(seed)
    points = points[rng.permutation(len(points))[:missing]]
    return np.concatenate([border, points])


def _follow_border(mask: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Directions turning around the shape, like a stream"""
    filled = (mask > 0).astype(np.float32)
    soft = cv2.GaussianBlur(filled, (0, 0), 17)
    across = cv2.Sobel(soft, cv2.CV_32F, 1, 0, ksize=5)
    down = cv2.Sobel(soft, cv2.CV_32F, 0, 1, ksize=5)
    rows, columns = points[:, 1].astype(int), points[:, 0].astype(int)
    headings = np.stack([-down[rows, columns], across[rows, columns]], axis=1)
    return headings / np.maximum(np.linalg.norm(headings, axis=1, keepdims=True), 1e-4)


def _create_figure(mask: _Mask, share: float = 0.4, heading=None) -> Figure:
    pixels = mask.pixels
    points = _spread(pixels, COUNT, share, 1)
    rows, columns = points[:, 1].astype(int), points[:, 0].astype(int)
    colors = pixels[rows, columns].astype(int) - 1
    if heading is None:
        headings = _follow_border(pixels, points)
    else:
        headings = np.tile(np.array(heading, float), (COUNT, 1))
    eyes = np.array(mask.eyes, float).reshape(-1, 3)
    return Figure(points - SIDE / 2, colors, headings, eyes)


def _mirror(points) -> list:
    """The right half is enough"""
    return list(points) + [(-x, y) for x, y in reversed(points) if x]


def _manta() -> Figure:
    mask = _Mask()
    mask.limb([(0, 90), (4, 180), (0, 300)], (20, 13, 8), 8)
    half = [(0, -96), (26, -104), (36, -160), (60, -150), (66, -96), (150, -46)]
    half += [(290, 30), (180, 44), (90, 92), (40, 134), (0, 140)]
    mask.polygon(_mirror(half), 8)
    for side in (-1, 1):
        mask.polygon(
            [(side * x, y) for x, y in ((44, -62), (150, -22), (96, 8), (52, -6))], 1
        )
        mask.ellipse(side * 190, 14, 44, 20, 0)
        mask.ellipse(side * 40, 66, 24, 46, 0)
        mask.eye(side * 54, -92, 26)
    return _create_figure(mask)


def _crab() -> Figure:
    mask = _Mask()
    for side in (-1, 1):
        for index in range(3):
            y = 70 + 34 * index
            knee = side * (196 + 16 * index), y - 34 + 20 * index
            foot = side * (226 - 6 * index), y + 54 + 14 * index
            mask.limb([(side * 110, y), knee, foot], (24, 20, 11), 3)
        arm = [(side * 110, 20), (side * 200, -8), (side * 196, -110)]
        mask.limb(arm, (30, 28, 34), 3)
        x = side * 192
        mask.ellipse(x, -168, 120, 146, 4)
        notch = [(x - 10, -150), (x - 42, -262), (x + 30, -262)]
        mask.polygon(notch, -1, False)
        mask.limb([(side * 42, -20), (side * 46, -76)], (15, 13), 3)
        mask.ellipse(side * 50, -94, 74, 74, 3)
        mask.eye(side * 50, -94, 52)
    mask.ellipse(0, 70, 310, 196, 4)
    mask.ellipse(0, 118, 210, 74, 2)
    mask.limb([(-46, 70), (0, 92), (46, 70)], (12, 12), 9)
    return _create_figure(mask, 0.42)


def _seahorse() -> Figure:
    mask = _Mask()
    fin = [(-60, -60), (-150, -50), (-142, 50), (-62, 62)]
    mask.polygon(fin, 5)
    spine = [(40, -190), (-30, -150), (-46, -60), (8, 30), (16, 120), (-34, 196)]
    spine += [(-100, 226), (-142, 180), (-104, 140), (-76, 172)]
    sizes = (120, 104, 128, 160, 108, 62, 42, 32, 24, 14)
    mask.limb(spine, sizes, 2)
    mask.limb([(70, -182), (166, -152)], (52, 34), 2)
    mask.ellipse(172, -150, 34, 46, 3)
    for index, (x, y) in enumerate(((26, -266), (-22, -262), (-62, -222))):
        mask.polygon([(x - 24, y + 40), (x - 8, y - 14), (x + 26, y + 36)], 3, False)
    for index in range(5):
        y = -66 + 42 * index
        mask.ellipse(20 + 10 * math.sin(index), y, 96, 15, 3, 12)
    mask.eye(54, -204, 46)
    return _create_figure(mask)


def _octopus() -> Figure:
    mask = _Mask()
    for index in range(6):
        x = -125 + 50 * index
        side = 1 if x > 0 else -1
        bend = 1.0 + abs(x) / 150
        arm = [(0.62 * x, 20), (1.05 * x, 120), (1.15 * x * bend, 200)]
        arm += [(1.3 * x * bend + 26 * side, 262), (1.3 * x * bend + 62 * side, 236)]
        mask.limb(arm, (58, 44, 32, 22, 12), 5 if index % 2 else 4)
    mask.ellipse(0, -110, 290, 300, 4)
    mask.ellipse(0, 6, 230, 110, 4)
    mask.ellipse(-60, -190, 70, 44, 3, -30)
    for side in (-1, 1):
        mask.eye(side * 56, -52, 72)
    mask.limb([(-32, 20), (0, 36), (32, 20)], (12, 12), 9)
    return _create_figure(mask)


def _elephant() -> Figure:
    mask = _Mask()
    for x in (-170, -84, 22, 84):
        mask.limb([(x, 80), (x, 226)], (80, 66), 0)
        mask.ellipse(x, 238, 66, 20, 7)
    mask.ellipse(-50, 20, 350, 236, 0)
    mask.limb([(-214, -6), (-262, 46), (-250, 108)], (18, 14, 18), 8)
    trunk = [(140, -50), (226, -24), (286, -96), (270, -196), (306, -244)]
    mask.limb(trunk, (98, 66, 50, 42, 40), 0)
    mask.ellipse(122, -84, 200, 190, 0)
    mask.polygon([(160, 2), (196, 44), (256, 40), (200, 16)], 7)
    ear = [(80, -150), (-10, -170), (-56, -90), (-14, 10), (60, 24), (96, -50)]
    mask.polygon(ear, 8)
    mask.polygon([(56 + 0.66 * (x - 36), -76 + 0.66 * (y + 76)) for x, y in ear], 4)
    mask.eye(160, -100, 40)
    for index, (x, y) in enumerate(  # Water thrown by the trunk
        ((300, -290), (252, -312), (196, -300), (330, -322), (160, -262), (286, -336))
    ):
        mask.ellipse(x, y, 17, 17, 1)
    return _create_figure(mask)


def _turtle() -> Figure:
    mask = _Mask()
    for side in (-1, 1):
        front = [(80, -110), (180, -176), (288, -130), (230, -84), (116, -44)]
        mask.polygon([(side * x, y) for x, y in front], 1)
        back = [(82, 120), (150, 170), (178, 250), (110, 226), (54, 168)]
        mask.polygon([(side * x, y) for x, y in back], 1)
    mask.ellipse(0, -214, 106, 126, 1)
    mask.polygon([(-20, 170), (0, 232), (20, 170)], 1, False)
    mask.ellipse(0, 10, 290, 350, 2)
    mask.ellipse(0, 10, 256, 316, 6)
    for x, y, size in ((0, -86, 74), (0, 6, 84), (0, 98, 74)):
        mask.ellipse(x, y, size + 14, size + 4, 2)
        mask.ellipse(x, y, size - 12, size - 22, 3)
    for side in (-1, 1):
        for y in (-40, 54):
            mask.ellipse(side * 84, y, 54, 72, 2)
            mask.ellipse(side * 84, y, 28, 46, 3)
        mask.eye(side * 32, -228, 32)
    return _create_figure(mask)


def _heart() -> Figure:
    mask = _Mask()
    for size, color in ((15.5, 4), (10.4, 3), (5.4, 2)):
        points = []
        for step in range(60):
            t = 2 * math.pi * step / 60
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
            y -= math.cos(4 * t)
            points.append((size * 16 * math.sin(t) ** 3, -size * y - 24))
        mask.polygon(points, color, False)
    return _create_figure(mask)


def _star() -> Figure:
    mask = _Mask()
    for size, color in ((1.0, 3), (0.62, 2)):
        points = []
        for step in range(10):
            radius = size * (276 if step % 2 == 0 else 136)
            turn = math.pi * step / 5
            points.append((radius * math.sin(turn), -radius * math.cos(turn)))
        mask.polygon(points, color)
    for side in (-1, 1):
        mask.eye(side * 46, -24, 54)
    mask.limb([(-36, 38), (0, 60), (36, 38)], (14, 14), 4)
    return _create_figure(mask)


def _whale() -> Figure:
    """Going to the right, as large as the screen"""
    mask = _Mask()
    fluke = [(-262, 26), (-322, -66), (-350, -96), (-352, -10), (-300, 52)]
    fluke += [(-340, 110), (-296, 116), (-246, 62)]
    mask.polygon(fluke, 8)
    body = [(330, 30), (300, -66), (190, -138), (40, -142), (-110, -84)]
    body += [(-220, 4), (-290, 34), (-230, 66), (-110, 104), (60, 150), (220, 144)]
    body += [(312, 96)]
    mask.polygon(body, 8)
    mask.polygon(
        [(322, 58), (220, 62), (60, 76), (-70, 92), (60, 142), (220, 136), (306, 92)], 7
    )
    for index in range(3):
        mask.limb(
            [(290 - 30 * index, 84 + 16 * index), (70, 92 + 16 * index)], (6, 6), 0
        )
    mask.polygon([(90, 96), (40, 220), (-30, 236), (10, 110)], 5)
    for x, y, size in ((120, -92, 26), (40, -100, 20), (-40, -60, 24), (-120, -30, 16)):
        mask.ellipse(x, y, size, size, 1)
    mask.eye(222, 14, 50)
    for side in (-1, 1):  # Breath
        jet = [(150, -160), (150, -220), (150 + side * 46, -270)]
        jet.append((150 + side * 86, -226))
        mask.limb(jet, (18, 20, 18, 14), 2)
    return _create_figure(mask, 0.36)


@lru_cache(maxsize=1)
def create_figures() -> Dict[str, Figure]:
    shapes = (_manta, _crab, _seahorse, _octopus, _elephant, _turtle, _heart, _star)
    return {shape.__name__[1:]: shape() for shape in (*shapes, _whale)}


def _create_body(crouching: bool) -> Body:
    """Same proportions as the small figures of the train, see train_sprites"""
    mask = _Mask()
    zoom = 2.0  # Of the mask

    def place(*points) -> list:
        return [(zoom * x, zoom * (y - 60)) for x, y in points]

    if crouching:
        for side in (-1, 1):
            legs = place((side * 16, 92), (side * 70, 88), (side * 46, 138))
            mask.limb(legs, (58, 52, 48), 0)
            mask.ellipse(*place((side * 56, 142))[0], 74, 32, 0)
    else:
        for side in (-1, 1):
            legs = place((side * 15, 90), (side * 17, 176))
            mask.limb(legs, (62, 54), 0)
    mask.ellipse(*place((0, 46))[0], 2 * 78, 2 * 116, 0)
    mask.ellipse(*place((0, 12))[0], 2 * 84, 2 * 46, 0)
    mask.ellipse(*place((0, -34))[0], 52, 60, 0)
    mask.ellipse(*place((0, -62))[0], 2 * 70, 2 * 74, 0)
    arms = COUNT // 6
    trunk = COUNT - 2 * arms
    points = _spread(mask.pixels, trunk, 0.46, 2)
    headings = _follow_border(mask.pixels, points)
    points = (points - SIDE / 2) / zoom + (0, 60)
    rng = np.random.default_rng(3)
    part = np.repeat([0, 1, 2], [trunk, arms, arms])
    along, across = np.zeros(COUNT), np.zeros(COUNT)
    for side in (1, 2):  # Four rows along each arm
        rows = np.arange(arms) % 4
        along[part == side] = np.linspace(0.1, 2.0, arms)
        across[part == side] = (rows - 1.5) / 1.5 + rng.uniform(-0.1, 0.1, arms)
    full = np.zeros((COUNT, 2))
    full[:trunk] = points
    turns = np.zeros((COUNT, 2))
    turns[:trunk] = headings
    return Body(full, turns, part, along, across)


@lru_cache(maxsize=1)
def create_bodies() -> Tuple[Body, Body]:
    return _create_body(False), _create_body(True)


# ------------------------------ the water ------------------------------
WATER = (  # Height, color
    (0, (190, 250, 240)),
    (240, (96, 226, 226)),
    (900, (38, 176, 212)),
    (1500, (22, 116, 190)),
    (2100, (18, 68, 150)),
    (2700, (14, 34, 98)),
    (3200, (10, 18, 64)),
    (LAND, (8, 12, 46)),
)


def water_color(y: float) -> tuple:
    heights = [height for height, _ in WATER]
    return tuple(
        int(np.interp(y, heights, [color[k] for _, color in WATER])) for k in range(3)
    )


def _paint_water() -> pygame.Surface:
    rows, columns = LAND // 4, 180
    y = np.arange(rows) * 4.0
    heights = [height for height, _ in WATER]
    water = np.stack(
        [np.interp(y, heights, [c[k] for _, c in WATER]) for k in range(3)], axis=1
    )
    picture = np.repeat(water[:, None, :], columns, axis=1)
    x = np.linspace(-1, 1, columns)
    # Lighter in the middle
    light = np.exp(-((x / 0.75) ** 2))[None, :, None]
    picture *= 0.84 + 0.26 * light
    rng = np.random.default_rng(4)
    for cell, power in ((40, 0.07), (16, 0.04)):
        shape = rows // cell + 3, columns // cell + 3
        noise = rng.normal(0, 1, shape).astype(np.float32)
        noise = cv2.resize(noise, (columns, rows), interpolation=cv2.INTER_CUBIC)
        picture *= 1 + power * noise[..., None]
    # Waves of light under the surface
    yy, xx = np.mgrid[0:130, 0:columns].astype(np.float32)
    wave = np.sin(0.16 * xx + 2.2 * np.sin(0.09 * yy)) + np.sin(
        0.11 * xx - 0.21 * yy + 1.7 * np.sin(0.13 * xx)
    )
    caustic = np.clip(1 - np.abs(wave) * 1.5, 0, 1) ** 2
    fade = np.clip(1 - yy / 130, 0, 1) ** 1.6
    picture[:130] += (120 * caustic * fade)[..., None]
    picture = np.clip(picture, 0, 255).astype(np.uint8)
    picture = cv2.resize(picture, (720, LAND), interpolation=cv2.INTER_CUBIC)
    return pygame.image.frombuffer(picture.tobytes(), (720, LAND), "RGB").convert()


def _paint_coral(image, kind: int, x, y, size, color, rng, side: int) -> None:
    """x, y: foot. Drawn twice larger, then reduced by the caller"""
    dark, light = mix(color, INK, 0.38), mix(color, WHITE, 0.32)
    if kind == 0:  # Branches

        def branch(px, py, angle, length, width, left):
            qx = px + length * math.sin(angle)
            qy = py - length * math.cos(angle)
            for shift, tint, grow in ((0, dark, 5), (0, color, 0)):
                size_ = max(2, round(width + grow))
                pygame.draw.line(image, tint, (px, py), (qx, qy), size_)
                pygame.draw.circle(image, tint, (qx, qy), size_ / 2)
            if left:
                for turn in (-0.55, 0.05, 0.6):
                    turn += rng.uniform(-0.15, 0.15)
                    far = length * rng.uniform(0.6, 0.85)
                    branch(qx, qy, angle + turn, far, 0.72 * width, left - 1)
            else:
                pygame.draw.circle(image, light, (qx, qy), 0.6 * width)

        branch(x, y, -0.35 * side, 0.34 * size, 0.1 * size, 2)
    elif kind == 1:  # Fan
        for tint, grow in ((dark, 6), (color, 0)):
            points = [(x, y)]
            for step in range(13):
                turn = -1.25 + 2.5 * step / 12 - 0.35 * side
                radius = size * (0.8 + 0.07 * (step % 2)) + grow
                points.append(
                    (x + radius * math.sin(turn), y - radius * math.cos(turn))
                )
            pygame.draw.polygon(image, tint, points)
        for step in range(7):
            turn = -1.1 + 2.2 * step / 6 - 0.35 * side
            end = (
                x + 0.74 * size * math.sin(turn),
                y - 0.74 * size * math.cos(turn),
            )
            pygame.draw.line(image, light, (x, y), end, 4)
    elif kind == 2:  # Tubes
        for index in range(4):
            px = x + (index - 1.5) * 0.24 * size
            high = size * (0.5 + 0.32 * ((index * 7) % 3) / 2)
            box = pygame.Rect(0, 0, 0.23 * size, high)
            box.midbottom = px, y
            pygame.draw.rect(image, dark, box.inflate(8, 8), border_radius=18)
            pygame.draw.rect(image, color, box, border_radius=16)
            hole = pygame.Rect(0, 0, 0.17 * size, 0.1 * size)
            hole.center = px, box.top + 0.07 * size
            pygame.draw.ellipse(image, dark, hole)
            line = (px - 0.05 * size, box.top + 0.2 * size)
            pygame.draw.line(image, light, line, (line[0], y - 10), 5)
    elif kind == 3:  # Anemone
        for index in range(13):
            turn = -1.2 + 2.4 * index / 12
            bend = 0.12 * size * math.sin(2.3 * index)
            end = (
                x + 0.62 * size * math.sin(turn) + bend,
                y - 0.62 * size * math.cos(turn) - 0.1 * size,
            )
            middle = x + 0.34 * size * math.sin(turn), y - 0.4 * size * math.cos(turn)
            tint = color if index % 2 else mix(color, INK, 0.16)
            for start, stop in (((x, y), middle), (middle, end)):
                pygame.draw.line(image, tint, start, stop, round(0.085 * size))
            pygame.draw.circle(image, tint, middle, 0.042 * size)
            pygame.draw.circle(image, light, end, 0.062 * size)
    else:  # Brain
        box = pygame.Rect(0, 0, size, 0.76 * size)
        box.midbottom = x, y + 0.14 * size
        pygame.draw.ellipse(image, dark, box.inflate(8, 8))
        pygame.draw.ellipse(image, color, box)
        for index in range(4):
            ring = box.inflate(-0.22 * size * (index + 0.5), -0.17 * size * index - 20)
            if ring.width > 20 and ring.height > 12:
                pygame.draw.arc(image, light, ring, 0.3 + index, 3.4 + index, 5)


CORALS = ((255, 120, 110), (255, 176, 76), (246, 110, 176), (172, 116, 236))
CORALS += ((110, 214, 130), (255, 214, 96), (84, 200, 214))


def _paint_ledge(side: int, y: int, width: int, seed: int) -> Tuple:
    """Rock with its corals, on a side. Returns the image and its top left corner"""
    rng = random.Random(seed)
    high, scale = 620, 2
    image = pygame.Surface((scale * (width + 130), scale * high), pygame.SRCALPHA)
    water = water_color(y)
    deep = min(1.0, max(0.0, (y - 400) / 2900))
    fog = 0.14 + 0.62 * deep
    rock = mix((116, 96, 130), water, fog + 0.1)
    image.fill((*mix(rock, INK, 0.3), 0))
    full = image.get_width()

    def flip(x):
        return x * scale if side < 0 else full - x * scale

    top = 230
    outline = [(0, top - 60), (0.45 * width, top - 26), (0.85 * width, top)]
    outline += [(width, top + 42), (0.84 * width, top + 110), (0.6 * width, top + 190)]
    outline += [(0.42 * width, top + 290), (0.14 * width, top + 360), (0, high - 10)]
    outline = [(x, yy + rng.uniform(-9, 9)) for x, yy in outline]
    curve = smooth_curve(outline, 8)
    curve = [(0, curve[0][1])] + curve + [(0, high)]
    for shift, tint in ((0, mix(rock, INK, 0.42)), (-10, rock)):
        points = [(flip(x + shift), (yy + 0.5 * shift) * scale) for x, yy in curve]
        pygame.draw.polygon(image, tint, points)
    for _ in range(26):  # Light spots and holes
        x = rng.uniform(0.02, 0.82) * width
        yy = rng.uniform(top + 10, top + 330 - 0.9 * 300 * x / width)
        size = rng.uniform(10, 34)
        tint = mix(rock, WHITE if yy < top + 90 else INK, 0.14)
        box = pygame.Rect(0, 0, 2 * size * 1.5, 2 * size)
        box.center = flip(x), yy * scale
        pygame.draw.ellipse(image, tint, box)
    lit = y > 2300  # Shining at night
    places = [(0.1, -46, 190), (0.34, -30, 150), (0.58, -14, 136), (0.8, 2, 100)]
    places += [(0.9, 30, 70), (0.24, 26, 92), (0.5, 34, 84), (0.7, 62, 66)]
    lights = []
    for index, (x, yy, size) in enumerate(places):
        color = CORALS[rng.randrange(len(CORALS))]
        kind = rng.randrange(4) if index < 4 else rng.choice((3, 4, 4, 0))
        color = mix(color, water, 0.3 if lit else fog * 0.8)
        size *= rng.uniform(0.85, 1.15)
        px, py = flip(x * width), (top + yy + 12) * scale
        _paint_coral(image, kind, px, py, 1.55 * size, color, rng, side)
        lights.append((px / scale, py / scale - 0.3 * size, size, color))
    image = pygame.transform.smoothscale(image, (width + 130, high))
    if lit:
        for x, yy, size, color in lights:
            _add_light(image, x, yy, 1.5 * size, color, 0.13)
    return image, (0 if side < 0 else 720 - width - 130, y - top)


def _add_light(image, x, y, radius, color, power) -> None:
    size = max(4, int(2 * radius))
    grid = (np.arange(size) + 0.5) / radius - 1
    light = np.clip(1 - np.hypot(grid[:, None], grid[None, :]), 0, 1) ** 1.8
    pixels = (power * light[..., None] * np.array(color)).astype(np.uint8)
    halo = pygame.image.frombuffer(pixels.tobytes(), (size, size), "RGB")
    place = x - radius, y - radius
    image.blit(halo, place, special_flags=pygame.BLEND_RGB_ADD)


LEDGES = ((-1, 560, 190), (1, 860, 210), (-1, 1290, 170), (1, 1620, 180))
LEDGES += ((-1, 2020, 200), (1, 2330, 190), (-1, 2700, 190), (1, 2960, 220))


def create_sea() -> pygame.Surface:
    """From the surface to the night"""
    image = _paint_water()
    rng = random.Random(8)
    for index in range(9):  # Far rocks, in the blue
        side = -1 if index % 2 else 1
        y = 500 + 330 * index
        color = mix(water_color(y), INK, 0.17)
        points = [(0, y)]
        for step in range(7):
            far = 120 + 70 * math.sin(1.3 * step + index) + rng.uniform(-18, 18)
            points.append((far * (1 - abs(step - 3) / 4.4), y + 90 * step))
        points.append((0, y + 640))
        points = smooth_curve(points, 6)
        points = [(x if side < 0 else 720 - x, yy) for x, yy in points]
        pygame.draw.polygon(image, color, points)
    for index, (side, y, width) in enumerate(LEDGES):
        ledge, place = _paint_ledge(side, y, width, index + 20)
        image.blit(ledge, place)
    floor = LAND - 130
    points = [(0, LAND)]
    for x in range(0, 721, 40):
        points.append((x, floor + 26 * math.sin(0.011 * x) + rng.uniform(-7, 7)))
    points.append((720, LAND))
    pygame.draw.polygon(image, (18, 26, 76), points)
    pygame.draw.lines(image, (52, 84, 160), False, points[1:-1], 5)
    plants = pygame.Surface((1440, 640), pygame.SRCALPHA)
    plants.fill((20, 30, 80, 0))
    lights = []
    for index in range(13):  # Garden of light
        x = 30 + 56 * index + rng.uniform(-14, 14)
        color = mix(CORALS[index % len(CORALS)], (20, 30, 90), 0.1)
        size = rng.uniform(70, 130) * (1.25 if abs(x - 360) > 200 else 0.66)
        kind = (3, 0, 1, 3, 2)[index % 5]
        y = 250 + rng.uniform(0, 34)
        _paint_coral(plants, kind, 2 * x, 2 * y, 2 * size, color, rng, 0)
        lights.append((x, y - 0.4 * size, size, color))
    plants = pygame.transform.smoothscale(plants, (720, 320))
    image.blit(plants, (0, LAND - 320))
    for x, y, size, color in lights:
        _add_light(image, x, LAND - 320 + y, 1.9 * size, color, 0.17)
    for _ in range(150):  # Plankton
        x, y = rng.uniform(0, 720), rng.uniform(2250, LAND - 40)
        color = rng.choice(((90, 240, 230), (140, 170, 255), (200, 255, 190)))
        _add_light(image, x, y, rng.uniform(4, 13), color, rng.uniform(0.3, 0.8))
    return image


def create_ray(width: int, height: int) -> pygame.Surface:
    """Light of the sun, to be added"""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    y /= height
    middle = width * (0.74 - 0.48 * y)
    half = width * (0.07 + 0.17 * y)
    light = np.clip(1 - np.abs(x - middle) / half, 0, 1) ** 1.3
    light *= (1 - y) ** 1.2
    pixels = (light[..., None] * np.array([70, 76, 62])).astype(np.uint8)
    image = pygame.image.frombuffer(pixels.tobytes(), (width, height), "RGB")
    return image.convert()


# ------------------------------ the child ------------------------------
SUIT, SUIT_LIGHT = (255, 104, 92), (255, 214, 92)
SKIN, HAIR, MASK = (255, 212, 178), (122, 74, 58), (44, 190, 206)
OUTLINE = (52, 40, 84)
DIVER_SIZE = (230, 330)
DIVER_SHOULDERS = (115, 128)  # From the top left corner
LIMB = 58  # Length of half an arm


def create_diver(phase: float) -> pygame.Surface:
    """Without its arms, seen from behind: it looks at the fishes, like the player"""
    canvas = create_soft_canvas(*DIVER_SIZE, SUIT, outline=OUTLINE, border=4)
    top = DIVER_SHOULDERS[1] - DIVER_SIZE[1] / 2
    for side in (-1, 1):
        kick = 15 * math.sin(2 * math.pi * phase) * side
        hip, knee = (side * 15, top + 76), (side * 20, top + 112 - 0.3 * kick)
        foot = side * 20, top + 146 - kick
        stroke(canvas, [hip, knee, foot], SUIT, 27)
        fin = [(foot[0] - 11, foot[1]), (foot[0] + 11, foot[1])]
        fin += [(foot[0] + 23, foot[1] + 44 - 0.4 * kick)]
        fin += [(foot[0] - 23, foot[1] + 44 - 0.4 * kick)]
        canvas.polygon(fin, SUIT_LIGHT)
    canvas.box(0, top + 38, 76, 100, SUIT, 28)
    canvas.box(0, top + 42, 42, 74, SUIT_LIGHT, 20)  # Tank
    canvas.box(0, top + 30, 42, 8, WHITE, 2, False)
    canvas.ellipse(0, top + 2, 18, 15, (196, 206, 224))
    canvas.ellipse(0, top - 48, 78, 76, HAIR)
    for side in (-1, 1):
        canvas.ellipse(side * 41, top - 44, 17, 23, SKIN)
        tail = [(side * 32, top - 66), (side * 60, top - 84), (side * 76, top - 56)]
        tail += [(side * 58, top - 46)]
        canvas.polygon(smooth_curve(tail, 5, True), HAIR)
        canvas.ellipse(side * 37, top - 68, 15, 15, SUIT_LIGHT)
    canvas.ellipse(0, top - 44, 76, 15, MASK, outlined=False)
    canvas.ellipse(-12, top - 70, 30, 12, mix(HAIR, WHITE, 0.25), -18, False)
    canvas.line((45, top - 46), (52, top - 92), SUIT_LIGHT, 9)
    return canvas.get()


@lru_cache(maxsize=None)
def create_limb(hand: bool, step: int, zoom: float) -> pygame.Surface:
    """Half of an arm, the joint is in the middle. step: direction, 5 degrees each"""
    return pygame.transform.rotozoom(_draw_limb(hand), -5 * step, zoom)


@lru_cache(maxsize=None)
def _draw_limb(hand: bool) -> pygame.Surface:
    size = 2 * LIMB + 50
    canvas = create_soft_canvas(size, size, SUIT, outline=OUTLINE, border=4)
    if hand:
        canvas.ellipse(LIMB - 2, 0, 29, 27, SKIN)
    stroke(canvas, [(0, 0), (LIMB - (14 if hand else 0), 0)], SUIT, 23)
    if hand:
        canvas.box(LIMB - 14, 0, 7, 25, SUIT_LIGHT, 2, False)
    return canvas.get()


def create_eye(size: int, closed: bool = False) -> pygame.Surface:
    """Glossy, looking at the child"""
    large = pygame.Surface((240, 260), pygame.SRCALPHA)
    large.fill((*INK, 0))
    if closed:
        pygame.draw.arc(large, INK, (30, 70, 180, 130), math.pi, 2 * math.pi, 26)
    else:
        pygame.draw.ellipse(large, INK, (4, 4, 232, 252))
        pygame.draw.ellipse(large, WHITE, (20, 20, 200, 220))
        pygame.draw.ellipse(large, INK, (54, 72, 134, 156))
        pygame.draw.ellipse(large, (74, 110, 190), (76, 150, 90, 66))
        pygame.draw.circle(large, WHITE, (94, 112), 27)
        pygame.draw.circle(large, WHITE, (146, 176), 13)
    size = max(3, size), max(3, round(size * 260 / 240))
    return pygame.transform.smoothscale(large, size).convert_alpha()


def create_bubble(size: int) -> pygame.Surface:
    large = pygame.Surface((4 * size, 4 * size), pygame.SRCALPHA)
    large.fill((230, 250, 255, 0))
    middle = 2 * size, 2 * size
    pygame.draw.circle(large, (210, 246, 255, 70), middle, 1.9 * size)
    pygame.draw.circle(large, (240, 252, 255, 200), middle, 1.9 * size, size // 4 + 1)
    pygame.draw.circle(large, (255, 255, 255, 240), (1.3 * size, 1.2 * size), size / 3)
    return pygame.transform.smoothscale(large, (size, size)).convert_alpha()

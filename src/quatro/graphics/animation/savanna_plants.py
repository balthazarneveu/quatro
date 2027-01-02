"""Trees, rocks and grass of the savanna, dry then green again.

Only used by script/create_savanna_sprites.py. 1 unit = 6 cm.
"""

import math
import random

import cv2
import numpy as np

from quatro.graphics.sculptor import Sculpture, turn

BARK, DARK_BARK = (134, 96, 76), (98, 68, 62)
DRY_LEAVES = ((170, 138, 78), (198, 164, 92), (150, 122, 76))
LEAVES = ((70, 128, 66), (104, 162, 74), (152, 196, 88), (56, 108, 66))
STONES = ((196, 142, 106), (212, 162, 120), (178, 124, 98), (222, 180, 138))
FLOWERS = ((255, 120, 110), (255, 214, 92), (255, 168, 200), (255, 250, 240))


def _add_leaves(shape, rng, center, radii, count, colors, size) -> None:
    """Flat cloud of leaves, around a few larger ones"""
    size, count = 0.5 * size, 4 * count
    for _ in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        far = math.sqrt(rng.random())
        x, z = far * math.cos(angle), far * math.sin(angle)
        y = rng.uniform(-0.3, 1.0) * math.sqrt(max(0.0, 1 - far * far))
        place = np.array(center) + np.array((x, y, z)) * radii
        radius = size * rng.uniform(0.7, 1.3)
        color = np.array(rng.choice(colors)) * (0.86 + 0.2 * y)
        frame = turn(rng.uniform(-30, 30), 0, rng.uniform(-35, 35))
        shape.blob(place, (1.3 * radius, 0.6 * radius, radius), color, frame)


def create_acacia(seed: int, green: bool) -> Sculpture:
    """Flat like an umbrella. 62 units wide"""
    rng, shape = random.Random(seed), Sculpture()
    colors = LEAVES if green else DRY_LEAVES
    lean = rng.choice((-1, 1)) * rng.uniform(3, 7)
    fork = np.array((lean * 0.4, 15.0, 0.0))
    shape.limb([(0, -1, 0), (lean * 0.1, 7, 0), fork], [2.6, 1.7, 1.5], BARK)
    for index, side in enumerate((-1, 1, -0.45, 0.5)):
        x = side * rng.uniform(17, 21) + lean
        top = np.array((x, rng.uniform(31, 36) - 3 * abs(side), rng.uniform(-6, 6)))
        elbow = fork + (top - fork) * (0.5, 0.42, 0.5)
        shape.limb([fork, elbow, top], [1.35, 1.0, 0.45], BARK)
        if not green:
            for _ in range(3):
                end = top + (rng.uniform(-8, 8), rng.uniform(1, 4), rng.uniform(-4, 4))
                shape.limb([elbow + (top - elbow) * 0.6, end], [0.5, 0.2], DARK_BARK)
        radii = np.array((rng.uniform(13, 17), 3.6, 10))
        count = 90 if green else 34
        _add_leaves(shape, rng, top + (0, 1.5, 0), radii, count, colors, 2.4)
    top = (lean, 37, 0)
    _add_leaves(shape, rng, top, (19, 4.0, 11), 120 if green else 40, colors, 2.5)
    return shape


def create_baobab(green: bool) -> Sculpture:
    """Huge trunk. 56 units wide"""
    rng, shape = random.Random(5), Sculpture()
    bark = (176, 134, 116)
    line = [(0, -1, 0), (0, 8, 0), (0, 22, 0), (0, 34, 0)]
    shape.limb(line, [9.5, 8.2, 7.8, 5.2], [(150, 110, 100), bark, bark, bark])
    for index in range(7):  # Folds of the trunk
        angle = 2 * math.pi * index / 7
        x, z = math.sin(angle), math.cos(angle)
        line = [(x * 9, -1, z * 9), (x * 6.4, 9, z * 6.4), (x * 5.2, 28, z * 5.2)]
        shape.limb(line, [3, 2.2, 1.2], (182, 140, 121))
    for index in range(9):
        angle = 2 * math.pi * index / 9 + 0.3
        x, z = math.sin(angle), math.cos(angle)
        end = np.array((x * rng.uniform(17, 23), rng.uniform(46, 56), z * 13))
        middle = np.array((x * 12, 42, z * 7))
        shape.limb([(x * 3, 32, z * 3), middle, end], [2.8, 1.7, 0.5], bark)
        for _ in range(3):
            place = end + [rng.uniform(-7, 7) for _ in range(3)]
            shape.limb([middle + (end - middle) * 0.5, place], [0.8, 0.25], bark)
        if green:
            _add_leaves(shape, rng, end, (7.5, 4, 6), 24, LEAVES, 2.3)
    return shape


def create_bush(green: bool, seed: int = 1) -> Sculpture:
    """22 units wide"""
    rng, shape = random.Random(seed), Sculpture()
    for index in range(9):
        x, z = rng.uniform(-8, 8), rng.uniform(-3, 3)
        top = (x * 1.15, rng.uniform(5, 9), z)
        shape.limb([(x * 0.3, 0, 0), top], [0.5, 0.2], DARK_BARK)
    colors = LEAVES if green else DRY_LEAVES
    _add_leaves(shape, rng, (0, 4, 0), (9.5, 5.5, 5), 90 if green else 40, colors, 1.9)
    if green:
        color = FLOWERS[seed % len(FLOWERS)]
        for _ in range(26):
            angle = rng.uniform(0.05, math.pi - 0.05)
            far = rng.uniform(0.5, 1.05)
            x, y = 10 * far * math.cos(angle), 4 + 6 * far * math.sin(angle)
            shape.blob((x, y, -5), rng.uniform(0.6, 0.95), color)
    return shape


def _add_boulder(shape, rng, center, radii, color) -> None:
    """Rounded by the wind"""
    frame = turn(rng.uniform(-8, 8), rng.uniform(-40, 40), rng.uniform(-9, 9))
    shape.blob(center, radii, color, frame)
    for _ in range(4):
        shift = np.array([rng.uniform(-0.3, 0.3) for _ in range(3)]) * radii
        size = np.array(radii) * rng.uniform(0.76, 0.86)
        tint = np.array(color) * rng.uniform(0.94, 1.06)
        shape.blob(np.array(center) + shift, size, tint, frame)


def create_kopje(seed: int, green: bool) -> Sculpture:
    """Pile of large stones, 76 units wide"""
    rng, shape = random.Random(seed), Sculpture()
    places = ((-24, 7, 13), (-2, 9, 15), (22, 8, 14), (-13, 20, 11), (9, 21, 13))
    places += ((-3, 33, 9), (-35, 3, 7), (37, 3, 7), (-11, 3, 7), (12, 3, 8))
    places += ((15, 33, 6), (-22, 17, 6), (26, 18, 6))
    for x, y, size in places:
        radii = (size, size * rng.uniform(0.66, 0.85), size * 0.8)
        place = x, y, -0.8 * size + 0.35 * y
        _add_boulder(shape, rng, place, radii, rng.choice(STONES))
    colors = LEAVES if green else DRY_LEAVES
    for x, y in ((-34, 2), (-14, 3), (15, 2), (33, 2), (22, 32), (-16, 32)):
        radii = (6, 3.5, 3)
        _add_leaves(shape, rng, (x, y, -15 if y < 9 else 0), radii, 22, colors, 1.9)
    return shape


def create_roar_rock(green: bool) -> Sculpture:
    """Flat stone to climb on: 15 units high, 50 wide"""
    rng, shape = random.Random(3), Sculpture()
    shape.blob((0, 6.5, 0), (21, 8.4, 11), STONES[1])
    shape.blob((1, 11.0, 1), (17, 4.0, 9), STONES[3])
    for x, y, size in ((-17, 4, 9), (16, 4.5, 10), (-8, 3, 9), (7, 3, 8), (-23, 1, 5)):
        radii = (size, 0.72 * size, 0.8 * size)
        _add_boulder(shape, rng, (x, y, -4), radii, rng.choice(STONES[:3]))
    colors = LEAVES if green else DRY_LEAVES
    for x in (-24, -14, 3, 13, 23):
        _add_leaves(shape, rng, (x, 0.5, -12), (4.5, 3, 2), 16, colors, 1.4)
    return shape


def create_log() -> Sculpture:
    """Seen from the side: 66 units long, 8 high"""
    rng, shape = random.Random(8), Sculpture()

    def bark(along, angle):
        wave = np.sin(9 * angle + 0.5 * np.sin(along * 0.3)) + 0.5 * np.sin(23 * angle)
        ratio = np.clip(0.5 + 0.3 * wave, 0, 1)[:, None]
        return np.array(DARK_BARK) * (1 - ratio) + np.array((166, 122, 92)) * ratio

    line = [(0, 3.6, -32), (1, 4.0, -10), (0, 4.0, 12), (-1, 4.4, 31)]
    shape.limb(line, [3.7, 4.1, 3.9, 3.5], BARK, pattern=bark)
    for side, x in ((-1, -32), (1, 31)):  # Cut ends
        y = 3.6 if side < 0 else 4.4
        shape.blob((0, y, x + side * 3), (3.0, 3.1, 0.9), (232, 192, 142))
        shape.blob((0, y, x + side * 3.6), (1.6, 1.7, 0.6), (212, 164, 114))
    for x, height, lean in ((-19, 9, -4), (17, 12, 5)):
        line = [(0, 5, x), (0, 9, x + 0.3 * lean), (1, 5 + height, x + lean)]
        shape.limb(line, [1.6, 1.1, 0.5], BARK)
    for _ in range(60):  # Moss
        x, angle = rng.uniform(-26, 26), rng.uniform(-0.7, 0.9)
        y, z = 4 + 3.7 * math.cos(angle), 3.7 * math.sin(angle) + 0.4
        color = rng.choice(((126, 150, 84), (150, 166, 90)))
        shape.blob((z, y, x), (1.0, 0.6, 1.6), color)
    return shape


PETALS = ((255, 112, 128), (255, 176, 74), (226, 130, 236))


def create_flower(is_open: bool, kind: int) -> Sculpture:
    """Bud closed by the drought, or large open flower. 11 units high"""
    shape, color = Sculpture(), np.array(PETALS[kind], float)
    stem = (112, 160, 80) if is_open else (166, 148, 88)
    shape.limb([(0, 0, 0), (0.4, 3.5, 0), (0, 7, 0)], [0.7, 0.55, 0.6], stem)
    for side in (-1, 1):
        line = [(0, 0.6, -0.3), (side * 2.6, 3.4, -0.6), (side * 4.6, 3.0, -0.8)]
        shape.limb(line, [0.5, 0.95, 0.15], stem)
    center = np.array((0, 8.0, 0))
    count = 9 if is_open else 6
    for ring, (opening, length) in enumerate(((66, 5.6), (34, 4.4))):
        opening = opening if is_open else 9 - 6 * ring
        for index in range(count):
            turned = turn(yaw=360 * (index + 0.5 * ring) / count)
            tilt = math.radians(opening)
            way = turned @ np.array((0, math.cos(tilt), math.sin(tilt)))
            line = [center - (0, 1, 0), center + way * 0.5 * length]
            line.append(center + way * length + (0, 0.5 * is_open, 0))
            tint = color * (1 - 0.1 * ring) + 255 * 0.1 * ring
            tints = [tint * 0.8, tint, tint * 0.6 + 100]
            shape.limb(line, [0.6, 1.5 if is_open else 1.1, 0.3], tints, steps=5)
    if is_open:
        shape.blob(center + (0, 1.6, 0), (1.9, 1.5, 1.9), (255, 226, 110))
    return shape


def create_mound() -> Sculpture:
    """Built by the termites: 17 units high"""
    shape, color = Sculpture(), (204, 134, 96)
    for x, z, height, size in ((0, 0, 15, 5), (-4.5, 1, 9, 3.6), (4.5, 1, 7, 3.4)):
        line = [(1.2 * x, -1, z), (x, 0.5 * height, z), (0.8 * x, height, z)]
        shape.limb(line, [size, 0.7 * size, 0.4 * size], color)
    return shape


def create_grass(green: bool, bend: float, seed: int, size=(230, 130)) -> np.ndarray:
    """RGBA. Tuft 30 units wide. bend: -1 to 1, 1 = flattened to the right"""
    rng = random.Random(seed)
    smoothing = 3
    width, height = (side * smoothing for side in size)
    colors = ((204, 164, 84), (230, 194, 112), (178, 138, 72), (244, 216, 142))
    if green:
        colors = ((88, 148, 70), (122, 182, 80), (66, 120, 66), (168, 210, 100))
    image = np.zeros((height, width, 3), np.float32)
    image[:] = colors[0]
    alpha = np.zeros((height, width), np.uint8)
    for index in range(74):
        ratio = index / 73
        x = rng.uniform(0.25, 0.75) * width
        long = height * rng.uniform(0.5, 0.9) * (1 - 0.9 * abs(x / width - 0.5))
        lean = 0.9 * (x / width - 0.5) + 0.9 * bend + rng.uniform(-0.18, 0.18)
        color = np.array(rng.choice(colors)) * (0.72 + 0.34 * ratio)
        thick = rng.uniform(1.4, 2.5) * smoothing
        # Round at the bottom
        base = height - 4 - 75 * (x / width - 0.5) ** 2 * 4 - rng.uniform(0, 12)
        points = []
        for step in range(9):
            t = step / 8
            angle = lean * (0.35 + 0.9 * t)
            points.append(
                (x + long * t * math.sin(angle), base - long * t * math.cos(angle))
            )
        for step in range(8):
            a, b = (tuple(int(c) for c in point) for point in points[step : step + 2])
            line = max(1, round(thick * (1 - 0.85 * step / 7)))
            tint = color * (0.62 + 0.5 * step / 7)
            cv2.line(image, a, b, [float(c) for c in tint], line, cv2.LINE_AA)
            cv2.line(alpha, a, b, 255, line, cv2.LINE_AA)
        if index % 7 == 0:  # Ears, or flowers
            x, y = (int(c) for c in points[-1])
            tint = rng.choice(FLOWERS) if green else (250, 226, 160)
            axes = (8, 8) if green else (4, 12)
            tilt = math.degrees(lean)
            cv2.ellipse(image, (x, y), axes, tilt, 0, 360, tint, -1, cv2.LINE_AA)
            cv2.ellipse(alpha, (x, y), axes, tilt, 0, 360, 255, -1, cv2.LINE_AA)
    image = cv2.resize(np.clip(image, 0, 255), size, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)
    return np.dstack([image.astype(np.uint8), alpha])

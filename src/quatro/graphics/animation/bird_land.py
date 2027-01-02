"""The valley of the stork: misty meadows, forest, red canyon, and the village at sunset."""

import math
import random
from typing import List, Tuple

import numpy as np

from quatro.games.bird_world import Course, ease
from quatro.graphics.flight_view import Facets, Ground, Sky
from quatro.graphics.land_painter import SEA_LEVEL, Land, Panorama, create_palette

WIDTH = 900
RESOLUTION, LONG_RESOLUTION = 1.25, 1.0  # Smaller for a long flight: memory
LONG = 9000.0
BEFORE, AFTER = 60.0, 2200.0
SECTION = 88.0  # Length of the facets of the valley
MEADOW, FOREST, CANYON, EVENING = range(4)
LIMITS = (0.23, 0.47, 0.77)  # Of the regions, relative to the length
BLEND = 0.035
HAZES = ((246, 214, 208), (208, 228, 222), (250, 222, 190), (255, 204, 148))
TINTS = ((255, 234, 232), (255, 255, 255), (255, 246, 226), (255, 218, 176))
# Sides of the valley: distance to the river, height
PROFILES = (
    (
        (165, 0),
        (200, 8),
        (235, 18),
        (280, 30),
        (330, 38),
        (385, 52),
        (440, 60),
        (760, 74),
    ),
    ((100, 0), (124, 20), (150, 44), (184, 70), (222, 90), (262, 116), (310, 136))
    + ((640, 150),),
    ((74, 0), (93, 24), (98, 62), (104, 100), (124, 108), (130, 148), (137, 186))
    + ((560, 202),),
    (
        (190, 0),
        (230, 7),
        (268, 16),
        (314, 26),
        (364, 32),
        (420, 44),
        (480, 50),
        (760, 60),
    ),
)
COLORS = (
    ((150, 178, 116), (138, 168, 112), (126, 158, 110), (118, 150, 110))
    + ((110, 142, 112), (104, 134, 114), (100, 128, 118)),
    ((112, 146, 94), (90, 130, 90), (78, 118, 88), (70, 110, 86))
    + ((64, 102, 84), (60, 96, 84), (62, 102, 90)),
    ((212, 156, 104), (186, 92, 72), (222, 130, 84), (244, 192, 134))
    + ((196, 98, 74), (230, 142, 92), (206, 164, 108)),
    ((206, 178, 92), (194, 164, 86), (182, 150, 84), (172, 138, 86))
    + ((160, 128, 90), (150, 120, 94), (142, 114, 98)),
)
REPLACED = {  # Close to the limits of the regions
    (MEADOW, "pine"): "fir",
    (FOREST, "flowers"): "bush",
    (CANYON, "fir"): "pine",
    (CANYON, "tree"): "bush",
    (CANYON, "red"): "bush",
    (CANYON, "flowers"): "bush",
    (EVENING, "pine"): "tree",
    (EVENING, "fir"): "red",
}
LIGHT = np.array((-0.55, 0.62, -0.42))

Elements = List[Tuple[float, str, float, float]]  # z, sprite, x, y


def get_regions(ratio: float) -> np.ndarray:
    """Weight of each region"""
    weights = np.zeros(4)
    position = 0.0
    for limit in LIMITS:
        position += min(max((ratio - limit + BLEND) / (2 * BLEND), 0.0), 1.0)
    first = min(int(position), 2)
    weights[first + 1] = position - first
    weights[first] = 1 - weights[first + 1]
    return weights


def get_region(ratio: float) -> int:
    return sum(ratio > limit for limit in LIMITS)


def get_sky_mood(progress: float) -> float:
    places = (0.14, 0.24, 0.4, 0.5, 0.68, 0.8)
    return float(np.interp(progress, places, (0, 1, 1, 2, 2, 3)))


def _create_palettes():
    shore = SEA_LEVEL

    def palette(deep, water, bank, grass, far):
        light = [c + (255 - c) * 0.45 for c in water]
        stops = [(92, deep), (114, water), (shore - 5, water), (shore - 3, light)]
        stops += [(shore, bank), (shore + 9, [c * 0.93 for c in bank])]
        stops += [(shore + 13, grass), (190, far), (240, [c * 0.94 for c in far])]
        return create_palette(stops)

    meadow = palette(
        (128, 158, 190),
        (190, 196, 214),
        (226, 212, 184),
        (164, 190, 124),
        (138, 168, 112),
    )
    forest = palette(
        (58, 122, 128), (104, 168, 164), (190, 190, 160), (126, 160, 98), (96, 134, 86)
    )
    canyon = palette(
        (40, 138, 150),
        (96, 196, 190),
        (246, 214, 162),
        (224, 176, 118),
        (212, 152, 100),
    )
    evening = palette(
        (202, 130, 120),
        (255, 196, 138),
        (240, 204, 146),
        (206, 182, 96),
        (188, 156, 84),
    )
    places = [0.0]
    for limit in LIMITS:
        places += [limit - BLEND, limit + BLEND]
    palettes = (meadow, meadow, forest, forest, canyon, canyon, evening)
    return list(zip(places, palettes))


class BirdLand:
    def __init__(self, course: Course, zoom: float):
        self.course, self.length = course, course.length
        self.random = random.Random(7)
        resolution = RESOLUTION if self.length < LONG else LONG_RESOLUTION
        self.land = Land(WIDTH, -BEFORE, self.length + AFTER, resolution, seed=3)
        self.elements: Elements = []
        self.waterfalls: List[tuple] = []  # z, left and right sides
        self._shape()
        palettes = _create_palettes()
        self.land.color([(f * self.length, palette) for f, palette in palettes])
        self._shade()
        self._paint_details()
        self.facets = Facets()
        self._raise_sides()
        self._build_arches()
        self.facets.build()
        self._plant()
        self.elements.sort()
        self.ground = Ground(self.land.image, self.land.start, resolution)
        self.sky = create_sky(zoom)

    def _shape(self) -> None:
        """A river in the middle"""
        land = self.land
        middle = np.array([self.river_x(z) for z in land.z], np.float32)[:, None]
        rough = land.noise(70) + 0.5 * land.noise(26)
        distance = np.abs(land.x[None] - middle + 4 * land.noise(110)) + 1.8 * rough
        self.detail = land.noise(16)
        heights = SEA_LEVEL + 1.3 * (distance - 22)
        heights = np.minimum(heights, 168) + 12 * rough + 3 * self.detail
        # No lake far from the river
        land.heights = np.where(distance > 34, np.maximum(heights, 146), heights)

    def _shade(self) -> None:
        land = self.land
        light = 1 + 0.05 * self.detail + 0.07 * land.noise(60)
        land.shade(light)

    def _paint_details(self) -> None:
        """Light on the water, stones, grass and flowers"""
        rng, land, course = self.random, self.land, self.course
        z = 0.0
        while z < self.length + 900:
            z += rng.uniform(5, 11)
            ratio = z / self.length
            weights = get_regions(ratio)
            x = self.river_x(z) + rng.uniform(-13, 13)
            size = rng.uniform(4, 13)
            shine = ((236, 224, 236), (160, 210, 200), (170, 232, 222), (255, 232, 186))
            color = np.array(shine).T @ weights
            points = [(x + course.slope(z) * s, z + s) for s in (-size, 0, size)]
            land.line(points, color, rng.uniform(0.8, 1.7))
            for _ in range(5):
                side = rng.choice((-1, 1))
                far = rng.uniform(26, 190)
                x = self.river_x(z) + side * far
                region = get_region(ratio + rng.uniform(-0.03, 0.03))
                if region == CANYON or far < 32:
                    color = rng.choice(
                        ((196, 132, 92), (250, 218, 170), (178, 112, 84))
                    )
                    land.circle(x, z, rng.uniform(0.8, 2.6), color)
                elif region == FOREST or rng.random() < 0.5:
                    color = ((120, 152, 100), (82, 120, 80), 0, (176, 146, 78))[region]
                    land.circle(x, z, rng.uniform(2, 5), color)
                else:
                    flowers = ((255, 244, 244), (236, 160, 176), (250, 220, 130))
                    if region == EVENING:
                        flowers = ((226, 84, 60), (240, 112, 70), (255, 226, 150))
                    color = rng.choice(flowers)
                    for _ in range(7):
                        shift = rng.gauss(0, 9), rng.gauss(0, 9)
                        land.circle(x + shift[0], z + shift[1], 1.1, color)

    def _raise_sides(self) -> None:
        """Facets on both sides of the river"""
        count = int((self.length + AFTER - 300) / SECTION)
        self.sections = []
        rng = self.random
        for index in range(count + 1):
            z = index * SECTION - 20
            weights = get_regions(z / self.length)
            profile = np.tensordot(weights, np.array(PROFILES, float), axes=1)
            colors = np.tensordot(weights, np.array(COLORS, float), axes=1)
            middle = self.course.x(z)
            sides = []
            for side in (-1, 1):
                far = profile[:, 0].copy()
                up = profile[:, 1].copy()
                # Some parts are closer, or taller
                far += rng.uniform(-9, 11) + np.array([rng.uniform(-3, 3) for _ in far])
                up[2:] *= rng.uniform(0.9, 1.14)
                x = middle + side * far
                sides.append(np.stack([x, up, np.full(len(x), z)], axis=1))
            self.sections.append((z, sides, colors))
        for near, after in zip(self.sections, self.sections[1:]):
            faces = []
            for side in (0, 1):
                a, b = near[1][side], after[1][side]
                for band in reversed(range(len(a) - 1)):
                    quad = [a[band], a[band + 1], b[band + 1], b[band]]
                    shade = rng.uniform(0.95, 1.05)
                    inside = (1 - 2 * side, 1, 0)
                    faces.append(self._face(quad, near[2][band] * shade, inside))
            self.facets.add(near[0], faces)

    @staticmethod
    def _face(quad, color, toward) -> tuple:
        """Facet visible from the given direction, with its light"""
        normal = np.cross(quad[2] - quad[0], quad[1] - quad[0])
        normal /= np.linalg.norm(normal) + 1e-6
        if normal @ toward < 0:
            quad, normal = quad[::-1], -normal
        light = 0.8 + 0.3 * float(normal @ LIGHT)
        warm = np.array((1.0, 0.97, 0.9) if light > 0.85 else (0.94, 0.96, 1.08))
        return quad, np.clip(np.array(color) * light * warm, 0, 255).tolist()

    def side_height(self, x: float, z: float) -> float:
        """Height of the facets"""
        index = min(max(int((z + 20) / SECTION), 0), len(self.sections) - 2)
        ratio = (z - self.sections[index][0]) / SECTION
        side = int(x > self.course.x(z))
        heights = []
        for _, sides, _ in self.sections[index : index + 2]:
            points = sides[side][:: 1 if side else -1]
            heights.append(np.interp(x, points[:, 0], points[:, 1]))
        return heights[0] + (heights[1] - heights[0]) * ratio

    def _build_arches(self) -> None:
        """Natural bridges over the canyon, always above the bird"""
        rng = self.random
        for ratio in (0.56, 0.69):
            z = ratio * self.length
            middle = self.course.x(z)
            depth = 46.0
            top, bottom = [], []
            for step in range(11):
                part = 2 * step / 10 - 1
                x = middle + 128 * part
                bend = math.sqrt(max(0.0, 1 - part * part))
                bottom.append((x, 60 + 104 * bend + rng.uniform(-4, 4)))
                top.append((x, 196 + 8 * bend + rng.uniform(-6, 6)))
            faces = []
            for k in range(10):
                for low, high, color in (
                    (bottom, top, (214, 120, 80)),
                    (None, top, (240, 178, 120)),
                ):
                    a, b = high[k], high[k + 1]
                    if low is None:  # Lighter layer
                        c, d = ((x, y - 14) for x, y in (b, a))
                    else:
                        c, d = low[k + 1], low[k]
                    quad = [np.array((x, y, z)) for x, y in (a, b, c, d)]
                    shade = rng.uniform(0.96, 1.04)
                    color = np.array(color) * shade
                    faces.append(self._face(quad, color, (0, 0, -1)))
                a, b = bottom[k], bottom[k + 1]  # Underside
                quad = [(*a, z), (*b, z), (*b, z + depth), (*a, z + depth)]
                quad = [np.array(point) for point in quad]
                faces.insert(0, self._face(quad, (150, 80, 76), (0, -1, 0)))
            self.facets.add(z, faces)
        for ratio, side in ((0.515, 1), (0.61, -1), (0.655, 1), (0.735, -1)):
            self._add_waterfall(ratio * self.length, side)

    def _add_waterfall(self, z: float, side: int) -> None:
        """Lying on the rock, from the top down to the river"""
        index = int((z + 20) / SECTION)
        start, after = (
            section[1][side > 0] for section in self.sections[index : index + 2]
        )
        edges = []
        for ratio in (0.3, 0.5):
            points = start + (after - start) * ratio
            points = points[-2::-1] + (-1.5 * side, 1.0, 0.0)
            river = points[-1] + (-54.0 * side, -1.0, 0.0)
            edges.append([tuple(point) for point in (*points, river)])
        self.waterfalls.append((self.sections[index][0], *edges))

    def river_x(self, z: float) -> float:
        """In the middle of the valley, but next to the tower at the end"""
        return self.course.x(z) + 66 * ease((z - self.length + 950) / 650)

    def _add(self, name: str, x: float, z: float, lift: float = 0.0) -> None:
        region = get_region(z / self.length)
        y = self.side_height(x, z) + lift
        self.elements.append((z, f"{name}{region}", x, y))

    def _plant(self) -> None:
        rng, length, course = self.random, self.length, self.course
        z = 30.0
        while z < length + 1300:
            ratio = z / length
            region = get_region(ratio + rng.uniform(-BLEND, BLEND) * 0.6)
            z += (15, 8.5, 34, 17)[region] * rng.uniform(0.7, 1.3)
            side = rng.choice((-1, 1))
            if region == FOREST:
                far = rng.uniform(56, 330)
                name = rng.choice(("fir", "fir", "pine", "fir", "tree"))
            elif region == CANYON:
                low = rng.random() < 0.5
                far = rng.uniform(40, 84) if low else rng.uniform(150, 260)
                name = "bush" if low else rng.choice(("pine", "bush"))
            else:
                far = rng.uniform(46, 330)
                name = rng.choice(("tree", "bush", "tree", "flowers", "fir"))
                if region == EVENING:
                    name = rng.choice(("tree", "red", "bush", "flowers", "red"))
                    if abs(z - length) < 190 and far < 150:
                        continue
            x = course.x(z) + side * far
            name = REPLACED.get((get_region(z / length), name), name)
            if far < 150:
                self.land.darken(x + 4, z, 11, 4)
            self._add(name, x, z)
        z = 60.0
        while z < 0.43 * length:  # Mist on the river
            z += rng.uniform(75, 150)
            x = course.x(z) + rng.uniform(-90, 90)
            self._add("mist", x, z, rng.uniform(7, 16))
        for index in range(15):  # Village around the tower
            side = 1 if index % 2 else -1
            there = length - 170 + 28 * index
            x = side * rng.uniform(44, 74) + (-60 if index % 3 == 0 else 0)
            if side > 0:
                x += 66 if x > 0 else 0
            self.land.darken(x + 6, there, 18, 6)
            self._add("cottage", x, there)


def create_sky(zoom: float) -> Sky:
    """Dawn, morning, day in the canyon, and evening"""
    pictures = []

    def paint(colors, region: int, sun, ridges, clouds) -> None:
        haze = HAZES[region]
        picture = Panorama(zoom, (*colors, haze), haze, seed=11)
        x, y, radius, light = sun
        picture.glow(x, y, radius, light, 0.85)
        picture.glow(x, y, 0.2 * radius, (255, 253, 240), 0.95)
        color, amount = clouds
        picture.clouds(color, 50, 290, amount, 6.0)
        for height, size, peaks, color in ridges:
            picture.ridge(height, color, size, peaks, 0.85)
        pictures.append(picture)

    paint(
        ((126, 142, 196), (186, 176, 214), (240, 196, 204), (255, 220, 196)),
        MEADOW,
        (0.42, 84, 190, (255, 236, 190)),
        (
            (118, 190, 0.35, (196, 176, 206)),
            (82, 150, 0.2, (178, 164, 192)),
            (50, 120, 0.05, (160, 162, 170)),
            (26, 90, 0.0, (150, 168, 150)),
        ),
        ((255, 226, 220), 0.3),
    )
    paint(
        ((112, 168, 206), (158, 202, 220), (206, 230, 230), (232, 240, 226)),
        FOREST,
        (0.42, 130, 200, (255, 250, 220)),
        (
            (124, 190, 0.45, (160, 196, 206)),
            (84, 150, 0.2, (132, 178, 180)),
            (52, 120, 0.05, (112, 160, 150)),
            (28, 90, 0.0, (102, 148, 126)),
        ),
        ((255, 255, 252), 0.35),
    )
    paint(
        ((74, 146, 208), (134, 190, 226), (206, 222, 222), (248, 230, 200)),
        CANYON,
        (0.42, 190, 220, (255, 246, 210)),
        (
            (104, 150, 0.5, (226, 178, 160)),
            (74, 120, 0.3, (222, 156, 130)),
            (44, 100, 0.1, (226, 160, 118)),
        ),
        ((255, 250, 240), 0.25),
    )
    paint(
        ((94, 104, 170), (170, 126, 176), (244, 150, 124), (255, 190, 116)),
        EVENING,
        (0.42, 64, 240, (255, 232, 140)),
        (
            (112, 190, 0.35, (202, 128, 142)),
            (78, 150, 0.2, (206, 132, 122)),
            (48, 120, 0.05, (198, 138, 104)),
            (24, 90, 0.0, (192, 148, 96)),
        ),
        ((255, 190, 150), 0.42),
    )
    return Sky([p.get() for p in pictures], pictures[0].horizon, list(HAZES))

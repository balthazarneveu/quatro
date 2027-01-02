"""The land below the plane: fields, sea, mountains, and an airfield in the evening."""

import math
import random
from typing import List, Tuple

import numpy as np

from quatro.graphics.flight_view import Facets, Ground, Sky
from quatro.graphics.land_painter import SEA_LEVEL, Land, Panorama, create_palette

WIDTH = 1280
BEFORE, AFTER = 60.0, 2600.0  # Visible before the beginning and after the end
LONG = 10000.0
DAY, SUNSET, DUSK = range(3)
HAZES = ((214, 238, 250), (255, 198, 158), (146, 116, 178))
TINTS = ((255, 255, 255), (255, 214, 184), (142, 128, 190))
SUNSET_START, DUSK_START = 0.72, 0.9  # Relative to the length of the flight
RUNWAY_START, RUNWAY_END = -290.0, 420.0  # Around the end
RUNWAY_WIDTH = 64.0

# Height of the land along the flight: 128 is the level of the sea
RELIEF = ((0, 172), (0.2, 170), (0.27, 134), (0.33, 88), (0.47, 96), (0.53, 150))
RELIEF += ((0.58, 182), (0.68, 178), (0.73, 140), (0.77, 92), (0.85, 104))
RELIEF += ((0.9, 168), (1.2, 172))

Elements = List[Tuple[float, str, float, float]]  # z, sprite, x, y


def get_mood(ratio: float) -> int:
    return int(ratio > SUNSET_START) + int(ratio > DUSK_START)


def get_sky_mood(progress: float) -> float:
    return float(np.interp(progress, (0.64, 0.74, 0.86, 0.96), (0, 1, 1, 2)))


def _create_palettes():
    shore = SEA_LEVEL
    day = [(50, (24, 112, 190)), (92, (36, 148, 212)), (114, (70, 196, 222))]
    day += [(shore - 4, (150, 234, 228)), (shore - 2, (246, 255, 252))]
    day += [(shore, (255, 236, 180)), (shore + 7, (246, 218, 150))]
    sea = day + [(shore + 9, (150, 206, 96)), (170, (112, 184, 84))]
    sea += [(210, (84, 158, 80)), (255, (70, 140, 76))]
    country = day + [(shore + 9, (156, 208, 98)), (170, (134, 196, 88))]
    country += [(230, (112, 180, 84))]
    alpine = day + [(shore + 9, (138, 196, 104)), (165, (110, 176, 100))]
    alpine += [(190, (96, 156, 104)), (207, (150, 152, 146))]
    alpine += [(226, (178, 178, 180)), (234, (244, 248, 255))]
    sunset = [(50, (92, 84, 164)), (92, (150, 104, 178)), (114, (226, 142, 160))]
    sunset += [(shore - 4, (255, 190, 150)), (shore - 2, (255, 240, 214))]
    sunset += [(shore, (255, 214, 156)), (shore + 7, (244, 190, 130))]
    sunset += [
        (shore + 9, (192, 170, 88)),
        (180, (150, 148, 84)),
        (240, (124, 130, 80)),
    ]
    dusk = [(50, (54, 54, 122)), (100, (84, 74, 148)), (shore - 4, (170, 130, 180))]
    dusk += [(shore, (190, 156, 170)), (shore + 9, (92, 116, 122))]
    dusk += [(180, (72, 100, 112)), (240, (60, 90, 106))]
    names = (country, country, sea, sea, alpine, alpine, sunset, sunset, dusk, dusk)
    places = (0, 0.2, 0.27, 0.5, 0.57, 0.68, 0.74, 0.86, 0.94, 2)
    return list(zip(places, map(create_palette, names)))


class PlaneLand:
    def __init__(self, length: float, zoom: float):
        self.length = length
        self.random = random.Random(4)
        self.elements: Elements = []
        self.facets = Facets()
        resolution = 1.0 if length < LONG else 0.8  # To save memory
        self.land = Land(WIDTH, -BEFORE, length + AFTER, resolution, seed=5)
        self._shape()
        land = self.land
        land.color([(f * length, palette) for f, palette in _create_palettes()])
        self._shade()
        self._paint_fields()
        self._plant()
        self._raise_mountains()
        self._build_airfield()
        self.elements.sort()
        self.facets.build()
        self.ground = Ground(land.image, land.start, resolution)
        self.sky = create_sky(zoom)

    def _shape(self) -> None:
        land = self.land
        ratios = land.z / self.length
        base = np.interp(ratios, *zip(*RELIEF)).astype(np.float32)
        rough = np.interp(
            ratios, (0, 0.25, 0.34, 0.5, 0.7, 0.84, 0.9), (26, 30, 62, 50, 46, 30, 10)
        ).astype(np.float32)
        noise = land.noise(330) + 0.45 * land.noise(120) + 0.18 * land.noise(45)
        self.detail = land.noise(24)
        heights = base[:, None] + rough[:, None] * noise + 2.5 * self.detail
        # A river goes across the fields, down to the sea
        middle = 210 * np.sin(land.z / 430 + 2.2) + 30 * np.sin(land.z / 130)
        depth = np.interp(ratios, (0, 0.24, 0.3), (1, 1, 0)).astype(np.float32)
        distance = (land.x[None] - middle[:, None].astype(np.float32)) / 42
        river = np.exp(-(distance**2)) * depth[:, None]
        heights += (116 - np.maximum(heights, 116)) * np.minimum(1.5 * river, 1)
        # Flat land around the runway
        flat = np.interp(ratios, (0.885, 0.92), (0, 1)).astype(np.float32)[:, None]
        near = np.clip(2.2 - np.abs(land.x) / 130, 0, 1)[None] * flat
        land.heights = heights + (168 - heights) * near

    def _shade(self) -> None:
        """Light coming from the left, and shadows of the clouds"""
        land = self.land
        heights = land.heights
        slope = (heights - np.roll(heights, 2, axis=1)) * 0.022
        slope *= heights > SEA_LEVEL
        shadows = land.noise(210) + 0.4 * land.noise(70)
        light = 1.03 - 0.13 * np.clip(3.2 * (shadows - 0.32), 0, 1)
        land.shade(light + np.clip(slope, -0.16, 0.16) + 0.035 * self.detail)

    def _is_land(self, x: float, z: float, margin: float = 12) -> bool:
        return self.land.height(x, z) > SEA_LEVEL + margin

    def _tint(self, color, z: float):
        ratio = z / self.length
        places = (0.7, 0.75, 0.88, 0.94)
        tints = [TINTS[DAY], TINTS[SUNSET], TINTS[SUNSET], TINTS[DUSK]]
        return [
            c * np.interp(ratio, places, [t[k] for t in tints]) / 255
            for k, c in enumerate(color)
        ]

    def _paint_fields(self) -> None:
        """Patchwork with furrows, hedges and roads"""
        rng, land, length = self.random, self.land, self.length
        colors = ((244, 208, 96), (232, 184, 84), (168, 212, 92), (122, 186, 82))
        colors += ((206, 222, 122), (190, 140, 96), (250, 224, 130), (146, 200, 110))
        size_x, size_z = WIDTH / 9, 148.0
        rows = int((length + AFTER) / size_z) - 1
        corners = [
            [
                (
                    (i - 4.5) * size_x + rng.uniform(-20, 20),
                    (j + 0.1) * size_z + rng.uniform(-22, 22),
                )
                for i in range(9)
            ]
            for j in range(rows + 1)
        ]
        for j in range(rows):
            ratio = j * size_z / length
            if 0.25 < ratio < 0.895:
                continue
            line = [*corners[j], (corners[j][0][0] + WIDTH, corners[j][0][1])]
            after = [*corners[j + 1]]
            after.append((after[0][0] + WIDTH, after[0][1]))
            for i in range(9):
                quad = np.array([line[i], line[i + 1], after[i + 1], after[i]])
                center = quad.mean(axis=0)
                quad = center + (quad - center) * 0.93
                x, z = center
                if ratio > 0.8 and abs(x) < 130 and z < length + 700:
                    continue
                if rng.random() < 0.14 or not all(
                    self._is_land(*point) for point in [*quad, center]
                ):
                    continue
                self._paint_field(quad, rng.choice(colors), z)
        for side in (-1, 1):  # Country roads
            points = []
            for step in range(int(0.24 * length / 40)):
                z = step * 40.0
                x = side * 120 + 60 * math.sin(z / 300 + side) + 20 * math.sin(z / 90)
                points.append((x, z))
            land.line(points, (250, 236, 206), 7)
            land.line(points, (226, 206, 172), 5)

    def _paint_field(self, quad, color, z: float) -> None:
        rng, land = self.random, self.land
        color = self._tint(color, z)
        land.polygon(quad, [c * 0.8 for c in color])
        center = quad.mean(axis=0)
        land.polygon(center + (quad - center) * 0.97, color)
        dark = [c * 0.91 for c in color]
        a, b, c, d = quad
        if rng.random() < 0.5:
            a, b, c, d = b, c, d, a
        count = rng.choice((9, 12, 15))
        for step in range(1, count):
            ratio = step / count
            land.line([a + (b - a) * ratio, d + (c - d) * ratio], dark, 2.6)

    def _add(self, name: str, x: float, z: float, y: float = 0.0) -> None:
        mood = get_mood(z / self.length)
        self.elements.append((z, f"{name}{mood}", x, y))

    def _shadow(self, x: float, z: float, radius: float) -> None:
        """On the ground, on the right of something"""
        self.land.darken(x + 0.6 * radius, z, 1.5 * radius, 0.55 * radius)

    def _plant(self) -> None:
        """Trees, villages, boats and clouds"""
        rng, length = self.random, self.length
        z = 40.0
        while z < length + 1300:
            ratio = z / length
            z += rng.uniform(13, 21)
            x = rng.choice((-1, 1)) * rng.uniform(8, 420)
            if ratio > 0.86 and abs(x) < 90:
                continue
            height = self.land.height(x, z)
            if height > SEA_LEVEL + 12:
                if 0.56 < ratio < 0.72:
                    name = "pines"
                elif 0.3 < ratio < 0.53:
                    name = "palm"
                else:
                    name = rng.choice(("grove", "grove", "tree", "house", "pines"))
                if name == "house" and height < SEA_LEVEL + 20:
                    name = "tree"
                self._shadow(x, z, 9)
                self._add(name, x, z)
            elif height < SEA_LEVEL - 14 and rng.random() < 0.34:
                if ratio > 0.27:
                    self._add("boat", x, z)
        for ratio in (0.05, 0.115, 0.19):  # Villages around a church or a mill
            for side in (-1, 1):
                self._build_village(side * rng.uniform(85, 170), ratio * length)
        for ratio in (0.275, 0.52, 0.76):
            for side in (-1, 1):
                self._build_lighthouse(side, ratio * length)
        z = 250.0
        side = 1
        while z < length + 500:
            side = -side
            self._add("cloud", side * rng.uniform(150, 420), z, rng.uniform(150, 290))
            z += rng.uniform(90, 150)
        z = 620.0
        while z < 0.88 * length:
            if not 0.56 < z / length < 0.72:
                side = -side
                color = rng.randrange(3) if z < SUNSET_START * length else 0
                x = side * rng.uniform(125, 230)
                self._add(f"balloon{color}", x, z, rng.uniform(95, 190))
            z += rng.uniform(330, 520)

    def _build_village(self, x: float, z: float) -> None:
        rng = self.random
        places = [(0, 0)] + [
            (40 * math.cos(a) * s, 34 * math.sin(a) * s)
            for a, s in (
                (0.3, 1),
                (1.3, 0.9),
                (2.5, 1.1),
                (3.6, 1),
                (4.5, 0.9),
                (5.5, 1),
            )
        ]
        if not all(self._is_land(x + a, z + b, 10) for a, b in places):
            return
        self.land.circle(x, z, 34, (226, 210, 170))
        for index, (a, b) in enumerate(places):
            name = rng.choice(("church", "windmill")) if index == 0 else "house"
            self._shadow(x + a, z + b, 12)
            self._add(name, x + a, z + b)

    def _build_lighthouse(self, side: int, z: float) -> None:
        """On the shore"""
        for shift in range(0, 400, 12):
            for x in (side * 110, side * 160, side * 210):
                here = self.land.height(x, z + shift)
                if SEA_LEVEL + 4 < here < SEA_LEVEL + 20:
                    self._shadow(x, z + shift, 10)
                    self._add("lighthouse", x, z + shift)
                    return

    def _raise_mountains(self) -> None:
        rng, length = self.random, self.length
        snow = (246, 250, 255)
        z = 0.565 * length
        side = 1
        while z < 0.735 * length:
            side = -side
            radius = rng.uniform(95, 165)
            x = side * (radius + rng.uniform(62, 120))
            height = radius * rng.uniform(1.35, 1.9)
            self._add_peak(x, z, radius, height, (104, 158, 104), (150, 142, 152), snow)
            if rng.random() < 0.5:
                far = side * rng.uniform(400, 560)
                self._add_peak(far, z, 190, 330, (96, 146, 110), (140, 136, 154), snow)
            z += rng.uniform(70, 110)
        z = 0.34 * length
        while z < 0.5 * length:  # Green islands
            side = -side
            x = side * rng.uniform(190, 430)
            if self._is_land(x, z, 20):
                rock = (168, 158, 138)
                size = rng.uniform(45, 80)
                self._add_peak(x, z, size, size, (96, 172, 88), rock, (122, 196, 96))
                z += 120
            z += 12

    def _add_peak(self, x, z, radius, height, foot, rock, top) -> None:
        """Irregular pyramid, darker on the right"""
        rng = self.random
        sides = 7
        start = rng.uniform(0, 1)
        rings = []
        for level, size in ((-0.02, 1.0), (0.3, 0.56), (0.64, 0.26)):
            ring = []
            for k in range(sides):
                angle = 2 * math.pi * (k + start + rng.uniform(-0.2, 0.2)) / sides
                far = radius * size * rng.uniform(0.84, 1.16)
                up = height * (level + (rng.uniform(-0.09, 0.09) if level > 0 else 0))
                here = x + far * math.cos(angle), up, z + far * math.sin(angle)
                ring.append(here)
            rings.append(ring)
        summit = (x + rng.uniform(-0.05, 0.05) * radius, height, z)
        faces = []
        for k in range(sides):
            n = (k + 1) % sides
            low, middle, high = rings
            faces.append(((low[k], low[n], middle[n]), foot))
            faces.append(((low[k], middle[n], middle[k]), foot if k % 3 else rock))
            faces.append(((middle[k], middle[n], high[n]), rock))
            faces.append(((middle[k], high[n], high[k]), top if k % 2 else rock))
            faces.append(((high[k], high[n], summit), top))
        visible = []
        for points, color in faces:
            a, b, c = (np.array(point) for point in points)
            normal = np.cross(c - a, b - a)
            normal /= np.linalg.norm(normal)
            light = 0.74 + 0.34 * (normal @ (-0.72, 0.5, -0.48))
            color = self._tint([min(255, c * light) for c in color], z)
            visible.append((points, color))
        visible.sort(key=lambda face: -sum(point[2] for point in face[0]))
        self.facets.add(z - 0.3 * radius, visible)

    def _build_airfield(self) -> None:
        land, end = self.land, self.length
        start, stop = end + RUNWAY_START, end + RUNWAY_END
        half = RUNWAY_WIDTH / 2

        def box(x1, x2, z1, z2, color):
            land.polygon([(x1, z1), (x2, z1), (x2, z2), (x1, z2)], color)

        box(-half - 34, half + 34, start - 40, stop + 40, (88, 124, 118))
        for step in range(int((stop - start + 80) / 40)):  # Mown grass
            if step % 2:
                z = start - 40 + 40 * step
                box(-half - 34, half + 34, z, z + 40, (96, 134, 124))
        box(-half - 3, half + 3, start - 3, stop + 3, (214, 206, 226))
        box(-half, half, start, stop, (92, 88, 124))
        for k in range(8):  # Threshold
            x = -half + 6 + k * (RUNWAY_WIDTH - 12) / 7
            box(x - 2, x + 2, start + 8, start + 34, (240, 236, 250))
        z = start + 50
        while z < stop - 20:
            box(-1.4, 1.4, z, z + 20, (240, 236, 250))
            z += 38
        z = start
        while z < stop:
            for side in (-1, 1):
                x = side * (half + 6)
                land.circle(x, z, 7, (176, 140, 130))
                land.circle(x, z, 4, (232, 190, 140))
                self._add("lamp", x, z)
            z += 34
        for index, z in enumerate((70, 130, 190, 250)):
            for side in (-1, 1):
                self._add(
                    "hangar" if (index + side) % 3 else "tower", side * 78, end + z
                )
        for z in range(-240, 40, 28):
            for side in (-1, 1):
                self._add("flag", side * 47, end + z)


def create_sky(zoom: float) -> Sky:
    """Day, sunset and dusk"""
    day = Panorama(
        zoom, ((52, 142, 232), (96, 180, 244), (176, 222, 250), HAZES[0]), HAZES[0], 3
    )
    day.glow(0.3, 190, 190, (255, 252, 226), 0.75)
    day.glow(0.3, 190, 62, (255, 255, 244), 1.0)
    day.clouds((255, 255, 255), 30, 250, 0.5, 3.5)
    day.ridge(56, (150, 190, 226), 120, 0.8)
    day.ridge(30, (136, 190, 200), 90, 0.1)
    sunset = Panorama(
        zoom,
        ((88, 82, 172), (168, 104, 184), (250, 138, 140), (255, 190, 130), HAZES[1]),
        HAZES[1],
        3,
    )
    sunset.glow(0.38, 52, 230, (255, 226, 130), 0.9)
    sunset.disc(0.38, 52, 34, (255, 250, 206))
    sunset.clouds((255, 176, 150), 30, 270, 0.42, 4.5)
    sunset.ridge(46, (190, 108, 150), 120, 0.6)
    sunset.ridge(26, (206, 122, 140), 90, 0.1)
    dusk = Panorama(
        zoom,
        ((28, 30, 92), (58, 52, 134), (122, 84, 168), (226, 130, 164), HAZES[2]),
        HAZES[2],
        3,
    )
    for _ in range(90):
        x, y, size = dusk.rng.uniform(0, 1), dusk.rng.uniform(90, 290), 0.7
        dusk.disc(x, y, size + dusk.rng.uniform(0, 0.6), (236, 232, 255))
    dusk.glow(0.38, 20, 200, (255, 170, 150), 0.7)
    dusk.clouds((150, 100, 176), 30, 220, 0.3, 4.5)
    dusk.ridge(46, (92, 76, 150), 120, 0.6)
    dusk.ridge(26, (110, 88, 158), 90, 0.1)
    return Sky([p.get() for p in (day, sunset, dusk)], day.horizon, list(HAZES))

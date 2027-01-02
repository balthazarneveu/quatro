"""Ground and skies of the savanna. The ground exists twice: dry, and alive after the rain."""

import math
import random
from typing import List, Sequence, Tuple

import cv2
import numpy as np

from quatro.games.savanna_world import RAMP, RAVINE, STREAM, Savanna
from quatro.graphics.flight_view import LEVELS, Facets, Ground, Sky
from quatro.graphics.land_painter import Land, Panorama, create_palette

WIDTH = 832
RESOLUTION, LONG_RESOLUTION = 1.0, 0.72  # Smaller for a long game: memory
BEFORE, AFTER = 80.0, 1900.0
PLAIN, KOPJES, RIVER, SUNSET = range(4)
HAZES = ((250, 208, 184), (244, 226, 186), (252, 220, 160), (255, 190, 124))
RAIN_HAZE = (206, 204, 220)
HAZE_ROWS = 76  # Below the horizon, for a height of 1280 pixels
SHORE, WATER = 48, 34  # Heights
LAKE = 0.0, 235.0, 132.0, 95.0  # After the great rock: x, distance, half sizes
RIVER_X = 84.0  # Distance to the way
GLOW = np.array((150, 236, 255, 255), np.uint8)  # BGRA
GLOW_WIDTH = 34.0
LIGHT = np.array((-0.45, 0.7, -0.55))


class SavannaLand:
    def __init__(self, savanna: Savanna):
        self.savanna, self.course = savanna, savanna.course
        self.length = savanna.length
        long = savanna.num_rocks > 3
        resolution = LONG_RESOLUTION if long else RESOLUTION
        self.land = Land(WIDTH, -BEFORE, self.length + AFTER, resolution, seed=5)
        self.random = random.Random(11)
        self.regions = self.list_regions(savanna)
        legs = len(self.regions)
        leg = self.regions.index(RIVER)  # Limits of the river along the way
        self.river = (leg + 0.02) * savanna.leg, (leg + 0.96) * savanna.leg
        self._shape()
        dry, alive = _create_palettes()
        places = [(leg + 0.5) * savanna.leg for leg in range(legs)]

        def paint(palettes) -> np.ndarray:
            image = np.empty_like(self.land.image)
            self.land.image = image
            self.land.color([(z, palettes[r]) for z, r in zip(places, self.regions)])
            return image

        self.images = [paint(palettes) for palettes in (dry, alive)]
        self._shade()
        self._paint_details()
        self._paint_ravines()
        self.ground = Ground(self.images[0], self.land.start, resolution)
        alive_ground = Ground(self.images[1], self.land.start, resolution)
        self.greening = Greening(self.ground, alive_ground)
        self.facets = Facets()
        self._build_great_rock()
        self.facets.build()

    @staticmethod
    def list_regions(savanna: Savanna) -> List[int]:
        """Landscape of each part of the way"""
        legs = savanna.num_rocks + 1
        return [min(4 * leg // legs, SUNSET) for leg in range(legs)]

    def region_at(self, z: float) -> int:
        leg = int(max(z, 0) / self.savanna.leg)
        return self.regions[min(leg, len(self.regions) - 1)]

    def river_x(self, z: float) -> float:
        return self.course.x(z) + RIVER_X + 12 * math.sin(z / 90)

    def _shape(self) -> None:
        land = self.land
        middle = np.array([self.course.x(z) for z in land.z], np.float32)[:, None]
        rough = land.noise(70)
        fine = land.noise(18)
        heights = 176 + 46 * rough + 24 * land.noise(34) + 14 * fine
        # The way: bare earth
        distance = np.abs(land.x[None] - middle + 5 * land.noise(60)) + 3 * fine
        way = np.clip((distance - 8) / 9, 0, 1)
        heights = 92 + 12 * fine + (heights - 92 - 12 * fine) * way
        heights = np.maximum(heights, 62)

        def dig(distance, width: float):
            """Water where the distance is less than the width"""
            out = distance - width
            bed = WATER + 1.5 * out + 12 * np.maximum(out - 9, 0) + 4 * fine
            return np.minimum(heights, np.maximum(bed, 0))

        for obstacle in self.savanna.obstacles:
            if obstacle.kind == STREAM:
                line = obstacle.position + 9 * np.sin(land.x / 38)[None]
                distance = np.abs(land.z[:, None] - line) + 2 * rough
                heights = dig(distance, obstacle.size / 2 - 7)
        start, end = self.river
        inside = (land.z > start) & (land.z < end)
        line = np.array([self.river_x(z) for z in land.z[inside]], np.float32)
        ends = np.minimum(land.z[inside] - start, end - land.z[inside])
        width = 27 * np.sqrt(np.clip(ends / 120, 0, 1))[:, None]
        full = np.full_like(heights, 1e3)
        full[inside] = np.abs(land.x[None] - line[:, None]) + 27 - width
        heights = dig(full + 2 * rough, 27)
        x, z, half_width, half_length = LAKE
        across = (land.x[None] - self.course.x(self.length) - x) / half_width
        along = (land.z[:, None] - self.length - z) / half_length
        edge = np.sqrt(across**2 + along**2) + 0.06 * rough + 0.03 * fine
        heights = dig((edge - 1) * half_length + 60, 60)
        land.heights = heights.astype(np.float32)
        self.fine = fine

    def _shade(self) -> None:
        land = self.land
        light = 1 + 0.05 * self.fine + 0.06 * land.noise(50)
        for image in self.images:
            land.image = image
            land.shade(light)

    def _both(self, draw: str, *args, colors, **options) -> None:
        """Same drawing on the dry and on the alive ground"""
        for image, color in zip(self.images, colors):
            if color is not None:
                self.land.image = image
                getattr(self.land, draw)(*args, color, **options)

    def _dot(self, x: float, z: float, radius: float, color, color_alive) -> None:
        """Round even when it is very small: positions in 16ths of pixels"""
        land = self.land
        scale = 16 * land.resolution
        center = round((x + land.width / 2) * scale), round((z - land.start) * scale)
        for image, tint in zip(self.images, (color, color_alive)):
            if tint is not None:
                size = round(radius * scale)
                cv2.circle(image, center, size, land.bgr(tint), -1, cv2.LINE_AA, 4)

    def _paint_details(self) -> None:
        rng, land, course = self.random, self.land, self.course
        z = -BEFORE + 10
        flowers = ((255, 250, 236), (255, 206, 84), (255, 130, 120), (246, 160, 214))
        while z < self.length + 700:
            z += 2.0
            side = rng.choice((-1, 1))
            x = course.x(z) + side * (16 + 210 * rng.random() ** 1.4)
            if land.height(x, z) < SHORE + 8:
                if land.height(x, z) < WATER - 4:  # Cracks, or light on the water
                    size = rng.uniform(5, 14)
                    points = [(x - size, z), (x, z + rng.uniform(-2, 2)), (x + size, z)]
                    colors = (168, 128, 98), (196, 236, 240)
                    self._both(
                        "line", points, colors=colors, width=rng.uniform(0.7, 1.5)
                    )
                continue
            kind = rng.random()
            if kind < 0.3:  # Short grass
                colors = (rng.choice(((196, 150, 78), (240, 208, 136))),)
                colors += (rng.choice(((92, 148, 66), (168, 204, 98))),)
                for _ in range(3):
                    a, b = x + rng.gauss(0, 5), z + rng.gauss(0, 4)
                    self._both("line", [(a, b), (a + 1, b + 4)], colors=colors, width=1)
            elif kind < 0.42:
                size = rng.uniform(0.8, 2.4)
                self._dot(x, z, size, *((182, 134, 104),) * 2)
                self._dot(x, z + 0.5, size * 0.7, *((224, 180, 144),) * 2)
            else:  # Flowers, only after the rain
                color = rng.choice(flowers)
                for _ in range(6):
                    a, b = x + rng.gauss(0, 8), z + rng.gauss(0, 8)
                    self._dot(a, b, rng.uniform(1.0, 1.5), None, color)
            if rng.random() < 0.35:  # Small stones and marks on the way
                x = course.x(z) + rng.uniform(-11, 11)
                colors = (196, 118, 76), (168, 112, 76)
                points = [(x, z), (x + rng.uniform(-1, 1), z + rng.uniform(4, 10))]
                self._both("line", points, colors=colors, width=rng.uniform(0.8, 1.6))

    def _paint_ravines(self) -> None:
        land, rng = self.land, np.random.default_rng(3)
        scale = land.resolution
        columns = self.images[0].shape[1]

        def wander(strength: float, cell: int) -> np.ndarray:
            points = rng.uniform(-strength, strength, columns // cell + 1)
            points = np.append(points, points[0])
            return np.interp(np.arange(columns), np.arange(len(points)) * cell, points)

        # From the edge near the camera to the other one
        stops = (0.0, 0.03, 0.1, 0.4, 0.52, 0.9, 0.97, 1.0)
        tints = ((118, 62, 52), (74, 42, 52), (54, 34, 50), (62, 38, 52))
        tints += ((112, 62, 56), (206, 122, 82), (242, 186, 132), (226, 170, 110))
        tints = np.array(tints, float)
        for obstacle in self.savanna.obstacles:
            if obstacle.kind != RAVINE:
                continue
            first = obstacle.start + wander(2.0, 60) + wander(1.4, 17)
            last = obstacle.end + wander(2.0, 50) + wander(1.4, 14)
            top = round((obstacle.start - 8 - land.start) * scale)
            bottom = round((obstacle.end + 8 - land.start) * scale)
            z = land.start + (np.arange(top, bottom) + 0.5)[:, None] / scale
            ratio = (z - first) / (last - first)
            # Vertical folds of the wall
            light = 1 + 0.1 * wander(1, 9) + 0.06 * wander(1, 4)
            for image in self.images:
                part = image[top:bottom]
                inside = (ratio > 0) & (ratio < 1)
                for channel in range(3):
                    color = np.interp(ratio, stops, tints[:, 2 - channel]) * light
                    layer = part[..., channel]
                    layer[inside] = np.clip(color, 0, 255)[inside]

    def add_shadow(self, x: float, z: float, width: float, length: float) -> None:
        if z + length > self.length + AFTER - 20:
            return
        for image in self.images:
            self.land.image = image
            self.land.darken(x, z, width, length)

    def _build_great_rock(self) -> None:
        """A slope to climb, then a high platform above the lake"""
        rng = self.random
        x0, end = self.course.x(self.length), self.length
        rows = []
        for index in range(19):
            ratio = index / 18
            z = end - RAMP + (RAMP + 26) * ratio
            height = self.savanna.ground(min(z, end))
            half = 74 - 34 * ratio
            if index == 18:
                half = 22
            right = [(0.25 * half, height), (0.62 * half, height + 0.5)]
            right += [(half, height + 2), (half + 7, 0.66 * height)]
            right += [(half + 14, 0.3 * height), (half + 32 - 10 * ratio, -2)]
            points = [(-x, y) for x, y in right[::-1]] + right
            row = []
            for column, (x, y) in enumerate(points):
                jitter = 0 if column in (5, 6) else 1
                shift = rng.uniform(-4, 4) * jitter, rng.uniform(-3, 3) * jitter
                up = shift[1] * min(height / 20, 1)
                row.append(np.array((x0 + x + shift[0], max(y + up, -2), z)))
            rows.append(row)
        tops = ((208, 142, 100), (224, 164, 114), (232, 174, 124))
        cliffs = ((168, 96, 80), (204, 126, 92), (184, 108, 84))
        for near, far in zip(rows, rows[1:]):
            faces = []
            for column in (0, 10, 1, 9, 2, 8, 3, 7, 4, 6, 5):
                quad = [near[column], far[column], far[column + 1], near[column + 1]]
                away = abs(column - 5)
                color = tops[2 - away] if away < 3 else cliffs[away - 3]
                toward = (0, 1, 0) if away < 3 else (column - 5, 0.3, 0)
                shade = rng.uniform(0.965, 1.035)
                # Two triangles: the quads are not flat
                for points in (quad[:3], [quad[0], quad[2], quad[3]]):
                    tint = np.array(color) * shade * rng.uniform(0.985, 1.015)
                    faces.append(make_face(points, tint, toward))
            self.facets.add(near[0][2], faces)


def make_face(points, color, toward) -> tuple:
    """Facet visible from the given direction, with its light"""
    normal = np.cross(points[2] - points[0], points[1] - points[0])
    normal /= np.linalg.norm(normal) + 1e-6
    if normal @ toward < 0:
        points, normal = points[::-1], -normal
    light = 0.74 + 0.36 * float(normal @ LIGHT)
    return points, np.clip(np.array(color) * light, 0, 255).tolist()


def _create_palettes() -> Tuple[List[np.ndarray], List[np.ndarray]]:
    """Dry, then alive, for each region"""

    def palette(bed, deep_bed, shore, earth, light, grass, dark):
        stops = [(0, deep_bed), (WATER - 8, bed), (WATER, bed), (WATER + 3, shore)]
        stops += [(SHORE, shore), (62, earth), (92, earth), (116, light)]
        stops += [(150, light), (190, grass), (240, dark)]
        return create_palette(stops)

    mud, sand = ((206, 166, 126), (190, 148, 112)), (232, 200, 150)
    dry = [
        palette(
            *mud, sand, (208, 134, 94), (236, 190, 132), (228, 180, 114), (206, 152, 98)
        ),
        palette(
            *mud, sand, (212, 136, 86), (238, 198, 126), (230, 186, 106), (206, 158, 88)
        ),
        palette(
            *mud, sand, (210, 134, 82), (240, 196, 118), (230, 182, 98), (206, 154, 82)
        ),
        palette(
            *mud, sand, (206, 118, 74), (242, 180, 104), (228, 160, 88), (200, 130, 76)
        ),
    ]
    waters = (
        ((140, 190, 206), (84, 146, 178)),
        ((88, 186, 200), (40, 138, 168)),
        ((96, 184, 190), (48, 140, 160)),
        ((255, 210, 142), (246, 158, 116)),
    )
    grounds = (
        ((182, 120, 84), (176, 192, 108), (136, 176, 92), (96, 146, 84)),
        ((186, 124, 80), (166, 198, 96), (120, 176, 82), (80, 142, 76)),
        ((184, 122, 78), (172, 196, 90), (128, 174, 76), (88, 142, 70)),
        ((186, 112, 70), (196, 186, 84), (154, 164, 74), (112, 132, 68)),
    )
    alive = []
    for water, ground in zip(waters, grounds):
        alive.append(palette(*water, (226, 204, 150), *ground))
    return dry, alive


class Greening:
    """Copies the alive ground over the dry one, in circles around the lion"""

    # Rows copied together, and furthest distance where each level is displayed
    STEPS = ((8, 250.0), (3, 480.0), (2, 800.0), (1, 1500.0))

    def __init__(self, ground: Ground, alive: Ground):
        self.ground, self.alive = ground, alive
        rng = np.random.default_rng(2)
        self.jitters = rng.uniform(-5, 5, 4096).tolist()

    def _to_row(self, z: float, along: int) -> int:
        return round((z - self.ground.start) * self.ground.resolution / along)

    def spread(
        self, x: float, z: float, before: float, radius: float, glow: float = GLOW_WIDTH
    ) -> None:
        """The circle grows from a radius to the next one, behind a ring of light"""
        for level, (across, along) in enumerate(LEVELS):
            target, source = self.ground.levels[level], self.alive.levels[level]
            step, limit = self.STEPS[level]
            rough = 1.0
            if not glow:  # Small circle: more precise
                step, rough = max(1, step // 4), 0.2
            unit = along / self.ground.resolution
            zoom = self.ground.resolution / across
            center = (x + self.ground.half_width) * zoom
            reach = min(radius + glow, limit)
            first = self._to_row(z - min(reach, 45), along) // step * step
            last = min(self._to_row(z + reach, along), len(target))
            columns = target.shape[1]
            for row in range(max(first, 0), last, step):
                dz = self.ground.start + (row + step / 2) * unit - z
                jitter = rough * self.jitters[(row // step * 7 + level) % 4096]
                widths = []
                for size in (before, radius, radius + glow):
                    size = max(size + jitter, 0)
                    widths.append(math.sqrt(max(size * size - dz * dz, 0.0)) * zoom)
                if widths[0] > columns:
                    continue
                rows = slice(row, row + step)
                for start, end, shine in (
                    (widths[0], widths[1], False),
                    (widths[1], widths[2], True),
                ):
                    for a, b in (
                        (center - end, center - start),
                        (center + start, center + end),
                    ):
                        a, b = max(int(a), 0), min(int(b), columns)
                        if a >= b:
                            continue
                        if shine:
                            part = target[rows, a:b] // 2
                            target[rows, a:b] = part + GLOW // 2
                        else:
                            target[rows, a:b] = source[rows, a:b]

    def fill(self, start: float, end: float) -> None:
        """Everything between two places. The end is irregular"""
        ground = self.ground
        for level, (_, along) in enumerate(LEVELS):
            target, source = ground.levels[level], self.alive.levels[level]
            first = max(self._to_row(start, along), 0)
            last = min(self._to_row(min(end, 1e6), along), len(target))
            target[first:last] = source[first:last]
            columns = target.shape[1]
            rows = min(round(90 * ground.resolution / along), len(target) - last)
            if rows <= 0:
                continue
            turns = np.arange(columns) * 2 * math.pi / columns
            edge = 0.5 + 0.25 * np.sin(5 * turns) + 0.16 * np.sin(13 * turns + 1)
            edge += 0.09 * np.sin(41 * turns)
            mask = (np.arange(rows)[:, None] < edge * rows).astype(np.uint8)
            zone = slice(last, last + rows)
            cv2.copyTo(source[zone], mask, target[zone])


# Skies


def _paint_sky(zoom: float, colors, haze, sun, ridges, clouds) -> Panorama:
    picture = Panorama(zoom, (*colors, haze), haze, seed=11)
    below = np.arange(len(picture.alpha)) - picture.horizon
    ratio = np.clip(below / (HAZE_ROWS * zoom / 2), 0, 1)
    picture.alpha = 255 * np.minimum(1.1 * (1 - ratio) ** 1.7, 1)
    x, y, radius, light, disc = sun
    if radius:
        picture.glow(x, y, radius, light, 0.9)
        picture.glow(x, y, 2.2 * disc, (255, 250, 226), 0.9)
        picture.disc(x, y, disc, (255, 250, 228))
    for color, low, high, amount in clouds:
        picture.clouds(color, low, high, amount, 6.0)
    for height, size, peaks, color in ridges:
        picture.ridge(height, color, size, peaks, 0.8)
    return picture


def _add_volcano(picture: Panorama, x: float, height: float, color, snow) -> None:
    """Large mountain alone in the plain, white at the top"""
    zoom, columns = picture.zoom, np.arange(picture.width)
    away = np.abs(columns / picture.width - x)
    away = np.minimum(away, 1 - away) * 900
    rng = np.random.default_rng(6)
    rough = np.convolve(rng.normal(0, 1, picture.width + 14), np.ones(15) / 15, "valid")
    top = height * np.exp(-((np.maximum(away - 26, 0) / 120) ** 1.25)) + 2.5 * rough
    top = top * np.clip((330 - away) / 120, 0, 1)
    above = (picture.horizon - np.arange(picture.horizon))[:, None] / zoom
    cover = np.clip((top[None] - above) * zoom + 0.5, 0, 1)[..., None]
    haze = np.array(picture.haze, np.float32)
    fade = np.clip(above / (0.75 * height), 0, 1)[..., None] * 0.82
    tint = haze + (np.array(color, np.float32) - haze) * fade
    limit = 0.72 * height + 9 * np.sin(columns / 7.0) + 5 * np.sin(columns / 2.7)
    white = np.clip((above - limit[None]) / 5, 0, 1)[..., None]
    tint = tint + (np.array(snow, np.float32) - tint) * white * 0.9
    sky = picture.pixels[: picture.horizon]
    sky += (tint - sky) * cover


def _add_rainbow(picture: Panorama, x: float) -> None:
    rows, columns = np.mgrid[: picture.horizon, : picture.width].astype(np.float32)
    dx, dy = columns - x * picture.width, picture.horizon + 40 * picture.zoom - rows
    far = np.sqrt(dx * dx + dy * dy) / picture.zoom
    hues = ((170, 120, 240), (90, 150, 250), (100, 220, 150), (255, 236, 110))
    hues += ((255, 176, 90), (255, 110, 110))
    place = np.clip((far - 196) / 30, 0, 1) * (len(hues) - 1)
    light = np.stack(
        [
            np.interp(place, range(len(hues)), [hue[k] for hue in hues])
            for k in range(3)
        ],
        axis=2,
    )
    band = np.clip(1 - np.abs(far - 211) / 17, 0, 1)
    fade = np.clip(dy / (150 * picture.zoom), 0.35, 1)
    sky = picture.pixels[: picture.horizon]
    sky += (light - sky) * (0.5 * band**0.7 * fade)[..., None]


def create_sky(zoom: float, regions: Sequence[int]) -> Sky:
    """Three steps after each roar: rain, rainbow, then the sky of the next region"""
    sun = (0.27, 46, 230, (255, 226, 170), 22)
    dawn = _paint_sky(
        zoom,
        ((118, 128, 190), (186, 158, 200), (248, 176, 166), (255, 206, 162)),
        HAZES[PLAIN],
        sun,
        ((44, 150, 0.1, (196, 158, 176)), (20, 100, 0, (206, 160, 148))),
        (((255, 196, 186), 60, 280, 0.35),),
    )
    day = _paint_sky(
        zoom,
        ((74, 158, 214), (134, 198, 226), (206, 228, 216), (248, 238, 200)),
        HAZES[KOPJES],
        (0.33, 236, 200, (255, 250, 214), 20),
        ((40, 150, 0.1, (168, 178, 170)), (20, 100, 0, (186, 176, 136))),
        (((255, 255, 252), 80, 290, 0.38),),
    )
    gold = _paint_sky(
        zoom,
        ((98, 158, 204), (170, 198, 208), (246, 222, 170), (255, 224, 150)),
        HAZES[RIVER],
        (0.3, 140, 230, (255, 240, 170), 24),
        ((44, 150, 0.1, (196, 170, 140)), (20, 100, 0, (204, 166, 110))),
        (((255, 246, 222), 70, 280, 0.42),),
    )
    sunset = _paint_sky(
        zoom,
        ((88, 72, 148), (170, 92, 150), (244, 120, 104), (255, 172, 84)),
        HAZES[SUNSET],
        (0.2, 62, 290, (255, 214, 110), 60),
        ((30, 150, 0.1, (186, 96, 104)), (16, 100, 0, (176, 96, 76))),
        (((255, 150, 120), 90, 290, 0.42),),
    )
    rain = _paint_sky(
        zoom,
        ((118, 124, 160), (146, 152, 184), (186, 188, 208), (226, 218, 214)),
        RAIN_HAZE,
        (0.25, 40, 200, (255, 236, 196), 0.1),
        ((40, 150, 0.1, (156, 160, 180)), (20, 100, 0, (158, 164, 160))),
        (((104, 108, 146), 110, 320, 0.75), ((214, 214, 232), 60, 240, 0.35)),
    )
    _add_volcano(dawn, 0.1, 92, (150, 128, 176), (255, 224, 216))
    _add_volcano(day, 0.1, 92, (122, 152, 182), (255, 255, 255))
    _add_volcano(gold, 0.1, 92, (160, 150, 168), (255, 250, 232))
    _add_volcano(sunset, 0.1, 92, (140, 78, 118), (255, 190, 160))
    _add_volcano(rain, 0.1, 92, (128, 136, 166), (232, 232, 244))
    clear = (dawn, day, gold, sunset)
    plain = [picture.get() for picture in clear]
    dark = rain.get()
    bright = {}
    panoramas, hazes = [plain[regions[0]]], [HAZES[regions[0]]]
    for region in regions[1:]:
        if region not in bright:
            _add_rainbow(clear[region], 0.22)
            bright[region] = clear[region].get()
        panoramas += [dark, bright[region], plain[region]]
        hazes += [RAIN_HAZE, HAZES[region], HAZES[region]]
    return Sky(panoramas, dawn.horizon, hazes)

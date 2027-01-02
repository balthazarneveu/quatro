"""Tools to paint a land seen from the sky, and its panoramas, with numpy and OpenCV."""

import math
from typing import List, Sequence, Tuple

import cv2
import numpy as np

from quatro.graphics.flight_view import HAZE_HEIGHT

Color = Sequence[int]
SEA_LEVEL = 128
COARSE = 4  # The height of the land is known every 4 pixels
CHUNK = 64  # Rows having the same palette


def create_noise(rng, rows: int, columns: int, cell: float) -> np.ndarray:
    """Smooth, from -1 to 1. Repeated on the sides"""
    small_rows = int(rows / cell) + 3
    small_columns = max(2, round(columns / cell))
    grid = rng.uniform(-1, 1, (small_rows, small_columns)).astype(np.float32)
    grid = np.concatenate([grid[:, -2:], grid, grid[:, :2]], axis=1)
    width = columns / small_columns
    size = round(width * (small_columns + 4)), round(small_rows * cell)
    image = cv2.resize(grid, size, interpolation=cv2.INTER_CUBIC)
    left = round(2 * width)
    return image[:rows, left : left + columns]


def create_palette(stops: Sequence[Tuple[int, Color]]) -> np.ndarray:
    """Color (RGB) for each height from 0 to 255"""
    positions = [position for position, _ in stops]
    channels = [
        np.interp(range(256), positions, [color[k] for _, color in stops])
        for k in range(3)
    ]
    return np.stack(channels, axis=1)


class Land:
    """Picture of the land. x = 0 is in the middle, repeated on the sides"""

    def __init__(self, width: float, start: float, end: float, resolution=1.0, seed=0):
        self.rng = np.random.default_rng(seed)
        self.width, self.start, self.end = width, start, end
        self.resolution = resolution
        columns = round(width * resolution / COARSE) * COARSE
        rows = round((end - start) * resolution / COARSE) * COARSE
        self.image = np.empty((rows, columns, 4), np.uint8)
        self.shape = rows // COARSE, columns // COARSE
        unit = COARSE / resolution
        # Positions of the coarse pixels
        self.z = (start + unit * (np.arange(self.shape[0]) + 0.5)).astype(np.float32)
        self.x = (unit * (np.arange(self.shape[1]) + 0.5) - width / 2).astype(
            np.float32
        )
        self.heights = np.zeros(self.shape, np.float32)

    def noise(self, size: float) -> np.ndarray:
        return create_noise(self.rng, *self.shape, size * self.resolution / COARSE)

    def height(self, x: float, z: float) -> float:
        unit = self.resolution / COARSE
        row = int(min(max((z - self.start) * unit, 0), self.shape[0] - 1))
        column = int((x + self.width / 2) * unit) % self.shape[1]
        return float(self.heights[row, column])

    def color(self, palettes: Sequence[Tuple[float, np.ndarray]]) -> None:
        """Paint everything. palettes: (z, palette), mixed in between"""
        np.clip(self.heights, 0, 255, out=self.heights)
        heights = self.heights.astype(np.uint8)
        rows, columns = self.image.shape[:2]
        heights = cv2.resize(heights, (columns, rows), interpolation=cv2.INTER_CUBIC)
        positions = [z for z, _ in palettes]
        stack = np.array([palette for _, palette in palettes])
        gray = np.empty((CHUNK, columns, 4), np.uint8)
        for row in range(0, rows, CHUNK):
            z = self.start + row / self.resolution
            index = np.interp(z, positions, range(len(positions)))
            first = min(int(index), len(positions) - 1)
            second = min(first + 1, len(positions) - 1)
            palette = stack[first] + (stack[second] - stack[first]) * (index - first)
            table = np.full((1, 256, 4), 255, np.uint8)
            table[0, :, :3] = palette[:, ::-1]
            part = heights[row : row + CHUNK]
            cv2.cvtColor(part, cv2.COLOR_GRAY2BGRA, dst=gray[: len(part)])
            cv2.LUT(gray[: len(part)], table, dst=self.image[row : row + CHUNK])

    def shade(self, light: np.ndarray, tints=None) -> None:
        """Multiply by a coarse picture: 1 = no change. tints: (z, RGB), also mixed"""
        rows, columns = self.image.shape[:2]
        light = np.clip(160 * light, 0, 255).astype(np.uint8)
        light = cv2.resize(light, (columns, rows), interpolation=cv2.INTER_LINEAR)
        for row in range(0, rows, CHUNK):
            part = cv2.cvtColor(light[row : row + CHUNK], cv2.COLOR_GRAY2BGRA)
            image = self.image[row : row + CHUNK]
            cv2.multiply(image, part, dst=image, scale=1 / 160)

    def pixel(self, x: float, z: float) -> Tuple[int, int]:
        return (
            round((x + self.width / 2) * self.resolution),
            round((z - self.start) * self.resolution),
        )

    def _copies(self, points) -> List[np.ndarray]:
        """Also on the other side when the limit is crossed"""
        points = np.array([self.pixel(*point) for point in points], np.int32)
        columns = self.image.shape[1]
        copies = [points]
        if points[:, 0].min() < 60:
            copies.append(points + (columns, 0))
        if points[:, 0].max() > columns - 60:
            copies.append(points - (columns, 0))
        return copies

    def polygon(self, points, color: Color) -> None:
        for copy in self._copies(points):
            cv2.fillPoly(self.image, [copy], self.bgr(color), cv2.LINE_AA)

    def line(self, points, color: Color, width: float, closed=False) -> None:
        width = max(1, round(width * self.resolution))
        for copy in self._copies(points):
            cv2.polylines(
                self.image, [copy], closed, self.bgr(color), width, cv2.LINE_AA
            )

    def circle(self, x: float, z: float, radius: float, color: Color) -> None:
        radius = max(1, round(radius * self.resolution))
        for copy in self._copies([(x, z)]):
            center = int(copy[0, 0]), int(copy[0, 1])
            cv2.circle(self.image, center, radius, self.bgr(color), -1, cv2.LINE_AA)

    def darken(self, x: float, z: float, width: float, length: float) -> None:
        """Soft shadow. width, length: from the center"""
        column, row = self.pixel(x, z)
        width, length = (max(2, round(s * self.resolution)) for s in (width, length))
        left, top = column - width, row - length
        if left < 0 or top < 0:
            return
        part = self.image[top : row + length, left : column + width]
        rows, columns = np.ogrid[: part.shape[0], : part.shape[1]]
        far = ((rows - length) / length) ** 2 + ((columns - width) / width) ** 2
        part[:] = part * (1 - 0.34 * np.clip(1.6 * (1 - far), 0, 1))[..., None]

    @staticmethod
    def bgr(color: Color) -> Tuple[int, int, int, int]:
        red, green, blue = (int(c) for c in color)
        return blue, green, red, 255


class Panorama:
    """Sky and mountains far away, at half the resolution of the screen"""

    ABOVE = 300  # Rows above the horizon, for a screen of 360 x 640

    def __init__(self, zoom: float, colors: Sequence[Color], haze: Color, seed=0):
        """
        :param zoom: 1 for a screen of 720 x 1280
        :param colors: From the top to the horizon
        """
        self.rng = np.random.default_rng(seed)
        self.zoom = zoom
        self.width = round(900 * zoom)
        self.horizon = round(self.ABOVE * zoom)
        self.haze = haze
        below = round(HAZE_HEIGHT * zoom / 2)
        steps = np.linspace(0, 1, self.horizon)
        stops = np.linspace(0, 1, len(colors))
        gradient = np.stack(
            [np.interp(steps, stops, [c[k] for c in colors]) for k in range(3)], axis=1
        )
        margin = round(70 * zoom)  # Transparent, visible when the camera is tilted
        rows = self.horizon + below + margin
        self.pixels = np.empty((rows, self.width, 3), np.float32)
        self.pixels[: self.horizon] = gradient[:, None]
        self.pixels[self.horizon :] = haze
        ratio = np.clip((np.arange(rows) - self.horizon) / below, 0, 1)
        self.alpha = 255 * np.minimum(1.15 * (1 - ratio) ** 1.6, 1)

    def glow(self, x: float, y: float, radius: float, color: Color, strength=1.0):
        """Soft light. x from 0 to 1, y above the horizon and radius in pixels"""
        rows, columns = np.mgrid[: self.horizon, : self.width].astype(np.float32)
        dx = np.abs(columns - x * self.width)
        dx = np.minimum(dx, self.width - dx)
        dy = rows - (self.horizon - y * self.zoom)
        distance = np.sqrt(dx * dx + dy * dy) / (radius * self.zoom)
        light = strength * np.exp(-(distance**2) * 2.2)[..., None]
        sky = self.pixels[: self.horizon]
        sky += (np.array(color, np.float32) - sky) * light

    def disc(self, x: float, y: float, radius: float, color: Color) -> None:
        center = round(16 * x * self.width), round(16 * (self.horizon - y * self.zoom))
        radius = round(16 * radius * self.zoom)
        color = [float(c) for c in color]
        cv2.circle(self.pixels, center, radius, color, -1, cv2.LINE_AA, 4)

    def clouds(self, color: Color, low: float, high: float, amount=0.5, flat=5.0):
        """Long soft clouds. low, high: above the horizon, in pixels"""
        shape = self.horizon, self.width
        total = np.zeros(shape, np.float32)
        for size, weight in ((60, 1.0), (28, 0.55), (12, 0.28)):
            noise = create_noise(
                self.rng, int(shape[0] * flat), shape[1], size * self.zoom * 1.6
            )
            total += weight * cv2.resize(noise, shape[::-1], cv2.INTER_AREA)
        above = (self.horizon - np.arange(self.horizon)) / self.zoom
        middle, half = (low + high) / 2, (high - low) / 2
        fade = np.clip(1.3 - np.abs(above - middle) / half, 0, 1)[:, None]
        cover = np.clip((total - 0.75 + amount) * 1.5, 0, 0.9) * fade
        sky = self.pixels[: self.horizon]
        sky += (np.array(color, np.float32) - sky) * cover[..., None]

    def ridge(self, height: float, color: Color, size: float, peaks=0.0, mist=0.6):
        """Line of hills or mountains. peaks: 0 = round hills, 1 = sharp mountains"""
        total = np.zeros(self.width, np.float32)
        for scale, weight in ((1, 1.0), (0.42, 0.45), (0.17, 0.2), (0.07, 0.07)):
            noise = create_noise(self.rng, 1, self.width, size * scale * self.zoom)[0]
            sharp = 1 - 2 * np.abs(noise)
            total += weight * (noise * (1 - peaks) + sharp * peaks)
        total = (total - total.min()) / (total.max() - total.min())
        tops = height * self.zoom * (0.3 + 0.7 * total)
        rows = min(math.ceil(tops.max()) + 2, self.horizon)
        above = np.arange(rows, 0, -1, dtype=np.float32)[:, None]
        cover = np.clip(tops[None] - above + 0.5, 0, 1)[..., None]
        fade = 1 - mist * np.clip(1 - above / (0.8 * height * self.zoom), 0, 1)
        haze, color = np.array(self.haze, np.float32), np.array(color, np.float32)
        color = haze + (color - haze) * fade[..., None]
        sky = self.pixels[self.horizon - rows : self.horizon]
        sky += (color - sky) * cover

    def get(self) -> np.ndarray:
        """BGRA"""
        image = np.empty((*self.pixels.shape[:2], 4), np.uint8)
        image[..., :3] = np.clip(self.pixels[..., ::-1], 0, 255)
        image[..., 3] = self.alpha[:, None]
        return image

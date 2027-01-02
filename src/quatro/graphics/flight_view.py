"""Flying over a large painted land: shared by the plane and the bird.

The ground and the sky are deformed by OpenCV at half the resolution, with the tilt of the
camera. The facets of the mountains and the sprites are drawn on top of them.
x goes to the right, y goes up, z goes forward.
"""

import math
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Callable, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import pygame

Color = Sequence[int]

FOCAL = 700.0  # For a height of 1280 pixels
NEAR = 8.0
FOG_START, FOG_END, FOG_MAX = 420.0, 1500.0, 0.96
HAZE_HEIGHT = 116  # Below the horizon, for a height of 1280 pixels
STEP = 0.064  # Of the logarithm of the sizes of the sprites
# Reduction of the ground (x, z), and its blur accepted before using the following one
LEVELS = ((1, 1), (2, 4), (4, 12), (6, 36))
MAX_SQUEEZE = 2.2
MASKS = (0xFF0000, 0xFF00, 0xFF)
POOL = ThreadPoolExecutor(2)
NEAR_DEPTH = 280.0  # The ground is blurry: a quarter of the resolution is enough


def run_together(works: Sequence[Callable]) -> None:
    """OpenCV does not share such small pictures between the processors: this does"""
    others = [POOL.submit(work) for work in works[1:]]
    works[0]()
    for other in others:
        other.result()


def fog_amount(depth):
    """0 = clear, 1 = hidden. Number or array"""
    ratio = np.clip((depth - FOG_START) / (FOG_END - FOG_START), 0.0, 1.0)
    return FOG_MAX * ratio**0.9


def as_array(surface: pygame.Surface) -> np.ndarray:
    """Rows, columns, BGRA. Shares the memory of the surface"""
    width, height = surface.get_size()
    buffer = np.frombuffer(surface.get_buffer(), np.uint8)
    return buffer.reshape(height, surface.get_pitch() // 4, 4)[:, :width]


class Ground:
    """Painted land. Repeated on the sides, not in depth"""

    def __init__(self, image: np.ndarray, start: float, resolution: float = 1.0):
        """
        :param image: BGRA, the first row is at z = start, x = 0 is in the middle
        :param resolution: Pixels per unit
        """
        self.start, self.resolution = start, resolution
        self.half_width = image.shape[1] / resolution / 2
        self.levels = []
        for across, along in LEVELS:
            size = image.shape[1] // across, image.shape[0] // along
            previous = self.levels[-1] if self.levels else image
            small = cv2.resize(previous, size, interpolation=cv2.INTER_AREA)
            self.levels.append(image if across == 1 else small)


class Sky:
    """Panoramas with an alpha channel: the haze below the horizon is transparent"""

    def __init__(self, panoramas: List[np.ndarray], horizon: int, hazes: List[Color]):
        self.panoramas, self.horizon, self.hazes = panoramas, horizon, hazes
        self.mood = 0.0
        self.image = panoramas[0].copy()
        self.haze = np.array(hazes[0], dtype=float)

    def set_mood(self, mood: float) -> None:
        """From 0 to the number of panoramas - 1, in between is a mix"""
        mood = min(max(mood, 0.0), len(self.panoramas) - 1.0)
        whole = mood == int(mood)
        if abs(mood - self.mood) < 0.02 and not (whole and mood != self.mood):
            return
        self.mood = mood
        first = min(int(mood), len(self.panoramas) - 2)
        ratio = mood - first
        before, after = self.panoramas[first : first + 2]
        cv2.addWeighted(before, 1 - ratio, after, ratio, 0, dst=self.image)
        before, after = (np.array(haze) for haze in self.hazes[first : first + 2])
        self.haze = before + (after - before) * ratio


class Billboard:
    """Image standing in the world, fading in the haze"""

    def __init__(
        self,
        image: pygame.Surface,
        width: float,
        haze: Color,
        anchor: Tuple[float, float] = (0.5, 1.0),
        soft: bool = False,
    ):
        """
        :param width: In world units
        :param soft: Large transparent areas, like a cloud
        """
        self.image, self.width, self.haze = image, width, haze
        self.anchor, self.soft = anchor, soft
        self.height = width * image.get_height() / image.get_width()
        self.step = STEP if width < 40 else 1.4 * STEP
        self._cache: dict = {}

    def get(self, scale: float, focal: float) -> pygame.Surface:
        """scale: pixels per unit"""
        level = round(math.log(scale) / self.step)
        image = self._cache.get(level)
        if image is None:
            scale = math.exp(level * self.step)
            size = [max(1, round(s * scale)) for s in (self.width, self.height)]
            image = pygame.transform.smoothscale(self.image, size)
            fog = float(fog_amount(focal / scale))
            if fog > 0:
                keep = int(255 * (1 - fog))
                # Also more transparent in the distance: no sudden appearance
                alpha = int(255 * min(1.0, 3.5 * (1 - fog)))
                multiply = pygame.BLEND_RGBA_MULT
                image.fill((keep, keep, keep, alpha), special_flags=multiply)
                added = [int(c * fog) for c in self.haze]
                image.fill(added, special_flags=pygame.BLEND_RGB_ADD)
            if not self.soft:
                image.set_alpha(255, pygame.RLEACCEL)
            self._cache[level] = image
        return image

    def clear(self) -> None:
        """Free the memory, when it is not visible any more"""
        self._cache.clear()

    def preload(self, focal: float, nearest: float, furthest: float = FOG_END) -> None:
        first = round(math.log(focal / furthest) / self.step)
        last = round(math.log(focal / nearest) / self.step)
        for level in range(first, last + 1):
            self.get(math.exp(level * self.step), focal)


class Facets:
    """Colored triangles or quads of the mountains, grouped in meshes"""

    def __init__(self):
        self._meshes: List[Tuple[float, list]] = []
        self.positions: List[float] = []

    def add(self, z: float, faces: Sequence[Tuple[Sequence, Color]]) -> None:
        """faces: (points, color), the first ones are drawn first.

        The points turn clockwise when they are seen from the visible side.
        """
        self._meshes.append((z, list(faces)))

    def build(self) -> None:
        self._meshes.sort(key=lambda mesh: mesh[0])
        self.positions = [z for z, _ in self._meshes]
        points, colors, self.starts = [], [], [0]
        for _, faces in self._meshes:
            for corners, color in faces:
                corners = list(corners)
                points.append(corners + corners[-1:] * (4 - len(corners)))
                colors.append(color)
            self.starts.append(len(points))
        self.points = np.array(points, dtype=float).reshape(-1, 4, 3)
        self.colors = np.array(colors, dtype=float).reshape(-1, 3)
        first, second, third, _ = np.moveaxis(self.points, 1, 0)
        self.normals = np.cross(third - first, second - first)
        self.offsets = (self.normals * first).sum(axis=1)


class FlightView:
    def __init__(self, screen: pygame.Surface, ground: Ground, sky: Sky):
        self.screen, self.ground, self.sky = screen, ground, sky
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.x = self.z = self.yaw = self.roll = 0.0  # Angles in radians
        self.altitude = 200.0
        self.horizon = 0.34 * self.height
        self.heading = 0.0  # Of the landscape far away, in radians
        size = 2 * (self.width // 4), 2 * (self.height // 4)
        # Surfaces sharing the memory of the arrays
        self.low_pixels, self.sky_pixels = (
            np.zeros((size[1], size[0], 4), np.uint8) for _ in range(2)
        )
        self.low, self.sky_layer = (
            pygame.image.frombuffer(pixels, size, "BGRA")
            for pixels in (self.low_pixels, self.sky_pixels)
        )
        # Bottom of the screen, even smaller
        self.near_pixels = np.zeros((size[1] // 2, size[0] // 2, 4), np.uint8)
        self.items: List[tuple] = []
        # Fast path: the picture is enlarged directly into the screen
        self.direct = (
            screen.get_bitsize() == 32
            and screen.get_masks()[:3] == MASKS
            and screen.get_pitch() == 4 * self.width
            and (self.width % 4, self.height % 4) == (0, 0)
        )
        size = 4 * (self.width // 4), 4 * (self.height // 4)
        self.buffer = None if self.direct else pygame.Surface(size, 0, 32, (*MASKS, 0))
        self._rotate()

    def _rotate(self) -> None:
        self.cos, self.sin = math.cos(self.yaw), math.sin(self.yaw)
        self.cos_roll, self.sin_roll = math.cos(self.roll), math.sin(self.roll)

    def look(self, x, altitude, z, yaw=0.0, roll=0.0) -> None:
        """roll: positive when the left side of the horizon goes up"""
        self.x, self.altitude, self.z = x, altitude, z
        self.yaw, self.roll = yaw, roll
        self._rotate()

    def depth(self, x: float, z: float) -> float:
        return self.sin * (x - self.x) + self.cos * (z - self.z)

    def project(self, x, y, z) -> Optional[Tuple[float, float, float]]:
        """Position on the screen and pixels per unit, None behind the camera"""
        dx, dz = x - self.x, z - self.z
        depth = self.sin * dx + self.cos * dz
        if depth < NEAR:
            return None
        scale = self.focal / depth
        right = (self.cos * dx - self.sin * dz) * scale
        down = (self.altitude - y) * scale
        return (
            self.width / 2 + self.cos_roll * right - self.sin_roll * down,
            self.horizon + self.sin_roll * right + self.cos_roll * down,
            scale,
        )

    def project_points(self, points: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Same thing for an array (..., 3): positions (..., 2), depths"""
        dx, dz = points[..., 0] - self.x, points[..., 2] - self.z
        depth = self.sin * dx + self.cos * dz
        scale = self.focal / np.maximum(depth, NEAR)
        right = (self.cos * dx - self.sin * dz) * scale
        down = (self.altitude - points[..., 1]) * scale
        x = self.width / 2 + self.cos_roll * right - self.sin_roll * down
        y = self.horizon + self.sin_roll * right + self.cos_roll * down
        return np.stack([x, y], axis=-1), depth

    def add(self, depth: float, draw: Callable, *args) -> None:
        """Something to draw: the furthest ones first"""
        self.items.append((depth, draw, args))

    def add_sprite(self, sprite: Billboard, x, y, z, nearest=60.0, size=1.0) -> None:
        position = self.project(x, y, z)
        if position is None or position[2] * nearest > self.focal:
            return
        sx, sy, scale = position
        depth = self.focal / scale
        half = sprite.width * scale * size
        if depth < FOG_END and -half < sx < self.width + half:
            self.add(depth, self._draw_sprite, sprite, sx, sy, scale * size)

    def _draw_sprite(self, sprite: Billboard, x, y, scale) -> None:
        image = sprite.get(scale, self.focal)
        width, height = image.get_size()
        anchor_x, anchor_y = sprite.anchor
        corner = round(x - anchor_x * width), round(y - anchor_y * height)
        self.screen.blit(image, corner)

    def add_facets(self, facets: Facets, before: float, after: float = FOG_END) -> None:
        """before, after: limits of the distance to the position of the meshes"""
        first = bisect_left(facets.positions, self.z + before)
        last = bisect_left(facets.positions, self.z + after)
        if first >= last:
            return
        start, end = facets.starts[first], facets.starts[last]
        eye = np.array([self.x, self.altitude, self.z])
        visible = facets.normals[start:end] @ eye > facets.offsets[start:end]
        faces = np.flatnonzero(visible) + start
        corners, depths = self.project_points(facets.points[faces])
        fog = fog_amount(depths.mean(axis=1))[:, None]
        x, y = corners[..., 0], corners[..., 1]
        visible = (depths.min(axis=1) > NEAR) & (fog[:, 0] < FOG_MAX)
        visible &= (x.max(axis=1) > 0) & (x.min(axis=1) < self.width)
        visible &= y.min(axis=1) < self.height
        faces, fog = faces[visible], fog[visible]
        colors = facets.colors[faces] * (1 - fog) + self.sky.haze * fog
        corners = corners[visible].tolist()
        colors = colors.astype(int).tolist()
        limits = np.searchsorted(faces, facets.starts[first : last + 1]).tolist()
        for mesh, (a, b) in enumerate(zip(limits, limits[1:]), first):
            if a < b:
                depth = facets.positions[mesh] - self.z
                self.add(depth, self._draw_faces, colors[a:b], corners[a:b])

    def _draw_faces(self, colors, corners) -> None:
        for color, points in zip(colors, corners):
            pygame.draw.polygon(self.screen, color, points)

    def draw_background(self) -> None:
        """Ground and sky"""
        # In the small pictures. Even, for the smaller one
        row = self.horizon + self.focal * self.altitude / NEAR_DEPTH
        row += 2 * self._tilt_margin()
        split = min(2 * round(row / 4), len(self.low_pixels))
        works = self._slice_ground(self.low_pixels, 0, split)
        works += self._slice_ground(self.near_pixels, split // 2, len(self.near_pixels))
        run_together(works + [self._turn_sky])
        rows = self._sky_rows()
        self.low.blit(self.sky_layer, (0, 0), (0, 0, self.width, rows))
        self._enlarge(split)

    def draw_items(self) -> None:
        """Everything added since the last call"""
        for _, draw, args in sorted(self.items, key=lambda item: -item[0]):
            draw(*args)
        self.items.clear()

    def _tilt_margin(self) -> float:
        return abs(self.sin_roll) * self.width / 4 + 1

    def _slice_ground(
        self, target: np.ndarray, first: int, last: int
    ) -> List[Callable]:
        """Functions drawing the slices, one for each reduction of the land.

        Args:
            target: picture of the whole screen, smaller
            first, last: rows of this picture
        """
        ground, columns = self.ground, target.shape[1]
        zoom = columns / self.width
        focal, horizon, middle = self.focal * zoom, self.horizon * zoom, columns / 2
        c, s, h = self.cos_roll, self.sin_roll, self.altitude
        # Each line gives a value from (column, row, 1)
        down = np.array([-s, c, s * middle - c * horizon]) / focal
        right = np.array([c, s, -c * middle - s * horizon]) / focal
        one = np.array([0.0, 0.0, 1.0])
        x = (self.x + ground.half_width) * down
        x += h * (self.cos * right + self.sin * one)
        z = (self.z - ground.start) * down + h * (self.cos * one - self.sin * right)
        x, z = x * ground.resolution, z * ground.resolution
        works, bottom = [], last
        for level, (across, along) in enumerate(LEVELS):
            # Limit where the pictures are squeezed too much
            squeeze = MAX_SQUEEZE * along * self.focal / 2 * h / ground.resolution
            top = int(horizon + focal * h / math.sqrt(squeeze))
            if level == len(LEVELS) - 1:
                top = int(horizon - self._tilt_margin())
            top = min(max(top, first), bottom)
            if top == bottom:
                continue
            matrix = np.array([x / across, z / along, down])
            matrix[:, 2] += matrix[:, 1] * top
            works.append(
                partial(
                    cv2.warpPerspective,
                    ground.levels[level],
                    matrix,
                    (columns, bottom - top),
                    dst=target[top:bottom],
                    flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                    borderMode=cv2.BORDER_WRAP,
                )
            )
            bottom = top
        return works

    def _sky_rows(self) -> int:
        rows = (self.horizon + HAZE_HEIGHT * self.zoom) / 2 + self._tilt_margin()
        return min(int(rows), self.low.get_height())

    def _turn_sky(self) -> None:
        """Without any interpolation: the picture is soft, and enlarged afterwards"""
        horizon, middle = self.horizon / 2, self.width / 4
        c, s = self.cos_roll, self.sin_roll
        rows = self._sky_rows()
        shift = self.heading * self.focal / 2
        matrix = np.array(
            [
                [c, s, -c * middle - s * horizon + middle + shift],
                [-s, c, s * middle - c * horizon + self.sky.horizon],
            ]
        )
        cv2.warpAffine(
            self.sky.image,
            matrix,
            (self.sky_pixels.shape[1], rows),
            dst=self.sky_pixels[:rows],
            flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_WRAP,
        )

    def _enlarge(self, split: int) -> None:
        if self.direct:
            self._enlarge_into(self.screen, split)
            return
        self._enlarge_into(self.buffer, split)
        size = self.width, self.height
        self.screen.blit(pygame.transform.scale(self.buffer, size), (0, 0))

    def _enlarge_into(self, canvas: pygame.Surface, split: int) -> None:
        """The picture has half the resolution above the split, a quarter below"""
        pixels = as_array(canvas)

        def enlarge(source, start, end):
            part = pixels[start:end]
            if len(part):
                cv2.resize(source, part.shape[1::-1], dst=part)

        middle = split // 2
        low, near = self.low_pixels, self.near_pixels
        run_together(
            (
                partial(enlarge, low[:middle], 0, 2 * middle),
                partial(enlarge, low[middle:split], 2 * middle, 2 * split),
                partial(enlarge, near[split // 2 :], 2 * split, len(pixels)),
            )
        )

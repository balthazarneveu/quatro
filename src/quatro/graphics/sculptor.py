"""Small round 3D sculptures (animals) turned into soft cartoon images with numpy.

Everything is made of ellipsoids, often in a row to shape a limb. Slow: the pictures are
created once for all by a script.
x goes to the right, y goes up, z goes forward: seen from behind when yaw = 0.
"""

import math
from typing import Callable, List, Optional, Sequence, Tuple

import cv2
import numpy as np

SMOOTHING = 3
KEY_LIGHT = np.array([-0.45, 0.78, 0.18])  # In front of the camera: x, up, toward it
SKY, EARTH = np.array([1.06, 1.03, 1.02]), np.array([0.66, 0.54, 0.6])
RIM = np.array([255.0, 222.0, 160.0])
CONTOUR = np.array([0.42, 0.34, 0.42])

Color = Sequence[float]
# (distance along the limb, angle around it in radians: 0 = top) -> RGB (n, 3)
Pattern = Callable[[np.ndarray, np.ndarray], np.ndarray]


def turn(pitch: float = 0.0, yaw: float = 0.0, roll: float = 0.0) -> np.ndarray:
    """Degrees. Nose up, nose to the right, right side down"""
    a, b, c = (math.radians(angle) for angle in (pitch, yaw, roll))
    around_x = [
        [1, 0, 0],
        [0, math.cos(a), math.sin(a)],
        [0, -math.sin(a), math.cos(a)],
    ]
    around_y = [
        [math.cos(b), 0, math.sin(b)],
        [0, 1, 0],
        [-math.sin(b), 0, math.cos(b)],
    ]
    around_z = [
        [math.cos(c), math.sin(c), 0],
        [-math.sin(c), math.cos(c), 0],
        [0, 0, 1],
    ]
    return np.array(around_y) @ np.array(around_x) @ np.array(around_z)


def curve(points: Sequence, steps: int) -> np.ndarray:
    """Catmull-Rom, for positions, sizes..."""
    points = np.array(points, dtype=float)
    if len(points) == 2:
        ratio = np.linspace(0, 1, steps + 1)[:, None]
        return points[0] + (points[1] - points[0]) * ratio
    padded = np.concatenate([points[:1], points, points[-1:]])
    result = []
    for a, b, c, d in zip(padded, padded[1:], padded[2:], padded[3:]):
        t = np.arange(steps)[:, None] / steps
        part = 2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2
        result.append((part + (3 * b - a - 3 * c + d) * t**3) / 2)
    return np.concatenate(result + [points[-1:]])


class Sculpture:
    def __init__(self):
        self.parts: List[tuple] = []

    def blob(
        self,
        center,
        radii,
        color: Color,
        frame: Optional[np.ndarray] = None,
        shine: float = 0.0,
    ) -> None:
        """Ellipsoid. frame: orientation of its axes"""
        radii = np.broadcast_to(np.array(radii, float), 3)
        frame = np.eye(3) if frame is None else frame
        color = np.array(color, float)
        self.parts.append((np.array(center, float), radii, frame, color, None, shine))

    def limb(
        self,
        points: Sequence,
        sizes: Sequence[float],
        color,
        flat: float = 1.0,
        steps: int = 8,
        pattern: Optional[Pattern] = None,
    ) -> None:
        """Smooth shape along the points.

        Args:
            sizes: radius at each point
            color: RGB, or one for each point
            flat: width relative to the height
        """
        path = curve(points, steps)
        radii = curve(np.array(sizes, float)[:, None], steps)[:, 0]
        colors = np.array(color, float)
        if colors.ndim == 1:
            colors = np.repeat(colors[None], len(path), axis=0)
        else:
            colors = curve(colors, steps)
        gaps = np.linalg.norm(np.diff(path, axis=0), axis=1)
        along = np.concatenate([[0.0], np.cumsum(gaps)])
        count = max(len(path), int(along[-1] / (0.28 * max(radii.mean(), 0.5))))
        places = np.linspace(0, along[-1], count)
        path = np.stack([np.interp(places, along, path[:, k]) for k in range(3)], 1)
        colors = np.stack([np.interp(places, along, colors[:, k]) for k in range(3)], 1)
        radii = np.maximum(np.interp(places, along, radii), 0.02)
        axes = np.gradient(path, axis=0)
        axes /= np.linalg.norm(axes, axis=1)[:, None] + 1e-9
        for index in range(count):
            size = radii[index] * np.array([flat, 1, 1])
            inside = 0 < index < count - 1
            drawing = pattern, axes[index], places[index], radii[index], inside
            self.parts.append(
                (path[index], size, np.eye(3), colors[index], drawing, 0.0)
            )

    def render(
        self,
        size: Tuple[int, int],
        scale: float,
        yaw: float = 0.0,
        pitch: float = 28.0,
        ground: float = 0.9,
        contour: float = 1.0,
        grain: float = 0.0,
    ) -> np.ndarray:
        """RGBA.

        Args:
            size: of the image
            scale: pixels per unit
            pitch: the camera looks down
            ground: height of the origin in the image, 1 = bottom
            contour: strength of the dark lines
            grain: rough surface, like a stone
        """
        zoom = scale * SMOOTHING
        width, height = (side * SMOOTHING for side in size)
        p = math.radians(pitch)
        down = [
            [1, 0, 0],
            [0, math.cos(p), math.sin(p)],
            [0, math.sin(p), -math.cos(p)],
        ]
        view = np.array(down) @ turn(yaw=yaw)
        depth = np.full((height, width), -1e9, np.float32)
        normals = np.zeros((height, width, 3), np.float32)
        colors = np.zeros((height, width, 3), np.float32)
        shines = np.zeros((height, width), np.float32)
        for center, radii, frame, color, drawing, shine in self.parts:
            axes = view @ frame / radii  # Columns: axes of the ellipsoid
            matrix = axes @ axes.T
            cx, cy, cz = view @ center
            inverse = view @ frame * radii
            reach = np.sqrt((inverse**2).sum(axis=1))
            left = max(int(width / 2 + (cx - reach[0]) * zoom), 0)
            right = min(int(width / 2 + (cx + reach[0]) * zoom) + 2, width)
            top = max(int(ground * height - (cy + reach[1]) * zoom), 0)
            bottom = min(int(ground * height - (cy - reach[1]) * zoom) + 2, height)
            if left >= right or top >= bottom:
                continue
            x = (np.arange(left, right) + 0.5 - width / 2) / zoom - cx
            y = (ground * height - np.arange(top, bottom) - 0.5) / zoom - cy
            x, y = np.meshgrid(x, y)
            a = matrix[2, 2]
            b = matrix[0, 2] * x + matrix[1, 2] * y
            c = matrix[0, 0] * x * x + 2 * matrix[0, 1] * x * y + matrix[1, 1] * y * y
            delta = b * b - a * (c - 1)
            inside = delta > 0
            z = (-b + np.sqrt(np.maximum(delta, 0))) / a
            zone = slice(top, bottom), slice(left, right)
            inside &= z + cz > depth[zone]
            if cy - reach[1] < 4 * math.cos(p):  # Nothing under the ground
                level = view[0, 1] * x + view[1, 1] * y + view[2, 1] * z
                inside &= level + center[1] > 0
            if not inside.any():
                continue
            points = np.stack([x[inside], y[inside], z[inside]], axis=1)
            normal = points @ matrix
            normal /= np.linalg.norm(normal, axis=1)[:, None]
            if drawing:
                pattern, axis, place, radius, joined = drawing
                local = normal @ view
                along = local @ axis
                if pattern:
                    side = np.arctan2(local[:, 0], local[:, 1])
                    color = pattern(place + radius * along, side)
                if joined:  # No visible rings
                    normal = (local - along[:, None] * axis) @ view.T
                    normal /= np.linalg.norm(normal, axis=1)[:, None] + 1e-6
            depth[zone][inside] = (z + cz)[inside]
            normals[zone][inside] = normal
            colors[zone][inside] = color
            shines[zone][inside] = shine
        if grain:
            _roughen(normals, colors, grain)
        return _shade(depth, normals, colors, shines, size, contour)


def _roughen(normals, colors, grain: float) -> None:
    rng = np.random.default_rng(1)
    rows, columns = normals.shape[:2]
    for cell, strength in ((40, 0.5), (14, 0.7), (5, 0.5)):
        shape = rows // cell + 2, columns // cell + 2, 2
        noise = rng.normal(0, grain * strength, shape).astype(np.float32)
        noise = cv2.resize(noise, (columns, rows), interpolation=cv2.INTER_CUBIC)
        normals[..., :2] += 0.5 * noise
        colors *= 1 + 0.16 * noise[..., :1]


def _shade(depth, normals, colors, shines, size, contour: float) -> np.ndarray:
    filled = depth > -1e8
    normals = cv2.GaussianBlur(normals, (0, 0), 1.3)  # No visible joint
    normals /= np.linalg.norm(normals, axis=2, keepdims=True) + 1e-6
    light = normals @ (KEY_LIGHT / np.linalg.norm(KEY_LIGHT))
    light = np.clip(0.42 + 0.62 * light, 0, 1)
    light = light * light * (3 - 2 * light)
    image = colors * (EARTH + (SKY - EARTH) * light[..., None])
    # Light of the sky on the edges
    edge = np.clip(1 - normals[..., 2], 0, 1) ** 2.2 * np.clip(normals[..., 1], 0, 1)
    image += (RIM - image) * (0.55 * edge)[..., None]
    image += (255 - image) * (shines * np.clip(light * 2 - 1.25, 0, 1))[..., None]
    # Contact shadows: the parts in front darken the ones behind them
    near = np.where(filled, depth, depth[filled].min() if filled.any() else 0)
    for radius, strength, limit in ((2.0, 0.5, 2.2), (7.0, 0.32, 4.0)):
        gap = np.clip((cv2.GaussianBlur(near, (0, 0), radius) - near) / limit, 0, 1)
        dark = (strength * contour * gap)[..., None]
        image *= 1 - dark * (1 - CONTOUR)
    alpha = filled.astype(np.float32)
    # Thin dark outline inside the shape
    inner = cv2.GaussianBlur(alpha, (0, 0), 1.6)
    line = np.clip((0.86 - inner) * 2.2, 0, 1) * 0.5 * contour
    image *= 1 - line[..., None] * (1 - CONTOUR)
    image = np.clip(image, 0, 255) * alpha[..., None]
    image = cv2.resize(image, tuple(size), interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, tuple(size), interpolation=cv2.INTER_AREA)
    image /= np.maximum(alpha, 1e-3)[..., None]
    return np.dstack([image, 255 * alpha]).astype(np.uint8)

"""Small 3D models made of colored facets, turned into smooth cartoon images once for all.

x goes to the right, y goes up, z goes forward: the models are seen from behind and above.
"""

import math
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np
import pygame

SMOOTHING = 3
LIGHT = np.array([-0.42, 0.8, -0.43])
AMBIENT = 0.66


def rotation(pitch: float = 0.0, yaw: float = 0.0, roll: float = 0.0) -> np.ndarray:
    """Angles in degrees. Nose up, nose to the right, right wing down"""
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


class Model:
    def __init__(self):
        self.faces: List[Tuple[np.ndarray, Sequence[int], Optional[bool]]] = []
        self.layers: List[float] = []

    def face(self, points, color, closed: bool = False, layer: float = 0.0) -> None:
        """
        :param closed: Part of a solid, hidden when it is seen from the back
        :param layer: Drawn as if it was closer, for things lying on each other
        """
        self.faces.append((np.array(points, dtype=float), color, closed))
        self.layers.append(layer)

    def tube(self, sections, color, sides: int = 14) -> None:
        """Round shape along z.

        Args:
            sections: (z, y, width, height), from the back to the front
            color: RGB, or function of (index of the section, angle in degrees, 90 = top)
        """
        angles = [2 * math.pi * k / sides for k in range(sides + 1)]
        rings = [
            [(w / 2 * math.cos(a), y + h / 2 * math.sin(a), z) for a in angles]
            for z, y, w, h in sections
        ]
        for index, (back, front) in enumerate(zip(rings, rings[1:])):
            for k in range(sides):
                tint = color
                if callable(color):
                    tint = color(index, 360 * (k + 0.5) / sides)
                points = back[k], back[k + 1], front[k + 1], front[k]
                self.face(points, tint, True)
        tint = color(0, 0) if callable(color) else color
        self.face(rings[0][:-1][::-1], tint, True)

    def slab(self, outline, thickness: float, color, edge=None) -> None:
        """Flat shape, like a wing. outline: (x, y, z), turning clockwise seen from above"""
        top = np.array(outline, dtype=float) + (0, thickness / 2, 0)
        bottom = top - (0, thickness, 0)
        self.face(top, color, True)
        self.face(bottom[::-1], edge or color, True)
        count = len(top)
        for k in range(count):
            n = (k + 1) % count
            self.face((top[n], top[k], bottom[k], bottom[n]), edge or color, True)

    def rod(self, start, end, width: float, color) -> None:
        """Thin stick, always seen from the front"""
        self.faces.append((np.array([start, end, (width, 0, 0)], float), color, None))
        self.layers.append(0.0)

    def _find_normals(self) -> np.ndarray:
        """Newell's method: also works when some points are the same"""
        normals = []
        for points, _, _ in self.faces:
            after = np.roll(points, -1, axis=0)
            gaps, sums = points - after, points + after
            x = (gaps[:, 1] * sums[:, 2]).sum()
            y = (gaps[:, 2] * sums[:, 0]).sum()
            z = (gaps[:, 0] * sums[:, 1]).sum()
            normals.append((x, y, z))
        normals = np.array(normals)
        return normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-9)[:, None]

    def render(
        self,
        size: Tuple[int, int],
        scale: float,
        matrix: Optional[np.ndarray] = None,
        camera=(56.0, 90.0),
        outline: Optional[Sequence[int]] = None,
        border: float = 3.0,
        decorate: Optional[Callable] = None,
    ) -> pygame.Surface:
        """
        :param size: Of the image, the origin of the model is in the middle
        :param scale: Pixels per unit at the origin
        :param camera: Height above the model, and distance
        :param decorate: Called with (image, project) to add something on the top
        """
        matrix = np.eye(3) if matrix is None else matrix
        height, distance = camera
        eye = np.array([0.0, height, -distance])
        zoom = SMOOTHING * scale
        center = np.array(size) * SMOOTHING / 2

        def project(points):
            points = np.atleast_2d(points) @ matrix.T
            ratio = distance / (distance + points[:, 2])
            x = points[:, 0] * ratio
            y = (height - points[:, 1]) * ratio - height
            return center + np.stack([x, y], axis=1) * zoom

        image = pygame.Surface([side * SMOOTHING for side in size], pygame.SRCALPHA)
        count = [len(points) for points, _, _ in self.faces]
        ends = np.cumsum(count)
        corners = np.concatenate([points for points, _, _ in self.faces])
        # The width of a rod is stored like a point, and not displayed
        places = project(corners)
        middles = (
            np.array(
                [
                    points[:2].mean(0) if closed is None else points.mean(0)
                    for points, _, closed in self.faces
                ]
            )
            @ matrix.T
        )
        normals = self._find_normals() @ matrix.T
        facing = ((eye - middles) * normals).sum(axis=1)
        lights = (normals @ LIGHT) * np.sign(facing)
        lights = AMBIENT + (1.06 - AMBIENT) * np.maximum(lights, 0.0)
        depths = np.linalg.norm(middles - eye, axis=1) - np.array(self.layers)
        drawings = []
        for index, (points, color, closed) in enumerate(self.faces):
            place = places[ends[index] - count[index] : ends[index]]
            if closed is None:
                width = max(1, round(points[2, 0] * zoom))
                drawings.append((depths[index], place[:2], color, width))
            elif facing[index] > 0 or not closed:
                tint = [min(255, int(c * lights[index])) for c in color[:3]]
                drawings.append((depths[index], place, tint, 0))
        drawings.sort(key=lambda drawing: -drawing[0])
        if outline:
            wide = round(2 * border * SMOOTHING)
            for _, points, _, width in drawings:
                points = list(points)
                closing = points[:1] if not width else []
                for a, b in zip(points, points[1:] + closing):
                    pygame.draw.line(image, outline, a, b, wide + width)
                    pygame.draw.circle(image, outline, a, (wide + width) / 2)
                    pygame.draw.circle(image, outline, b, (wide + width) / 2)
        for _, points, tint, width in drawings:
            if width:
                pygame.draw.line(image, tint, *points, width)
            else:
                pygame.draw.polygon(image, tint, points)
        if decorate:
            decorate(image, project)
        return pygame.transform.smoothscale(image, size).convert_alpha()

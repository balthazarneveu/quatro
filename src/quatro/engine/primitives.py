"""3D shapes which know how to project and draw themselves on a pygame surface."""

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Union

import pygame

from quatro.engine.pinhole_camera import Camera

Color = Union[str, Sequence[float]]


@dataclass
class Polygon:
    points: List[pygame.Vector3]
    color: Color

    def draw(self, screen: pygame.Surface, camera: Camera) -> Optional[pygame.Rect]:
        """Draw the polygon, return its 2D bounding box (None if not drawable)."""
        points = []
        for point_3d in self.points:
            point = camera.project(point_3d) if point_3d.z >= 0 else None
            if point is None:
                return None
            points.append(point)
        pygame.draw.polygon(screen, self.color, points)
        xs = [point.x for point in points]
        ys = [point.y for point in points]
        left, top = min(xs), min(ys)
        return pygame.Rect(left, top, max(xs) - left, max(ys) - top)


@dataclass
class Ellipse:
    """Ellipse facing the camera (size_x, size_y) or lying on the ground (size_x, size_z)."""

    center: pygame.Vector3
    size_x: float
    size_y: float
    color: Color
    angle: float = 0.0  # degrees
    size_z: float = 0.0

    def draw(self, screen: pygame.Surface, camera: Camera) -> Optional[pygame.Rect]:
        """Draw the ellipse, return its 2D bounding box before rotation (None if not drawable)."""
        center = camera.project(self.center)
        side = camera.project(self.center + pygame.Vector3(self.size_x, 0.0, 0.0))
        top = camera.project(
            self.center + pygame.Vector3(0.0, self.size_y, self.size_z)
        )
        if center is None or side is None or top is None:
            return None
        width = abs(side.x - center.x)
        height = abs(top.y - center.y)
        rect = pygame.Rect(
            center.x - width / 2.0, center.y - height / 2.0, width, height
        )
        draw_rotated_ellipse(screen, self.color, rect, self.angle)
        return rect


Shape = Union[Polygon, Ellipse]


def draw_rotated_ellipse(
    screen: pygame.Surface, color: Color, rect: pygame.Rect, angle: float = 0.0
) -> None:
    """Draw a filled ellipse inscribed in rect, rotated by angle (degrees) around its center."""
    if angle == 0.0:
        pygame.draw.ellipse(screen, color, rect)
        return
    # pygame cannot draw rotated ellipses: go through a temporary transparent surface
    surface = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.ellipse(surface, color, (0, 0, *rect.size))
    surface = pygame.transform.rotate(surface, angle)
    screen.blit(surface, surface.get_rect(center=rect.center))


def draw_shapes(
    shapes: Iterable[Shape], screen: pygame.Surface, camera: Camera
) -> pygame.Rect:
    """Draw shapes in order, return the bounding box enclosing all of them."""
    boxes = [shape.draw(screen, camera) for shape in shapes]
    boxes = [box for box in boxes if box is not None]
    if not boxes:
        return pygame.Rect(0, 0, 0, 0)
    return boxes[0].unionall(boxes[1:])

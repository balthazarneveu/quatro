import math
from typing import List, Optional, Sequence, Union

import pygame

from quatro.engine.pinhole_camera import Camera
from quatro.engine.primitives import Polygon, Shape, draw_shapes


class WallElement:
    """Base class representing a 3D element (wall, floor...) drawn on a 2D surface.

    Simple planes implement `get_corners`, more complex objects override `get_shapes`.
    """

    def __init__(
        self,
        x: float = 0,
        y: float = 0,
        z: float = 10.0,
        z_size: float = 5.0,
        xy_size: Union[float, Sequence[float]] = 5.0,
        color: Sequence[float] = (139, 69, 19),
        intensity: float = 1.0,
        angle: float = 0.0,
        camera: Camera = None,
    ) -> None:
        """
        :param x: The x position of the element on the ground.
        :param y: The y position of the element on the ground.
        :param z: Distance along the Z-axis from the camera/screen.
        :param z_size: Thickness of the element along the Z-axis.
        :param xy_size: Size of the element in the X and Y directions.
        :param color: The R, G, B color values for the element.
        :param intensity: A multiplier that affects the base color.
        :param angle: Rotation angle of the element in degrees.
        :param camera: The camera used for 3D to 2D projection.
        """
        self.x = x
        self.y = y
        self.z = z
        self.color = [channel * intensity for channel in color]
        self.z_size = z_size
        self.xy_size = (
            xy_size if isinstance(xy_size, (list, tuple)) else [xy_size, xy_size]
        )
        self.back = self.z + self.z_size / 2
        self.front = self.z - self.z_size / 2
        self.angle = angle
        self.camera = camera
        self.visible = True
        self.enabled = True
        self.bounding_box: Optional[pygame.Rect] = None  # known once drawn

    def on_recycle(self) -> None:
        """Called when the element goes back to the end of the track."""

    def get_min_distance(self) -> float:
        return min(self.camera.get_min_distance(self.x, self.y))

    def out_of_screen(self) -> bool:
        return self.back <= self.get_min_distance()

    def get_corners(self) -> List[pygame.Vector3]:
        """Compute the 3D corners of the plane."""
        raise NotImplementedError

    def get_shapes(self) -> List[Shape]:
        """Shapes to draw, from back to front."""
        return [Polygon(self.get_corners(), self.color)]

    def draw(self, screen: pygame.Surface) -> None:
        """Clip the element to the visible depth range, then project and draw it."""
        min_distance = self.get_min_distance()
        self.back = max(self.z + self.z_size / 2, min_distance)
        self.front = max(self.z - self.z_size / 2, min_distance)
        if self.visible:
            self.bounding_box = draw_shapes(self.get_shapes(), screen, self.camera)


class Floor(WallElement):
    """Horizontal plane"""

    def get_corners(self) -> List[pygame.Vector3]:
        left = self.x - self.xy_size[0] / 2
        right = self.x + self.xy_size[0] / 2
        return [
            pygame.Vector3(left, self.y, self.back),
            pygame.Vector3(right, self.y, self.back),
            pygame.Vector3(right, self.y, self.front),
            pygame.Vector3(left, self.y, self.front),
        ]


class Wall(WallElement):
    """Side plane, parallel to the z axis"""

    def get_corners(self) -> List[pygame.Vector3]:
        angle = math.radians(self.angle)
        up = self.y + math.cos(angle) * self.xy_size[1]
        x_up = self.x + math.sin(angle) * self.xy_size[0]
        return [
            pygame.Vector3(self.x, self.y, self.back),
            pygame.Vector3(x_up, up, self.back),
            pygame.Vector3(x_up, up, self.front),
            pygame.Vector3(self.x, self.y, self.front),
        ]


class FacingWall(WallElement):
    """Vertical plane facing the camera"""

    def get_corners(self) -> List[pygame.Vector3]:
        left = self.x - self.xy_size[0] / 2
        right = self.x + self.xy_size[0] / 2
        up = self.y + self.xy_size[1]
        return [
            pygame.Vector3(left, up, self.back),
            pygame.Vector3(right, up, self.back),
            pygame.Vector3(right, self.y, self.back),
            pygame.Vector3(left, self.y, self.back),
        ]

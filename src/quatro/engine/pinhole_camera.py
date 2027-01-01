import math
from typing import Optional, Tuple

import pygame


class Camera:
    """Pinhole camera looking towards +z, rotated by yaw (y axis) then pitch (x axis), in degrees."""

    def __init__(
        self,
        x: float = 0,
        y: float = 0,
        z: float = 0,
        focal_length: float = 1.0,
        w: float = 1280,
        h: float = 720,
        pitch: float = 0.0,
        yaw: float = 0.0,
    ):
        self.camera_position = pygame.Vector3(x, y, z)
        self.focal_length = focal_length
        self.screen_center = pygame.Vector2(w / 2, h / 2)
        self.w = w
        self.h = h
        self.pitch = pitch
        self.yaw = yaw

    # The trigonometry is only evaluated when an angle changes: `project` is called
    # more than a thousand times per frame.
    @property
    def pitch(self) -> float:
        return self._pitch

    @pitch.setter
    def pitch(self, degrees: float) -> None:
        self._pitch = degrees
        self._cos_pitch = math.cos(math.radians(degrees))
        self._sin_pitch = math.sin(math.radians(degrees))

    @property
    def yaw(self) -> float:
        return self._yaw

    @yaw.setter
    def yaw(self, degrees: float) -> None:
        self._yaw = degrees
        self._cos_yaw = math.cos(math.radians(degrees))
        self._sin_yaw = math.sin(math.radians(degrees))

    def project_with_scale(
        self, point: pygame.Vector3
    ) -> Optional[Tuple[float, float, float]]:
        """Screen coordinates of a 3D point, and number of pixels per unit at this depth.

        None if the point is behind the camera.
        """
        # Plain floats on purpose: numpy is an order of magnitude slower on single points.
        x, y, z = point - self.camera_position
        x, z = (
            self._cos_yaw * x + self._sin_yaw * z,
            self._cos_yaw * z - self._sin_yaw * x,
        )
        y, z = (
            self._cos_pitch * y - self._sin_pitch * z,
            self._sin_pitch * y + self._cos_pitch * z,
        )
        if z <= 0:
            return None
        center = self.screen_center
        return (
            self.focal_length * (x / z) + center.x,
            self.focal_length * (-y / z) + center.y,
            self.focal_length / z,
        )

    def project(self, point: pygame.Vector3) -> Optional[pygame.Vector2]:
        """Project a 3D point to screen coordinates. None if the point is behind the camera."""
        projection = self.project_with_scale(point)
        return None if projection is None else pygame.Vector2(projection[:2])

    def get_min_distance(self, x: float, y: float) -> Tuple[float, float]:
        """Distances along z at which a point at (x, y) leaves the screen sideways / vertically."""
        return (
            abs((x - self.camera_position.x) * self.focal_length / (self.w / 2)),
            abs((y - self.camera_position.y) * self.focal_length / (self.h / 2)),
        )

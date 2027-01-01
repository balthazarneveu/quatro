import math
import random
from collections import deque
from typing import Sequence, Type

import pygame

from quatro.engine.planes import WallElement

MOVING_TRACK_SPEED = 1.0


class MovingStuff:
    """Elements moving towards the camera, recycled to the back once out of the screen.

    `elements` is sorted by depth: the first element is the farthest from the camera.
    """

    def __init__(self, speed: float = MOVING_TRACK_SPEED):
        self.standard_speed = speed
        self.speed = speed
        self.visible = True
        self.elements = deque()

    def toggle_pause(self, pause: bool = False) -> None:
        self.speed = 0.0 if pause else self.standard_speed

    def toggle_visibility(self, visible: bool = False) -> None:
        """Show/hide the whole track, regardless of the state of each element."""
        self.visible = visible

    def move(self, dt: float = 0.1) -> None:
        for element in self.elements:
            element.z -= self.speed * dt
        if self.elements[-1].out_of_screen():
            element = self.elements.pop()
            self._recycle(element)
            self.elements.appendleft(element)

    def _recycle(self, element: WallElement) -> None:
        """Reposition an element (already removed from self.elements) at the back."""
        raise NotImplementedError

    def draw(
        self,
        screen: pygame.Surface,
        z_min: float = -math.inf,
        z_max: float = math.inf,
    ) -> None:
        """Draw elements from back to front, only the ones in the [z_min, z_max[ range."""
        if not self.visible:
            return
        for element in self.elements:
            if z_min <= element.z < z_max:
                element.draw(screen)


class MovingTrack(MovingStuff):
    """Contiguous elements making a continuous surface (road, walls)."""

    def __init__(
        self,
        element_type: Type[WallElement],
        num_elements: int = 10,
        x_source: float = 0.0,
        z_source: float = 10.0,
        speed: float = MOVING_TRACK_SPEED,
        **kwargs,
    ):
        super().__init__(speed=speed)
        self.x_source = x_source
        # Add small overlap to prevent gaps
        self.element_size = z_source / num_elements * 1.005
        self.elements.extend(
            element_type(
                z=z_source - i * self.element_size,
                intensity=random.uniform(0.5, 1.0),
                x=x_source,
                z_size=self.element_size,
                **kwargs,
            )
            for i in range(num_elements)
        )

    def _recycle(self, element: WallElement) -> None:
        element.z = self.elements[0].z + self.element_size
        element.x = self.x_source


class MovingElement(MovingStuff):
    """Isolated elements (rewards, obstacles) spawned at random lateral positions."""

    def __init__(
        self,
        element_type: Type[WallElement],
        z_source: float = 10.0,
        x_range: Sequence[float] = (-1, 1),
        num_elements: int = 10,
        speed: float = MOVING_TRACK_SPEED,
        **kwargs,
    ):
        super().__init__(speed=speed)
        self.z_source = z_source
        self.x_range = x_range
        self.elements.extend(
            element_type(
                x=random.uniform(*x_range),
                z=z_source - (i / num_elements) * z_source,
                **kwargs,
            )
            for i in range(num_elements)
        )

    def _recycle(self, element: WallElement) -> None:
        element.z = self.elements[0].z + self.z_source / len(self.elements)
        element.x = random.uniform(*self.x_range)
        element.visible = True
        element.enabled = True

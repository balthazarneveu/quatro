"""Settings, game elements and controls shared by the "runner" games."""

from typing import List, Optional

import pygame

from quatro.control.control import ControlledPlayer
from quatro.engine.pinhole_camera import Camera
from quatro.engine.planes import FacingWall, Floor
from quatro.engine.primitives import Ellipse, Shape
from quatro.engine.scene import SCORE, WIN  # noqa: F401
from quatro.engine.smoothing import SmoothFollower

MAX_SCORE_WIN = "max_score_win"
DIFFICULTY = "difficulty"
EASY = 0
MEDIUM = 1
HARD = 2
DEFAULT_GAME_CONFIG = {MAX_SCORE_WIN: 10, DIFFICULTY: EASY}

WORLD_SCALE = 10.0
SPEED = 2.0 * WORLD_SCALE
RESTART_HEIGHT = 40.0  # Height the player falls from
PLAYER_Z = 50.0
MAX_YAW = 30

RED, GREEN, BLUE, YELLOW = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)


def create_camera(screen: pygame.Surface) -> Camera:
    return Camera(
        y=4.0 * WORLD_SCALE,
        focal_length=100.0 * WORLD_SCALE,
        w=screen.get_width(),
        h=screen.get_height(),
        pitch=-18.0,
    )


class Collectible(FacingWall):
    """Standing element which disappears when touched, and changes the score."""

    def __init__(self, *args, score_multiplier: float = 1, **kwargs):
        super().__init__(*args, **kwargs)
        self.score_multiplier = score_multiplier

    def get_hitbox(self, player_box: pygame.Rect) -> pygame.Rect:
        """Part of the player which can touch the element. Defaults to the feet."""
        hitbox = player_box.copy()
        hitbox.y += player_box.height * 0.5
        hitbox.height *= 0.3
        hitbox.x += player_box.width * 0.25
        hitbox.width *= 0.5
        return hitbox

    def collide(
        self,
        player_box: Optional[pygame.Rect],
        debug_screen: Optional[pygame.Surface] = None,
    ) -> bool:
        """Check collision with the player. Hitboxes are drawn if debug_screen is provided."""
        if self.bounding_box is None or player_box is None:
            return False
        hitbox = self.get_hitbox(player_box)
        if debug_screen:
            if self.visible:
                pygame.draw.rect(debug_screen, RED, self.bounding_box, 2)
            pygame.draw.rect(debug_screen, GREEN, hitbox, 2)
        if not self.visible or not self.bounding_box.colliderect(hitbox):
            return False
        self.visible = False
        return True


class Hole(Floor):
    """Hole in the ground: remains visible once the player fell in it."""

    def __init__(self, *args, score_multiplier: float = -1, **kwargs):
        super().__init__(*args, **kwargs)
        self.score_multiplier = score_multiplier

    def get_shapes(self) -> List[Shape]:
        return [
            Ellipse(
                center=pygame.Vector3(self.x, self.y, (self.back + self.front) / 2),
                size_x=self.xy_size[0],
                size_y=0,
                size_z=self.xy_size[1],
                color=(30, 30, 30),
            )
        ]

    def collide(
        self,
        player_box: Optional[pygame.Rect],
        debug_screen: Optional[pygame.Surface] = None,
    ) -> bool:
        if self.bounding_box is None or player_box is None:
            return False
        # Thin area right under the player
        hitbox = player_box.copy()
        hitbox.y += player_box.height
        hitbox.height *= 0.1
        # Shrink the hole, so that the player has to be well inside to fall
        box = self.bounding_box.inflate(
            -self.bounding_box.width * 0.5, -self.bounding_box.height * 0.5
        )
        if debug_screen:
            if self.visible:
                pygame.draw.rect(debug_screen, RED if self.enabled else BLUE, box, 2)
            pygame.draw.rect(debug_screen, YELLOW, hitbox, 2)
        if not self.enabled or not box.colliderect(hitbox):
            return False
        self.enabled = False
        return True


def update_lateral_position(
    player: ControlledPlayer,
    body_control,
    track_width: float,
    side_limit: float,
    follower: Optional[SmoothFollower] = None,
    dt: float = 0,
) -> None:
    """Follow the body position if there's a camera, stay between -/+ side_limit.

    The camera is slower than the game: use a follower to move smoothly between its updates.
    """
    if body_control is not None:
        body_control.process_webcam()
        position = body_control.current_position
        if position is not None:
            target = (position - 0.5) * 1.3 * track_width
            target = min(max(target, -side_limit), side_limit)
            if follower is not None:
                target = follower.update(player.x, target, dt)
            player.x = target
    player.x = min(max(player.x, -side_limit), side_limit)


def handle_keyboard(keys, player: ControlledPlayer, camera: Camera, dt: float) -> None:
    """Arrows move the player. Keypad and page up/down move the camera."""
    player.x += (
        5.0 * SPEED / WORLD_SCALE * dt * (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT])
    )
    camera.camera_position.y += (
        WORLD_SCALE * dt * (keys[pygame.K_KP8] - keys[pygame.K_KP2])
    )
    if keys[pygame.K_PAGEDOWN]:
        camera.pitch += 20.0 * dt
    if keys[pygame.K_PAGEUP]:
        camera.pitch -= 20.0 * dt
    if keys[pygame.K_KP4] and camera.yaw < MAX_YAW:
        camera.yaw += 20.0 * dt
    if keys[pygame.K_KP6] and camera.yaw > -MAX_YAW:
        camera.yaw -= 20.0 * dt

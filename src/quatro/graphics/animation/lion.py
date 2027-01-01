from collections import deque

import pygame

from quatro.control.control import ControlledPlayer
from quatro.engine.pinhole_camera import Camera
from quatro.graphics.assets.image_assets import PATH, SPRITES

ACTIONS = ("idle", "drinking", "dizzy", "happy")  # Order in the 2x2 sprite sheet
DIRECTION_HISTORY = 10  # Number of frames considered to find out the direction
MIN_MOVE = 0.03  # Smaller moves are ignored: the camera is never perfectly still
DIRECTION_THRESHOLD = 0.6  # Ratio of frames in the same direction needed to turn


class Lion(ControlledPlayer):
    """A class representing a Lion using sprite animations"""

    def __init__(
        self,
        x: float,
        y: float,
        z: float = 0.0,
        velocity: float = 0,
        size: float = 1.0,
        camera: Camera = None,
    ) -> None:
        super().__init__(x, y, velocity=velocity)
        self.z = z
        self.size = size
        self.camera = camera
        self.enabled = True  # Visible
        self.can_collide = True
        self.is_hit = False
        self.hit_timer = 0.0  # Time spent falling after a hit
        self.bounding_box = None

        sheet = pygame.image.load(SPRITES["lion"][PATH]).convert_alpha()
        frame_w, frame_h = sheet.get_width() // 2, sheet.get_height() // 2
        self.frame_size = (frame_w, frame_h)
        # Frames are kept in both directions so there's no need to flip while playing
        self.frames = {}
        for index, action in enumerate(ACTIONS):
            row, col = divmod(index, 2)
            frame = sheet.subsurface((col * frame_w, row * frame_h, frame_w, frame_h))
            self.frames[action, False] = frame
            self.frames[action, True] = pygame.transform.flip(frame, True, False)
        self._scaled_key = None
        self._scaled_frame = None

        self.current_action = "idle"
        self.facing_right = False
        self._last_x = x
        self._directions = deque(maxlen=DIRECTION_HISTORY)

    def set_action(self, action: str) -> None:
        """Set the current action (idle, drinking, dizzy, happy)."""
        assert action in ACTIONS, f"Unknown action {action}"
        self.current_action = action

    def determine_direction(self) -> None:
        """Turn only if there's a strong trend in the recent movements."""
        dx = self.x - self._last_x
        self._last_x = self.x
        self._directions.append((dx > MIN_MOVE) - (dx < -MIN_MOVE))
        needed = DIRECTION_THRESHOLD * len(self._directions)
        if self._directions.count(1) > needed:
            self.facing_right = True
        elif self._directions.count(-1) > needed:
            self.facing_right = False

    def _get_scaled_frame(self, scale: float) -> pygame.Surface:
        """Current frame at the requested scale. Only rescaled when something changed."""
        size = (int(self.frame_size[0] * scale), int(self.frame_size[1] * scale))
        key = (self.current_action, self.facing_right, size)
        if key != self._scaled_key:
            frame = self.frames[self.current_action, self.facing_right]
            self._scaled_frame = pygame.transform.scale(frame, size)
            self._scaled_key = key
        return self._scaled_frame

    def draw(self, screen: pygame.Surface, dt: float = 0) -> None:
        """Draw the lion on screen and update bounding box"""
        if not self.camera or not self.enabled:
            return
        self.determine_direction()

        center_3d = pygame.Vector3(self.x, self.y, self.z)
        center = self.camera.project(center_3d)
        side = self.camera.project(center_3d + pygame.Vector3(1, 0, 0))
        if center is None or side is None:
            return
        pixels_per_unit = center.distance_to(side)
        # The lion is size² units high
        scale = pixels_per_unit * self.size**2 / self.frame_size[1]
        frame = self._get_scaled_frame(scale)
        rect = frame.get_rect(center=center)
        screen.blit(frame, rect)

        # Bounding box used for collisions: half the width of the sprite, centered
        self.bounding_box = rect.copy()
        self.bounding_box.width = rect.width // 2
        self.bounding_box.left += (rect.width - self.bounding_box.width) // 2


if __name__ == "__main__":
    from quatro.system.quit import handle_quit

    pygame.init()
    screen = pygame.display.set_mode((800, 800))
    clock = pygame.time.Clock()
    camera = Camera(focal_length=1000.0, w=screen.get_width(), h=screen.get_height())
    lion = Lion(0.0, 0.0, z=50.0, size=4.0, camera=camera)
    dt = 0
    while handle_quit(keys := pygame.key.get_pressed(), {}):
        for index, action in enumerate(ACTIONS):
            if keys[pygame.K_1 + index]:
                lion.set_action(action)
        lion.x += 10 * dt * (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT])
        screen.fill((180, 220, 255))  # sky color
        lion.draw(screen, dt)
        pygame.display.flip()
        dt = clock.tick(60) / 1000
    pygame.quit()

import math
from functools import lru_cache
from typing import Optional

import pygame

from quatro.control.control import ControlledPlayer
from quatro.engine.pinhole_camera import Camera
from quatro.engine.primitives import draw_rotated_ellipse
from quatro.graphics.depth_sprite import DepthSprite, create_soft_shadow

NUM_FRAMES = 12  # Images for a single hop
HOP_HEIGHT = 0.35  # Relative to the size of the bunny
JUMP_FRAME = NUM_FRAMES // 2  # In the middle of a hop: in the air
LEAN_STEP = 1  # degrees
MAX_LEAN = 12  # degrees
TUMBLE_DURATION = 0.7  # seconds
TUMBLE_HEIGHT = 1.3  # Relative to the size of the bunny
INVINCIBLE_DURATION = 2.0  # Including the tumble

# Canvas used to draw the bunny, its feet are on the bottom
CANVAS_W, CANVAS_H = 360, 480
SMOOTHING = 2  # Drawn bigger, then reduced
CANVAS_UNITS = 2.6  # Width of the canvas relative to the size of the bunny

OUTLINE = (58, 56, 92)
SHADE = (176, 180, 214)
FUR = (226, 226, 242)
LIGHT = (252, 250, 255)
PINK = (244, 176, 190)
SCARF = (222, 62, 72)
SCARF_SHADE = (164, 36, 58)


@lru_cache(maxsize=None)
def create_bunny_frame(frame: int) -> pygame.Surface:
    """Bunny seen from behind. Frame 0 is on the ground, JUMP_FRAME is in the air."""
    hop = math.sin(math.pi * frame / NUM_FRAMES)
    image = pygame.Surface(
        (CANVAS_W * SMOOTHING, CANVAS_H * SMOOTHING), pygame.SRCALPHA
    )

    def ellipse(x, y, width, height, color, angle=0.0, border=5):
        """x is relative to the center, y to the bottom of the canvas"""
        center = ((CANVAS_W / 2 + x) * SMOOTHING, (CANVAS_H - y) * SMOOTHING)
        for tint, grow in ((OUTLINE, border), (color, 0)):
            if tint is OUTLINE and not border:
                continue
            rect = pygame.Rect(
                0, 0, (width + 2 * grow) * SMOOTHING, (height + 2 * grow) * SMOOTHING
            )
            rect.center = center
            draw_rotated_ellipse(image, tint, rect, angle)

    # Squashed when touching the ground, stretched in the air
    stretch = 0.93 + 0.1 * hop
    body_y = 118 * stretch
    head_y = 232 * stretch
    ears_y = head_y + 105 + 6 * hop

    # Ears are folded by the speed when going up, and open when landing
    for side in (-1, 1):
        angle = -side * (8 + 16 * (1 - hop))
        x = side * (30 + 12 * (1 - hop))
        ellipse(x, ears_y, 44, 150, FUR, angle)
        ellipse(x + side * 3, ears_y - 4, 20, 110, PINK, angle, border=0)
    # Feet: pink soles are visible in the air
    for side in (-1, 1):
        foot_y = 20 + 10 * hop
        ellipse(side * 46, foot_y, 62, 36 + 26 * hop, SHADE, side * 8)
        if hop > 0.4:
            ellipse(side * 46, foot_y - 3, 30, 30 * hop, PINK, border=0)
    # Arms balance the movement
    for side in (-1, 1):
        ellipse(side * (76 + 8 * hop), body_y + 32, 34, 82, FUR, side * (22 + 40 * hop))
    # Body, lit by the moon from above
    ellipse(0, body_y, 148, 176 * stretch, SHADE)
    ellipse(0, body_y + 10, 132, 152 * stretch, FUR, border=0)
    ellipse(-8, body_y + 34, 92, 84, LIGHT, border=0)
    # Head with its cheeks
    for side in (-1, 1):
        ellipse(side * 44, head_y - 22, 46, 40, FUR)
    ellipse(0, head_y, 132, 116, SHADE)
    ellipse(0, head_y + 5, 122, 104, FUR, border=0)
    ellipse(-10, head_y + 20, 78, 56, LIGHT, border=0)
    # Scarf floating behind
    ellipse(0, head_y - 58, 112, 28, SCARF)
    ellipse(0, head_y - 64, 96, 10, SCARF_SHADE, border=0)
    flap = 18 * math.sin(2 * math.pi * frame / NUM_FRAMES)
    ellipse(30, head_y - 92 + 8 * hop, 28, 70, SCARF, 18 + flap)
    ellipse(12, head_y - 88 + 10 * hop, 26, 60, SCARF_SHADE, -4 + flap)
    # Fluffy tail
    tail_y = 66 + 8 * hop
    for x, y in ((-18, -6), (18, -6), (-12, 12), (12, 12)):
        ellipse(x, tail_y + y, 36, 36, FUR)
    ellipse(0, tail_y, 56, 52, LIGHT, border=0)
    return pygame.transform.smoothscale(image, (CANVAS_W, CANVAS_H))


class Bunny(ControlledPlayer):
    """Hopping bunny seen from behind. Its feet are on the ground when y = 2 * size."""

    def __init__(
        self,
        x: float,
        y: float,
        z: float = 0.0,
        velocity: float = 0,
        size: float = 1.0,
        animation_speed: float = 10.0,
        camera: Camera = None,
    ) -> None:
        super().__init__(x, y, velocity=velocity, animation_speed=animation_speed)
        self.z = z
        self.size = size
        self.camera = camera
        self.enabled = True  # Can collide
        self.in_the_air = False  # Falling from the sky: no hops
        self.bounding_box: Optional[pygame.Rect] = None
        self.phase = 0.0
        self.lean = 0.0
        self.hit_time: Optional[float] = None  # Time since the last hit
        self._last_x = x
        self._sprites = {}
        self._shadow = DepthSprite(create_soft_shadow(), size * 1.3, foggy=False)
        # Prepare all the images, a bit bigger than what's needed on the ground
        projection = camera.project_with_scale(pygame.Vector3(x, 0, z))
        scale = projection[2] if projection is not None else 10.0
        width = size * CANVAS_UNITS
        self._images = []
        for frame in range(NUM_FRAMES):
            image = create_bunny_frame(frame)
            ratio = min(1.0, 1.15 * scale * width / image.get_width())
            new_size = [round(side * ratio) for side in image.get_size()]
            self._images.append(pygame.transform.smoothscale(image, new_size))
            for lean in range(-MAX_LEAN, MAX_LEAN + 1, LEAN_STEP):
                self._sprites[frame, lean] = self._create_sprite(frame, lean)

    @property
    def feet_y(self) -> float:
        return self.y - 2 * self.size

    @property
    def hop(self) -> float:
        """Height of the hop, from 0 to 1"""
        return 0.0 if self.in_the_air else abs(math.sin(self.phase))

    def _create_sprite(self, frame: int, lean: float) -> DepthSprite:
        """Bunny rotated around its feet"""
        image = self._images[frame]
        width, height = image.get_size()
        unit = self.size * CANVAS_UNITS / width
        image = pygame.transform.rotozoom(image, -lean, 1.0)
        feet = pygame.Vector2(0, height / 2).rotate(lean)  # From the center
        anchor = (
            0.5 + feet.x / image.get_width(),
            0.5 + feet.y / image.get_height(),
        )
        return DepthSprite(image, image.get_width() * unit, anchor=anchor, cache_size=4)

    def tumble(self) -> None:
        """Somersault after hitting an obstacle"""
        self.hit_time = 0.0

    @property
    def invincible(self) -> bool:
        return self.hit_time is not None

    def animate(self, dt: float) -> None:
        self.phase += dt * self.animation_speed
        if self.hit_time is not None:
            self.hit_time += dt
            if self.hit_time > INVINCIBLE_DURATION:
                self.hit_time = None
        if dt > 0:
            # Lean in the direction of the movement
            lateral_speed = (self.x - self._last_x) / dt
            target = min(max(lateral_speed * 1.2, -MAX_LEAN), MAX_LEAN)
            self.lean += (target - self.lean) * min(1.0, 8 * dt)
        self._last_x = self.x

    def draw_shadow(self, screen: pygame.Surface) -> None:
        ground = pygame.Vector3(self.x, 0.0, self.z)
        self._shadow.draw(screen, self.camera, ground, centered=True)

    def draw(self, screen: pygame.Surface, dt: float = 0) -> None:
        self.animate(dt)
        feet = pygame.Vector3(self.x, self.feet_y, self.z)
        hop = pygame.Vector3(0, self.hop * HOP_HEIGHT * self.size, 0)
        self._update_bounding_box(feet)
        if self.hit_time is not None:
            if self.hit_time < TUMBLE_DURATION:
                self._draw_tumble(screen, feet)
                return
            if self.hit_time % 0.2 < 0.07:  # Blinks while it is invincible
                return
        frame = JUMP_FRAME
        if not self.in_the_air:
            frame = int(self.phase / math.pi * NUM_FRAMES) % NUM_FRAMES
        lean = LEAN_STEP * round(self.lean / LEAN_STEP)
        self._sprites[frame, lean].draw(screen, self.camera, feet + hop)

    def _draw_tumble(self, screen: pygame.Surface, feet: pygame.Vector3) -> None:
        progress = self.hit_time / TUMBLE_DURATION
        height = 1.5 + 4 * TUMBLE_HEIGHT * progress * (1 - progress)
        center = feet + pygame.Vector3(0, height * self.size, 0)
        projection = self.camera.project_with_scale(center)
        if projection is None:
            return
        x, y, scale = projection
        image = self._images[JUMP_FRAME]
        zoom = scale * self.size * CANVAS_UNITS / image.get_width()
        image = pygame.transform.rotozoom(image, -360 * progress, zoom)
        screen.blit(image, image.get_rect(center=(x, y)))

    def _update_bounding_box(self, feet: pygame.Vector3) -> None:
        """Used for collisions: does not depend on the animation"""
        bottom = self.camera.project(feet)
        top = self.camera.project(feet + pygame.Vector3(0, 3.25 * self.size, 0))
        side = self.camera.project(feet + pygame.Vector3(0.43 * self.size, 0, 0))
        if bottom is None or top is None or side is None:
            return
        half_width = side.x - bottom.x
        self.bounding_box = pygame.Rect(
            bottom.x - half_width, top.y, 2 * half_width, bottom.y - top.y
        )


if __name__ == "__main__":
    from quatro.system.quit import handle_quit

    pygame.init()
    screen = pygame.display.set_mode((800, 800))
    clock = pygame.time.Clock()
    camera = Camera(
        y=8, focal_length=1000.0, w=screen.get_width(), h=screen.get_height()
    )
    bunny = Bunny(0.0, 10.0, z=40.0, size=5.0, camera=camera)
    dt = 0
    while handle_quit(pygame.key.get_pressed(), {}):
        screen.fill((60, 80, 100))
        bunny.draw_shadow(screen)
        bunny.draw(screen, dt=dt)
        pygame.display.flip()
        dt = clock.tick(60) / 1000

import math

import pygame

from quatro.graphics.assets.image_assets import PATH, SPRITES

ZOOM_DURATION = 0.15  # Initial zoom
STICK_DURATION = 1.0  # Stay in place
SLIDE_DURATION = 1.5  # Slide down
SLIDE_START = ZOOM_DURATION + STICK_DURATION
TOTAL_DURATION = SLIDE_START + SLIDE_DURATION

SCREEN_RATIO = 0.8  # Part of the screen filled by the sprite
NUM_STARS = 6
STAR_SPIN_SPEED = 0.8  # Rotations per second
# 5 branches star: 10 points alternating between the outer and inner radius
STAR_POINTS = [
    (
        math.cos(j * math.pi / 5 + math.pi / 2) * (1.0 if j % 2 == 0 else 0.4),
        math.sin(j * math.pi / 5 + math.pi / 2) * (1.0 if j % 2 == 0 else 0.4),
    )
    for j in range(10)
]


class SmashEffect:
    """Lion smashed on the screen: zooms in, sticks with spinning stars, then slides down."""

    def __init__(self, screen_width: int, screen_height: int):
        self.screen_height = screen_height
        self.active = False
        self.timer = 0.0

        sprite = pygame.image.load(SPRITES["lion_smash"][PATH]).convert_alpha()
        aspect_ratio = sprite.get_width() / sprite.get_height()
        self.width = int(screen_width * SCREEN_RATIO)
        self.height = int(screen_height * SCREEN_RATIO)
        if self.width / self.height > aspect_ratio:
            self.width = int(self.height * aspect_ratio)
        else:
            self.height = int(self.width / aspect_ratio)
        self.sprite = pygame.transform.scale(sprite, (self.width, self.height))

        self.center_x = screen_width // 2
        self.center_y = screen_height // 2
        self.initial_y = (screen_height - self.height) // 2

    def start(self) -> None:
        self.active = True
        self.timer = 0.0

    def is_finished(self) -> bool:
        return not self.active

    def update(self, dt: float) -> None:
        if not self.active:
            return
        self.timer += dt
        if self.timer >= TOTAL_DURATION:
            self.active = False

    def draw(self, screen: pygame.Surface) -> None:
        if not self.active:
            return
        if self.timer < ZOOM_DURATION:
            self._draw_zoom(screen)
        elif self.timer <= SLIDE_START:
            self.sprite.set_alpha(255)
            screen.blit(self.sprite, (self.center_x - self.width // 2, self.initial_y))
            self._draw_stars(screen)
        else:
            self._draw_slide(screen)

    def _draw_zoom(self, screen: pygame.Surface) -> None:
        progress = self.timer / ZOOM_DURATION
        scale = 0.1 + 0.9 * progress * (2 - progress)  # From 10% to 100%, ease-out
        width, height = int(self.width * scale), int(self.height * scale)
        self.sprite.set_alpha(255)
        sprite = pygame.transform.scale(self.sprite, (width, height))
        screen.blit(sprite, (self.center_x - width // 2, self.center_y - height // 2))

    def _draw_slide(self, screen: pygame.Surface) -> None:
        progress = (self.timer - SLIDE_START) / SLIDE_DURATION
        y = self.initial_y + (self.screen_height - self.initial_y) * progress**2
        self.sprite.set_alpha(int(255 * (1 - progress * 0.7)))  # Fade out
        screen.blit(self.sprite, (self.center_x - self.width // 2, int(y)))

    def _draw_stars(self, screen: pygame.Surface) -> None:
        """Draw stars spinning on an ellipse above the sprite."""
        size = min(self.width, self.height)
        radius_x = size * 0.25
        radius_y = radius_x * 0.4  # Flattened for perspective
        orbit_y = self.initial_y + self.height // 2 - self.height * 0.4
        for i in range(NUM_STARS):
            angle = 2 * math.pi * (i / NUM_STARS + self.timer * STAR_SPIN_SPEED)
            depth = math.sin(angle)  # -1 behind, +1 in front
            x = self.center_x + math.cos(angle) * radius_x
            y = orbit_y + depth * radius_y
            star_size = size * 0.05 * (0.7 + 0.3 * depth)
            brightness = int(200 + 55 * depth)
            pygame.draw.polygon(
                screen,
                (brightness, brightness, 0),
                [(x + dx * star_size, y + dy * star_size) for dx, dy in STAR_POINTS],
            )

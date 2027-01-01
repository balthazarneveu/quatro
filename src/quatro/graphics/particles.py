import math
import random
from typing import List, Sequence

import pygame

GRAVITY = 900.0  # pixels / s²


class Particles:
    """Short bursts of dots on the screen: dust, sparkles, confetti."""

    def __init__(self):
        self.particles: List[list] = []

    def burst(
        self,
        position: Sequence[float],
        colors: Sequence[Sequence[int]],
        count: int = 20,
        speed: float = 300.0,
        size: float = 7.0,
        duration: float = 0.7,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            velocity = speed * random.uniform(0.3, 1.0)
            life = duration * random.uniform(0.5, 1.0)
            self.particles.append(
                [
                    position[0],
                    position[1],
                    math.cos(angle) * velocity,
                    math.sin(angle) * velocity - speed * 0.5,
                    life,
                    life,
                    size * random.uniform(0.6, 1.3),
                    random.choice(colors),
                ]
            )

    def update(self, dt: float) -> None:
        for particle in self.particles:
            particle[0] += particle[2] * dt
            particle[1] += particle[3] * dt
            particle[3] += GRAVITY * dt
            particle[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]

    def draw(self, screen: pygame.Surface) -> None:
        for x, y, _, _, life, duration, size, color in self.particles:
            pygame.draw.circle(screen, color, (x, y), size * life / duration)

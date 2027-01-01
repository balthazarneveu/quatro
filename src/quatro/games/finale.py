"""End of the adventure: all the worlds dance around the star, and the arms launch fireworks."""

import math
import random
from typing import List, Sequence

import pygame

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion
from quatro.graphics.canvas import vertical_gradient
from quatro.graphics.pictograms import ARMS_UP, draw_pictogram
from quatro.graphics.tunnel import STAR_COLORS, create_star, rainbow
from quatro.sound.sound import play_sound

DURATION = 28.0
ROCKET_DURATION = 0.75
RHYTHM = 1.3  # seconds between two fireworks when nobody moves
MAX_SPARKS = 420
GRAVITY = 190.0


class Firework:
    def __init__(self, start: Sequence[float], end: Sequence[float], hue: float):
        self.start, self.end = pygame.Vector2(start), pygame.Vector2(end)
        self.hue = hue
        self.age = 0.0

    @property
    def position(self) -> pygame.Vector2:
        ratio = min(self.age / ROCKET_DURATION, 1.0)
        return self.start + (self.end - self.start) * math.sin(ratio * math.pi / 2)


class Finale:
    def __init__(self, screen: pygame.Surface, pictures: List[pygame.Surface]):
        self.screen = screen
        self.pictures = pictures
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.time = 0.0
        self.delay = 0.5  # Before the next automatic firework
        self.fireworks: List[Firework] = []
        self.sparks: List[list] = []  # position, speed, life, color
        self.raised = [False, False]
        self.background = self._create_background()

    def _create_background(self) -> pygame.Surface:
        colors = [(18, 14, 62), (44, 28, 104), (98, 52, 140), (196, 98, 150)]
        image = vertical_gradient(self.width, self.height, colors)
        for _ in range(150):
            position = random.randrange(self.width), random.randrange(self.height)
            radius = random.uniform(1, 3.2) * self.zoom
            pygame.draw.circle(image, random.choice(STAR_COLORS), position, radius)
        zoom = self.zoom
        for shift, color in ((0, (52, 34, 96)), (60, (34, 22, 70))):  # Hills
            points = [(0, self.height), (self.width, self.height)]
            for x in range(self.width, -9, -8):
                wave = math.sin(x / (118 * zoom) + shift) * 34 * zoom
                points.append((x, self.height + (shift - 150) * zoom + wave))
            pygame.draw.polygon(image, color, points)
        return image

    @property
    def finished(self) -> bool:
        return self.time > DURATION

    def launch(self, x: float) -> None:
        """x: from -1 (left) to 1"""
        place = (0.5 + 0.4 * x) * self.width
        end = place, random.uniform(0.1, 0.34) * self.height
        start = (0.5 + 0.2 * x) * self.width, self.height
        self.fireworks.append(Firework(start, end, random.random()))
        play_sound("whoosh")

    def update(self, dt: float, motion: BodyMotion) -> None:
        self.time += dt
        self.delay -= dt
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            raised = motion.is_raised(side)
            if raised and not self.raised[side]:
                self.launch(sign * random.uniform(0.3, 1.0))
            self.raised[side] = raised
        if self.delay < 0:
            self.delay = RHYTHM
            self.launch(random.uniform(-1, 1))
        for firework in self.fireworks:
            firework.age += dt
            if firework.age >= ROCKET_DURATION:
                self._explode(firework)
        self.fireworks = [f for f in self.fireworks if f.age < ROCKET_DURATION]
        for spark in self.sparks:
            spark[1] *= 1 - 1.3 * dt
            spark[1].y += GRAVITY * self.zoom * dt
            spark[0] += spark[1] * dt
            spark[2] -= dt
        self.sparks = [spark for spark in self.sparks if spark[2] > 0][-MAX_SPARKS:]

    def _explode(self, firework: Firework) -> None:
        play_sound(f"chime_{random.randrange(5)}")
        play_sound("pop")
        count = 54
        for index in range(count):
            speed = random.choice((430, 300, 170)) * random.uniform(0.9, 1.1)
            velocity = pygame.Vector2(speed * self.zoom, 0).rotate(360 * index / count)
            color = rainbow(firework.hue + speed / 1400)
            life = random.uniform(0.9, 1.7)
            self.sparks.append([firework.position, velocity, life, color])

    def draw(self) -> None:
        screen, zoom = self.screen, self.zoom
        screen.blit(self.background, (0, 0))
        for firework in self.fireworks:
            position = firework.position
            color = rainbow(firework.hue)
            tail = position + pygame.Vector2(0, 46 * zoom)
            pygame.draw.line(screen, color, tail, position, max(1, round(5 * zoom)))
            pygame.draw.circle(screen, (255, 255, 255), position, 7 * zoom)
        for position, _, life, color in self.sparks:
            pygame.draw.circle(screen, color, position, 7 * zoom * min(1.0, life))
        center = pygame.Vector2(0.5 * self.width, 0.61 * self.height)
        appear = min(self.time / 1.5, 1.0)
        radius = (250 + 14 * math.sin(self.time * 2)) * zoom * appear
        for index, picture in enumerate(self.pictures):
            turn = 360 * index / len(self.pictures) + 20 * self.time
            place = center + pygame.Vector2(radius, 0).rotate(turn)
            place.y -= 12 * zoom * abs(math.sin(self.time * 5 + index))
            screen.blit(picture, picture.get_rect(center=place))
        star = create_star(
            round(150 * zoom), 4 * round(3 * math.sin(self.time * 3)), True
        )
        screen.blit(star, star.get_rect(center=center))
        if self.time < 6:
            draw_pictogram(screen, ARMS_UP, 0.9, 0.7)

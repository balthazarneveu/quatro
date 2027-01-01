"""3, 2, 1, PARTEZ ! Lights which are switched on one after the other before the games."""

import math
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.graphics.canvas import Canvas
from quatro.graphics.hud import render_text
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import draw_pictogram
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

COUNT = 3
STEP_DURATION = 0.8  # seconds
GO_DURATION = 1.0  # "PARTEZ !" is displayed while the game has already started
LEAVE_DURATION = 0.3  # At the end of GO_DURATION, the lights go up
COUNT_SOUND, GO_SOUND = "count", "count_go"
COUNTDOWN_SOUNDS = (COUNT_SOUND, GO_SOUND)
SPOKEN = ("three", "two", "one", "go")
DIGIT_Y = 0.465  # Relative to the height of the screen

RED, ORANGE, GREEN = (255, 62, 56), (255, 176, 36), (74, 226, 104)
YELLOW = (255, 236, 170)
OUTLINE, DARK, METAL = (40, 34, 70), (52, 54, 72), (88, 92, 116)
PANEL = (26, 22, 52, 150)
CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]
SIGNAL_ON = ((0,), (0, 1), (1,), (2,))  # Traffic light: only green when it's time to go
ROW_ON = ((0,), (0, 1), (0, 1, 2), (0, 1, 2))  # One more picture at each step


class Lights:
    """Three lamps or pictures, switched off or on, in front of an optional background."""

    def __init__(
        self,
        off: Sequence[pygame.Surface],
        on: Sequence[pygame.Surface],
        centers: Sequence[Tuple[float, float]],
        steps: Sequence[Sequence[int]],
        back: Optional[pygame.Surface] = None,
        colors: Sequence[Sequence[int]] = (YELLOW, YELLOW, YELLOW, GREEN),
        bounce: bool = True,
    ):
        self.images = (off, on)
        self.centers = centers
        self.steps = steps
        self.back = back  # Drawn from the top of the screen
        self.colors = colors  # Of the digits, then of the final text
        self.bounce = bounce
        self.height = max(
            back.get_height() if back else 0,
            max(y + image.get_height() for (_, y), image in zip(centers, on)),
        )

    def draw(
        self, screen: pygame.Surface, step: int = -1, age: float = 1.0, lift: float = 0
    ) -> None:
        """Nothing is switched on if step is negative. Goes up with lift, from 0 to 1."""
        shift = -lift * self.height
        lit = self.steps[step] if step >= 0 else ()
        if self.back:
            screen.blit(
                self.back, self.back.get_rect(midtop=(screen.get_width() / 2, shift))
            )
        for index, (x, y) in enumerate(self.centers):
            image = self.images[index in lit][index]
            new = index in lit and (step == COUNT or index == lit[-1])
            if self.bounce and new and age < 0.25:
                image = pygame.transform.rotozoom(image, 0, 1 + 1.6 * (0.25 - age))
            screen.blit(image, image.get_rect(center=(x, y + shift)))


def _create_lamp(color, lit: bool, size: int, visor: bool) -> pygame.Surface:
    image = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)
    if lit:  # Halo
        for step in range(24):
            radius = size - step * size / 48
            pygame.draw.circle(image, (*color, 5 + 4 * step), (size, size), radius)
    canvas = Canvas(2 * size, 2 * size, outline=(20, 18, 34), border=size // 22)
    base = color if lit else [int(20 + c * 0.2) for c in color]
    light = [int(c + (255 - c) * (0.5 if lit else 0.12)) for c in base]
    canvas.ellipse(0, 0, 0.92 * size, 0.92 * size, base)
    canvas.ellipse(0, 0, 0.6 * size, 0.6 * size, light, outlined=False)
    if lit:
        canvas.ellipse(0, 0, 0.34 * size, 0.34 * size, (255, 255, 240), outlined=False)
    x, y = -0.2 * size, -0.24 * size
    canvas.ellipse(x, y, 0.2 * size, 0.1 * size, (255, 255, 255, 120), 35, False)
    if visor:
        pygame.draw.arc(
            canvas.image,
            (20, 18, 34),
            canvas.image.get_rect().inflate(-1.9 * size, -1.9 * size),
            0.25,
            2.9,
            round(0.16 * size),
        )
    image.blit(canvas.get(), (0, 0))
    return image


def _create_signal(
    screen: pygame.Surface, border_color, body_color, radius: float, visor: bool
) -> Lights:
    zoom = screen.get_height() / 1280
    size = round(118 * zoom)  # Of the lamps
    width, height, top = 176 * zoom, 420 * zoom, 46 * zoom
    back = Canvas(round(width + 40 * zoom), round(height + top + 20 * zoom))
    back.offset = (0, -back.size[1] / 2)
    middle = top + height / 2
    for side in (-1, 1):  # Hanging from the top of the screen
        back.box(side * 42 * zoom, top / 2, 12 * zoom, top + 30 * zoom, METAL, 2)
    back.box(0, middle, width, height, border_color, radius * zoom)
    inner = max(radius - 9, 2) * zoom
    back.box(0, middle, width - 20 * zoom, height - 20 * zoom, body_color, inner, False)
    colors = (RED, ORANGE, GREEN)
    step = 128 * zoom
    return Lights(
        off=[_create_lamp(color, False, size, visor) for color in colors],
        on=[_create_lamp(color, True, size, visor) for color in colors],
        centers=[(screen.get_width() / 2, middle + i * step) for i in (-1, 0, 1)],
        steps=SIGNAL_ON,
        back=back.get(),
        colors=(RED, ORANGE, ORANGE, GREEN),
        bounce=False,
    )


def create_traffic_light(screen: pygame.Surface) -> Lights:
    return _create_signal(screen, (255, 206, 60), DARK, 34, visor=True)


def create_railway_signal(screen: pygame.Surface) -> Lights:
    """Black target with a white border"""
    return _create_signal(screen, (244, 244, 250), (28, 28, 38), 88, visor=False)


def _fit(image: pygame.Surface, size: float) -> pygame.Surface:
    """Same image without its transparent borders, in a square of this size"""
    image = image.subsurface(image.get_bounding_rect())
    zoom = size / max(image.get_size())
    width, height = (max(1, round(length * zoom)) for length in image.get_size())
    return pygame.transform.smoothscale(image, (width, height))


def create_picture_lights(
    screen: pygame.Surface,
    pictures: Sequence[pygame.Surface],
    on: Optional[Sequence[pygame.Surface]] = None,
) -> Lights:
    """Three pictures side by side, in the dark until they're switched on.

    Args:
        on: Different pictures when they're switched on. The first ones are then not darkened.
    """
    zoom = min(screen.get_height() / 1280, screen.get_width() / 720)
    off: List[pygame.Surface] = [_fit(picture, 134 * zoom) for picture in pictures]
    if on is None:
        lit = off
        off = []
        for image in lit:
            image = pygame.transform.grayscale(image)
            image.fill((95, 95, 125, 210), special_flags=pygame.BLEND_RGBA_MULT)
            off.append(image)
    else:
        lit = [_fit(picture, 158 * zoom) for picture in on]
    width, height = round(580 * zoom), round(190 * zoom)
    y = 0.25 * screen.get_height()
    back = pygame.Surface((width, round(y + height / 2)), pygame.SRCALPHA)
    rect = pygame.Rect(0, round(y - height / 2), width, height)
    pygame.draw.rect(back, PANEL, rect, border_radius=round(60 * zoom))
    middle = screen.get_width() / 2
    return Lights(
        off=off,
        on=lit,
        centers=[(middle + i * 180 * zoom, y) for i in (-1, 0, 1)],
        steps=ROW_ON,
        back=back,
    )


def draw_loading(screen: pygame.Surface, lights: Lights) -> None:
    """Lights switched off: preparing the images and the camera takes a few seconds."""
    lights.draw(screen)
    _draw_pop(screen, "PRÊT ?", YELLOW, 150, 1.0)
    pygame.display.flip()


def _draw_pop(screen: pygame.Surface, text: str, color, size: int, age: float) -> None:
    """Big text, appearing with a small bounce"""
    image = render_text(text, round(size * screen.get_height() / 1280), tuple(color))
    if age < 0.3:
        ratio = age / 0.3
        scale = 1 + 0.7 * (1 - ratio) ** 2 - 0.12 * ratio * (1 - ratio)
        # Long texts grow instead, to stay inside the screen
        if scale * image.get_width() > 0.95 * screen.get_width():
            scale = 0.5 + 0.5 * math.sin(ratio * math.pi / 2)
        image = pygame.transform.rotozoom(image, 0, scale)
    center = (screen.get_width() / 2, DIGIT_Y * screen.get_height())
    screen.blit(image, image.get_rect(center=center))


class Countdown:
    """The game has to wait while it is `running`, and to draw it while it is `visible`."""

    def __init__(
        self,
        screen: pygame.Surface,
        lights: Optional[Lights],
        go_sound: str = GO_SOUND,
        goal: str = "",
    ):
        """
        Args:
            lights: May be None if the countdown is skipped
            goal: Name of the phrase saying what to do, when the game starts
        """
        self.goal = goal
        self.screen = screen
        self.go_sound = go_sound
        self.lights = lights
        self.particles = Particles()
        self.restart()

    def restart(self) -> None:
        self.step = -1  # Not started, then 3, 2, 1, and COUNT when it's time to go
        self.age = 0.0  # Time since the beginning of the step

    def skip(self) -> None:
        """The game starts immediately"""
        self.step, self.age = COUNT, GO_DURATION

    @property
    def running(self) -> bool:
        return self.step < COUNT

    @property
    def visible(self) -> bool:
        return self.running or self.age < GO_DURATION

    def update(self, dt: float, active: bool = True, ready: bool = True) -> None:
        """Count.

        Args:
            active: False to wait, for instance for the player to be visible
            ready: False to stay on the last digit
        """
        if not self.visible:
            return
        self.particles.update(dt)
        if self.running and not active:
            return
        self.age += dt
        if self.step < 0:
            self._next_step()
        elif self.running and self.age >= STEP_DURATION:
            if ready or self.step < COUNT - 1:
                self._next_step()

    def _next_step(self) -> None:
        self.step += 1
        self.age = 0.0
        play_sound(COUNT_SOUND if self.running else self.go_sound)
        voice.say(SPOKEN[self.step], now=True)
        if not self.running and self.goal:
            voice.say(self.goal)
        if not self.running:
            zoom = self.screen.get_height() / 1280
            for center in self.lights.centers:
                self.particles.burst(center, CONFETTI, 22, 520 * zoom, 9 * zoom, 0.9)

    def draw(self, pictogram: str = "") -> None:
        """Draw the lights, the digit, and what the player has to do"""
        if not self.visible:
            return
        leaving = 0.0
        if not self.running:
            start = GO_DURATION - LEAVE_DURATION
            leaving = max(0.0, (self.age - start) / LEAVE_DURATION) ** 2
        self.lights.draw(self.screen, self.step, self.age, leaving)
        self.particles.draw(self.screen)
        color = self.lights.colors[max(self.step, 0)]
        if self.step < 0:
            _draw_pop(self.screen, "PRÊT ?", YELLOW, 150, 1.0)
        elif self.running:
            _draw_pop(self.screen, str(COUNT - self.step), color, 260, self.age)
        else:
            _draw_pop(self.screen, "PARTEZ !", color, 180, self.age)
        if pictogram and self.running:
            draw_pictogram(self.screen, pictogram)

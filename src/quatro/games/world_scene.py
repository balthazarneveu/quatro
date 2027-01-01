"""Common part of the worlds of the adventure: gestures, hints, celebration at the end."""

import random
from abc import abstractmethod
from typing import Optional, Sequence

import pygame

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import FakeBody
from quatro.engine.scene import Scene
from quatro.graphics.hud import draw_victory
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import WHERE, draw_pictogram
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

HEIGHT = 1280  # Reference height of the screen: see `zoom`
HINT_DURATION = 5.0  # seconds. The gesture is shown at the beginning
CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]


class WorldScene(Scene):
    """Nobody loses: call `win` when the time has come.

    Subclasses define `load`, `play`, `draw_world`, and optionally `draw_hud`.
    """

    DURATION = 110.0  # seconds, without the end. Alone
    SHORT_DURATION = 60.0  # In the adventure
    END_DURATION, SHORT_END_DURATION = 6.0, 3.0
    HINT: Optional[str] = None  # Pictogram of the gesture
    SOUNDS: Sequence[str] = ("shimmer_win",)

    def __init__(self, screen: pygame.Surface, body_control=None, *args, **kwargs):
        super().__init__(screen, body_control, *args, **kwargs)
        self.width, self.height = screen.get_size()
        self.zoom = self.height / HEIGHT
        self.duration = self.SHORT_DURATION if self.short else self.DURATION
        self.motion = BodyMotion(body_control)
        self.particles = Particles()
        self.time = 0.0  # For the animations: never stops
        self.play_time = 0.0  # Since the beginning of the game, with a visible player
        self.hint: Optional[str] = self.HINT
        self.hint_time = HINT_DURATION
        self.over = False
        self.end_time = 0.0
        self.stars = 3
        self.load()

    @property
    def progress(self) -> float:
        """Of the time, from 0 to 1"""
        return min(self.play_time / self.duration, 1.0)

    @property
    def playing(self) -> bool:
        return not self.over and not self.countdown.running and self.motion.visible

    @abstractmethod
    def load(self) -> None:
        """Prepare the sprites and the game. May last up to 3 seconds"""

    @abstractmethod
    def play(self, dt: float, playing: bool) -> None:
        """Move everything.

        Args:
            playing: False before the start, at the end, and when the player has left:
                keep the world alive, but nothing happens to the player
        """

    @abstractmethod
    def draw_world(self) -> None:
        """Draw the whole screen"""

    def draw_hud(self) -> None:
        """On top of the particles"""

    def show_hint(self, pictogram: Optional[str] = None, duration: float = 3.0) -> None:
        """Show the gesture again, for instance when the player does not move"""
        self.hint = pictogram or self.HINT
        self.hint_time = duration

    def win(self, stars: int = 3) -> None:
        if self.over:
            return
        self.over = self.won = True
        self.stars = stars
        play_sound("shimmer_win")
        voice.say("win", now=True)

    def update(self, dt: float, keys=None) -> None:
        self.time += dt
        self.motion.update(dt, keys)
        self.countdown.update(dt, self.motion.visible)
        playing = self.playing
        if playing:
            self.play_time += dt
            self.hint_time -= dt
        elif not self.motion.visible and not self.over:
            voice.remind("where")
        self.play(dt, playing)
        self.particles.update(dt)
        if self.over:
            self.end_time += dt
            if random.random() < 8 * dt:
                x, y = random.uniform(0.1, 0.9), random.uniform(0.1, 0.5)
                position = (x * self.width, y * self.height)
                zoom = self.zoom
                self.particles.burst(position, CONFETTI, 40, 500 * zoom, 9 * zoom, 1.2)
            limit = self.SHORT_END_DURATION if self.short else self.END_DURATION
            self.finished = self.end_time > limit

    def draw(self) -> None:
        self.draw_world()
        self.particles.draw(self.screen)
        self.draw_hud()
        if self.over:
            if not self.short:
                draw_victory(self.screen, self.stars, "")
        elif self.countdown.visible:
            hint = self.hint if self.motion.visible else WHERE
            self.countdown.draw(hint or "")
        elif not self.motion.visible:
            draw_pictogram(self.screen, WHERE)
        elif self.hint and self.hint_time > 0:
            draw_pictogram(self.screen, self.hint, 0.87, 0.75)

    def autopilot(self, body: FakeBody) -> None:
        """Play well: set the position of an imaginary player. For the tests and previews"""

"""Steering by leaning, shared by the games."""

import math
from typing import Optional

import pygame

from quatro.engine.smoothing import SmoothFollower

CALIBRATION_DURATION = 2.0  # seconds
MAX_NEUTRAL_LEAN = 8.0  # degrees. The camera may not be perfectly straight
LOST_PLAYER_DELAY = 1.5  # seconds before considering that the player has left


def steering_from_lean(
    lean: Optional[float],
    neutral: float = 0.0,
    dead_zone: float = 2.5,
    max_lean: float = 17.0,
) -> float:
    """From -1 to 1. Angles in degrees: nothing happens in the dead zone."""
    if lean is None:
        return 0.0
    lean -= neutral
    strength = (abs(lean) - dead_zone) / (max_lean - dead_zone)
    return math.copysign(min(max(strength, 0.0), 1.0), lean)


class LeanControl:
    """Steering between -1 and 1, from the lean of the player or the keyboard."""

    def __init__(self, body_control=None):
        self.body_control = body_control
        self.follower = SmoothFollower(0.2)
        self.steering = 0.0
        self.neutral = 0.0
        self.samples = []
        self.calibration = 0.0  # Duration
        self.missing = 0.0  # Time without seeing the player

    @property
    def ready(self) -> bool:
        return self.body_control is None or self.calibration >= CALIBRATION_DURATION

    @property
    def player_visible(self) -> bool:
        return self.body_control is None or self.missing < LOST_PLAYER_DELAY

    def update(self, dt: float, keys=None) -> None:
        target = 0.0
        if self.body_control is not None:
            self.body_control.process_webcam()
            lean = self.body_control.current_lean
            self.missing = self.missing + dt if lean is None else 0.0
            if lean is not None and not self.ready:
                self._calibrate(lean, dt)
            elif self.ready:
                target = steering_from_lean(lean, self.neutral)
        if keys is not None:
            direction = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
            if direction:
                target = float(direction)
                # It's possible to play without standing in front of the camera
                self.missing = 0.0
                self.calibration = CALIBRATION_DURATION
        self.steering = self.follower.update(self.steering, target, dt)

    def _calibrate(self, lean: float, dt: float) -> None:
        """The player stands straight at the beginning."""
        self.samples.append(lean)
        self.calibration += dt
        median = sorted(self.samples)[len(self.samples) // 2]
        self.neutral = min(max(median, -MAX_NEUTRAL_LEAN), MAX_NEUTRAL_LEAN)

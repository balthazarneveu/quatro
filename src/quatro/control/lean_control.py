"""Steering by leaning, shared by the games."""

import math
from typing import Optional, Tuple

import pygame

from quatro.engine.smoothing import SmoothFollower

CALIBRATION_DURATION = 2.0  # seconds
MAX_NEUTRAL_LEAN = 8.0  # degrees. The camera may not be perfectly straight
# With the hands on imaginary handlebars, the trunk only helps
HANDS_DEAD_ZONE, HANDS_MAX_TILT = 6.0, 45.0  # degrees
TRUNK_BONUS = 0.3
# Without the hands
SOFT_DEAD_ZONE, SOFT_MAX_LEAN = 4.0, 28.0  # degrees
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


def steering_from_hands(
    hands: Optional[Tuple[float, float]], lean: Optional[float], neutral: float = 0.0
) -> float:
    """From -1 to 1. Mostly the hands, amplified by the trunk.

    Progressively replaced by the trunk alone when the hands are not visible.
    """
    trunk = steering_from_lean(lean, neutral, SOFT_DEAD_ZONE, SOFT_MAX_LEAN)
    if hands is None:
        return trunk
    tilt, reliability = hands
    steering = steering_from_lean(tilt, neutral, HANDS_DEAD_ZONE, HANDS_MAX_TILT)
    steering = min(max(steering + TRUNK_BONUS * trunk, -1.0), 1.0)
    return trunk + reliability * (steering - trunk)


class LeanControl:
    """Steering between -1 and 1, from the lean of the player or the keyboard."""

    def __init__(self, body_control=None, use_hands: bool = False):
        self.body_control = body_control
        self.use_hands = use_hands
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
                if self.use_hands:
                    hands = self.body_control.current_hands
                    target = steering_from_hands(hands, lean, self.neutral)
                else:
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

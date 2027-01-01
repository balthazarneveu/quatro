"""Measure the pose of the player: direction of the arms, and standing in profile.

The legs are ignored, as they are often out of the image.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import pygame

from quatro.control.hands_control import (
    ELBOWS,
    IMAGE_WIDTH,
    MIN_ELBOW,
    MIN_SHOULDERS,
    MIN_WRIST,
    SHOULDERS,
    WRISTS,
)

Vector = pygame.Vector2

EARS = (3, 4)
VISIBLE_EAR, HIDDEN_EAR = 0.4, 0.2
NARROW = 0.62  # Width of the shoulders in profile, relative to the front
SLIGHTLY_NARROW = 0.82  # Enough if only one ear is visible
MAX_PROFILE_POSES = 150  # After that, the player has probably moved back
SMOOTHING = 0.45  # Weight of the previous directions
HOLD_DURATION = 0.6  # seconds. The arms may be missed for a short time
LOST_PLAYER_DELAY = 1.5


@dataclass
class Arm:
    """Directions on the screen (like in a mirror), None if unknown"""

    upper: Optional[Vector] = None
    fore: Optional[Vector] = None
    age: float = 0.0


@dataclass
class BodyPose:
    """arms: on the left of the screen, then on the right"""

    arms: List[Arm] = field(default_factory=lambda: [Arm(), Arm()])
    profile: bool = False


def _direction(start, end) -> Optional[Vector]:
    vector = Vector(end[:2]) - Vector(start[:2])
    return vector.normalize() if vector.length() > 1 else None


def _smooth(previous: Optional[Vector], new: Optional[Vector]) -> Optional[Vector]:
    if previous is None or new is None:
        return new
    vector = new + (previous - new) * SMOOTHING
    return vector.normalize() if vector.length() > 0.1 else new


class PoseControl:
    def __init__(self, body_control=None):
        self.body_control = body_control
        self.pose = BodyPose()
        self.keypoints = None
        self.age = LOST_PLAYER_DELAY  # Of the last keypoints
        self.front_width = 0.0  # Of the shoulders
        self.narrow_poses = 0

    @property
    def player_visible(self) -> bool:
        return self.body_control is None or self.age < LOST_PLAYER_DELAY

    @property
    def arms_visible(self) -> bool:
        return self.body_control is None or any(
            arm.upper is not None for arm in self.pose.arms
        )

    def update(self, dt: float) -> None:
        self.age += dt
        for arm in self.pose.arms:
            arm.age += dt
            if arm.age > HOLD_DURATION:
                arm.upper = arm.fore = None
        if self.body_control is None:
            return
        self.body_control.process_webcam()
        keypoints = getattr(self.body_control, "last_keypoints", None)
        if keypoints is not None and keypoints is not self.keypoints:
            self.keypoints = keypoints
            self._see([(IMAGE_WIDTH - x, y, c) for x, y, c in keypoints])
            self.age = 0.0

    def _see(self, keypoints: Sequence[Sequence[float]]) -> None:
        self.pose.profile = self._is_profile(keypoints)
        for side, arm in enumerate(self.pose.arms):
            shoulder, elbow, wrist = (
                keypoints[pair[side]] for pair in (SHOULDERS, ELBOWS, WRISTS)
            )
            if shoulder[2] < MIN_SHOULDERS:
                continue
            upper = fore = None
            if elbow[2] >= MIN_ELBOW:
                upper = _direction(shoulder, elbow)
                if wrist[2] >= MIN_WRIST:
                    fore = _direction(elbow, wrist)
            elif wrist[2] >= MIN_WRIST:
                upper = fore = _direction(shoulder, wrist)
            if upper is not None:
                arm.upper = _smooth(arm.upper, upper)
                arm.fore = _smooth(arm.fore, fore)
                arm.age = 0.0

    def _is_profile(self, keypoints) -> bool:
        ears = sorted(keypoints[index][2] for index in EARS)
        one_ear = ears[0] < HIDDEN_EAR and ears[1] >= VISIBLE_EAR
        left, right = (keypoints[index] for index in SHOULDERS)
        if min(left[2], right[2]) < MIN_SHOULDERS:
            return one_ear  # A shoulder is hidden by the other one
        width = Vector(left[:2]).distance_to(right[:2])
        if self.front_width == 0:
            self.front_width = width
        ratio = width / max(self.front_width, 1.0)
        if ratio >= NARROW or self.narrow_poses > MAX_PROFILE_POSES:
            # Follow the distance to the camera: getting wider is more reliable
            speed = 0.3 if ratio > 1 else 0.02
            if self.narrow_poses > MAX_PROFILE_POSES:
                speed = 1.0
            self.front_width += (width - self.front_width) * speed
            self.narrow_poses = 0
        else:
            self.narrow_poses += 1
        return ratio < NARROW or (one_ear and ratio < SLIGHTLY_NARROW)

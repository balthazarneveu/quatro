"""Both hands of the player, moving on the screen like in a mirror.

The positions are relative to the shoulders: the whole screen can be reached whatever
the size of the player and the distance to the camera.
"""

from typing import Dict, List, Optional, Sequence, Tuple

import pygame

Vector = pygame.Vector2

IMAGE_WIDTH = 640  # Of the keypoints
# Indexes of the keypoints (COCO convention)
NOSE = 0
SHOULDERS, ELBOWS, WRISTS = (5, 6), (7, 8), (9, 10)
MIN_SHOULDERS, MIN_ELBOW, MIN_WRIST = 0.3, 0.25, 0.2  # Confidences
MIN_UNIT = 20.0  # Pixels between the shoulders. Less than this is a detection error

# The distance between the shoulders is the unit. All the screen can be reached without
# fully extending the arms, which may be out of the image.
REACH_X = 1.35  # From the center to the side of the screen
REACH_UP, REACH_DOWN = 1.35, 1.7
SHOULDERS_Y = 0.46  # Relative to the height of the screen
HAND_LENGTH = 0.35  # From the wrist, relative to the forearm
FOREARM_LENGTH = 0.9  # Relative to the arm, when the wrist is not visible

ANCHOR_SPEED = 0.07  # At each update: leaning and stepping aside also move the hands
NEW_PLAYER_DISTANCE = 1.5
STILL_DISTANCE = 0.25  # Smaller moves are progressively filtered
MAX_INTERVAL = 0.22  # seconds between two poses: 0.1 to 0.2 with the AI camera
HOLD_DURATION = 0.5  # seconds. The detection often misses a fast hand
LOST_HANDS_DELAY = 2.0
LOST_PLAYER_DELAY = 1.5


class Hand:
    def __init__(self):
        self.position: Optional[Vector] = None  # On the screen
        self.previous: Optional[Vector] = None  # At the previous frame
        self.target: Optional[Vector] = None
        self.missing = 0.0
        self.remaining = 0.0  # Time to reach the target

    @property
    def visible(self) -> bool:
        return self.position is not None

    def see(self, target: Vector, duration: float, filter_distance: float) -> None:
        """New position from the camera, reached in a straight line"""
        self.missing = 0.0
        if self.position is None or self.target is None:
            self.position = self.target = Vector(target)
            self.previous = None
            return
        move = target - self.target
        ratio = min(1.0, 0.35 + 0.65 * move.length() / filter_distance)
        self.target = self.target + move * ratio
        self.remaining = duration

    def update(self, dt: float) -> None:
        self.missing += dt
        if self.missing > HOLD_DURATION:
            self.position = self.previous = self.target = None
        if self.position is None:
            return
        self.previous = self.position
        ratio = 1.0 if self.remaining <= dt else dt / self.remaining
        self.remaining = max(0.0, self.remaining - dt)
        self.position = self.position + (self.target - self.position) * ratio


def find_hand(keypoints: Sequence[Sequence[float]], side: int) -> Optional[Vector]:
    """Position in the image, guessed from the elbow when the wrist is not visible."""
    shoulder, elbow, wrist = (
        keypoints[pair[side]] for pair in (SHOULDERS, ELBOWS, WRISTS)
    )
    if wrist[2] >= MIN_WRIST:
        hand = Vector(wrist[:2])
        if elbow[2] >= MIN_ELBOW:
            hand += (hand - Vector(elbow[:2])) * HAND_LENGTH
        return hand
    if elbow[2] >= MIN_ELBOW and shoulder[2] >= MIN_SHOULDERS:
        arm = Vector(elbow[:2]) - Vector(shoulder[:2])
        return Vector(elbow[:2]) + arm * FOREARM_LENGTH
    return None


class HandsControl:
    def __init__(self, size: Tuple[float, float], body_control=None):
        """
        :param size: of the screen, which defines the unit of the positions of the hands
        :param body_control: Camera controller. None to use the mouse only
        """
        self.size = size
        self.body_control = body_control
        self.hands = [Hand(), Hand()]
        self.mouse = Hand()  # Or a touch screen
        self.joints: Dict[int, Vector] = {}  # Visible ones, on the screen
        self.anchor: Optional[Vector] = None  # Middle of the shoulders in the image
        self.unit = 0.0  # Width of the shoulders in the image
        self.keypoints = None
        self.age = 0.0  # Of the last keypoints
        self.interval = 0.1  # Between two updates of the camera
        self.hands_missing = LOST_HANDS_DELAY

    @property
    def player_visible(self) -> bool:
        if self.body_control is None or self.mouse.visible:
            return True
        return self.anchor is not None and self.age < LOST_PLAYER_DELAY

    @property
    def hands_visible(self) -> bool:
        return self.body_control is None or self.hands_missing < LOST_HANDS_DELAY

    @property
    def segments(self) -> List[Tuple[Vector, Vector]]:
        """Moves of the hands during the last frame"""
        hands = self.hands + [self.mouse]
        return [
            (h.previous, h.position)
            for h in hands
            if h.visible and h.previous is not None
        ]

    def update(self, dt: float, mouse: Optional[Tuple[float, float]] = None) -> None:
        """
        :param mouse: Position on the screen, None if no button is pressed
        """
        self.age += dt
        if self.body_control is not None:
            self.body_control.process_webcam()
            keypoints = getattr(self.body_control, "last_keypoints", None)
            if keypoints is not None and keypoints is not self.keypoints:
                self.keypoints = keypoints
                self._see(keypoints)
                self.age = 0.0
        if self.age > LOST_PLAYER_DELAY:
            self.joints = {}
        for hand in self.hands:
            hand.update(dt)
        if mouse is None:
            self.mouse = Hand()
        else:
            self.mouse.see(Vector(mouse), 0.0, 1.0)
            self.mouse.update(dt)
        seen = any(hand.visible for hand in self.hands + [self.mouse])
        self.hands_missing = 0.0 if seen else self.hands_missing + dt

    def _see(self, keypoints) -> None:
        # Same image as in a mirror
        keypoints = [(IMAGE_WIDTH - x, y, c) for x, y, c in keypoints]
        self._follow_shoulders([keypoints[index] for index in SHOULDERS])
        if self.anchor is None:
            return
        elapsed = min(max(self.age, 0.03), MAX_INTERVAL)
        self.interval += 0.3 * (elapsed - self.interval)
        joints = {}
        for index in (NOSE,) + SHOULDERS + ELBOWS:
            if keypoints[index][2] >= MIN_SHOULDERS:
                target = self.to_screen(Vector(keypoints[index][:2]))
                previous = self.joints.get(index, target)
                joints[index] = previous + (target - previous) * 0.6
        self.joints = joints
        found = [find_hand(keypoints, side) for side in (0, 1)]
        found = [None if p is None else self._clamp(self.to_screen(p)) for p in found]
        if None not in found and all(hand.target is not None for hand in self.hands):
            # The network sometimes confuses left and right
            left, right = (hand.target for hand in self.hands)
            straight = left.distance_to(found[0]) + right.distance_to(found[1])
            crossed = left.distance_to(found[1]) + right.distance_to(found[0])
            if crossed < 0.5 * straight:
                found.reverse()
        for hand, target in zip(self.hands, found):
            if target is not None:
                filter_distance = STILL_DISTANCE * self.size[0] / (2 * REACH_X)
                hand.see(target, self.interval, filter_distance)

    def _follow_shoulders(self, shoulders) -> None:
        if min(shoulder[2] for shoulder in shoulders) < MIN_SHOULDERS:
            return  # Nothing better than the previous position
        left, right = (Vector(shoulder[:2]) for shoulder in shoulders)
        center, unit = (left + right) / 2, max(left.distance_to(right), MIN_UNIT)
        if (
            self.anchor is None
            or self.age > LOST_PLAYER_DELAY
            or center.distance_to(self.anchor) > NEW_PLAYER_DISTANCE * self.unit
        ):
            self.anchor, self.unit = center, unit
            return
        self.anchor += (center - self.anchor) * ANCHOR_SPEED
        # The shoulders look closer when the player turns: do not trust it immediately
        self.unit += (unit - self.unit) * (0.3 if unit > self.unit else 0.03)

    def to_screen(self, point: Vector) -> Vector:
        width, height = self.size
        x, y = (point - self.anchor) / self.unit
        room = SHOULDERS_Y / REACH_UP if y < 0 else (1 - SHOULDERS_Y) / REACH_DOWN
        return Vector(
            width * (0.5 + 0.5 * x / REACH_X), height * (SHOULDERS_Y + y * room)
        )

    def _clamp(self, point: Vector) -> Vector:
        """The hands always stay on the screen"""
        margin = 0.03 * self.size[1]
        return Vector(
            min(max(point.x, margin), self.size[0] - margin),
            min(max(point.y, margin), self.size[1] - margin),
        )

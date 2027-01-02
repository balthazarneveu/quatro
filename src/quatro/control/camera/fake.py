"""Imaginary player in front of an imaginary camera: tests, previews and automatic demo."""

import math
from typing import Optional

import numpy as np

from quatro.control.camera.lean import compute_hands_tilt, compute_lean

WIDTH = 640
UNIT = 90.0  # Pixels between the shoulders
SHOULDERS_Y = 210.0
POSE_INTERVAL = 0.12  # seconds: like the AI camera
DOWN = ((-0.75, 1.2), (0.75, 1.2))  # Hands along the body
UP = ((-0.7, -1.3), (0.7, -1.3))
WIDE = ((-1.6, 0.0), (1.6, 0.0))


class FakeBody:
    """Change the attributes, then call `step` at each frame.

    side: -1 (left of the screen) to 1
    lean: in degrees
    crouch, jump: vertical move, relative to the width of the shoulders
    bend: 0 to 1, the back forward: the shoulders and the head come down
    hands: relative to the middle of the shoulders, on the left then on the right of the
        screen, y going down. None if a hand can't be seen
    """

    current_marker = None

    def __init__(self):
        self.side = self.lean = self.crouch = self.jump = 0.0
        self.bend = 0.0
        self.hands = DOWN
        self.legs = False  # Out of the image, as it often happens
        self.lifted = [0.0, 0.0]  # Height of the feet
        self.visible = True
        self.released = False
        self.last_keypoints: Optional[np.ndarray] = None
        self.current_position: Optional[float] = None
        self.current_lean: Optional[float] = None
        self.current_hands = None
        self.elapsed = POSE_INTERVAL

    def flap(self, time: float, period: float = 0.8, amplitude: float = 1.0) -> None:
        """Big up and down moves with both arms"""
        y = -amplitude * math.cos(2 * math.pi * time / period)
        x = 0.8 + 0.7 * math.sqrt(max(0.0, 1 - y * y))
        self.hands = ((-x, y), (x, y))

    def fly(self, bank: float, angle: float = 27.0) -> None:
        """Straight arms, like a plane. bank: -1 to 1, 1 = the right hand is down"""
        turn = math.radians(angle * bank)
        x, y = 1.6 * math.cos(turn), 1.6 * math.sin(turn)
        self.hands = ((-x, -y), (x, y))

    def run(self, time: float, period: float = 0.62) -> None:
        """On the spot, with visible legs or not. period: of two steps"""
        turn = math.sin(2 * math.pi * time / period)
        self.jump = 0.14 * abs(turn)
        self.lifted = [max(0.0, 0.7 * turn), max(0.0, -0.7 * turn)]
        self.hands = ((-0.6, 0.6 - 0.4 * turn), (0.6, 0.6 + 0.4 * turn))

    def stop(self) -> None:
        self.jump, self.lifted, self.hands = 0.0, [0.0, 0.0], DOWN

    def step(self, dt: float) -> None:
        self.elapsed += dt
        if self.visible and self.elapsed >= POSE_INTERVAL:
            self.elapsed = 0.0
            self._take_picture()

    def process_webcam(self) -> None:
        pass

    def release_resources(self) -> None:
        self.released = True

    def _take_picture(self) -> None:
        center = np.array(
            [
                WIDTH * (0.5 + 0.36 / 1.35 * self.side),
                SHOULDERS_Y + (self.crouch + 0.3 * self.bend - self.jump) * UNIT,
            ]
        )
        angle = math.radians(self.lean)
        turn = np.array(
            [[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]]
        )
        points = np.zeros((17, 3))  # Mirrored image

        def put(index, x, y, confidence=0.9):
            points[index, :2] = center + turn @ np.array([x, y]) * UNIT
            points[index, 2] = confidence

        head = 0.7 * self.bend
        put(0, 0, head - 0.75)
        for side, sign in enumerate((-1, 1)):
            put(1 + side, sign * 0.15, head - 0.85)
            put(3 + side, sign * 0.32, head - 0.8)
            put(5 + side, sign * 0.5, 0)
            put(11 + side, sign * 0.35, 1.5)
            sure = 0.9 if self.legs else 0.1
            put(13 + side, sign * 0.35, 2.3 - 0.6 * self.lifted[side], sure)
            put(15 + side, sign * 0.35, 3.0 - self.lifted[side], sure)
            hand = self.hands[side]
            if hand is None:
                continue
            shoulder = np.array([sign * 0.5, 0.0])
            # The fingers go further than the wrist: see find_hand()
            arm = (np.array(hand, dtype=float) - shoulder) / 1.175
            put(7 + side, *(shoulder + arm / 2))
            put(9 + side, *(shoulder + arm))
        weights = points[:, 2]
        average = float(np.average(points[:, 0], weights=weights)) / WIDTH
        self.current_position = 0.5 + 4.0 * (average - 0.5)
        self.current_lean = compute_lean(points)
        self.current_hands = compute_hands_tilt(points)
        keypoints = points.copy()
        keypoints[:, 0] = WIDTH - keypoints[:, 0]
        self.last_keypoints = keypoints

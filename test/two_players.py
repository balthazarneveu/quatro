"""Two imaginary players in front of the same camera, with their hands on the screen."""

import numpy as np

from quatro.control.hands_control import REACH_DOWN, REACH_UP, REACH_X, SHOULDERS_Y

WIDTH, HEIGHT = 720.0, 1280.0
UNIT = 110  # Pixels between the shoulders
PLACES = (450, 190)  # In the image, which is not mirrored: the first one is on the left
POSE_INTERVAL = 0.12  # seconds
CENTERS = (0.28, 0.72)  # Where the players are on the screen


def create_pose(hands, place: float) -> np.ndarray:
    """hands: (x, y) on a screen which would be for this player only"""
    y = 220
    keypoints = np.zeros((17, 3))
    keypoints[0] = (place, y - 80, 0.8)
    for side, hand in enumerate(hands):
        shoulder = np.array((place + (0.5 - side) * UNIT, y))
        dx = (hand[0] / WIDTH - 0.5) * 2 * REACH_X
        dy = hand[1] / HEIGHT - SHOULDERS_Y
        dy *= REACH_UP / SHOULDERS_Y if dy < 0 else REACH_DOWN / (1 - SHOULDERS_Y)
        tip = np.array((place - dx * UNIT, y + dy * UNIT))
        elbow = (shoulder + tip) / 2
        keypoints[5 + side] = (*shoulder, 0.8)
        keypoints[7 + side] = (*elbow, 0.8)
        keypoints[9 + side] = (*(elbow + (tip - elbow) / 1.35), 0.8)
    return keypoints


class TwoPlayers:
    """Change `hands` and `present`, then call `step` at each frame"""

    def __init__(self):
        raised = ((200, 400), (520, 400))
        self.hands = [raised, raised]
        self.present = [True, True]
        self.last_keypoints = self.last_people = None
        self.elapsed = POSE_INTERVAL

    def step(self, dt: float) -> None:
        self.elapsed += dt
        if self.elapsed < POSE_INTERVAL or not any(self.present):
            return
        self.elapsed = 0.0
        people = zip(self.hands, PLACES, self.present)
        self.last_people = [create_pose(h, place) for h, place, here in people if here]
        self.last_keypoints = self.last_people[0]

    def process_webcam(self) -> None:
        pass

    def release_resources(self) -> None:
        pass

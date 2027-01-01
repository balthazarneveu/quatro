"""Find out who is playing when there are several people in front of the camera."""

from typing import Optional, Sequence

CENTER = 0.5
# Distances are relative to the width of the image
MAX_MOVE = 0.15  # Of the player between two detections
SWITCH_MARGIN = (
    0.15  # Someone else has to be a lot closer to the center to take control
)
PLAY_AREA = 0.25  # Maximum distance between the center and a new player
GRACE_PERIOD = 1.5  # seconds. The player may be hidden for a short time


class PlayerSelector:
    """Choose the person closest to the center, then keep following the same person.

    The player moves sideways, so a spectator may be closer to the center for a while:
    this is not enough to take control of the game.
    """

    def __init__(self):
        self.position: Optional[float] = None  # Of the player, from 0 to 1
        self.last_seen = 0.0

    def select(self, positions: Sequence[float], now: float) -> Optional[int]:
        """Index of the player, None if the player can't be seen for now.

        Args:
            positions: Lateral positions of all the people, from 0 to 1
            now: Current time in seconds
        """
        if len(positions) == 0:
            return None
        indexes = range(len(positions))
        central = min(indexes, key=lambda i: abs(positions[i] - CENTER))
        central_distance = abs(positions[central] - CENTER)
        selected = central
        if self.position is not None:
            closest = min(indexes, key=lambda i: abs(positions[i] - self.position))
            if abs(positions[closest] - self.position) < MAX_MOVE:
                distance = abs(positions[closest] - CENTER)
                if distance - central_distance < SWITCH_MARGIN:
                    selected = closest
            elif central_distance > PLAY_AREA and now - self.last_seen < GRACE_PERIOD:
                return None  # Only spectators on the sides: wait for the player
        self.position = positions[selected]
        self.last_seen = now
        return selected

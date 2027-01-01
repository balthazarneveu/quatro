from collections import deque
from typing import Optional

JUMP = "JUMP"
CROUCH = "CROUCH"
WINDOW = 5  # Number of positions used to measure the vertical motion
THRESHOLD = 0.05  # Vertical motion, relative to the image height


class HeuristicsDetector:
    """Detect jumps and crouches from the vertical motion of the nose."""

    def __init__(self):
        self.nose_heights = deque(maxlen=WINDOW + 2)
        self.current_action: Optional[str] = None

    def infer_action(self, nose_y: float) -> Optional[str]:
        """Update the current action from the nose position (0 = top of the image, 1 = bottom)"""
        self.nose_heights.append(nose_y)
        self.current_action = None
        if len(self.nose_heights) == self.nose_heights.maxlen:
            motion = nose_y - self.nose_heights[-WINDOW]
            if motion < -THRESHOLD:
                self.current_action = JUMP
            elif motion > THRESHOLD:
                self.current_action = CROUCH
        return self.current_action

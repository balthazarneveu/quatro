"""Measure how much somebody leans to the left or to the right, like on a motorcycle."""

import math
from typing import Optional, Sequence

MIN_CONFIDENCE = 0.3
# Indexes of the keypoints (COCO convention)
SHOULDERS = (5, 6)
HIPS = (11, 12)
MAX_LEAN = 60.0  # degrees. More than this is a detection error


def compute_lean(keypoints: Sequence[Sequence[float]]) -> Optional[float]:
    """Lean in degrees: 0 = upright, positive = to the right of the screen, None if unknown.

    Args:
        keypoints: (x, y, confidence) of each joint in a mirrored image, y going down.
            x and y have to use the same unit.
    """
    shoulders = [keypoints[index] for index in SHOULDERS]
    hips = [keypoints[index] for index in HIPS]
    if min(joint[2] for joint in shoulders) < MIN_CONFIDENCE:
        return None
    if min(joint[2] for joint in hips) >= MIN_CONFIDENCE:
        # Angle of the line going from the hips to the shoulders
        dx = (shoulders[0][0] + shoulders[1][0] - hips[0][0] - hips[1][0]) / 2
        dy = (hips[0][1] + hips[1][1] - shoulders[0][1] - shoulders[1][1]) / 2
    else:
        # Too close to see the hips: one shoulder is lower than the other
        left, right = sorted(shoulders, key=lambda joint: joint[0])
        dx, dy = right[1] - left[1], right[0] - left[0]
    if dy <= 0:
        return None
    lean = math.degrees(math.atan2(dx, dy))
    return lean if abs(lean) < MAX_LEAN else None

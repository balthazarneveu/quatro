"""Measure how much somebody leans to the left or to the right, like on a motorcycle.

Only the trunk may be visible: the shoulders are enough, the hips are a bonus.
"""

import math
from typing import Optional, Sequence, Tuple

MIN_CONFIDENCE = 0.3
SURE_CONFIDENCE = 0.7
# Indexes of the keypoints (COCO convention)
EYES = (1, 2)
EARS = (3, 4)
SHOULDERS = (5, 6)
WRISTS = (9, 10)
HIPS = (11, 12)
MAX_LEAN = 60.0  # degrees. More than this is a detection error
# Hips closer than this to the shoulders (relative to the width of the shoulders)
# are a guess of the network, as they are out of the image
MIN_TRUNK_RATIO = 0.7


def _confidence(joints) -> float:
    return min(joint[2] for joint in joints)


def _tilt(joints) -> float:
    """Angle of the line between the left and the right joints"""
    left, right = sorted(joints, key=lambda joint: joint[0])
    return math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))


def compute_lean(keypoints: Sequence[Sequence[float]]) -> Optional[float]:
    """Lean in degrees: 0 = upright, positive = to the right of the screen, None if unknown.

    Args:
        keypoints: (x, y, confidence) of each joint in a mirrored image, y going down.
            x and y have to use the same unit.
    """
    eyes, ears, shoulders, hips = (
        [keypoints[index] for index in pair] for pair in (EYES, EARS, SHOULDERS, HIPS)
    )
    if _confidence(shoulders) < MIN_CONFIDENCE:
        # A shoulder is out of the image: the head leans with the body
        for joints in (ears, eyes):
            if _confidence(joints) >= MIN_CONFIDENCE:
                return _check(_tilt(joints))
        return None
    lean = _tilt(shoulders)
    # Angle of the line going from the hips to the shoulders
    dx = (shoulders[0][0] + shoulders[1][0] - hips[0][0] - hips[1][0]) / 2
    dy = (hips[0][1] + hips[1][1] - shoulders[0][1] - shoulders[1][1]) / 2
    shoulders_width = math.dist(shoulders[0][:2], shoulders[1][:2])
    if dy > MIN_TRUNK_RATIO * shoulders_width:
        # Progressive: no jump when the hips appear and disappear
        weight = _confidence(hips) - MIN_CONFIDENCE
        weight = min(max(weight / (SURE_CONFIDENCE - MIN_CONFIDENCE), 0.0), 1.0)
        lean += weight * (math.degrees(math.atan2(dx, dy)) - lean)
    return _check(lean)


def compute_hands_tilt(
    keypoints: Sequence[Sequence[float]],
) -> Optional[Tuple[float, float]]:
    """Angle of imaginary handlebars, held with both hands.

    Returns: (degrees, reliability from 0 to 1), None if the hands are not visible.
        Positive when the hand on the right of the screen is the lowest: turn right.
    """
    wrists = [keypoints[index] for index in WRISTS]
    shoulders = [keypoints[index] for index in SHOULDERS]
    if min(_confidence(wrists), _confidence(shoulders)) < MIN_CONFIDENCE:
        return None
    confidence = _confidence(wrists) - MIN_CONFIDENCE
    confidence = min(confidence / (SURE_CONFIDENCE - MIN_CONFIDENCE), 1.0)
    # The angle means nothing when the hands are together
    distance = math.dist(wrists[0][:2], wrists[1][:2])
    distance /= max(math.dist(shoulders[0][:2], shoulders[1][:2]), 1.0)
    spread = min(max((distance - 0.3) / 0.4, 0.0), 1.0)
    return _tilt(wrists), confidence * spread


def _check(lean: float) -> Optional[float]:
    return lean if abs(lean) < MAX_LEAN else None

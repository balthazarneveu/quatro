"""How cool is a statue? Arms along the body: not at all. On one leg: very cool!"""

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion

COOL, SUPER_COOL = 1, 2  # Levels: see get_level
REST_X, REST_Y = 0.95, 0.55  # Hands of somebody who waits, relative to the shoulders


def measure_style(motion: BodyMotion) -> float:
    """0 (resting) to 1, from the hands and the legs"""
    style = 0.0
    hands = motion.hands
    for hand in hands:
        if hand is None:
            continue
        up = (REST_Y - hand.y) / 0.9  # Higher than the belly
        aside = (abs(hand.x) - REST_X) / 0.6
        style += 0.3 * min(max(up, aside, 0.0), 1.0)
    left, right = hands[LEFT], hands[RIGHT]
    if left is not None and right is not None:
        # One arm up, the other one down: disco!
        different = abs(left.y - right.y) - 0.7
        style += 0.25 * min(max(different, 0.0), 1.0)
        if left.x > right.x + 0.1:  # Crossed
            style += 0.3
    if motion.lifted is not None:
        style += 0.6
    style += 0.25 * max(motion.crouch - 0.3, 0.0)
    style += 0.3 * max(abs(motion.lean) - 0.35, 0.0)
    return min(style, 1.0)


def get_level(style: float) -> int:
    """0 = no bonus, COOL, SUPER_COOL"""
    return (style > 0.3) + (style > 0.68)

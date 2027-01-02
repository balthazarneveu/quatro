"""Keep the balance, on a rope or on a rail: the needle of a gauge slowly falls to one side.

The view is in quatro.graphics.balance_gauge. Everything is positive on the right.
"""

import math
import random

SAFE, WARNING = 0.45, 0.75  # Limits of the green and of the yellow zones
REACTION = 0.14  # seconds
BANK_DEAD_ZONE = 0.15
OUTWARDS = 0.5  # Leaning to the wrong side is less effective: not punished
HELP_STEP = 0.34  # After each fall
HELP_FADING = 0.02  # per second, when the player manages alone


def balance_control(motion) -> float:
    """-1 to 1, from the lean of the body and the tilt of the straight arms"""
    tilt = max(abs(motion.bank) - BANK_DEAD_ZONE, 0.0) / (1 - BANK_DEAD_ZONE)
    bank = math.copysign(tilt, motion.bank) * motion.spread
    return min(max(motion.lean + bank, -1.0), 1.0)


class Balance:
    """value: -1 to 1, place of the needle. It falls faster and faster when nobody corrects it.

    help: 0 to 1, grows after each fall. At the maximum, the needle can't fall anymore
    """

    def __init__(self, drift=0.07, instability=0.33, authority=1.0, help_=0.0):
        """
        Args:
            drift: speed of the needle around the middle, per second
            instability: added speed at the end of the gauge
            authority: speed given by the player
        """
        self.drift, self.instability = drift, instability
        self.authority = authority
        self.help = help_
        self.value = self.velocity = 0.0
        self.side = random.choice((-1, 1))  # It falls to this side

    @property
    def zone(self) -> int:
        """0 = safe, 1 = warning, 2 = about to fall"""
        return (abs(self.value) > SAFE) + (abs(self.value) > WARNING)

    def start(self, side: int = 0) -> None:
        """Straight again"""
        self.value = self.velocity = 0.0
        self.side = side or random.choice((-1, 1))

    def rest(self, dt: float) -> None:
        """Nothing happens: back to the middle"""
        self.velocity = 0.0
        self.value -= self.value * min(1.0, 5 * dt)

    def update(self, dt: float, control=0.0, steady=0.0, push=0.0) -> bool:
        """True when the player falls: call `start` after that.

        Args:
            control: lean of the player, from -1 to 1
            steady: 0 to 1, arms spread
            push: speed given by the wind or by something heavy
        """
        value, help_ = self.value, self.help
        if abs(value) > 0.05:
            self.side = 1 if value > 0 else -1
        calm = (1 - 0.35 * steady) * (1 - 0.5 * help_)
        rate = self.side * (self.drift + self.instability * abs(value)) * calm
        rate += push * calm
        helpful = control * value < 0
        rate += control * self.authority * (1 + 0.4 * help_ if helpful else OUTWARDS)
        # An invisible hand, after several falls
        excess = max(abs(value) - 0.6, 0.0)
        rate -= math.copysign(excess, value) * 4 * help_**3
        self.velocity += (rate - self.velocity) * min(1.0, dt / REACTION)
        self.value += self.velocity * dt
        if abs(self.value) >= 1:
            self.value = math.copysign(1.0, self.value)
            self.help = min(1.0, help_ + HELP_STEP)
            return True
        if helpful:
            self.help = max(0.0, help_ - HELP_FADING * dt)
        return False

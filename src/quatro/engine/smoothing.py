import math


class SmoothFollower:
    """Follow a target which is updated irregularly, without any jump in position nor speed.

    This is a critically damped spring: it does not overshoot a fixed target.
    """

    def __init__(self, response_time: float = 0.2):
        """
        :param response_time: Approximate delay to reach the target, in seconds
        """
        self.stiffness = 2.0 / response_time
        self.velocity = 0.0

    def update(self, value: float, target: float, dt: float) -> float:
        """Returns the new value, closer to the target"""
        # Exact solution of the differential equation: stable whatever the frame rate
        decay = math.exp(-self.stiffness * dt)
        offset = value - target
        drift = (self.velocity + self.stiffness * offset) * dt
        self.velocity = (self.velocity - self.stiffness * drift) * decay
        return target + (offset + drift) * decay

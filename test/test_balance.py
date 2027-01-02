"""The balance on a rope or on a rail"""

import random

import pygame
import pytest

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.balance import Balance, balance_control
from quatro.graphics.balance_gauge import BalanceGauge

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def hold(balance, duration, **kwargs):
    """Time of the fall, None without any fall"""
    for step in range(round(duration / DT)):
        if balance.update(DT, **kwargs):
            return step * DT
    return None


def test_slow_fall():
    assert 3 < hold(Balance(), 20) < 9


def test_arms_spread_are_steadier():
    assert hold(Balance(), 30) + 1 < hold(Balance(), 30, steady=1.0)


@pytest.mark.parametrize("side", [-1, 1])
def test_control(side):
    """Leaning to the left moves the needle to the left"""
    balance = Balance()
    hold(balance, 0.5, control=side)
    assert side * balance.value > 0.1


def test_help_after_falls():
    balance = Balance()
    falls = 0
    while hold(balance, 30) is not None:
        balance.start()
        falls += 1
    assert 1 <= falls <= 3


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gesture", ["lean", "arms"])
def test_gestures(side, gesture):
    body = FakeBody()
    motion = BodyMotion(body)
    for frame in range(60):
        if frame == 30:
            if gesture == "lean":
                body.lean = 15 * side
            else:
                body.fly(side)
        body.step(DT)
        motion.update(DT)
    assert side * balance_control(motion) > 0.5


def test_arms_down_do_nothing():
    body = FakeBody()
    body.hands = DOWN
    motion = BodyMotion(body)
    for _ in range(60):
        body.step(DT)
        motion.update(DT)
    assert abs(balance_control(motion)) < 0.05


def test_gauge():
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    gauge = BalanceGauge(0.25)
    for index in range(20):
        gauge.update(0.05, index < 12)
        gauge.draw(screen, (90, 200), index / 9.5 - 1)
    assert gauge.visibility == 0

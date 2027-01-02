"""Gestures of an imaginary player"""

import pytest

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody

DT = 1 / 60


class Player:
    def __init__(self):
        self.body = FakeBody()
        self.motion = BodyMotion(self.body)
        self.flaps = self.jumps = 0
        self.time = 0.0

    def wait(self, duration, move=None):
        for frame in range(round(duration / DT)):
            if move:
                move(frame * DT)
            self.time += DT
            self.body.step(DT)
            self.motion.update(DT)
            self.flaps += self.motion.flapped
            self.jumps += self.motion.jumped


@pytest.fixture
def player():
    player = Player()
    player.wait(2)
    return player


@pytest.mark.parametrize("bank", [-1, 0, 1])
def test_plane(player, bank):
    assert player.motion.spread < 0.1
    player.body.fly(bank)
    player.wait(1.5)
    assert player.motion.spread > 0.9
    assert player.motion.bank == pytest.approx(0.9 * bank, abs=0.12)
    player.body.hands = DOWN
    player.wait(1.5)
    assert player.motion.spread < 0.1 and abs(player.motion.bank) < 0.1


def test_statue(player):
    assert player.motion.movement < 0.05
    player.wait(2, lambda time: player.body.flap(time))
    assert player.motion.movement > 1
    player.body.hands = UP
    player.wait(0.9)
    assert player.motion.movement < 0.1


def test_standing_still(player):
    motion = player.motion
    assert motion.visible and motion.hands_visible
    assert abs(motion.side) < 0.05 and abs(motion.lean) < 0.05
    assert motion.energy < 0.05 and motion.crouch < 0.05
    assert not motion.arms_up and not motion.arms_wide
    assert player.flaps == player.jumps == 0


@pytest.mark.parametrize("side", [-0.8, 0.6])
def test_move_aside(player, side):
    player.body.side = side
    player.wait(1)
    assert player.motion.side == pytest.approx(side, abs=0.1)


@pytest.mark.parametrize("lean", [-20, 20])
def test_lean(player, lean):
    player.body.lean = lean
    player.wait(1)
    assert player.motion.lean == pytest.approx(lean / 20, abs=0.15)


def test_arms(player):
    motion = player.motion
    player.body.hands = UP
    player.wait(0.5)
    assert motion.arms_up and not motion.arms_wide
    for side, (x, y) in enumerate(UP):
        assert motion.hands[side].x == pytest.approx(x, abs=0.05)
        assert motion.hands[side].y == pytest.approx(y, abs=0.05)
    player.body.hands = (DOWN[0], UP[1])
    player.wait(0.5)
    assert motion.is_raised(RIGHT) and not motion.is_raised(LEFT)
    player.body.hands = WIDE
    player.wait(0.5)
    assert motion.arms_wide and not motion.arms_up
    assert player.jumps == 0


def test_flap(player):
    start = player.time
    player.wait(4, lambda _: player.body.flap(player.time - start, 0.8))
    assert 4 <= player.flaps <= 5
    assert player.motion.energy > 0.6
    player.body.hands = DOWN
    player.wait(2)
    assert player.motion.energy < 0.1 and player.jumps == 0


def test_jump_and_crouch(player):
    for _ in range(3):
        player.body.jump = 0.5
        player.wait(0.35)
        player.body.jump = 0.0
        player.wait(0.8)
    assert player.jumps == 3
    player.body.crouch = 0.9
    player.wait(0.6)
    assert player.motion.crouch > 0.8
    player.body.crouch = 0.0
    player.wait(0.6)
    assert player.motion.crouch < 0.1 and player.jumps == 3


def test_player_leaves(player):
    player.body.visible = False
    player.wait(2)
    assert not player.motion.visible and player.motion.energy < 0.05

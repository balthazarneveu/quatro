"""Gestures of an imaginary player"""

import pytest

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.control.pose_style import COOL, SUPER_COOL, get_level, measure_style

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


@pytest.mark.parametrize("legs", [True, False])
@pytest.mark.parametrize("period", [0.45, 0.62, 0.8])
def test_running(player, legs, period):
    """On the spot, even when the legs are out of the image"""
    player.body.legs = legs
    player.wait(0.5)
    assert player.motion.running < 0.05
    player.wait(3, lambda time: player.body.run(time, period))
    assert player.motion.running > (0.6 if legs else 0.35)
    player.body.stop()
    player.wait(2)
    assert player.motion.running < 0.1


def test_arms_alone_are_not_running(player):
    player.body.legs = True
    player.wait(3, lambda time: player.body.flap(time))
    assert player.motion.running < 0.1


def test_one_leg(player):
    player.body.legs = True
    player.wait(0.5)
    assert player.motion.lifted is None
    for side in (LEFT, RIGHT):
        player.body.lifted = [0.0, 0.0]
        player.body.lifted[side] = 0.6
        player.wait(0.5)
        assert player.motion.lifted == side
    player.body.legs = False
    player.wait(1)
    assert player.motion.lifted is None


def test_style(player):
    """Resting is not cool"""

    def level():
        player.wait(0.8)
        return get_level(measure_style(player.motion))

    assert level() == 0
    player.body.hands = UP
    assert level() == COOL
    player.body.hands = ((-0.9, -1.3), (1.5, 0.3))
    assert level() == SUPER_COOL
    player.body.hands, player.body.legs = DOWN, True
    player.body.lifted = [0.0, 0.7]
    assert level() == COOL
    player.body.hands = WIDE
    assert level() == SUPER_COOL
    player.body.hands = (None, None)
    player.body.legs = False
    assert level() == 0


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


@pytest.mark.parametrize("gesture", ["crouch", "bend", "arms"])
def test_dive(player, gesture):
    player.body.hands = WIDE
    player.wait(2)
    assert player.motion.dive < 0.05
    if gesture == "arms":
        player.body.hands = DOWN
    else:
        setattr(player.body, gesture, 0.9)
    player.wait(1)
    assert player.motion.dive > 0.8
    player.body.hands, player.body.crouch, player.body.bend = WIDE, 0.0, 0.0
    player.wait(1.5)
    assert player.motion.dive < 0.1


def test_tilted_arms_do_not_dive(player):
    for bank in (-1, 0.7, 1, 0):
        player.body.fly(bank)
        player.wait(1)
        assert player.motion.dive < 0.1

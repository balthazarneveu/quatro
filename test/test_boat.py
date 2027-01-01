import math
import random

import pygame
import pytest

from quatro.control.camera.lean import compute_lean
from quatro.control.lean_control import LeanControl, steering_from_lean
from quatro.control.properties import WEBCAM
from quatro.games import boat_rescue
from quatro.games.common import SCORE, WIN
from quatro.games.rescue_world import (
    LOST,
    NUM_ANIMALS,
    TOWED,
    WAITING,
    World,
)


def create_body(lean, x=320.0, hips=0.9, shoulders=0.9):
    """Keypoints of somebody leaning, positive to the right"""
    angle = math.radians(lean)
    keypoints = [(0.0, 0.0, 0.0)] * 17
    for index, side, height, confidence in (
        (5, 40, 150, shoulders),
        (6, -40, 150, shoulders),
        (11, 25, 0, hips),
        (12, -25, 0, hips),
    ):
        keypoints[index] = (
            x + side * math.cos(angle) + height * math.sin(angle),
            300 + side * math.sin(angle) - height * math.cos(angle),
            confidence,
        )
    return keypoints


@pytest.mark.parametrize("lean", [-30, -10, 0, 10, 30])
@pytest.mark.parametrize("hips", [0.9, 0.0])  # Visible or not
@pytest.mark.parametrize("x", [100, 500])  # Wherever the player is
def test_lean(lean, hips, x):
    assert compute_lean(create_body(lean, x, hips)) == pytest.approx(lean, abs=0.01)


def test_lean_without_jump_when_hips_appear():
    """The shoulders and the hips never give exactly the same angle"""
    leans = []
    for step in range(101):
        body = create_body(15, hips=step / 100)
        body[11], body[12] = (
            (x + 20, y, confidence) for x, y, confidence in (body[11], body[12])
        )
        leans.append(compute_lean(body))
    assert max(abs(a - b) for a, b in zip(leans, leans[1:])) < 0.5
    assert abs(leans[0] - leans[-1]) > 4


def test_lean_ignores_hips_out_of_the_image():
    body = create_body(15)
    body[11], body[12] = (380, 200, 0.9), (420, 200, 0.9)
    assert compute_lean(body) == pytest.approx(15)


def test_lean_from_the_head():
    body = create_body(15, shoulders=0.1)
    body[3], body[4] = (360, 110, 0.8), (300, 110 - 60 * math.tan(0.2), 0.8)
    assert compute_lean(body) == pytest.approx(math.degrees(0.2))


def test_lean_unknown():
    assert compute_lean(create_body(10, shoulders=0.1)) is None
    assert compute_lean(create_body(80)) is None


def test_steering():
    assert steering_from_lean(None) == 0
    assert steering_from_lean(2) == 0
    assert steering_from_lean(-40) == -1
    assert 0 < steering_from_lean(8) < steering_from_lean(12) < 1
    assert steering_from_lean(5, neutral=5) == 0


@pytest.mark.parametrize("seed", range(25))
def test_simple_player_always_wins(seed):
    """Only follows the arrow, without trying to avoid anything"""
    random.seed(seed)
    world = World()
    while not world.finished and world.time < 300:
        world.update(1 / 30, world.target_angle() / 25)
    assert world.finished


@pytest.mark.parametrize("steering", [-1, 0, 0.3])
def test_boat_stays_in_the_world(steering):
    random.seed(1)
    world = World()
    for _ in range(30 * 120):
        world.update(1 / 30, steering)
        assert math.hypot(world.boat.x, world.boat.z) < 320


def test_shark_makes_only_the_last_animal_leave():
    random.seed(0)
    world = World()
    for animal in world.animals[:3]:
        animal.state = TOWED
        world.towed.append(animal)
        animal.x, animal.z = world.boat.x, world.boat.z
    for shark in world.sharks:
        shark.x, shark.z = world.boat.x, world.boat.z
    events = world.update(1 / 60, 0)
    assert events == [(LOST, world.animals[2])]
    assert world.animals[2].state == WAITING and len(world.towed) == 2
    assert world.update(1 / 60, 0) == []


class FakeBody:
    """Leans towards the target, with a camera which is not straight"""

    TILT = 4.0
    world = None
    released = False
    current_marker = None
    current_lean = TILT

    def process_webcam(self):
        if self.world is not None:
            lean = self.world.target_angle()
            self.current_lean = self.TILT + min(max(lean, -20), 20)
        if self.world is not None and self.world.time == 0:
            self.current_lean = self.TILT  # Straight during the calibration

    def release_resources(self):
        self.released = True


class FakeClock:
    def tick(self, _fps=0):
        return 1000 / 60


def test_win_by_leaning(monkeypatch):
    random.seed(2)
    body = FakeBody()

    def create_world(**kwargs):
        body.world = World(**kwargs)
        return body.world

    monkeypatch.setattr(pygame.time, "Clock", FakeClock)
    monkeypatch.setattr(boat_rescue, "World", create_world)
    monkeypatch.setattr(boat_rescue, "create_camera_controller", lambda **_: body)
    context = boat_rescue.launch_boat_rescue(
        (180, 320), audio=False, controller=(WEBCAM,)
    )
    assert context[WIN] and context[SCORE] == NUM_ANIMALS and body.released


def test_boat_stops_when_the_player_leaves():
    body = FakeBody()
    control = LeanControl(body)
    for _ in range(150):
        control.update(1 / 60)
    assert control.ready and control.neutral == pytest.approx(body.TILT)
    assert control.steering == 0
    body.current_lean = None
    for _ in range(120):
        control.update(1 / 60)
    assert not control.player_visible
    body.current_lean = body.TILT + 30
    for _ in range(60):
        control.update(1 / 60)
    assert control.player_visible and control.steering > 0.9

import math
import random

import pygame
import pytest

from quatro.control.camera.fake import UP, FakeBody as Player
from quatro.control.camera.lean import compute_hands_tilt
from quatro.control.lean_control import steering_from_hands, steering_from_lean
from quatro.control.properties import WEBCAM
from quatro.games import moto_race
from quatro.games.common import WIN
from quatro.games.moto_track import (
    COIN,
    COINS_FOR_TURBO,
    CRASH,
    LANES,
    MAX_X,
    TURBO,
    Car,
    Race,
)


def create_hands(angle, distance=120, confidence=0.9):
    """Hands on handlebars. Positive angle: the right of the screen is lower"""
    dx = distance / 2 * math.cos(math.radians(angle))
    dy = distance / 2 * math.sin(math.radians(angle))
    keypoints = [(0.0, 0.0, 0.0)] * 17
    keypoints[5], keypoints[6] = (280, 200, 0.9), (360, 200, 0.9)
    keypoints[9] = (320 - dx, 300 - dy, confidence)
    keypoints[10] = (320 + dx, 300 + dy, confidence)
    return keypoints


@pytest.mark.parametrize("angle", [-50, -20, 0, 20, 50])
def test_hands_tilt(angle):
    assert compute_hands_tilt(create_hands(angle)) == pytest.approx((angle, 1.0))


def test_hands_not_reliable():
    assert compute_hands_tilt(create_hands(20, confidence=0.1)) is None
    assert compute_hands_tilt(create_hands(20, distance=15))[1] == 0
    assert 0 < compute_hands_tilt(create_hands(20, confidence=0.5))[1] < 1


def test_steering_from_hands():
    straight = (0.0, 1.0)
    assert steering_from_hands(straight, 0) == 0
    assert steering_from_hands((-60, 1.0), 0) == -1
    hands_only = steering_from_hands((25, 1.0), 0)
    assert 0.3 < hands_only < 0.7
    # The trunk amplifies, but is not enough to turn a lot by itself
    assert hands_only < steering_from_hands((25, 1.0), 15) < hands_only + 0.2
    assert steering_from_hands(straight, 40) == pytest.approx(0.3)
    # Hands not visible: the trunk is used alone, more gently than in the boat game
    assert 0 < steering_from_hands(None, 12) < steering_from_lean(12)
    assert steering_from_hands((60, 0.0), 12) == steering_from_hands(None, 12)
    assert steering_from_hands(None, None) == 0


def drive(race):
    """Go to the lane with the fewest cars"""

    def danger(lane):
        gaps = [c.position - race.position for c in race.cars if abs(c.x - lane) < 5]
        cars = sum(9 * (1 - gap / 130) for gap in gaps if -6 < gap < 130)
        return cars + abs(lane - race.x) / 50

    return (min(LANES, key=danger) - race.x) * 0.15


@pytest.mark.parametrize("seed", range(10))
def test_race_can_be_won(seed):
    random.seed(seed)
    race = Race()
    while not race.over:
        race.update(1 / 30, drive(race))
        assert abs(race.x) <= MAX_X
    assert race.finished and race.time_left > 5


def test_steering_is_better_than_doing_nothing():
    def total_time(steering):
        total = 0
        for seed in range(10):
            random.seed(seed)
            race = Race()
            while not race.over:
                race.update(1 / 30, steering(race))
            total += race.time + (30 if race.lost else 0)
        return total

    assert total_time(drive) < 0.95 * total_time(lambda race: 0)


def test_crash_once_then_safe():
    race = Race()
    race.speed = 72.0
    race.cars = [Car(race.position + 3, race.x, 0), Car(race.position + 4, race.x, 0)]
    assert race.update(1 / 60, 0) == [CRASH]
    assert race.speed < 40
    assert race.update(1 / 60, 0) == []


def test_coins_give_a_turbo():
    race = Race()
    race.cars = []
    race.speed = 100.0
    race.coin_positions = [(10.0 + i, 0.0) for i in range(COINS_FOR_TURBO)]
    events = []
    for _ in range(30):
        events += race.update(1 / 60, 0)
    assert events.count(COIN) == COINS_FOR_TURBO and events.count(TURBO) == 1
    assert race.turbo > 0 and race.coins == 0


def test_does_not_move_before_the_start():
    race = Race()
    for _ in range(60):
        race.update(1 / 60, 1.0, racing=False)
    assert race.position == 0 and race.x == 0 and race.time == 0


class FakeClock:
    def tick(self, _fps=0):
        return 1000 / 30


def test_win_by_leaning(monkeypatch):
    random.seed(1)

    class FakeBody:
        race = None
        released = False
        current_marker = None
        current_lean = 0.0
        current_hands = (0.0, 1.0)

        def process_webcam(self):
            # Both arms up: the motorcyclist in the middle
            player.step(1 / 30)
            self.last_keypoints = player.last_keypoints
            if self.race is not None and self.race.time > 0:
                tilt = 45 * min(max(drive(self.race), -1), 1)
                self.current_hands = (tilt, 1.0)

        def release_resources(self):
            self.released = True

    player = Player()
    player.hands = UP
    body = FakeBody()

    def create_race():
        body.race = Race()
        return body.race

    monkeypatch.setattr(pygame.time, "Clock", FakeClock)
    monkeypatch.setattr(moto_race, "Race", create_race)
    monkeypatch.setattr(moto_race, "create_camera_controller", lambda **_: body)
    context = moto_race.launch_moto_race((180, 320), audio=False, controller=(WEBCAM,))
    assert context[WIN] and body.released

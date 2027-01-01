import random

import pygame
import pytest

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


def test_doing_nothing_is_not_enough():
    won = 0
    for seed in range(10):
        random.seed(seed)
        race = Race()
        while not race.over:
            race.update(1 / 30, 0)
        won += race.finished
    assert won <= 1


def test_crash_once_then_safe():
    race = Race()
    race.speed = 100.0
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
        current_lean = 0.0

        def process_webcam(self):
            if self.race is not None and self.race.time > 0:
                self.current_lean = 20 * min(max(drive(self.race), -1), 1)

        def release_resources(self):
            self.released = True

    body = FakeBody()

    def create_race():
        body.race = Race()
        return body.race

    monkeypatch.setattr(pygame.time, "Clock", FakeClock)
    monkeypatch.setattr(moto_race, "Race", create_race)
    monkeypatch.setattr(moto_race, "create_camera_controller", lambda: body)
    context = moto_race.launch_moto_race((180, 320), audio=False, controller=(WEBCAM,))
    assert context[WIN] and body.released

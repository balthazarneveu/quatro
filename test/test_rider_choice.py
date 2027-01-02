"""Choosing a character with the arms, before the races"""

import random

import pygame
import pytest

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.moto_race import MotoScene
from quatro.games.rider_choice import AUTO_DELAY, LAST, MIDDLE, RiderChoice, read_choice
from quatro.games.scooter import RIDERS, ScooterScene
from quatro.graphics.animation.race_sprites import FOX

DT = 1 / 30
LEFT_UP, RIGHT_UP = (UP[0], DOWN[1]), (DOWN[0], UP[1])


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


@pytest.fixture
def screen():
    pygame.init()
    return pygame.display.set_mode((180, 320))


class Player:
    def __init__(self, screen, prepare=lambda index: None):
        self.body = FakeBody()
        self.motion = BodyMotion(self.body)
        pictures = [pygame.Surface((60, 90), pygame.SRCALPHA) for _ in range(3)]
        for picture in pictures:
            picture.fill((255, 0, 0))
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
        target = (90, 250, 80)
        self.choice = RiderChoice(screen, pictures, colors, prepare, lambda: target)

    def wait(self, duration, draw=False):
        for _ in range(round(duration / DT)):
            self.body.step(DT)
            self.motion.update(DT)
            self.choice.update(DT, self.motion)
            if draw:
                self.choice.draw(lambda: None)


@pytest.mark.parametrize(
    "hands, index",
    [
        (DOWN, None),
        (LEFT_UP, 0),
        (UP, MIDDLE),
        (RIGHT_UP, LAST),
        ((WIDE[0], DOWN[1]), 0),  # Pointing at it
        (WIDE, MIDDLE),
    ],
)
def test_gestures(screen, hands, index):
    player = Player(screen)
    player.body.hands = hands
    player.wait(0.5)
    assert read_choice(player.motion) == index
    player.wait(1.5)
    assert player.choice.chosen == index


def test_second_arm_is_late(screen):
    """Both arms never go up at the same time"""
    player = Player(screen)
    player.body.hands = LEFT_UP
    player.wait(0.5)
    player.body.hands = UP
    player.wait(1.5)
    assert player.choice.chosen == MIDDLE


def test_short_gesture_is_ignored(screen):
    player = Player(screen)
    player.body.hands = LEFT_UP
    player.wait(0.4)
    player.body.hands = DOWN
    player.wait(3)
    assert player.choice.chosen is None


def test_waits_for_somebody(screen):
    player = Player(screen)
    player.body.visible = False
    player.wait(2 * AUTO_DELAY, draw=True)
    assert player.choice.chosen is None
    player.body.visible = True  # Somebody who does not know what to do
    player.wait(AUTO_DELAY + 1)
    assert player.choice.chosen == MIDDLE
    player.wait(3, draw=True)
    assert player.choice.done


def test_calibration(screen):
    """Not in the middle, not straight. Raising the arms does not change anything"""
    player = Player(screen)
    player.body.side, player.body.lean = 0.3, 5.0
    player.wait(1.5)
    assert player.motion.side > 0.2
    place = player.choice.calibration.place
    player.body.hands, player.body.side = RIGHT_UP, 0.45
    player.wait(2)
    assert player.choice.calibration.place == pytest.approx(place, abs=0.05)
    assert player.choice.calibration.lean == pytest.approx(5.0, abs=1.5)
    player.body.hands, player.body.side = DOWN, 0.3
    player.wait(2)
    assert player.choice.done
    assert player.motion.side == pytest.approx(0, abs=0.06)
    # Somebody else
    player.body.visible = False
    player.wait(3)
    player.body.visible = True
    player.wait(2)
    assert player.motion.side > 0.2


def test_too_close(screen):
    player = Player(screen)
    player.body.hands = (None, None)
    player.wait(3)
    assert not player.choice.too_close
    player.wait(2, draw=True)
    assert player.choice.too_close


@pytest.mark.parametrize("x, index", [(20, 0), (95, 1), (170, 2)])
def test_touch(screen, x, index):
    prepared = []
    player = Player(screen, prepared.append)
    player.choice.touch((x, 290))  # On the floor
    assert player.choice.chosen is None
    player.choice.touch((x, 130))
    player.choice.touch((90, 130))  # Too late
    player.wait(3, draw=True)
    assert player.choice.done and prepared == [index]


def test_error_while_loading(screen):
    """The adventure catches it, and goes on with another world"""

    def fail(index):
        raise ValueError

    player = Player(screen, fail)
    player.choice.choose(0)
    with pytest.raises(ValueError):
        player.wait(3)


def start(scene_class, screen, index):
    body = FakeBody()
    scene = scene_class(screen, body, short=True)
    scene.choice.autopilot_choice = index
    for step in range(300):
        scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if scene.choice.chosen is not None:
            scene.choice._loader.join()
        if step % 10 == 0 or scene.choice.reveal:
            scene.draw()
        if scene.choice.done:
            break
    assert scene.choice.done and scene.choice.chosen == index
    return scene, body


@pytest.mark.parametrize("index", range(3))
def test_scooter_riders(screen, index):
    scene, _ = start(ScooterScene, screen, index)
    assert scene.play_time == 0
    assert sorted(scene.kinds) == [0, 1, 2, 3]  # Four different animals
    assert scene.kinds[0] == scene.podium.player == RIDERS[index]
    assert (FOX in scene.kinds[1:]) == (index > 0)


@pytest.mark.parametrize("index", range(3))
def test_moto_riders(screen, index):
    scene, body = start(MotoScene, screen, index)
    assert scene.control.ready and scene.race.time == 0
    for _ in range(90):
        scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
    assert scene.race.speed > 20

"""The older games are shorter inside the adventure"""

import random
from collections import defaultdict

import pygame
import pytest

from quatro.games.moto_race import MotoScene
from quatro.games.pose_train import TrainScene
from quatro.sound.sound import toggle_audio

DT = 1 / 30


@pytest.mark.parametrize(
    "scene_class, keys, limit",
    [(TrainScene, {pygame.K_SPACE: True}, 75), (MotoScene, {}, 110)],
)
def test_leaves_early(scene_class, keys, limit):
    random.seed(1)
    pygame.init()
    toggle_audio(False)
    scene = scene_class(pygame.display.set_mode((180, 320)), short=True)
    keys = defaultdict(bool, keys)
    if hasattr(scene, "choice"):  # It waits for somebody to choose a character
        scene.choice.choose(0)
        scene.choice._loader.join()  # The simulation is faster than the loading
    duration = 0.0
    while not scene.finished:
        scene.update(DT, keys)
        duration += DT
        assert duration < limit
    scene.draw()
    toggle_audio(True)
    assert scene.won and duration > 25

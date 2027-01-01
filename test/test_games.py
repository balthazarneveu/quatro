"""Play the games without display, as fast as possible."""

import random

import pygame
import pytest

from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.games import boat_rescue, moto_race, running_bunny, thirsty_lion
from quatro.games.common import DIFFICULTY, HARD, MAX_SCORE_WIN, SCORE, WIN
from quatro.system.quit import QUIT

RESOLUTION = (180, 320)


class FakeClock:
    """60 fps simulated clock. Quits the game after max_frames."""

    max_frames = 400

    def __init__(self):
        self.frames = 0

    def tick(self, _fps=0):
        self.frames += 1
        if self.frames == self.max_frames:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        return 1000 / 60


@pytest.fixture(autouse=True)
def fast_clock(monkeypatch):
    random.seed(0)
    monkeypatch.setattr(pygame.time, "Clock", FakeClock)


@pytest.mark.parametrize(
    "launch",
    [
        thirsty_lion.launch_thirsty_lion,
        running_bunny.launch_running_bunny,
        boat_rescue.launch_boat_rescue,
        moto_race.launch_moto_race,
    ],
)
def test_play_until_quit(launch):
    config = {MAX_SCORE_WIN: 10, DIFFICULTY: HARD}
    context = launch(RESOLUTION, debug=True, audio=False, game_config=config)
    assert context[QUIT] and not context[WIN]


@pytest.mark.parametrize(
    "game, launch",
    [
        (thirsty_lion, thirsty_lion.launch_thirsty_lion),
        (running_bunny, running_bunny.launch_running_bunny),
    ],
)
def test_win_plays_sounds_once(monkeypatch, game, launch):
    sounds = []
    monkeypatch.setattr(game, "play_sound", lambda name, loop=0: sounds.append(name))
    monkeypatch.setattr(game, "handle_collisions", lambda *args, **kwargs: 10)
    monkeypatch.setattr(FakeClock, "max_frames", 2000)
    context = launch(RESOLUTION, audio=False)
    assert context[WIN] and context[SCORE] == 10 and not context[QUIT]
    assert sounds.count("roars") <= 1


@pytest.mark.parametrize("controller", [(WEBCAM,), (KEYBOARD, WEBCAM)])
def test_lion_follows_the_camera(monkeypatch, controller):
    class FakeBodyControl:
        current_position = 0.75
        released = False

        def process_webcam(self):
            pass

        def release_resources(self):
            self.released = True

    players = []

    class SpyLion(thirsty_lion.Lion):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            players.append(self)

    body_control = FakeBodyControl()
    monkeypatch.setattr(thirsty_lion, "create_camera_controller", lambda: body_control)
    monkeypatch.setattr(thirsty_lion, "Lion", SpyLion)
    thirsty_lion.launch_thirsty_lion(RESOLUTION, audio=False, controller=controller)
    assert players[0].x == pytest.approx(0.25 * 1.3 * thirsty_lion.TRACK_WIDTH)
    assert body_control.released


def test_bunny_tumbles_and_loses_a_single_carrot():
    screen = pygame.display.set_mode(RESOLUTION)
    camera = running_bunny.create_camera(screen)
    player = running_bunny.Bunny(0.0, 10.0, 50.0, size=5.0, camera=camera)
    player.draw(screen)
    particles = running_bunny.Particles()
    tracks = running_bunny.create_moving_elements(camera, difficulty=0)[:2]
    for track in tracks:
        for obstacle in track.elements:
            obstacle.z = player.z
            obstacle.x += player.x - obstacle.lateral_position
    score = running_bunny.handle_collisions(player, tracks, particles, 5)
    assert score == 4 and player.invincible
    for _ in range(130):
        player.draw(screen, dt=1 / 60)
    assert not player.invincible


def test_golden_carrot(monkeypatch):
    monkeypatch.setattr(running_bunny, "GOLDEN_PROBABILITY", 1.0)
    screen = pygame.display.set_mode(RESOLUTION)
    camera = running_bunny.create_camera(screen)
    player = running_bunny.Bunny(0.0, 10.0, 50.0, size=5.0, camera=camera)
    player.draw(screen)
    track = running_bunny.create_moving_elements(camera, difficulty=0)[2]
    carrot = track.elements[0]
    carrot.on_recycle()
    carrot.x, carrot.z = player.x, player.z
    track.elements = [carrot]
    carrot.draw(screen)
    particles = running_bunny.Particles()
    assert running_bunny.handle_collisions(player, [track], particles, 2) == 5


def test_lion_does_not_turn_because_of_camera_noise():
    screen = pygame.display.set_mode(RESOLUTION)
    camera = running_bunny.create_camera(screen)
    lion = thirsty_lion.Lion(0.0, 0.0, 50.0, size=3.0, camera=camera)
    for frame in range(60):
        lion.x += 0.01 if (frame // 15) % 2 == 0 else -0.01
        lion.draw(screen)
        assert not lion.facing_right
    for _ in range(10):
        lion.x += 0.2
        lion.draw(screen)
    assert lion.facing_right

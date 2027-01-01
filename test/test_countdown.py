"""3, 2, 1, PARTEZ !"""

import pygame
import pytest

from quatro.graphics import countdown as module
from quatro.graphics.countdown import (
    COUNT,
    GO_DURATION,
    STEP_DURATION,
    Countdown,
    create_picture_lights,
    create_railway_signal,
    create_traffic_light,
    draw_loading,
)

DT = 1 / 60


def create_pictures(screen):
    picture = pygame.Surface((40, 60), pygame.SRCALPHA)
    pygame.draw.circle(picture, (255, 120, 0), (20, 30), 15)
    return create_picture_lights(screen, [picture] * 3)


@pytest.fixture
def screen():
    pygame.init()
    return pygame.display.set_mode((180, 320))


@pytest.fixture
def sounds(monkeypatch):
    played = []
    monkeypatch.setattr(module, "play_sound", played.append)
    return played


def run(countdown, duration, **options):
    for _ in range(round(duration / DT)):
        countdown.update(DT, **options)
        countdown.draw("TIENS-TOI\nDROIT !")


@pytest.mark.parametrize(
    "create", [create_traffic_light, create_railway_signal, create_pictures]
)
def test_count_then_go(screen, sounds, create):
    lights = create(screen)
    draw_loading(screen, lights)
    countdown = Countdown(screen, lights)
    run(countdown, COUNT * STEP_DURATION - 0.1)
    assert countdown.running and sounds == ["count"] * COUNT
    run(countdown, 0.3)
    assert not countdown.running and countdown.visible
    run(countdown, GO_DURATION)
    assert not countdown.visible and sounds == ["count"] * COUNT + ["count_go"]
    countdown.restart()
    assert countdown.running


def test_waits_for_the_player(screen, sounds):
    countdown = Countdown(screen, create_traffic_light(screen))
    run(countdown, 5, active=False)
    assert countdown.step == -1 and not sounds
    run(countdown, 5, ready=False)
    assert countdown.step == COUNT - 1 and countdown.running
    countdown.update(DT)
    assert not countdown.running


def test_green_light_only_at_the_end(screen, sounds):
    lights = create_traffic_light(screen)
    x, y = lights.centers[2]
    greens = []
    for step in range(COUNT + 1):
        screen.fill((0, 0, 0))
        lights.draw(screen, step)
        greens.append(screen.get_at((round(x), round(y)))[1] > 200)
    assert greens == [False] * COUNT + [True]

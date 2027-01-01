"""Pictures showing what to do, without any text"""

import pygame
import pytest

from quatro.control.hands_control import HandsControl
from quatro.games.fruit_ninja import DRAWINGS, FruitView, choose_hint
from quatro.games.fruit_world import HEIGHT, FruitWorld
from quatro.graphics import pictograms


@pytest.fixture
def screen():
    pygame.init()
    return pygame.display.set_mode((180, 320))


@pytest.mark.parametrize("name", pictograms._DRAWINGS)
def test_draw(screen, name):
    images = [pictograms.create_pictogram(name, frame, 60) for frame in range(0, 48, 6)]
    assert {image.get_size() for image in images} == {(60, 60)}
    different = {pygame.image.tobytes(image, "RGBA") for image in images}
    assert len(different) > 1 or name == pictograms.HOLD_HANDLEBARS
    pictograms.draw_pictogram(screen, name)
    assert screen.get_at((90, 256))[:3] != (0, 0, 0)


def test_slice_demo(screen):
    """The hand moves over the watermelon until it's sliced"""
    world, view = FruitWorld(720), FruitView(screen)
    hint = choose_hint(world, HandsControl((world.width, HEIGHT)))
    assert hint == "slice_watermelon" and hint not in DRAWINGS
    pictures = set()
    for duo in (False, True):
        for view.time in (0.2, 0.5, 0.9, 1.5):
            screen.fill((0, 0, 0))
            view.draw_slice_demo(world, duo)
            pictures.add(pygame.image.tobytes(screen, "RGB"))
    assert len(pictures) > 6
    world.started = True
    assert choose_hint(world, HandsControl((world.width, HEIGHT))) is None

"""The chain of worlds, with an imaginary player and very simple worlds"""

import random

import pygame
import pytest

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.engine.scene import Scene
from quatro.games import adventure as module
from quatro.games.adventure import (
    CHOOSE,
    FINALE,
    MENU,
    PICTURES,
    PLAY,
    Adventure,
    choose_doors,
    choose_trip,
)
from quatro.games.menu import DUO_Y, TILE_SIZE, Menu, split_rows
from quatro.games.worlds import WORLDS
from quatro.sound.sound import toggle_audio

DT = 1 / 30
WORLD_NAMES = ("moto", "turtle", "frog")


class TinyWorld(Scene):
    created = []
    duration = 1.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.time = 0.0
        self.created.append(self)

    def update(self, dt, keys=None):
        self.time += dt
        self.finished = self.time > self.duration

    def draw(self):
        self.screen.fill((0, 200, 0))


class BrokenWorld(TinyWorld):
    def __init__(self, *args, **kwargs):
        raise ValueError("Broken")


class Game:
    def __init__(self, worlds=WORLD_NAMES, choice="adventure"):
        self.body = FakeBody()
        screen = pygame.display.set_mode((180, 320))
        self.adventure = Adventure(screen, lambda: self.body, False, worlds)
        self.time = 0.0
        if choice == "adventure":
            self.adventure.touch(self.adventure.menu.portal)
        elif choice:
            self.adventure.touch(self.adventure.menu.centers[choice])

    def play(self, until, limit=60.0, act=None):
        """until: phase"""
        adventure, start = self.adventure, self.time
        while adventure.phase != until and not adventure.finished:
            self.time += DT
            assert self.time < start + limit
            if act:
                act(self.body)
            self.body.step(DT)
            if adventure.loader is not None:
                adventure.loader.join()
            adventure.update(DT)
            if round(self.time / DT) % 5 == 0:
                adventure.draw()


def raise_hand(side):
    def act(body):
        body.hands = (UP[0], DOWN[1]) if side == 0 else (DOWN[0], UP[1])

    return act


@pytest.fixture(autouse=True)
def tiny_worlds(monkeypatch):
    random.seed(0)
    pygame.init()
    toggle_audio(False)
    TinyWorld.created = []
    TinyWorld.duration = 1.0
    monkeypatch.setattr("quatro.games.worlds.World.load_class", lambda _: TinyWorld)
    yield
    toggle_audio(True)


def test_visit_all_the_worlds():
    game = Game()
    adventure = game.adventure
    game.play(FINALE, 120, raise_hand(1))
    assert sorted(adventure.visited) == sorted(WORLD_NAMES)
    game.play(MENU, 60, raise_hand(1))
    assert adventure.won and not adventure.finished
    assert sorted(adventure.remaining) == sorted(WORLD_NAMES)  # Ready to start again
    scenes = TinyWorld.created
    assert len(scenes) == 3 and adventure.score == 3
    assert all(scene.short and scene.body_control is game.body for scene in scenes)
    assert not any(scene.countdown.running for scene in scenes)
    adventure.release()
    assert game.body.released


@pytest.mark.parametrize("side", [0, 1])
def test_choose_with_the_hand(side):
    game = Game()
    game.play(CHOOSE)
    doors = list(game.adventure.doors)
    game.play(PLAY, 9, raise_hand(side))
    assert game.adventure.world == doors[side]


def test_choose_by_moving():
    game = Game()
    game.play(CHOOSE)
    doors = list(game.adventure.doors)
    game.body.side = -0.8
    game.play(PLAY, 9)
    assert game.adventure.world == doors[0]


def test_the_star_chooses_when_nobody_moves():
    game = Game()
    game.play(PLAY, 20)
    assert game.adventure.world in WORLD_NAMES


def test_wait_for_the_player():
    game = Game()
    game.play(CHOOSE)
    game.body.visible = False
    with pytest.raises(AssertionError):
        game.play(PLAY, 30)
    assert game.adventure.phase == CHOOSE


def test_broken_world_is_skipped(monkeypatch, capsys):
    classes = iter([BrokenWorld, TinyWorld, TinyWorld])
    monkeypatch.setattr("quatro.games.worlds.World.load_class", lambda _: next(classes))
    game = Game()
    game.play(FINALE, 120)
    assert len(game.adventure.visited) == 2
    assert "Broken" in capsys.readouterr().err


def test_endless_world_is_left(monkeypatch):
    monkeypatch.setattr(module, "MAX_WORLD_TIME", 3.0)
    TinyWorld.duration = 1000.0
    game = Game(("moto",))
    game.play(FINALE, 40)
    assert game.adventure.visited == ["moto"]


def test_physical_and_quiet_worlds_alternate():
    for _ in range(20):
        first, second = choose_doors(list(WORLDS))
        assert WORLDS[first].active != WORLDS[second].active
    assert choose_doors(["moto"]) == ["moto"]
    assert set(choose_doors(["moto", "bunny"])) == {"moto", "bunny"}


def test_single_world():
    game = Game(choice="frog")
    adventure = game.adventure
    game.play(PLAY, 10)
    assert adventure.world == "frog" and not TinyWorld.created[0].short
    game.play(MENU, 10)
    adventure.touch(adventure.menu.centers["moto"])
    game.play(PLAY, 10)
    assert adventure.world == "moto"
    assert adventure.scene.body_control is game.body


def test_every_world_can_be_chosen():
    """Even the ones which are not in the next trip"""
    names = [name for name in WORLDS if (PICTURES / f"{name}.png").exists()]
    game = Game(names, choice=None)
    adventure = game.adventure
    for name in names:
        adventure.touch(adventure.menu.centers[name])
        game.play(PLAY, 10)
        assert adventure.world == name
        game.play(MENU, 10)


def test_menu_waits():
    game = Game(choice=None)
    adventure = game.adventure
    adventure.touch((1, 1))
    for _ in range(300):
        adventure.update(DT)
    adventure.draw()
    assert adventure.phase == MENU


@pytest.mark.parametrize("phase", [CHOOSE, "fly", "open", PLAY, "gather", FINALE])
def test_home_button(phase):
    TinyWorld.duration = 1.0 if phase in ("gather", FINALE) else 1000.0
    game = Game(("moto",) if phase == "gather" else WORLD_NAMES)
    game.play(phase, 120, raise_hand(1))
    game.adventure.touch(game.adventure.home.center)
    game.play(MENU, 6)
    assert not game.adventure.leaving and game.adventure.scene is None


def test_a_broken_world_goes_back_to_the_menu(monkeypatch):
    monkeypatch.setattr("quatro.games.worlds.World.load_class", lambda _: BrokenWorld)
    game = Game(choice="moto")
    game.play("fly")
    game.play(MENU, 10)


def test_trip():
    """The worlds of the previous trip are not chosen again"""
    first = choose_trip(list(WORLDS), {})
    assert len(set(first)) == 8
    assert 3 <= sum(WORLDS[name].active for name in first) <= 5
    second = choose_trip(list(WORLDS), dict.fromkeys(first, 1))
    assert len(set(second)) == 8 and len(set(first) & set(second)) <= 2


@pytest.mark.parametrize("method", ["update", "draw"])
@pytest.mark.parametrize("choice, phase", [("moto", MENU), ("adventure", CHOOSE)])
def test_a_crash_does_not_stop_everything(monkeypatch, method, choice, phase):
    def crash(*args):
        raise pygame.error("Crash")

    TinyWorld.duration = 1000.0
    game = Game(choice=choice)
    game.play(PLAY, 30, raise_hand(1))
    monkeypatch.setattr(TinyWorld, method, crash)
    game.play(phase, 3)
    assert game.adventure.scene is None


def test_rows():
    grid = 7 * [6]
    expected = (17, [5, 4, 5, 3]), (23, [5, 4, 5, 4, 5]), (42, grid), (44, [*grid, 2])
    for count, sizes in expected:
        rows = split_rows([str(index) for index in range(count)])
        assert [len(row) for row in rows] == sizes


def test_sections():
    """The games for two people are below all the other ones"""
    pygame.init()
    pygame.display.set_mode((720, 1280))
    pictures = {name: pygame.Surface((TILE_SIZE, TILE_SIZE)) for name in WORLDS}
    menu = Menu((720, 1280), pictures)
    assert set(menu.duos) == {"fruit", "fireflies", "snow", "pizza", "paint"}
    for name, center in menu.centers.items():
        assert menu.find(center) == name
        assert (center.y == DUO_Y) == (name in menu.duos)
        assert center.y == DUO_Y or center.y < DUO_Y - 1.2 * TILE_SIZE
        assert all(
            center.distance_to(other) > TILE_SIZE + 10
            for key, other in menu.centers.items()
            if key != name
        )
    menu.update(5)
    menu.draw(pygame.display.get_surface())


def test_quit_while_loading():
    game = Game()
    game.adventure.release()
    assert game.body.released

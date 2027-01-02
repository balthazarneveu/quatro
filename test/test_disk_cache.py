"""Images kept on the disk"""

import pygame
import pytest

from quatro.system import disk_cache


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    pygame.init()
    pygame.display.set_mode((64, 64))
    monkeypatch.setattr(disk_cache, "FOLDER", tmp_path / "quatro")
    monkeypatch.setattr(disk_cache, "saving", True)
    return tmp_path / "quatro"


def create_images():
    sprite = pygame.Surface((9, 7), pygame.SRCALPHA)
    sprite.fill((10, 20, 30, 40))
    solid = pygame.Surface((5, 3)).convert()
    solid.fill((200, 100, 50))
    solid.set_colorkey((1, 2, 3), pygame.RLEACCEL)
    solid.set_alpha(120)
    return {"sprite": sprite, "again": sprite, "solid": solid}


def test_same_images():
    created = disk_cache.cached("images", create_images)
    found = disk_cache.cached("images", lambda: pytest.fail("Created twice"))
    assert found["sprite"] is found["again"]
    for name, image in created.items():
        assert found[name].get_size() == image.get_size()
        assert found[name].get_at((2, 2)) == image.get_at((2, 2))
        assert found[name].get_alpha() == image.get_alpha()
        assert found[name].get_colorkey() == image.get_colorkey()


def test_damaged_file(folder):
    disk_cache.cached("numbers", lambda: [1, 2])
    (path,) = folder.rglob("*.pickle")
    path.write_bytes(b"oops")
    assert disk_cache.cached("numbers", lambda: [3]) == [3]
    assert disk_cache.cached("numbers", lambda: [4]) == [3]


def test_only_saved_when_playing(folder, monkeypatch):
    monkeypatch.setattr(disk_cache, "saving", False)
    disk_cache.cached("numbers", lambda: [1])
    assert not folder.exists()


def test_old_versions_are_forgotten(folder, monkeypatch):
    disk_cache.cached("numbers", lambda: [1])
    monkeypatch.setattr(disk_cache, "get_version", lambda: "new")
    assert disk_cache.cached("numbers", lambda: [2]) == [2]
    assert [path.name for path in folder.iterdir()] == ["new"]


def test_attributes():
    class Owner:
        def __init__(self, value):
            self.value = value
            disk_cache.remember(self, self._load_things, 2)

        def _load_things(self):
            self.things = [self.value]

    assert Owner(1).things == [1]
    assert Owner(5).things == [1] and Owner(5).value == 5

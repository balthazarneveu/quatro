import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pygame
import pytest

from quatro.control.camera.fake import UP, FakeBody
from quatro.games.adventure import Adventure
from quatro.sound import sound
from quatro.system import session_log
from quatro.system.session_log import SessionLog

SCRIPT = Path(__file__).parent.parent / "script" / "analyse_sessions.py"
DT = 1 / 30


@pytest.fixture(name="screen")
def fixture_screen():
    pygame.init()
    yield pygame.display.set_mode((360, 640))
    sound.listeners.clear()


def play(screen, folder, seconds=14):
    """The world of the roofs, with the arms up after a while"""
    body = FakeBody()
    adventure = Adventure(screen, lambda: body, worlds=["roofs"])
    adventure.chosen = "roofs"
    adventure._enter("arrive")
    log = SessionLog(folder)
    playing = 0.0
    while playing < seconds:
        if adventure.loader is not None:
            adventure.loader.join()
        body.hands = UP if playing > 2 else body.hands
        body.step(DT)
        pygame.event.pump()
        adventure.update(DT)
        log.update(adventure, DT)
        playing += DT * (adventure.phase == "play")
    log.close()
    return log


def test_diary_and_summary(screen, tmp_path, capsys):
    log = play(screen, tmp_path)
    lines = [json.loads(x) for x in log.path.read_text(encoding="utf-8").splitlines()]
    assert not [x for x in lines if "error" in x]
    assert any(x.get("phase") == "play" and x["world"] == "roofs" for x in lines)
    assert any(x.get("hint") == "arms_up" for x in lines)
    assert any(x.get("on") == "left_up" for x in lines)
    assert any("event" in x for x in lines) and any("sound" in x for x in lines)
    assert any("change" in x for x in lines)
    assert all(len(x["points"]) == 17 for x in lines if "points" in x)
    assert log.path.stat().st_size / lines[-1]["t"] < 4000  # bytes / s
    spec = importlib.util.spec_from_file_location("analyse_sessions", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    for game in script.split_games(lines):
        script.describe(*game)
    output = capsys.readouterr().out
    assert "roofs" in output and "shown arms_up: answered 1/1" in output
    print(output)


def test_never_disturbs_the_game(screen, tmp_path):
    log = SessionLog(tmp_path)
    broken = SimpleNamespace(phase="play")
    broken.motion = object()  # Without any gesture
    log.update(broken, DT)
    assert "error" in log.path.read_text(encoding="utf-8")
    log.update(broken, DT)
    sound.play_sound("pop")
    assert log.file.closed and not sound.listeners


def test_old_files_are_deleted(screen, tmp_path, monkeypatch):
    monkeypatch.setattr(session_log, "MAX_FILES", 3)
    for day in range(5):
        (tmp_path / f"session_2020010{day}_000000.jsonl").touch()
    SessionLog(tmp_path).close()
    names = sorted(path.name for path in tmp_path.iterdir())
    assert len(names) == 3 and names[0].startswith("session_20200103")

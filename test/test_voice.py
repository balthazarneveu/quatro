"""Spoken instructions"""

import re
from pathlib import Path

import pytest

import quatro
from quatro.control.pose_control import PoseControl
from quatro.games import pose_train
from quatro.games.pose_world import EASY_POSES, POSES, PROFILE, SIMPLE_POSES, TrainWorld
from quatro.sound.voice import PHRASES, VOICE_FOLDER, Voice


class FakeChannel:
    remaining = 0

    def get_busy(self):
        return self.remaining > 0

    def play(self, name):
        self.played.append(name)
        self.remaining = 60

    def stop(self):
        self.remaining = 0

    def __init__(self):
        self.played = []


@pytest.fixture
def voice(monkeypatch):
    monkeypatch.setattr("quatro.sound.voice._load_phrase", lambda name: name)
    voice = Voice()
    voice.channel = FakeChannel()
    return voice


def run(voice, duration, reminder=None):
    for _ in range(round(duration * 60)):
        if reminder:
            voice.remind(reminder)
        voice.update(1 / 60)
        voice.channel.remaining -= 1


def test_every_phrase_is_recorded():
    assert {path.stem for path in VOICE_FOLDER.glob("*.ogg")} == set(PHRASES)


def test_every_phrase_used_exists():
    poses = EASY_POSES + SIMPLE_POSES + POSES + [PROFILE]
    assert set(pose_train.SPOKEN_POSES) == {pose.name for pose in poses}
    used = set(pose_train.SPOKEN_POSES.values()) | set(pose_train.SPOKEN_FRIENDS)
    used |= set(pose_train.COMPLIMENTS)
    for path in Path(quatro.__file__).parent.glob("g*/*.py"):
        text = path.read_text(encoding="utf-8")
        for call in re.findall(r"voice\.(?:say|remind)\(([^)]*)\)", text):
            used |= set(re.findall(r'"(\w+)"', call))
        used |= set(re.findall(r'goal="(\w+)"', text))
    assert used <= set(PHRASES)


def test_one_phrase_at_a_time(voice):
    voice.say("bravo")
    voice.say("plane")
    assert voice.channel.played == ["bravo"]
    run(voice, 1.5)
    assert voice.channel.played == ["bravo", "plane"]
    voice.say("super", now=True)
    assert voice.channel.played[-1] == "super"


def test_reminder(voice):
    run(voice, 1.0, "where")
    assert voice.channel.played == []  # Maybe not needed
    run(voice, 3.0, "where")
    assert voice.channel.played == ["where"]
    run(voice, 9.0, "where")
    assert voice.channel.played == ["where"] * 2
    run(voice, 20.0)
    assert len(voice.channel.played) == 2


def test_guide_announces_the_gates(voice, monkeypatch):
    monkeypatch.setattr(pose_train, "voice", voice)
    world, control, guide = TrainWorld(), PoseControl(), pose_train.Guide()
    said, gates = voice.channel.played, []
    while not world.arrived:
        gate = world.gate
        ready = gate and world.position > gate.position - 60
        if world.update(1 / 60, control.pose, cheat=bool(ready)) == ["open"]:
            gates.append(pose_train.SPOKEN_POSES[gate.pose.name])
        guide.update(world, control, True)
        run(voice, 1 / 60)
    assert [name for name in said if name not in ("inhale", "exhale")] == gates
    assert said.count("inhale") == said.count("exhale") == 4


def test_disabled_by_default():
    voice = Voice()
    voice.reset("chill_music")
    voice.say("bravo", "plane")
    voice.remind("where", after=0)
    for _ in range(5):
        voice.update(1 / 60)
    assert voice.channel is None and not voice.speaking

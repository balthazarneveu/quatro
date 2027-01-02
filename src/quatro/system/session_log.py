"""Diary of what the player does, to know if the games are understood.

One JSON object per line, on this computer only. Body points and events: never any image.
Read it with script/analyse_sessions.py.

Common key: t, in seconds since the beginning. Then one of these:
    phase, world, chosen: where we are. chosen = from the menu
    hint: gesture shown on the screen, null when it disappears
    on, off: gesture of the player, see GESTURES
    sound: played by the game
    event: of the simulation
    change: {counter: new value} of the simulation
    touch: [x, y] on the screen, from 0 to 1
    points: 17 x [x, y, confidence in %], in pixels. people: how many are visible
    error: the diary has stopped
"""

import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, Optional

import pygame

from quatro.sound import sound

FOLDER = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
FOLDER = FOLDER / "quatro" / "sessions"
PREFIX = "session_"
MAX_FILES = 40  # The oldest ones are deleted
POSE_INTERVAL = 0.2  # seconds
SEARCH_INTERVAL = 0.5  # To look at the counters of the simulation
FLUSH_INTERVAL = 3.0
MIN_DURATION = 0.15  # A gesture lasts at least this time
LEFT, RIGHT = 0, 1

GESTURES: Dict[str, Callable[[Any], bool]] = {
    "here": lambda m: m.visible,
    "left_up": lambda m: m.is_raised(LEFT),
    "right_up": lambda m: m.is_raised(RIGHT),
    "flap": lambda m: m.energy > 0.35,
    "crouch": lambda m: m.crouch > 0.5,
    "dive": lambda m: m.dive > 0.6,
    "jump": lambda m: m.height > 0.24,
    "lean_left": lambda m: m.lean < -0.35,
    "lean_right": lambda m: m.lean > 0.35,
    "side_left": lambda m: m.side < -0.35,
    "side_right": lambda m: m.side > 0.35,
    "plane": lambda m: m.spread > 0.6,
    "run": lambda m: m.running > 0.5,
    "still": lambda m: m.visible and m.movement < 0.25,
}


def _event_name(event: Any) -> Optional[str]:
    if isinstance(event, (tuple, list)) and event:
        event = event[0]
    name = event if isinstance(event, str) else getattr(event, "name", None)
    return name if isinstance(name, str) else None


class SessionLog:
    def __init__(self, folder: Path = FOLDER):
        folder.mkdir(parents=True, exist_ok=True)
        folder.chmod(0o700)
        for old in sorted(folder.glob(f"{PREFIX}*.jsonl"))[: 1 - MAX_FILES]:
            old.unlink()
        self.path = folder / time.strftime(f"{PREFIX}%Y%m%d_%H%M%S.jsonl")
        self.file = open(self.path, "a", encoding="utf-8")
        self.time = 0.0
        self.place: tuple = ()
        self.hint: Optional[str] = None
        self.gestures = dict.fromkeys(GESTURES, False)
        self.ages = dict.fromkeys(GESTURES, 0.0)  # Of a change, not sure yet
        self.scene = None
        self.counters: Dict[str, Any] = {}
        self.keypoints = None
        self.next_pose = self.next_search = self.next_flush = 0.0
        sound.listeners.append(self._hear)

    def write(self, **values) -> None:
        if not self.file.closed:
            line = {"t": round(self.time, 2), **values}
            self.file.write(json.dumps(line, separators=(",", ":")) + "\n")

    def update(self, scene: Any, dt: float) -> None:
        """At each frame, after the update of the scene. Never disturbs the game"""
        if self.file.closed:
            return
        try:
            self._update(scene, dt)
        except Exception as error:  # Whatever it is, somebody is playing
            self.write(error=repr(error))
            self.close()

    def close(self) -> None:
        if self._hear in sound.listeners:
            sound.listeners.remove(self._hear)
        self.file.close()

    def _hear(self, name: str) -> None:
        self.write(sound=name)

    def _update(self, scene: Any, dt: float) -> None:
        self.time += dt
        phase = getattr(scene, "phase", None)
        inner = getattr(scene, "scene", None) if phase else scene
        world = getattr(scene, "world", "") if phase else type(scene).__name__
        place = (phase or "play", world, getattr(scene, "chosen", None))
        if place != self.place:
            self.place = place
            self.hint = None  # Written again: each part can be read alone
            self.gestures = dict.fromkeys(GESTURES, False)
            self.write(phase=place[0], world=place[1], chosen=place[2])
        if inner is not self.scene:
            self.scene, self.counters = inner, {}
        if pygame.mouse.get_just_pressed()[0]:
            width, height = scene.screen.get_size()
            x, y = pygame.mouse.get_pos()
            self.write(touch=[round(x / width, 3), round(y / height, 3)])
        self._see_hint(inner)
        motion = getattr(scene, "motion", None)
        if motion is not None:
            self._see_gestures(motion, dt)
        if inner is not None:
            self._see_events(inner)
        if self.time >= self.next_pose:
            self.next_pose = self.time + POSE_INTERVAL
            self._see_pose(getattr(scene, "body_control", None))
        if self.time >= self.next_flush:
            self.next_flush = self.time + FLUSH_INTERVAL
            self.file.flush()

    def _see_hint(self, scene: Any) -> None:
        shown = getattr(scene, "hint_time", 0) > 0 and not getattr(scene, "over", False)
        hint = getattr(scene, "hint", None) if shown else None
        if hint != self.hint:
            self.hint = hint
            self.write(hint=hint)

    def _see_gestures(self, motion: Any, dt: float) -> None:
        for name, test in GESTURES.items():
            active = bool(test(motion))
            if active == self.gestures[name]:
                self.ages[name] = 0.0
                continue
            self.ages[name] += dt
            if self.ages[name] >= MIN_DURATION or name == "jump":
                self.gestures[name], self.ages[name] = active, 0.0
                self.write(**{"on" if active else "off": name})

    @staticmethod
    def _simulations(scene: Any) -> Iterator[Any]:
        """Parts of the scene written in the files *_world.py"""
        for value in list(vars(scene).values()):
            if type(value).__module__.endswith("_world") and hasattr(value, "__dict__"):
                yield value

    def _see_events(self, scene: Any) -> None:
        search = self.time >= self.next_search
        if search:
            self.next_search = self.time + SEARCH_INTERVAL
        for simulation in self._simulations(scene):
            for event in getattr(simulation, "events", None) or ():
                name = _event_name(event)
                if name:
                    self.write(event=name)
            if search:
                self._see_counters(simulation)

    def _see_counters(self, simulation: Any) -> None:
        prefix = type(simulation).__name__
        changes = {}
        for name, value in list(vars(simulation).items()):
            if name.startswith("_") or not isinstance(value, (int, str)):
                continue
            key = f"{prefix}.{name}"
            if self.counters.get(key) != value:
                self.counters[key] = changes[key] = value
        if changes:
            self.write(change=changes)

    def _see_pose(self, body_control: Any) -> None:
        keypoints = getattr(body_control, "last_keypoints", None)
        if keypoints is None or keypoints is self.keypoints:
            return
        self.keypoints = keypoints
        points = [
            [round(float(x)), round(float(y)), round(100 * float(c))]
            for x, y, c in keypoints
        ]
        self.write(points=points, people=len(getattr(body_control, "last_people", ())))


def open_session_log() -> Optional[SessionLog]:
    """None if it's not possible, for instance when the disk is full"""
    try:
        return SessionLog()
    except OSError as error:
        print("No diary of the session:", error)
        return None

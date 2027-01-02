"""Position in the music, in beats, for the games played with the rhythm."""

import time
from typing import Optional

from quatro.sound.sound import Playback, get_playback

TOLERANCE = 0.08  # seconds. Corrected smoothly below, immediately above
CORRECTION = 0.1  # Part of the error corrected at each frame
FADE = 0.09  # seconds, to stop or start again without any click
MAX_ADVANCE = 0.5  # seconds. A game can't be faster than the real time


class MusicClock:
    """Follows what is really heard: a slow frame does not shift the game.

    Without any sound (or when the time is simulated: tests, previews), the music is only
    imagined and follows the time of the game.
    """

    def __init__(self, music_name: str, tempo: float, beats: int):
        """
        Args:
            tempo: in beats per minute
            beats: in the whole loop
        """
        self.name = music_name
        self.beats = beats
        self.beat_duration = 60 / tempo  # seconds
        self.time = 0.0  # seconds of music since its beginning
        self.held = False
        self._level = 1.0
        self._played = 0.0  # According to the game
        self._start: Optional[float] = None

    @property
    def beat(self) -> float:
        return self.time / self.beat_duration

    def hold(self, held: bool) -> None:
        """Stop the music, or let it go on from the same place"""
        self.held = held

    def release(self) -> None:
        """At the end: the music goes on immediately, whatever happens next"""
        self.held, self._level = False, 1.0
        playback = get_playback(self.name)
        if playback is not None:
            playback.set_level(1.0)

    def update(self, dt: float) -> None:
        now = time.perf_counter()
        self._start = now if self._start is None else self._start
        simulated = self._played > now - self._start + MAX_ADVANCE
        self._played += dt
        playback = get_playback(self.name)
        if playback is not None:
            self.beat_duration = playback.length / self.beats
            self._fade(playback, dt)
        if playback is None or simulated:
            self.time += 0.0 if self.held else dt
        else:
            self._follow(playback.position, dt)

    def _fade(self, playback: Playback, dt: float) -> None:
        target = 0.0 if self.held else 1.0
        if self._level != target:
            step = dt / FADE
            self._level += min(max(target - self._level, -step), step)
            playback.set_level(self._level)

    def _follow(self, position: float, dt: float) -> None:
        if self._level <= 0:
            self.time = position
            return
        expected = self.time + dt
        error = position - expected
        if abs(error) > TOLERANCE:
            self.time = position
        else:  # Never goes back
            self.time = max(expected + CORRECTION * error, self.time)

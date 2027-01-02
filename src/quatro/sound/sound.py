import time
from functools import lru_cache
from typing import Callable, Dict, List, Optional

import pygame

from quatro.sound.assets.sound_assets import PATH, SOUNDS

mute = False
listeners: List[Callable[[str], None]] = []  # Told about each sound being played


class Playback:
    """A music being played in a loop: knows its position, and can be interrupted"""

    def __init__(self, music: pygame.mixer.Sound, channel: pygame.mixer.Channel):
        self.music, self.channel = music, channel
        self.length = music.get_length()  # seconds
        self._start = time.perf_counter()
        self._paused: Optional[float] = None  # Since this time
        self._held = self._game_paused = False

    @property
    def alive(self) -> bool:
        """The channel has not been used for something else"""
        return self.channel.get_sound() is self.music

    @property
    def position(self) -> float:
        """Seconds of music heard since the beginning, including the previous loops"""
        now = time.perf_counter() if self._paused is None else self._paused
        return now - self._start

    def set_level(self, level: float) -> None:
        """Volume from 0 to 1. The music stops at 0, then goes on from the same place"""
        self._held = level <= 0
        self.channel.set_volume(max(level, 0.0))
        self._refresh()

    def pause_game(self, pause: bool) -> None:
        self._game_paused = pause
        self._refresh()

    def _refresh(self) -> None:
        now = time.perf_counter()
        if self._held or self._game_paused:
            self.channel.pause()
            self._paused = self._paused or now
        elif self._paused is not None:
            self._start += now - self._paused
            self._paused = None
            self.channel.unpause()


_playbacks: Dict[str, Playback] = {}


def get_playback(music_name: str) -> Optional[Playback]:
    """None if this music is not being played"""
    playback = _playbacks.get(music_name)
    return playback if playback is not None and playback.alive else None


def start_music(music_name: str, fade: int = 0) -> Optional[pygame.mixer.Channel]:
    """Play in a loop. fade: in milliseconds"""
    music = _load_sound(music_name)
    channel = music.play(loops=-1, fade_ms=fade)
    if channel is not None:
        _playbacks[music_name] = Playback(music, channel)
    return channel


def release_music(channel: pygame.mixer.Channel) -> None:
    """Before fading out: a paused channel would never end, nor be available again"""
    for name, playback in list(_playbacks.items()):
        if playback.channel is channel:
            if playback.alive:
                playback.set_level(1.0)
            del _playbacks[name]


def toggle_audio(audio: bool = True) -> None:
    """Mute/Enable all sounds"""
    global mute
    mute = not audio


@lru_cache(maxsize=None)
def _load_sound(sound_name: str) -> pygame.mixer.Sound:
    """Decode a sound only once: it takes longer than a frame for most of the assets."""
    assert sound_name in SOUNDS, f"Sound not found: {sound_name}"
    return pygame.mixer.Sound(SOUNDS[sound_name][PATH])


def preload_sounds(*sound_names: str) -> None:
    """Load sounds in advance, to avoid freezing the game when they're first played"""
    if mute:
        return
    for sound_name in sound_names:
        _load_sound(sound_name)


def play_sound(sound_name: str, loop: int = 0) -> None:
    """Play a sound from the sound assets

    Args:
        sound_name (str): Name of the sound to play
        loop (int): Number of times to repeat the sound (-1 for infinite)
    """
    for listener in listeners:
        listener(sound_name)
    if mute:
        return
    if loop < 0:
        start_music(sound_name)
    else:
        _load_sound(sound_name).play(loops=loop)


def pause_all_sounds(pause: bool = True) -> None:
    """Pause or unpause all currently playing sounds"""
    if pause:
        pygame.mixer.pause()
    else:
        pygame.mixer.unpause()
    for playback in _playbacks.values():
        if playback.alive:
            playback.pause_game(pause)


def stop_all_sounds() -> None:
    """Stop all currently playing sounds"""
    pygame.mixer.stop()
    _playbacks.clear()

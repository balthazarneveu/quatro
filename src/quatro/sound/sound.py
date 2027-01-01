from functools import lru_cache

import pygame

from quatro.sound.assets.sound_assets import PATH, SOUNDS

mute = False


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
    if mute:
        return
    _load_sound(sound_name).play(loops=loop)


def pause_all_sounds(pause: bool = True) -> None:
    """Pause or unpause all currently playing sounds"""
    if pause:
        pygame.mixer.pause()
    else:
        pygame.mixer.unpause()


def stop_all_sounds() -> None:
    """Stop all currently playing sounds"""
    pygame.mixer.stop()

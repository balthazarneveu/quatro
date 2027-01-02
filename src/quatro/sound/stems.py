"""Several layers of the same music, always together: only their volumes change."""

import time
from typing import List, Optional, Sequence

import pygame

from quatro.sound import sound
from quatro.sound.sound import Playback, get_playback

MIN_CHANNELS = 20  # Enough for the effects, during a transition too
MAX_START = 0.002  # seconds. Longer: the sound card may have asked for data meanwhile
MAX_TRIES = 8
SPEED = 9.0  # Of the volumes, per second: no click
SILENT = 0.002  # A playback stops at 0, and would be late


class Stems:
    """The first layer is the music of the scene, already started by somebody else.

    The channels are never paused separately: after a pause of the whole game, all the
    layers go on together. They are released as soon as the music of the scene is.
    """

    def __init__(self, base: str, layers: Sequence[str]):
        self.base, self.layers = base, layers
        self.channels: List[pygame.mixer.Channel] = []  # Without the base
        self.volumes = [0.0] * (1 + len(layers))
        self.released = False

    def update(self, dt: float, base: float, levels: Sequence[float]) -> None:
        """Levels: from 0 to 1"""
        playback = get_playback(self.base)
        if playback is None:  # Without sound, or the scene is being left
            if self.channels:
                self.release()
            return
        if not self.channels and not self.released:
            playback = self._start(playback)
        voice = playback.music.get_volume()  # Quieter while somebody speaks
        for index, level in enumerate((base, *levels)):
            move = level - self.volumes[index]
            self.volumes[index] += min(max(move, -SPEED * dt), SPEED * dt)
        playback.set_level(max(self.volumes[0], SILENT))
        for channel, volume in zip(self.channels, self.volumes[1:]):
            channel.set_volume(volume * voice)

    def _start(self, playback: Playback) -> Playback:
        """Everything again from the beginning, between two requests of the sound card"""
        if pygame.mixer.get_num_channels() < MIN_CHANNELS:
            pygame.mixer.set_num_channels(MIN_CHANNELS)
        layers = [sound._load_sound(name) for name in self.layers]
        free = (index for index in range(MIN_CHANNELS) if self._is_free(index))
        self.channels = [pygame.mixer.Channel(next(free)) for _ in layers]
        for _ in range(MAX_TRIES):
            begin = time.perf_counter()
            playback.channel.play(playback.music, loops=-1)
            for channel, layer in zip(self.channels, layers):
                channel.play(layer, loops=-1)
            if time.perf_counter() - begin < MAX_START:
                break
        for channel in (playback.channel, *self.channels):
            channel.set_volume(SILENT)
        self.volumes = [0.0] * (1 + len(layers))
        restarted = Playback(playback.music, playback.channel)
        sound._playbacks[self.base] = restarted
        return restarted

    @staticmethod
    def _is_free(index: int) -> bool:
        """The first one is for the voice"""
        return index > 0 and not pygame.mixer.Channel(index).get_busy()

    def release(self, fade: int = 500) -> None:
        """Stop the layers, not the base. fade: in milliseconds"""
        for channel, name in zip(self.channels, self.layers):
            if channel.get_sound() is not sound._load_sound(name):
                continue
            if channel.get_volume() > 0:
                channel.fadeout(fade)
            else:  # SDL never ends the fade of a silent channel
                channel.stop()
        self.channels = []
        self.released = True


def play_once(name: str, volume: float = 1.0) -> Optional[pygame.mixer.Channel]:
    """A sound whose volume can be changed while it is heard"""
    if sound.mute:
        return None
    channel = sound._load_sound(name).play()
    if channel is not None:
        channel.set_volume(volume)
    return channel

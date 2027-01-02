"""One music at a time, with a smooth transition to the next one."""

from typing import Optional

import pygame

from quatro.sound import sound

FADE = 1200  # milliseconds


class MusicPlayer:
    def __init__(self):
        self.channel: Optional[pygame.mixer.Channel] = None

    def play(self, name: str, fade: int = FADE) -> None:
        self.stop(fade)
        if not sound.mute:
            self.channel = sound.start_music(name, fade)

    def stop(self, fade: int = FADE) -> None:
        if self.channel is not None:
            sound.release_music(self.channel)
            self.channel.fadeout(fade)
            self.channel = None

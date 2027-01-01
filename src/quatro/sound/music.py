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
            music = sound._load_sound(name)
            self.channel = music.play(loops=-1, fade_ms=fade)

    def stop(self, fade: int = FADE) -> None:
        if self.channel is not None:
            self.channel.fadeout(fade)
            self.channel = None

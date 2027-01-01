"""Spoken instructions, for the children who can't read yet. Disabled by default.

The phrases are recorded in advance by script/create_voice.py
"""

from collections import deque
from functools import lru_cache
from typing import Deque, Dict, Optional, Tuple

import pygame

from quatro.sound import sound
from quatro.sound.assets.sound_assets import ASSET_FOLDER

VOICE_FOLDER = ASSET_FOLDER / "sounds" / "voice"
MUSIC_VOLUME = 0.3  # While speaking
PHRASES = {
    # All the games
    "three": "Trois !",
    "two": "Deux !",
    "one": "Un !",
    "go": "Partez !",
    "where": "Où es-tu ? Viens te placer devant la caméra !",
    "win": "Bravo ! Tu as gagné !",
    "time_out": "C'est fini ! Bravo, tu as bien joué !",
    "lion": "Le lion a soif ! Bouge pour attraper les gouttes d'eau.",
    "bunny": "Le lapin a faim ! Bouge pour attraper les carottes.",
    "boat": "Penche ton corps pour tourner, et va sauver les animaux !",
    "stand_straight": "Tiens-toi bien droit !",
    "moto": "Tourne le guidon avec les mains !",
    "hold_handlebars": "Mets les mains devant toi, comme sur un guidon !",
    "turbo": "Turbo !",
    # Fruits
    "slice_watermelon": "Coupe la pastèque avec ta main !",
    "slice_watermelon_duo": "Tranchez la pastèque, tous les deux !",
    "fill_glass": "Coupe les fruits pour remplir le verre. Attention aux bombes !",
    "show_hands": "Montre tes mains !",
    "fruit_rain": "Une pluie de fruits !",
    "two_ninjas": "Bravo, vous êtes deux !",
    # Little train
    "same_pose": "Regarde la porte, et fais la même chose !",
    "plane": "Fais l'avion ! Écarte les bras.",
    "y": "Lève les deux bras, bien écartés !",
    "cactus": "Fais le cactus ! Plie les bras, les mains en l'air.",
    "rocket": "Fais la fusée ! Les deux bras tout en haut.",
    "penguin": "Fais le pingouin ! Écarte un peu les bras.",
    "giraffe": "Fais la girafe ! Lève un seul bras, tout en haut.",
    "scarecrow": "Fais l'épouvantail ! Lève les coudes, les mains vers le bas.",
    "sun": "Fais le soleil ! Pose les deux mains sur la tête.",
    "hero": "Fais le super-héros ! Un bras en l'air, une main sur la hanche.",
    "teapot": "Fais la théière ! Une main sur la hanche, l'autre main en l'air.",
    "robot": "Fais le robot ! Une main vers le haut, une main vers le bas.",
    "slide": "Fais le toboggan ! Un bras monte, l'autre bras descend.",
    "chef": "Fais le chef ! Les deux mains sur les hanches.",
    "clock": "Fais l'horloge ! Un bras en haut, un bras sur le côté.",
    "dancer": "Fais la danseuse ! Une main sur la tête, une main sur la hanche.",
    "profile": "Tourne-toi sur le côté !",
    "show_arms": "Recule un peu, et montre tes bras !",
    "inhale": "Inspire...",
    "exhale": "Et souffle...",
    "bravo": "Bravo !",
    "super": "Super !",
    "great": "Génial !",
    "perfect": "Parfait !",
    "continue": "Allez, on continue !",
    "rabbit": "Un lapin monte dans le train !",
    "crab": "Un crabe monte dans le train !",
    "fox": "Un renard monte dans le train !",
    "rest": "Repose tes bras.",
    "departure": "En route !",
    "arrival": "Nous sommes arrivés ! Bravo, tu as gagné !",
}


@lru_cache(maxsize=None)
def _load_phrase(name: str) -> pygame.mixer.Sound:
    assert name in PHRASES, f"Phrase not found: {name}"
    return pygame.mixer.Sound(VOICE_FOLDER / f"{name}.ogg")


class Voice:
    """Says one phrase at a time. The music gets quieter meanwhile."""

    enabled = False  # See the option --voice of script/launch_single_game.py

    def __init__(self):
        self._clear()

    def _clear(self) -> None:
        self.music: Optional[str] = None
        self.queue: Deque[str] = deque()
        self.channel: Optional[pygame.mixer.Channel] = None  # None = silent
        self.time = 0.0
        self.last_said: Dict[str, float] = {}
        self.reminder: Optional[Tuple[str, float, float]] = None
        self.reminded, self.reminder_time = "", 0.0
        self.quiet = False

    def reset(self, music: Optional[str] = None) -> None:
        """Beginning of a game

        Args:
            music: Name of the sound which is played continuously
        """
        self._clear()
        self.music = music
        if self.enabled and not sound.mute:
            for name in PHRASES:
                _load_phrase(name)
            pygame.mixer.set_reserved(1)  # Never used by the other sounds
            self.channel = pygame.mixer.Channel(0)
            self._set_quiet(False)

    @property
    def speaking(self) -> bool:
        busy = self.channel is not None and self.channel.get_busy()
        return busy or bool(self.queue)

    def say(self, *names: str, now: bool = False) -> None:
        """Say phrases after the current one, or instead of it with now"""
        if now:
            self.queue.clear()
            if self.channel is not None:
                self.channel.stop()
        self.queue.extend(names)
        self._next()

    def remind(self, name: str, every: float = 8.0, after: float = 1.5) -> None:
        """To be called at each frame as long as the player has to do something.

        Args:
            every: Delay before repeating, in seconds
            after: Delay before the first time
        """
        self.reminder = name, every, after

    def update(self, dt: float) -> None:
        self.time += dt
        name, every, after = self.reminder or ("", 0.0, 0.0)
        self.reminder = None
        self.reminder_time = self.reminder_time + dt if name == self.reminded else 0.0
        self.reminded = name
        if name and not self.speaking and self.reminder_time >= after:
            if self.time - self.last_said.get(name, -every) >= every:
                self.say(name)
        self._next()
        if self.quiet != self.speaking:
            self._set_quiet(self.speaking)

    def _next(self) -> None:
        if not self.queue or (self.channel is not None and self.channel.get_busy()):
            return
        name = self.queue.popleft()
        self.last_said[name] = self.time
        if self.channel is not None:
            self.channel.play(_load_phrase(name))

    def _set_quiet(self, quiet: bool) -> None:
        self.quiet = quiet
        if self.music and self.channel is not None:
            volume = MUSIC_VOLUME if quiet else 1.0
            sound._load_sound(self.music).set_volume(volume)


voice = Voice()  # Shared by the games, silent until reset() is called

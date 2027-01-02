"""A game which can be played alone, or chained with others in the same window.

Loading may take a few seconds and happens in the constructor. The adventure builds the
next scene in another thread: a constructor never touches the display nor the events.
"""

from abc import ABC, abstractmethod
from typing import Callable, Optional, Sequence, Tuple

import pygame

from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.graphics.countdown import (
    COUNTDOWN_SOUNDS,
    GO_SOUND,
    Countdown,
    Lights,
    create_traffic_light,
    draw_loading,
)
from quatro.graphics.hud import draw_banner
from quatro.sound.sound import (
    pause_all_sounds,
    play_sound,
    preload_sounds,
    stop_all_sounds,
    toggle_audio,
)
from quatro.sound.voice import voice
from quatro.system import disk_cache
from quatro.system.input_handler import KeyDebouncer
from quatro.system.performance_tracker import PerformanceTracker
from quatro.system.quit import handle_quit
from quatro.system.session_log import open_session_log
from quatro.system.window import init_screen

MAX_DT = 0.05  # seconds. Slow motion instead of big jumps
SCORE, WIN = "score", "win"


class Scene(ABC):
    MUSIC = "chill_music"
    SOUNDS: Sequence[str] = ()  # Loaded in advance
    GOAL = ""  # Phrase said when the game starts
    GO_SOUND = GO_SOUND
    LOADING_COLOR = (54, 146, 230)
    frame_rate = 60  # Images per second, at most

    def __init__(
        self,
        screen: pygame.Surface,
        body_control=None,
        short: bool = False,
        config: Optional[dict] = None,
        lights: Optional[Lights] = None,
        keyboard: bool = True,
    ):
        """
        Args:
            body_control: Camera controller, None without any camera
            short: About one minute, as a part of the adventure
            lights: Of the countdown. None to start immediately
            keyboard: The keyboard and the mouse can be used
        """
        self.screen = screen
        self.body_control = body_control
        self.short = short
        self.config = config or {}
        self.keyboard = keyboard
        self.debug = False
        self.finished = False  # Time to leave
        self.won = False
        self.score = 0
        self.countdown = Countdown(screen, lights, self.GO_SOUND, self.GOAL)
        if lights is None:
            self.countdown.skip()
        preload_sounds(*self.SOUNDS, *COUNTDOWN_SOUNDS)

    @classmethod
    def create_lights(cls, screen: pygame.Surface) -> Lights:
        return create_traffic_light(screen)

    @abstractmethod
    def update(self, dt: float, keys=None) -> None:
        """keys: pressed ones, None without keyboard"""

    @abstractmethod
    def draw(self) -> None:
        """Draw the whole screen"""

    def touch(self, position: Sequence[float]) -> None:
        """The screen has been touched"""

    def autopilot(self, body) -> None:
        """Play well: set the position of a FakeBody. For the tests and previews"""


def run_scene(
    scene_class: Callable[..., Scene],
    create_camera: Callable,
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: Optional[dict] = None,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    """Play a single game, in its own window"""
    screen = init_screen(resolution)
    toggle_audio(audio)
    voice.reset(scene_class.MUSIC)
    screen.fill(scene_class.LOADING_COLOR)
    lights = scene_class.create_lights(screen)
    draw_loading(screen, lights)
    body_control = create_camera() if WEBCAM in controller else None
    keyboard = KEYBOARD in controller
    try:
        scene = scene_class(
            screen, body_control, False, game_config, lights, keyboard=keyboard
        )
        scene.debug = debug
        play_sound(scene.MUSIC, loop=-1)
        return play_scene(scene, log_performance)
    finally:
        stop_all_sounds()
        if body_control is not None:
            body_control.release_resources()


def play_scene(scene: Scene, log_performance: bool = False) -> dict:
    """Until it's finished, or until the user quits"""
    performance_tracker = PerformanceTracker() if log_performance else None
    # `saving`: somebody really plays, it's not a test
    session_log = open_session_log() if disk_cache.saving else None
    context = {WIN: False, SCORE: 0}
    key_debouncer = KeyDebouncer(cooldown_ms=200)
    clock = pygame.time.Clock()
    dt = 0.0
    pause = False
    running = True
    while running:
        keys = pygame.key.get_pressed()
        running = handle_quit(keys, context)
        if scene.keyboard and key_debouncer.is_key_pressed(pygame.K_p, keys=keys):
            pause = not pause
            pause_all_sounds(pause)
        if not pause:
            voice.update(dt)
            scene.update(dt, keys if scene.keyboard else None)
            if session_log:
                session_log.update(scene, dt)
        scene.draw()
        if pause:
            draw_banner(scene.screen, "PAUSE")
        if scene.finished:
            running = False
            context[WIN] = scene.won
        if performance_tracker:
            performance_tracker.track_performance()
        pygame.display.flip()
        dt = min(clock.tick(scene.frame_rate) / 1000, MAX_DT)
    if session_log:
        session_log.close()
    context[SCORE] = scene.score
    return context

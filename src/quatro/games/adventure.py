"""The magic adventure: many worlds in a row, linked by a tunnel, without any interruption.

It starts with a menu on the touch screen: the full adventure, or a single world. Both of
them come back to the menu.

The next world is loaded in another thread while the player flies through the tunnel.
"""

import math
import random
import sys
import threading
import traceback
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion
from quatro.control.camera import create_camera_controller
from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.engine.scene import Scene, play_scene
from quatro.games.common import DEFAULT_GAME_CONFIG
from quatro.games.finale import Finale
from quatro.games.menu import ADVENTURE, TILE_SIZE, HomeButton, Menu
from quatro.games.worlds import WORLDS
from quatro.graphics.pictograms import TOUCH, WHERE, draw_pictogram
from quatro.graphics.tunnel import LIGHT, Companion, Iris, Tunnel, rainbow
from quatro.sound.assets.sound_assets import ASSET_FOLDER
from quatro.sound.music import MusicPlayer
from quatro.sound.sound import play_sound, preload_sounds, stop_all_sounds, toggle_audio
from quatro.sound.voice import voice
from quatro.system import disk_cache
from quatro.system.window import init_screen

PICTURES = ASSET_FOLDER / "sprites" / "worlds"  # See script/create_world_pictures.py
# Phases
MENU, ARRIVE, CHOOSE, FLY, OPEN, PLAY, CLOSE, GATHER, FINALE = (
    "menu",
    "arrive",
    "choose",
    "fly",
    "open",
    "play",
    "close",
    "gather",
    "finale",
)
ARRIVE_DURATION = 2.0  # seconds, at least
CHOICE_DURATION = 0.9  # To keep the hand up
MAX_CHOICE_TIME = 9.0  # Then the star chooses
DOOR_MOVE = 1.1
FLY_DURATION = 2.8  # At least: until the next world is ready
IRIS_DURATION = 1.1
GATHER_DURATION = 1.5
MAX_WORLD_TIME = 120.0  # Long enough for all the worlds: in case of trouble
TRIP_LENGTH = 8  # Worlds of an adventure: about 10 minutes
MAX_SINGLE_TIME = 600.0  # A world chosen in the menu lasts longer
DOOR_SIZE = 270  # Pixels, of the pictures of the worlds
BADGE_SIZE = 62
KEPT_CACHES = ("quatro.graphics.hud", "quatro.graphics.pictograms")
EFFECTS = ("portal", "magic", "sparkle", "whoosh", "pop", "shimmer_win")
CHIMES = tuple(f"chime_{index}" for index in range(5))


class Loader(threading.Thread):
    """Prepare something slow, without freezing the screen"""

    def __init__(self, create: Callable):
        super().__init__(daemon=True)
        self.create = create
        self.result = None
        self.error: Optional[BaseException] = None
        self.start()

    def run(self) -> None:
        try:
            self.result = self.create()
        except Exception as error:
            self.error = error

    @property
    def ready(self) -> bool:
        return not self.is_alive()


def clear_caches() -> None:
    """Forget the sprites and the sounds of the previous worlds: memory is limited"""
    for name, module in list(sys.modules.items()):
        if name.startswith("quatro.") and name not in KEPT_CACHES:
            for value in list(vars(module).values()):
                if hasattr(value, "cache_clear"):
                    value.cache_clear()


def load_picture(name: str) -> pygame.Surface:
    """Round view of a world"""
    return pygame.image.load(PICTURES / f"{name}.png").convert_alpha()


def resize(picture: pygame.Surface, size: float) -> pygame.Surface:
    image = pygame.transform.smoothscale(picture, (round(size), round(size)))
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def choose_doors(remaining: Sequence[str]) -> List[str]:
    """Two worlds: a physical one and a quiet one, if possible"""
    names = random.sample(remaining, len(remaining))
    first = names[0]
    others = [n for n in names[1:] if WORLDS[n].active != WORLDS[first].active]
    return [first] + (others or names[1:])[:1]


def choose_trip(worlds: Sequence[str], visits: Dict[str, int]) -> List[str]:
    """Worlds of an adventure, half of them physical: the least visited ones first"""
    names = sorted(random.sample(worlds, len(worlds)), key=lambda n: visits.get(n, 0))
    groups = [[n for n in names if WORLDS[n].active == active] for active in (1, 0)]
    trip = [name for pair in zip(*groups) for name in pair][:TRIP_LENGTH]
    trip += [name for name in names if name not in trip]
    return trip[:TRIP_LENGTH]


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class Adventure(Scene):
    def __init__(
        self,
        screen: pygame.Surface,
        create_camera: Optional[Callable] = None,
        keyboard: bool = True,
        worlds: Optional[Sequence[str]] = None,
    ):
        """worlds: all the ones with a picture by default"""
        super().__init__(screen, keyboard=keyboard)
        self.size = self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        if worlds is None:
            worlds = [n for n in WORLDS if (PICTURES / f"{n}.png").exists()]
        self.worlds = list(worlds)
        self.visits: Dict[str, int] = {}  # Since the program has started
        pictures = {name: load_picture(name) for name in worlds}
        self.pictures = {
            name: resize(picture, DOOR_SIZE * self.zoom)
            for name, picture in pictures.items()
        }
        self.badges = {
            name: resize(picture, BADGE_SIZE * self.zoom)
            for name, picture in pictures.items()
        }
        tiles = {
            name: resize(picture, TILE_SIZE * self.zoom)
            for name, picture in pictures.items()
        }
        self.menu = Menu(self.size, tiles)
        self.home = HomeButton(self.size)
        self.num_worlds = min(len(self.worlds), TRIP_LENGTH)
        self.tunnel = Tunnel(self.size)
        self.iris = Iris(self.size)
        self.companion = Companion(self.size)
        self.music = MusicPlayer()
        self.motion = BodyMotion()
        self.loader: Optional[Loader] = Loader(create_camera) if create_camera else None
        self.scene: Optional[Scene] = None
        self.finale: Optional[Finale] = None
        self.doors: List[str] = []
        self.charges = [0.0, 0.0]  # Of the doors, from 0 to 1
        self.choice = LEFT
        self.world = ""  # Where we are, or where we go
        self.chosen: Optional[str] = None  # World of the menu. None = the adventure
        self.leaving = False  # To the menu, as soon as possible
        self._preload()
        self._open_menu()

    def _preload(self) -> None:
        preload_sounds(*EFFECTS, *CHIMES, "music_portal")

    def _enter(self, phase: str) -> None:
        self.phase = phase
        self.phase_time = 0.0

    def release(self) -> None:
        """At the end, whatever the phase is"""
        if self.loader is not None:
            self.loader.join()
            if self.phase in (MENU, ARRIVE):  # It was starting the camera
                self.body_control = self.loader.result
        if self.body_control is not None:
            self.body_control.release_resources()

    @property
    def frame_rate(self) -> int:
        """Slower while a world is being prepared: the processor is shared"""
        return 30 if self.phase in (FLY, GATHER) and self.loader is not None else 60

    # Menu

    def _open_menu(self) -> None:
        self.remaining = choose_trip(self.worlds, self.visits)
        self.visited: List[str] = []
        self.scene = self.finale = None
        self.leaving = False
        self.doors = []
        self.charges = [0.0, 0.0]
        self.menu.restart()
        self.music.play("music_portal")
        self._enter(MENU)

    def touch(self, position: Sequence[float]) -> None:
        """The screen has been touched"""
        if self.phase != MENU:
            if self.home.contains(position) and not self.leaving:
                self.leaving = True
                play_sound("pop")
            elif self.phase == PLAY and self.scene is not None:
                self.scene.touch(position)
            return
        name = self.menu.find(position)
        if name is None:
            return
        play_sound("magic")
        self.chosen = None if name == ADVENTURE else name
        self._enter(ARRIVE)

    def _take_camera(self) -> bool:
        """False while the camera is starting"""
        if self.loader is None:
            return True
        if not self.loader.ready:
            return False
        loader, self.loader = self.loader, None
        if loader.error is not None:
            raise loader.error
        self.body_control = loader.result
        self.motion = BodyMotion(self.body_control)
        return True

    def _update_menu(self, dt: float) -> None:
        self.menu.update(dt)
        self._take_camera()

    def _leave(self) -> None:
        """Towards the menu: a world closes itself first, and nothing may be loading"""
        if self.phase == PLAY:
            self._close()
        elif self.phase not in (OPEN, CLOSE):
            if self.phase == ARRIVE and not self._take_camera():
                return
            if self.loader is None or self.loader.ready:
                self.loader = None
                self._open_menu()

    # Update

    def update(self, dt: float, keys=None) -> None:
        self.phase_time += dt
        if pygame.mouse.get_just_pressed()[0]:
            self.touch(pygame.mouse.get_pos())
        if self.leaving:
            self._leave()
        self.motion.update(dt, keys)
        fast = {FLY: 3.2, CLOSE: 2.0, OPEN: 2.0}.get(self.phase, 1.0)
        if self.phase not in (PLAY, FINALE):
            self.tunnel.update(dt, fast)
            self._update_companion(dt)
        getattr(self, f"_update_{self.phase}")(dt)
        if self.scene is not None:
            try:
                self.scene.update(dt, keys)
            except Exception:
                self._abandon()

    def _abandon(self) -> None:
        """A world does not work any more: the adventure goes on without it"""
        traceback.print_exc()
        self.scene = None
        self.screen.set_clip(None)
        self.music.play("music_portal")
        self._continue()

    def _update_companion(self, dt: float) -> None:
        x = 0.5 + 0.3 * self.motion.side
        y = 0.8 if self.phase == CHOOSE else 0.72
        if self.phase == CHOOSE:
            y -= 0.1 * max(self.charges)
        self.companion.update(dt, (x * self.width, y * self.height))

    def _update_arrive(self, dt: float) -> None:
        """Wait for the camera"""
        if not self._take_camera():
            return
        if self.chosen is not None:
            self.doors = [self.chosen]
            self._fly(LEFT)
        elif self.phase_time > ARRIVE_DURATION:
            self._choose()

    def _choose(self) -> None:
        if not self.remaining:
            self.loader = Loader(self._load_finale)
            return self._enter(GATHER)
        self.doors = choose_doors(self.remaining)
        self.charges = [0.0, 0.0]
        self._enter(CHOOSE)

    @property
    def wanted_side(self) -> Optional[int]:
        """Door chosen by the player: raised hand, or step aside"""
        raised = [self.motion.is_raised(side) for side in (LEFT, RIGHT)]
        if raised[LEFT] != raised[RIGHT]:
            return raised.index(True)
        if abs(self.motion.side) > 0.45 and not any(raised):
            return RIGHT if self.motion.side > 0 else LEFT
        return None

    def _update_choose(self, dt: float) -> None:
        if not self.motion.visible:
            voice.remind("where")
            self.phase_time = 0.0
            return
        if self.phase_time < DOOR_MOVE:
            return
        wanted = self.wanted_side
        if len(self.doors) == 1:
            wanted = LEFT if self.phase_time > DOOR_MOVE + 0.5 else None
        elif self.phase_time > MAX_CHOICE_TIME:
            best = max((LEFT, RIGHT), key=self.charges.__getitem__)
            wanted = best if self.charges[best] > 0 else random.choice((LEFT, RIGHT))
        for side in range(len(self.doors)):
            change = dt if side == wanted else -1.5 * dt
            charge = self.charges[side]
            self.charges[side] = max(0.0, charge + change / CHOICE_DURATION)
            if int(charge * 4) < int(self.charges[side] * 4):
                play_sound(CHIMES[min(int(self.charges[side] * 4), 4)])
            if self.charges[side] >= 1:
                return self._fly(side)

    def _fly(self, side: int) -> None:
        self.choice = side
        self.world = self.doors[side]
        if self.chosen is None:
            self.remaining.remove(self.world)
        play_sound("portal")
        self.loader = Loader(self._load_world)
        self._enter(FLY)

    def _load_world(self) -> Scene:
        clear_caches()
        self._preload()
        scene_class = WORLDS[self.world].load_class()
        preload_sounds(scene_class.MUSIC)
        return scene_class(
            self.screen,
            self.body_control,
            short=self.chosen is None,
            keyboard=self.keyboard,
        )

    def _update_fly(self, dt: float) -> None:
        if self.phase_time < FLY_DURATION or not self.loader.ready:
            return
        loader, self.loader = self.loader, None
        if loader.error is not None:  # The adventure goes on
            traceback.print_exception(loader.error)
            self._continue()
            return
        self.scene = loader.result
        voice.reset(self.scene.MUSIC)
        self.music.play(self.scene.MUSIC)
        play_sound("magic")
        self._enter(OPEN)

    def _update_open(self, dt: float) -> None:
        if self.phase_time > IRIS_DURATION:
            if self.scene.GOAL:
                voice.say(self.scene.GOAL)
            self._enter(PLAY)

    def _update_play(self, dt: float) -> None:
        if not self.motion.visible:
            self.phase_time -= dt
        limit = MAX_WORLD_TIME if self.chosen is None else MAX_SINGLE_TIME
        if self.scene.finished or self.phase_time > limit:
            self.score += 1
            self._close()

    def _close(self) -> None:
        self.companion.position.update(self.width / 2, 1.2 * self.height)
        play_sound("portal")
        self.music.play("music_portal")
        self._enter(CLOSE)

    def _continue(self) -> None:
        """After a world"""
        if self.chosen is not None or self.leaving:
            self._open_menu()
        else:
            self._choose()

    def _update_close(self, dt: float) -> None:
        if self.phase_time > IRIS_DURATION:
            self.scene = None
            self.visited.append(self.world)
            self.visits[self.world] = self.visits.get(self.world, 0) + 1
            self._continue()

    def _load_finale(self) -> Finale:
        clear_caches()
        self._preload()
        preload_sounds("music_finale")
        size = 120 * self.zoom
        pictures = [resize(self.pictures[name], size) for name in self.visited]
        return Finale(self.screen, pictures)

    def _update_gather(self, dt: float) -> None:
        """All the worlds have been visited"""
        if self.phase_time < GATHER_DURATION or not self.loader.ready:
            return
        loader, self.loader = self.loader, None
        if loader.error is not None:
            raise loader.error
        self.finale = loader.result
        voice.say("win")
        self.music.play("music_finale")
        play_sound("shimmer_win")
        self._enter(FINALE)

    def _update_finale(self, dt: float) -> None:
        self.finale.update(dt, self.motion)
        if self.finale.finished:
            self.won = True
            self._open_menu()

    # Drawing

    def draw(self) -> None:
        if self.scene is None:
            return self._draw()
        try:
            self._draw()
        except Exception:
            self._abandon()

    def _draw(self) -> None:
        screen = self.screen
        if self.phase == FINALE:
            self.finale.draw()
            self._draw_first_light()
            self.home.draw(screen)
            return
        if self.phase == PLAY:
            self.scene.draw()
            self.home.draw(screen)
            return
        if self.phase in (OPEN, CLOSE):
            self._draw_iris()
            return
        self.tunnel.draw(screen)
        if self.phase == MENU:
            self.menu.draw(screen)
            return
        if self.chosen is None:
            self._draw_badges()
        elif self.phase == ARRIVE:  # Waits for the camera
            center = self.menu.centers[self.chosen]
            scale = TILE_SIZE / DOOR_SIZE
            self._draw_door(self.chosen, center, scale, 0.0)
        if self.phase == CHOOSE:
            self._draw_doors()
        elif self.phase == FLY:
            self._draw_flight()
        self.companion.draw(screen, happy=self.phase == FLY or max(self.charges) > 0)
        if self.phase == CHOOSE:
            pictogram = TOUCH if self.motion.visible else WHERE
            if len(self.doors) > 1 or not self.motion.visible:
                draw_pictogram(screen, pictogram, 0.6, 0.7)
        self.home.draw(screen)

    def _draw_first_light(self) -> None:
        """From the tunnel to the finale"""
        ratio = self.phase_time / IRIS_DURATION
        if ratio < 1:
            radius = ease(ratio) * math.hypot(*self.size) * 0.6
            self.tunnel.draw(self.iris.layer, hidden=radius)
            self.iris.cover(self.screen, self.tunnel.center, radius, LIGHT)

    def _draw_iris(self) -> None:
        """The hole shows the world, then shows the tunnel at the end"""
        ratio = min(self.phase_time / IRIS_DURATION, 1.0)
        opening = self.phase == OPEN
        start = 0.5 * DOOR_SIZE * self.zoom if opening else 0.0
        radius = start + ratio**2 * (math.hypot(*self.size) * 0.56 - start)
        color = WORLDS[self.world].color
        self.scene.draw()
        if opening:
            self.tunnel.draw(self.iris.layer, hidden=radius)
        else:
            self.iris.layer.blit(self.screen, (0, 0))
            hole = pygame.Rect(0, 0, 2 * radius + 2, 2 * radius + 2)
            hole.center = self.tunnel.center
            self.screen.set_clip(hole)
            self.tunnel.draw(self.screen)
            self.companion.draw(self.screen, happy=True)
            self.screen.set_clip(None)
        self.iris.cover(self.screen, self.tunnel.center, radius, color)

    def _door_center(self, side: int) -> pygame.Vector2:
        """They come from the end of the tunnel"""
        x = 0.5 if len(self.doors) == 1 else 0.255 + 0.49 * side
        y = 0.34 + 0.012 * math.sin(self.tunnel.time * 2 + 2 * side)
        return pygame.Vector2(x * self.width, y * self.height)

    def _draw_doors(self) -> None:
        ratio = ease(self.phase_time / DOOR_MOVE) if self.motion.visible else 1.0
        for side, name in enumerate(self.doors):
            start = self.tunnel.center
            center = start + (self._door_center(side) - start) * ratio
            self._draw_door(name, center, ratio, self.charges[side])

    def _draw_door(self, name: str, center, scale: float, charge: float) -> None:
        image = self.pictures[name]
        if scale < 1:
            size = max(round(image.get_width() * scale), 2)
            image = pygame.transform.scale(image, (size, size))
        radius = image.get_width() / 2
        zoom, screen = self.zoom, self.screen
        pulse = 5 * math.sin(self.tunnel.time * 4) * zoom
        color = WORLDS[name].color
        pygame.draw.circle(screen, color, center, radius + 20 * zoom + pulse)
        pygame.draw.circle(screen, LIGHT, center, radius + 9 * zoom)
        screen.blit(image, image.get_rect(center=center))
        for index in range(round(24 * charge)):  # Beads of light all around
            direction = pygame.Vector2(0, -radius - 19 * zoom).rotate(15 * index)
            pygame.draw.circle(screen, LIGHT, center + direction, 12 * zoom)

    def _draw_flight(self) -> None:
        """The chosen door goes to the middle, the other one flies away"""
        ratio = ease(self.phase_time / DOOR_MOVE)
        for side, name in enumerate(self.doors):
            start, size = self._door_center(side), 1.0
            if self.chosen is not None:  # It comes from the menu
                start, size = self.menu.centers[name], TILE_SIZE / DOOR_SIZE
            if side == self.choice:
                end = self.tunnel.center
                size += (1 - size) * ratio
                self._draw_door(name, start + (end - start) * ratio, size, 1 - ratio)
            elif ratio < 1:
                end = start + pygame.Vector2(0, -0.6 * self.height)
                self._draw_door(name, start + (end - start) * ratio, 1.0, 0.0)

    def _draw_badges(self) -> None:
        """Rainbow of the visited worlds"""
        zoom = self.zoom
        for index in range(self.num_worlds):
            ratio = index / max(self.num_worlds - 1, 1) - 0.5
            x = (0.5 + 0.84 * ratio) * self.width
            y = (62 + 210 * ratio * ratio) * zoom
            if index < len(self.visited):
                badge = self.badges[self.visited[index]]
                color = rainbow(0.8 * index / self.num_worlds)
                pygame.draw.circle(self.screen, color, (x, y), 38 * zoom)
                self.screen.blit(badge, badge.get_rect(center=(x, y)))
            else:
                pygame.draw.circle(self.screen, LIGHT, (x, y), 10 * zoom)


def launch_adventure(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    screen = init_screen(resolution)
    toggle_audio(audio)
    voice.reset("music_portal")
    disk_cache.saving = True
    camera = create_camera_controller if WEBCAM in controller else None
    interval = sys.getswitchinterval()
    sys.setswitchinterval(0.001)  # Smooth animations while loading
    adventure = Adventure(screen, camera, KEYBOARD in controller)
    try:
        return play_scene(adventure, log_performance)
    finally:
        stop_all_sounds()
        sys.setswitchinterval(interval)
        adventure.release()

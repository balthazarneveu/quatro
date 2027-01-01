import math
import random
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.properties import KEYBOARD
from quatro.engine.endless_track import MovingElement, MovingTrack
from quatro.engine.planes import WallElement
from quatro.engine.primitives import Ellipse, Shape
from quatro.engine.scene import Scene, run_scene
from quatro.engine.smoothing import SmoothFollower
from quatro.games.common import (
    DEFAULT_GAME_CONFIG,
    DIFFICULTY,
    EASY,
    MAX_SCORE_WIN,
    PLAYER_Z,
    RED,
    RESTART_HEIGHT,
    SPEED,
    WORLD_SCALE,
    Collectible,
    Hole,
    create_camera,
    handle_keyboard,
    update_lateral_position,
)
from quatro.graphics.animation.bunny import Bunny
from quatro.graphics.animation.carrot import (
    GOLDEN_HUE,
    create_carrot,
    create_carrot_icons,
)
from quatro.graphics.animation.obstacles import (
    BALE_SIZE,
    MOLE_FRAMES,
    create_hay_bale,
    create_mole_frame,
)
from quatro.graphics.background import draw_background_from_asset
from quatro.graphics.countdown import Lights, create_picture_lights
from quatro.graphics.depth_sprite import (
    DepthSprite,
    add_fog,
    apply_fog,
    create_glow,
    create_soft_shadow,
)
from quatro.graphics.hud import draw_banner, draw_icons_gauge
from quatro.graphics.night_field import (
    Firefly,
    Path,
    Pebble,
    WheatRow,
    preload_wheat,
)
from quatro.graphics.particles import Particles
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

TRACK_WIDTH = 2.6 * WORLD_SCALE
Z_SOURCE = 30.0 * WORLD_SCALE
GOLDEN_PROBABILITY = 0.12
GOLDEN_SCORE = 3
GOLDEN_COLORS = [(255, 240, 150), (255, 214, 70), (255, 255, 255)]
CARROT_SIZE = (0.1 * TRACK_WIDTH, 10.2)
DUST_COLORS = [(150, 150, 160), (190, 190, 200), (110, 112, 128)]
SPARKLE_COLORS = [(255, 190, 60), (255, 236, 150), (255, 140, 40)]
CONFETTI_COLORS = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]


class Carrot(Collectible):
    """Floating carrot, sometimes golden. Sprites are shared by all the carrots."""

    sprite: Optional[DepthSprite] = None
    golden_sprite: Optional[DepthSprite] = None
    glow: Optional[DepthSprite] = None
    shadow: Optional[DepthSprite] = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.golden = False
        if Carrot.sprite is None:
            width = self.xy_size[1] * 180 / 480
            Carrot.sprite = DepthSprite(create_carrot(), width)
            Carrot.golden_sprite = DepthSprite(create_carrot(GOLDEN_HUE), width)
            glow = create_glow((170, 130, 40), 256)
            Carrot.glow = DepthSprite(glow, self.xy_size[1] * 1.8, foggy=False)
            Carrot.shadow = DepthSprite(create_soft_shadow(), width * 1.1)
            for sprite in (
                Carrot.sprite,
                Carrot.golden_sprite,
                Carrot.glow,
                Carrot.shadow,
            ):
                sprite.preload(3.0, 20.0, self.camera.focal_length)

    def on_recycle(self) -> None:
        self.golden = random.random() < GOLDEN_PROBABILITY
        self.score_multiplier = GOLDEN_SCORE if self.golden else 1

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        if not self.visible:
            return
        ground = pygame.Vector3(self.x, self.y, self.z)
        self.shadow.draw(screen, self.camera, ground, centered=True)
        floating = pygame.Vector3(0, 1.0 + 0.7 * math.sin(self.z * 0.25), 0)
        sprite = self.sprite
        if self.golden:
            sprite = self.golden_sprite
            center = ground + floating + pygame.Vector3(0, self.xy_size[1] / 2, 0)
            self.glow.draw(
                screen, self.camera, center, True, flags=pygame.BLEND_RGB_ADD
            )
        sprite.draw(screen, self.camera, ground + floating)
        # The collision box does not depend on the animation
        bottom = self.camera.project_with_scale(ground)
        top = self.camera.project(ground + pygame.Vector3(0, self.xy_size[1], 0))
        if bottom is not None and top is not None:
            x, y, scale = bottom
            width = self.xy_size[0] * scale
            self.bounding_box = pygame.Rect(x - width / 2, top.y, width, y - top.y)


class Obstacle(WallElement):
    """Makes the bunny tumble and lose a carrot. xy_size[0] is the width."""

    dust_colors = DUST_COLORS

    @property
    def lateral_position(self) -> float:
        return self.x

    def hits(self, player: Bunny) -> bool:
        """Real 3D distance: the bunny has to be really close. Hits only once."""
        reach = self.xy_size[0] * 0.42 + player.size * 0.25
        if (
            not self.enabled
            or abs(self.z - player.z) > 2.0
            or abs(self.lateral_position - player.x) > reach
        ):
            return False
        self.enabled = False
        return True


class Mole(Obstacle):
    """Goes out of its molehill when the bunny gets closer."""

    sprites: List[DepthSprite] = []
    OUT_START, OUT_END = 135.0, 118.0  # Depth where the mole starts to go out / is out

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not Mole.sprites:
            Mole.sprites = [
                DepthSprite(create_mole_frame(frame), self.xy_size[0], cache_size=100)
                for frame in range(MOLE_FRAMES)
            ]
            # Always fully out when it is close
            Mole.sprites[-1].preload(6.0, 20.0, self.camera.focal_length)

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        out = (self.OUT_START - self.z) / (self.OUT_START - self.OUT_END)
        frame = round(min(max(out, 0.0), 1.0) * (MOLE_FRAMES - 1))
        position = pygame.Vector3(self.x, self.y, self.z)
        self.sprites[frame].draw(screen, self.camera, position)


class HayBale(Obstacle):
    """Rolls from one side of the path to the other."""

    dust_colors = [(222, 172, 92), (196, 142, 74), (240, 206, 130)]
    shadow: Optional[DepthSprite] = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.phase = random.uniform(0, 2 * math.pi)
        if HayBale.shadow is None:
            HayBale.shadow = DepthSprite(create_soft_shadow(), self.xy_size[0] * 1.2)

    @property
    def lateral_position(self) -> float:
        return self.x + 6.0 * math.sin(self.z * 0.06 + self.phase)

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        x, size = self.lateral_position, self.xy_size[0]
        ground = pygame.Vector3(x, self.y, self.z)
        projection = self.camera.project_with_scale(
            ground + pygame.Vector3(0, size / 2, 0)
        )
        if projection is None:
            return
        self.shadow.draw(screen, self.camera, ground, centered=True)
        center_x, center_y, scale = projection
        # Rotated at each frame to roll smoothly
        angle = -math.degrees(x / (size / 2))
        image = pygame.transform.rotozoom(
            create_hay_bale(), angle, scale * size / BALE_SIZE
        )
        add_fog(image, self.camera.focal_length / scale)
        screen.blit(image, image.get_rect(center=(center_x, center_y)))


class Burrow(Hole):
    """Hole surrounded by the soil which has been dug"""

    def get_shapes(self) -> List[Shape]:
        center = pygame.Vector3(self.x, self.y, self.z)
        return [
            Ellipse(
                center + pygame.Vector3(0, 0, shift * self.xy_size[1]),
                self.xy_size[0] * size,
                0,
                apply_fog(color, self.z),
                size_z=self.xy_size[1] * size,
            )
            for size, shift, color in (
                (1.3, 0, (112, 92, 84)),
                (1.14, -0.02, (82, 64, 62)),
                (1.0, 0, (38, 28, 36)),
                (0.8, -0.06, (10, 8, 16)),
            )
        ]


def create_scenery(camera) -> List[MovingTrack]:
    """Path surrounded by wheat, from back to front."""
    preload_wheat(camera, TRACK_WIDTH, (3.0, 15.0))
    path = MovingTrack(
        Path,
        speed=SPEED,
        num_elements=32,
        z_source=Z_SOURCE * 1.5,
        xy_size=TRACK_WIDTH * 2.1,
        color=(255, 255, 255),
        camera=camera,
    )
    pebbles = MovingElement(
        Pebble,
        speed=SPEED,
        num_elements=24,
        z_source=Z_SOURCE,
        x_range=(-TRACK_WIDTH * 0.9, TRACK_WIDTH * 0.9),
        z_size=0.0,
        camera=camera,
    )
    wheat = [
        MovingTrack(
            WheatRow,
            speed=SPEED,
            num_elements=32,
            z_source=Z_SOURCE,
            x_source=sign * TRACK_WIDTH,
            camera=camera,
        )
        for sign in (-1, 1)
    ]
    fireflies = MovingElement(
        Firefly,
        speed=SPEED * 0.8,
        num_elements=16,
        z_source=Z_SOURCE,
        x_range=(-TRACK_WIDTH * 2, TRACK_WIDTH * 2),
        z_size=0.0,
        camera=camera,
    )
    return [path, pebbles, *wheat, fireflies]


def create_moving_elements(camera, difficulty: int) -> List[MovingElement]:
    """Carrots to collect, obstacles, and holes if it's not too easy."""
    common = dict(
        speed=SPEED,
        z_source=Z_SOURCE,
        x_range=(-TRACK_WIDTH * 0.6, TRACK_WIDTH * 0.6),
        z_size=0.0,
        camera=camera,
    )
    elements = [
        MovingElement(Mole, num_elements=4, xy_size=8.0, **common),
        MovingElement(HayBale, num_elements=3, xy_size=7.0, **common),
        MovingElement(Carrot, num_elements=10, xy_size=CARROT_SIZE, **common),
    ]
    for track in elements[:2]:
        for obstacle in track.elements:
            obstacle.z += 120.0  # Quiet start
    if difficulty > EASY:
        # Holes are on the ground: drawn before the carrots
        size = (0.2 * TRACK_WIDTH, 0.2 * TRACK_WIDTH)
        elements.insert(
            0, MovingElement(Burrow, num_elements=10, xy_size=size, **common)
        )
    return elements


def draw_sorted(
    tracks: List[MovingElement],
    screen: pygame.Surface,
    z_min: float = -math.inf,
    z_max: float = math.inf,
) -> None:
    """Draw the elements of all the tracks from back to front. Holes are on the ground: first."""
    elements = [
        element
        for track in tracks
        if track.visible
        for element in track.elements
        if z_min <= element.z < z_max
    ]
    elements.sort(key=lambda element: (not isinstance(element, Hole), -element.z))
    for element in elements:
        element.draw(screen)


def bump(
    player: Bunny, obstacle: Obstacle, particles: Particles, lost_carrot: bool
) -> None:
    play_sound("bounce")
    player.tumble()
    particles.burst(player.bounding_box.midbottom, obstacle.dust_colors, 30)
    if lost_carrot:
        particles.burst(player.bounding_box.center, SPARKLE_COLORS, 16, 450, 10)


def handle_collisions(
    player: Bunny,
    moving_elements: List[MovingElement],
    particles: Particles,
    score: int,
    debug_screen: Optional[pygame.Surface] = None,
) -> int:
    """Collect carrots, fall in holes. Returns the updated score."""
    for track in moving_elements:
        for element in track.elements:
            if isinstance(element, Obstacle):
                if not player.invincible and element.hits(player):
                    lost_carrot = score > 0
                    score = max(score - 1, 0)
                    bump(player, element, particles, lost_carrot)
                continue
            if not element.collide(player.bounding_box, debug_screen):
                continue
            score = max(score + element.score_multiplier, 0)
            if element.score_multiplier < 0:
                particles.burst(player.bounding_box.midbottom, DUST_COLORS, 30)
                player.y = RESTART_HEIGHT
                play_sound("booing")
            else:
                position = element.bounding_box.center
                if element.score_multiplier == GOLDEN_SCORE:
                    particles.burst(position, GOLDEN_COLORS, 60, 500, 9, 1.0)
                    play_sound("win")
                else:
                    particles.burst(position, SPARKLE_COLORS, 24)
                    play_sound("beep")
    return score


def update_fall(player: Bunny, particles: Particles, dt: float) -> None:
    """Gravity in action! Nothing can be collected until the bunny lands."""
    ground_level = 2.0 * player.size
    if player.y <= ground_level:
        return
    player.y = max(player.y - 50.0 * dt, ground_level)
    landed = player.y == ground_level
    player.enabled = landed
    player.in_the_air = not landed
    if landed:
        player.phase = 0.0
        landing = player.camera.project(pygame.Vector3(player.x, 0, player.z))
        particles.burst(landing, DUST_COLORS, 24, speed=260)


class BunnyScene(Scene):
    MUSIC = "chill_music"
    SOUNDS = ("beep", "booing", "bounce", "win", "shimmer_win")
    GOAL = "bunny"
    LOADING_COLOR = (20, 30, 60)

    def __init__(self, screen: pygame.Surface, body_control=None, *args, **kwargs):
        super().__init__(screen, body_control, *args, **kwargs)
        self.max_score = self.config.get(MAX_SCORE_WIN, 10)
        self.camera = create_camera(screen)
        self.scenery = create_scenery(self.camera)
        difficulty = self.config.get(DIFFICULTY, EASY)
        self.elements = create_moving_elements(self.camera, difficulty)
        self.player = Bunny(
            0.0,
            RESTART_HEIGHT,
            PLAYER_Z,
            size=5.0,
            animation_speed=10,
            camera=self.camera,
        )
        self.player.enabled = False  # Falls from the sky first
        self.player.in_the_air = True
        self.particles = Particles()
        self.follower = SmoothFollower()
        self.icons = create_carrot_icons()
        self.winning = False
        self.dt = 0.0  # Time to animate the bunny when it's drawn

    @classmethod
    def create_lights(cls, screen: pygame.Surface) -> Lights:
        draw_background_from_asset(screen, "night_wheat_field")
        return create_picture_lights(screen, [create_carrot()] * 3)

    def update(self, dt: float, keys=None) -> None:
        player = self.player
        WheatRow.time += dt
        self.particles.update(dt)
        self.countdown.update(dt)
        waiting = self.countdown.running
        self.dt = 0.0 if waiting else dt
        for track in self.scenery + self.elements:
            track.move(dt=self.dt)
        if player.enabled and not waiting:
            self.score = handle_collisions(
                player,
                self.elements,
                self.particles,
                self.score,
                debug_screen=self.screen if self.debug else None,
            )
        side_limit = TRACK_WIDTH - 1.5 * player.size
        update_lateral_position(
            player, self.body_control, TRACK_WIDTH, side_limit, self.follower, dt
        )
        update_fall(player, self.particles, dt)
        if keys is not None:
            handle_keyboard(keys, player, self.camera, dt)
        if self.score >= self.max_score and not self.winning:
            self._win()
        if self.winning:
            self._run_away(dt)

    def _win(self) -> None:
        self.winning = True
        voice.say("win", now=True)
        play_sound("shimmer_win")
        self.elements = []
        for track in self.scenery:
            track.toggle_pause(True)
        self.player.enabled = False

    def _run_away(self, dt: float) -> None:
        self.player.z += 20.0 * dt
        if random.random() < 8 * dt:
            position = (
                random.uniform(0.1, 0.9) * self.screen.get_width(),
                random.uniform(0.1, 0.5) * self.screen.get_height(),
            )
            self.particles.burst(position, CONFETTI_COLORS, 40, 500, 9, 1.2)
        self.finished = self.won = self.player.z > 100.0

    def draw(self) -> None:
        screen, player = self.screen, self.player
        draw_background_from_asset(screen, "night_wheat_field")
        for track in self.scenery:
            track.draw(screen)
        draw_sorted(self.elements, screen, z_min=player.z)
        player.draw_shadow(screen)
        player.draw(screen, dt=self.dt)
        self.dt = 0.0
        draw_sorted(self.elements, screen, z_max=player.z)
        if self.debug and player.bounding_box is not None:
            pygame.draw.rect(screen, RED, player.bounding_box, 1)
        self.particles.draw(screen)
        draw_icons_gauge(screen, *self.icons, self.score, self.max_score)
        if self.winning and not self.short:
            draw_banner(screen, "GAGNÉ !")
        elif not self.winning:
            self.countdown.draw()


def launch_running_bunny(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    return run_scene(
        BunnyScene,
        lambda: create_camera_controller(),
        resolution,
        debug,
        audio,
        game_config,
        controller,
        log_performance,
    )

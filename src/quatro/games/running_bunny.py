import math
import random
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.engine.endless_track import MovingElement, MovingTrack
from quatro.engine.primitives import Ellipse, Shape
from quatro.games.common import (
    DEFAULT_GAME_CONFIG,
    DIFFICULTY,
    EASY,
    MAX_SCORE_WIN,
    PLAYER_Z,
    RED,
    RESTART_HEIGHT,
    SCORE,
    SPEED,
    WIN,
    WORLD_SCALE,
    Collectible,
    Hole,
    create_camera,
    handle_keyboard,
    update_lateral_position,
)
from quatro.graphics.animation.bunny import Bunny
from quatro.graphics.animation.carrot import (
    ORANGE_HUE,
    RAINBOW_HUES,
    create_carrot,
    create_carrot_icons,
)
from quatro.graphics.background import draw_background_from_asset
from quatro.graphics.depth_sprite import DepthSprite, apply_fog, create_soft_shadow
from quatro.graphics.hud import draw_banner, draw_icons_gauge
from quatro.graphics.night_field import (
    Firefly,
    Path,
    Pebble,
    WheatRow,
    preload_wheat,
)
from quatro.graphics.particles import Particles
from quatro.sound.sound import (
    pause_all_sounds,
    play_sound,
    preload_sounds,
    stop_all_sounds,
    toggle_audio,
)
from quatro.system.input_handler import KeyDebouncer
from quatro.system.performance_tracker import PerformanceTracker
from quatro.system.quit import handle_quit
from quatro.system.window import init_screen

TRACK_WIDTH = 2.6 * WORLD_SCALE
Z_SOURCE = 30.0 * WORLD_SCALE
CARROT_SIZE = (0.1 * TRACK_WIDTH, 10.2)
DUST_COLORS = [(150, 150, 160), (190, 190, 200), (110, 112, 128)]
SPARKLE_COLORS = [(255, 190, 60), (255, 236, 150), (255, 140, 40)]
CONFETTI_COLORS = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]


class Carrot(Collectible):
    """Floating carrot. Sprites are shared by all the carrots."""

    sprites = {}
    shadow: Optional[DepthSprite] = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hue = ORANGE_HUE
        if not Carrot.sprites:
            width = self.xy_size[1] * 180 / 480
            for hue in (ORANGE_HUE, *RAINBOW_HUES):
                Carrot.sprites[hue] = DepthSprite(create_carrot(hue), width)
            Carrot.shadow = DepthSprite(create_soft_shadow(), width * 1.1)
            for sprite in (*Carrot.sprites.values(), Carrot.shadow):
                sprite.preload(3.0, 20.0, self.camera.focal_length)

    def randomize_color(self) -> None:
        self.hue = random.choice(RAINBOW_HUES)

    def standardize_color(self) -> None:
        self.hue = ORANGE_HUE

    def draw(self, screen: pygame.Surface) -> None:
        self.back = self.front = self.z
        if not self.visible:
            return
        ground = pygame.Vector3(self.x, self.y, self.z)
        self.shadow.draw(screen, self.camera, ground, centered=True)
        floating = pygame.Vector3(0, 1.0 + 0.7 * math.sin(self.z * 0.25), 0)
        self.sprites[self.hue].draw(screen, self.camera, ground + floating)
        # The collision box does not depend on the animation
        bottom = self.camera.project_with_scale(ground)
        top = self.camera.project(ground + pygame.Vector3(0, self.xy_size[1], 0))
        if bottom is not None and top is not None:
            x, y, scale = bottom
            width = self.xy_size[0] * scale
            self.bounding_box = pygame.Rect(x - width / 2, top.y, width, y - top.y)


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
    """Carrots to collect, and holes to avoid if it's not too easy."""
    common = dict(
        speed=SPEED,
        num_elements=10,
        z_source=Z_SOURCE,
        x_range=(-TRACK_WIDTH * 0.6, TRACK_WIDTH * 0.6),
        z_size=0.0,
        camera=camera,
    )
    elements = [MovingElement(Carrot, xy_size=CARROT_SIZE, **common)]
    if difficulty > EASY:
        # Holes are on the ground: drawn before the carrots
        size = (0.2 * TRACK_WIDTH, 0.2 * TRACK_WIDTH)
        elements.insert(0, MovingElement(Burrow, xy_size=size, **common))
    return elements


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
            if not element.collide(player.bounding_box, debug_screen):
                continue
            score = max(score + element.score_multiplier, 0)
            if element.score_multiplier < 0:
                particles.burst(player.bounding_box.midbottom, DUST_COLORS, 30)
                player.y = RESTART_HEIGHT
                play_sound("booing")
            else:
                particles.burst(element.bounding_box.center, SPARKLE_COLORS, 24)
                play_sound("beep")
                for carrot in track.elements:
                    if score >= 3 and score % 2 == 1:
                        carrot.randomize_color()
                    else:
                        carrot.standardize_color()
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


def launch_running_bunny(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    performance_tracker = PerformanceTracker() if log_performance else None
    max_score = game_config.get(MAX_SCORE_WIN, 10)
    context = {WIN: False, SCORE: 0}
    screen = init_screen(resolution)
    toggle_audio(audio)
    preload_sounds("beep", "booing", "shimmer_win")
    key_debouncer = KeyDebouncer(cooldown_ms=200)
    camera = create_camera(screen)
    moving_tracks = create_scenery(camera)
    moving_elements = create_moving_elements(camera, game_config.get(DIFFICULTY, EASY))
    player = Bunny(
        0.0, RESTART_HEIGHT, PLAYER_Z, size=5.0, animation_speed=10, camera=camera
    )
    player.enabled = False  # Falls from the sky first
    player.in_the_air = True
    particles = Particles()
    icon, empty_icon = create_carrot_icons()
    body_control = create_camera_controller() if WEBCAM in controller else None
    play_sound("chill_music", loop=-1)

    clock = pygame.time.Clock()
    score = 0
    dt = 0
    running = True
    pause = False
    winning = False
    while running:
        keys = pygame.key.get_pressed()
        running = handle_quit(keys, context)

        # Draw and move the world
        draw_background_from_asset(screen, "night_wheat_field")
        if not pause:
            WheatRow.time += dt
            particles.update(dt)
        for track in moving_tracks + moving_elements:
            track.move(dt=dt)
        for track in moving_tracks:
            track.draw(screen)
        for track in moving_elements:
            track.draw(screen, z_min=player.z)
        player.draw_shadow(screen)
        player.draw(screen, dt=dt)
        for track in moving_elements:  # Closer than the player
            track.draw(screen, z_max=player.z)
        if player.enabled and not pause:
            score = handle_collisions(
                player,
                moving_elements,
                particles,
                score,
                debug_screen=screen if debug else None,
            )
        if debug and player.bounding_box is not None:
            pygame.draw.rect(screen, RED, player.bounding_box, 1)
        particles.draw(screen)
        draw_icons_gauge(screen, icon, empty_icon, score, max_score)

        # Controls
        side_limit = TRACK_WIDTH - 1.5 * player.size
        update_lateral_position(player, body_control, TRACK_WIDTH, side_limit)
        update_fall(player, particles, dt)
        if KEYBOARD in controller:
            handle_keyboard(keys, player, camera, dt)
            if key_debouncer.is_key_pressed(pygame.K_p, keys=keys):
                pause = not pause
                pause_all_sounds(pause)
                for track in moving_tracks + moving_elements:
                    track.toggle_pause(pause or winning)
                for track in moving_elements:
                    track.toggle_visibility(not pause)
        if pause:
            draw_banner(screen, "PAUSE")
        player.toggle_pause(pause)

        # Win event: the bunny runs away
        if score >= max_score and not winning:
            winning = True
            play_sound("shimmer_win")
            moving_elements = []
            for track in moving_tracks:
                track.toggle_pause(True)
            player.enabled = False
        if winning and not pause:
            player.z += 20.0 * dt
            draw_banner(screen, "YOU WIN!")
            if random.random() < 8 * dt:
                position = (
                    random.uniform(0.1, 0.9) * screen.get_width(),
                    random.uniform(0.1, 0.5) * screen.get_height(),
                )
                particles.burst(position, CONFETTI_COLORS, 40, 500, 9, 1.2)
            if player.z > 100.0:
                running = False
                context[WIN] = True

        if performance_tracker:
            performance_tracker.track_performance()
        pygame.display.flip()
        dt = clock.tick(60) / 1000
    context[SCORE] = score
    stop_all_sounds()
    if body_control is not None:
        body_control.release_resources()
    return context

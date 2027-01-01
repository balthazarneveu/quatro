import math
import random
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.engine.endless_track import MovingElement
from quatro.engine.pinhole_camera import Camera
from quatro.engine.primitives import Ellipse, Shape
from quatro.engine.smoothing import SmoothFollower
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
    YELLOW,
    Collectible,
    Hole,
    create_camera,
    handle_keyboard,
    update_lateral_position,
)
from quatro.graphics.animation.lion import Lion
from quatro.graphics.animation.smash_effect import SmashEffect
from quatro.graphics.background import draw_background_from_asset
from quatro.graphics.canvas import Canvas
from quatro.graphics.countdown import (
    COUNTDOWN_SOUNDS,
    Countdown,
    create_picture_lights,
    draw_loading,
)
from quatro.graphics.hud import draw_banner, draw_gauge, draw_text
from quatro.sound.sound import (
    pause_all_sounds,
    play_sound,
    preload_sounds,
    stop_all_sounds,
    toggle_audio,
)
from quatro.sound.voice import voice
from quatro.system.input_handler import KeyDebouncer
from quatro.system.performance_tracker import PerformanceTracker
from quatro.system.quit import handle_quit
from quatro.system.window import init_screen

TRACK_WIDTH = 1.3 * WORLD_SCALE
Z_SOURCE = 7.5 * WORLD_SCALE
ROCK_SIZE = 0.7 * WORLD_SCALE
GROUND_LEVEL = 0.0
QUIET_START = 80.0  # Obstacles are further away at the beginning
SIDE_LIMIT = TRACK_WIDTH
HIT_FALL_SPEED = 20.0  # Base fall speed after being hit
DODGER_BLUE = (30, 144, 255)


class Rock(Collectible):
    """Rolling rock: bumpy trajectory, with a darker spot giving the illusion of rotation."""

    def __init__(self, *args, score_multiplier: float = -1, **kwargs):
        super().__init__(*args, score_multiplier=score_multiplier, **kwargs)
        self.spot_color = [max(channel - 30, 0) for channel in self.color]

    def get_shapes(self) -> List[Shape]:
        z = self.z
        width, height = self.xy_size
        # Sum of oscillations at several frequencies, and a bit of jitter
        bump_x = (
            math.cos(z * 0.4) * 0.008
            + math.cos(z * 0.9 + 0.7) * 0.005
            + math.sin(z * 0.15 + 1.1) * 0.004
            + math.sin(z * 2.5) * 0.02
        ) * width
        bump_y = (
            math.sin(z * 0.3) * 0.015
            + math.sin(z * 1.2 + 0.5) * 0.008
            + math.sin(z * 0.1 - 0.3) * 0.01
            + math.cos(z * 2.8) * 0.02
        ) * height
        center = pygame.Vector3(self.x + bump_x, self.y + height + bump_y, self.back)
        shapes = [Ellipse(center, width, height, self.color)]

        phase = z * 0.8
        if math.cos(phase) > 0:  # The spot is on the visible side of the rock
            spot_center = center + pygame.Vector3(
                0, math.sin(phase) * height * 0.475, 0
            )
            shapes.append(
                Ellipse(spot_center, width * 0.1, height * 0.1, self.spot_color)
            )
        return shapes


class Raindrop(Collectible):
    COLOR = (100, 100, 255)
    HIGHLIGHT_COLOR = (220, 220, 255)

    def get_hitbox(self, player_box: pygame.Rect) -> pygame.Rect:
        return player_box  # Drink with the whole body

    def get_shapes(self) -> List[Shape]:
        width, height = self.xy_size[0] * 0.6, self.xy_size[1]
        center = pygame.Vector3(self.x, self.y + height / 2, self.back)
        return [
            Ellipse(center, width, height, self.COLOR),
            Ellipse(
                center + pygame.Vector3(width * 0.2, -height * 0.2, 0),
                width * 0.3,
                height * 0.3,
                self.HIGHLIGHT_COLOR,
                angle=-20,
            ),
        ]


class RainManager:
    """Successive showers, each one at a random lateral position."""

    START_DELAY = 4.0  # seconds
    SPAWN_INTERVAL = 0.05  # seconds
    SPAWN_HEIGHT = 50.0
    FALL_SPEED = 12.0
    DROPS_PER_SHOWER = 51
    # The next shower starts when there are less raindrops than this
    RESTART_THRESHOLD = 40

    def __init__(
        self, track_width: float, camera: Camera, score_multiplier: float = 0.1
    ):
        self.track_width = track_width
        self.rainfall_width = track_width / 4.0
        self.camera = camera
        self.score_multiplier = score_multiplier
        self.raindrops: List[Raindrop] = []
        self.timer = 0.0
        self.started = False
        self.drops_spawned = 0
        self.sample_rainfall_location()

    def sample_rainfall_location(self) -> None:
        self.rainfall_location = random.uniform(
            -self.track_width / 2, self.track_width / 2
        )

    def start_shower(self) -> None:
        play_sound("rainfall")
        self.drops_spawned = 0

    def update(self, dt: float) -> None:
        self.timer += dt
        if not self.started:
            if self.timer >= self.START_DELAY:
                self.started = True
                self.start_shower()
            return

        if (
            self.drops_spawned >= self.DROPS_PER_SHOWER
            and len(self.raindrops) < self.RESTART_THRESHOLD
        ):
            self.sample_rainfall_location()
            self.start_shower()
        if (
            self.drops_spawned < self.DROPS_PER_SHOWER
            and self.timer >= self.SPAWN_INTERVAL
        ):
            self.timer = 0.0
            self.spawn_raindrop()

        for drop in self.raindrops:
            drop.y -= self.FALL_SPEED * dt
        self.raindrops = [drop for drop in self.raindrops if drop.y > 0]

    def spawn_raindrop(self) -> None:
        self.drops_spawned += 1
        x = self.rainfall_location + random.uniform(
            -self.rainfall_width, self.rainfall_width
        )
        self.raindrops.append(
            Raindrop(
                x=x,
                y=self.SPAWN_HEIGHT,
                z=PLAYER_Z + random.uniform(-15, 0),
                xy_size=(0.5, 0.8),
                camera=self.camera,
                score_multiplier=self.score_multiplier,
            )
        )

    def draw(self, screen: pygame.Surface) -> None:
        for drop in self.raindrops:
            drop.draw(screen)


def create_moving_elements(camera: Camera, difficulty: int) -> List[MovingElement]:
    """Obstacles: rocks, and holes if it's not too easy."""
    common = dict(
        speed=SPEED,
        z_source=Z_SOURCE,
        x_range=(-TRACK_WIDTH * 0.6, TRACK_WIDTH * 0.6),
        z_size=0.0,
        camera=camera,
    )
    elements = [
        MovingElement(
            Rock,
            num_elements=2,
            xy_size=(ROCK_SIZE, ROCK_SIZE),
            color=(100, 100, 100),
            **common,
        )
    ]
    if difficulty > EASY:
        elements.append(
            MovingElement(
                Hole,
                num_elements=10,
                xy_size=(0.2 * TRACK_WIDTH, 0.2 * TRACK_WIDTH),
                **common,
            )
        )
    for track in elements:
        for obstacle in track.elements:
            obstacle.z += QUIET_START
    return elements


def handle_collisions(
    player: Lion,
    raindrops: List[Raindrop],
    moving_elements: List[MovingElement],
    smash_effect: SmashEffect,
    score: float,
    debug_screen: Optional[pygame.Surface] = None,
) -> float:
    """Drink raindrops, get smashed by obstacles. Returns the updated score."""
    for drop in raindrops:
        if drop.collide(player.bounding_box, debug_screen):
            score += drop.score_multiplier
    for track in moving_elements:
        for obstacle in track.elements:
            if obstacle.collide(player.bounding_box, debug_screen):
                score += obstacle.score_multiplier
                play_sound("rock_hits_lion")
                smash_effect.start()
                player.y = RESTART_HEIGHT
                player.set_action("dizzy")
                player.is_hit = True
                player.hit_timer = 0.0
                player.enabled = False  # Hidden during the smash effect
    return max(score, 0)


def update_fall(player: Lion, smash_effect: SmashEffect, dt: float) -> None:
    """Gravity in action! After a hit, wait for the end of the smash effect to fall."""
    if player.y <= GROUND_LEVEL:
        return
    player.can_collide = False
    if not player.is_hit:
        height_ratio = (player.y - GROUND_LEVEL) / RESTART_HEIGHT
        player.y -= max(10.0, 80.0 * height_ratio) * dt
    elif smash_effect.is_finished():
        player.enabled = True
        player.hit_timer += dt
        player.y -= HIT_FALL_SPEED * (1 + player.hit_timer * 2) * dt

    if player.y < GROUND_LEVEL:  # Landed
        player.y = GROUND_LEVEL
        player.enabled = True
        player.can_collide = True
        player.is_hit = False
        player.set_action("idle")


def create_drop() -> pygame.Surface:
    """Big drop of water, for the countdown"""
    canvas = Canvas(150, 190, border=6)
    points = [(0, -84)]
    for angle in range(-35, 216, 10):
        x, y = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        points.append((54 * x, 26 + 54 * y))
    canvas.polygon(points, (74, 158, 255))
    canvas.ellipse(6, 34, 78, 74, (116, 190, 255), outlined=False)
    canvas.ellipse(-20, 12, 18, 32, (235, 246, 255), 25, outlined=False)
    return canvas.get()


def launch_thirsty_lion(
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
    voice.reset("groovy_shake")
    draw_background_from_asset(screen, "jungle_volcano")
    lights = create_picture_lights(screen, [create_drop()] * 3)
    countdown = Countdown(screen, lights, goal="lion")
    draw_loading(screen, countdown.lights)
    preload_sounds("rainfall", "rock_hits_lion", "roars", *COUNTDOWN_SOUNDS)
    key_debouncer = KeyDebouncer(cooldown_ms=200)
    camera = create_camera(screen)
    smash_effect = SmashEffect(*screen.get_size())
    rain_manager = RainManager(track_width=TRACK_WIDTH, camera=camera)
    moving_elements = create_moving_elements(camera, game_config.get(DIFFICULTY, EASY))
    player = Lion(0.0, RESTART_HEIGHT, PLAYER_Z, size=3.0, camera=camera)
    body_control = create_camera_controller() if WEBCAM in controller else None
    play_sound("groovy_shake", loop=-1)

    follower = SmoothFollower()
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
        draw_background_from_asset(screen, "jungle_volcano")
        if not pause:
            voice.update(dt)
            countdown.update(dt)
        waiting = countdown.running
        for track in moving_elements:
            track.move(dt=0 if waiting else dt)
            track.draw(screen)
        if player.can_collide and not pause and not waiting:
            score = handle_collisions(
                player,
                rain_manager.raindrops,
                moving_elements,
                smash_effect,
                score,
                debug_screen=screen if debug else None,
            )
        player.draw(screen, dt=dt)
        if debug and player.bounding_box is not None:
            pygame.draw.rect(screen, RED, player.bounding_box, 1)
        draw_gauge(screen, score, max_score, DODGER_BLUE, YELLOW)

        # Controls
        update_lateral_position(
            player, body_control, TRACK_WIDTH, SIDE_LIMIT, follower, dt
        )
        update_fall(player, smash_effect, dt)
        if KEYBOARD in controller:
            handle_keyboard(keys, player, camera, dt)
            if key_debouncer.is_key_pressed(pygame.K_p, keys=keys):
                pause = not pause
                pause_all_sounds(pause)
                for track in moving_elements:
                    track.toggle_pause(pause)
                    track.toggle_visibility(not pause)
        if pause:
            draw_text(screen, "PAUSE")
        player.toggle_pause(pause)

        # Win event: the lion walks away
        if score >= max_score and not winning:
            winning = True
            voice.say("win", now=True)
            play_sound("roars")
            moving_elements = []
            player.can_collide = False
        if winning and not pause:
            player.z += 10.0 * dt
            draw_banner(screen, "GAGNÉ !")
            if player.z > 100.0:
                running = False
                context[WIN] = True

        if not pause:
            rain_manager.update(dt)
            smash_effect.update(dt)
        rain_manager.draw(screen)
        smash_effect.draw(screen)
        if not pause and not winning:
            countdown.draw()

        if performance_tracker:
            performance_tracker.track_performance()
        pygame.display.flip()
        dt = clock.tick(60) / 1000
    context[SCORE] = score
    stop_all_sounds()
    if body_control is not None:
        body_control.release_resources()
    return context

"""Steer a boat by leaning, rescue the animals and bring them back to the lighthouse."""

import math
import random
from functools import lru_cache
from typing import Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.engine.pinhole_camera import Camera
from quatro.engine.smoothing import SmoothFollower
from quatro.games.common import DEFAULT_GAME_CONFIG, DIFFICULTY, EASY, SCORE, WIN
from quatro.games.rescue_world import (
    BUMPED,
    DELIVERED,
    HARBOUR_RADIUS,
    LOST,
    PICKED_UP,
    SAVED,
    TOWED,
    TURBO,
    WAITING,
    World,
    steering_from_lean,
)
from quatro.graphics.animation import sea_sprites
from quatro.graphics.canvas import vertical_gradient
from quatro.graphics.depth_sprite import DepthSprite
from quatro.graphics.hud import draw_banner, get_font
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

BOAT_Z = 62.0  # Distance between the camera and the boat
CAMERA_HEIGHT, CAMERA_PITCH = 42.0, -18.0
BOAT_WIDTH = 21.0
CALIBRATION_DURATION = 2.0  # seconds
MAX_NEUTRAL_LEAN = 8.0  # degrees. The camera may not be perfectly straight
LOST_PLAYER_DELAY = 1.5  # seconds before stopping the boat
WIN_DURATION = 8.0
STAR_TIMES = (100.0, 160.0)  # Less than this for 3 stars, 2 stars

WAVE_TILE = 150.0  # The pattern of the waves is repeated
SPLASH = [(255, 255, 255), (190, 236, 250), (130, 210, 236)]
CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]


class LeanControl:
    """Steering between -1 and 1, from the lean of the player or the keyboard."""

    def __init__(self, body_control=None):
        self.body_control = body_control
        self.follower = SmoothFollower(0.2)
        self.steering = 0.0
        self.neutral = 0.0
        self.samples = []
        self.calibration = 0.0  # Duration
        self.missing = 0.0  # Time without seeing the player

    @property
    def ready(self) -> bool:
        return self.body_control is None or self.calibration >= CALIBRATION_DURATION

    @property
    def player_visible(self) -> bool:
        return self.body_control is None or self.missing < LOST_PLAYER_DELAY

    def update(self, dt: float, keys=None) -> None:
        target = 0.0
        if self.body_control is not None:
            self.body_control.process_webcam()
            lean = self.body_control.current_lean
            self.missing = self.missing + dt if lean is None else 0.0
            if lean is not None and not self.ready:
                self._calibrate(lean, dt)
            elif self.ready:
                target = steering_from_lean(lean, self.neutral)
        if keys is not None:
            direction = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
            if direction:
                target = float(direction)
                # It's possible to play without standing in front of the camera
                self.missing = 0.0
                self.calibration = CALIBRATION_DURATION
        self.steering = self.follower.update(self.steering, target, dt)

    def _calibrate(self, lean: float, dt: float) -> None:
        """The player stands straight at the beginning."""
        self.samples.append(lean)
        self.calibration += dt
        median = sorted(self.samples)[len(self.samples) // 2]
        self.neutral = min(max(median, -MAX_NEUTRAL_LEAN), MAX_NEUTRAL_LEAN)


@lru_cache(maxsize=300)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    image = pygame.transform.rotozoom(image, angle, 1.0)
    image.set_alpha(255, pygame.RLEACCEL)
    return image


class SeaView:
    """Draw the world from behind the boat"""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.camera = Camera(
            y=CAMERA_HEIGHT,
            focal_length=700.0 * self.zoom,
            w=self.width,
            h=self.height,
            pitch=CAMERA_PITCH,
        )
        self.focal = self.camera.focal_length
        self.horizon = int(self.camera.project(pygame.Vector3(0, 0, 1e6)).y)
        self.time = 0.0
        self.roll = 0.0
        self.particles = Particles()
        self.wake = []  # x, z, age
        self.wake_timer = 0.0
        self._load()

    def _load(self) -> None:
        # Number of pixels of the panorama for a full turn
        sky_width = int(2 * math.pi * self.focal)
        self.sky = sea_sprites.create_sky(sky_width, self.horizon)
        sea_colors = [(150, 214, 226), (64, 176, 206), (36, 150, 194), (22, 122, 176)]
        self.sea = vertical_gradient(self.width, self.height - self.horizon, sea_colors)

        def sprite(image, width, **kwargs):
            return DepthSprite(image, width, fog_color=sea_sprites.HAZE, **kwargs)

        self.animal_images = [
            sea_sprites.create_animal(name) for name in sea_sprites.ANIMALS
        ]
        self.animals = [sprite(image, 13.0) for image in self.animal_images]
        # These ones are big: keep less of them in memory
        self.islands = [
            sprite(sea_sprites.create_island(kind), 60.0, cache_size=40)
            for kind in range(3)
        ]
        lighthouse = sea_sprites.create_lighthouse()
        self.lighthouse = sprite(lighthouse, 62.0, cache_size=40)
        self.shark = sprite(sea_sprites.create_shark(), 20.0)
        self.buoys = [
            sprite(sea_sprites.create_buoy(color), 9.0)
            for color in ((236, 74, 74), (70, 190, 110))
        ]
        self.wavelet = sprite(sea_sprites.create_wavelet(), 11.0)
        self.foams = [
            sprite(sea_sprites.create_foam(alpha), 11.0 - index)
            for index, alpha in enumerate((60, 100, 150, 200))
        ]
        scale = self.camera.project_with_scale(pygame.Vector3(0, 0, BOAT_Z))[2]
        boat = sea_sprites.create_boat()
        boat_size = (BOAT_WIDTH * scale, BOAT_WIDTH * scale * 1.1)
        # Twice taller and centered on the water line: rotates around the right point
        small = pygame.transform.smoothscale(boat, boat_size)
        self.boat = pygame.Surface((boat_size[0], 2 * boat_size[1]), pygame.SRCALPHA)
        self.boat.blit(small, (0, 0))
        rng = random.Random(1)
        self.waves = [
            (rng.uniform(0, WAVE_TILE), rng.uniform(0, WAVE_TILE), rng.uniform(0, 6))
            for _ in range(16)
        ]
        icon_size = round(74 * self.zoom), round(78 * self.zoom)
        self.icons = [
            pygame.transform.smoothscale(image, icon_size)
            for image in self.animal_images
        ]
        self.dark_icons = []
        for icon in self.icons:
            dark = icon.copy()
            dark.fill((40, 60, 90, 120), special_flags=pygame.BLEND_RGBA_MULT)
            self.dark_icons.append(dark)
        small_lighthouse = (round(66 * self.zoom), round(88 * self.zoom))
        self.lighthouse_icon = pygame.transform.smoothscale(
            lighthouse, small_lighthouse
        )
        self.arrow = pygame.transform.rotozoom(sea_sprites.create_arrow(), 0, self.zoom)
        self.wheel = pygame.transform.rotozoom(sea_sprites.create_wheel(), 0, self.zoom)

    def to_view(self, world: World, x: float, z: float, y: float = 0.0):
        """Position relative to the camera, which follows the boat"""
        dx, dz = x - world.boat.x, z - world.boat.z
        return pygame.Vector3(
            dx * self.cos - dz * self.sin, y, dx * self.sin + dz * self.cos + BOAT_Z
        )

    def update(self, world: World, steering: float, dt: float) -> None:
        self.time += dt
        self.particles.update(dt)
        self.roll += (steering - self.roll) * min(1.0, 6 * dt)
        for foam in self.wake:
            foam[2] += dt
        self.wake = [foam for foam in self.wake if foam[2] < 1.5]
        self.wake_timer += dt * world.speed
        if self.wake_timer > 5.0:
            self.wake_timer = 0.0
            heading = math.radians(world.heading)
            for side in (-5.0, 5.0):
                x = world.boat.x + side * math.cos(heading) - 3 * math.sin(heading)
                z = world.boat.z - side * math.sin(heading) - 3 * math.cos(heading)
                self.wake.append([x, z, 0.0])

    def splash(self, world: World, element, colors, count: int = 30) -> None:
        position = self.camera.project(self.to_view(world, element.x, element.z, 5.0))
        if position is not None:
            size = 10 * self.zoom
            self.particles.burst(position, colors, count, 420 * self.zoom, size, 0.9)

    def draw(self, world: World) -> None:
        heading = math.radians(world.heading)
        self.sin, self.cos = math.sin(heading), math.cos(heading)
        self._draw_background(world)
        self._draw_harbour(world)
        for x, z, age in self.wake:
            level = min(3, int((1.5 - age) / 1.5 * 4))
            self._draw_flat(self.foams[level], self.to_view(world, x, z))
        for z, draw in sorted(self._elements(world), key=lambda e: -e[0]):
            draw()
        self.particles.draw(self.screen)

    def _draw_background(self, world: World) -> None:
        width = self.sky.get_width()
        x = -int(world.heading / 360 * width) % width
        self.screen.blit(self.sky, (x - width, 0))
        if x < self.width:
            self.screen.blit(self.sky, (x, 0))
        self.screen.blit(self.sea, (0, self.horizon))
        # Waves: the same tile is repeated around the boat
        center_x = world.boat.x + 100 * self.sin
        center_z = world.boat.z + 100 * self.cos
        for wave_x, wave_z, phase in self.waves:
            height = math.sin(self.time * 1.6 + phase)
            if height < -0.5:
                continue
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    x = (wave_x - center_x) % WAVE_TILE + center_x
                    z = (wave_z - center_z) % WAVE_TILE + center_z
                    x, z = x + (i - 0.5) * WAVE_TILE, z + (j - 0.5) * WAVE_TILE
                    self._draw_flat(self.wavelet, self.to_view(world, x, z, height))

    def _draw_flat(self, sprite: DepthSprite, position: pygame.Vector3) -> None:
        if position.z > 12 and abs(position.x) < position.z * 0.75 + 15:
            sprite.draw(self.screen, self.camera, position)

    def _draw_harbour(self, world: World) -> None:
        """Circle on the water, where the animals have to be dropped"""
        if not world.towed:
            return
        radius = HARBOUR_RADIUS + 1.5 * math.sin(self.time * 4)
        points = []
        for step in range(32):
            angle = step * math.pi / 16
            x, z = radius * math.cos(angle), radius * math.sin(angle)
            view = self.to_view(world, x, z)
            points.append(self.camera.project(view) if view.z > 10 else None)
        for start, end in zip(points, points[1:] + points[:1]):
            if start is not None and end is not None:
                pygame.draw.line(self.screen, (255, 232, 120), start, end, 5)

    def _elements(self, world: World):
        """Depth of each visible element, and the function drawing it"""
        for island in world.islands:
            yield from self._big(world, self.islands[island.kind], island)
        yield from self._big(world, self.lighthouse, world.lighthouse)
        for gate in world.gates:
            for sprite, (x, z) in zip(self.buoys, gate.buoys()):
                bob = math.sin(self.time * 2 + x)
                yield from self._small(world, sprite, x, z, bob)
        for shark in world.sharks:
            bob = math.sin(self.time * 3 + shark.home.x)
            yield from self._small(world, self.shark, shark.x, shark.z, bob)
        for index, animal in enumerate(world.animals):
            x, z = animal.x, animal.z
            bob = 0.8 * math.sin(self.time * 3 + index)
            if animal.state == SAVED:
                # Having a party on the beach
                angle = math.radians(world.heading + 180 + (index - 2.5) * 24)
                x, z = 29 * math.sin(angle), 29 * math.cos(angle)
                bob = 4 * abs(math.sin(self.time * 5 + index))
            elif animal.state == WAITING:
                bob += 3 * max(0.0, math.sin(self.time * 6 + index))  # Calls for help
            yield from self._small(world, self.animals[index], x, z, bob)
        yield BOAT_Z, self._draw_boat

    def _small(self, world: World, sprite: DepthSprite, x, z, y):
        position = self.to_view(world, x, z, y)
        if position.z > 14 and abs(position.x) < position.z * 0.75 + 20:
            yield position.z, lambda: sprite.draw(self.screen, self.camera, position)

    def _big(self, world: World, sprite: DepthSprite, element):
        position = self.to_view(world, element.x, element.z)
        if position.z < 40 or abs(position.x) > position.z * 0.75 + 50:
            return

        def draw():
            if position.z >= BOAT_Z:
                sprite.draw(self.screen, self.camera, position)
                return
            # Between the camera and the boat: transparent, not to hide the boat
            x, y, scale = self.camera.project_with_scale(position)
            image = sprite.get(scale, self.focal).copy()
            image.set_alpha(int(255 * (position.z - 40) / (BOAT_Z - 40)))
            self.screen.blit(image, image.get_rect(midbottom=(x, y)))

        yield position.z, draw

    def _draw_boat(self) -> None:
        bob = 0.5 * math.sin(self.time * 2.4)
        center = self.camera.project(pygame.Vector3(0, bob - 1.0, BOAT_Z))
        angle = -15 * self.roll + 1.5 * math.sin(self.time * 1.7)
        image = rotate(self.boat, round(angle))
        self.screen.blit(image, image.get_rect(center=center))

    def draw_hud(self, world: World, steering: float) -> None:
        """Animals to rescue, arrow showing the way, and steering wheel"""
        step = self.width / len(self.icons)
        for index, animal in enumerate(world.animals):
            icon = self.dark_icons[index]
            if animal.state != WAITING:
                icon = self.icons[index]
            rect = icon.get_rect(midtop=((index + 0.5) * step, 12 * self.zoom))
            if animal.state == TOWED:  # Not saved yet
                rect.y += 6 * self.zoom * (1 + math.sin(self.time * 7 + index))
            self.screen.blit(icon, rect)
            if animal.state == SAVED:
                points = [(-14, 0), (-4, 10), (16, -12)]
                x, y = rect.midbottom
                points = [
                    (x + dx * self.zoom, y + (dy + 16) * self.zoom) for dx, dy in points
                ]
                pygame.draw.lines(self.screen, (40, 130, 70), False, points, 11)
                pygame.draw.lines(self.screen, (140, 250, 150), False, points, 6)
        if not world.finished:
            self._draw_arrow(world)
        wheel = rotate(self.wheel, round(-90 * steering / 3) * 3)
        center = self.width / 2, self.height - 80 * self.zoom
        self.screen.blit(wheel, wheel.get_rect(center=center))

    def _draw_arrow(self, world: World) -> None:
        target = world.target()
        icon = self.lighthouse_icon
        if target is not world.lighthouse:
            icon = self.icons[target.kind]
        center = pygame.Vector2(self.width / 2, 268 * self.zoom)
        angle = world.target_angle()
        offset = pygame.Vector2(0, -88 * self.zoom).rotate(angle)
        pygame.draw.circle(self.screen, (255, 255, 255), center, 54 * self.zoom)
        pygame.draw.circle(self.screen, (40, 34, 70), center, 54 * self.zoom, 3)
        size = icon.get_rect(center=center)
        self.screen.blit(icon, size)
        arrow = rotate(self.arrow, round(-angle / 3) * 3)
        self.screen.blit(arrow, arrow.get_rect(center=center + offset))


def count_stars(duration: float) -> int:
    return 3 - sum(duration > limit for limit in STAR_TIMES)


def draw_victory(screen: pygame.Surface, duration: float, zoom: float) -> None:
    draw_banner(screen, "GAGNÉ !", round(150 * zoom))
    center = pygame.Vector2(screen.get_width() / 2, screen.get_height() * 0.36)
    for index in range(3):
        won = index < count_stars(duration)
        points = []
        for step in range(10):
            radius = (62 if step % 2 == 0 else 27) * zoom
            point = pygame.Vector2(0, -radius).rotate(step * 36)
            points.append(center + point + ((index - 1) * 140 * zoom, 0))
        pygame.draw.polygon(screen, (255, 214, 70) if won else (90, 110, 140), points)
        pygame.draw.polygon(screen, (120, 70, 20), points, max(2, round(5 * zoom)))
    minutes, seconds = divmod(int(duration), 60)
    font = get_font(round(80 * zoom))
    text = font.render(f"{minutes}:{seconds:02d}", True, (40, 34, 70))
    screen.blit(text, text.get_rect(center=center + (0, 110 * zoom)))


def handle_events(events, world: World, view: SeaView) -> None:
    """Sounds and splashes"""
    for event, element in events:
        if event == PICKED_UP:
            play_sound("beep")
            view.splash(world, element, SPLASH)
        elif event == DELIVERED:
            play_sound("win")
            view.splash(world, element, CONFETTI)
        elif event == TURBO:
            play_sound("win")
            view.splash(world, element, CONFETTI, 20)
        elif event == LOST:
            play_sound("booing")
            view.splash(world, element, SPLASH, 50)
        elif event == BUMPED:
            play_sound("bounce")
            view.splash(world, world.boat, SPLASH, 20)


def launch_boat_rescue(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    performance_tracker = PerformanceTracker() if log_performance else None
    context = {WIN: False, SCORE: 0}
    screen = init_screen(resolution)
    toggle_audio(audio)
    view = SeaView(screen)
    screen.blit(view.sky, (0, 0))
    screen.blit(view.sea, (0, view.horizon))
    draw_banner(screen, "3, 2, 1...", round(110 * view.zoom))
    pygame.display.flip()  # The camera needs a few seconds
    preload_sounds("beep", "win", "booing", "bounce", "shimmer_win")
    world = World(num_sharks=2 + game_config.get(DIFFICULTY, EASY))
    body_control = create_camera_controller() if WEBCAM in controller else None
    control = LeanControl(body_control)
    play_sound("chill_music", loop=-1)
    key_debouncer = KeyDebouncer(cooldown_ms=200)
    clock = pygame.time.Clock()
    dt = 0.0
    hint_time = 5.0
    win_time = 0.0
    pause = False
    running = True
    while running:
        keys = pygame.key.get_pressed()
        running = handle_quit(keys, context)
        if KEYBOARD in controller and key_debouncer.is_key_pressed(
            pygame.K_p, keys=keys
        ):
            pause = not pause
            pause_all_sounds(pause)
        if not pause:
            control.update(dt, keys if KEYBOARD in controller else None)
            steering = 0.0 if world.finished else control.steering
            sailing = control.ready and control.player_visible and not world.finished
            handle_events(world.update(dt, steering, sailing), world, view)
            view.update(world, steering, dt)

        view.draw(world)
        view.draw_hud(world, control.steering)
        text_size = round(92 * view.zoom)
        if pause:
            draw_banner(screen, "PAUSE")
        elif world.finished:
            if win_time == 0:
                play_sound("shimmer_win")
            win_time += dt
            draw_victory(screen, world.time, view.zoom)
            if random.random() < 8 * dt:
                position = (
                    random.uniform(0.1, 0.9) * screen.get_width(),
                    random.uniform(0.1, 0.5) * screen.get_height(),
                )
                view.particles.burst(position, CONFETTI, 40, 500, 9, 1.2)
            if win_time > WIN_DURATION:
                running = False
                context[WIN] = True
        elif not control.player_visible:
            draw_banner(screen, "\nOÙ ES-TU ?", text_size)
        elif not control.ready:
            draw_banner(screen, "\nTIENS-TOI\nDROIT !", text_size)
        elif hint_time > 0:
            hint_time -= dt
            draw_banner(screen, "\nPENCHE-TOI\nPOUR TOURNER !", text_size)
        if debug:
            text = f"{control.steering:.2f} neutral {control.neutral:.1f}"
            screen.blit(get_font(36).render(text, True, (255, 0, 0)), (10, 300))

        if performance_tracker:
            performance_tracker.track_performance()
        pygame.display.flip()
        dt = min(clock.tick(60) / 1000, 0.05)
    context[SCORE] = world.saved
    stop_all_sounds()
    if body_control is not None:
        body_control.release_resources()
    return context

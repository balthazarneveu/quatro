"""Little train for children: copy the shape of each gate with the arms to go through."""

import math
import random
from functools import lru_cache
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.pose_control import BodyPose, PoseControl
from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.games.common import DEFAULT_GAME_CONFIG, SCORE, WIN
from quatro.games.pose_world import (
    ARRIVED,
    DEPARTURE,
    HELPED,
    MATCH_DISTANCE,
    OPEN,
    STAGE_GATES,
    STATION,
    Gate,
    Pose,
    TrainWorld,
    arm_matches,
    get_direction,
)
from quatro.graphics.animation import road_sprites, train_sprites
from quatro.graphics.animation.train_sprites import (
    DOOR_CENTER,
    DOOR_SCALE,
    DOOR_SIZE,
    draw_figure,
    draw_limb,
    get_arm_points,
)
from quatro.graphics.depth_sprite import DepthSprite, fog_amount
from quatro.graphics.countdown import (
    COUNTDOWN_SOUNDS,
    Countdown,
    create_railway_signal,
    draw_loading,
)
from quatro.graphics.hud import draw_banner, draw_victory, get_font, render_text
from quatro.graphics.particles import Particles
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

FOCAL = 700.0
HORIZON = 0.42  # Relative to the height of the screen
CAMERA_HEIGHT = 15.0
TRAIN_Z = 20.0  # Distance between the camera and the train
SEGMENT = 5.0  # Length of the pieces of the railway
NUM_SEGMENTS = 50
DOOR_WIDTH = 34.0
DOOR_HEIGHT = DOOR_WIDTH * DOOR_SIZE[1] / DOOR_SIZE[0]
DOOR_COLORS = (
    (242, 110, 100),
    (255, 180, 70),
    (110, 190, 110),
    (90, 170, 230),
    (186, 128, 220),
)
BALLAST, SLEEPER, RAIL = (186, 170, 150), (128, 88, 62), (96, 102, 124)
GOOD, WRONG, UNKNOWN = (110, 230, 120), (255, 170, 70), (150, 156, 190)
LONG_DOOR = (255, 206, 70)  # Golden doors: hold the pose for longer
NIGHT = (34, 30, 84)
SKY_CHANGE = 90.0  # Distance
WHITE, DARK, GOLD = (255, 255, 255), (40, 34, 70), (255, 214, 70)
CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]
SMOKE = [(255, 255, 255), (236, 236, 244)]
END_DURATION = 8.0
STAR_GATES = (12, 6)  # Gates opened without stopping, for 3 stars, 2 stars
# Names of the spoken phrases
COMPLIMENTS = ("bravo", "super", "great")
SPOKEN_POSES = {
    "L'AVION": "plane",
    "LE Y": "y",
    "LE CACTUS": "cactus",
    "LA FUSÉE": "rocket",
    "LE PINGOUIN": "penguin",
    "LA GIRAFE": "giraffe",
    "L'ÉPOUVANTAIL": "scarecrow",
    "LE SOLEIL": "sun",
    "LE SUPER-HÉROS": "hero",
    "LA THÉIÈRE": "teapot",
    "LE ROBOT": "robot",
    "LE TOBOGGAN": "slide",
    "LE CHEF": "chef",
    "L'HORLOGE": "clock",
    "LA DANSEUSE": "dancer",
    "DE PROFIL": "profile",
}
SPOKEN_FRIENDS = ("rabbit", "crab", "fox")


PLATFORM_DISTANCE, PLATFORM_X = 20.0, 12.5  # From the train stopped at a station
PLATFORM_WIDTH = 13.0
FRIEND_SEATS = (-0.37, -0.12, 0.13)  # Relative to the width of the engine
JUMP_START, JUMP_DURATION = 1.2, 1.0


class Theme(NamedTuple):
    """Landscape of a stage"""

    sky: str
    ground: Tuple[Tuple[int, int, int], Tuple[int, int, int]]
    haze: Tuple[int, int, int]
    scenery: Tuple[str, ...]  # "" = nothing
    night: bool = False


# A whole day, from the morning to the night
THEMES = (
    Theme(
        "forest",
        ((126, 196, 98), (116, 186, 90)),
        (222, 238, 220),
        ("pine", "pine", "tree", "tree", "sheep", "house", ""),
    ),
    Theme(
        "beach",
        ((246, 224, 164), (238, 214, 150)),
        (206, 236, 246),
        ("palm", "palm", "palm", "parasol", "parasol", "house", ""),
    ),
    Theme(
        "desert",
        ((236, 164, 106), (226, 152, 96)),
        (255, 222, 160),
        ("cactus", "cactus", "cactus", "rock", "rock", ""),
    ),
    Theme(
        "city",
        ((66, 74, 128), (60, 66, 118)),
        (84, 52, 118),
        ("pine", "pine", "building", "building", "lamp", "lamp", "house"),
        night=True,
    ),
)
# Distance from the railway, 28 to 62 by default
DISTANCES = {
    "sheep": (13, 30),
    "house": (34, 50),
    "parasol": (16, 34),
    "rock": (16, 44),
    "lamp": (13, 15),
    "building": (38, 64),
}


def mix(color, other, ratio: float) -> Tuple[int, int, int]:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


@lru_cache(maxsize=None)
def choose_scenery(index: int, theme: Theme) -> list:
    """Elements on both sides of the railway: (position, name, x)"""
    rng = random.Random(index)
    items = []
    for side in (-1, 1):
        name = rng.choice(theme.scenery)
        distance = rng.uniform(*DISTANCES.get(name, (28, 62)))
        if name:
            items.append((index * 14.0 + rng.uniform(0, 12), name, side * distance))
    return items


def get_directions(pose: Pose) -> list:
    return [[get_direction(a, side) for a in arm] for side, arm in enumerate(pose.arms)]


class TrainView:
    def __init__(self, screen: pygame.Surface, world: TrainWorld):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.horizon = self.height * HORIZON
        self.particles = Particles()
        self.time = 0.0
        self.smoke: List[list] = []  # [x, y, age]
        self.next_smoke = 0.0
        # Displayed arms of the player: follow the camera smoothly
        self.arms = [[get_direction(20, side)] * 2 for side in (0, 1)]
        # Blending between the landscapes of two stages
        self.theme, self.next_theme, self.blend = THEMES[0], THEMES[0], 0.0
        self.haze = THEMES[0].haze
        self.limits = [station.position for station in world.stations]
        self._load(world)

    def _load(self, world: TrainWorld) -> None:
        size = 2 * self.width, int(self.horizon + 40 * self.zoom)
        self.skies = {t: road_sprites.create_sky(t.sky, *size) for t in THEMES}
        images = {
            "pine": (road_sprites.create_pine(), 15.0),
            "tree": (road_sprites.create_tree(), 17.0),
            "sheep": (train_sprites.create_sheep(), 9.0),
            "house": (train_sprites.create_house(), 24.0),
            "palm": (road_sprites.create_palm(), 15.0),
            "parasol": (road_sprites.create_parasol(), 11.0),
            "cactus": (road_sprites.create_cactus(), 10.0),
            "rock": (road_sprites.create_rock(), 9.0),
            "lamp": (road_sprites.create_lamp(), 7.0),
            "building": (road_sprites.create_building(1), 20.0),
            "platform": (train_sprites.create_platform(), PLATFORM_WIDTH),
            "arrival": (road_sprites.create_gate("ARRIVÉE", (232, 70, 80)), 44.0),
        }
        self.sprites: Dict[Tuple[Theme, str], DepthSprite] = {}
        for theme in THEMES:
            names = sorted(set(theme.scenery) - {""})
            names.append("arrival" if theme is THEMES[-1] else "platform")
            for name in names:
                pygame.event.pump()
                image, width = images[name]
                if theme.night and name in ("pine", "house"):
                    image = train_sprites.darken(image)
                sprite = DepthSprite(image, width, cache_size=130, fog_color=theme.haze)
                self.sprites[theme, name] = sprite
                nearest = min(self.focal / 28, 22 * self.zoom)
                sprite.preload(self.focal / 250, nearest, self.focal)
        self.doors, self.cards = {}, {}
        for index, gate in enumerate(world.gates):
            pygame.event.pump()
            color = DOOR_COLORS[index % len(DOOR_COLORS)]
            if gate.long:
                color = LONG_DOOR
            shape = get_directions(gate.pose), gate.pose.profile, color
            # Each door is big and used once: no need to keep all the sizes
            self.doors[gate] = DepthSprite(
                train_sprites.create_door(*shape),
                DOOR_WIDTH,
                cache_size=3,
                fog_color=self.get_theme(gate.position).haze,
            )
            self.cards[gate] = train_sprites.create_card(*shape, round(190 * self.zoom))
        # The figures and the bear have the same proportions
        self.body_scale = 0.98 * self.zoom
        scale = self.focal / TRAIN_Z
        engine = train_sprites.create_engine()
        width = 9.6 * scale
        size = width, width * engine.get_height() / engine.get_width()
        self.engine = pygame.transform.smoothscale(engine, size)
        self.bears = {
            profile: pygame.transform.rotozoom(
                train_sprites.create_bear(profile), 0, self.body_scale
            )
            for profile in (False, True)
        }

        self.friends = [
            pygame.transform.rotozoom(image, 0, 0.74 * self.zoom)
            for image in (
                train_sprites.create_rabbit(),
                train_sprites.create_crab(),
                train_sprites.create_fox(),
            )
        ]

    def get_theme(self, position: float) -> Theme:
        return THEMES[sum(position > limit for limit in self.limits)]

    # Shape of the railway: seen from a point, only the changes of direction matter
    @staticmethod
    def _bend(position: float, distance: float) -> Tuple[float, float]:
        def relative(amplitude, length, phase):
            start = position / length + phase
            value = math.sin(start + distance / length) - math.sin(start)
            return amplitude * (value - math.cos(start) * distance / length)

        return relative(42.0, 115.0, 0.0), relative(7.0, 75.0, 1.0)

    def project(self, position: float, x: float = 0.0, height: float = 0.0):
        """Returns (x, y, scale)"""
        distance = max(position - self.camera, 5.0)
        scale = self.focal / distance
        bend_x, bend_y = self._bend(self.camera, distance)
        screen_x = self.width / 2 + (x + bend_x) * scale
        return (
            screen_x,
            self.horizon + (CAMERA_HEIGHT - bend_y - height) * scale,
            scale,
        )

    camera = -TRAIN_Z

    def update(self, world: TrainWorld, pose: BodyPose, dt: float) -> None:
        self.time += dt
        self.camera = world.position - TRAIN_Z
        # The sky changes when the train leaves a station
        self.next_theme = self.get_theme(world.position)
        self.theme = self.get_theme(world.position - SKY_CHANGE)
        self.blend = 0.0
        if self.theme is not self.next_theme:
            start = self.limits[THEMES.index(self.theme)]
            self.blend = (world.position - start) / SKY_CHANGE
        self.haze = mix(self.theme.haze, self.next_theme.haze, self.blend)
        self.particles.update(dt)
        for side, arm in enumerate(pose.arms):
            upper = arm.upper if arm.upper is not None else get_direction(20, side)
            fore = arm.fore if arm.fore is not None else upper
            for index, target in enumerate((upper, fore)):
                current = self.arms[side][index]
                vector = current + (target - current) * min(1.0, 12 * dt)
                if vector.length() < 0.1:  # Opposite directions
                    vector = target
                self.arms[side][index] = vector.normalize()
        # Smoke of the engine: more when it's fast
        self.next_smoke -= dt * (0.5 + world.speed / 12)
        if self.next_smoke < 0:
            self.next_smoke = 0.35
            x, y = self.chimney
            self.smoke.append([x + random.uniform(-5, 5) * self.zoom, y, 0.0])
        for puff in self.smoke:
            puff[2] += dt
            puff[0] += 26 * self.zoom * dt
            puff[1] -= 130 * self.zoom * dt
        self.smoke = [puff for puff in self.smoke if puff[2] < 1.1]

    @property
    def chimney(self) -> Tuple[float, float]:
        ground = self.horizon + CAMERA_HEIGHT * self.focal / TRAIN_Z
        width, height = self.engine.get_size()
        return self.width / 2 + 0.34 * width, ground - 0.93 * height

    def draw(self, world: TrainWorld, pose: BodyPose) -> None:
        self._draw_landscape()
        items = self._place_elements()
        for gate in world.gates:
            if 3 < gate.position - self.camera < SEGMENT * NUM_SEGMENTS:
                items.append((gate.position, gate, 0.0))
        for station in world.stations:
            position = station.position + PLATFORM_DISTANCE
            items.append((position, "platform", PLATFORM_X))
        items.append((world.end - 30, "arrival", 0.0))
        for position, item, x in sorted(items, key=lambda i: -i[0]):
            distance = position - self.camera
            if distance > SEGMENT * NUM_SEGMENTS:
                continue
            if isinstance(item, Gate):
                self._draw_gate(item, world, pose)
            elif distance > (15 if item == "platform" else 26):
                left, bottom, scale = self.project(position, x)
                theme = self.get_theme(position)
                if item == "platform":  # Just after the limit
                    theme = THEMES[THEMES.index(theme) - 1]
                sprite = self.sprites[theme, item]
                half = sprite.image.get_width() / sprite.resolution * scale / 2
                if left + half > 0 and left - half < self.width:
                    image = sprite.get(scale, self.focal)
                    rect = image.get_rect(midbottom=(left, bottom + 2))
                    self.screen.blit(image, rect)
        self._draw_train(world, pose)
        self.particles.draw(self.screen)

    def _draw_landscape(self) -> None:
        screen = self.screen
        direction = math.cos(self.camera / 115.0) * 42.0 / 115.0
        for theme, alpha in ((self.theme, 1.0), (self.next_theme, self.blend)):
            if alpha <= 0:
                continue
            sky = self.skies[theme]
            sky.set_alpha(None if alpha >= 1 else round(255 * alpha))
            x = int(-direction * 600 * self.zoom) % sky.get_width()
            for left in (x - sky.get_width(), x):
                if left < self.width:
                    screen.blit(sky, (left, 0))
        top = self.horizon + 20 * self.zoom
        haze = self.haze
        horizon = self.camera + SEGMENT * NUM_SEGMENTS
        ground = self.get_theme(horizon).ground[0]
        horizon_color = mix(ground, haze, fog_amount(SEGMENT * NUM_SEGMENTS))
        screen.fill(horizon_color, (0, top, self.width, self.height))
        base = math.floor(self.camera / SEGMENT) + 1
        limits = [self.project((base + n) * SEGMENT) for n in range(NUM_SEGMENTS + 1)]
        for n in range(NUM_SEGMENTS - 1, -1, -1):
            (x1, y1, scale1), (x2, y2, scale2) = limits[n], limits[n + 1]
            if n == 0:
                y1 = max(y1, self.height)
            if y2 >= y1:
                continue
            fog = fog_amount(n * SEGMENT)
            theme = self.get_theme((base + n) * SEGMENT)
            color = mix(theme.ground[(base + n) // 3 % 2], haze, fog)
            shade = 0.5 if theme.night else 0.0
            pygame.draw.rect(screen, color, (0, y2, self.width, y1 - y2 + 2))

            def strip(left, right, color, end=1.0):
                x3, y3 = x1 + (x2 - x1) * end, y1 + (y2 - y1) * end
                scale3 = scale1 + (scale2 - scale1) * end
                points = [
                    (x1 + left * scale1, y1 + 1),
                    (x1 + right * scale1, y1 + 1),
                    (x3 + right * scale3, y3),
                    (x3 + left * scale3, y3),
                ]
                color = mix(mix(color, NIGHT, shade), haze, fog)
                pygame.draw.polygon(screen, color, points)

            strip(-6.5, 6.5, BALLAST)
            strip(-5.0, 5.0, SLEEPER, 0.45)
            for rail in (-3.2, 3.2):
                strip(rail - 0.35, rail + 0.35, RAIL)

    def _place_elements(self) -> list:
        """Landscape: always the same at a given place"""
        items = []
        first = math.floor(self.camera / 14)
        for index in range(first, first + 18):
            items += choose_scenery(index, self.get_theme(index * 14.0))
        # Keep only what belongs to the landscape, away from the platforms
        return [
            (position, name, x)
            for position, name, x in items
            if (self.get_theme(position), name) in self.sprites
            and not (
                0 < x < 28 and any(-15 < position - limit < 45 for limit in self.limits)
            )
        ]

    def _draw_gate(self, gate: Gate, world: TrainWorld, pose: BodyPose) -> None:
        screen = self.screen
        x, bottom, scale = self.project(gate.position)
        half, height = DOOR_WIDTH / 2 * scale, DOOR_HEIGHT * scale
        bottom += 1
        if gate.opening < 1:
            image = self.doors[gate].get(scale, self.focal)
            width, image_height = image.get_size()
            # Both halves slide behind the pillars
            shift = round(gate.opening**2 * width / 2)
            left, top = round(x - width / 2), round(bottom - image_height)
            middle = width // 2
            area = (shift, 0, middle - shift, image_height)
            screen.blit(image, (left, top), area)
            area = (middle, 0, width - middle - shift, image_height)
            screen.blit(image, (left + middle + shift, top), area)
        if gate is world.gate and gate.position - world.position < MATCH_DISTANCE:
            self._draw_reflection(gate, world, pose, x, bottom, scale)
        # Pillars and beam
        fog = fog_amount(gate.position - self.camera)
        thickness, border = 3.4 * scale, max(1, round(0.35 * scale))
        beam = pygame.Rect(0, 0, 2 * half + 3.4 * thickness, 5 * scale)
        beam.midbottom = (x, bottom - height)
        for side in (-1, 1):
            pillar = pygame.Rect(0, 0, thickness, height + border)
            pillar.midbottom = (x + side * (half + thickness / 2), bottom)
            for index in range(6):
                color = (240, 90, 84) if index % 2 else (255, 250, 240)
                top = pillar.y + index * pillar.height / 6
                rect = (pillar.x, top, pillar.width, pillar.height / 6 + 1)
                pygame.draw.rect(screen, mix(color, self.haze, fog), rect)
            pygame.draw.rect(screen, mix(DARK, self.haze, fog), pillar, border)
        radius = round(1.2 * scale)
        color = GOOD if gate.open else (255, 206, 90)
        pygame.draw.rect(screen, mix(color, self.haze, fog), beam, border_radius=radius)
        pygame.draw.rect(screen, mix(DARK, self.haze, fog), beam, border, radius)
        if gate is world.gate and world.progress > 0:
            bar = beam.inflate(-4 * border - 1.5 * scale, -2.4 * scale)
            pygame.draw.rect(screen, DARK, bar, border_radius=radius)
            bar.width = round(bar.width * min(world.progress, 1.0))
            pygame.draw.rect(screen, GOOD, bar, border_radius=radius)

    def _draw_reflection(self, gate, world, pose, x, bottom, scale) -> None:
        """The player in the hole: shows which arm has to move"""
        ratio = DOOR_WIDTH * scale / DOOR_SIZE[0]
        center = (
            x + (DOOR_CENTER[0] - DOOR_SIZE[0] / 2) * ratio,
            bottom - (DOOR_SIZE[1] - DOOR_CENTER[1]) * ratio,
        )
        colors = []
        for side, arm in enumerate(pose.arms):
            good = arm_matches(arm, side, gate.pose, world.tolerance)
            colors.append(UNKNOWN if arm.upper is None else GOOD if good else WRONG)
        body = (255, 250, 226)
        if world.matching:
            body = GOOD
            colors = [GOOD, GOOD]
        elif gate.pose.profile:
            body, colors = WRONG, [WRONG, WRONG]
        draw_figure(
            self.screen,
            center,
            DOOR_SCALE * ratio,
            self.arms,
            body,
            colors,
            profile=pose.profile and gate.pose.profile,
            grow=-5,
        )

    def _draw_train(self, world: TrainWorld, pose: BodyPose) -> None:
        zoom = self.zoom
        ground = self.horizon + CAMERA_HEIGHT * self.focal / TRAIN_Z
        x = self.width / 2
        shake = 2.5 * zoom * math.sin(self.time * 17) * min(world.speed / 20, 1.0)
        for puff_x, puff_y, age in self.smoke:
            radius = (12 + 26 * age) * zoom
            color = SMOKE[int(puff_x) % 2]
            pygame.draw.circle(self.screen, color, (puff_x, puff_y), radius)
        engine = self.engine.get_rect(midbottom=(x, ground + 8 * zoom + shake))
        shoulders = pygame.Vector2(x, engine.y - 42 * zoom + 1.6 * shake)
        profile = pose.profile
        if world.arrived:  # Happy bear
            profile = False
            wave = 15 * math.sin(self.time * 9)
            arms = [[get_direction(145 + wave, side)] * 2 for side in (0, 1)]
        else:
            arms = self.arms
        bear = self.bears[profile]
        scale = self.body_scale
        if not profile:
            for side, directions in enumerate(arms):
                points = [
                    shoulders + point * scale
                    for point in get_arm_points(side, directions)
                ]
                draw_limb(self.screen, points, DARK, 36 * scale)
                draw_limb(self.screen, points, train_sprites.JACKET, 27 * scale)
                pygame.draw.circle(self.screen, DARK, points[2], 21 * scale)
                pygame.draw.circle(
                    self.screen, train_sprites.FUR, points[2], 16 * scale
                )
        self.screen.blit(bear, bear.get_rect(center=shoulders))
        self.screen.blit(self.engine, engine)
        self._draw_friends(world, engine)

    def _draw_friends(self, world: TrainWorld, engine: pygame.Rect) -> None:
        """They wait on the platform, jump, then travel on the train"""
        for index, (station, image) in enumerate(zip(world.stations, self.friends)):
            seat = pygame.Vector2(
                engine.centerx + FRIEND_SEATS[index] * engine.width,
                engine.y + 0.4 * engine.height,
            )
            ratio = 1.0
            if not station.done:
                position = station.position + PLATFORM_DISTANCE
                distance = position - self.camera
                if distance > 0.6 * SEGMENT * NUM_SEGMENTS:
                    continue
                ratio = min(max((station.time - JUMP_START) / JUMP_DURATION, 0.0), 1.0)
                x, y, scale = self.project(position, PLATFORM_X - 1.5)
                start = pygame.Vector2(x, y - 2.1 * scale)
                start_size = scale * (TRAIN_Z + PLATFORM_DISTANCE) / self.focal
            if ratio < 1:
                size = start_size + (1 - start_size) * ratio
                hop = abs(math.sin(self.time * 6)) * 14 if ratio == 0 else 0
                seat = start + (seat - start) * ratio
                seat.y -= (hop * start_size + 900 * ratio * (1 - ratio)) * self.zoom
                if size < 0.99:
                    image = pygame.transform.rotozoom(image, 0, size)
            else:
                hop = 26 if world.arrived else 5 * min(world.speed / 20, 1.0)
                seat.y -= abs(math.sin(self.time * 7 + index)) * hop * self.zoom
            self.screen.blit(image, image.get_rect(midbottom=seat))

    def celebrate(self, gate: Gate) -> None:
        x, bottom, scale = self.project(gate.position)
        center = x, bottom - DOOR_HEIGHT * scale * 0.6
        zoom = self.zoom
        self.particles.burst(center, CONFETTI, 60, 750 * zoom, 11 * zoom, 1.1)

    def draw_hud(self, world: TrainWorld) -> None:
        zoom = self.zoom
        # One star for each gate of the stage
        step = self.width / (STAGE_GATES + 1)
        first = world.stage * STAGE_GATES
        for index, gate in enumerate(world.gates[first : first + STAGE_GATES]):
            center = pygame.Vector2((index + 1) * step, 44 * zoom)
            current = gate is world.gate
            color = (110, 130, 150)
            if gate.open:
                color = GOLD if gate.perfect else GOOD
            radius = 36 + 4 * math.sin(self.time * 5) if current else 30
            radius *= 1.15 * zoom if gate.long else zoom
            points = [
                center
                + pygame.Vector2(0, -radius * (0.48 if k % 2 else 1)).rotate(36 * k)
                for k in range(10)
            ]
            pygame.draw.polygon(self.screen, color, points)
            border = WHITE if current else DARK
            pygame.draw.polygon(self.screen, border, points, max(1, round(4 * zoom)))
        self._draw_journey(world)
        gate = world.gate
        if gate is not None and world.station is None:
            if gate.position - world.position > 62:  # The door is still small
                card = self.cards[gate]
                x = self.width - 16 * zoom
                self.screen.blit(card, card.get_rect(topright=(x, 124 * zoom)))

    def _draw_journey(self, world: TrainWorld) -> None:
        """Line with the stations, and the position of the train"""
        zoom, y = self.zoom, 102 * self.zoom
        left, right = 50 * zoom, self.width - 50 * zoom

        def place(position: float) -> float:
            return left + (right - left) * min(position / world.end, 1.0)

        x = place(world.position)
        for width, color, end in ((16, DARK, right), (8, WHITE, right), (8, GOLD, x)):
            line = pygame.Rect(left, 0, end - left, max(1, round(width * zoom)))
            line.centery = round(y)
            pygame.draw.rect(self.screen, color, line)
        for position in self.limits + [world.end]:
            center = place(position), y
            color = GOLD if world.position >= position - 1 else WHITE
            pygame.draw.circle(self.screen, DARK, center, 15 * zoom)
            pygame.draw.circle(self.screen, color, center, 10 * zoom)
        pygame.draw.circle(self.screen, DARK, (x, y), 19 * zoom)
        pygame.draw.circle(self.screen, (228, 62, 66), (x, y), 14 * zoom)

    def draw_hint(self, text: str) -> None:
        """At the bottom, as the door has to stay visible"""
        lines = text.split("\n")
        for index, line in enumerate(lines):
            y = 0.87 - 0.06 * (len(lines) - 1 - index)
            self._text(line, 84, WHITE, y)

    def _text(self, text: str, size: float, color, y: float) -> None:
        image = render_text(text, round(size * self.zoom), color)
        if image.get_width() > self.width:
            image = render_text(text, round(0.75 * size * self.zoom), color)
        center = self.width / 2, y * self.height
        self.screen.blit(image, image.get_rect(center=center))


def count_stars(num_perfect: int) -> int:
    return 1 + sum(num_perfect >= limit for limit in STAR_GATES)


def choose_hint(control: PoseControl, world: TrainWorld) -> Optional[str]:
    """Only when the camera can't see the player: for the adults.

    The rest is shown without any text, as the children can't read yet.
    """
    if not control.player_visible:
        return "OÙ ES-TU ?"
    if world.waiting > 2 and not (control.arms_visible or world.gate.pose.profile):
        return "MONTRE\nTES BRAS !"
    return None


class Guide:
    """Says what to do, if the voice is enabled"""

    def __init__(self):
        self.gate: Optional[Gate] = None  # Already announced
        self.breath = ""

    def update(self, world: TrainWorld, control: PoseControl, playing: bool) -> None:
        """playing: False during the countdown, or without a player"""
        if world.arrived:
            return
        if not control.player_visible:
            voice.remind("where")
            return
        if not playing or world.near_station:
            return
        gate = world.gate
        pose = SPOKEN_POSES[gate.pose.name]
        if gate is not self.gate:
            self.gate, self.breath = gate, ""
            voice.say(pose)
        elif gate.long and world.matching:
            breath = "inhale" if world.progress < 0.5 else "exhale"
            if breath != self.breath:
                self.breath = breath
                voice.say(breath, now=True)
        elif world.waiting > 2 and not (control.arms_visible or gate.pose.profile):
            voice.remind("show_arms")
        elif world.waiting > 3 and not world.matching:
            voice.remind(pose, every=7)


def launch_pose_train(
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
    voice.reset("chill_music")
    screen.fill((92, 170, 220))
    lights = create_railway_signal(screen)
    countdown = Countdown(screen, lights, go_sound="whistle", goal="same_pose")
    draw_loading(screen, lights)
    world = TrainWorld()
    view = TrainView(screen, world)
    guide = Guide()
    preload_sounds("whistle", "win", "combo", "shimmer_win", *COUNTDOWN_SOUNDS)
    body_control = create_camera_controller() if WEBCAM in controller else None
    control = PoseControl(body_control)
    play_sound("chill_music", loop=-1)
    key_debouncer = KeyDebouncer(cooldown_ms=200)
    clock = pygame.time.Clock()
    dt = 0.0
    end_time = 0.0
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
            control.update(dt)
            cheat = bool(KEYBOARD in controller and keys[pygame.K_SPACE])
            gate = world.gate
            playing = control.player_visible or cheat
            countdown.update(dt, playing)
            playing = playing and not countdown.running
            voice.update(dt)
            for event in world.update(dt, control.pose, playing, cheat):
                if event in (OPEN, HELPED):
                    view.celebrate(gate)
                    play_sound("combo" if gate.perfect else "win")
                    spoken = random.choice(COMPLIMENTS)
                    if gate.perfect:
                        spoken = "perfect"
                    elif event == HELPED:
                        spoken = "continue"
                    voice.say(spoken, now=True)
                elif event == STATION:
                    play_sound("shimmer_win")
                    voice.say(SPOKEN_FRIENDS[world.stage], "rest", now=True)
                elif event == DEPARTURE:
                    play_sound("whistle")
                    voice.say("departure")
                elif event == ARRIVED:
                    play_sound("whistle")
                    play_sound("shimmer_win")
                    voice.say("arrival", now=True)
            guide.update(world, control, playing)
            view.update(world, control.pose, dt)

        view.draw(world, control.pose)
        view.draw_hud(world)
        hint = choose_hint(control, world)
        if pause:
            draw_banner(screen, "PAUSE")
        elif world.arrived:
            end_time += dt
            draw_victory(screen, count_stars(world.num_perfect), "")
            if random.random() < 8 * dt:
                position = (
                    random.uniform(0.1, 0.9) * view.width,
                    random.uniform(0.1, 0.5) * view.height,
                )
                view.particles.burst(position, CONFETTI, 40, 500, 9, 1.2)
            if end_time > END_DURATION:
                running = False
                context[WIN] = True
        elif countdown.visible:
            countdown.draw(hint or "")
        elif hint:
            view.draw_hint(hint)
        if debug:
            angles = []
            for side, arm in enumerate(control.pose.arms):
                for direction in (arm.upper, arm.fore):
                    if direction is None:
                        angles.append("?")
                    else:
                        x = direction.x if side else -direction.x
                        angle = math.degrees(math.atan2(x, direction.y))
                        angles.append(f"{angle:.0f}")
            text = " ".join(angles) + (" PROFILE" if control.pose.profile else "")
            image = get_font(36).render(text, True, (255, 0, 0))
            screen.blit(image, (10, 90))

        if performance_tracker:
            performance_tracker.track_performance()
        pygame.display.flip()
        dt = min(clock.tick(60) / 1000, 0.05)
    context[SCORE] = world.num_perfect
    stop_all_sounds()
    if body_control is not None:
        body_control.release_resources()
    return context

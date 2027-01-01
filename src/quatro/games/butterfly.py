"""The player flaps their arms to fly with a big butterfly, and wakes the flowers up."""

import math
import random
from typing import List, Optional

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import WIDE, FakeBody
from quatro.games.butterfly_world import (
    BLOOM,
    BOUNCED,
    BREEZED,
    FINAL_SPEED,
    HELPED,
    MEADOW,
    MEADOW_START,
    PETALS,
    PLAYER_X,
    POLLEN,
    SKY,
    SKY_START,
    SPEED,
    WOW,
    ButterflyWorld,
    Event,
    Flower,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import butterfly_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import (
    FLOWERS,
    FRIEND_COLORS,
    INK,
    WHITE,
    WING_STEPS,
    finish,
    interpolate,
    mix,
)
from quatro.graphics.animation.fireflies_sprites import (
    AWAKE,
    WAVE,
    WAVE_BACK,
    draw_animal,
)
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import FLAP
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
# Colors of the sky at 5 heights, from top to bottom, along the travel
SKIES = (
    (
        0.0,
        (
            (92, 178, 244),
            (140, 208, 250),
            (196, 232, 250),
            (250, 244, 214),
            (255, 236, 190),
        ),
    ),
    (
        0.45,
        (
            (54, 132, 232),
            (96, 172, 248),
            (150, 206, 255),
            (206, 234, 255),
            (236, 246, 255),
        ),
    ),
    (
        0.66,
        (
            (96, 116, 220),
            (176, 146, 226),
            (250, 170, 180),
            (255, 206, 150),
            (255, 230, 170),
        ),
    ),
    (
        0.9,
        (
            (44, 36, 112),
            (96, 56, 156),
            (190, 82, 160),
            (255, 136, 130),
            (255, 190, 130),
        ),
    ),
)
# The landscape is multiplied by the first colors, then the other ones are added
SHADES = (
    (0.0, (255, 255, 255)),
    (0.5, (250, 255, 255)),
    (0.68, (246, 196, 186)),
    (0.88, (116, 104, 190)),
)
LIGHTS = (
    (0.0, (0, 0, 0)),
    (0.5, (0, 0, 0)),
    (0.68, (18, 6, 14)),
    (0.88, (44, 20, 62)),
)
CLOUD_TINTS = 14
SKY_BANDS, SKY_REFRESH = 320, 20  # A part of the sky is painted at each frame
FAR, MIDDLE, NEAR = 0.07, 0.2, 0.5  # Speed of the landscape, relative to the player
GROUND_Y = 1035
WINGS_DELAY = 0.06  # seconds
MAX_FRIENDS, NUM_WONDERFUL_FRIENDS = 30, 190
FRIEND_FRAMES = 6
BLOOM_SCALES = (0.35, 0.62, 0.9, 1.1, 1.18, 1.08, 1.0)
BLOOM_RATE = 15.0  # Images per second
PETAL_ANGLES = 8
GOLD = ((255, 226, 90), (255, 250, 200), (255, 180, 60))
SPECTATORS = ("bunny", "hedgehog", "squirrel", "mouse", "fox", "deer")
SPECTATOR_GAP = 1040.0  # Between two animals waving behind the grass
HEART = 360, 690  # At the end
HUD_FLOWER = 622, 104


def smooth_step(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def wing_opening(hand: Optional[Vector]) -> Optional[float]:
    """-1: arm down, 0: wide, 1: up"""
    return None if hand is None else min(max(-hand.y / 1.15, -1.0), 1.0)


class Friend:
    """Small butterfly flying around the player"""

    def __init__(self, x: float, y: float, color: int, wonderful: bool):
        self.x, self.y = x, y
        self.color = color
        self.phase = random.uniform(0, 2 * math.pi)
        self.rate = random.uniform(0.5, 1.1) * random.choice((-1, 1))
        self.size = random.randrange(3)
        if wonderful:
            self.center = random.uniform(40, 680), random.uniform(-460, 460)
            self.radius = random.uniform(40, 130)
        else:  # Rather behind
            self.center = random.uniform(20, 170), random.uniform(-130, 150)
            self.radius = random.uniform(30, 90)
        self.reactivity = random.uniform(1.2, 2.6)

    def update(self, dt: float, time: float, y: float, target=None) -> None:
        angle = self.phase + self.rate * 2.2 * time
        if target is None:
            target = (
                self.center[0] + self.radius * math.cos(angle),
                y + self.center[1] + self.radius * 0.8 * math.sin(1.3 * angle),
            )
        else:
            target = target[0] + 7 * math.cos(3 * angle), target[1] + 7 * math.sin(
                angle
            )
        ratio = min(1.0, self.reactivity * dt)
        self.x += (target[0] - self.x) * ratio
        self.y += (target[1] - self.y) * ratio


class Petals:
    """Falling slowly, unlike the other particles"""

    def __init__(self, zoom: float):
        self.zoom = zoom
        self.petals: List[list] = []  # [x, y, vx, vy, angle, spin, kind, life]
        self.images = {
            kind: [
                finish(sprites.create_petal(FLOWERS[kind][0], angle), zoom)
                for angle in range(0, 360, 360 // PETAL_ANGLES)
            ]
            for kind in FLOWERS
        }

    def burst(self, x: float, y: float, kind: str, count: int) -> None:
        for _ in range(count):
            move = Vector(random.uniform(120, 560), 0).rotate(random.uniform(0, 360))
            angle, spin = random.uniform(0, 360), random.uniform(-400, 400)
            life = random.uniform(1.0, 2.2)
            self.petals.append([x, y, move.x, move.y - 120, angle, spin, kind, life])

    def update(self, dt: float, speed: float) -> None:
        brake = math.exp(-2.6 * dt)
        for petal in self.petals:
            petal[0] += (petal[2] - 0.6 * speed) * dt
            petal[1] += petal[3] * dt
            petal[2] *= brake
            petal[3] = petal[3] * brake + 260 * dt
            petal[4] += petal[5] * dt
            petal[7] -= dt
        self.petals = [p for p in self.petals if p[7] > 0 and p[1] < HEIGHT]

    def draw(self, screen: pygame.Surface) -> None:
        zoom = self.zoom
        screen.fblits(
            [
                (
                    self.images[kind][int(angle * PETAL_ANGLES / 360) % PETAL_ANGLES],
                    ((x - 20) * zoom, (y - 20) * zoom),
                )
                for x, y, _, _, angle, _, kind, _ in self.petals
            ]
        )


def tint(image: pygame.Surface, progress: float) -> pygame.Surface:
    """With the light of the moment"""
    image = image.copy()
    image.fill(interpolate(SHADES, progress), special_flags=pygame.BLEND_RGB_MULT)
    image.fill(interpolate(LIGHTS, progress), special_flags=pygame.BLEND_RGB_ADD)
    image.set_alpha(255, pygame.RLEACCEL)
    return image


class Layer:
    """Landscape drawn piece by piece. Its colors slowly change during the travel"""

    def __init__(self, create, parallax: float, duration: float, zoom: float):
        travel = duration * SPEED * parallax
        width = travel + 10 * FINAL_SPEED * parallax + 1.3 * WIDTH
        self.parallax = parallax
        self.chunk_width = math.ceil(360 * zoom)
        self.chunks = create(width, zoom).chunks(self.chunk_width)
        self.tinted = [tint(chunk, 0.0) for chunk in self.chunks]
        self.shades = [SHADES[0][1]] * len(self.chunks)

    def _visible(self, distance: float, width: int) -> range:
        offset = round(distance * self.parallax)
        last = (offset + width) // self.chunk_width
        return range(offset // self.chunk_width, min(last + 1, len(self.chunks)))

    def find_oldest(self, distance: float, width: int, shade) -> tuple:
        """Difference of color and index of a piece, the next ones included"""
        return max(
            (max(abs(a - b) for a, b in zip(shade, self.shades[index])), index)
            for index in self._visible(distance, width + self.chunk_width)
        )

    def refresh(self, index: int, progress: float) -> None:
        self.tinted[index] = tint(self.chunks[index], progress)
        self.shades[index] = interpolate(SHADES, progress)

    def draw(self, screen: pygame.Surface, distance: float, y: float, bottom: float):
        """In pixels of the screen. Hidden by the next layer below `bottom`"""
        offset = round(distance * self.parallax)
        y = round(y)
        area = (0, 0, self.chunk_width, max(0, math.ceil(bottom) - y))
        for index in self._visible(distance, screen.get_width()):
            position = index * self.chunk_width - offset, y
            screen.blit(self.tinted[index], position, area)


class ButterflyScene(WorldScene):
    MUSIC = "music_butterfly"
    HINT = FLAP
    LOADING_COLOR = (92, 178, 244)
    SOUNDS = (
        "shimmer_win",
        "flap",
        "sparkle",
        "magic",
        "boing",
        "whoosh",
        "pop",
    ) + tuple(f"chime_{index}" for index in range(5))

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.world = ButterflyWorld(self.duration)
        self.friends: List[Friend] = []
        self.petals = Petals(self.zoom)
        self.rings: List[list] = []  # [x, y, age, color]
        self.wings = [0.0, 0.0]  # Opening
        self.player_x = float(PLAYER_X)
        self.laugh = self.oops = 0.0  # Remaining time
        self.last_boing = 0.0
        self.shown_petals = 0
        self.petal_flash = 0.0
        self.pilot_time = 0.0
        self.pilot_flaps = True
        self.sky = pygame.Surface((self.width, self.height)).convert()
        self.sky_step = 0
        for _ in range(SKY_REFRESH):
            self._paint_sky()
        self._load_landscape()
        self._load_player()
        self._load_flowers()
        rng = random.Random(2)
        self.night_stars = [
            (rng.uniform(0, WIDTH), rng.uniform(0, 520), rng.uniform(0, 6))
            for _ in range(36)
        ]

    def _load_landscape(self) -> None:
        zoom = self.zoom
        self.far = Layer(sprites.create_far_hills, FAR, self.duration, zoom)
        self.middle = Layer(sprites.create_middle_hills, MIDDLE, self.duration, zoom)
        self.near = Layer(sprites.create_near_trees, NEAR, self.duration, zoom)
        self.grounds = [sprites.create_ground(night, zoom) for night in (False, True)]
        self.cloud_sea = sprites.create_cloud_sea(zoom)
        self.leaves = [
            [finish(sprites.create_foreground(seed, night), zoom) for seed in range(3)]
            for night in (False, True)
        ]
        self.sun = finish(sprites.create_sun(), zoom)
        self.rainbow = finish(sprites.create_rainbow(), zoom)
        colors = ((255, 104, 104), (255, 226, 130)), ((110, 130, 250), (190, 240, 255))
        self.balloons = [finish(sprites.create_balloon(pair), zoom) for pair in colors]
        clouds = [sprites.create_cloud(seed, 300) for seed in range(3)]
        self.cloud_images = []
        for step in range(CLOUD_TINTS):
            tinted = [tint(cloud, step / (CLOUD_TINTS - 1)) for cloud in clouds]
            self.cloud_images.append(
                [
                    finish(cloud, zoom * (0.6 + 0.2 * index))
                    for index, cloud in enumerate(tinted)
                ]
            )
        rng = random.Random(5)
        self.clouds = [  # [x, y, index]
            [x, rng.uniform(120, 560), index % 3]
            for index, x in enumerate((60, 330, 560, 800, 980))
        ]
        self.spectators = {
            (name, pose): finish(draw_animal(name, pose), zoom * 0.72)
            for name in SPECTATORS
            for pose in (AWAKE, WAVE, WAVE_BACK)
        }
        self.flower_cloud = finish(sprites.create_cloud(1, 270, face=True), zoom)

    def _load_player(self) -> None:
        zoom = self.zoom * 0.94
        wings = sprites.create_wings()
        self.wing_images = [[], []]
        for step in range(WING_STEPS):
            image = sprites.pose_wing(wings, 2 * step / (WING_STEPS - 1) - 1)
            for side in (LEFT, RIGHT):
                wing = pygame.transform.flip(image, side == LEFT, False)
                self.wing_images[side].append(self._crop(wing, zoom, -7))
        self.bodies = {
            mood: self._crop(sprites.create_body(mood), zoom, -7)
            for mood in ("happy", "laugh", "oops", "blink")
        }
        self.friend_images = []  # [color][size][frame]
        for colors in FRIEND_COLORS:
            opening = [
                sprites.create_friend(colors, 1 - frame / (FRIEND_FRAMES // 2))
                for frame in range(FRIEND_FRAMES // 2 + 1)
            ]
            frames = opening + opening[-2:0:-1]
            self.friend_images.append(
                [
                    [self._crop(frame, self.zoom * size, 0)[0] for frame in frames]
                    for size in (0.25, 0.31, 0.38)
                ]
            )

    @staticmethod
    def _crop(image: pygame.Surface, zoom: float, angle: float):
        """Image without its empty borders, and position relative to its center"""
        image = pygame.transform.rotozoom(image, angle, zoom)
        box = image.get_bounding_rect()
        offset = Vector(box.topleft) - Vector(image.get_size()) / 2
        return finish(image.subsurface(box).copy()), offset

    def _load_flowers(self) -> None:
        zoom = self.zoom
        self.flower_images, self.buds, self.glows = {}, {}, {}
        for kind, (color, *_) in FLOWERS.items():
            flower = sprites.create_flower(kind)
            self.flower_images[kind] = [
                finish(flower, zoom * 0.95 * scale) for scale in BLOOM_SCALES
            ]
            bud = sprites.create_bud(kind)
            self.buds[kind] = [
                finish(pygame.transform.rotozoom(bud, angle, 1), zoom * 0.9)
                for angle in (-8, -4, 0, 4, 8)
            ]
            light = mix((0, 0, 0), color, 0.75)
            self.glows[kind] = create_glow(light, round(400 * zoom))
        leaf = sprites.create_leaf()
        self.leaf = [
            finish(pygame.transform.flip(leaf, f, False), zoom) for f in (1, 0)
        ]
        self.pollen_images = [
            finish(sprites.create_pollen(), zoom * size) for size in (0.85, 1.0, 1.15)
        ]
        colors = [
            FLOWERS[kind][0] for kind in ("poppy", "sunflower", "star", "gerbera")
        ]
        colors += [FLOWERS["dahlia"][0]]
        self.petal_colors = [colors[index % 5] for index in range(PETALS)]
        self.progress_petals = [
            [
                finish(sprites.create_progress_petal(color, index, PETALS, full), zoom)
                for index, color in enumerate(self.petal_colors)
            ]
            for full in (False, True)
        ]
        self.progress_heart = finish(sprites.create_progress_heart(), zoom)

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        world, motion = self.world, self.motion
        energy, flapped = motion.energy, motion.flapped
        world.update(dt, playing, energy, flapped, motion.arms_wide, self.over)
        if playing and flapped:
            play_sound("flap")
            position = self.player_x * self.zoom, (world.y + 90) * self.zoom
            self.particles.burst(
                position, (WHITE,), 7, 220 * self.zoom, 7 * self.zoom, 0.5
            )
        for event in world.events:
            self._handle(event)
        self._move_wings(dt, energy)
        self._move_friends(dt)
        self._move_sky(dt)
        self.petals.update(dt, world.speed)
        for ring in self.rings:
            ring[2] += dt
        self.rings = [ring for ring in self.rings if ring[2] < 0.45]
        self.laugh, self.oops = self.laugh - dt, self.oops - dt
        if self.shown_petals < world.petals:
            self.petal_flash += 3.5 * dt
            if self.petal_flash >= 1:
                self.petal_flash = 0.0
                self.shown_petals += 1
                position = [value * self.zoom for value in HUD_FLOWER]
                zoom = self.zoom
                self.particles.burst(position, GOLD, 12, 260 * zoom, 7 * zoom)
        if self.over:
            self.player_x += (HEART[0] - self.player_x) * min(1.0, 2 * dt)
        elif world.progress >= 1:
            self.win(3 if world.blooms > 0.5 * world.passed else 2)

    def _handle(self, event: Event) -> None:
        zoom = self.zoom
        position = event.x * zoom, event.y * zoom
        if event.name == BLOOM:
            self.laugh = 1.1
            self._bloom(event, 30)
            play_sound("sparkle")
            self._add_friends(event, 2)
        elif event.name == HELPED:
            self._bloom(event, 12)
            if not self.world.wow:
                play_sound("pop")
        elif event.name == POLLEN:
            self.particles.burst(position, GOLD, 7, 240 * zoom, 7 * zoom, 0.5)
            play_sound(f"chime_{event.row % 5}")
        elif event.name == BOUNCED:
            self.oops = 0.5
            in_the_sky = self.world.place == SKY
            colors = (WHITE,) if in_the_sky else ((150, 220, 90), (255, 190, 210))
            self.particles.burst(
                (position[0], position[1] + 90 * zoom), colors, 14, 300 * zoom, 8 * zoom
            )
            if self.time - self.last_boing > 2.5:  # Not again and again
                play_sound("boing")
                self.last_boing = self.time
        elif event.name == BREEZED:
            self.show_hint()
            play_sound("whoosh")
            for kind in ("daisy", "gerbera"):
                self.petals.burst(event.x, event.y + 110, kind, 10)
        elif event.name == WOW:
            play_sound("magic")
            self.laugh = 3.0

    def _bloom(self, event: Event, count: int) -> None:
        self.petals.burst(event.x, event.y, event.kind, count)
        self.rings.append([event.x, event.y, 0.0, FLOWERS[event.kind][0]])

    def _add_friends(self, event: Event, count: int) -> None:
        for _ in range(count):
            if len(self.friends) < MAX_FRIENDS:
                color = random.randrange(len(FRIEND_COLORS))
                self.friends.append(Friend(event.x, event.y, color, False))

    def _move_wings(self, dt: float, energy: float) -> None:
        targets = [wing_opening(hand) for hand in self.motion.hands]
        if self.over or not self.motion.visible:
            targets = [0.6 * math.sin(7 * self.time)] * 2
        elif targets == [None, None]:  # Keyboard, or hands out of the image
            amplitude = 0.15 + 0.75 * min(energy, 1.0)
            targets = [amplitude * math.sin(9 * self.time)] * 2
        for side in (LEFT, RIGHT):
            target = targets[side]
            if target is None:
                target = targets[1 - side]
            move = (target - self.wings[side]) * min(1.0, dt / WINGS_DELAY)
            self.wings[side] += move

    def _move_friends(self, dt: float) -> None:
        if self.world.wow and len(self.friends) < NUM_WONDERFUL_FRIENDS:
            for _ in range(2):  # Coming from everywhere
                x = random.choice((-50, random.uniform(0, WIDTH), WIDTH + 50))
                y = random.choice((-50, HEIGHT + 50))
                color = random.randrange(len(FRIEND_COLORS))
                self.friends.append(Friend(x, y, color, True))
        y = 640.0 if self.world.wow else self.world.y
        beat = 1 + 0.05 * math.sin(6 * self.time)
        count = len(self.friends)
        for index, friend in enumerate(self.friends):
            target = None
            if self.over:
                angle = 2 * math.pi * index / count * 3  # 3 rows
                size = (18.5 - 2.6 * (3 * index // count)) * beat
                wave = 13 * math.cos(angle) - 5 * math.cos(2 * angle)
                wave -= 2 * math.cos(3 * angle) + math.cos(4 * angle)
                target = (
                    HEART[0] + size * 16 * math.sin(angle) ** 3,
                    HEART[1] - 40 - size * wave,
                )
                friend.reactivity = 3.2
            friend.update(dt, self.time, y, target)

    def _move_sky(self, dt: float) -> None:
        self._paint_sky()
        for cloud in self.clouds:
            cloud[0] -= (8 + (0.16 + 0.05 * cloud[2]) * self.world.speed) * dt
            if cloud[0] < -170:
                cloud[0] += WIDTH + 340 + random.uniform(0, 140)
                cloud[1] = random.uniform(110, 600)
        self._refresh_landscape()

    def _refresh_landscape(self) -> None:
        """One piece at each call, as this is slow"""
        progress, distance = self.world.progress, self.world.distance * self.zoom
        shade = interpolate(SHADES, progress)
        layers = self.far, self.middle, self.near
        ages = [layer.find_oldest(distance, self.width, shade) for layer in layers]
        (age, index), layer = max(zip(ages, layers), key=lambda pair: pair[0][0])
        if age >= 2:
            layer.refresh(index, progress)

    def _paint_sky(self) -> None:
        """A part of the lines at each call: the colors change slowly"""
        progress = self.world.progress
        heights = range(len(SKIES[0][1]))
        stops = [
            (
                height / (len(heights) - 1),
                interpolate([(ratio, row[height]) for ratio, row in SKIES], progress),
            )
            for height in heights
        ]
        size = self.height / SKY_BANDS
        for band in range(self.sky_step, SKY_BANDS, SKY_REFRESH):
            color = interpolate(stops, band / (0.8 * SKY_BANDS))
            area = (0, math.floor(band * size), self.width, math.ceil(size))
            self.sky.fill(color, area)
        self.sky_step = (self.sky_step + 1) % SKY_REFRESH

    # --------------------------------------------------------------- drawing

    @property
    def altitude(self) -> float:
        """0: in the garden or in the meadow, 1: above the clouds"""
        progress = self.world.progress
        up = smooth_step((progress - SKY_START + 0.03) / 0.09)
        return up - smooth_step((progress - MEADOW_START + 0.04) / 0.09)

    def draw_world(self) -> None:
        self._draw_landscape()
        world, zoom = self.world, self.zoom
        for grain in world.pollen:
            x = world.to_screen(grain.x)
            if -40 < x < WIDTH + 40:
                wave = math.sin(5 * self.time - 0.9 * grain.row)
                image = self.pollen_images[round(1 + wave)]
                center = x * zoom, (grain.y + 7 * wave) * zoom
                self.screen.blit(image, image.get_rect(center=center))
        for flower in world.flowers:
            x = world.to_screen(flower.x)
            if -200 < x < WIDTH + 200:
                self._draw_flower(flower, x)
        self._draw_rings()
        self._draw_friends()
        self.petals.draw(self.screen)
        self._draw_player()
        self._draw_leaves()

    def _draw_landscape(self) -> None:
        screen, zoom, world = self.screen, self.zoom, self.world
        progress, altitude = world.progress, self.altitude
        shift = 640 - world.y  # The camera follows the player a little
        far = 430 + 50 * altitude + 0.03 * shift
        screen.blit(self.sky, (0, 0), (0, 0, self.width, (far + 250) * zoom))
        if progress > 0.76:
            self._draw_stars((progress - 0.76) / 0.12)
        self._blit_center(self.sun, 150 + 330 * progress, 210 + 440 * progress**2)
        ratio = (progress - SKY_START) / (MEADOW_START - SKY_START)
        if -0.1 < ratio < 1.15:
            x, y = 1000 - 1180 * ratio, 690 + 40 * altitude
            self._blit_center(self.rainbow, x, y)
        images = self.cloud_images[round(progress * (CLOUD_TINTS - 1))]
        for x, y, index in self.clouds:
            self._blit_center(images[index], x, y)
        if -0.1 < ratio < 1.3:
            for index, balloon in enumerate(self.balloons):
                x = 900 + 420 * index - (1250 + 200 * index) * ratio
                y = 330 + 230 * index + 14 * math.sin(self.time + 2 * index)
                self._blit_center(balloon, x, y)
        distance = world.distance * zoom
        middle = 560 + 120 * altitude + 0.06 * shift
        near = 760 + 180 * altitude + 0.1 * shift
        ground = GROUND_Y + 300 * altitude
        clouds = GROUND_Y + 250 * (1 - altitude)
        # Each layer is hidden by the next one from some height
        bottom = min(clouds + 130, ground + 90) * zoom
        self.far.draw(screen, distance, far * zoom, (middle + 230) * zoom)
        self.middle.draw(
            screen, distance, middle * zoom, min((near + 285) * zoom, bottom)
        )
        self.near.draw(screen, distance, near * zoom, bottom)
        if altitude < 1:
            self._draw_spectators(ground)
        if altitude > 0:
            self._draw_ground(self.cloud_sea, clouds)
        if altitude < 1:
            night = progress > (SKY_START + MEADOW_START) / 2
            self._draw_ground(self.grounds[night], ground)

    def _draw_spectators(self, ground: float) -> None:
        distance = self.world.distance
        for index in range(
            int(distance // SPECTATOR_GAP), int(distance // SPECTATOR_GAP) + 2
        ):
            x = 500 + index * SPECTATOR_GAP - distance
            pose = AWAKE
            if x < 620:  # The butterfly is coming
                pose = WAVE if self.time % 0.4 < 0.2 else WAVE_BACK
            jump = 18 * abs(math.sin(5 * self.time)) if x < 620 else 0
            image = self.spectators[SPECTATORS[index % len(SPECTATORS)], pose]
            self._blit_center(image, x, ground - 30 - jump)

    def _blit_center(self, image, x: float, y: float) -> None:
        rect = image.get_rect(center=(round(x * self.zoom), round(y * self.zoom)))
        self.screen.blit(image, rect)

    def _draw_ground(self, image: pygame.Surface, y: float) -> None:
        width = image.get_width()
        x = -(round(self.world.distance * self.zoom) % width)
        while x < self.width:
            self.screen.blit(image, (x, round(y * self.zoom)))
            x += width

    def _draw_stars(self, strength: float) -> None:
        strength = min(strength, 1.0)
        for x, y, phase in self.night_stars:
            size = (2 + 2 * math.sin(2 * self.time + phase)) * strength * self.zoom
            if size > 0.5:
                center = x * self.zoom, y * self.zoom
                pygame.draw.circle(self.screen, (255, 244, 214), center, size)

    def _draw_flower(self, flower: Flower, x: float) -> None:
        zoom = self.zoom
        sway = 9 * math.sin(1.6 * self.time + flower.x)
        top = Vector(x + sway, flower.y + 5 * math.sin(2 * self.time + flower.x))
        dusk = flower.place == MEADOW
        if flower.place == SKY:
            self._draw_stem(top, Vector(x, flower.y + 168), dusk)
            self._blit_center(self.flower_cloud, x, flower.y + 205)
        else:
            bottom = GROUND_Y + 70 + 300 * self.altitude
            self._draw_stem(top, Vector(x - 24, bottom), dusk)
        if not flower.open:
            bud = self.buds[flower.kind][
                round(2 + 2 * math.sin(2 * self.time + x / 99))
            ]
            self._blit_center(bud, top.x, top.y - 14)
            return
        if dusk:
            glow = self.glows[flower.kind]
            rect = glow.get_rect(center=(top.x * zoom, top.y * zoom))
            self.screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
        frame = min(int(flower.age * BLOOM_RATE), len(BLOOM_SCALES) - 1)
        self._blit_center(self.flower_images[flower.kind][frame], top.x, top.y)

    def _draw_stem(self, top: Vector, bottom: Vector, dusk: bool) -> None:
        zoom = self.zoom
        color = (58, 120, 120) if dusk else (62, 156, 84)
        middle = (top + bottom) / 2 + Vector(20, 0)
        points = []
        for step in range(9):
            t = step / 8
            point = top * (1 - t) ** 2 + middle * 2 * t * (1 - t) + bottom * t * t
            points.append(point * zoom)
        for width, tint in ((17, mix(color, INK, 0.5)), (10, color)):
            size = max(2, round(width * zoom))
            pygame.draw.lines(self.screen, tint, False, points, size)
        if bottom.y - top.y > 260:
            for index, side in ((4, 1), (5, 0)):
                image = self.leaf[1 - side]
                x, y = points[index]
                left = x if side else x - image.get_width()
                self.screen.blit(image, (left, y - image.get_height() * 0.8))

    def _draw_rings(self) -> None:
        for x, y, age, color in self.rings:
            ratio = age / 0.45
            radius = (70 + 190 * ratio) * self.zoom
            width = max(1, round(20 * (1 - ratio) * self.zoom))
            center = x * self.zoom, y * self.zoom
            pygame.draw.circle(
                self.screen, mix(color, WHITE, 0.5), center, radius, width
            )

    def _draw_friends(self) -> None:
        zoom = self.zoom
        blits = []
        for friend in self.friends:
            frame = int(14 * self.time + 3 * friend.phase) % FRIEND_FRAMES
            image = self.friend_images[friend.color][friend.size][frame]
            width, height = image.get_size()
            position = friend.x * zoom - width / 2, friend.y * zoom - height / 2
            blits.append((image, position))
        self.screen.fblits(blits)

    def _draw_player(self) -> None:
        zoom = self.zoom
        # The body goes up when the wings go down
        y = self.world.y - 12 * sum(self.wings)
        center = Vector(self.player_x, y) * zoom
        for side, opening in enumerate(self.wings):
            step = round((opening + 1) / 2 * (WING_STEPS - 1))
            image, offset = self.wing_images[side][min(max(step, 0), WING_STEPS - 1)]
            hinge = center + Vector(10 if side == RIGHT else -10, 0) * zoom
            self.screen.blit(image, hinge + offset)
        mood = "blink" if self.time % 3.2 < 0.13 else "happy"
        if self.laugh > 0 or self.over:
            mood = "laugh"
        elif self.oops > 0:
            mood = "oops"
        image, offset = self.bodies[mood]
        self.screen.blit(image, center + offset)

    def _draw_leaves(self) -> None:
        """Very close to the camera, at the bottom"""
        altitude = self.altitude
        if altitude >= 1:
            return
        images = self.leaves[self.world.progress > (SKY_START + MEADOW_START) / 2]
        gap = 610
        offset = 1.5 * self.world.distance
        first = int(offset // gap)
        for index in range(first, first + 3):
            image = images[index % 3]
            x, y = (index * gap - offset) * self.zoom, 1105 + 300 * altitude
            self.screen.blit(image, (x, y * self.zoom))

    def draw_hud(self) -> None:
        x, y = HUD_FLOWER
        for index in range(PETALS):
            full = index < self.shown_petals
            self._blit_center(self.progress_petals[full][index], x, y)
        self._blit_center(self.progress_heart, x, y)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        target = self.world.find_target()
        height = self.world.y + 0.35 * self.world.vy
        if target is not None:
            margin = 30 if self.pilot_flaps else -30
            self.pilot_flaps = height > target - margin
        self.pilot_time += 1 / 30
        if self.pilot_flaps:
            body.flap(self.pilot_time, period=1.2)
        else:
            body.hands = WIDE

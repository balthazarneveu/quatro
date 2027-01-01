"""A frog jumps from leaf to leaf across the pond, and gathers the choir of small frogs."""

import math
import random
from functools import lru_cache
from typing import Callable, List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.frog_world import (
    AUTO_JUMP,
    CATCH,
    CONCERT,
    CROCODILE,
    EMERGE,
    GIANT_JUMP,
    JOIN,
    JUMP,
    LAND,
    LILY,
    LOTUS,
    MUSHROOM,
    NIGHT,
    RAIN,
    STAGE,
    SUNSET,
    TURTLE,
    Pad,
    Pond,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import frog_sprites as sprites
from quatro.graphics.pictograms import CROUCH_JUMP, MOVE_SIDE
from quatro.sound.sound import play_sound

LANE = 225.0  # Pixels between two pads, next to the frog
DEPTH = 2.6  # Distance of the camera, in rows
FROG_Y, FINAL_FROG_Y = 0.66, 0.74  # Relative to the height of the screen
HORIZON, FINAL_HORIZON = -0.25, 0.3  # The camera looks at the sky at the end
JUMP_PIXELS = 230.0
SIZE = 0.85  # Of the pictures of the pads
FROG_SIZE = 0.78
SHORE = 590.0  # Distance of the sides of the pond, in pixels
SCALE_STEP = math.log(1.045)
SKY_HEIGHT = 0.34
STAGE_FADE = 3.0  # seconds
HINT_DELAY = 3.2  # seconds without any jump

MELODY = (0, 1, 2, 0, 2, 3, 4, 3, 4, 2, 1, 3, 2, 1, 0)
CHIMES = tuple(f"chime_{index}" for index in range(5))
NOTE_COLORS = ((255, 110, 130), (255, 180, 70), (110, 214, 120), (96, 180, 250))
NOTE_COLORS += ((196, 130, 250),)
DROPS = [(255, 255, 255), (196, 236, 250), (140, 206, 234)]
GOLD = [(255, 240, 150), (255, 206, 80), (255, 255, 255)]
KOI_COLORS = ((255, 120, 60), (240, 80, 80), (255, 180, 70))
# Places of the choir around the big lotus: x, depth
PLACES = ((-1.2, 0.1), (1.2, 0.1), (-1.0, 1.1), (1.0, 1.1), (0.0, 2.1))
PLACES += ((-1.05, 2.5), (1.05, 2.5), (0.0, 4.0))
BEAT = 0.36  # seconds. Of the concert


@lru_cache(maxsize=800)
def _scale(image: pygame.Surface, level: int) -> pygame.Surface:
    image = pygame.transform.smoothscale_by(image, math.exp(level * SCALE_STEP))
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def scale_image(image: pygame.Surface, scale: float, coarse: int = 1):
    """coarse: fewer sizes, for what nobody looks at"""
    level = math.log(max(scale, 0.02)) / SCALE_STEP
    return _scale(image, round(level / coarse) * coarse)


@lru_cache(maxsize=120)
def _deform(image: pygame.Surface, width: int, height: int, angle: int):
    """Size in steps of 3 pixels"""
    image = pygame.transform.smoothscale(image, (3 * width, 3 * height))
    if angle:
        image = pygame.transform.rotozoom(image, angle, 1.0)
    image.set_alpha(255, pygame.RLEACCEL)
    return image


@lru_cache(maxsize=200)
def _turn(image: pygame.Surface, level: int, angle: int) -> pygame.Surface:
    image = pygame.transform.rotozoom(image, angle, math.exp(level * SCALE_STEP))
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def tint(image: pygame.Surface, color: Optional[Sequence[int]]) -> pygame.Surface:
    if color is None:
        return image
    image = image.copy()
    image.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def noise(index: int, seed: int) -> float:
    """Always the same, from 0 to 1"""
    return (index * 7919 + seed * 5641 + index * index * 31) % 997 / 997


class PondView:
    """Water, shores, and projection of the pond on the screen"""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.time = 0.0
        self.camera = 0.0  # Depth
        self.tilt = 0.0  # 1 to see the sky
        self.stage = 0
        self.fade = 0.0  # Remaining part of the previous stage
        self.rain = 0.0
        self.top = 0.0  # Everything is hidden by the foliage above
        self.ripples: List[list] = []  # x, depth, age, size
        self.kois = [
            [random.uniform(-2, 2), 1.4 * index, random.choice((-1, 1)), index % 3]
            for index in range(4)
        ]
        self.shore_stages: dict = {}
        self.water = sprites.WATERS[0]
        self.background = self._create_background()
        self.background_age = 0.0
        self._load_sprites()

    def _load_sprites(self) -> None:
        shore = {
            "reeds0": sprites.create_reeds(0),
            "reeds1": sprites.create_reeds(1),
            "bush0": sprites.create_bush(0),
            "bush1": sprites.create_bush(1),
            "willow": sprites.create_willow(),
        }
        self.shore = [
            {name: tint(image, color) for name, image in shore.items()}
            for color in sprites.TINTS
        ]
        self.wavelets = [sprites.create_wavelet(alpha) for alpha in (70, 120)]
        self.duckweed = [
            tint(sprites.create_duckweed(), color) for color in sprites.TINTS
        ]
        flowers = [
            sprites.create_small_flower(color)
            for color in ((255, 250, 250), (255, 196, 220))
        ]
        self.small_flowers = [
            [tint(image, color) for image in flowers] for color in sprites.TINTS
        ]
        self.koi_images = []
        for color in KOI_COLORS:
            images = [sprites.create_koi(color, bend) for bend in (0, 1)]
            flipped = [pygame.transform.flip(image, True, False) for image in images]
            self.koi_images.append({1: images, -1: flipped})
        self.sky = sprites.create_night_sky(self.width, int(SKY_HEIGHT * self.height))
        self.moon = sprites.create_moon(round(330 * self.zoom))
        self.reflection = sprites.create_moon_reflection()

    def _create_background(self) -> pygame.Surface:
        column = sprites.vertical_gradient(1, self.height, self.water)
        return pygame.transform.scale(column, (self.width, self.height))

    def _mix_stages(self, colors) -> tuple:
        now, before = colors[self.stage], colors[max(self.stage - 1, 0)]
        return sprites.mix(now, before, self.fade)

    @property
    def tint_stage(self) -> int:
        """Of the sprites: changes in the middle of the fading"""
        return max(self.stage - (self.fade > 0.5), 0)

    def water_color(self, y: float) -> Tuple[int, int, int]:
        ratio = min(max(y / self.height, 0.0), 0.999) * (len(self.water) - 1)
        index = int(ratio)
        return sprites.mix(self.water[index], self.water[index + 1], ratio - index)

    def update(self, dt: float, stage: int) -> None:
        self.time += dt
        if stage != self.stage:
            self.stage, self.fade = stage, 1.0
        if self.fade > 0:
            self.fade = max(0.0, self.fade - dt / STAGE_FADE)
            self.background_age += dt
            if self.background_age > 0.1 or self.fade == 0:
                self.background_age = 0.0
                self.water = [
                    self._mix_stages([water[i] for water in sprites.WATERS])
                    for i in range(4)
                ]
                self.background = self._create_background()
        self.rain += ((stage == RAIN) - self.rain) * min(1.0, dt)
        for ripple in self.ripples:
            ripple[2] += dt
        self.ripples = [ripple for ripple in self.ripples if ripple[2] < 1.3]
        for koi in self.kois:
            koi[0] += 0.45 * koi[2] * dt
            if abs(koi[0]) > 2.6 or koi[1] < self.camera - 1.5:
                if koi[1] < self.camera - 1.5:
                    koi[1] = self.camera + random.uniform(4.5, 6.5)
                koi[2] = random.choice((-1, 1))
                koi[0] = -2.5 * koi[2]

    def project(self, x: float, depth: float, height: float = 0.0):
        """Position on the screen, and scale"""
        far = max(depth - self.camera, -1.6)
        scale = DEPTH / (far + DEPTH)
        tilt = self.tilt
        horizon = (HORIZON + (FINAL_HORIZON - HORIZON) * tilt) * self.height
        ground = (FROG_Y + (FINAL_FROG_Y - FROG_Y) * tilt) * self.height
        scale_px = scale * self.zoom
        return (
            self.width / 2 + x * LANE * scale_px,
            horizon + (ground - horizon) * scale - height * JUMP_PIXELS * scale_px,
            scale_px,
        )

    def blit(
        self, image, x: float, y: float, scale: float, anchor="center", coarse=1
    ) -> None:
        image = scale_image(image, scale, coarse)
        rect = image.get_rect()
        setattr(rect, anchor, (round(x), round(y)))
        if rect.bottom > self.top and rect.top < self.height:
            self.screen.blit(image, rect)

    def draw_water(self, moon_depth: Optional[float]) -> None:
        self.screen.blit(self.background, (0, 0))
        horizon = HORIZON + (FINAL_HORIZON - HORIZON) * self.tilt
        if horizon > 0:
            bottom = round(horizon * self.height)
            self.screen.blit(self.sky, (0, bottom - self.sky.get_height()))
            center = self.width / 2, bottom - 0.108 * self.height
            self.screen.blit(self.moon, self.moon.get_rect(center=center))
        self._draw_kois()
        if moon_depth is not None:
            x, y, scale = self.project(0, moon_depth)
            sway = 5 * math.sin(self.time * 1.7) * scale
            self.blit(self.reflection, x + sway, y, scale)
        self._draw_wavelets(moon_depth)
        self._draw_ripples()

    def _draw_kois(self) -> None:
        for x, depth, side, kind in self.kois:
            wave = 0.08 * math.sin(self.time * 1.3 + depth)
            x, y, scale = self.project(x, depth + wave)
            bend = int(self.time * 3 + depth) % 2
            self.blit(self.koi_images[kind][side][bend], x, y, 0.9 * scale, coarse=2)

    def _draw_wavelets(self, moon_depth: Optional[float]) -> None:
        first = math.floor(2 * (self.camera - 1.2))
        for index in range(first, first + 18):
            for seed in range(2):
                x = 5 * noise(index, seed) - 2.5
                x += 0.12 * math.sin(self.time * 0.9 + index + 2 * seed)
                x, y, scale = self.project(x, (index + noise(index, seed + 5)) / 2)
                glint = math.sin(self.time * 1.6 + 2.1 * index + seed) > 0.2
                self.blit(self.wavelets[glint], x, y, scale, coarse=4)
            free = moon_depth is None or abs(index / 2 - moon_depth) > 1.6
            if free and index % 2 and noise(index, 2) < 0.7:  # Between the rows
                x = 3.2 * noise(index, 4) - 1.6
                x, y, scale = self.project(x, index / 2 + 0.05)
                image = self.small_flowers[self.tint_stage][index // 2 % 2]
                self.blit(image, x, y, scale, coarse=2)
            if index % 5 == 0:
                x = 3.4 * noise(index, 9) - 1.7
                x, y, scale = self.project(x, index / 2 + 0.25)
                self.blit(self.duckweed[self.tint_stage], x, y, scale, coarse=2)

    def _draw_ripples(self) -> None:
        flat = 0.56 - 0.2 * self.tilt
        for x, depth, age, size in self.ripples:
            x, y, scale = self.project(x, depth)
            color = self.water_color(y)
            for delay in (0.0, 0.16, 0.32):
                ratio = (age - delay) / 0.95
                if not 0 < ratio < 1:
                    continue
                radius = size * (90 + 190 * ratio) * scale
                rect = pygame.Rect(0, 0, 2 * radius, 2 * radius * flat)
                rect.center = x, y
                light = sprites.mix(color, (255, 255, 255), 0.75 * (1 - ratio))
                width = max(1, round(7 * (1 - ratio) * scale))
                pygame.draw.ellipse(self.screen, light, rect, width)

    def _shore(self, depth: float) -> float:
        return SHORE + 46 * math.sin(1.3 * depth) + 24 * math.sin(2.9 * depth)

    def draw_shores(self) -> None:
        if self.tilt > 0.9:
            return
        grass = self._mix_stages(sprites.GRASSES)
        slide = 0.6 * self.width * self.tilt
        first = math.floor(2 * self.camera)
        for side in (-1, 1):
            points = []
            for index in range(first, first + 28):
                x, y, scale = self.project(0, index / 2)
                points.append((x + side * (self._shore(index / 2) * scale + slide), y))
            edge = self.width / 2 * (1 + side) + side * 9
            corners = [(edge, points[-1][1]), (edge, points[0][1])]
            light = sprites.mix(grass, (255, 255, 255), 0.35)
            shifted = [(x - side * 9 * self.zoom, y + 7 * self.zoom) for x, y in points]
            pygame.draw.polygon(self.screen, light, shifted + corners)
            pygame.draw.polygon(self.screen, grass, points + corners)

    def shore_sprites(self) -> List[Tuple[float, Callable]]:
        """Plants: (depth, function)"""
        if self.tilt > 0.9:
            return []
        elements = []
        first = math.floor(2 * self.camera) + 1
        for index in range(first, first + 15):
            stage = self.shore_stages.setdefault(index, self.stage)
            stage = max(stage, self.tint_stage)
            for side in (-1, 1):
                choice = int(97 * noise(index, side + 3)) % 5
                name, offset, size = (
                    ("reeds0", 6, 0.9),
                    ("bush0", 190, 1.1),
                    ("reeds1", 20, 0.95),
                    ("willow", 300, 1.25),
                    ("bush1", 170, 1.0),
                )[choice]
                depth = index / 2 + 0.01 * side
                image = self.shore[stage][name]
                elements.append(
                    (depth, self._plant_drawer(image, side, depth, offset, size))
                )
        return elements

    def _plant_drawer(self, image, side, depth, offset, size) -> Callable:
        def draw():
            x, y, scale = self.project(0, depth)
            x += side * ((self._shore(depth) + offset) * scale)
            x += side * 0.6 * self.width * self.tilt
            half = image.get_width() * size * scale / 2
            if -half < x < self.width + half:
                self.blit(image, x, y + 12 * scale, size * scale, "midbottom", 2)

        return draw

    def draw_rain(self) -> None:
        if self.rain < 0.05:
            return
        zoom = self.zoom
        for _ in range(round(46 * self.rain)):
            x, y = random.uniform(0, 1.1) * self.width, random.random() * self.height
            length = random.uniform(26, 60) * zoom
            end = x - 0.16 * length, y + length
            pygame.draw.line(self.screen, (214, 234, 248), (x, y), end, 2)
        for _ in range(round(14 * self.rain)):
            x, y = random.random() * self.width, random.random() * self.height
            size = (14 + 22 * y / self.height) * zoom
            rect = pygame.Rect(x, y, size, 0.5 * size)
            pygame.draw.ellipse(self.screen, (206, 230, 244), rect, 2)


class FrogScene(WorldScene):
    MUSIC = "music_frog"
    HINT = CROUCH_JUMP
    SOUNDS = (
        "shimmer_win",
        "boing",
        "croak",
        "splash",
        "whoosh",
        "magic",
        "sparkle",
        "pop",
        "land",
        *CHIMES,
    )
    LOADING_COLOR = (104, 208, 196)

    def load(self) -> None:
        self.pond = Pond(self.duration)
        self.view = PondView(self.screen)
        self._load_sprites()
        self.arms_were_up = False
        self.notes: List[list] = []  # x, y, age, image, drift
        self.melody = 0
        self.joining: List[list] = (
            []
        )  # Friends jumping to the branch: age, start, index
        self.singing = [0.0] * self.pond.num_friends  # Remaining time
        self.tongue: Optional[list] = None  # Age, position of the fly
        self.angle = 0.0
        self.concert_time = 0.0
        self.beats = 0
        self.side_hint = False

    def _load_sprites(self) -> None:
        pads = {f"{LILY}{variant}": sprites.create_pad(variant) for variant in range(3)}
        pads[MUSHROOM] = sprites.create_mushroom()
        pads[f"{TURTLE}0"] = sprites.create_turtle(False)
        pads[f"{TURTLE}1"] = sprites.create_turtle(True)
        pads[f"{CROCODILE}0"] = sprites.create_crocodile(False)
        pads[f"{CROCODILE}1"] = sprites.create_crocodile(True)
        pads["bud"] = sprites.create_lotus_bud()
        pads["back"] = sprites.create_lotus(False)
        pads["front"] = sprites.create_lotus(True)
        self.pads = [
            {name: tint(image, color) for name, image in pads.items()}
            for color in sprites.TINTS
        ]
        # The flowers shine in the night
        gold = (255, 214, 130)
        for name in ("bud", "back", "front"):
            self.pads[NIGHT][name] = tint(pads[name], (255, 226, 255))
        self.stage_back = sprites.create_lotus(False, gold)
        self.stage_front = sprites.create_lotus(True, gold)
        self.frog = [sprites.create_frog(blink) for blink in (False, True)]
        self.leaping = sprites.create_leaping_frog()
        self.hero = [
            sprites.create_singer(sprites.GREEN, singing, True)
            for singing in (False, True)
        ]
        self.friends = [
            [sprites.create_singer(color, singing) for singing in (False, True)]
            for color in sprites.FRIENDS
        ]
        self.umbrella = sprites.create_umbrella()
        self.flies = [
            [sprites.create_dragonfly(up) for up in (False, True)],
            [sprites.create_firefly(up) for up in (False, True)],
        ]
        self.note_images = [
            sprites.create_note(index % 2, color)
            for index, color in enumerate(NOTE_COLORS)
        ]
        count = self.pond.num_friends
        size = self.width, round(180 * self.zoom)
        perch = sprites.create_perch(*size, count)
        self.perches = [tint(perch, color) for color in sprites.TINTS]
        for image in self.perches:
            image.set_alpha(255, pygame.RLEACCEL)
        self.friend_size = 0.46 if count < 6 else 0.36
        self.shadow_friend = self.friends[0][0].copy()
        for color, flag in (
            ((0, 0, 0, 170), pygame.BLEND_RGBA_MULT),
            ((24, 70, 62, 0), pygame.BLEND_RGBA_ADD),
        ):
            self.shadow_friend.fill(color, special_flags=flag)

    def play(self, dt: float, playing: bool) -> None:
        pond, motion, view = self.pond, self.motion, self.view
        raised = motion.arms_up
        jump = motion.jumped or (raised and not self.arms_were_up)
        self.arms_were_up = raised
        side = motion.side + 0.4 * motion.lean
        for event, thing in pond.update(dt, side, motion.crouch, jump, playing):
            self._react(event, thing)
        view.update(dt, pond.stage)
        view.camera += (pond.depth - view.camera) * min(1.0, 4.5 * dt)
        giant = pond.flight is not None and pond.flight.giant
        target = 1.0 if pond.concert else 0.0
        if giant:
            target = ease(1.5 * pond.flight.ratio)
        view.tilt += (target - view.tilt) * min(1.0, 5 * dt)
        self._turn(dt)
        self._move_effects(dt)
        if playing:
            self._help()
        if pond.concert:
            self._sing(dt)
            if self.concert_time > 1.6 and playing:
                self.win(3)

    def _help(self) -> None:
        pond = self.pond
        if pond.waiting > HINT_DELAY and self.hint_time <= 0:
            self.show_hint(CROUCH_JUMP, AUTO_JUMP - HINT_DELAY)
        if pond.ride > 0 and not self.side_hint:
            self.side_hint = True
            self.show_hint(MOVE_SIDE, 2.5)

    def _turn(self, dt: float) -> None:
        """The frog looks where it will jump"""
        pond = self.pond
        x, y, _ = self.view.project(pond.x, pond.depth)
        to_x, to_y, _ = self.view.project(pond.target.x, pond.target.depth)
        angle = 0.0
        if not pond.concert and pond.ride <= 0 and to_y < y:
            angle = math.degrees(math.atan2(x - to_x, y - to_y))
        limit = 38 if pond.flight else 16
        angle = min(max(angle, -limit), limit)
        if pond.flight and pond.flight.giant:
            angle = 9 * math.sin(self.time * 3)
        self.angle += (angle - self.angle) * min(1.0, 10 * dt)

    @property
    def frog_position(self) -> Tuple[float, float, float]:
        pond = self.pond
        return self.view.project(pond.x, pond.depth, pond.height)

    def _ripple(self, pad: Pad, size: float = 1.0) -> None:
        self.view.ripples.append([pad.x, pad.depth, 0.0, size])

    def _react(self, event: str, thing) -> None:
        zoom = self.zoom
        x, y, _ = self.frog_position
        burst = self.particles.burst
        if event == JUMP:
            play_sound("boing")
            self._ripple(self.pond.pad, 0.8)
            burst((x, y + 40 * zoom), DROPS, 10, 320 * zoom, 8 * zoom, 0.5)
            self.hint_time = min(self.hint_time, 0.3) if self.pond.jumps > 1 else 2.0
        elif event == GIANT_JUMP:
            play_sound("whoosh")
            play_sound("magic")
            self.hint_time = 0.0
            self._ripple(self.pond.pad, 1.6)
            burst((x, y), DROPS + GOLD, 60, 800 * zoom, 12 * zoom, 1.0)
        elif event == LAND:
            self._land(thing, x, y)
        elif event == CATCH:
            play_sound("sparkle")
            target = self.view.project(thing.x, thing.depth, thing.height)
            self.tongue = [0.0, target[:2]]
            burst(target[:2], GOLD, 14, 380 * zoom, 8 * zoom, 0.6)
        elif event == EMERGE:
            play_sound("splash")
            self._ripple(thing)
            target = self.view.project(thing.x, thing.depth)
            burst(target[:2], DROPS, 24, 420 * zoom, 8 * zoom, 0.7)
        elif event == JOIN:
            play_sound("croak")
            pad, friend = thing
            start = self.view.project(pad.x, pad.depth, pad.height)
            self.joining.append([0.0, start, friend])
            burst(start[:2], GOLD, 24, 560 * zoom, 9 * zoom, 0.8)
        elif event == CONCERT:
            play_sound("splash")
            play_sound("magic")
            burst((x, y), GOLD + DROPS, 90, 1000 * zoom, 13 * zoom, 1.2)

    def _land(self, pad: Pad, x: float, y: float) -> None:
        zoom = self.zoom
        if pad.kind != TURTLE:
            self._ripple(pad, 1.0 if pad.kind in (LILY, LOTUS) else 1.5)
        pitch = MELODY[self.melody % len(MELODY)]
        self.melody += 1
        play_sound(CHIMES[pitch])
        self._add_note(x, y - 90 * zoom, pitch)
        if self.pond.friends:  # The choir answers
            singer = self.melody % len(self.pond.friends)
            self.singing[singer] = 0.5
            self._add_note(*self._perch_place(singer), pitch)
        colors = DROPS
        if pad.kind == LOTUS:
            play_sound("pop")
            colors = [(255, 190, 220), (255, 230, 240), (255, 220, 120)]
        elif pad.kind == MUSHROOM:
            play_sound("land")
            colors = [(255, 110, 110), (255, 255, 255)]
        self.particles.burst((x, y + 30 * zoom), colors, 16, 400 * zoom, 9 * zoom, 0.6)

    def _add_note(self, x: float, y: float, pitch: int) -> None:
        self.notes.append([x, y, 0.0, self.note_images[pitch], random.uniform(-1, 1)])

    def _move_effects(self, dt: float) -> None:
        for note in self.notes:
            note[2] += dt
        self.notes = [note for note in self.notes if note[2] < 1.6]
        for friend in self.joining:
            friend[0] += dt / 0.9
            if friend[0] >= 1:
                self.singing[friend[2]] = 0.7
                x, y = self._perch_place(friend[2])
                self._add_note(x, y, friend[2] % 5)
        self.joining = [friend for friend in self.joining if friend[0] < 1]
        self.singing = [max(0.0, time - dt) for time in self.singing]
        if self.tongue:
            self.tongue[0] += dt
            if self.tongue[0] > 0.22:
                self.tongue = None
        giant = self.pond.flight and self.pond.flight.giant
        if giant and random.random() < 50 * dt:
            x, y, _ = self.frog_position
            zoom = self.zoom
            self.particles.burst((x, y), GOLD, 2, 180 * zoom, 9 * zoom, 0.9)

    def _sing(self, dt: float) -> None:
        self.concert_time += dt
        if self.concert_time > 0.9 + BEAT * self.beats:
            pitch = MELODY[self.beats % len(MELODY)]
            play_sound(CHIMES[pitch])
            count = self.pond.num_friends
            for singer in (self.beats % count, (self.beats + 2) % count):
                self.singing[singer] = BEAT
                x, y, _ = self._concert_place(singer)
                self._add_note(x, y - 90 * self.zoom, (pitch + singer) % 5)
            x, y, _ = self.frog_position
            self._add_note(x, y - 200 * self.zoom, pitch)
            self.beats += 1

    def draw_world(self) -> None:
        pond, view = self.pond, self.view
        view.top = 100 * self.zoom if view.tilt < 0.01 else 0
        stages = [pad for row in pond.rows for pad in row if pad.kind == STAGE]
        moon = stages[0].depth if stages else None
        view.draw_water(moon)
        view.draw_shores()
        elements = view.shore_sprites()
        pads = [pad for row in pond.rows for pad in row] + pond.sunk
        if pond.pad not in pads:
            pads.append(pond.pad)
        for pad in pads:
            if pad.depth > view.camera - 1.45:
                # A pad is behind what stands on it
                elements.append((pad.depth, self._drawer(self._draw_pad, pad)))
        for fly in pond.flies:
            elements.append((fly.depth, self._drawer(self._draw_fly, fly)))
        if pond.concert:
            for index in range(pond.num_friends):
                depth = pond.pad.depth + PLACES[index][1]
                elements.append((depth, self._drawer(self._draw_singer, index)))
        if pond.flight is not None:
            elements.append((pond.depth - 0.3, self._draw_frog))
        elements.sort(key=lambda element: -element[0])
        for _, draw in elements:
            draw()
        view.draw_rain()

    @staticmethod
    def _drawer(function: Callable, *args) -> Callable:
        return lambda: function(*args)

    def _draw_pad(self, pad: Pad) -> None:
        pond, view = self.pond, self.view
        under_frog = pad is pond.pad and pond.flight is None
        dip = 0.0
        if pad.age is not None and pad.age < 0.6:  # Goes down under the weight
            dip = 16 * math.exp(-5 * pad.age) * math.cos(14 * pad.age)
        x, y, scale = view.project(pad.x, pad.depth)
        y += (dip + 3 * math.sin(self.time * 1.8 + 3 * pad.depth)) * scale
        size = SIZE * scale * max(1 - pad.sinking, 0.02)
        if pad is pond.target and pond.flight is None and not pond.concert:
            if pond.ride <= 0:
                self._draw_target(pad, x, y, scale)
        images = self.pads[max(pad.stage, view.tint_stage)]
        if pad.kind == STAGE:
            self._draw_stage(x, y, scale, under_frog)
            return
        if pad.kind == MUSHROOM:
            squash = 1 - 0.012 * dip
            view.blit(images[MUSHROOM], x, y + 62 * scale, size * squash, "midbottom")
        elif pad.kind == TURTLE:
            stroke = int(self.time * (3 if pond.ride > 0 else 1.2)) % 2
            view.blit(images[f"{TURTLE}{stroke}"], x, y - 12 * scale, size)
        elif pad.kind == CROCODILE:
            happy = pad.age is not None
            view.blit(images[f"{CROCODILE}{int(happy)}"], x, y, size)
        else:
            view.blit(images[f"{LILY}{pad.variant % 3}"], x, y, size)
        opened = pad.kind == LOTUS and pad.age is not None
        if opened:
            bloom = 0.55 + 0.45 * ease(pad.age * 4)
            view.blit(images["back"], x, y - 8 * scale, size * bloom)
        elif pad.kind == LOTUS:
            sway = 1 + 0.05 * math.sin(self.time * 3 + pad.depth)
            view.blit(images["bud"], x, y - 30 * scale, 1.15 * size * sway)
        if pad.friend is not None:
            self._draw_waiting_friend(pad, x, y, scale)
        if under_frog:
            self._draw_frog()
        if opened:
            view.blit(images["front"], x, y - 8 * scale, size * bloom)

    def _draw_stage(self, x, y, scale: float, under_frog: bool) -> None:
        view = self.view
        sway = 1 + 0.02 * math.sin(self.time * 2)
        view.blit(self.stage_back, x, y - 22 * scale, 1.5 * scale * sway)
        if under_frog:
            self._draw_frog()
        view.blit(self.stage_front, x, y - 10 * scale, 1.4 * scale)

    def _draw_target(self, pad: Pad, x: float, y: float, scale: float) -> None:
        """Ring of light around the next pad, and dots showing the jump"""
        pulse = 0.5 + 0.5 * math.sin(self.time * 6)
        if pad.kind != CROCODILE:
            width = (270 + 22 * pulse) * scale
            rect = pygame.Rect(0, 0, width, 0.62 * width)
            rect.center = x, y + (26 if pad.kind == MUSHROOM else 2) * scale
            color = (255, 250, 190)
            pygame.draw.ellipse(self.screen, color, rect, max(2, round(7 * scale)))
        pond = self.pond
        for step in range(1, 6):
            ratio = (step - 0.5 + (self.time * 1.4) % 1) / 6
            height = pond.height + 4 * 0.5 * ratio * (1 - ratio)
            dot_x = pond.x + (pad.x - pond.x) * ratio
            depth = pond.depth + (pad.depth - pond.depth) * ratio
            dot = self.view.project(dot_x, depth, height)
            radius = (5 + 6 * math.sin(math.pi * ratio)) * self.zoom
            pygame.draw.circle(self.screen, (255, 250, 200), dot[:2], radius)

    def _draw_waiting_friend(self, pad: Pad, x: float, y: float, scale: float) -> None:
        rise = ease(pad.friend_age / 0.4)
        hop = 26 * abs(math.sin(self.time * 5)) + 90 * 4 * rise * (1 - rise)
        y -= (pad.height * JUMP_PIXELS + hop - 30) * scale
        singing = int(self.time * 3) % 2
        image = self.friends[pad.friend][singing]
        size = 0.66 * scale * (0.3 + 0.7 * rise)
        self.view.blit(image, x, y, size, "midbottom")

    def _draw_fly(self, fly) -> None:
        sway = 0.07 * math.sin(self.time * 4 + 9 * fly.depth)
        bob = 0.06 * math.sin(self.time * 5 + 5 * fly.depth)
        x, y, scale = self.view.project(fly.x + sway, fly.depth, fly.height + bob)
        glowing = fly.glowing or self.view.tint_stage >= SUNSET
        image = self.flies[glowing][int(self.time * 12) % 2]
        self.view.blit(image, x, y, 0.72 * scale)

    def _draw_frog(self) -> None:
        pond, zoom = self.pond, self.zoom
        x, y, scale = self.frog_position
        angle = round(self.angle / 4) * 4
        if pond.flight is not None:
            leaves_cap = pond.flight.start.kind == MUSHROOM and pond.flight.ratio < 0.4
            if not pond.flight.giant and not leaves_cap:
                self._draw_shadow(x, scale)
            size = FROG_SIZE * scale * (1 + 0.16 * min(pond.height, 1.6))
            level = round(math.log(size) / SCALE_STEP / 2) * 2
            image = _turn(self.leaping, level, round(self.angle / 6) * 6)
            center = x, y - 20 * scale
            self.screen.blit(image, image.get_rect(center=center))
            self._draw_tongue(x, y - 60 * scale)
            return
        size = FROG_SIZE * scale
        bottom = y + 52 * scale
        if pond.concert:
            singing = int(self.concert_time / BEAT) % 2
            hop = 26 * zoom * abs(math.sin(math.pi * self.concert_time / BEAT))
            self.view.blit(self.hero[singing], x, bottom - hop, 1.3 * size, "midbottom")
            return
        squash = pond.charge
        age = pond.pad.age
        if age is not None and age < 0.3:
            squash = max(squash, 0.7 * math.sin(math.pi * age / 0.3))
        stretch = 0.0
        if pond.waiting > 1.5:  # Impatient
            stretch = 0.05 * math.sin(self.time * 7)
        blink = (self.time + 0.4) % 2.6 < 0.13
        size_x = size * (1 + 0.24 * squash - stretch / 2)
        size_y = size * (1 - 0.36 * squash + stretch)
        image = self._deform(self.frog[blink], size_x, size_y, angle)
        rect = image.get_rect(center=(x, bottom - 132 * size_y))
        self.screen.blit(image, rect)
        if self.view.rain > 0.5:
            top = bottom - (250 - 60 * squash) * size
            self.view.blit(self.umbrella, x + 12 * scale, top, 0.95 * scale)
        self._draw_tongue(x, rect.centery - 30 * scale)

    @staticmethod
    def _deform(image, size_x: float, size_y: float, angle: int) -> pygame.Surface:
        width, height = image.get_size()
        size = round(width * size_x / 3), round(height * size_y / 3)
        return _deform(image, max(size[0], 1), max(size[1], 1), angle)

    def _draw_shadow(self, x: float, scale: float) -> None:
        pond = self.pond
        _, y, _ = self.view.project(pond.x, pond.depth)
        width = 110 * scale / (1 + 0.5 * pond.height)
        rect = pygame.Rect(0, 0, width, 0.5 * width)
        rect.center = x, y
        color = sprites.mix(self.view.water_color(y), (10, 20, 60), 0.35)
        pygame.draw.ellipse(self.screen, color, rect)

    def _draw_tongue(self, x: float, y: float) -> None:
        if not self.tongue:
            return
        ratio = math.sin(math.pi * self.tongue[0] / 0.22)
        end = pygame.Vector2(x, y).lerp(self.tongue[1], min(max(ratio, 0.0), 1.0))
        width = max(2, round(11 * self.zoom))
        pygame.draw.line(self.screen, sprites.TONGUE, (x, y), end, width)
        pygame.draw.circle(self.screen, sprites.TONGUE, end, 1.1 * width)

    def _perch_place(self, index: int) -> Tuple[float, float]:
        step = min(118 * self.zoom, 0.9 * self.width / self.pond.num_friends)
        x = self.width / 2 + (index - (self.pond.num_friends - 1) / 2) * step
        return x, 64 * self.zoom

    def _concert_place(self, index: int) -> Tuple[float, float, float]:
        x, depth = PLACES[index]
        return self.view.project(x, self.pond.pad.depth + depth)

    def _draw_singer(self, index: int) -> None:
        """From the branch to the leaves around the big flower"""
        x, y, scale = self._concert_place(index)
        ratio = ease((self.concert_time - 0.1 * index) / 0.7)
        pad = self.pads[NIGHT][f"{LILY}{index % 3}"]
        self.view.blit(pad, x, y, 0.72 * scale * max(ratio, 0.05))
        if index >= len(self.pond.friends):
            ratio = 1.0 if self.concert_time > 0.8 else 0.0  # Comes from the water
            if not ratio:
                return
        start_x, start_y = self._perch_place(index)
        x = start_x + (x - start_x) * ratio
        y = start_y + (y + 24 * scale - start_y) * ratio
        y -= 150 * self.zoom * 4 * ratio * (1 - ratio) * 0.5
        singing = self.singing[index] > 0
        hop = 20 * scale * singing * abs(math.sin(self.time * 12))
        image = self.friends[index][singing]
        self.view.blit(image, x, y - hop, 0.74 * scale, "midbottom")

    def draw_hud(self) -> None:
        self.view.top = 0
        zoom = self.zoom
        pond = self.pond
        leaving = ease(self.concert_time / 0.8)
        if leaving < 1:
            perch = self.perches[self.view.tint_stage]
            self.screen.blit(perch, (0, -200 * zoom * leaving))
        if not pond.concert:
            flying = [friend[2] for friend in self.joining]
            for index in range(pond.num_friends):
                x, y = self._perch_place(index)
                bottom = y + 30 * zoom
                image = self.shadow_friend
                if index in pond.friends and index not in flying:
                    singing = self.singing[index] > 0
                    image = self.friends[index][singing]
                    bottom -= 12 * zoom * singing
                size = self.friend_size * zoom
                self.view.blit(image, x, bottom, size, "midbottom")
        for age, (start_x, start_y, _), index in self.joining:
            end_x, end_y = self._perch_place(index)
            ratio = ease(age)
            x = start_x + (end_x - start_x) * ratio
            y = start_y + (end_y - start_y) * ratio
            y -= 130 * zoom * 4 * ratio * (1 - ratio) * (1 - ratio)
            size = (0.62 - (0.62 - self.friend_size) * ratio) * zoom
            size *= 1 + math.sin(math.pi * ratio)
            self.view.blit(self.friends[index][1], x, y, size)
        for x, y, age, image, drift in self.notes:
            size = min(age * 6, 1.0) * min((1.6 - age) * 3, 1.0)
            x += (20 * math.sin(5 * age + 3 * drift) + 50 * drift * age) * zoom
            self.view.blit(image, x, y - 120 * age * zoom, 0.8 * size * zoom)

    def autopilot(self, body: FakeBody) -> None:
        pond = self.pond
        body.hands, body.crouch, body.jump = DOWN, 0.0, 0.0
        rows = pond._next_rows()
        wanted = 0.0
        if pond.ride > 0:
            ahead = [f for f in pond.flies if 0 < f.depth - pond.depth < 0.6]
            wanted = ahead[0].x if ahead else 0.0
        elif rows:
            flies = [f.x for f in pond.flies if abs(f.depth - rows[0][0].depth) < 0.7]
            friends = [pad.x for pad in rows[0] if pad.friend is not None]
            wanted = (friends or flies or [0.0])[0]
        body.side = 0.75 * wanted
        phase = self.play_time % 1.3
        number = int(self.play_time / 1.3)
        if number % 4 == 3:  # Another way to jump
            body.hands = UP if phase > 0.7 else DOWN
        elif phase > 0.6:
            body.crouch = 0.9 if number % 5 == 2 else 0.55

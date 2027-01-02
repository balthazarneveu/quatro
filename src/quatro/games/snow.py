"""Snowflakes sliced with both hands in the polar night: an ice palace grows on the lake."""

import math
import random
from collections import deque
from typing import List, Sequence

import numpy as np
import pygame

from quatro.control.camera.fake import FakeBody
from quatro.control.hands_control import HandsControl
from quatro.games.fireflies import reach_screen
from quatro.games.fruit_ninja import RotatingSprite
from quatro.games.snow_world import (
    BUBBLE,
    CRYSTAL,
    FINALE,
    FLAKE,
    HEIGHT,
    LAKE_Y,
    LAND,
    NUM_DESIGNS,
    RADIUS,
    SLICE,
    SMALL,
    STAR,
    STORM,
    WIDTH,
    Event,
    SnowWorld,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import snow_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import create_twinkle, mix
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import SHOW_HANDS, TOUCH
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

# One color for each hand of each player, and the mouse
HAND_COLORS = ((90, 226, 255), (190, 176, 255), (120, 255, 214), (255, 190, 236))
HAND_COLORS += ((150, 220, 255),)
ICE = [(255, 255, 255), (190, 244, 255), (110, 222, 240), (176, 186, 255)]
TRAIL_DURATION = 0.3
FLAKE_STEP = 5  # degrees between two images. The same every 60 degrees
AURORA_STEP = 6  # Width of a ray
AURORA_RATE = 3.0  # seconds to follow the growth of the palace
NUM_MOTES = 46
GIANT_RADIUS, GIANT_CENTER = 178, (360, 218)
GIANT_STEPS = 4  # Images for each of its branches
LAZY_DELAY = 7.0  # seconds without slicing, before showing the gesture again
MELODY_DELAY = 1.6  # The notes go up when the slices follow each other
MELODY = (0, 2, 1, 3, 2, 4)


class IcyParticles(Particles):
    """The celebration has the colors of the ice too"""

    def burst(self, position, colors: Sequence, *args, **kwargs) -> None:
        super().burst(position, ICE, *args, **kwargs)


class FlakeSprite:
    """A flake looks the same when it has turned by 60 degrees"""

    def __init__(self, image: pygame.Surface, zoom: float):
        self.images = []
        for angle in range(0, 60, FLAKE_STEP):
            turned = pygame.transform.rotozoom(image, angle, zoom / sprites.SMOOTH)
            turned = turned.subsurface(turned.get_bounding_rect(8)).copy()
            turned.set_alpha(255, pygame.RLEACCEL)
            self.images.append(turned)

    def draw(self, screen: pygame.Surface, x: float, y: float, angle: float) -> None:
        image = self.images[round(angle / FLAKE_STEP) % len(self.images)]
        screen.blit(image, image.get_rect(center=(x, y)))


class SnowScene(WorldScene):
    MUSIC = "music_snow"
    HINT = TOUCH
    LOADING_COLOR = (16, 50, 110)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "pop", "whoosh")
    SOUNDS += tuple(f"chime_{index}" for index in range(5))

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.particles = IcyParticles()
        self.world = SnowWorld(self.duration)
        self.control = HandsControl((WIDTH, HEIGHT), self.body_control)
        self.trails = [deque() for _ in HAND_COLORS]  # (time, x, y)
        self.arms: List[list] = []  # [x, y, vx, vy, angle, spin, design]
        self.shards: List[list] = []  # [x, y, vx, vy, angle, spin, life, size, color]
        self.comets: List[list] = []  # Flying to the palace: [start, bend, age]
        self.waves: List[list] = []  # [x, y, age, size, angle of the blade]
        self.glints: List[list] = []  # [x, y, age, duration, size]
        self.growth = 0.0  # Displayed
        self.light = 0.0  # Of the aurora
        self.wind = 0.0
        self.melody, self.last_slice, self.lazy_time = 0, -9.0, 0.0
        self.pilot = [Vector(200, 700), Vector(520, 700)]
        rng = random.Random(2)
        self.motes = [
            [rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), rng.uniform(0.35, 1)]
            for _ in range(NUM_MOTES)
        ]
        self._load_items()
        self._load_lights()
        self.landscape = sprites.create_landscape(self.width, self.height)
        self.parts, self.order = sprites.create_palace(self.zoom)
        weights = [self.parts[index].height ** 0.7 for index in self.order]
        self.steps = [sum(weights[:k]) / sum(weights) for k in range(len(weights) + 1)]
        self.built = -1  # Number of complete parts in the scenery
        self._build(0)

    def _load_items(self) -> None:
        zoom = self.zoom
        self.sprites, self.arm_sprites = {}, []
        for design in range(NUM_DESIGNS):
            image = sprites.create_flake(design, RADIUS[FLAKE])
            self.sprites[FLAKE, design] = FlakeSprite(image, zoom)
            ratio = 1.05 * RADIUS[SMALL] / RADIUS[FLAKE]
            self.sprites[SMALL, design] = FlakeSprite(image, zoom * ratio)
            arm = sprites.create_arm(design, RADIUS[FLAKE])
            self.arm_sprites.append(RotatingSprite(arm, zoom / sprites.SMOOTH))
            crystal = sprites.create_crystal(design, RADIUS[CRYSTAL] * 1.1)
            self.sprites[CRYSTAL, design] = RotatingSprite(
                crystal, zoom / sprites.SMOOTH
            )
        star = sprites.create_flake(3, RADIUS[STAR], (150, 160, 255))
        self.sprites[STAR, 0] = FlakeSprite(star, zoom)
        self.bubble = sprites.finish(
            sprites.create_bubble(RADIUS[BUBBLE]), zoom / sprites.SMOOTH
        )
        self.giant = sprites.create_giant_flake(GIANT_RADIUS * zoom, GIANT_STEPS)

    def _load_lights(self) -> None:
        zoom = self.zoom
        black = (0, 0, 0)

        def glow(size, color, strength):
            return sprites.create_light(round(size * zoom), mix(black, color, strength))

        self.hand_glows = [glow(190, color, 0.75) for color in HAND_COLORS]
        self.item_glow = glow(250, (40, 120, 190), 0.5)
        self.star_glows = [
            glow(size, (110, 130, 255), 0.85) for size in range(330, 400, 10)
        ]
        self.comet_glow = glow(64, (130, 230, 255), 0.9)
        self.palace_glow = glow(900, (40, 130, 190), 0.6)
        self.twinkles = [
            create_twinkle(max(4, round(size * zoom)), (200, 248, 255))
            for size in range(6, 48, 6)
        ]
        step = max(2, round(AURORA_STEP * zoom))
        self.aurora_step = step
        self.aurora = [  # Columns, height on the screen, phase
            (sprites.create_aurora_columns(step, round(size * zoom), *colors), y, phase)
            for size, colors, y, phase in (
                (290, ((70, 245, 205), (60, 90, 255)), 410, 0.0),
                (230, ((60, 200, 250), (150, 90, 240)), 265, 2.4),
            )
        ]

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        mouse = None
        if self.keyboard and pygame.mouse.get_pressed()[0]:
            mouse = Vector(pygame.mouse.get_pos()) / self.zoom
        self.control.update(dt, mouse)
        self.world.num_players = len(self.control.players)
        if playing and not self.control.hands_visible:
            self.show_hint(SHOW_HANDS, 0.3)
        pace = self.world.pace
        for event in self.world.update(dt, self.control.segments, playing):
            self._handle(event)
        if playing:
            self.lazy_time += dt
            if self.lazy_time > LAZY_DELAY and self.world.finale == 0:
                self.lazy_time = 0.0
                self.show_hint()
        self._move_trails()
        self._move_effects(dt, dt * pace)
        self._grow(dt)
        if self.world.finished:
            self.win(3)

    def _handle(self, event: Event) -> None:
        zoom, item = self.zoom, event.item
        if event.name == SLICE:
            self.lazy_time = 0.0
            self._shatter(item, event.angle)
            self.comets.append([Vector(item.x, item.y), random.uniform(-160, 160), 0.0])
            if self.time - self.last_slice > MELODY_DELAY:
                self.melody = 0
            play_sound(f"chime_{MELODY[self.melody % len(MELODY)]}")
            play_sound("pop" if item.kind == BUBBLE else "sparkle")
            self.melody += 1
            self.last_slice = self.time
        elif event.name == LAND:
            self.comets.append([Vector(item.x, item.y), 0.0, 0.3])
            self._scatter(item.x, item.y, 9, 120, 6)
            self.waves.append([item.x, item.y, 0.0, 0.7, None])
        elif event.name == STORM:
            play_sound("magic")
            play_sound("whoosh")
            for size in (1.6, 2.6, 3.8):
                self.waves.append([item.x, item.y, 0.0, size, None])
            self._scatter(item.x, item.y, 60, 620, 15)
        elif event.name == FINALE:
            play_sound("magic")
            for rest in self.world.items:  # The last ones join the sky
                self._scatter(rest.x, rest.y, 10, 200, 8)
                self.comets.append([Vector(rest.x, rest.y), 60.0, 0.0])
            self.world.items.clear()
        if event.name == SLICE and item.kind == STAR:
            position = item.x * zoom, item.y * zoom
            self.particles.burst(position, ICE, 40, 700 * zoom, 8 * zoom, 1.2)

    def _shatter(self, item, angle: float) -> None:
        """The flake bursts into pieces"""
        size = item.radius / RADIUS[FLAKE]
        self.waves.append([item.x, item.y, 0.0, size, angle])
        count = {SMALL: 7, BUBBLE: 18}.get(item.kind, 15)
        self._scatter(item.x, item.y, count, 330 * size**0.5, 11 * size**0.5)
        blade = Vector(150, 0).rotate(-angle)
        if item.kind in (FLAKE, STAR):
            for k in range(6):
                turn = item.angle % 60 + 60 * k
                away = Vector(0, -1).rotate(-turn)
                velocity = away * random.uniform(150, 260) + blade
                self.arms.append(
                    [
                        *(Vector(item.x, item.y) + away * 24),
                        velocity.x,
                        velocity.y - 90,
                        turn,
                        random.uniform(-210, 210),
                        item.design,
                    ]
                )

    def _scatter(self, x, y, count: int, speed: float, size: float) -> None:
        """Small diamonds of ice"""
        for _ in range(count):
            velocity = Vector(speed * random.uniform(0.25, 1), 0).rotate(
                random.uniform(0, 360)
            )
            life = random.uniform(0.5, 1.25)
            self.shards.append(
                [x, y, velocity.x, velocity.y - 0.3 * speed]
                + [random.uniform(0, 360), random.uniform(-400, 400), life]
                + [size * random.uniform(0.6, 1.5), random.choice(ICE)]
            )
        for _ in range(count // 3):
            around = Vector(random.uniform(10, 90), 0).rotate(random.uniform(0, 360))
            self._add_glint(x + around.x, y + around.y, random.uniform(0.4, 1))

    def _add_glint(self, x: float, y: float, size: float) -> None:
        duration = random.uniform(0.35, 0.8)
        self.glints.append([x, y, -random.uniform(0, 0.3), duration, size])

    def _move_trails(self) -> None:
        hands = [None] * 4 + [self.control.mouse]
        for player in self.control.players:
            hands[2 * player.index : 2 * player.index + 2] = player.hands
        self.hands = [
            hand.position if hand is not None and hand.visible else None
            for hand in hands
        ]
        for trail, hand, position in zip(self.trails, hands, self.hands):
            if position is not None:
                if hand.previous is None:
                    trail.clear()
                elif position.distance_to(hand.previous) > 9 and random.random() < 0.5:
                    around = Vector(random.uniform(0, 26), 0).rotate(
                        random.uniform(0, 360)
                    )
                    self._add_glint(*(position + around), random.uniform(0.2, 0.6))
                trail.append((self.time, position.x, position.y))
            while trail and trail[0][0] < self.time - TRAIL_DURATION:
                trail.popleft()

    def _move_effects(self, dt: float, slow_dt: float) -> None:
        for arm in self.arms:
            arm[0] += arm[2] * slow_dt
            arm[1] += arm[3] * slow_dt
            arm[3] += 420 * slow_dt
            arm[4] += arm[5] * slow_dt
        for arm in self.arms:
            if arm[1] > LAKE_Y + 40:
                self._scatter(arm[0], arm[1], 3, 90, 5)
        self.arms = [arm for arm in self.arms if arm[1] <= LAKE_Y + 40]
        for shard in self.shards:
            shard[0] += shard[2] * slow_dt
            shard[1] += shard[3] * slow_dt
            shard[3] += 300 * slow_dt
            shard[4] += shard[5] * slow_dt
            shard[6] -= slow_dt
        self.shards = [shard for shard in self.shards if shard[6] > 0][-260:]
        for wave in self.waves:
            wave[2] += dt
        self.waves = [wave for wave in self.waves if wave[2] < 0.5]
        for glint in self.glints:
            glint[2] += dt
        self.glints = [glint for glint in self.glints if glint[2] < glint[3]]
        for comet in self.comets:
            comet[2] += 1.25 * dt
        self.comets = [comet for comet in self.comets if comet[2] < 1]
        storm = self.world.storm > 0 and self.world.slow == 0
        wind = self.world.wind * 480.0 if storm else 14.0
        self.wind += (wind - self.wind) * min(1.0, 2.5 * dt)
        for mote in self.motes:
            fall = 46 + (190 if storm else 0)
            mote[0] = (mote[0] + self.wind * mote[2] * slow_dt) % WIDTH
            mote[1] = (mote[1] + fall * mote[2] * slow_dt) % HEIGHT

    def _grow(self, dt: float) -> None:
        """The palace follows the slices, when their light has arrived"""
        self.growth += (self.world.growth - self.growth) * min(1.0, 1.8 * dt)
        light = 0.45 + 0.55 * self.growth + 0.5 * (self.world.finale > 0)
        self.light += (light - self.light) * min(1.0, dt / AURORA_RATE)
        count = sum(self.growth > step for step in self.steps[1:])
        if self.world.finale > 0 and self.growth > 0.985:
            count = len(self.parts)
        if count > self.built:
            part = self.parts[self.order[count - 1]]
            for _ in range(16):
                x = part.x + random.uniform(-0.5, 0.5) * part.image.get_width()
                y = part.base - random.uniform(0, 1) * part.height
                self._add_glint(x / self.zoom, y / self.zoom, random.uniform(0.5, 1))
            self._build(count)
        # Snow pushed by the part which comes out of the ice
        part, ratio = self._growing_part()
        if part and abs(self.world.growth - self.growth) > 0.002:
            if random.random() < 30 * dt:
                x = part.x + random.uniform(-0.4, 0.4) * part.image.get_width()
                self._scatter(x / self.zoom, part.base / self.zoom, 1, 110, 7)
        if random.random() < (1 + 7 * self.growth) * dt:
            part = self.parts[random.choice(self.order[: max(1, self.built)])]
            if self.built:
                x = part.x + random.uniform(-0.3, 0.3) * part.image.get_width()
                y = part.base - random.uniform(0.2, 1) * part.height
                self._add_glint(x / self.zoom, y / self.zoom, random.uniform(0.3, 0.8))

    def _growing_part(self):
        """Part which is coming out of the ice, and its visible ratio"""
        if self.built >= len(self.parts):
            return None, 0.0
        start, end = self.steps[self.built], self.steps[self.built + 1]
        ratio = (self.growth - start) / (end - start)
        return self.parts[self.order[self.built]], min(max(ratio, 0.0), 1.0)

    def _build(self, count: int) -> None:
        """Draw the complete parts in the scenery"""
        self.built = count
        self.scenery = self.landscape.copy()
        if count:
            glow = self.palace_glow.copy()
            light = round(255 * count / len(self.parts))
            glow.fill((light, light, light), special_flags=pygame.BLEND_RGB_MULT)
            center = self.width / 2, 760 * self.zoom
            rect = glow.get_rect(center=center)
            self.scenery.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
        done = set(self.order[:count])
        growing = self.order[count] if count < len(self.parts) else -1
        self.front = [
            part
            for index, part in enumerate(self.parts)
            if index in done and index > growing >= 0
        ]
        for index, part in enumerate(self.parts):
            if index in done:
                self._draw_part(self.scenery, part, 1.0)

    def _draw_part(self, screen: pygame.Surface, part, ratio: float) -> None:
        width, height = part.image.get_size()
        visible = round(height * ratio)
        if visible < 2:
            return
        left = round(part.x - width / 2)
        screen.blit(
            part.image, (left, round(part.base) - visible), (0, 0, width, visible)
        )
        # Upside down in the lake, below the snow of the shore
        mirror = round(part.reflection.get_height() * ratio)
        start = part.reflection.get_height() - mirror
        top = round(sprites.SHORE * self.zoom + 17 * self.zoom)
        screen.blit(part.reflection, (left, top), (0, start, width, mirror))

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen, zoom = self.screen, self.zoom
        screen.blit(self.scenery, (0, 0))
        self._draw_aurora()
        part, ratio = self._growing_part()
        if part:
            self._draw_part(screen, part, ratio)
            for front in self.front:
                if abs(front.x - part.x) < 180 * zoom:
                    self._draw_part(screen, front, 1.0)
        if self.world.finale > 0.12:
            self._draw_giant((self.world.finale - 0.12) / 0.62)
        self._draw_motes()
        for start, bend, age in self.comets:
            self._draw_comet(start, bend, age)
        for item in self.world.items:
            self._draw_item(item)
        for x, y, _, _, angle, _, design in self.arms:
            self.arm_sprites[design].draw(screen, x * zoom, y * zoom, angle)
        for shard in self.shards:
            self._draw_shard(shard)
        for wave in self.waves:
            self._draw_wave(*wave)
        for x, y, age, duration, size in self.glints:
            if age > 0:
                light = math.sin(math.pi * age / duration) * size
                image = self.twinkles[min(6, int(7 * light))]
                screen.blit(image, image.get_rect(center=(x * zoom, y * zoom)))
        self._draw_hands()

    def _draw_aurora(self) -> None:
        """Curtains waving slowly in the sky"""
        zoom, step, time = self.zoom, self.aurora_step, self.time
        x = np.arange(0, self.width, step)
        u = x / self.width
        rays = []
        for columns, level, phase in self.aurora:
            y = level + 46 * np.sin(4.2 * u + phase + 0.23 * time)
            y = y + 20 * np.sin(9.5 * u - 2 * phase - 0.35 * time)
            light = 0.66 + 0.2 * np.sin(31 * u + 3 * np.sin(5 * u + 0.3 * time) + phase)
            light += 0.12 * np.sin(67 * u - 0.8 * time)
            light *= 0.62 + 0.38 * np.sin(3.3 * u - 0.4 * time + 2 * phase)
            index = np.clip(light * self.light * len(columns), 0, len(columns) - 1)
            top = y * zoom - columns[0].get_height()
            rays += [
                (columns[k], (a, b))
                for k, a, b in zip(index.astype(int), x.tolist(), top.tolist())
                if k > 0
            ]
        self.screen.fblits(rays, pygame.BLEND_RGB_ADD)

    def _draw_motes(self) -> None:
        """Fine snow"""
        zoom = self.zoom
        blown = abs(self.wind) > 120
        for x, y, size in self.motes:
            color = mix((60, 110, 170), (235, 250, 255), size)
            start = x * zoom, y * zoom
            if blown:
                end = start[0] - 0.05 * self.wind * size * zoom, start[1] - 11 * zoom
                pygame.draw.line(
                    self.screen, color, start, end, max(1, round(3 * zoom))
                )
            else:
                pygame.draw.circle(self.screen, color, start, 3.4 * size * zoom)

    def _draw_comet(self, start: Vector, bend: float, age: float) -> None:
        """Light going from the flake to the palace"""
        part, ratio = self._growing_part()
        goal = Vector(360, 700)
        if self.world.finale > 0:
            goal = Vector(GIANT_CENTER)
        elif part:
            goal = Vector(part.x, part.base - ratio * part.height) / self.zoom
        for index in range(5):
            step = age - 0.035 * index
            if step <= 0:
                continue
            step = step * step * (3 - 2 * step)
            point = start + (goal - start) * step
            point.x += bend * math.sin(math.pi * step)
            center = point * self.zoom
            if index == 0:
                rect = self.comet_glow.get_rect(center=center)
                self.screen.blit(self.comet_glow, rect, None, pygame.BLEND_RGB_ADD)
            color = mix((255, 255, 255), (80, 200, 240), index / 5)
            pygame.draw.circle(
                self.screen, color, center, (9 - 1.5 * index) * self.zoom
            )

    def _draw_item(self, item) -> None:
        zoom, screen = self.zoom, self.screen
        x, y = item.x * zoom, item.y * zoom
        if item.kind == STAR:
            index = round(3 + 3 * math.sin(4 * self.time))
            glow = self.star_glows[index]
            rect = glow.get_rect(center=(x, y))
            screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
            if random.random() < 0.3:
                around = Vector(random.uniform(40, 130), 0).rotate(
                    random.uniform(0, 360)
                )
                self._add_glint(item.x + around.x, item.y + around.y, 0.8)
        if item.kind == BUBBLE:
            screen.blit(self.bubble, self.bubble.get_rect(center=(x, y)))
        else:
            design = 0 if item.kind == STAR else item.design
            angle = item.angle
            if item.kind == CRYSTAL:  # Rocks slowly
                angle = 24 * math.sin(item.age + item.phase)
            self.sprites[item.kind, design].draw(screen, x, y, angle)

    def _draw_shard(self, shard: list) -> None:
        x, y, _, _, angle, _, life, size, color = shard
        size *= min(1.0, 1.6 * life) * self.zoom
        along = Vector(size, 0).rotate(angle)
        # Glitters while it turns
        across = along.rotate(90) * (0.25 + 0.3 * abs(math.sin(3 * life + angle / 90)))
        center = Vector(x, y) * self.zoom
        points = [center + along, center + across, center - along, center - across]
        light = abs(math.sin(math.radians(2 * angle)))
        pygame.draw.polygon(self.screen, mix(color, (255, 255, 255), light), points)

    def _draw_wave(self, x, y, age, size, angle) -> None:
        """Hexagon of light around the slice, and the cut of the blade"""
        zoom = self.zoom
        center = Vector(x, y) * zoom
        ratio = age / 0.5
        radius = (50 + 130 * (1 - (1 - ratio) ** 2)) * size * zoom
        width = round(9 * (1 - ratio) * zoom)
        if width > 0:
            points = [center + Vector(0, radius).rotate(60 * k) for k in range(6)]
            color = mix((255, 255, 255), (60, 150, 220), ratio)
            pygame.draw.polygon(self.screen, color, points, width)
        strength = 1 - age / 0.16
        if angle is not None and strength > 0:
            along = Vector(170 * size * zoom, 0).rotate(-angle)
            across = along.rotate(90) * 0.06 * strength
            points = [center - along, center + across, center + along, center - across]
            pygame.draw.polygon(self.screen, (255, 255, 255), points)

    def _draw_giant(self, ratio: float) -> None:
        """A huge flake appears in the sky, branch by branch"""
        index = min(int(ratio * len(self.giant)), len(self.giant) - 1)
        image = self.giant[index]
        center = Vector(GIANT_CENTER)
        self.screen.blit(image, image.get_rect(center=center * self.zoom))
        if ratio < 1:
            arm = ratio * 6
            tip = Vector(0, -GIANT_RADIUS * (arm % 1)).rotate(60 * int(arm)) + center
            rect = self.comet_glow.get_rect(center=tip * self.zoom)
            self.screen.blit(self.comet_glow, rect, None, pygame.BLEND_RGB_ADD)
            self._add_glint(*tip, random.uniform(0.5, 1))
        elif random.random() < 0.3:
            around = Vector(random.uniform(20, GIANT_RADIUS), 0)
            self._add_glint(*(center + around.rotate(random.uniform(0, 360))), 0.9)

    def _draw_hands(self) -> None:
        zoom, screen = self.zoom, self.screen
        for color, trail in zip(HAND_COLORS, self.trails):
            points = [Vector(x, y) * zoom for _, x, y in trail]
            for width, tint in ((20, mix(color, (20, 60, 150), 0.35)), (13, color)):
                self._draw_ribbon(points, width * zoom, tint)
            self._draw_ribbon(points, 6 * zoom, (255, 255, 255))
        for hand, color, glow in zip(self.hands, HAND_COLORS, self.hand_glows):
            if hand is not None:
                center = hand * zoom
                rect = glow.get_rect(center=center)
                screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
                pygame.draw.circle(screen, color, center, 22 * zoom)
                pygame.draw.circle(screen, (255, 255, 255), center, 15 * zoom)

    @staticmethod
    def _sides(points: List[Vector], width: float):
        """Both sides of a ribbon: thin at the beginning, thick at the hand"""
        for index, (start, end) in enumerate(zip(points, points[1:])):
            move = end - start
            if move.length() > 0.5:
                across = Vector(-move.y, move.x).normalize()
                across *= width * (index + 1) / len(points)
                yield end + across, end - across

    def _draw_ribbon(self, points: List[Vector], width: float, color) -> None:
        sides = list(self._sides(points, width))
        if len(sides) >= 2:
            left, right = zip(*sides)
            outline = [points[0], *left, *reversed(right)]
            pygame.draw.polygon(self.screen, color, outline)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Each hand crosses the closest flake on its side"""
        for side in (0, 1):
            hand = self.pilot[side]
            angle = 1.7 * self.time + 3 * side
            goal = Vector(180 + 360 * side, 640)
            goal += Vector(110 * math.cos(angle), 240 * math.sin(angle))
            things = [
                item
                for item in self.world.items
                if (item.x > WIDTH / 2) == bool(side) and 240 < item.y < 950
            ]
            if things:
                thing = max(things, key=lambda item: item.y)
                goal = Vector(thing.x, thing.y + 20)
            move = goal - hand
            if move.length() > 26:
                move.scale_to_length(26)
            self.pilot[side] = hand + move
        body.hands = tuple(reach_screen(*hand) for hand in self.pilot)

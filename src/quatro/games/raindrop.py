"""A raindrop rolls down a flowering eucalyptus, up to the nose of somebody who sleeps"""

import math
import random
from typing import List

import numpy as np
import pygame

from quatro.control.camera.fake import FakeBody
from quatro.games import raindrop_world as world
from quatro.games.raindrop_world import FLOWERS, LEAF, ROUND, WEB, Descent, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import raindrop_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import compress
from quatro.graphics.pictograms import LEAN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
DROP_Y = 430  # On a screen of 1280 lines
BACKDROP = 2700
STEM = 1100  # Height of the picture of the branch
POLLEN = [(255, 236, 130), (255, 214, 90), (255, 250, 200)]
WATER = [(214, 246, 255), (255, 255, 255), (170, 226, 236)]
SQUASHES = (1.0, 0.92, 0.84, 0.76, 0.68)
MELODY = (0, 2, 1, 3, 2, 4, 3, 1)
BOUQUET = 240  # Middle of the leaves of a flower, from the top of the picture
DECOR = 460  # Distance between two bunches of leaves far away


class RaindropScene(WorldScene):
    MUSIC = "music_raindrop"
    HINT = LEAN
    HINT_Y = 0.885
    SOUNDS = (
        "boing",
        "bubble",
        "combo",
        "magic",
        "pop",
        "sparkle",
        "splash",
        "whoosh",
        "shimmer_win",
        *(f"chime_{index}" for index in range(5)),
    )
    LOADING_COLOR = (190, 226, 196)

    def load(self) -> None:
        self.descent = Descent(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.camera = self.descent.y - DROP_Y
        self.angle = 0.0  # Of the drop, in degrees
        self.notes = 0
        self.lazy_time = 0.0
        self.joy = 0.0  # seconds of smile left
        self.trail: List[list] = []  # Level, place on the leaf, size, age
        self.pollen: List[list] = []  # x, y, vx, vy, age, size
        self.pearls: List[list] = []  # Fallen from the web: x, y, vx, vy, size
        self.motes = [
            [random.random() * 720, random.random() * 1280, random.random() * 6]
            for _ in range(16)
        ]
        self.lens = sprites.Lens()
        self._load_tree()
        self._load_flowers()
        self._load_small_things()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_tree(self) -> None:
        zoom = self.zoom
        self.backdrop = scaled(sprites.create_backdrop(BACKDROP), zoom).convert()
        self.textures = [sprites.paint_leaf(seed) for seed in (1, 2, 3)]
        self.round_texture = sprites.paint_leaf(4, True)
        self.painters = {}
        self.leaves = {}  # Pictures of the leaves which do not move
        self.far = [
            self._scale(sprites.create_far_leaves(seed, 5, tint, 0.42))
            for seed, tint in ((1, (150, 210, 180)), (5, (190, 220, 160)))
        ]
        front = sprites.create_far_leaves(9, 9, (16, 66, 74), 0.72)
        self.front = [self._scale(front, 1.25)]
        self.front.append(compress(pygame.transform.flip(self.front[0], True, False)))
        self.stem = self._scale(sprites.create_stem(STEM, 2))

    def _load_flowers(self) -> None:
        zoom = self.zoom
        self.flowers = []
        for kind in range(3):
            image = sprites.create_flower(kind, 3 + kind)
            images = sprites.flatten(image, SQUASHES)
            self.flowers.append([self._scale(image) for image in images])
        self.small_flowers = [scaled(images[0], 0.62) for images in self.flowers]
        self.buds = [self._scale(sprites.create_buds(seed), 1.1) for seed in (1, 2)]
        self.leaf_pairs = [self._create_bouquet(index) for index in range(2)]
        self.zoom = zoom

    def _create_bouquet(self, index: int) -> pygame.Surface:
        """Leaves around the foot of a flower"""
        image = pygame.Surface((660, 500), pygame.SRCALPHA)
        image.fill((120, 170, 140, 0))
        for turn, long in ((-152, 250), (-28, 250), (150, 225), (28, 235), (90, 210)):
            painter = sprites.LeafPainter(self.textures[(index + long) % 3], long)
            curve = (
                (0.16 if turn > 0 else -0.2)
                * long
                * np.linspace(0, 1, painter.width) ** 2
            )
            leaf, _ = painter.create(curve if abs(turn) < 90 else -curve)
            leaf = pygame.transform.rotozoom(leaf, -turn, 1.0)
            middle = Vector(0.5 * long, 0).rotate(turn) + (330, BOUQUET)
            image.blit(leaf, leaf.get_rect(center=middle))
        return self._scale(image)

    def _load_small_things(self) -> None:
        zoom = self.zoom
        self.glow = [
            scaled(sprites.create_light((255, 240, 160), size), zoom)
            for size in (10, 14, 20, 28, 40)
        ]
        self.halo = scaled(sprites.create_light((255, 250, 214), 260, 1.6), zoom)
        self.caustics = [
            scaled(sprites.create_caustic(90 + 20 * index), zoom) for index in range(5)
        ]
        self.insects = [self._scale(sprites.create_insect(kind)) for kind in range(3)]
        self.rainbow = scaled(sprites.create_rainbow(), zoom)
        calm, smile = 0, 1
        self.sleepers = [
            self._scale(sprites.create_sleeper(eyes, mouth))
            for eyes, mouth in (((0, 0), calm), ((0, 1.0), calm), ((0, 1.0), smile))
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, descent = self.motion, self.descent
        steering = 0.95 * motion.lean + 0.85 * motion.side
        if abs(steering) < 0.14:
            steering = 0.0
        for event, detail in descent.update(dt, steering, playing):
            self._handle(event, detail)
        self._move_camera(dt)
        self._move_drop(dt)
        self._move_small_things(dt)
        self.joy = max(0.0, self.joy - dt)
        self.score = descent.swallowed
        if playing:
            self._help(dt, steering)
        if descent.awake is not None and descent.awake > world.AWAKE_TIME:
            self.win()

    def _help(self, dt: float, steering: float) -> None:
        """The child may wait: the drop goes down anyway"""
        if abs(steering) > 0.25 or self.descent.fall_time is not None:
            self.lazy_time = 0.0
        else:
            self.lazy_time += dt
        if self.lazy_time > 11:
            self.lazy_time = 0.0
            self.show_hint(LEAN)

    def _chime(self) -> None:
        self.notes += 1
        play_sound(f"chime_{MELODY[self.notes % len(MELODY)]}")

    def _handle(self, event: str, detail) -> None:
        zoom, descent = self.zoom, self.descent
        x, y = self._place(descent.x, descent.y)
        bottom = y + descent.radius * zoom
        burst = self.particles.burst
        if event == world.LANDED:
            play_sound("bubble")
            burst((x, bottom), WATER, 12, 260 * zoom, 6 * zoom, 0.5)
        elif event in (world.SWALLOWED, world.GOLDEN):
            self._chime()
            self.joy = 0.9
            burst((x, y), WATER, 5, 260 * zoom, 5 * zoom, 0.4)
            if event == world.GOLDEN:
                play_sound("sparkle")
                for _ in range(14):
                    self.sparkles.add(x, y, 330)
        elif event == world.BOUNCED:
            play_sound("boing")
            self._puff(detail[0], detail[1], 30)
            self.joy = 0.7
        elif event == world.WEBBED:
            play_sound("boing")
            play_sound("sparkle")
            for _ in range(15):
                px, py = random.uniform(40, 680), descent.level.y + random.uniform(
                    10, 70
                )
                speed = random.uniform(-60, 60), random.uniform(-330, -60)
                self.pearls.append([px, py, *speed, random.randint(7, 14)])
        elif event == world.BOARDED:
            play_sound("combo")
            self.joy = 1.6
        elif event == world.LEFT:
            play_sound("whoosh" if descent.falling else "pop")
            if descent.falling:
                play_sound("magic")
        elif event == world.PLOP:
            play_sound("splash")
            burst((x, y), WATER, 60, 620 * zoom, 13 * zoom, 1.0)
            for _ in range(20):
                self.sparkles.add(x, y, 520)
        elif event == world.WOKE:
            play_sound("sparkle")

    def _puff(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            angle = random.uniform(math.pi, 2 * math.pi)
            speed = random.uniform(40, 300)
            velocity = speed * math.cos(angle), 0.8 * speed * math.sin(angle)
            self.pollen.append([x, y, *velocity, 0.0, random.random()])
        self.pollen = self.pollen[-70:]

    def _move_camera(self, dt: float) -> None:
        descent = self.descent
        target = descent.y - DROP_Y + 0.1 * max(descent.vy, 0)
        if descent.level and not descent.falling and descent.awake is None:
            # Calm while the drop bounces
            level = descent.level
            if level.kind in (FLOWERS, WEB) and level.bounces:
                target = level.y - DROP_Y - 170
        if descent.fall_time is not None:
            high = ease(descent.fall_time, 0, 1.5)
            target = descent.y - DROP_Y - 60 * high
            last = descent.nose[1] - 760
            target = min(target, last)
        delay = 0.28 if not descent.falling else 0.12
        self.camera = world.approach(self.camera, target, dt, delay)

    def _move_drop(self, dt: float) -> None:
        descent = self.descent
        target = 0.0
        level = descent.level
        if descent.on_leaf and level:
            side = 1 if level.kind == ROUND else -level.side
            target = math.degrees(math.atan(level.slope(descent.s))) * side
        elif not descent.on_leaf and descent.vy > 0:
            target = -0.05 * descent.vx
        self.angle = world.approach(self.angle, target, dt, 0.09)
        for item in self.trail:
            item[3] += dt
        self.trail = [item for item in self.trail if item[3] < 3.2]
        if descent.on_leaf and level:
            last = self.trail[-1] if self.trail else None
            new = last is None or last[0] is not level
            if new or abs(last[1] - descent.s) * level.length > 15:
                size = random.choice((3, 5, 6, 8, 10))
                self.trail.append([level, descent.s, size, 0.0])

    def _move_small_things(self, dt: float) -> None:
        for item in self.pollen:
            item[2] *= math.exp(-2.2 * dt)
            item[3] = item[3] * math.exp(-2.2 * dt) + 26 * dt
            item[0] += (item[2] + 16 * math.sin(3 * self.time + 9 * item[5])) * dt
            item[1] += item[3] * dt
            item[4] += dt
        self.pollen = [item for item in self.pollen if item[4] < 2.6]
        for pearl in self.pearls:
            pearl[3] += 900 * dt
            pearl[0] += pearl[2] * dt
            pearl[1] += pearl[3] * dt
        limit = self.camera + 1400
        self.pearls = [pearl for pearl in self.pearls if pearl[1] < limit]
        for mote in self.motes:
            mote[0] = (mote[0] + (9 + 8 * math.sin(self.time + mote[2])) * dt) % 760
            mote[1] += 14 * math.cos(0.7 * self.time + mote[2]) * dt
        self.sparkles.update(dt)

    # Drawing

    def _place(self, x: float, y: float) -> tuple:
        return x * self.zoom, (y - self.camera) * self.zoom

    def _blit(self, image, x: float, y: float, anchor: float = 0.5) -> None:
        """Position in the tree. anchor: 0 = top, 1 = bottom"""
        x, y = self._place(x, y)
        width, height = image.get_size()
        y -= anchor * height
        if -height < y < self.height:
            self.screen.blit(image, (x - width / 2, y))

    def draw_world(self) -> None:
        self._draw_far()
        descent = self.descent
        self._draw_stem()
        first = max(0, descent.current - 2)
        levels = descent.levels[first : descent.current + 4]
        for level in reversed(levels):
            top = level.y - self.camera
            bottom = top + 470
            if level.kind in (LEAF, ROUND):
                bottom = top + level.depth(1.0) + 75
            if bottom > 0 and top < 1600:
                self._draw_level(level)
        if descent.fall_time is not None:
            self._draw_end()
        self._draw_trail()
        for x, y, _, _, size in self.pearls:
            self._blit(
                sprites.create_bead(round(1.6 * size * self.zoom) + 1, False), x, y
            )
        self._draw_drop()
        self._draw_pollen()
        self._draw_front()
        self.sparkles.draw(self.screen)

    def _draw_far(self) -> None:
        zoom = self.zoom
        # The whole picture goes by during the game
        end = 8600 * self.duration / 60
        room = self.backdrop.get_height() - self.height
        shift = ease_out(max(self.camera, 0) / end) * room
        self.screen.blit(self.backdrop, (0, -int(shift)))
        for x, y, phase in self.motes:
            size = int(1.5 + 1.4 * math.sin(1.3 * self.time + 2 * phase))
            place = (y - 0.35 * self.camera) % 1300 - 10
            image = self.glow[max(0, size) + 1]
            self.screen.blit(image, (x * zoom, place * zoom))
        shift = 0.5 * self.camera
        for index in range(
            int((shift - 560) // DECOR), int((shift + 1280) // DECOR) + 1
        ):
            side = -1 if index % 2 else 1
            x = 360 + side * (290 + 40 * math.sin(5 * index))
            x += 6 * math.sin(0.8 * self.time + index)
            y = (index * DECOR - shift) * zoom
            image = self.far[index % 3 % 2]
            self.screen.blit(image, (x * zoom - image.get_width() / 2, y))

    def _draw_stem(self) -> None:
        descent = self.descent
        bottom = self.height
        if descent.fall_time is not None:  # No branch around the rainbow
            bottom = (descent.fall_start[1] + 260 - self.camera) * self.zoom
        if bottom <= 0:
            return
        clip = self.screen.get_clip()
        self.screen.set_clip((0, 0, self.width, min(bottom, self.height)))
        high = self.stem.get_height()
        y = -(self.camera * self.zoom % high)
        while y < self.height:
            self.screen.blit(self.stem, (0, y))
            y += high
        self.screen.set_clip(clip)

    def _draw_level(self, level) -> None:
        if level.kind in (LEAF, ROUND):
            self._draw_leaf(level)
        elif level.kind == FLOWERS:
            self._draw_flowers(level)
        else:
            self._draw_web(level)

    def _draw_leaf(self, level) -> None:
        zoom = self.zoom
        round_one = level.kind == ROUND
        if round_one:  # Its stalk, behind
            x, y = self._place(level.x, level.y)
            points = []
            for step in range(13):
                ratio = step / 12
                dx = 440 * ratio**2.2 * level.side
                dy = 230 * ratio - 60 * ratio**2
                points.append((x + dx * zoom, y + dy * zoom))
            for width, color in ((15, sprites.BARK), (6, sprites.BARK_LIGHT)):
                pygame.draw.lines(
                    self.screen, color, False, points, max(1, round(width * zoom))
                )
        key = id(level)
        still = abs(level.bend) < 0.004 and abs(level.bend_speed) < 0.03
        x, y = self._place(min(level.place_x(0), level.place_x(1)), level.y)
        if still and key not in self.leaves:
            if len(self.leaves) > 6:
                self.leaves.pop(next(iter(self.leaves)))
            self.leaves[key] = [
                (image.convert_alpha(), place)
                for image, place in self._paint_leaf(level, round_one)
            ]
        elif not still:
            self.leaves.pop(key, None)
        parts = self.leaves[key] if still else self._paint_leaf(level, round_one)
        for image, (dx, dy) in parts:
            self.screen.blit(image, (x + dx, y + dy))
        if level.index % 3 == 1 and not round_one:
            bud = self.buds[level.index % 2]
            sway = 5 * math.sin(1.3 * self.time + level.index)
            self._blit(bud, 360 - 255 * -level.side + sway, level.y + 96)
        for bead in level.beads:
            x = level.place_x(bead.x)
            y = level.y + level.depth(bead.x) - 0.55 * bead.size
            self._draw_bead(x, y, bead)
        if level.insect:
            kind, s = level.insect
            image = self.insects[kind]
            hop = 7 * abs(math.sin(4 * self.time))
            self._blit(image, level.place_x(s), level.y + level.depth(s) + 4 - hop, 1)

    def _paint_leaf(self, level, round_one: bool) -> list:
        name = round_one, level.index % 3, round(level.length)
        if name not in self.painters:
            if len(self.painters) > 12:
                self.painters.clear()
            texture = self.round_texture if round_one else self.textures[name[1]]
            self.painters[name] = sprites.LeafPainter(
                texture, level.length, round_one, self.zoom
            )
        painter = self.painters[name]
        depths = level.depth(np.linspace(0, 1, painter.width)) * self.zoom
        return painter.draw(depths, not round_one and level.side > 0)

    def _draw_bead(self, x: float, y: float, bead) -> None:
        pulse = 1.0
        if bead.golden:
            pulse = 1 + 0.07 * math.sin(5 * self.time)
            self._blit(self.glow[4], x, y)
        size = round(2 * bead.size * pulse * self.zoom)
        self._blit(sprites.create_bead(max(size, 2), bead.golden), x, y)

    def _draw_flowers(self, level) -> None:
        for index, (x, y, kind) in enumerate(level.flowers):
            sway = 4 * math.sin(1.1 * self.time + 2 * index + level.index)
            self._blit(self.leaf_pairs[index], x, y + 189 - BOUQUET, 0)
            squash = ease(level.squash[index])
            step = round(squash * (len(SQUASHES) - 1))
            image = self.flowers[kind][step]
            top = y - sprites.FLOWER_MIDDLE + 40
            self._blit(image, x + sway, top, 0)
        for bead in level.beads:
            wave = 5 * math.sin(2 * self.time + bead.x)
            self._draw_bead(bead.x, bead.y + wave, bead)

    def _draw_web(self, level) -> None:
        """Threads and pearls: everything moves when the drop falls on it"""
        center = Vector(360, level.y + 6)
        hit = level.x
        shake = 130 * level.bend

        def node(turn: float, far: float) -> Vector:
            x = center.x + far * 1.18 * math.cos(turn)
            y = center.y + far * 0.33 * math.sin(turn)
            sag = 46 * (1 - min(abs(x - center.x) / 400, 1.0) ** 2)
            push = shake * math.exp(-(((x - hit) / 170) ** 2))
            return Vector(self._place(x, y + sag + push))

        turns = [math.tau * index / 14 + 0.1 for index in range(14)]
        silk, bright = (226, 240, 236), (255, 255, 250)
        for turn in turns:
            reach = 405 if abs(math.cos(turn)) > 0.35 else 300
            points = [node(turn, reach * k / 4) for k in range(5)]
            pygame.draw.aalines(self.screen, silk, False, points)
        pearl = max(2, round(9 * self.zoom))
        small = sprites.create_bead(pearl, False)
        large = sprites.create_bead(round(1.5 * pearl), False)
        for ring in range(1, 8):
            nodes = [node(turn, 44 * ring) for turn in turns]
            pygame.draw.aalines(self.screen, bright, True, nodes)
            if level.bounces:
                continue
            for index, place in enumerate(nodes):
                image = large if (index + ring) % 3 == 0 else small
                self.screen.blit(image, image.get_rect(center=place))
        for bead in level.beads:
            push = shake * math.exp(-(((bead.x - hit) / 170) ** 2))
            self._draw_bead(bead.x, bead.y + push, bead)

    def _draw_trail(self) -> None:
        """Small drops stay on the leaf"""
        descent = self.descent
        for level, s, size, age in self.trail:
            if level is descent.level and abs(s - descent.s) * level.length < 30:
                continue
            size = round(1.5 * size * min(1.0, 2 * (3.2 - age)) * self.zoom)
            if size >= 2:
                y = level.y + level.depth(s) - 2
                self._blit(sprites.create_bead(size, False), level.place_x(s), y)

    def _draw_drop(self) -> None:
        descent, zoom = self.descent, self.zoom
        if descent.awake is not None:
            return
        x, y = self._place(descent.x, descent.y)
        radius = descent.radius * zoom
        if descent.on_leaf:
            index = min(4, max(0, round((1.9 * descent.radius - 90) / 20)))
            image = self.caustics[index]
            self.screen.blit(
                image, image.get_rect(center=(x + 0.3 * radius, y + 0.9 * radius))
            )
        else:
            self.screen.blit(self.halo, self.halo.get_rect(center=(x, y)))
        squeeze = descent.squeeze
        if descent.on_leaf:
            squeeze += 0.1
        else:
            squeeze -= 0.00022 * min(abs(descent.vy), 700)
        squeeze += 0.02 * math.sin(7 * self.time)
        squeeze = min(max(squeeze, -0.34), 0.42)
        image = self.lens.create(self.screen, x, y, radius, squeeze, self.angle)
        self.screen.blit(image, image.get_rect(center=(x, y)))
        mood = sprites.OPEN
        if self.joy > 0 or descent.falling:
            mood = sprites.HAPPY
        elif not descent.on_leaf and descent.vy > 300:
            mood = sprites.AMAZED
        face = sprites.create_face(max(4, round(radius / 3) * 3), mood)
        look = min(max(0.0011 * descent.vx, -0.25), 0.25) * radius
        high = 0.1 * radius * (1 - squeeze)
        self.screen.blit(face, face.get_rect(center=(x + look, y + high)))
        self._draw_riders(x, y, radius * (1 - 0.6 * squeeze))

    def _draw_riders(self, x: float, y: float, high: float) -> None:
        """On the top of the drop"""
        riders = self.descent.riders
        for index, kind in enumerate(riders):
            turn = 30 * (index - (len(riders) - 1) / 2)
            offset = Vector(0, -high).rotate(turn)
            hop = 5 * abs(math.sin(5 * self.time + index)) * self.zoom
            image = self.insects[kind]
            rect = image.get_rect(
                midbottom=(x + offset.x, y + offset.y + 6 * self.zoom - hop)
            )
            self.screen.blit(image, rect)

    def _draw_pollen(self) -> None:
        for x, y, _, _, age, size in self.pollen:
            index = int((1 + 3.4 * size) * min(1.0, 1.4 * (2.6 - age)))
            self._blit(self.glow[min(max(index, 0), 4)], x, y)

    def _draw_front(self) -> None:
        """Dark leaves, very close to us, on the sides"""
        shift = 1.45 * self.camera
        step = 1500
        for index in range(int((shift - 700) // step), int((shift + 1280) // step) + 1):
            side = index % 2
            image = self.front[side]
            x = (-120 if side else 840) + 8 * math.sin(0.9 * self.time + index)
            y = (index * step - shift) * self.zoom
            self.screen.blit(image, (x * self.zoom - image.get_width() / 2, y))

    def _draw_end(self) -> None:
        """The rainbow, then the nose of the koala"""
        descent = self.descent
        nose = descent.nose[1]
        top = descent.fall_start[1] + 900
        shift = 0.35 * (self.camera - top + 300)  # Far away: it stays longer
        place = self._place(0, top + shift)
        if -560 * self.zoom < place[1] < self.height:
            self.screen.blit(self.rainbow, place)
        breath = 4 * math.sin(1.7 * self.time)
        mood = 0
        if descent.awake is not None:
            time = descent.awake
            breath += 26 * math.sin(math.pi * min(time / 0.3, 1.0))
            mood = 0 if time < 0.5 or 1.1 < time < 1.25 else (2 if time > 1.3 else 1)
        image = self.sleepers[mood]
        x, y = self._place(360, nose + breath)
        y -= sprites.SLEEPER_NOSE * self.zoom
        if y < self.height:
            self.screen.blit(image, (x - image.get_width() / 2, y))
            if descent.awake is not None:
                self._draw_landed(x, y)

    def _draw_landed(self, x: float, y: float) -> None:
        """A bit of water on the nose, and the passengers between the ears"""
        zoom = self.zoom
        nose = y + sprites.SLEEPER_NOSE * zoom
        for dx, dy, size in ((-26, 10, 26), (22, 30, 18), (4, -34, 21), (36, -12, 13)):
            bead = sprites.create_bead(max(2, round(size * zoom)), False)
            self.screen.blit(
                bead, bead.get_rect(center=(x + dx * zoom, nose + dy * zoom))
            )
        riders = self.descent.riders
        for index, kind in enumerate(riders):
            image = self.insects[kind]
            place = x + 92 * (index - (len(riders) - 1) / 2) * zoom
            hop = 12 * abs(math.sin(5 * self.time + index)) * zoom
            rect = image.get_rect(midbottom=(place, y + 102 * zoom - hop))
            self.screen.blit(image, rect)

    def autopilot(self, body: FakeBody) -> None:
        """Toward the golden dew drops, then down"""
        descent = self.descent
        level = descent.level
        body.lean = body.side = 0.0
        if level is None or descent.fall_time is not None:
            return
        golden = [bead for bead in level.beads if bead.golden]
        if descent.on_leaf and golden and descent.leaf_time < 2.2:
            ahead = level.place_x(golden[0].x) - descent.x
            body.lean = 15 if ahead > 0 else -15
        elif level.kind == FLOWERS and level.bounces == 2:
            body.lean = 15 if descent.x < 360 else -15


def ease_out(ratio: float) -> float:
    return min(max(ratio, 0.0), 1.0)

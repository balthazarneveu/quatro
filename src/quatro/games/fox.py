"""A fox goes up a mountain river in autumn, under the rain, up to its source and a secret"""

import math
import random
from typing import List

import pygame

from quatro.control.camera.fake import UP, WIDE, FakeBody
from quatro.games import fox_world as world
from quatro.games.fox_world import River, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import fox_sprites as sprites
from quatro.graphics.animation.fox_sprites import PHASES
from quatro.graphics.pictograms import ARMS_UP, CROUCH, FLAP, MOVE_SIDE, PLANE
from quatro.graphics.sparkles import Sparkles
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import remember

FOX_Y, FINAL_Y = 850.0, 985.0  # Feet of the fox on the screen
FOX_ZOOM = 0.72
BANK = 196  # Width of the grass on each side
RIVER = 720 - 2 * BANK + 150  # The edges are irregular
FLOW = 130.0  # Pixels per second
CLIFF_HEIGHT = 860
CAVE_TOP = 300  # From the top of the cliff
CURTAIN = 480  # Width of the largest waterfall
CHIMES = tuple(f"chime_{index}" for index in range(5))
DROPS, LEAVES, RIPPLES = 84, 15, 15
SPRAY = [(255, 255, 255), (210, 244, 248), (150, 214, 228)]
GOLD = [(255, 222, 96), (255, 246, 190), (255, 170, 60)]
HEARTS = [(255, 130, 160), (255, 190, 200), (255, 236, 170)]
CUBS = ((-96, -16, 0.46), (92, -14, 0.44), (-28, 4, 0.5), (44, 8, 0.42))


class FoxScene(WorldScene):
    MUSIC = "music_fox"
    HINT = MOVE_SIDE
    HINT_Y = 0.9
    SOUNDS = (
        "shimmer_win",
        "pop",
        "splash",
        "whoosh",
        "magic",
        "sparkle",
        "combo",
        "land",
        "rainfall",
        "boing",
        *CHIMES,
    )
    LOADING_COLOR = (244, 170, 100)

    def load(self) -> None:
        self.river = River(self.duration)
        remember(self, self._load_fox, self.zoom)
        remember(self, self._load_river, self.zoom, self.width)
        remember(self, self._load_forest, self.zoom)
        remember(self, self._load_secret, self.zoom)
        self.sparkles = Sparkles(self.zoom)
        self.camera = self.river.d
        self.base = FOX_Y
        self.phase = self.notes = 0.0
        self.arms_were_up = False
        self.still = 0.0
        self.shaking = 0.0
        self.welcome = 0.0
        rng = random.Random(4)
        self.drops = [
            (rng.random(), rng.random(), rng.uniform(0.7, 1.3)) for _ in range(DROPS)
        ]
        self.leaves = [
            [rng.uniform(0, 720), rng.uniform(0, 1280), rng.uniform(0, 6), index]
            for index in range(LEAVES)
        ]
        self.ripples = [(rng.random(), rng.random(), rng.random()) for _ in range(40)]
        self._plant(rng)

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        size = [max(1, round(side * size * self.zoom)) for side in image.get_size()]
        image = pygame.transform.smoothscale(image, size)
        image.set_alpha(255, pygame.RLEACCEL)
        return image

    def _opaque(self, image) -> pygame.Surface:
        if self.zoom == 1:
            return image.convert()
        size = [max(1, round(side * self.zoom)) for side in image.get_size()]
        return pygame.transform.smoothscale(image, size).convert()

    def _load_fox(self) -> None:
        names = "runs", "leaps", "sits", "hides", "shakes"
        self.fox = {}
        for name, images in zip(names, sprites.sheet_of_frames()):
            for wet in (False, True):
                frames = [sprites.darken(i) if wet else i for i in images]
                frames = [self._scale(image, FOX_ZOOM) for image in frames]
                self.fox[name, 1, wet] = frames
                flipped = [pygame.transform.flip(i, True, False) for i in frames]
                for image in flipped:
                    image.set_alpha(255, pygame.RLEACCEL)
                self.fox[name, -1, wet] = flipped
        self.friends = []
        for kind in range(4):
            images = [
                self._scale(sprites.create_friend(kind, hop), 0.84)
                for hop in (False, True)
            ]
            flipped = [pygame.transform.flip(i, True, False) for i in images]
            self.friends.append({1: images, -1: flipped})
        self.shadow = pygame.Surface((130, 34), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (20, 40, 60, 90), self.shadow.get_rect())
        self.shadow = self._scale(self.shadow)

    def _load_river(self) -> None:
        self.water = self._opaque(sprites.create_water(RIVER))
        self.curtain = self._opaque(sprites.create_curtain(RIVER, 320))
        self.banks = [
            self._scale(sprites.create_bank(BANK + 30, side, seed))
            for side, seed in ((-1, 1), (1, 2))
        ]
        self.stones = [self._scale(sprites.create_stone(i), 0.84) for i in range(3)]
        self.island = self._scale(sprites.create_stone(2), 1.75)
        self.foams = [
            self._scale(sprites.create_foam(RIVER, 76, seed)) for seed in range(3)
        ]
        self.mist = self._opaque(sprites.create_mist(RIVER + 60, 230))
        self.rocks = {}
        for _, height in self.river.falls:
            for side in (-1, 1):
                image = sprites.create_rocks(round(height), side)
                self.rocks[height, side] = self._scale(image)
        self.rings = [self._scale(sprites.create_ripple(i / 7)) for i in range(7)]

    def _load_forest(self) -> None:
        kinds = ((0, 0), (0, 1), (1, 2), (2, 3), (0, 5), (1, 7))
        self.trees = [self._scale(sprites.create_tree(*kind)) for kind in kinds]
        small = [sprites.create_fern(seed) for seed in range(3)]
        small.append(sprites.create_mushrooms())
        self.plants = [self._scale(image) for image in small]
        self.shelter = self._scale(sprites.create_shelter())
        self.golds = [self._scale(sprites.create_gold_leaf(i)) for i in range(8)]
        self.flying = [
            [
                self._scale(sprites.create_leaf(color, angle))
                for angle in range(0, 72, 12)
            ]
            for color in sprites.LEAF_COLORS
        ]
        self.rainbow = self._opaque(sprites.create_rainbow(760, 400))
        self.beam = self._opaque(sprites.create_beam(280, 760))

    def _load_secret(self) -> None:
        cliff = sprites.create_cliff(720, CLIFF_HEIGHT)
        cave = sprites.create_cave()
        cliff.blit(cave, cave.get_rect(midtop=(360, CAVE_TOP)))
        self.cliff = self._opaque(cliff)
        self.great_fall = self._opaque(sprites.create_curtain(CURTAIN, 640, 8))
        self.glow = self._opaque(sprites.create_glow(620, (255, 206, 150), 0.5))
        self.family = []
        for size in (0.84, *(cub[2] for cub in CUBS)):
            images = [
                sprites.create_sitting_fox(wag, eyes)
                for wag, eyes in ((-0.3, "open"), (0.5, "open"), (1, "closed"))
            ]
            images = [self._scale(image, size * FOX_ZOOM) for image in images]
            self.family.append(images)

    def _plant(self, rng: random.Random) -> None:
        """Trees and small plants on the banks: d, x, image"""
        self.scenery: List[tuple] = []
        d = -500.0
        walls = [(d - 150, d + height + 20) for d, height in self.river.falls]
        while d < self.river.length + 50:
            for side in (-1, 1):
                place = d + rng.uniform(0, 110) + (70 if side > 0 else 0)
                if any(start < place < end for start, end in walls):
                    continue
                image = rng.choice(self.trees)
                x = 360 + side * rng.uniform(345, 400)
                if not self._hides(place, side):
                    self.scenery.append((place, x, image))
                for _ in range(2):
                    x = 360 + side * rng.uniform(236, 300)
                    plant = rng.choice(self.plants)
                    self.scenery.append((place + rng.uniform(-90, 60), x, plant))
            d += 190
        self.scenery.sort(key=lambda item: -item[0])

    def _hides(self, d: float, side: int) -> bool:
        """A tree here would hide a small animal which waits"""
        return any(
            row.friend is not None
            and side * row.friend_place > 0
            and -20 < row.d - d < 380
            for row in self.river.rows
        )

    # Game

    def play(self, dt: float, playing: bool) -> None:
        river, motion = self.river, self.motion
        up = motion.arms_up and not self.arms_were_up
        self.arms_were_up = motion.arms_up
        moving = max(motion.energy, 0.35 * min(motion.movement, 3.0))
        opened = max(motion.spread, float(motion.arms_wide))
        for event, detail in river.update(
            dt, motion.side, motion.jumped or up, motion.crouch, moving, opened, playing
        ):
            self._handle(event, detail)
        self._move_camera(dt)
        self.phase += dt * 1.9
        self.shaking = max(0.0, self.shaking - dt)
        if river.met:
            self.welcome += dt
        self.sparkles.update(dt)
        self._blow_leaves(dt)
        self.score = river.golds + 2 * len(river.friends)
        if playing:
            self._help(dt)
            if river.finished:
                self.win()

    def _move_camera(self, dt: float) -> None:
        river = self.river
        ahead = 0.25 * max(0.0, river.height - 60)
        speed = min(1.0, dt / 0.22)
        self.camera += (river.d + ahead - self.camera) * speed
        final = river.state in (world.OPENING, world.REUNION)
        target = FINAL_Y if final else FOX_Y
        self.base += (target - self.base) * min(1.0, dt / 0.6)

    def _help(self, dt: float) -> None:
        river = self.river
        state, time = river.state, river.state_time
        if state == world.SIT and river.target is not None:
            row = river.rows[river.target[0]]
            if row.climb:
                self.show_hint(ARMS_UP, 0.5)
        elif state == world.SHELTER and river.snuggle < 0.5 and time > 0.8:
            self.show_hint(CROUCH, 0.2)
        elif state == world.SHAKE and river.effort < 0.3:
            self.show_hint(FLAP, 0.2)
        elif state == world.OPENING and time > 0.8 and self.motion.spread < 0.35:
            self.show_hint(PLANE, 0.2)
        elif self.hint not in (MOVE_SIDE,):
            self.hint_time = min(self.hint_time, 0.3)

    def _handle(self, event: str, detail) -> None:
        zoom, river = self.zoom, self.river
        x, y = self._place(river.x, river.d)
        burst = self.particles.burst
        if event == world.LANDED:
            play_sound("splash" if detail else "pop")
            burst((x, y), SPRAY, 7, 190 * zoom, 6 * zoom, 0.4)
        elif event == world.GOLD:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[int(self.notes)])
            for _ in range(7):
                self.sparkles.add(x, y - 60 * zoom, 260)
            burst((x, y - 60 * zoom), GOLD, 9, 300 * zoom, 7 * zoom, 0.6)
        elif event == world.FRIEND:
            play_sound("combo")
            burst((x, y - 70 * zoom), HEARTS, 16, 320 * zoom, 8 * zoom, 0.8)
        elif event == world.JUMPED:
            play_sound("whoosh")
            play_sound("boing")
            burst((x, y), SPRAY, 30, 520 * zoom, 9 * zoom, 0.7)
        elif event == world.TOP:
            play_sound("land")
            play_sound("sparkle")
            burst((x, y), SPRAY + GOLD, 26, 420 * zoom, 8 * zoom, 0.7)
        elif event == world.RAIN:
            play_sound("rainfall")
        elif event == world.SNUGGLE:
            play_sound("sparkle")
            burst((x, y - 90 * zoom), HEARTS, 20, 260 * zoom, 9 * zoom, 1.0)
        elif event == world.SUN:
            play_sound("magic")
        elif event == world.SHAKING:
            self.shaking = 0.25
            angle = random.uniform(0, 2 * math.pi)
            place = (
                x + 70 * zoom * math.cos(angle),
                y + (-80 + 60 * math.sin(angle)) * zoom,
            )
            burst(place, SPRAY, 4, 620 * zoom, 8 * zoom, 0.7)
            if random.random() < 0.06:
                play_sound("splash")
        elif event == world.SHOOK:
            play_sound("combo")
            burst((x, y - 80 * zoom), SPRAY, 50, 760 * zoom, 10 * zoom, 0.9)
        elif event == world.ARRIVED:
            play_sound("splash")
        elif event == world.OPENED:
            play_sound("magic")
            play_sound("combo")
            for _ in range(50):
                place = random.uniform(0.25, 0.75) * self.width
                self.sparkles.add(place, random.uniform(0.35, 0.75) * self.height, 300)

    def _blow_leaves(self, dt: float) -> None:
        wind = 34 + 90 * self.river.rain
        for leaf in self.leaves:
            leaf[0] += (wind + 40 * math.sin(1.7 * self.time + leaf[2])) * dt
            leaf[1] += (78 + 120 * self.river.rain + 20 * math.sin(leaf[2])) * dt
            if leaf[0] > 750 or leaf[1] > 1300:
                leaf[0], leaf[1] = random.uniform(-250, 700), -30.0

    # Drawing

    def _place(self, x: float, d: float):
        """x from the middle of the river, d along it, to the screen"""
        return (360 + x) * self.zoom, (self.base + self.camera - d) * self.zoom

    def _blit(self, image, x: float, y: float) -> None:
        """x: middle, y: bottom, in pixels of the screen"""
        width, height = image.get_size()
        if y > 0 and y - height < self.height:
            self.screen.blit(image, (x - width / 2, y - height))

    def _tile(self, image, x: float, top: float, bottom: float, shift: float) -> None:
        """Repeat an image between two rows. Everything in pixels of the screen"""
        top, bottom = max(round(top), 0), min(round(bottom), self.height)
        if top >= bottom:
            return
        high = image.get_height()
        y = top
        row = int(top - shift) % high
        while y < bottom:
            part = min(high - row, bottom - y)
            self.screen.blit(image, (x, y), (0, row, image.get_width(), part))
            y += part
            row = 0

    def draw_world(self) -> None:
        river, zoom = self.river, self.zoom
        scroll = (self.base + self.camera) * zoom
        final = self._place(0, river.length)[1]  # Foot of the cliff
        flow = scroll + FLOW * self.time * zoom
        left = (360 - RIVER / 2) * zoom
        cliff_foot = final - 90 * zoom
        self._tile(self.water, left, cliff_foot, self.height, flow)
        self._draw_ripples(scroll)
        self._draw_falls()
        for image, x in zip(self.banks, (0, self.width - self.banks[1].get_width())):
            self._tile(image, x, cliff_foot, self.height, scroll)
        if cliff_foot > 0:
            self._draw_cliff(cliff_foot)
        self._draw_things()
        self._draw_weather()
        self.sparkles.draw(self.screen)

    def _draw_ripples(self, scroll: float) -> None:
        """Drops on the water"""
        count = int(len(self.ripples) * self.river.rain)
        for a, b, c in self.ripples[:count]:
            age = (1.6 * self.time + c) % 1.0
            turn = int(1.6 * self.time + c)
            x = (360 + 400 * (((a + 0.37 * turn) % 1.0) - 0.5)) * self.zoom
            y = ((b + 0.61 * turn) % 1.0) * self.height
            image = self.rings[int(7 * age)]
            self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_falls(self) -> None:
        zoom = self.zoom
        left = (360 - RIVER / 2) * zoom
        for index, (d, height) in enumerate(self.river.falls):
            foot = self._place(0, d)[1]
            top = foot - height * zoom
            if top > self.height or foot < -80 * zoom:
                continue
            shift = 620 * self.time * zoom
            self._tile(self.curtain, left, top, foot, shift)
            lip = pygame.Rect(left, top - 5 * zoom, RIVER * zoom, 12 * zoom)
            pygame.draw.rect(self.screen, (226, 248, 248), lip)
            foam = self.foams[int(7 * self.time + index) % 3]
            self._blit(foam, self.width / 2, foot + 34 * zoom)
            for side in (-1, 1):
                image = self.rocks[height, side]
                x = 0 if side < 0 else self.width - image.get_width()
                self.screen.blit(image, (x, top - 30 * zoom))
            place = self.mist.get_rect(center=(self.width / 2, foot - 20 * zoom))
            self.screen.blit(self.mist, place, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_cliff(self, foot: float) -> None:
        """The source, and what is hidden behind the water"""
        zoom, river = self.zoom, self.river
        top = foot - CLIFF_HEIGHT * zoom
        if top > 0:
            self.screen.fill((96, 110, 190), (0, 0, self.width, top + 1))
        self.screen.blit(self.cliff, (0, top))
        middle = self.width / 2
        opening = ease(river.opening)
        if opening > 0.02:
            self._draw_family(foot, opening)
        # The two halves of the water go away from each other
        half = 0.5 * CURTAIN * zoom
        lip = top + 232 * zoom
        high = self.great_fall.get_height()
        shift = 560 * self.time * zoom
        for side in (-1, 1):
            width = half * (1 - 0.84 * opening)
            start = middle - half if side < 0 else middle + half - width
            source = 0 if side < 0 else half
            self._tile_part(source, width, start, lip, foot, shift, high)
            edge = start + width if side < 0 else start
            if opening > 0.02:
                line = pygame.Rect(0, 0, 9 * zoom, foot - lip)
                line.midtop = edge, lip
                pygame.draw.rect(self.screen, (236, 252, 252), line)
        if opening > 0.02:  # The water still falls above the hole
            above = lip + 70 * zoom
            inside = 2 * half * 0.84 * opening
            self._tile_part(
                half - inside / 2, inside, middle - inside / 2, lip, above, shift, high
            )
            arch = pygame.Rect(0, 0, inside, 20 * zoom)
            arch.center = middle, above
            pygame.draw.ellipse(self.screen, (236, 252, 252), arch)
        edge = pygame.Rect(0, 0, 2 * half + 20 * zoom, 14 * zoom)
        edge.center = middle, lip
        pygame.draw.rect(self.screen, (236, 250, 250), edge, border_radius=7)
        foam = self.foams[int(7 * self.time) % 3]
        self._blit(foam, middle, foot + 42 * zoom)
        place = self.mist.get_rect(center=(middle, foot - 10 * zoom))
        if opening < 0.3:
            self.screen.blit(self.mist, place, special_flags=pygame.BLEND_RGB_ADD)

    def _tile_part(self, source, width, x, top, bottom, shift, high) -> None:
        """Columns of the large waterfall"""
        top, bottom = max(round(top), 0), min(round(bottom), self.height)
        y, row = top, int(top - shift) % high
        while y < bottom:
            part = min(high - row, bottom - y)
            self.screen.blit(self.great_fall, (x, y), (source, row, width + 1, part))
            y += part
            row = 0

    def _draw_family(self, foot: float, opening: float) -> None:
        zoom, middle = self.zoom, self.width / 2
        place = self.glow.get_rect(center=(middle, foot - 200 * zoom))
        pulse = 0.5 + 0.5 * math.sin(2 * self.time)
        if pulse > 0.15 or opening >= 1:
            self.screen.blit(self.glow, place, special_flags=pygame.BLEND_RGB_ADD)
        happy = self.welcome > 0
        hop = 26 * abs(math.sin(6 * self.time)) if happy else 0
        wag = int(8 * self.time) % 2
        mother = self.family[0][2 if happy and self.time % 2 < 1 else wag]
        y = foot - 84 * zoom
        self._blit_fox(mother, middle - 10 * zoom, y, FOX_ZOOM * 0.84)
        for index, (x, dy, size) in enumerate(CUBS):
            jump = hop if index % 2 else 30 * abs(math.cos(6 * self.time)) * happy
            image = self.family[index + 1][(wag + index) % 2]
            place = middle + x * 1.15 * zoom, y + (36 + dy - jump) * zoom
            self._blit_fox(image, *place, FOX_ZOOM * size)

    def _blit_fox(self, image, x: float, y: float, size: float) -> None:
        """y: of the feet"""
        below = (sprites.FOX_SIZE[1] - sprites.FOX_FEET) * size * self.zoom
        self._blit(image, x, y + below)

    def _draw_things(self) -> None:
        """The furthest ones first"""
        river = self.river
        low = self.camera - (1280 - self.base) - 460
        high = self.camera + self.base + 60
        things = []
        for d, x, image in self.scenery:
            if low < d < high and d < river.length - 20:
                things.append((d, self._draw_plant, (x, d, image)))
        for index in range(len(river.rows)):
            row = river.rows[index]
            if low < row.d < high:
                for number, x in enumerate(row.places):
                    arguments = index, number, x, row
                    things.append((row.d + 21, self._draw_stone, arguments))
                if row.kind == world.LEAF:
                    things.append((row.d - 60, self._draw_shelter, (row,)))
                if row.friend is not None:
                    arguments = row.friend, row.friend_place, row.d, 0, False, 1
                    things.append((row.d, self._draw_friend, arguments))
        for friend in river.friends:
            side = friend.side
            if river.state in (world.SHELTER, world.SHAKE):
                side = 1 if friend.x < river.x else -1
            arguments = friend.kind, friend.x, friend.d, friend.height
            arguments += friend.moving, side
            things.append((friend.d - 1, self._draw_friend, arguments))
        things.append((river.d - 6, self._draw_fox, ()))
        for _, draw, arguments in sorted(things, key=lambda item: -item[0]):
            draw(*arguments)

    def _draw_plant(self, x: float, d: float, image) -> None:
        self._blit(image, x * self.zoom, self._place(0, d)[1])

    def _draw_stone(self, index: int, number: int, x: float, row) -> None:
        zoom, river = self.zoom, self.river
        px, py = self._place(x, row.d)
        if row.kind in (world.LEAF, world.FALL):
            image = self.island
        else:
            image = self.stones[(3 * index + number) % 3]
        high = image.get_height()
        # The fox stands on the top of the stone
        self.screen.blit(image, (px - image.get_width() / 2, py - 0.38 * high))
        if row.gold == number:
            frame = int(9 * self.time + 3 * number + index) % len(self.golds)
            y = py - (36 - 7 * math.sin(3 * self.time + index)) * zoom
            self._blit(self.golds[frame], px, y)
        if river.target == (index, number) and not row.climb:
            if random.random() < 0.25:  # The fox looks at this one
                place = px + random.uniform(-70, 70) * zoom, py
                self.sparkles.add(*place, 90)

    def _draw_shelter(self, row) -> None:
        x, y = self._place(-30, row.d)
        sway = 3 * math.sin(2 * self.time) * (1 + 2 * self.river.rain)
        self._blit(self.shelter, x, y + (52 + sway) * self.zoom)
        for dx, image in ((-262, self.plants[1]), (-222, self.plants[0])):
            self._blit(image, x + dx * self.zoom, y + 80 * self.zoom)

    def _draw_friend(self, kind, x, d, height, moving: bool, side: int) -> None:
        px, py = self._place(x, d)
        if not moving:
            height = 5 * abs(math.sin(2.4 * self.time + kind))
        image = self.friends[kind][side][int(moving)]
        y = py + (18 * 0.84 - height) * self.zoom
        self._blit(image, px, y)

    def _draw_fox(self) -> None:
        river = self.river
        state, wet = river.state, river.wet > 0.4
        x, y = self._place(river.x, river.d)
        side = river.side
        angle = 0
        if state in (world.HOP, world.LEAP):
            ratio = river.state_time / river.duration_move
            name, frame = "leaps", min(int(4 * ratio), 3)
            if state == world.LEAP:
                angle = 24 * math.cos(math.pi * ratio)
        elif state in (world.RUN, world.CLIMB):
            name, frame = "runs", int(self.phase * PHASES) % PHASES
            angle = 34 if state == world.CLIMB else 7
        elif state == world.SHELTER and river.snuggle > 0.3:
            name, frame = "hides", int(river.snuggled and self.time % 2 > 0.5)
        elif self.shaking > 0:
            name, frame = "shakes", int(16 * self.time) % 4
        else:
            name, frame = "sits", int(6 * self.time) % 6
        image = self.fox[name, side, wet][frame]
        if state == world.REUNION:
            # Goes to its family
            ratio = ease(river.state_time, 0.3, 1.5)
            y -= 76 * ratio * self.zoom
            x += 118 * ratio * self.zoom
            image = self.fox["sits" if ratio in (0, 1) else "runs", 1, False]
            image = image[int(8 * self.time) % len(image)]
            if ratio == 1:
                image = self.fox["sits", -1, False][int(8 * self.time) % 6]
        if river.height > 4 or state in (world.RUN,):
            self.screen.blit(self.shadow, self.shadow.get_rect(center=(x, y)))
        if state == world.RUN and random.random() < 0.5:
            zoom = self.zoom
            place = x - 50 * side * zoom, y
            self.particles.burst(place, SPRAY, 2, 260 * zoom, 7 * zoom, 0.45)
        y -= river.height * self.zoom
        if angle:
            self._blit_turned(image, x, y, angle * side)
        else:
            self._blit_fox(image, x, y, FOX_ZOOM)

    def _blit_turned(self, image, x: float, y: float, angle: float) -> None:
        angle = 4 * round(angle / 4)
        image = pygame.transform.rotate(image, angle)
        place = image.get_rect(center=(x, y - 62 * self.zoom))
        self.screen.blit(image, place)

    def _draw_weather(self) -> None:
        river, zoom, screen = self.river, self.zoom, self.screen
        for x, y, turn, index in self.leaves:
            images = self.flying[index % len(self.flying)]
            image = images[int(5 * self.time + turn) % len(images)]
            screen.blit(image, (x * zoom, y * zoom))
        if river.rain > 0.02:
            dark = 1 - 0.26 * river.rain
            color = [int(255 * dark * tint) for tint in (0.9, 0.96, 1.0)]
            screen.fill(color, special_flags=pygame.BLEND_RGB_MULT)
            self._draw_rain()
        if river.rainbow > 0.03:
            y = (250 - 60 * ease(river.rainbow)) * zoom
            if river.met:
                y = 30 * zoom
            place = self.rainbow.get_rect(midtop=(self.width / 2, y))
            screen.blit(self.rainbow, place, special_flags=pygame.BLEND_RGB_ADD)
        sun = 1 - river.rain
        if sun > 0.5 and river.state not in (world.OPENING, world.REUNION):
            for index in range(2):
                x = (-60 + 330 * index + 40 * math.sin(0.3 * self.time + index)) * zoom
                y = -140 * (1 - sun) * zoom
                screen.blit(self.beam, (x, y), special_flags=pygame.BLEND_RGB_ADD)

    def _draw_rain(self) -> None:
        river, screen = self.river, self.screen
        count = int(len(self.drops) * river.rain)
        roof = None
        if river.here.kind == world.LEAF:  # Nothing falls under the leaf
            x, y = self._place(0, river.here.d)
            zoom = self.zoom
            roof = pygame.Rect(x - 215 * zoom, y - 210 * zoom, 430 * zoom, 240 * zoom)
        for a, b, speed in self.drops[:count]:
            y = ((b + 1.5 * speed * self.time) % 1.0) * 1.1 * self.height
            x = ((a + 0.1 * self.time * speed) % 1.0) * self.width
            if roof is not None and roof.collidepoint(x, y):
                continue
            length = 46 * speed * self.zoom
            end = x + 0.12 * length, y + length
            width = 3 if speed > 1 else 2
            pygame.draw.line(screen, (206, 232, 244), (x, y), end, width)

    def autopilot(self, body: FakeBody) -> None:
        """Takes the golden leaves, jumps, hides, shakes, opens the water"""
        river = self.river
        body.stop()
        body.crouch = 0.0
        if river.state == world.SHELTER:
            body.crouch = 0.9 if river.state_time > 1.2 else 0.0
        elif river.state == world.SHAKE:
            body.flap(self.time, 0.5)
        elif river.state in (world.OPENING, world.REUNION):
            body.hands = WIDE
        elif river.row + 1 < len(river.rows):
            row = river.rows[river.row + 1]
            if row.climb:
                body.hands = UP
            elif row.gold is not None:
                body.side = row.places[row.gold] / world.REACH

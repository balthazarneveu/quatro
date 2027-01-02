"""The Sphinx wakes up under the sand: a giant stone kitten, which asks riddles without words"""

import math
import random
from functools import partial
from typing import List

import pygame

from quatro.control.camera.fake import DOWN
from quatro.control.camera.fake import UP as HANDS_UP
from quatro.control.camera.fake import WIDE as HANDS_WIDE
from quatro.control.camera.fake import FakeBody
from quatro.games import sphinx_world as world
from quatro.games.sphinx_world import Mystery, ease, find_aim, find_pose
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import sphinx_sprites as sprites
from quatro.graphics.animation.camel_sprites import (
    create_glow,
    create_night,
    create_palm,
    create_together,
)
from quatro.graphics.animation.sphinx_sprites import (
    APEX,
    BANDS,
    BASE,
    BEASTS,
    GOLD,
    HAPPY,
    INK,
    LOOK,
    SANDY,
    SLEEP,
    UPPER,
    VIOLET,
    WINK,
    WONDER,
    YAWN,
)
from quatro.graphics.animation.unicorn_sprites import compress
from quatro.graphics.pictograms import (
    ARMS_UP,
    DURATION,
    LEFT_RIGHT,
    NUM_FRAMES,
    create_pictogram,
)
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import remember

Vector = pygame.Vector2
CHIMES = tuple(f"chime_{index}" for index in range(5))
SITTING, BURIED = 520, 905  # Height of the head on the screen, for 1280 lines
BODY_Y = 300  # Below the head
SHOULDER = (116, 176)  # From the middle of the head
SAND_Y = 980
GROUND = 1222  # Of the kittens
MISSING = 250  # Height of the rows of blocks to build again
PIECE = 62  # Width of a block
NIGHT_RISE = 290  # The camera looks at the sky
ANGLE = 5  # degrees between two images of an arm
# Angles of both parts of an arm: 0 = down, 90 = outside, 180 = up
BENT_UP, BENT_DOWN, REST, CRADLE = (90, 178), (88, 4), (24, -58), (16, -76)
ARMS = {
    world.UP: ((150, 172), (150, 172)),
    world.WIDE: ((98, 100), (98, 100)),
    world.RIGHT: (BENT_DOWN, BENT_UP),
    world.LEFT: (BENT_UP, BENT_DOWN),
}
GLYPHS = 8  # On both obelisks
OBELISKS = (58, 662)
HAND_MIRROR = (360, 952)
MIRRORS = ((186, 770), (148, 570), (108, 362))  # Distance to the middle, height
TIP = (360, 128)  # Golden stone in the room
COFFIN = (588, 1010)
SKY_CAT = (360, 196)
STARS = ((-112, -52), (-98, -150), (-44, -100), (44, -100), (98, -150), (112, -52))
STARS += ((92, 28), (42, 74), (-42, 74), (-92, 28), (-44, -22), (44, -22))
OUTLINE = 10  # Number of stars around the head. The other ones are the eyes
RAY, CORE = (255, 216, 110), (255, 252, 226)
SAND = ((255, 226, 160), (244, 190, 120), (255, 240, 200))
FLASH = 0.45  # seconds


class SphinxScene(WorldScene):
    MUSIC = "music_sphinx"
    HINT = ARMS_UP
    HINT_Y = 0.9
    SOUNDS = (
        "boing",
        "bubble",
        "combo",
        "land",
        "lion_growl",
        "magic",
        "pop",
        "portal",
        "snow",
        "sparkle",
        "whoosh",
        "shimmer_win",
        *CHIMES,
    )
    LOADING_COLOR = (255, 214, 150)

    def load(self) -> None:
        self.mystery = Mystery(self.duration)
        self.sparkles = Sparkles(self.zoom)
        size = self.width, self.height
        remember(self, self._load_desert, *size)
        remember(self, self._load_sphinx, self.zoom)
        remember(self, self._load_room, *size)
        remember(self, self._load_kittens, self.zoom)
        self.desert = self.sky.copy()
        self.row_height = MISSING / self.mystery.count
        self._paint_desert()
        self.room = self.dark_room.copy()
        self.turned: dict = {}  # Images of the arms
        self.arms = [list(REST), list(REST)]
        self.hands = [Vector(0, 1), Vector(0, 1)]  # Of the kitten
        self.flash = 0.0
        self.grains: List[list] = []  # x, y, speed, width, color
        self.blocks: List[tuple] = []  # Image, start, end, delay
        self.face_time = 0.0  # Remaining part of a special face
        self.special = LOOK
        self.cheer = 0.0  # seconds: the kittens jump
        self.kitten_x = 360.0
        self.tablet_age = 0.0
        self.lit_zones: List[list] = []  # Rectangle, age
        self.shake = 0.0
        self.show_gesture = False

    # Images

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_desert(self) -> None:
        size = self.width, self.height
        works = [
            partial(sprites.create_sky, *size),
            sprites.create_pyramid,
            partial(sprites.create_pyramid, 420, 0.66, 0.4, 2),
            partial(sprites.create_plain, 720, 400),
            partial(create_night, *size),
            sprites.create_obelisk,
        ]
        images = create_together(works)
        self.sky, great, small, plain, self.night_sky, obelisk = images
        zoom = self.zoom
        self.pyramid = scaled(great, zoom)
        land = pygame.Surface(size, pygame.SRCALPHA)
        land.fill((250, 196, 130, 0))
        small = scaled(small, zoom)
        self.behind = land.copy()  # The great pyramid is built in front of it
        for x, y in ((26, 500), (706, 462)):
            self.behind.blit(small, small.get_rect(midtop=(x * zoom, y * zoom)))
        plain = scaled(plain, zoom)
        land.blit(plain, (0, (BASE - 30) * zoom))
        for x, high, seed in ((150, 190, 2), (196, 150, 4), (566, 170, 3)):
            palm = scaled(create_palm(high, seed, 0), 0.62 * zoom)
            land.blit(palm, palm.get_rect(midbottom=(x * zoom, 950 * zoom)))
        obelisk = scaled(obelisk, zoom)
        for x in OBELISKS:
            land.blit(obelisk, obelisk.get_rect(midbottom=(x * zoom, 1040 * zoom)))
        self.land = land
        night = self.behind.copy()
        night.blit(self.pyramid, self._pyramid_rect())
        night.blit(land, (0, 0))
        night = sprites.darken(night, (92, 98, 184))
        for index in range(GLYPHS):
            self._draw_glyph(night, index, True)
        self.night_land = compress(night)
        sand = (sprites.create_front_sand(720, 300, dark) for dark in (False, True))
        self.sand, self.night_sand = [self._scale(image) for image in sand]
        self.capstone = self._scale(sprites.create_capstone(120))
        self.star_glow = self._scale(create_glow(90, (255, 236, 170), 0.9))
        self.large_glow = self._scale(create_glow(330, (255, 220, 120), 0.8))

    def _pyramid_rect(self) -> pygame.Rect:
        top = self.width / 2, APEX[1] * self.zoom
        return self.pyramid.get_rect(midtop=top)

    def _paint_desert(self) -> None:
        """With the rows of blocks which are already there"""
        mystery, zoom = self.mystery, self.zoom
        self.desert.blit(self.sky, (0, 0))
        self.desert.blit(self.behind, (0, 0))
        hidden = round((sprites.CAP + MISSING - mystery.built * self.row_height) * zoom)
        rect = self._pyramid_rect()
        area = (0, hidden, rect.width, rect.height - hidden)
        self.desert.blit(self.pyramid, rect.move(0, hidden), area)
        self.desert.blit(self.land, (0, 0))
        lit = GLYPHS * (mystery.built + (mystery.flight is not None)) / mystery.count
        for index in range(GLYPHS):
            self._draw_glyph(self.desert, index, index < lit)

    def _glyph_place(self, index: int) -> Vector:
        return Vector(OBELISKS[index % 2] - 7, 640 + 82 * (index // 2)) * self.zoom

    def _draw_glyph(self, screen, index: int, lit: bool) -> None:
        color = (255, 244, 150) if lit else (164, 104, 82)
        place = self._glyph_place(index)
        size = round(48 * self.zoom)
        if lit:
            dark = sprites.create_glyph(index, size, (150, 70, 40))
            screen.blit(dark, dark.get_rect(center=place + Vector(2, 3) * self.zoom))
        image = sprites.create_glyph(index, size, color)
        screen.blit(image, image.get_rect(center=place))

    def _load_sphinx(self) -> None:
        works = [partial(sprites.create_face, face) for face in range(6)]
        works += [partial(sprites.create_nemes, painted) for painted in (False, True)]
        works += [partial(sprites.create_body, painted) for painted in (False, True)]
        works += [partial(sprites.create_limb, fore) for fore in (False, True)]
        images = create_together(works)
        dark = partial(sprites.darken, light=(190, 172, 224))
        faces, nemes, bodies, limbs = images[:6], images[6:8], images[8:10], images[10:]
        self.faces = [
            [self._scale(change(image)) for image in faces] for change in (_same, dark)
        ]
        count = 5  # From the bare stone to all the colors
        self.nemes = [self._scale(im) for im in sprites.blend(*nemes, count)]
        self.nemes.append(self._scale(dark(nemes[1])))
        self.bodies = [self._scale(im) for im in sprites.blend(*bodies, count)]
        self.bodies.append(self._scale(dark(bodies[1])))
        self.limbs = [
            [scaled(change(image), self.zoom) for image in limbs]
            for change in (_same, dark)
        ]
        self.noses = [self._scale(sprites.create_nose(healed)) for healed in (0, 1)]
        self.heaps = [
            (self._scale(sprites.create_sand_heap(w, h)), x, y)
            for w, h, x, y in (
                (190, 62, 0, -178),
                (110, 44, -150, 54),
                (96, 38, 158, 62),
            )
        ]
        self.tablets = [
            self._scale(sprites.create_tablet(pose), 0.92)
            for pose in range(world.NUM_POSES)
        ]
        self.door = self._scale(sprites.create_door())

    def _load_room(self) -> None:
        size = self.width, self.height
        self.dark_room, self.lit_room = sprites.create_chamber(*size)
        self.beasts = []
        for index, kind in enumerate(BEASTS):
            frames = [sprites.create_beast(kind, phase / 6) for phase in range(6)]
            frames = [self._scale(image, 1.05) for image in frames]
            flipped = [compress(pygame.transform.flip(i, True, False)) for i in frames]
            self.beasts.append((frames, flipped))
        for band in range(len(BANDS)):  # Asleep on the walls
            self._draw_beasts(self.dark_room, band, 0.0, dark=True)
        self.torches = [self._scale(sprites.create_torch(p / 8), 1.2) for p in range(8)]
        self.mirror = self._scale(sprites.create_mirror())
        self.treasures = [self._scale(sprites.create_treasure(seed)) for seed in (1, 2)]
        self.room_glow = self._scale(create_glow(260, (255, 224, 130), 0.9))
        self.coffin, self.lid = [
            self._scale(sprites.create_coffin(lid), 1.05) for lid in (False, True)
        ]
        self.tips = [
            self._scale(sprites.create_capstone(170, glowing)) for glowing in (0, 1)
        ]

    def _load_kittens(self) -> None:
        create = sprites.create_kitten
        dark = partial(sprites.darken, light=(226, 212, 244))
        self.backs = [self._scale(create(SANDY, False, wag)) for wag in (-1, 0, 1)]
        self.fronts = [
            [self._scale(create(colors, True, wag, True)) for wag in (-1, 0, 1)]
            for colors in (SANDY, VIOLET)
        ]
        self.sleepers = [
            self._scale(dark(sprites.create_sleeping_kitten(colors)), 0.92)
            for colors in (SANDY, VIOLET)
        ]
        self.mummies = [
            [self._scale(sprites.create_mummy(wrapped, blink)) for blink in (0, 1)]
            for wrapped in (1, 0.75, 0.5, 0.25)
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        mystery, motion = self.mystery, self.motion
        for event, detail in mystery.update(
            dt, find_pose(motion), find_aim(motion), motion.energy, playing
        ):
            self._handle(event, detail)
        self.score = mystery.by_child + mystery.rays_by_child
        self.flash = max(0.0, self.flash - dt)
        self.face_time = max(0.0, self.face_time - dt)
        self.cheer = max(0.0, self.cheer - dt)
        self.shake = max(0.0, self.shake - dt)
        self.tablet_age += dt
        for zone in self.lit_zones:
            zone[1] += dt
        self._move_arms(dt)
        self._move_kitten(dt)
        self._move_sand(dt)
        self.sparkles.update(dt)
        if playing:
            self._help(dt)
            if mystery.progress >= 1:
                self.win()

    def _help(self, dt: float) -> None:
        mystery = self.mystery
        self.show_gesture = False
        if not mystery.awake:
            self.hint_time = max(self.hint_time, 0.2)
        elif mystery.target is not None and mystery.rays < 2:  # See draw_hud
            since = mystery.inside_time * mystery.inside_duration - mystery.ray_start
            self.show_gesture = since > 0.3
        elif self.hint == ARMS_UP:
            self.hint_time = 0.0

    def _handle(self, event: str, detail) -> None:
        zoom = self.zoom
        head = Vector(360, self.head_y) * zoom
        burst = self.particles.burst
        if event == world.STIRS:
            play_sound("snow")
            self.shake = 0.45
            self._pour(26)
        elif event == world.WAKES:
            play_sound("portal")
            self.shake = 0.9
            burst((360 * zoom, 1000 * zoom), SAND, 60, 620 * zoom, 15 * zoom, 1.0)
        elif event == world.YAWNS:
            play_sound("lion_growl")
            self._look(YAWN, 1.35)
        elif event == world.ASKS:
            play_sound("whoosh")
            self._look(WINK, 0.8)
            self.tablet_age = 0.0
        elif event in (world.ANSWERED, world.HELPED):
            play_sound("magic" if event == world.ANSWERED else "sparkle")
            self._look(HAPPY, 2.3)
            self.cheer = 1.4
            self._throw_blocks()
            self._paint_desert()
            self._twinkle(head + Vector(0, 40 * zoom), 24, 460)
            for index in range(GLYPHS):
                if index // 2 == detail * 4 // self.mystery.count:
                    self._twinkle(self._glyph_place(index), 8, 200)
        elif event == world.BUILT:
            play_sound("land")
            play_sound(CHIMES[min(detail, 5) - 1])
            self.shake = 0.25
            self.blocks = []
            self._paint_desert()
            y = (
                APEX[1] + sprites.CAP + MISSING - (detail - 1) * self.row_height
            ) * zoom
            for x in (270, 330, 390, 450):
                burst((x * zoom, y), SAND, 7, 240 * zoom, 10 * zoom, 0.6)
        elif event == world.ENTERS:
            play_sound("portal")
            self.flash = FLASH
        elif event == world.LIT:
            play_sound(CHIMES[detail])
            play_sound("sparkle")
            self.cheer = 0.7
            self._light(detail - 1)
            self._twinkle(self._ray_points()[detail] * zoom, 16, 380)
        elif event == world.ALL_LIT:
            play_sound("shimmer_win")
            self.cheer = 30.0
            burst(Vector(TIP) * zoom, (GOLD, CORE, RAY), 60, 760 * zoom, 11 * zoom, 1.2)
        elif event == world.KNOCKS:
            play_sound("bubble")
            self.shake = 0.5
        elif event == world.JUMPS_OUT:
            play_sound("boing")
        elif event == world.FREE:
            play_sound("combo")
            self._twinkle(Vector(520, 1100) * zoom, 26, 420)
        elif event == world.NIGHTFALL:
            play_sound("magic")
            self.flash = FLASH
            self.cheer = 0.0
            self.grains = []
        elif event == world.SHINES:
            play_sound("portal")
            self._twinkle(head + Vector(0, (NIGHT_RISE * 0.3 + 28) * zoom), 12, 200)
        elif event == world.STAR:
            play_sound(CHIMES[(0, 2, 4, 1, 3)[detail % 5]])
            self._twinkle(self._star_place(detail), 6, 180)
        elif event == world.PURRS:
            play_sound("lion_growl")

    def _look(self, face: int, duration: float) -> None:
        self.special, self.face_time = face, duration

    def _twinkle(self, place, count: int, spread: float) -> None:
        for _ in range(count):
            self.sparkles.add(place[0], place[1], spread)

    def _light(self, zone: int) -> None:
        """A part of the room comes out of the dark"""
        limits = (1280, BANDS[0][0] - 20, BANDS[1][0] - 20, BANDS[2][0] - 20, 0)
        bottom, top = [round(y * self.zoom) for y in limits[zone : zone + 2]]
        self.lit_zones.append([pygame.Rect(0, top, self.width, bottom - top), 0.0])

    def _throw_blocks(self) -> None:
        """Pieces of the picture of the pyramid, which leave the sand"""
        zoom, height = self.zoom, self.row_height
        bottom = sprites.CAP + MISSING - self.mystery.built * height
        rect = self._pyramid_rect()
        half = sprites.SLOPE * bottom + 4
        count = max(2, round(2 * half / PIECE))
        self.blocks = []
        for index in range(count):
            left = rect.width / 2 + (2 * index / count - 1) * half * zoom
            area = pygame.Rect(left, 0, 2 * half * zoom / count + 1, 0)
            area.top = round((bottom - height) * zoom)
            area.height = round(bottom * zoom) - area.top
            image = self.pyramid.subsurface(area.clip(self.pyramid.get_rect()))
            end = Vector(rect.topleft) + area.topleft
            side = -1 if index < count / 2 else 1
            x = 360 + side * random.uniform(190, 330)
            start = Vector(x, 1010) * zoom
            self.blocks.append((image, start, end, 0.3 * index / count))

    def _move_arms(self, dt: float) -> None:
        mystery = self.mystery
        pose = mystery.pose
        wanted = (REST, REST)
        awake = mystery.awake_for
        if mystery.night:
            purring = mystery.night_time > world.PURR
            wanted = (CRADLE, CRADLE) if purring else (REST, REST)
        elif pose is not None:
            wanted = ARMS[pose]
            if mystery.solved and pose == world.UP:  # Dances
                swing = 12 * math.sin(9 * self.time)
                wanted = tuple((a, b + swing) for a, b in wanted)
        elif 0.8 * world.RISE < awake < 1.35 * world.RISE:  # Stretches
            wanted = ARMS[world.UP]
        for arm, target in zip(self.arms, wanted):
            for part in range(2):
                arm[part] += (target[part] - arm[part]) * min(1.0, 7 * dt)

    def _move_kitten(self, dt: float) -> None:
        """It does the same thing as the child"""
        motion = self.motion
        target = 360.0 if self.mystery.inside else 360 + 150 * motion.side
        if self.hint_time > 0 and not self.mystery.inside:
            target = 560
        self.kitten_x += (target - self.kitten_x) * min(1.0, 5 * dt)
        for side, hand in enumerate(motion.hands):
            sign = 2 * side - 1
            wanted = Vector(0.25 * sign, 1)
            if self.mystery.solved and self.mystery.asking:
                upper = ARMS[self.mystery.poses[self.mystery.riddle]][side]
                wanted = Vector(0, 1).rotate(-sign * sum(upper) / 2)
            elif hand is not None:
                wanted = hand - Vector(0.5 * sign, 0)
            if wanted.length() > 0.1:
                wanted = wanted.normalize()
                self.hands[side] += (wanted - self.hands[side]) * min(1.0, 14 * dt)

    def _pour(self, count: int) -> None:
        """Sand falling from the cloth of the Sphinx"""
        for _ in range(count):
            along = random.uniform(-1, 1)
            x = 360 + 190 * along + random.uniform(-6, 6)
            y = self.head_y - 165 + 250 * abs(along) ** 1.6
            self.grains.append(
                [
                    x,
                    y,
                    random.uniform(0, 160),
                    random.randint(3, 8),
                    random.choice(SAND),
                ]
            )

    def _move_sand(self, dt: float) -> None:
        awake = self.mystery.awake_for
        if 0 < awake < 1.15 * world.RISE:
            self._pour(6 if awake < 0.8 * world.RISE else 2)
        elif not self.mystery.awake and random.random() < 3 * dt:
            self._pour(1)
        for grain in self.grains:
            grain[1] += grain[2] * dt
            grain[2] += 900 * dt
        self.grains = [grain for grain in self.grains if grain[1] < 1030]

    @property
    def head_y(self) -> float:
        """Middle of the face"""
        mystery = self.mystery
        y = BURIED + (SITTING - BURIED) * mystery.rising
        if mystery.night:
            y += 70 * ease(mystery.night_time, world.PURR - 0.04, world.PURR + 0.1)
            return y + 5 * math.sin(2.2 * self.time)
        return y + (3 if mystery.awake else 5) * math.sin(1.8 * self.time)

    # Drawing

    def _put(self, image, x: float, y: float) -> None:
        """Centered"""
        place = x * self.zoom, y * self.zoom
        self.screen.blit(image, image.get_rect(center=place))

    def draw_world(self) -> None:
        mystery = self.mystery
        if mystery.night:
            self._draw_night()
        elif mystery.inside:
            self._draw_room()
        else:
            self._draw_day()
        self.sparkles.draw(self.screen)
        left = (world.INSIDE - mystery.progress) * self.duration
        if not mystery.night and mystery.inside:
            left = (world.NIGHT - mystery.progress) * self.duration
        flash = self.flash / FLASH
        if 0 < left < FLASH and not mystery.night:
            flash = max(flash, 1 - left / FLASH)
        if flash > 0.02:
            veil = self._veil()
            veil.set_alpha(round(255 * flash))
            self.screen.blit(veil, (0, 0))

    def draw_hud(self) -> None:
        """Gesture for the mirror, beside the kitten"""
        if self.show_gesture and self.motion.visible and not self.over:
            frame = int(self.time / DURATION * NUM_FRAMES) % NUM_FRAMES
            size = round(200 * self.zoom)
            self._put(create_pictogram(LEFT_RIGHT, frame, size), 122, 1076)

    def _veil(self) -> pygame.Surface:
        if not hasattr(self, "veil"):
            self.veil = pygame.Surface((self.width, self.height))
            self.veil.fill((255, 240, 186))
        return self.veil

    def _draw_day(self) -> None:
        screen, mystery = self.screen, self.mystery
        screen.blit(self.desert, (0, 0))
        self._draw_blocks()
        paint = round(4 * mystery.built / mystery.count)
        x = 360 + 12 * self.motion.side * mystery.rising
        if self.shake > 0:
            x += 7 * math.sin(60 * self.time) * min(1.0, 2 * self.shake)
        self._draw_sphinx(x, self.head_y, paint, False, self._find_face())
        if mystery.awake_for < world.RISE:
            self._draw_heaps(x)
        for grain_x, y, speed, width, color in self.grains:
            length = 6 + 0.035 * speed
            rect = (grain_x - width / 2, y - length, width, length)
            screen.fill(color, [value * self.zoom for value in rect])
        if mystery.riddle == mystery.count - 1:
            rising = ease(mystery.riddle_time, 0.8, 0.95)
            if rising > 0:
                self._put(self.door, 360, 1130 - 205 * rising)
        screen.blit(self.sand, (0, SAND_Y * self.zoom))
        self._draw_tablet()
        self._draw_kitten(self.kitten_x, GROUND)

    def _find_face(self) -> int:
        mystery = self.mystery
        if not mystery.awake:
            return SLEEP
        if self.face_time > 0:
            return self.special
        if mystery.awake_for < 0.45 * world.RISE:
            return SLEEP if mystery.awake_for < 0.9 else WONDER
        if self.time % 3.4 < 0.13:
            return SLEEP
        return LOOK

    def _draw_sphinx(self, x, y, paint: int, night: bool, face: int, lap=None) -> None:
        level = -1 if night else paint
        self._put(self.bodies[level], x, y + BODY_Y)
        elbows = []
        for side, (upper, _) in zip((-1, 1), self.arms):
            shoulder = Vector(x + side * SHOULDER[0], y + SHOULDER[1])
            elbows.append(shoulder + Vector(0, UPPER - 4).rotate(-side * upper))
            self._put(self._turn(0, side * upper, night), *shoulder)
        self._put(self.nemes[level], x, y)
        self._put(self.faces[night][face], x, y)
        healed = night and self.mystery.night_time > world.BEAM
        self._put(self.noses[healed], x, y + (8 if face == YAWN else 28))
        if lap is not None:
            lap()
        for side, elbow, (_, fore) in zip((-1, 1), elbows, self.arms):
            self._put(self._turn(1, side * fore, night), *elbow)

    def _turn(self, part: int, angle: float, night: bool) -> pygame.Surface:
        step = round(angle / ANGLE)
        key = part, step, night
        if key not in self.turned:
            image = self.limbs[night][part]
            image = pygame.transform.rotozoom(image, step * ANGLE, 1.0)
            # The image turns around its middle: cut the empty borders
            size = round(1.02 * sprites.LIMB * self.zoom)
            rect = pygame.Rect(0, 0, size, size)
            rect.center = image.get_rect().center
            image = image.subsurface(rect.clip(image.get_rect())).copy()
            self.turned[key] = compress(image)
        return self.turned[key]

    def _draw_heaps(self, x: float) -> None:
        """The sand slides when the Sphinx wakes up"""
        fall = max(0.0, self.mystery.awake_for - 0.35)
        for image, dx, dy in self.heaps:
            side = (dx > 0) - (dx < 0) or 0.5
            slide = Vector(side * 190 * fall, 520 * fall * fall)
            y = self.head_y + dy + slide.y
            if y < 1060:
                self._put(image, x + dx + slide.x, y)

    def _draw_blocks(self) -> None:
        flight = self.mystery.flight
        if flight is None:
            return
        for image, start, end, delay in self.blocks:
            ratio = (flight - delay) / (world.FLIGHT - 0.32)
            if ratio <= 0:
                continue
            ratio = ease(ratio)
            place = start + (end - start) * ratio
            place.y -= 170 * self.zoom * math.sin(math.pi * ratio)
            place.x += (
                130
                * self.zoom
                * math.sin(math.pi * ratio)
                * (1 if start.x > end.x else -1)
            )
            self.screen.blit(image, place)

    def _draw_tablet(self) -> None:
        mystery = self.mystery
        if not mystery.asking or mystery.riddle < 0:
            return
        arrive = ease(self.tablet_age / 0.55)
        leave = ease(mystery.riddle_time, 0.86, 0.97)
        y = 262 - 430 * (1 - arrive + leave)
        y += 5 * math.sin(2.4 * self.time)
        if mystery.solved:
            y -= 16 * abs(math.sin(8 * self.time))
        x = 598
        image = self.tablets[mystery.poses[mystery.riddle]]
        if mystery.solved:
            self._put(self.large_glow, x, y)
        self._put(image, x, y)
        # Beads of light all around, while the pose is kept
        count = round(16 * min(mystery.held / world.HOLD, 1.0))
        for index in range(count):
            turn = Vector(0, -1).rotate(22.5 * index)
            place = Vector(x + 106 * turn.x, y + 124 * turn.y) * self.zoom
            pygame.draw.circle(self.screen, INK, place, 12 * self.zoom)
            pygame.draw.circle(self.screen, (255, 246, 160), place, 9 * self.zoom)

    def _draw_kitten(self, x: float, ground: float, mirror=False) -> None:
        """Seen from behind: it is the child"""
        jump = 46 * abs(math.sin(7.5 * self.time)) if self.cheer > 0 else 0.0
        wag = round(1.4 * math.sin(4 * self.time))
        y = ground - 115 - jump
        pygame.draw.ellipse(
            self.screen,
            (150, 92, 78) if self.mystery.inside else (214, 148, 96),
            pygame.Rect(
                (x - 56) * self.zoom,
                (ground - 15) * self.zoom,
                112 * self.zoom,
                22 * self.zoom,
            ),
        )
        self._put(self.backs[max(-1, min(wag, 1)) + 1], x, y)
        for side, hand in enumerate(self.hands):
            sign = 2 * side - 1
            shoulder = Vector(x + 34 * sign, y + 40)
            direction = Vector(hand)
            if mirror:  # Holds it above the head
                direction = Vector(0.32 * sign + 0.5 * self.mystery.aim, -1)
            if direction.length() < 0.1:
                direction = Vector(0, 1)
            direction = direction.normalize()
            if direction.y < 0 and abs(direction.x) < 0.5:  # Not in front of the head
                direction = Vector(0.5 * sign, -0.87)
            end = shoulder + (66 - 14 * max(direction.y, 0)) * direction
            self._draw_arm(shoulder, end)

    def _draw_arm(self, start: Vector, end: Vector) -> None:
        zoom = self.zoom
        for color, width in ((sprites.KITTEN_INK, 28), (SANDY[0], 20)):
            pygame.draw.line(
                self.screen, color, start * zoom, end * zoom, round(width * zoom)
            )
            for place, size in ((start, width), (end, width + 4)):
                pygame.draw.circle(self.screen, color, place * zoom, size * zoom / 2)

    # Inside the pyramid

    def _ray_points(self) -> List[Vector]:
        points = [Vector(HAND_MIRROR[0] + 42 * self.mystery.aim, HAND_MIRROR[1])]
        for side, (x, y) in zip(self.mystery.sides, MIRRORS):
            points.append(Vector(360 + side * x, y))
        return points + [Vector(TIP)]

    def _draw_room(self) -> None:
        screen, mystery = self.screen, self.mystery
        now = mystery.inside_time
        for zone in list(self.lit_zones):
            rect, age = zone
            if age > 0.6:
                self._blit_light(self.room, rect, 1.0)
                self.lit_zones.remove(zone)
        screen.blit(self.room, (0, 0))
        for rect, age in self.lit_zones:
            self._blit_light(screen, rect, ease(age / 0.6))
        for band in range(min(mystery.rays, len(BANDS))):
            self._draw_beasts(screen, band, self.time)
        for side, x in enumerate((62, 658)):
            image = self.torches[int(9 * self.time + 3 * side) % 8]
            self._put(image, x, 890)
        self._put(self.treasures[0], 96, 1178)
        self._put(self.treasures[1], 660, 1196)
        self._draw_mummy(now)
        self._draw_rays()
        self._draw_kitten(360, GROUND + 16, mirror=True)
        jump = 46 * abs(math.sin(7.5 * self.time)) if self.cheer > 0 else 0.0
        hand = self._ray_points()[0]
        self._put(self.mirror, hand.x, hand.y + 32 - jump)

    def _blit_light(self, target, rect: pygame.Rect, ratio: float) -> None:
        """Part of the room in the light, with a soft edge at the top"""
        image = self.lit_room
        image.set_alpha(round(255 * ratio) if ratio < 1 else None)
        target.blit(image, rect, rect)
        count, height = 14, max(1, round(6 * self.zoom))
        for index in range(count):
            strip = pygame.Rect(0, rect.top - (index + 1) * height, rect.width, height)
            image.set_alpha(round(255 * ratio * (1 - (index + 1) / (count + 1))))
            target.blit(image, strip, strip)
        image.set_alpha(None)

    def _draw_beasts(self, screen, band: int, time: float, dark=False) -> None:
        top, bottom = BANDS[band]
        half = 106 + 0.29 * (top + bottom) / 2
        zoom = self.zoom
        way = 1 if band % 2 == 0 else -1
        party = self.cheer > 2 if not dark else False
        screen.set_clip(
            (round((360 - half) * zoom), 0, round(2 * half * zoom), self.height)
        )
        for index in range(5):
            kind = (2 * band + index) % len(BEASTS)
            x = (148 * index + 46 * time * way) % 740 - 10
            y = (top + bottom) / 2 + 12
            if party:
                y -= 26 * abs(math.sin(6 * time + index))
            frames = self.beasts[kind][way < 0]
            image = frames[int(6 * time + index) % 6]
            if dark:
                image = sprites.darken(image, (92, 80, 128))
            rect = image.get_rect(center=(x * zoom, y * zoom))
            screen.blit(image, rect)
        screen.set_clip(None)

    def _draw_rays(self) -> None:
        mystery, zoom = self.mystery, self.zoom
        points = self._ray_points()
        count = mystery.rays
        appear = ease(mystery.inside_time, 0.05, 0.11)
        if appear <= 0:
            tip = self.tips[0]
            self._draw_mirrors(points, tip)
            return
        start = Vector(-20, 1130)
        path = [start, start + (points[0] - start) * appear, *points[1 : count + 1]]
        if mystery.target is not None:
            here, there = points[count], points[count + 1]
            if mystery.near:
                path.append(there)
            else:
                line = there - here
                full = math.atan2(line.x, -line.y)
                angle = abs(full) * mystery.aim / 0.72
                angle = min(max(angle, -1.4), 1.4)
                length = 250 + 12 * math.sin(20 * self.time)
                end = here + length * Vector(math.sin(angle), -math.cos(angle))
                path.append(end)
        for color, width in ((RAY, 17 + 2 * math.sin(11 * self.time)), (CORE, 7)):
            size = max(1, round(width * zoom))
            for a, b in zip(path, path[1:]):
                _draw_ray(self.screen, color, a * zoom, b * zoom, size)
        self._draw_mirrors(points, self.tips[count == world.NUM_RAYS])

    def _draw_mirrors(self, points: List[Vector], tip) -> None:
        count = self.mystery.rays
        if count == world.NUM_RAYS:
            self._put(self.room_glow, *TIP)
        pulse = 7 * math.sin(6 * self.time)
        for index, place in enumerate(points[1:4], 1):
            if index == count + 1 and self.mystery.target is not None:
                self._ring(place, 70 + pulse)
            elif index <= count:
                self._put(self.room_glow, *place)
            self._put(self.mirror, *place)
        if count == 3:
            self._ring(Vector(TIP), 96 + pulse)
        self._put(tip, TIP[0], TIP[1] - 22)

    def _ring(self, place: Vector, radius: float) -> None:
        for index in range(12):  # Turning beads: here!
            bead = place + Vector(0, radius).rotate(30 * index + 50 * self.time)
            color = (255, 250, 200) if index % 2 else RAY
            pygame.draw.circle(self.screen, color, bead * self.zoom, 7 * self.zoom)

    def _draw_mummy(self, now: float) -> None:
        """Somebody was sleeping here... and its bandages unroll"""
        x, y = COFFIN
        shaking = world.MUMMY_KNOCKS < now < world.MUMMY_OUT
        if shaking and self.time % 0.8 < 0.4:
            x += 6 * math.sin(50 * self.time)
        self._put(self.coffin, x, y)
        after = (now - world.MUMMY_OUT) * self.mystery.inside_duration
        if after < 0:
            self._put(self.lid, x, y)
            return
        if after < 1:
            self._put(self.lid, x + 260 * after, y - 220 * after + 700 * after**2)
        ratio = min(after / 0.8, 1.0)
        place = x + (520 - x) * ratio
        ground = 1150 + 50 * ratio - 150 * math.sin(math.pi * ratio)
        free = (now - world.MUMMY_FREE) * self.mystery.inside_duration
        if free >= 0:
            jump = 40 * abs(math.sin(7 * self.time + 1))
            wag = round(math.sin(5 * self.time))
            self._put(self.fronts[1][wag + 1], place, ground - 115 - jump)
            return
        span = (world.MUMMY_FREE - world.MUMMY_OUT) * self.mystery.inside_duration
        unrolled = min(max((after - 1.1) / (span - 1.1), 0.0), 1.0)
        level = min(int(4 * unrolled), 3)
        image = self.mummies[level][self.time % 1.3 < 0.16]
        if unrolled > 0:  # Turns like a spinning top
            turn = math.cos(2 * math.pi * 5 * unrolled**1.2)
            size = max(2, round(image.get_width() * max(abs(turn), 0.35)))
            self._draw_bandage(place, ground, unrolled)
            image = pygame.transform.scale(image, (size, image.get_height()))
        self._put(image, place, ground - 115)

    def _draw_bandage(self, x: float, ground: float, ratio: float) -> None:
        points = []
        for step in range(round(22 * ratio) + 2):
            wave = 15 * math.sin(0.9 * step + 9 * ratio)
            points.append((Vector(x + 11 * step, ground - 70 + 3.4 * step + wave)))
        points = [point * self.zoom for point in points]
        for color, width in (((190, 160, 130), 17), ((250, 238, 210), 12)):
            pygame.draw.lines(
                self.screen, color, False, points, max(1, round(width * self.zoom))
            )

    # Night

    def _star_place(self, index: int) -> Vector:
        return (Vector(SKY_CAT) + STARS[index]) * self.zoom

    def _draw_night(self) -> None:
        screen, mystery, zoom = self.screen, self.mystery, self.zoom
        now = mystery.night_time
        shift = NIGHT_RISE * ease(now, 0.05, 0.22)
        screen.blit(self.night_sky, (0, 0))
        screen.blit(self.night_land, (0, shift * zoom))
        fall = ease(now, 0.0, world.CAPSTONE + 0.07)
        tip = Vector(APEX[0], APEX[1] + 32 - 190 * (1 - fall) + shift)
        if now > world.BEAM:
            self._put(self.large_glow, *tip)
            self._draw_cat(tip * zoom, now)
        self._put(self.capstone, *tip)
        head = self.head_y + shift
        purring = now > world.PURR
        lap = partial(self._draw_lap, head, now) if purring else None
        face = WONDER if now < world.STARS else LOOK
        if now > world.PURR + 0.1:
            face = SLEEP
        elif now > world.CAT - 0.06:
            face = HAPPY
        elif self.time % 3.4 < 0.13:
            face = SLEEP
        self._draw_sphinx(360, head, 4, True, face, lap)
        screen.blit(self.night_sand, (0, (SAND_Y + shift) * zoom))
        if shift < 300:
            self._draw_kitten(self.kitten_x, GROUND + shift)

    def _draw_lap(self, head: float, now: float) -> None:
        """Both kittens jump in the arms of the Sphinx"""
        for index, image in enumerate(self.sleepers):
            ratio = (now - world.PURR - 0.05 * index) / 0.1
            if ratio <= 0:
                continue
            ratio = min(ratio, 1.0)
            x, y = 300 + 124 * index, head + 196 + 6 * index
            y += 260 * (1 - ratio) - 210 * math.sin(math.pi * ratio)
            self._put(image, x, y + 2 * math.sin(2.2 * self.time + index))

    def _draw_cat(self, tip: Vector, now: float) -> None:
        """The light of the pyramid draws it in the sky"""
        screen, zoom, count = self.screen, self.zoom, self.mystery.stars
        complete = now >= world.CAT
        places = [self._star_place(index) for index in range(count)]
        outline = places[:OUTLINE]
        if count >= OUTLINE:
            outline = outline + outline[:1]
        if len(outline) > 1:
            for color, width in (((96, 120, 200), 7), ((214, 232, 255), 3)):
                size = max(1, round(width * zoom))
                pygame.draw.lines(screen, color, False, outline, size)
        if not complete:
            goal = places[-1] if places else Vector(SKY_CAT) * zoom
            _draw_ray(screen, RAY, tip, goal, max(1, round(11 * zoom)))
            _draw_ray(screen, CORE, tip, goal, max(1, round(4 * zoom)))
        else:  # Nose, smile and whiskers
            middle = Vector(SKY_CAT)
            light = (214, 232, 255)
            for side in (-1, 1):
                points = [(0, 14), (0, 26), (14, 38), (30, 30)]
                points = [(middle + (side * x, y)) * zoom for x, y in points]
                pygame.draw.lines(screen, light, False, points, max(1, round(4 * zoom)))
                for y in (4, 22):
                    start = (middle + (side * 62, y + 4)) * zoom
                    end = (middle + (side * 150, 2 * y - 14)) * zoom
                    pygame.draw.line(screen, light, start, end, max(1, round(3 * zoom)))
            pygame.draw.circle(
                screen, (255, 190, 200), middle * zoom + (0, 8 * zoom), 8 * zoom
            )
        wink = complete and self.time % 2.6 < 0.35
        for index, place in enumerate(places):
            if wink and index == len(STARS) - 1:
                half = Vector(16, 0) * zoom
                size = max(1, round(5 * zoom))
                pygame.draw.line(screen, CORE, place - half, place + half, size)
                continue
            screen.blit(self.star_glow, self.star_glow.get_rect(center=place))
            size = 6 + 2 * math.sin(5 * self.time + index)
            pygame.draw.circle(screen, CORE, place, size * zoom)

    def autopilot(self, body: FakeBody) -> None:
        mystery = self.mystery
        body.hands, body.side, body.lean = DOWN, 0.25 * math.sin(0.7 * self.time), 0.0
        up_right, up_left = (DOWN[0], HANDS_UP[1]), (HANDS_UP[0], DOWN[1])
        if not mystery.awake:
            if self.time > 1.5:
                body.flap(self.time)
        elif mystery.pose is not None and mystery.riddle_time > 0.28:
            hands = (HANDS_UP, HANDS_WIDE, up_right, up_left)
            body.hands = hands[mystery.pose]
        elif mystery.target is not None:
            since = mystery.inside_time * mystery.inside_duration - mystery.ray_start
            if since > 0.9:
                body.hands = up_right if mystery.target > 0 else up_left


def _same(image: pygame.Surface) -> pygame.Surface:
    return image


def _draw_ray(screen, color, start: Vector, end: Vector, width: int) -> None:
    """Thick line with straight ends, whatever its direction is"""
    line = end - start
    if line.length() < 1:
        return
    side = line.normalize().rotate(90) * (width / 2)
    points = [start + side, end + side, end - side, start - side]
    pygame.draw.polygon(screen, color, points)
    pygame.draw.circle(screen, color, end, width / 2)

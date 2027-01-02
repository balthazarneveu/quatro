"""A dormouse bounces on the mushrooms, from the wet moss up to the top of the trees"""

import math
import random
from collections import deque
from functools import lru_cache
from typing import Deque, Dict, List, Tuple

import pygame

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games import mushroom_world as world
from quatro.games.mushroom_world import Climb, Mushroom, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import mushroom_sprites as sprites
from quatro.graphics.animation.dino_sprites import create_leaves, create_mist
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import CROUCH_JUMP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

FEET = 800  # Of the dormouse when it lands, on a screen of 1280 lines
SQUASHES = (-0.6, -0.3, 0.0, 0.3, 0.6, 0.9)
HERO = 1.0  # Size
SKY_END = 0.78  # Part of the forest already seen before the last leap
TRAIL = 16  # Fireflies which follow
CHIMES = tuple(f"chime_{index}" for index in range(5))
SPORES = {
    world.RED: [(255, 240, 214), (255, 214, 180)],
    world.FLAT: [(255, 220, 160), (255, 240, 200)],
    world.BLUE: [(150, 226, 255), (255, 255, 255)],
    world.PUFF: [(240, 226, 220), (214, 196, 196)],
    world.TINY: [(255, 226, 130)],
    world.GIANT: [(255, 255, 255), (255, 210, 120), (255, 140, 140)],
}
WATER = [(214, 240, 246), (150, 206, 224), (255, 255, 255)]


@lru_cache(maxsize=40)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    return pygame.transform.rotozoom(image, angle, 1.0)


class MushroomScene(WorldScene):
    MUSIC = "music_mushroom"
    HINT = MOVE_SIDE
    HINT_Y = 0.9
    SOUNDS = (
        "boing",
        "bounce",
        "pop",
        "croak",
        "whoosh",
        "sparkle",
        "magic",
        "land",
        "combo",
        "shimmer_win",
        *CHIMES,
    )
    LOADING_COLOR = (40, 96, 84)

    def load(self) -> None:
        self.climb = Climb(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.altitude = 0.0
        self.story = 0.0  # Part of the forest already seen
        self.rain = 1.0
        self.still_hint = 12.0
        self.swarm = 0  # Fireflies following the dormouse
        self.path: Deque[Tuple[float, float]] = deque(maxlen=90)
        self.waves: List[list] = []  # x, y, age, color
        self.puffs: List[list] = []  # x, y, vx, vy, age, size
        self.zones: Dict[tuple, int] = {}  # Of the trees, chosen when they appear
        self.drops = [
            (random.random(), random.random(), random.uniform(0.7, 1.2))
            for _ in range(70)
        ]
        self.spores = [
            (random.random(), random.random(), random.randrange(5)) for _ in range(26)
        ]
        self.party = 0.0
        self._load_sprites()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_sprites(self) -> None:
        self.forest = pygame.transform.smoothscale(
            sprites.create_forest(),
            (self.width, round(sprites.SKY_SIZE[1] * self.zoom)),
        ).convert()
        # Images by (zone of the image below, zone)
        self.branches = self._with_limits(sprites.create_branches)
        trunks = self._with_limits(sprites.create_trunk)
        self.trunks = {key: (i, self._flip(i)) for key, i in trunks.items()}
        self.stems = {}
        for zone in range(4):
            for column, x in enumerate(world.COLUMNS[:3]):
                image = self._scale(sprites.create_stem(int(x), zone))
                self.stems[zone, 4 - column] = self._flip(image)
                self.stems[zone, column] = image
        self.caps: Dict[tuple, list] = {}
        self._cap(world.RED, 0, 0, False)
        self.giant = [
            compress(image)
            for image in sprites.create_squashes(
                scaled(sprites.create_giant_mushroom(), self.zoom),
                [0.3 * level for level in SQUASHES],
            )
        ]
        self.ground = self._scale(sprites.create_ground())
        self.fronts = []
        for zone in range(4):
            image = self._scale(sprites.create_front_leaf(zone))
            self.fronts.append((image, self._flip(image)))
        self.heroes = []
        for pose in range(4):
            image = scaled(sprites.create_hero(pose), HERO * self.zoom)
            self.heroes.append((image, pygame.transform.flip(image, True, False)))
        self.moths = [self._scale(sprites.create_moth(wings)) for wings in (0, 1)]
        self.snail = self._scale(sprites.create_snail())
        self.frogs = [self._scale(sprites.create_frog(s)) for s in (False, True)]
        self.beetle = self._scale(sprites.create_beetle())
        self.firefly = scaled(sprites.create_firefly(64), self.zoom)
        self.small_firefly = scaled(sprites.create_firefly(44), self.zoom)
        self.glows = [
            scaled(sprites.create_light(340, color, 0.55), self.zoom)
            for color in sprites.NOTES
        ]
        self.lights = [
            scaled(sprites.create_light(26, color), self.zoom)
            for color in sprites.NOTES
        ]
        self.mist = self._scale(create_mist(720, 150, (206, 232, 222)))
        self.cloud = scaled(sprites.create_light(150, (244, 230, 226), 0.8), self.zoom)
        colors = (122, 156, 62), (196, 214, 90)
        self.canopy = self._scale(create_leaves(720, 430, colors, 4, True, True))

    def _with_limits(self, create) -> Dict[tuple, pygame.Surface]:
        images = [scaled(create(zone), self.zoom) for zone in range(4)]
        result = {(zone, zone): image for zone, image in enumerate(images)}
        for zone in range(3):
            limit = sprites.blend(images[zone], images[zone + 1])
            result[zone, zone + 1] = limit
        return {key: compress(image) for key, image in result.items()}

    @staticmethod
    def _flip(image) -> pygame.Surface:
        return compress(pygame.transform.flip(image, True, False))

    def _cap(self, kind: int, zone: int, note: int, happy: bool) -> list:
        """Created when they are needed, one at a time"""
        zone = world.GLOW_ZONE if kind == world.NOTE else zone
        note = note if kind == world.NOTE else 0
        key = kind, zone, note, happy
        if key not in self.caps:
            image = sprites.create_mushroom(kind, zone, note, happy)
            images = sprites.create_squashes(scaled(image, self.zoom), SQUASHES)
            self.caps[key] = [compress(image) for image in images]
        return self.caps[key]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        climb, motion = self.climb, self.motion
        crouch = max(motion.crouch, 0.0)
        side = min(max(1.15 * motion.side, -1.0), 1.0)
        for event, detail in climb.update(
            dt, side, crouch, motion.jumped, motion.arms_up, playing
        ):
            self._handle(event, detail)
        self._move_camera(dt)
        self._prepare_caps()
        self.path.appendleft((climb.x, climb.y + 60))
        for wave in self.waves:
            wave[2] += dt
        self.waves = [wave for wave in self.waves if wave[2] < 0.8]
        for puff in self.puffs:
            puff[0] += puff[2] * dt
            puff[1] += puff[3] * dt
            puff[4] += dt
        self.puffs = [puff for puff in self.puffs if puff[4] < 1.1]
        raining = climb.progress < world.GLOW
        self.rain += ((1.0 if raining else 0.0) - self.rain) * min(1.0, 0.5 * dt)
        self.sparkles.update(dt)
        self.score = climb.caught
        if climb.arrived:
            self.party += dt
            if random.random() < 9 * dt:
                x = random.uniform(0.1, 0.9) * self.width
                self.sparkles.add(x, random.uniform(0.1, 0.5) * self.height, 260)
        if playing:
            self.still_hint -= dt
            if self.still_hint < 0 and not climb.arrived and climb.top is None:
                self.still_hint = 14.0
                if climb.leaps < 3:
                    self.show_hint(CROUCH_JUMP)
            if climb.progress >= 1:
                self.win()

    def _prepare_caps(self) -> None:
        """One image at most: no slow frame"""
        for row in self.climb.rows[self.climb.leap.row :]:
            for mushroom in row.mushrooms:
                if mushroom.kind == world.GIANT:
                    continue
                for happy in (False, True):
                    note = mushroom.note if mushroom.kind == world.NOTE else 0
                    zone = mushroom.zone
                    zone = world.GLOW_ZONE if mushroom.kind == world.NOTE else zone
                    if (mushroom.kind, zone, note, happy) not in self.caps:
                        self._cap(mushroom.kind, zone, note, happy)
                        return

    def _move_camera(self, dt: float) -> None:
        climb = self.climb
        leap = climb.leap
        rise = climb.rows[leap.row].y - leap.y
        target = leap.y + rise * (0.5 * leap.ratio + 0.5 * ease(leap.ratio))
        self.altitude += (target - self.altitude) * min(1.0, 9 * dt)
        story = SKY_END * min(climb.progress / world.END, 1.0)
        if climb.top is not None and leap.row == climb.top:
            story = 1.0 if climb.arrived else SKY_END + (1 - SKY_END) * leap.ratio
        self.story += (story - self.story) * min(1.0, 4 * dt)

    def _place(self, x: float, y: float) -> Tuple[float, float]:
        return x * self.zoom, (FEET + self.altitude - y) * self.zoom

    def _handle(self, event: str, detail) -> None:
        zoom, climb = self.zoom, self.climb
        burst = self.particles.burst
        if event == world.CAUGHT:
            self.swarm = min(self.swarm + 1, TRAIL)
            play_sound("sparkle")
            x, y = self._place(detail.x, detail.y)
            burst((x, y), [(255, 240, 140)], 8, 220 * zoom, 5 * zoom, 0.5)
            return
        x, y = self._place(climb.x, climb.y)
        if event == world.CARRIED:
            play_sound("whoosh")
        elif event == world.LEAPT:
            play_sound("whoosh")
            for _ in range(14):
                self.sparkles.add(x, y, 360)
        elif event == world.LAUNCHED:
            play_sound("magic")
            play_sound("combo")
            for _ in range(24):
                self.sparkles.add(x, y, 480)
        elif event == world.ARRIVED:
            play_sound("shimmer_win")
            play_sound("land")
            burst((x, y), SPORES[world.GIANT], 50, 620 * zoom, 11 * zoom, 1.1)
        else:
            self._bounce(event, detail, x, y)

    def _bounce(self, event: str, mushroom: Mushroom, x: float, y: float) -> None:
        zoom = self.zoom
        burst = self.particles.burst
        color = (255, 244, 220)
        if event == world.NOTED:
            play_sound(CHIMES[mushroom.note])
            color = sprites.NOTES[mushroom.note]
            burst((x, y), [color, (255, 255, 255)], 14, 380 * zoom, 7 * zoom, 0.8)
        elif event == world.BURST:
            play_sound("pop")
            for _ in range(9):
                angle, speed = random.uniform(0, math.tau), random.uniform(30, 210)
                velocity = math.cos(angle) * speed, 50 + abs(math.sin(angle)) * speed
                place = mushroom.x, mushroom.y - 40
                size = random.uniform(0.6, 1.5)
                self.puffs.append([*place, *velocity, random.uniform(0, 0.3), size])
        else:
            play_sound("boing" if mushroom.kind != world.FLAT else "bounce")
            burst((x, y), SPORES[mushroom.kind], 9, 300 * zoom, 7 * zoom, 0.7)
            if event == world.SANK:
                play_sound("croak")
        self.waves.append([mushroom.x, mushroom.y, 0.0, color])
        if self.rain > 0.3:  # The caps are wet
            for side in (-80, 80):
                place = x + side * zoom, y + 24 * zoom
                burst(place, WATER, 6, 330 * zoom, 6 * zoom, 0.6)

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 1.0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5)"""
        width, height = image.get_size()
        top = y - anchor * height
        if top < self.height and top + height > 0:
            self.screen.blit(image, (x - width / 2, top))

    def draw_world(self) -> None:
        total = self.forest.get_height() - self.height
        self.screen.blit(self.forest, (0, round(-total * (1 - self.story))))
        self._draw_branches()
        self._draw_spores()
        self._draw_mist()
        self._draw_trunks()
        self._draw_ground()
        self._draw_mushrooms()
        self._draw_waves()
        self._draw_fireflies()
        if self.climb.arrived:
            self._draw_party()
        self._draw_hero()
        self._draw_canopy()
        self._draw_puffs()
        self._draw_front()
        self._draw_rain()
        self.sparkles.draw(self.screen)

    def _top_limit(self) -> float:
        """Altitude where the trees end"""
        climb = self.climb
        return math.inf if climb.top is None else climb.rows[climb.top].y - 320

    def _zone_of(self, layer: str, index: int) -> int:
        key = layer, index
        if key not in self.zones:
            before = self.zones.get((layer, index - 1), 0)
            # It is seen in the middle of the screen a bit later
            early = 0.18 if layer == "branches" else 0.03
            zone = world.get_zone(self.climb.progress + early)
            self.zones[key] = min(zone, before + 1)
        return self.zones[key]

    def _limit_of(self, layer: str, index: int) -> Tuple[int, int]:
        zone = self._zone_of(layer, index)
        return self.zones.get((layer, index - 1), zone), zone

    def _tiles(self, size: float, speed: float):
        """Number and y (top, 1280 lines) of the images needed to fill the height"""
        shift = speed * self.altitude
        first = math.floor((shift + FEET - 1280) / size)
        last = math.floor((shift + FEET) / size)
        for index in range(first, last + 1):
            yield index, FEET + shift - (index + 1) * size

    def _draw_branches(self) -> None:
        if self.climb.arrived:
            return
        limit = self._top_limit() - 300
        for index, y in self._tiles(900, 0.5):
            if self.altitude + 300 > limit and y < FEET + self.altitude - limit:
                continue
            image = self.branches[self._limit_of("branches", index)]
            self.screen.blit(image, (0, round(y * self.zoom)))

    def _draw_trunks(self) -> None:
        height = sprites.TRUNK_SIZE[1]
        for index, y in self._tiles(height, 1.0):
            if (index + 1) * height > self._top_limit() - 40:
                continue
            left, right = self.trunks[self._limit_of("trunks", index)]
            self.screen.blit(left, (0, round(y * self.zoom)))
            x = self.width - right.get_width()
            shift = 0 if index % 2 else 20 * self.zoom
            self.screen.blit(right, (x + shift, round(y * self.zoom)))
            if index % 2:  # Somebody watches
                hop = abs(math.sin(5 * self.time)) * 9 * (self.waves != [])
                place = (y + 372 - hop) * self.zoom
                if index % 4 == 1:
                    frog = self.frogs[int(1.3 * self.time) % 3 == 0]
                    self._blit(frog, 58 * self.zoom, place)
                else:
                    self._blit(self.snail, 58 * self.zoom, place)

    def _draw_mist(self) -> None:
        if not 0.1 < self.climb.progress < world.GLOW + 0.06:
            return
        for index in range(2):
            y = (420 + 560 * index + 0.7 * self.altitude) % 1500 - 200
            x = -((14 + 9 * index) * self.time * self.zoom % self.width)
            for shift in (0, self.width):
                self.screen.blit(self.mist, (x + shift, y * self.zoom))

    def _draw_ground(self) -> None:
        if self.altitude < 700:
            y = (FEET + self.altitude + 92) * self.zoom
            self.screen.blit(self.ground, (0, y))
            for index in range(5):  # Rain in the puddles
                age = (1.3 * self.time + 0.37 * index) % 1
                x = (110, 230, 540, 250, 380)[index]
                row = y + (186, 194, 250, 334, 346)[index] * self.zoom
                size = 46 * age * self.zoom
                rect = pygame.Rect(
                    x * self.zoom - size, row - size / 4, 2 * size, size / 2
                )
                color = mix((220, 246, 240), (110, 166, 160), age)
                if rect.height > 4:
                    pygame.draw.ellipse(self.screen, color, rect, 2)

    def _draw_mushrooms(self) -> None:
        climb, zoom = self.climb, self.zoom
        visible = [
            row
            for row in climb.rows[max(0, climb.row - 5) :]
            if -560 < row.y - self.altitude < FEET + 330
        ]
        for row in reversed(visible):
            for mushroom in row.mushrooms:
                if mushroom.kind == world.GIANT:
                    self._draw_giant(mushroom)
                elif row.y > 0:
                    x, y = self._place(mushroom.x, mushroom.y - mushroom.sink)
                    column = min(
                        range(5), key=lambda c: abs(world.COLUMNS[c] - mushroom.x)
                    )
                    stem = self.stems[mushroom.zone, column]
                    top = y + (sprites.CAP_SIZE[1] - 70) * zoom
                    left = x + 32 * zoom - stem.get_width()
                    if column > 2:
                        left = x - 32 * zoom
                    self.screen.blit(stem, (left, top))
                self._draw_cap(mushroom)

    def _level(self, mushroom: Mushroom) -> int:
        amount = mushroom.squash
        return min(range(len(SQUASHES)), key=lambda i: abs(SQUASHES[i] - amount))

    def _draw_cap(self, mushroom: Mushroom) -> None:
        if mushroom.kind == world.GIANT or (mushroom.gone and mushroom.age > 0.1):
            return
        happy = mushroom.age < 1.6
        images = self._cap(mushroom.kind, mushroom.zone, mushroom.note, happy)
        x, y = self._place(mushroom.x, mushroom.y - mushroom.sink)
        bottom = y + (sprites.CAP_SIZE[1] - sprites.CAP_TOP) * self.zoom
        if mushroom.kind in (world.BLUE, world.NOTE) and happy:
            glow = self.glows[mushroom.note if mushroom.kind == world.NOTE else 0]
            self._blit(glow, x, y + 30 * self.zoom, 0.5)
        self._blit(images[self._level(mushroom)], x, bottom)

    def _draw_giant(self, mushroom: Mushroom) -> None:
        x, y = self._place(mushroom.x, mushroom.y)
        zoom = self.zoom
        bottom = y + (sprites.GIANT_SIZE[1] - sprites.GIANT_TOP) * zoom
        if bottom < self.height:
            for size, color in ((254, sprites.OUTLINE), (246, (255, 242, 214))):
                rect = pygame.Rect(0, 0, size * zoom, self.height - bottom + 9)
                rect.midtop = round(x), round(bottom) - 8
                pygame.draw.rect(self.screen, color, rect)
        self._blit(self.giant[self._level(mushroom)], x, bottom)

    def _draw_waves(self) -> None:
        for x, y, age, color in self.waves:
            ratio = age / 0.8
            px, py = self._place(x, y - 20)
            size = (70 + 110 * ratio) * self.zoom
            rect = pygame.Rect(px - size, py - 0.34 * size, 2 * size, 0.68 * size)
            width = max(1, round(7 * (1 - ratio) * self.zoom))
            pygame.draw.ellipse(self.screen, color, rect, width)

    def _draw_spores(self) -> None:
        """Small lights going up in the dark"""
        if not world.GLOW - 0.04 < self.climb.progress < world.LIGHT + 0.04:
            return
        for x, y, color in self.spores:
            row = (y * 1280 - 40 * self.time + 0.35 * self.altitude) % 1320 - 20
            place = x * 720 + 22 * math.sin(self.time + 9 * y)
            image = self.lights[color]
            self._blit(image, place * self.zoom, row * self.zoom, 0.5)

    def _draw_fireflies(self) -> None:
        for index, firefly in enumerate(self.climb.fireflies):
            x = firefly.x + 6 * math.sin(3 * self.time + index)
            y = firefly.y + 6 * math.cos(2.3 * self.time + index)
            self._blit(self.firefly, *self._place(x, y), 0.5)
        if self.party > 0.4:  # They dance around
            for index in range(self.swarm):
                turn = math.tau * index / self.swarm + 1.1 * self.time
                size = 1 + 0.12 * math.sin(3 * self.time)
                x = 360 + 290 * size * math.cos(turn)
                y = self.climb.y + 250 + 180 * size * math.sin(turn)
                self._blit(self.firefly, *self._place(x, y), 0.5)
            return
        for index in range(self.swarm):
            place = 6 + 4 * index
            if place < len(self.path):
                x, y = self.path[place]
                x += 16 * math.sin(4 * self.time + 2.4 * index)
                y += 12 * math.cos(5 * self.time + 1.7 * index)
                self._blit(self.small_firefly, *self._place(x, y), 0.5)

    def _draw_party(self) -> None:
        """The friends were waiting on the last mushroom"""
        friends = (
            (self.snail, 128, 52, 0.0),
            (self.frogs[int(2 * self.time) % 2], 232, 18, 1.0),
            (self.beetle, 492, 20, 2.0),
            (self.frogs[int(2 * self.time + 1) % 2], 600, 56, 3.0),
        )
        for image, x, down, phase in friends:
            hop = 26 * abs(math.sin(4.4 * self.time + phase))
            px, py = self._place(x, self.climb.rows[-1].y - down + hop + 4)
            self._blit(image, px, py)
        x = 360 + 250 * math.sin(0.9 * self.time)
        y = self.climb.rows[-1].y + 430 + 40 * math.sin(2.1 * self.time)
        moth = self.moths[int(7 * self.time) % 2]
        self._blit(moth, *self._place(x, y), 0.5)

    def _draw_hero(self) -> None:
        climb, leap = self.climb, self.climb.leap
        x, y = self._place(climb.x, climb.y)
        goal = leap.target.x if leap.target else climb.x + 200 * self.motion.side
        pose, amount = self._choose_pose()
        image = self.heroes[pose][goal < climb.x - 10]
        if abs(amount) > 0.05:
            image = squash(image, round(4 * amount))
        angle = 0
        if leap.large and leap.duration != world.BOUNCE and 0.12 < leap.ratio < 0.62:
            turns = 2 if leap.duration == world.LAST else 1
            angle = round((leap.ratio - 0.12) / 0.5 * turns * 24) * 15 % 360
        feet = 20 * HERO * self.zoom
        if angle:
            image = rotate(image, angle)
            self._blit(image, x, y - 78 * self.zoom, 0.5)
        else:
            self._blit(image, x, y + feet)
        if leap.carried and leap.ratio < 0.99:
            moth = self.moths[int(9 * self.time) % 2]
            self._blit(moth, x, y - 226 * self.zoom, 0.5)

    def _choose_pose(self) -> Tuple[int, float]:
        climb, leap = self.climb, self.climb.leap
        if leap.age < 0.09 or leap.duration - leap.age < 0.05:
            return sprites.CROUCH, 0.75
        if leap.large and 0.12 < leap.ratio < 0.62:
            return sprites.BALL, 0.0
        if climb.arrived:
            return sprites.UP, 0.0
        if climb.speed > -60:
            return sprites.UP, -0.5 if climb.speed > 420 else 0.0
        return sprites.DOWN, 0.0

    def _draw_canopy(self) -> None:
        limit = self._top_limit()
        if limit < math.inf:
            y = (FEET + self.altitude - limit) * self.zoom
            self._blit(self.canopy, self.width / 2, y, 0.0)

    def _draw_puffs(self) -> None:
        for x, y, _, _, age, size in self.puffs:
            ratio = min(age / 1.1, 1.0)
            image = puff(self.cloud, round(6 * size * (0.5 + ratio)), round(5 * ratio))
            self._blit(image, *self._place(x, y), 0.5)

    def _draw_front(self) -> None:
        """Dark ferns, very close"""
        climb = self.climb
        gone = climb.leap.row == climb.top and (climb.arrived or climb.leap.ratio > 0.4)
        for index, y in self._tiles(760, 1.45):
            if gone or index < 1:
                continue
            image = self.fronts[self._zone_of("front", index)][index % 2]
            x = self.width - 0.62 * image.get_width() if index % 2 else 0
            x = x if index % 2 else -0.38 * image.get_width()
            sway = 7 * math.sin(1.2 * self.time + index) * self.zoom
            place = y * self.zoom + sway
            if place < self.height:
                self.screen.blit(image, (x, place))
            drip = (0.8 * self.time + 0.3 * index) % 1  # Water drops
            x = (30 + 660 * (index % 2)) * self.zoom
            pygame.draw.circle(
                self.screen,
                (206, 240, 246),
                (x, place + (250 + 500 * drip * drip) * self.zoom),
                5 * self.zoom,
            )

    def _draw_rain(self) -> None:
        count = round(len(self.drops) * self.rain)
        fall = 1500 * self.time + 0.8 * self.altitude
        color = (190, 222, 226)
        for x, y, speed in self.drops[:count]:
            row = (y * 1400 + fall * speed) % 1400 - 60
            place = (x * 760 - 0.06 * row) * self.zoom
            length = 46 * speed * self.zoom
            start = place, row * self.zoom
            end = place - 0.06 * length, row * self.zoom + length
            pygame.draw.line(self.screen, color, start, end, 2 if speed > 1 else 1)

    def autopilot(self, body: FakeBody) -> None:
        """Follows the fireflies, leaps from time to time"""
        climb = self.climb
        row = climb.rows[climb.leap.row]
        places = [f.x for f in climb.fireflies if row.y - 30 < f.y < row.y + 300]
        goal = sum(places) / len(places) if places else row.mushrooms[0].x
        goal = min((m.x for m in row.mushrooms), key=lambda x: abs(x - goal))
        body.side = min(max((goal - 360) / world.RANGE / 1.15, -1.0), 1.0)
        body.hands = DOWN
        body.jump = 0.6 if self.time % 9 > 8.6 else 0.0


@lru_cache(maxsize=60)
def squash(image: pygame.Surface, quarter: int) -> pygame.Surface:
    return sprites.squash(image, quarter / 4)


@lru_cache(maxsize=80)
def puff(image: pygame.Surface, size: int, fade: int) -> pygame.Surface:
    result = pygame.transform.smoothscale_by(image, max(size, 1) / 6)
    alpha = 255 - 48 * fade
    result.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return result

"""The grand prix of the snails: a ladybug rides a racing snail through a giant garden."""

import math
import random
import time
from typing import Dict, List

import pygame

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games import snails_world as world
from quatro.games.race_view import RaceView, fog_step
from quatro.games.snails_world import (
    BERRIES,
    CAP,
    CRAWL,
    DROP,
    LAWN,
    MAX_X,
    NIGHT,
    POND,
    ROAD_WIDTH,
    SLIDE,
    STONE,
    TRAIL,
    Race,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import snails_sprites as sprites
from quatro.graphics.animation.snails_sprites import (
    BEETLE,
    CRAWL_FRAMES,
    FLY,
    FLY_FRAMES,
    PLAYER,
    SPIN,
    SPIN_FRAMES,
)
from quatro.graphics.animation.unicorn_sprites import (
    FADE_END,
    FadingSprite,
    compress,
    mix,
)
from quatro.graphics.pictograms import CROUCH
from quatro.graphics.pictograms import FLAP as FLAP_HINT
from quatro.graphics.pictograms import MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

CAMERA_Z, CAMERA_HEIGHT = 20.0, 14.5
HORIZON = 0.375
FOLLOW = 0.6  # The camera moves less than the snail
SNAIL_WIDTH = 9.6  # Of the images, in world units
RIVAL_FRAMES = 6
MAX_TILT, TILT_STEP = 15, 5  # degrees
SCALE_STEP = 0.085  # Logarithm of the sizes of the rivals
SLIDE_DEPTH = 42.0  # The lawn is far below the slide
WHITE, WATER = (255, 255, 255), (64, 168, 186)
SHINE = [(255, 255, 255), (150, 226, 250), (96, 204, 240)]
NECTAR = [(255, 255, 255), (255, 232, 130), (255, 196, 60)]
CHIMES = tuple(f"chime_{index}" for index in range(5))
HAZES = (
    (212, 240, 196),
    (246, 236, 190),
    (200, 234, 246),
    (190, 230, 214),
    (52, 56, 112),
)
LANDS = (0, 0, 1, 2, 3, 4)  # Landscape of each section
# Sky, leaves from the furthest to the closest, lights
SKIES = (
    (
        ((92, 190, 226), (150, 220, 222), (214, 242, 190)),
        ((158, 214, 150), (118, 190, 112), (84, 160, 88)),
        ((255, 250, 220), (255, 190, 210), (240, 250, 170)),
    ),
    (
        ((255, 186, 130), (255, 214, 150), (250, 236, 180)),
        ((206, 206, 120), (150, 186, 92), (104, 156, 78)),
        ((255, 120, 110), (255, 236, 170), (255, 170, 130)),
    ),
    (
        ((74, 160, 240), (126, 200, 250), (206, 238, 250)),
        ((170, 220, 200), (130, 202, 160), (100, 184, 130)),
        ((255, 255, 255), (255, 226, 130), (190, 230, 255)),
    ),
    (
        ((60, 160, 190), (120, 206, 200), (196, 234, 206)),
        ((126, 200, 176), (76, 166, 142), (46, 130, 122)),
        ((255, 180, 214), (255, 250, 220), (160, 240, 230)),
    ),
    (
        ((18, 18, 70), (38, 36, 110), (72, 66, 142)),
        ((40, 50, 112), (28, 46, 92), (18, 40, 74)),
        ((120, 220, 210), (250, 226, 130), (200, 140, 240)),
    ),
)
# Two colors of the ground, of the edge of the path, and of the path
GROUNDS = (
    (
        ((122, 196, 92), (114, 188, 86)),
        (92, 160, 76),
        ((206, 166, 122), (199, 158, 115)),
    ),
    (
        ((170, 150, 92), (162, 142, 88)),
        (128, 112, 74),
        ((228, 196, 134), (221, 188, 127)),
    ),
    (((128, 204, 116), (120, 196, 110)), (0, 0, 0), ((238, 76, 78), (230, 66, 72))),
    ((WATER, (70, 176, 192)), (0, 0, 0), (WATER, (70, 176, 192))),
    (((34, 74, 92), (30, 68, 88)), (28, 52, 84), ((112, 100, 150), (105, 93, 143))),
)
TRAILS = (  # Of each rival: always shining
    (186, 246, 236),
    (255, 190, 234),
    (226, 206, 255),
    (206, 250, 170),
    (255, 236, 166),
)
DECALS = {  # Of each landscape
    0: ((186, 146, 106), (226, 194, 152), (255, 214, 226), (186, 146, 106)),
    1: ((206, 172, 108), (246, 222, 170), (236, 110, 100), (206, 172, 108)),
    4: ((92, 82, 134), (136, 124, 176), (150, 236, 220), (92, 82, 134)),
}
SIZES = {  # Width in world units
    "grass0": 15.0,
    "grass1": 17.0,
    "grass2": 13.0,
    "dark0": 15.0,
    "dark1": 17.0,
    "daisy0": 11.0,
    "daisy1": 10.0,
    "bell0": 9.0,
    "bell1": 9.0,
    "bell2": 9.0,
    "mushroom": 10.0,
    "lit0": 11.0,
    "lit1": 9.0,
    "berry": 17.0,
    "gnome": 24.0,
    "can": 42.0,
    "boot": 27.0,
    "crowd0": 18.0,
    "crowd1": 18.0,
    "frog0": 11.0,
    "frog1": 11.0,
    "reeds0": 10.0,
    "reeds1": 11.0,
    "lotus": 9.0,
    "start": 37.0,
    "finish": 37.0,
    "drop": 3.5,
    "nectar": 3.8,
    "cap": 8.4,
    "stone0": 6.2,
    "stone1": 6.0,
    "stone2": 5.8,
}
NEAREST = 26  # Distance to the camera
NEAR_LIMITS = {"can": 44, "boot": 36, "start": 34, "finish": 34, "gnome": 32}
EARLY = ("grass0", "grass1", "grass2", "daisy0", "daisy1", "mushroom", "gnome", "can")
EARLY += ("crowd0", "crowd1", "frog0", "frog1", "start", "drop")
SMALL = ("drop", "nectar", "stone0", "stone1", "stone2", "cap")


class QuickSprite(FadingSprite):
    """The small sizes are made from smaller pictures: much faster to prepare"""

    def __init__(self, image: pygame.Surface, width: float):
        super().__init__(image, width)
        self.pictures = reduce_twice(image)

    def get(self, scale: float, focal: float) -> pygame.Surface:
        self.image = choose(self.pictures, scale * self.width)
        return super().get(scale, focal)


def reduce_twice(image: pygame.Surface) -> List[pygame.Surface]:
    half = pygame.transform.smoothscale_by(image, 0.5)
    return [image, half, pygame.transform.smoothscale_by(half, 0.5)]


def choose(pictures: List[pygame.Surface], width: float) -> pygame.Surface:
    """The smallest one which is large enough"""
    for picture in pictures[:0:-1]:
        if picture.get_width() >= 1.2 * width:
            return picture
    return pictures[0]


class GardenView(RaceView):
    def __init__(self, screen: pygame.Surface, race: Race):
        height = screen.get_height()
        size = 2 * screen.get_width(), round(HORIZON * height) + 2
        skies = [
            sprites.create_garden_sky(*sky, haze, *size, index + 2, index == 4)
            for index, (sky, haze) in enumerate(zip(SKIES, HAZES))
        ]
        super().__init__(screen, skies, HAZES, HORIZON)
        self.race = race
        self.camera_z = CAMERA_Z
        self.scale = self.focal / CAMERA_Z
        self.place = (self.width / 2, 0.77 * self.height)
        self.crawl = self.spin = 0.0
        self.rise = 0.0  # Of the camera, during the flights
        self.altitude = 0.0
        self.looks = [0.0] * world.NUM_RIVALS  # seconds: they see the player coming
        self.cat = [
            scaled(sprites.create_cat(eyes, 330), self.zoom).convert_alpha()
            for eyes in (0.0, 1.0)
        ]
        self._load_sprites()
        self._load_snails()
        self._place_scenery()

    def _load_sprites(self) -> None:
        green, dark = (88, 172, 72), (34, 92, 96)
        images = {
            "grass0": sprites.create_grass((300, 460), green, 1),
            "grass1": sprites.create_grass((340, 430), (110, 186, 70), 2, 11),
            "grass2": sprites.create_grass((280, 500), (70, 156, 86), 3, 8),
            "dark0": sprites.create_grass((300, 460), dark, 4),
            "dark1": sprites.create_grass((340, 430), (44, 78, 112), 5, 11),
            "daisy0": sprites.create_daisy(1),
            "daisy1": sprites.create_daisy(2, (255, 196, 214), 360),
            "mushroom": sprites.create_mushroom(sprites.RED),
            "lit0": sprites.create_mushroom((70, 200, 210), True),
            "lit1": sprites.create_mushroom((190, 110, 230), True),
            "berry": sprites.create_strawberry(1),
            "gnome": sprites.create_gnome(),
            "can": sprites.create_watering_can(),
            "boot": sprites.create_boot(),
            "lotus": sprites.create_lotus(),
            "start": sprites.create_arch(False),
            "finish": sprites.create_arch(True),
            "drop": sprites.create_drop(False),
            "nectar": sprites.create_drop(True),
            "cap": sprites.create_mushroom((255, 140, 70)),
        }
        for index in range(3):
            images[f"stone{index}"] = sprites.create_stone(index)
            images[f"bell{index}"] = sprites.create_lamp(index)
        for index in range(2):
            images[f"crowd{index}"] = sprites.create_crowd(index, 3)
            images[f"frog{index}"] = sprites.create_frog(bool(index))
            images[f"reeds{index}"] = sprites.create_reeds(index)
        self.sprites = {
            name: QuickSprite(image, SIZES[name]) for name, image in images.items()
        }
        self.waiting = []  # Sprites and scales to prepare during the race
        for name, sprite in self.sprites.items():
            nearest = 16 if name in SMALL else NEAR_LIMITS.get(name, NEAREST)
            if name in EARLY:
                sprite.preload(nearest, self.focal)
                continue
            scale = self.focal / FADE_END
            while scale < self.focal / nearest:
                self.waiting.append((sprite.get, (scale, self.focal)))
                scale *= 1.045
        self.waiting.sort(key=lambda task: -task[1][0])
        self.berries = [
            compress(scaled(sprites.create_berry(lit), self.zoom))
            for lit in (False, True)
        ]

    def _load_snails(self) -> None:
        ratio = self.scale * SNAIL_WIDTH / sprites.SNAIL_SIZE[0]

        def turn(image, angle):
            return compress(pygame.transform.rotozoom(image, -angle, ratio))

        def ride(pose, count, tilts):
            images = {}
            for index in range(count):
                image = sprites.create_snail(PLAYER, index / count, pose)
                for tilt in tilts:
                    images[index, tilt] = turn(image, tilt)
            return images

        tilts = range(-MAX_TILT, MAX_TILT + 1, TILT_STEP)
        self.crawls = ride(sprites.CRAWL, CRAWL_FRAMES, tilts)
        self.flights = ride(FLY, FLY_FRAMES, tilts)
        self.spins = ride(SPIN, SPIN_FRAMES, (0,))
        self.rivals = []
        for kind in range(1, 6):
            frames = [
                sprites.create_snail(kind, index / RIVAL_FRAMES, sprites.CRAWL, look)
                for look in ((0.0, -0.4), (0.0, 1.0))
                for index in range(RIVAL_FRAMES)
            ]
            self.rivals.append([reduce_twice(frame) for frame in frames])
        self.cache: Dict[tuple, pygame.Surface] = {}
        nearest = round(math.log(self.scale) / SCALE_STEP)
        for level in range(nearest - 11, nearest + 1):
            for kind in range(5):
                for frame in range(RIVAL_FRAMES):
                    self.waiting.append((self._resize, (kind, frame, level)))

    def _resize(self, kind: int, frame: int, level: int) -> pygame.Surface:
        key = kind, frame, level
        image = self.cache.get(key)
        if image is None:
            if len(self.cache) > 900:
                self.cache.clear()
            width = math.exp(level * SCALE_STEP) * SNAIL_WIDTH
            source = choose(self.rivals[kind][frame], width)
            image = compress(scaled(source, width / source.get_width()))
            self.cache[key] = image
        return image

    def _place_scenery(self) -> None:
        """Sorted list of (position, name, x)"""
        rng = random.Random(5)
        starts, items = self.race.starts, []
        add = items.append
        items += [(16.0, "start", 0.0), (self.race.length, "finish", 0.0)]
        for side in (-1, 1):
            for index in range(4):
                add((20.0 + 19 * index, "crowd", side * 22.0))
                add((self.race.length - 78 + 22 * index, "crowd", side * 22.0))
        add((31.0, "frog", -15.5))

        def spread(section, names, step, near=15.0, far=40.0) -> None:
            start = starts[section] + (100 if section == CRAWL else 0)
            position = start + 4
            while position < starts[section + 1] - 4:
                for side in (-1, 1):
                    x = side * rng.uniform(near, near + 7)
                    add((position + rng.uniform(0, step), rng.choice(names), x))
                    if rng.random() < 0.55:
                        x = side * rng.uniform(near + 11, far)
                        add((position + rng.uniform(0, step), rng.choice(names), x))
                position += step

        grass = ("grass0", "grass1", "grass2")
        for position in range(18, 100, 13):
            for side in (-1, 1):
                add((position + 6.0, rng.choice(grass), side * 34.0))
        spread(LAWN, (*grass, *grass, "daisy0", "daisy1", "mushroom"), 21.0)
        spread(BERRIES, ("berry", "berry", "grass1", "daisy0"), 23.0, 17.5)
        spread(POND, ("reeds0", "reeds1", "lotus"), 26.0, 16.5)
        night = ("dark0", "dark1", "dark0", "lit0", "lit1")
        spread(NIGHT, night, 19.0)
        for position in range(
            int(self.race.length) + 15, int(self.race.length) + 420, 15
        ):
            for side in (-1, 1):  # After the finish line
                add((float(position), rng.choice(night), side * rng.uniform(16, 30)))
        for position in range(int(starts[NIGHT]) + 20, int(self.race.length), 36):
            side = 1 if position // 36 % 2 else -1
            add((float(position), f"bell{position // 36 % 3}", side * 13.0))
        position = starts[SLIDE] + 30
        while position < starts[POND] - 40:  # Far below, on the lawn
            for side in (-1, 1):
                name = rng.choice(("daisy0", "daisy1", "mushroom", "berry"))
                add((position, name, side * rng.uniform(34, 56)))
            position += 17

        def landmark(section, ratio, name, x) -> None:
            start, end = starts[section : section + 2]
            add((start + ratio * (end - start), name, x))

        landmark(LAWN, 0.3, "gnome", 29.0)
        landmark(LAWN, 0.72, "can", -38.0)
        landmark(BERRIES, 0.35, "boot", 33.0)
        landmark(BERRIES, 0.8, "gnome", -32.0)
        landmark(NIGHT, 0.4, "gnome", 30.0)
        for ratio in (0.12, 0.55):
            landmark(POND, ratio, "frog", 15.0 if ratio < 0.5 else -15.0)
        self.scenery = sorted(items)
        self.scenery_places = [item[0] for item in self.scenery]
        self.pads = []  # Water lilies: position, x, radius
        position = starts[POND] + 10
        while position < starts[NIGHT] - 6:
            shift = 2.4 * math.sin(0.31 * position)
            self.pads.append((position, shift, rng.uniform(10.5, 12.5), True))
            for side in (-1, 1):
                place = position + rng.uniform(-6, 6), side * rng.uniform(21, 46)
                self.pads.append((*place, rng.uniform(4, 8), False))
            position += 19
        self.pads.sort()

    # Every frame

    def prepare(self, budget: float) -> None:
        """Get the next landscapes ready, a little at a time. budget: in seconds"""
        end = time.perf_counter() + budget
        while self.waiting and time.perf_counter() < end:
            function, args = self.waiting.pop()
            function(*args)

    def animate(self, dt: float) -> None:
        self.prepare(0.003)
        race = self.race
        land = LANDS[race.section]
        turn = 9.0 * race.curve(race.position + 30) * race.speed * dt * self.zoom
        self.update(dt, land, 5 * turn)
        self.crawl = (self.crawl + (0.35 + 0.028 * race.speed) * dt) % 1.0
        self.spin = (self.spin + 2.3 * dt) % 1.0
        rise = 0.5 * race.height
        self.rise += (rise - self.rise) * min(1.0, 5 * dt)
        self.camera_x += (FOLLOW * race.x - self.camera_x) * min(1.0, 8 * dt)
        for rival in race.rivals:
            near = -8 < rival.gap < 11 and abs(rival.x - race.x) < 12
            change = dt if near else -dt
            look = self.looks[rival.index] + change
            self.looks[rival.index] = min(max(look, 0.0), 0.5)

    def draw(self) -> None:
        race = self.race
        self.look(race.position, CAMERA_HEIGHT + self.rise, race.curve, race.ground)
        self.draw_sky()
        self._draw_cat()
        for near, far in self.merged_segments():
            self._draw_piece(near, far)
        if race.section == SLIDE:  # Steep: the closest part is higher than the screen
            x, y, scale = self.limits[1]
            red = GROUNDS[2][2][0]
            rows = self.height - y
            if rows > 0:
                self.screen.fill(red, (0, y, self.width, rows + 1))
                light = pygame.Rect(0, y, 8 * scale, rows + 1)
                light.centerx = round(x)
                self.screen.fill(mix(red, WHITE, 0.2), light)
        for _, draw, args in self._get_items():
            draw(*args)

    def _draw_cat(self) -> None:
        """A giant watches the race from behind the hedge"""
        race = self.race
        section, ratio = race.locate(race.position)
        if section == BERRIES:
            up, awake = ease(5 * ratio - 0.5) * ease(7 - 7 * ratio), True
            x = 0.66 - 0.3 * ratio
        elif section == NIGHT:
            up, awake = ease(6 * ratio) * ease(3.4 - 4 * ratio), False
            x = 0.72
        else:
            return
        if up <= 0:
            return
        image = self.cat[awake and self.time % 4 > 0.18]
        hedge = max(self.horizon, self.limits[self.merged_segments()[0][1]][1] + 1)
        height = image.get_height() * (0.82 * up + 0.012 * math.sin(2 * self.time))
        clip = self.screen.get_clip()
        self.screen.set_clip((0, 0, self.width, hedge))
        place = x * self.width - image.get_width() / 2, hedge - height
        self.screen.blit(image, place)
        self.screen.set_clip(clip)

    def _draw_piece(self, near: int, far: int) -> None:
        index = self.base + near
        position = index * 6.0
        section = self.race.locate(position)[0]
        land = LANDS[section]
        grounds, edge, paths = GROUNDS[land]
        scale = self.limits[near][2]
        tone = index // 3 % 2
        if section == SLIDE:
            self._draw_slide(near, far, tone, scale)
            return
        depth = 0.0
        self.fill_ground(near, far, self.color(grounds[tone], scale), depth)
        if section == POND:
            self._draw_waves(near, far, index, scale)
            return
        self.strip(
            near, far, -ROAD_WIDTH - 1.6, ROAD_WIDTH + 1.6, self.color(edge, scale)
        )
        self.strip(near, far, -ROAD_WIDTH, ROAD_WIDTH, self.color(paths[tone], scale))
        light = self.color(mix(paths[tone], WHITE, 0.16), scale)
        self.strip(near, far, -5.0, 5.0, light)
        if near == 1 or index % 2:
            self._draw_decal(near, index, scale, land)
        if fog_step(self.focal / scale) < 6:  # Pebbles on the sides
            for side in (-1, 1):
                color = (226, 220, 232) if (index + side) % 3 else (186, 176, 206)
                x, y, _ = self.limits[near]
                size = (1.1 + 0.5 * ((index * 7 + side) % 3) / 2) * scale
                rect = pygame.Rect(0, 0, 1.5 * size, size)
                rect.midbottom = x + side * (ROAD_WIDTH + 1) * scale, y
                pygame.draw.ellipse(self.screen, self.color(color, scale), rect)

    def _draw_decal(self, near: int, index: int, scale: float, land: int) -> None:
        """Small things lying on the path: petals, seeds, sand, glowing dust"""
        if scale < self.focal / 120:
            return
        center, y, _ = self.limits[near]
        y2, colors = self.limits[near + 1][1], DECALS[land]
        for step in range(3):
            code = index * 31 + step * 57
            x = center + (code % 190 / 10 - 9.5) * scale
            place = y + (y2 - y) * (code % 10) / 10
            size = (0.5 + code % 7 / 9) * scale
            if y2 > self.height or not -size < x < self.width + size:
                continue
            rect = pygame.Rect(x, place, 1.5 * size, 0.5 * size)
            color = self.color(colors[code % len(colors)], scale)
            pygame.draw.ellipse(self.screen, color, rect)

    def _draw_slide(self, near: int, far: int, tone: int, scale: float) -> None:
        """A long red slide in the sky"""
        green = self.color(GROUNDS[2][0][tone], scale / 2.4)
        self.fill_ground(near, far, green, SLIDE_DEPTH)
        x1, y1, scale1 = self.limits[near]
        x2, y2, scale2 = self.limits[far]
        red = GROUNDS[2][2][tone]

        def band(a, low, b, high, color) -> None:
            points = (
                (x1 + a * scale1, y1 - low * scale1 + 1),
                (x1 + b * scale1, y1 - high * scale1 + 1),
                (x2 + b * scale2, y2 - high * scale2),
                (x2 + a * scale2, y2 - low * scale2),
            )
            pygame.draw.polygon(self.screen, self.color(color, scale), points)

        band(-10, 0, 10, 0, red)
        band(-4, 0, 4, 0, mix(red, WHITE, 0.2))
        for side in (-1, 1):
            band(side * 7.4, 0, side * 8.6, 0, (255, 206, 80) if tone else WHITE)
        for side, shade in (
            (-1, mix(red, WHITE, 0.3)),
            (1, mix(red, (90, 20, 60), 0.2)),
        ):
            band(side * 10, 0, side * 13.2, 2.2, mix(red, shade, 0.5))
            band(side * 13.2, 2.2, side * 14.6, 6.0, shade)
            band(side * 14.6, 6.0, side * 16.0, 6.0, (255, 206, 80))

    def _draw_waves(self, near: int, far: int, index: int, scale: float) -> None:
        x, y, _ = self.limits[near]
        height = max(1, round(0.28 * scale))
        color = self.color((150, 222, 222), scale)
        for step in range(3):
            shift = (index * 37 + step * 53) % 90 - 45
            wide = (5 + (index + step) % 4 * 2.5) * scale
            left = x + (shift + 2 * math.sin(self.time + index)) * scale
            if left < self.width and left + wide > 0:
                self.screen.fill(color, (left, y - height, wide, height))

    def _get_items(self) -> List[tuple]:
        """(position, function, arguments), the furthest first"""
        race = self.race
        first, last = self.first, self.last
        items = []
        beat = int(2.5 * self.time)
        for position, name, x in self.scenery:
            if position > last:
                break
            if position > first:
                if name in ("crowd", "frog"):
                    name += str((beat + int(position)) % 2)
                nearest = NEAR_LIMITS.get(name, NEAREST)
                sprite = self.sprites[name]
                low = race.starts[SLIDE] < position < race.starts[POND] - 30
                height = -0.5 * SLIDE_DEPTH if low else 0.0
                args = sprite, position, x, height, nearest
                items.append((position, self.draw_sprite, args))
        for pad in self.pads:
            if first < pad[0] - pad[2] and pad[0] + pad[2] < last:
                items.append((pad[0] + 16, self._draw_pad, pad))
        for item in race.items[max(race.next_item - 3, 0) :]:
            if item.position > last:
                break
            if item.kind == TRAIL:
                items += self._cut_trail(item, first, last)
            elif item.position > first and not (item.done and item.kind != CAP):
                items.append((item.position, self._draw_item, (item,)))
        for rival in race.rivals:
            position = race.position + rival.gap
            if first < position < last:
                items.append((position, self._draw_rival, (rival, position)))
        items.append((race.position - 0.01, self._draw_player, ()))
        items.sort(key=lambda item: -item[0])
        return items

    def _cut_trail(self, item, first, last) -> list:
        """Under everything else: as if it was a bit further"""
        pieces = []
        start, end = max(item.position, first), min(item.position + item.length, last)
        while start < end - 1:
            stop = min(end, start + 12)
            args = item, start, stop
            pieces.append((stop + 12, self._draw_trail, args))
            start = stop
        return pieces

    def _draw_trail(self, item, start: float, end: float) -> None:
        color = TRAILS[item.variant]
        edge = mix(color, (70, 120, 160), 0.35)
        sway = [item.x + 0.8 * math.sin(place / 9) for place in (start, end)]
        for half, tint in ((2.9, edge), (2.4, color)):
            corners = [(start, sway[0] - half, 0), (start, sway[0] + half, 0)]
            corners += [(end, sway[1] + half, 0), (end, sway[1] - half, 0)]
            self.quad(corners, tint)
        middle = mix(color, WHITE, 0.55)
        corners = [(start, sway[0] - 1.5, 0), (start, sway[0] - 0.7, 0)]
        corners += [(end, sway[1] - 0.7, 0), (end, sway[1] - 1.5, 0)]
        self.quad(corners, middle)
        for side, speed in ((0.9, 2.5), (-0.1, 1.7)):  # Light running on it
            shift = (speed * self.time + start / 12 + side) % 1.0
            a = start + shift * max(end - start - 5, 0)
            x = item.x + 0.8 * math.sin(a / 9) + side
            points = [(a, x, 0), (a + 2.5, x + 0.5, 0), (a + 5, x, 0)]
            self.quad([*points, (a + 2.5, x - 0.5, 0)], WHITE)

    def _draw_pad(self, position, x, radius, large) -> None:
        """Flat round leaf on the water, sinking a bit under the snails"""
        near = self.project(position - radius, x)
        far = self.project(position + radius, x)
        middle = self.project(position, x)
        if None in (near, far, middle):
            return
        scale = middle[2]
        wide = radius * scale
        if middle[0] + wide < 0 or middle[0] - wide > self.width:
            return
        tall = (near[1] - far[1]) / 2
        center = middle[0], (near[1] + far[1]) / 2
        rect = pygame.Rect(0, 0, 2 * wide, 2 * tall)
        rect.center = center
        screen = self.screen
        ripple = 1.1 + 0.03 * math.sin(3 * self.time + position)
        ring = self.color((132, 212, 214), scale)
        pygame.draw.ellipse(screen, ring, rect.scale_by(ripple))
        for size, color in (
            (1, (40, 124, 92)),
            (0.95, (84, 180, 98)),
            (0.7, (110, 200, 108)),
        ):
            part = rect.scale_by(size)
            part.y -= 0.3 * scale
            pygame.draw.ellipse(screen, self.color(color, scale), part)
        if scale > self.focal / 110:
            vein = self.color((150, 222, 130), scale)
            width = max(1, round(0.16 * scale))
            for index in range(7):
                angle = math.tau * (index + 0.5) / 7 + position
                end = (
                    center[0] + 0.86 * wide * math.cos(angle),
                    center[1] + 0.86 * tall * math.sin(angle) - 0.3 * scale,
                )
                pygame.draw.line(screen, vein, center, end, width)

    def _draw_item(self, item) -> None:
        if item.kind == DROP:
            high = bool(item.variant)
            wave = 0.35 * math.sin(4 * self.time + item.position)
            height = (9.5 if high else 0.9) + wave
            if not high:
                self._draw_shadow(item.position, item.x, 2.6)
            name = "nectar" if high else "drop"
        elif item.kind == STONE:
            name, height = f"stone{item.variant}", -0.2
        else:
            name, height = "cap", -0.3 - 1.2 * item.done
        sprite = self.sprites[name]
        self.draw_sprite(sprite, item.position, item.x, height, 12.0)

    def _draw_shadow(self, position: float, x: float, width: float) -> None:
        place = self.project(position, x)
        if place is None or fog_step(self.focal / place[2]) > 10:
            return
        x, y, scale = place
        rect = pygame.Rect(0, 0, width * scale, 0.26 * width * scale)
        rect.center = x, y
        paths = GROUNDS[LANDS[self.race.locate(position)[0]]][2]
        color = mix(paths[0], (40, 20, 70), 0.32)
        pygame.draw.ellipse(self.screen, self.color(color, scale), rect)

    def _draw_rival(self, rival, position: float) -> None:
        place = self.project(position, rival.x)
        if place is None:
            return
        x, y, scale = place
        if scale > self.focal / 12.5:
            return
        y -= rival.height * scale
        level = round(math.log(scale) / SCALE_STEP)
        if scale > self.scale:
            level = 2 * round(level / 2)
        phase = self.crawl + 0.21 * rival.index
        if not self.race.started:
            phase = 0.4 * self.time + 0.2 * rival.index
        frame = int(phase * RIVAL_FRAMES) % RIVAL_FRAMES
        if self.looks[rival.index] > 0.25:
            frame += RIVAL_FRAMES
        image = self._resize(rival.index, frame, level)
        self._draw_shadow(position, rival.x, 7.0)
        if rival.index == BEETLE - 1:
            self._draw_rocket(x, y, scale)
        top = y - sprites.SNAIL_FEET * image.get_height()
        self.screen.blit(image, (round(x - image.get_width() / 2), round(top)))

    def _draw_rocket(self, x: float, y: float, scale: float) -> None:
        """The secret of the beetle"""
        race = self.race
        if not race.started or race.fizzled or race.finished:
            return
        flame = 1.0 + 0.3 * math.sin(40 * self.time)
        for side in (-1, 1):
            place = x + side * 2.9 * scale, y - 0.6 * scale
            for size, color in ((1.5, (255, 130, 60)), (0.9, (255, 236, 140))):
                rect = pygame.Rect(0, 0, size * scale, 1.7 * size * flame * scale)
                rect.midtop = place[0], place[1] - 0.5 * scale
                pygame.draw.ellipse(self.screen, color, rect)

    def _draw_player(self) -> None:
        race = self.race
        x, ground, scale = self.project(race.position, race.x)
        y = ground - race.height * scale
        size = 7.4 / (1 + 0.05 * race.height)
        self._draw_shadow(race.position, race.x, size)
        tilt = TILT_STEP * round(race.tilt * MAX_TILT / TILT_STEP)
        wobble = 0
        if race.bump > 0:
            wobble = round(2 * math.sin(28 * self.time)) * TILT_STEP
            tilt = min(max(tilt + wobble, -MAX_TILT), MAX_TILT)
        if race.spin > 0.5:
            image = self.spins[int(self.spin * SPIN_FRAMES), 0]
        elif race.flying:
            frame = int(9 * self.time) % FLY_FRAMES
            image = self.flights[frame, tilt]
            y += 0.25 * scale * math.sin(9 * self.time)
        else:
            image = self.crawls[int(self.crawl * CRAWL_FRAMES), tilt]
        self.place = (x, y)
        arm = pygame.Vector2(0, (0.5 - sprites.SNAIL_FEET) * SNAIL_WIDTH * scale)
        self.screen.blit(image, image.get_rect(center=arm.rotate(tilt) + (x, y)))


class SnailsScene(WorldScene):
    MUSIC = "music_snails"
    HINT = MOVE_SIDE
    HINT_Y = 0.91
    SOUNDS = (
        "boing",
        "bump",
        "combo",
        "count",
        "count_go",
        "croak",
        "flap",
        "land",
        "magic",
        "pop",
        "shimmer_win",
        "sparkle",
        "splash",
        "whistle",
        "whoosh",
        *CHIMES,
    )
    LOADING_COLOR = (150, 214, 120)

    def load(self) -> None:
        self.race = Race(self.duration)
        self.view = GardenView(self.screen, self.race)
        self.sparkles = Sparkles(self.zoom)
        self.notes = 0
        self.hinted = set()
        self.trail: List[list] = []  # Behind the snail: x, y, age
        self.smoke: List[list] = []  # x, y, size, age
        self.glows = [
            [random.random(), random.random(), random.random()] for _ in range(16)
        ]
        light = pygame.Surface((32, 32), pygame.SRCALPHA)
        for radius in range(16, 0, -1):
            alpha = int(230 * (1 - radius / 16) ** 1.5)
            pygame.draw.circle(light, (236, 250, 140, alpha), (16, 16), radius)
        self.glow = scaled(light, 1.5 * self.zoom).convert_alpha()
        self._load_podium()

    def _load_podium(self) -> None:
        zoom = self.zoom
        self.stage = sprites.create_podium(self.width, self.height).convert()
        leaf = sprites.create_curtain(round(0.62 * self.width), self.height)
        self.curtain = [compress(leaf.convert_alpha())]
        self.curtain.append(compress(pygame.transform.flip(leaf, True, False)))
        self.portraits = [
            [
                compress(scaled(sprites.create_portrait(kind, joy), size * zoom))
                for joy in (0.0, 1.0)
            ]
            for kind, size in enumerate((0.95, 0.72, 0.72, 0.72, 0.66, 0.72))
        ]
        self.riders = [
            compress(scaled(sprites.create_ladybug_front(joy), 0.8 * zoom))
            for joy in (0.0, 1.0)
        ]
        self.trophy = compress(scaled(sprites.create_trophy(), 0.95 * zoom))
        self.ants = [
            compress(scaled(sprites.create_crowd(index, 7), 1.05 * zoom))
            for index in range(2)
        ]

    def play(self, dt: float, playing: bool) -> None:
        race, motion = self.race, self.motion
        steering = 1.1 * motion.side + 0.35 * motion.lean
        energy = motion.energy if motion.hands_visible else 0.0
        crouch = motion.crouch
        for event, detail in race.update(dt, steering, energy, crouch, playing):
            self._react(event, detail)
        self.view.animate(dt)
        self.score = race.drops
        self._move_effects(dt)
        if playing:
            self._help()
            if race.podium > 0.28 * (self.duration - race.finish_time) + 2.6:
                self.win(3)

    def _help(self) -> None:
        """Each gesture is shown when it is useful"""
        race = self.race
        section, ratio = race.locate(race.position)
        if race.finished:
            self.hint_time = 0.0
            return
        if section == LAWN and ratio > 0.3 and "fly" not in self.hinted:
            self.hinted.add("fly")
            if race.flights == 0:
                self.show_hint(FLAP_HINT, 3.5)
        elif section == SLIDE and "spin" not in self.hinted:
            self.hinted.add("spin")
            self.show_hint(CROUCH, 4.0)
        elif section == NIGHT and "again" not in self.hinted:
            self.hinted.add("again")
            if race.flights < 2:
                self.show_hint(FLAP_HINT, 3.0)
        if self.hint == CROUCH and race.spinning or self.hint == FLAP_HINT and race.air:
            self.hint_time = min(self.hint_time, 0.6)

    def _react(self, event: str, detail) -> None:
        zoom = self.zoom
        x, y = self.view.place
        burst = self.particles.burst
        middle = x, y - 120 * zoom
        if event == world.LIGHT:
            play_sound("count")
        elif event == world.GO:
            play_sound("count_go")
            play_sound("whistle")
        elif event == world.CAUGHT:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
            colors = NECTAR if detail.variant else SHINE
            burst(middle, colors, 12, 480 * zoom, 9 * zoom, 0.6)
        elif event == world.DRAFTED:
            play_sound("whoosh")
        elif event == world.BUMPED:
            play_sound("bump")
            burst((x, y), [(220, 190, 150), (190, 156, 130)], 10, 320 * zoom, 9 * zoom)
        elif event == world.BROKEN:
            play_sound("pop")
            burst((x, y - 60 * zoom), [(206, 150, 90), (240, 210, 160)], 22, 620 * zoom)
        elif event == world.TOOK_OFF:
            play_sound("flap")
        elif event == world.BOUNCED:
            play_sound("boing")
            burst((x, y), [(255, 170, 90), WHITE], 14, 420 * zoom, 9 * zoom)
        elif event == world.TOUCHED_DOWN:
            play_sound("land")
        elif event == world.SPUN:
            play_sound("whoosh")
        elif event == world.LAUNCHED:
            play_sound("whistle")
            play_sound("magic")
            self._shine(middle, 30)
        elif event == world.SPLASHED:
            play_sound("splash")
            count = 60 if detail else 18
            burst((x, y), SHINE, count, 760 * zoom, 12 * zoom, 0.9)
        elif event == world.OVERTOOK:
            play_sound("combo")
            self._shine(middle, 12)
        elif event == world.ENTERED:
            if detail == NIGHT:
                play_sound("magic")
            elif detail == POND:
                play_sound("croak")
        elif event == world.FIZZLED:
            play_sound("pop")
            self._fizzle()
        elif event == world.FINISHED:
            play_sound("combo")
            play_sound("sparkle")
            self._shine((self.width / 2, 0.4 * self.height), 40)
        elif event == world.PODIUM:
            play_sound("whoosh")

    def _shine(self, place, count: int) -> None:
        for _ in range(count):
            self.sparkles.add(*place, 620)

    def _fizzle(self) -> None:
        rival = self.race.rivals[-1]
        place = self.view.project(self.race.position + rival.gap, rival.x)
        if place:
            for _ in range(12):
                x = place[0] + random.uniform(-3, 3) * place[2]
                y = place[1] - random.uniform(0, 5) * place[2]
                size = random.uniform(1.2, 2.6) * place[2]
                self.smoke.append([x, y, size, random.uniform(-0.3, 0.0)])

    def _move_effects(self, dt: float) -> None:
        self.sparkles.update(dt)
        for puff in self.smoke:
            puff[1] -= 90 * self.zoom * dt
            puff[3] += dt
        self.smoke = [puff for puff in self.smoke if puff[3] < 1.0]
        race = self.race
        fast = race.drafting or race.boost > 0 or race.spin > 0.5
        if fast and random.random() < 26 * dt:
            x, y = self.view.place
            self.sparkles.add(x + random.uniform(-90, 90) * self.zoom, y, 190)
        for glow in self.glows:
            glow[0] = (glow[0] + 0.03 * math.sin(self.time + 9 * glow[2]) * dt) % 1.0
            glow[1] = (glow[1] + (0.05 + 0.002 * race.speed) * dt) % 1.0

    def draw_world(self) -> None:
        race = self.race
        cover = ease(race.podium / 0.55)
        if race.podium < 0.6:
            self.view.draw()
            self._draw_night()
            self._draw_speed()
            if race.time < world.LIGHTS + 1.0:
                self._draw_lights()
            for x, y, size, age in self.smoke:
                if age > 0:
                    grey = 120 + int(90 * age)
                    color = (grey, grey, grey + 12)
                    radius = size * (0.6 + 0.6 * age) * (1 - age**3)
                    pygame.draw.circle(self.screen, color, (x, y), radius)
            self.sparkles.draw(self.screen)
        else:
            cover = 1 - ease((race.podium - 0.95) / 0.7)
            self._draw_podium()
        if 0 < cover:
            width = self.curtain[0].get_width()
            self.screen.blit(self.curtain[0], ((cover - 1) * width, 0))
            self.screen.blit(self.curtain[1], (self.width - cover * width, 0))

    def _draw_night(self) -> None:
        if self.race.section != NIGHT:
            return
        for x, y, phase in self.glows:  # Fireflies
            if math.sin(2.5 * self.time + 20 * phase) > -0.4:
                place = x * self.width, (0.2 + 0.7 * y) * self.height
                self.screen.blit(self.glow, self.glow.get_rect(center=place))

    def _draw_speed(self) -> None:
        """Lines of wind"""
        race = self.race
        power = min(max((race.speed - 62) / 50, 0.0), 1.0)
        if power <= 0.05:
            return
        center = pygame.Vector2(self.width / 2, 0.42 * self.height)
        for index in range(22):
            phase = (1.9 * self.time + 0.618 * index) % 1.0
            way = pygame.Vector2(1, 0).rotate(360 * index / 22 + 7 * math.sin(index))
            way.y *= 1.5
            start = (0.36 + 0.4 * phase) * self.width
            length = (0.04 + 0.16 * phase) * self.width * power
            ends = center + start * way, center + (start + length) * way
            width = max(1, round(6 * phase * power * self.zoom))
            pygame.draw.line(self.screen, WHITE, *ends, width)

    def _draw_lights(self) -> None:
        """Three berries on a branch: then they are all lit, and go"""
        race, zoom = self.race, self.zoom
        away = ease((race.time - world.LIGHTS - 0.35) / 0.6)
        y = (210 - 420 * away) * zoom
        middle = self.width / 2
        branch = pygame.Rect(0, 0, 440 * zoom, 22 * zoom)
        branch.center = middle, y - 62 * zoom
        pygame.draw.rect(self.screen, (66, 40, 66), branch.inflate(8, 8), 0, 14)
        pygame.draw.rect(self.screen, (150, 104, 82), branch, 0, 11)
        for index in range(3):
            lit = race.lights > index
            image = self.view.berries[lit]
            swing = 4 * math.sin(5 * self.time + index) * zoom
            center = middle + (index - 1) * 140 * zoom + swing, y
            self.screen.blit(image, image.get_rect(center=center))

    def _draw_podium(self) -> None:
        """Everybody is happy"""
        zoom, time = self.zoom, self.time
        self.screen.blit(self.stage, (0, 0))
        beat = int(3 * time)

        def put(image, x, y, hop=0.0) -> None:
            jump = 24 * hop * abs(math.sin(4.2 * time + 9 * x)) * zoom
            place = x * self.width, y * self.height - jump
            self.screen.blit(image, image.get_rect(midbottom=place))

        for index in range(2):
            put(self.ants[(beat + index) % 2], 0.17 + 0.66 * index, 0.685)
        for kind, x, y in ((1, 0.19, 0.772), (5, 0.81, 0.79)):
            put(self.portraits[kind][(beat + kind) % 2], x, y, 0.6)
        put(self.portraits[PLAYER][beat % 2], 0.5, 0.717, 0.3)
        put(self.riders[beat % 2], 0.545, 0.475, 1.0)
        for kind, x in ((2, 0.17), (4, 0.5), (3, 0.83)):
            put(self.portraits[kind][(beat + kind) % 2], x, 0.995, 0.5)
        lift = ease((self.race.podium - 1.0) / 1.2)
        y = -0.1 + 0.405 * lift + 0.006 * math.sin(3 * time)
        center = self.width / 2, (y - 0.075) * self.height
        for index in range(12):  # Rays behind the trophy
            turn = 30 * index + 20 * time
            size = (190 + 18 * math.sin(4 * time + index)) * zoom
            a = pygame.Vector2(size, 0).rotate(turn - 5)
            b = pygame.Vector2(size, 0).rotate(turn + 5)
            pygame.draw.polygon(
                self.screen, (255, 232, 150), (center, center + a, center + b)
            )
        put(self.trophy, 0.5, y + 0.035)

    def autopilot(self, body: FakeBody) -> None:
        race = self.race
        goal = race.next_goal(70)
        body.side = min(max(goal.x / MAX_X / 1.1, -1.0), 1.0) if goal else 0.0
        stones = [
            item.position - race.position
            for item in race.items[race.next_item :]
            if item.kind == STONE and abs(item.x - race.x) < 4.5
        ]
        near = any(5 < ahead < 0.8 * race.speed for ahead in stones)
        body.crouch = 0.9 if race.section == SLIDE and race.speed > 50 else 0.0
        if race.section > CRAWL and near and not body.crouch:
            body.flap(self.time, 0.6)
        else:
            body.hands = DOWN

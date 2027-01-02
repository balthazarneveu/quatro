"""A rooster climbs on the barn, wakes up the whole farm, and raises the sleepy sun."""

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import rooster_world as world
from quatro.games.rooster_world import NUM_PERCHES, Farm, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import rooster_sprites as sprites
from quatro.graphics.animation.rooster_sprites import (
    ASLEEP,
    AWAKE,
    CAT,
    CHEERING,
    CHICKS,
    COW,
    DOG,
    DONKEY,
    OWL,
    PIG,
    ROOF_TOP,
    SHEEP,
    WING_LEVELS,
)
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, FLAP
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
GROUND = 1000  # On the screen at the beginning, for 1280 lines
ABOVE = 240  # The rooster stays there, above the line of the ground
LAST_VIEW = ROOF_TOP + 75  # Height of the camera in front of the valley
PERCHES = (  # x, height
    (236, 30),
    (96, 168),
    (478, 424),
    (112, 568),
    (446, 792),
    (130, 1098),
    (424, 1302),
    (500, 1590),
    (360, ROOF_TOP + 128),
)
# Who sleeps next to each perch: animal, x, height, size. Behind a window or not
SLEEPERS: Dict[int, tuple] = {
    1: ((PIG, 300, 2, 0.86, False), (DOG, 560, -30, 0.86, False)),
    2: ((SHEEP, 622, 398, 0.84, False),),
    3: ((CHICKS, 232, 560, 0.8, False),),
    4: ((COW, 592, 760, 1.0, True),),
    5: ((CAT, 318, 1200, 0.72, False),),
    6: ((DONKEY, 566, 1280, 1.05, True),),
    7: ((OWL, 640, 1586, 0.8, False),),
}
# On the roof: animal, x, height compared to the ridge
CHOIR = (
    (DONKEY, 232, -2),
    (COW, 488, -2),
    (SHEEP, 142, -6),
    (PIG, 578, -6),
    (CAT, 52, -10),
    (DOG, 668, -10),
    (CHICKS, 196, -112),
    (OWL, 560, -112),
)
CHOIR_SIZE = 0.78
HORIZON, LOW_HORIZON = 620, 470  # On the screen: at the end, at the beginning
SUN_LOW, SUN_HIGH = 742, 318
SKY_SCALE, SKY_ROWS = 4, 232
LEVELS = 24  # Of light, for the sprites
CROW_TIME = 1.0  # seconds, with an open beak
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = ((255, 236, 140), (255, 206, 80), (255, 255, 230))
FEATHERS = ((226, 112, 58), (255, 200, 72), (44, 128, 128))


class RoosterScene(WorldScene):
    MUSIC = "music_rooster"
    HINT = FLAP
    SOUNDS = ("crow", "flap", "pop", "land", "magic", "sparkle", "whoosh", "boing")
    SOUNDS += ("shimmer_win", "combo", *CHIMES)
    LOADING_COLOR = (26, 32, 92)

    def load(self) -> None:
        self.farm = Farm(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.camera = 0.0  # Height
        self.wings, self.beat = 0.1, 0.0
        self.crow_time = CROW_TIME  # Since the last crow
        self.loud = False
        self.cheer = 9.0  # Since the last stroke
        self.woken: Dict[int, float] = {}  # Time since the awakening of the animals
        self.feathers: List[list] = []  # x, height, vx, vy, turn, life, color
        self.waves: List[list] = []  # x, height, age, size
        self.cap: Optional[float] = None  # Time since the nightcap of the sun left
        self.idle = 0.0
        self.random = random.Random(5)
        self._load_farm()
        self._load_sky()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_farm(self) -> None:
        zoom = self.zoom
        self.rooster = {
            (wing, singing): scaled(
                sprites.create_rooster(wing / (WING_LEVELS - 1), singing), 0.8 * zoom
            )
            for wing in range(WING_LEVELS)
            for singing in (False, True)
        }
        self.animals = {}
        sizes = {kind: s for all in SLEEPERS.values() for kind, _, _, s, _ in all}
        for kind, size in sizes.items():
            for mood in (ASLEEP, AWAKE, CHEERING):
                image = sprites.create_animal(kind, mood)
                self.animals[kind, mood] = scaled(image, size * zoom)
                small = scaled(image, CHOIR_SIZE * zoom)
                self.animals[kind, mood, "roof"] = small
        night = mix(sprites.blend(sprites.LIGHTS, 0.0), (255, 236, 210), 0.14)
        self.barn = compress(scaled(sprites.tinted(sprites.create_barn(), night), zoom))
        roof = scaled(sprites.create_roof(), zoom)
        # The opaque parts are much faster to draw
        self.roof = self._split(roof, 40 * zoom)
        self.pole = scaled(sprites.create_pole(), zoom)
        valley = scaled(sprites.create_valley(), zoom)
        self.valley = self._split(valley, 300 * zoom)
        self.letters = [self._scale(sprites.create_letter_z(s)) for s in (26, 36, 48)]
        self.plumes = [
            [
                pygame.transform.rotozoom(sprites.create_feather(c), 45 * k, zoom)
                for k in range(8)
            ]
            for c in FEATHERS
        ]
        glow = pygame.Surface((64, 64), pygame.SRCALPHA)
        for radius in range(32, 0, -1):
            alpha = int(150 * (1 - radius / 32) ** 2)
            pygame.draw.circle(glow, (255, 206, 120, alpha), (32, 32), radius)
        self.glow = glow
        self.halo = pygame.transform.smoothscale(glow, [round(440 * zoom)] * 2)
        self.lights = sprites.window_lights()
        self._lit: Dict[object, Tuple[int, pygame.Surface]] = {}

    @staticmethod
    def _split(image: pygame.Surface, row: float) -> Tuple[pygame.Surface, ...]:
        """Top with an alpha channel, opaque bottom"""
        width, height = image.get_size()
        row = round(row)
        top = image.subsurface((0, 0, width, row)).copy()
        return top, image.subsurface((0, row, width, height - row)).convert()

    def _draw_split(self, parts: Tuple[pygame.Surface, ...], y: int) -> None:
        top, bottom = parts
        self.screen.blit(self._light(top), (0, y))
        self.screen.blit(self._light(bottom), (0, y + top.get_height()))

    def _load_sky(self) -> None:
        zoom = self.zoom
        self.suns = [
            self._scale(sprites.create_sun(mood)) for mood in range(sprites.SUN_MOODS)
        ]
        self.sun_cap = scaled(sprites.create_sun_cap(), zoom)
        self.moon = self._scale(sprites.create_moon())
        self.clouds = [scaled(sprites.create_cloud(seed), zoom) for seed in range(3)]
        self.birds = [self._scale(sprites.create_bird(up)) for up in (False, True)]
        self.star_images = [self._scale(sprites.create_star(s)) for s in (9, 14, 20)]
        rng = random.Random(12)
        self.star_places = [
            (
                rng.uniform(0, 1),
                rng.uniform(0, 0.46),
                rng.random(),
                rng.choice((0, 0, 0, 1, 2)),
            )
            for _ in range(95)
        ]
        size = self.width // SKY_SCALE + 1, round(SKY_ROWS * zoom)
        self.small_sky = pygame.Surface(size).convert()
        # Glow of the sun, in the small sky
        self.sun_glows = []
        for radius, strength in ((120, 0.55), (70, 0.5)):
            radius = max(2, round(radius * zoom))
            image = pygame.Surface((2 * radius, 2 * radius))
            for step in range(radius, 0, -1):
                light = strength * (1 - step / radius) ** 2
                color = [int(c * light) for c in (255, 190, 110)]
                pygame.draw.circle(image, color, (radius, radius), step)
            self.sun_glows.append(image)
        self.sky = pygame.Surface((size[0] * SKY_SCALE, size[1] * SKY_SCALE)).convert()
        self.sky_time = -1.0

    # Game

    def play(self, dt: float, playing: bool) -> None:
        farm, motion = self.farm, self.motion
        hands = [hand.y for hand in motion.hands if hand is not None]
        height = sum(hands) / len(hands) if hands else None
        flapping = motion.flapped or motion.energy > 0.42
        for event, detail in farm.update(dt, flapping, height, playing):
            self._react(event, detail)
        self._move_camera(dt)
        self._move_wings(dt, height if playing else None)
        self.crow_time += dt
        self.cheer += dt
        for kind in self.woken:
            self.woken[kind] += dt
        if self.cap is not None:
            self.cap += dt
        elif farm.sun > 0.62:
            self.cap = 0.0
            play_sound("pop")
        self._move_small_things(dt)
        if playing:
            self._help(dt)
            self.score = farm.perch + farm.strokes
            if farm.finished:
                self.win(3 if farm.hops >= 4 or farm.strokes >= 6 else 2)

    def _help(self, dt: float) -> None:
        farm, motion = self.farm, self.motion
        self.idle = 0.0 if motion.energy > 0.25 else self.idle + dt
        if farm.sunrise is not None:
            return
        if farm.raising:
            if farm.strokes < 2 or self.idle > 3.5:
                self.show_hint(ARMS_UP, 0.4)
        elif farm.perch < NUM_PERCHES and self.idle > 5:
            self.show_hint(FLAP, 0.4)

    def _move_camera(self, dt: float) -> None:
        target = min(max(0.0, self._place_rooster().y - ABOVE), 1420.0)
        self.camera += (target - self.camera) * min(1.0, 3.5 * dt)
        if self.farm.top_time is not None:
            start = getattr(self, "last_camera", self.camera)
            self.last_camera = start
            self.camera = start + (LAST_VIEW - start) * self.farm.view

    def _move_wings(self, dt: float, height: Optional[float]) -> None:
        """Like the arms of the child"""
        farm = self.farm
        self.beat += dt
        target = 0.08 + 0.05 * math.sin(2 * self.time)
        if farm.hop is not None:
            target = 0.55 + 0.45 * math.cos(math.tau * self.beat / 0.3)
        elif farm.sunrise is not None:
            target = 0.75 + 0.25 * math.sin(7 * self.time)
        elif height is not None and (farm.raising or self.motion.energy > 0.2):
            target = min(max((0.9 - height) / 1.9, 0.0), 1.0)
        elif self.crow_time < CROW_TIME:
            target = 0.6
        self.wings += (target - self.wings) * min(1.0, dt / 0.07)

    def _crow(self, loud: bool) -> None:
        self.crow_time, self.loud = 0.0, loud
        place = self._place_rooster()
        self.waves.append([place.x, place.y + 130, 0.0, 1.5 if loud else 1.0])
        play_sound("crow")

    def _react(self, event: str, detail: int) -> None:
        zoom = self.zoom
        place = self._place_rooster()
        x, y = self._to_screen(place.x, place.y + 90)
        if event == world.HOPPED:
            play_sound("flap")
            self._drop_feathers(place.x, place.y + 80, 5)
        elif event == world.LANDED:
            play_sound("land")
            self._drop_feathers(place.x, place.y + 40, 3)
            self._crow(self.motion.arms_up)
            for index, sleeper in enumerate(SLEEPERS.get(detail, ())):
                self.woken[sleeper[0]] = -0.55 - 0.4 * index
            if detail == NUM_PERCHES:
                play_sound("magic")
        elif event == world.RAISED:
            self.cheer = 0.0
            note = min(int(5 * self.farm.sun), 4)
            play_sound(CHIMES[note])
            if detail % 4 == 1:
                self._crow(True)
            else:
                self.crow_time = CROW_TIME - 0.45
                self.waves.append([place.x, place.y + 130, 0.0, 1.2])
            self.particles.burst((x, y), GOLD, 9, 420 * zoom, 8 * zoom, 0.6)
        elif event == world.LOWERED:
            play_sound("flap")
        elif event == world.SUNRISE:
            self._crow(True)
            play_sound("magic")
            play_sound("combo")
            sun = self._place_sun()
            for step in range(40):
                edge = sun + Vector(200 * zoom, 0).rotate(9 * step)
                self.sparkles.add(*edge, 420)
            self.particles.burst(sun, GOLD, 60, 1000 * zoom, 13 * zoom, 1.3)

    def _drop_feathers(self, x: float, height: float, count: int) -> None:
        for _ in range(count):
            speed = random.uniform(-150, 150), random.uniform(-20, 170)
            turn = random.uniform(0, 8)
            color = random.randrange(len(FEATHERS))
            self.feathers.append([x, height, *speed, turn, 1.6, color])

    def _move_small_things(self, dt: float) -> None:
        for feather in self.feathers:
            feather[0] += (feather[2] + 60 * math.sin(4 * self.time + feather[4])) * dt
            feather[1] += feather[3] * dt
            feather[3] = max(feather[3] - 320 * dt, -75)
            feather[4] += 3 * dt
            feather[5] -= dt
        self.feathers = [f for f in self.feathers if f[5] > 0]
        for wave in self.waves:
            wave[2] += dt
        self.waves = [wave for wave in self.waves if wave[2] < 1.0]
        self.sparkles.update(dt)

    # Places

    def _place_rooster(self) -> Vector:
        """x and height of its feet"""
        farm = self.farm
        place = Vector(PERCHES[farm.perch])
        if farm.hop is None:
            return place
        ratio = min(farm.hop / world.HOP, 1.0)
        next_place = Vector(PERCHES[farm.perch + 1])
        smooth = ease(ratio)
        x = place.x + (next_place.x - place.x) * smooth
        rise = ease(ratio, 0.0, 0.85)
        arc = 130 * math.sin(math.pi * ratio)
        return Vector(x, place.y + (next_place.y - place.y) * rise + arc)

    def _to_screen(self, x: float, height: float) -> Vector:
        return Vector(x, GROUND - height + self.camera) * self.zoom

    @property
    def dawn(self) -> float:
        """Light of the sky"""
        return 0.05 + 0.95 * self.farm.sun

    @property
    def horizon(self) -> float:
        ratio = min(self.camera / LAST_VIEW, 1.0)
        return LOW_HORIZON + (HORIZON - LOW_HORIZON) * ratio

    def _place_sun(self) -> Vector:
        farm = self.farm
        pulse = math.exp(-5 * self.cheer) * math.sin(18 * self.cheer)
        y = SUN_LOW + (SUN_HIGH - SUN_LOW) * farm.sun - 16 * pulse
        y += 330 * (1 - farm.view) + 4 * math.sin(1.4 * self.time)
        return Vector(360, y) * self.zoom

    # Drawing

    def _light(self, image: pygame.Surface) -> pygame.Surface:
        """Same image in the light of this moment"""
        level = round(self.dawn * LEVELS)
        known = self._lit.get(id(image))
        if known is None or (known[0] != level and self.relit < 50000):
            # Not everything in the same frame
            self.relit += image.get_width() * image.get_height()
            color = sprites.blend(sprites.LIGHTS, level / LEVELS)
            known = level, sprites.tinted(image, color)
            self._lit[id(image)] = known
        return known[1]

    def _warm(self, image: pygame.Surface, strength: float) -> pygame.Surface:
        """In the night, close to a lamp"""
        key = id(image), strength
        if key not in self._lit:
            night = sprites.blend(sprites.LIGHTS, 0.0)
            color = mix(night, (250, 232, 226), strength)
            self._lit[key] = 0, sprites.tinted(image, color)
        return self._lit[key][1]

    def _blit(self, image, place, anchor: float = 0.5) -> None:
        """anchor: 1 = place is at the bottom of the image"""
        width, height = image.get_size()
        corner = round(place[0] - width / 2), round(place[1] - anchor * height)
        self.screen.blit(image, corner)

    def draw_world(self) -> None:
        self.relit = 0  # Pixels
        self._draw_sky()
        self._draw_sun()
        self._draw_valley()
        if self.camera < 1950:
            self._draw_sleepers(True)
            self.screen.blit(self.barn, (0, self._top(sprites.ROOF_LOW + 40)))
        if self.camera > 500:
            self._draw_split(self.roof, self._top(ROOF_TOP + 20))
        if self.camera < 1950:
            self._draw_sleepers(False)
        self._draw_choir()
        self._draw_waves()
        if self.dawn < 0.4:  # Lamp
            place = self._place_rooster()
            self._blit(self.halo, self._to_screen(place.x, place.y + 90))
        self._draw_rooster()
        for x, height, _, _, turn, life, color in self.feathers:
            image = self.plumes[color][int(turn) % 8]
            if life > 0.3 or int(20 * life) % 2:
                self._blit(image, self._to_screen(x, height))
        self.sparkles.draw(self.screen)

    def _top(self, height: float) -> int:
        """Line of the screen at this height"""
        return round((GROUND - height + self.camera) * self.zoom)

    def _draw_sky(self) -> None:
        dawn, zoom = self.dawn, self.zoom
        small, rows = self.small_sky, self.small_sky.get_height()
        party = self.farm.party
        sun = self._place_sun()
        # 20 times per second are enough
        if abs(self.time - self.sky_time) > 0.05:
            self.sky_time = self.time
            top, middle, low = sprites.sky_colors(dawn)
            end = max(1.0, self.horizon * zoom / SKY_SCALE)
            for row in range(rows):
                ratio = min(row / end, 1.0)
                if ratio < 0.5:
                    color = mix(top, middle, 2 * ratio)
                else:
                    color = mix(middle, low, 2 * ratio - 1)
                pygame.draw.line(small, color, (0, row), (small.get_width(), row))
            center = sun / SKY_SCALE
            if dawn > 0.3:
                self._draw_rays(small, center, dawn, party, low)
                small.blit(pygame.transform.box_blur(small, 1), (0, 0))
            if self.farm.view > 0.3:
                add = pygame.BLEND_RGB_ADD
                for index, image in enumerate(self.sun_glows):
                    if index == 0 or dawn > 0.25:
                        small.blit(image, image.get_rect(center=center), None, add)
            pygame.transform.smoothscale(small, self.sky.get_size(), self.sky)
        self.screen.blit(self.sky, (0, 0))
        self._draw_stars(dawn)
        drift = 11 * self.time
        color = mix((150, 130, 200), (255, 250, 244), ease(dawn, 0.2, 0.9))
        if dawn > 0.12:
            for index, (x, y) in enumerate(((40, 300), (420, 210), (700, 400))):
                image = self._cloud(index, color, ease(dawn, 0.12, 0.5))
                place = (x + (1 + 0.3 * index) * drift) % 1080 - 180
                self._blit(image, (place * zoom, (y - 40 * dawn) * zoom))

    def _cloud(self, index: int, color, strength: float) -> pygame.Surface:
        key = -1 - index
        level = round(LEVELS * self.dawn)
        known = self._lit.get(key)
        if known is None or known[0] != level:
            image = self.clouds[index].copy()
            multiply = pygame.BLEND_RGBA_MULT
            image.fill((*color, int(190 * strength)), special_flags=multiply)
            known = self._lit[key] = level, image
        return known[1]

    def _draw_rays(self, small, center, dawn, party, low) -> None:
        """Large soft rays, turning slowly. Much larger at the end"""
        burst = ease(party, 0.0, 0.7) if self.farm.sunrise is not None else 0.0
        strength = 0.3 * ease(dawn, 0.3, 0.9) + 0.35 * burst
        light = mix(low, (255, 250, 200), 0.6)
        reach = (110 + 90 * dawn + 260 * burst) * self.zoom
        layers = ((1.0, 0.5), (0.72, 1.0))
        for size, part in layers:
            color = mix(sprites.sky_colors(dawn)[1], light, strength * part)
            for index in range(12):
                turn = 30 * index + 9 * self.time
                points = [center] + [
                    center + Vector(size * reach, 0).rotate(turn + side)
                    for side in (-6.5, 6.5)
                ]
                pygame.draw.polygon(small, color, points)

    def _draw_stars(self, dawn: float) -> None:
        visible = 1 - ease(dawn, 0.1, 0.6)
        if visible <= 0:
            return
        shift = (self.horizon - LOW_HORIZON) * self.zoom * 0.7
        for x, y, phase, size in self.star_places:
            light = 0.62 + 0.38 * math.sin(2.1 * self.time + 9 * phase)
            if phase < visible and light > 0.34:
                place = x * self.width, y * self.height + shift * (y + 0.2)
                self._blit(self.star_images[size], place)
        y = 150 + 520 * ease(dawn, 0.12, 0.6)
        if y < 660:
            self._blit(self.moon, Vector(590, y) * self.zoom)

    def _sun_mood(self) -> int:
        farm = self.farm
        if farm.sunrise is not None:
            return 4
        for mood, limit in ((3, 0.62), (2, 0.4), (1, 0.14)):
            if farm.sun > limit:
                # Falls asleep again from time to time
                blink = self.time % 2.7 < 0.16 and mood == 3
                return 4 if blink else mood
        return 0

    def _draw_sun(self) -> None:
        farm, zoom = self.farm, self.zoom
        if farm.view <= 0:
            return
        place = self._place_sun()
        if farm.party:
            beat = 1 + 0.05 * math.sin(7 * self.time)
            for index in range(16):  # Flames
                turn = 22.5 * index - 20 * self.time
                size = 62 if index % 2 else 38
                size *= ease(farm.party, 0, 0.5) * beat
                base = (sprites.SUN_RADIUS - 6) * zoom
                points = [
                    place + Vector(base, 0).rotate(turn - 9),
                    place + Vector(base + size * zoom, 0).rotate(turn),
                    place + Vector(base, 0).rotate(turn + 9),
                ]
                pygame.draw.polygon(self.screen, (255, 214, 84), points)
        self._blit(self.suns[self._sun_mood()], place)
        if farm.sun < 0.14:
            self._draw_letters(place.x + 150 * zoom, place.y - 150 * zoom, 1.3)
        if self.cap is not None and self.cap < 2.5:
            time = self.cap
            x = place.x + (40 + 190 * time) * zoom
            y = place.y + (-190 - 330 * time + 420 * time * time) * zoom
            angle = -45 * round(3 * time)
            self._blit(pygame.transform.rotate(self.sun_cap, angle), (x, y))

    def _draw_valley(self) -> None:
        zoom, dawn = self.zoom, self.dawn
        top = round((self.horizon - sprites.VALLEY_TOP) * zoom)
        clip = self.screen.get_clip()
        if self.camera >= 1950:  # Hidden by the roof. Before: seen next to the barn
            self.screen.set_clip((0, 0, self.width, self._top(ROOF_TOP - 30)))
        self._draw_split(self.valley, top)
        bottom = top + sum(part.get_height() for part in self.valley)
        if bottom < self.height:
            meadow = self._light(self.valley[1]).get_at(
                (2, self.valley[1].get_height() - 2)
            )
            self.screen.fill(meadow, (0, bottom, self.width, self.height))
        self.screen.set_clip(clip)
        if dawn < 0.72:  # Windows
            for x, y in self.lights:
                rect = pygame.Rect(0, 0, 8 * zoom, 10 * zoom)
                rect.center = x * zoom, top + y * zoom
                pygame.draw.rect(self.screen, (255, 214, 120), rect)
        if dawn > 0.66:
            for index in range(5):
                x = (60 * self.time + 130 * index) % 900 - 80
                y = 560 + 22 * math.sin(1.3 * self.time + index) - 24 * (index % 3)
                image = self.birds[int(6 * self.time + index) % 2]
                self._blit(image, Vector(x, y) * zoom)

    def _draw_letters(self, x: float, y: float, size: float = 1.0) -> None:
        for index, image in enumerate(self.letters):
            rise = (0.45 * self.time + index / 3) % 1.0
            step = min(int(3 * rise), 2)
            place = x + (20 * math.sin(5 * rise) + 42 * rise) * size * self.zoom
            image = self.letters[step]
            self._blit(image, (place, y - 105 * rise * size * self.zoom))

    def _draw_sleepers(self, behind: bool) -> None:
        for sleepers in SLEEPERS.values():
            for kind, x, height, _, window in sleepers:
                place = self._to_screen(x, height)
                if not -60 < place.y < self.height + 260 * self.zoom:
                    continue
                age = self.woken.get(kind, -1.0)
                if self.farm.view > 0:
                    continue  # On their way to the roof
                if age < 0:
                    mood, hop = ASLEEP, 3 * math.sin(1.6 * self.time + kind)
                elif age < 0.5:  # Jumps with surprise
                    mood, hop = AWAKE, 300 * age * (0.5 - age) / 0.25
                else:
                    mood, hop = CHEERING, 26 * abs(math.sin(5 * age))
                    if age % 3 > 1.7:
                        mood, hop = AWAKE, 0
                if kind == OWL and mood == AWAKE:
                    mood = ASLEEP  # Looks at them with its large eyes
                if window != behind:
                    continue
                if window:
                    self._draw_window(x, height)
                place.y -= hop * self.zoom
                image = self._warm(self.animals[kind, mood], 0.45 if age < 0 else 0.8)
                down = 0.5 + sprites.ANIMAL_FEET / sprites.ANIMAL_SIZE[1]
                self._blit(image, place, down)
                if age < 0 and kind != OWL:
                    top = place.y - 0.78 * image.get_height()
                    self._draw_letters(place.x + 50 * self.zoom, top)

    def _draw_window(self, x: float, height: float) -> None:
        """Warm light behind the animal: this part of the barn is a hole"""
        size = Vector(290, 330) * self.zoom
        rect = pygame.Rect((0, 0), size)
        rect.midbottom = self._to_screen(x - 30, height - 10)
        pygame.draw.rect(self.screen, (226, 168, 98), rect)
        self._blit(self.halo, rect.center)

    def _draw_choir(self) -> None:
        """All the animals come on the roof"""
        farm = self.farm
        if farm.top_time is None:
            return
        age = farm.time - farm.top_time
        for index, (kind, x, dy) in enumerate(CHOIR):
            arrival = ease(age, 0.5 + 0.16 * index, 1.0 + 0.16 * index)
            if arrival <= 0:
                continue
            wave = self.cheer - 0.05 * index
            mood, hop = AWAKE, 0.0
            if 0 <= wave < 0.55:
                mood, hop = CHEERING, 190 * wave * (0.55 - wave) / 0.3
            elif farm.sunrise is not None:
                mood, hop = CHEERING, 34 * abs(math.sin(6 * self.time + index))
            if kind == OWL:  # Time to go to bed
                late = self.dawn > 0.66
                mood = AWAKE if late else ASLEEP if mood == AWAKE else mood
                hop = 0 if late else hop
            height = (
                ROOF_TOP + dy - 260 * (1 - arrival) + 60 * math.sin(math.pi * arrival)
            )
            place = self._to_screen(x, height)
            place.y -= hop * self.zoom
            image = self._light(self.animals[kind, mood, "roof"])
            down = 0.5 + sprites.ANIMAL_FEET / sprites.ANIMAL_SIZE[1]
            self._blit(image, place, down)
            if kind == OWL and mood == AWAKE:
                self._draw_letters(place.x + 40 * self.zoom, place.y - 130 * self.zoom)

    def _draw_waves(self) -> None:
        """Voice of the rooster"""
        zoom = self.zoom
        for x, height, age, size in self.waves:
            center = self._to_screen(x, height)
            for step in range(3):
                ratio = (age - 0.14 * step) / 0.72
                if not 0 < ratio < 1:
                    continue
                radius = (50 + 250 * ratio) * size * zoom
                width = max(1, round(9 * (1 - ratio) * zoom))
                rect = pygame.Rect(0, 0, 2 * radius, 2 * radius)
                rect.center = center
                color = (255, 240, 170)
                for start in (-0.7, math.pi - 0.7):
                    pygame.draw.arc(self.screen, color, rect, start, start + 1.4, width)

    def _draw_rooster(self) -> None:
        farm = self.farm
        place = self._place_rooster()
        if self.camera > 900:
            pole = self._light(self.pole)
            self._blit(pole, self._to_screen(360, ROOF_TOP + 66))
        singing = self.crow_time < CROW_TIME or farm.sunrise is not None
        wing = round(self.wings * (WING_LEVELS - 1))
        image = self.rooster[min(max(wing, 0), WING_LEVELS - 1), singing]
        # Brighter than the night: the hero must be seen
        image = self._warm(image, 1.0) if self.dawn < 0.7 else self._light(image)
        hop = 14 * abs(math.sin(6 * self.time)) if farm.sunrise is not None else 0
        at = self._to_screen(place.x, place.y + hop)
        down = 0.5 + sprites.ROOSTER_FEET / sprites.ROOSTER_SIZE[1]
        self._blit(image, at, down)

    def autopilot(self, body: FakeBody) -> None:
        farm = self.farm
        if farm.perch < NUM_PERCHES:
            body.flap(self.time)
        elif farm.raising:
            body.hands = UP if self.time % 1.3 < 0.65 else DOWN
        else:
            body.hands = DOWN

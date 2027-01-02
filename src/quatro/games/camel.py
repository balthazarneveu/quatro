"""A haughty camel slides down the dunes with its friends, from the sunrise to the moon"""

import math
import random
from functools import partial
from typing import List, Optional

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import camel_world as world
from quatro.games.camel_world import Caravan, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import camel_sprites as sprites
from quatro.graphics.animation.camel_sprites import (
    CHEW,
    DRINK,
    FLY,
    HAPPY,
    HAUGHTY,
    HUMPS,
    PHASES,
    SHUT,
    SIT,
    SURPRISED,
)
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, CROUCH, LEAN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import remember

Vector = pygame.Vector2
BASE = 925  # Ground of the hollows on the screen, for 1280 lines
FOLLOW = 0.62  # How much the camera goes up with the camel
PLAYER_X = 285
SKY = 960  # Height of the image
STRIP = 960  # Width of the images which are repeated
SIZE = 0.92  # Of the camel
ANGLE = 4  # degrees between two images
MIST = (255, 224, 184)
CHIMES = tuple(f"chime_{index}" for index in range(5))
ROCKS = ((430, 620, 3, True), (250, 560, 5, False), (330, 470, 8, False))
ROCKS += ((520, 760, 12, True),)
ROCK_FAR, ROCK_STEP = 0.55, 370  # Speed relative to the ground, distance
PALACE_FAR = 0.28
NIGHT_BLUE = (16, 18, 58)
RIDGE_Y, RIDGE_SCROLL = 640, 940
MOON = (400, 520)
NIGHT_LINE = (  # Distance to the camel, size. Baby, fennec, tortoise
    (-190, 0),
    (-280, 1),
    (-345, 2),
)


class CamelScene(WorldScene):
    MUSIC = "music_camel"
    HINT = LEAN
    HINT_Y = 0.9
    SOUNDS = (
        "boing",
        "bubble",
        "combo",
        "gallop",
        "land",
        "magic",
        "pop",
        "snow",
        "sparkle",
        "splash",
        "whistle",
        "whoosh",
        "shimmer_win",
        *CHIMES,
    )
    LOADING_COLOR = (255, 214, 160)

    def load(self) -> None:
        self.caravan = Caravan(self.duration)
        self.sparkles = Sparkles(self.zoom)
        remember(self, self._load_land, self.width, self.height)
        remember(self, self._load_animals, self.zoom)
        remember(self, self._load_night, self.width, self.height)
        self.turned: dict = {}  # Rotated images
        angles = range(-24, 29, ANGLE)
        self.to_prepare: List[tuple] = [
            (("body", pose), self.bodies[pose], angle)
            for angle in sorted(angles, key=abs, reverse=True)
            for pose in range(PHASES)
        ]
        self.to_prepare += [
            (("neck", *face), self.necks[face], angle)
            for angle in range(-12, 29, ANGLE)
            for face in ((CHEW, -1), (CHEW, 0), (CHEW, 1), (HAUGHTY, 0), (HAPPY, 0))
        ]
        for _ in range(70):  # The others during the countdown
            self._prepare_images()
        self.sky, self.sky_step = self.skies[0].copy(), 0
        self.phase = self.angle = self.neck = 0.0
        self.camera = FOLLOW * self.caravan.height
        self.screen_x = float(PLAYER_X)
        self.dust: List[list] = []  # x, y (on the ground), vx, vy, life, size, color
        self.shooting: List[list] = []  # x, y, age, direction
        self.arms_were_up = False
        self.surprise = self.joy = 0.0
        self.note = 0
        self.rocks: List[tuple] = []  # Place in their layer, image
        self.next_rock = 0.0
        self.palace_x: Optional[float] = None
        self.hint_wait = 0.0
        self.night_time = 0.0
        self.baby_x = 0.0

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_land(self) -> None:
        zoom = self.zoom
        size = self.width, round(SKY * zoom)
        pale = (255, 222, 168), (226, 150, 138), MIST
        near = (255, 210, 142), (214, 128, 112), (250, 194, 140)
        self.near_color = near[2]
        works = [
            partial(sprites.create_sky, hour, *size, self.width / 720)
            for hour in range(3)
        ]
        works += [partial(sprites.create_tile, kind) for kind in world.SHAPES]
        works += [
            partial(sprites.create_far_dunes, STRIP, 250, pale, 1),
            partial(sprites.create_far_dunes, STRIP, 300, near, 4),
            sprites.create_palace,
        ]
        works += [
            partial(sprites.create_rock, w, h, seed, arch, 0.12)
            for w, h, seed, arch in ROCKS
        ]
        images = sprites.create_together(works)
        self.skies, images = images[:3], images[3:]
        count = len(world.SHAPES)
        self.tiles = [self._scale(image) for image in images[:count]]
        self.strips = [self._scale(image) for image in images[count : count + 2]]
        self.palace = self._scale(images[count + 2], 0.86)
        self.rock_images = [self._scale(image) for image in images[count + 3 :]]
        self.mountains = self._create_mountains()
        dust = sprites.create_dust(960, 1280, 2, 1.5)
        opaque = pygame.Surface(dust.get_size())
        opaque.fill((226, 162, 104))
        opaque.blit(dust, (0, 0))
        self.storm_back = scaled(opaque, zoom).convert()
        self.storm_front = scaled(sprites.create_dust(960, 400, 5, 0.16), zoom)
        palms = ((330, 1), (420, 2), (280, 3))
        self.palms = [
            [self._scale(sprites.create_palm(h, seed, s)) for s in (-1, 0, 1)]
            for h, seed in palms
        ]
        tents = ((214, 62, 72), (34, 158, 162))
        self.tents = [
            self._scale(sprites.create_tent(color, index))
            for index, color in enumerate(tents)
        ]
        self.pond = self._scale(sprites.create_pond(640, 190))
        self.mirage = scaled(sprites.create_mirage(), 0.8 * zoom).convert_alpha()

    def _create_mountains(self) -> pygame.Surface:
        """Far away, in the mist"""
        image = pygame.Surface((STRIP, 330), pygame.SRCALPHA)
        image.fill((250, 196, 168, 0))
        rng = random.Random(5)
        for index in range(7):
            size = rng.randrange(150, 290), rng.randrange(130, 310)
            rock = sprites.create_rock(*size, 20 + index, False, 0.62)
            x = 137 * (3 * index % 7) - 60
            for shift in (0, -STRIP, STRIP):
                image.blit(rock, (x + shift, 330 - size[1]))
        return self._scale(image)

    def _load_animals(self) -> None:
        zoom = self.zoom
        size = SIZE * zoom
        self.bodies = {}
        for index in range(PHASES):
            self.bodies[index] = scaled(sprites.create_body(index / PHASES), size)
        for pose in (SIT, FLY):
            self.bodies[pose] = scaled(sprites.create_body(pose), size)
        self.standing = [
            scaled(sprites.create_body(0.27, 2 + hump), size) for hump in range(HUMPS)
        ]
        self.necks = {}
        for face in (HAUGHTY, SHUT, HAPPY, DRINK, SURPRISED):
            self.necks[face, 0] = scaled(sprites.create_neck(face), size)
        for jaw in (-1, 0, 1):
            self.necks[CHEW, jaw] = scaled(sprites.create_neck(CHEW, jaw), size)
        babies = [self._create_baby(index / PHASES) for index in range(PHASES)]
        self.babies = [self._scale(baby, 0.5) for baby in babies]
        self.fennecs = [self._scale(sprites.create_fennec(p / 6)) for p in range(6)]
        self.jerboas = [self._scale(sprites.create_jerboa(up), 0.8) for up in (0, 1)]
        self.tortoise = self._scale(sprites.create_tortoise(), 0.8)
        self.date = self._scale(sprites.create_date())

        dark = sprites.create_silhouette
        self.dark_camels = [
            compress(dark(self._create_baby(p / PHASES, True), 0.56 * zoom))
            for p in range(PHASES)
        ]
        self.dark_babies = [compress(dark(baby, 0.28 * zoom)) for baby in babies]
        self.dark_fennecs = [
            compress(dark(sprites.create_fennec(p / 6), 0.56 * zoom)) for p in range(6)
        ]
        self.dark_tortoise = compress(dark(sprites.create_tortoise(), 0.5 * zoom))
        self.dark_jerboa = compress(dark(sprites.create_jerboa(0), 0.45 * zoom))

    def _create_baby(self, phase: float, hero: bool = False) -> pygame.Surface:
        """Neck and body together"""
        image = pygame.Surface((620, 480), pygame.SRCALPHA)
        image.fill((*sprites.COAT, 0))
        body = sprites.create_body(phase, 2 if hero else 1, not hero)
        neck = sprites.create_neck(HAUGHTY if hero else HAPPY, 0, not hero)
        width, height = sprites.BODY_SIZE
        middle = Vector(10 + width / 2, 480 - height / 2)
        half = sprites.NECK_SIZE / 2
        image.blit(neck, middle + sprites.CHEST - (half, half))
        image.blit(body, middle - (width / 2, height / 2))
        return image

    def _load_night(self) -> None:
        zoom = self.zoom
        self.night = sprites.create_night(self.width, self.height)
        moon = sprites.create_moon(round(720 * zoom))
        place = MOON[0] * zoom, MOON[1] * zoom
        self.night.blit(moon, moon.get_rect(center=place))
        self.ridge = self._scale(sprites.create_ridge(720 + RIDGE_SCROLL, 700))
        self.fires = [self._scale(sprites.create_fire(p / 8)) for p in range(8)]
        self.glows = [
            self._scale(sprites.create_glow(size, (255, 160, 80), 0.6))
            for size in (420, 450, 480)
        ]
        palm = sprites.create_palm(330, 2, 0)
        self.dark_palm = compress(sprites.create_silhouette(palm, 0.9 * zoom))

    # Game

    def play(self, dt: float, playing: bool) -> None:
        caravan, motion = self.caravan, self.motion
        called = motion.arms_up and not self.arms_were_up
        self.arms_were_up = motion.arms_up
        bent = motion.dive if motion.arms_down < 0.3 else 0.0
        before = caravan.x
        for event, detail in caravan.update(
            dt,
            motion.lean + 0.5 * motion.side,
            max(motion.crouch, bent),
            motion.jumped or called,
            playing,
        ):
            self._handle(event, detail)
        moved = caravan.x - before
        self.surprise = max(0.0, self.surprise - dt)
        self.joy = max(0.0, self.joy - dt)
        self.score = caravan.caught
        self._prepare_images()
        if caravan.night:
            self._play_night(dt)
        else:
            self._move(dt, moved)
        self.sparkles.update(dt)
        if playing:
            self._help(dt)
            if caravan.progress >= 1:
                self.win()

    def _move(self, dt: float, moved: float) -> None:
        caravan = self.caravan
        self.phase = (self.phase + moved / 175) % 1
        slope = caravan.slope(caravan.x)
        target = 0.8 * math.degrees(math.atan(slope))
        if caravan.flying:
            target = min(max(0.045 * caravan.rise, -24), 24)
        self.angle += (target - self.angle) * min(1.0, 9 * dt)
        target = 5 * math.sin(4 * math.pi * self.phase) + 2 * math.sin(self.time)
        target += 0.3 * self.angle - 13 * max(-0.3, self.motion.lean)
        if caravan.sliding:
            target += 14
        elif caravan.storm > 0.5 and caravan.closed:
            target = -34 + 3 * math.sin(5 * self.time)
        elif caravan.arrived:
            target = -104 if caravan.progress < world.LEAVING else 8
        self.neck += (target - self.neck) * min(1.0, 6 * dt)
        self.camera += (FOLLOW * caravan.height - self.camera) * min(1.0, 5 * dt)
        target = PLAYER_X - 55 * min(max(caravan.speed - 250, 0) / 400, 1)
        target = 215 if caravan.water < math.inf else target
        self.screen_x += (target - self.screen_x) * min(1.0, 1.5 * dt)
        self._place_rocks()
        self._raise_sand(dt)
        for item in self.dust:
            item[0] += item[2] * dt
            item[1] += item[3] * dt
            item[3] -= 500 * dt
            item[4] -= dt
        self.dust = [item for item in self.dust if item[4] > 0]
        if caravan.arrived and random.random() < 3 * dt:
            x, y = self._ground_place(caravan.water + random.uniform(200, 420), -40)
            for _ in range(3):
                self.sparkles.add(x, y, 90)

    def _place_rocks(self) -> None:
        caravan = self.caravan
        layer = ROCK_FAR * caravan.x
        if world.CANYON - 0.03 < caravan.progress < world.STORM - 0.03:
            self.next_rock = max(self.next_rock, layer + 720)
            while self.next_rock < layer + 1100:
                index = len(self.rocks) % len(ROCKS)
                self.rocks.append((self.next_rock + ROCKS[index][0] / 2, index))
                self.next_rock += ROCK_STEP + 0.3 * ROCKS[index][0]

    def _raise_sand(self, dt: float) -> None:
        caravan = self.caravan
        if caravan.flying or caravan.arrived:
            return
        rate = 46 if caravan.sliding else 0.02 * caravan.speed
        if random.random() < rate * dt:
            for _ in range(2 if caravan.sliding else 1):
                x = caravan.x + random.uniform(-110, 60)
                self._throw_sand(x, 1.0 if caravan.sliding else 0.4)

    def _throw_sand(self, x: float, power: float) -> None:
        color = random.choice(((255, 226, 166), (244, 186, 120), (255, 240, 200)))
        speed = random.uniform(-150, 190) * power, random.uniform(60, 300) * power
        size = random.uniform(5, 15) * (0.5 + 0.5 * power)
        y = self.caravan.ground(x)
        self.dust.append([x, y, *speed, random.uniform(0.4, 0.8), size, color])

    def _play_night(self, dt: float) -> None:
        self.night_time += dt
        if self.caravan.progress < world.CAMP:
            self.phase = (self.phase + 0.62 * dt) % 1
        if random.random() < 0.7 * dt:
            self._shoot_star()
        for star in self.shooting:
            star[2] += dt
        self.shooting = [star for star in self.shooting if star[2] < 1.1]

    def _shoot_star(self) -> None:
        x, y = random.uniform(0.1, 1.0), random.uniform(0.03, 0.3)
        self.shooting.append([x * self.width, y * self.height, 0.0, random.random()])

    def _handle(self, event: str, detail) -> None:
        caravan, zoom = self.caravan, self.zoom
        x, y = self._ground_place(caravan.x, caravan.height - caravan.ground(caravan.x))
        if event == world.SLID:
            play_sound("whoosh")
            self.joy = 1.0
        elif event == world.LEAPT:
            play_sound("boing")
            self.joy = 1.0
            if detail:
                play_sound("sparkle")
                for _ in range(14):
                    self.sparkles.add(x, y - 90 * zoom, 300)
            for _ in range(8):
                self._throw_sand(caravan.x + random.uniform(-60, 60), 0.8)
        elif event == world.LANDED:
            play_sound("land")
            for _ in range(16 if detail else 8):
                self._throw_sand(caravan.x + random.uniform(-110, 110), 1.1)
        elif event == world.DATE:
            self.note = (self.note + 1) % len(CHIMES)
            play_sound(CHIMES[self.note])
            place = self._ground_place(detail.x, detail.y - caravan.ground(detail.x))
            gold = [(255, 222, 120), (232, 130, 70), (255, 250, 220)]
            self.particles.burst(place, gold, 9, 300 * zoom, 7 * zoom, 0.5)
        elif event == world.FRIEND:
            play_sound("combo")
            for _ in range(12):
                self.sparkles.add(x - 60 * zoom, y - 120 * zoom, 260)
        elif event == world.STORMY:
            play_sound("whoosh")
        elif event == world.CLEAR:
            play_sound("magic")
            self.rocks.clear()
            self.palace_x = PALACE_FAR * caravan.x + 430
        elif event == world.MIRAGE_SEEN:
            play_sound("sparkle")
            self.joy = 1.5
        elif event == world.VANISHED:
            play_sound("pop")
            self.surprise = 1.8
            smoke = [(255, 255, 255), (220, 240, 240), (255, 236, 206)]
            place = self._mirage_place()
            self.particles.burst(place, smoke, 40, 330 * zoom, 15 * zoom, 0.9)
        elif event == world.ARRIVED:
            play_sound("splash")
            play_sound("combo")
        elif event == world.GULP:
            play_sound("bubble")
            place = self._ground_place(caravan.water + 235, -38)
            drops = [(255, 255, 255), (150, 236, 226), (70, 190, 210)]
            self.particles.burst(place, drops, 12, 300 * zoom, 8 * zoom, 0.6)
        elif event == world.NIGHTFALL:
            play_sound("magic")
            self.dust.clear()
        elif event == world.CAMPED:
            play_sound("combo")
        elif event == world.WISHED:
            play_sound(random.choice(CHIMES))
            for _ in range(4):
                self._shoot_star()

    def _help(self, dt: float) -> None:
        caravan = self.caravan
        self.hint_wait -= dt
        if self.hint_wait > 0 or self.play_time < 4:
            return
        down = caravan.slope(caravan.x) < -0.1 and not caravan.flying
        if 0.3 < caravan.storm and not caravan.closed and caravan.progress < 0.46:
            self.show_hint(CROUCH, 2.5)
            self.hint_wait = 4.0
        elif caravan.progress < world.MIRAGE and not caravan.storm:
            if down and caravan.slides < 2 and not caravan.sliding:
                self.show_hint(CROUCH, 1.8)
                self.hint_wait = 2.5
            elif caravan.leaps == 0 and 0 < caravan.distance_to_top() < 220:
                self.show_hint(ARMS_UP, 1.8)
                self.hint_wait = 5.0
        elif caravan.night and caravan.wishes == 0:
            self.show_hint(ARMS_UP, 2.5)
            self.hint_wait = 5.0

    # Places on the screen

    def _ground_place(self, x: float, above: float = 0.0) -> Vector:
        """Of a point of the land, in pixels of the screen"""
        caravan = self.caravan
        y = BASE - caravan.ground(x) - above + self.camera
        return Vector(self.screen_x + x - caravan.x, y) * self.zoom

    def _mirage_place(self) -> Vector:
        caravan = self.caravan
        ratio = (caravan.progress - world.MIRAGE) / (world.VANISH - world.MIRAGE)
        return Vector(652 - 90 * ratio, BASE + self.camera - 370) * self.zoom

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 1.0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5), in pixels of the screen"""
        width, height = image.get_size()
        if -width < x - width / 2 < self.width:
            self.screen.blit(image, (x - width / 2, y - anchor * height))

    def _repeat(self, image, shift: float, y: float) -> None:
        """Fills the width. shift, y (top): for 1280 lines"""
        x = -(shift * self.zoom % image.get_width())
        while x < self.width:
            self.screen.blit(image, (x, y * self.zoom))
            x += image.get_width()

    def _prepare_images(self) -> None:
        """One rotated image at each frame, during the countdown"""
        if self.to_prepare:
            key, image, angle = self.to_prepare.pop()
            self._turn(key, image, angle, ANGLE)

    def _draw_turned(self, key, image, middle, angle: float, step=ANGLE) -> None:
        part, offset = self._turn(key, image, angle, step)
        self.screen.blit(part, middle + offset)

    def _turn(self, key, image, angle: float, step: int) -> tuple:
        """Rotated around the middle of the image, and the shift of its corner"""
        index = round(angle / step)
        turned = self.turned.get((key, index))
        if turned is None:
            # Without the transparent borders: faster
            rect = image.get_bounding_rect()
            offset = Vector(rect.center) - Vector(image.get_size()) / 2
            part = image.subsurface(rect)
            part = pygame.transform.rotozoom(part, index * step, 1.0)
            part.set_alpha(255, pygame.RLEACCEL)
            offset = offset.rotate(-index * step) - Vector(part.get_size()) / 2
            turned = self.turned[key, index] = part, offset
        return turned

    def draw_world(self) -> None:
        caravan = self.caravan
        if caravan.night:
            self._draw_night()
            self.sparkles.draw(self.screen)
            return
        storm = caravan.storm
        if storm < 0.99:
            self._draw_background()
        if storm > 0.01:
            self.storm_back.set_alpha(None if storm >= 0.99 else round(255 * storm))
            # The land hides the bottom
            lowest = min(caravan.ground(caravan.x + x) for x in range(-300, 500, 100))
            bottom = (BASE + 40 - lowest + self.camera) * self.zoom
            self.screen.set_clip((0, 0, self.width, bottom))
            self._repeat(self.storm_back, 620 * self.time, 0)
            self.screen.set_clip(None)
        self._draw_rocks(storm)
        self._draw_mirage()
        self._draw_ground()
        self._draw_oasis()
        for date in caravan.dates:
            above = (
                date.y
                - caravan.ground(date.x)
                + 6 * math.sin(4 * self.time + date.x / 60)
            )
            place = self._ground_place(date.x, above)
            self._blit(self.date, *place, 0.5)
        self._draw_caravan()
        self._draw_small_things()
        if storm > 0.05:
            self._draw_wind(storm)
        self._darken()

    def _draw_background(self) -> None:
        caravan, zoom = self.caravan, self.zoom
        progress, x, camera = caravan.progress, caravan.x, self.camera
        # Dawn, day, dusk
        hour = ease(progress, 0.1, 0.24) + ease(progress, 0.58, 0.69)
        self.screen.blit(self._mix_skies(round(24 * hour)), (0, 0))
        if caravan.storm < 0.7:  # Otherwise almost invisible
            self._repeat(self.mountains, 0.05 * x, 560 + 0.08 * camera)
            self._repeat(self.strips[0], 0.1 * x, 690 + 0.14 * camera)
        y = 735 + 0.3 * camera
        self._repeat(self.strips[1], 0.2 * x, y)
        top = round((y + 300) * zoom) - 2
        self.screen.fill(self.near_color, (0, top, self.width, 200 * zoom))
        if self.palace_x is not None:
            place = self.palace_x - PALACE_FAR * x
            if place > -420:
                self._blit(self.palace, place * zoom, (BASE + 50 + camera) * zoom)

    def _mix_skies(self, step: int) -> pygame.Surface:
        """step: 24 for each hour. The mixed sky is kept for a while"""
        first, ratio = divmod(step, 24)
        if ratio == 0:
            return self.skies[first]
        if step != self.sky_step:
            self.sky_step = step
            self.sky.blit(self.skies[first], (0, 0))
            after = self.skies[first + 1]
            after.set_alpha(round(255 * ratio / 24))
            self.sky.blit(after, (0, 0))
            after.set_alpha(None)
        return self.sky

    def _draw_rocks(self, storm: float) -> None:
        if storm > 0.6:
            return
        zoom = self.zoom
        shift = ROCK_FAR * self.caravan.x
        for place, index in self.rocks:
            x = place - shift
            if -300 < x < 1020:
                image = self.rock_images[index]
                self._blit(image, x * zoom, (BASE + 25 + self.camera) * zoom)

    def _draw_ground(self) -> None:
        caravan, zoom = self.caravan, self.zoom
        for tile in caravan.tiles:
            left = (self.screen_x + tile.start - caravan.x) * zoom
            image = self.tiles[tile.kind]
            if left < self.width and left + image.get_width() > 0:
                high = world.SHAPES[tile.kind].max()
                y = (BASE - high + self.camera - 7) * zoom
                self.screen.blit(image, (round(left), round(y)))
                bottom = round(y) + image.get_height()
                if bottom < self.height:
                    rect = left, bottom - 1, image.get_width(), self.height - bottom + 1
                    self.screen.fill((240, 170, 104), rect)
                if self.caravan.storm < 0.9:
                    self._draw_spindrift(tile)

    def _draw_spindrift(self, tile) -> None:
        """The wind blows the sand at the top of the dunes"""
        for top in world.TOPS[tile.kind]:
            high = world.SHAPES[tile.kind][top]
            if high < 120:
                continue
            for index in range(7):
                ratio = (0.5 * self.time + index / 7 + top / 300) % 1.0
                x = tile.start + top + 170 * ratio
                above = high - world.SHAPES[tile.kind][round(top + 170 * ratio)]
                above += 6 + 40 * ratio * (0.4 + index % 3)
                place = self._ground_place(x, above)
                length = 46 * (1 - ratio) * self.zoom
                end = place + Vector(length, -0.1 * length)
                width = max(1, round(3 * (1 - ratio) * self.zoom))
                pygame.draw.line(self.screen, (255, 244, 214), place, end, width)

    def _draw_oasis(self) -> None:
        caravan, zoom = self.caravan, self.zoom
        if caravan.water == math.inf:
            return
        water = caravan.water
        sway = round(1.3 * math.sin(0.9 * self.time))
        for index, x in ((0, 20), (1, 245), (2, 430), (1, 620), (0, 760)):
            image = self.palms[index][1 + max(-1, min(1, sway))]
            place = self._ground_place(water + x, -14)
            self._blit(image, place.x, place.y)
        for index, x in ((0, -170), (1, 345)):
            place = self._ground_place(water + x, -24)
            self._blit(self.tents[index], place.x, place.y)
        place = self._ground_place(water + 425, -14)
        self._blit(self.pond, place.x, place.y, 0)
        for index in range(3):  # Circles around the mouth
            ratio = (0.7 * self.time + index / 3) % 1.0
            if caravan.arrived and caravan.progress < world.LEAVING:
                x, y = self._ground_place(water + 235, -62)
                width, height = 190 * ratio * zoom, 40 * ratio * zoom
                rect = pygame.Rect(x - width / 2, y - height / 2, width, height)
                if width > 8:
                    color = mix((220, 255, 250), (60, 180, 190), ratio)
                    pygame.draw.ellipse(self.screen, color, rect, 2)

    def _draw_mirage(self) -> None:
        """It trembles, then there is nothing"""
        caravan = self.caravan
        if not world.MIRAGE < caravan.progress < world.VANISH:
            return
        place = self._mirage_place()
        image = self.mirage
        appear = ease(caravan.progress, world.MIRAGE, world.MIRAGE + 0.012)
        image.set_alpha(round(225 * appear))
        width, height = image.get_size()
        step = max(4, round(9 * self.zoom))
        for row in range(0, height, step):
            wave = 9 * math.sin(6 * self.time + row / (17 * self.zoom)) * self.zoom
            corner = place.x - width / 2 + wave, place.y - height / 2 + row
            self.screen.blit(image, corner, (0, row, width, step))

    def _draw_caravan(self) -> None:
        caravan = self.caravan
        friends, time = len(caravan.friends), caravan.time
        x = caravan.x
        if friends > 0:  # Fennec
            late = 260 * (1 - ease(time - caravan.friends[0], 0, 1.5))
            self._draw_runner(self.fennecs, x - 202 - late, 1.6, 0.0)
        if friends > 1:  # Baby camel, in front of us
            ahead = 372 + 240 * (1 - ease(time - caravan.friends[1], 0, 2.0))
            if caravan.water < math.inf:
                self._draw_runner(self.babies, x + 430, 0.0, -78)
            else:
                self._draw_runner(self.babies, x + ahead, 1.7, 0.0)
        self._draw_camel()

    def _draw_runner(self, images, x: float, pace: float, above: float) -> None:
        """Small friend on the ground. It hops when we leap"""
        caravan = self.caravan
        still = caravan.speed < 20
        clock = 0.8 * self.time if still and pace == 0 else pace * self.phase
        index = int(clock * len(images)) % len(images)
        if caravan.flying:
            above += 46 + 20 * math.sin(6 * self.time)
        elif pace == 0:
            above += 8 * abs(math.sin(5 * self.time))
        else:
            above += 9 * abs(math.sin(math.tau * clock))
        place = self._ground_place(x, above - 12)
        angle = 0.8 * math.degrees(math.atan(caravan.slope(x)))
        image = images[index]
        middle = place - (0, image.get_height() / 2)
        if -200 < place.x < self.width + 200:
            self._draw_turned((id(images), index), image, middle, angle, 10)

    def _choose_face(self) -> tuple:
        caravan = self.caravan
        if self.over:
            return HAPPY, 0
        if caravan.arrived and caravan.progress < world.LEAVING:
            return DRINK, 0
        if self.surprise > 0:
            return SURPRISED, 0
        if caravan.storm > 0.5:
            return (SHUT, 0) if caravan.closed else (CHEW, 0)
        if caravan.sliding or caravan.flying or self.joy > 0 or caravan.speed > 420:
            return HAPPY, 0
        chew = self.time % 5
        if chew < 3:
            return CHEW, round(math.sin(6 * self.time))
        return HAUGHTY, 0

    def _draw_camel(self) -> None:
        caravan, zoom = self.caravan, self.zoom
        if caravan.arrived:
            hump = min(HUMPS - 1, int(HUMPS * caravan.drunk / (world.NUM_GULPS - 1)))
            key, body = ("standing", hump), self.standing[hump]
        else:
            pose = int(self.phase * PHASES) % PHASES
            pose = SIT if caravan.sliding else FLY if caravan.flying else pose
            key, body = ("body", pose), self.bodies[pose]
            hump = 0
        above = caravan.height - caravan.ground(caravan.x)
        feet = self._ground_place(caravan.x, above - 12)
        angle = self.angle
        size = SIZE * zoom
        up = sprites.BODY_SIZE[1] / 2 - sprites.FEET
        middle = feet - Vector(0, up * size).rotate(-angle)
        low = 46 if caravan.sliding else 0
        chest = Vector(sprites.CHEST) + (0, low)
        chest = middle + (chest * size).rotate(-angle)
        face = self._choose_face()
        neck_angle = angle + self.neck
        if caravan.arrived and caravan.progress < world.LEAVING:
            neck_angle += 5 * math.sin(math.pi * caravan.drinking)
        self._draw_turned(("neck", *face), self.necks[face], chest, neck_angle)
        self._draw_turned(key, body, middle, angle)
        friends = caravan.friends
        hop = 5 * abs(math.sin(math.tau * self.phase)) + 0.02 * max(0, caravan.rise) * (
            caravan.flying
        )
        if len(friends) > 2:  # Jerboa, standing on the hump
            fall = 300 * (1 - ease(caravan.time - friends[2], 0, 0.7))
            top = -(98 + 15 * (2 + hump)) + low - hop - fall
            place = middle + (Vector(-10, top + 15) * size).rotate(-angle)
            image = self.jerboas[int(2.5 * self.time) % 2]
            self._blit(image, place.x, place.y + 4 * zoom)
        if len(friends) > 3:  # Tortoise, on the back
            fall = 300 * (1 - ease(caravan.time - friends[3], 0, 0.7))
            place = middle + (Vector(-88, -46 + low - 0.6 * hop - fall) * size).rotate(
                -angle
            )
            self._blit(self.tortoise, place.x, place.y + 6 * zoom)

    def _draw_small_things(self) -> None:
        caravan, zoom = self.caravan, self.zoom
        for x, y, _, _, life, size, color in self.dust:
            place = self._ground_place(x, y - caravan.ground(x))
            radius = max(1, size * min(1.0, 2 * life) * zoom)
            pygame.draw.circle(self.screen, color, place, radius)
        if caravan.sliding and caravan.speed > 380:  # Lines of speed
            for index in range(7):
                ratio = (2.3 * self.time + 0.37 * index) % 1.0
                x = (760 - 900 * ratio) * zoom
                y = (430 + 73 * index) * zoom
                end = x + 120 * zoom, y - 40 * zoom
                pygame.draw.line(self.screen, (255, 250, 232), (x, y), end, 3)
        self.sparkles.draw(self.screen)

    def _draw_wind(self, storm: float) -> None:
        """In front of everything"""
        self.storm_front.set_alpha(round(235 * storm))
        self._repeat(self.storm_front, 1100 * self.time, 560)
        for index in range(26):
            ratio = (1.6 * self.time + 0.381 * index) % 1.0
            x = (860 - 1100 * ratio) * self.zoom
            y = (index * 137 % 1180 + 90 * ratio) * self.zoom
            end = x + 130 * storm * self.zoom, y - 11 * self.zoom
            pygame.draw.line(self.screen, (255, 232, 184), (x, y), end, 2)

    def _darken(self) -> None:
        """Evening, then night"""
        ratio = ease(self.caravan.progress, world.LEAVING - 0.03, world.NIGHT)
        if ratio > 0.01:
            color = mix((255, 255, 255), NIGHT_BLUE, ratio)
            self.screen.fill(color, special_flags=pygame.BLEND_RGB_MULT)

    def _ridge_y(self, x: float) -> float:
        """Ground at night. x: in the image of the last dune, for 1280 lines"""
        return RIDGE_Y + 150 * (1 - float(sprites.ridge_height(x))) + 24

    def _draw_night(self) -> None:
        zoom, caravan = self.zoom, self.caravan
        # The last dune hides the bottom
        visible = 0, 0, self.width, round((RIDGE_Y + 190) * zoom)
        self.screen.blit(self.night, (0, 0), visible)
        self._draw_shooting_stars()
        ratio = (caravan.progress - world.NIGHT) / (world.CAMP - world.NIGHT)
        ratio = min(ratio, 1.0)
        ratio = ratio + 0.12 * ratio * (1 - ratio)
        scroll = RIDGE_SCROLL * ratio

        def put(image, x: float, sink: float = 4.0) -> None:
            self._blit(image, x * zoom, (self._ridge_y(x + scroll) + sink) * zoom)

        camp = RIDGE_SCROLL - scroll  # Shift of the camp
        if camp < 700:
            put(self.dark_palm, 95 + camp, 14)
            put(self.tents[1], 625 + camp, 34)
        self.screen.blit(self.ridge, (-scroll * zoom, RIDGE_Y * zoom))
        phase = int(self.phase * PHASES) % PHASES
        friends = len(caravan.friends)
        lead = 375
        for distance, kind in reversed(NIGHT_LINE):
            x = lead + distance
            if kind == 0 and friends > 1:
                put(self.dark_babies[(phase + 3) % PHASES], x)
            elif kind == 1 and friends > 0:
                put(self.dark_fennecs[int(1.5 * self.phase * 6) % 6], x)
            elif kind == 2 and friends > 3:
                put(self.dark_tortoise, x)
        put(self.dark_camels[phase], lead)
        if friends > 2:
            hop = 3 * abs(math.sin(math.tau * self.phase))
            hop += 24 * abs(math.sin(5 * self.time)) * self.over
            put(self.dark_jerboa, lead - 62, -128 - hop)
        if camp < 700:
            flicker = int(9 * self.time) % 3
            x = 545 + camp
            y = self._ridge_y(x + scroll) * zoom
            self._blit(self.glows[flicker], x * zoom, y - 40 * zoom, 0.5)
            put(self.fires[int(10 * self.time) % 8], x, 22)
        dark = 1 - ease(self.night_time, 0, 1.1)
        if dark > 0.01:
            veil = mix((255, 255, 255), NIGHT_BLUE, dark)
            self.screen.fill(veil, special_flags=pygame.BLEND_RGB_MULT)

    def _draw_shooting_stars(self) -> None:
        zoom = self.zoom
        for x, y, age, seed in self.shooting:
            ratio = age / 1.1
            way = Vector(-1, 0.42 + 0.2 * seed).normalize() * 560 * zoom
            head = Vector(x, y) + way * ratio
            for step in range(10):
                size = (4.5 - 0.42 * step) * (1 - ratio) * zoom
                place = head - way * 0.03 * step
                tint = mix((255, 255, 240), (110, 110, 190), step / 10)
                pygame.draw.circle(self.screen, tint, place, max(1, size))

    def autopilot(self, body: FakeBody) -> None:
        """Slides down the dunes, leaps from the top of some of them"""
        caravan = self.caravan
        body.hands, body.crouch, body.jump, body.lean = DOWN, 0.0, 0.0, 14.0
        top = caravan.distance_to_top()
        leaping = caravan.leaps < caravan.slides or caravan.progress > 0.3
        if caravan.night:
            if self.time % 3 < 0.8:
                body.hands = UP
        elif 0.05 < caravan.storm and caravan.progress < world.CLEARING:
            body.crouch = 0.9
        elif leaping and 0 < top < 0.5 * caravan.speed:
            body.hands = UP
        elif -520 < top < -30 and caravan.slope(caravan.x) < -0.05:
            body.crouch = 0.9

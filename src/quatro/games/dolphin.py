"""A dolphin gains speed in the reef, and leaps in the sky with its family, until the sunset"""

import math
import random
from functools import lru_cache
from typing import List

import pygame

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games import dolphin_world as world
from quatro.games.dolphin_world import Ocean, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import dolphin_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import RAINBOW, compress, mix
from quatro.graphics.pictograms import ARMS_UP, DIVE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
PLAYER_X = 372  # On a screen of 720 x 1280
FLOOR = 1390  # Bottom of the sand
SKY_HEIGHT, FAR_SEA, DEPTHS = 1120, 560, 1480
STRIP = 1440  # Width of the images which are repeated
TURN = 6  # degrees between two images
BENDS = 5
SIZES = (0.84, 0.74, 0.7, 0.66, 0.5)
# Place relative to the player, and delay in seconds
FAMILY = ((-206, 46, 0.24), (178, 34, 0.16), (-320, -30, 0.42), (-60, 96, 0.1))
FISH_SPACING = 620
CHIMES = tuple(f"chime_{index}" for index in range(5))
FOAM = ((96, 196, 224), (244, 253, 255)), ((196, 150, 190), (255, 240, 226))
HOURS = 26  # Steps of the light


@lru_cache(maxsize=260)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    return pygame.transform.rotozoom(image, angle, 1.0) if angle else image


class Shoal:
    """Small fish, which make way for the dolphins"""

    def __init__(self, x: float, y: float, kind: int):
        self.x, self.y, self.kind = x, y, kind
        count = 15
        self.fish = []
        for index in range(count):
            turn, far = 2.4 * index, math.sqrt((index + 0.5) / count)
            place = 150 * far * math.cos(turn), 76 * far * math.sin(turn)
            self.fish.append([*place, 0.0, 0.0])  # Home, then move away

    def update(self, dt: float, x: float, y: float, radius: float) -> None:
        for fish in self.fish:
            dx = self.x + fish[0] + fish[2] - x
            dy = self.y + fish[1] + fish[3] - y
            distance = math.hypot(dx, dy) + 1
            if distance < radius:
                push = 5.5 * (radius - distance) * dt / distance
                fish[2] += dx * push
                fish[3] += 1.3 * dy * push
            back = math.exp(-1.3 * dt)
            fish[2] *= back
            fish[3] *= back


class DolphinScene(WorldScene):
    MUSIC = "music_dolphin"
    HINT = DIVE
    HINT_Y = 0.9
    LOADING_COLOR = (40, 160, 214)
    SOUNDS = (
        "bubble",
        "combo",
        "magic",
        "pop",
        "shimmer_win",
        "sparkle",
        "splash",
        "whistle",
        "whoosh",
        *CHIMES,
    )

    def load(self) -> None:
        self.ocean = Ocean(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.camera = -560.0  # Height of the top of the screen in the world
        self.camera_speed = 0.0
        self.jump_time = 0.0
        self.notes = 0
        self.still_time = 0.0
        self.splashes: List[list] = []  # x, age, size
        self.drops: List[list] = []  # x, y, vx, vy, size
        self.bubbles: List[list] = []  # x, y, size, age
        self.shoals: List[Shoal] = []
        self.next_shoal = 500.0
        self.was_in_air: List[bool] = [False] * world.NUM_FRIENDS
        self._load_dolphins()
        self._load_water()
        self._load_reef()
        self._load_small_things()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_dolphins(self) -> None:
        rotate.cache_clear()
        self.dolphins = []
        for skin, size in enumerate(SIZES):
            images = []
            for happy in (False, True):
                for step in range(BENDS):
                    bend = 2 * step / (BENDS - 1) - 1
                    image = sprites.create_dolphin(skin, bend, happy)
                    images.append(scaled(image, size * self.zoom))
            self.dolphins.append(images)

    def _load_water(self) -> None:
        zoom, width = self.zoom, self.width
        hours = (sprites.DAY, sprites.GOLD, sprites.DUSK)

        def size(height):
            return max(1, round(height * zoom))

        self.skies = [
            sprites.create_sky(h, width, size(SKY_HEIGHT), zoom) for h in hours
        ]
        self.seas = [sprites.create_far_sea(h, width, size(FAR_SEA)) for h in hours]
        self.depths = [sprites.create_depths(h, width, size(DEPTHS)) for h in hours]
        self.layers = [self.skies, self.seas, self.depths]
        # What is drawn: a mix of two hours
        self.current = [images[0].copy() for images in self.layers]
        self.steps = [0, 0, 0]
        self.rays = []
        for color in ((36, 84, 78), (84, 50, 34)):
            self.rays.append(
                [
                    sprites.create_ray(size(w), size(h), lean, color)
                    for w, h, lean in (
                        (190, 860, -0.3),
                        (240, 1000, 0.05),
                        (210, 760, 0.35),
                    )
                ]
            )
        self.caustics = sprites.create_caustics(size(480), size(130), 12, (60, 66, 44))

    def _load_reef(self) -> None:
        water = [sprites.DEPTHS[0][k] for k in (2, 3)]
        self.reefs = [
            self._scale(sprites.create_reef(STRIP, 470, water[0], 0.76, 3, 9)),
            self._scale(sprites.create_reef(STRIP, 400, water[1], 0.42, 7, 8)),
            self._scale(
                sprites.create_reef(STRIP, 330, water[1], 0.04, 2, 9, (228, 206, 166))
            ),
        ]
        self.kelp = [
            self._scale(sprites.create_kelp(430, (30, 132, 118), index / 8))
            for index in range(8)
        ]
        dark = (14, 52, 104)
        self.front = [
            self._scale(sprites.draw_coral(kind, 330, dark, (14, 52, 104), 0.9, kind))
            for kind in (0, 1, 5)
        ]

    def _load_small_things(self) -> None:
        self.fish = [
            [self._scale(sprites.create_fish(kind, tail)) for tail in (-1, 0, 1, 0)]
            for kind in range(4)
        ]
        self.mantas = [
            self._scale(
                sprites.create_manta(math.sin(2 * math.pi * k / 8), (28, 112, 176))
            )
            for k in range(8)
        ]
        self.gulls = [
            self._scale(sprites.create_gull(wave)) for wave in (-0.7, 0, 0.7, 0)
        ]
        self.bubble_images = [
            self._scale(sprites.create_bubble(size)) for size in (9, 15, 24, 36)
        ]
        self.hoop = [
            self._scale(image) for image in sprites.create_ring(92, 250, RAINBOW)
        ]
        self.ring = [
            self._scale(image) for image in sprites.create_ring(84, 250, (), True)
        ]
        self.star_images = [
            self._scale(sprites.create_star(62, angle)) for angle in range(0, 72, 9)
        ]
        self.splash_images = []
        for tints in FOAM:
            images = sprites.create_splash(tints)
            self.splash_images.append(
                [[self._scale(i, size) for i in images] for size in (0.6, 1.0, 1.5)]
            )

    # Game

    def play(self, dt: float, playing: bool) -> None:
        ocean, motion = self.ocean, self.motion
        self.jump_time = 0.9 if motion.jumped else max(0.0, self.jump_time - dt)
        up = motion.is_raised(0) or motion.is_raised(1) or self.jump_time > 0
        before = ocean.x
        for event, detail in ocean.update(dt, motion.dive, up, playing):
            self._handle(event, detail)
        slow = dt * ocean.slowness
        self._move_camera(dt)
        self._move_friends()
        self._move_small_things(slow, ocean.x - before)
        self.score = ocean.caught + 3 * len(ocean.friends)
        if playing:
            self._help(dt, up)
            if ocean.landed and ocean.finale > world.FINAL_DIVE + 2.5:
                self.win()

    def _help(self, dt: float, up: bool) -> None:
        """First down, then up"""
        ocean = self.ocean
        active = ocean.in_air or up or ocean.finale is not None
        self.still_time = 0.0 if active else self.still_time + dt
        if ocean.finale is not None or self.hint_time > 0:
            return
        if ocean.y > 420 and ocean.power > 0.8 and ocean.big_leaps < 3:
            self.show_hint(ARMS_UP, 0.4)
        elif self.still_time > 6 and ocean.power < 0.3:
            self.still_time = 0.0
            self.show_hint(DIVE, 2.5)

    def _handle(self, event: str, detail) -> None:
        zoom = self.zoom
        place = self._on_screen(self.ocean.x, self.ocean.y)
        if event == world.OUT:
            self._splash(self.ocean.x, min(0.5 + detail / 560, 1.3))
            play_sound("whoosh" if detail > 260 else "pop")
        elif event == world.IN:
            self._splash(self.ocean.x, min(0.55 + detail / 430, 1.5))
            play_sound("splash")
            for _ in range(int(12 + detail / 22)):
                self._add_bubble(
                    self.ocean.x + random.uniform(-70, 90), random.uniform(10, 190)
                )
        elif event == world.RING:
            play_sound("bubble")
            play_sound(CHIMES[self._next_note()])
            for _ in range(12):
                self._add_bubble(detail.x, detail.y + random.uniform(-120, 120))
                self.sparkles.add(*place, 380)
        elif event == world.STAR:
            play_sound(CHIMES[self._next_note()])
            for _ in range(5):
                self.sparkles.add(*place, 260)
        elif event == world.HOOP:
            play_sound("combo")
            for _ in range(26):
                turn = random.uniform(0, 2 * math.pi)
                x = place[0] + 46 * zoom * math.cos(turn)
                self.sparkles.add(x, place[1] + 125 * zoom * math.sin(turn), 300)
        elif event == world.FLIPPED:
            play_sound("sparkle")
        elif event == world.FRIEND:
            play_sound("whistle")
        elif event == world.GATHER:
            play_sound("magic")
            play_sound("whistle")
            self.hint_time = 0.0
        elif event == world.GRAND:
            play_sound("magic")

    def _next_note(self) -> int:
        self.notes = (self.notes + 1) % len(CHIMES)
        return self.notes

    def _splash(self, x: float, size: float) -> None:
        if len(self.splashes) < 7:
            self.splashes.append([x, 0.0, size])
        for _ in range(int(14 * size)):
            speed = random.uniform(200, 620) * size**0.5
            turn = random.uniform(-0.6, 0.6)
            velocity = speed * math.sin(turn) + 90, -speed * math.cos(turn)
            self.drops.append([x, -4, *velocity, random.uniform(3, 8)])

    def _add_bubble(self, x: float, y: float) -> None:
        if len(self.bubbles) < 60:
            self.bubbles.append([x, y, random.choice((0, 0, 1, 1, 2)), 0.0])

    def _friend_place(self, index: int):
        """x and y in the world, and the pose"""
        ocean = self.ocean
        dx, dy, delay = FAMILY[index]
        age = ocean.clock - ocean.friends[index]
        close = 1.0 if ocean.finale is None else 1 - 0.3 * ease(ocean.finale, 0, 2)
        pose = ocean.pose(delay * (1 if ocean.finale is None else 0.45))
        away = 1 - ease(age, 0, 2.2)
        sway = 16 * math.sin(0.8 * ocean.clock + 2 * index)
        x = ocean.x + dx * close + sway - 760 * away
        y = pose.y
        if y > 0:  # Side by side under the water, and out at the same place
            y += (dy + 0.4 * sway) * min(1.0, y / 160)
        if away > 0:
            y = max(y, 130 * min(1, 4 * away))
        return x, y, pose

    def _move_friends(self) -> None:
        for index in range(len(self.ocean.friends)):
            x, y, pose = self._friend_place(index)
            in_air = y < 0
            if in_air != self.was_in_air[index] and -700 < x - self.ocean.x < 400:
                self._splash(x, 0.62 if in_air else 0.75)
            self.was_in_air[index] = in_air

    def _move_camera(self, dt: float) -> None:
        ocean = self.ocean
        y = ocean.y
        # The dolphin is lower on the screen when it leaves the water
        target = y - 760 + 250 * ease(-y, 0, 500) + 210 * ease(y, 0, 700)
        if ocean.grand and not ocean.landed:
            target = -1010.0 if ocean.in_air else target
        if self.over or ocean.landed:
            target = -820.0
        target = min(target, FLOOR - 1280)
        pull = 15.0 * (target - self.camera) - 7.2 * self.camera_speed
        self.camera_speed += pull * dt
        self.camera += self.camera_speed * dt
        self.camera = min(self.camera, FLOOR - 1280)

    def _move_small_things(self, dt: float, moved: float) -> None:
        ocean = self.ocean
        for splash in self.splashes:
            splash[1] += dt
        self.splashes = [s for s in self.splashes if s[1] < 0.9]
        for drop in self.drops:
            drop[0] += drop[2] * dt
            drop[1] += drop[3] * dt
            drop[3] += 900 * dt
        self.drops = [d for d in self.drops if d[1] < 0]
        for bubble in self.bubbles:
            bubble[3] += dt
            bubble[1] -= (70 + 45 * bubble[2]) * dt
            bubble[0] += 30 * math.sin(5 * bubble[3] + bubble[2]) * dt
        self.bubbles = [b for b in self.bubbles if b[1] > 8 and b[0] > ocean.x - 600]
        if not ocean.in_air and random.random() < (3 + 15 * ocean.power) * dt:
            self._add_bubble(ocean.x + 60, ocean.y + random.uniform(-25, 25))
        while self.next_shoal < ocean.x + 800:
            y = random.uniform(330, 980)
            self.shoals.append(Shoal(self.next_shoal, y, random.randrange(4)))
            self.next_shoal += random.uniform(0.7, 1.3) * FISH_SPACING
        for shoal in self.shoals:
            shoal.x += 70 * dt
            if abs(shoal.x - ocean.x) < 420:
                shoal.update(dt, ocean.x + 40, ocean.y, 210)
        self.shoals = [s for s in self.shoals if s.x > ocean.x - 800]
        self.sparkles.update(dt)
        self._change_light()

    def _change_light(self) -> None:
        """One image at each frame"""
        progress = self.ocean.progress
        golden, sunset = world.GOLDEN, world.SUNSET
        light = ease(progress, 0.18, golden) + ease(progress, 0.46, sunset + 0.06)
        self.hour = light
        step = round(light * HOURS)
        for index, images in enumerate(self.layers):
            if self.steps[index] == step:
                continue
            self.steps[index] = step
            first = min(step // HOURS, 1)
            ratio = step / HOURS - first
            self.current[index].blit(images[first], (0, 0))
            images[first + 1].set_alpha(round(255 * ratio))
            self.current[index].blit(images[first + 1], (0, 0))
            images[first + 1].set_alpha(None)
            break

    # Drawing

    def _on_screen(self, x: float, y: float):
        zoom = self.zoom
        return (x - self.ocean.x + PLAYER_X) * zoom, (y - self.camera) * zoom

    def _blit(self, image, place, anchor: float = 0.5) -> None:
        width, height = image.get_size()
        x, y = place[0] - width / 2, place[1] - anchor * height
        if x < self.width and y < self.height and x + width > 0 and y + height > 0:
            self.screen.blit(image, (x, y))

    def _repeat(self, image, shift: float, bottom: float) -> None:
        y = bottom * self.zoom - image.get_height()
        if y >= self.height or bottom <= 0:
            return
        x = -(shift * self.zoom % image.get_width())
        while x < self.width:
            if x + image.get_width() > 0:
                self.screen.blit(image, (x, y))
            x += image.get_width()

    def _wave(self, x: float, strength: float = 1.0) -> float:
        """Height of the surface. x: in the world"""
        time = self.time
        return strength * (
            9 * math.sin(0.0125 * x + 1.3 * time) + 5 * math.sin(0.031 * x - 1.9 * time)
        )

    def draw_world(self) -> None:
        surface = -self.camera  # On the screen
        if surface > -40:
            self._draw_sky(surface)
        if surface < 1300:
            self._draw_water(surface)
        for thing in self.ocean.things:
            self._draw_thing(thing, False)
        self._draw_family()
        for thing in self.ocean.things:
            self._draw_thing(thing, True)
        self._draw_front(surface)
        self._draw_small_things()

    def _draw_sky(self, surface: float) -> None:
        """More of the sea is visible from above"""
        zoom = self.zoom
        horizon = surface - 54 - 0.34 * max(0.0, surface - 560)
        sky, sea, _ = self.current
        top = horizon * zoom - sky.get_height()
        if top > 0:
            self.screen.fill(sky.get_at((2, 2)), (0, 0, self.width, top + 1))
        self.screen.blit(sky, (0, top))
        self._draw_sun(horizon)
        for index in range(3):
            x = (0.06 * self.time + 0.37 * index) % 1.4 - 0.2
            y = horizon - 300 - 130 * index + 30 * math.sin(3 * x + index)
            image = self.gulls[int(6 * self.time + index) % 4 if index != 1 else 1]
            self._blit(image, (x * self.width, y * zoom))
        area = (0, 0, self.width, (surface - horizon + 24) * zoom)
        self.screen.blit(sea, (0, horizon * zoom), area)

    def _draw_sun(self, horizon: float) -> None:
        zoom = self.zoom
        low = ease(self.hour, 0.1, 2.0)
        radius = 52 + 190 * low**1.5
        height = 560 - 470 * low
        if self.ocean.finale is not None:  # Nobody sees it from below
            glow = ease(self.ocean.finale, 0.5, 2.0)
            radius += 30 * glow
            height += 250 * glow
        x = (430 - 70 * low) * zoom
        y = (horizon - height) * zoom
        if y > self.height + radius * zoom:
            return
        outside = mix((255, 246, 200), (255, 186, 120), min(1.0, low * 1.1))
        for ratio, color in (
            (1.0, outside),
            (0.94, mix(outside, (255, 250, 214), 0.5)),
            (0.86, (255, 250, 214)),
        ):
            pygame.draw.circle(self.screen, color, (x, y), ratio * radius * zoom)

    def _draw_water(self, surface: float) -> None:
        zoom, screen = self.zoom, self.screen
        depths = self.current[2]
        top = surface * zoom
        start = max(0, round(top + 13 * zoom))
        screen.blit(
            depths, (0, start), (0, start - round(top), self.width, self.height)
        )
        position = self.ocean.x
        floor = FLOOR - self.camera
        self._draw_rays(top)
        self._draw_mantas(surface)
        self._repeat(self.reefs[0], 0.28 * position, floor - 40)
        self._repeat(self.reefs[1], 0.58 * position, floor - 10)
        for index in range(
            int((0.8 * position - 200) // 530), int((0.8 * position + 900) // 530) + 1
        ):
            image = self.kelp[int(3 * self.time + index * 3) % 8]
            x = 530 * index + 120 * math.sin(4 * index) - 0.8 * position
            self._blit(image, (x * zoom, (floor - 150) * zoom), 1.0)
        self._repeat(self.reefs[2], position, floor)
        y = (floor - 130) * zoom
        if y < self.height:
            image = self.caustics[int(9 * self.time) % len(self.caustics)]
            x = -(position * zoom % image.get_width())
            while x < self.width:
                screen.blit(image, (x, y), special_flags=pygame.BLEND_RGB_ADD)
                x += image.get_width()
        for shoal in self.shoals:
            self._draw_shoal(shoal)
        self._draw_surface(surface)

    def _draw_rays(self, top: float) -> None:
        images = self.rays[self.hour > 0.9]
        for index, image in enumerate(images):
            x = 0.06 + 0.29 * index + 0.09 * math.sin(0.35 * self.time + 2 * index)
            x -= 0.00002 * self.ocean.x % 0.1
            place = x * self.width, top + 16 * self.zoom
            self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_mantas(self, surface: float) -> None:
        shift = 0.34 * self.ocean.x + 30 * self.time
        for index in range(int((shift - 200) // 1100), int((shift + 1000) // 1100) + 1):
            x = 1100 * index + 560 - shift
            y = surface + 470 + 170 * math.sin(3 * index) + 20 * math.sin(self.time)
            image = self.mantas[int(5 * self.time + index) % 8]
            self._blit(image, (x * self.zoom, y * self.zoom))

    def _draw_shoal(self, shoal: Shoal) -> None:
        images = self.fish[shoal.kind]
        for index, (x, y, away, up) in enumerate(shoal.fish):
            wave = 6 * math.sin(2.1 * self.time + index)
            place = self._on_screen(shoal.x + x + away, shoal.y + y + up + wave)
            if -60 < place[0] < self.width + 60:
                self._blit(images[int(8 * self.time + index) % 4], place)

    def _draw_surface(self, surface: float) -> None:
        """Section of the water, and its edge full of light"""
        if not -30 < surface < 1310:
            return
        zoom = self.zoom
        count = 24
        points = []
        for index in range(count + 1):
            x = index * 720 / count
            y = surface + self._wave(x + self.ocean.x)
            points.append((x * zoom, y * zoom))
        top = self.current[2].get_at((self.width // 2, 2))
        bottom = (surface + 16) * zoom
        shape = points + [(self.width, bottom), (0, bottom)]
        pygame.draw.polygon(self.screen, top, shape)
        light = mix((255, 255, 255), top, 0.3)
        pygame.draw.lines(
            self.screen,
            light,
            False,
            [(x, y + 7 * zoom) for x, y in points],
            max(1, round(3 * zoom)),
        )
        pygame.draw.lines(
            self.screen, (250, 255, 255), False, points, max(2, round(6 * zoom))
        )

    def _draw_thing(self, thing, near: bool) -> None:
        if thing.done or thing.age < 0:
            return
        place = self._on_screen(thing.x, thing.y)
        if not -100 < place[0] < self.width + 100:
            return
        if thing.kind == world.STAR:
            if not near:
                image = self.star_images[int(9 * self.time + 0.1 * thing.x) % 8]
                self._blit(image, place)
            return
        images = self.ring if thing.kind == world.RING else self.hoop
        float_y = 8 * math.sin(2 * self.time + thing.x) * self.zoom
        self._blit(images[near], (place[0], place[1] + float_y))

    def _draw_family(self) -> None:
        ocean = self.ocean
        for index in (2, 0, 1, 3):
            if index == 3:
                self._draw_hero()
            if index < len(ocean.friends):
                x, y, pose = self._friend_place(index)
                self._draw_dolphin(index + 1, x, y, pose)
        # The smallest one swims in front of the others

    def _draw_hero(self) -> None:
        ocean = self.ocean
        self._draw_dolphin(0, ocean.x, ocean.y, ocean.pose(0))

    def _draw_dolphin(self, skin: int, x: float, y: float, pose) -> None:
        bend = pose.bend
        if y < 0:  # The back follows the curve of the leap
            bend = -0.5 + 0.3 * bend
        step = round((min(max(bend, -1), 1) + 1) / 2 * (BENDS - 1))
        happy = y < -60 or self.over
        image = self.dolphins[skin][step + BENDS * happy]
        angle = pose.angle + 360 * ease(pose.flip)
        angle = round(angle / TURN) * TURN % 360
        self._blit(rotate(image, angle), self._on_screen(x, y))

    def _draw_front(self, surface: float) -> None:
        zoom = self.zoom
        floor = FLOOR - self.camera
        if floor < 1280 + 380:
            shift = 1.5 * self.ocean.x
            for index in range(
                int((shift - 400) // 1300), int((shift + 1100) // 1300) + 1
            ):
                x = 1300 * index + 500 - shift
                image = self.front[index % 3]
                self._blit(image, (x * zoom, (floor + 190) * zoom), 1.0)
        foam = self.splash_images[self.hour > 1.3]
        for x, age, size in self.splashes:
            scale = 0 if size < 0.8 else 1 if size < 1.2 else 2
            images = foam[scale]
            image = images[min(int(age / 0.09), len(images) - 1)]
            place = self._on_screen(x, self._wave(x))
            bottom = 60 * (0.6, 1.0, 1.5)[scale] * zoom
            self._blit(image, (place[0], place[1] + bottom), 1.0)

    def _draw_small_things(self) -> None:
        for x, y, _, _, size in self.drops:
            place = self._on_screen(x, y)
            pygame.draw.circle(self.screen, (236, 250, 255), place, size * self.zoom)
        for x, y, size, _ in self.bubbles:
            self._blit(self.bubble_images[size], self._on_screen(x, y))
        self.sparkles.draw(self.screen)

    def autopilot(self, body: FakeBody) -> None:
        """Dives, then raises the arms"""
        ocean = self.ocean
        if ocean.in_air:
            body.hands = UP if ocean.vy < 260 else WIDE
        elif ocean.going_up or (ocean.power > 0.9 and ocean.y > 650):
            body.hands = UP
        elif body.hands != UP or ocean.y < 30:
            body.hands = DOWN

"""A huge gentle whale throws water: it lifts small friends, and lights the stars"""

import math
import random
from typing import List

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import whale_world as world
from quatro.games.whale_world import STARS, Tale, ease, leap_place
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import dolphin_sprites
from quatro.graphics.animation import whale_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, DIVE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

HORIZON = 690  # On a screen of 720 x 1280
WATER = 1062  # Surface of the sea around the whale
ISLAND_Y = 852  # Bottom of the islands
WIDTHS = (0.55, 0.78, 1.0)  # Of the jet
COLUMN = (118, 256)
PLANTS = (  # kind, x, y, size, amount of water
    (0, -150, 92, 1.0, 0.3),
    (5, -62, 112, 0.9, 0.16),
    (0, 128, 86, 0.82, 0.5),
    (4, 42, 70, 0.95, 0.85),
    (1, -206, 52, 0.8, 0.22),
    (2, -104, 52, 0.95, 0.4),
    (3, -20, 46, 0.85, 0.62),
    (1, 92, 44, 0.95, 0.72),
    (5, 192, 62, 0.8, 0.55),
    (2, 148, 46, 0.8, 0.92),
    (3, 226, 46, 0.75, 0.3),
)
PLANT_SIZES = (0.25, 0.5, 0.75, 0.92, 1.08, 1.0)  # When it grows
CHIMES = tuple(f"chime_{index}" for index in range(5))
GREEN, VIOLET = (40, 190, 110), (120, 50, 150)
HOURS = 20  # Steps of the light between two hours
LEAPS = 15  # Images of the last leap


class WhaleScene(WorldScene):
    MUSIC = "music_whale"
    HINT = DIVE
    HINT_Y = 0.9
    LOADING_COLOR = (110, 190, 226)
    SOUNDS = (
        "bubble",
        "combo",
        "magic",
        "pop",
        "rainfall",
        "shimmer_win",
        "sparkle",
        "splash",
        "whoosh",
        *CHIMES,
    )

    def load(self) -> None:
        self.tale = Tale(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.drops: List[list] = []  # x, y, vx, vy, size
        self.puffs: List[list] = []  # x, y, age, size
        self.bubbles: List[list] = []  # x, age, size
        self.flow = 0.0  # Of the water in the jet
        self.rainbow = 0.0
        self.notes = 0
        self.still_time = self.jump_time = 0.0
        self.shower = 0.0  # 1 = the gulls are in the water
        self.whole = 0.0  # Time since all the stars are lit
        self.surprise = 0.0  # Of the volcano
        self.splash_time = 10.0
        self.hour = 0.0
        self._load_sea()
        self._load_whale()
        self._load_jet()
        self._load_friends()
        self._load_islands()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _size(self, *sides) -> tuple:
        return tuple(max(1, round(side * self.zoom)) for side in sides)

    def _load_sea(self) -> None:
        width, zoom = self.width, self.zoom
        hours = range(4)
        horizon, sea = self._size(HORIZON, 1280 - HORIZON + 4)
        front = self._size(1280 - WATER + 60)[0]
        self.layers = [
            [sprites.create_sky(h, width, horizon, zoom) for h in hours],
            [sprites.create_sea(h, width, sea) for h in hours],
            [sprites.create_front(h, width, front) for h in hours],
        ]
        self.current = [images[0].copy() for images in self.layers]
        self.steps = [0, 0, 0]
        self.auroras = [
            sprites.create_aurora(*self._size(960, 470), seed, colors)
            for seed, colors in (
                (2, (GREEN, VIOLET)),
                (5, ((20, 130, 120), (40, 90, 150))),
            )
        ]
        self.gulls = [
            self._scale(dolphin_sprites.create_gull(wave), 1.15)
            for wave in (-0.7, 0, 0.7, 0)
        ]

    def _load_whale(self) -> None:
        self.whales = {}
        for face in (sprites.REST, sprites.GULP, sprites.BLOW):
            for level in range(sprites.LEVELS):
                image = scaled(sprites.create_whale(level, face), self.zoom)
                self.whales[face, level] = compress(image)
        self.foams = [
            self._scale(sprites.create_foam(470, phase / 6, (130, 200, 232)))
            for phase in range(6)
        ]
        leaper = scaled(sprites.create_leaper(), 0.84 * self.zoom)
        self.leapers = []
        for index in range(LEAPS):
            angle = leap_place(index / (LEAPS - 1))[2]
            self.leapers.append(compress(pygame.transform.rotozoom(leaper, angle, 1.0)))
        self.tail = self._scale(sprites.create_tail(), 0.8)
        self.splash = [
            self._scale(image, 2.3)
            for image in dolphin_sprites.create_splash(
                ((74, 130, 196), (226, 246, 255))
            )
        ]

    def _load_jet(self) -> None:
        zoom = self.zoom
        self.columns, self.crowns = [], []
        for tint, glowing in (((150, 214, 244), False), ((120, 196, 236), True)):
            column = sprites.create_column(*COLUMN, tint)
            crown = sprites.create_crown(tint, glowing)
            columns, crowns = [], []
            for width in WIDTHS:
                size = self._size(COLUMN[0] * width, COLUMN[1])
                columns.append(pygame.transform.smoothscale(column, size))
                crowns.append(
                    [self._scale(image, 0.25 + 0.9 * width) for image in crown]
                )
            self.columns.append(columns)
            self.crowns.append(crowns)
        mist = sprites.create_mist(150, (240, 252, 255))
        self.mist = pygame.transform.smoothscale(mist, self._size(330, 190))
        self.arc = scaled(sprites.create_rainbow(300), zoom)

    def _load_friends(self) -> None:
        kinds = range(world.NUM_KINDS)
        self.friends = [
            [
                scaled(sprites.create_friend(k, happy), 0.86 * self.zoom)
                for happy in (0, 1)
            ]
            for k in kinds
        ]
        self.small_friends = [
            self._scale(sprites.create_friend(k, True), 0.6) for k in kinds
        ]
        self.balloons = [
            [self._scale(sprites.create_balloon(k, lit)) for lit in (False, True)]
            for k in kinds
        ]
        self.small_balloons = [
            self._scale(sprites.create_balloon(k, True), 0.62) for k in kinds
        ]
        basket = sprites.create_basket()
        self.baskets = [self._scale(basket), self._scale(basket, 0.62)]

    def _load_islands(self) -> None:
        self.islands = [self._scale(sprites.create_island(g)) for g in (0, 1)]
        self.plants = [
            [
                self._scale(sprites.create_plant(kind), size * step)
                for step in PLANT_SIZES
            ]
            for kind, _, _, size, _ in PLANTS
        ]
        self.volcanoes = [
            [self._scale(sprites.create_volcano(hot, mood)) for mood in moods]
            for hot, moods in ((True, (0, 1)), (False, (1, 2)))
        ]
        self.smoke = [
            [self._scale(sprites.create_puff(size, color)) for size in (50, 80, 115)]
            for color in ((98, 82, 104), (246, 250, 255))
        ]
        glows = ((120, 110, 60), (70, 90, 110))
        self.glows = [
            scaled(sprites.create_glow(size, color), self.zoom)
            for size, color in zip((120, 70), glows)
        ]
        self.fire = scaled(sprites.create_glow(260, (150, 66, 20)), self.zoom)
        star = dolphin_sprites.create_star
        self.star_images = [
            self._scale(star(size, 0)) for size in (40, 48, 56, 64, 78, 92)
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        tale, motion = self.tale, self.motion
        self.jump_time = 0.9 if motion.jumped else max(0.0, self.jump_time - dt)
        up = motion.is_raised(0) or motion.is_raised(1) or self.jump_time > 0
        side = min(max(motion.side + 0.25 * motion.lean, -1.0), 1.0)
        for event, detail in tale.update(dt, side, motion.dive, up, playing):
            self._handle(event, detail)
        self.score = len(tale.saved) + sum(1 for age in tale.stars if age)
        self._move_small_things(dt)
        self._change_light()
        if playing:
            self._help(dt, up)
            if tale.after > 1.8:
                self.win()

    def _help(self, dt: float, up: bool) -> None:
        tale = self.tale
        active = up or tale.blowing or self.motion.dive > 0.4
        self.still_time = 0.0 if active else self.still_time + dt
        if tale.end is not None or self.hint_time > 0:
            return
        if tale.fill > 0.95 and not up and tale.time < 0.6 * self.duration:
            self.show_hint(ARMS_UP, 0.4)
        elif self.still_time > 5 and tale.fill < 0.5:
            self.still_time = 0.0
            self.show_hint(DIVE, 2.5)

    def _handle(self, event: str, detail) -> None:
        if event == world.BLOW:
            play_sound("whoosh" if detail > 0.45 else "bubble")
            if detail > 0.45:
                play_sound("splash")
        elif event == world.GULP:
            play_sound("bubble")
        elif event == world.CATCH_FRIEND:
            play_sound("pop")
        elif event == world.BOARD:
            play_sound("combo")
            self._sparkle(detail.x, detail.y, 22)
        elif event == world.FALL:
            play_sound("splash")
            self._throw(detail.x, world.SEA, 12, 300)
        elif event == world.BLOOM:
            play_sound(CHIMES[self._next_note()])
            play_sound("magic" if detail == 1.0 else "pop")
            for _ in range(9):
                x = 360 + random.uniform(-230, 230)
                self._sparkle(x, ISLAND_Y - random.uniform(50, 190), 2)
        elif event == world.CALM:
            play_sound("magic")
            play_sound("sparkle")
            self.surprise = 1.3
            for _ in range(16):
                self._puff(360 + random.uniform(-90, 90), 440, random.uniform(0, 0.5))
            self._sparkle(360, 430, 30)
        elif event == world.SPARK:
            play_sound("pop")
        elif event == world.STAR:
            play_sound(CHIMES[self._next_note()])
            self._sparkle(*STARS[detail], 8)
        elif event == world.CONSTELLATION:
            play_sound("magic")
            play_sound("combo")
            self.whole = 0.01
        elif event == world.OUT:
            play_sound("splash")
            play_sound("magic")
            self.splash_time, self.splash_x = 0.0, 200.0
            self._throw(200, WATER, 60, 1150)
        elif event == world.CRASH:
            play_sound("splash")
            play_sound("whoosh")
            self.splash_time, self.splash_x = 0.0, 500.0
            self._throw(500, WATER, 90, 1300)

    def _next_note(self) -> int:
        self.notes = (self.notes + 1) % len(CHIMES)
        return self.notes

    def _sparkle(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            self.sparkles.add(x * self.zoom, y * self.zoom, 330)

    def _throw(self, x: float, y: float, count: int, speed: float) -> None:
        for _ in range(count):
            turn = random.uniform(-0.8, 0.8)
            power = speed * random.uniform(0.35, 1.0)
            velocity = power * math.sin(turn), -power * math.cos(turn)
            self.drops.append([x, y, *velocity, random.uniform(4, 11)])

    def _puff(self, x: float, y: float, delay: float = 0.0) -> None:
        if len(self.puffs) < 26:
            self.puffs.append([x, y, -delay, random.randrange(3)])

    def _move_small_things(self, dt: float) -> None:
        tale = self.tale
        self.sparkles.update(dt)
        self.splash_time += dt
        self.whole += dt if self.whole else 0.0
        self.surprise = max(0.0, self.surprise - dt)
        self.flow += (500 + 900 * tale.pressure) * dt
        sunny = tale.pressure > 0.5 and self.hour < 2.6
        self.rainbow += ((1.0 if sunny else 0.0) - self.rainbow) * min(1, 1.6 * dt)
        if tale.pressure > 0.15 and len(self.drops) < 90:
            for _ in range(2):
                side = random.choice((-1, 1))
                velocity = side * random.uniform(60, 330), -random.uniform(40, 330)
                x = tale.x + side * random.uniform(0, 60)
                self.drops.append([x, tale.top, *velocity, random.uniform(3, 8)])
        for drop in self.drops:
            drop[0] += drop[2] * dt
            drop[1] += drop[3] * dt
            drop[3] += 900 * dt
        limit = WATER + 30
        self.drops = [d for d in self.drops if d[1] < limit]
        here = tale.place(world.VOLCANO, world.NIGHT)
        if abs(here) < 0.9:
            wet = tale.pressure > 0.3 and tale.heat > 0
            if random.random() < (13 if wet else 2.2 * (tale.heat > 0)) * dt:
                x = 360 + 760 * here + random.uniform(-45, 45)
                self._puff(x, ISLAND_Y - 410)
        for puff in self.puffs:
            puff[2] += dt
            if puff[2] > 0:
                puff[0] += (26 * math.sin(3 * puff[2] + puff[3]) - 14) * dt
                puff[1] -= 105 * dt
        self.puffs = [puff for puff in self.puffs if puff[2] < 2.2]
        leaping = tale.end is not None and tale.end > world.DIVE
        if tale.depth > 0.4 and not leaping and random.random() < 16 * dt:
            x = tale.x + random.uniform(-170, 170)
            self.bubbles.append([x, 0.0, random.uniform(7, 19)])
        for bubble in self.bubbles:
            bubble[1] += dt
        self.bubbles = [b for b in self.bubbles if b[1] < 0.8]

    def _change_light(self) -> None:
        """One image at each frame. 0 = morning, 3 = night"""
        progress = self.tale.progress
        self.hour = ease(progress, 0.18, 0.3) + ease(progress, 0.4, 0.5)
        self.hour += ease(progress, 0.58, 0.67)
        step = round(self.hour * HOURS)
        for index, images in enumerate(self.layers):
            if self.steps[index] == step:
                continue
            self.steps[index] = step
            first = min(step // HOURS, 2)
            ratio = step / HOURS - first
            if index == 2:  # Transparent: the closest hour
                self.current[2] = images[first + round(ratio)]
                continue
            self.current[index].blit(images[first], (0, 0))
            images[first + 1].set_alpha(round(255 * ratio))
            self.current[index].blit(images[first + 1], (0, 0))
            images[first + 1].set_alpha(None)
            break

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 0.5, flags=0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5), for 1280 lines"""
        width, height = image.get_size()
        x, y = x * self.zoom - width / 2, y * self.zoom - anchor * height
        if x < self.width and y < self.height and x + width > 0 and y + height > 0:
            self.screen.blit(image, (x, y), special_flags=flags)

    def draw_world(self) -> None:
        tale, zoom = self.tale, self.zoom
        self.screen.blit(self.current[0], (0, 0))
        if self.hour > 2:
            self._draw_night()
        self.screen.blit(self.current[1], (0, round(HORIZON * zoom)))
        if self.hour > 2.5:
            self._draw_reflections()
        self._draw_gulls()
        self._draw_small_balloons()
        self._draw_volcano()
        self._draw_island()
        if self.rainbow > 0.03:
            self.arc.set_alpha(round(255 * self.rainbow))
            self._blit(self.arc, 360 + 0.35 * (tale.x - 360), HORIZON + 12, 1.0)
        for friend in tale.friends:
            self._draw_balloon(friend)
        if tale.leap is not None or tale.after > 0:
            self._draw_leap()
        if tale.end is None or tale.end < world.DIVE or tale.after > 1.5:
            self._draw_whale()
        for friend in tale.friends:
            if friend.state < world.HOPPING:
                self._draw_friend(friend)
        self._draw_small_things()

    def _draw_night(self) -> None:
        light = self.hour - 2
        add = pygame.BLEND_RGB_ADD
        if self.whole or self.tale.end is not None or light > 0.99:
            for index, image in enumerate(self.auroras):
                width = image.get_width()
                speed = (17, -11)[index] * self.zoom
                x = round((speed * self.time) % width) - width
                y = (
                    14 * math.sin(0.4 * self.time + index) + 70 * index - 30
                ) * self.zoom
                while x < self.width:
                    self.screen.blit(image, (x, y), special_flags=add)
                    x += width
        self._draw_stars()

    def _draw_stars(self) -> None:
        """They draw a whale in the sky"""
        tale, zoom = self.tale, self.zoom
        if self.whole:
            count = len(STARS)
            reach = min(count, self.whole / 0.09)
            for index in range(int(reach)):
                start, end = STARS[index], STARS[(index + 1) % count]
                if index == 7:
                    end = STARS[8]
                points = [(x * zoom, y * zoom) for x, y in (start, end)]
                pygame.draw.line(
                    self.screen, (150, 220, 236), *points, max(1, round(4 * zoom))
                )
            x, y = 205 * zoom, 262 * zoom  # Its eye
            pygame.draw.circle(self.screen, (220, 250, 255), (x, y), 7 * zoom)
        for index, (x, y) in enumerate(STARS):
            age = tale.stars[index]
            if not age:
                color = (96, 124, 190)
                twinkle = 4 + 1.5 * math.sin(3 * self.time + index)
                place = x * zoom, y * zoom
                pygame.draw.circle(self.screen, color, place, twinkle * zoom)
                continue
            self._blit(self.glows[0], x, y, flags=pygame.BLEND_RGB_ADD)
            pulse = 1 + math.sin(4 * self.time + 1.7 * index)
            size = 5 if age < 0.15 else 4 if age < 0.3 else round(1 + 0.8 * pulse)
            self._blit(self.star_images[size], x, y)

    def _draw_reflections(self) -> None:
        """Of the stars, on the sea"""
        zoom = self.zoom
        for index, (x, y) in enumerate(STARS):
            if self.tale.stars[index]:
                for step in range(3):
                    wave = 12 * math.sin(2 * self.time + index + 2 * step)
                    row = HORIZON + 22 + 0.28 * (380 - y) + 34 * step
                    half = 17 - 4 * step
                    start = (x + wave - half) * zoom, row * zoom
                    end = (x + wave + half) * zoom, row * zoom
                    color = (196, 206, 170) if step == 0 else (120, 150, 176)
                    width = max(1, round(4 * zoom))
                    pygame.draw.line(self.screen, color, start, end, width)

    def _draw_gulls(self) -> None:
        """They come for a shower"""
        tale = self.tale
        if self.hour > 2.4:
            return
        wet = tale.pressure > 0.3
        self.shower = min(max(self.shower + (0.024 if wet else -0.008), 0.0), 1.0)
        for index in range(4):
            time = 0.9 * self.time + 1.7 * index
            x = 360 + 420 * math.sin(0.33 * time + index)
            y = 250 + 60 * index + 40 * math.sin(time)
            near = ease(self.shower)
            goal = tale.x + 170 * math.cos(1.4 * time), 420 + 50 * math.sin(2 * time)
            x, y = x + (goal[0] - x) * near, y + (goal[1] - y) * near
            self._blit(self.gulls[int(7 * self.time + index) % 4], x, y)

    def _draw_small_balloons(self) -> None:
        """The friends are still there at the end"""
        tale = self.tale
        coming = ease(tale.progress, world.NIGHT, world.NIGHT + 0.08)
        if coming <= 0:
            return
        kinds = sorted(set(tale.saved))
        for index, kind in enumerate(kinds):
            x = (96, 626, 236, 500)[index % 4] + 12 * math.sin(0.6 * self.time + index)
            y = (600, 560, 628, 640)[index % 4] + 9 * math.sin(
                0.9 * self.time + 2 * index
            )
            x += (1 - coming) * (-420 if x < 360 else 420)
            self._blit(self.small_balloons[kind], x, y - 0.62 * 150)
            hop = 7 * abs(math.sin(4 * self.time + index)) * (tale.end is not None)
            self._blit(self.small_friends[kind], x, y + 6 - hop, 0.66)
            self._blit(self.baskets[1], x, y + 16)

    def _draw_island(self) -> None:
        tale = self.tale
        here = tale.place(world.ISLAND, world.VOLCANO)
        if abs(here) >= 1:
            return
        x = 360 + 800 * here
        water = tale.water
        self._blit(self.islands[water > 0.24], x, ISLAND_Y, 1.0)
        for (kind, dx, dy, _, need), images in zip(PLANTS, self.plants):
            grown = (water - need * 0.85) / 0.14
            if grown <= 0:
                continue
            index = len(images) - 1 if grown > 1.3 else int(min(grown, 1) * 4.99)
            sway = 2 * math.sin(1.7 * self.time + dx)
            self._blit(images[index], x + dx + sway * (kind != 5), ISLAND_Y - dy, 1.0)
        self._draw_shore(x, 300)

    def _draw_shore(self, x: float, half: float) -> None:
        """Small waves"""
        zoom = self.zoom
        for index in range(7):
            wave = math.sin(1.6 * self.time + index)
            center = x + (index / 3 - 1) * half * 0.9 + 9 * wave
            rect = pygame.Rect(0, 0, (88 + 16 * wave) * zoom, 9 * zoom)
            rect.center = center * zoom, (ISLAND_Y - 7 + 2 * wave) * zoom
            color = mix((240, 252, 255), (110, 140, 190), max(0.0, self.hour - 2))
            pygame.draw.ellipse(self.screen, color, rect)

    def _draw_volcano(self) -> None:
        tale = self.tale
        here = tale.place(world.VOLCANO, world.NIGHT)
        if abs(here) >= 1:
            return
        x = 360 + 760 * here
        hot = tale.heat > 0
        wet = tale.pressure > 0.3
        shake = 3.5 * math.sin(34 * self.time) * hot * (1.0 if wet else 0.35)
        if hot:
            self._blit(self.fire, x, ISLAND_Y - 410, flags=pygame.BLEND_RGB_ADD)
            image = self.volcanoes[0][wet]
        else:
            image = self.volcanoes[1][self.surprise <= 0]
        self._blit(image, x + shake, ISLAND_Y + 6, 1.0)
        if hot and not wet:
            self._draw_lava(x)
        self._draw_shore(x, 270)

    def _draw_lava(self, x: float) -> None:
        """It is in a bad mood"""
        for index in range(7):
            time = (0.55 * self.time + index / 7) % 1.0
            side = math.sin(7.3 * index)
            place = x + 130 * side * time, ISLAND_Y - 410 - 460 * time * (0.85 - time)
            if place[1] > ISLAND_Y - 330:
                continue
            for color, size in (((255, 120, 60), 12), ((255, 224, 120), 7)):
                center = place[0] * self.zoom, place[1] * self.zoom
                pygame.draw.circle(self.screen, color, center, size * self.zoom)

    def _draw_balloon(self, friend) -> None:
        x = friend.balloon_x + 7 * math.sin(1.1 * self.time + friend.kind)
        y = friend.balloon_y + 8 * math.sin(1.5 * self.time)
        if y < -60:
            return
        self._blit(self.balloons[friend.kind][0], x, y - 150)
        if friend.state >= world.HOPPING:
            inside = friend.hop >= 1
            image = self.friends[friend.kind][1]
            if inside:
                self._blit(image, x, y + 8, 0.66)
            else:
                turned = pygame.transform.rotozoom(image, -round(friend.angle), 1.0)
                self._blit(turned, friend.x, friend.y - 50)
        self._blit(self.baskets[0], x, y + 22)

    def _draw_friend(self, friend) -> None:
        happy = friend.state == world.RIDING
        image = self.friends[friend.kind][happy]
        angle = -round(friend.angle / 3) * 3
        if angle:
            image = pygame.transform.rotozoom(image, angle, 1.0)
        self._blit(image, friend.x, friend.y - 62)
        if friend.state == world.FLOATING:
            rect = pygame.Rect(0, 0, 122 * self.zoom, 20 * self.zoom)
            rect.center = friend.x * self.zoom, (friend.y + 16) * self.zoom
            pygame.draw.ellipse(self.screen, (96, 184, 220), rect)
            rect.inflate_ip(-26 * self.zoom, -9 * self.zoom)
            pygame.draw.ellipse(self.screen, (236, 250, 255), rect)

    def _draw_whale(self) -> None:
        tale = self.tale
        rising = 0.0
        if tale.after > 0:
            rising = 1 - ease(tale.after, 1.5, 2.6)
        breath = 5 * math.sin(1.5 * self.time)
        y = world.BLOWHOLE + world.SINK * tale.depth + breath + 260 * rising
        if tale.blowing or self.over or tale.after > 0:
            face = sprites.BLOW
        else:
            face = sprites.GULP if tale.fill > 0.42 else sprites.REST
        level = round(min(max((tale.fill - 0.3) / 0.7, 0), 1) * (sprites.LEVELS - 1))
        if tale.end is not None:
            level = 0
        x = tale.x
        if tale.blowing:
            x += 2.5 * math.sin(40 * self.time)
        if tale.pressure > 0.04:
            self._draw_jet(x)
        self._blit(self.whales[face, level], x, y - sprites.HOLE, 0.0)
        # The water in front of it
        front = self.current[2]
        surface = WATER + 4 * math.sin(1.1 * self.time)
        self.screen.blit(front, (0, surface * self.zoom))
        if y < WATER - 30:
            image = self.foams[int(6 * self.time) % len(self.foams)]
            self._blit(image, x, surface + 4, 0.66)

    def _draw_jet(self, x: float) -> None:
        tale, zoom, screen = self.tale, self.zoom, self.screen
        night = self.hour > 2.4
        size = 0 if tale.pressure < 0.4 else 1 if tale.pressure < 0.7 else 2
        column = self.columns[night][size]
        width, height = column.get_size()
        top, base = round(tale.top * zoom), round((tale.base + 6) * zoom)
        self._blit(self.mist, x, tale.top + 40)
        y = round(top - self.flow * zoom % height)
        sway = 3 * zoom * math.sin(7 * self.time)
        left = round(x * zoom - width / 2 + sway)
        while y < base:
            start = max(top - y, 0)
            area = (0, start, width, min(height, base - y) - start)
            if area[3] > 0:
                screen.blit(column, (left, y + start), area)
            y += height
        crown = self.crowns[night][size]
        image = crown[int(15 * self.time) % len(crown)]
        scale = 0.25 + 0.9 * WIDTHS[size]
        y = tale.top - sprites.CROWN_TOP * scale
        self._blit(image, x, y, 0.0)

    def _draw_leap(self) -> None:
        """The whale leaves the sea"""
        tale = self.tale
        leap = tale.leap
        if leap is not None:
            x, y, _ = leap_place(leap)
            image = self.leapers[round(leap * (LEAPS - 1))]
            self._blit(image, x, y)
            for index in range(9):  # Water falling from its body
                time = (1.3 * self.time + index / 9) % 1.0
                place = x + 300 * math.sin(5 * index) * 0.9, y + 60 + 330 * time * time
                size = (1 - 0.6 * time) * 10 * self.zoom
                center = place[0] * self.zoom, place[1] * self.zoom
                if place[1] < WATER:
                    pygame.draw.circle(self.screen, (210, 242, 255), center, size)
        if tale.end < world.DIVE + world.LEAP + 0.3:
            self.screen.blit(self.current[2], (0, WATER * self.zoom))
        wave = ease(tale.after, 0.5, 1.0) - ease(tale.after, 1.5, 2.1)
        if wave > 0:  # Its tail says hello
            sway = 24 * math.sin(6 * self.time)
            self._blit(self.tail, 480 + sway, WATER + 330 - 320 * wave, 1.0)
            self.screen.blit(self.current[2], (0, WATER * self.zoom))
        frame = int(self.splash_time / 0.115)
        if frame < len(self.splash):
            self._blit(self.splash[frame], self.splash_x, WATER + 60 * 2.3, 1.0)

    def _draw_small_things(self) -> None:
        tale, zoom, screen = self.tale, self.zoom, self.screen
        hot = tale.heat > 0 and tale.pressure < 0.3
        for x, y, age, size in self.puffs:
            if age > 0:
                images = self.smoke[0 if hot else 1]
                index = min(size, int(age * 2.4)) if age < 1.6 else 0
                self._blit(images[index], x, y)
        night = self.hour > 2.4
        color = (176, 226, 246) if night else (244, 253, 255)
        for x, y, vx, vy, size in self.drops:
            center = x * zoom, y * zoom
            pygame.draw.circle(screen, color, center, size * zoom)
        for x, age, size in self.bubbles:
            y = (WATER + 24 - 20 * age) * zoom
            radius = size * (0.5 + age) * zoom
            width = max(1, round(2.5 * zoom))
            pygame.draw.circle(screen, (214, 244, 255), (x * zoom, y), radius, width)
        for spark in tale.sparks:
            x, y = tale.spark_place(spark)
            self._blit(self.glows[1], x, y, flags=pygame.BLEND_RGB_ADD)
            self._blit(self.star_images[0], x, y)
            if random.random() < 0.5:
                self.sparkles.add(x * zoom, y * zoom, 90)
        self.sparkles.draw(screen)

    def autopilot(self, body: FakeBody) -> None:
        """Fills up, goes below a friend, then blows"""
        tale = self.tale
        targets = [f.x for f in tale.friends if f.state < world.HOPPING]
        x = targets[0] if targets else 360 + 130 * math.sin(0.7 * self.time)
        body.side = min(max((x - 360) / 175, -1.0), 1.0)
        near = not targets or abs(tale.x - x) < 70
        if tale.blowing or (tale.fill > 0.95 and near):
            body.hands = UP
        else:
            body.hands = DOWN

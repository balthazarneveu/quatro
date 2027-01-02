"""The laziest koala of the bush wakes up, and ends up overtaking everybody"""

import math
import random
from functools import lru_cache
from typing import List

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.games import koala_world as world
from quatro.games.koala_world import HOME, KOALA, NEAR, ROAD, TREE, Journey, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import koala_sprites as sprites
from quatro.graphics.animation.koala_sprites import (
    DAWN,
    EVENING,
    GROUND_LIGHTS,
    HORIZON,
    NOON,
    PHASES,
    QUIET,
    SKIES,
    STEPS,
)
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import FLAP, RUN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
FEET = 520.0  # Of the koala, below the horizon. On a screen of 1280 lines
SIZE_STEP = 1.085  # Between two sizes of a picture
TRUNK_X, KOALA_X = 452, 356  # In the tree
HIGH_Y, LOW_Y = 500, 850  # Middle of the koala, up in the tree and at the foot of it
TREE_HORIZON = 830
WIPE = 0.5  # seconds: the dust hides everything, then the next place appears
DUSTS = ((246, 176, 122), (236, 150, 100), (255, 206, 156))
GOLD = ((255, 232, 130), (255, 150, 160), (255, 250, 220))
CHIMES = tuple(f"chime_{index}" for index in range(5))
# Around the last tree: picture, x, y of the feet, size
CUDDLES = (
    (None, 176, 640, 0.56),  # Small koala on the branch
    (sprites.KANGAROO, 166, 1130, 0.98),
    (sprites.EMU, 610, 1090, 0.9),
    (sprites.WOMBAT, 410, 1204, 0.86),
)
BEHIND = 2  # The emu


@lru_cache(maxsize=240)
def resize(image: pygame.Surface, step: int) -> pygame.Surface:
    """Size: power of SIZE_STEP"""
    size = [max(1, round(side * SIZE_STEP**step)) for side in image.get_size()]
    return pygame.transform.smoothscale(image, size)


class Thing:
    """Plant or rock beside the road"""

    def __init__(self, image: int, x: float, depth: float):
        self.image, self.x, self.depth = image, x, depth


class KoalaScene(WorldScene):
    MUSIC = "music_koala"
    HINT = FLAP
    HINT_Y = 0.885
    SOUNDS = (
        "boing",
        "booing",
        "bubble",
        "bump",
        "combo",
        "gallop",
        "land",
        "magic",
        "pop",
        "splash",
        "sparkle",
        "whistle",
        "whoosh",
        "shimmer_win",
        *CHIMES,
    )
    LOADING_COLOR = (255, 190, 150)

    def load(self) -> None:
        self.journey = Journey(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.phase = 0.0
        self.place = TREE  # What is shown
        self.wipe = -1.0  # seconds since the beginning of the cloud of dust
        self.wake_wait, self.run_wait = 7.0, 3.0
        self.drop = -1.0  # Falls on the nose
        self.puffs: List[list] = []  # x, depth, height, age, size, color
        self.petals = [self._create_petal(random.random()) for _ in range(16)]
        self.notes = 0
        self.stars_time = 0.0  # Dizzy
        self.shake = 0.0
        self._load_koala()
        self._load_racers()
        self._load_landscape()
        self._load_trees()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_koala(self) -> None:
        self.runners = []
        for mood in range(5):
            half = [sprites.create_runner(mood, i / PHASES) for i in range(PHASES // 2)]
            images = half + [pygame.transform.flip(i, True, False) for i in half]
            self.runners.append([self._scale(image) for image in images])
        self.leaps = [
            self._scale(sprites.create_leap(mood))
            for mood in (sprites.SLEEPY, sprites.FAST)
        ]
        calm, yawn = sprites.CALM, sprites.YAWN
        self.hugs = {
            name: self._scale(sprites.create_hug(*pose))
            for name, pose in {
                "asleep": ((0, 0), calm),
                "peek": ((0, 1), calm),
                "yawn": ((0, 0), yawn),
                "half": ((0.45, 0.3), calm),
                "scratch1": ((0.45, 0), calm, 1),
                "scratch2": ((0.45, 0), sprites.SMILE, 2),
                "slide": ((1.1, 1.1), sprites.WOW),
                "happy": ((1, 1), sprites.SMILE),
            }.items()
        }
        self.sits = [
            self._scale(sprites.create_sit((1.1, 1.1), sprites.WOW)),
            self._scale(sprites.create_sit((0.42, 0.34), calm)),
        ]
        small = sprites.create_sit((0, 0), sprites.SMILE)
        self.baby = self._scale(small, CUDDLES[0][3])
        self.bubbles = [
            self._scale(sprites.create_bubble(14 + 9 * index)) for index in range(12)
        ]
        self.shadow = self._scale(sprites.create_shadow())

    def _load_racers(self) -> None:
        self.racers = []
        for kind in range(6):
            moods = []
            for mood in (QUIET, sprites.ASTONISHED):
                images = [
                    scaled(sprites.create_racer(kind, step, mood), self.zoom)
                    for step in (0, 1, 3)
                ]
                moods.append([images[0], images[1], images[0], images[2]])
            self.racers.append(moods)
        self.sleepers = {
            kind: self._scale(sprites.create_racer(kind, 0, sprites.ASLEEP), size)
            for kind, _, _, size in CUDDLES[1:]
        }
        self.small_snail = self._scale(
            sprites.create_racer(sprites.SNAIL, 1, QUIET), 0.62
        )

    def _load_landscape(self) -> None:
        zoom = self.zoom
        self.backdrops = [
            scaled(sprites.create_backdrop(mood, sunny=False), zoom).convert()
            for mood in (DAWN, NOON, EVENING)
        ]
        self.sky, self.sky_mood = self.backdrops[0].copy(), None
        self.sun = self._scale(sprites.create_sun())
        ground = self.height - round(HORIZON * zoom)
        self.ground = sprites.RedEarth(self.width, ground, HORIZON * zoom, FEET * zoom)
        pictures = [(sprites.create_gum_tree(seed), 1.75) for seed in (1, 2, 5)]
        pictures += [(sprites.create_tuft(seed), 0.8) for seed in (1, 2)]
        pictures += [(sprites.create_desert_flowers(1), 0.85)]
        pictures += [(sprites.create_rock(3), 1.0), (sprites.create_mound(), 0.9)]
        pictures += [(sprites.create_sign(), 0.95)]
        # Reduced twice in advance: the small sizes are smoother
        self.things = []
        for image, size in pictures:
            image = scaled(image.subsurface(image.get_bounding_rect()), zoom)
            self.things.append((image, size))
        self.log = scaled(sprites.create_log(), zoom)
        self.dust = [scaled(sprites.create_puff(color, 128), zoom) for color in DUSTS]
        self.galahs = [
            self._scale(sprites.create_galah(step), 0.62) for step in range(3)
        ]
        self.roadside: List[Thing] = []
        depth = NEAR
        while depth < 1000:
            self._add_thing(depth)
            depth += 29
        self.next_thing = 0.0

    def _load_trees(self) -> None:
        zoom = self.zoom
        self.trunks, self.meadows, self.perches, self.boughs = [], [], [], []
        for mood, seed in ((DAWN, 3), (EVENING, 9)):
            light = GROUND_LIGHTS[mood]
            trunk = sprites.create_trunk(1180, 104, seed)
            tint = [min(255, int(238 * value)) for value in light]
            trunk.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            self.trunks.append(self._scale(trunk))
            self.meadows.append(self._scale(sprites.create_meadow(mood)))
            self.perches.append(self._scale(sprites.create_perch(light)))
            flowers = 3 if mood == DAWN else 7
            green = (104, 158, 138) if mood == DAWN else (150, 160, 110)
            boughs = [
                sprites.create_bough(560, 440, seed, flowers, green),
                sprites.create_bough(
                    520, 360, seed + 1, flowers, mix(green, (40, 80, 90), 0.2)
                ),
            ]
            self.boughs.append([self._scale(bough) for bough in boughs])
        self.skies = [
            scaled(sprites.create_backdrop(mood, TREE_HORIZON, 180), zoom).convert()
            for mood in (DAWN, EVENING)
        ]

    def _add_thing(self, depth: float) -> None:
        kind = random.choices(range(9), (4, 4, 4, 8, 8, 5, 3, 3, 1))[0]
        near = 640 if kind < 3 else 255
        x = random.choice((-1, 1)) * (near + 620 * random.random() ** 1.6)
        self.roadside.append(Thing(kind, x, depth))

    # Game

    def play(self, dt: float, playing: bool) -> None:
        journey, motion = self.journey, self.motion
        before = journey.position
        running = max(motion.running, 0.6 * min(motion.energy, 1.0))
        events = journey.update(dt, running, motion.energy, motion.jumped, playing)
        for event, detail in events:
            self._handle(event, detail)
        moved = journey.position - before
        stride = (26, 62, 110, 190, 200)[journey.gear]
        self.phase = (
            self.phase + 1.35 * moved / stride * 2.4 ** (journey.gear < 1)
        ) % 1
        if journey.dozing:
            self.phase = 0.35 * self.time % 1
        self.score = journey.overtaken
        self._move_things(dt, moved)
        if playing:
            self._help(dt)
            if journey.progress >= 1:
                self.win()

    def _help(self, dt: float) -> None:
        journey = self.journey
        self.wake_wait -= dt
        if journey.part == TREE:
            if self.wake_wait < 0 and journey.stage in (world.SNORE, world.DOZE):
                self.wake_wait = 6.0
                self.show_hint(FLAP)
        elif journey.part == ROAD and self.place == ROAD:
            self.run_wait -= dt
            if self.motion.running > 0.25:
                self.run_wait = 3.5
                if journey.part_time > 3:
                    self.hint_time = min(self.hint_time, 0.0)
            elif self.run_wait < 0 and journey.progress < world.ROAD_END - 0.1:
                self.run_wait = 7.0
                self.show_hint(RUN, 4.0)

    def _handle(self, event: str, detail) -> None:
        zoom = self.zoom
        if event == world.DROP:
            self.drop = 0.0
        elif event == world.SLEPT:
            play_sound("booing" if random.random() < 0.3 else "bubble")
        elif event in (world.WOKE, world.STAGE):
            play_sound("pop")
        elif event == world.BARK:
            play_sound("whoosh" if detail == 2 else "bump")
            self._scrape(10 + 10 * detail)
        elif event == world.THUD:
            play_sound("land")
            self.stars_time, self.shake = 1.3, 0.4
            place = (KOALA_X - 20) * zoom, (LOW_Y + 190) * zoom
            self.particles.burst(place, DUSTS, 46, 520 * zoom, 15 * zoom, 0.9)
        elif event == world.DEPART:
            self._start_wipe()
            self.show_hint(RUN, 5.0)
        elif event == world.ARRIVED:
            self._start_wipe()
            self.hint_time = 0.0
            play_sound("magic")
        elif event == world.FASTER:
            play_sound(CHIMES[detail])
            play_sound("magic" if detail == world.ROCKET else "gallop")
            self._raise_dust(5 * detail)
            if detail == world.ROCKET:
                play_sound("whoosh")
                for _ in range(24):
                    self.sparkles.add(self.width / 2, 700 * zoom, 620)
        elif event == world.SLOWER:
            play_sound("bubble")
        elif event == world.PASSED:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
            play_sound("combo" if detail.kind >= world.KANGAROO else "sparkle")
            for _ in range(9):
                x = self.width / 2 + detail.side * 200 * zoom
                self.sparkles.add(x, 700 * zoom, 330)
        elif event == world.LATE:
            play_sound("whistle" if detail.kind == world.SNAIL else "pop")
        elif event in (world.LEAPT, world.HOPPED):
            play_sound("boing" if event == world.LEAPT else "pop")
        elif event == world.LANDED:
            play_sound("land")
            self._raise_dust(8 if detail else 3)
        elif event == world.ASLEEP:
            play_sound("bubble")
        elif event == world.CUDDLE:
            play_sound(CHIMES[detail + 1])
            _, x, y, _ = CUDDLES[detail]
            for _ in range(8):
                self.sparkles.add(x * zoom, (y - 130) * zoom, 240)

    def _start_wipe(self) -> None:
        self.wipe = 0.0
        play_sound("whoosh")

    def _scrape(self, count: int) -> None:
        """Pieces of bark"""
        y = HIGH_Y + (LOW_Y - HIGH_Y) * self.journey.slide
        place = TRUNK_X * self.zoom, (y + 120) * self.zoom
        colors = (240, 220, 206), (214, 150, 126), (180, 130, 130)
        self.particles.burst(place, colors, count, 330 * self.zoom, 8 * self.zoom, 0.8)

    def _raise_dust(self, count: int, spread: float = 90) -> None:
        for _ in range(count):
            if len(self.puffs) < 20:
                x = random.uniform(-spread, spread)
                depth = KOALA + random.uniform(2, 14)
                size = random.uniform(0.5, 1.0)
                color = random.randrange(len(DUSTS))
                self.puffs.append([x, depth, random.uniform(0, 30), 0.0, size, color])

    def _create_petal(self, ratio: float) -> list:
        """Threads of the flowers, in the wind"""
        x, y = random.uniform(-0.1, 1.0) * 720, 1400 * ratio - 100
        return [x, y, random.uniform(40, 85), random.uniform(0, 6), random.choice(GOLD)]

    def _move_things(self, dt: float, moved: float) -> None:
        journey = self.journey
        if self.wipe >= 0:
            self.wipe += dt
            if self.wipe > WIPE:
                self.place = journey.part
            if self.wipe > 2.4 * WIPE:
                self.wipe = -1.0
        if self.drop >= 0:
            self.drop += dt
            if self.drop > 0.34:
                self.drop = -1.0
                play_sound("splash")
                x, y = self._nose()
                water = (190, 236, 255), (255, 255, 255)
                self.particles.burst(
                    (x, y), water, 18, 340 * self.zoom, 8 * self.zoom, 0.6
                )
        self.stars_time = max(0.0, self.stars_time - dt)
        self.shake = max(0.0, self.shake - dt)
        for thing in self.roadside:
            thing.depth += moved
        self.roadside = [thing for thing in self.roadside if thing.depth < 1000]
        self.next_thing -= moved
        while self.next_thing < 0:
            self.next_thing += 29
            self._add_thing(NEAR - 1)
        for puff in self.puffs:
            puff[1] += 0.8 * moved
            puff[2] += 42 * dt
            puff[3] += dt
        self.puffs = [puff for puff in self.puffs if puff[3] < 0.95]
        running = journey.part == ROAD and journey.jump is None
        if running and journey.gear >= world.TROT:
            if random.random() < (5, 11, 26)[journey.gear - world.TROT] * dt:
                self._raise_dust(1)
        for petal in self.petals:
            petal[0] += (24 + 20 * math.sin(self.time + petal[3])) * dt
            petal[1] += petal[2] * dt
            if petal[1] > 1290:
                petal[:] = self._create_petal(0.0)
        self.sparkles.update(dt)

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 1.0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5). For 1280 lines"""
        width, height = image.get_size()
        place = x * self.zoom - width / 2, y * self.zoom - anchor * height
        self.screen.blit(image, place)

    def draw_world(self) -> None:
        if self.place == ROAD:
            self._draw_road()
        else:
            self._draw_tree()
        self.sparkles.draw(self.screen)
        if self.wipe >= 0:
            self._draw_wipe()

    def _draw_wipe(self) -> None:
        """Large cloud of dust going up, then away"""
        ratio = self.wipe / WIPE
        rise = ease(ratio, 0.0, 0.95)
        gone = ease(ratio, 1.15, 2.4)
        for layer, color in enumerate((DUSTS[1], DUSTS[0], DUSTS[2])):
            for index in range(15):
                column, row = index % 3, index // 3
                x = 120 + 240 * column + 70 * math.sin(3 * index + layer)
                y = 1280 - (row + 0.3) * 300 * rise + 1100 * (1 - rise) + 60 * layer
                radius = (265 - 42 * layer) * (1 - gone) * min(1.0, 1.4 * rise)
                side = 1 if x > 360 else -1
                x += side * 330 * gone
                if radius > 2:
                    place = x * self.zoom, (y - 120 * gone) * self.zoom
                    pygame.draw.circle(self.screen, color, place, radius * self.zoom)

    # In the tree

    def _koala_y(self) -> float:
        journey = self.journey
        if self.place == HOME:
            return LOW_Y + (HIGH_Y - LOW_Y) * journey.climb
        return HIGH_Y + (LOW_Y - HIGH_Y) * journey.slide

    def _nose(self) -> tuple:
        return (KOALA_X - 34) * self.zoom, (self._koala_y() - 40) * self.zoom

    def _draw_tree(self) -> None:
        home = self.place == HOME
        self.screen.blit(self.skies[home], (0, 0))
        self._draw_galahs(330)
        shake = 5 * math.sin(60 * self.time) * self.shake
        self._blit(self.meadows[home], 360, 1290 + shake)
        for x, y, size in ((90, 905, 0), (640, 930, 1), (250, 880, 2)):
            image = self.things[(3, 5, 6)[size]][0]
            self._blit(image, x, y)
        friends = self.journey.cuddles if home else 0
        if friends > BEHIND:
            self._draw_friend(BEHIND)
        self._blit(self.trunks[home], TRUNK_X, 1115 + shake)
        for side in (-1, 1):
            tuft = self.things[3 + (side > 0)][0]
            self._blit(tuft, TRUNK_X + 66 * side, 1142)
        self._blit(self.perches[home], TRUNK_X - 226, HIGH_Y + 236, 0.5)
        self._draw_lazy(home)
        for index in range(friends):
            if index != BEHIND:
                self._draw_friend(index)
        if home:
            self._draw_last_one()
        sway = 7 * math.sin(0.9 * self.time)
        self._blit(self.boughs[home][1], 590 - sway, 330 + sway / 3)
        self._blit(self.boughs[home][0], 170 + sway, 395 - sway / 3)
        self._draw_petals(home)
        if self.drop >= 0:
            x, y = self._nose()
            self._draw_drop(x, y - (0.34 - self.drop) * 1500 * self.zoom)

    def _draw_lazy(self, home: bool) -> None:
        journey, zoom = self.journey, self.zoom
        y = self._koala_y()
        if not home and journey.stage >= world.SIT or journey.part != self.place:
            dizzy = journey.stage_time < 0.9 and journey.part == TREE
            self._blit(self.sits[0 if dizzy else 1], KOALA_X - 40, LOW_Y + 262)
            if self.stars_time > 0:
                for index in range(5):
                    turn = 5 * self.time + index * math.tau / 5
                    x = (KOALA_X - 40 + 120 * math.cos(turn)) * zoom
                    place = x, (LOW_Y - 130 + 30 * math.sin(turn)) * zoom
                    pygame.draw.circle(self.screen, GOLD[0], place, 11 * zoom)
                    pygame.draw.circle(self.screen, (255, 255, 255), place, 5 * zoom)
            return
        name, bubble = self._choose_pose(home)
        breath = math.sin(1.9 * self.time)
        y += 3 * breath
        if home and 0 < journey.climb < 1:
            y += 9 * math.sin(28 * self.time)
        self._blit(self.hugs[name], KOALA_X, y, 0.5)
        if bubble:
            size = 0.5 + 0.5 * breath
            image = self.bubbles[round(3 + size * 8)]
            x, nose = self._nose()
            half = image.get_width() / 2
            self.screen.blit(image, (x + 8 * zoom, nose - 0.6 * half))

    def _choose_pose(self, home: bool) -> tuple:
        """Name of the picture, and True if the koala is asleep"""
        journey = self.journey
        if home:
            time = journey.part_time
            if time < 2.35:
                return "happy", False
            if time < 3.4:
                return "yawn" if time > 2.6 else "half", False
            return "asleep", True
        stage, time = journey.stage, journey.stage_time
        if stage == world.PEEK:
            awake = 0.34 < time < 1.35
            return ("peek" if awake else "asleep"), False
        if stage == world.YAWN:
            return ("yawn" if 0.3 < time < 1.35 else "half"), False
        if stage == world.SCRATCH:
            return ("scratch2" if int(9 * time) % 2 else "scratch1"), False
        if stage == world.SLIDE:
            ratio = time / world.MIN_TIMES[stage]
            if ratio > 0.72:
                return "slide", False
            # It falls asleep between two slides
            resting = 0.22 < ratio < 0.36 or 0.54 < ratio < 0.68
            return ("asleep" if resting else "half"), False
        return "asleep", True

    def _draw_friend(self, index: int) -> None:
        """Comes from the side, in a few hops"""
        kind, x, y, _ = CUDDLES[index]
        age = self.journey.part_time - 4.1 - 0.75 * index
        ratio = ease(age, 0, 0.9)
        side = -1 if x < 360 else 1
        hop = abs(math.sin(3 * math.pi * ratio)) * 70 * (ratio < 1)
        x += side * 420 * (1 - ratio)
        breath = 3 * math.sin(1.9 * self.time + index)
        image = self.baby if kind is None else self.sleepers[kind]
        self._blit(image, x, y - hop + breath)

    def _draw_last_one(self) -> None:
        """The snail is the last one, of course"""
        time = self.journey.part_time - 6.2
        if time > 0:
            x = 800 - 42 * min(time, 4.4) - 3 * math.sin(6 * time)
            self._blit(self.small_snail, x, 1256)

    def _draw_drop(self, x: float, y: float) -> None:
        zoom = self.zoom
        for color, size in (((90, 160, 210), 13), ((190, 236, 255), 10)):
            pygame.draw.circle(self.screen, color, (x, y), size * zoom)
            tip = (x, y - 2.2 * size * zoom)
            sides = [
                (x + s * 0.86 * size * zoom, y - 0.5 * size * zoom) for s in (-1, 1)
            ]
            pygame.draw.polygon(self.screen, color, [tip, *sides])
        pygame.draw.circle(
            self.screen, (255, 255, 255), (x - 4 * zoom, y - 3 * zoom), 3 * zoom
        )

    def _draw_petals(self, home: bool) -> None:
        for x, y, speed, phase, color in self.petals[: 16 if home else 8]:
            turn = 2 * self.time + phase
            dx, dy = 9 * math.cos(turn), 6 * math.sin(1.3 * turn)
            start = (x - dx) * self.zoom, (y - dy) * self.zoom
            end = (x + dx) * self.zoom, (y + dy) * self.zoom
            pygame.draw.line(
                self.screen, color, start, end, max(1, round(3 * self.zoom))
            )
            pygame.draw.circle(self.screen, GOLD[0], end, 4 * self.zoom)

    def _draw_galahs(self, y: float) -> None:
        for index in range(5):
            x = 860 - (52 * self.time + 62 * index) % 1300
            wave = 16 * math.sin(1.7 * self.time + index)
            place = y + 40 * abs(index - 2) + wave
            step = int(8 * self.time + index) % 4
            self._blit(self.galahs[(0, 1, 2, 1)[step]], x, place, 0.5)

    # On the road

    def _project(self, x: float, depth: float) -> tuple:
        """Position for 1280 lines, and scale"""
        scale = KOALA / depth
        return 360 + x * scale, HORIZON + FEET * scale, scale

    def _sprite(self, image, x: float, y: float, scale: float) -> None:
        """Another size of this picture. y: bottom"""
        step = round(math.log(max(scale, 0.02)) / math.log(SIZE_STEP))
        size = SIZE_STEP**step * self.zoom / self.zoom
        half = image.get_width() * size / 2
        x *= self.zoom
        if x + half < 0 or x - half > self.width:
            return
        if y * self.zoom - image.get_height() * size > self.height:
            return
        image = resize(image, step)
        place = x - half, y * self.zoom - image.get_height()
        self.screen.blit(image, place)

    def _mood(self) -> tuple:
        """Two skies, and how much of the second one"""
        progress = self.journey.progress
        if progress < 0.55:
            return DAWN, NOON, round(32 * ease(progress, 0.3, 0.42)) / 32
        return NOON, EVENING, round(32 * ease(progress, 0.6, 0.76)) / 32

    def _draw_road(self) -> None:
        journey, zoom = self.journey, self.zoom
        first, second, ratio = self._mood()
        if self.sky_mood != (first, second, ratio):  # A few times per second at most
            self.sky_mood = first, second, ratio
            self.sky.blit(self.backdrops[first], (0, 0))
            image = self.backdrops[second]
            image.set_alpha(round(255 * ratio))
            self.sky.blit(image, (0, 0))
            image.set_alpha(None)
        self.screen.blit(self.sky, (0, 0))
        turn = ease(journey.progress, 0.2, world.ROAD_END)
        x = 110 + 500 * turn
        self._blit(self.sun, x, 236 - 150 * math.sin(math.pi * turn), 0.5)
        self._draw_galahs(120)
        light = [
            a + (b - a) * ratio
            for a, b in zip(GROUND_LIGHTS[first], GROUND_LIGHTS[second])
        ]
        haze = mix(SKIES[first][3], SKIES[second][3], ratio)
        self.ground.draw(
            self.screen, journey.position, round(HORIZON * zoom), light, haze
        )
        items = [(t.depth, 0, t) for t in self.roadside]
        items += [(racer.depth, 1, racer) for racer in journey.racers]
        items += [(log.depth, 2, log) for log in journey.logs]
        items += [(puff[1], 3, puff) for puff in self.puffs]
        items += [(KOALA, 4, None)]
        items.sort(key=lambda item: -item[0])
        draw = (
            self._draw_thing,
            self._draw_racer,
            self._draw_log,
            self._draw_puff,
            self._draw_runner,
        )
        for _, kind, item in items:
            draw[kind](item)
        if journey.level > 2.7:
            self._draw_speed(min(1.0, (journey.level - 2.7) / 1.1))

    def _draw_thing(self, thing: Thing) -> None:
        if thing.depth < NEAR:
            return
        x, y, scale = self._project(thing.x, thing.depth)
        image, size = self.things[thing.image]
        self._sprite(image, x, y, scale * size)

    def _draw_log(self, log) -> None:
        if log.depth > NEAR:
            self._sprite(self.log, *self._project(0, log.depth))

    def _draw_racer(self, racer) -> None:
        x, y, scale = self._project(racer.side * 232, racer.depth)
        # Those who are overtaken appear from below
        if racer.rate > 0:
            y += 800 * (1 - ease(racer.age, 0.0, 0.55))
        pace = 1.6 if racer.kind < world.KANGAROO else 2.6
        phase = pace * self.time + 0.3 * racer.side
        image = self.racers[racer.kind][racer.passed and racer.rate > 0]
        image = image[int(phase * STEPS) % STEPS]
        foot = (sprites.RACER_SIZE[1] - sprites.RACER_FEET) * scale
        if racer.kind == world.KANGAROO:
            y -= 74 * abs(math.sin(math.pi * phase)) * scale
        size = scale * (0.92 if racer.kind != world.SNAIL else 0.78)
        self._sprite(image, x, y + foot, size)

    def _draw_puff(self, puff) -> None:
        x, depth, height, age, size, color = puff
        x, y, scale = self._project(x, depth)
        size *= (0.7 + 1.5 * age) * min(1.0, 5 * (0.95 - age)) * scale
        if size > 0.1:
            self._sprite(self.dust[color], x, y + (36 - height) * scale, 1.5 * size)

    def _draw_runner(self, _) -> None:
        journey = self.journey
        gear = journey.gear
        shake = 4 * math.sin(47 * self.time) * (gear == world.ROCKET)
        x = 360 + 30 * self.motion.side + shake
        y = HORIZON + FEET - journey.height
        self._blit(self.shadow, x, HORIZON + FEET, 0.5)
        if journey.jump is not None:
            image = self.leaps[gear >= world.TROT]
        else:
            mood = (sprites.SLEEPY, sprites.SLEEPY, sprites.AWAKE, sprites.FAST)
            mood = sprites.DOZING if journey.dozing else (*mood, sprites.ROCKET)[gear]
            image = self.runners[mood][int(self.phase * PHASES) % PHASES]
        foot = sprites.RUN_SIZE[1] - sprites.RUN_FEET
        self._blit(image, x, y + foot)
        if journey.dozing:
            size = 0.5 + 0.5 * math.sin(1.9 * self.time)
            bubble = self.bubbles[round(3 + size * 8)]
            self._blit(bubble, x + 46, y - 196, 0.5)

    def _draw_speed(self, power: float) -> None:
        """White lines from the horizon"""
        middle = Vector(360, HORIZON + 130)
        for index in range(round(22 * power)):
            angle = 137.5 * index + 9 * int(18 * self.time + index)
            direction = Vector(1, 0).rotate(angle)
            far = 430 + 190 * ((7 * self.time + 0.37 * index) % 1)
            start = middle + direction * far
            end = middle + direction * (far + 330)
            across = direction.rotate(90) * (3 + 5 * power)
            points = [start, end + across, end - across]
            points = [point * self.zoom for point in points]
            pygame.draw.polygon(self.screen, (255, 250, 236), points)

    def autopilot(self, body: FakeBody) -> None:
        """Waves the arms, then runs and jumps"""
        journey = self.journey
        body.stop()
        if journey.part == TREE:
            body.flap(self.time)
        elif journey.part == ROAD:
            if journey.part_time < 4:  # Lazy, like the koala
                return
            if self.time % 7 < 0.3:
                body.jump = 0.6
            else:
                body.run(self.time)

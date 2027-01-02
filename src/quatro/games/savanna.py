"""A young lion runs through the dry savanna: its roar brings the rain and the life back."""

import ctypes
import math
import random
import time
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import pygame

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.savanna_world import (
    BLOOM,
    CLIMB,
    DONE,
    GREAT,
    HOP,
    INHALE,
    LAND,
    LAST_ROAR,
    LEAP,
    LOG,
    MAX_X,
    RAMP,
    ROAR,
    ROARING,
    RUNNING,
    SMALL_ROAR,
    SMALL_ROAR_RADIUS,
    SPEED,
    SPLASH,
    WAITING,
    WAVE,
    Savanna,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import savanna_sprites as sprites
from quatro.graphics.animation.savanna_land import HAZES, SavannaLand, create_sky
from quatro.graphics.animation.savanna_scenery import (
    FRIENDS,
    LAKE_PLACES,
    Bird,
    Friend,
    Item,
    choose_slot,
    place_items,
)
from quatro.graphics.flight_view import Billboard, FlightView
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE, PLANE
from quatro.sound.sound import play_sound

LION_SCALE = 7.4  # Pixels per unit
LION_SIZE = LION_SCALE / 8.6  # See script/create_savanna_sprites.py
CAMERA_BACK, CAMERA_UP = 700 / LION_SCALE, 58.0  # From the camera to the lion
HORIZON = 0.4  # Relative to the height of the screen
STRIDE = 84.0  # Length of a gallop
VIEW_AHEAD = 1050.0
RAIN_TIME = 3.8  # seconds
NUM_DROPS = 80
PREPARE_TIME = 0.0012  # seconds at each frame, for the next images
MELODY = tuple(f"chime_{index}" for index in range(5))
GOLD = [(255, 236, 160), (255, 206, 100), (255, 250, 226)]
WATER = [(190, 232, 246), (240, 252, 255), (130, 200, 230)]
PETALS = [(255, 130, 140), (255, 190, 90), (230, 150, 240), (255, 246, 232)]
# Distance at which the sprites disappear: they have left the screen, or almost
NEAREST = {"grass": 56, "rock": 42, "log": 44, "flower": 44, "mound": 70, "bush": 84}
GRASS_WIDTH = 25.0


def release_memory() -> None:
    """Give the memory of the deleted images back to the system: 30 MB"""
    trim = getattr(ctypes.CDLL(None), "malloc_trim", None)
    if trim:
        trim(0)


# Same images in all the landscapes
COMMON = ("grass", "flower", "flamingo_fly", "egret_fly", "_run", "_still")


def crop(image: pygame.Surface, x: float, y: float) -> tuple:
    """Without the transparent borders. x, y: origin"""
    rect = image.get_bounding_rect()
    image = image.subsurface(rect).copy()
    image.set_alpha(255, pygame.RLEACCEL)
    return image, x - rect.x, y - rect.y


class SavannaScene(WorldScene):
    MUSIC = "music_savanna"
    HINT = MOVE_SIDE
    SOUNDS = (
        "shimmer_win",
        "lion_roar",
        "lion_growl",
        "gallop",
        "warm_rain",
        "land",
        "whoosh",
        "splash",
        "magic",
        "flap",
        "sparkle",
        *MELODY,
    )
    LOADING_COLOR = (250, 206, 150)

    def load(self) -> None:
        self.savanna = Savanna(self.duration)
        with ThreadPoolExecutor(1) as pool:
            regions = SavannaLand.list_regions(self.savanna)
            sky = pool.submit(create_sky, self.zoom, regions)
            self.land = SavannaLand(self.savanna)
            self.items = place_items(self.savanna, self.land)
            self.view = FlightView(self.screen, self.land.ground, sky.result())
        self.places = [item.z for item in self.items]
        self.sample = pygame.Surface((8, 8), 0, self.screen)
        self._load_lion()
        self._load_sprites()
        self.friends: List[Friend] = []
        self.birds: List[Bird] = []
        self.puffs: List[list] = []  # x, y, z, age, kind
        self.circles: List[list] = []  # Small green circles: x, z, radius, end
        self.wave_time: Optional[float] = None  # Since the last great roar
        self.wave_rock = -1
        self.filled = -1  # Last rock whose land is entirely green
        self.alive_zones: List[tuple] = []
        self.stride = self.angle = 0.0
        self.rings: List[float] = []
        self.rain = 0.0
        self.drops = [
            [random.random(), random.random(), random.uniform(0.6, 1.3)]
            for _ in range(NUM_DROPS)
        ]
        self.note = self.since_dust = 0
        self.help_leaps = 3  # Obstacles for which the gesture is shown
        self.gathering: Optional[float] = None  # Time since the friends go to the lake
        self.move_camera()
        release_memory()
        self._prepare(0.35)

    # Images

    def _load_lion(self) -> None:
        def load(name: str):
            images, _, anchor = sprites.load_set(name)
            zoom = self.zoom * LION_SIZE
            images = [pygame.transform.smoothscale_by(image, zoom) for image in images]
            width, height = images[0].get_size()
            return [crop(i, anchor[0] * width, anchor[1] * height) for i in images]

        self.lion = {name: load(f"lion_{name}") for name in ("run", "leap", "roar")}
        self.flipped = {}
        for name in ("run", "leap"):
            self.flipped[name] = [
                crop(
                    pygame.transform.flip(image, True, False), image.get_width() - x, y
                )
                for image, x, y in self.lion[name]
            ]
        self.shadows = [
            sprites.create_shadow(round(size * self.zoom)) for size in (164, 134, 106)
        ]
        self.ring_images = sprites.create_rings(self.zoom)
        for images in (*self.lion.values(), *self.flipped.values()):
            for image, _, _ in images:
                self.sample.blit(image, (0, 0))

    def _load_sprites(self) -> None:
        self.pictures = {}  # name: images, width, anchor
        names = ["grass", "acacia", "baobab", "bush", "kopje", "rock"]
        names = [f"{name}_{state}" for name in names for state in ("dry", "green")]
        names += ["log", "mound", "flower", "meerkat", "flamingo_fly", "flamingo_still"]
        for kind in ("impala", "zebra", "giraffe", "elephant"):
            names += [f"{kind}_{gait}" for gait in ("run", "walk", "still")]
        for name in names:
            self.pictures[name] = sprites.load_set(name)
        images, _, anchor = self.pictures["grass_dry"]
        for name in ("grass_dry", "grass_green"):
            images, _, anchor = self.pictures[name]
            self.pictures[name] = images, GRASS_WIDTH * 230 / 200, anchor
        images, width, anchor = self.pictures["flamingo_fly"]
        self.pictures["egret_fly"] = sprites.whiten(images), width, anchor
        haze = HAZES[0]
        self.dust = {
            kind: [Billboard(i, 15, haze, (0.5, 0.5)) for i in sprites.create_puffs(c)]
            for kind, c in (("dust", (240, 206, 158)), ("drops", (214, 238, 240)))
        }
        self.glow = Billboard(sprites.create_glow((255, 236, 170)), 1, haze, (0.5, 0.5))
        self.boards = {}
        # Prepared little by little: they are needed later
        self.jobs = []
        regions = self.land.regions
        for state in ("dry", "green"):
            for index in range(8):
                self._plan(f"grass_{state}", index, 0, index >= 4, 60, 420)
            for name, nearest in (("acacia", 130), ("bush", 84), ("kopje", 130)):
                count = len(self.pictures[f"{name}_{state}"][0])
                for index in range(count):
                    self._plan(
                        f"{name}_{state}", index, regions[0], False, nearest, 1100
                    )
            self._plan(f"rock_{state}", 0, regions[0], False, 42, 700)
        self._plan("log", 0, regions[0], False, 44, 700)
        for index in range(6):
            self._plan("flower", index, 0, False, 50, 420)
        self.jobs.reverse()

    def board(self, name: str, index: int, region: int, mirror=False) -> Billboard:
        key = name, index, region, mirror
        board = self.boards.get(key)
        if board is None:
            images, width, (x, y) = self.pictures[name]
            image = images[index]
            if mirror:
                image, x = pygame.transform.flip(image, True, False), 1 - x
            board = self.boards[key] = Billboard(image, width, HAZES[region], (x, y))
            if name.startswith(("rock", "log", "grass")):  # Less memory
                board.step *= 1.6
        return board

    def _plan(self, name, index, region, mirror, nearest, furthest) -> None:
        board, focal = self.board(name, index, region, mirror), self.view.focal
        first = round(math.log(focal / furthest) / board.step)
        last = round(math.log(focal / nearest) / board.step)
        scales = [math.exp(level * board.step) for level in range(first, last + 1)]
        self.jobs += [(board, scale) for scale in scales]

    def _prepare(self, duration: float) -> None:
        end = time.perf_counter() + duration
        while self.jobs and time.perf_counter() < end:
            board, scale = self.jobs.pop()
            # The first drawing compresses the image: not during the game
            self.sample.blit(board.get(scale, self.view.focal), (0, 0))

    def _forget(self) -> None:
        """Free the memory of the landscapes left behind"""
        region = self.land.region_at(self.savanna.position - 200)
        for key in list(self.boards):
            if key[2] < region and not any(name in key[0] for name in COMMON):
                del self.boards[key]
        release_memory()

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, savanna = self.motion, self.savanna
        steering = 1.25 * motion.side + 0.3 * motion.lean
        leap = motion.jumped or motion.arms_up
        # Without a camera, the arms are always open
        roar = motion.body_control is not None and (
            motion.spread > 0.6 or motion.arms_wide
        )
        events = savanna.update(dt, steering, leap, roar, playing)
        for event, place in events:
            self._react(event, place)
        self._spread_life(dt)
        self._move_weather(dt)
        self._animate(dt)
        self.move_camera()
        self._prepare(PREPARE_TIME)
        if playing:
            self._help()

    def _help(self) -> None:
        """Show the right gesture at the right time"""
        savanna = self.savanna
        if savanna.state == WAITING and not self.over:
            self.show_hint(PLANE, 0.3)
            return
        obstacle = savanna.next_obstacle()
        if obstacle and self.help_leaps > 0 and savanna.leap is None:
            ahead = (obstacle.start - savanna.position) / SPEED
            if 0.2 < ahead < 2.4:
                self.show_hint(ARMS_UP, 0.3)

    def _react(self, event: str, place: float) -> None:
        zoom, savanna = self.zoom, self.savanna
        burst = self.particles.burst
        x, y, _ = self.view.project(*self.lion_place) or (self.width / 2, 900, 1)
        if event == LEAP:
            play_sound("whoosh")
        elif event == GREAT:
            self.help_leaps -= 1
            play_sound("sparkle")
            burst((x, y - 60 * zoom), GOLD, 24, 420 * zoom, 8 * zoom, 0.9)
        elif event in (HOP, CLIMB):
            self.help_leaps = max(self.help_leaps, 1)
            play_sound("whoosh")
        elif event == SPLASH:
            self.help_leaps = max(self.help_leaps, 1)
            alive = self._is_alive(place)
            play_sound("splash" if alive else "land")
            burst((x, y), WATER if alive else GOLD, 30, 460 * zoom, 9 * zoom, 0.8)
        elif event == LAND:
            play_sound("land")
            for _ in range(7):
                self._add_puff(random.uniform(-9, 9), random.uniform(-4, 8))
        elif event == BLOOM:
            self._bloom(place)
        elif event == SMALL_ROAR:
            play_sound("lion_growl")
            self.rings = [0.0, -0.16]
            there = savanna.course.x(place) + savanna.x
            self.circles.append([there, place + 30, 0.0, SMALL_ROAR_RADIUS])
            self._scare_birds(place)
        elif event == WAVE:
            self._start_wave()
        elif event == DONE:
            self.win(3)

    def _bloom(self, place: float) -> None:
        zoom, savanna = self.zoom, self.savanna
        self.note = (self.note + 1) % len(MELODY)
        play_sound(MELODY[self.note])
        for flower in savanna.flowers:
            if flower.position == place:
                x = savanna.course.x(place) + flower.x
                x += 8 if flower.x > 0 else -8
                self.circles.append([x, place, 0.0, 30.0])
                point = self.view.project(x, 9, place)
                if point:
                    colors = PETALS + GOLD
                    burst = self.particles.burst
                    burst(point[:2], colors, 14, 300 * zoom, 7 * zoom, 0.8)

    def _start_wave(self) -> None:
        savanna = self.savanna
        play_sound("lion_roar")
        self.wave_time, self.wave_rock = 0.0, savanna.roars
        self.rings = [0.0, -0.22, -0.44, -0.9, -1.12, -1.34]
        self._scare_birds(savanna.rock)
        if savanna.last:
            play_sound("magic")
            for index in range(9):  # Flamingos on the lake
                x, z = random.uniform(-110, 110), savanna.length + 190
                delay = 0.7 + 0.12 * index
                x += savanna.course.x(savanna.length)
                self.birds.append(Bird(x, 4, z + 9 * index, "flamingo", delay))
            return
        play_sound("warm_rain")
        group = FRIENDS[self.land.region_at(savanna.rock - 50)]
        taken = len(self.friends)
        for index, kind in enumerate(group):
            friend = Friend(kind, taken + index, savanna.rock)
            friend.slot = choose_slot(kind, [other.slot for other in self.friends])
            self.friends.append(friend)

    def _scare_birds(self, place: float) -> None:
        """They fly away from the trees, and come back later"""
        for index in range(6):
            side = -1 if index % 2 else 1
            x = self.savanna.course.x(place) + side * random.uniform(40, 120)
            z = place + random.uniform(150, 300)
            self.birds.append(Bird(x, random.uniform(14, 34), z, "egret", 0.09 * index))
        play_sound("flap")

    def _is_alive(self, z: float) -> bool:
        return any(start < z < end for start, end in self.alive_zones)

    def _spread_life(self, dt: float) -> None:
        """Green circles on the ground, and the trees inside"""
        savanna, greening = self.savanna, self.land.greening
        for circle in self.circles:
            x, z, radius, end = circle
            circle[2] = min(radius + 110 * dt, end)
            greening.spread(x, z, radius, circle[2], 0.0)
            self._wake_up(x, z, circle[2])
        self.circles = [circle for circle in self.circles if circle[2] < circle[3]]
        if self.wave_time is None:
            return
        before = self.wave_time
        self.wave_time += dt
        rock = self.wave_rock
        z = savanna.rocks[rock]
        x, limit = savanna.course.x(z), savanna.alive_limit(rock)
        radius = savanna.radius
        if self.filled < rock:
            if radius is not None and radius < min(limit - z, 900):
                last = 0.0 if before == 0 else self.last_radius
                greening.spread(x, z, last, radius)
                self._wake_up(x, z, radius)
                self.last_radius = radius
            else:
                greening.fill(z - 60, limit)
                self.alive_zones.append((z - 60, limit))
                self.filled = rock
                first = bisect_left(self.places, z - 60)
                for item in self.items[first : bisect_left(self.places, limit)]:
                    item.born = self.time if item.born is None else item.born
                self._forget()
                self._plan_next(rock)

    def _wake_up(self, x: float, z: float, radius: float) -> None:
        first = bisect_left(self.places, z - radius)
        last = bisect_left(self.places, z + radius)
        for item in self.items[first:last]:
            if item.born is None and math.hypot(item.x - x, item.z - z) < radius:
                item.born = self.time

    def _plan_next(self, rock: int) -> None:
        """Images of the next landscape"""
        regions = self.land.regions
        region = regions[min(rock + 1, len(regions) - 1)]
        if region in regions[: rock + 1]:
            return
        for state in ("dry", "green"):
            self._plan(f"rock_{state}", 0, region, False, 42, 700)
            for name in ("acacia", "bush", "baobab", "kopje"):
                for index in range(len(self.pictures[f"{name}_{state}"][0])):
                    self._plan(f"{name}_{state}", index, region, False, 130, 1100)
        self.jobs.reverse()

    def _move_weather(self, dt: float) -> None:
        age, rock = self.wave_time, self.wave_rock
        raining = age is not None and 0.5 < age < RAIN_TIME
        raining = raining and rock < self.savanna.num_rocks
        self.rain += ((1.0 if raining else 0.0) - self.rain) * min(1.0, dt / 0.5)
        if age is not None and rock < self.savanna.num_rocks:
            # Rain, then the rainbow, then the next sky
            steps = ease(age / 1.3) + ease((age - RAIN_TIME + 0.4) / 1.6)
            self.view.sky.set_mood(3 * rock + steps + ease((age - 10.5) / 3))
        for drop in self.drops:
            drop[1] += 1.7 * drop[2] * dt
            drop[0] -= 0.12 * drop[2] * dt
            if drop[1] > 1:
                drop[0], drop[1] = random.uniform(0, 1.15), random.uniform(-0.15, 0)

    def _animate(self, dt: float) -> None:
        savanna = self.savanna
        running = savanna.state == RUNNING and savanna.leap is None
        if running:
            before = self.stride
            self.stride += savanna.speed * dt / STRIDE
            if int(before + 0.35) != int(self.stride + 0.35):
                play_sound("gallop")
            self.since_dust += dt
            if self.since_dust > 0.09:
                self.since_dust = 0.0
                self._add_puff(random.uniform(-5, 5), -6.0)
        self.angle += (30 * savanna.turn - self.angle) * min(1.0, dt / 0.08)
        for puff in self.puffs:
            puff[1] += 6 * dt
            puff[3] += dt
        self.puffs = [puff for puff in self.puffs if puff[3] < 0.75]
        self.rings = [age + dt for age in self.rings if age < 1.1]
        for bird in self.birds:
            bird.update(dt)
        self.birds = [bird for bird in self.birds if bird.age < 7]
        if self.gathering is not None:
            self.gathering += dt
        elif savanna.position > savanna.length - RAMP - 190:
            self.gathering = 0.0
        for friend in self.friends:
            friend.age += dt

    def _add_puff(self, dx: float, dz: float) -> None:
        x, y, z = self.lion_place
        kind = "drops" if self._is_alive(z) else "dust"
        self.puffs.append([x + dx, y + 2, z + dz, 0.0, kind])

    # View

    @property
    def lion_place(self):
        savanna = self.savanna
        z = savanna.position
        return savanna.course.x(z) + savanna.x, savanna.y, z

    def move_camera(self) -> None:
        savanna, view = self.savanna, self.view
        z = savanna.position
        ramp = ease((z - savanna.length + RAMP) / RAMP)
        yaw = math.atan(savanna.course.slope(z + 60)) * (1 - ramp)
        ground = savanna.ground(z)
        y = CAMERA_UP + ground + 0.35 * (savanna.y - ground) + 6 * ramp
        x = savanna.course.x(z) + 0.62 * savanna.x - CAMERA_BACK * math.sin(yaw)
        view.horizon = HORIZON * self.height
        view.look(x, y, z - CAMERA_BACK * math.cos(yaw), yaw, -0.035 * savanna.turn)
        view.heading = yaw

    def draw_world(self) -> None:
        view, savanna = self.view, self.savanna
        if savanna.position > savanna.length - 1500:
            view.add_facets(self.land.facets, -70)
        self._place_items()
        self._place_course()
        self._place_friends()
        for bird in self.birds:
            if bird.age > 0:
                name = f"{bird.kind}_fly"
                board = self.board(
                    name, int(9 * bird.age + bird.phase) % 8, 0, bird.left
                )
                view.add_sprite(board, bird.x, bird.y, bird.z, 100, 0.9)
        for x, y, z, age, kind in self.puffs:
            board = self.dust[kind][min(int(age / 0.75 * 5), 4)]
            view.add_sprite(board, x, y, z, 50, 0.6 + 1.1 * age)
        # In front of the part of the great rock where it stands
        closer = 26 if savanna.position > savanna.length - RAMP else 0.5
        view.add(CAMERA_BACK - closer, self._draw_lion)
        view.draw_background()
        view.draw_items()
        self._draw_rings()
        if self.rain > 0.03:
            self._draw_rain()

    def _place_items(self) -> None:
        view, now = self.view, self.time
        first = bisect_left(self.places, view.z + 40)
        last = bisect_left(self.places, view.z + VIEW_AHEAD)
        for item in self.items[first:last]:
            if item.name == "grass":
                if item.z - view.z < 360:
                    self._place_grass(item)
            elif item.name == "herd":
                self._place_herd(item)
            elif item.name == "flamingo":
                self._place_flamingo(item)
            elif item.name in ("mound", "meerkat"):
                index = item.index
                if item.name == "meerkat":
                    index = int(0.7 * now + item.phase) % 2
                board = self.board(item.name, index, item.region)
                view.add_sprite(board, item.x, item.y, item.z, 70)
            else:
                self._place_plant(item)

    def _place_plant(self, item: Item) -> None:
        """The dry one, then the green one which grows over it"""
        nearest = NEAREST.get(item.name, 105)
        where = item.x, 0, item.z, nearest
        growth = 0.0 if item.born is None else (self.time - item.born) / 0.7
        if growth < 1:
            board = self.board(f"{item.name}_dry", item.index, item.region)
            self.view.add_sprite(board, *where)
        if growth > 0:
            board = self.board(f"{item.name}_green", item.index, item.region)
            size = 1.0
            if growth < 1:  # A bit too large, then back to its size
                size = 0.35 + 0.65 * ease(growth) + 0.12 * math.sin(math.pi * growth)
                where = item.x, 0, item.z - 0.5, nearest
            self.view.add_sprite(board, *where, size)

    def _place_grass(self, item: Item) -> None:
        wind = math.sin(1.7 * self.time + 0.03 * item.z + item.phase)
        bend = 0 if wind < -0.4 else (1 if wind < 0.4 else 2)
        radius = self.savanna.radius
        if radius is not None:
            x, _, z = self.lion_place
            far = radius - math.hypot(item.x - x, item.z - z)
            if -12 < far < 110 or (self.savanna.roaring and 0 < far < 400 and wind > 0):
                bend = 3
        state = "dry" if item.born is None else "green"
        size = item.size
        if item.born is not None:
            size *= 1 + 0.25 * math.sin(math.pi * min((self.time - item.born) / 0.6, 1))
        index = item.index * 4 + bend
        board = self.board(f"grass_{state}", index, 0, item.index == 1)
        self.view.add_sprite(board, item.x, item.y, item.z, NEAREST["grass"], size)

    def _place_herd(self, item: Item) -> None:
        """Animals walking far away"""
        x = item.x + item.way * 9 * self.time
        gait, frame = "walk", int(7 * self.time + item.phase) % 8
        if (x - item.limit) * item.way > 0:  # Never on the way of the lion
            x, gait, frame = item.limit, "still", 3
        region = item.region if gait == "walk" else 0
        board = self.board(f"{item.kind}_{gait}", frame, region, item.way < 0)
        self.view.add_sprite(board, x, 0, item.z, 120, item.size)

    def _place_flamingo(self, item: Item) -> None:
        if item.gone:
            return
        if item.z - self.savanna.position < 185:
            item.gone = True
            bird = Bird(item.x, 10, item.z, "flamingo", 0.3 * random.random())
            self.birds.append(bird)
            if item.index == 0:
                play_sound("flap")
        index = int(0.5 * self.time + item.phase) % 2
        board = self.board("flamingo_still", index, item.region, item.way < 0)
        self.view.add_sprite(board, item.x, 0, item.z, 70)

    def _place_course(self) -> None:
        """Obstacles, rocks and flowers"""
        view, savanna = self.view, self.savanna
        course, position = savanna.course, savanna.position
        for obstacle in savanna.obstacles:
            z = obstacle.position
            if obstacle.kind == LOG and -60 < z - position < 700:
                region = self.land.region_at(z)
                view.add_sprite(self.board("log", 0, region), course.x(z), 0, z, 44)
        for z in savanna.rocks[:-1]:
            if -60 < z - position < 1000:
                state = "green" if self._is_rock_alive(z) else "dry"
                board = self.board(f"rock_{state}", 0, self.land.region_at(z - 10))
                view.add_sprite(board, course.x(z), 0, z + 1, 42)
        for index, flower in enumerate(savanna.flowers):
            z = flower.position
            if not -40 < z - position < 620:
                continue
            x, is_open = course.x(z) + flower.x, flower.open
            board = self.board("flower", index % 3 + 3 * is_open, 0)
            size = 1.25 if is_open else 1.15
            x += 8 if flower.x > 0 else -8  # The lion passes beside it
            view.add_sprite(board, x, 0, z, 44, size)
            if not is_open:  # Light: something happens here
                pulse = 9 + 2.5 * math.sin(4 * self.time + index)
                view.add_sprite(self.glow, x, 13, z - 0.5, 44, pulse)

    def _is_rock_alive(self, z: float) -> bool:
        return self.wave_time is not None and z <= self.savanna.rocks[self.wave_rock]

    def _place_friends(self) -> None:
        view, savanna = self.view, self.savanna
        moving = savanna.state == RUNNING and savanna.speed > 20
        for friend in self.friends:
            x, z, gait = friend.place(savanna, moving, self.gathering)
            y = 0.0
            frame = int(friend.cadence * self.time + friend.phase)
            if gait == "run":
                for obstacle in savanna.obstacles:
                    away = (z - obstacle.position) / (obstacle.size / 2 + 32)
                    if abs(away) < 1:  # They jump too
                        y = 15 * (1 - away * away)
                        frame = 2
            mirror = x > savanna.course.x(z)
            if gait == "still":
                index = friend.still
                if self.gathering is not None and self.wave_rock < savanna.num_rocks:
                    index = 2 + index % 2  # No water yet
                board = self.board(f"{friend.kind}_still", index, 0, mirror)
            else:
                board = self.board(f"{friend.kind}_{gait}", frame % 8, 0, mirror)
            view.add_sprite(board, x, y, z, 95)
        if savanna.position > savanna.length - 900:
            middle = savanna.course.x(savanna.length)
            lake_alive = self.wave_rock == savanna.num_rocks
            for index, (kind, x, z, still) in enumerate(LAKE_PLACES):
                if not lake_alive:
                    still = 2 + still % 2
                board = self.board(f"{kind}_still", still, 3, x > 0)
                view.add_sprite(board, middle + x, 0, savanna.length + z, 120)

    def _draw_lion(self) -> None:
        savanna, screen = self.savanna, self.screen
        x, y, z = self.lion_place
        sx, sy, _ = self.view.project(x, y, z)
        ground = savanna.ground(z)
        if savanna.state != RUNNING and not savanna.last:
            ground = y  # On the rock
        height = max(y - ground, 0.0)
        shadow = self.shadows[min(int(height / 7), 2)]
        place = self.view.project(x, ground, z)
        screen.blit(
            shadow, shadow.get_rect(center=(place[0], place[1] - 8 * self.zoom))
        )
        sheets = self.flipped if self.angle < 0 else self.lion
        ratio = savanna.leap_ratio
        if savanna.state != RUNNING:
            images = self.lion["roar"]
            index = self._find_roar_image()
        elif ratio is not None:
            images = sheets["leap"]
            index = round(6 * ratio) + 7 * (abs(self.angle) > 8)
        else:
            images = sheets["run"]
            index = int(12 * self.stride) % 12 + 12 * min(
                round(abs(self.angle) / 12), 2
            )
        image, left, top = images[index]
        screen.blit(image, (round(sx - left), round(sy - top)))

    def _find_roar_image(self) -> int:
        """8 images of rest, 2 to breathe in, one between, then 4 to roar"""
        savanna = self.savanna
        age, last = savanna.state_time, LAST_ROAR if savanna.last else ROAR
        if savanna.state == ROARING:
            if age < INHALE:
                return 8 if age < 0.5 * INHALE else 9
            if age < INHALE + 0.1 or age > last - 0.3:
                return 10
            return 11 + int(11 * age) % 4
        if self.over and 1.4 < self.end_time % 4 < 3.4:
            return 11 + int(11 * self.time) % 4
        return int(5 * self.time) % 8

    def _draw_rings(self) -> None:
        """Waves in the air, from the mouth of the lion"""
        if not self.rings:
            return
        x, y, _ = self.view.project(*self.lion_place)
        side = 53 if self.savanna.state != RUNNING else 0
        center = x + side * self.zoom, y - 176 * self.zoom
        for age in self.rings:
            if age >= 0:
                index = int(age / 1.1 * len(self.ring_images))
                image = self.ring_images[min(index, len(self.ring_images) - 1)]
                self.screen.blit(image, image.get_rect(center=center))

    def _draw_rain(self) -> None:
        width, height, zoom = self.width, self.height, self.zoom
        count = int(NUM_DROPS * self.rain)
        for x, y, size in self.drops[:count]:
            start = x * width, y * height
            end = start[0] - 4 * size * zoom, start[1] + 52 * size * zoom
            color = (226, 238, 250) if size > 0.95 else (196, 210, 232)
            pygame.draw.line(self.screen, color, start, end, 2 if size > 1.1 else 1)
        for x, y, size in self.drops[: count // 4]:  # On the ground
            y = (0.5 + 0.48 * ((3 * y + x) % 1.0)) * height
            wide = (4 + 14 * (y / height - 0.4)) * size * zoom
            rect = pygame.Rect(0, 0, 2 * wide, 0.7 * wide)
            rect.center = ((x * 7.3) % 1.0) * width, y
            pygame.draw.ellipse(self.screen, (226, 238, 250), rect, 1)

    def autopilot(self, body: FakeBody) -> None:
        savanna = self.savanna
        flower = savanna.next_flower(1.7)
        x = flower.x if flower else 0.0
        body.side = min(max(x / MAX_X / 1.25, -1.0), 1.0)
        body.hands = DOWN
        obstacle = savanna.next_obstacle()
        if savanna.state != RUNNING:
            body.hands = WIDE
        elif obstacle and 0 < obstacle.start - savanna.position < 0.95 * SPEED:
            body.hands = UP

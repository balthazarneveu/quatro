"""Pizzeria for one or two cooks: the dough flies above the roofs, then to the moon."""

import math
import random
from typing import Dict, List

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.control.hands_control import HandsControl
from quatro.games.fireflies import reach_screen
from quatro.games.pizza_world import (
    BAKED,
    CATCH,
    CENTER,
    CHEESE,
    CROWD,
    DOUGH,
    EAT,
    FALL_TIME,
    FIRE,
    FLAKE,
    FLY,
    GIANT_RADIUS,
    GUESTS,
    HOLD_Y,
    LAND,
    MOON,
    MOON_HEIGHT,
    ODD,
    ORDER,
    OVEN,
    OVEN_STEP,
    PARTY,
    PLACE,
    RADIUS,
    SAUCE,
    SERVE,
    SHARE,
    SPLASH,
    SQUASH,
    STEP,
    TASTY,
    THROW,
    TOPPINGS,
    TOSS,
    PizzaWorld,
    smooth,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import pizza_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import create_cloud, finish, mix
from quatro.graphics.animation.statue_sprites import FACE, LAUGH, create_dancer
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import TOUCH
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
NUM_BLOBS, NUM_FLAKES, NUM_FLAMES = 6, 8, 6
PEEL_STEPS = 9
MOON_Y = HOLD_Y - MOON_HEIGHT + 255  # The dough jumps on it
GUEST_Y = 690
FLAKE_TIME = 0.4  # To fall
SHAKE_TIME = 0.5
FLOUR = ((255, 255, 255), (255, 244, 224))
CONFETTI = ((255, 96, 96), (255, 214, 90), (110, 206, 130), (120, 180, 255))
MELODY = (0, 2, 4, 2, 3, 1, 4, 3)
CLOUDS = (  # x, y, size. Above the terrace
    (110, -420, 0),
    (600, -640, 1),
    (180, -980, 2),
    (560, -1300, 0),
    (90, -1650, 1),
    (640, -1900, 2),
    (260, -2300, 1),
    (600, -2680, 0),
)
BIRDS = ((-90, -1120, 150), (-240, -1210, 150), (-420, -1060, 150), (-60, -1780, 110))


class PizzaScene(WorldScene):
    MUSIC = "music_pizza"
    HINT = TOUCH
    LOADING_COLOR = (214, 92, 66)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "whoosh",
        "pop",
        "splash",
        "boing",
        "land",
        "bubble",
        "chime_0",
        "chime_1",
        "chime_2",
        "chime_3",
        "chime_4",
    )

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.world = PizzaWorld(2 if self.short else 3)
        self.control = HandsControl((WIDTH, HEIGHT), self.body_control)
        size = f"{self.width}-{self.height}"
        self.sky = cached(f"pizza-sky-{size}", lambda: sprites.create_sky(self.zoom))
        self._load_terrace()
        self._load_food()
        self._load_people()
        self.raw = self.cooked = self.bases[False, False]
        self.pieces: List[tuple] = []  # Image, position of each slice
        self.falling: List[list] = []  # Cheese: [start, end, age, design, moon]
        self.puffs: List[list] = []  # [x, y, vx, vy, age, duration]
        self.hearts: List[list] = []  # [x, y, phase, age]
        self.laughs: Dict[int, float] = {}
        self.fountain: List[list] = []  # [kind, x, y, vx, vy, angle]
        self.camera = 0.0
        self.shake = 9.0
        self.note, self.splash_time, self.puff_time = 0, 0.0, 0.0
        self.pilot = [Vector(200, 900), Vector(520, 900)]

    def _load_terrace(self) -> None:
        zoom = self.zoom
        self.town = finish(sprites.create_town(), zoom)
        self.terrace = finish(sprites.create_terrace(), zoom)
        self.oven = finish(sprites.create_oven(), zoom)
        self.counter = finish(sprites.create_counter(), zoom)
        self.moon = finish(sprites.create_moon(), zoom)
        self.clouds = [finish(create_cloud(k, 230 + 70 * k), zoom) for k in range(3)]
        self.birds = [finish(sprites.create_bird(k), zoom) for k in range(3)]
        self.flames = {
            (size, step): finish(sprites.create_flame(size, step), zoom)
            for size in (64, 130, 300)
            for step in range(NUM_FLAMES)
        }
        self.bulbs = [
            finish(sprites.create_bulb(color), zoom)
            for color in ((255, 222, 110), (255, 150, 120), (150, 226, 170))
        ]
        self.lights = sprites.light_places()
        self.smoke = [
            finish(sprites.create_cloud_puff(size, (255, 250, 244), 120), zoom)
            for size in (40, 60, 84, 112)
        ]
        self.glows = {
            name: create_glow(color, max(4, round(size * zoom))).convert()
            for name, color, size in (
                ("bulb", (90, 66, 30), 84),
                ("fire", (150, 74, 24), 420),
                ("moon", (70, 66, 40), 900),
                ("meteor", (150, 66, 20), 520),
                ("ready", (90, 80, 40), 560),
            )
        }

    def _load_food(self) -> None:
        zoom = self.zoom
        self.bases = {
            (giant, cooked): sprites.create_base(
                (GIANT_RADIUS if giant else RADIUS) * zoom, SQUASH, cooked
            )
            for giant in (False, True)
            for cooked in (False, True)
        }
        self.blobs = {
            (giant, seed): sprites.create_sauce_blob(
                (54 if giant else 35) * zoom, SQUASH, seed
            )
            for giant in (False, True)
            for seed in range(NUM_BLOBS)
        }
        self.foods, self.flat = {}, {}
        for kind in TASTY + ODD:
            image = sprites.create_topping(kind)
            self.foods[kind] = [
                finish(pygame.transform.rotozoom(image, angle, 1.15), zoom)
                for angle in range(0, 360, 30)
            ]
            for giant in (False, True):
                size = (1.3 if giant else 0.95) * zoom
                size = round(image.get_width() * size), round(
                    image.get_height() * size * 0.8
                )
                self.flat[kind, giant] = pygame.transform.smoothscale(image, size)
        self.flakes = {
            (moon, seed): finish(sprites.create_cheese_flake(seed, moon), zoom)
            for moon in (False, True)
            for seed in range(NUM_FLAKES)
        }
        self.melted = [
            pygame.transform.smoothscale_by(sprites.create_melted_cheese(seed), zoom)
            for seed in range(NUM_FLAKES)
        ]
        crate = sprites.create_crate(("tomato", "basil", "olive", "banana", "fish"))
        other = sprites.create_crate(("mushroom", "donut", "pepper", "duck", "basil"))
        self.crates = [finish(crate, zoom), finish(other, zoom)]
        peel = sprites.create_peel()
        self.peels = [
            finish(peel, zoom * (1 - 0.56 * step / (PEEL_STEPS - 1)))
            for step in range(PEEL_STEPS)
        ]
        self.bubbles = {
            (kind, giant): finish(
                sprites.create_bubble(kind), zoom * (0.84 if giant else 1)
            )
            for kind in TASTY
            for giant in (False, True)
        }

    def _load_people(self) -> None:
        zoom = self.zoom
        names = {name for pair in GUESTS for name in pair} | set(CROWD)
        self.guests = {
            (name, look, giant): finish(
                create_dancer(name, look, (34, 34)), zoom * (0.92 if giant else 1.06)
            )
            for name in names
            for look in (FACE, LAUGH)
            for giant in (False, True)
        }
        self.hat = finish(sprites.create_hat(), zoom)
        self.heart = finish(sprites.create_heart(), zoom)
        self.hands, self.ghosts = {}, []
        for side in (0, 1):
            for player in (0, 1):
                image = sprites.create_hand(side == 1, player)
                self.hands[side, player] = finish(image, zoom)
            ghost = sprites.create_hand(side == 1, 0)
            ghost.fill((255, 255, 255, 120), special_flags=pygame.BLEND_RGBA_MULT)
            self.ghosts.append(finish(ghost, zoom))

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        mouse = None
        if self.keyboard and pygame.mouse.get_pressed()[0]:
            mouse = Vector(pygame.mouse.get_pos()) / self.zoom
        self.control.update(dt, mouse)
        world = self.world
        hands = [hand.position for hand in self.control.hands if hand.visible]
        if mouse:
            hands.append(mouse)
        for event in world.update(dt, self.control.segments, hands, playing):
            self._handle(*event)
        self._move_effects(dt)
        if world.step == SHARE and len(self.pieces) < world.num_slices:
            self._cut(len(self.pieces))
        # The camera follows the dough
        altitude = world.altitude
        self.camera = altitude - 130 * (1 - math.exp(-altitude / 130))
        if world.finished:
            self.win(3)

    def _handle(self, name: str, position: Vector, details) -> None:
        zoom, world = self.zoom, self.world
        if name == STEP:
            self._start_step(details)
        elif name == TOSS:
            play_sound("whoosh")
            play_sound("boing")
            self._puff(position, 9, 260)
        elif name == MOON:
            play_sound("magic")
            play_sound("boing")
            self._burst((360, 640), sprites.CHEESE, 50, 800, 12)
        elif name == LAND:
            play_sound("land")
            self.shake = 0.0
            self._puff(CENTER, 22, 620)
            self._burst(CENTER, FLOUR, 46, 720, 9)
            if world.is_giant:
                play_sound("shimmer_win")
        elif name == SPLASH:
            self._stamp_sauce(position, details)
            if self.time > self.splash_time:
                self.splash_time = self.time + 0.16
                play_sound("bubble")
        elif name == THROW:
            play_sound("pop")
        elif name == CATCH:
            self._chime()
            self._burst(position, CONFETTI, 14, 420, 8)
        elif name == PLACE:
            self._stamp(self.flat[details.kind, world.is_giant], position)
            self._burst(position, sprites.SAUCE, 8, 260, 7)
            if details.kind in ODD:  # How funny!
                play_sound("boing")
                for index in range(len(world.guests)):
                    self.laughs[index] = 1.3
        elif name == FLAKE:
            start = Vector(position.x + random.uniform(-20, 20), 620)
            self.falling.append(
                [start, Vector(position), 0.0, random.randrange(NUM_FLAKES), False]
            )
        elif name == FIRE:
            play_sound("whoosh")
            self._burst(position, ((255, 190, 80), (255, 120, 50)), 34, 500, 9)
        elif name == BAKED:
            play_sound("magic")
            self._puff(position, 10, 240)
        elif name == SERVE:
            play_sound("pop")
        elif name == EAT:
            self._chime()
            self.hearts.append([position.x, position.y, random.uniform(0, 6), 0.0])
            self._burst(Vector(position.x, 672), sprites.CRUST, 9, 240, 6)
        if name == STEP and details == PARTY:
            play_sound("sparkle")
            for x in (120, 360, 600):
                place = x * zoom, 330 * zoom
                self.particles.burst(place, CONFETTI, 40, 700 * zoom, 11 * zoom, 2.2)

    def _start_step(self, step: str) -> None:
        world = self.world
        if step == ORDER:
            self.pieces.clear()
            self.laughs.clear()
            play_sound("sparkle")
            # Everything is put on both of them
            self.raw = self.bases[world.is_giant, False].copy()
            self.cooked = self.bases[world.is_giant, True].copy()
        elif step in (SAUCE, TOPPINGS) and world.is_giant:
            for index in range(70):  # Cheese of the moon
                angle, size = 2.4 * index, 0.8 * math.sqrt((index + 0.5) / 70)
                end = world.place(size * math.cos(angle), size * math.sin(angle))
                start = end - (0, random.uniform(300, 700))
                design = index % NUM_FLAKES
                self.falling.append([start, end, -0.01 * index, design, True])

    def _chime(self) -> None:
        play_sound(f"chime_{MELODY[self.note % len(MELODY)]}")
        self.note += 1

    def _burst(self, position, colors, count: int, speed: float, size: float) -> None:
        zoom = self.zoom
        place = position[0] * zoom, position[1] * zoom
        self.particles.burst(place, colors, count, speed * zoom, size * zoom, 0.9)

    def _puff(self, position, count: int, speed: float) -> None:
        for index in range(count):
            move = Vector(speed, 0).rotate(360 * index / count)
            life = random.uniform(0.5, 0.9)
            self.puffs.append([*position, move.x, 0.5 * move.y, 0.0, life])

    def _stamp(self, image: pygame.Surface, position, cooked=None) -> None:
        """On the pizza"""
        zoom = self.zoom
        for base, picture in ((self.raw, image), (self.cooked, cooked or image)):
            place = (Vector(position) - CENTER) * zoom
            place += Vector(base.get_size()) / 2
            base.blit(picture, picture.get_rect(center=place))

    def _stamp_sauce(self, position, cell) -> None:
        seed = (7 * cell[0] + 3 * cell[1]) % NUM_BLOBS
        place = CENTER + (position - CENTER) * 0.84  # The crust stays visible
        self._stamp(self.blobs[self.world.is_giant, seed], place)

    def _move_effects(self, dt: float) -> None:
        self.shake += dt
        for cheese in self.falling:
            cheese[2] += dt
            if cheese[2] >= FLAKE_TIME:
                seed = cheese[3]
                moon = self.flakes[True, seed] if cheese[4] else None
                flat = moon or self.flakes[False, seed]
                self._stamp(flat, cheese[1], moon or self.melted[seed])
        self.falling = [cheese for cheese in self.falling if cheese[2] < FLAKE_TIME]
        for puff in self.puffs:
            slow = math.exp(-2.5 * dt)
            puff[0], puff[1] = puff[0] + puff[2] * dt, puff[1] + puff[3] * dt
            puff[2], puff[3], puff[4] = puff[2] * slow, puff[3] * slow, puff[4] + dt
        self.puffs = [puff for puff in self.puffs if puff[4] < puff[5]]
        for heart in self.hearts:
            heart[1] -= 130 * dt
            heart[3] += dt
        self.hearts = [heart for heart in self.hearts if heart[3] < 1.6]
        self.laughs = {k: t - dt for k, t in self.laughs.items() if t > dt}
        self.puff_time -= dt
        if self.world.step == PARTY and self.puff_time < 0:
            self.puff_time = 0.2
            x = self.world.guest_x(random.randrange(len(CROWD)))
            self.hearts.append([x, 560, random.uniform(0, 6), 0.0])
            for kind in random.sample(TASTY + ODD, 2):  # Everything dances
                speed = random.uniform(-230, 230), random.uniform(-1250, -850)
                self.fountain.append([kind, 360, 1000, *speed, 0.0])
        for food in self.fountain:
            food[4] += 1150 * dt
            food[1], food[2] = food[1] + food[3] * dt, food[2] + food[4] * dt
            food[5] += 260 * dt
        self.fountain = [food for food in self.fountain if food[2] < HEIGHT + 60]

    def _cut(self, index: int) -> None:
        """Prepare the picture of a slice"""
        world, base = self.world, self.cooked
        width, height = base.get_size()
        center = Vector(width, height) / 2
        first = 2 * math.pi * index / world.num_slices
        points = [center]
        for step in range(7):
            angle = first + 2 * math.pi * step / 6 / world.num_slices
            move = Vector(math.cos(angle), math.sin(angle) * SQUASH) * width
            points.append(center + move)
        mask = pygame.Surface(base.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), points)
        mask.blit(base, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        rect = mask.get_bounding_rect()
        image = mask.subsurface(rect).copy()
        offset = (Vector(rect.center) - center) / self.zoom
        self.pieces.append((image, CENTER + offset * 1.04))

    # --------------------------------------------------------------- drawing

    def _blit(self, image, x: float, y: float) -> None:
        """Centered"""
        zoom = self.zoom
        size = image.get_size()
        self.screen.blit(image, (x * zoom - size[0] / 2, y * zoom - size[1] / 2))

    def _glow(self, name: str, x: float, y: float) -> None:
        image, zoom = self.glows[name], self.zoom
        place = image.get_rect(center=(x * zoom, y * zoom))
        self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def draw_world(self) -> None:
        down = self.camera
        if self.shake < SHAKE_TIME:
            strength = 1 - self.shake / SHAKE_TIME
            down += 20 * strength * math.sin(38 * self.shake)
        self._draw_sky(down)
        if down < HEIGHT:
            self._draw_terrace(down)
            self._draw_guests(down)
            self._draw_counter(down)
        self._draw_pizza(down)
        self._draw_toppings()
        for start, end, age, design, moon in self.falling:
            if age > 0:
                place = start + (end - start) * (age / FLAKE_TIME) ** 1.4
                self._blit(self.flakes[moon, design], *place)
        for x, y, _, _, age, life in self.puffs:
            step = min(int(1 + 3 * age / life), 3)
            if age < 0.8 * life:
                self._blit(self.smoke[step], x, y + self.camera)
        for kind, x, y, _, _, angle in self.fountain:
            self._blit(self.foods[kind][int(angle / 30) % 12], x, y)
        for x, y, phase, age in self.hearts:
            self._blit(self.heart, x + 16 * math.sin(4 * age + phase), y)
        self._draw_hands()

    def _draw_sky(self, down: float) -> None:
        zoom = self.zoom
        top = (sprites.SKY_HEIGHT - max(down, 0)) * zoom
        area = (0, max(top, 0), self.width, self.height)
        self.screen.blit(self.sky, (0, 0), area)
        for x, y, size in CLOUDS:
            y += down
            x += 24 * math.sin(0.3 * self.time + y * 0 + x)
            if -150 < y < HEIGHT + 150:
                self._blit(self.clouds[size], x, y)
        for index, (x, y, speed) in enumerate(BIRDS):
            y += down
            if -100 < y < HEIGHT + 100:
                x = (x + speed * self.time) % 960 - 120
                flap = (0, 1, 2, 1)[int(8 * self.time + index) % 4]
                self._blit(self.birds[flap], x, y + 12 * math.sin(3 * self.time))
        if MOON_Y + down > -450:
            squeeze = 0
            if self.world.step == FLY and self.world.cheese > 0:
                squeeze = 12 * math.sin(20 * self.time) * (1 - self.world.cheese)
            self._glow("moon", 360, MOON_Y + down)
            self._blit(self.moon, 360, MOON_Y + down + squeeze)
        town = 0.8 * down
        if town < HEIGHT:
            self.screen.blit(self.town, (0, (130 + town) * zoom))

    def _draw_terrace(self, down: float) -> None:
        zoom, world = self.zoom, self.world
        for index in range(4):  # Smoke of the chimney
            age = (0.35 * self.time + index / 4) % 1
            x = 360 + 50 * age + 12 * math.sin(3 * self.time + index)
            self._blit(self.smoke[int(age * 4)], x, 262 - 190 * age + down)
        self.screen.blit(self.terrace, (0, down * zoom))
        for string in (self.lights[:8], self.lights[8:]):
            points = [(20, 90), *string, (700, 90)]
            points = [(x * zoom, (y - 14 + down) * zoom) for x, y in points]
            pygame.draw.lines(
                self.screen, (74, 62, 92), False, points, max(1, round(3 * zoom))
            )
        for index, (x, y) in enumerate(self.lights):
            if (self.time * 1.3 + 0.37 * index) % 2 < 1.5:
                self._glow("bulb", x, y + down)
            self._blit(self.bulbs[index % 3], x, y + down)
        self._blit(self.oven, 360, 520 + down)
        baking = world.step == OVEN_STEP and world.bake > 0 and world.cooked == 0
        for index in range(5 if baking else 3):
            size = 130 if baking else 64
            step = int(10 * self.time + 2 * index) % NUM_FLAMES
            x = 360 + (index - (2 if baking else 1)) * (38 if baking else 46)
            self._blit(self.flames[size, step], x, 690 - size / 2 + down)
        self._glow("fire", 360, 650 + down)

    def _draw_guests(self, down: float) -> None:
        world = self.world
        giant = world.is_giant
        if not world.step:
            return
        rise = smooth(world.time / 0.6) if world.step == ORDER else 1.0
        hidden = world.step == SHARE or world.step == PARTY
        for index, name in enumerate(world.guests):
            x = world.guest_x(index)
            meal = world.meals[index]
            look, hop = FACE, 3 * math.sin(2.2 * self.time + 2 * index)
            if meal > 0:  # It chews
                look = (FACE, LAUGH)[int(9 * self.time) % 2]
            elif self.laughs.get(index) or world.step == PARTY:
                look = LAUGH
                hop = -20 * abs(math.sin(9 * self.time + index))
            elif self.shake < SHAKE_TIME:
                look = LAUGH
                hop = -60 * math.sin(math.pi * self.shake / SHAKE_TIME)
            y = GUEST_Y + 190 * (1 - rise) + hop + down
            self._blit(self.guests[name, look, giant], x, y)
            if giant:
                self._blit(self.hat, x, y - 112 - 26 * (name in ("bunny", "frog")))
            if not hidden:
                sway = 5 * math.sin(2 * self.time + index)
                lift = 250 if name == "bunny" else 222
                lift -= 24 * giant
                bubble = self.bubbles[world.order[index], giant]
                self._blit(bubble, x, y - hop - lift + sway)

    def _draw_counter(self, down: float) -> None:
        self.screen.blit(self.counter, (0, (sprites.COUNTER_TOP + down) * self.zoom))
        for side, x in enumerate((66, 654)):
            jump = 0.0
            if self.world.step == TOPPINGS:
                jump = 7 * abs(math.sin(9 * self.time + side))
            self._blit(self.crates[side], x, 832 - jump + down)

    def _draw_pizza(self, down: float) -> None:
        world = self.world
        if world.step in (DOUGH, FLY, ORDER):
            self._draw_dough()
            return
        if not world.step:
            return
        image = self.cooked if world.cooked > 0.5 else self.raw
        if world.step == OVEN_STEP:
            place, scale = world.pizza_place
            ratio = (1 - scale) / 0.56
            peel = self.peels[round(ratio * (PEEL_STEPS - 1))]
            self._blit(peel, place.x, place.y + 10 * scale)
            if ratio > 0.02:
                image = pygame.transform.smoothscale_by(image, scale)
            self._blit(image, *place)
            if world.bake > 0 and world.cooked == 0:
                self._glow("fire", OVEN.x, OVEN.y)
        elif world.step in (SHARE, PARTY):
            self._draw_slices(image)
        else:
            self._blit(image, CENTER.x, CENTER.y + down)

    def _draw_slices(self, image) -> None:
        world = self.world
        if len(self.pieces) < world.num_slices or not world.slices:
            if world.step == SHARE:
                self._blit(image, *CENTER)
            return
        for piece in world.slices:
            picture, place = self.pieces[piece.index]
            if piece.age < 0:
                lift = 3 * math.sin(5 * self.time + piece.index)
                self._blit(picture, place.x, place.y + lift)
                continue
            total = FALL_TIME * 1.5
            if piece.age > total + 0.9:
                continue  # Eaten
            ratio = smooth(piece.age / total)
            mouth = Vector(world.guest_x(piece.guest), 690)
            move = place + (mouth - place) * ratio
            move.y -= 150 * math.sin(math.pi * ratio)
            goal = 0.34 if world.is_giant else 0.5
            size = 1 + (goal - 1) * ratio
            if piece.age > total:  # Smaller and smaller
                size *= 1 - 0.6 * (piece.age - total) / 0.9
            self._blit(pygame.transform.smoothscale_by(picture, size), *move)

    def _draw_dough(self) -> None:
        """Flat and wavy when it turns"""
        world, zoom = self.world, self.zoom
        y = world.hold.y - world.altitude + self.camera
        x = world.hold.x
        radius = world.dough_radius
        flying = world.step == FLY
        flat = 0.82 - 0.5 * world.stretch
        if world.step == ORDER:  # The ball falls on the counter
            ratio = smooth(world.time / 0.7)
            y = -120 + (HOLD_Y + 120) * ratio
        if flying:
            flat = max(flat + 0.13 * math.sin(3.1 * self.time), 0.27)
        hot = world.cooked
        if world.ready:
            self._glow("ready", x, y)
        if 0 < hot and world.altitude > 200:  # Like a shooting star
            for step in range(3):
                self._glow("meteor", x, y - 90 * step)
            for step in range(5):
                flame = self.flames[300, int(12 * self.time + 2 * step) % NUM_FLAMES]
                shift = step - 2
                self._blit(flame, x + 112 * shift, y - 130 + 16 * shift * shift)
            if random.random() < 0.7:
                place = x + random.uniform(-200, 200), y - 60
                self._burst(place, ((255, 200, 90), (255, 130, 60)), 3, 300, 10)
        points = []
        for step in range(44):
            angle = 2 * math.pi * step / 44
            turned = angle - world.spin
            size = radius * (
                1 + 0.035 * math.sin(3 * turned) + 0.02 * math.sin(5 * turned)
            )
            wave = radius * 0.05 * world.stretch * math.sin(3 * turned + 1)
            points.append(
                Vector(
                    (x + size * math.cos(angle)) * zoom,
                    (y + size * flat * math.sin(angle) + wave) * zoom,
                )
            )
        dark, normal, light = (
            mix(a, b, hot) for a, b in zip(sprites.DOUGH, sprites.CRUST)
        )
        center = Vector(x, y) * zoom
        thick = Vector(0, (20 - 6 * world.stretch) * zoom)
        ink = sprites.INK
        border = max(2, round(9 * zoom))
        for shift in (thick, Vector()):
            outline = [point + shift for point in points]
            pygame.draw.polygon(self.screen, ink, outline, border)
            for point in outline:
                pygame.draw.circle(self.screen, ink, point, border / 2)
        pygame.draw.polygon(self.screen, dark, [point + thick for point in points])
        pygame.draw.polygon(self.screen, normal, points)
        inner = [center + (point - center) * 0.88 - thick * 0.1 for point in points]
        pygame.draw.polygon(self.screen, mix(normal, light, 0.75), inner)
        for step in range(9):  # Flour: it shows how fast it turns
            angle = world.spin + 2.4 * step
            reach = radius * (0.2 + 0.065 * step)
            wave = radius * 0.05 * world.stretch * math.sin(3 * 2.4 * step + 1)
            place = (
                (x + reach * math.cos(angle)) * zoom,
                (y + reach * flat * math.sin(angle) + wave) * zoom,
            )
            size = (17 + 5 * (step % 3)) * zoom * (0.5 + 0.5 * world.stretch)
            rect = pygame.Rect(0, 0, size * 1.6, max(size * flat * 1.4, 2))
            rect.center = place
            color = dark if hot > 0.5 else (255, 255, 255)
            pygame.draw.ellipse(self.screen, color, rect)

    def _draw_toppings(self) -> None:
        for topping in self.world.toppings:
            images = self.foods[topping.kind]
            image = images[round(topping.angle / 30) % len(images)]
            self._blit(image, *topping.position)

    def _draw_hands(self) -> None:
        world = self.world
        gesture = world.gesture(world.time)
        new = world.index == 0 and world.time < 2.4
        if gesture and (new or world.lazy > 1.6) and world.step not in (FLY, PARTY):
            for side, place in enumerate(gesture):
                self._blit(self.ghosts[side], *place)
        for player in self.control.players:
            for side, hand in enumerate(player.hands):
                if not hand.visible:
                    continue
                if world.step == SAUCE:
                    blob = self.blobs[False, side]
                    self._blit(blob, hand.position.x, hand.position.y - 12)
                self._blit(self.hands[side, player.index % 2], *hand.position)
                if world.step == CHEESE and world.work > 0.2:
                    seed = int(20 * self.time) % NUM_FLAKES
                    fall = 400 * (self.time * 3 % 1) / 3
                    place = hand.position + (30 * math.sin(seed), 40 + fall)
                    self._blit(self.flakes[False, seed], *place)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        goals = self.world.gesture(self.time) or [Vector(200, 900), Vector(520, 900)]
        for side, goal in enumerate(goals):
            move = goal - self.pilot[side]
            if move.length() > 52:
                move.scale_to_length(52)
            self.pilot[side] += move
        body.hands = tuple(reach_screen(*hand) for hand in self.pilot)

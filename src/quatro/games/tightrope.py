"""Walk on a rope above a magical fairground: the player keeps the balance."""

import math
import random
from typing import List, Tuple

import pygame

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games import tightrope_world as world
from quatro.games.balance import balance_control
from quatro.games.tightrope_world import GUST_WARNING, PLATFORM, Walk
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import race_sprites, tightrope_sprites as sprites
from quatro.graphics.animation.race_sprites import WHITE, Sky
from quatro.graphics.animation.tightrope_sprites import (
    BLUE,
    CREAM,
    GOLD,
    PINK,
    RED,
    TEAL,
)
from quatro.graphics.animation.unicorn_sprites import RAINBOW, FadingSprite, compress
from quatro.graphics.balance_gauge import BalanceGauge
from quatro.graphics.pictograms import LEAN, PLANE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

HORIZON = 0.28  # Relative to the height of the screen
FOCAL = 900.0  # Pixels, for a screen of 1280 lines
CAMERA_Z, CAMERA_HEIGHT = 12.0, 7.9  # From the feet of the walker
GROUND = -42.0  # Far below the rope
LAST = 285.0  # Visible distance
LAST_LANTERN = 90.0
WALKER_SCALE = 0.72
BODY = 105  # Height of the middle of the body, in pixels
MAX_TILT, TILT_STEP = 28, 4  # degrees, when the needle is at the end
POLE_STEP = 3  # degrees
POLE_TILT = 15  # degrees, added by the gesture of the player
NET_LOW, NET_HIGH = 5.1, 3.8  # Distance below the rope
FLIGHT_PEAK = 3.4  # Above the rope, after the trampoline
ROPE_COLORS = ((92, 60, 92), (236, 196, 140))
MAST_COLORS = ((206, 84, 116), (236, 206, 196))
CHIMES = tuple(f"chime_{index}" for index in range(5))
LEAVES = ((255, 150, 90), (255, 206, 90), (240, 110, 130), (170, 210, 120))
SKY = Sky(
    [(38, 40, 104), (82, 66, 150), (186, 100, 168), (255, 160, 140), (255, 206, 150)],
    (224, 142, 160),
    sun=(0.66, 0.3, (255, 246, 214)),
    hills=(((170, 104, 164), 84), ((132, 88, 156), 48)),
    clouds=((246, 160, 180), (186, 110, 176)),
    num_clouds=6,
    stars=170,
    moon=True,
)
SIZES = {  # Width in world units
    "red_tent": 25.0,
    "blue_tent": 21.0,
    "carousel": 19.0,
    "stall": 10.0,
    "stall2": 10.0,
    "tree": 9.0,
    "tree2": 10.0,
    "crowd": 11.0,
    "crowd2": 11.0,
    "air1": 13.0,
    "air2": 13.0,
    "air3": 13.0,
    "platform": 4.6,
    "pavilion": 13.0,
    "unicycle": 1.5,
    "hoop": 5.4,
    "star": 0.95,
    "lantern0": 1.1,
    "lantern1": 1.1,
    "lantern2": 1.1,
}


class RopeView:
    """Draws the fairground and the rope, seen from behind the walker"""

    def __init__(self, screen: pygame.Surface, walk: Walk):
        self.screen, self.walk = screen, walk
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.horizon = round(HORIZON * self.height)
        self.time = 0.0
        self.position = 0.0  # Of the walker
        self.camera_height = CAMERA_HEIGHT
        self.net = NET_LOW
        self.net_wave = 0.0
        size = round(1.16 * self.width), self.horizon + 2
        self.sky = race_sprites.create_sky(SKY, *size, seed=5).convert()
        ground = self.height - self.horizon
        self.ground = sprites.create_ground(self.width, ground)
        self._load_sprites()
        self._place_scenery()

    def _load_sprites(self) -> None:
        colors = (255, 190, 90), (255, 130, 130), (130, 200, 255)
        images = {
            "red_tent": sprites.create_tent(RED),
            "blue_tent": sprites.create_tent((92, 104, 214), (255, 226, 170)),
            "carousel": sprites.create_carousel(),
            "stall": sprites.create_stall(TEAL),
            "stall2": sprites.create_stall(PINK),
            "tree": sprites.create_night_tree(),
            "tree2": sprites.create_night_tree(3),
            "crowd": sprites.create_crowd(1),
            "crowd2": sprites.create_crowd(2),
            "air1": sprites.create_air_balloon(RED),
            "air2": sprites.create_air_balloon(BLUE, GOLD),
            "air3": sprites.create_air_balloon(TEAL),
            "platform": sprites.create_platform(),
            "pavilion": sprites.create_pavilion(),
            "unicycle": sprites.create_unicycle(),
            "hoop": sprites.create_hoop(True),
            "star": race_sprites.create_star(),
        }
        for index, color in enumerate(colors):
            images[f"lantern{index}"] = sprites.create_lantern(color)
        anchors = {"platform": 0.44, "pavilion": 0.9, "hoop": 0.72, "star": 0.5}
        anchors.update({f"lantern{index}": 0.0 for index in range(3)})
        self.sprites = {
            name: FadingSprite(image, SIZES[name], anchors.get(name, 1.0))
            for name, image in images.items()
        }
        for name, sprite in self.sprites.items():
            on_the_rope = name in anchors or name == "unicycle"
            sprite.preload(13 if on_the_rope else 46, self.focal)
        self.wheels = [
            FadingSprite(sprites.create_wheel(index / 6), 24.0) for index in range(6)
        ]
        for wheel in self.wheels:
            wheel.preload(60, self.focal)
        # Below the screen when they are closer
        self.nearest = {}
        for name, sprite in [*self.sprites.items(), ("wheel", self.wheels[0])]:
            width, height = sprite.image.get_size()
            depth = CAMERA_HEIGHT - GROUND - sprite.width * height / width
            z = self.focal * depth / (self.height - self.horizon)
            self.nearest[name] = max(z, 24.0)
        scale = self.focal / CAMERA_Z
        net = sprites.create_trampoline()
        self.trampoline = compress(scaled(net, 5.8 * scale / net.get_width()))
        self.balloons = [
            compress(scaled(sprites.create_balloon(color), 0.9 * self.zoom))
            for color in (RED, GOLD, TEAL, PINK)
        ]

    def _place_scenery(self) -> None:
        """Things on the ground, and balloons at the height of the rope: the last one first"""
        rng = random.Random(11)
        big = ("red_tent", "wheel", "blue_tent", "carousel")
        items: List[tuple] = []
        end = self.walk.length + LAST
        for index, position in enumerate(range(44, int(end), 21)):
            side = 1 if index % 2 else -1
            items.append((position, big[index % 4], side * rng.uniform(25, 29), GROUND))
            far = big[(index + 2) % 4]
            items.append((position + 10, far, side * rng.uniform(56, 68), GROUND))
            stall = rng.choice(("stall", "stall2", "tree", "tree2"))
            items.append((position + 3, stall, -side * rng.uniform(15, 18), GROUND))
            tree = rng.choice(("tree", "tree2"))
            items.append((position + 8, tree, side * rng.uniform(40, 46), GROUND))
            crowd = rng.choice(("crowd", "crowd2"))
            items.append((position + 6, crowd, rng.uniform(-8, 8), GROUND))
        for index, position in enumerate(range(60, int(end), 48)):
            side = 1 if index % 2 else -1
            height = rng.uniform(-22, 2)
            x = side * rng.uniform(20, 34)
            items.append((position, f"air{1 + index % 3}", x, height))
        self.scenery = sorted(items, key=lambda item: -item[0])

    # Projection

    def project(self, position: float, x: float = 0.0, height: float = 0.0):
        """(x, y, scale) on the screen. height: above the rope"""
        z = position - self.position + CAMERA_Z
        scale = self.focal / z
        y = self.horizon + (self.camera_height - height) * scale
        return self.width / 2 + x * scale, y, scale

    def rope_height(self, position: float) -> float:
        """It goes down a little under the walker"""
        near = math.exp(-(((position - self.position) / 7) ** 2))
        wave = 0.06 * math.sin(1.7 * self.time + position / 6)
        return wave * (1 - near)

    def update(self, dt: float) -> None:
        walk = self.walk
        self.time += dt
        self.position = walk.position
        wanted = walk.fall is not None or walk.balance.zone > 0
        target = NET_HIGH if wanted else NET_LOW
        self.net += (target - self.net) * min(1.0, 4 * dt)
        self.net_wave *= math.exp(-3.5 * dt)

    @property
    def net_depth(self) -> float:
        return self.net + self.net_wave * math.sin(14 * self.time)

    # Drawing

    def draw(self) -> None:
        shift = self.sky.get_width() - self.width
        x = -shift * (0.2 + 0.6 * self.walk.progress)
        self.screen.blit(self.sky, (round(x), 0))
        self.screen.blit(self.ground, (0, self.horizon))
        self._draw_alley()
        for position, name, x, height in self.scenery:
            z = position - self.position + CAMERA_Z
            on_the_ground = height == GROUND
            if not (self.nearest[name] if on_the_ground else 24) < z < LAST:
                continue
            if not on_the_ground:
                height += 0.6 * math.sin(0.7 * self.time + position)
            if name == "wheel":
                sprite = self.wheels[int(5 * self.time + position) % 6]
            else:
                sprite = self.sprites[name]
            sprite.draw(self.screen, *self.project(position, x, height), self.focal)
        self._draw_things()

    def _draw_alley(self) -> None:
        """Lit path on the ground, under the rope"""
        near, far = self.position + 36, self.position + 270
        for half, color in ((10.5, (70, 84, 126)), (9.7, (94, 92, 134))):
            points = []
            for position, side in ((near, -1), (near, 1), (far, 1), (far, -1)):
                points.append(self.project(position, side * half, GROUND)[:2])
            pygame.draw.polygon(self.screen, color, points)
        step = 9
        for index in range(int(near / step), int(far / step)):
            for side in (-1, 1):
                x, y, scale = self.project(index * step, 10 * side, GROUND + 1)
                if y < self.height + 5:
                    size = max(1, 0.34 * scale)
                    pygame.draw.circle(self.screen, (236, 166, 130), (x, y), 1.7 * size)
                    pygame.draw.circle(self.screen, (255, 240, 190), (x, y), size)

    def _draw_mast(self, position: float) -> None:
        """Striped, from the ground to the platform"""
        x, top, scale = self.project(position, 0, -0.5)
        bottom = min(self.project(position, 0, GROUND)[1], self.height)
        width = max(2, round(0.5 * scale))
        left, stripe = round(x - width / 2), 1.6 * scale
        index = 0
        while top < bottom:
            size = min(stripe, bottom - top) + 1
            color = MAST_COLORS[index % 2]
            self.screen.fill(color, (left, round(top), width, math.ceil(size)))
            dark = tuple(int(0.75 * c) for c in color)
            right = left + width - width // 3
            self.screen.fill(dark, (right, round(top), width // 3, math.ceil(size)))
            top, index = top + stripe, index + 1

    def _draw_things(self) -> None:
        """The rope, and everything on it"""
        walk, start = self.walk, self.position
        self._draw_sprite("pavilion", walk.length + 3)
        self._draw_net()
        self._draw_rope()
        things: List[Tuple[float, str]] = [(p, "platform") for p in walk.platforms[:1]]
        for item in walk.items:
            if item.kind == world.HOOP and not item.done:
                things.append((item.position, "hoop"))
            elif item.kind in (world.STATION_ON, world.STATION_OFF):
                things.append((item.position, "platform"))
                if item.kind == world.STATION_ON and not item.done:
                    things.append((item.position - 0.01, "unicycle"))
        things += [(position, "star") for position in walk.stars]
        first = math.floor((start - 3) / 5)
        for index in range(max(first, 0), first + round(LAST_LANTERN / 5)):
            position = 5 * index + 2.5
            if all(abs(position - p) > PLATFORM + 0.5 for p in walk.platforms):
                if position < walk.length:
                    things.append((position, f"lantern{index % 3}"))
        for position, name in sorted(things, reverse=True):
            nearest = -6 if name == "platform" else -4 if name[0] == "l" else 0
            if not nearest < position - start < 200:
                continue
            if name == "platform":
                self._draw_mast(position)
            height = self.rope_height(position)
            if name == "star":
                height += 1.5 + 0.12 * math.sin(4 * self.time + position)
            self._draw_sprite(name, position, height)

    def _draw_sprite(self, name: str, position: float, height: float = 0.0) -> None:
        place = self.project(position, 0, height)
        self.sprites[name].draw(self.screen, *place, self.focal)

    def _draw_rope(self) -> None:
        start = max(self.position - 5.5, 0.0)
        end = self.walk.length + 0.7
        places = []
        position = start
        while position < end:
            places.append(self.project(position, 0, self.rope_height(position)))
            position += 1.0 + 0.08 * (position - start)
        places.append(self.project(end))
        for size, color in zip((0.25, 0.13), ROPE_COLORS):
            left = [(x - size * scale / 2, y) for x, y, scale in places]
            right = [(x + size * scale / 2, y) for x, y, scale in places]
            pygame.draw.polygon(self.screen, color, left + right[::-1])
            pygame.draw.lines(self.screen, color, False, [p[:2] for p in places], 2)

    def _draw_net(self) -> None:
        """Carried by balloons, always below the walker"""
        x, y, scale = self.project(self.position, 0, -self.net_depth)
        if self.walk.progress > 0.97 or self.walk.position < 1:
            return
        for index, balloon in enumerate(self.balloons):
            side = 1 if index % 2 else -1
            back = index < 2
            start = x + side * (2.3 if back else 2.75) * scale, y - 0.1 * scale
            sway = 7 * math.sin(1.3 * self.time + index) * self.zoom
            end = start[0] + side * (10 if back else 30) * self.zoom + sway
            top = y - (2.5 if back else 1.7) * scale
            pygame.draw.aaline(self.screen, CREAM, start, (end, top))
            self.screen.blit(balloon, balloon.get_rect(midbottom=(end, top)))
        self.screen.blit(self.trampoline, self.trampoline.get_rect(center=(x, y)))


class TightropeScene(WorldScene):
    MUSIC = "music_tightrope"
    HINT = PLANE
    SOUNDS = (
        "shimmer_win",
        "whoosh",
        "magic",
        "sparkle",
        "combo",
        "pop",
        "flap",
        "boing",
        "land",
        *CHIMES,
    )

    def load(self) -> None:
        self.walk = Walk(self.duration, self.short)
        self.view = RopeView(self.screen, self.walk)
        self.gauge = BalanceGauge(self.zoom)
        self.sparkles = Sparkles(self.zoom)
        self._load_walker()
        wind = scaled(sprites.create_wind(), 0.8 * self.zoom)
        wind = {1: wind, -1: pygame.transform.flip(wind, True, False)}
        self.wind = {side: compress(image) for side, image in wind.items()}
        self.leaf_images = []
        for color in LEAVES:
            leaf = scaled(sprites.create_leaf(color), self.zoom)
            turned = [pygame.transform.rotate(leaf, 30 * k) for k in range(6)]
            self.leaf_images.append([compress(image) for image in turned])
        self.leaves: List[list] = []  # x, y, speeds, color, age
        self.doves = {}
        for side in (-1, 1):
            images = [sprites.create_dove(index / 6) for index in range(6)]
            images.append(sprites.create_dove(0, True))
            images = [scaled(image, 0.62 * self.zoom) for image in images]
            if side > 0:  # Looking at the middle
                images = [pygame.transform.flip(image, True, False) for image in images]
            self.doves[side] = [compress(image) for image in images]
        self.spectators = compress(sprites.create_spectators(self.width))
        self.bulbs = []
        for lit in (False, True):
            canvas = sprites.create_soft_canvas(50, 50, sprites.GLOW)
            if lit:
                for radius in range(24, 9, -2):
                    color = (*sprites.GLOW, 34)
                    canvas.ellipse(0, 0, 2 * radius, 2 * radius, color, 0, False)
            canvas.ellipse(0, 0, 21, 21, (64, 52, 110), 0, False)
            color = (255, 244, 190) if lit else (120, 104, 160)
            canvas.ellipse(0, 0, 15, 15, color, 0, False)
            self.bulbs.append(compress(scaled(canvas.get(), self.zoom)))
        self.phase = 0.0
        self.control = 0.0
        self.pole_tilt = 0.0
        self.chime = 0
        self.arrival_age = 0.0
        self.warning_time = 0.0
        self.applause = 0.0  # Remaining time

    def _load_walker(self) -> None:
        zoom = WALKER_SCALE * self.zoom
        self.walkers = {}
        for on_wheel in (False, True):
            phases = sprites.WHEEL_PHASES if on_wheel else sprites.WALK_PHASES
            for phase in range(phases):
                image = sprites.create_walker(phase / phases, on_wheel)
                image = scaled(image, zoom)
                for tilt in range(-MAX_TILT, MAX_TILT + 1, TILT_STEP):
                    turned = pygame.transform.rotozoom(image, -tilt, 1.0)
                    self.walkers[on_wheel, phase, tilt] = compress(turned)
        feet = sprites.WALKER_FEET - sprites.WALKER_SIZE[1] / 2
        self.feet = Vector(0, -feet * zoom)  # Center of the image, from the feet
        pole = scaled(sprites.create_pole(), zoom)
        self.poles = [
            compress(pygame.transform.rotozoom(pole, -angle, 1.0))
            for angle in range(0, 180, POLE_STEP)
        ]
        tumbler = scaled(sprites.create_tumbler(), zoom)
        self.tumblers = [
            compress(pygame.transform.rotozoom(tumbler, -30 * index, 1.0))
            for index in range(12)
        ]
        self.bows = [
            compress(scaled(sprites.create_bow(up), zoom)) for up in (False, True)
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        walk = self.walk
        self.control = balance_control(self.motion) if playing else 0.0
        steady = self.motion.spread
        for event, detail in walk.update(dt, self.control, steady, playing):
            self._handle(event, detail)
        self.view.update(dt)
        self.sparkles.update(dt)
        self.score = walk.collected
        pace = 0.34 if not walk.riding else 0.22
        self.phase = (self.phase + walk.speed * pace * dt) % 1.0
        target = POLE_TILT * self.control
        self.pole_tilt += (target - self.pole_tilt) * min(1.0, 9 * dt)
        active = walk.fall is None and not walk.on_platform and not walk.arrived
        self.gauge.update(dt, active and self.motion.visible)
        self._move_leaves(dt)
        self.applause = max(0.0, self.applause - dt)
        if walk.riding and playing and random.random() < 22 * dt:
            x, y = self.view.project(walk.position)[:2]
            self.sparkles.add(x, y, 130)
        if playing and active:
            self._help(dt)
        if walk.arrived:
            self.arrival_age += dt
            self._celebrate(dt)

    def _help(self, dt: float) -> None:
        """Show the gesture when the walker is about to fall"""
        balance = self.walk.balance
        correcting = self.control * balance.value < -0.1
        in_danger = balance.zone > 0 and not correcting
        self.warning_time = self.warning_time + dt if in_danger else 0.0
        if self.warning_time > 0.5:
            self.show_hint(LEAN if self.walk.falls % 2 else PLANE, 0.4)

    def _celebrate(self, dt: float) -> None:
        if random.random() < 2.6 * dt:  # Fireworks
            x, y = random.uniform(0.08, 0.92), random.uniform(0.05, 0.26)
            place = x * self.width, y * self.height
            color = random.choice(RAINBOW)
            zoom = self.zoom
            self.particles.burst(place, (color, WHITE), 46, 420 * zoom, 7 * zoom, 1.1)
            play_sound("pop")
        if self.arrival_age > 1.8:
            self.win(3 if self.walk.falls < 3 else 2)

    def _handle(self, event: str, detail) -> None:
        zoom, burst = self.zoom, self.particles.burst
        x, y = self.view.project(self.walk.position)[:2]
        body = x, y - BODY * zoom
        if event == world.STAR:
            self.chime = self.chime + 1 if detail == 0 else 0
            play_sound(CHIMES[min(self.chime, len(CHIMES) - 1)])
            count = 12 if detail == 0 else 5
            burst(body, (GOLD, WHITE), count, 300 * zoom, 7 * zoom, 0.5)
        elif event in (world.BLOW, world.FELL):
            play_sound("whoosh")
        elif event == world.LANDED:
            play_sound("pop")
        elif event in (world.BIRD, world.LEFT):
            play_sound("flap")
        elif event == world.BOUNCE:
            play_sound("boing")
            self.view.net_wave = 0.5
            place = self.view.project(self.walk.position, 0, -NET_HIGH)[:2]
            burst(place, (GOLD, PINK, CREAM), 24, 480 * zoom, 9 * zoom, 0.7)
        elif event == world.BACK:
            play_sound("land")
            burst((x, y), (WHITE, GOLD), 16, 300 * zoom, 8 * zoom, 0.5)
        elif event in (world.STATION_ON, world.STATION_OFF, world.HOOP):
            play_sound("combo" if event == world.HOOP else "magic")
            self.applause = 1.5
            burst(body, RAINBOW, 40, 620 * zoom, 10 * zoom, 0.8)
            for _ in range(16):
                self.sparkles.add(*body, 380)
        elif event == world.ARRIVED:
            play_sound("sparkle")
            for side in (0.1, 0.9):
                place = side * self.width, 0.5 * self.height
                burst(place, RAINBOW, 60, 900 * zoom, 11 * zoom, 1.2)

    def _move_leaves(self, dt: float) -> None:
        """Carried by the wind. They come before the gust"""
        gust = self.walk.gust
        if gust and random.random() < (34 if gust.blowing else 9) * dt:
            x = -30 if gust.side > 0 else self.width + 30
            y = random.uniform(0.3, 0.85) * self.height
            speed = random.uniform(500, 800) if gust.blowing else 190
            speed *= gust.side * self.zoom
            self.leaves.append([x, y, speed, random.randrange(4), random.random()])
        for leaf in self.leaves:
            leaf[4] += dt
            if gust and gust.blowing:
                leaf[2] += 900 * gust.side * self.zoom * dt
            leaf[0] += leaf[2] * dt
            leaf[1] += 70 * self.zoom * math.sin(5 * leaf[4]) * dt
        self.leaves = [leaf for leaf in self.leaves if -60 < leaf[0] < self.width + 60]

    # Drawing

    def draw_world(self) -> None:
        self.view.draw()
        walk = self.walk
        if walk.fall is not None:
            self._draw_fall(walk.fall)
        elif walk.arrived:
            self._draw_bow()
        else:
            self._draw_walker()
        self._draw_wind()
        self.sparkles.draw(self.screen)

    def _blit_pole(self, center, angle: float) -> None:
        index = round(angle / POLE_STEP) % len(self.poles)
        image = self.poles[index]
        self.screen.blit(image, image.get_rect(center=center))

    def _draw_walker(self) -> None:
        walk = self.walk
        feet = Vector(self.view.project(walk.position)[:2])
        value = walk.balance.value
        tilt = TILT_STEP * round(value * MAX_TILT / TILT_STEP)
        riding = walk.riding
        phases = sprites.WHEEL_PHASES if riding else sprites.WALK_PHASES
        frame = int(self.phase * phases) % phases
        height = (173 if riding else 97) * WALKER_SCALE
        hands = feet + Vector(0, -height * self.zoom).rotate(tilt)
        pole = tilt + self.pole_tilt
        self._blit_pole(hands, pole)
        image = self.walkers[riding, frame, tilt]
        self.screen.blit(image, image.get_rect(center=feet + self.feet.rotate(tilt)))
        self._draw_birds(hands, pole)
        pivot = hands - (0, 14 * self.zoom)
        self.gauge.draw(self.screen, pivot, value)

    def _draw_birds(self, hands: Vector, angle: float) -> None:
        for bird in self.walk.birds:
            if bird.age < 0:
                continue
            side = bird.side
            half = (sprites.POLE_LENGTH / 2 - 8) * WALKER_SCALE * self.zoom
            perch = hands + Vector(side * half, 0).rotate(angle)
            perch.y -= 26 * self.zoom
            images = self.doves[side]
            if bird.resting:
                image = images[6]
                perch.y -= 2 * self.zoom * abs(math.sin(4 * self.time))
            else:
                image = images[int(11 * self.time) % 6]
                if bird.leaving > 0:
                    far, direction = bird.leaving / 1.6, side
                else:
                    ratio = bird.age / world.BIRD_FLIGHT
                    far, direction = 1 - ratio * (2 - ratio), side
                perch.x += direction * 0.55 * self.width * far
                perch.y -= 330 * self.zoom * far * (1.2 - 0.5 * far)
                perch.y += 12 * self.zoom * math.sin(6 * self.time) * min(1, 4 * far)
            self.screen.blit(image, image.get_rect(center=perch))

    def _draw_fall(self, age: float) -> None:
        """Down to the trampoline, then back on the rope with a somersault"""
        walk = self.walk
        x, y, scale = self.view.project(walk.position)
        side = walk.fall_side
        depth = self.view.net_depth - 0.3
        if age < world.FALL:
            ratio = age / world.FALL
            shift, drop = 1.3 * ratio, depth * ratio * ratio
            angle = side * (30 + 50 * ratio)
        else:
            ratio = min((age - world.FALL) / world.RISE, 1.0)
            shift = 1.3 * (1 - ratio)
            drop = depth * (1 - ratio) - 4 * FLIGHT_PEAK * ratio * (1 - ratio)
            angle = side * (80 + 280 * ratio)
        center = Vector(x + side * shift * scale, y + drop * scale - BODY * self.zoom)
        self._blit_pole(center, angle)
        image = self.tumblers[round(angle / 30) % 12]
        self.screen.blit(image, image.get_rect(center=center))

    def _draw_bow(self) -> None:
        x, y, _ = self.view.project(self.walk.position + 0.6)
        age = self.arrival_age
        hop = 42 * abs(math.sin(5 * age)) * self.zoom
        image = self.bows[int(2.4 * age) % 2]
        self.screen.blit(image, image.get_rect(midbottom=(x, y + 8 - hop)))
        rise = min(1.0, age / 0.7)
        rise = 1 - (1 - rise) ** 2
        top = self.height - 170 * self.zoom * rise
        top += 9 * self.zoom * math.sin(8 * age)
        self.screen.blit(self.spectators, (0, round(top)))

    def _draw_wind(self) -> None:
        gust = self.walk.gust
        if gust:
            image = self.wind[gust.side]
            half = image.get_width() / 2
            if not gust.blowing:  # Waiting at the border of the screen
                ratio = gust.age / GUST_WARNING
                swing = 18 * self.zoom * math.sin(7 * gust.age)
                x = half * (-0.8 + 1.7 * min(1.0, 2.5 * ratio)) + swing
                places = [(x, 0.5)]
            else:
                age = gust.age - GUST_WARNING
                places = []
                for index, y in enumerate((0.38, 0.52, 0.66, 0.46)):
                    ratio = age / 0.9 - 0.42 * index
                    places.append((-half + (self.width + 2 * half) * ratio, y))
            for x, y in places:
                if -half < x < self.width + half:
                    x = x if gust.side > 0 else self.width - x
                    rect = image.get_rect(center=(x, y * self.height))
                    self.screen.blit(image, rect)
        for x, y, _, color, age in self.leaves:
            image = self.leaf_images[color][int(9 * age) % 6]
            self.screen.blit(image, image.get_rect(center=(x, y)))

    def draw_hud(self) -> None:
        """Garland: its bulbs show the progress"""
        count = 13
        lit = self.walk.progress * count
        points = []
        for index in range(count):
            ratio = (index + 0.5) / count
            y = 26 + 130 * ratio * (1 - ratio)
            points.append((ratio * self.width, y * self.zoom))
        ends = [(0, 20 * self.zoom), *points, (self.width, 20 * self.zoom)]
        pygame.draw.lines(self.screen, (54, 44, 100), False, ends, 3)
        for index, point in enumerate(points):
            image = self.bulbs[index < lit]
            self.screen.blit(image, image.get_rect(center=point))

    def autopilot(self, body: FakeBody) -> None:
        """With the arms, then with the body"""
        value = self.walk.balance.value
        correction = min(max(-2.2 * value, -1.0), 1.0)
        if self.walk.progress < 0.5:
            body.lean = 0.0
            body.fly(correction)
        else:
            body.hands = DOWN
            body.lean = 15 * correction

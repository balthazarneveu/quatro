"""A sea turtle swims from the coral reef up to the moon, and takes the babies along."""

import math
import random
from functools import lru_cache
from typing import List, Optional, Sequence

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.games.turtle_world import (
    BABY,
    BUBBLE,
    CARRIERS,
    CHEST,
    EGG,
    JELLY,
    KELP,
    LEFT,
    PUFFER,
    RANGE,
    RIGHT,
    USUAL_SPEED,
    Baby,
    Item,
    TurtleWorld,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import turtle_sprites as sprites
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import SWIM
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
WIDTH = 720  # Reference width, like in the simulation

BABIES, SHORT_BABIES = 10, 7
TILT_STEP = 3  # degrees
ARM_STEP = 4
REACHES = (0.35, 0.6, 0.8, 1.0)
BABY_FRAMES, JELLY_FRAMES, KELP_FRAMES, WHALE_FRAMES = 8, 12, 14, 12
PUFFER_SIZES = 6
LEDGE_GAP = 430
BACKGROUND_TRAVEL = 3.2  # Heights of the screen
SHOULDERS, HIPS, HEAD = (72.0, -50.0), (52.0, 66.0), -110.0
FIZZ = [(255, 255, 255), (190, 240, 255), (255, 236, 150)]
SHARDS = [(255, 248, 230), (255, 255, 255), (255, 190, 200)]
GOLD = [(255, 214, 70), (255, 244, 180), (255, 180, 60)]
ENERGY_TO_PLAY = 0.12
HINT_DELAY = 6.0  # seconds without moving


@lru_cache(maxsize=None)
def get_flipper(side: int, angle: int, reach: int, scale: float):
    """Image, center relative to the shoulder. angle and reach are numbers of steps"""
    if side == LEFT:
        image, center = get_flipper(RIGHT, angle, reach, scale)
        image = pygame.transform.flip(image, True, False)
        center = Vector(-center.x, center.y)
    else:
        angle *= ARM_STEP
        image, center = sprites.create_flipper(angle, REACHES[reach], scale)
    image.set_alpha(255, pygame.RLEACCEL)
    return image, center


class Turned:
    """Versions of an image for each inclination"""

    def __init__(self, image: pygame.Surface, scale: float, limit: float, step: float):
        self.step = step
        self.count = math.ceil(limit / step)
        self.images = []
        for index in range(-self.count, self.count + 1):
            turned = pygame.transform.rotozoom(image, -index * step, scale)
            turned.set_alpha(255, pygame.RLEACCEL)
            self.images.append(turned)

    def get(self, angle: float) -> pygame.Surface:
        index = min(max(round(angle / self.step), -self.count), self.count)
        return self.images[index + self.count]


class TinyBubbles:
    """Rising and swaying, behind the flippers"""

    def __init__(self):
        self.bubbles: List[list] = []  # x, y, speed, life, size

    def add(self, x: float, y: float, count: int = 1, spread: float = 14.0) -> None:
        for _ in range(count):
            dx, dy = (random.uniform(-spread, spread) for _ in range(2))
            life = random.uniform(0.7, 1.8)
            self.bubbles.append(
                [x + dx, y + dy, random.uniform(30, 110), life, random.randrange(4)]
            )

    def update(self, dt: float, scroll: float) -> None:
        for bubble in self.bubbles:
            bubble[1] += 0.8 * scroll - bubble[2] * dt
            bubble[0] += 26 * math.sin(6 * bubble[3] + bubble[2]) * dt
            bubble[3] -= dt
        self.bubbles = [bubble for bubble in self.bubbles if bubble[3] > 0]


class TurtleScene(WorldScene):
    MUSIC = "music_turtle"
    HINT = SWIM
    LOADING_COLOR = (64, 178, 208)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "boing",
        "whoosh",
        "bubble",
        "pop",
        "splash",
        *(f"chime_{index}" for index in range(5)),
    )

    def load(self) -> None:
        babies = SHORT_BABIES if self.short else BABIES
        # Alone, the banner and the stars are above the sea
        surface = 560.0 if self.short else 690.0
        self.world = TurtleWorld(self.duration, babies, surface)
        self.bubbles = TinyBubbles()
        self.hint_age = 0.0
        self.splashed = False
        self.rock_zones = {}  # Landscape of each rock on the sides
        self._load_landscape()
        self._load_turtles()
        self._load_inhabitants()

    def _sprite(self, image: pygame.Surface, scale: float = 1.0) -> pygame.Surface:
        return sprites.resized(image, self.zoom * scale)

    def _load_landscape(self) -> None:
        zoom = self.zoom
        self.travel = round(BACKGROUND_TRAVEL * self.height)
        self.water = sprites.create_water(self.width, self.height + self.travel, zoom)
        self.floor = self._sprite(sprites.create_sea_floor())
        self.wreck = self._sprite(sprites.create_wreck())
        self.ledges = {}
        for zone in sprites.LEDGES:
            images = [self._sprite(sprites.create_ledge(zone, seed)) for seed in (1, 5)]
            self.ledges[zone] = [
                images,
                [self._flipped(image) for image in images],
            ]
        self.kelps = []
        for seed in (1, 2):
            image = self._sprite(sprites.create_kelp(seed))
            images = sprites.waving(image, KELP_FRAMES, 30 * zoom, vertical=False)
            self.kelps.append([self._ready(image) for image in images])
        size = (round(250 * zoom), round(860 * zoom))
        self.rays = [
            sprites.create_ray(*size, color)
            for color in ((255, 255, 220), (190, 210, 255))
        ]
        self.sky_height = round(self.world.surface_y * zoom)
        self.sky = sprites.create_sky(self.width, self.sky_height, zoom)
        self.tail = self._sprite(sprites.create_whale_tail(), 0.8)

    def _load_turtles(self) -> None:
        zoom = self.zoom
        self.shell = Turned(sprites.create_shell(), 0.245 * zoom, 36, TILT_STEP)
        self.heads = {
            eyes: Turned(sprites.create_head(eyes), 0.275 * zoom, 48, TILT_STEP)
            for eyes in ("open", "closed", "happy")
        }
        babies = len(sprites.BABY_SHELLS)
        self.babies = [
            [
                Turned(
                    sprites.create_baby(variant, frame / BABY_FRAMES, happy),
                    0.27 * zoom,
                    40,
                    10,
                )
                for frame in range(BABY_FRAMES)
            ]
            for happy in (False, True)
            for variant in range(babies)
        ]
        for side in (LEFT, RIGHT):
            for angle in range(-96 // ARM_STEP, 104 // ARM_STEP + 1):
                for reach in range(len(REACHES)):
                    get_flipper(side, angle, reach, zoom)
        icon = [sprites.create_baby(variant, 0.25) for variant in range(babies)]
        self.icons = [pygame.transform.smoothscale_by(i, 0.19 * zoom) for i in icon]
        self.empty_icon = self.icons[0].copy()
        self.empty_icon.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.empty_icon.fill((20, 50, 90, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.empty_icon.set_alpha(120)

    def _load_inhabitants(self) -> None:
        zoom = self.zoom
        self.big_bubble = self._ready(sprites.create_bubble(round(132 * zoom)))
        self.bubble = self._ready(sprites.create_bubble(max(8, round(58 * zoom))))
        self.tiny = [
            sprites.create_bubble(max(3, round(size * zoom)))
            for size in (9, 13, 18, 25)
        ]
        variants = range(len(sprites.BABY_SHELLS))
        self.eggs = [
            Turned(
                pygame.transform.smoothscale_by(sprites.create_egg(variant), 2),
                0.4 * zoom,
                12,
                4,
            )
            for variant in variants
        ]
        self.chest = self._sprite(sprites.create_chest())
        self.jellies = [
            [
                self._sprite(sprites.create_jelly(variant, frame / JELLY_FRAMES))
                for frame in range(JELLY_FRAMES)
            ]
            for variant in range(len(sprites.JELLIES))
        ]
        self.halos = [
            create_glow([c * 0.42 for c in color], round(330 * zoom)).convert()
            for color in sprites.JELLIES
        ]
        self.puffers = [
            self._sprite(sprites.create_puffer(step / (PUFFER_SIZES - 1)))
            for step in range(PUFFER_SIZES)
        ]
        self.fish = []
        for variant in range(len(sprites.FISH)):
            image = self._sprite(sprites.create_fish(variant), 0.85)
            images = sprites.waving(image, 6, 5 * zoom, vertical=True)
            flipped = [self._flipped(image) for image in images]
            self.fish.append({1: [self._ready(image) for image in images], -1: flipped})
        whale = self._sprite(sprites.create_whale(), 1.05)
        images = sprites.waving(whale, WHALE_FRAMES, 46 * zoom, vertical=True)
        self.whale = [self._ready(image) for image in images]
        self.lights = [
            create_glow(
                (60 * k, 200 * k, 190 * k), round((16 + 26 * k) * zoom)
            ).convert()
            for k in (0.3, 0.45, 0.6, 0.8, 1.0)
        ]
        self.magic_glow = create_glow((70, 90, 60), round(420 * zoom)).convert()

    @staticmethod
    def _ready(image: pygame.Surface) -> pygame.Surface:
        image.set_alpha(255, pygame.RLEACCEL)
        return image

    def _flipped(self, image: pygame.Surface) -> pygame.Surface:
        return self._ready(pygame.transform.flip(image, True, False))

    # ------------------------------ game ------------------------------
    def play(self, dt: float, playing: bool) -> None:
        world, motion = self.world, self.motion
        hands = motion.hands if motion.visible else (None, None)
        world.move_arms(hands, motion.energies, dt)
        if playing:
            # A turtle is steered by leaning or by stepping aside
            side = motion.side + 0.6 * motion.lean
            world.steer(side, motion.energies, motion.flapped, dt)
            moving = motion.energy > ENERGY_TO_PLAY
            self.hint_age = 0.0 if moving else self.hint_age + dt
            if self.hint_age > HINT_DELAY and self.play_time > 8:
                self.hint_age = 0.0
                self.show_hint()
        else:
            world.tilt *= math.exp(-3 * dt)
        world.update(dt, playing)
        self._react()
        self._add_bubbles(dt)
        if self.over and self.end_time > 0.3 and not self.splashed:
            self.splashed = True
            play_sound("splash")
        if playing and self.play_time >= self.duration:
            self.score = len(world.babies)
            self.win(3 if self.score >= 0.6 * world.total else 2)

    def _react(self) -> None:
        for name, position, number in self.world.events:
            center, zoom = self._place(position), self.zoom
            if name == "bubble":
                play_sound(f"chime_{number}")
                self.particles.burst(center, FIZZ, 9, 260 * zoom, 6 * zoom, 0.5)
                self.bubbles.add(position.x, position.y, 4, 24)
            elif name == "boing":
                play_sound("boing")
                self.bubbles.add(position.x, position.y, 14, 50)
            elif name == "stroke":
                self.bubbles.add(position.x, position.y + 70, 8, 60)
            elif name == "whale":
                play_sound("magic")
            elif name in CARRIERS:
                play_sound("pop" if name == BABY else "sparkle")
                play_sound(f"chime_{min(number, 4)}")
                colors = {EGG: SHARDS, CHEST: GOLD}.get(name, FIZZ)
                self.particles.burst(center, colors, 34, 460 * zoom, 9 * zoom, 0.9)
                self.bubbles.add(position.x, position.y, 12, 50)
        self.world.events.clear()

    def _add_bubbles(self, dt: float) -> None:
        world = self.world
        for side in (LEFT, RIGHT):
            if random.random() < 22 * dt * min(self.motion.energies[side], 1.0):
                self.bubbles.add(*self._tip(side))
        if random.random() < 2.5 * dt:
            self.bubbles.add(random.uniform(-330, 330), random.uniform(700, 1280))
        self.bubbles.update(dt, world.speed * dt * (1 - world.surface))

    def _tip(self, side: int) -> Vector:
        """Hand of the turtle"""
        world = self.world
        sign = -1 if side == LEFT else 1
        arm = Vector(150 * world.reaches[side], 0).rotate(world.arms[side])
        place = Vector(sign * (SHOULDERS[0] + arm.x), SHOULDERS[1] + arm.y)
        return world.position + place.rotate(world.tilt)

    # ------------------------------ drawing ------------------------------
    def _place(self, position: Sequence[float]) -> Vector:
        x, y = position
        return Vector((WIDTH / 2 + x) * self.zoom, y * self.zoom)

    def _blit(self, image: pygame.Surface, position, flags: int = 0) -> None:
        rect = image.get_rect(center=self._place(position))
        self.screen.blit(image, rect, special_flags=flags)

    def draw_world(self) -> None:
        world = self.world
        top = round(self.travel * (1 - min(world.journey, 1.0)))
        self.screen.blit(self.water, (0, 0), (0, top, self.width, self.height))
        self._draw_rays()
        self._draw_schools()
        self._draw_whale()
        self._draw_scenery()
        self._draw_plankton()
        for item in world.items:
            self._draw_item(item)
        if world.surface > 0:
            self._draw_sky()
        for baby in reversed(world.babies):
            self._draw_baby(baby)
        self._draw_turtle()
        for x, y, _, life, size in self.bubbles.bubbles:
            if y > world.surface * world.surface_y:
                image = self.tiny[max(size - (life < 0.3), 0)]
                self._blit(image, (x, y))
        if world.surface > 0:
            self._draw_waves()

    def _draw_rays(self) -> None:
        journey = self.world.journey
        if 0.5 < journey < 0.8:
            return
        ray = self.rays[journey > 0.6]
        # They come and go by sliding above the screen
        strength = max(1 - journey / 0.5, (journey - 0.8) / 0.1)
        hidden = 900 * (1 - min(strength * 2.5, 1.0))
        for index, x in enumerate((-250, -20, 210)):
            sway = 46 * math.sin(0.35 * self.time + 2 * index)
            self._blit(ray, (x + sway, 360 - 90 * index % 200 - hidden))

    def _draw_schools(self) -> None:
        for school in self.world.schools:
            images = self.fish[school.variant][school.direction]
            for position, phase in school.positions():
                frame = int(9 * self.time + phase) % len(images)
                self._blit(images[frame], position)

    def _draw_whale(self) -> None:
        ratio = self.world.whale
        if ratio is None:
            return
        frame = int(5 * self.time) % WHALE_FRAMES
        y = 500 - 190 * ratio + 24 * math.sin(3 * ratio)
        self._blit(self.whale[frame], (-960 + 1920 * ratio, y))

    def _draw_scenery(self) -> None:
        world = self.world
        if world.wreck_y is not None and world.wreck_y < 1650:
            self._blit(self.wreck, (0, world.wreck_y))
        floor_y = 1060 + world.distance
        if floor_y < 1540:
            self._blit(self.floor, (0, floor_y))
        if world.surface >= 1:
            return
        # Rocks on both sides, one after the other
        gap, hide = LEDGE_GAP, 260 * world.surface
        first = math.floor((world.distance - 1280 - 260) / gap)
        for index in range(max(first, 1), first + 7):
            y = 1060 + world.distance - gap * index
            if not -260 < y < 1540:
                continue
            side = LEFT if index % 2 else RIGHT
            zone = self._zone_of(index)
            sign = -1 if side == LEFT else 1
            if zone == KELP:
                self._draw_kelp(index, sign, y)
            image = self.ledges[zone][side][index // 2 % 2]
            # Some rocks are further from the middle of the screen
            x = WIDTH / 2 - 105 + 34 * math.sin(2.3 * index) + hide
            rect = image.get_rect(center=self._place((sign * x, y)))
            self.screen.blit(image, rect)

    def _zone_of(self, index: int) -> str:
        """The landscape of a rock is chosen when it appears, and doesn't change"""
        if index not in self.rock_zones:
            self.rock_zones[index] = self.world.zone
        return self.rock_zones[index]

    def _draw_kelp(self, index: int, sign: int, y: float) -> None:
        for strand, (x, dy) in enumerate(((300, -40), (215, 130))):
            images = self.kelps[(index + strand) % 2]
            frame = int(7 * self.time + 5 * strand + 3 * index) % KELP_FRAMES
            self._blit(images[frame], (sign * x, y + dy))

    def _draw_plankton(self) -> None:
        plankton = self.world.plankton
        if plankton.amount < 0.05:
            return
        surface = self.world.surface * self.world.surface_y
        for index, (x, y, light) in enumerate(plankton.dots):
            if index > plankton.amount * len(plankton.dots) or y < surface:
                continue
            twinkle = 0.22 + 0.18 * math.sin(2 * self.time + index)
            level = min(int(5 * max(light, twinkle)), 4)
            self._blit(self.lights[level], (x, y), pygame.BLEND_RGB_ADD)

    def _draw_item(self, item: Item) -> None:
        x, y = item.position
        sway = math.sin(2.4 * self.time + item.phase)
        if item.kind == BUBBLE:
            self._blit(self.bubble, (x + 5 * sway, y))
        elif item.kind in (EGG, BABY):
            glow = self.magic_glow
            self._blit(glow, (x, y), pygame.BLEND_RGB_ADD)
            if item.kind == EGG:
                variant = item.variant % len(self.eggs)
                wobble = 12 * math.sin(9 * self.time) * max(sway, 0)
                self._blit(self.eggs[variant].get(wobble), (x, y + 2))
            else:
                frame = int(8 * self.time) % BABY_FRAMES
                images = self.babies[item.variant % len(sprites.BABY_SHELLS)]
                self._blit(images[frame].get(10 * sway), (x, y))
            self._blit(self.big_bubble, (x, y + 3 * sway))
        elif item.kind == CHEST:
            self._blit(self.magic_glow, (x, y), pygame.BLEND_RGB_ADD)
            variant = item.variant % len(sprites.BABY_SHELLS)
            self._blit(self.chest, (x, y))
            self._blit(self.babies[variant][0].get(8 * sway), (x, y - 46 - 6 * sway))
        elif item.kind == JELLY:
            shake = 16 * item.squash * math.sin(26 * self.time)
            self._blit(self.halos[item.variant], (x, y - 30), pygame.BLEND_RGB_ADD)
            frame = int((9 + 14 * item.squash) * self.time + 2 * item.phase)
            image = self.jellies[item.variant][frame % JELLY_FRAMES]
            self._blit(image, (x + shake, y))
        elif item.kind == PUFFER:
            size = min(2.2 * item.squash, 1.0) + 0.08 * sway
            step = min(max(round(size * (PUFFER_SIZES - 1)), 0), PUFFER_SIZES - 1)
            self._blit(self.puffers[step], (x, y + 8 * sway))

    def _draw_baby(self, baby: Baby) -> None:
        happy = baby.age < 1.2 or self.over
        variant = baby.variant % len(sprites.BABY_SHELLS)
        images = self.babies[variant + happy * len(sprites.BABY_SHELLS)]
        rhythm = 7 + 9 * self.world.speed / USUAL_SPEED
        frame = int(rhythm * 0.9 * self.time + 3 * baby.index) % BABY_FRAMES
        x, y = baby.position
        jump = 46 * max(math.sin(5 * self.time + 1.3 * baby.index), 0) * self.over
        self._blit(images[frame].get(baby.angle), (x, y - jump))

    def _draw_turtle(self) -> None:
        world = self.world
        shake = world.wobble**2 * math.sin(24 * self.time)
        tilt = world.tilt + 12 * shake

        def put(image, x, y, offset=(0, 0)):
            self._blit(
                image, world.position + Vector(x, y).rotate(tilt) + Vector(offset)
            )

        kick = math.sin(5 * self.time) * (6 + 16 * min(self.motion.energy, 1.0))
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            angle = round((58 + sign * tilt + sign * kick) / ARM_STEP)
            image, center = get_flipper(side, angle, 0, 0.55 * self.zoom)
            put(image, sign * HIPS[0], HIPS[1], center / self.zoom)
            angle = round((world.arms[side] + sign * tilt) / ARM_STEP)
            reach = min(
                range(len(REACHES)), key=lambda i: abs(REACHES[i] - world.reaches[side])
            )
            image, center = get_flipper(side, angle, reach, self.zoom)
            put(image, sign * SHOULDERS[0], SHOULDERS[1], center / self.zoom)
        eyes = "closed" if self.time % 3.4 < 0.14 else "open"
        if world.joy > 0 or self.over:
            eyes = "happy"
        turn = tilt + 0.9 * world.tilt + 3 * math.sin(1.3 * self.time)
        put(self.heads[eyes].get(turn), 0.25 * world.tilt, HEAD)
        put(self.shell.get(tilt), 0, 0)

    def _surface_line(self) -> float:
        """Comes from the top of the screen"""
        ratio = self.world.surface
        return self.world.surface_y * ratio * (2 - ratio) - 30 * (1 - ratio)

    def _draw_sky(self) -> None:
        line = round(self._surface_line() * self.zoom)
        self.screen.blit(self.sky, (0, line - self.sky_height))
        if self.over:  # The whale says goodbye
            ratio = min(self.end_time / 2.6, 1.0)
            rise = 130 * math.sin(math.pi * ratio) * self.zoom
            self.screen.set_clip((0, 0, self.width, line))
            rect = self.tail.get_rect(midtop=(0.78 * self.width, line - rise))
            self.screen.blit(self.tail, rect)
            self.screen.set_clip(None)

    def _draw_waves(self) -> None:
        zoom = self.zoom
        line = self._surface_line()
        for color, width, shift in (
            ((120, 190, 220), 16, 9),
            ((226, 246, 255), 7, 0),
        ):
            points = []
            for step in range(25):
                x = -WIDTH / 2 + 30 * step
                wave = 7 * math.sin(0.018 * x + 2 * self.time)
                wave += 4 * math.sin(0.041 * x - 2.6 * self.time)
                points.append(self._place((x, line + wave + shift)))
            pygame.draw.lines(
                self.screen, color, False, points, max(1, round(width * zoom))
            )

    def draw_hud(self) -> None:
        world = self.world
        step = self.icons[0].get_width() * 1.04
        step = min(step, 0.95 * self.width / world.total)
        left = self.width / 2 - step * (world.total - 1) / 2
        for index in range(world.total):
            image = self.empty_icon
            bounce = 0.0
            if index < len(world.babies):
                baby = world.babies[index]
                image = self.icons[baby.variant % len(self.icons)]
                bounce = 26 * max(0.0, 1 - 2 * baby.age) * self.zoom
            center = (left + step * index, 52 * self.zoom + bounce)
            self.screen.blit(image, image.get_rect(center=center))

    # ------------------------------ demo ------------------------------
    def autopilot(self, body: FakeBody) -> None:
        """Breaststroke, towards the next thing to collect"""
        angle = 2 * math.pi * self.time / 1.1
        x = 1.0 + 0.55 * math.sin(angle)
        y = -0.15 - 0.95 * math.cos(angle)
        body.hands = ((-x, y), (x, y))
        target = self._find_target()
        if target is not None:
            aim = target.position.x / RANGE
            for item in self.world.items:
                ahead = self.world.position.y - item.position.y
                close = abs(item.position.x - self.world.position.x) < 150
                if item.kind in (JELLY, PUFFER) and 0 < ahead < 420 and close:
                    aim = -1.0 if item.position.x > 0 else 1.0
            body.side = min(max(aim, -1.0), 1.0)

    def _find_target(self) -> Optional[Item]:
        ahead = [
            item
            for item in self.world.items
            if item.kind in (BUBBLE, *CARRIERS)
            and item.position.y < self.world.position.y
        ]
        priority = [item for item in ahead if item.kind in CARRIERS] or ahead
        return max(priority, key=lambda item: item.position.y, default=None)

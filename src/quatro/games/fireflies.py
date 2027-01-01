"""The hands of the player bring light in the forest, at night: everybody wakes up."""

import math
import random
from typing import List, Optional, Sequence

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.control.hands_control import (
    REACH_DOWN,
    REACH_UP,
    REACH_X,
    SHOULDERS_Y,
    HandsControl,
)
from quatro.games.fireflies_world import (
    ANIMAL,
    CALLED,
    CAUGHT,
    CELEBRATE,
    EXPLORE,
    FINALE,
    FLOWER,
    FOUND,
    HOP_INTERVAL,
    HOPPED,
    JOURNEY,
    LANTERN,
    LIT_PLACE,
    MUSHROOM,
    REACH,
    TRAVEL,
    TRAVELED,
    VISITOR,
    WOW,
    Event,
    FirefliesWorld,
    Target,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import fireflies_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import (
    FRIEND_COLORS,
    WHITE,
    create_friend,
    finish,
    mix,
)
from quatro.graphics.animation.fireflies_sprites import (
    ASLEEP,
    AWAKE,
    LIGHTS,
    PEEK,
    WAVE,
    WAVE_BACK,
)
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import SHOW_HANDS, TOUCH
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
LIGHT_SIZE = 400  # Diameter of the light of a hand
LIT_DISTANCE = 75.0  # From a friend: the forest is already bright there
DISCOVERY_SIZE, DISCOVERY_STEPS = 440, 16  # Light staying around a friend
PLAYER_LIGHTS = ((255, 206, 90), (110, 220, 255))  # One color for each player
GLOW_LEVELS = 5
TRAIL_DURATION = 0.7
SPARK_DURATION = 0.9  # Flying to the garland
GOLD = ((255, 226, 90), (255, 250, 200), (255, 180, 60))
SCALES = {ANIMAL: 0.84, FLOWER: 0.74, MUSHROOM: 0.86, LANTERN: 0.92}
# All the friends come at the end: name, position, going down
FRIENDS = (
    ("squirrel", 468, 952),
    ("deer", 262, 955),
    ("hedgehog", 85, 1165),
    ("bunny", 222, 1172),
    ("frog", 360, 1160),
    ("fox", 496, 1172),
    ("mouse", 642, 1172),
)
FRIEND_INTERVAL = 0.3  # seconds
NUM_RISING_LANTERNS, NUM_RISING_LIGHTS = 14, 70
BAND = 4  # Height of the lines of the growing light


def smooth_step(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def find_anchor(place: int, y: float) -> float:
    """Height of the branch holding a lantern"""
    return (250, 340, 575 if y > 600 else 290)[place]


def reach_screen(x: float, y: float) -> tuple:
    """Hand of the imaginary player needed to touch a point of the screen"""
    y = y / HEIGHT - SHOULDERS_Y
    room = SHOULDERS_Y / REACH_UP if y < 0 else (1 - SHOULDERS_Y) / REACH_DOWN
    return (x / WIDTH - 0.5) * 2 * REACH_X, y / room


class FirefliesScene(WorldScene):
    MUSIC = "music_fireflies"
    HINT = TOUCH
    LOADING_COLOR = (34, 40, 90)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "bubble",
        "boing",
        "croak",
        "whoosh",
        "pop",
    ) + tuple(f"chime_{index}" for index in range(5))

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.world = FirefliesWorld(self.duration, self.short)
        self.control = HandsControl((WIDTH, HEIGHT), self.body_control)
        self.hands: List[Optional[Vector]] = []
        self.discoveries: List[list] = []  # [x, y, remaining steps]
        self.sparks: List[list] = []  # [x, y, age, index of the bulb]
        self.bulbs = 0
        self.trail: List[list] = []  # [x, y, age, color]
        self.reveal: Optional[float] = None  # Radius of the light filling the screen
        self.pilot = [Vector(160, 1000), Vector(560, 1000)]
        self._load_forests()
        self._load_targets()
        self._load_lights()
        self._load_garland()

    def _load_forests(self) -> None:
        size = self.width, self.height
        self.bright, self.forests = [], []
        for place in range(len(self.world.places)):
            image = sprites.create_forest(place)
            image = pygame.transform.smoothscale(image, size).convert()
            self.bright.append(image)
            self.forests.append(sprites.darken(image).convert())

    def _prepare(self, image: pygame.Surface, kind: str) -> pygame.Surface:
        return finish(image, self.zoom * SCALES[kind])

    def _load_targets(self) -> None:
        names = {
            t.name for place in self.world.places for t in place if t.kind == ANIMAL
        }
        names |= {name for name, *_ in FRIENDS}
        self.images = {}
        for name in sorted(names):
            poses = sprites.create_animal(name)
            self.images[ANIMAL, name] = {
                pose: self._prepare(image, ANIMAL) for pose, image in poses.items()
            }
        awake = {(MUSHROOM, ""): (sprites.create_mushrooms, ())}
        for place in self.world.places:
            for target in place:
                if target.kind == FLOWER:
                    awake[FLOWER, target.name] = sprites.create_plant, (target.name,)
        for index, color in enumerate(LIGHTS):
            awake[LANTERN, str(index)] = sprites.create_lantern, (color,)
        for key, (create, arguments) in awake.items():
            asleep = sprites.darken(create(*arguments, False))
            self.images[key] = {
                ASLEEP: self._prepare(asleep, key[0]),
                AWAKE: self._prepare(create(*arguments, True), key[0]),
            }
        # Transparent ones, for what is not completely awake
        self.soft_images = {}
        for key, poses in self.images.items():
            image = poses[AWAKE].copy()
            image.set_alpha(255, 0)
            self.soft_images[key] = image
        self.small_lanterns = [
            finish(sprites.create_lantern(color, True), 0.46 * self.zoom)
            for color in LIGHTS
        ]
        self.friend_images = {
            name: [
                finish(pygame.transform.smoothscale_by(image, scale))
                for scale in (0.3, 0.6, 0.9, 1.1)
            ]
            for name, *_ in FRIENDS
            for image in (self.images[ANIMAL, name][WAVE],)
        }

    def _load_lights(self) -> None:
        zoom = self.zoom
        self.hand_mask = sprites.create_light_mask(round(LIGHT_SIZE * zoom))
        self.discovery_mask = sprites.create_light_mask(
            round(DISCOVERY_SIZE * zoom), 0.3
        )
        self.patches = {
            mask: pygame.Surface(mask.get_size(), pygame.SRCALPHA)
            for mask in (self.hand_mask, self.discovery_mask)
        }

        def glows(color, size):
            return [
                create_glow(
                    mix((0, 0, 0), color, level / GLOW_LEVELS), round(size * zoom)
                )
                for level in range(1, GLOW_LEVELS + 1)
            ]

        self.firefly_glows = glows((240, 250, 110), 84)
        self.rising_glows = glows((240, 250, 110), 56)
        self.firefly_images = [
            finish(sprites.create_firefly(frame), 0.9 * zoom) for frame in range(2)
        ]
        self.visitor_images = [
            finish(create_friend(FRIEND_COLORS[1], opening), 0.52 * zoom)
            for opening in (1, 0.7, 0.35, 0, 0.35, 0.7)
        ]
        self.trail_glows = [glows(color, 46) for color in PLAYER_LIGHTS]
        self.hand_glows = [
            create_glow(mix((0, 0, 0), color, 0.7), round(250 * zoom))
            for color in PLAYER_LIGHTS
        ]
        self.lantern_glows = [
            create_glow(mix((0, 0, 0), color, 0.55), round(330 * zoom))
            for color in LIGHTS
        ]
        self.orbs = [
            [
                finish(
                    pygame.transform.rotozoom(sprites.create_orb(color), angle, zoom)
                )
                for angle in range(0, 72, 9)
            ]
            for color in PLAYER_LIGHTS
        ]

    def _load_garland(self) -> None:
        """One bulb for each thing to find"""
        zoom = self.zoom
        count = self.world.count
        self.bulb_images = [
            [finish(sprites.create_bulb(color, awake), zoom) for color in LIGHTS]
            for awake in (False, True)
        ]
        self.bulb_glows = [
            create_glow(mix((0, 0, 0), color, 0.7), round(50 * zoom))
            for color in LIGHTS
        ]

        def height(x):
            return 26 + 34 * abs(math.sin(3 * math.pi * x / WIDTH))

        self.wire = [(x * zoom, height(x) * zoom) for x in range(0, WIDTH + 1, 12)]
        places = [(index + 0.5) * WIDTH / count for index in range(count)]
        self.bulb_places = [(x, height(x) + 24) for x in places]

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        mouse = None
        if self.keyboard and pygame.mouse.get_pressed()[0]:
            mouse = Vector(pygame.mouse.get_pos()) / self.zoom
        self.control.update(dt, mouse)
        self.hands = [None] * 5
        for player in self.control.players:
            for side, hand in enumerate(player.hands):
                self.hands[2 * player.index + side] = hand.position
        self.hands[4] = self.control.mouse.position
        if playing and not self.control.hands_visible:
            self.show_hint(SHOW_HANDS, 0.3)
        self.world.update(dt, playing, self.hands)
        for event in self.world.events:
            self._handle(event)
        self._move_sparks(dt)
        self._move_trail(dt)
        for discovery in self.discoveries:
            self._light(
                self.forests[self.world.place], discovery[:2], self.discovery_mask
            )
            discovery[2] -= 1
        self.discoveries = [d for d in self.discoveries if d[2] > 0]
        if self.reveal is not None:
            self.reveal += (250 + 1.6 * self.reveal) * dt
            if self.reveal > 1400:  # Everything is visible
                self.reveal = None
                self.forests[self.world.place] = self.bright[self.world.place]
        if self.world.finished:
            self.win(3)

    def _handle(self, event: Event) -> None:
        zoom, target = self.zoom, event.target
        if event.name == FOUND:
            if target.kind == LANTERN:  # Its light stays in the forest
                glow = self.lantern_glows[target.index % len(LIGHTS)]
                center = target.x * zoom, target.y * zoom
                bright = self.bright[self.world.place]
                rect = glow.get_rect(center=center)
                bright.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
            self.discoveries.append([target.x, target.y, DISCOVERY_STEPS])
            self.sparks.append([target.x, target.y, 0.0, self.world.found - 1])
            position = target.x * zoom, target.y * zoom
            colors = GOLD + LIGHTS[1:3]
            self.particles.burst(position, colors, 26, 420 * zoom, 9 * zoom, 0.9)
            play_sound(f"chime_{(self.world.found - 1) % 5}")
            if target.kind == ANIMAL:
                play_sound("croak" if target.name == "frog" else "pop")
        elif event.name == VISITOR:
            position = event.position * zoom
            self.particles.burst(position, LIGHTS, 40, 520 * zoom, 9 * zoom, 1.0)
            play_sound("sparkle")
        elif event.name == CALLED:
            play_sound("bubble")
            if self.world.lonely > 6:
                self.show_hint()
        elif event.name == CAUGHT:
            play_sound("sparkle")
            position = event.position * zoom
            self.particles.burst(position, GOLD, 6, 180 * zoom, 6 * zoom, 0.4)
        elif event.name == HOPPED:
            play_sound("croak" if target.name == "frog" else "boing")
        elif event.name in (LIT_PLACE, WOW):
            play_sound("magic")
            self.reveal = 1.0
        elif event.name == TRAVELED:
            self.discoveries, self.trail = [], []

    def _move_sparks(self, dt: float) -> None:
        for spark in self.sparks:
            spark[2] += dt
            if spark[2] >= SPARK_DURATION:
                self.bulbs = max(self.bulbs, spark[3] + 1)
                x, y = self.bulb_places[spark[3]]
                position, zoom = (x * self.zoom, y * self.zoom), self.zoom
                self.particles.burst(position, GOLD, 10, 200 * zoom, 6 * zoom, 0.5)
        self.sparks = [spark for spark in self.sparks if spark[2] < SPARK_DURATION]

    def _move_trail(self, dt: float) -> None:
        for dot in self.trail:
            dot[1] += 40 * dt
            dot[2] += dt
        self.trail = [dot for dot in self.trail if dot[2] < TRAIL_DURATION]
        for index, hand in enumerate(self.hands):
            if hand is not None and random.random() < 30 * dt:
                x, y = hand.x + random.gauss(0, 18), hand.y + random.gauss(0, 18)
                self.trail.append([x, y, random.uniform(0, 0.2), self._color(index)])

    @staticmethod
    def _color(hand: int) -> int:
        """Index of the player. The mouse belongs to the first one"""
        return 1 if hand in (2, 3) else 0

    # --------------------------------------------------------------- drawing

    def _light(self, surface: pygame.Surface, center, mask: pygame.Surface) -> None:
        """Copy the bright forest to the surface, around the center"""
        bright = self.bright[self.world.place]
        patch = self.patches[mask]
        rect = mask.get_rect(center=(center[0] * self.zoom, center[1] * self.zoom))
        visible = rect.clip(surface.get_rect())
        if visible.width <= 0 or visible.height <= 0:
            return
        area = visible.move(-rect.x, -rect.y)
        patch.blit(bright, area, visible)
        patch.blit(mask, area, area, special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(patch, visible, area)

    def draw_world(self) -> None:
        world = self.world
        shift = 0
        if world.state == TRAVEL:
            shift = round(self.width * smooth_step(world.state_time / JOURNEY))
        self.screen.blit(self.forests[world.place], (-shift, 0))
        if shift:
            self.screen.blit(self.forests[world.place + 1], (self.width - shift, 0))
        if self.reveal is not None:
            self._draw_reveal()
        visible_hands = [hand for hand in self.hands if hand is not None]
        if world.state == EXPLORE and not self.over:
            for hand in visible_hands:
                if not self._is_bright(hand):
                    self._light(self.screen, hand, self.hand_mask)
        self._draw_targets(world.place, -shift)
        if shift:
            self._draw_targets(world.place + 1, self.width - shift)
        if world.state == FINALE:
            self._draw_finale()
        self._draw_fireflies()
        self._draw_hands()

    def _is_bright(self, hand: Vector) -> bool:
        return any(
            target.awake
            and target.age > 0.5
            and target.position.distance_to(hand) < LIT_DISTANCE
            for target in self.world.targets
        )

    def _draw_reveal(self) -> None:
        """Light growing from the center of the forest"""
        bright = self.bright[self.world.place]
        x, y = self.width / 2, 0.55 * self.height
        radius = self.reveal * self.zoom
        blits = []
        for top in range(0, self.height, BAND):
            square = radius**2 - (top + BAND / 2 - y) ** 2
            if square > 0:
                half = math.sqrt(square)
                left, right = max(0, int(x - half)), min(self.width, int(x + half))
                blits.append((bright, (left, top), (left, top, right - left, BAND)))
        self.screen.blits(blits, False)
        for grow, width, color in ((0, 16, (255, 236, 150)), (10, 6, WHITE)):
            size = max(2, round(width * self.zoom))
            pygame.draw.circle(
                self.screen, color, (x, y), radius + grow * self.zoom, size
            )

    def _blit_center(self, image, x: float, y: float, shift: float = 0) -> None:
        center = round(x * self.zoom + shift), round(y * self.zoom)
        self.screen.blit(image, image.get_rect(center=center))

    def _blit_glow(self, glow, x: float, y: float, shift: float = 0) -> None:
        rect = glow.get_rect(
            center=(round(x * self.zoom + shift), round(y * self.zoom))
        )
        self.screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_targets(self, place: int, shift: float) -> None:
        for target in sorted(self.world.places[place], key=lambda t: t.y):
            self._draw_target(target, place, shift)

    def _draw_target(self, target: Target, place: int, shift: float) -> None:
        key = target.kind, target.name
        x, y = target.x, target.y
        if target.kind == LANTERN:
            key = LANTERN, str(target.index % len(LIGHTS))
            x += 7 * math.sin(1.3 * self.time + target.index)
            top = (target.x * self.zoom + shift, find_anchor(place, y) * self.zoom)
            bottom = x * self.zoom + shift, (y - 90) * self.zoom
            size = max(1, round(5 * self.zoom))
            pygame.draw.line(self.screen, (64, 40, 76), top, bottom, size)
        images = self.images[key]
        if target.awake:
            pose = AWAKE
            if target.kind == ANIMAL:
                pose = self._find_pose(target.age, target.hop, target.index)
            self._blit_center(images[pose], x, y - self._find_jump(target), shift)
            return
        if target.call > 0:  # Giggles
            x += 5 * math.sin(38 * self.time)
            self._draw_call(target)
        called = target.call > 0 or target.exposure > 0.1
        image = images[PEEK if called and PEEK in images else ASLEEP]
        self._blit_center(image, x, y, shift)
        light = max(0.9 * target.exposure, self._find_light(target))
        if light > 0.03 and not shift:
            image = self.soft_images[key]
            image.set_alpha(int(255 * light))
            self._blit_center(image, x, y)

    def _find_light(self, target: Target) -> float:
        """What is close to a hand is immediately visible"""
        if target.kind != LANTERN and self.world.state != EXPLORE:
            return 0.0
        distances = [hand.distance_to(target.position) for hand in self.hands if hand]
        return 0.5 * max(0.0, 1.4 - min(distances, default=999) / REACH)

    def _find_pose(self, age: float, hop: float, index: int) -> str:
        happy = self.over or self.world.state in (FINALE, CELEBRATE)
        if happy or age < 2.6 or hop > 0.3:
            return WAVE if (self.time * 3.2 + 0.37 * index) % 1 < 0.5 else WAVE_BACK
        return AWAKE

    def _find_jump(self, target: Target) -> float:
        if target.age < 0.7:
            return 46 * math.sin(math.pi * target.age / 0.7)
        since = HOP_INTERVAL - target.hop
        if target.hop > 0 and since < 0.5:
            return 40 * math.sin(math.pi * since / 0.5)
        if target.kind != LANTERN and self.world.state in (FINALE, CELEBRATE):
            return 16 * abs(math.sin(5 * self.time + target.index))
        return 0.0

    def _draw_call(self, target: Target) -> None:
        """Stars twinkling around what wants to be found"""
        for index in range(5):
            angle = index * 1.256 + 1.5 * self.time
            x = target.x + 104 * math.cos(angle)
            y = target.y + 104 * math.sin(angle)
            size = (9 + 7 * math.sin(9 * self.time + 2 * index)) * self.zoom
            if size > 1:
                center = Vector(x, y) * self.zoom
                for direction in (Vector(size * 1.5, 0), Vector(0, size * 1.5)):
                    side = direction.rotate(90) * 0.28
                    points = [center - direction, center + side]
                    points += [center + direction, center - side]
                    pygame.draw.polygon(self.screen, (255, 240, 160), points)

    def _draw_finale(self) -> None:
        time = self.world.state_time
        if self.over:
            time += self.end_time
        for index in range(NUM_RISING_LANTERNS):
            speed = 95 + 13 * (index * 7 % 5)
            travel = speed * (time - 1.2) - index * 97 % 620
            if travel > 0:
                y = HEIGHT + 60 - travel % (HEIGHT + 200)
                x = 40 + index * 263 % 640 + 22 * math.sin(time + index)
                self._blit_center(self.small_lanterns[index % len(LIGHTS)], x, y)
        for index, (name, x, y) in enumerate(FRIENDS):
            age = time - 1.0 - FRIEND_INTERVAL * index
            if age < 0:
                continue
            images = self.friend_images[name]
            if age < 0.28:
                image = images[int(age / 0.07)]
                y += 60 * (1 - age / 0.28)
            else:
                image = self.images[ANIMAL, name][self._find_pose(age, 0, 3 * index)]
                y -= 22 * abs(math.sin(4.5 * self.time + index))
            self._blit_center(image, x, y)
        blits = []
        for index in range(NUM_RISING_LIGHTS):
            travel = (60 + index * 37 % 70) * time - index * 11 % 300
            if travel > 0:
                y = HEIGHT - (travel + index * 173) % HEIGHT
                x = index * 131 % WIDTH + 30 * math.sin(0.8 * time + index)
                level = int(2.5 + 2.4 * math.sin(3 * time + index))
                blits.append(self._place_glow(self.rising_glows[level], x, y))
        self.screen.fblits(blits, pygame.BLEND_RGB_ADD)

    def _place_glow(self, glow: pygame.Surface, x: float, y: float) -> tuple:
        half = glow.get_width() / 2
        return glow, (x * self.zoom - half, y * self.zoom - half)

    def _draw_fireflies(self) -> None:
        if self.world.state == TRAVEL:
            return
        blits = []
        fireflies = self.world.fireflies
        for firefly in fireflies:
            level = int(3.3 + 1.6 * math.sin(4 * self.time + 3 * firefly.phase))
            glow = self.firefly_glows[min(level, GLOW_LEVELS - 1)]
            blits.append(self._place_glow(glow, *firefly.position))
        self.screen.fblits(blits, pygame.BLEND_RGB_ADD)
        for firefly in fireflies:
            frame = int(16 * self.time + firefly.phase) % 2
            self._blit_center(self.firefly_images[frame], *firefly.position)
        if self.world.visitor is not None:
            x, y = self.world.visitor + Vector(0, 14 * math.sin(3 * self.time))
            self._blit_glow(self.hand_glows[1], x, y)
            frame = int(13 * self.time) % len(self.visitor_images)
            self._blit_center(self.visitor_images[frame], x, y)

    def _draw_hands(self) -> None:
        blits = []
        for x, y, age, color in self.trail:
            level = int(GLOW_LEVELS * (1 - age / TRAIL_DURATION))
            glow = self.trail_glows[color][min(max(level, 0), GLOW_LEVELS - 1)]
            blits.append(self._place_glow(glow, x, y))
        self.screen.fblits(blits, pygame.BLEND_RGB_ADD)
        if self.over:
            return
        for index, hand in enumerate(self.hands):
            if hand is not None:
                color = self._color(index)
                self._blit_glow(self.hand_glows[color], *hand)
                images = self.orbs[color]
                step = int(9 * self.time + 3 * index) % len(images)
                self._blit_center(images[step], *hand)

    def draw_hud(self) -> None:
        size = max(2, round(5 * self.zoom))
        pygame.draw.lines(self.screen, (44, 30, 66), False, self.wire, size)
        for index, (x, y) in enumerate(self.bulb_places):
            awake = index < self.bulbs
            color = index % len(LIGHTS)
            if awake:
                self._blit_glow(self.bulb_glows[color], x, y + 6)
            self._blit_center(self.bulb_images[awake][color], x, y)
        for x, y, age, index in self.sparks:
            ratio = smooth_step(age / SPARK_DURATION)
            goal = Vector(self.bulb_places[index])
            point = Vector(x, y) + (goal - Vector(x, y)) * ratio
            point.x += 90 * math.sin(math.pi * ratio)
            self._blit_glow(self.hand_glows[0], *point)
            pygame.draw.circle(self.screen, WHITE, point * self.zoom, 9 * self.zoom)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        goals = self._find_goals()
        for side in (0, 1):
            move = goals[side] - self.pilot[side]
            if move.length() > 14:
                move.scale_to_length(14)
            self.pilot[side] = self.pilot[side] + move
        body.hands = tuple(reach_screen(*hand) for hand in self.pilot)

    def _find_goals(self) -> Sequence[Vector]:
        """Each hand looks for something on its side"""
        world, goals = self.world, []
        for side in (0, 1):
            angle = 1.3 * self.time + 3 * side
            goal = Vector(180 + 360 * side, 700)
            goal += Vector(90 * math.cos(angle), 260 * math.sin(angle))
            things = [
                target
                for target in world.sleeping
                if (target.x > WIDTH / 2) == bool(side) and not target.booked
            ]
            if things and world.state == EXPLORE and world.state_time > 1:
                thing = min(
                    things, key=lambda t: t.position.distance_to(self.pilot[side])
                )
                goal = thing.position
                carried = [f for f in world.fireflies if f.hand == side]
                if thing.kind == LANTERN and not carried:
                    free = [f for f in world.fireflies if f.hand is None]
                    free = free or world.fireflies
                    pilot = self.pilot[side]
                    nearest = min(free, key=lambda f: f.position.distance_to(pilot))
                    goal = nearest.position
            visitor = world.visitor
            if visitor is not None and (visitor.x > WIDTH / 2) == bool(side):
                goal = visitor
            goals.append(goal)
        return goals

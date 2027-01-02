"""A young royal tiger walks through a palace of Bengal, and its roar lights the lamps"""

import math
import random
from typing import Dict, List

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import tiger_world as world
from quatro.games.tiger_world import CURTAIN, CUSHIONS, MAX_X, ROOM, SPEED, Journey
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import tiger_sprites as sprites
from quatro.graphics.animation.tiger_sprites import HAZES, PHASES, TINTS
from quatro.graphics.flight_view import Billboard, FlightView
from quatro.graphics.pictograms import ARMS_UP, CROUCH, CROUCH_JUMP
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached

CAMERA_BACK, CAMERA_UP, HORIZON = 92.0, 62.0, 0.42
TIGER_WIDTH = 46.0  # Units, of the whole picture
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = ((255, 214, 90), (255, 160, 40), (255, 246, 200))
WATER = ((196, 240, 255), (255, 255, 255))
PEACOCK_STEPS = 6
# Name: width in units, closest and furthest distances prepared
SIZES = {
    "arch": (200, 104, 740),
    "pavilion": (150, 190, 540),
    "tree": (100, 130, 540),
    "column": (20, 108, 740),
    "peacock": (62, 100, 500),
    "swag": (116, 104, 540),
    "lotus": (22, 130, 400),
}


class TigerScene(WorldScene):
    MUSIC = "music_camel"
    HINT = ARMS_UP
    SOUNDS = ("lion_growl", "magic", "boing", "land", "whoosh", "pop", "splash")
    SOUNDS += ("sparkle", "combo", "shimmer_win", *CHIMES)
    LOADING_COLOR = (255, 178, 96)

    def load(self) -> None:
        self.journey = Journey(self.duration)
        length = self.journey.length
        ground = cached(
            f"TigerLand-{length:.0f}", lambda: sprites.create_ground(length)
        )
        self.view = FlightView(
            self.screen, ground, cached("TigerSky", sprites.create_sky)
        )
        self.view.horizon = HORIZON * self.height
        self.sparkles = Sparkles(self.zoom)
        self.phase = 0.0
        self.notes = 0
        self._load_tiger()
        self._load_boards()
        self._place_scenery()
        self._move_camera()

    def _load_tiger(self) -> None:
        size = TIGER_WIDTH / sprites.TIGER_SIZE[0] * self.view.focal / CAMERA_BACK

        def create(pose: str, count: int) -> List[pygame.Surface]:
            images = [
                scaled(sprites.create_tiger(index / count, pose), size)
                for index in range(count)
            ]
            for image in images:
                image.set_alpha(255, pygame.RLEACCEL)
            return images

        self.tigers = {
            "run": create("run", PHASES),
            "sneak": create("sneak", 4),
            "jump": create("jump", 1),
            "roar": create("roar", 2),
        }
        self.resting = [
            scaled(sprites.create_resting(h), 0.88 * size) for h in (False, True)
        ]
        self.monkeys = [
            scaled(sprites.create_monkey(up), 0.85 * size) for up in (False, True)
        ]
        self.shadow = pygame.Surface(
            (round(210 * size), round(46 * size)), pygame.SRCALPHA
        )
        pygame.draw.ellipse(self.shadow, (60, 24, 50, 80), self.shadow.get_rect())

    def _load_boards(self) -> None:
        self.boards: Dict[tuple, Billboard] = {}
        focal, multiply = self.view.focal, pygame.BLEND_RGBA_MULT
        pictures = {("column", 0): sprites.create_column()}
        pictures["swag", 0] = sprites.create_swag()
        pictures["lotus", 0] = sprites.create_lotus()
        for kind in range(2):
            pictures["arch", kind] = sprites.create_arch(kind)
            pictures["pavilion", kind] = sprites.create_pavilion(kind)
            pictures["tree", kind] = sprites.create_tree(kind)
        for step in range(PEACOCK_STEPS):
            opening = step / (PEACOCK_STEPS - 1)
            pictures["peacock", step] = sprites.create_peacock(opening)
        for (name, kind), picture in pictures.items():
            width, nearest, furthest = SIZES[name]
            for region in range(3):
                if name == "arch" and kind != region % 2:
                    continue
                image = picture.copy()
                image.fill((*TINTS[region], 255), special_flags=multiply)
                board = Billboard(image, width, HAZES[region])
                board.preload(focal, nearest, furthest)
                self.boards[name, kind, region] = board

        def add(image, width, anchor=(0.5, 1.0), soft=False, nearest=62):
            board = Billboard(image, width, HAZES[1], anchor, soft)
            board.preload(focal, nearest, 500)
            return board

        self.lamps = [add(sprites.create_lamp(lit), 9) for lit in (False, True)]
        self.glow = add(sprites.create_glow(), 38, (0.5, 0.5), True, 105)
        self.bell = add(sprites.create_bell(), 15)
        self.cushions = add(sprites.create_cushions(), 62)
        self.fountain = add(sprites.create_fountain(), 66)
        self.curtains = [
            add(sprites.create_curtain(side), 60, nearest=88) for side in (-1, 1)
        ]

    def _region(self, z: float) -> int:
        return int(sprites.get_mood(z / self.journey.length) + 0.5)

    def _place_scenery(self) -> None:
        rng = random.Random(6)
        # z, x, y, name, kind. Sorted
        self.items: List[tuple] = []
        self.lights: List[tuple] = []  # z, x
        length = self.journey.length
        for room in range(int((length + 900) / ROOM) + 1):
            z = room * ROOM
            last = z > length - 60  # Open terrace
            if room and not last:
                region = self._region(z)
                self.items.append((z, 0, 0, "arch", region % 2))
            if not last:
                self.items.append((z + 62, 0, 104, "swag", 0))
                self.items.append((z + 178, 0, 104, "swag", 0))
            for side in (-1, 1):
                kind = (room + (side > 0)) % 2
                self.items.append((z + 120, side * 212, 0, "pavilion", kind))
                self.items.append((z + 18, side * 128, 0, "tree", kind))
                self.items.append((z + 222, side * 150, 0, "tree", 1 - kind))
                for place in (62, 178):
                    self.items.append((z + place, side * 62, 0, "column", 0))
                if kind or last:
                    self.items.append((z + 150, side * 76, 0, "peacock", 0))
                for index in range(3):
                    place = z + 60 + 50 * index, side * rng.uniform(98, 150)
                    self.items.append((*place, 0, "lotus", 0))
                for index in range(6):
                    self.lights.append((z + 20 + 40 * index, side * 53))
                for index in range(
                    18 if last else 7 if room > 3 else 3
                ):  # On the water
                    place = z + rng.uniform(52, 190), side * rng.uniform(92, 156)
                    self.lights.append(place)
        self.items.sort()
        self.lights.sort()

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, journey = self.motion, self.journey
        before = journey.position
        roar = motion.is_raised(0) and motion.is_raised(1)
        steering = 0.9 * motion.side + 0.3 * motion.lean
        events = journey.update(
            dt, steering, roar, motion.jumped, motion.crouch, playing
        )
        for event, detail in events:
            self._react(event, detail)
        self.phase = (self.phase + (journey.position - before) / 44) % 1
        self._move_camera()
        self.sparkles.update(dt)
        if journey.party is not None and random.random() < 6 * dt:
            x = random.uniform(0.1, 0.9) * self.width
            self.sparkles.add(
                x, random.uniform(0.1, 0.6) * self.height, 120 * self.zoom
            )
        self.score = journey.bells_taken + journey.cleared
        if playing:
            self._help()
            if journey.finished:
                good = journey.bells_taken >= 0.4 * len(journey.bells)
                self.win(3 if good or journey.roars > 2 else 2)

    def _help(self) -> None:
        journey = self.journey
        obstacle = journey.next_obstacle(2.0 * SPEED)
        if journey.party is not None:
            return
        if obstacle is not None and journey.cleared < 4:
            self.show_hint(CROUCH if obstacle.kind == CURTAIN else CROUCH_JUMP, 0.3)
        elif journey.position > journey.target and journey.time > 3:
            self.show_hint(ARMS_UP, 0.3)

    def _react(self, event: str, detail) -> None:
        zoom = self.zoom
        x, y = self._tiger_place()
        burst = self.particles.burst
        if event == world.BELL:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
            burst((x, y - 130 * zoom), GOLD, 14, 380 * zoom, 9 * zoom, 0.7)
        elif event == world.ROARED:
            play_sound("lion_growl")
            play_sound("magic")
            for _ in range(18):
                self.sparkles.add(x, y - 200 * zoom, 420 * zoom)
        elif event in (world.JUMPED, world.BOUNCED):
            play_sound("boing")
        elif event == world.LANDED:
            play_sound("land")
        elif event in (world.CLEARED, world.SNEAKED):
            play_sound("combo")
            burst((x, y - 60 * zoom), GOLD, 22, 460 * zoom, 9 * zoom, 0.8)
        elif event == world.TANGLED:
            play_sound("pop")
        elif event == world.ARRIVED:
            play_sound("combo")
            burst((x, y - 200 * zoom), GOLD, 60, 700 * zoom, 12 * zoom, 1.4)
        if event in (world.CLEARED, world.BOUNCED) and detail.kind == world.FOUNTAIN:
            play_sound("splash")
            burst((x, y), WATER, 26, 460 * zoom, 9 * zoom, 0.8)
        elif event == world.SNEAKED:
            play_sound("whoosh")

    def _move_camera(self) -> None:
        journey, view = self.journey, self.view
        rise = 0.0 if journey.party is None else 16 * min(journey.party / 3, 1)
        roll = -0.0009 * journey.x
        height = CAMERA_UP + rise + 0.18 * journey.height
        view.look(0.55 * journey.x, height, journey.position - CAMERA_BACK, 0, roll)
        view.sky.set_mood(float(sprites.get_mood(journey.progress)))

    def _tiger_place(self, height: float = 0.0):
        journey = self.journey
        place = self.view.project(journey.x, height, journey.position)
        return place[0], place[1]

    # Drawing

    def draw_world(self) -> None:
        view, journey = self.view, self.journey
        view.draw_background()
        self._draw_wave()
        for z, x, y, name, kind in self.items:
            ahead = z - view.z
            if 60 < ahead < SIZES[name][2]:
                if name == "peacock":
                    opening = min(max((journey.front - z) / 110, 0.0), 1.0)
                    kind = round(opening * (PEACOCK_STEPS - 1))
                board = self.boards[name, kind, self._region(z)]
                view.add_sprite(board, x, y, z, SIZES[name][1])
        for index, (z, x) in enumerate(self.lights):
            ahead = z - view.z
            if 62 < ahead < 560:
                lit = z < journey.front
                view.add_sprite(self.lamps[lit], x, 0, z, 62)
                if lit:
                    size = 1.0 + 0.07 * math.sin(9 * self.time + 2 * index)
                    fresh = max(0.0, 1 - (journey.front - z) / 160)
                    if ahead < 300 or index % 2:
                        size *= 1 + 0.5 * fresh * (journey.front < journey.target)
                        view.add_sprite(self.glow, x, 4, z, 110, size)
        self._add_game()
        view.add(CAMERA_BACK, self._draw_tiger)
        view.draw_items()
        self.sparkles.draw(self.screen)

    def _add_game(self) -> None:
        view, journey = self.view, self.journey
        for bell in journey.bells:
            if not bell.taken and 62 < bell.position - view.z < 700:
                height = 12 + 3 * math.sin(4 * self.time + bell.position)
                view.add_sprite(self.bell, bell.x, height, bell.position, 62)
        for obstacle in journey.obstacles:
            z = obstacle.position
            if not 62 < z - view.z < 900:
                continue
            if obstacle.kind == CURTAIN:
                opening = min(max((journey.position - z + 14) / 14, 0.0), 1.0)
                for side, board in zip((-1, 1), self.curtains):
                    sway = 1.5 * math.sin(2 * self.time + side)
                    x = side * (29 + 62 * opening) + sway
                    view.add_sprite(board, x, 30, z - 1, 88)
            else:
                board = self.cushions if obstacle.kind == CUSHIONS else self.fountain
                view.add_sprite(board, 0, 0, z, 62)

    def _draw_wave(self) -> None:
        """Ring of light on the floor"""
        journey = self.journey
        if journey.front >= journey.target or journey.roar_time > 2:
            return
        place = self.view.project(0, 0, journey.front)
        if place is not None:
            x, y, scale = place
            for width, color in ((190, (255, 190, 90)), (170, (255, 240, 180))):
                rect = pygame.Rect(0, 0, width * scale, 0.22 * width * scale)
                rect.center = x, y
                pygame.draw.ellipse(self.screen, color, rect, max(2, int(3 * scale)))

    def _draw_tiger(self) -> None:
        journey = self.journey
        x, y = self._tiger_place()
        center = x - self.shadow.get_width() / 2
        self.screen.blit(self.shadow, (center, y - self.shadow.get_height() / 2))
        if journey.party is not None and journey.party > 1.0:
            happy = math.sin(1.7 * journey.party) > -0.2
            image = self.resting[happy]
            bottom = y + 8 * self.zoom
            corner = x - image.get_width() / 2, bottom - image.get_height()
            self.screen.blit(image, corner)
            monkey = self.monkeys[int(3 * journey.party) % 2]
            hop = 16 * self.zoom * abs(math.sin(4.7 * journey.party))
            place = x + 255 * self.zoom - 0.5 * monkey.get_width()
            self.screen.blit(monkey, (place, bottom - monkey.get_height() - hop))
            return
        if journey.jump is not None:
            image = self.tigers["jump"][0]
        elif journey.roar_time < 0.9:
            image = self.tigers["roar"][int(journey.roar_time * 14) % 2]
        else:
            name = "sneak" if journey.crouch > 0.35 or journey.tangled else "run"
            frames = self.tigers[name]
            image = frames[int(self.phase * len(frames)) % len(frames)]
        y = self._tiger_place(journey.height)[1]
        feet = (0.5 + sprites.TIGER_FEET / sprites.TIGER_SIZE[1]) * image.get_height()
        self.screen.blit(image, (x - image.get_width() / 2, y - feet))

    def autopilot(self, body: FakeBody) -> None:
        journey = self.journey
        bells = [b for b in journey.bells if b.position > journey.position - 4]
        body.side = bells[0].x / MAX_X / 0.9 if bells else 0.0
        obstacle = journey.next_obstacle(26)
        sneaking = obstacle is not None and obstacle.kind == CURTAIN
        body.crouch = float(sneaking)
        if obstacle is not None and not sneaking and journey.jump is None:
            body.jump = 0.6
        else:
            body.jump = 0.0
        roar = journey.position + 200 > journey.target and journey.time > 2
        body.hands = UP if roar else DOWN

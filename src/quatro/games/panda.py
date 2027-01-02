"""A panda walks from the bamboo forest to the lanterns of a Japanese town, in the evening."""

import math
import random
from bisect import bisect_left
from functools import lru_cache
from typing import Dict, List, Optional

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import panda_world as world
from quatro.games.panda_world import (
    BRIDGE,
    GATES,
    LANTERN,
    MAX_X,
    SHOOT,
    TOWN,
    Hanging,
    Walk,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import panda_sprites as sprites
from quatro.graphics.animation.panda_sprites import (
    FOREST,
    HAZES,
    NIGHT,
    POND,
    SHRINE,
    STREET,
    TINTS,
    VERMILION,
)
from quatro.graphics.animation.unicorn_sprites import mix
from quatro.graphics.flight_view import (
    FOG_END,
    FOG_MAX,
    FOG_START,
    Billboard,
    FlightView,
)
from quatro.graphics.pictograms import ARMS_UP, CROUCH
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached, remember

CAMERA_BACK, CAMERA_UP = 90.0, 60.0  # From the camera to the panda
HORIZON = 0.42  # Relative to the height of the screen
PANDA_SCALE = 30.0 / sprites.PANDA_WIDTH  # Units per pixel of the picture
HANG_HEIGHT = 62.0  # Of the things to reach
CULM_HEIGHT = 420.0
NODE = 27.0  # Between two joints of a bamboo
GREENS = (  # Shade, color, light
    ((56, 108, 62), (98, 158, 78), (168, 208, 116)),
    ((72, 116, 58), (126, 168, 74), (194, 218, 120)),
    ((44, 96, 70), (80, 144, 86), (146, 196, 122)),
)
GATE_STEP = 52.0
GATE_WIDTH, GATE_HEIGHT = 54.0, 104.0
LAMP_COLORS = ((244, 82, 62), (255, 170, 70), (236, 104, 150), (120, 180, 110))
SPREAD = 340.0  # Units per second: the light goes from house to house
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = ((255, 232, 150), (255, 190, 90), (255, 252, 226))
GREEN_BITS = ((176, 214, 110), (214, 186, 110), (246, 240, 190))
MAX_SKY_LANTERNS = 230
EDGE_PART, EDGE_CLOSE = 0.36, 112  # Of a house, see _load_sprites
# Name: width in units, closest distance
SIZES = {
    "leaves": (92, 92),
    "fern": (44, 62),
    "rays": (150, 270),
    "stone": (24, 66),
    "fox": (30, 66),
    "cherry": (120, 105),
    "lotus": (30, 66),
    "house": (176, 215),
    "villager": (25, 62),
}


def fog_amount(depth: float) -> float:
    """Same as in the view, much faster for a single number"""
    if depth <= FOG_START:
        return 0.0
    return FOG_MAX * min((depth - FOG_START) / (FOG_END - FOG_START), 1.0) ** 0.9


@lru_cache(maxsize=4096)
def _fade(colors: tuple, haze: tuple, step: int) -> tuple:
    return tuple(mix(color, haze, step / 32) for color in colors)


class PandaScene(WorldScene):
    MUSIC = "music_panda"
    HINT = ARMS_UP
    SOUNDS = ("boing", "land", "magic", "pop", "sparkle", "splash", "whoosh", "combo")
    SOUNDS += ("shimmer_win", *CHIMES)
    LOADING_COLOR = (132, 186, 104)

    def load(self) -> None:
        self.walk = Walk(self.duration)
        zoom = self.zoom
        name = f"PandaLand-{self.walk.length:.0f}"
        ground = cached(name, lambda: sprites.create_ground(self.walk))
        sky = cached(f"PandaSky-{zoom}", lambda: sprites.create_sky(zoom))
        self.view = FlightView(self.screen, ground, sky)
        self.sparkles = Sparkles(zoom)
        self.random = random.Random(7)
        self.phase = self.spin = 0.0  # Of the steps, of the ball
        self.munch: Optional[float] = None  # seconds
        self.munch_side = 1
        self.raised = [0.0, 0.0]  # Time left with this arm in the air
        self.notes = 0
        self.lanterns: List[list] = []  # Of the sky: x, y, z, speed, phase
        self.petals = [self._create_petal(True) for _ in range(34)]
        self.koi_jump = 9.0
        self.cheer = 9.0
        remember(self, self._load_panda, zoom)
        self._load_sprites()
        self._place_scenery()
        self._move_camera()

    def _load_panda(self) -> None:
        size = PANDA_SCALE * self.view.focal / CAMERA_BACK
        pandas = sprites.create_pandas()

        def resize(images, ratio=1.0) -> List[pygame.Surface]:
            images = [scaled(image, ratio * size) for image in images]
            for image in images:
                image.set_alpha(255, pygame.RLEACCEL)
            return images

        self.pandas = {
            kind: (
                {key: resize(images) for key, images in frames.items()}
                if isinstance(frames, dict)
                else resize(frames, 0.66 if kind == "cub" else 1.0)
            )
            for kind, frames in pandas.items()
        }
        self.feet = 0.5 + sprites.PANDA_FEET / sprites.PANDA_SIZE[1]

    def _load_sprites(self) -> None:
        focal = self.view.focal
        self.boards: Dict[tuple, Billboard] = {}
        self.edges: Dict[tuple, Billboard] = {}

        def add(key: tuple, image, anchor=(0.5, 1.0), soft=False, furthest=900.0):
            name, region = key[0], key[-1]
            width, nearest = SIZES[name]
            tinted = image
            if name not in ("rays",):
                tinted = image.copy()
                tint = (*TINTS[region], 255)
                tinted.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
            board = Billboard(tinted, width, HAZES[region], anchor, soft)
            board.preload(focal, nearest, furthest)
            self.boards[key] = board

        for index in range(3):
            leaves = sprites.create_leaves(index)
            add(("leaves", index, FOREST), leaves, (0.5, 0.5))
            add(("fern", index, FOREST), sprites.create_fern(index))
        gold = ((110, 116, 52), (152, 148, 62), (196, 184, 84), (230, 214, 120))
        add(("leaves", 0, SHRINE), sprites.create_leaves(5, gold), (0.5, 0.5))
        add(("rays", FOREST), sprites.create_rays(), (0.5, 1.0), True, 500)
        stone = sprites.create_stone_lantern()
        add(("stone", SHRINE), stone)
        add(("stone", POND), stone)
        for side in (-1, 1):
            add(("fox", side, SHRINE), sprites.create_fox(side > 0))
        for index in range(2):
            cherry = sprites.create_cherry(index)
            add(("cherry", index, POND), cherry)
            add(("cherry", index, STREET), cherry)
        add(("lotus", POND), sprites.create_lotus())
        for design in range(3):
            for lit in (False, True):
                house = sprites.create_house(design, lit)
                for side in (-1, 1):
                    image = house
                    if side > 0:
                        image = pygame.transform.flip(house, True, False)
                    key = ("house", design, side, lit, STREET)
                    # The largest ones appear slowly: prepared little by little
                    add(key, image, furthest=700)
                    # When it is close, only the part along the street is visible
                    width, height = image.get_size()
                    part = round(EDGE_PART * width)
                    left = width - part if side < 0 else 0
                    board = Billboard(
                        self.boards[key].image.subsurface((left, 0, part, height)),
                        EDGE_PART * SIZES["house"][0],
                        HAZES[STREET],
                    )
                    board.preload(focal, EDGE_CLOSE, SIZES["house"][1])
                    self.edges[key] = board
        for kind in range(4):
            for up in (False, True):
                add(("villager", kind, up, STREET), sprites.create_villager(kind, up))
        middle = (0.5, 0.5)
        self.shoot = Billboard(sprites.create_shoot(), 21, HAZES[FOREST], middle)
        self.lamps = {
            lit: Billboard(sprites.create_lantern(lit), 27, HAZES[STREET], middle)
            for lit in (False, True)
        }
        for board in (self.shoot, *self.lamps.values()):
            board.preload(focal, 62)
        glow = sprites.create_glow((255, 190, 100))
        self.glow = Billboard(glow, 100, HAZES[STREET], middle, True)
        self.glow.preload(focal, 75)
        self.moon = sprites.create_moon(38 * self.zoom)
        pagoda = sprites.create_pagoda()
        self.pagoda = Billboard(pagoda, 190, HAZES[STREET])
        self.sky_lantern = Billboard(
            sprites.create_sky_lantern(), 17, HAZES[NIGHT], middle, True
        )
        self.sky_lantern.preload(focal, 70)
        self.petal_images = [
            [sprites.create_petal(size, 30 * turn, color) for turn in range(12)]
            for size, color in (
                (max(2, round(9 * self.zoom)), (255, 214, 228)),
                (max(2, round(13 * self.zoom)), (250, 182, 206)),
            )
        ]

    def _place_scenery(self) -> None:
        """Lists sorted along the way"""
        rng, length = self.random, self.walk.length
        self.items: List[tuple] = []  # z, x, y, key
        self.culms: List[tuple] = []  # z, x, width, colors
        end = (GATES[1] + 0.012) * length
        z = -60.0
        while z < end:
            forest = z < GATES[0] * length
            for side in (-1, 1):
                for far in range(3 if forest else 2):
                    first = 62 if forest else 78
                    x = side * (first + 56 * far + rng.uniform(0, 50))
                    place = z + rng.uniform(0, 50)
                    if place < end and (far < 2 or rng.random() < 0.7):
                        size = rng.uniform(5.0, 7.6)
                        self.culms.append((place, x, size, rng.choice(GREENS)))
            z += 52
        for z in range(0, int(end), 66):
            forest = z < GATES[0] * length
            side = rng.choice((-1, 1))
            region = FOREST if forest else SHRINE
            x = side * rng.uniform(66, 150)
            kind = rng.randrange(3) if forest else 0
            self.items.append((z, x, rng.uniform(112, 190), ("leaves", kind, region)))
            if z % 3 and forest:
                place = rng.uniform(-60, 60), rng.uniform(165, 210)
                self.items.append((z + 20, *place, ("leaves", kind, region)))
            if forest:
                for side in (-1, 1):
                    x = side * rng.uniform(64, 120)
                    self.items.append((z + 9, x, 0, ("fern", rng.randrange(3), FOREST)))
            if z % 5 == 0 and forest:
                self.items.append((z + 30, rng.choice((-70, 60)), 0, ("rays", FOREST)))
        start = GATES[0] * length
        for side in (-1, 1):
            self.items.append((start - 24, 66 * side, 0, ("fox", side, SHRINE)))
            for z in range(int(start) + 40, int(end), 104):
                self.items.append((z, 72 * side, 0, ("stone", SHRINE)))
        self._place_garden(rng, length)
        self._place_town(rng, length)
        self.items.sort(key=lambda item: item[0])
        self.culms.sort(key=lambda culm: culm[0])
        count = int((GATES[1] - GATES[0]) * length / GATE_STEP)
        self.gates = [GATES[0] * length + GATE_STEP * index for index in range(count)]

    def _place_garden(self, rng, length: float) -> None:
        start, end = (limit * length for limit in BRIDGE)
        for side in (-1, 1):
            for z in (start - 50, end + 24):
                x = side * rng.uniform(98, 112)
                self.items.append((z, x, 0, ("cherry", rng.randrange(2), POND)))
                self.items.append((z + 10, side * 48, 0, ("stone", POND)))
            self.items.append((start - 10, 190 * side, 0, ("cherry", 1, POND)))
            for index in range(7):
                z = start + 50 + (end - start - 90) * index / 6
                x = side * rng.uniform(58, 190)
                self.items.append((z, x, 0, ("lotus", POND)))
        self.koi = []
        for index in range(9):
            side = 1 if index % 2 else -1
            x, z = side * rng.uniform(56, 110), rng.uniform(start + 60, end - 60)
            self.koi.append((x, z, rng.uniform(0, math.tau), rng.choice((18, 23, 28))))

    def _place_town(self, rng, length: float) -> None:
        self.houses: List[tuple] = []
        start, end = TOWN * length + 90, length + 560
        for side in (-1, 1):
            z = start + 50 * (side > 0)
            index = side > 0
            while z < end:
                self.houses.append((z, side * 142, (index * 2 + 1) % 3, side))
                x = side * rng.uniform(70, 76)
                if index % 2:
                    self.items.append((z + 66, x + 34 * side, 0, ("cherry", 0, STREET)))
                z += 128
                index += 1
        self.houses.sort()
        self.villagers: List[tuple] = []  # z, x, kind
        for index, hanging in enumerate(self._lanterns()):
            x = -hanging.side * rng.uniform(54, 62)
            self.villagers.append((hanging.position + 24, x, index % 4))
        for index in range(8):  # In the square
            side = 1 if index % 2 else -1
            place = length + 26 + 21 * (index // 2), side * (43 + 9 * (index // 2))
            self.villagers.append((*place, (index * 3 + 1) % 4))

    def _lanterns(self) -> List[Hanging]:
        return [h for h in self.walk.hangings if h.kind == LANTERN]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, walk = self.motion, self.walk
        steering = 0.9 * motion.side + 0.25 * motion.lean
        arms = [motion.is_raised(side) for side in (0, 1)]
        before = walk.position
        for event, detail in walk.update(dt, steering, arms, motion.crouch, playing):
            self._react(event, detail)
        moved = walk.position - before
        self.phase = (self.phase + moved / 62) % 1
        self.spin = (self.spin + moved / 125) % 1
        for side in (0, 1):
            self.raised[side] = 0.25 if arms[side] else max(0.0, self.raised[side] - dt)
        if self.munch is not None:
            self.munch += dt
            if self.munch > 1.25:
                self.munch = None
        self.koi_jump += dt
        self.cheer += dt
        self._move_camera()
        self._move_petals(dt, moved)
        self._move_lanterns(dt)
        self.sparkles.update(dt)
        self.score = walk.grabbed + walk.ducked
        if playing:
            self._help()
            if walk.finished:
                self.win(3 if walk.grabbed >= 0.5 * walk.total else 2)

    def _help(self) -> None:
        walk = self.walk
        bar = walk.next_bar(2.0 * world.SPEED)
        if walk.party is not None:
            if walk.releases == 0 and walk.party > 1.5:
                self.show_hint(ARMS_UP, 0.3)
        elif bar is not None and walk.ducked < 2 and walk.roll is None:
            self.show_hint(CROUCH, 0.3)
        elif walk.missed > walk.grabbed or walk.grabbed == 0:
            if walk.next_hanging(1.6 * world.SPEED):
                self.show_hint(ARMS_UP, 0.3)

    def _react(self, event: str, detail) -> None:
        zoom, walk = self.zoom, self.walk
        x, y = self._panda_place()[:2]
        high = y - 250 * zoom
        burst = self.particles.burst
        if event == world.GRABBED:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
            side = int(detail.side > 0)
            self.raised[side] = 0.45
            place = x + detail.side * 90 * zoom, high
            if detail.kind == SHOOT:
                play_sound("pop")
                self.munch, self.munch_side = -0.35, detail.side
                burst(place, GREEN_BITS, 14, 330 * zoom, 8 * zoom, 0.7)
            else:
                play_sound("sparkle")
                self.cheer = 0.0
                burst(place, GOLD, 22, 430 * zoom, 9 * zoom, 0.8)
                for _ in range(8):
                    self.sparkles.add(*place, 260)
        elif event in (world.ROLLED, world.DUCKED):
            play_sound("whoosh")
            self.munch = None
        elif event == world.UNDER:
            play_sound("boing")
            if detail.ducked:
                play_sound("combo")
                for _ in range(14):
                    self.sparkles.add(x, y - 90 * zoom, 380)
        elif event == world.ARRIVED:
            play_sound("magic")
            play_sound("combo")
            self.cheer = 0.0
            for _ in range(70):
                self._add_lantern(self.random.uniform(0, 130))
        elif event == world.RELEASED:
            play_sound("magic" if detail % 3 == 1 else "sparkle")
            self.cheer = 0.0
            for _ in range(12):
                spread = self.random.uniform(-40, 40)
                z = walk.length + self.random.uniform(8, 60)
                speed = self.random.uniform(48, 80)
                self.lanterns.append(
                    [spread, 26.0, z, speed, self.random.uniform(0, 6)]
                )

    def _add_lantern(self, height: float = 0.0) -> None:
        rng = self.random
        z = self.walk.length + rng.uniform(70, 900)
        x = rng.uniform(-0.55, 0.55) * (z - self.view.z)
        speed = rng.uniform(22, 42) * (0.7 + 0.0016 * (z - self.view.z))
        self.lanterns.append([x, height, z, speed, rng.uniform(0, 6)])

    def _move_lanterns(self, dt: float) -> None:
        walk = self.walk
        if walk.party is not None or walk.progress > 0.95:
            rate = 24 if walk.party is not None else 7
            if (
                self.random.random() < rate * dt
                and len(self.lanterns) < MAX_SKY_LANTERNS
            ):
                self._add_lantern()
        for lantern in self.lanterns:
            lantern[1] += lantern[3] * dt
            lantern[0] += 5 * math.sin(0.8 * self.time + lantern[4]) * dt
        top = 0.9 * self.view.horizon / self.view.focal
        self.lanterns = [
            item
            for item in self.lanterns
            if item[1] < 80 + top * (item[2] - self.view.z)
        ]

    def _create_petal(self, anywhere: bool) -> list:
        x, y = random.uniform(-0.1, 1.2), random.uniform(0, 1) if anywhere else -0.03
        return [
            x,
            y,
            random.uniform(0.07, 0.15),
            random.uniform(0, 12),
            random.random(),
        ]

    def _move_petals(self, dt: float, moved: float) -> None:
        for petal in self.petals:
            wave = math.sin(1.7 * self.time + petal[3])
            petal[0] += (0.07 * wave - 0.05) * dt
            # They come toward us
            petal[0] += 0.0011 * moved * (petal[0] - 0.5)
            petal[1] += (petal[2] + 0.04 * wave) * dt + 0.0007 * moved * petal[1]
            petal[3] += 2.4 * dt
            if petal[1] > 1.03:
                petal[:] = self._create_petal(False)

    def _move_camera(self) -> None:
        walk, view = self.walk, self.view
        party = ease(walk.party or 0.0, 0.2, 2.2)
        height = walk.height(walk.position)
        view.horizon = (HORIZON + 0.13 * party) * self.height
        altitude = CAMERA_UP + 0.72 * height - 17 * party
        bump = 0.5 * math.sin(math.tau * 2 * self.phase) if walk.roll is None else 0
        view.look(0.5 * walk.x, altitude + bump, walk.position - CAMERA_BACK)
        view.sky.set_mood(sprites.get_mood(walk.progress, walk.party or 0.0))

    def _panda_place(self):
        walk = self.walk
        return self.view.project(walk.x, walk.height(walk.position), walk.position)

    # Drawing

    def draw_world(self) -> None:
        view, walk = self.view, self.walk
        self._add_scenery()
        self._add_culms()
        self._add_gates()
        self._add_bridge()
        self._add_town()
        self._add_hangings()
        for x, y, z, _, phase in self.lanterns:
            pulse = 1 + 0.06 * math.sin(5 * self.time + phase)
            view.add_sprite(self.sky_lantern, x, y, z, 62, pulse)
        view.add(CAMERA_BACK, self._draw_panda)
        view.draw_background()
        self._draw_koi()
        if walk.party is not None:  # The moon rises
            place = 605, 560 - 430 * ease(walk.party, 0.3, 3.0)
            rect = self.moon.get_rect(center=pygame.Vector2(place) * self.zoom)
            if place[1] < 420:
                self.screen.blit(self.moon, rect)
        view.draw_items()
        if walk.progress > GATES[1] - 0.03:
            self._draw_petals()
        self.sparkles.draw(self.screen)

    def _add_scenery(self) -> None:
        view = self.view
        first = bisect_left(self.items, (view.z + 55,))
        last = bisect_left(self.items, (view.z + 1100,))
        for z, x, y, key in self.items[first:last]:
            view.add_sprite(self.boards[key], x, y, z, SIZES[key[0]][1])

    def _add_culms(self) -> None:
        """Bamboos: drawn directly, they are higher than the screen"""
        view, focal, width = self.view, self.view.focal, self.width
        first = bisect_left(self.culms, (view.z + 42,))
        last = bisect_left(self.culms, (view.z + 640,))
        for z, x, size, colors in self.culms[first:last]:
            depth = z - view.z
            scale = focal / depth
            left = width / 2 + (x - view.x) * scale
            if -40 < left < width + 40:
                view.add(depth, self._draw_culm, left, scale, size, colors)

    def _faded(self, colors: tuple, depth: float) -> tuple:
        """Colors in the haze"""
        haze = tuple(int(c) for c in self.view.sky.haze)
        return _fade(colors, haze, round(32 * fog_amount(depth)))

    def _draw_culm(self, x: float, scale: float, size: float, colors) -> None:
        view, screen = self.view, self.screen
        depth = view.focal / scale
        shade, color, light = self._faded(colors, depth + 200)
        bottom = view.horizon + view.altitude * scale
        top = view.horizon - (CULM_HEIGHT - view.altitude) * scale
        high = max(top, 0)
        wide = max(2, round(size * scale))
        left, tall = round(x - wide / 2), bottom - high
        rect = screen.fill
        rect(shade, (left, high, wide, tall))
        rect(color, (left + round(0.1 * wide), high, round(0.64 * wide), tall))
        rect(light, (left + round(0.2 * wide), high, max(1, round(0.17 * wide)), tall))
        if depth > 330:
            return
        line = max(1, round(0.7 * scale))
        step = NODE * scale
        y = bottom - (round(x) * 7 % 20 + 4) / 24 * step
        extra = max(1, round(0.07 * wide))
        while y > high:
            if y < self.height + line:
                rect(shade, (left - extra, round(y), wide + 2 * extra, line))
                rect(light, (left, round(y) - line, wide, line))
            y -= step

    def _add_gates(self) -> None:
        view = self.view
        for index, z in enumerate(self.gates):
            depth = z - view.z
            if 50 < depth < 1000:
                view.add(depth, self._draw_gate, z, index)

    def _draw_gate(self, z: float, index: int) -> None:
        """Red wooden gate"""
        view, screen = self.view, self.screen
        x, ground, scale = view.project(0, 0, z)
        fog = fog_amount(view.focal / scale)
        haze = view.sky.haze
        shade, color, light = (mix(c, haze, fog) for c in VERMILION)
        black = mix((48, 38, 52), haze, fog)
        grow = 1 + 0.03 * math.sin(7 * index)

        def box(left, low, width, height, tone) -> None:
            rect = x + left * scale, ground - (low + height) * scale
            screen.fill(tone, (*rect, width * scale + 1, height * scale + 1))

        top = GATE_HEIGHT * grow
        for side in (-1, 1):
            middle = side * GATE_WIDTH
            box(middle - 5.5, 0, 11, top, shade)
            box(middle - 4.6, 0, 7.4, top, color)
            box(middle - 3.4, 0, 2.2, top, light)
            box(middle - 6.6, 0, 13.2, 10, black)
        box(-GATE_WIDTH - 9, top - 22, 2 * GATE_WIDTH + 18, 8, color)
        box(-GATE_WIDTH - 9, top - 22, 2 * GATE_WIDTH + 18, 2, shade)
        box(-5, top - 15, 10, 16, black)
        box(-3.8, top - 13.5, 7.6, 13, mix((255, 212, 110), haze, fog))
        reach = GATE_WIDTH + 19

        def beam(low: float, thick: float, tone, wide=0.0) -> None:
            points = []
            for height in (low, low + thick):
                line = []
                for step in range(0, 9, 1 if scale > 2 * self.zoom else 4):
                    across = (step / 4 - 1) * (reach + wide)
                    lift = 7.5 * abs(step / 4 - 1) ** 2.6
                    line.append((x + across * scale, ground - (height + lift) * scale))
                points += line if height == low else line[::-1]
            pygame.draw.polygon(screen, tone, points)

        beam(top, 9, color)
        beam(top, 2.2, shade)
        beam(top + 8.5, 5.5, black, 3)
        beam(top + 11.6, 1.6, mix((120, 104, 124), haze, fog), 3)

    def _add_bridge(self) -> None:
        """Arched planks, with a red railing"""
        view, walk = self.view, self.walk
        start, end = (limit * walk.length for limit in BRIDGE)
        if end < view.z + 45 or start > view.z + 1300:
            return
        count = 18
        step = (end - start) / count
        for index in range(count):
            z = start + step * index
            if z + step > view.z + 46:
                depth = z + 0.5 * step - view.z
                if depth < CAMERA_BACK + 1:  # Never in front of the feet
                    depth = CAMERA_BACK + 0.01 * depth
                view.add(depth, self._draw_planks, z, step, index)

    def _draw_planks(self, z: float, step: float, index: int) -> None:
        view, walk, screen = self.view, self.walk, self.screen
        haze = view.sky.haze
        near, far = max(z, view.z + 44), z + step
        fog = fog_amount(far - view.z)
        low, high = walk.height(near), walk.height(far)
        corners = {}
        for name, place, height in (("near", near, low), ("far", far, high)):
            for side in (-1, 1):
                corners[name, side] = view.project(44 * side, height, place)
        for side in (-1, 1):  # Edge of the deck, above the water
            a, b = corners["near", side], corners["far", side]
            thick = 7
            points = [
                a[:2],
                b[:2],
                (b[0], b[1] + thick * b[2]),
                (a[0], a[1] + thick * a[2]),
            ]
            pygame.draw.polygon(screen, mix(VERMILION[0], haze, fog), points)
        planks = 2 if near - view.z < 400 else 1
        for part in range(planks):
            tone = mix(
                (206, 124, 92), (176, 98, 82), ((index * planks + part) * 5 % 7) / 7
            )
            tone = mix(tone, haze, fog)
            lines = []
            for ratio in (part / planks, (part + 1) / planks):
                lines.append(
                    [
                        pygame.Vector2(corners["near", side][:2]).lerp(
                            corners["far", side][:2], ratio
                        )
                        for side in (-1, 1)
                    ]
                )
            pygame.draw.polygon(screen, tone, (*lines[0], *lines[1][::-1]))
            width = max(1, round(0.5 * corners["near", 1][2]))
            pygame.draw.line(screen, mix((120, 66, 66), haze, fog), *lines[0], width)
        shade, color, light = (mix(c, haze, fog) for c in VERMILION)
        for side in (-1, 1):
            a, b = corners["near", side], corners["far", side]
            for height, thick in ((22, 3.4), (11, 2.0)):
                start = a[0], a[1] - height * a[2]
                stop = b[0], b[1] - height * b[2]
                pygame.draw.line(
                    screen, color, start, stop, max(1, round(thick * b[2]))
                )
            if index % 2 == 0:
                x, y, scale = b
                wide = 6 * scale
                post = (x - wide / 2, y - 29 * scale, wide, 29 * scale)
                screen.fill(shade, post)
                screen.fill(color, (post[0], post[1], 0.7 * wide, post[3]))
                gold = mix((255, 206, 100), haze, fog)
                pygame.draw.circle(screen, gold, (x, y - 31 * scale), 4.4 * scale)

    def _draw_koi(self) -> None:
        """Under the surface, except the one which jumps when we pass"""
        view, walk = self.view, self.walk
        start, end = (limit * walk.length for limit in BRIDGE)
        if not start - 700 < walk.position < end + 30:
            return
        for index, (x, z, phase, size) in enumerate(self.koi):
            turn = 0.35 * self.time * (1 if index % 2 else -1) + phase
            x += 16 * math.cos(turn)
            z += 16 * math.sin(turn)
            if z < view.z + 50:
                continue
            heading = turn + math.pi / 2 * (1 if index % 2 else -1)
            c, s = math.cos(heading), math.sin(heading)
            bend = 0.35 * math.sin(6 * self.time + phase)
            points = []
            for across, along in sprites.koi_shape(size, bend):
                place = x + along * c - across * s, z + along * s + across * c
                points.append(view.project(place[0], 0, place[1])[:2])
            color = ((250, 120, 70), (255, 246, 236), (255, 190, 80))[index % 3]
            pygame.draw.polygon(self.screen, color, points)
            head = view.project(x + 0.2 * size * c, 0, z + 0.2 * size * s)
            spot = ((255, 240, 220), (240, 90, 60), (255, 244, 220))[index % 3]
            radius = 0.13 * size * head[2]
            rect = pygame.Rect(0, 0, 2 * radius, radius)
            rect.center = head[:2]
            pygame.draw.ellipse(self.screen, spot, rect)

    def _is_lit(self, z: float) -> bool:
        """The light goes from the lanterns to the houses"""
        walk = self.walk
        if walk.party is not None and z > walk.length - 250:
            return abs(z - walk.length) < 60 + 2 * SPREAD * walk.party
        return any(
            lantern.grabbed
            and abs(lantern.position + 20 - z) < min(SPREAD * lantern.age, 175)
            for lantern in self.lamp_posts
        )

    def _add_town(self) -> None:
        view, walk = self.view, self.walk
        self.lamp_posts = self._lanterns()
        if view.z + 1300 < TOWN * walk.length:
            return
        end = walk.length
        view.add_sprite(self.pagoda, -88, 0, end + 430, 130)
        first = bisect_left(self.houses, (view.z + EDGE_CLOSE,))
        last = bisect_left(self.houses, (view.z + 1050,))
        for z, x, design, side in self.houses[first:last]:
            key = ("house", design, side, self._is_lit(z), STREET)
            view.add_sprite(self.boards[key], x, 0, z, SIZES["house"][1])
            if z - view.z < SIZES["house"][1]:
                x -= side * 0.5 * (1 - EDGE_PART) * SIZES["house"][0]
                view.add_sprite(self.edges[key], x, 0, z, EDGE_CLOSE)
        for index, (z, x, kind) in enumerate(self.villagers):
            if not 55 < z - view.z < 800:
                continue
            up = self._is_lit(z)
            hop = 7 * abs(math.sin(6 * self.time + index)) if up else 0
            waving = up and math.sin(4 * self.time + 2 * index) > -0.5
            board = self.boards["villager", kind, waving, STREET]
            view.add_sprite(board, x, hop, z, SIZES["villager"][1])

    def _add_hangings(self) -> None:
        view, walk = self.view, self.walk
        for hanging in walk.hangings:
            depth = hanging.position - view.z
            if not 50 < depth < 1000:
                continue
            swing = 1.6 * math.sin(2.2 * self.time + hanging.position)
            x, y = hanging.x + swing, HANG_HEIGHT
            if hanging.kind == SHOOT:
                if hanging.grabbed:
                    continue
                pulse = 1 + 0.07 * math.sin(5 * self.time)
                view.add(depth + 0.1, self._draw_stem, hanging, x)
                view.add_sprite(self.shoot, x, y, hanging.position, 55, pulse)
                self._add_halo(x, y, hanging.position, 0.42)
                continue
            view.add(depth + 0.1, self._draw_rope, hanging, x)
            if hanging.grabbed:
                self._add_halo(x, y, hanging.position, 1.1)
            elif not hanging.done:
                self._add_halo(x, y, hanging.position, 0.4)
            view.add_sprite(self.lamps[hanging.grabbed], x, y, hanging.position, 55)
        for bar in walk.bars:
            depth = bar.position - view.z
            if 50 < depth < 1000:
                draw = (
                    self._draw_bamboo
                    if bar.kind == world.BAMBOO
                    else self._draw_curtain
                )
                view.add(depth, draw, bar)

    def _add_halo(self, x, y, z, size: float) -> None:
        pulse = size * (1 + 0.06 * math.sin(4 * self.time + z))
        self.view.add_sprite(self.glow, x, y, z + 1, 70, pulse)

    def _draw_stem(self, hanging: Hanging, x: float) -> None:
        """Bent bamboo which holds the shoot"""
        view, z = self.view, hanging.position
        fog = fog_amount(z - view.z + 100)
        points = []
        for step in range(13):
            t = step / 12
            start, middle = (1 - t) ** 2, 2 * t * (1 - t)
            far = hanging.side * (50 * start + 46 * middle)
            height = 205 * middle + 78 * t * t
            points.append(pygame.Vector2(view.project(x + far, height, z)[:2]))
        scale = view.focal / (z - view.z)
        for color, width in ((GREENS[0][0], 4.4), (GREENS[0][2], 2.4)):
            color = mix(color, view.sky.haze, fog)
            if scale < 2 * self.zoom:
                size = max(1, round(width * scale))
                pygame.draw.lines(self.screen, color, False, points, size)
                continue
            for step, (a, b) in enumerate(zip(points, points[1:])):
                size = max(0.5, 0.5 * width * scale * (1 - 0.055 * step))
                across = (b - a).normalize().rotate(90) * size
                polygon = (a + across, b + across, b - across, a - across)
                pygame.draw.polygon(self.screen, color, polygon)
                pygame.draw.circle(self.screen, color, b, size)

    def _draw_rope(self, hanging: Hanging, x: float) -> None:
        """Across the street, with many small lanterns"""
        view, z, screen = self.view, hanging.position, self.screen
        scale = view.focal / (z - view.z)
        fog = fog_amount(z - view.z)
        haze = view.sky.haze
        wood = mix((84, 58, 72), haze, fog)
        height = 112

        def rope(across: float) -> tuple:
            sag = 17 * (1 - (across / 62) ** 2)
            return view.project(across, height - sag, z)[:2]

        for side in (-1, 1):
            bottom = view.project(62 * side, 0, z)[:2]
            top = view.project(62 * side, height + 4, z)[:2]
            pygame.draw.line(screen, wood, bottom, top, max(1, round(4 * scale)))
            pygame.draw.circle(screen, wood, top, 3.4 * scale)
        points = [rope(62 * step / 6) for step in range(-6, 7)]
        pygame.draw.lines(screen, wood, False, points, max(1, round(1.1 * scale)))
        link = view.project(x, HANG_HEIGHT + 14, z)[:2]
        start = max(1, round(1.1 * scale))
        pygame.draw.line(screen, wood, rope(hanging.x), link, start)
        for index in range(-5, 6):
            across = 10.5 * index
            reached = abs(across - hanging.x) < 130 * hanging.age
            lit = hanging.grabbed and reached
            color = LAMP_COLORS[index % 4]
            color = mix(color, (90, 76, 124), 0 if lit else 0.6)
            px, py = rope(across)
            radius = 4.1 * scale
            py += 1.1 * radius
            pygame.draw.circle(screen, mix(color, haze, fog), (px, py), radius)
            if lit:
                light = mix((255, 240, 176), haze, fog)
                pygame.draw.circle(screen, light, (px, py), 0.6 * radius)

    def _draw_bamboo(self, bar) -> None:
        """Fallen across the way"""
        view, z = self.view, bar.position
        scale = view.focal / (z - view.z)
        fog = fog_amount(z - view.z)
        shake = 0.0
        if bar.age is not None:
            shake = 4 * math.exp(-4 * bar.age) * math.sin(25 * bar.age)
        left = view.project(-86, 47 + shake, z)
        right = view.project(86, 35 - shake, z)
        a, b = pygame.Vector2(left[:2]), pygame.Vector2(right[:2])
        shade, color, light = (mix(c, view.sky.haze, fog) for c in GREENS[1])
        for tone, thick, shift in (
            (shade, 11, 0),
            (color, 8, -0.8),
            (light, 2.2, -2.6),
        ):
            move = pygame.Vector2(0, shift * scale)
            width = max(1, round(thick * scale))
            pygame.draw.line(self.screen, tone, a + move, b + move, width)
        for step in range(1, 8):
            place = a.lerp(b, step / 8)
            for tone, dx in ((shade, 0), (light, 1.2)):
                start = place + pygame.Vector2(dx, -5.6) * scale
                end = place + pygame.Vector2(dx, 5.6) * scale
                pygame.draw.line(self.screen, tone, start, end, max(1, round(scale)))
        for step, side in ((1.5, -1), (4.5, 1), (6.4, -1)):  # Leaves
            place = a.lerp(b, step / 8)
            for turn in (-40, -8, 26):
                tip = pygame.Vector2(0, 19 * scale).rotate(turn)
                across = pygame.Vector2(tip.y, -tip.x) * 0.13
                points = [
                    place,
                    place + 0.4 * tip + across,
                    place + tip,
                    place + 0.4 * tip - across,
                ]
                pygame.draw.polygon(self.screen, color if turn < 0 else light, points)

    def _draw_curtain(self, bar) -> None:
        """Blue cloth of a shop, lifted by the panda"""
        view, z, screen = self.view, bar.position, self.screen
        scale = view.focal / (z - view.z)
        haze, fog = view.sky.haze, (fog_amount(z - view.z))
        wood = mix((104, 66, 66), haze, fog)
        for side in (-1, 1):
            bottom = view.project(60 * side, 0, z)[:2]
            top = view.project(60 * side, 88, z)[:2]
            pygame.draw.line(screen, wood, bottom, top, max(1, round(5 * scale)))
        lift = (
            0.0 if bar.age is None else math.exp(-1.5 * bar.age) * math.cos(7 * bar.age)
        )
        blue, white = mix((62, 84, 168), haze, fog), mix((255, 250, 244), haze, fog)
        dark = mix((42, 56, 124), haze, fog)
        for index in range(5):
            x = -44 + 22 * index
            wave = 2.4 * math.sin(3 * self.time + index) + 22 * lift * (
                1 if index % 2 else 0.7
            )
            low = 33 + abs(wave)
            corners = [
                (x - 10.3, 82),
                (x + 10.3, 82),
                (x + 10.3 + wave, low),
                (x - 10.3 + wave, low),
            ]
            points = [view.project(a, h, z)[:2] for a, h in corners]
            pygame.draw.polygon(screen, blue, points)
            pygame.draw.line(screen, dark, points[1], points[2], max(1, round(scale)))
            px, py, _ = view.project(x + 0.55 * wave, 57 + 0.5 * abs(wave), z)
            if index % 2 == 0:  # Blossoms
                for petal in range(5):
                    place = pygame.Vector2(0, -4.4 * scale).rotate(72 * petal) + (
                        px,
                        py,
                    )
                    pygame.draw.circle(screen, white, place, 3.3 * scale)
            else:
                width = max(1, round(1.5 * scale))
                for size in (3, 6):
                    pygame.draw.circle(screen, white, (px, py), size * scale, width)
        a, b = view.project(-66, 84, z)[:2], view.project(66, 84, z)[:2]
        pygame.draw.line(screen, wood, a, b, max(1, round(4.4 * scale)))

    def _draw_panda(self) -> None:
        walk = self.walk
        x, y, scale = self._panda_place()
        party = ease(walk.party or 0.0, 0.3, 0.8)
        self._draw_shadow(x - 10 * party * scale, y - 2 * scale, 31 * scale)
        if walk.party is not None and walk.party > 0.5:
            self._draw_friends(x, y, scale)
            return
        if walk.roll is not None:
            images = self.pandas["roll"]
            image = images[int(self.spin * len(images)) % len(images)]
            y -= 5 * abs(math.sin(9 * walk.roll)) * self.zoom
            tilt = round(-walk.x / MAX_X * 2) * 4
            if tilt:
                image = pygame.transform.rotate(image, tilt)
        elif self.munch is not None and self.munch > 0:
            images = self.pandas["munch"][self.munch_side]
            image = images[int(7 * self.munch) % len(images)]
        else:
            arms = (self.raised[0] > 0) + 2 * (self.raised[1] > 0)
            images = self.pandas["walk"][arms]
            image = images[int(self.phase * len(images)) % len(images)]
        height = image.get_height()
        self.screen.blit(image, (x - image.get_width() / 2, y - self.feet * height))

    def _draw_shadow(self, x: float, y: float, width: float) -> None:
        shadow = pygame.Surface((width, 0.26 * width), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (30, 26, 60, 90), shadow.get_rect())
        self.screen.blit(shadow, shadow.get_rect(center=(x, y)))

    def _draw_friends(self, x: float, y: float, scale: float) -> None:
        """Sitting, facing us"""
        frame = int(5 * self.time)
        arrival = ease(self.walk.party, 0.5, 1.3)
        cheering = abs(math.sin(7 * self.cheer)) * math.exp(-1.2 * self.cheer)
        for kind, dx, hop in (("wave", -10, 7), ("cub", 24 + 60 * (1 - arrival), 12)):
            images = self.pandas[kind]
            image = images[(frame + (kind == "cub") * 2) % len(images)]
            place = x + dx * scale - image.get_width() / 2
            top = y - self.feet * image.get_height() - hop * cheering * scale
            if kind == "cub":
                top += 4 * scale
                self._draw_shadow(x + dx * scale, y + 2 * scale, 21 * scale)
            self.screen.blit(image, (place, top))

    def _draw_petals(self) -> None:
        for x, y, _, turn, size in self.petals:
            images = self.petal_images[size > 0.5]
            image = images[int(turn) % len(images)]
            self.screen.blit(image, (x * self.width, y * self.height))

    def autopilot(self, body: FakeBody) -> None:
        """Takes everything, and goes under the bars"""
        walk = self.walk
        body.crouch, body.hands = 0.0, DOWN
        hanging = walk.next_hanging(1.4 * world.SPEED)
        if walk.party is not None:
            body.side = 0.0
            body.hands = UP if walk.party % 1.6 < 0.8 else DOWN
        elif walk.next_bar(70):
            body.crouch = 0.9
        elif hanging is not None:
            body.side = 0.6 * hanging.side
            if hanging.position - walk.position < 80:
                side = int(hanging.side > 0)
                body.hands = tuple(UP[s] if s == side else DOWN[s] for s in (0, 1))

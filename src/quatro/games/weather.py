"""The child is the wizard of the weather, above a little island which makes wishes.

Arms up: sun. Arms like wings: rain. Sweeping aside: wind. Crouching and standing up: snow.
Arms spread: rainbow. At the end, the four seasons turn around the island.
"""

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.weather_world import (
    AUTUMN,
    DOUBLE,
    GRANTED,
    RAIN,
    RAINBOW,
    SHORT_WISHES,
    SNOW,
    SPRING,
    SUMMER,
    SUN,
    WEATHERS,
    WIND,
    WINTER,
    WISH,
    WISHES,
    Gestures,
    WeatherWorld,
    get_angle,
    limit,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import weather_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import create_twinkle
from quatro.graphics.animation.weather_sprites import (
    CENTER_X,
    CENTER_Y,
    GROUND_TOP,
    HORIZON,
    NUM_BENDS,
    PETALS,
    RADIUS_X,
    RADIUS_Y,
    WHITE,
    WIDTH,
)
from quatro.graphics.pictograms import ARMS_UP, CROUCH_JUMP, FLAP, MOVE_SIDE, PLANE
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

GESTURES = {
    SUN: ARMS_UP,
    RAIN: FLAP,
    WIND: MOVE_SIDE,
    SNOW: CROUCH_JUMP,
    RAINBOW: PLANE,
}
SOUND_OF = {
    SUN: "shimmer_win",
    RAIN: "bubble",
    WIND: "whoosh",
    SNOW: "snow",
    RAINBOW: "magic",
}
MELODY = tuple(f"chime_{index}" for index in range(5))
MOODS = ("calm", SUN, RAIN, WIND, SNOW, RAINBOW)
STRIP = 3  # Height of the rows of the ground, when several seasons are seen
HINT_INTERVAL = 4.5
POP = 0.7  # seconds
LAST_WISH = "rainbow"
MAX_DROPS, MAX_FLAKES, MAX_LEAVES = 120, 90, 34
ALL_SEASONS = (SPRING, SUMMER, AUTUMN, WINTER)

# Places on the screen
MILL = (206, 592)
FIELD, POND = (196, 866), (404, 900)
KITE_CHILD, SLEDGE_CHILD = (102, 784), (284, 618)
SNOWMAN = (300, 800)
SLOPE = ((284, 618), (326, 654), (352, 706), (392, 752), (452, 776), (500, 774))
BUBBLES = {  # Above the one who makes the wish
    "flowers": (360, 776),
    "field": (200, 806),
    "boat": (486, 950),
    "sledge": (290, 566),
    "orchard": (400, 700),
    "pond": (404, 872),
    "kite": (110, 730),
    "snowman": (300, 716),
    "harvest": (200, 790),
    "rainbow": (560, 680),
}
TREES = (  # kind, x, y, wish which makes it grow
    ("fir", 420, 654, None),
    ("fir", 462, 664, None),
    ("round", 508, 672, None),
    ("fir", 552, 682, "field"),
    ("round", 596, 712, None),
    ("fir", 380, 646, "boat"),
    ("round", 70, 748, None),
    ("fir", 104, 722, "field"),
    ("round", 646, 790, "boat"),
    ("apple", 366, 742, "orchard"),
    ("apple", 430, 728, "orchard"),
    ("apple", 404, 776, "orchard"),
    ("apple", 474, 752, "orchard"),
    ("round", 330, 952, "field"),
)
HOUSES = (  # color of the wall, of the roof, x, y, wish
    ((255, 240, 214), (236, 98, 88), 560, 790, None),
    ((214, 236, 255), (92, 128, 220), 628, 838, None),
    ((255, 222, 226), (160, 104, 206), 500, 826, "flowers"),
    ((255, 246, 196), (62, 168, 150), 570, 872, "boat"),
    ((226, 248, 220), (244, 150, 66), 640, 884, "orchard"),
)
FLOWERS = (
    *((48, 810), (90, 850), (300, 740), (330, 842), (280, 900), (350, 990), (450, 950)),
    *(
        (230, 950),
        (130, 910),
        (510, 912),
        (470, 860),
        (300, 690),
        (156, 746),
        (400, 826),
    ),
)
SHEEP = ((290, 860, None), (250, 790, "flowers"), (180, 940, "field"))
DUCKS = ((376, 896), (424, 908), (440, 890))


@dataclass
class Thing:
    """On the ground, drawn from the back to the front"""

    x: float
    y: float
    images: Dict[int, Sequence[pygame.Surface]]  # For each season
    wish: Optional[str] = None  # It grows after it
    bends: bool = False

    def __post_init__(self):
        self.angle = find_angle(self.x, self.y)


def find_angle(x: float, y: float) -> float:
    return get_angle((x - CENTER_X) / RADIUS_X, (y - CENTER_Y) / RADIUS_Y)


def bounce(ratio: float) -> float:
    """From 0 to 1, a bit too far in the middle"""
    ratio = limit(ratio)
    return 1 + 2.7 * (ratio - 1) ** 3 + 1.7 * (ratio - 1) ** 2


class WeatherScene(WorldScene):
    MUSIC = "music_weather"
    HINT = ARMS_UP
    HINT_Y = 0.91
    LOADING_COLOR = (120, 184, 240)
    SOUNDS = (*SOUND_OF.values(), "sparkle", "pop", "win", "whistle", *MELODY)

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        wishes = SHORT_WISHES if self.short else tuple(WISHES)
        self.world = WeatherWorld(self.duration, wishes)
        self.gestures = Gestures()
        self.found = {name: 0.0 for name in WEATHERS}
        self.hint_age = 0.0
        self.note = 0
        self.mood = self.next_mood = 0  # Of the sky
        self.fade = 0.0
        self.boat = Vector(486, 1052)
        self.boat_speed = 0.0
        self.boat_side = 1
        self.sails_angle = self.slide = self.kite_height = 0.0
        self.trails: List[list] = []  # [x, y, age]
        self.glints: List[list] = []  # [x, y, age, duration, size]
        self._load_sky()
        self._load_things()
        self._load_small()

    def _load_sky(self) -> None:
        zoom = self.zoom
        self.backdrops = [sprites.create_backdrop(mood, zoom) for mood in MOODS]
        size = self.width // 2, self.height // 2
        self.small = [pygame.transform.smoothscale(b, size) for b in self.backdrops]
        self.blend = self.small[0].copy()
        self.wide = self.backdrops[0].copy()
        self.grounds = [sprites.create_ground(s, zoom) for s in ALL_SEASONS]
        self.sun = sprites.create_sun(62 * zoom)
        white = ((255, 255, 255), (226, 238, 252))
        gray = ((196, 206, 236), (132, 146, 196))
        self.clouds = [
            sprites.create_cloud(k, 190 + 40 * k, white, zoom) for k in (1, 2)
        ]
        self.rain_clouds = [
            sprites.create_cloud(k + 4, 300 + 40 * k, gray, zoom) for k in (0, 1, 2)
        ]
        self.rainbow = sprites.create_rainbow(292, 64, zoom)
        self.second_rainbow = sprites.create_rainbow(372, 44, zoom, reverse=True)

    def _load_things(self) -> None:
        zoom = self.zoom
        trees = sprites.create_trees(zoom)
        self.things: List[Thing] = []
        for kind, x, y, wish in TREES:
            images = {season: trees[kind, season] for season in ALL_SEASONS}
            self.things.append(Thing(x, y, images, wish, bends=True))
        for wall, roof, x, y, wish in HOUSES:
            house, snowy = (
                [sprites.create_house(wall, roof, snow, zoom)] for snow in (False, True)
            )
            images = {season: house for season in ALL_SEASONS}
            self.things.append(Thing(x, y, {**images, WINTER: snowy}, wish))
        for index, (x, y) in enumerate(FLOWERS):
            color = PETALS[index % len(PETALS)]
            open_, closed = (
                [sprites.create_flowers(color, opening, zoom)] for opening in (1.0, 0.0)
            )
            self.things.append(Thing(x, y, {-1: closed}))
            images = {SPRING: open_, SUMMER: open_}
            self.things.append(Thing(x, y, images, "flowers"))
        hay, snowy = ([sprites.create_haystack(snow, zoom)] for snow in (False, True))
        for x, y in ((316, 882), (92, 884), (146, 912)):
            images = {season: hay for season in ALL_SEASONS}
            self.things.append(Thing(x, y, {**images, WINTER: snowy}, "harvest"))
        self.things.sort(key=lambda thing: thing.y)
        self.field = {
            state: [sprites.create_field(state, sway, zoom) for sway in (-1, 0, 1)]
            for state in sprites.FIELD_STATES
        }
        self.pond = {s: sprites.create_pond(s, zoom) for s in ("dry", "full", "ice")}
        self.mill = [sprites.create_mill(snow, zoom) for snow in (False, True)]
        self.sails = sprites.create_sails(zoom)
        self.pier = sprites.create_pier(zoom)
        self.garland = sprites.create_garland(zoom)

    def _load_small(self) -> None:
        zoom = self.zoom
        boats = [sprites.create_boat(k / 3, zoom) for k in range(4)]
        self.boats = {1: boats, -1: self._mirror(boats)}
        sheep = [sprites.create_sheep(step, zoom) for step in (0, 1)]
        self.sheep = {1: sheep, -1: self._mirror(sheep)}
        colors = ((255, 226, 110), WHITE, (190, 160, 130))
        self.ducks = [sprites.create_duck(color, zoom) for color in colors]
        outfits = (
            ("kite", (84, 190, 255), (255, 196, 66)),
            ("sledge", (255, 120, 130), (120, 210, 140)),
        )
        self.children = {
            (name, pose): sprites.create_child(coat, hat, pose, zoom)
            for name, coat, hat in outfits
            for pose in ("wait", "cheer", "sit")
        }
        self.kites = [sprites.create_kite(angle, zoom) for angle in range(-40, 41, 10)]
        self.snowmen = [sprites.create_snowman(k / 3, zoom) for k in (1, 2, 3)]
        self.wishes = {name: sprites.create_wish(name, zoom) for name in WEATHERS}
        self.flakes = [sprites.create_flake(radius, zoom) for radius in (3, 4.5, 6.5)]
        turns = range(0, 180, 30)
        self.leaves = {
            season: [
                [sprites.create_leaf(c, turn, zoom) for turn in turns] for c in tints
            ]
            for season, tints in (
                (SPRING, ((255, 168, 204), (255, 220, 236))),
                (SUMMER, ((130, 210, 90), (255, 236, 130))),
                (AUTUMN, ((244, 118, 50), (255, 190, 66), (206, 84, 60))),
                (WINTER, (WHITE, (214, 232, 255))),
            )
        }
        self.orbs = sprites.create_orbs(zoom)
        self.twinkles = [
            create_twinkle(max(4, round(size * zoom)), (255, 226, 130))
            for size in range(8, 50, 7)
        ]
        rng = random.Random(1)
        self.seeds = [[rng.random() for _ in range(4)] for _ in range(MAX_DROPS)]

    @staticmethod
    def _mirror(images) -> List[pygame.Surface]:
        images = [pygame.transform.flip(image, True, False) for image in images]
        for image in images:
            image.set_alpha(255, pygame.RLEACCEL)
        return images

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        motion, world = self.motion, self.world
        self.found = self.gestures.update(dt, motion, world.weather)
        direction = self.gestures.sweep or motion.lean
        energy = max(motion.energy, motion.spread, 0.8 * motion.arms_up)
        for name, wish in world.update(dt, self.found, direction, energy, playing):
            self._handle(name, wish)
        self._move_things(dt)
        self._move_sparkles(dt, playing)
        if playing and world.wish:
            self.hint_age += dt
            if self.hint_age > HINT_INTERVAL and world.gift < 0.1:
                self.hint_age = 0.0
                self.show_hint(GESTURES[world.weather])
        if world.finished:
            self.win(3)

    def _handle(self, name: str, wish: Optional[str]) -> None:
        if name == WISH:
            play_sound("pop")
            self.hint_age = 0.0
            self.show_hint(GESTURES[WISHES[wish][0]], 4.0)
        elif name == GRANTED:
            self.hint_time = 0.0
            play_sound(SOUND_OF[WISHES[wish][0]])
            play_sound(MELODY[self.note % len(MELODY)])
            self.note += 1
            x, y = BUBBLES[wish]
            self._add_glints(x, y + 30, 26, 120)
        elif name == DOUBLE:
            play_sound("win")
            self._add_glints(360, 480, 60, 360)
        else:
            play_sound("magic")

    def _add_glints(self, x: float, y: float, count: int, reach: float) -> None:
        for _ in range(count):
            out = Vector(reach * math.sqrt(random.random()), 0)
            out.rotate_ip(random.uniform(0, 360))
            age, duration = -random.uniform(0, 0.5), random.uniform(0.5, 1.1)
            self.glints.append(
                [x + out.x, y + 0.7 * out.y, age, duration, random.random()]
            )

    def _get_hands(self) -> List[Vector]:
        side = 110 * self.motion.side
        return [
            Vector(WIDTH / 2 + side + 165 * hand.x, 330 + 180 * hand.y)
            for hand in self.motion.hands
            if hand is not None
        ]

    def _move_things(self, dt: float) -> None:
        world = self.world
        wind = world.levels[WIND]
        self.sails_angle += (0.25 + 5 * wind) * dt  # In quarters of a turn
        # The boat crosses the sea in front of the island
        ready = "boat" in world.grown
        goal = 150 * wind + (26 if ready else 0)
        self.boat_speed += (goal - self.boat_speed) * min(1.0, dt / 0.7)
        if wind > 0.4:
            self.boat_side = 1 if world.wind > 0 else -1
        self.boat.x += self.boat_side * self.boat_speed * dt
        if self.boat.x > WIDTH + 90:
            self.boat.x = -90.0
        elif self.boat.x < -90:
            self.boat.x = WIDTH + 90.0
        raised = 1.0 if wind > 0.3 else (0.55 if "kite" in world.grown else 0.0)
        self.kite_height += (raised - self.kite_height) * min(1.0, dt / 0.9)
        if self._is_winter(*SLEDGE_CHILD) or self.slide > 0:
            self.slide = (self.slide + dt / 2.6) % 1.35
            if self.slide < dt / 2.6 or not self._is_winter(*SLEDGE_CHILD):
                self.slide = 0.0

    def _is_winter(self, x: float, y: float) -> bool:
        return self.world.seasons.at(find_angle(x, y)) == WINTER

    def _move_sparkles(self, dt: float, playing: bool) -> None:
        for items in (self.glints, self.trails):
            for item in items:
                item[2] += dt
        self.glints = [glint for glint in self.glints if glint[2] < glint[3]]
        self.trails = [trail for trail in self.trails if trail[2] < 0.5]
        if playing:
            self.trails += [[hand.x, hand.y, 0.0] for hand in self._get_hands()]
        for _, front in self.world.seasons.fronts:  # Where the season changes
            if random.random() < 26 * dt:
                turn, far = 2 * math.pi * front, random.uniform(0.1, 1)
                x = CENTER_X + RADIUS_X * far * math.sin(turn)
                y = CENTER_Y - RADIUS_Y * far * math.cos(turn)
                self.glints.append([x, y - 12, 0.0, 0.6, random.random()])
        self._update_mood(dt)

    def _update_mood(self, dt: float) -> None:
        """Color of the sky: fades from a picture to another one"""
        if self.mood != self.next_mood:
            self.fade += dt / 0.8
            if self.fade >= 1:
                self.mood, self.fade = self.next_mood, 0.0
            return
        levels = self.world.levels
        best = max(WEATHERS, key=lambda name: levels[name])
        self.next_mood = MOODS.index(best) if levels[best] > 0.35 else 0

    # --------------------------------------------------------------- drawing

    def _blit(self, image, x: float, y: float, below: float = 8) -> None:
        """x: middle, y: of the ground, `below` units above the bottom of the image"""
        zoom = self.zoom
        place = image.get_rect(midbottom=(x * zoom, (y + below) * zoom))
        self.screen.blit(image, place)

    def _blit_center(self, image, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place)

    def _grow(self, image, x, y, age: float, below: float = 8) -> None:
        """Comes out of the ground"""
        if age < 0:
            return
        if age < POP:
            size = max(0.02, bounce(age / POP))
            image = pygame.transform.scale_by(image, (size, size))
            below *= size
        self._blit(image, x, y, below)

    def draw_world(self) -> None:
        if self.fade > 0:  # In a small picture: much faster, and nobody can see it
            first, second = self.small[self.mood], self.small[self.next_mood]
            self.blend.blit(first, (0, 0))
            second.set_alpha(round(255 * self.fade))
            self.blend.blit(second, (0, 0))
            second.set_alpha(None)  # Faster when it is the first one
            pygame.transform.scale(self.blend, self.wide.get_size(), self.wide)
            self.screen.blit(self.wide, (0, 0))
        else:
            self.screen.blit(self.backdrops[self.mood], (0, 0))
        self._draw_sky()
        self._draw_ground()
        self._draw_hill()
        self._draw_things()
        self._draw_boat()
        self._draw_weather()
        self._draw_wish()
        for x, y, age, duration, size in self.glints:
            if age > 0:
                light = math.sin(math.pi * age / duration) * (0.4 + 0.6 * size)
                self._blit_center(self.twinkles[min(5, int(6 * light))], x, y)

    def _draw_sky(self) -> None:
        world, levels = self.world, self.world.levels
        gray = max(levels[RAIN], 0.9 * levels[SNOW]) * (1 - limit(world.finale))
        shine = max(levels[SUN], 0.55 * levels[RAINBOW], 0.5 * levels[WIND])
        height = 0.28 + 0.72 * shine - 0.4 * gray
        self.screen.set_clip((0, 0, self.width, round(HORIZON * self.zoom)))
        self._blit_center(self.sun, 548, 620 - 430 * height)
        self.screen.set_clip(None)
        self._draw_rainbows()
        for index in range(4):
            speed = 9 + 4 * index
            x = 240 * index + speed * self.time + (190 + 60 * index) * world.drift
            x = (x + 180) % (WIDTH + 360) - 180
            y = (210, 330, 120, 400)[index] + (200, 90, 270, 50)[index] * shine
            self._blit_center(self.clouds[index % 2], x, y)
        if gray > 0.03:
            for index, x in enumerate((130, 590, 360)):
                side = (-1, 1, 0)[index]
                hidden = 1 - limit(1.4 * gray)
                x += side * 380 * hidden + 14 * math.sin(self.time + index)
                y = (150, 130, 90)[index] - (260 * hidden if side == 0 else 0)
                self._blit_center(self.rain_clouds[index], x, y)

    def _draw_rainbows(self) -> None:
        """Drawn from the left to the right"""
        world = self.world
        level = world.levels[RAINBOW]
        if "rainbow" in world.grown:
            level = max(level, 0.5)
        for image, ratio in (
            (self.second_rainbow, world.double),
            (self.rainbow, level),
        ):
            if ratio > 0.03:
                width, height = image.get_size()
                shown = round(width * limit(1.25 * ratio))
                place = (self.width - width) / 2, 650 * self.zoom - height
                self.screen.blit(image, place, (0, 0, shown, height))

    def _draw_ground(self) -> None:
        zoom, seasons = self.zoom, self.world.seasons
        top = round(GROUND_TOP * zoom)
        if not seasons.fronts:
            self.screen.blit(self.grounds[seasons.base], (0, top))
            return
        blits = []
        height = self.grounds[0].get_height()
        for row in range(0, height, STRIP):
            y = (row + STRIP / 2) / zoom + GROUND_TOP
            dy = (min(y, CENTER_Y + RADIUS_Y) - CENTER_Y) / RADIUS_Y
            for start, end, season in sprites.split_row(
                seasons, dy, WIDTH / 2 / RADIUS_X
            ):
                left = round((CENTER_X + RADIUS_X * start) * zoom)
                right = round((CENTER_X + RADIUS_X * end) * zoom)
                area = left, row, right - left, STRIP
                blits.append((self.grounds[season], (left, top + row), area))
        self.screen.blits(blits, False)

    def _draw_hill(self) -> None:
        x, y = MILL
        self._blit(self.mill[self._is_winter(x, y)], x, y)
        frames = self.sails
        image = frames[int(self.sails_angle * len(frames)) % len(frames)]
        self._blit_center(image, x, y - 82)

    def _get_bend(self, thing: Thing) -> int:
        """Of a tree: index of the image"""
        wind = self.world.levels[WIND]
        gust = math.sin(3.4 * self.time + 0.014 * thing.x) * (0.14 + 0.3 * wind)
        bend = self.world.wind * wind * 0.75 + gust
        index = round((limit((bend + 1) / 2)) * (NUM_BENDS - 1))
        return index

    def _draw_things(self) -> None:
        """From the back to the front"""
        grown = self.world.grown
        extras = self._list_extras()
        position = 0
        for thing in self.things:
            while position < len(extras) and extras[position][0] < thing.y:
                extras[position][1]()
                position += 1
            if thing.wish is not None and thing.wish not in grown:
                continue
            season = self.world.seasons.at(thing.angle)
            if -1 in thing.images:  # Closed flowers, before they open
                if "flowers" in grown:
                    continue
                season = -1
            images = thing.images.get(season)
            if images is None:
                continue
            image = images[self._get_bend(thing)] if thing.bends else images[0]
            age = POP
            if thing.wish is not None:
                age = grown[thing.wish] - 0.2 - 0.0009 * (thing.x + 300)
            self._grow(image, thing.x, thing.y, age)
        for _, draw in extras[position:]:
            draw()

    def _list_extras(self) -> List[tuple]:
        """What moves: (y, function which draws it)"""
        extras = [
            (700.0, self._draw_field),
            (701.0, self._draw_pond),
            (KITE_CHILD[1], self._draw_kite),
            (self._get_slide()[1] + 20, self._draw_sledge),
            (SNOWMAN[1], self._draw_snowman),
            (910.0, lambda: self._blit(self.pier, 560, 974, 40)),
        ]
        if "harvest" in self.world.grown:
            extras.append((900.0, lambda: self._blit_center(self.garland, 566, 776)))
        for index, (x, y, wish) in enumerate(SHEEP):
            if wish is None or wish in self.world.grown:
                extras.append((y, lambda i=index, x=x, y=y: self._draw_sheep(i, x, y)))
        return sorted(extras, key=lambda extra: extra[0])

    def _draw_field(self) -> None:
        world = self.world
        x, y = FIELD
        season = world.seasons.at(find_angle(x, y))
        age = world.grown.get("field", -1.0)
        if season == WINTER:
            state = "snow"
        elif age < 0:
            state = "sprout" if world.wish == "field" and world.gift > 0.5 else "dry"
        elif season == SPRING:
            state = "green"
        elif season == SUMMER and age < 1.2 and world.finale < 0:
            state = "green"
        else:
            state = "gold"
        wind = world.levels[WIND]
        sway = math.sin(3 * self.time) * (0.7 + wind) + 1.2 * world.wind * wind
        image = self.field[state][round(min(max(sway, -1), 1)) + 1]
        self._blit(image, x, y + 20, 20)

    def _draw_pond(self) -> None:
        x, y = POND
        world = self.world
        full = not self.short or "field" in world.grown
        full = full and (self.short or "pond" in world.grown)
        if self._is_winter(x, y):
            self._blit(self.pond["ice"], x, y, 34)
            return
        self._blit(self.pond["full" if full else "dry"], x, y, 34)
        if full:
            for index, (x, y) in enumerate(DUCKS):
                x += 12 * math.sin(0.7 * self.time + 2 * index)
                y += 1.6 * math.sin(3 * self.time + index)
                self._blit(self.ducks[index], x - 8, y, 8)

    def _draw_sheep(self, index: int, x: float, y: float) -> None:
        cycle = 0.35 * self.time + 2.1 * index
        move = math.sin(cycle)
        walking = abs(math.cos(cycle)) > 0.4
        side = 1 if math.cos(cycle) > 0 else -1
        step = int(5 * self.time) % 2 if walking else 0
        self._blit(self.sheep[side][step], x + 30 * move, y)

    def _draw_kite(self) -> None:
        world, zoom = self.world, self.zoom
        x, y = KITE_CHILD
        up = self.kite_height
        pose = "cheer" if up > 0.3 else "wait"
        self._blit(self.children["kite", pose], x, y, 12)
        wave = math.sin(2.1 * self.time)
        place = Vector(x + 34, y - 4).lerp(
            (x + 66 + 34 * wave, y - 330 + 22 * wave), up
        )
        if up > 0.05:
            hand = Vector(x + 19, y - 48)
            middle = (hand + place) / 2 + Vector(-14 * wave, 34)
            curve = [
                hand.lerp(middle, t).lerp(middle.lerp(place, t), t) * zoom
                for t in (0, 0.25, 0.5, 0.75, 1)
            ]
            pygame.draw.aalines(self.screen, WHITE, False, curve)
            for k in range(1, 7):  # Tail
                swing = math.sin(5 * self.time - 0.9 * k) * 2.2 * k
                point = place + Vector(swing - 5 * k * world.wind, 40 + 15 * k)
                color = sprites.RAINBOW_COLORS[k]
                pygame.draw.circle(self.screen, color, point * zoom, 5 * zoom)
        index = round(4 + 3.5 * wave * up + (1 - up) * 3.9)
        self._blit_center(self.kites[min(max(index, 0), 8)], *place)

    def _get_slide(self) -> Tuple[float, float]:
        """Place of the sledge: down the hill, then climbs again"""
        ratio = limit(self.slide) ** 1.4 * (len(SLOPE) - 1)
        index = min(int(ratio), len(SLOPE) - 2)
        return tuple(Vector(SLOPE[index]).lerp(SLOPE[index + 1], ratio - index))

    def _draw_sledge(self) -> None:
        x, y = self._get_slide()
        pose = "sit" if self.slide < 1 else "cheer"
        self._blit(self.children["sledge", pose], x, y, 12)

    def _draw_snowman(self) -> None:
        age = self.world.grown.get("snowman", -1.0)
        asked = self.world.wish == "snowman"
        if asked and self.world.gift > 0.3:
            self._blit(self.snowmen[min(1, int(3 * self.world.gift) - 0)], *SNOWMAN)
        elif age >= 0 and self._is_winter(*SNOWMAN):
            self._blit(self.snowmen[2], *SNOWMAN)

    def _draw_boat(self) -> None:
        wind = max(self.world.levels[WIND], 0.5 * ("boat" in self.world.grown))
        image = self.boats[self.boat_side][round(3 * limit(wind))]
        y = self.boat.y + 4 * math.sin(1.9 * self.time)
        self._blit(image, self.boat.x, y, 18)

    def _draw_weather(self) -> None:
        """Rain, snow, leaves of the wind and of the seasons"""
        world, screen, zoom = self.world, self.screen, self.zoom
        levels, time = world.levels, self.time
        rain = levels[RAIN] * (1 - 0.7 * limit(world.finale))
        slant = 90 * world.wind * levels[WIND]
        for x, y, speed, _ in self.seeds[: int(MAX_DROPS * rain)]:
            y = 150 + (900 * y + (700 + 260 * speed) * time) % 880
            x = (WIDTH * x + slant * y / 300) % WIDTH
            start = x * zoom, y * zoom
            end = (x + 0.02 * slant) * zoom, (y + 30 + 12 * speed) * zoom
            color = (224, 242, 255) if y < 560 else (200, 232, 255)
            pygame.draw.line(screen, color, start, end, max(1, round(3 * zoom)))
        snow = levels[SNOW]
        winter = any(season == WINTER for season, _ in world.seasons.fronts)
        snow = max(snow, 0.35 * (winter or world.seasons.base == WINTER))
        for index, (x, y, speed, shift) in enumerate(
            self.seeds[: int(MAX_FLAKES * snow)]
        ):
            y = 130 + (900 * y + (80 + 90 * speed) * time) % 900
            x = (
                WIDTH * x + 24 * math.sin(time + 6 * shift) + 320 * world.drift
            ) % WIDTH
            self._blit_center(self.flakes[index % 3], x, y)
        self._draw_leaves()

    def _draw_leaves(self) -> None:
        world, time = self.world, self.time
        wind, finale = world.levels[WIND], limit(world.finale)
        count = int(MAX_LEAVES * max(wind, finale))
        for index, (x, y, speed, shift) in enumerate(self.seeds[:count]):
            turn = (x + 0.22 * time * (0.6 + speed)) % 1.0
            if finale:  # Around the island
                radius = 1.0 + 0.24 * shift
                place = Vector(
                    CENTER_X + RADIUS_X * radius * math.sin(2 * math.pi * turn),
                    CENTER_Y - RADIUS_Y * radius * math.cos(2 * math.pi * turn),
                )
                place.y -= 40 + 250 * y * (0.7 + 0.3 * math.sin(time + index))
                season = world.seasons.at(turn)
            else:
                across = (WIDTH + 80) * x + (300 + 200 * speed) * time * world.wind
                place = Vector(across % (WIDTH + 80) - 40, 330 + 640 * y)
                place.y += 46 * math.sin(3 * time + 7 * shift)
                season = world.seasons.at(find_angle(*place))
            images = self.leaves[season][index % 2]
            image = images[int(7 * time + 10 * shift) % len(images)]
            self._blit_center(image, *place)
        if wind > 0.15:  # Gusts
            for index in range(5):
                x, y, speed, shift = self.seeds[index]
                ratio = (0.8 * time + shift + 0.2 * index) % 1.0
                self._draw_gust(ratio, 250 + 130 * index + 50 * y, wind)

    def _draw_gust(self, ratio: float, y: float, wind: float) -> None:
        zoom, side = self.zoom, self.world.wind
        head = -200 + (WIDTH + 400) * ratio
        points = []
        for k in range(12):
            x = head - 17 * k
            x = x if side > 0 else WIDTH - x
            points.append((x * zoom, (y + 13 * math.sin(0.021 * x + 2 * y)) * zoom))
        for k, (start, end) in enumerate(zip(points, points[1:])):
            width = round((5 - 0.4 * k) * wind * zoom)
            if width > 0:
                pygame.draw.line(self.screen, (240, 252, 255), start, end, width)

    def _draw_wish(self) -> None:
        world = self.world
        if world.wish is None:
            return
        x, y = BUBBLES[world.wish]
        age = world.wish_time
        image = self.wishes[world.weather]
        size = bounce(age / 0.45) * (1 + 0.035 * math.sin(5 * age))
        size *= 1 - 0.9 * limit(6 * (world.gift - 0.84))
        if abs(size - 1) > 0.005:
            image = pygame.transform.scale_by(image, max(0.02, size))
        self._blit(image, x, y, 6 * size)
        if world.gift > 0:  # Stars around the bubble
            for k in range(round(8 * world.gift)):
                out = Vector(0, -76).rotate(45 * k + 20 * age)
                self._blit_center(self.twinkles[3], x + out.x, y - 89 + out.y)

    def draw_hud(self) -> None:
        """Magic light of the hands, with the color of their weather"""
        levels = self.world.levels
        best = max(WEATHERS, key=lambda name: levels[name])
        orb = self.orbs[best if levels[best] > 0.15 else RAINBOW]
        for x, y, age in self.trails[::3]:
            self._blit_center(self.twinkles[int(5 * (1 - age / 0.5))], x, y)
        for hand in self._get_hands():
            place = orb.get_rect(center=hand * self.zoom)
            self.screen.blit(orb, place, special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.circle(self.screen, WHITE, hand * self.zoom, 15 * self.zoom)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Makes the gesture which is asked"""
        time, weather = self.time, self.world.weather
        body.side = body.crouch = 0.0
        body.hands = DOWN
        if self.world.finale >= 0:
            body.hands = WIDE if self.world.double else UP
            if self.world.finale < 4:
                body.flap(time)
        elif weather == SUN:
            body.hands = UP
        elif weather == RAIN:
            body.flap(time)
        elif weather == WIND:
            sweep = math.sin(4 * time)
            body.hands = ((-0.5 + sweep, 0.1), (0.5 + sweep, 0.1))
        elif weather == SNOW:
            body.crouch = 0.9 if time % 2 < 0.9 else 0.0
        elif weather == RAINBOW:
            body.hands = WIDE

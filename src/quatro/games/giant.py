"""The child is a gentle mossy giant, which takes care of a tiny valley."""

import math
import random
from typing import Dict, List, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import FakeBody
from quatro.games import giant_world
from quatro.games.giant_world import (
    BALLOON,
    BIRDS,
    BOAT,
    CENTER,
    CLOUD,
    COME,
    DELIVERED,
    DEPART,
    DONE,
    GRAB,
    MOON,
    NIGHT,
    PERCH,
    SCALE,
    SHEEP,
    SHOULDER_Y,
    STARS,
    TRAIN,
    TRAIN_WAIT,
    GiantWorld,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import giant_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import create_cloud, finish
from quatro.graphics.animation.statue_sprites import create_note
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import TOUCH
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import remember

Vector = pygame.Vector2

WIDTH, HEIGHT = 720, 1280
ARM_BALLS = 13
THING_LEVELS = 6
SHINING = (STARS, MOON, "heart", "note")
WAGON_GAP = 78
NUM_WAGONS = 4
BIRD_COLORS = (
    (240, 96, 90),
    (90, 156, 240),
    (255, 196, 70),
    (150, 120, 230),
    (110, 196, 120),
)
CLOTHES = (
    (232, 84, 90),
    (76, 126, 230),
    (250, 180, 60),
    (150, 96, 200),
    (60, 170, 150),
)
HAIR = ((92, 62, 52), (40, 36, 56), (240, 196, 100), (200, 96, 60))
VILLAGERS = (  # x, y of the feet
    (330, 1056),
    (392, 1052),
    (414, 1062),
    (310, 1066),
    (360, 1062),
    (238, 1036),
    (486, 1046),
    (560, 1012),
    (150, 1066),
    (576, 1120),
    (176, 1136),
    (396, 1130),
    (316, 1140),
    (510, 1136),
    (270, 930),
    (420, 944),
)
NUM_LANTERNS = 34
CROP_STEPS = 6
CONFETTI = ((255, 226, 120), (255, 255, 230), (150, 230, 190), (255, 170, 180))
FIRST_WINDOWS = 0.7  # Time of the day


class GiantScene(WorldScene):
    MUSIC = "music_giant"
    HINT = TOUCH
    LOADING_COLOR = (70, 160, 160)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "whoosh",
        "pop",
        "splash",
        "boing",
        "land",
        "chime_0",
        "chime_1",
        "chime_2",
        "chime_3",
        "chime_4",
    )

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.world = GiantWorld(self.duration, long=not self.short)
        remember(self, self._load_lands, self.width, self.height)
        self._load_giant()
        self._load_things()
        rng = random.Random(4)
        self.villagers = [
            [x, y, rng.randrange(len(CLOTHES)), rng.uniform(0, 7)] for x, y in VILLAGERS
        ]
        self.lanterns = [
            [
                rng.uniform(40, 680),
                rng.uniform(960, 1120),
                rng.uniform(0, 4),
                rng.uniform(80, 150),
            ]
            for _ in range(NUM_LANTERNS)
        ]
        self.floating: List[list] = []  # [name, x, y, vx, vy, age, duration]
        self.look = Vector()
        self.hop = 9.0  # Time since the giant jumped
        self.notes_time, self.melody = 0.0, 0
        self.pilot = [Vector(rest) for rest in giant_world.REST]

    def _load_lands(self) -> None:
        """One picture for each time of the day"""
        zoom = self.zoom
        size = self.width, round(sprites.SKY_HEIGHT * zoom)
        self.skies, self.lands = [], []
        land = sprites.create_land()
        for level in range(sprites.NUM_TIMES):
            time = level / (sprites.NUM_TIMES - 1)
            sky = sprites.create_sky(time)
            self.skies.append(pygame.transform.smoothscale(sky, size).convert())
            color = sprites.time_color(sprites.LIGHTS, time)
            self.lands.append(finish(sprites.tint(land, color), zoom))

    def _load_giant(self) -> None:
        body = sprites.create_body()
        heads = {
            "awake": sprites.create_head(False),
            "blink": sprites.create_head(False, blink=True),
            "happy": sprites.create_head(True),
        }
        balls = sprites.create_arm_balls()
        hands = {
            (side, closed): sprites.create_hand(side == RIGHT, closed)
            for side in (LEFT, RIGHT)
            for closed in (False, True)
        }
        cliffs = [sprites.create_cliff(side == RIGHT) for side in (LEFT, RIGHT)]
        self.big: List[Dict] = []
        for level in range(sprites.NUM_TIMES):
            color = sprites.time_color(sprites.LIGHTS, level / (sprites.NUM_TIMES - 1))

            def light(image):
                return finish(sprites.tint(image, color), self.zoom)

            images = {"body": light(body)}
            images.update({name: light(image) for name, image in heads.items()})
            images.update({key: light(image) for key, image in hands.items()})
            for index, pair in enumerate(balls):
                images["fur", index], images["edge", index] = map(light, pair)
            images["cliff", LEFT], images["cliff", RIGHT] = map(light, cliffs)
            self.big.append(images)

    def _load_things(self) -> None:
        zoom = self.zoom
        self.things = {
            BOAT: sprites.create_boat(),
            BALLOON: sprites.create_hot_balloon(),
            SHEEP: sprites.create_sheep(),
            STARS: sprites.create_star(84),
            MOON: sprites.create_moon(),
            "heart": sprites.create_heart(),
            "note": create_note((255, 236, 150)),
            "pupil": sprites.create_pupil(),
        }
        for index in range(3):
            self.things["sky cloud", index] = create_cloud(index, 170 + 40 * index)
        for index in range(NUM_WAGONS):
            self.things["wagon", index] = sprites.create_wagon(index)
        for index, color in enumerate(BIRD_COLORS):
            for flap in range(3):
                bird = sprites.create_bird(color, flap)
                self.things["bird", index, flap] = bird
        for index, color in enumerate(CLOTHES):
            for up in (False, True):
                villager = sprites.create_villager(color, HAIR[index % 4], up)
                self.things["villager", index, up] = villager
        for index in range(1, CROP_STEPS + 1):
            self.things["crops", index] = sprites.create_crops(index / CROP_STEPS)
        for index in range(4):
            self.things[CLOUD, index] = sprites.create_rain_cloud(index / 3)
        self.lit: Dict[Tuple, pygame.Surface] = {}
        self._light_things()
        self.glows = {
            name: create_glow(color, max(4, round(size * zoom))).convert()
            for name, color, size in (
                ("item", (90, 84, 50), 290),
                ("goal", (60, 70, 50), 250),
                ("star", (90, 80, 46), 190),
                ("moon", (96, 100, 110), 640),
                ("window", (110, 74, 26), 54),
                ("lantern", (120, 66, 24), 84),
            )
        }
        self.window = finish(self._create_window(), zoom)
        self.windows = sprites.window_places()
        self.lantern = finish(sprites.create_lantern(), zoom)
        self.ghosts = []
        for side in (LEFT, RIGHT):
            hand = sprites.create_hand(side == RIGHT, False)
            hand.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
            hand.fill((255, 255, 255, 130), special_flags=pygame.BLEND_RGBA_MULT)
            self.ghosts.append(finish(hand, zoom))

    @staticmethod
    def _create_window() -> pygame.Surface:
        image = pygame.Surface((10, 12), pygame.SRCALPHA)
        image.fill((255, 226, 120))
        return image

    def _light_things(self) -> None:
        """At several times of the day"""
        for level in range(THING_LEVELS):
            time = level / (THING_LEVELS - 1)
            for name, image in self.things.items():
                if name not in SHINING:
                    night = 1.0 if name[0] == "sky cloud" else 0.75
                    color = sprites.time_color(sprites.LIGHTS, night * time)
                    image = sprites.tint(image, color)
                self.lit[name, level] = finish(image, self.zoom)

    def _thing(self, *key) -> pygame.Surface:
        """In the light of this time of the day"""
        level = round(self.world.daytime * (THING_LEVELS - 1))
        return self.lit[key if len(key) > 1 else key[0], level]

    @property
    def level(self) -> int:
        return round(self.world.daytime * (sprites.NUM_TIMES - 1))

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        world = self.world
        for event in world.update(dt, self.motion, playing):
            self._handle(*event)
        self.hop += dt
        if self.motion.jumped and playing:  # The ground shakes
            self.hop = 0.0
            play_sound("land")
        self._look_around(dt)
        self._move_floating(dt)
        self.notes_time -= dt
        singing = world.kind == BIRDS and world.song > 0 and world.cheer <= 0
        if singing and self.notes_time < 0:
            self.notes_time = 0.24
            bird = random.choice(world.birds) if world.birds else None
            if bird:
                self._float("note", bird.position - (0, 30))
            self._chime()
        if (world.cheer > 0 and world.step >= 0) or world.party > 0:
            if self.notes_time < 0:
                self.notes_time = 0.16 if world.party > 0 else 0.3
                place = random.choice(VILLAGERS)
                self._float("heart", Vector(place) - (0, 40))
        if world.finished:
            self.win(3)

    def _handle(self, name: str, kind: str, position: Vector) -> None:
        zoom = self.zoom
        if name == COME:
            play_sound("whoosh" if kind in (CLOUD, BALLOON, STARS) else "sparkle")
        elif name == GRAB:
            play_sound("pop")
            self._burst(position, 10, 240)
        elif name == DELIVERED:
            play_sound("splash" if kind == BOAT else "magic")
            self._chime()
            self._burst(position, 22, 380)
            if kind == BOAT:
                splash = Vector(180, 876) * zoom
                self.particles.burst(
                    splash, [(190, 236, 250)], 30, 420 * zoom, 9 * zoom, 0.9
                )
        elif name == PERCH:
            self._chime()
        elif name == DEPART:
            play_sound("boing")
        elif name == DONE:
            play_sound("sparkle")
        elif name == NIGHT:
            play_sound("shimmer_win")
            self._burst(Vector(CENTER, 180), 60, 700)

    def _chime(self) -> None:
        play_sound(f"chime_{(0, 2, 4, 3, 1)[self.melody % 5]}")
        self.melody += 1

    def _burst(self, position: Vector, count: int, speed: float) -> None:
        zoom = self.zoom
        place = position.x * zoom, position.y * zoom
        self.particles.burst(place, CONFETTI, count, speed * zoom, 8 * zoom, 1.0)

    def _float(self, name: str, position: Vector) -> None:
        speed = random.uniform(-30, 30), random.uniform(-130, -80)
        if len(self.floating) < 30:
            self.floating.append([name, *position, *speed, 0.0, 1.7])

    def _move_floating(self, dt: float) -> None:
        for thing in self.floating:
            thing[1] += (thing[3] + 26 * math.sin(4 * thing[5] + thing[3])) * dt
            thing[2] += thing[4] * dt
            thing[5] += dt
        self.floating = [thing for thing in self.floating if thing[5] < thing[6]]

    def _look_around(self, dt: float) -> None:
        """The eyes follow what matters"""
        world = self.world
        waiting = [item.position for item in world.items if item.done < 0]
        target = Vector(CENTER, 900)
        if waiting:
            target = waiting[0]
        elif world.kind == BIRDS and world.birds:
            target = world.birds[0].position
        elif world.train is not None:
            target = Vector(world.train, 560)
        move = (target - world.giant.head - (0, 44)) / 26
        if move.length() > 9:
            move.scale_to_length(9)
        self.look += (move - self.look) * min(6 * dt, 1)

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
        world = self.world
        self.images = self.big[self.level]
        self.screen.blit(self.skies[self.level], (0, 0))
        self._draw_sky()
        giant = world.giant
        breath = 3 * math.sin(1.9 * self.time)
        body = self.images["body"]
        zoom = self.zoom
        x = (CENTER + giant.x) * zoom - body.get_width() / 2
        self.screen.blit(body, (x, (490 + giant.sink + breath) * zoom))
        self._draw_cliffs()
        self._draw_markers()
        bridging = giant.bridge > 0.1 or world.kind == TRAIN
        self._draw_arms()
        if bridging:
            self._draw_hands()
        self._draw_train()
        self._draw_head(breath)
        self._draw_items((CLOUD, MOON), world.items)
        self.screen.blit(self.lands[self.level], (0, sprites.LAND_TOP * zoom))
        self._draw_village()
        if not bridging:
            self._draw_hands()
        self._draw_items((BOAT, SHEEP, BALLOON, STARS), world.items)
        self._draw_birds()
        self._draw_lanterns()
        for name, x, y, _, _, age, _ in self.floating:
            self._blit(self._thing(name), x, y)

    def _draw_sky(self) -> None:
        for index in range(3):
            x = (210 * index + (9 + 4 * index) * self.time) % 960 - 120
            self._blit(self._thing("sky cloud", index), x, 130 + 90 * index)
        self._draw_items((STARS, MOON), self.world.kept)

    def _draw_cliffs(self) -> None:
        for side in (LEFT, RIGHT):
            image = self.images["cliff", side]
            x = 0 if side == LEFT else self.width - image.get_width()
            top = (sprites.CLIFF_TOP - 10) * self.zoom
            self.screen.blit(image, (x, top))

    def _draw_markers(self) -> None:
        """Where to go: bright hands, or a path of lights"""
        world = self.world
        if not world.active:
            return
        pulse = 0.5 + 0.5 * math.sin(5 * self.time)
        if world.kind in (BIRDS, TRAIN):
            if world.kind == TRAIN and world.train > TRAIN_WAIT:
                return
            for side in (LEFT, RIGHT):
                place = giant_world.BRIDGE[side]
                if world.giant.hands[side].distance_to(place) > 130:
                    self._glow("goal", *place)
                    self._blit(self.ghosts[side], place.x, place.y - 6 * pulse)

    def _draw_path(self, item) -> None:
        zoom = self.zoom
        if item.hands:
            self._glow("goal", *item.goal)
        move = item.goal - item.position
        count = int(move.length() / 42)
        for step in range(1, count):
            ratio = (step + self.time * 1.6 % 1) / count
            place = item.position + move * ratio
            place.y -= 0.16 * move.length() * math.sin(math.pi * ratio)
            radius = (4.5 + 3 * math.sin(math.pi * ratio)) * zoom
            pygame.draw.circle(self.screen, (255, 250, 214), place * zoom, radius)

    def _draw_arms(self) -> None:
        giant = self.world.giant
        places = []
        for side in (LEFT, RIGHT):
            for index in range(ARM_BALLS):
                ratio = index / (ARM_BALLS - 1)
                ball = round(ratio * (sprites.NUM_BALLS - 1))
                places.append((ball, giant.arm_point(side, ratio)))
        for layer in ("edge", "fur"):
            for ball, place in places:
                self._blit(self.images[layer, ball], *place)

    def _draw_hands(self) -> None:
        world = self.world
        busy = [side for item in world.items for side in item.hands]
        for side in (LEFT, RIGHT):
            closed = side in busy and world.kind != CLOUD
            self._blit(self.images[side, closed], *world.giant.hands[side])

    def _draw_head(self, breath: float) -> None:
        world = self.world
        x, y = world.giant.head + (0, 1.4 * breath)
        rolling = world.train is not None and world.train > TRAIN_WAIT
        if (world.cheer > 0 and world.step >= 0) or world.party > 0 or rolling:
            mood = "happy"
        else:
            mood = "blink" if self.time % 3.4 < 0.14 else "awake"
        self._blit(self.images[mood], x, y)
        if mood == "awake":
            for side in (-1, 1):
                eye = Vector(x + side * sprites.EYES[0], y + sprites.EYES[1])
                self._blit(self._thing("pupil"), *(eye + self.look))

    def _draw_train(self) -> None:
        world = self.world
        if world.train is None:
            return
        for index in range(NUM_WAGONS - 1, -1, -1):
            x = world.train - WAGON_GAP * index
            if -60 < x < WIDTH + 60:
                shake = 1.5 * math.sin(24 * self.time + index)
                self._blit(self._thing("wagon", index), x, world.rail(x) + shake)

    def _draw_items(self, kinds, items) -> None:
        world, time = self.world, self.time
        for index, item in enumerate(items):
            if item.kind not in kinds:
                continue
            x, y = item.position
            waiting = item.done < 0 and world.active
            if waiting:
                self._draw_path(item)
                if not item.hands:
                    self._glow("item", x, y)
                    y -= 7 * abs(math.sin(4 * time + index))
            if item.kind == CLOUD:
                dark = min(max(item.done, 0), 0.99)
                if world.rain <= 0 and item.done > 1:  # White again, it goes away
                    dark = min(max(0.99 - 0.5 * (item.done - 6), 0), 0.99)
                    x += 40 * max(item.done - 6, 0) ** 1.6
                self._blit(self._thing(CLOUD, int(dark * 4)), x, y)
                continue
            if item.kind == BOAT and item.done > giant_world.FLY_TIME:
                x += 54 * math.sin(0.35 * (item.done - giant_world.FLY_TIME))
                y += 2.5 * math.sin(2.4 * time)
            elif item.kind == BALLOON:
                y += 9 * math.sin(1.5 * time) if item.done < 0 else 0
                if world.party > 1:
                    y -= 46 * (world.party - 1)
            elif item.kind in (STARS, MOON):
                name = "star" if item.kind == STARS else "moon"
                if item.kind == STARS or item.done >= 0:
                    self._glow(name, x, y)
            self._blit(self._thing(item.kind), x, y)

    def _draw_rain(self, x: float, y: float) -> None:
        zoom = self.zoom
        fall = Vector(-5, 26) * zoom
        for index in range(44):
            left = x - 100 + (index * 73) % 200
            ratio = (self.time * 1.5 + index * 0.377) % 1
            start = Vector(left, y + 56 + ratio * 490) * zoom
            pygame.draw.line(
                self.screen,
                (214, 238, 255),
                start,
                start + fall,
                max(1, round(4 * zoom)),
            )

    def _draw_village(self) -> None:
        world = self.world
        if world.growth > 0:
            step = max(1, round(world.growth * CROP_STEPS))
            self._blit(self._thing("crops", step), *sprites.FIELD)
        self._draw_items((BOAT, SHEEP, BALLOON), world.kept)
        for item in world.kept:
            if item.kind == CLOUD and (world.rain > 0 or item.done < 12):
                self._draw_items((CLOUD,), [item])
        for item in world.items + world.kept:
            if item.kind == CLOUD and world.rain > 0:
                self._draw_rain(*item.position)
        for index in range(self._count_windows()):
            self._glow("window", *self.windows[index])
            self._blit(self.window, *self.windows[index])
        happy = (world.cheer > 0 and world.step >= 0) or world.party > 0
        for index, (x, y, color, phase) in enumerate(self.villagers):
            jump = 0.0
            if happy:
                jump = 15 * abs(math.sin(6 * self.time + phase))
            elif self.hop < 0.9:
                jump = 46 * math.sin(math.pi * self.hop / 0.9)
            else:
                x += 9 * math.sin(0.7 * self.time + phase)
            up = happy or (self.time + phase) % 5 < 1.6
            self._blit(self._thing("villager", color, up), x, y - 20 - jump)

    def _count_windows(self) -> int:
        """Some of them when the night comes, then all of them"""
        world = self.world
        if world.party > 0:
            ratio = 0.3 + world.party / 2.2
        else:
            ratio = 0.3 * (world.daytime - FIRST_WINDOWS) / (1 - FIRST_WINDOWS)
        return round(min(max(ratio, 0), 1) * len(self.windows))

    def _draw_birds(self) -> None:
        world = self.world
        for index, bird in enumerate(world.birds):
            flap, lift = 1 + int(self.time * 9 + index) % 2, 0.0
            if bird.perched:
                flap = 0
                lift = 7 * abs(math.sin(7 * self.time + index)) * (world.song > 0)
            image = self._thing("bird", index, flap)
            self._blit(image, bird.position.x, bird.position.y - lift)

    def _draw_lanterns(self) -> None:
        party = self.world.party
        if party <= 0:
            return
        for x, y, delay, speed in self.lanterns:
            age = party - 0.6 - delay
            if age > 0:
                x += 22 * math.sin(0.9 * age + x)
                y -= speed * age
                self._glow("lantern", x, y)
                self._blit(self.lantern, x, y)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        giant = self.world.giant
        for side, wish in enumerate(self.world.wishes()):
            goal = Vector(giant_world.REST[side]) if wish is None else wish
            if self.world.party > 0:  # It waves
                swing = 60 * math.sin(5 * self.time)
                goal = Vector(150 + swing if side == LEFT else 570 + swing, 330)
            move = goal - self.pilot[side]
            if move.length() > 15:
                move.scale_to_length(15)
            self.pilot[side] += move
        body.side = 0.25 * math.sin(0.6 * self.time)
        body.hands = tuple(
            (
                (hand.x - CENTER - giant.x) / SCALE[0],
                (hand.y - SHOULDER_Y - giant.sink) / SCALE[1],
            )
            for hand in self.pilot
        )

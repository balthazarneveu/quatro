"""A small dinosaur runs in the jungle, and the hills are giants who take it above the trees"""

import math
import random
from typing import List, Sequence

import pygame

from quatro.control.camera.fake import UP, FakeBody
from quatro.games import dino_world as world
from quatro.games.dino_world import Trek, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import dino_sprites as sprites
from quatro.graphics.animation.dino_sprites import MIST, PHASES
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, CROUCH_JUMP, RUN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
GROUND = 1030  # Feet of the child, on a screen of 1280 lines
PLAYER_X = 190
TOP_X, TOP_Y = 300, 700  # Feet of the child above the trees
CLIMB = 2200  # Height of the trees, in pixels
STRIP = 960  # Width of the images which are repeated
GREEN, DARK_GREEN = (74, 156, 88), (18, 62, 60)
GIANT_X = (-10, 250, 610)  # Middle of the hills on the screen, when they get up
GIANT_WIDTHS = (370, 560, 310)
GIANT_FARS = (0.3, 0.16, 0.45)
GIANT_NECKS = (1.1, 1.0, 1.95)  # Length
GIANT_SIDES = (1, 1, -1)  # Where they look
HILL_SPACING = 340
SINGERS = (  # x, y of the head, width of the head, in the mist, direction
    (585, 560, 190, 0.1, -1),
    (110, 480, 130, 0.3, 1),
    (430, 470, 96, 0.42, -1),
    (640, 400, 76, 0.52, -1),
)
FRIEND_PLACES = ((-96, -44, 0.8), (118, -58, 0.74), (250, -50, 0.78), (28, -84, 0.66))
CHIMES = ("chime_0", "chime_2", "chime_3", "chime_4")
DRAGONFLIES = ((90, 206, 220), (250, 150, 90), (236, 110, 160))


def along(points: Sequence, count: int) -> List[tuple]:
    """Smooth curve (Bezier) with 4 points"""
    a, b, c, d = (Vector(point) for point in points)
    curve = []
    for index in range(count + 1):
        t = index / count
        s = 1 - t
        point = a * s**3 + b * 3 * s * s * t + c * 3 * s * t * t + d * t**3
        curve.append((point.x, point.y))
    return curve


class DinoScene(WorldScene):
    MUSIC = "music_dino"
    HINT = RUN  # Somebody running
    HINT_Y = 0.915  # Below the path
    SOUNDS = (
        "boing",
        "combo",
        "gallop",
        "land",
        "lion_growl",
        "magic",
        "pop",
        "splash",
        "sparkle",
        "whoosh",
        "whistle",
        "shimmer_win",
        *CHIMES,
    )

    def load(self) -> None:
        self.trek = Trek(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.phase = self.still_time = 0.0
        self.wake_wait = self.roar_wait = 0.0
        self.clearing = math.inf  # No more trees from there: the giants can be seen
        self.hill_position = self.last_lift = 0.0
        self.arms_were_up = False
        self.shake = 0.0
        self.dust: List[list] = []  # x, y, vx, vy, life, size, color
        self.dragonflies: List[list] = []  # x, y, vx, vy, color
        self.waves: List[list] = []  # x, y, age, color: the voice of the giants
        self._load_dinos()
        self._load_jungle()
        self._load_giants()
        self._load_valley()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _load_dinos(self) -> None:
        self.runs, self.poses = [], []
        for kind in range(len(sprites.SKINS)):
            size = 0.84 if kind == 0 else FRIEND_PLACES[kind - 1][2]
            images = [sprites.create_dino(kind, i / PHASES) for i in range(PHASES)]
            self.runs.append([self._scale(image, size) for image in images])
            poses = [
                sprites.create_dino(kind, 0, p) for p in (sprites.LEAP, sprites.ROAR)
            ]
            self.poses.append([self._scale(image, size) for image in poses])
        self.small_friends = [
            self._scale(sprites.create_dino(kind, 0, sprites.ROAR), size)
            for kind, size in zip((1, 2, 3, 4), (0.5, 0.36, 0.27, 0.22))
        ]
        self.feet = 1 - sprites.DINO_FEET / sprites.DINO_SIZE[1]

    def _load_jungle(self) -> None:
        zoom = self.zoom
        self.sky = sprites.create_jungle_sky(self.width, self.height)
        far = mix(GREEN, MIST, 0.62), mix((170, 220, 130), MIST, 0.55)
        near = mix(GREEN, MIST, 0.25), mix((176, 224, 120), MIST, 0.25)
        self.strips = [
            self._scale(sprites.create_tree_strip(STRIP, 330, *far, 1)),
            self._scale(sprites.create_tree_strip(STRIP, 210, *near, 2)),
        ]
        self.ground = scaled(sprites.create_ground(STRIP, 330), zoom).convert()
        trunk, green = (116, 88, 70), (62, 142, 84)
        self.plants = [
            self._scale(sprites.create_palm(620, trunk, green, 2)),
            self._scale(sprites.create_big_trunk(150, 1060, (104, 82, 70), green, 1)),
            self._scale(sprites.create_palm(480, trunk, (88, 168, 84), 5)),
            self._scale(sprites.create_palm(700, trunk, (58, 134, 90), 9)),
        ]
        self.ferns = [
            [
                self._scale(sprites.create_fern(size, green, seed, shake))
                for shake in (-1, 0, 1)
            ]
            for size, green, seed in (
                (120, (84, 168, 82), 1),
                (150, (62, 150, 94), 2),
                (105, (120, 184, 76), 3),
            )
        ]
        self.front = [
            [
                self._scale(sprites.create_fern(270, (20, 74, 66), seed, s))
                for s in (-1, 0, 1)
            ]
            for seed in (4, 5)
        ]
        self.flowers = [
            self._scale(sprites.create_flower(color, 46))
            for color in ((250, 120, 150), (255, 190, 90), (196, 140, 240))
        ]
        self.log = self._scale(sprites.create_log())
        self.stream = self._scale(sprites.create_stream(210, 104))
        colors = (16, 56, 56), (44, 118, 78)
        self.roof = self._scale(
            sprites.create_leaves(STRIP, 210, colors, 3, False, True)
        )
        colors = (20, 66, 62), (70, 150, 84)
        self.fringe = compress(pygame.transform.flip(self.roof, False, True))
        self.leaves = scaled(sprites.create_leaves(720, 900, colors, 4), zoom).convert()
        self.flies = [
            [self._scale(sprites.create_dragonfly(up, color)) for up in (True, False)]
            for color in DRAGONFLIES
        ]

    def _load_giants(self) -> None:
        self.giants = []
        for width, far, side in zip(GIANT_WIDTHS, GIANT_FARS, GIANT_SIDES):
            body = self._scale(sprites.create_giant_body(width, far, width))
            legs = []
            for back in (True, False):
                size = 0.17 * width
                image = sprites.create_giant_leg(
                    int(size), int(0.62 * width), far, back
                )
                legs.append(
                    [
                        compress(pygame.transform.rotozoom(image, angle, self.zoom))
                        for angle in range(-12, 13, 4)
                    ]
                )
            heads = [
                sprites.create_giant_head(int(0.34 * width), far, mood)
                for mood in range(3)
            ]
            if side < 0:
                heads = [pygame.transform.flip(head, True, False) for head in heads]
            heads = [self._scale(head) for head in heads]
            self.giants.append((body, legs, heads, sprites.giant_colors(far)))
        self.big_heads = [
            self._scale(sprites.create_giant_head(470, 0.0, mood)) for mood in (1, 2)
        ]

    def _load_valley(self) -> None:
        self.valley = sprites.create_valley(self.width, self.height)
        colors = ((96, 150, 124), (226, 208, 130)), ((62, 126, 106), (206, 204, 110))
        colors += (((44, 112, 98), (186, 212, 110)),)
        self.canopies = [
            self._scale(sprites.create_canopy(STRIP, height, *color, seed))
            for seed, (height, color) in enumerate(zip((150, 210, 290), colors))
        ]
        self.mist = self._scale(sprites.create_mist(STRIP, 170, (255, 226, 206)))
        self.singers = []
        for _, _, width, far, direction in SINGERS:
            heads = []
            for mood in (1, 2):
                image = sprites.create_giant_head(width, far, mood)
                if direction < 0:
                    image = pygame.transform.flip(image, True, False)
                heads.append(self._scale(image))
            self.singers.append((heads, sprites.giant_colors(far)))
        self.gliders = [
            [self._scale(sprites.create_glider(phase / 8), size) for phase in range(8)]
            for size in (0.75, 0.48)
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        trek, motion = self.trek, self.motion
        called = motion.arms_up and not self.arms_were_up
        self.arms_were_up = motion.arms_up
        before = trek.position
        for event, detail in trek.update(
            dt, motion.running, motion.jumped and not called, called, playing
        ):
            self._handle(event, detail)
        moved = trek.position - before
        if trek.progress > world.WAKE - 0.05 and self.clearing == math.inf:
            self.clearing = 0.62 * trek.position + 800
        self.phase = (self.phase + moved / 150) % 1
        self.shake = max(0.0, self.shake - dt)
        self._move_small_things(dt, moved)
        self.score = trek.fruits + trek.songs + len(trek.friends)
        if playing:
            self._help(dt)
            if trek.progress >= 1:
                self.win()

    def _help(self, dt: float) -> None:
        trek, motion = self.trek, self.motion
        self.still_time = 0.0 if motion.running > 0.2 else self.still_time + dt
        self.wake_wait -= dt
        self.roar_wait -= dt
        if trek.progress > 0.95:
            return
        if trek.progress > world.WAKE and trek.wake_time is None:
            if self.wake_wait <= 0:
                self.wake_wait = 9.0
                self.show_hint(ARMS_UP)
        elif trek.above:
            if self.roar_wait <= 0:
                self.roar_wait = 8.0
                if trek.songs < 2 * world.NUM_SINGERS:
                    self.show_hint(ARMS_UP)
        elif self.still_time > 7 and trek.progress < world.LANDING[0]:
            self.still_time = 0.0
            self.show_hint(RUN)
        elif (
            trek.progress < world.LAST_OBSTACLE
            and trek.leaps == 0
            and trek.hops in (1, 3)
            and self.wake_wait <= 0
        ):
            self.wake_wait = 5.0
            self.show_hint(CROUCH_JUMP)

    def _handle(self, event: str, detail) -> None:
        zoom, trek = self.zoom, self.trek
        x, y = self._place_player()
        if event in (world.LEAPT, world.HOPPED):
            play_sound("boing" if event == world.LEAPT else "pop")
            if event == world.LEAPT and detail is not None:
                play_sound(random.choice(CHIMES))
                for _ in range(16):
                    self.sparkles.add(x + 90 * zoom, y - 210 * zoom, 320)
            if event == world.HOPPED and detail.kind == world.STREAM:
                play_sound("splash")
        elif event == world.LANDED:
            play_sound("land")
            self._raise_dust(x, y, 9 if detail else 5)
            self._startle(x + 150 * zoom, 3)
        elif event == world.FRIEND:
            play_sound("combo")
        elif event == world.ROARED:
            play_sound("lion_growl")
            self.waves.append([x + 90 * zoom, y - 120 * zoom, 0.0, (255, 246, 200)])
            if not trek.boarded:
                self._startle(x + 200 * zoom, 5)
        elif event == world.RISING:
            play_sound("magic")
            self.shake = 1.6
            for _ in range(8):
                self._startle(random.uniform(0.2, 1.0) * self.width, 1)
        elif event == world.HEAD_DOWN:
            play_sound("whoosh")
        elif event == world.BOARD:
            play_sound("sparkle")
            self._raise_dust(x + 90 * zoom, y, 14)
        elif event == world.ABOVE:
            play_sound("magic")
            play_sound("combo")
            self.roar_wait = 1.5
        elif event == world.ANSWER:
            play_sound(CHIMES[detail])
            x, y = self._place_singer(detail)
            direction = SINGERS[detail][4]
            size = SINGERS[detail][2]
            self.waves.append(
                [x + 0.5 * direction * size * zoom, y, 0.0, (255, 250, 214)]
            )
            for _ in range(7):
                self.sparkles.add(x, y - 30 * zoom, 260)
        elif event == world.CHORUS:
            play_sound("lion_growl")
            play_sound("shimmer_win")

    def _raise_dust(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            velocity = random.uniform(-160, 90), random.uniform(-120, -10)
            size = random.uniform(5, 13) * self.zoom
            color = random.choice(((240, 212, 160), (226, 188, 130), (196, 220, 130)))
            place = x + random.uniform(-40, 40) * self.zoom, y
            self.dust.append([*place, *velocity, 0.6, size, color])

    def _startle(self, x: float, count: int) -> None:
        """Dragonflies go out of the ferns"""
        for _ in range(count):
            if len(self.dragonflies) < 8:
                place = x + random.uniform(-70, 70) * self.zoom
                y = (GROUND - random.uniform(10, 70)) * self.zoom
                velocity = random.uniform(-30, 130), random.uniform(-230, -110)
                color = random.randrange(len(DRAGONFLIES))
                self.dragonflies.append([place, y, *velocity, color])

    def _move_small_things(self, dt: float, moved: float) -> None:
        zoom, trek = self.zoom, self.trek
        running = trek.vigor > 0.45 and not trek.boarded
        if running and random.random() < 1.6 * trek.vigor * dt:
            self._startle(random.uniform(0.5, 1.0) * self.width, 1)
        if running and trek.jump is None and random.random() < 14 * dt:
            x, y = self._place_player()
            self._raise_dust(x - 50 * zoom, y, 1)
        down = CLIMB * trek.lift - CLIMB * self.last_lift
        self.last_lift = trek.lift
        scroll = 0 if trek.boarded else moved
        for item in self.dust:
            item[0] += (item[2] * dt - scroll) * zoom
            item[1] += (item[3] * dt + down) * zoom
            item[4] -= dt
        self.dust = [item for item in self.dust if item[4] > 0]
        for fly in self.dragonflies:
            fly[2] += (random.uniform(-1500, 1500) - 0.5 * fly[2]) * dt
            fly[3] += (random.uniform(-1500, 1400) - 0.8 * fly[3]) * dt
            fly[0] += (fly[2] * dt - 0.6 * scroll) * zoom
            fly[1] += (fly[3] * dt + down) * zoom
        self.dragonflies = [
            fly
            for fly in self.dragonflies
            if -60 < fly[0] < self.width + 200 and -60 < fly[1] < self.height
        ]
        for wave in self.waves:
            wave[2] += dt
        self.waves = [wave for wave in self.waves if wave[2] < 0.9]
        self.sparkles.update(dt)

    # Places on the screen

    def _place_player(self) -> Vector:
        """Feet of the child"""
        trek = self.trek
        lift = ease(trek.lift, 0.0, 1.0)
        slide = ease(trek.head_down, 0.55, 1.0)
        on_head = (96 * slide + 90 * math.sin(math.pi * slide)) * (1 - lift)
        x = PLAYER_X + (TOP_X - PLAYER_X) * max(lift, 0.5 * slide)
        y = GROUND + (TOP_Y - GROUND) * lift - on_head
        if trek.boarded:
            y += 9 * math.sin(1.7 * self.time)
        return Vector(x, y - trek.height) * self.zoom

    def _place_singer(self, index: int) -> Vector:
        x, y, size, _, _ = SINGERS[index]
        sing = min(1.0, 2.5 * self.trek.answers[index])
        time = self.time + 1.7 * index
        x += (0.1 * math.sin(0.8 * time)) * size
        y += (0.09 * math.sin(1.3 * time) - 0.5 * sing) * size
        hidden = 700 * (1 - ease(self.trek.lift, 0.9, 1.0)) * size / 190
        return Vector(x, y + hidden + self._valley_shift()) * self.zoom

    def _valley_shift(self) -> float:
        """The valley comes from above, slowly: it is far away"""
        return -0.16 * CLIMB * (1 - self.trek.lift)

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 1.0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5), in pixels of the screen"""
        width, height = image.get_size()
        self.screen.blit(image, (x - width / 2, y - anchor * height))

    def _repeat(self, image, shift: float, y: float) -> None:
        """Fills the width. shift, y: for 1280 lines. y: top"""
        y = y * self.zoom
        if y >= self.height or y + image.get_height() <= 0:
            return
        x = -(shift * self.zoom % image.get_width())
        while x < self.width:
            self.screen.blit(image, (x, y))
            x += image.get_width()

    def draw_world(self) -> None:
        down = CLIMB * self.trek.lift
        if down < 1280:
            self._draw_jungle(down)
        if 40 < down < CLIMB:
            self._draw_leaves(down)
        if down > CLIMB - 1280:
            self._draw_above(down - CLIMB)
        if down < 1280:
            self._draw_front(down)
        if self.trek.head_down > 0:
            self._draw_large_head()
        self._draw_player()
        self._draw_small_things()

    def _draw_jungle(self, down: float) -> None:
        trek = self.trek
        self.screen.blit(self.sky, (0, 0))
        position = trek.position
        self._repeat(self.strips[0], 0.1 * position, 560 + 0.35 * down)
        for index in (0, 2, 1):
            self._draw_giant(index, down)
        self._repeat(self.strips[1], 0.3 * position, 760 + 0.7 * down)
        self._draw_plants(down)
        self._repeat(self.ground, position, 950 + down)
        self._draw_path(down)

    def _draw_giant(self, index: int, down: float) -> None:
        """A hill... which gets up, with a neck and a head"""
        trek, zoom = self.trek, self.zoom
        body, legs, heads, colors = self.giants[index]
        width = GIANT_WIDTHS[index]
        rise = trek.rise(index)
        x = self._place_hill(index)
        breath = 4 * math.sin(1.1 * self.time + index)
        base = 905 + 0.45 * down  # Of the feet
        walk = 0.55 * self.time + 0.3 * index
        length = 0.5 * width
        up = length * rise + 5 * math.sin(4 * math.pi * walk) * rise
        x *= zoom
        if not -0.9 * width * zoom < x < self.width + 0.9 * width * zoom:
            return
        y = (base + 30 - up + breath * (1 - rise)) * zoom
        if rise > 0.02:
            for row, back in enumerate((True, False)):
                for side in (-1, 1):
                    step = math.sin(math.tau * (walk + 0.25 * side + 0.5 * row))
                    image = legs[row][round(3 + 2.6 * step * rise)]
                    place = x + (0.25 * side + (0.05 if back else 0)) * width * zoom
                    self._blit(image, place, y - 0.14 * width * zoom, 0.5)
            self._draw_giant_tail(x, y, index, rise, colors)
        self._draw_giant_neck(index, x, y, rise, heads, colors)
        self._blit(body, x, y)

    def _place_hill(self, index: int) -> float:
        """The hills go by, then the giants walk with us"""
        trek = self.trek
        if trek.wake_time is None:
            self.hill_position = trek.position
        period = HILL_SPACING * world.NUM_GIANTS
        x = HILL_SPACING * index - 0.16 * self.hill_position
        x = (x + 300) % period - 300
        return x + (GIANT_X[index] - x) * ease(trek.rise(index), 0.2, 1.0)

    def _draw_giant_tail(self, x, y, giant, rise, colors) -> None:
        zoom = self.zoom * GIANT_WIDTHS[giant]
        side = GIANT_SIDES[giant] * zoom
        swing = 0.05 * math.sin(1.5 * self.time + giant)
        points = along(
            (
                (x - 0.4 * side, y - 0.2 * zoom),
                (x - 0.62 * side, y - 0.16 * zoom),
                (x - 0.78 * side, y + (0.1 + swing) * zoom),
                (x - 1.0 * side, y + (0.05 + 2 * swing) * zoom),
            ),
            20,
        )
        for index, point in enumerate(points):
            size = (0.085 - 0.0036 * index) * zoom * rise
            pygame.draw.circle(self.screen, colors[0], point, size)

    def _draw_giant_neck(self, index, x, y, rise, heads, colors) -> None:
        """Hidden behind the trees, then high in the air"""
        zoom = self.zoom * GIANT_WIDTHS[index]
        time = self.time + 2 * index
        roar = self.trek.roar > 0 and rise > 0.9
        high = rise * (GIANT_NECKS[index] + 0.14 * roar)
        sway = 0.035 * math.sin(0.9 * time)
        side = GIANT_SIDES[index] * zoom
        head = Vector(
            x + (0.78 - 0.1 * rise + sway) * side,
            y - (0.04 + 0.88 * high + 0.03 * math.sin(1.3 * time)) * zoom,
        )
        points = along(
            (
                (x + 0.3 * side, y - 0.2 * zoom),
                (x + 0.56 * side, y - (0.12 + 0.18 * rise) * zoom),
                (x + (0.56 - 0.1 * rise) * side, head.y + 0.25 * zoom * high),
                head - Vector(0.05 * side, 0),
            ),
            40,
        )
        self._draw_neck(points, 0.125 * zoom, 0.055 * zoom, colors)
        mood = 2 if roar else (1 if rise > 0.5 else 0)
        self._blit(heads[mood], head.x + 0.05 * side, head.y, 0.5)

    def _draw_neck(self, points, start: float, end: float, colors) -> None:
        """Large round neck: shade, then skin, then light"""
        count = len(points) - 1
        sizes = [start + (end - start) * i / count for i in range(count + 1)]
        for shift, ratio, color in (
            (0.0, 1.0, colors[2]),
            (-0.14, 0.88, colors[0]),
            (-0.5, 0.3, mix(colors[0], colors[1], 0.6)),
        ):
            for (x, y), size in zip(points, sizes):
                place = x + shift * size, y + 0.3 * shift * size
                pygame.draw.circle(self.screen, color, place, ratio * size)

    def _draw_plants(self, down: float) -> None:
        """Trees between the giants and the path"""
        zoom = self.zoom
        shift = 0.62 * self.trek.position
        for index in range(int((shift - 400) // 330), int((shift + 1100) // 330) + 1):
            place = 330 * index + 90 * math.sin(7 * index) + 240
            if place > self.clearing:
                break
            x = (place - shift) * zoom
            image = self.plants[(index * 7 + index // 3) % len(self.plants)]
            half = image.get_width() / 2
            if -half < x < self.width + half:
                self._blit(image, x, (972 + 0.9 * down) * zoom)

    def _frame(self, index: int, x: float) -> int:
        """Of a fern: still, or shaken by the herd"""
        power = self.trek.vigor + min(self.shake, 1.0)
        near = max(0.0, 1 - abs(x / self.zoom - PLAYER_X) / 420)
        wave = math.sin((6 + 9 * power) * self.time + index)
        return 1 + round(wave * min(1.0, 0.45 + power * near))

    def _draw_path(self, down: float) -> None:
        trek, zoom = self.trek, self.zoom
        position = trek.position
        for index in range(
            int((position - 300) // 170), int((position + 800) // 170) + 1
        ):
            x = (170 * index + 50 * math.sin(5 * index) - position + PLAYER_X) * zoom
            images = self.ferns[index * 5 % 3]
            self._blit(images[self._frame(index, x)], x, (985 + down) * zoom)
            if index % 3 == 0:
                flower = self.flowers[index // 3 % 3]
                self._blit(flower, x + 80 * zoom, (985 + down) * zoom)
        for obstacle in trek.obstacles:
            x = (obstacle.position - position + PLAYER_X + 40) * zoom
            if obstacle.kind == world.STREAM:
                self._blit(self.stream, x, (988 + down) * zoom, 0)
            else:
                self._blit(self.log, x, (1052 + down) * zoom)
            if obstacle.fruits:
                self._draw_fruits(x, (GROUND - 270 + down) * zoom)
        self._draw_friends(down)

    def _draw_fruits(self, x: float, y: float) -> None:
        for index, (dx, dy) in enumerate(((-34, 12), (0, -4), (34, 12))):
            y_now = y + (dy + 7 * math.sin(3 * self.time + index)) * self.zoom
            center = x + dx * self.zoom, y_now
            for color, size in (
                ((250, 250, 220), 20),
                ((255, 122, 110), 16),
                ((255, 190, 160), 6),
            ):
                shift = -5 * self.zoom if size == 6 else 0
                place = center[0] + shift, center[1] + shift
                pygame.draw.circle(self.screen, color, place, size * self.zoom)

    def _draw_friends(self, down: float) -> None:
        trek, zoom = self.trek, self.zoom
        for index in (3, 1, 2, 0):
            if index >= len(trek.friends):
                continue
            kind = index + 1
            age = trek.time - trek.friends[index]
            dx, dy, _ = FRIEND_PLACES[index]
            x = PLAYER_X + dx - 420 * (1 - ease(age, 0, 1.8))
            x += 20 * math.sin(0.7 * self.time + 2 * index)
            y = GROUND + dy + down
            hop = max(0.0, math.sin(1.1 * self.time + 1.6 * index) - 0.85)
            y -= 330 * hop
            if trek.roar > 0.3 or trek.boarded:  # They wave us goodbye
                image = self.poses[kind][1]
            else:
                phase = int((self.phase + 0.23 * index) * PHASES) % PHASES
                image = self.runs[kind][phase]
            self._blit(image, x * zoom, (y * zoom) + self.feet * image.get_height())

    def _draw_player(self) -> None:
        trek = self.trek
        x, y = self._place_player()
        if trek.roar > 0 or self.over:
            image = self.poses[0][1]
        elif trek.jump is not None:
            image = self.poses[0][0]
        else:
            image = self.runs[0][int(self.phase * PHASES) % PHASES]
        self._blit(image, x, y + self.feet * image.get_height())

    def _draw_large_head(self) -> None:
        """The child stands on it"""
        trek, zoom = self.trek, self.zoom
        place = self._place_player() + (0, trek.height * zoom)
        down = trek.head_down
        fall, slide = 1 - ease(down, 0.0, 0.7), 1 - ease(down, 0.55, 1.0)
        head = Vector(place.x + (60 + 330 * slide) * zoom, place.y + 100 * zoom)
        if down < 1:
            head.y = (GROUND + 4 - 760 * fall) * zoom
        sway = 20 * math.sin(0.8 * self.time) * zoom
        # The neck comes from the top of the screen, then from below
        high = (
            (head.x - 420 * zoom, -300 * zoom),
            (head.x - 440 * zoom, 0.5 * (head.y - 300 * zoom)),
            (head.x - 330 * zoom, head.y + 20 * zoom),
            (head.x - 110 * zoom, head.y + 18 * zoom),
        )
        low = (
            (head.x - 140 * zoom, head.y + 920 * zoom),
            (head.x - 190 * zoom + sway, head.y + 440 * zoom),
            (head.x - 240 * zoom, head.y + 190 * zoom),
            high[3],
        )
        turn = ease(trek.lift, 0.02, 0.45)
        points = along([Vector(a).lerp(b, turn) for a, b in zip(high, low)], 70)
        self._draw_neck(points, 112 * zoom, 80 * zoom, sprites.giant_colors(0.0))
        singing = trek.roar > 0 or self.over
        self._blit(self.big_heads[singing], head.x, head.y, 0.5)

    def _draw_leaves(self, down: float) -> None:
        """Through the top of the trees"""
        top = (1.1 * down - 40) * self.zoom  # Hidden by the roof
        end = (down - CLIMB + 1120) * self.zoom
        while top > 0 and top > end:
            top -= self.leaves.get_height()
            self.screen.blit(self.leaves, (0, top))

    def _draw_above(self, down: float) -> None:
        """down: 0 when we have arrived, negative before"""
        trek, zoom = self.trek, self.zoom
        position = 0.4 * trek.position
        edge = 1120 + down  # The trees hide the rest
        if edge <= 0:
            return
        clip = self.screen.get_clip()
        self.screen.set_clip((0, 0, self.width, edge * zoom))
        self.screen.blit(self.valley, (0, min(0, self._valley_shift() * zoom)))
        self._draw_gliders()
        for index in (3, 2):
            self._draw_singer(index)
        self._repeat(self.canopies[0], 0.12 * position, 760 + 0.5 * down)
        self._repeat(self.mist, 0.2 * position + 9 * self.time, 800 + 0.55 * down)
        self._draw_singer(1)
        self._repeat(self.canopies[1], 0.3 * position, 860 + 0.7 * down)
        self._draw_singer(0)
        self._repeat(self.mist, 0.5 * position + 20 * self.time, 960 + 0.8 * down)
        self.screen.set_clip(clip)
        self._repeat(self.canopies[2], position, 1000 + down)
        self._repeat(self.fringe, 1.3 * position, 1205 + down)

    def _draw_gliders(self) -> None:
        for index, images in enumerate(self.gliders):
            time = 0.05 * self.time + 0.45 * index
            x = ((time % 1.3) - 0.15) * self.width
            y = (210 + 110 * index + 40 * math.sin(9 * time)) * self.zoom
            flap = int(7 * self.time + 3 * index) % 24
            image = images[flap if flap < 8 else 1]
            self._blit(image, x, y + self._valley_shift() * self.zoom, 0.5)

    def _draw_singer(self, index: int) -> None:
        """Long neck which goes out of the trees, with a friend on its head"""
        zoom = self.zoom
        _, _, size, _, direction = SINGERS[index]
        heads, colors = self.singers[index]
        head = self._place_singer(index)
        if head.y > self.height:
            return
        size *= zoom
        base = head.x - 0.75 * direction * size, max(head.y + 2.6 * size, 920 * zoom)
        points = along(
            (
                base,
                (base[0] - 0.1 * direction * size, head.y + 1.5 * size),
                (head.x - 0.75 * direction * size, head.y + 0.4 * size),
                (head.x - 0.2 * direction * size, head.y + 0.04 * size),
            ),
            44,
        )
        self._draw_neck(points, 0.3 * size, 0.17 * size, colors)
        singing = self.trek.answers[index] > 0 or self.over
        self._blit(heads[singing], head.x, head.y, 0.5)
        if index < len(self.trek.friends):
            image = self.small_friends[index]
            if direction < 0:
                image = pygame.transform.flip(image, True, False)
            x = head.x - 0.16 * direction * size
            hop = abs(math.sin(5 * self.time + index)) * 0.1 * size * singing
            y = head.y - 0.19 * size - hop
            self._blit(image, x, y + self.feet * image.get_height())

    def _draw_front(self, down: float) -> None:
        """Dark leaves, close to us"""
        zoom = self.zoom
        shift = 1.5 * self.trek.position
        for index in range(int((shift - 400) // 620), int((shift + 1000) // 620) + 1):
            x = (620 * index + 120 * math.sin(3 * index) - shift + 200) * zoom
            images = self.front[index % 2]
            self._blit(images[self._frame(index, x)], x, (1320 + 1.2 * down) * zoom)
        self._repeat(self.roof, 0.8 * self.trek.position, -90 + 1.1 * down)

    def _draw_small_things(self) -> None:
        zoom = self.zoom
        for x, y, _, _, life, size, color in self.dust:
            pygame.draw.circle(self.screen, color, (x, y), max(1, size * life / 0.6))
        up = int(20 * self.time) % 2
        for index, (x, y, _, _, color) in enumerate(self.dragonflies):
            self._blit(self.flies[color][(up + index) % 2], x, y, 0.5)
        for x, y, age, color in self.waves:
            for step in range(3):
                ratio = age / 0.9 - 0.16 * step
                if 0 < ratio < 1:
                    width = max(1, round(8 * (1 - ratio) * zoom))
                    radius = (30 + 210 * ratio) * zoom
                    pygame.draw.circle(self.screen, color, (x, y), radius, width)
        self.sparkles.draw(self.screen)

    def autopilot(self, body: FakeBody) -> None:
        """Runs, jumps over the logs, and roars"""
        trek = self.trek
        body.stop()
        ahead = [o.position - trek.position for o in trek.obstacles if not o.done]
        distance = min((d for d in ahead if d > 0), default=1000)
        waiting = trek.wake_time is None and trek.progress > world.WAKE + 0.015
        calling = trek.above and self.time % 5 < 0.9
        if waiting or calling:
            body.hands = UP
        elif distance < world.NEAR + 0.75 * trek.speed:
            body.jump = 0.6
        else:
            body.run(self.time)

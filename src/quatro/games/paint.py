"""A book drawn in ink: hands throw paint on it, and the pictures come alive.

One or two players: a parent and a child can paint together.
"""

import math
import random
from typing import List, Optional

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.control.hands_control import HandsControl
from quatro.games.fireflies import reach_screen
from quatro.games.paint_world import (
    ALIVE,
    BRUSH,
    CELL,
    COMPLETE,
    DROP,
    DROP_DURATION,
    DUO_BRUSH,
    HEIGHT,
    PAPER,
    SPLAT,
    TURN,
    WIDTH,
    PaintWorld,
    Stamp,
    center,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import paint_sprites as sprites
from quatro.graphics.animation.paint_sprites import CANDY, INK, SPOTS, WHITE
from quatro.graphics.animation.unicorn_sprites import create_twinkle, mix
from quatro.graphics.pictograms import SHOW_HANDS, TOUCH
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached

Vector = pygame.Vector2

# Each hand has its own colours, and the magic drops have all of them
PAINTS = (
    ((255, 84, 84), (255, 140, 60), (255, 200, 60)),
    ((60, 150, 255), (50, 200, 220), (140, 110, 255)),
    ((110, 210, 80), (190, 225, 60), (40, 190, 130)),
    ((255, 110, 190), (215, 100, 240), (255, 150, 160)),
    CANDY,
)
COLOR_DURATION = 0.9  # seconds, before the next colour of the hand
WET_DURATION = 0.42
MAX_STAMPS = 12  # Per frame: the other ones wait for the next frame
NUM_SPLATS = 5
MELODY = tuple(f"chime_{index}" for index in range(5))
LAZY_HINT = 6.0
GUESTS = ("butterfly", "whale", "fish", "turtle")  # They come back at the end
SPARKS = 46  # Of a firework


class PaintScene(WorldScene):
    MUSIC = "music_paint"
    HINT = TOUCH
    LOADING_COLOR = (186, 134, 98)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "splash", "pop", "bubble", "whoosh")
    SOUNDS += MELODY

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        names = ["meadow", "sea"]
        random.shuffle(names)
        names.append("fair")
        zoom = self.zoom
        self.world = PaintWorld(self.duration, {name: SPOTS[name] for name in names})
        self.control = HandsControl((WIDTH, HEIGHT), self.body_control)
        self.pages = []
        for name in names:
            create = self._page_creator(name)
            self.pages.append(cached(f"paint-{name}-{zoom}", create))
        for page in self.pages:
            page["canvas"] = page["ink"]
        size = self.width, self.height
        self.desk = cached(
            f"paint-desk-{zoom}", lambda: sprites.create_desk(*size, zoom)
        )
        self.paper = pygame.Rect([round(side * zoom) for side in PAPER])
        self.brushes = [
            sprites.create_brush(paints[0], zoom) for paints in PAINTS[:4] + PAINTS[1:2]
        ]
        self.twinkles = [
            create_twinkle(max(4, round(size * zoom)), (255, 220, 110))
            for size in range(8, 56, 8)
        ]
        self.queue: List[Stamp] = []
        self.wet: List[list] = []  # [x, y, radius, age, color]
        self.glints: List[list] = []  # [x, y, age, duration, size]
        self.sparks: List[list] = []  # Of the fireworks: [x, y, vx, vy, age, color]
        self.hands: List[Optional[Vector]] = [None] * 5
        self.turned: Optional[pygame.Surface] = None  # Page which is turning
        self.next_firework = self.splash_age = self.lazy_time = 0.0
        self.note = 0
        self.pilot = [Vector(200, 400), Vector(520, 400)]
        for radius in (30, 40, 50, 60, 70, 80, 90, 100, 110):
            for variant in range(NUM_SPLATS):
                sprites.create_splat(round(radius * zoom), variant)

    def _page_creator(self, name: str):
        return lambda: sprites.create_page(name, self.zoom)

    # ------------------------------------------------------------------ game

    @property
    def page(self) -> dict:
        return self.pages[self.world.index]

    def play(self, dt: float, playing: bool) -> None:
        mouse = None
        if self.keyboard and pygame.mouse.get_pressed()[0]:
            mouse = Vector(pygame.mouse.get_pos()) / self.zoom
        self.control.update(dt, mouse)
        if playing and not self.control.hands_visible:
            self.show_hint(SHOW_HANDS, 0.3)
        duo = len(self.control.players) > 1
        self.world.brush = DUO_BRUSH if duo else BRUSH
        strokes = self._follow_hands()
        self.splash_age += dt
        for name, what in self.world.update(dt, strokes, playing):
            self._handle(name, what)
        self._paint(self.world.stamps)
        self._move_effects(dt)
        if playing:
            self._show(dt)
        if self.world.finished:
            self.win(3)

    def _follow_hands(self) -> List[tuple]:
        hands = [None] * 4 + [self.control.mouse]
        for player in self.control.players:
            hands[2 * player.index : 2 * player.index + 2] = player.hands
        visible = [hand is not None and hand.visible for hand in hands]
        self.hands = [hand.position if ok else None for hand, ok in zip(hands, visible)]
        return [
            (hand.previous, hand.position, index)
            for index, hand in enumerate(hands)
            if visible[index] and hand.previous is not None
        ]

    def _show(self, dt: float) -> None:
        """Hints, and fireworks"""
        world = self.world
        self.lazy_time = self.lazy_time + dt if world.lazy > 1 else 0.0
        if self.lazy_time > LAZY_HINT and not world.complete:
            self.lazy_time = 0.0
            self.show_hint()
        if "fireworks" in world.page.alive and not world.turning:
            self.next_firework -= dt
            if self.next_firework <= 0:
                self.next_firework = random.uniform(0.35, 0.7)
                self.next_firework *= 1 if world.complete else 2.5
                x, y = random.uniform(40, 680), random.uniform(60, 560)
                self._add_firework(x, y, random.choice(CANDY))

    def _handle(self, name: str, what) -> None:
        if name == ALIVE:
            play_sound("magic")
            play_sound(MELODY[self.note % len(MELODY)])
            self.note += 1
            self._leave_paper(what)
            for _ in range(20):
                out = Vector(random.uniform(0.2, 0.6), 0).rotate(random.uniform(0, 360))
                x, y = what.x + out.x * what.width, what.y + out.y * what.height
                self._add_glint(x, y)
        elif name == COMPLETE:
            play_sound("shimmer_win")
        elif name == TURN:
            play_sound("whoosh")
            self.turned = None
            self.queue, self.wet = [], []
        elif name == DROP:
            play_sound("bubble")
            self._add_drops(what, CANDY)
        elif name == SPLAT:
            point, hand = what
            self._add_drops(point, PAINTS[hand])
            if self.splash_age > 0.3:
                self.splash_age = 0.0
                play_sound("splash" if random.random() < 0.5 else "pop")
                if self.world.complete:  # The hands launch them
                    self._add_firework(*point, self._get_color(hand))

    def _add_drops(self, point: Vector, colors) -> None:
        zoom = self.zoom
        self.particles.burst(point * zoom, colors, 9, 430 * zoom, 11 * zoom, 0.7)

    def _add_glint(self, x: float, y: float) -> None:
        delay, duration = -random.uniform(0, 0.3), random.uniform(0.4, 0.9)
        self.glints.append([x, y, delay, duration, random.uniform(0.4, 1)])

    def _add_firework(self, x: float, y: float, color) -> None:
        speed = random.uniform(170, 300)
        for k in range(SPARKS):
            out = Vector(speed * (1 if k % 2 else 0.6), 0).rotate(
                360 * k / SPARKS + random.uniform(-3, 3)
            )
            tint = mix(color, WHITE, 0.1 if k % 2 else 0.6)
            self.sparks.append([x, y, out.x, out.y, 0.0, tint])
        self.sparks = self.sparks[-7 * SPARKS :]

    def _get_color(self, hand: int):
        paints = PAINTS[hand]
        if hand == 4:
            return random.choice(paints)
        ratio = self.time / COLOR_DURATION
        first, second = (paints[(int(ratio) + k) % len(paints)] for k in (0, 1))
        return mix(first, second, min(1, 3 * (ratio % 1)))

    def _paint(self, stamps: List[Stamp]) -> None:
        """Copies the coloured picture on the paper, through the shape of a stain"""
        self.queue += stamps
        now, self.queue = self.queue[:MAX_STAMPS], self.queue[MAX_STAMPS:]
        zoom, page = self.zoom, self.page
        for stamp in now:
            radius = max(30, min(110, round(stamp.radius / 10) * 10))
            variant = random.randrange(NUM_SPLATS)
            mask = sprites.create_splat(round(radius * zoom), variant)
            area = mask.get_rect(
                center=((stamp.x - PAPER.x) * zoom, (stamp.y - PAPER.y) * zoom)
            )
            self._copy(page["colour"], page["canvas"], area, mask)
            color = self._get_color(stamp.hand)
            self.wet.append([stamp.x, stamp.y, stamp.radius, 0.0, color])
        if not self.world.page.cells and not self.queue:
            page["canvas"] = page["colour"]  # No white dot is left

    @staticmethod
    def _copy(source, target, area: pygame.Rect, mask: pygame.Surface) -> None:
        """Only inside the mask, a white picture with a transparency"""
        patch = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
        patch.blit(source, (0, 0), area)
        patch.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        target.blit(patch, area)

    def _leave_paper(self, spot) -> None:
        """What comes alive is not on the paper any more: only the scenery behind it"""
        zoom, page = self.zoom, self.page
        size = round(2 * spot.width * zoom), round(2 * spot.height * zoom)
        mask = pygame.Surface(size, pygame.SRCALPHA)
        origin = spot.x - spot.width, spot.y - spot.height
        parts = sprites.pose(spot, 0.0)
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (0, 0)):
            moved = origin[0] + dx, origin[1] + dy
            sprites.draw_parts(mask, page["frames"], parts, zoom, moved)
        mask.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
        area = mask.get_rect(
            topleft=((origin[0] - PAPER.x) * zoom, (origin[1] - PAPER.y) * zoom)
        )
        for target in (page["colour"], page["canvas"]):
            self._copy(page["empty"], target, area, mask)

    def _move_effects(self, dt: float) -> None:
        for wet in self.wet:
            wet[3] += dt
        self.wet = [wet for wet in self.wet if wet[3] < WET_DURATION]
        for glint in self.glints:
            glint[2] += dt
        self.glints = [glint for glint in self.glints if glint[2] < glint[3]]
        slow = math.exp(-1.7 * dt)
        for spark in self.sparks:
            spark[0] += spark[2] * dt
            spark[1] += spark[3] * dt
            spark[2] *= slow
            spark[3] = spark[3] * slow + 70 * dt
            spark[4] += dt
        self.sparks = [spark for spark in self.sparks if spark[4] < 1.3]
        alive = self.world.page.alive
        if "whale" in alive and alive["whale"] % 4.5 > 3.6:
            spot = next(s for s in self.world.page.spots if s.name == "whale")
            _, _, x, y = sprites.pose(spot, alive["whale"])[0]
            if random.random() < 40 * dt:  # Breathes
                point = (x - 40) * self.zoom, (y - 92) * self.zoom
                colors = (WHITE, (150, 220, 255))
                size = 230 * self.zoom, 9 * self.zoom
                self.particles.burst(point, colors, 3, *size, 0.8)

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen, world = self.screen, self.world
        screen.blit(self.desk, (0, 0))
        if world.turning > 0 and self.turned is None:  # Last picture of this page
            screen.blit(self.page["canvas"], self.paper)
            self._draw_alive()
            self.turned = pygame.Surface(self.paper.size)
            self.turned.blit(screen, (0, 0), self.paper)
        if world.turning > 0:
            screen.blit(self.pages[world.index + 1]["canvas"], self.paper)
            self._draw_turning_page(world.turning)
        else:
            screen.blit(self.page["canvas"], self.paper)
            self._draw_wet_paint()
            self._draw_alive()
        for x, y, _, _, age, color in self.sparks:
            size = 7.5 * (1 - age / 1.3) * self.zoom
            pygame.draw.circle(screen, color, (x * self.zoom, y * self.zoom), size)
        for x, y, age, duration, size in self.glints:
            if age > 0:
                light = math.sin(math.pi * age / duration) * size
                image = self.twinkles[min(5, int(6 * light))]
                place = x * self.zoom, y * self.zoom
                screen.blit(image, image.get_rect(center=place))

    def _draw_wet_paint(self) -> None:
        """Shrinks, and reveals the picture"""
        screen, zoom = self.screen, self.zoom
        screen.set_clip(self.paper)
        for x, y, radius, age, color in self.wet:
            size = radius * 0.96 * (1 - (age / WET_DURATION) ** 1.5)
            pygame.draw.circle(screen, color, (x * zoom, y * zoom), size * zoom)
        for x, y, radius, age, color in self.wet[::2]:
            size = 0.2 * radius * (1 - age / WET_DURATION) * zoom
            place = (x - 0.3 * radius) * zoom, (y - 0.34 * radius) * zoom
            pygame.draw.circle(screen, mix(color, WHITE, 0.6), place, size)
        screen.set_clip(None)

    def _draw_alive(self) -> None:
        world, page = self.world, self.page
        for spot in world.page.spots:
            if spot.name in world.page.alive:
                parts = sprites.pose(spot, max(world.page.alive[spot.name], 1e-6))
                sprites.draw_parts(self.screen, page["frames"], parts, self.zoom)
        if world.last and world.complete:
            self._draw_guests(world.complete_time)

    def _draw_guests(self, time: float) -> None:
        """Those of the other pages fly above the fair"""
        for page, living in zip(self.pages[:-1], self.world.pages[:-1]):
            for spot in living.spots:
                if spot.name in GUESTS:
                    k = GUESTS.index(spot.name)
                    side = 1 if spot.name != "whale" else -1
                    x = -300 + (230 - 50 * (k % 2)) * (time - 0.8 * k)
                    x = (x + 300) % 1320 - 300
                    y = 640 - 130 * k + 60 * math.sin(1.4 * time + k)
                    part = (spot.name, time * 0.9, x if side > 0 else WIDTH - x, y)
                    sprites.draw_parts(self.screen, page["frames"], [part], self.zoom)

    def _draw_turning_page(self, progress: float) -> None:
        """Turns around its left side"""
        angle = math.pi / 2 * progress * progress * (3 - 2 * progress)
        width = round(self.paper.width * math.cos(angle))
        if width < 3:
            return
        lift = round(0.05 * self.paper.height * math.sin(angle))
        height = self.paper.height + 2 * lift
        page = pygame.transform.scale(self.turned, (width, height))
        shade = round(255 - 90 * math.sin(angle))
        page.fill((shade, shade, shade), special_flags=pygame.BLEND_RGB_MULT)
        place = self.paper.x, self.paper.y - lift
        shadow = pygame.Surface((round(40 * self.zoom), height))
        shadow.set_alpha(round(90 * math.cos(angle)))
        self.screen.blit(shadow, (place[0] + width, place[1]))
        self.screen.blit(page, place)
        pygame.draw.rect(self.screen, INK, (*place, width, height), 2)

    def draw_hud(self) -> None:
        zoom, screen = self.zoom, self.screen
        for x, y, age in self.world.drops:
            ratio = (age / DROP_DURATION) ** 2
            place = Vector(x, -60 + (y + 60) * ratio) * zoom
            color = CANDY[int(x + y) % len(CANDY)]
            size = 24 * zoom
            points = [place + (0, -2.3 * size), place + (0.9 * size, 0)]
            pygame.draw.polygon(screen, color, points + [place - (0.9 * size, 0)])
            pygame.draw.circle(screen, color, place, size)
            shine = place - (0.3 * size, 0.2 * size)
            pygame.draw.circle(screen, mix(color, WHITE, 0.6), shine, 0.28 * size)
        for index, hand in enumerate(self.hands):
            if hand is not None:
                place = hand * zoom
                color = self._get_color(index if index < 4 else 1)
                pygame.draw.circle(screen, INK, place, 27 * zoom)
                pygame.draw.circle(screen, color, place, 23 * zoom)
                shine = place - Vector(8, 8) * zoom
                pygame.draw.circle(screen, mix(color, WHITE, 0.6), shine, 6 * zoom)
                image = self.brushes[index]
                screen.blit(image, image.get_rect(center=place))

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Each hand goes to the white parts of its side, then waves"""
        cells = self.world.page.cells
        for side in (0, 1):
            hand = self.pilot[side]
            angle = 2.3 * self.time + 3 * side
            goal = Vector(190 + 340 * side, 620)
            goal += Vector(130 * math.cos(angle), 330 * math.sin(angle))
            places = [center(*cell) for cell in cells]
            places = [p for p in places if (p[0] > WIDTH / 2) == bool(side)]
            if places:
                goal = Vector(min(places, key=lambda p: hand.distance_to(p)))
            move = goal - hand
            if move.length() > CELL:
                move.scale_to_length(CELL)
            self.pilot[side] = hand + move
        body.hands = tuple(reach_screen(*hand) for hand in self.pilot)

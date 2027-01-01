"""Slice juicy fruits with both hands to fill the glass, before the end of the time.

A second player can join at any time, by raising a hand next to the first one.
"""

import math
import random
from collections import deque
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera import create_camera_controller
from quatro.control.hands_control import ELBOWS, NOSE, SHOULDERS, HandsControl, Player
from quatro.control.properties import KEYBOARD
from quatro.engine.scene import Scene, run_scene
from quatro.games.common import DEFAULT_GAME_CONFIG
from quatro.games.fruit_world import (
    BOMB,
    COMBO,
    EXPLOSION,
    FRENZY,
    FRUITS,
    GOAL,
    GOLDEN,
    GRAVITY,
    HEIGHT,
    SLICE,
    START,
    TIME_OUT,
    WON,
    Event,
    FruitWorld,
)
from quatro.graphics.animation import fruit_sprites
from quatro.graphics.animation.fruit_sprites import GLASS_INSIDE, GLASS_SIZE, JUICE
from quatro.graphics.countdown import Lights, create_picture_lights
from quatro.graphics.hud import draw_victory, get_font, render_text
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import TIME_OUT as CLOCK
from quatro.graphics.pictograms import SHOW_HANDS, TWO_PLAYERS, WHERE, draw_pictogram
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

ANGLE_STEP = 15  # degrees between two prepared images
TRAIL_DURATION = 0.22
# One color for each hand of each player, and the mouse
HAND_COLORS = (
    (70, 200, 255),
    (255, 110, 200),
    (120, 240, 110),
    (255, 160, 60),
    (255, 226, 90),
)
SHADOW = (84, 52, 44)  # Of the player on the wall
HEADBANDS = ((226, 60, 64), (60, 176, 96))  # One color for each player
NUM_STRIPS = 32
DRYING = 18  # Opacity of the clean wall over the stains, twice per second
DRAWINGS = (WHERE, SHOW_HANDS)  # Hints which are pictograms
DEMO_DURATION = 1.8  # Of the hand slicing the watermelon
MESSAGE_DURATION = 1.6
COUNTDOWN_FRUITS = ("strawberry", "orange", "kiwi")
END_DURATION = 8.0
SHORT_END_DURATION = 3.5  # In the adventure
STAR_TIMES = (32.0, 16.0)  # More time left than this for 3 stars, 2 stars
CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]
SMOKE = [(70, 70, 84), (130, 130, 144), (255, 150, 60)]
WHITE = (255, 255, 255)
DARK = (40, 30, 60)


class RotatingSprite:
    """Images prepared for all the angles, as rotating is too slow while playing"""

    def __init__(self, image: pygame.Surface, zoom: float):
        self.images = []
        self.offsets = []  # From the center of the fruit to the corner of the image
        for angle in range(0, 360, ANGLE_STEP):
            rotated = pygame.transform.rotozoom(image, angle, zoom)
            box = rotated.get_bounding_rect()
            center = pygame.Vector2(rotated.get_size()) / 2
            self.offsets.append(pygame.Vector2(box.topleft) - center)
            cropped = rotated.subsurface(box).copy()
            cropped.set_alpha(255, pygame.RLEACCEL)
            self.images.append(cropped)

    def draw(self, screen: pygame.Surface, x: float, y: float, angle: float) -> None:
        index = round(angle / ANGLE_STEP) % len(self.images)
        dx, dy = self.offsets[index]
        screen.blit(self.images[index], (round(x + dx), round(y + dy)))


class Half:
    """Falling part of a sliced fruit"""

    def __init__(self, event: Event, side: int):
        # Perpendicular to the blade
        direction = math.radians(event.angle + 90 * side)
        self.kind, self.side = event.kind, side
        self.x, self.y = event.x, event.y
        vx, vy = event.velocity
        self.vx = 0.5 * vx + 230 * math.cos(direction)
        self.vy = 0.4 * vy - 230 * math.sin(direction) - 120
        self.angle = event.angle
        self.spin = side * random.uniform(60, 150)

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 1.7 * GRAVITY * dt
        self.angle += self.spin * dt


class FruitView:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / HEIGHT
        self.particles = Particles()
        self.time = 0.0
        self.halves: List[Half] = []
        self.flashes: List[list] = []  # [x, y, angle, remaining time]
        self.drops: List[list] = []  # Flying to the glass: [x, y, progress, color]
        self.texts: List[list] = []  # [text, size, color, x, y, age]
        self.trails = [deque() for _ in HAND_COLORS]  # (time, x, y)
        self.shake = 0.0
        self.strip = 0
        self.juices: List[tuple] = []  # Colors in the glass, one for each point
        self.level = 0.0  # Displayed level of the glass
        self.goal = float(GOAL)
        self._load()

    def _load(self) -> None:
        self.wall = fruit_sprites.create_wall(self.width, self.height)
        self.clean_wall = self.wall.copy()
        self.clean_wall.set_alpha(DRYING)
        rng = random.Random(1)
        self.sprites, self.half_sprites, self.splashes = {}, {}, {}
        for kind in FRUITS + (GOLDEN,):
            pygame.event.pump()  # Takes a few seconds: stay responsive
            image = fruit_sprites.create_fruit(kind)
            self.sprites[kind] = RotatingSprite(image, self.zoom)
            self.half_sprites[kind] = {
                side: RotatingSprite(half, self.zoom)
                for side, half in zip((1, -1), fruit_sprites.create_halves(kind))
            }
            self.splashes[kind] = [
                pygame.transform.rotozoom(
                    fruit_sprites.create_splash(JUICE[kind], rng),
                    0,
                    self.zoom * rng.uniform(0.8, 1.05),
                )
                for _ in range(2)
            ]
        self.sprites[BOMB] = RotatingSprite(fruit_sprites.create_bomb(), self.zoom)
        icon = fruit_sprites.create_fruit("watermelon")
        self.fruit_icon = pygame.transform.rotozoom(
            icon, 0, 90 * self.zoom / icon.get_height()
        )
        back, front = fruit_sprites.create_glass()
        self.glasses = {}
        for scale in (1.0, 2.2):  # While playing, and for the victory
            self.glasses[scale] = [
                pygame.transform.smoothscale(
                    image, [round(size * scale * self.zoom) for size in GLASS_SIZE]
                )
                for image in (back, front)
            ]
        self.glow = []
        for color in HAND_COLORS:
            size = round(120 * self.zoom)
            glow = pygame.Surface((size, size), pygame.SRCALPHA)
            for step in range(12):
                radius = size / 2 * (1 - step / 12)
                alpha = int(170 * (step / 12) ** 1.6)
                pygame.draw.circle(glow, (*color, alpha), (size / 2, size / 2), radius)
            self.glow.append(glow)

    def handle(self, event: Event) -> None:
        """Visual effects of an event of the game"""
        zoom = self.zoom
        position = event.x * zoom, event.y * zoom
        if event.name == SLICE:
            color = JUICE[event.kind]
            self.halves += [Half(event, side) for side in (1, -1)]
            self.flashes.append([*position, event.angle, 0.14])
            self._splash(event, color)
            light = [min(255, c + 50) for c in color]
            self.particles.burst(position, [color, color, light], 22, 560 * zoom, 11)
            for _ in range(event.value):
                self.drops.append([*position, -random.uniform(0, 0.3), color])
            if event.value > 1:
                self._add_text(f"+{event.value}", 90, (255, 236, 120), event)
        elif event.name == COMBO:
            size = 190 if event.team else 140
            self._add_text(f"x{event.kind} !", size, (255, 220, 70), event)
            colors = list(JUICE.values())
            for index in range(event.value):
                self.drops.append([*position, -0.1 * index, random.choice(colors)])
            self.particles.burst(position, CONFETTI, 24, 620 * zoom, 9, 0.9)
        elif event.name == EXPLOSION:
            self.shake = 0.5
            self.particles.burst(position, SMOKE, 45, 700 * zoom, 18, 0.9)
            if event.value:  # Negative
                del self.juices[event.value :]
        elif event.name == FRENZY:
            self.particles.burst(position, CONFETTI, 50, 800 * zoom, 10, 1.1)

    def _add_text(self, text, size, color, event) -> None:
        image = render_text(text, round(size * self.zoom), color)
        margin = image.get_width() / 2 + 8
        x = min(max(event.x * self.zoom, margin), self.width - margin)
        self.texts.append([image, x, event.y * self.zoom, 0.0])

    def _splash(self, event: Event, color) -> None:
        """Stays on the wall"""
        image = random.choice(self.splashes[event.kind])
        x, y = event.x * self.zoom, event.y * self.zoom
        self.wall.blit(image, image.get_rect(center=(x, y + 40 * self.zoom)))
        direction = pygame.Vector2(1, 0).rotate(-event.angle)
        for _ in range(9):  # Projected by the blade
            distance = random.uniform(80, 270) * self.zoom
            spread = direction.rotate(random.uniform(-14, 14)) * distance
            radius = self.zoom * 1400 / (distance / self.zoom + 60)
            pygame.draw.circle(self.wall, color, (x + spread.x, y + spread.y), radius)

    def update(self, world: FruitWorld, control: HandsControl, dt: float) -> None:
        self.time += dt
        self.particles.update(dt)
        self.shake = max(0.0, self.shake - dt)
        for half in self.halves:
            half.update(dt)
        self.halves = [half for half in self.halves if half.y < HEIGHT + 150]
        for flash in self.flashes:
            flash[3] -= dt
        self.flashes = [flash for flash in self.flashes if flash[3] > 0]
        for text in self.texts:
            text[3] += dt
            text[2] -= 70 * self.zoom * dt
        self.texts = [text for text in self.texts if text[3] < 1.3]
        for drop in self.drops:
            drop[2] += 1.5 * dt
            if drop[2] >= 1:
                self.juices.append(drop[3])
        self.drops = [drop for drop in self.drops if drop[2] < 1]
        self.goal += (world.goal - self.goal) * min(1.0, 3 * dt)
        level = min(len(self.juices), world.goal)
        self.level += (level - self.level) * min(1.0, 7 * dt)
        hands = self._index_hands(control)
        for trail, hand in zip(self.trails, hands):
            if hand is not None and hand.visible:
                if hand.previous is None:
                    trail.clear()
                trail.append((self.time, *(hand.position * self.zoom)))
            while trail and trail[0][0] < self.time - TRAIL_DURATION:
                trail.popleft()
        # The stains slowly dry. One strip at a time, as this is slow
        height = math.ceil(self.height / NUM_STRIPS)
        area = pygame.Rect(0, self.strip * height, self.width, height)
        self.wall.blit(self.clean_wall, area, area)
        self.strip = (self.strip + 1) % NUM_STRIPS

    def _index_hands(self, control: HandsControl) -> list:
        """Same order as the colors. None when a player is missing"""
        hands = [None] * 4 + [control.mouse]
        for player in control.players:
            hands[2 * player.index : 2 * player.index + 2] = player.hands
        return hands

    def draw(self, world: FruitWorld, control: HandsControl) -> None:
        screen, zoom = self.screen, self.zoom
        screen.blit(self.wall, (0, 0))
        if not world.over:
            for player in control.players:
                self._draw_player(player)
        for half in self.halves:
            sprite = self.half_sprites[half.kind][half.side]
            sprite.draw(screen, half.x * zoom, half.y * zoom, half.angle)
        for fruit in world.fruits:
            x, y = fruit.x * zoom, fruit.y * zoom
            if fruit.floating:
                y += 12 * zoom * math.sin(self.time * 3)
            if fruit.kind in (GOLDEN, BOMB):  # Easy to recognize
                golden = fruit.kind == GOLDEN
                radius = (96 + 7 * math.sin(self.time * 12)) * zoom
                color = (255, 236, 130) if golden else (255, 80, 60)
                pygame.draw.circle(screen, color, (x, y), radius, max(2, int(6 * zoom)))
                if random.random() < 0.3:
                    colors = CONFETTI[1:2] + [WHITE]
                    self.particles.burst((x, y), colors, 1, 200 * zoom, 7, 0.5)
            self.sprites[fruit.kind].draw(screen, x, y, fruit.angle)
        self.particles.draw(screen)
        for x, y, angle, remaining in self.flashes:
            self._draw_flash(x, y, angle, remaining / 0.14)
        self._draw_hands(control)

    def _draw_player(self, player: Player) -> None:
        """Shadow on the wall: the player understands that the hands are followed"""
        joints = {index: p * self.zoom for index, p in player.joints.items()}
        width = round(44 * self.zoom)

        def limb(start, end):
            pygame.draw.line(self.screen, SHADOW, start, end, width)
            for point in (start, end):
                pygame.draw.circle(self.screen, SHADOW, point, width / 2)

        if all(index in joints for index in SHOULDERS):
            left, right = (joints[index] for index in SHOULDERS)
            limb(left, right)
            center = (left + right) / 2
            down = pygame.Vector2(0, 150 * self.zoom)
            waist = (right - left) * 0.36
            points = [left, right, center + waist + down, center - waist + down]
            pygame.draw.polygon(self.screen, SHADOW, points)
            limb(center - waist + down, center + waist + down)
            if NOSE in joints:
                # The height is stretched on the screen: bring the head closer
                head = center + (joints[NOSE] - center) * 0.55
                limb(center, head)
                lean = (joints[NOSE] - center).x
                self._draw_head(head, lean, HEADBANDS[player.index])
        for side in (0, 1):
            points = [joints.get(SHOULDERS[side]), joints.get(ELBOWS[side])]
            hand = player.hands[side]
            points.append(hand.position * self.zoom if hand.visible else None)
            points = [point for point in points if point is not None]
            for start, end in zip(points, points[1:]):
                limb(start, end)

    def _draw_head(self, center, lean: float, color) -> None:
        """Ninja with a headband"""
        zoom = self.zoom
        pygame.draw.circle(self.screen, SHADOW, center, 74 * zoom)
        x, y = center
        for dy in (-22, 4):  # Knot of the headband, moving in the wind
            wave = 8 * math.sin(self.time * 5 + dy)
            points = [(60, -34), (128, dy - 34 + wave), (118, dy - 10 + wave)]
            points = [(x + px * zoom, y + py * zoom) for px, py in points]
            pygame.draw.polygon(self.screen, color, points)
        band = pygame.Rect(0, 0, 138 * zoom, 24 * zoom)
        band.center = (x, y - 34 * zoom)
        pygame.draw.rect(self.screen, color, band, border_radius=round(8 * zoom))
        look = min(max(lean * 0.2, -14 * zoom), 14 * zoom)
        for side in (-1, 1):
            eye = pygame.Rect(0, 0, 26 * zoom, 30 * zoom)
            eye.center = (x + look + side * 25 * zoom, y)
            if self.time % 3.5 < 0.12:  # Blinks
                eye.inflate_ip(0, -24 * zoom)
            pygame.draw.ellipse(self.screen, (255, 244, 224), eye)

    def _draw_hands(self, control: HandsControl) -> None:
        for index, trail in enumerate(self.trails):
            points = [pygame.Vector2(x, y) for _, x, y in trail]
            for width, color in ((21, HAND_COLORS[index]), (10, WHITE)):
                self._draw_blade(points, width * self.zoom, color)
        for hand, glow, color in zip(
            self._index_hands(control), self.glow, HAND_COLORS
        ):
            if hand is not None and hand.visible:
                center = hand.position * self.zoom
                self.screen.blit(glow, glow.get_rect(center=center))
                pygame.draw.circle(self.screen, color, center, 21 * self.zoom)
                pygame.draw.circle(self.screen, WHITE, center, 14 * self.zoom)

    def _draw_blade(self, points, width: float, color) -> None:
        """Thin at the beginning, thick at the hand"""
        length = sum(a.distance_to(b) for a, b in zip(points, points[1:]))
        if length < 20 * self.zoom:
            return
        left, right = [], []
        for index, (start, end) in enumerate(zip(points, points[1:])):
            move = end - start
            if move.length() < 0.5:
                continue
            normal = pygame.Vector2(-move.y, move.x).normalize()
            normal *= width * (index + 1) / len(points)
            left.append(end + normal)
            right.append(end - normal)
        if len(left) >= 2:
            outline = [points[0]] + left + right[::-1]
            pygame.draw.polygon(self.screen, color, outline)

    def _draw_flash(self, x, y, angle, strength) -> None:
        direction = pygame.Vector2(190 * self.zoom, 0).rotate(-angle)
        normal = direction.rotate(90) * 0.07 * strength
        center = pygame.Vector2(x, y)
        points = [center - direction, center + normal, center + direction]
        pygame.draw.polygon(self.screen, WHITE, points + [center - normal])

    def draw_glass(self, center, scale: float = 1.0) -> None:
        back, front = self.glasses[scale]
        rect = back.get_rect(center=center)
        self.screen.blit(back, rect)
        scale *= self.zoom
        inside = pygame.Rect(
            rect.x + GLASS_INSIDE.x * scale,
            rect.y + GLASS_INSIDE.y * scale,
            GLASS_INSIDE.width * scale,
            GLASS_INSIDE.height * scale,
        )
        if self.level > 0.3:
            count = math.ceil(self.level)
            unit = 0.94 * inside.height / self.goal
            # Mix the colors of the neighbors: layers of a cocktail
            for index in range(count):
                near = self.juices[max(0, index - 7) : index + 8]
                color = [sum(c) / len(near) for c in zip(*near)] if near else WHITE
                top = inside.bottom - min(index + 1, self.level) * unit
                area = (inside.x, top, inside.width, unit + 2)
                radius = round(12 * scale) if index == 0 else 0
                pygame.draw.rect(
                    self.screen,
                    color,
                    area,
                    border_bottom_left_radius=radius,
                    border_bottom_right_radius=radius,
                )
            surface = inside.bottom - self.level * unit
            points = []
            for step in range(9):
                wave = 3 * scale * math.sin(self.time * 5 + step)
                points.append((inside.x + step * inside.width / 8, surface + wave))
            pygame.draw.lines(self.screen, WHITE, False, points, max(2, int(4 * scale)))
        self.screen.blit(front, rect)

    def draw_hud(self, world: FruitWorld) -> None:
        zoom = self.zoom
        glass = pygame.Vector2(92 * zoom, 126 * zoom)
        for x, y, progress, color in self.drops:
            if progress > 0:
                start = pygame.Vector2(x, y)
                ratio = progress**2 * (3 - 2 * progress)
                point = start + (glass - start) * ratio
                point.x += 90 * zoom * math.sin(math.pi * ratio)
                pygame.draw.circle(self.screen, DARK, point, 17 * zoom)
                pygame.draw.circle(self.screen, color, point, 13 * zoom)
        if not world.won:  # Replaced by a bigger one
            self.draw_glass(glass)
            text = f"{min(world.points, world.goal)}/{world.goal}"
            self._text(text, 54, WHITE, (glass.x, 262 * zoom))
        if world.started:
            hurry = world.time_left < 10 and not world.over
            color = (255, 110, 90) if hurry else (255, 236, 120)
            size = 150 if hurry and world.time_left % 1 > 0.7 else 130
            center = self.width - 96 * zoom, 84 * zoom
            self._text(str(math.ceil(world.time_left)), size, color, center)
        for image, x, y, age in self.texts:
            # Appears with a small bounce
            shift = -30 * zoom * math.sin(min(age / 0.25, 1.0) * math.pi)
            self.screen.blit(image, image.get_rect(center=(x, y + shift)))
        if self.shake > 0:
            force = 22 * zoom * self.shake
            x, y = (round(random.uniform(-force, force)) for _ in range(2))
            self.screen.scroll(x, y)

    def draw_contributions(self, world: FruitWorld, y: float) -> None:
        """Number of fruits. Two players: 30 + 25 = 55, as they win together"""
        zoom = self.zoom
        first, second = world.contributions
        light = [tuple(c + (255 - c) // 3 for c in color) for color in HEADBANDS]
        parts = [(str(first), light[0]), ("+", WHITE), (str(second), light[1])]
        parts.append((f"= {world.sliced}", WHITE))
        if 0 in world.contributions:
            parts = [(str(world.sliced), WHITE)]
        images = [render_text(text, round(84 * zoom), color) for text, color in parts]
        images.append(self.fruit_icon)
        space = 16 * zoom
        width = sum(image.get_width() for image in images) + (len(images) - 1) * space
        x = (self.width - width) / 2
        for image in images:
            self.screen.blit(image, image.get_rect(midleft=(x, y)))
            x += image.get_width() + space

    def draw_slice_demo(self, world: FruitWorld, duo: bool) -> None:
        """Hands slicing the watermelon, to show what to do"""
        zoom = self.zoom
        center = pygame.Vector2(world.width / 2, 0.52 * HEIGHT) * zoom
        phase = self.time % DEMO_DURATION / (0.45 * DEMO_DURATION)
        for side in (-1, 1) if duo else (1,):
            start = center + pygame.Vector2(side * 215, -150) * zoom
            move = pygame.Vector2(-side * 430, 300) * zoom
            ratio = min(phase, 1.0) ** 2 * (3 - 2 * min(phase, 1.0))
            hand = start + move * ratio
            tail = start + move * max(0.0, ratio - 0.55)
            if phase > 1:  # The trail catches up
                tail += (hand - tail) * min(1.0, 3 * (phase - 1))
            across = move.normalize().rotate(90) * 20 * zoom
            pygame.draw.polygon(
                self.screen, WHITE, [tail, hand + across, hand - across]
            )
            self._draw_demo_hand(hand, side)

    def _draw_demo_hand(self, center: pygame.Vector2, side: int) -> None:
        zoom = self.zoom
        for color, grow in ((DARK, 6), ((255, 214, 170), 0)):
            for index in range(4):
                finger = pygame.Vector2(0, -58).rotate(-24 + 16 * index) * zoom
                width = round((17 + 2 * grow) * zoom)
                pygame.draw.line(self.screen, color, center, center + finger, width)
                pygame.draw.circle(self.screen, color, center + finger, width / 2)
            thumb = pygame.Vector2(side * -48, -14) * zoom
            width = round((19 + 2 * grow) * zoom)
            pygame.draw.line(self.screen, color, center, center + thumb, width)
            pygame.draw.circle(self.screen, color, center + thumb, width / 2)
            pygame.draw.circle(self.screen, color, center, (31 + grow) * zoom)

    def _text(self, text: str, size: float, color, center) -> None:
        image = render_text(text, round(size * self.zoom), color)
        self.screen.blit(image, image.get_rect(center=center))


def count_stars(time_left: float) -> int:
    return 1 + sum(time_left > limit for limit in STAR_TIMES)


def play_event(event: Event) -> None:
    """Sounds"""
    if event.name == SLICE:
        play_sound(f"slice_{random.randrange(3)}")
    elif event.name == COMBO:
        play_sound("combo")
    elif event.name == EXPLOSION:
        play_sound("explosion")
    elif event.name == FRENZY:
        play_sound("win")
        voice.say("fruit_rain")
    elif event.name == START:
        play_sound("win")
    elif event.name == WON:
        play_sound("shimmer_win")
        voice.say("win", now=True)
    elif event.name == TIME_OUT:
        play_sound("combo")  # No booing: it was still fun
        voice.say("time_out", now=True)


def draw_end(view: FruitView, world: FruitWorld) -> None:
    screen = view.screen
    if world.won:
        view.draw_glass((view.width / 2, 0.69 * view.height), 2.2)
        draw_victory(screen, count_stars(world.time_left), "")
        view.draw_contributions(world, 0.47 * view.height)
    else:
        draw_pictogram(screen, CLOCK, 0.3, 1.3)
        view.draw_contributions(world, 0.47 * view.height)


def choose_hint(world: FruitWorld, control: HandsControl) -> Optional[str]:
    """What the player has to do now: name of the spoken phrase"""
    if world.over:
        return None
    if not control.player_visible:
        return "where"
    if not control.hands_visible:
        return "show_hands"
    if not world.started:
        duo = len(control.players) > 1
        return "slice_watermelon_duo" if duo else "slice_watermelon"
    return None


def create_fruit_lights(screen: pygame.Surface) -> Lights:
    """Fruits sliced one after the other"""
    sliced = []
    for kind in COUNTDOWN_FRUITS:
        top, bottom = fruit_sprites.create_halves(kind)
        width, height = top.get_size()
        image = pygame.Surface((width, 2 * height), pygame.SRCALPHA)
        image.blit(bottom, (16, height // 2 + 34))
        image.blit(top, (-16, height // 2 - 34))
        sliced.append(pygame.transform.rotozoom(image, 20, 1.0))
    fruits = [fruit_sprites.create_fruit(kind) for kind in COUNTDOWN_FRUITS]
    return create_picture_lights(screen, fruits, sliced)


class FruitScene(Scene):
    MUSIC = "groovy_shake"
    SOUNDS = (
        "slice_0",
        "slice_1",
        "slice_2",
        "combo",
        "explosion",
        "win",
        "shimmer_win",
    )
    GOAL = "fill_glass"
    LOADING_COLOR = (128, 82, 58)

    def __init__(self, screen: pygame.Surface, body_control=None, *args, **kwargs):
        super().__init__(screen, body_control, *args, **kwargs)
        self.view = FruitView(screen)
        self.world = FruitWorld(screen.get_width() / self.view.zoom)
        self.control = HandsControl((self.world.width, HEIGHT), body_control)
        self.welcome_time = 0.0  # A second player has just arrived
        self.end_time = 0.0

    @classmethod
    def create_lights(cls, screen: pygame.Surface) -> Lights:
        return create_fruit_lights(screen)

    def update(self, dt: float, keys=None) -> None:
        control, world, view = self.control, self.world, self.view
        mouse = None
        if self.keyboard and pygame.mouse.get_pressed()[0]:
            mouse = pygame.Vector2(pygame.mouse.get_pos()) / view.zoom
        control.update(dt, mouse)
        self.welcome_time -= dt
        if len(control.players) > world.num_players and not world.over:
            self.welcome_time = MESSAGE_DURATION
            play_sound("combo")
            voice.say("two_ninjas")
        world.set_num_players(len(control.players))
        playing = control.player_visible and control.hands_visible
        hint = choose_hint(world, control)
        if hint:
            voice.remind(hint)
        # Starts once the watermelon is sliced
        self.countdown.update(dt, playing and world.started)
        playing = playing and not self.countdown.running
        for event in world.update(dt, control.segments, playing):
            view.handle(event)
            play_event(event)
        view.update(world, control, dt)
        self.score = world.points
        if world.over:
            self.end_time += dt
            self.won = world.won
            if world.won and random.random() < 8 * dt:
                position = (
                    random.uniform(0.1, 0.9) * view.width,
                    random.uniform(0.1, 0.5) * view.height,
                )
                view.particles.burst(position, CONFETTI, 40, 500, 9, 1.2)
            limit = SHORT_END_DURATION if self.short else END_DURATION
            self.finished = self.end_time > limit

    def draw(self) -> None:
        screen, control, world = self.screen, self.control, self.world
        self.view.draw(world, control)
        self.view.draw_hud(world)
        hint = choose_hint(world, control)
        if world.over:
            draw_end(self.view, world)
        elif world.started and self.countdown.visible:
            self.countdown.draw(hint or "")
        elif hint in DRAWINGS:
            draw_pictogram(screen, hint)
        elif hint:
            self.view.draw_slice_demo(world, len(control.players) > 1)
            if len(control.players) == 1:  # It's even better together
                draw_pictogram(screen, TWO_PLAYERS, 0.86, 0.75)
        elif self.welcome_time > 0:
            draw_pictogram(screen, TWO_PLAYERS)
        if self.debug and control.people is not None:
            ages = " ".join(f"{player.age:.1f}" for player in control.players)
            hands = sum(hand.visible for hand in control.hands)
            text = f"players seen {ages} s ago, {hands} hands, "
            text += f"every {control.interval:.2f} s"
            image = get_font(32).render(text, True, WHITE)
            screen.blit(image, (10, self.view.height - 40))


def launch_fruit_ninja(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    return run_scene(
        FruitScene,
        lambda: create_camera_controller(),
        resolution,
        debug,
        audio,
        game_config,
        controller,
        log_performance,
    )

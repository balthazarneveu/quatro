"""A zebra gallops through a world of stripes, and hides in them when the lion goes by"""

import math
import random
from typing import List, Optional

import numpy as np
import pygame

from quatro.control.camera.fake import UP, WIDE, FakeBody
from quatro.games import zebra_world as world
from quatro.games.world_scene import WorldScene
from quatro.games.zebra_world import Hideout, ease, find_direction
from quatro.graphics.animation import zebra_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.animation.zebra_sprites import ACCENT, INK, PAPER, rainbow
from quatro.graphics.pictograms import RUN
from quatro.graphics.sparkles import Sparkles
from quatro.sound.sound import play_sound

GROUND = 1012  # Feet of the zebra, on a screen of 1280 lines
ZEBRA_X = 300  # Middle
KEYS_Y = 1000
PANEL_X = 360
HIDING = 110  # Closer than that to the middle, the large hill hides the other ones
FAR_LENGTH, NEAR_LENGTH = 1200, 1440  # Hills, before they are repeated
TREE_SPACING = 410
HINT_PLACE, HINT_SIZE = (176, 220), 260
CHIMES = tuple(f"chime_{index}" for index in range(5))
MELODY = (0, 2, 4, 2, 1, 3, 4, 3)
PALE_BLUE = (186, 226, 246)
# The color comes little by little, one part after each scene
SUN_PART, CLOUD_PART, TREE_PART, NEAR_PART, FAR_PART = range(5)
HERD = (  # x, feet, size, delay in seconds
    (80, 952, 0.5, 1.0),
    (640, 940, 0.5, 1.5),
    (360, 966, 0.5, 2.1),
    (190, 984, 0.66, 2.7),
    (430, 978, 0.66, 3.2),
)


class ZebraScene(WorldScene):
    MUSIC = "music_zebra"
    HINT = RUN
    HINT_Y = 0.9
    LOADING_COLOR = (190, 188, 196)
    SOUNDS = (
        "boing",
        "combo",
        "land",
        "lion_growl",
        "magic",
        "pop",
        "shimmer_win",
        "sparkle",
        "whoosh",
        *CHIMES,
    )

    def load(self) -> None:
        self.hideout = Hideout(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.phase = self.lion_phase = 0.0
        self.parts = [0.0] * 5  # Color of each part, 0 to 1
        self.flood = 0.0  # seconds since the beginning of the finale
        self.stripes: Optional[int] = None  # Of the zebra, and the previous ones
        self.old_stripes: Optional[int] = None
        self.change = 1.0
        self.waves: List[list] = []  # x, y, age, color: rings of paint
        self.keys_down: dict = {}  # Number of the key: seconds left
        self.still_time = 0.0
        self.hint_size = 0.0
        self.frame, self.painted = 0, set()  # Of the sceneries
        self.panel_color = 0.0  # After the lion
        self._load_scenery()
        self._load_animals()

    def _scale(self, image: pygame.Surface) -> pygame.Surface:
        if self.zoom != 1:
            image = pygame.transform.smoothscale_by(image, self.zoom)
        return compress(image)

    def _load_scenery(self) -> None:
        zoom = self.zoom
        self.sky = sprites.create_sky(self.width, round(930 * zoom), zoom)
        self.far = sprites.create_hills(FAR_LENGTH, 330, zoom, 1, 92)
        self.near = sprites.create_hills(NEAR_LENGTH, 290, zoom, 4, 70)
        self.front = sprites.create_hills(NEAR_LENGTH, 105, zoom, 7, 120)
        self.panels = [
            sprites.create_panel(direction, zoom)
            for direction in range(world.NUM_DIRECTIONS)
        ]
        self.trees = [sprites.create_tree(kind, zoom) for kind in range(3)]
        self.suns = [
            self._scale(sprites.create_sun(0, PAPER)),
            self._scale(sprites.create_sun(0, ACCENT)),
            self._scale(sprites.create_sun(1, (255, 204, 74))),
        ]
        self.clouds = [
            [sprites.create_cloud(size * zoom, seed, colored) for colored in (0, 1)]
            for seed, size in ((1, 1.0), (2, 0.72), (3, 0.56))
        ]
        self.key_width = round(world.KEY_WIDTH * zoom)
        self.keys = []
        for colored in (False, True):
            keys = sprites.create_keys(120, colored)
            size = sprites.NUM_KEYS * self.key_width, round(keys.get_height() * zoom)
            self.keys.append(pygame.transform.smoothscale(keys, size))

    def _load_animals(self) -> None:
        frames = [index / sprites.FRAMES for index in range(sprites.FRAMES)]
        pairs = [sprites.create_zebras(phase) for phase in frames]
        self.runs = [self._scale(image) for image, _ in pairs]
        bright = [image for _, image in pairs]
        self.bright_runs = [self._scale(image) for image in bright]
        self.small_runs = {
            size: [
                self._scale(pygame.transform.smoothscale_by(image, size))
                for image in bright[::2]
            ]
            for size in sorted({item[2] for item in HERD})
        }
        # Their transparency changes: no compression
        self.stands = {}
        for direction in (None, *range(world.NUM_DIRECTIONS)):
            image = sprites.create_zebra(None, direction)
            self.stands[direction] = pygame.transform.smoothscale_by(image, self.zoom)
        hidden = sprites.create_hidden_zebra()
        self.hidden = pygame.transform.smoothscale_by(hidden, self.zoom)
        self.feet = 1 - sprites.ZEBRA_FEET / sprites.ZEBRA_SIZE[1]
        walk = [sprites.create_lion(index / 8) for index in range(8)]
        self.lion_walk = [self._scale(image) for image in walk]
        self.lion_looks = [self._scale(sprites.create_lion(0, mood)) for mood in (1, 2)]
        self.happy_lion = [
            compress(pygame.transform.smoothscale_by(image, 0.74 * self.zoom))
            for image in (pygame.transform.flip(w, True, False) for w in walk[::2])
        ]
        self.hints = [
            sprites.create_hint(direction, round(HINT_SIZE * self.zoom))
            for direction in range(world.NUM_DIRECTIONS)
        ]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        hideout, motion = self.hideout, self.motion
        before = hideout.position
        gesture = find_direction(motion)
        jump = motion.jumped
        for event, detail in hideout.update(dt, gesture, motion.running, jump, playing):
            self._handle(event, detail)
        moved = hideout.position - before
        self.phase = (self.phase + moved / 330) % 1
        lion = hideout.lion
        if lion is not None and not hideout.lion_looks or hideout.finale:
            self.lion_phase = (self.lion_phase + 0.9 * dt) % 1
        if hideout.wanted != self.stripes:
            self.old_stripes, self.stripes = self.stripes, hideout.wanted
            self.change = 0.0
        self.change = min(1.0, self.change + dt / 0.35)
        for part in range(len(self.parts)):
            if hideout.painted > part:
                self.parts[part] = min(1.0, self.parts[part] + dt / 1.6)
        if hideout.finale:
            self.flood += dt
            if random.random() < 9 * dt:
                x, y = random.uniform(0, 1), random.uniform(0.2, 0.75)
                self.sparkles.add(x * self.width, y * self.height, 120)
        for wave in self.waves:
            wave[2] += dt
        self.waves = [wave for wave in self.waves if wave[2] < 1.1]
        self.keys_down = {k: t - dt for k, t in self.keys_down.items() if t > dt}
        self.sparkles.update(dt)
        asked = self._hint_visible()
        self.hint_size += ((1.0 if asked else 0.0) - self.hint_size) * min(1, 9 * dt)
        if playing:
            running = motion.running > 0.2 or hideout.stopped
            self.still_time = 0.0 if running else self.still_time + dt
            if self.still_time > 8 and not hideout.finale:
                self.still_time = 0.0
                self.show_hint(RUN, 2.0)
            if hideout.stopped and self.hint_time > 0 and self.play_time > 2:
                self.hint_time = 0.0
            if hideout.progress >= 1:
                self.win()

    def _hint_visible(self) -> bool:
        hideout = self.hideout
        early = world.ARRIVAL - 0.16 < hideout.scene_time < world.LION_OUT
        return early and not hideout.melted and not hideout.finale

    def _handle(self, event: str, detail) -> None:
        zoom = self.zoom
        x, y = ZEBRA_X * zoom, (GROUND - 180) * zoom
        if event == world.NOTE:
            self.keys_down[detail] = 0.22
            if detail % 2 == 0:
                play_sound(CHIMES[MELODY[detail // 2 % len(MELODY)]])
        elif event in (world.MELTED, world.HELPED):
            play_sound("magic" if event == world.MELTED else "whoosh")
            if event == world.MELTED:
                self.score += 1
                self._splash(x, y, [ACCENT, PAPER], 24)
        elif event == world.LION:
            play_sound("lion_growl")
        elif event == world.PAINTED:
            play_sound("combo")
            self._splash(x, y, [ACCENT, (255, 160, 130), PAPER], 46)
            self.waves.append([x, y, 0.0, ACCENT])
        elif event in (world.LEAPT, world.HOPPED):
            play_sound("boing" if event == world.LEAPT else "pop")
            if event == world.LEAPT:
                for _ in range(14):
                    self.sparkles.add(x, y, 300)
        elif event == world.LANDED:
            play_sound("land")
        elif event == world.FLOOD:
            play_sound("magic")
            play_sound("shimmer_win")
            self._splash(x, y, list(sprites.RAINBOW), 90)
            for index in range(5):  # Slow enough not to flash
                self.waves.append([x, y, -0.42 * index, rainbow(index / 5)])

    def _splash(self, x: float, y: float, colors, count: int) -> None:
        zoom = self.zoom
        self.particles.burst((x, y), colors, count, 620 * zoom, 15 * zoom, 1.0)

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 1.0) -> None:
        """x: middle, y: bottom (anchor = 1) or middle (0.5), for 1280 lines"""
        width, height = image.get_size()
        place = x * self.zoom - width / 2, y * self.zoom - anchor * height
        self.screen.blit(image, place)

    def _repeat(self, image, shift: float, y: float) -> None:
        """Fills the width. y: top"""
        x = -(shift * self.zoom % image.get_width())
        while x < self.width:
            self.screen.blit(image, (x, y * self.zoom))
            x += image.get_width()

    def _paint(self, stripes, *args, dark: float = 0.0) -> pygame.Surface:
        """Changes the colors of a scenery. They move slowly: one frame out of 3"""
        if (self.frame + id(stripes) // 64) % 3 == 0 or stripes not in self.painted:
            self.painted.add(stripes)
            palette = self._palette(*args)
            palette[: sprites.PHASES] += dark * (INK - palette[: sprites.PHASES])
            stripes.paint(palette)
        return stripes.image

    def _palette(self, part, flow: float, strength: float, delay: float, turn: float):
        """Colors of a scenery.

        Args:
            part: which gets the color after a scene
            flow: moves the stripes, slowly
            strength: contrast
            delay: in the finale
        """
        amount = ease(self.parts[part]) if part is not None else 0.0
        ink = mix(PAPER, mix(INK, ACCENT, 0.9 * amount), strength)
        flood = ease(self.flood, delay, delay + 1.8)
        paper, colors = PAPER, None
        if flood > 0:
            colors = [
                mix(ink, mix(PAPER, rainbow(turn + index / 4), strength), flood)
                for index in range(4)
            ]
        return sprites.create_palette(flow, ink, paper, 2.2, colors)

    def draw_world(self) -> None:
        hideout = self.hideout
        position = hideout.position
        self.frame += 1
        self._draw_sky()
        if abs(hideout.panel) > HIDING:
            far = self._paint(self.far, FAR_PART, 0.05 * self.time, 0.62, 1.0, 0.1)
            self._repeat(far, 0.07 * position, 610)
            near = self._paint(self.near, NEAR_PART, -0.06 * self.time, 0.84, 0.5, 0.45)
            self._repeat(near, 0.2 * position + 300, 725)
            self._draw_trees(0.42 * position)
        self._draw_panel()
        self._draw_herd()
        self._draw_ground(position)
        self._draw_zebra()
        self._draw_lion()
        # In the shade: it goes by quickly, a strong contrast would flicker
        front = self._paint(
            self.front,
            TREE_PART,
            0.0,
            1.0,
            0.2,
            0.8,
            dark=0.45 - 0.2 * ease(self.flood),
        )
        self._repeat(front, 1.12 * position, 1178)
        self._draw_waves()
        self.sparkles.draw(self.screen)

    def _draw_sky(self) -> None:
        flood = ease(self.flood, 1.4, 4.0)
        ink = mix(mix(PAPER, INK, 0.13), (255, 226, 190), 0.6 * ease(self.parts[0]))
        ink = mix(ink, PALE_BLUE, flood)
        paper = mix(PAPER, (226, 244, 252), flood)
        colors = None
        if flood > 0:  # Rainbow around the sun
            colors = [
                mix(ink, mix((255, 255, 255), rainbow(index / 4), 0.42), flood)
                for index in range(4)
            ]
        palette = sprites.create_palette(-0.05 * self.time, ink, paper, 1.5, colors)
        self.screen.blit(self.sky.paint(palette), (0, 0))
        x, y = sprites.SUN
        sun = 2 if self.flood > 1.2 else (1 if self.parts[SUN_PART] > 0.1 else 0)
        self._blit(self.suns[sun], x, y + 5 * math.sin(0.8 * self.time), 0.5)
        for index, images in enumerate(self.clouds):
            speed, height = (13, 8, 5)[index], (395, 110, 520)[index]
            shift = speed * self.time + (0.03 - 0.008 * index) * self.hideout.position
            x = 860 - (shift + (520, 760, 160)[index]) % 1010
            bright = self.flood > 0.8 + 0.5 * index
            self._blit(images[bright], x, height + 6 * math.sin(self.time + index), 0.5)

    def _draw_trees(self, shift: float) -> None:
        images = [
            self._paint(tree, TREE_PART, 0.1 * self.time, 1.0, 0.3 * kind, 0.3 * kind)
            for kind, tree in enumerate(self.trees)
        ]
        for index in range(int((shift - 130) // TREE_SPACING), 99999):
            x = TREE_SPACING * index + 70 * math.sin(5 * index) - shift + 200
            if x > 850:
                break
            self._blit(images[index * 2 % 3], x, KEYS_Y + 6 - 12 * (index % 2))

    def _draw_panel(self) -> None:
        hideout = self.hideout
        x = PANEL_X + hideout.panel
        half = sprites.PANEL_SIZE[0] / 2
        if not -half < x < 720 + half:
            return
        # Calm when the zebra is there, and its stripes are at the same place
        painted = world.PAINTED in hideout.passed
        self.panel_color = min(1.0, self.panel_color + 0.05) if painted else 0.0
        ink = mix(INK, ACCENT, ease(self.panel_color))
        palette = sprites.create_palette(0.0, ink, PAPER, 2.4)
        self._blit(self.panels[hideout.direction].paint(palette), x, KEYS_Y + 2)

    def _draw_ground(self, position: float) -> None:
        zoom, width = self.zoom, self.key_width
        bright = self.flood > 0.3
        shift = position - ZEBRA_X
        below = pygame.Rect(0, 1170 * zoom, self.width, self.height)
        self.screen.fill(INK, below)
        self._repeat(self.keys[bright], shift * width / 120 / zoom, KEYS_Y)
        top = KEYS_Y * zoom
        for key in self.keys_down:
            x = (key * 120 - shift) * zoom
            part = pygame.Rect(x, top, width, round(180 * zoom))
            image = pygame.Surface(part.size)
            image.fill(INK)
            self._draw_key(image, key, bright)
            self.screen.blit(image, part)
        gap = self.hideout.gap
        if gap is None or not -200 < gap - shift < 900:
            return
        x = (gap - shift) * zoom
        rect = pygame.Rect(0, 0, 150 * zoom, 178 * zoom)
        rect.midtop = x, top - 2
        pygame.draw.rect(self.screen, INK, rect)
        for side in (-1, 1):  # Somebody lives there
            eye = pygame.Vector2(x + side * 24 * zoom, top + 92 * zoom)
            if (self.time + gap) % 3 < 0.16:
                continue
            pygame.draw.circle(self.screen, PAPER, eye, 17 * zoom)
            look = (-7 * zoom, -5 * zoom)
            pygame.draw.circle(self.screen, INK, eye + look, 8 * zoom)

    def _draw_key(self, image, key: int, bright: bool) -> None:
        """Pressed"""
        width, height = image.get_size()
        index = key % sprites.NUM_KEYS
        color = rainbow(index / sprites.NUM_KEYS) if bright else ACCENT
        zoom = self.zoom
        rect = pygame.Rect(3, 16 * zoom, width - 6, height - 18 * zoom)
        radius = round(16 * zoom)
        pygame.draw.rect(image, color, rect, border_radius=radius)
        black, tall = (side * zoom for side in sprites.BLACK_KEY)
        for place, near in ((0, index - 1), (width, index)):
            if near in (0, 1, 3, 4, 5):
                part = pygame.Rect(place - black / 2, 0, black, tall)
                pygame.draw.rect(image, INK, part, border_radius=round(12 * zoom))

    def _draw_zebra(self) -> None:
        hideout = self.hideout
        bright = self.flood > 0.15
        y = GROUND - hideout.height
        shade = pygame.Rect(0, 0, 250 * self.zoom, 20 * self.zoom)
        shade.center = ZEBRA_X * self.zoom, (GROUND + 2) * self.zoom
        if hideout.hidden < 0.3 and hideout.height < 30:
            pygame.draw.ellipse(self.screen, mix(INK, PAPER, 0.25), shade)
        if hideout.stopped and hideout.speed < 60:
            self._draw_standing_zebra(y)
            return
        runs = self.bright_runs if bright else self.runs
        image = runs[int(self.phase * sprites.FRAMES) % sprites.FRAMES]
        if hideout.jump is not None:
            image = runs[3]
        self._blit(image, ZEBRA_X, y + self.feet * sprites.ZEBRA_SIZE[1])

    def _draw_standing_zebra(self, y: float) -> None:
        """The stripes change, then only the eyes are left"""
        hidden = ease(self.hideout.hidden, 0.05, 0.9)
        y += self.feet * sprites.ZEBRA_SIZE[1]
        if hidden < 1:
            if self.change < 1:
                old = self.stands[self.old_stripes]
                old.set_alpha(round(255 * (1 - hidden)))
                self._blit(old, ZEBRA_X, y)
            image = self.stands[self.stripes]
            image.set_alpha(round(255 * ease(self.change) * (1 - hidden)))
            self._blit(image, ZEBRA_X, y)
        if hidden > 0:
            self.hidden.set_alpha(round(255 * hidden))
            self._blit(self.hidden, ZEBRA_X, y)

    def _draw_lion(self) -> None:
        hideout = self.hideout
        lion = hideout.lion
        if lion is None:
            return
        x = 560 + (400 * lion if lion > 0 else 800 * lion)
        image = self.lion_walk[int(8 * self.lion_phase) % 8]
        if hideout.lion_looks:
            looks = world.LION_LEAVES - world.LION_LOOKS
            ratio = (hideout.scene_time - world.LION_LOOKS) / looks
            image = self.lion_looks[ratio > 0.62]
            x += 5 * math.sin(4 * self.time)
        self._blit(image, x, 1044)

    def _draw_herd(self) -> None:
        """Everybody gallops in the colors"""
        if not self.hideout.finale:
            return
        for index, (x, feet, size, delay) in enumerate(HERD):
            x -= 900 * (1 - ease(self.flood, delay, delay + 2.6))
            x += 24 * math.sin(0.9 * self.time + 2 * index)
            images = self.small_runs[size]
            frame = int((self.phase + 0.21 * index) * len(images)) % len(images)
            lower = self.feet * sprites.ZEBRA_SIZE[1] * size
            self._blit(images[frame], x, feet + lower)
        # The lion has understood nothing, but it is happy
        x = 585 - 900 * (1 - ease(self.flood, 3.8, 6.0)) + 18 * math.sin(self.time)
        hop = 26 * abs(math.sin(5 * self.time))
        image = self.happy_lion[int(8 * self.lion_phase) % 4]
        self._blit(image, x, 1016 - hop)

    def _draw_waves(self) -> None:
        for x, y, age, color in self.waves:
            if age <= 0:
                continue
            ratio = age / 1.1
            radius = 60 + 900 * ratio
            width = max(1, round(46 * (1 - ratio) * self.zoom))
            pygame.draw.circle(self.screen, color, (x, y), radius * self.zoom, width)

    def draw_hud(self) -> None:
        """The gesture, and how long it is already held"""
        if self.hint_size < 0.05 or self.over:
            return
        hideout = self.hideout
        images = self.hints[hideout.direction]
        image = images[int(5 * self.time) % len(images)]
        size = self.hint_size
        center = np.array(HINT_PLACE) * self.zoom
        if size < 0.97:
            image = pygame.transform.smoothscale_by(image, size)
        self.screen.blit(image, image.get_rect(center=center))
        held = min(hideout.held / world.HOLD, 1.0)
        if held > 0.05:
            side = (HINT_SIZE + 22) * self.zoom
            rect = pygame.Rect(0, 0, side, side)
            rect.center = center
            start = math.pi / 2
            width = max(2, round(13 * self.zoom))
            end = start + 2 * math.pi * held
            pygame.draw.arc(self.screen, ACCENT, rect, start, end, width)

    def autopilot(self, body: FakeBody) -> None:
        """Runs, jumps, and takes the direction of the stripes"""
        hideout = self.hideout
        body.stop()
        body.lean = 0.0
        if hideout.stopped:
            if hideout.scene_time < world.ARRIVAL + 0.08:
                return
            if hideout.direction == world.WAVES:
                body.flap(self.time)
            else:
                body.hands = {
                    world.VERTICAL: UP,
                    world.HORIZONTAL: WIDE,
                    world.RISING: ((-1.0, 1.0), (1.0, -1.1)),
                    world.FALLING: ((-1.0, -1.1), (1.0, 1.0)),
                }[hideout.direction]
            return
        ahead = hideout.gap - hideout.position if hideout.gap else 999
        if 0 < ahead < world.NEAR + 0.75 * hideout.speed and not hideout.leap_done:
            body.jump = 0.6
        else:
            body.run(self.time)

"""The child is an elephant: an arm is its trunk, and the ears flap. A day in the savannah."""

import math
import random
from typing import List

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import elephant_world as world
from quatro.games.elephant_world import Parade, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import elephant_sprites as sprites
from quatro.graphics.animation.elephant_sprites import HAPPY, NORMAL, OPEN
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, FLAP, LEFT_RIGHT, TOUCH
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
HORIZON, PATH = 640, 930  # On a screen of 1280 lines
GROUND = 1216  # Feet of the elephant
HEAD_Y = 828
SPACING = 1000  # Pixels between two places
STRIP = 960  # Width of the images which are repeated
HERD = ((96, 690, 0.8), (596, 684, 0.9), (236, 668, 0.56), (478, 664, 0.5))  # x, feet
NECK = 36  # Number of circles of the trunk
TINTS = 10  # Steps between the day and the evening
FLIES, CLOUDS, MAX_DROPS = 9, 10, 170
BUTTERFLIES = ((255, 176, 70), (255, 120, 160), (120, 200, 255), (190, 140, 250))
CHIMES = tuple(f"chime_{index}" for index in range(5))
WATER = ((206, 236, 250), (255, 255, 255), (150, 206, 240))
DUST = ((236, 196, 138), (216, 164, 110), (250, 222, 170))
CROWN = ((255, 126, 150), (255, 196, 90), (250, 246, 255))


def bezier(a, b, c, d, count: int) -> List[Vector]:
    points = []
    for index in range(count + 1):
        t = index / count
        s = 1 - t
        points.append(a * s**3 + b * 3 * s * s * t + c * 3 * s * t * t + d * t**3)
    return points


class ElephantScene(WorldScene):
    MUSIC = "music_elephant"
    HINT = LEFT_RIGHT  # One arm is the trunk
    HINT_Y = 0.115  # In the sky
    SOUNDS = (
        "boing",
        "combo",
        "flap",
        "land",
        "magic",
        "pop",
        "sparkle",
        "splash",
        "trumpet",
        "whoosh",
        "shimmer_win",
        *CHIMES,
    )
    LOADING_COLOR = (250, 214, 150)

    def load(self) -> None:
        self.parade = Parade(self.duration)
        self.sparkles = Sparkles(self.zoom)
        self.drops: List[list] = []  # x, y, vx, vy, size, color
        self.hearts: List[list] = []  # x, y, age
        self.waves: List[list] = []  # x, y, age: voices
        self.gusts: List[float] = []  # Ages
        self.joy = [0.0, 0.0]  # Of the baby and of the friends, in seconds
        self.blink = 3.0
        self.ear_swing = self.ear_speed = 0.0
        self.bulge = 1.0  # Side of the curve of the trunk
        self.phase = 0.0  # Of the steps
        self.shake = 0.0
        self.crown_time = 0.0
        self.jet = Vector(0, -620)  # Speed of the water
        self.notes = 0
        self.still_time = 0.0
        self.tint = 0
        self.tint_queue: List[str] = []
        self.meerkats: List[list] = []  # Age since they started to run
        rng = random.Random(4)
        self.clouds = [
            [rng.uniform(0, 1), rng.uniform(0.3, 1.02), rng.uniform(0.7, 1.4), index]
            for index in range(CLOUDS)
        ]
        self.flies = [rng.uniform(0, 100) for _ in range(FLIES)]
        # Place, and time before they arrive
        self.butterflies = [Vector(-60 - 90 * i, 500) for i in range(6)]
        self._load_land()
        self._load_elephant()
        self._load_friends()

    def _scale(self, image, size: float = 1.0) -> pygame.Surface:
        return compress(scaled(image, size * self.zoom))

    def _size(self, *sides) -> tuple:
        return tuple(max(1, round(side * self.zoom)) for side in sides)

    def _load_land(self) -> None:
        zoom = self.zoom
        horizon = self._size(HORIZON)[0]
        self.skies = [
            sprites.create_sky(evening, self.width, horizon, zoom)
            for evening in (False, True)
        ]
        self.sky = self.skies[0].copy()
        yellow, green = ((232, 190, 104), (190, 166, 88)), (
            (214, 166, 84),
            (246, 206, 120),
        )
        self.day = {
            "plain": scaled(sprites.create_plain(STRIP, PATH - HORIZON + 20), zoom),
            "trees": scaled(sprites.create_trees(STRIP, 190), zoom),
            "path": scaled(sprites.create_path(STRIP, 1280 - PATH), zoom),
            "grass": scaled(sprites.create_grass(STRIP, 76, yellow, 3), zoom),
            "front": scaled(
                sprites.create_grass(STRIP, 96, ((150, 108, 74), (196, 140, 78)), 9),
                zoom,
            ),
        }
        self.day["bushes"] = scaled(sprites.create_grass(STRIP, 60, green, 6), zoom)
        self.opaque = ("plain", "path")
        for name in self.opaque:
            self.day[name] = self.day[name].convert()
        self.land = {}
        for name in self.day:
            self._tint_land(name, 0.0)
        self.baobab = self._scale(sprites.create_baobab())
        self.water = self._scale(sprites.create_water(720, 300))
        color = (88, 34, 74)
        self.herd = [
            [
                [
                    self._scale(
                        self._face(sprites.create_herd(up, color, size < 0.6), x), size
                    )
                    for up in (False, True)
                ]
            ][0]
            for x, _, size in HERD
        ]
        self.dust = [
            scaled(sprites.create_dust(size, color, seed), zoom)
            for seed, (size, color) in enumerate(
                ((460, (238, 200, 140)), (380, (222, 176, 118)), (420, (246, 216, 160)))
            )
        ]
        self.puffs = [
            scaled(sprites.create_dust(size, (238, 200, 150), 7), zoom)
            for size in (60, 100, 150)
        ]
        self.fly_images = [self._scale(sprites.create_fly(up)) for up in (True, False)]

    @staticmethod
    def _face(image, x: float) -> pygame.Surface:
        """Towards the middle"""
        return pygame.transform.flip(image, True, False) if x < 360 else image

    def _tint_land(self, name: str, ratio: float) -> None:
        image = self.day[name]
        image = sprites.tint(image, ratio) if ratio else image.copy()
        self.land[name] = image if name in self.opaque else compress(image)

    def _load_elephant(self) -> None:
        zoom = self.zoom
        self.bodies = [
            self._scale(sprites.create_body(step / 2)) for step in range(-2, 3)
        ]
        self.heads = [self._scale(sprites.create_head(f)) for f in (NORMAL, HAPPY)]
        self.ears = []  # [side][opening][angle]: image, shift of its center
        ears = [scaled(image, zoom) for image in sprites.create_ears()]
        root = Vector(sprites.EAR_ROOT)
        for side in (-1, 1):
            images = []
            for ear in ears:
                turned = []
                for angle in range(-16, 17, 8):
                    image = ear if side > 0 else pygame.transform.flip(ear, True, False)
                    width, height = image.get_size()
                    arm = Vector(width / 2 - root.x * zoom, height / 2 - root.y * zoom)
                    arm.x *= side
                    image = pygame.transform.rotozoom(image, -side * angle, 1.0)
                    turned.append((compress(image), arm.rotate(side * angle)))
                images.append(turned)
            self.ears.append(images)
        self.crown = self._scale(sprites.create_crown(CROWN), 0.94)

    def _load_friends(self) -> None:
        faces = (NORMAL, HAPPY, OPEN)
        self.babies = [self._scale(sprites.create_baby(face), 0.96) for face in faces]
        self.friends = [
            self._scale(sprites.create_friends(face), 0.94) for face in faces
        ]
        self.runners = [
            self._scale(sprites.create_meerkat(index / 6)) for index in range(6)
        ]
        self.giraffes = [
            self._scale(sprites.create_giraffe(kiss), 1.0) for kiss in (False, True)
        ]
        fruit = sprites.create_fruit()
        self.fruits = [self._scale(fruit, 0.2 + 0.1 * index) for index in range(9)]
        self.wings = [
            [
                self._scale(sprites.create_butterfly(color, opened))
                for opened in (1.0, 0.6, 0.15, 0.6)
            ]
            for color in BUTTERFLIES
        ]
        log = scaled(sprites.create_log(), self.zoom)
        self.logs = [
            compress(pygame.transform.rotozoom(log, 15 * index, 1.0))
            for index in range(24)
        ]
        self.heart_images = [self._scale(sprites.create_heart(s)) for s in (30, 46, 62)]

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, parade = self.motion, self.parade
        hands = [None if hand is None else (hand.x, hand.y) for hand in motion.hands]
        if motion.body_control is None and not motion.arms_up:  # Keyboard
            hands = [(1.5 * motion.lean, 0.9 - 1.9 * abs(motion.lean)), None]
        events = parade.update(
            dt,
            hands,
            motion.spread if motion.arms_wide else 0.0,
            motion.flapped,
            motion.energy,
            motion.jumped or (motion.running > 0.6 and parade.chapter < world.WATER),
            motion.arms_up,
            playing,
        )
        for event, detail in events:
            self._handle(event, detail)
        self.score = parade.fed + parade.passed
        self._move_ears(dt)
        self._move_small_things(dt)
        self.phase += 1.3 * parade.walking * dt
        self._tint_everything()
        if playing:
            self._help(dt)
            if parade.progress >= 1:
                self.win()

    def _help(self, dt: float) -> None:
        """The gesture of each chapter, when the child does not find it"""
        parade = self.parade
        self.still_time += dt
        active = self.motion.energy > 0.25 or parade.waiting < 2.0
        if not parade.there or active:
            self.still_time = 0.0
        if self.still_time < 1.0 or self.hint_time > 0:
            return
        self.still_time = -3.0
        hints = {
            world.TREE: LEFT_RIGHT,
            world.STORM: FLAP if parade.storm else None,
            world.LOG: TOUCH if parade.log_state != "thrown" else None,
            world.GIRAFFE: LEFT_RIGHT if not parade.kissed else None,
            world.WATER: ARMS_UP if parade.calls < 2 and not parade.chorus else None,
        }
        if hints[parade.chapter]:
            self.show_hint(hints[parade.chapter], 2.6)

    def _handle(self, event: str, detail) -> None:
        zoom, parade = self.zoom, self.parade
        tip = Vector(parade.tip) * zoom
        if event == world.GRABBED:
            play_sound("pop")
            self._sparkle(tip, 8)
        elif event == world.FED:
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
            self.joy[detail] = 1.5
            mouth = world.FRIENDS if detail else world.BABY
            place = Vector(mouth) * zoom
            self.particles.burst(
                place, ((255, 164, 76), (255, 226, 160)), 14, 260 * zoom, 8 * zoom, 0.6
            )
            self.hearts.append([mouth[0], mouth[1] - 130, 0.0])
        elif event == world.STOMPED:
            play_sound("land")
            self.shake = 0.5
            for side in (-1, 1):
                for _ in range(4):
                    self._add_drop(360 + side * 118, GROUND, DUST, 320, 11)
        elif event == world.GUSTED:
            play_sound("flap")
            self.gusts.append(0.0)
        elif event == world.CLEAR:
            play_sound("magic")
            self.joy = [2.5, 2.5]
            self._sparkle(Vector(360, 640) * zoom, 24, 620)
        elif event == world.LIFTED:
            play_sound("boing")
            self.joy[1] = 2.0
        elif event == world.PASSED:
            self.meerkats.append([0.0])
            self.notes = (self.notes + 1) % len(CHIMES)
            play_sound(CHIMES[self.notes])
        elif event == world.THROWN:
            play_sound("whoosh")
            play_sound("combo")
            self.joy = [2.0, 2.0]
        elif event == world.KISSED:
            play_sound("sparkle")
            play_sound("combo")
            self.crown_time = 0.01
            self.joy = [2.5, 2.5]
            for index in range(5):
                x = world.NOSE[0] + random.uniform(-90, 60)
                self.hearts.append([x, world.NOSE[1] - 20 * index, -0.14 * index])
        elif event == world.CALLED:
            play_sound("trumpet")
            self.waves.append([parade.tip[0], parade.tip[1], 0.0])
        elif event == world.ANSWERED:
            if parade.chapter == world.WATER:
                x, y, size = HERD[detail]
                self.waves.append([x, y - 130 * size, 0.2])
                play_sound("splash" if detail % 2 else CHIMES[detail])
            else:
                play_sound(CHIMES[detail])
        elif event == world.ARRIVED:
            play_sound("magic")
            self.joy = [3.0, 3.0]
        elif event == world.CHORUS:
            play_sound("shimmer_win")
            self.joy = [9.0, 9.0]

    def _sparkle(self, place, count: int, spread: float = 300) -> None:
        for _ in range(count):
            self.sparkles.add(place.x, place.y, spread)

    def _add_drop(self, x, y, colors, speed, size, direction=None) -> None:
        if len(self.drops) >= MAX_DROPS:
            return
        if direction is None:
            direction = Vector(0, -1).rotate(random.uniform(-75, 75))
        velocity = direction * speed * random.uniform(0.75, 1.1)
        size *= random.uniform(0.6, 1.2)
        color = random.choice(colors)
        self.drops.append([x, y, velocity.x, velocity.y, size, color])

    def _move_ears(self, dt: float) -> None:
        """Elastic: they swing after each move of the arms"""
        motion = self.motion
        hands = [hand.y for hand in motion.hands if hand is not None]
        height = sum(hands) / len(hands) if hands else 0.6
        target = -0.9 * min(max(height, -1), 1) * self.parade.ears
        target += 0.16 * math.sin(1.9 * self.time)
        target += 0.3 * self.parade.walking * math.sin(2 * math.tau * self.phase)
        steps = max(1, math.ceil(dt / 0.012))
        for _ in range(steps):
            pull = 210 * (target - self.ear_swing) - 15 * self.ear_speed
            self.ear_speed += pull * dt / steps
            self.ear_swing += self.ear_speed * dt / steps

    def _move_small_things(self, dt: float) -> None:
        parade = self.parade
        self.joy = [max(0.0, left - dt) for left in self.joy]
        self.shake = max(0.0, self.shake - dt)
        self.blink -= dt
        if self.blink < -0.13:
            self.blink = random.uniform(1.5, 4.5)
        if self.crown_time:
            self.crown_time += dt
        scroll = 1000 * parade.walking * dt * 0.3
        if parade.spray:
            self._spray_water(dt)
        for drop in self.drops:
            drop[3] += 900 * dt
            drop[0] += drop[2] * dt - scroll
            drop[1] += drop[3] * dt
        self.drops = [drop for drop in self.drops if drop[1] < 1290]
        for items in (self.hearts, self.waves):
            for item in items:
                item[2] += dt
        self.hearts = [heart for heart in self.hearts if heart[2] < 1.5]
        self.waves = [wave for wave in self.waves if wave[2] < 1.1]
        self.gusts = [age + dt for age in self.gusts if age + dt < 0.6]
        for runner in self.meerkats:
            runner[0] += dt
        wind = 0.14 + 0.5 * (1 - parade.storm)
        for cloud in self.clouds:
            cloud[0] = (cloud[0] + wind * cloud[2] * dt) % 1
        side = parade.tip[0] - world.BASE[0]
        target = 1.0 if side > 0 else -1.0
        if abs(side) < 60:
            target = math.copysign(1.0, self.bulge)
        self.bulge += (target - self.bulge) * min(1.0, 7 * dt)
        self._move_butterflies(dt)
        self.sparkles.update(dt)

    def _move_butterflies(self, dt: float) -> None:
        """After the storm, they follow the trunk until the evening"""
        parade = self.parade
        if parade.storm > 0:
            return
        leaving = parade.spray
        for index, place in enumerate(self.butterflies):
            turn = (1.5 + 0.17 * index) * self.time + 1.05 * index
            radius = 62 + 17 * (index % 3)
            target = Vector(parade.tip) + (0, -40)
            target += (radius * math.cos(turn), 0.8 * radius * math.sin(1.3 * turn))
            if leaving:
                target = Vector(-300 if index % 2 else 1020, 200)
            speed = 1.1 if leaving else 2.6 - 0.2 * index
            place += (target - place) * min(1.0, speed * dt)

    def _spray_water(self, dt: float) -> None:
        """Out of the trunks, in the direction of their tips"""
        points = self.trunk_points()
        direction = points[-1] - points[-4]
        if direction.length() == 0:
            return
        direction.normalize_ip()
        direction = (direction + Vector(0, -0.5)).normalize()
        strong = self.parade.call > 0 or self.over
        self.jet = direction * (860 if strong else 620)
        count = (105 if strong else 64) * dt
        for _ in range(int(count + random.random())):
            turned = direction.rotate(random.uniform(-9, 9))
            speed = 860 if strong else 620
            self._add_drop(*points[-1], WATER, speed, 12, turned)
        for index, left in enumerate(self.parade.spraying):
            if (left > 0 or self.over) and random.random() < 24 * dt:
                x, y, size = HERD[index]
                side = 1 if x < 360 else -1
                place = x + side * 132 * size, y - 250 * size
                turned = Vector(0.36 * side, -1).rotate(random.uniform(-9, 9))
                self._add_drop(*place, WATER, 560 * size, 9 * size + 2, turned)

    def _tint_everything(self) -> None:
        """One image at each frame"""
        step = round(self.parade.evening * TINTS)
        if step != self.tint and not self.tint_queue:
            self.tint = step
            self.tint_queue = ["sky", *self.day]
        if not self.tint_queue:
            return
        name, ratio = self.tint_queue.pop(0), self.tint / TINTS
        if name != "sky":
            self._tint_land(name, ratio)
            return
        self.sky.blit(self.skies[0], (0, 0))
        self.skies[1].set_alpha(round(255 * ratio))
        self.sky.blit(self.skies[1], (0, 0))
        self.skies[1].set_alpha(None)

    # Drawing

    def _blit(self, image, x: float, y: float, anchor: float = 0.5) -> None:
        """x: middle, y: middle (anchor = 0.5) or bottom (1), for 1280 lines"""
        width, height = image.get_size()
        place = x * self.zoom - width / 2, y * self.zoom - anchor * height
        self.screen.blit(image, place)

    def _repeat(self, name: str, shift: float, y: float) -> None:
        image = self.land[name]
        x = -(shift * self.zoom % image.get_width())
        while x < self.width:
            self.screen.blit(image, (x, y * self.zoom))
            x += image.get_width()

    def _place(self, chapter: int) -> float:
        """Middle of the scenery of a chapter on the screen"""
        return 360 + SPACING * (chapter - self.parade.walk)

    def draw_world(self) -> None:
        parade = self.parade
        shift = SPACING * parade.walk
        trembling = 9 * math.sin(60 * self.time) * self.shake / 0.5
        self.screen.blit(self.sky, (0, 0))
        self._repeat("plain", 0.22 * shift, HORIZON - 4)
        self._repeat("trees", 0.16 * shift, HORIZON - 168)
        self._draw_waterhole()
        self._repeat("bushes", 0.5 * shift, PATH - 130)
        x = self._place(world.TREE)
        if x > -460:
            self._blit(self.baobab, x + 0.4 * trembling, PATH + 30, 1.0)
            self._draw_fruits(x)
        self._repeat("path", shift, PATH + 0.3 * trembling)
        self._repeat("grass", shift, PATH - 62)
        self._draw_giraffe()
        self._draw_elephant(trembling)
        self._draw_friends()
        self._draw_log()
        self._draw_trunk()
        if parade.held is not None:
            self._blit(self.fruits[8], parade.tip[0], parade.tip[1] + 14)
        self._repeat("front", 1.25 * shift, 1280 - 64)
        if parade.chapter == world.STORM:
            self._draw_storm()
        self._draw_small_things()

    def _draw_waterhole(self) -> None:
        x = self._place(world.WATER)
        if x > 1100:
            return
        self._blit(self.water, x, HORIZON + 24, 0)
        for index, (place, feet, size) in enumerate(HERD):
            up = self.parade.spraying[index] > 0 or self.over
            sway = 5 * math.sin(1.1 * self.time + 2 * index)
            image = self.herd[index][up]
            self._blit(image, x - 360 + place + sway, feet, 1.0)

    def _draw_fruits(self, x: float) -> None:
        for index, fruit in enumerate(self.parade.fruits):
            if fruit.state == "trunk" or fruit.size <= 0.05:
                continue
            swing = 5 * math.sin(1.6 * self.time + index)
            image = self.fruits[min(8, int(8 * fruit.size))]
            shift = x - 360 if fruit.state == "tree" else 0
            self._blit(image, fruit.x + shift + swing, fruit.y)

    def _draw_giraffe(self) -> None:
        here = self.parade.giraffe
        if here <= 0:
            return
        kissed = self.parade.kissed
        image = self.giraffes[kissed]
        # Nose at (84, 154) in the image
        sway = 7 * math.sin(1.3 * self.time)
        x = world.NOSE[0] + 126 + 420 * (1 - here) + sway
        y = world.NOSE[1] + 226 - 180 * (1 - here) + 0.6 * sway
        self._blit(image, x, y)

    def _draw_elephant(self, trembling: float) -> None:
        parade = self.parade
        step = math.sin(math.tau * self.phase) * min(1.0, 1.6 * parade.walking)
        if parade.stomp > 0:
            step = math.sin(math.pi * parade.stomp / world.STOMP_TIME)
        image = self.bodies[round(2 * step) + 2]
        breath = 3 * math.sin(1.4 * self.time)
        self._blit(image, 360, GROUND, 1.0)
        bob = self._bob()
        opened = min(max(0.34 + 0.72 * parade.ears, 0.0), 1.0)
        # Flapping ears also look narrower when they come to the front
        opened -= 0.3 * min(abs(self.ear_speed) / 14, 1.0)
        level = min(
            max(round(opened * (sprites.NUM_EARS - 1)), 0), sprites.NUM_EARS - 1
        )
        angle = min(max(round(2 - 2.2 * self.ear_swing), 0), 4)
        for index, side in enumerate((-1, 1)):
            image, arm = self.ears[index][level][angle]
            center = (
                Vector(360 + side * 92, HEAD_Y - 62 + bob + breath) * self.zoom + arm
            )
            self.screen.blit(image, image.get_rect(center=center))
        happy = parade.call > 0 or self.over or max(self.joy) > 0.8 or self.blink < 0
        self._blit(self.heads[happy], 360, HEAD_Y + bob)
        if self.crown_time:
            fall = 1 - ease(self.crown_time, 0.25, 0.8)
            self._blit(self.crown, 360 + 150 * fall, HEAD_Y - 142 + bob - 190 * fall)

    def _bob(self) -> float:
        bob = 5 * math.sin(1.4 * self.time)
        walking = self.parade.walking
        return bob + 9 * walking * math.sin(2 * math.tau * self.phase)

    def trunk_points(self) -> List[Vector]:
        """Goes down, then curls around the face towards the tip"""
        base = Vector(360, HEAD_Y + 66 + self._bob())
        tip = Vector(self.parade.tip)
        speed = Vector(self.parade.velocity) * 0.05
        high = ease(980 - tip.y, 0, 330)  # Above the face
        side = self.bulge
        out = Vector(side * (30 + 255 * high), 120 + 150 * high)
        curl = Vector(side * (14 + 120 * high), -70 + 260 * high)
        return bezier(base, base + out, tip + curl - speed, tip, NECK)

    def _draw_trunk(self) -> None:
        zoom, screen = self.zoom, self.screen
        ink, skin, shade, light = sprites.trunk_colors()
        points = self.trunk_points()
        blow = 1.5 * self.parade.call if self.parade.call else 0.0
        sizes = []
        for index in range(len(points)):
            ratio = index / NECK
            size = 47 - 24 * ratio**0.8
            if blow:  # A swelling runs along the trunk
                size += 7 * max(0.0, math.cos(9 * ratio - 14 * self.time))
            sizes.append(size)
        normals = []
        for before, after in zip(points[:1] + points, points[1:] + points[-1:]):
            along = after - before
            along = along.normalize() if along.length() else Vector(0, 1)
            normals.append(Vector(-along.y, along.x))

        def tube(color, first, part, shift=0.0, grow=0.0) -> None:
            """shift: towards the light"""
            edges, previous = [], None
            for index in range(first, len(points)):
                radius = (part * sizes[index] + grow) * zoom
                move = Vector(shift, 0.8 * shift) * sizes[index]
                center = (points[index] - move) * zoom
                side = radius * normals[index]
                if previous is not None:
                    quad = (*previous, center - side, center + side)
                    pygame.draw.polygon(screen, color, quad)
                if index % 3 == 0 or index == first or index == NECK:
                    edges.append((center, radius))
                previous = center + side, center - side
            for center, radius in edges:  # Round, where it bends
                pygame.draw.circle(screen, color, center, radius)

        # No contour at the root: it belongs to the head
        tube(ink, 3, 1.0, grow=4.5)
        tube(shade, 0, 1.0)
        tube(skin, 0, 0.84, 0.14)
        tube(light, 2, 0.26, 0.42)
        for index in range(4, NECK - 2, 3):  # Folds
            along = points[index + 1] - points[index - 1]
            if along.length() == 0:
                continue
            across = Vector(-along.y, along.x).normalize() * 0.72 * sizes[index]
            bend = along.normalize() * 0.22 * sizes[index]
            fold = [
                points[index] - across,
                points[index] + bend,
                points[index] + across,
            ]
            fold = [point * zoom for point in fold]
            pygame.draw.lines(screen, shade, False, fold, max(1, round(4 * zoom)))
        if self.parade.spray:
            self._draw_jet(points[-1])
        self._draw_tip(points, sizes[-1])

    def _draw_jet(self, start: Vector) -> None:
        """Beginning of the water, before it breaks into drops"""
        zoom = self.zoom
        for color, part in ((WATER[2], 1.0), (WATER[0], 0.72), (WATER[1], 0.36)):
            for step in range(13):
                time = 0.013 * step
                wave = 3 * math.sin(30 * self.time - 1.1 * step) * step / 13
                place = start + self.jet * time + (wave, 450 * time**2)
                size = part * (10 + 0.8 * step - 0.09 * step**2)
                pygame.draw.circle(self.screen, color, place * zoom, size * zoom)

    def _draw_tip(self, points, size: float) -> None:
        """Pink, with two nostrils and a small finger"""
        zoom = self.zoom
        along = points[-1] - points[-3]
        along = along.normalize() if along.length() else Vector(0, 1)
        center = points[-1] + 0.3 * size * along
        across = Vector(-along.y, along.x)
        circle = pygame.draw.circle
        finger = center + 0.62 * size * along - 0.35 * size * across
        for color, grow in ((sprites.INK, 4.5), (sprites.SKIN, 0)):
            circle(self.screen, color, finger * zoom, (0.42 * size + grow) * zoom)
            circle(self.screen, color, center * zoom, (0.92 * size + grow) * zoom)
        circle(self.screen, sprites.PINK, center * zoom, 0.66 * size * zoom)
        for side in (-1, 1):
            place = center + 0.27 * side * size * across + 0.05 * size * along
            circle(self.screen, (150, 84, 110), place * zoom, 0.17 * size * zoom)

    def _draw_friends(self) -> None:
        parade = self.parade
        held = parade.held is not None
        for index, (images, x) in enumerate(((self.babies, 590), (self.friends, 118))):
            mouth = (world.BABY, world.FRIENDS)[index]
            near = held and world.distance(parade.tip, mouth) < 420
            face = (
                HAPPY if self.joy[index] > 0 or self.over else OPEN if near else NORMAL
            )
            hop = 0.0
            if face == HAPPY:
                hop = 26 * abs(math.sin(7 * self.time + index))
            hop += 12 * parade.walking * abs(math.sin(9 * self.time + 2 * index))
            lean = 0.0
            if parade.chapter == world.STORM and parade.storm:
                lean = 6 * math.sin(23 * self.time + index)
            self._blit(images[face], x + lean, 1252 - hop, 1.0)

    def _draw_log(self) -> None:
        parade = self.parade
        x = self._place(world.LOG) - 360
        if -760 < x < 760:
            self._draw_meerkats(x)
        if not -760 < x < 760 or parade.log[1] > 1500:
            return
        angle = 0
        if parade.log_state == "thrown":
            angle = int((1150 + parade.log_speed[1]) / 62) % 24
        elif parade.log_state == "lifted":
            angle = round(0.9 * math.sin(3 * self.time)) % 24
        self._blit(self.logs[angle], parade.log[0] + x, parade.log[1] + 30)

    def _draw_meerkats(self, x: float) -> None:
        """Waiting behind the log, then running under it"""
        for index in range(world.NUM_MEERKATS):
            rank = index - len(self.meerkats)
            if rank < 0:
                age = self.meerkats[index][0]
                place = 690 - 330 * age
                phase = 2.6 * age
            else:
                place = 690 + 62 * rank
                phase = 0.9 * self.time + 0.3 * index
            if place > -80:
                image = self.runners[int(6 * phase) % 6]
                self._blit(image, x + place, 1262, 1.0)

    def _draw_storm(self) -> None:
        parade = self.parade
        start = world.STARTS[world.STORM]
        here = ease(parade.progress, start, start + world.WALK)
        power = here * parade.storm
        if power <= 0.01:
            return
        zoom = self.zoom
        push = (1 - parade.storm) ** 1.5 * 520
        for age in self.gusts:
            push += 60 * math.sin(math.pi * age / 0.6)
        for index, (across, height, size, _) in enumerate(self.clouds):
            if index >= 2 + 7 * power:
                continue
            x = -260 + 1240 * across
            y = 1240 * height - 130 + 24 * math.sin(2 * self.time + index)
            x += math.copysign(push, x - 360)
            image = self.dust[index % 3]
            self.screen.blit(image, image.get_rect(center=(x * zoom, y * zoom)))
        for index, seed in enumerate(self.flies):
            if index >= FLIES * power + 1:
                continue
            time = 1.9 * self.time + seed
            x = 360 + 210 * math.sin(time) + 90 * math.sin(2.7 * time + seed)
            y = 740 + 120 * math.cos(1.3 * time) + 60 * math.sin(3.1 * time)
            x += math.copysign(push, x - 360)
            self._blit(self.fly_images[int(30 * self.time + index) % 2], x, y)

    def _draw_small_things(self) -> None:
        zoom, screen = self.zoom, self.screen
        for x, y, speed_x, speed_y, size, color in self.drops:
            place = Vector(x, y) * zoom
            tail = 0.007 * zoom * Vector(speed_x, speed_y)
            for step, ratio in ((2, 0.3), (1, 0.48), (0, 0.66)):
                radius = max(1, ratio * size * zoom)
                pygame.draw.circle(screen, color, place - step * tail, radius)
        if self.parade.storm == 0:
            self._draw_butterflies()
        for age in self.gusts:  # Wind of the ears
            ratio = age / 0.6
            width = max(1, round(9 * (1 - ratio) * zoom))
            for side in (-1, 1):
                for row in range(3):
                    x = 360 + side * (250 + 260 * ratio)
                    rect = pygame.Rect(0, 0, 90 * zoom, (150 + 70 * row) * zoom)
                    rect.center = (x + 34 * side * row) * zoom, 790 * zoom
                    angles = (-1.0, 1.0) if side > 0 else (math.pi - 1, math.pi + 1)
                    pygame.draw.arc(screen, (255, 250, 232), rect, *angles, width)
        for x, y, age in self.waves:
            for step in range(3):
                ratio = age / 1.1 - 0.16 * step
                if 0 < ratio < 1:
                    width = max(1, round(8 * (1 - ratio) * zoom))
                    color = mix((255, 250, 220), (255, 206, 130), ratio)
                    radius = (24 + 190 * ratio) * zoom
                    pygame.draw.circle(
                        screen, color, (x * zoom, y * zoom), radius, width
                    )
        for x, y, age in self.hearts:
            if age > 0:
                image = self.heart_images[min(2, int(5 * age))]
                self._blit(image, x + 14 * math.sin(5 * age), y - 120 * age)
        self.sparkles.draw(screen)

    def _draw_butterflies(self) -> None:
        for index, place in enumerate(self.butterflies):
            if -50 < place.x < 770:
                frame = int((11 + index) * self.time) % 4
                images = self.wings[index % len(self.wings)]
                self._blit(images[frame], place.x, place.y)

    def autopilot(self, body: FakeBody) -> None:
        """Picks the fruits, flaps, lifts, greets and calls"""
        parade = self.parade
        body.stop()
        x, y = 0.9, 0.9
        if parade.chapter == world.STORM and parade.there and parade.storm:
            body.flap(self.time)
            return
        if parade.chapter == world.WATER:
            if parade.there and self.time % 4 < 0.9:
                body.hands = UP
                return
            turn = 1.1 * self.time
            x, y = 1.2 * math.sin(turn), -0.9 + 0.3 * math.cos(2 * turn)
        else:
            target = parade._find_help()
            if target is not None:
                x = (target[0] - world.BASE[0]) / world.REACH_X
                y = (target[1] - world.MIDDLE_Y) / world.REACH_Y
        side = int(x > 0)
        hands = list(DOWN)
        hands[side] = (x, y)
        body.hands = tuple(hands)

"""An otter surfs a single giant wave, from the afternoon to a night full of lights."""

import math
import random
from typing import List

import numpy as np
import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import surf_world as world
from quatro.games.balance import balance_control
from quatro.games.surf_world import DEPTH, Dolphin, Ride, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import surf_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import compress, mix
from quatro.graphics.pictograms import ARMS_UP, LEAN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.graphics.wave_water import Light, WaveWater
from quatro.sound.sound import play_sound

Vector = pygame.Vector2
WHITE = (255, 255, 255)
LIGHTS = (
    Light(  # Afternoon
        ((4, 58, 98), (6, 108, 142), (22, 170, 178), (120, 232, 200), (236, 255, 226)),
        WHITE,
        ((214, 242, 250), (120, 204, 246), (44, 140, 226)),
        (255, 250, 214),
        (95, -150),
        46,
        0.8,
    ),
    Light(  # Sunset
        ((38, 24, 84), (30, 84, 128), (44, 150, 160), (255, 176, 112), (255, 240, 180)),
        (255, 232, 214),
        ((255, 222, 150), (255, 142, 116), (150, 84, 164), (66, 54, 140)),
        (255, 236, 170),
        (40, -40),
        54,
        1.1,
    ),
    Light(  # Night
        ((5, 8, 36), (6, 15, 54), (8, 30, 82), (14, 78, 144), (200, 255, 250)),
        (120, 200, 240),
        ((74, 84, 160), (34, 40, 108), (12, 14, 52)),
        (214, 226, 255),
        (110, -250),
        36,
        0.5,
    ),
)
FOAMS = (WHITE, (255, 226, 200), (120, 226, 250))  # Of each hour
SPRAYS = (
    (WHITE, (206, 244, 248), (150, 224, 228)),
    ((255, 244, 220), (255, 206, 150), (180, 220, 220)),
    ((214, 255, 255), (90, 236, 255), (50, 170, 240)),
)
SURFER_SCALE = 0.72
TILTS, TILT_STEP = range(-28, 69, 4), 4  # degrees, clockwise
TURN_STEP = 12  # degrees, in the air
DOLPHIN_SIZES = (0.5, 0.62, 0.76)
DOLPHIN_ANGLES = range(-50, 51, 10)
WHALE_DEPTHS = [0.85 * 1.13**index for index in range(13)]
LIP_DEPTHS = 0.62 * 1.032 ** np.arange(78)  # Where the foam is drawn
TAIL_PLACE = (-34, 2.0)  # Angle and depth
MAX_SPRAY = 130
CHIMES = tuple(f"chime_{index}" for index in range(5))


class SurfScene(WorldScene):
    MUSIC = "music_surf"
    HINT = LEAN
    SOUNDS = (
        "shimmer_win",
        "splash",
        "whoosh",
        "magic",
        "sparkle",
        "combo",
        "bubble",
        "pop",
        *CHIMES,
    )

    def load(self) -> None:
        self.ride = Ride(self.duration)
        self.water = WaveWater(self.screen, LIGHTS)
        self.sparkles = Sparkles(self.zoom)
        self.spray: List[list] = []  # x, y, vx, vy, life, duration, size, color
        self.control = self.swing = 0.0
        self.arms_were_up = False
        self.still_time = self.aerial_wait = 0.0
        self.tail_age = -1.0
        self.hand = Vector()
        self._load_surfer()
        self._load_sea()

    def _load_surfer(self) -> None:
        zoom = SURFER_SCALE * self.zoom

        def turn(image, angle):
            return compress(pygame.transform.rotozoom(image, -angle, zoom))

        self.surfers = {}
        for pose, swings in (
            (sprites.RIDE, (-1, 0, 1)),
            (sprites.WIDE, (0,)),
            (sprites.HAND, (0,)),
        ):
            for swing in swings:
                image = sprites.create_surfer(pose, swing)
                for tilt in TILTS:
                    self.surfers[pose, swing, tilt] = turn(image, tilt)
        self.flights = {}
        for pose in (sprites.UP, sprites.WIDE, sprites.GRAB):
            image = sprites.create_surfer(pose)
            for angle in range(0, 360, TURN_STEP):
                self.flights[pose, angle] = turn(image, angle)
        self.cheers = [
            turn(sprites.create_surfer(sprites.CHEER, s), 0) for s in (-1, 1)
        ]
        self.feet = Vector(0, sprites.SURFER_FEET - sprites.SURFER_SIZE[1] / 2) * zoom
        self.floating = compress(scaled(sprites.create_floating_otter(), zoom))

    def _load_sea(self) -> None:
        self.dolphins = {}
        for glowing in (False, True):
            for angle in DOLPHIN_ANGLES:
                image = sprites.create_dolphin(angle / 50, glowing)
                for index, size in enumerate(DOLPHIN_SIZES):
                    for left in (True, False):
                        turned = pygame.transform.rotozoom(
                            image, angle, size * self.zoom
                        )
                        if not left:
                            turned = pygame.transform.flip(turned, True, False)
                        self.dolphins[glowing, angle, index, left] = compress(turned)
        whale = sprites.create_whale()
        self.whales = []
        for depth in WHALE_DEPTHS:
            size = 1.3 * self.zoom / depth
            width, height = whale.get_width() * size, whale.get_height() * size
            image = pygame.transform.smoothscale(whale, (width, 0.62 * height))
            self.whales.append(image)
        self.tail = compress(scaled(sprites.create_whale_tail(), 1.0 * self.zoom))
        self.drops = []
        for glowing in (False, True):
            image = sprites.create_drop(glowing)
            sizes = [0.12 + 0.07 * index for index in range(13)]
            self.drops.append([compress(scaled(image, self.zoom * s)) for s in sizes])
        self.gulls = [
            [
                compress(scaled(image, self.zoom * size))
                for image in sprites.create_gull()
            ]
            for size in (0.5, 0.75)
        ]

    # Game

    @property
    def glowing(self) -> bool:
        return self.ride.hour > 1.5

    def _mix(self, colors) -> tuple:
        """Color of this hour"""
        hour = self.ride.hour
        index = min(int(hour), 1)
        return mix(colors[index], colors[index + 1], hour - index)

    def play(self, dt: float, playing: bool) -> None:
        ride, motion, water = self.ride, self.motion, self.water
        control = 2.1 * balance_control(motion) + 1.1 * motion.side
        self.control = min(max(control, -1.0), 1.0)
        jump = motion.jumped or (motion.arms_up and not self.arms_were_up)
        self.arms_were_up = motion.arms_up
        for event, detail in ride.update(
            dt, self.control, jump, motion.arms_wide, playing
        ):
            self._handle(event, detail)
        water.hour, water.curl, water.mouth = ride.hour, ride.curl, ride.mouth
        water.swell = math.sin(0.7 * self.time)
        water.update(dt, ride.speed)
        water.travel = ride.travel
        self._leave_trail()
        x, y = self._place_surfer()
        target = Vector(0.7 * (x / self.zoom - 330), 0.3 * (y / self.zoom - 760))
        target.x = min(max(target.x, -170), 120)
        target.y = min(max(target.y, -90), 60)
        water.camera += (target - water.camera) * min(1.0, 2.5 * dt)
        self.swing += (min(max(ride.velocity / 60, -1), 1) - self.swing) * min(
            1, 6 * dt
        )
        self._move_spray(dt)
        self.sparkles.update(dt)
        self.score = ride.collected
        if self.tail_age >= 0:
            self.tail_age += dt
        if playing:
            self._help(dt)
            if ride.progress >= 1:
                self.win()

    def _help(self, dt: float) -> None:
        ride = self.ride
        moving = abs(self.control) > 0.25 or ride.jump is not None
        self.still_time = 0.0 if moving else self.still_time + dt
        if self.still_time > 8:
            self.still_time = 0.0
            self.show_hint(LEAN)
        self.aerial_wait -= dt
        open_wave = not ride.in_barrel and ride.progress < 0.9
        high = ride.angle > world.LIP - 6 and ride.jump is None
        if ride.aerials < 2 and high and open_wave and self.aerial_wait < 0:
            self.aerial_wait = 12.0
            self.show_hint(ARMS_UP)

    def _leave_trail(self) -> None:
        ride, water = self.ride, self.water
        if ride.wipeout is None and ride.height < 10:
            water.mark(ride.angle, DEPTH - 0.02, 20 + 6 * ride.speed, 0.95)
        if ride.touching:
            water.mark(ride.angle + 17, DEPTH, 13, 1.0)

    def _handle(self, event: str, detail) -> None:
        zoom, ride = self.zoom, self.ride
        x, y = self._place_surfer()
        if event == world.DROP:
            low, _, high = world.OPEN_RANGE
            level = (detail.angle - low) / (high - low)
            play_sound(CHIMES[min(max(int(5 * level), 0), 4)])
            for _ in range(5):
                self.sparkles.add(x, y - 40 * zoom, 260)
        elif event == world.JUMP:
            play_sound("whoosh")
            self._splash(x, y, 40 if detail else 20, 620)
        elif event == world.LAND:
            play_sound("splash")
            self._splash(x, y, 46 if detail else 22, 640)
            self.water.mark(ride.angle, DEPTH, 60, 1.0)
            if detail:
                play_sound("combo")
                for _ in range(24):
                    self.sparkles.add(x, y - 90 * zoom, 480)
        elif event == world.FALL:
            play_sound("splash")
            self._splash(x, y, 90, 900)
        elif event == world.RESCUED:
            play_sound("bubble")
            self._splash(x, y, 40, 560)
        elif event == world.LEAPING:
            place = self._place_dolphin(detail)
            self._splash(*place, 14, 360)
            ratio = min(max(detail.ratio, 0.0), 1.0)
            self.water.mark(detail.angle + 30 * ratio, detail.depth, 50, 1.0)
        elif event in (world.ENTER, world.NIGHTFALL):
            play_sound("magic")
        elif event == world.EXIT:  # The barrel blows its spray with us
            play_sound("whoosh")
            play_sound("combo")
            center = self.water.center * zoom
            self._splash(center.x, center.y, 90, 1000)
        elif event == world.WHALE_COMES:
            play_sound("magic")
        elif event == world.TAIL_UP:
            self.tail_age = 0.0
        elif event == world.TAIL_SPLASH:
            play_sound("splash")
            play_sound("sparkle")
            x, y, _ = self.water.project(*TAIL_PLACE)
            self.water.mark(TAIL_PLACE[0], 1.8, 170, 1.0)
            self._splash(x, y, 120, 980)
            for _ in range(40):
                self.sparkles.add(x, y, 700)

    def _splash(self, x: float, y: float, count: int, speed: float) -> None:
        colors = SPRAYS[round(self.ride.hour)]
        for _ in range(count):
            angle = random.uniform(-math.pi, 0)
            fast = speed * random.uniform(0.25, 1.0) * self.zoom
            velocity = math.cos(angle) * fast, math.sin(angle) * fast
            self._add_drop(x, y, *velocity, random.uniform(0.4, 1.0), colors)

    def _add_drop(self, x, y, vx, vy, life: float, colors) -> None:
        if len(self.spray) < MAX_SPRAY:
            size = random.uniform(2.5, 8) * self.zoom
            self.spray.append([x, y, vx, vy, life, life, size, random.choice(colors)])

    def _move_spray(self, dt: float) -> None:
        """Behind the board, behind the hand, and under the lip"""
        ride, water, zoom = self.ride, self.water, self.zoom
        colors = SPRAYS[round(ride.hour)]
        x, y = self._place_surfer()
        if ride.wipeout is None and ride.height < 12:
            away = Vector(x, y) - water.center * zoom
            away = away.normalize() if away.length() > 1 else Vector(0, 1)
            power = ride.speed + 0.03 * abs(ride.velocity)
            for _ in range(int(power * 42 * dt + random.random())):
                fast = random.uniform(140, 330) * power * zoom
                side = random.uniform(-0.7, 0.7)
                vx = (away.x + side) * 0.7 * fast - 2.0 * ride.velocity * zoom
                vy = away.y * 0.4 * fast - random.uniform(80, 300) * zoom
                shift = random.uniform(-16, 16) * zoom
                self._add_drop(x + shift, y + 24 * zoom, vx, vy, 0.55, colors)
        if ride.touching and random.random() < 60 * dt:
            vx, vy = random.uniform(-60, 200), random.uniform(-260, 60)
            self._add_drop(*self.hand, vx * zoom, vy * zoom, 0.5, colors)
        if ride.curl > 0.5 and random.random() < 30 * dt:  # Curtain of drops
            depth = random.uniform(1.0, 2.4)
            angle = water.lip_angle(depth)
            px, py, scale = water.project(float(angle), depth)
            self._add_drop(px, py, 0, 60 * scale, 0.9, colors)
        for drop in self.spray:
            drop[0] += drop[2] * dt
            drop[1] += drop[3] * dt
            drop[3] += 900 * zoom * dt
            drop[4] -= dt
        self.spray = [drop for drop in self.spray if drop[4] > 0]

    # Places on the screen

    def _place_surfer(self) -> Vector:
        ride = self.ride
        x, y, _ = self.water.project(ride.angle, DEPTH)
        height = ride.height * self.zoom
        return Vector(x + 0.42 * height * (ride.angle > 60), y - height)

    def _place_dolphin(self, dolphin: Dolphin) -> Vector:
        ratio = min(max(dolphin.ratio, 0.0), 1.0)
        x, y, scale = self.water.project(dolphin.angle, dolphin.depth)
        x -= 330 * (ratio - 0.5) * scale
        return Vector(x, y - 4 * 300 * ratio * (1 - ratio) * scale)

    # Drawing

    def draw_world(self) -> None:
        self.water.draw()
        self._draw_gulls()
        self._draw_lip()
        self._draw_whale()
        self._draw_tail()
        self._draw_drops()
        for dolphin in self.ride.dolphins:
            if dolphin.ratio > 0:
                self._draw_dolphin(dolphin)
        self._draw_surfer()
        for x, y, _, _, life, duration, size, color in self.spray:
            ratio = life / duration
            pygame.draw.circle(self.screen, color, (x, y), max(1, size * ratio))
        self.sparkles.draw(self.screen)

    def _draw_gulls(self) -> None:
        """In the sky of the day, never in front of the wave"""
        rise = ease(self.ride.hour, 0.2, 0.7) + ease(self.ride.curl, 0.2, 0.5)
        if rise >= 1:
            return
        for index in range(3):
            time = 0.25 * self.time + 2.1 * index
            x = (0.72 + 0.16 * math.sin(time) + 0.03 * index) * self.width
            y = (0.1 + 0.04 * index + 0.02 * math.sin(2.3 * time)) * self.height
            image = self.gulls[index == 0][int(5 * self.time + index) % 4]
            y -= rise * 0.3 * self.height
            self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_lip(self) -> None:
        """Foam along the end of the water"""
        water, color = self.water, self._mix(FOAMS)
        soft = self._mix(((206, 244, 248), (255, 204, 160), (40, 150, 210)))
        x, y = water.lip_places(LIP_DEPTHS)
        ahead = LIP_DEPTHS + water.travel  # The foam moves with the water
        lumps = np.sin(23 * ahead) + np.sin(37 * ahead + 1) + np.sin(61 * ahead + 2)
        sizes = (15 + 3.2 * lumps) * self.zoom / LIP_DEPTHS
        y += 1.5 * self.zoom * np.sin(47 * ahead) / LIP_DEPTHS
        places = [
            place
            for place in zip(x.tolist(), y.tolist(), sizes.tolist())
            if -60 < place[0] < self.width + 60 and place[1] > -60
        ]
        for x, y, size in places:
            pygame.draw.circle(self.screen, soft, (x, y + 0.5 * size), size)
        for x, y, size in places:
            pygame.draw.circle(self.screen, color, (x, y), max(1, 0.75 * size))

    def _draw_drops(self) -> None:
        """The furthest first"""
        ride = self.ride
        if self.over:
            return
        images = self.drops[self.glowing]
        for drop in reversed(ride.drops):
            depth = drop.position - ride.travel
            if depth > 7.5:
                continue
            x, y, _ = self.water.project(drop.angle, depth)
            size = (1.25 / depth - 0.12) / 0.07
            image = images[min(max(round(size), 0), len(images) - 1)]
            self.screen.blit(
                image, image.get_rect(center=(x, y - 20 * self.zoom / depth))
            )

    def _draw_dolphin(self, dolphin: Dolphin) -> None:
        ratio = dolphin.ratio
        rising = 50 * (1 - 2 * ratio)
        angle = -10 * round(rising / 10)
        size = min(range(3), key=lambda i: abs(DOLPHIN_SIZES[i] - 1.25 / dolphin.depth))
        image = self.dolphins[self.glowing, angle, size, True]
        center = self._place_dolphin(dolphin)
        level = self.water.project(dolphin.angle, dolphin.depth)[1]
        rect = image.get_rect(center=center)
        bottom = round(level + 12 * self.zoom)
        if rect.bottom > bottom:  # Still in the water
            area = pygame.Rect(0, 0, rect.width, max(bottom - rect.top, 0))
            self.screen.blit(image, rect, area)
        else:
            self.screen.blit(image, rect)

    def _draw_whale(self) -> None:
        """A giant made of light goes under the board, then away"""
        ratio = self.ride.whale
        if ratio is None:
            return
        depth = 0.72 * (4.6 / 0.72) ** ease(0.15 + 0.85 * ratio, 0.0, 1.0)
        index = round(math.log(depth / WHALE_DEPTHS[0]) / math.log(1.13))
        image = self.whales[min(max(index, 0), len(self.whales) - 1)]
        x, y, _ = self.water.project(-6, depth)
        x += 26 * self.zoom * math.sin(1.4 * self.time) / depth
        y += (60 / depth + 900 * (1 - ease(ratio, 0.0, 0.16))) * self.zoom
        rect = image.get_rect(center=(x, y))
        rect.top = max(rect.top, round(self.water.center.y * self.zoom) + 4)
        self.screen.blit(image, rect, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_tail(self) -> None:
        """Out of the sea, then a large splash"""
        if self.tail_age < 0:
            return
        fall = (world.TAIL_DELAY * self.duration - self.tail_age) / 0.35
        rise = min(ease(self.tail_age, 0, 1.3), ease(fall, 0, 1))
        if rise <= 0:
            return
        x, y, _ = self.water.project(*TAIL_PLACE)
        width, height = self.tail.get_size()
        shown = round(rise * height)
        self.screen.blit(self.tail, (x - width / 2, y - shown), (0, 0, width, shown))

    def _draw_surfer(self) -> None:
        ride = self.ride
        place = self._place_surfer()
        tilt = 0.62 * self.water.slope(ride.angle) - 0.1 * ride.velocity
        if ride.wipeout is not None:
            self._draw_rescue(place, ride.wipeout)
            return
        if self.over or ride.progress > 0.975:
            image = self.cheers[int(3 * self.time) % 2]
            self.screen.blit(image, image.get_rect(center=place - self.feet))
            return
        if ride.jump is not None:
            ratio = ride.jump / ride.jump_duration
            large = ride.jump_height == world.AERIAL_HEIGHT
            tilt += 360 * ease(ratio, 0.05, 0.95) if large else 0
            pose = sprites.WIDE if ride.style else sprites.UP
            if large and not ride.style and ratio > 0.3:
                pose = sprites.GRAB
            tilt = TURN_STEP * round(tilt / TURN_STEP) % 360
            image = self.flights[pose, tilt]
        else:
            tilt = min(max(tilt, TILTS[0]), TILTS[-1])
            tilt = TILT_STEP * round(tilt / TILT_STEP)
            pose, swing = sprites.RIDE, round(self.swing)
            if ride.touching:
                pose, swing = sprites.HAND, 0
                self.hand = place + Vector(-96, -104).rotate(tilt) * self.zoom
            elif self.motion.arms_wide:
                pose, swing = sprites.WIDE, 0
            image = self.surfers[pose, swing, tilt]
        center = place - self.feet.rotate(tilt)
        self.screen.blit(image, image.get_rect(center=center))

    def _draw_rescue(self, place: Vector, age: float) -> None:
        """The head comes out of the foam, then a dolphin lifts the otter and its board"""
        zoom = self.zoom
        if age < world.RESCUE:
            rise = ease(age, 0.35, 0.8)
            if rise > 0:
                y = place.y + (50 * (1 - rise) + 6 * math.sin(6 * age)) * zoom
                self.screen.blit(
                    self.floating, self.floating.get_rect(center=(place.x, y))
                )
            return
        ratio = (age - world.RESCUE) / (world.WIPEOUT - world.RESCUE)
        lift = 110 * math.sin(math.pi * min(1.15 * ratio, 1.0)) * zoom
        up = place - (0, lift)
        dolphin = self.dolphins[self.glowing, 0, 2, True]
        sink = 130 * ease(ratio, 0.75, 1.0) * zoom
        rect = dolphin.get_rect(center=up + (10 * zoom, 34 * zoom + sink))
        if sink < 100 * zoom:
            self.screen.blit(dolphin, rect)
        image = self.cheers[int(3 * self.time) % 2]
        self.screen.blit(image, image.get_rect(center=up - self.feet))

    def autopilot(self, body: FakeBody) -> None:
        """Follows the lights, and jumps over the lip"""
        ride = self.ride
        ahead = [d for d in ride.drops if d.position - ride.travel > DEPTH + 0.25]
        low, calm, high = world.BARREL_RANGE if ride.in_barrel else world.OPEN_RANGE
        angle = ahead[0].angle if ahead else calm
        if ride.in_barrel:
            angle = 62 + 14 * math.sin(self.time)
        control = (calm - angle) / (high - calm if angle > calm else calm - low)
        body.side = 0.0
        body.lean = min(max(18 * control, -18.0), 18.0)
        jump = ride.angle > world.LIP + 4 and ride.jump is None and not ride.in_barrel
        wide = ride.jump is not None and ride.aerials % 2
        body.hands = UP if jump else DOWN
        if wide:
            body.fly(0.0)

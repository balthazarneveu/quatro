"""Morning warm-up: a little hedgehog opens the night, turns into a windmill, pumps a giant
duck, jumps on its bed up to it, and breathes above the clouds."""

import math
import random
from typing import List

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.morning_world import (
    BOARDED,
    FLY,
    GUST,
    JUMP,
    JUMPED,
    LANDED,
    MILL,
    NEXT,
    PEAKS,
    PUMP,
    PUMPED,
    STRETCH,
    Routine,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import morning_sprites as sprites
from quatro.graphics.animation.morning_sprites import AWAKE, HAPPY, SLEEPY
from quatro.graphics.animation.unicorn_sprites import (
    RAINBOW,
    compress,
    create_cloud,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, CROUCH, CROUCH_JUMP, WINDMILL
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

# For a screen of 720 x 1280 pixels
WIDTH, GROUND = 720, 950  # Height of the mattress on the screen
HERO_SCALE, HERO_X = 0.86, 360
DUCK_SIZES = (70, 110, 150, 190, 230, 270, 310, 350, 390, 430)
HINTS = {
    STRETCH: ARMS_UP,
    MILL: WINDMILL,
    PUMP: CROUCH,
    JUMP: CROUCH_JUMP,
    FLY: ARMS_UP,
}
SWINGS = range(-30, 91, 15)  # Of the laundry, in degrees
TURNS = 16  # Images of a somersault
CHIMES = tuple(f"chime_{index}" for index in range(5))
WIND = [(255, 255, 255), (214, 238, 255), (255, 244, 200)]


class MorningScene(WorldScene):
    MUSIC = "music_rooster"
    HINT = ARMS_UP
    HINT_Y = 0.895
    SOUNDS = (
        "shimmer_win",
        "whoosh",
        "boing",
        "bubble",
        "land",
        "magic",
        "sparkle",
        "pop",
        *CHIMES,
    )

    def load(self) -> None:
        zoom = self.zoom
        self.routine = Routine(self.duration)
        self.sparkles = Sparkles(zoom)
        self.sky = sprites.create_sky(self.width, round(1.5 * self.height))

        def prepare(image: pygame.Surface, scale: float = 1.0) -> pygame.Surface:
            return compress(scaled(image, zoom * scale).convert_alpha())

        faces = [sprites.create_hero(mood) for mood in (SLEEPY, AWAKE, HAPPY)]
        self.heroes = [prepare(face, HERO_SCALE) for face in faces]
        small = scaled(faces[HAPPY], zoom * HERO_SCALE)
        self.turns = [
            compress(pygame.transform.rotozoom(small, 360 * index / TURNS, 1.0))
            for index in range(TURNS)
        ]
        self.beds = [prepare(sprites.create_bed(dip / 4)) for dip in range(5)]
        duck = sprites.create_duck(520)
        self.ducks = [prepare(duck, size / 520) for size in DUCK_SIZES]
        self.pumps = [
            prepare(sprites.create_pump(height)) for height in (4, 20, 38, 56)
        ]
        half = self.width // 2 + 2
        self.curtains = [sprites.create_curtain(half, self.height)]
        self.curtains.append(pygame.transform.flip(self.curtains[0], True, False))
        self.clothes = []
        for index in range(4):
            image = pygame.Surface((110, 260), pygame.SRCALPHA)  # Turns around the line
            image.blit(sprites.create_clothes(index), (0, 118))
            image = scaled(image, zoom)
            turned = [pygame.transform.rotozoom(image, swing, 1.0) for swing in SWINGS]
            self.clothes.append([compress(image) for image in turned])
        self.suns = [
            [
                prepare(sprites.create_sun(size, awake))
                for size in (250, 280, 310, 340, 370)
            ]
            for awake in (False, True)
        ]
        hills = (560, (110, 176, 150), 0.4, True), (300, (124, 200, 120), 2.1, False)
        self.hills = [
            prepare(sprites.create_hills(WIDTH + 20, *hill)) for hill in hills
        ]
        self.meadow = prepare(
            sprites.create_hills(WIDTH + 20, 420, (92, 184, 104), 4.4, False)
        )
        pink, lilac = (255, 250, 246), (232, 206, 232)
        self.clouds = [
            prepare(create_cloud(width, pink, lilac, seed, seed % 2 == 0))
            for seed, width in enumerate((330, 260, 400, 300))
        ]
        # (kind, x, altitude) of the clouds crossed while jumping
        self.high_clouds = [
            (index % 4, 40 + (index * 263) % 660, 620 + 165 * index)
            for index in range(16)
        ]
        self.birds = [prepare(sprites.create_bird(up)) for up in (False, True)]
        self.camera = self.cloud_shift = self.dip = 0.0
        self.hero_position = (HERO_X * zoom, 700 * zoom)
        self.lines: List[list] = []  # Of the wind: x, y, length, speed
        self.idle = 0.0

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, routine = self.motion, self.routine
        heights = [-hand.y for hand in motion.hands if hand is not None]
        arms = (
            min(max((sum(heights) / len(heights) + 0.3) / 1.2, 0), 1)
            if heights
            else 0.0
        )
        events = routine.update(
            dt,
            arms,
            motion.energy,
            motion.flapped,
            motion.jumped,
            motion.crouch,
            playing,
        )
        for event, value in events:
            self._handle(event, value)
        rise = 330 if routine.boarded else 420
        target = max(0.0, routine.altitude - rise)
        self.camera += (target - self.camera) * min(1.0, 9 * dt)
        self.cloud_shift += 900 * routine.wind**2 * dt * (routine.phase == MILL)
        self.dip = max(0.0, self.dip - 4 * dt)
        self.sparkles.update(dt)
        for line in self.lines:
            line[0] += line[3] * dt
        self.lines = [line for line in self.lines if line[0] < WIDTH]
        if routine.wind > 0.3 and random.random() < 30 * routine.wind * dt:
            y = random.uniform(150, 1000)
            self.lines.append(
                [-200, y, random.uniform(70, 190), random.uniform(900, 1500)]
            )
        if routine.phase == JUMP and routine.peak > 200 and not routine.boarded:
            x, y = self.hero_position
            if random.random() < 40 * dt:
                self.sparkles.add(x + random.uniform(-40, 40) * self.zoom, y, 120)
        moving = motion.energy > 0.15 or motion.crouch > 0.3 or arms > 0.3
        self.idle = 0.0 if moving else self.idle + dt
        if playing and self.idle > 4 and routine.pause <= 0:
            self.idle = 0.0
            self.show_hint(HINTS[routine.phase], 2.5)
        self.score = round(100 * self.progress)
        if routine.finished:
            self.win()

    def _handle(self, event: str, value: float) -> None:
        zoom, burst = self.zoom, self.particles.burst
        x, y = self.hero_position
        if event == NEXT:
            play_sound("magic")
            burst((x, y - 130 * zoom), RAINBOW, 34, 620 * zoom, 9 * zoom, 0.8)
            self.show_hint(HINTS[self.routine.phase], 4.0)
        elif event == GUST:
            play_sound("whoosh")
            burst((x, y - 150 * zoom), WIND, 12, 700 * zoom, 7 * zoom, 0.6)
        elif event == PUMPED:
            play_sound("bubble")
            play_sound(CHIMES[min(int(value * 5), 4)])
        elif event == JUMPED:
            self.dip = 1.0
            play_sound("boing")
            play_sound(CHIMES[min(int(value) - 1, 4)])
            colors = [RAINBOW[int(value) % len(RAINBOW)], (255, 255, 255)]
            burst((x, GROUND * zoom), colors, 26, 640 * zoom, 9 * zoom, 0.7)
        elif event == LANDED:
            self.dip = 1.0
        elif event == BOARDED:
            play_sound("sparkle")
            burst((x, y), RAINBOW, 60, 900 * zoom, 11 * zoom, 1.1)

    # Drawing

    def _put(self, image: pygame.Surface, x: float, y: float, anchor="center") -> None:
        place = {anchor: (x * self.zoom, y * self.zoom)}
        self.screen.blit(image, image.get_rect(**place))

    def draw_world(self) -> None:
        routine, screen, camera = self.routine, self.screen, self.camera
        top = -min(0.5 * self.height, 0.5 * self.height * (1 - camera / 2300))
        screen.blit(self.sky, (0, min(0, round(top))))
        self._draw_sun()
        self._draw_morning_clouds()
        for image, height, part in zip(self.hills, (1300, 1180), (0.07, 0.25)):
            self._put(image, WIDTH / 2, height + part * camera, "midbottom")
        for kind, x, altitude in self.high_clouds:
            y = GROUND - altitude + camera
            if -150 < y < 1430 and camera > 1:
                self._put(
                    self.clouds[kind], x + 22 * math.sin(self.time / 2 + altitude), y
                )
        self._draw_birds()
        if camera < 1000:
            self._draw_laundry()
        if routine.phase == STRETCH:
            self._draw_curtains()
        if camera < 700:
            self._put(self.meadow, WIDTH / 2, 1290 + camera, "midbottom")
            bed = self.beds[round(4 * self.dip)]
            self._put(bed, HERO_X, GROUND + 8 + camera)
        for x, y, length, _ in self.lines:
            start, end = pygame.Vector2(x, y), pygame.Vector2(x + length, y - 12)
            width = max(1, round(4 * self.zoom))
            pygame.draw.line(screen, WIND[0], start * self.zoom, end * self.zoom, width)
        self._draw_duck()
        self._draw_hero()
        self.sparkles.draw(screen)

    def _draw_sun(self) -> None:
        routine = self.routine
        breath = routine.breath if routine.phase == FLY else 0.0
        image = self.suns[routine.phase != STRETCH][round(4 * breath)]
        y = 800 - 560 * min(1.0, 1.15 * routine.sun)
        self._put(image, 560 - 200 * max(0.0, routine.sun - 0.75) * 4, y)

    def _draw_morning_clouds(self) -> None:
        """Blown away, one after the other"""
        for index, (kind, x, y) in enumerate(
            ((2, 180, 420), (0, 560, 300), (3, 400, 560), (1, 90, 250), (0, 640, 620))
        ):
            x += max(0.0, self.cloud_shift - 260 * index) + 12 * math.sin(
                self.time + kind
            )
            y += 0.5 * self.camera
            if self.routine.phase not in (STRETCH, MILL):
                x += 900 * self.routine.sun
            if x < 950 and y < 1400:
                self._put(self.clouds[kind], x, y)

    def _draw_birds(self) -> None:
        for index in range(5):
            x = 820 - (self.time * (70 + 13 * index) + 190 * index) % 960
            y = 330 + 210 * index + 26 * math.sin(2 * self.time + index)
            if self.camera > 500:
                flap = int(6 * self.time + index) % 2
                self._put(self.birds[flap], x, (y + self.camera) % 1400 - 60)

    def _draw_laundry(self) -> None:
        zoom, camera = self.zoom, self.camera
        line = []
        for step in range(13):
            x = 60 * step
            line.append(
                (x * zoom, (500 + 46 * math.sin(math.pi * step / 12) + camera) * zoom)
            )
        pygame.draw.lines(
            self.screen, sprites.OUTLINE, False, line, max(1, round(4 * zoom))
        )
        for index, x in enumerate((75, 185, 530, 645)):
            wind = self.routine.wind
            swing = 72 * wind + (5 + 16 * wind) * math.sin(
                (3 + 6 * wind) * self.time + index
            )
            number = min(max(round((swing + 30) / 15), 0), len(SWINGS) - 1)
            y = 500 + 46 * math.sin(math.pi * x / WIDTH) + camera
            self._put(self.clothes[index][number], x, y)

    def _draw_curtains(self) -> None:
        """The arms pull them"""
        ratio = self.routine.effort
        ratio = ratio * ratio * (3 - 2 * ratio)
        shift = ratio * 1.06 * self.width / 2
        self.screen.blit(self.curtains[0], (-shift, 0))
        self.screen.blit(self.curtains[1], (self.width / 2 - 2 + shift, 0))

    def _draw_duck(self) -> None:
        routine = self.routine
        if routine.phase in (STRETCH, MILL):
            return
        level = routine.air * (len(DUCK_SIZES) - 1) + 0.5 * routine.squeeze
        image = self.ducks[min(round(level), len(DUCK_SIZES) - 1)]
        rise = min(routine.duck / 400, 1.0)
        sway = 8 * math.sin(1.7 * self.time) * rise
        x = HERO_X + 170 * (1 - rise) - 0.13 * image.get_width() / self.zoom
        y = GROUND - 190 * (1 - rise) - routine.duck + self.camera + sway
        if rise < 0.05:  # Pipe of the pump
            start, end = pygame.Vector2(HERO_X + 20, GROUND - 20), pygame.Vector2(
                x, y + 40
            )
            middle = (start + end) / 2 + (30, 40)
            points = [p * self.zoom for p in (start, middle, end)]
            for color, width in ((sprites.OUTLINE, 15), (sprites.CAP, 8)):
                size = max(1, round(width * self.zoom))
                pygame.draw.lines(self.screen, color, False, points, size)
        if y > -400:
            # The saddle is in the middle
            self._put(image, x, y - 0.07 * image.get_height() / self.zoom)

    def _draw_hero(self) -> None:
        routine, zoom = self.routine, self.zoom
        feet = GROUND - routine.altitude + self.camera + 12 * self.dip
        if routine.boarded:
            feet += 8 * math.sin(1.7 * self.time) + 24
        elif routine.phase == PUMP:
            feet += 22 * routine.squeeze
        elif routine.phase in (STRETCH, MILL):
            feet += 3 * math.sin(2.4 * self.time)
        mood = AWAKE
        if routine.phase == STRETCH and routine.effort < 0.55:
            mood = SLEEPY
        elif routine.pause > 0 or routine.phase in (JUMP, FLY) or routine.wind > 0.5:
            mood = HAPPY
        image, angle = self.heroes[mood], 0.0
        center = pygame.Vector2(HERO_X, feet - 138 * HERO_SCALE)
        ratio = routine.age / routine.jump_length if routine.peak else 0.0
        if routine.phase == JUMP and not routine.boarded and routine.peak > 500:
            turn = min(max((ratio - 0.15) / 0.6, 0.0), 1.0) * (
                1 + (routine.peak > 1500)
            )
            number = round(turn * TURNS) % TURNS
            image, angle = self.turns[number], 360 * number / TURNS
        self.hero_position = center.x * zoom, center.y * zoom
        if routine.wind > 0.05:
            self._draw_mill(center)
        self._put(image, *center)
        self._draw_arms(center, angle)
        if routine.phase == PUMP:
            handle = min(round(3 * (1 - routine.squeeze)), 3)
            self._put(self.pumps[handle], HERO_X, feet - 50)

    def _draw_mill(self, center: pygame.Vector2) -> None:
        """Four sails turning behind the hedgehog"""
        zoom, routine = self.zoom, self.routine
        size = 250 * min(1.0, 1.6 * routine.wind)
        middle = center + (0, -6)
        for index in range(4):
            turn = 360 * routine.turn + 90 * index
            corners = ((6, 0), (-6, 0), (-8, -size), (44, -size), (44, -0.35 * size))
            points = [
                (middle + pygame.Vector2(corner).rotate(turn)) * zoom
                for corner in corners
            ]
            color = RAINBOW[2 * index % len(RAINBOW)]
            pygame.draw.polygon(self.screen, mix(color, (255, 255, 255), 0.35), points)
            width = max(1, round(5 * zoom))
            pygame.draw.lines(self.screen, sprites.OUTLINE, True, points, width)

    def _draw_arms(self, center: pygame.Vector2, angle: float) -> None:
        """The ones of the child, or the exercise"""
        routine, zoom = self.routine, self.zoom
        flying = routine.phase == JUMP and routine.peak > 100
        for side, sign in enumerate((-1, 1)):
            x, y = sprites.SHOULDERS[side]
            shoulder = pygame.Vector2(x, y - 150) * HERO_SCALE
            hand = self.motion.hands[side]
            if routine.phase == PUMP:
                hand = pygame.Vector2(sign * 24, 14 + 50 * routine.squeeze) - shoulder
            elif routine.wind > 0.25:
                hand = pygame.Vector2(0, -74).rotate(
                    360 * routine.turn * sign + 90 * side
                )
            elif flying:
                hand = pygame.Vector2(sign * 40, -62)
            elif hand is None:
                hand = pygame.Vector2(sign * 34, 52)
            else:
                hand = pygame.Vector2(hand) - (sign * 0.5, 0)
                hand *= 62
                if hand.length() > 78:
                    hand.scale_to_length(78)
            elbow = shoulder + hand / 2 + (sign * 9, 6)
            points = [
                (center + point.rotate(-angle)) * zoom
                for point in (shoulder, elbow, shoulder + hand)
            ]
            for color, width in ((sprites.OUTLINE, 34), (sprites.PYJAMA, 26)):
                pygame.draw.lines(
                    self.screen, color, False, points, max(1, round(width * zoom))
                )
                for point in points[:2]:
                    pygame.draw.circle(self.screen, color, point, width / 2 * zoom)
            pygame.draw.circle(self.screen, sprites.OUTLINE, points[2], 19 * zoom)
            pygame.draw.circle(self.screen, sprites.SKIN, points[2], 15 * zoom)

    def autopilot(self, body: FakeBody) -> None:
        routine, time = self.routine, self.time
        body.crouch = body.jump = 0.0
        body.hands = DOWN
        if routine.phase in (STRETCH, FLY):
            body.hands = UP if time % 3.4 > 1.2 else DOWN
        elif routine.phase == MILL:
            body.flap(time, 0.8)
        elif routine.phase == PUMP:
            body.crouch = 0.9 * (time % 1.2 < 0.6)
        elif routine.level < len(PEAKS):
            body.crouch = 0.9 * (time % 1.6 < 0.7)

"""Concert: catch the notes of the left lane with the left arm, and the others with the right."""

import math
import random
from functools import lru_cache
from typing import List, Optional

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import FakeBody
from quatro.games.guitar_world import (
    AHEAD,
    BOTH,
    CAUGHT,
    FINALE,
    HELD,
    HELP,
    HIT,
    HOLDING,
    LATENCY,
    MISSED,
    NUM_BEATS,
    TEMPO,
    TICK,
    WAITING,
    GuitarGame,
    Note,
    chime_at,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import guitar_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import WHITE, finish, mix
from quatro.graphics.animation.guitar_sprites import (
    BAND,
    CROWD_ROWS,
    FAR,
    GOLD,
    HIT_Y,
    LANE_COLORS,
    SPOT_COLORS,
    lane_offset,
    road_x,
    road_y,
)
from quatro.graphics.animation.statue_sprites import (
    BACK,
    KITTEN,
    SHOULDER,
    SIZE_STEP,
    blit_arm,
    create_arm,
    create_dancer,
)
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import LEFT_RIGHT
from quatro.graphics.sparkles import Sparkles
from quatro.sound.music_clock import MusicClock
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

SPEED = 0.78  # Perspective: how fast the notes come
NUM_LAMPS = 17
KITTEN_PLACE, KITTEN_SCALE = (360, 1162), 1.25  # Center of the body
ARM_LENGTHS = (74, 122)  # Down, and raised as high as possible
BEAM_ANGLES = tuple(range(-32, 33, 8))
PROJECTORS = ((90, 1), (250, -1), (470, 1), (630, -1))  # x, direction of the move
JOIN_LEVELS = (0.0, 0.14, 0.34, 0.56)  # Of the show, for each musician
FLASH_DURATION = 0.45
FIREWORK_DURATION = 1.3
STICKS_UP = 0.3  # Level of the show: the crowd raises its arms


@lru_cache(maxsize=200)
def resize(image: pygame.Surface, level: int) -> pygame.Surface:
    return finish(image, SIZE_STEP**level)


def scale_at(delay: float) -> float:
    """Size of a note, this number of seconds before its time. 1 = on the target"""
    return 1 / max(1 + SPEED * delay, 0.55)


class GuitarScene(WorldScene):
    MUSIC = "music_guitar"
    HINT = LEFT_RIGHT
    LOADING_COLOR = (64, 32, 120)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "pop") + tuple(
        f"chime_{index}" for index in range(5)
    )

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.game = GuitarGame(self.duration)
        self.clock = MusicClock(self.MUSIC, TEMPO, NUM_BEATS)
        self.sparkles = Sparkles(self.zoom)
        self.show = 0.0  # Smooth
        self.flashes = [9.0, 9.0]  # Seconds since the last note of each lane
        self.strings = [0.0, 0.0]  # Vibrations
        self.arms = [20.0, 20.0]  # Angles
        self.was_raised = [True, True]  # During the finale
        self.lit_lamps = 0
        self.lamp_age = 9.0
        self.joined = 1
        self.join_age = 9.0
        self.fireworks: List[list] = []  # [x, y, age, color]
        self._load_stage()
        self._load_notes()
        self._load_people()

    def _load_stage(self) -> None:
        zoom, size = self.zoom, (self.width, self.height)
        image = sprites.create_background()
        self.background = pygame.transform.smoothscale(image, size).convert()
        self.beams = [
            [
                pygame.transform.smoothscale_by(
                    sprites.create_beam(color, angle), zoom
                ).convert()
                for angle in BEAM_ANGLES
            ]
            for color in SPOT_COLORS
        ]
        self.lane_lights = [
            pygame.transform.smoothscale_by(
                sprites.create_lane_light(side), zoom
            ).convert()
            for side in BOTH
        ]
        colors = [SPOT_COLORS[index % 4] for index in range(NUM_LAMPS)]
        self.lamps = [
            [finish(sprites.create_lamp(color, lit), zoom) for color in colors]
            for lit in (False, True)
        ]
        self.lamp_places = sprites.lamp_places(NUM_LAMPS)
        self.glows = [
            create_glow(mix((0, 0, 0), color, 0.9), round(330 * zoom))
            for color in LANE_COLORS
        ]
        self.stage_glow = create_glow((130, 80, 50), round(300 * zoom))

    def _load_notes(self) -> None:
        self.gems = [sprites.create_gem(side) for side in BOTH]
        self.targets = [
            [
                finish(sprites.create_target(side, pressed), self.zoom)
                for pressed in (False, True)
            ]
            for side in BOTH
        ]

    def _load_people(self) -> None:
        zoom = self.zoom
        self.band = []
        for name, _, _, size in BAND:
            frames = [sprites.create_musician(name, frame) for frame in (0, 1)]
            dark = finish(sprites.silhouette(frames[0]), size * zoom)
            self.band.append([dark, *(finish(f, size * zoom) for f in frames)])
        self.crowd = [
            [finish(sprites.create_crowd(row, up), zoom) for up in (False, True)]
            for row in range(len(CROWD_ROWS))
        ]
        scale = KITTEN_SCALE * zoom
        self.kitten = finish(create_dancer(KITTEN, BACK), scale)
        self.arm_images = [create_arm(KITTEN, length) for length in ARM_LENGTHS]
        self.hand_glows = [
            create_glow(color, round(120 * zoom)) for color in LANE_COLORS
        ]

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        game = self.game
        self.clock.update(dt)
        raised = [self.motion.is_raised(side) for side in BOTH]
        beat, duration = self.clock.beat, self.clock.beat_duration
        for name, note in game.update(dt, playing, raised, beat, duration):
            self._handle(name, note)
        self.score = game.hits
        self.show += (game.show - self.show) * min(1.0, 2 * dt)
        self.lamp_age += dt
        self.join_age += dt
        self.sparkles.update(dt)
        for side in BOTH:
            self.flashes[side] += dt
            self.strings[side] = max(0.0, self.strings[side] - 1.6 * dt)
        self._move_arms(dt)
        self._light_stage()
        self._move_fireworks(dt)
        for note in game.notes:
            if note.state == HOLDING and random.random() < 22 * dt:
                x = road_x(lane_offset(note.side), 1) * self.zoom
                self.sparkles.add(x, HIT_Y * self.zoom, 300)
        if game.finished:
            self.win(3)

    def _handle(self, name: str, note: Optional[Note]) -> None:
        zoom = self.zoom
        if name == HIT:
            variant = self.game.row + note.side
            if not note.double or note.side == LEFT or self.flashes[LEFT] > 0.05:
                play_sound(f"chime_{chime_at(note.beat, variant)}")
            self.flashes[note.side] = 0.0
            self.strings[note.side] = 1.0
            place = road_x(lane_offset(note.side), 1) * zoom, HIT_Y * zoom
            color = LANE_COLORS[note.side]
            colors = (color, mix(color, WHITE, 0.6), GOLD)
            self.particles.burst(place, colors, 18, 460 * zoom, 9 * zoom, 0.6)
        elif name == TICK:
            self.flashes[note.side] = 0.12
            self.strings[note.side] = 1.0
            if not note.double or note.side == LEFT:
                play_sound(f"chime_{chime_at(self.game.beat, note.ticks)}")
        elif name == HELD:
            play_sound("sparkle")
            place = road_x(lane_offset(note.side), 1) * zoom, HIT_Y * zoom
            self.particles.burst(place, SPOT_COLORS, 30, 560 * zoom, 10 * zoom, 0.8)
        elif name == HELP:
            self.show_hint()
        elif name == FINALE:
            play_sound("magic")

    def _light_stage(self) -> None:
        """One more lamp, one more musician"""
        lit = round(NUM_LAMPS * self.show)
        if lit > self.lit_lamps:
            self.lit_lamps, self.lamp_age = lit, 0.0
        if self.joined < len(BAND) and self.show >= JOIN_LEVELS[self.joined]:
            _, x, y, _ = BAND[self.joined]
            self.joined += 1
            self.join_age = 0.0
            play_sound("sparkle")
            for _ in range(16):
                self.sparkles.add(x * self.zoom, (y - 70) * self.zoom, 320)

    def _move_arms(self, dt: float) -> None:
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            hand = self.motion.hands[side]
            if hand is None:
                target = 22.0
            elif self.motion.is_raised(side):
                target = 152.0  # Just below the target of the notes
            else:
                outside = sign * hand.x - 0.5
                target = math.degrees(math.atan2(outside, hand.y))
                target = min(max(target, 8), 100)
            self.arms[side] += (target - self.arms[side]) * min(1.0, dt / 0.06)

    def _move_fireworks(self, dt: float) -> None:
        for firework in self.fireworks:
            firework[2] += dt
        self.fireworks = [f for f in self.fireworks if f[2] < FIREWORK_DURATION]
        if self.game.finale_time is None:
            return
        if random.random() < 2.5 * dt:
            self._launch(random.uniform(80, 640), random.choice(SPOT_COLORS))
        for side in BOTH:  # The player launches some too
            raised = self.motion.is_raised(side)
            if raised and not self.was_raised[side]:
                x = random.uniform(80, 300) + (340 if side == RIGHT else 0)
                self._launch(x, LANE_COLORS[side])
                self.flashes[side] = 0.0
            self.was_raised[side] = raised

    def _launch(self, x: float, color) -> None:
        if len(self.fireworks) < 6:
            self.fireworks.append([x, random.uniform(70, 260), 0.0, color])
            play_sound("pop")

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen = self.screen
        screen.blit(self.background, (0, 0))
        self._draw_fireworks()
        self._draw_lamps()
        self._draw_band()
        self._draw_beams()
        self._draw_crowd()
        self._draw_lanes()
        self._draw_notes()
        self._draw_kitten()
        self.sparkles.draw(screen)

    def _add(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def _blit(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place)

    def _draw_fireworks(self) -> None:
        zoom = self.zoom
        for x, y, age, color in self.fireworks:
            radius = 130 * sprites.firework(age)
            fade = 1 - age / FIREWORK_DURATION
            for index in range(26):
                length = radius * (1 if index % 2 else 0.62)
                direction = Vector(0, -length).rotate(index * 360 / 26)
                center = Vector(x, y + 50 * age * age) + direction
                tint = mix(color, WHITE, 0.5 if index % 2 else 0.1)
                size = (6.5 * fade + 1) * zoom
                pygame.draw.circle(self.screen, tint, center * zoom, size)

    def _draw_lamps(self) -> None:
        final = self.game.finale_time is not None
        beat = int(2 * self.clock.beat)
        for index, (x, y) in enumerate(self.lamp_places):
            # From both sides to the top
            rank = 2 * index if index <= NUM_LAMPS // 2 else 2 * (NUM_LAMPS - index) - 1
            lit = rank < self.lit_lamps and not (final and (index + beat) % 3 == 0)
            self._blit(self.lamps[lit][index], x, y)

    def _draw_band(self) -> None:
        beat = self.clock.beat
        for index, (_, x, y, size) in enumerate(BAND):
            playing = index < self.joined
            frame = 1 + int(2 * beat + 0.5 * index) % 2 if playing else 0
            image = self.band[index][frame]
            if playing:
                self._add(self.stage_glow, x, y - 80)
                lively = 5 + 15 * self.show
                phase = beat + 0.5 * (index % 2)
                y -= lively * abs(math.sin(math.pi * phase)) * (index > 0)
            self._blit(image, x, y - 0.5 * 250 * size + 8)

    def _draw_beams(self) -> None:
        """More and more projectors, moving with the music"""
        count = min(1 + int(4 * self.show), len(PROJECTORS))
        flash = min(self.flashes)
        for index in range(count):
            x, direction = PROJECTORS[index]
            swing = math.sin(math.pi * self.clock.beat / 4 + 1.3 * index) * direction
            angle = round((swing + 1) / 2 * (len(BEAM_ANGLES) - 1))
            color = (index + int(self.clock.beat / 4)) % len(SPOT_COLORS)
            image = self.beams[color][angle]
            place = image.get_rect(midtop=(x * self.zoom, 0))
            self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)
        if flash < 0.2:  # A note lights the stage
            side = LEFT if self.flashes[LEFT] <= self.flashes[RIGHT] else RIGHT
            self._add(self.glows[side], 200 if side == LEFT else 520, 350)

    def _draw_crowd(self) -> None:
        beat = self.clock.beat
        up = self.show > STICKS_UP
        for row, (_, size) in enumerate(CROWD_ROWS):
            lively = (4 + 20 * self.show) * size
            hop = lively * abs(math.sin(math.pi * (beat + 0.5 * (row % 2))))
            arms = up and (self.show > 0.6 or row % 2 == int(beat / 2) % 2)
            image = self.crowd[row][arms]
            top = (sprites.crowd_top(row) - hop) * self.zoom
            self.screen.blit(image, (0, top))

    def _draw_lanes(self) -> None:
        """Lines on the beats, light of the raised arms, strings, targets"""
        zoom, screen, game = self.zoom, self.screen, self.game
        top = int(road_y(FAR)) * zoom
        for side in BOTH:
            if self.motion.is_raised(side) or self.flashes[side] < 0.15:
                x = 0 if side == LEFT else self.width // 2
                light = self.lane_lights[side]
                screen.blit(light, (x, top), special_flags=pygame.BLEND_RGB_ADD)
        first = math.ceil(game.beat - 0.5)
        for beat in range(first, first + 9):
            scale = scale_at(game.delay(beat))
            if FAR < scale < 1.5:
                strong = beat % 4 == 0
                color = (150, 124, 190) if strong else (84, 66, 126)
                half, y = 240 * scale, road_y(scale) * zoom
                start, end = road_x(-240, scale) * zoom, road_x(240, scale) * zoom
                width = max(1, round((9 if strong else 6) * scale * zoom))
                if half > 0:
                    pygame.draw.line(screen, color, (start, y), (end, y), width)
        for side in BOTH:
            self._draw_string(side)
            pressed = self.motion.is_raised(side)
            image = self.targets[side][pressed]
            if self.flashes[side] < 0.2:
                image = pygame.transform.rotozoom(image, 0, 1.2 - self.flashes[side])
            self._blit(image, road_x(lane_offset(side), 1), HIT_Y)
            if self.flashes[side] < FLASH_DURATION:
                self._add(self.glows[side], road_x(lane_offset(side), 1), HIT_Y)
                ratio = self.flashes[side] / FLASH_DURATION
                rect = pygame.Rect(0, 0, (220 + 170 * ratio) * zoom, 0)
                rect.height = round(rect.width * 0.68)
                rect.center = road_x(lane_offset(side), 1) * zoom, HIT_Y * zoom
                width = max(1, round(12 * (1 - ratio) * zoom))
                pygame.draw.ellipse(screen, LANE_COLORS[side], rect, width)

    def _draw_string(self, side: int) -> None:
        """It vibrates after a note"""
        strength = self.strings[side]
        if strength <= 0:
            return
        points = []
        for step in range(25):
            scale = FAR + (1 - FAR) * step / 24
            wave = math.sin(math.pi * step / 24) * math.sin(1.1 * step + 50 * self.time)
            x = road_x(lane_offset(side) + 30 * strength * wave, scale)
            points.append((x * self.zoom, road_y(scale) * self.zoom))
        color = mix(LANE_COLORS[side], WHITE, 0.6)
        pygame.draw.lines(self.screen, color, False, points, max(2, int(6 * self.zoom)))

    def _draw_notes(self) -> None:
        """The furthest ones first"""
        game = self.game
        notes = sorted(game.notes, key=lambda note: -note.beat)
        for note in notes:
            if note.length:
                self._draw_ribbon(note)
        for note in notes:
            if note.double and note.side == LEFT and note.state == WAITING:
                self._draw_link(note)
        for note in notes:
            delay = game.delay(note.beat)
            if note.state == HOLDING:
                delay = 0.0
            elif note.state != WAITING and (note.state == CAUGHT or delay < -0.9):
                continue
            scale = scale_at(delay)
            if scale < FAR or scale > 1.5:
                continue
            level = round(math.log(scale * self.zoom) / math.log(SIZE_STEP))
            image = resize(self.gems[note.side], level)
            if note.state == MISSED:  # Goes away, without any drama
                image = image.copy()
                image.set_alpha(110, 0)
            x = road_x(lane_offset(note.side), scale)
            self._blit(image, x, road_y(scale))

    def _draw_ribbon(self, note: Note) -> None:
        """Long note: the arm stays up until its end"""
        start = self.game.delay(note.beat)
        end = self.game.delay(note.beat + note.length)
        if note.state == HOLDING:
            start = 0.0
        if note.state == CAUGHT or end < 0:
            return
        far, near = max(scale_at(end), FAR), min(scale_at(start), 1.5)
        if near <= far:
            return
        color = LANE_COLORS[note.side]
        if note.state == MISSED:
            color = mix(color, (40, 28, 80), 0.6)
        middle = lane_offset(note.side)
        glow = 8 * math.sin(20 * self.time) if note.state == HOLDING else 0
        for half, tint in (
            (52 + glow, WHITE),
            (43 + glow, color),
            (16, mix(color, WHITE, 0.5)),
        ):
            points = [
                (road_x(middle + sign * half, scale), road_y(scale))
                for scale, sign in ((far, -1), (far, 1), (near, 1), (near, -1))
            ]
            points = [(x * self.zoom, y * self.zoom) for x, y in points]
            pygame.draw.polygon(self.screen, tint, points)

    def _draw_link(self, note: Note) -> None:
        """Both arms together"""
        scale = scale_at(self.game.delay(note.beat))
        if FAR < scale < 1.4:
            y = road_y(scale) * self.zoom
            start, end = (road_x(s * 70, scale) * self.zoom for s in (-1, 1))
            width = max(2, round(34 * scale * self.zoom))
            pygame.draw.line(self.screen, WHITE, (start, y), (end, y), width)
            pygame.draw.line(
                self.screen, GOLD, (start, y), (end, y), max(1, round(0.6 * width))
            )

    def _draw_kitten(self) -> None:
        """Seen from behind, with the arms of the player"""
        if self.countdown.visible or self.hint_time > 0 and not self.over:
            return  # The pictogram is there
        beat = self.clock.beat
        x, y = KITTEN_PLACE
        y -= 7 * abs(math.sin(math.pi * beat))
        x += 5 * math.sin(math.pi * beat)
        self._blit(self.kitten, x, y)
        scale = KITTEN_SCALE
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            angle = self.arms[side]
            raised = self.motion.is_raised(side)
            shoulder = Vector(x + sign * SHOULDER[0] * scale, y + 40 * scale)
            blit_arm(
                self.screen,
                self.arm_images[raised],
                shoulder * self.zoom,
                sign * angle,
                scale * self.zoom,
            )
            if raised:
                hand = Vector(0, (ARM_LENGTHS[1] - 14) * scale).rotate(-sign * angle)
                self._add(self.hand_glows[side], *(shoulder + hand))

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Raises the arms a bit in advance: the camera is late"""
        hands = []
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            up = self.game.finale_time is not None and int(self.clock.beat) % 2 == side
            for note in self.game.notes:
                if note.side == side and note.state in (WAITING, HOLDING):
                    start = self.game.delay(note.beat) - LATENCY
                    end = self.game.delay(note.beat + note.length)
                    up = up or start < 0.1 and end > -0.35
            hands.append((sign * 0.8, -1.3) if up else (sign * 0.75, 1.1))
        body.side = 0.0
        body.hands = tuple(hands)


assert scale_at(AHEAD) < FAR  # The notes appear at the end of the highway

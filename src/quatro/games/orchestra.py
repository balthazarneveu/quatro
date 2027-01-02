"""Concert hall: the child conducts an orchestra of animals with both arms.

A hand shows a section: it wakes up, and really enters the music. Big gestures make the
music loud and the hall bright, small ones make everything soft.
"""

import math
import random
from functools import lru_cache
from typing import List, Optional

import pygame

from quatro.control.body_motion import LEFT, RAISED, RIGHT
from quatro.control.camera.fake import UP, FakeBody
from quatro.games.orchestra_world import (
    ANNOUNCE,
    ANNOUNCE_DURATION,
    ARMS,
    BRASS,
    CRESCENDO,
    CRESCENDO_PHASE,
    DRUMS,
    LOUD,
    MOOD_DURATION,
    NUM_BEATS,
    NUM_LIGHTS,
    OVATION,
    SIDES,
    SLEEPY,
    SOFT,
    STRINGS,
    TEMPO,
    WINDS,
    OrchestraGame,
    find_section,
    measure_strength,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import orchestra_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import WHITE, finish, mix
from quatro.graphics.animation.orchestra_sprites import (
    HARPIST,
    MOON,
    SEATS,
    SECTION_CENTERS,
    SECTION_COLORS,
    STAR,
    SUN,
)
from quatro.graphics.animation.statue_sprites import (
    ARM_STEP,
    SHOULDER,
    blit_arm,
    create_note,
)
from quatro.graphics.depth_sprite import create_glow
from quatro.graphics.pictograms import TOUCH
from quatro.graphics.sparkles import Sparkles
from quatro.sound.music_clock import MusicClock
from quatro.sound.sound import play_sound
from quatro.sound.stems import Stems, play_once

Vector = pygame.Vector2

LAYERS = tuple(f"music_orchestra_{n}" for n in ("strings", "winds", "brass", "drums"))
LAST_CHORD, CRASH_SOUND, APPLAUSE = (
    f"music_orchestra_{name}" for name in ("finale", "crash", "applause")
)
# Everything together is louder than the other musics, without any saturation
BASE_VOLUME, VOLUMES = 0.8, (0.8, 0.75, 0.7, 0.6)
ENCORE = 3.4  # seconds after the last chord: the harp is heard again
MUSIC_FADE = 1.0  # seconds, at the beginning

CONDUCTOR, CONDUCTOR_SCALE = (360, 948), 0.92  # Center of the body
ARM = 88  # Length
DESK = (360, 822)
SIGN_PLACE = (360, 222)
SIGNS = {SOFT: MOON, LOUD: SUN}
SIGN_TIME = 0.8  # seconds to come down
MOVES = (-1.0, 0.0, 1.0, 0.0)  # Images of a musician playing
NUM_GLOWS = 5  # Brightnesses
# Light of the hall: multiplies the colors
NIGHT, DIM, FULL = (176, 176, 214), (150, 124, 142), (255, 250, 240)
NUM_NIGHTS = 7  # Images between the warm hall and the light of the moon
CHORD_FLASH = 0.9  # seconds
SPOT_LEVELS = 4
VALANCE, SEATS_Y = 84, 1216  # Bottom of the valance, top of the seats


def smooth_step(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@lru_cache(maxsize=48)
def _turned(image: pygame.Surface, step: int) -> pygame.Surface:
    turned = pygame.transform.rotozoom(image, 15 * step, 1.0)
    turned.set_alpha(255, pygame.RLEACCEL)
    return turned


class OrchestraScene(WorldScene):
    MUSIC = "music_orchestra"
    HINT = TOUCH
    HINT_Y = 0.91
    LOADING_COLOR = (104, 14, 40)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "pop", "whoosh") + LAYERS
    SOUNDS += (LAST_CHORD, CRASH_SOUND, APPLAUSE)
    SOUNDS += tuple(f"chime_{index}" for index in range(5))

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.game = OrchestraGame(self.duration)
        self.clock = MusicClock(self.MUSIC, TEMPO, NUM_BEATS)
        self.stems = Stems(self.MUSIC, LAYERS)
        self.sparkles = Sparkles(self.zoom)
        self.last_chord: Optional[pygame.mixer.Channel] = None
        self.pointed: List[Optional[int]] = [None, None]
        self.hands = [Vector(225, 1010), Vector(495, 1010)]  # On the screen. Smooth
        self.arms = [15.0, 15.0]  # Angles
        self.light = [0.0, 0.0, 0.0]  # Of the hall
        self.night = 0.0  # 0 to 1
        self.sign = ""
        self.sign_height = 0.0  # 1 = visible
        self.notes: List[list] = []  # [x, y, age, color, sway]
        self.dust: List[list] = []  # From the hands: [start, end, age, bend, color]
        self.roses: List[list] = []  # [x, y, speed x, speed y, angle, ground]
        self.flash_age = self.crash_age = 9.0
        self.clapped = False
        self.beat = 0
        self.levels = [0.0] * 4  # Of the lights of the sections. Smooth
        self._load_hall()
        self._load_lights()
        self._load_people()

    def _load_hall(self) -> None:
        zoom, size = self.zoom, (self.width, self.height)
        hall = sprites.create_hall()
        hall = pygame.transform.smoothscale(hall, size).convert()
        self.backgrounds = [
            sprites.create_night(hall, level / (NUM_NIGHTS - 1))
            for level in range(NUM_NIGHTS)
        ]
        self.valance = finish(sprites.create_valance(), zoom)
        self.audience = [
            finish(sprites.create_audience(up), zoom) for up in (False, True)
        ]
        self.pipes = [
            (pygame.transform.smoothscale_by(image, zoom).convert(), x, top, width)
            for image, (x, top, width) in zip(
                sprites.create_lit_pipes(), sprites.pipe_places()
            )
        ]
        self.desk = finish(sprites.create_desk(), zoom)
        self.rose = finish(sprites.create_rose(), 0.8 * zoom)

    def _load_lights(self) -> None:
        zoom = self.zoom
        self.spots = {}
        self.spot_places = []  # Left side
        for section, (x, y) in enumerate(SECTION_CENTERS):
            image = sprites.create_spot(SIDES[section], round(y + 118), 146)
            image = pygame.transform.smoothscale_by(image, zoom).convert()
            image.set_colorkey((0, 0, 0))
            rect = image.get_bounding_rect()
            hidden = round(VALANCE * zoom)  # The projector is behind the valance
            rect = pygame.Rect(rect.x, hidden, rect.width, rect.bottom - hidden)
            image = image.subsurface(rect).copy()
            image.set_colorkey(None)
            self.spot_places.append(((x - 210) * zoom + rect.x, rect.y))
            for level in range(SPOT_LEVELS):
                lit = image.copy()
                shade = round(255 * (0.5 + 0.5 * level / (SPOT_LEVELS - 1)))
                lit.fill((shade,) * 3, special_flags=pygame.BLEND_RGB_MULT)
                self.spots[section, level] = lit
        self.glows = [
            [
                pygame.transform.smoothscale(
                    create_glow(mix((0, 0, 0), color, 0.13 * level), 160),
                    (round(320 * zoom), round(240 * zoom)),
                ).convert()
                for level in range(1, NUM_GLOWS + 1)
            ]
            for color in SECTION_COLORS
        ]
        self.dust_images = [
            [
                create_glow(mix(color, WHITE, 0.4), round(size * zoom)).convert()
                for size in (26, 40, 54)
            ]
            for color in (*SECTION_COLORS, (255, 226, 150))
        ]
        self.calls = [
            [finish(image, size * zoom) for size in (0.86, 0.93, 1.0, 1.07)]
            for image in sprites.create_call()
        ]
        self.signs = {
            kind: [
                finish(sprites.create_sign(kind, frame), zoom)
                for frame in range(sprites.NUM_FIGURES)
            ]
            for kind in (MOON, SUN, STAR)
        }
        self.sign_lights = {
            kind: [finish(sprites.create_light(kind, lit), zoom) for lit in (0, 1)]
            for kind in (MOON, SUN)
        }
        self.note_images = [
            [finish(create_note(color), s * zoom) for s in (0.35, 0.5, 0.65)]
            for color in SECTION_COLORS
        ]

    def _load_people(self) -> None:
        self.musicians = {}
        for name, instrument, _, _, size in sum(SEATS, ()) + (HARPIST,):
            images = [
                sprites.create_musician(name, instrument, move, mood)
                for move, mood in ((-1, "awake"), (0, "laugh"), (1, "awake"))
            ]
            zoom = size * self.zoom
            frames = [finish(images[k], zoom) for k in (0, 1, 2, 1)]
            asleep = sprites.create_musician(name, instrument, 0, "asleep")
            tired = finish(asleep, zoom)
            asleep.fill((104, 100, 168), special_flags=pygame.BLEND_RGB_MULT)
            self.musicians[name, instrument] = frames, tired, finish(asleep, zoom)
        scale = CONDUCTOR_SCALE * self.zoom
        self.conductor = [
            finish(sprites.create_conductor(front), scale) for front in (False, True)
        ]
        self.sleeves = [sprites.create_sleeve(ARM, baton) for baton in (False, True)]
        nowhere = pygame.Surface((8, 8))
        for side, sign in ((LEFT, -1), (RIGHT, 1)):  # Prepared: no slow image later
            for angle in range(8, 190, ARM_STEP):
                blit_arm(nowhere, self.sleeves[side], Vector(), sign * angle, scale)

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        game, motion = self.game, self.motion
        self.clock.update(dt)
        for side in (LEFT, RIGHT):
            hand = motion.hands[side] if playing else None
            self.pointed[side] = find_section(hand, game.called, self.pointed[side])
        strength = measure_strength(motion.energies, motion.hands)
        beat = int(self.clock.beat)
        events = game.update(
            dt,
            playing,
            self.pointed,
            strength,
            motion.arms_up,
            motion.flapped,
            beat != self.beat,
        )
        self.beat = beat
        for name, value in events:
            getattr(self, f"_on_{name}")(value)
        self.score = game.score
        self._play_music(dt)
        self._move_arms(dt)
        self._move_lights(dt)
        self._move_things(dt)
        if game.phase == OVATION and not self.clapped and game.phase_time > 1.3:
            self.clapped = True
            play_sound(APPLAUSE)
        if playing and any(4.0 < s.call_time < 4.0 + dt for s in game.sections):
            self.show_hint()
        if game.finished:
            self.win(3)

    def _play_music(self, dt: float) -> None:
        """What is heard depends on the gestures"""
        game = self.game
        base = BASE_VOLUME * game.base_gain * min(1.0, self.time / MUSIC_FADE)
        levels = [VOLUMES[index] * game.gain(index) for index in range(4)]
        if game.phase in (CRESCENDO_PHASE, OVATION):  # Another sound replaces them
            levels = [0.0] * 4
            encore = game.phase == OVATION and game.phase_time > ENCORE
            base = 0.6 * min(1.0, game.phase_time - ENCORE) if encore else 0.0
        self.stems.update(dt, base, levels)
        if self.last_chord is not None:
            volume = 0.8 + 0.2 * game.intensity if game.phase == CRESCENDO_PHASE else 1
            self.last_chord.set_volume(volume)
            if game.phase_time > 4 and game.phase == OVATION:
                self.last_chord = None  # The channel is available again

    def _on_called(self, section: int) -> None:
        play_sound("sparkle")

    def _on_woken(self, section: int) -> None:
        play_sound(f"chime_{section}")
        x, y = SECTION_CENTERS[section]
        for _ in range(22):
            spread = Vector(random.uniform(-120, 120), random.uniform(-70, 40))
            self.sparkles.add(
                (x + spread.x) * self.zoom, (y + spread.y) * self.zoom, 260
            )
        for _ in range(4):
            self._add_note(section)

    def _on_asleep(self, section: int) -> None:
        """Silently"""

    def _on_phase(self, _) -> None:
        phase = self.game.phase
        if phase == ANNOUNCE:
            self.sign = SIGNS[self.game.mood]
            play_sound("whoosh")
        elif phase == ARMS:
            self.sign = STAR
            play_sound("magic")
        elif phase == CRESCENDO_PHASE:
            self.last_chord = play_once(LAST_CHORD)

    def _on_light(self, number: int) -> None:
        if self.game.phase == SOFT:
            play_sound(f"chime_{number % 5}")
        place = self._sign_light(number) * self.zoom
        for _ in range(7):
            self.sparkles.add(*place, 190)

    def _on_bravo(self, _) -> None:
        play_sound("magic")
        zoom = self.zoom
        if self.game.phase == LOUD:
            for x in (90, 630):
                self.particles.burst(
                    (x * zoom, 560 * zoom),
                    SECTION_COLORS,
                    36,
                    620 * zoom,
                    9 * zoom,
                    1.2,
                )
        for _ in range(30):
            x, y = random.uniform(80, 640), random.uniform(150, 760)
            self.sparkles.add(x * zoom, y * zoom, 120)

    def _on_crash(self, _) -> None:
        """Both arms go down: the big drum and the cymbals answer immediately"""
        self.crash_age = 0.0
        channel = play_once(CRASH_SOUND, 0.3 + 0.4 * min(self.game.intensity, 1.0))
        del channel
        x, y = SECTION_CENTERS[DRUMS]
        colors = (SECTION_COLORS[DRUMS], sprites.PALE_GOLD)
        zoom = self.zoom
        self.particles.burst(
            (x * zoom, (y - 20) * zoom), colors, 16, 380 * zoom, 8 * zoom
        )

    def _on_chord(self, _) -> None:
        self.flash_age = 0.0
        zoom = self.zoom
        for x, y in ((120, 420), (600, 420), (360, 300), (90, 700), (630, 700)):
            self.particles.burst(
                (x * zoom, y * zoom), SECTION_COLORS, 26, 640 * zoom, 10 * zoom, 1.3
            )

    # Animation

    def _move_arms(self, dt: float) -> None:
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            hand = self.motion.hands[side]
            if hand is None:
                sway = math.sin(math.pi * self.clock.beat / 2)
                target = 24 + 6 * sign * sway
            else:
                outside = sign * hand.x - 0.5
                target = math.degrees(math.atan2(outside, hand.y))
                target += 360 if target < -90 else 0
                target = min(max(target, 8), 186)
            self.arms[side] += (target - self.arms[side]) * min(1.0, dt / 0.06)
            shoulder = self._shoulder(side)
            reach = Vector(0, (ARM - 8) * CONDUCTOR_SCALE)
            self.hands[side] = shoulder + reach.rotate(-sign * self.arms[side])

    def _shoulder(self, side: int) -> Vector:
        x, y = CONDUCTOR
        sign = -1 if side == LEFT else 1
        scale = CONDUCTOR_SCALE
        y -= 4 * abs(math.sin(math.pi * self.clock.beat / 2))
        return Vector(x + sign * SHOULDER[0] * scale, y + (SHOULDER[1] + 10) * scale)

    def _move_lights(self, dt: float) -> None:
        game = self.game
        intensity = self._brightness()
        ratio = min(1.0, 5 * dt)
        quiet = game.phase == SOFT
        if game.phase == ANNOUNCE and game.mood == SOFT:
            quiet = game.phase_time > 0.6 * ANNOUNCE_DURATION
        self.night += (float(quiet) - self.night) * min(1.0, 2.2 * dt)
        target = mix(DIM, FULL, 0.15 + 0.85 * intensity)
        target = mix(target, mix(NIGHT, FULL, 0.3 * intensity), self.night)
        self.light = [a + (b - a) * ratio for a, b in zip(self.light, target)]
        for index in range(4):
            gain = game.gain(index)
            if game.phase in (CRESCENDO_PHASE, OVATION):
                gain = intensity
            self.levels[index] += (gain - self.levels[index]) * min(1.0, 8 * dt)
        visible = game.phase in (ANNOUNCE, SOFT, LOUD, ARMS)
        move = dt / SIGN_TIME * (1 if visible else -1)
        self.sign_height = min(max(self.sign_height + move, 0.0), 1.0)
        self.flash_age += dt
        self.crash_age += dt

    def _brightness(self) -> float:
        game = self.game
        if game.phase == OVATION:
            return 1.0
        if game.phase == CRESCENDO_PHASE:
            return 0.2 + 0.8 * (game.phase_time / CRESCENDO) ** 1.5
        return game.intensity

    def _add_note(self, section: int) -> None:
        _, _, x, y, _ = random.choice(SEATS[section])
        place = x + random.uniform(-30, 30), y - 130
        self.notes.append([*place, 0.0, section, random.uniform(0, 6)])

    def _move_things(self, dt: float) -> None:
        for note in self.notes:
            note[2] += dt
            note[1] -= (60 + 60 * self.game.intensity) * dt
        self.notes = [note for note in self.notes if note[2] < 1.6]
        for index, level in enumerate(self.levels):
            if random.random() < 2.6 * level * dt:
                self._add_note(index)
        for side, section in enumerate(self.pointed):
            if section is not None and random.random() < 34 * dt:
                end = Vector(SECTION_CENTERS[section])
                end += Vector(random.uniform(-110, 110), random.uniform(-50, 50))
                bend = random.uniform(40, 130) * (-1 if side == LEFT else 1)
                self.dust.append([Vector(self.hands[side]), end, 0.0, bend, section])
        for dust in self.dust:
            dust[2] += dt / 0.45
        self.dust = [dust for dust in self.dust if dust[2] < 1]
        if self.night > 0.5 and random.random() < 5 * self.night * dt:
            x, y = random.uniform(80, 640), random.uniform(140, 900)
            self.sparkles.add(x * self.zoom, y * self.zoom, 30)
        self._move_roses(dt)
        self.sparkles.update(dt)

    def _move_roses(self, dt: float) -> None:
        game = self.game
        if game.phase == OVATION and len(self.roses) < 26:
            if random.random() < 7 * dt:
                x, ground = random.uniform(40, 680), random.uniform(820, 1080)
                end = 360 + random.choice((-1, 1)) * random.uniform(95, 250)
                move = (end - x) / 1.25
                self.roses.append(
                    [x, 1300, move, -1010, random.uniform(0, 360), ground]
                )
        for rose in self.roses:
            if rose[3] > 0 and rose[1] >= rose[5]:
                continue  # On the floor
            rose[0] += rose[2] * dt
            rose[1] += rose[3] * dt
            rose[3] += 1150 * dt
            rose[4] += 300 * dt

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen = self.screen
        screen.blit(self.backgrounds[round(self.night * (NUM_NIGHTS - 1))], (0, 0))
        light = [min(255, int(value)) for value in self.light]
        area = pygame.Rect(0, 0, self.width, round(SEATS_Y * self.zoom))
        area.top = round(0.4 * VALANCE * self.zoom)  # Nothing which is hidden
        screen.fill(light, area, special_flags=pygame.BLEND_RGB_MULT)
        self._draw_pipes()
        self._draw_sign()
        self._blit(self.valance, 360, 65)
        for section in (BRASS, DRUMS, STRINGS, WINDS):
            self._draw_glow(section)
        self._draw_harpist()
        for section in (BRASS, DRUMS, STRINGS, WINDS):
            self._draw_section(section)
        self._draw_spots()
        self._draw_notes()
        self._draw_conductor()
        self._draw_dust()
        self._draw_audience()
        self._draw_roses()
        self._draw_calls()
        self.sparkles.draw(screen)

    def _blit(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place)

    def _add(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_pipes(self) -> None:
        """Full of light when the music is loud, from the middle to the sides"""
        zoom, count = self.zoom, len(self.pipes)
        level = self._brightness()
        for index, (image, x, top, width) in enumerate(self.pipes):
            away = abs(index - count // 2) / (count // 2)
            wave = 0.1 * math.sin(2 * math.pi * self.clock.beat + 1.7 * index)
            height = min(max(1.5 * level - 0.6 * away + wave * level, 0.0), 1.0)
            pixels = round(image.get_height() * height)
            if pixels > 0:
                hidden = image.get_height() - pixels
                place = (x - width / 2) * zoom, top * zoom + hidden
                area = (0, hidden, image.get_width(), pixels)
                self.screen.blit(image, place, area)

    def _sign_light(self, number: int) -> Vector:
        direction = Vector(0, -1).rotate(360 / NUM_LIGHTS * number)
        return self._sign_center() + direction * sprites.SIGN_RADIUS

    def _sign_center(self) -> Vector:
        x, y = SIGN_PLACE
        swing = 5 * math.sin(1.7 * self.time)
        return Vector(x + swing, y - 400 * (1 - smooth_step(self.sign_height)))

    def _draw_sign(self) -> None:
        if self.sign_height <= 0 or not self.sign:
            return
        zoom, center = self.zoom, self._sign_center()
        for side in (-1, 1):
            start = (360 + side * 58) * zoom, 0
            end = (center.x + side * 58) * zoom, (center.y - 70) * zoom
            pygame.draw.line(
                self.screen, sprites.GOLD, start, end, max(1, round(4 * zoom))
            )
        speed = 0.5 if self.sign == MOON else 1.0  # Turns for each beat... and a half
        frames = self.signs[self.sign]
        frame = int(self.clock.beat * speed / 2 * len(frames)) % len(frames)
        self._blit(frames[frame], *center)
        if self.sign == STAR:
            return
        lit = int(NUM_LIGHTS * self.game.reward + 1e-6)
        for number in range(NUM_LIGHTS):
            image = self.sign_lights[self.sign][number < lit]
            self._blit(image, *self._sign_light(number))

    def _draw_glow(self, section: int) -> None:
        level = round(NUM_GLOWS * min(1.25 * self.levels[section], 1.0))
        if level > 0:
            x, y = SECTION_CENTERS[section]
            self._add(self.glows[section][level - 1], x, y - 10)

    def _draw_section(self, index: int) -> None:
        """The furthest ones first. They move more when the music is loud"""
        section, beat = self.game.sections[index], self.clock.beat
        for rank, (name, instrument, x, y, size) in enumerate(SEATS[index]):
            frames, tired, asleep = self.musicians[name, instrument]
            phase = beat + 0.25 * rank
            if not section.awake:
                image = asleep
                y += 5 + 2 * math.sin(1.6 * self.time + rank)  # Breathing
                if section.called:
                    x += 2.5 * math.sin(9 * self.time + rank) * (self.time % 1 < 0.4)
            elif section.life < SLEEPY and not self.game.finale:
                image = tired
                y += 5 + 4 * math.sin(2 * self.time + rank)
            else:
                image = frames[int(2 * phase) % len(frames)]
                lively = 2 + 15 * self.levels[index] + 6 * section.solo
                y -= lively * abs(math.sin(math.pi * phase))
                if section.age < 0.5:  # Wakes up
                    y -= 30 * math.sin(math.pi * section.age / 0.5)
                elif self.game.phase == OVATION:
                    y -= 14 * abs(math.sin(math.pi * 1.5 * phase))
            self._blit_seat(image, x, y, size)

    def _draw_harpist(self) -> None:
        name, instrument, x, y, size = HARPIST
        frames = self.musicians[name, instrument][0]
        image = frames[int(self.clock.beat) % len(frames)]
        y -= 3 * abs(math.sin(math.pi * self.clock.beat / 2))
        self._blit_seat(image, x, y, size)

    def _blit_seat(self, image: pygame.Surface, x, y, size: float) -> None:
        middle = y - (sprites.SEAT + 20) * size
        self._blit(image, x, middle + 20 * size)

    def _draw_spots(self) -> None:
        """The called section, and the ones which are conducted"""
        for index, section in enumerate(self.game.sections):
            if not section.called and not (section.solo > 0.25 and section.pointed):
                continue
            level = SPOT_LEVELS - 1
            if section.called:
                wave = 0.5 + 0.5 * math.sin(5 * self.time)
                level = round(wave * (SPOT_LEVELS - 1))
            image, place = self.spots[index, level], self.spot_places[index]
            self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_calls(self) -> None:
        """A hand to touch: on the side of the arm to raise"""
        for index in self.game.called:
            x, y = SECTION_CENTERS[index]
            wave = 0.5 + 0.5 * math.sin(5 * self.time)
            images = self.calls[SIDES[index]]
            zoom = self.zoom
            for ring in range(2):  # Ripples
                ratio = (0.9 * self.time + ring / 2) % 1.0
                radius = (50 + 74 * ratio) * zoom
                width = max(1, round(8 * (1 - ratio) * zoom))
                center = x * zoom, (y - 42) * zoom
                pygame.draw.circle(self.screen, sprites.GOLD, center, radius, width)
            self._blit(images[round(wave * (len(images) - 1))], x, y - 42)

    def _draw_notes(self) -> None:
        for x, y, age, color, sway in self.notes:
            size = 2 if 0.15 < age < 1.1 else 1 if 0.07 < age < 1.35 else 0
            self._blit(
                self.note_images[color][size], x + 12 * math.sin(3 * age + sway), y
            )

    def _draw_dust(self) -> None:
        """Light flying from the hands to the section"""
        for start, end, age, bend, color in self.dust:
            place = start + (end - start) * age
            place.x += bend * math.sin(math.pi * age)
            size = 2 if age < 0.3 else 1 if age < 0.7 else 0
            self._add(self.dust_images[color][size], *place)
        for side in (LEFT, RIGHT):
            hand = self.motion.hands[side]
            section = self.pointed[side]
            if section is not None:
                self._add(self.dust_images[section][2], *self.hands[side])
            elif hand is not None and self.motion.energies[side] > 0.25:
                self._add(self.dust_images[4][1], *self.hands[side])

    def _draw_conductor(self) -> None:
        x, y = CONDUCTOR
        game = self.game
        y -= 4 * abs(math.sin(math.pi * self.clock.beat / 2))
        front = game.phase == OVATION and game.phase_time > 0.9
        scale = CONDUCTOR_SCALE
        if not front:
            self._blit(self.desk, *DESK)
        elif game.phase_time < 2.6:  # A bow
            y += 12 * math.sin(math.pi * (game.phase_time - 0.9) / 1.7)
        self._blit(self.conductor[front], x, y)
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            angle = sign * self.arms[side]
            image = self.sleeves[side]
            blit_arm(
                self.screen,
                image,
                self._shoulder(side) * self.zoom,
                angle,
                scale * self.zoom,
            )

    def _draw_audience(self) -> None:
        game, beat = self.game, self.clock.beat
        ovation = game.phase == OVATION and game.phase_time > 0.8
        lift = 0.0
        if ovation:
            rise = smooth_step((game.phase_time - 0.8) / 0.6)
            lift = 26 * rise + 9 * abs(math.sin(7 * self.time))
        else:
            lift = 2 * math.sin(math.pi * beat / 2)
        image = self.audience[ovation]
        top = self.height - image.get_height() + (34 - lift) * self.zoom
        self.screen.blit(image, (0, top))

    def _draw_roses(self) -> None:
        for x, y, _, _, angle, _ in self.roses:
            self._blit(_turned(self.rose, round(angle / 15) % 24), x, y)

    def draw_hud(self) -> None:
        """A flash with the last chord"""
        if self.flash_age < CHORD_FLASH:
            light = round(150 * (1 - self.flash_age / CHORD_FLASH) ** 2)
            color = (light, round(0.85 * light), round(0.5 * light))
            self.screen.fill(color, special_flags=pygame.BLEND_RGB_ADD)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Answers the calls, then big or small gestures"""
        game, time = self.game, self.time
        places = {
            STRINGS: (-1.5, 0.0),
            WINDS: (1.5, 0.0),
            BRASS: (-1.0, -1.15),
            DRUMS: (1.0, -1.15),
        }
        swing = 0.14 * math.sin(2 * math.pi * time / 1.2)
        hands = [(-0.8, 0.8 + swing), (0.8, 0.8 - swing)]
        answering = [i for i in game.called if game.sections[i].call_time > 0.5]
        recent = [i for i, s in enumerate(game.sections) if s.pointed and s.age < 1.4]
        for section in answering or recent:
            hands[SIDES[section]] = places[section]
        body.side = 0.0
        if game.phase == LOUD:
            body.flap(time, 0.9, 1.1)
        elif game.phase in (ARMS, CRESCENDO_PHASE, OVATION):
            body.hands = UP
        else:
            body.hands = tuple(hands)


assert RAISED < 0 and MOOD_DURATION > ANNOUNCE_DURATION

"""Garden party: dance with the music, and freeze like a statue when the lion looks."""

import math
import random
from functools import lru_cache
from typing import List, Optional, Sequence

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import FakeBody
from quatro.control.pose_style import get_level, measure_style
from quatro.games.statue_world import (
    CALM_DURATION,
    COUNT,
    DANCE,
    FINALE,
    FREEZE,
    NUM_BEATS,
    REWARD,
    TEMPO,
    TOP,
    StatueGame,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import statue_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import (
    FRIEND_COLORS,
    create_friend,
    finish,
    mix,
)
from quatro.graphics.animation.statue_sprites import (
    BACK,
    DOWN,
    FACE,
    KITTEN,
    LAUGH,
    PARTY,
    SIZE_STEP,
    UP,
    WATCH,
    depth_scale,
    path_center,
)
from quatro.graphics.animation.unicorn_sprites import create_star
from quatro.graphics.pictograms import STATUE
from quatro.graphics.sparkles import Sparkles
from quatro.sound.music_clock import MusicClock
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

WIDTH, HEIGHT = sprites.WIDTH, sprites.HEIGHT
PATH_START, PATH_END, PARTY_Y = 1135, 690, 850  # Height of the feet of the player
LION_PLACE, LION_SCALE = (360, 524), 0.66
WAVE_CENTER, WAVE_RADIUS, WAVE_DURATION = Vector(360, 420), 960, 0.5
BAND = 8  # Height of the lines of the wave
TURN_DURATION = 0.28  # Of the lion
LANTERN_COLORS = ((255, 226, 90), (255, 166, 60), (255, 96, 110))
MOONLIGHT = (150, 182, 250)  # On the statues of the guests
ICE, CALM_COLOR, SHAKY_COLOR = (120, 210, 255), (150, 255, 240), (255, 140, 70)
FIRST_GUESTS, PARTY_GUESTS = 2, 6  # At the beginning, and at least at the end
# Around the player: distance to the path relative to its width, then to the bottom
SLOTS = ((-1.75, 20), (1.75, 30), (-2.3, -75), (2.3, -70), (-1.2, 96), (1.25, 104))
SLOTS += ((-1.35, -130), (1.4, -128), (0.05, 130), (-2.5, 80), (2.5, 90), (0.0, -150))
ALIVE, MARBLE, GOLDEN = range(3)  # Materials of the kitten
STEPS_PER_BEAT = 2.5  # Of somebody who runs
GOLD = ((255, 236, 130), (255, 200, 70), (255, 255, 255))


def smooth_step(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


@lru_cache(maxsize=260)
def resize(image: pygame.Surface, level: int) -> pygame.Surface:
    return finish(image, SIZE_STEP**level)


class Wave:
    """Circle of light growing from the lion: a new garden replaces the old one"""

    def __init__(self, garden: pygame.Surface, cold: bool):
        self.old = self.new = garden
        self.old_cold = self.cold = cold
        self.age = WAVE_DURATION

    def start(self, garden: pygame.Surface, cold: bool) -> None:
        self.old, self.old_cold = self.new, self.cold
        self.new, self.cold = garden, cold
        self.age = 0.0

    @property
    def moving(self) -> bool:
        return self.age < WAVE_DURATION

    @property
    def radius(self) -> float:
        return WAVE_RADIUS * (self.age / WAVE_DURATION) ** 1.3

    def is_cold(self, x: float, y: float) -> bool:
        reached = not self.moving or WAVE_CENTER.distance_to((x, y)) < self.radius
        return self.cold if reached else self.old_cold

    def draw(self, screen: pygame.Surface, zoom: float) -> None:
        if not self.moving:
            screen.blit(self.new, (0, 0))
            return
        width, height = screen.get_size()
        center, radius = WAVE_CENTER * zoom, self.radius * zoom
        for y in range(0, height, BAND):
            distance = y + BAND / 2 - center.y
            half = math.sqrt(max(radius**2 - distance**2, 0.0))
            left = max(0, int(center.x - half))
            right = min(width, int(center.x + half))
            if left > 0:
                screen.blit(self.old, (0, y), (0, y, left, BAND))
            if right > left:
                screen.blit(self.new, (left, y), (left, y, right - left, BAND))
            if right < width:
                screen.blit(self.old, (right, y), (right, y, width - right, BAND))
        color = ICE if self.cold else (255, 244, 180)
        pygame.draw.circle(screen, color, center, radius, max(2, round(12 * zoom)))


class Guest:
    """Walks with the player"""

    def __init__(self, name: str, index: int, place: Sequence[float]):
        self.name, self.index = name, index
        self.position = Vector(place)
        self.age = 0.0
        self.new = True  # Until the next change of light


class StatueScene(WorldScene):
    MUSIC = "music_statue"
    HINT = STATUE
    HINT_Y = 0.6
    LOADING_COLOR = (132, 206, 96)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "boing", "pop", "bump") + tuple(
        f"chime_{index}" for index in range(5)
    )

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.game = StatueGame(self.duration)
        self.clock = MusicClock(self.MUSIC, TEMPO, NUM_BEATS)
        self.sparkles = Sparkles(self.zoom)
        self.arms = [0.0, 0.0]  # Angles
        self.notes: List[list] = []  # [x, y, age, color, sway]
        self.balloons: List[list] = []  # [x, y, speed, picture]
        self.blooming: List[tuple] = []  # Flowers: (x, y, color)
        self.bloom_age = 0.0
        self.lantern_age = 1.0
        self.lion_turn = 0.0  # 0 = back, 1 = looks at the player
        self.laugh_time = 0.0
        self.hop_forward = 10.0  # Seconds since the last leap
        self.pose_stars: List[float] = []  # Ages of the stars of this pose
        self.lifted = None  # Foot of the kitten
        self.hop_back = 0.0  # Seconds since the player has been seen
        self.bored = 0.0
        self.butterfly = Vector(-80, 500)
        self._load_gardens()
        self._load_characters()
        self._load_things()
        self.wave = Wave(self.gardens[False][0], False)
        self.guests: List[Guest] = []
        for index in range(FIRST_GUESTS):
            self._invite()
            self.guests[index].position = self._slot(index)
            self.guests[index].new = False

    def _load_gardens(self) -> None:
        size = self.width, self.height
        tables = [sprites.create_table(color) for color in PARTY[:2]]
        self.gardens = {False: [], True: []}  # Cold or not
        mound = pygame.transform.smoothscale_by(sprites.create_mound(), 0.74)
        for level in range(sprites.NUM_LEVELS):
            image = sprites.create_garden(level, tables)
            image.blit(mound, mound.get_rect(center=(WIDTH / 2, LION_PLACE[1] - 2)))
            image = pygame.transform.smoothscale(image, size).convert()
            self.gardens[False].append(image)
            self.gardens[True].append(sprites.freeze(image).convert())

    def _load_characters(self) -> None:
        zoom = self.zoom
        names = set(sprites.GUESTS[: FIRST_GUESTS + self.game.num_rounds])
        poses = {"walk0": (BACK, (150, 28)), "walk1": (BACK, (28, 150))}
        poses.update({"turn": (FACE, (150, 150)), "jump": (LAUGH, (155, 155))})
        self.dancers = {}  # [name, pose, cold]
        for name in sorted(names):
            for pose, (look, arms) in poses.items():
                image = sprites.create_dancer(name, look, arms)
                self.dancers[name, pose, False] = image
                self.dancers[name, pose, True] = sprites.petrify(image, MOONLIGHT)
        self.kitten = {}  # [look, material, foot in the air]
        for look in (BACK, LAUGH):
            for lifted in (None, LEFT, RIGHT):
                image = sprites.create_dancer(KITTEN, look, lifted=lifted)
                self.kitten[look, ALIVE, lifted] = image
                self.kitten[look, MARBLE, lifted] = sprites.petrify(image)
                self.kitten[look, GOLDEN, lifted] = sprites.gild(image)
        arm = sprites.create_arm()
        self.arm_images = (arm, sprites.petrify(arm), sprites.gild(arm))
        scale = LION_SCALE * zoom
        self.lions = {}
        for look, arms in ((BACK, DOWN), (WATCH, DOWN), (LAUGH, DOWN), (LAUGH, UP)):
            for sway in (-1, 0, 1) if look == BACK or arms == UP else (0,):
                image = sprites.create_lion(look, arms, sway)
                self.lions[look, arms, sway] = finish(image, scale)

    def _load_things(self) -> None:
        zoom = self.zoom
        self.lanterns = [
            [finish(sprites.create_lantern(color, lit), zoom) for lit in (False, True)]
            for color in LANTERN_COLORS
        ]
        self.ice_lantern = finish(sprites.create_lantern(ICE, True), zoom)
        self.note_images = [
            [finish(sprites.create_note(color), s * zoom) for s in (0.4, 0.6, 0.8)]
            for color in PARTY
        ]
        flowers = [sprites.create_flower(c) for c in sprites.FLOWER_COLORS]
        self.flower_images = {
            False: flowers,
            True: [sprites.freeze(flower, 150) for flower in flowers],
        }
        self.flower_groups = sprites.flower_places(self.game.num_rounds)
        colors = [PARTY[i:] + PARTY[:i] for i in (0, 2, 4)]
        balloons = [sprites.create_balloons(c) for c in colors]
        self.balloon_images = {
            cold: [
                finish(sprites.freeze(b) if cold else b, 0.62 * zoom) for b in balloons
            ]
            for cold in (False, True)
        }
        gramophone = sprites.create_gramophone()
        self.gramophones = [
            finish(image, 0.52 * zoom)
            for image in (gramophone, sprites.freeze(gramophone))
        ]
        self.star_images = [
            pygame.transform.smoothscale(star, (size, size))
            for star in (create_star(),)
            for size in (max(2, round(8 * step * zoom)) for step in range(1, 14))
        ]
        self.butterflies = [
            finish(create_friend(FRIEND_COLORS[2], opening), 0.34 * zoom)
            for opening in (1, 0.7, 0.35, 0.1, 0.35, 0.7)
        ]
        size = round(330 * zoom), round(110 * zoom)
        self.spot = pygame.Surface((330, 110), pygame.SRCALPHA)
        for step in range(12):
            rect = pygame.Rect(0, 0, 330 - 14 * step, 110 - 5 * step)
            rect.center = 165, 55
            color = (255, 240, 170, 40 + 14 * step)
            pygame.draw.ellipse(self.spot, color, rect)
        self.spot = pygame.transform.smoothscale(self.spot, size)
        self.shadow = pygame.Surface((130, 34), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (30, 60, 50, 80), self.shadow.get_rect())

    # ------------------------------------------------------------------ game

    def _feet(self) -> Vector:
        """Of the player, in the reference screen"""
        y = PATH_START + (PATH_END - PATH_START) * self.game.position
        if self.game.phase == FINALE:
            y += (PARTY_Y - y) * smooth_step(self.game.phase_time / 1.6)
        return Vector(path_center(y), y)

    def _slot(self, index: int) -> Vector:
        """Place of a guest around the player, or around the lion at the end"""
        feet = self._feet()
        if self.game.phase == FINALE:
            count = max(len(self.guests), 2)
            side = -1 if index % 2 == 0 else 1
            angle = math.radians(-38 + 104 * (index // 2) / max((count - 1) // 2, 1))
            x = 360 + side * 285 * math.cos(angle)
            return Vector(x, 830 + 240 * math.sin(angle))
        across, down = SLOTS[index % len(SLOTS)]
        scale = depth_scale(feet.y)
        y = min(feet.y + down * scale, 1262)
        x = path_center(y) + across * (34 + 84 * scale)
        return Vector(min(max(x, 50), WIDTH - 50), y)

    def _invite(self) -> None:
        index = len(self.guests)
        side = -90 if index % 2 == 0 else WIDTH + 90
        name = sprites.GUESTS[index % len(sprites.GUESTS)]
        self.guests.append(Guest(name, index, (side, self._feet().y + 20)))

    @property
    def light_level(self) -> int:
        game = self.game
        last = sprites.NUM_LEVELS - 1
        progress = max(game.round / game.num_rounds, game.position / TOP)
        return min(round(last * progress), last)

    def play(self, dt: float, playing: bool) -> None:
        game = self.game
        self.clock.update(dt)
        movement = self.motion.movement
        running = self.motion.running
        style = get_level(measure_style(self.motion))
        beat = self.clock.beat
        events = game.update(dt, playing, movement, beat, running, style)
        self.lifted = self._find_lifted()
        self.pose_stars = [age + dt for age in self.pose_stars]
        for name, _ in events:
            getattr(self, f"_on_{name}")()  # _on_counted, _on_stopped...
        self.clock.hold(game.silent and not self.over)
        self._move_arms(dt)
        self._move_guests(dt)
        self._move_things(dt)
        self._move_butterfly(dt)
        self.wave.age += dt
        self.sparkles.update(dt)
        looking = game.phase in (FREEZE, REWARD, FINALE)
        step = dt / TURN_DURATION
        change = step if looking else -step
        self.lion_turn = min(max(self.lion_turn + change, 0.0), 1.0)
        self.laugh_time -= dt
        self.hop_back += dt
        self.hop_forward += dt
        self.lantern_age += dt
        self.bloom_age += dt
        dancing = game.phase != DANCE or game.lively > 0.2
        self.bored = 0.0 if dancing or not playing else self.bored + dt
        if self.bored > 4.5:
            self.bored = -6.0
            self.show_hint()
        if game.finished:
            self.win(3)

    def _find_lifted(self) -> Optional[int]:
        """Foot of the kitten in the air: runs, or stands like the player"""
        if self.game.silent:
            return self.motion.lifted
        if self.game.running > 0.3:
            return int(STEPS_PER_BEAT * self.clock.beat) % 2
        return None

    def win(self, stars: int = 3) -> None:
        self.clock.release()  # The music never stays silent
        super().win(stars)

    def _on_counted(self) -> None:
        self.lantern_age = 0.0
        play_sound(f"chime_{self.game.count - 1}")

    def _on_stopped(self) -> None:
        self.lantern_age = 0.0
        self.wave.start(self.gardens[True][self.light_level], True)
        self._welcome()
        side = -60 if random.random() < 0.5 else WIDTH + 60
        self.butterfly = Vector(side, self._feet().y - 330)
        play_sound("bump")

    def _on_calm(self) -> None:
        play_sound("sparkle")
        position = self.butterfly * self.zoom
        for _ in range(10):
            self.sparkles.add(*position, 180)

    def _on_moved(self) -> None:
        """The lion giggles"""
        self.pose_stars = []
        self.hop_back = 0.0
        self.laugh_time = 1.3
        play_sound("boing")

    def _on_styled(self) -> None:
        """The marble becomes gold, with one or two stars"""
        while len(self.pose_stars) < self.game.style:
            self.pose_stars.append(-0.16 * len(self.pose_stars))
        play_sound("shimmer_win")
        position = (self._feet() - (0, 110)) * self.zoom
        for _ in range(12 * self.game.style):
            self.sparkles.add(*position, 420)

    def _on_rewarded(self) -> None:
        play_sound("magic")
        self.laugh_time = 10.0
        self._invite()
        self._bloom(12)
        if self.game.style:  # Leaps forward
            self.hop_forward = 0.0
            zoom = self.zoom
            for _ in range(self.game.style):
                x, y = random.uniform(120, 600), random.uniform(150, 380)
                self.particles.burst(
                    (x * zoom, y * zoom), GOLD, 20, 340 * zoom, 9 * zoom, 1.1
                )
        position = (self._feet() - (0, 90)) * self.zoom
        for _ in range(26):
            self.sparkles.add(*position, 420)

    def _on_go_on(self) -> None:
        if not self.blooming and self.game.round:
            self._bloom(4)  # Smaller, but the garden is always beautiful
        for x, y, color in self.blooming:
            for cold, gardens in self.gardens.items():
                image = self._flower(color, cold, y)
                place = image.get_rect(midbottom=(x * self.zoom, y * self.zoom))
                for garden in gardens:
                    garden.blit(image, place)
        self.blooming = []
        self.laugh_time = 0.0
        self.pose_stars = []
        self.wave.start(self.gardens[False][self.light_level], False)
        self._welcome()
        play_sound("pop")
        if self.game.phase == FINALE:
            self.laugh_time = 1000.0
            while len(self.guests) < PARTY_GUESTS:  # Nobody is alone at the party
                self._invite()
            for index in range(9):
                x = 60 + 75 * index
                speed = random.uniform(95, 170)
                y = 1400 + random.uniform(0, 420)
                self.balloons.append([x, y, speed, index % 3])

    def _on_arrived(self) -> None:
        play_sound("magic")
        for guest in self.guests:
            for _ in range(5):
                self.sparkles.add(*((guest.position - (0, 60)) * self.zoom), 260)

    def _welcome(self) -> None:
        for guest in self.guests:
            guest.new = False

    def _bloom(self, count: int) -> None:
        group = self.flower_groups[min(self.game.round, self.game.num_rounds) - 1]
        if self.game.phase == REWARD:
            group = self.flower_groups[self.game.round]
        self.blooming = group[:: len(group) // count]
        self.bloom_age = 0.0

    def _move_arms(self, dt: float) -> None:
        """Like the player, or like a dancer when the hands are not visible"""
        beat = self.clock.beat
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            hand = self.motion.hands[side]
            if hand is None:
                swing = math.sin(math.pi * beat) * self.game.lively
                target = 24 + 60 * max(0.0, sign * swing)
            else:
                outside = sign * hand.x - 0.5
                target = math.degrees(math.atan2(outside, hand.y))
                target += 360 if target < -90 else 0
                target = min(max(target, 4), 196)
            self.arms[side] += (target - self.arms[side]) * min(1.0, dt / 0.07)

    def _move_guests(self, dt: float) -> None:
        for guest in self.guests:
            guest.age += dt
            if self.game.phase == FREEZE and not guest.new:
                continue  # Statues
            move = self._slot(guest.index) - guest.position
            speed = 2.6 if guest.age < 2 or self.game.phase == FINALE else 5.0
            guest.position += move * min(1.0, speed * dt)

    def _move_things(self, dt: float) -> None:
        game, zoom = self.game, self.zoom
        if not game.silent:
            if random.random() < (0.6 + 2.6 * game.lively) * dt:
                feet = self._feet()
                x = feet.x + random.choice((-1, 1)) * random.uniform(70, 120)
                self._add_note(x, feet.y - 90 * depth_scale(feet.y))
            if random.random() < 1.7 * dt:
                self._add_note(524, 440)
        for note in self.notes:
            note[2] += dt if not game.silent else 2.5 * dt
            note[1] -= (70 if not game.silent else 12) * dt
        self.notes = [note for note in self.notes if note[2] < 1.7]
        for balloon in self.balloons:
            balloon[1] -= balloon[2] * dt
        if game.phase == FINALE and random.random() < 7 * dt:
            x, y = random.uniform(40, 680), random.uniform(60, 420)
            self.particles.burst(
                (x * zoom, y * zoom), PARTY, 16, 320 * zoom, 8 * zoom, 1.1
            )

    def _add_note(self, x: float, y: float) -> None:
        color = random.randrange(len(PARTY))
        self.notes.append([x, y, 0.0, color, random.uniform(0, 6)])

    def _move_butterfly(self, dt: float) -> None:
        """It only lands on somebody who does not move"""
        game, feet = self.game, self._feet()
        scale = depth_scale(feet.y)
        head = feet - (0, 196 * scale)
        if game.phase in (FREEZE, REWARD):
            calm = smooth_step(game.calm_time / CALM_DURATION)
            away = (1 - calm) * 150
            angle = 2.6 * self.time
            target = head + Vector(math.cos(angle), 0.5 * math.sin(angle) - 0.5) * away
        else:
            target = Vector(WIDTH + 200, feet.y - 420)
        speed = 4.5 if game.phase == FREEZE else 2.0
        self.butterfly += (target - self.butterfly) * min(1.0, speed * dt)

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen, zoom = self.screen, self.zoom
        self.wave.draw(screen, zoom)
        self._draw_balloons()
        cold = self.wave.is_cold(524, 480)
        image = self.gramophones[cold]
        beat = abs(math.sin(math.pi * self.clock.beat))
        y = 512 - (0 if self.game.silent else 5 * beat)
        screen.blit(image, image.get_rect(midbottom=(530 * zoom, y * zoom)))
        self._draw_lion()
        self._draw_blooming()
        feet = self._feet()
        drawn = [(guest.position.y, guest) for guest in self.guests]
        drawn.append((feet.y, None))
        for _, guest in sorted(drawn, key=lambda item: item[0]):
            if guest is None:
                self._draw_player(feet)
            else:
                self._draw_guest(guest)
        self._draw_notes()
        if self.game.phase in (FREEZE, REWARD) or self.butterfly.x < WIDTH + 60:
            self._draw_butterfly()
        self._draw_lanterns()
        self.sparkles.draw(screen)

    def _blit(self, image: pygame.Surface, x: float, y: float) -> None:
        """Standing at this point of the reference screen"""
        place = image.get_rect(midbottom=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place)

    def _level(self, scale: float) -> int:
        return round(math.log(scale * self.zoom) / math.log(SIZE_STEP))

    def _flower(self, color: int, cold: bool, y: float, size: float = 1.0):
        scale = max(1.05 * depth_scale(y) * size, 0.08)
        return resize(self.flower_images[cold][color], self._level(scale))

    def _draw_blooming(self) -> None:
        for index, (x, y, color) in enumerate(self.blooming):
            age = self.bloom_age - 0.03 * index
            if age > 0:
                size = smooth_step(age / 0.22)
                size += 0.25 * math.sin(min(age / 0.4, 1.0) * math.pi)
                self._blit(self._flower(color, False, y, size), x, y)

    def _draw_balloons(self) -> None:
        swing = math.sin(1.3 * self.time)
        for index, (x, y) in enumerate(((196, 500), (36, 655), (690, 655))):
            image = self.balloon_images[self.wave.is_cold(x, y - 100)][index]
            frozen = self.game.silent
            shift = 0 if frozen else 4 * swing * (1 if index % 2 else -1)
            self._blit(image, x + shift, y)
        for x, y, _, kind in self.balloons:
            if y > -10:
                self._blit(
                    self.balloon_images[False][kind], x + 9 * math.sin(y / 60), y
                )

    def _draw_lion(self) -> None:
        turn = self.lion_turn
        beat = self.clock.beat
        sway = (0, 1, 0, -1)[int(2 * beat) % 4]
        if turn < 0.5:
            sway = 0 if self.game.phase == COUNT else sway
            image = self.lions[BACK, DOWN, sway]
        elif self.game.phase == FINALE:
            image = self.lions[LAUGH, UP, sway]
        elif self.laugh_time > 0:
            arms = UP if self.game.phase == REWARD else DOWN
            image = self.lions[LAUGH, arms, 0]
        else:
            image = self.lions[WATCH, DOWN, 0]
        if 0 < turn < 1:  # Turns around
            width, height = image.get_size()
            width = max(8, round(width * abs(math.cos(math.pi * turn))))
            image = pygame.transform.smoothscale(image, (width, height))
        jump = 0.0
        if self.game.phase in (DANCE, FINALE):
            jump = 7 * abs(math.sin(math.pi * beat))
        elif self.laugh_time > 0:
            jump = 8 * abs(math.sin(14 * self.time))
        x, y = LION_PLACE
        self._blit(image, x, y + 2 - jump)

    def _draw_guest(self, guest: Guest) -> None:
        game = self.game
        x, y = guest.position
        beat = self.clock.beat + 0.5 * (guest.index % 2)
        silent = game.silent and not guest.new
        cold = not guest.new and self.wave.is_cold(x, y)
        if guest.new or game.phase == FINALE:
            pose = "jump" if guest.index % 3 or guest.new else "turn"
        elif int(beat / 4 + guest.index / 3) % 3 == 2:  # Turns around
            pose = "turn"
        else:
            pose = f"walk{int(beat) % 2}"
        hop = 0.0 if silent else 20 * abs(math.sin(math.pi * beat))
        scale = depth_scale(y)
        image = resize(self.dancers[guest.name, pose, cold], self._level(0.8 * scale))
        self._draw_shadow(x, y, scale)
        self._blit_dancer(image, x, y - hop * scale, 0.8 * scale)

    def _draw_shadow(self, x: float, y: float, scale: float) -> None:
        image = resize(self.shadow, self._level(scale))
        center = x * self.zoom, (y - 3) * self.zoom
        self.screen.blit(image, image.get_rect(center=center))

    def _blit_dancer(self, image, x: float, y: float, scale: float) -> pygame.Rect:
        """The feet are a bit above the bottom of the image"""
        margin = (sprites.SIZE[1] / 2 - sprites.FEET) * scale
        place = image.get_rect(midbottom=(x * self.zoom, (y + margin) * self.zoom))
        self.screen.blit(image, place)
        return place

    def _draw_player(self, feet: Vector) -> None:
        game = self.game
        scale = 0.92 * depth_scale(feet.y)
        x, y = feet
        silent = game.silent
        if silent:
            spot = resize(self.spot, self._level(scale))
            center = x * self.zoom, (y - 4) * self.zoom
            self.screen.blit(spot, spot.get_rect(center=center))
            x += 9 * scale * min(game.shaking, 1.2) * math.sin(38 * self.time)
        else:
            beat = self.clock.beat
            x += 12 * scale * game.lively * math.sin(math.pi * beat)
            bounce = abs(math.sin(math.pi * beat))
            if game.running > 0.3:  # Smaller steps, but faster
                bounce = abs(math.sin(math.pi * STEPS_PER_BEAT * beat))
            y -= 26 * scale * max(game.lively, game.running) * bounce
        if self.hop_back < 0.35:  # Oops
            y -= 46 * scale * math.sin(math.pi * self.hop_back / 0.35)
        if self.hop_forward < 0.5:
            y -= 120 * scale * math.sin(math.pi * self.hop_forward / 0.5)
        self._draw_shadow(x, feet.y, scale)
        happy = game.phase == FINALE or game.phase == REWARD and not game.seen
        look = LAUGH if happy else BACK
        level = self._level(scale)
        image = self.kitten[look, ALIVE, self.lifted]
        place = self._blit_dancer(resize(image, level), x, y, scale)
        if game.stone > 0.02:  # From the feet to the ears
            top = place.bottom - round(place.height * game.stone)
            self.screen.set_clip(place.left, top, place.width, place.height)
            image = self.kitten[look, self.material, self.lifted]
            self.screen.blit(resize(image, level), place)
            self.screen.set_clip(None)
        self._draw_arms(Vector(place.center), scale)
        if game.phase == FREEZE:
            self._draw_ring(Vector(place.center), scale)
        self._draw_stars(Vector(place.midtop), scale)

    @property
    def material(self) -> int:
        return GOLDEN if self.game.style else MARBLE

    def _draw_stars(self, top: Vector, scale: float) -> None:
        """Above the head of a cool statue, next to the butterfly"""
        for index, age in enumerate(self.pose_stars):
            if age <= 0:
                continue
            size = smooth_step(age / 0.2) + 0.5 * math.sin(
                math.pi * min(age / 0.4, 1.0)
            )
            step = min(max(round(8 * size), 1), len(self.star_images))
            image = self.star_images[step - 1]
            side = (-1, 1)[index]
            x = side * (64 + 50 * scale) * self.zoom
            y = (4 * math.sin(4 * self.time + index) - 6) * self.zoom
            self.screen.blit(image, image.get_rect(center=top + (x, y)))

    def _draw_arms(self, center: Vector, scale: float) -> None:
        zoom = scale * self.zoom
        image = self.arm_images[self.material if self.game.stone > 0.5 else ALIVE]
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            x, y = sprites.SHOULDER
            shoulder = center + Vector(sign * x, y + 14) * zoom
            sprites.blit_arm(self.screen, image, shoulder, sign * self.arms[side], zoom)

    def _draw_ring(self, center: Vector, scale: float) -> None:
        """Calm and round for a statue, it trembles when the player moves"""
        game, zoom = self.game, self.zoom
        shaking = min(game.shaking, 1.3)
        color = mix(CALM_COLOR, SHAKY_COLOR, min(shaking, 1.0))
        appear = smooth_step(game.phase_time / 0.3)
        radius = (100 + 74 * scale) * (1.5 - 0.5 * appear) * zoom
        lit = round(28 * game.stone)
        for index in range(28):
            wobble = 0.2 * shaking * math.sin(2.7 * index + 30 * self.time)
            direction = Vector(0, -radius * (1 + wobble)).rotate(index * 360 / 28)
            bead = (11 if index < lit else 6 + 3 * shaking) * zoom
            if index < lit:
                pygame.draw.circle(
                    self.screen, (255, 255, 255), center + direction, bead + 3 * zoom
                )
            pygame.draw.circle(self.screen, color, center + direction, bead)

    def _draw_notes(self) -> None:
        for x, y, age, color, sway in self.notes:
            size = 2 if 0.15 < age < 1.2 else 1 if 0.07 < age < 1.45 else 0
            image = self.note_images[color][size]
            x += 12 * math.sin(3 * age + sway)
            center = x * self.zoom, y * self.zoom
            self.screen.blit(image, image.get_rect(center=center))

    def _draw_butterfly(self) -> None:
        landed = self.game.calm_time > CALM_DURATION and self.game.silent
        speed = 3.0 if landed else 16.0
        image = self.butterflies[int(speed * self.time) % len(self.butterflies)]
        center = self.butterfly * self.zoom
        self.screen.blit(image, image.get_rect(center=center))

    def _draw_lanterns(self) -> None:
        """One, two, three... then everything is frozen"""
        game = self.game
        for index in range(3):
            lit = index < game.count
            if game.silent:
                image = self.ice_lantern
            else:
                image = self.lanterns[index][lit]
            new = game.silent or game.phase == COUNT and index == game.count - 1
            if new and self.lantern_age < 0.25:
                image = pygame.transform.rotozoom(image, 0, 1.45 - self.lantern_age)
            swing = 0 if game.silent else 3 * math.sin(2 * self.time + index)
            x, y = 236 + 124 * index + swing, 112 + (12 if index == 1 else 0)
            center = x * self.zoom, y * self.zoom
            self.screen.blit(image, image.get_rect(center=center))

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        body.side, body.legs = 0.0, True
        if self.game.phase in (FREEZE, REWARD):
            body.jump = 0.0
            # Not always as cool
            body.lifted = [0.0, 0.0 if self.game.round % 3 == 1 else 0.8]
            body.hands = ((-0.9, -1.2), (1.5, -0.1))
            return
        body.run(self.time)

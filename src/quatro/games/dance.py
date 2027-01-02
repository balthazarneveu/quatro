"""Disco: a monkey shows moves on a floor made of light, and the child copies them."""

import math
import random
from typing import Dict, List

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.dance_world import (
    ARMS_UP,
    ARMS_WIDE,
    CROUCH,
    DONE,
    LATENCY,
    LEFT_ARM,
    MOVES,
    NUM_BEATS,
    RIGHT_ARM,
    STEP_LEFT,
    STEP_RIGHT,
    TEMPO,
    WAVE,
    DanceGame,
    Step,
    chime_at,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics import pictograms
from quatro.graphics.animation import dance_sprites as sprites
from quatro.graphics.animation.butterfly_sprites import WHITE, finish, mix
from quatro.graphics.animation.dance_sprites import (
    FRIENDS,
    HORIZON,
    NUM_CROUCHES,
    POSES,
    TILES,
)
from quatro.graphics.animation.statue_sprites import (
    FEET,
    SHOULDER,
    SIZE,
    blit_arm,
    create_arm,
    create_note,
)
from quatro.graphics.sparkles import Sparkles
from quatro.sound.music_clock import MusicClock
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

STAR_PLACE, STAR_SCALE = (360, 806), 0.9  # Feet of the monkey
STAR_STEP = 120  # Steps aside
PLAYER_Y, PLAYER_SCALE = 1222, 0.94
ARM_LENGTHS = (78, 116)  # Down and raised
PLAYER_RANGE = 190  # Moves aside
# Feet and size of the friends, in the order of their arrival
PLACES = ((186, 748, 0.62), (534, 748, 0.62), (82, 838, 0.72), (638, 838, 0.72))
PLACES += ((104, 1010, 0.86), (616, 1010, 0.86))
JOIN_LEVELS = (0.1, 0.24, 0.38, 0.52, 0.66, 0.8)  # Of the show
ARRIVAL = 1.1  # seconds
QUEUE_X, QUEUE_Y, QUEUE_STEP = 104, 94, 152  # Of the next moves
ADVANCE = 0.12  # seconds: the monkey is just ahead of the music
WAVE_DURATION = 0.9  # seconds: circle of lit tiles
STAR_FLIGHT = 0.7
BALL_Y = (60, 290)  # Hidden, and during the last choreography
NUM_DOTS = 34
GROOVE = ((30, 96), (62, 128))  # Arms of the monkey between two moves
HINTS = {
    ARMS_UP: pictograms.ARMS_UP,
    ARMS_WIDE: pictograms.PLANE,
    LEFT_ARM: pictograms.LEFT_RIGHT,
    RIGHT_ARM: pictograms.LEFT_RIGHT,
    WAVE: pictograms.FLAP,
    CROUCH: pictograms.CROUCH,
    STEP_LEFT: pictograms.MOVE_SIDE,
    STEP_RIGHT: pictograms.MOVE_SIDE,
}


class DanceScene(WorldScene):
    MUSIC = "music_dance"
    HINT = pictograms.ARMS_UP
    HINT_Y = 0.89
    LOADING_COLOR = (240, 78, 104)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "pop", "whoosh") + tuple(
        f"chime_{index}" for index in range(5)
    )

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.game = DanceGame(self.duration)
        self.clock = MusicClock(self.MUSIC, TEMPO, NUM_BEATS)
        self.sparkles = Sparkles(self.zoom)
        self.pose = [*GROOVE[0], *GROOVE[1], 0.0, 0.0]  # Arms, crouch, step aside
        self.arms = [15.0, 15.0]  # Of the player
        self.friends: List[float] = []  # Seconds since their arrival
        self.waves: List[list] = []  # [column, row, age, color]
        self.flying_stars: List[list] = []  # [start, age]
        self.notes: List[list] = []  # [x, y, age, color, sway]
        self.cheer = 9.0  # Seconds since the last success
        self.ball = 0.0  # 1 = in the middle of the stage
        self._load_disco()
        self._load_people()

    def _load_disco(self) -> None:
        zoom = self.zoom
        wall_size = self.width, round(HORIZON * zoom)
        self.walls = [
            pygame.transform.smoothscale(
                sprites.create_wall(shift), wall_size
            ).convert()
            for shift in range(len(sprites.BANDS))
        ]
        floor_size = self.width, self.height - wall_size[1]
        self.floors = [
            pygame.transform.smoothscale(
                sprites.create_floor(pattern), floor_size
            ).convert()
            for pattern in range(4)
        ]
        self.tiles = {
            (column, row): [point * zoom for point in sprites.tile_points(column, row)]
            for column in range(sprites.COLUMNS)
            for row in range(sprites.ROWS)
        }
        self.banner = finish(sprites.create_banner(), zoom)
        self.frame = finish(sprites.create_frame(), zoom)
        self.cards: Dict[str, list] = {
            move: [
                finish(sprites.create_card(move), size * zoom)
                for size in (1.0, 1.05, 1.1)
            ]
            for move in MOVES
        }
        self.bulbs = [
            [finish(sprites.create_bulb(color, lit), zoom) for color in TILES]
            for lit in (False, True)
        ]
        self.balls = [
            finish(sprites.create_ball(frame), zoom)
            for frame in range(sprites.NUM_BALLS)
        ]
        self.rays = [
            pygame.transform.smoothscale_by(sprites.create_rays(frame), zoom).convert()
            for frame in range(sprites.NUM_RAYS)
        ]
        self.dots = [
            pygame.transform.smoothscale_by(
                sprites.create_light_dot(color), zoom
            ).convert()
            for color in TILES
        ]
        self.star_images = [
            finish(sprites.create_star(size), zoom) for size in (52, 72, 96)
        ]
        self.note_images = [
            [finish(create_note(color), size * zoom) for size in (0.4, 0.55, 0.75)]
            for color in TILES
        ]
        self.shadow = pygame.Surface((190, 44), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (24, 6, 44, 120), self.shadow.get_rect())
        self.shadow = finish(self.shadow, zoom)

    def _load_people(self) -> None:
        zoom = self.zoom
        self.star_bodies = [
            finish(
                sprites.create_star_body(index / (NUM_CROUCHES - 1)), STAR_SCALE * zoom
            )
            for index in range(NUM_CROUCHES)
        ]
        self.star_arms = [sprites.create_star_arm(upper) for upper in (True, False)]
        player = sprites.create_player()
        width, height = SIZE
        self.player = []
        for index in range(4):  # Bends its knees
            size = width, round(height * (1 - 0.08 * index))
            image = pygame.transform.smoothscale(player, size)
            self.player.append(finish(image, PLAYER_SCALE * zoom))
        self.player_arms = [create_arm("mouse", length) for length in ARM_LENGTHS]
        self.friend_images = []
        for name, (_, _, size) in zip(FRIENDS, PLACES):
            images = {}
            for pose in sprites.FRIEND_POSES:
                image = sprites.create_friend(name, pose)
                images[pose] = finish(image, size * zoom)
                if pose == "groove0":  # Crouching
                    image = pygame.transform.smoothscale(
                        image, (1.06 * width, 0.78 * height)
                    )
                    images[CROUCH] = finish(image, size * zoom)
            self.friend_images.append(images)

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        game = self.game
        self.clock.update(dt)
        beat, duration = self.clock.beat, self.clock.beat_duration
        for name, step in game.update(dt, playing, self.motion, beat, duration):
            getattr(self, f"_on_{name}")(step)
        self.score = game.hits
        self.cheer += dt
        self._move_star(dt)
        self._move_arms(dt)
        self._move_friends(dt)
        self._move_things(dt)
        if game.in_finale:
            self.ball = min(1.0, self.ball + dt / 1.6)
        if game.finished:
            self.win(3)

    def _player_x(self) -> float:
        return 360 + PLAYER_RANGE * self.motion.side

    def _on_hit(self, step: Step) -> None:
        play_sound(f"chime_{chime_at(self.game.beat, self.game.row)}")
        if self.game.row % 4 == 0:
            play_sound("sparkle")
        self.cheer = 0.0
        zoom, x = self.zoom, self._player_x()
        color = sprites.MOVE_COLORS[step.move]
        self.waves.append(
            [*sprites.find_tile(x, PLAYER_Y), 0.0, mix(color, WHITE, 0.3)]
        )
        self.flying_stars.append([Vector(x, PLAYER_Y - 190), 0.0])
        colors = (color, mix(color, WHITE, 0.5), sprites.GOLD)
        place = x * zoom, (PLAYER_Y - 150) * zoom
        self.particles.burst(place, colors, 24, 560 * zoom, 10 * zoom, 0.8)

    def _on_miss(self, step: Step) -> None:
        """Nothing bad happens"""

    def _on_help(self, step: Step) -> None:
        """Show the next move again, larger"""
        waiting = [s for s in self.game.steps if self.game.delay(s.beat) > 0]
        self.show_hint(HINTS[(waiting or [step])[0].move], 2.6)

    def _on_finale(self, step) -> None:
        play_sound("magic")
        play_sound("whoosh")

    def _on_last(self, step) -> None:
        play_sound("magic")
        zoom = self.zoom
        for x, y in ((90, 500), (630, 500), (360, 330)):
            self.particles.burst(
                (x * zoom, y * zoom), TILES, 34, 680 * zoom, 10 * zoom, 1.3
            )

    # Animation

    def _shown_move(self) -> str:
        """Empty between two moves"""
        game = self.game
        for step in game.steps:
            late = game.beat - step.beat
            hold = 3.0 if step.length >= 4 else step.length - 0.3
            if -ADVANCE / game.beat_duration < late < hold:
                return step.move
        return ""

    def _move_star(self, dt: float) -> None:
        beat, move = self.clock.beat, self._shown_move()
        if move:
            arms = [*POSES[move][0], *POSES[move][1]]
            if move == WAVE:
                swing = 44 * math.cos(2 * math.pi * beat)
                arms = [88 + swing, 88 + 1.35 * swing] * 2
        else:
            side = int(beat) % 2
            arms = [*GROOVE[side], *GROOVE[1 - side]]
        down = float(move == CROUCH)
        step = {STEP_LEFT: -1.0, STEP_RIGHT: 1.0}.get(move, 0.0)
        ratio = min(1.0, 15 * dt)
        for index, target in enumerate((*arms, down, step)):
            self.pose[index] += (target - self.pose[index]) * ratio

    def _move_arms(self, dt: float) -> None:
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            hand = self.motion.hands[side]
            target = 22.0
            if hand is not None:
                outside = sign * hand.x - 0.5
                target = math.degrees(math.atan2(outside, hand.y))
                target += 360 if target < -90 else 0
                target = min(max(target, 8), 154)  # Never in front of the head
            self.arms[side] += (target - self.arms[side]) * min(1.0, dt / 0.06)

    def _move_friends(self, dt: float) -> None:
        self.friends = [age + dt for age in self.friends]
        count = len(self.friends)
        if count < len(PLACES) and self.game.show >= JOIN_LEVELS[count]:
            if not self.friends or self.friends[-1] > 0.35:
                self.friends.append(0.0)
                play_sound("pop")

    def _move_things(self, dt: float) -> None:
        for items, index, speed in (
            (self.waves, 2, 1),
            (self.flying_stars, 1, 1),
            (self.notes, 2, 1),
        ):
            for item in items:
                item[index] += speed * dt
        self.waves = [wave for wave in self.waves if wave[2] < WAVE_DURATION]
        self.flying_stars = [
            star for star in self.flying_stars if star[1] < STAR_FLIGHT
        ]
        for note in self.notes:
            note[1] -= 110 * dt
        self.notes = [note for note in self.notes if note[2] < 1.5]
        if random.random() < 6 * self.game.groove * dt:  # Free dancing
            x = self._player_x() + random.choice((-1, 1)) * random.uniform(70, 130)
            color = random.randrange(len(TILES))
            self.notes.append([x, PLAYER_Y - 120, 0.0, color, random.uniform(0, 6)])
        if self.ball > 0.9 and random.random() < 9 * dt:
            angle = random.uniform(0, 2 * math.pi)
            x = 360 + 70 * math.cos(angle)
            y = BALL_Y[1] + 70 * math.sin(angle)
            self.sparkles.add(x * self.zoom, y * self.zoom, 60)
        self.sparkles.update(dt)

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        self._draw_disco()
        self._draw_ball()
        if self.ball > 0:
            self._draw_dots()
        for index in (0, 1, 2, 3):
            self._draw_friend(index)
        self._draw_star()
        for index in (4, 5):
            self._draw_friend(index)
        self._draw_player()
        self._draw_notes()
        self._draw_queue()
        self._draw_stars()
        self.sparkles.draw(self.screen)

    def _blit(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place)

    def _add(self, image: pygame.Surface, x: float, y: float) -> None:
        place = image.get_rect(center=(x * self.zoom, y * self.zoom))
        self.screen.blit(image, place, special_flags=pygame.BLEND_RGB_ADD)

    def _draw_disco(self) -> None:
        """The arches and the tiles change with the music"""
        beat, lively = self.clock.beat, self.game.show
        slow = 1 if self.game.in_finale else 2 if lively > 0.35 else 4
        wall = self.walls[-int(beat / slow) % len(self.walls)]
        self.screen.blit(wall, (0, 0))
        self.screen.blit(self.floors[int(beat) % 4], (0, wall.get_height()))
        lit = {}
        column, row = sprites.find_tile(self._player_x(), PLAYER_Y)
        groove = self.game.groove
        for shift in range(-2, 3):  # Around a player who dances
            for up in (0, 1, 2):
                away = abs(shift) + 0.8 * up
                flicker = 0.25 * math.sin(7 * self.time + 2.3 * shift + 1.7 * up)
                light = 1.3 * groove - 0.3 * away + flicker * groove
                if light > 0.08:
                    color = TILES[(shift + up + int(2 * beat)) % len(TILES)]
                    lit[column + shift, row - up] = mix(
                        color, WHITE, min(0.6 * light, 0.3)
                    )
        for start, line, age, color in self.waves:
            radius = 1 + 8 * age / WAVE_DURATION
            for place in self.tiles:
                distance = math.hypot(place[0] - start, 1.2 * (place[1] - line))
                if abs(distance - radius) < 0.75:
                    lit[place] = color
        for place, color in lit.items():
            if place in self.tiles:
                pygame.draw.polygon(self.screen, color, self.tiles[place])

    def _draw_ball(self) -> None:
        if self.ball <= 0:
            return
        ratio = self.ball * self.ball * (3 - 2 * self.ball)
        y = BALL_Y[0] + (BALL_Y[1] - BALL_Y[0]) * ratio
        if self.ball > 0.85:
            rays = self.rays[int(7 * self.time) % len(self.rays)]
            shift = round((y - 300) * self.zoom)
            self.screen.blit(rays, (0, shift), special_flags=pygame.BLEND_RGB_ADD)
        end = 360 * self.zoom, (y - 70) * self.zoom
        width = max(1, round(6 * self.zoom))
        pygame.draw.line(self.screen, sprites.GOLD, (end[0], 0), end, width)
        self._blit(self.balls[int(9 * self.time) % len(self.balls)], 360, y)

    def _draw_dots(self) -> None:
        """Reflections turning around the room"""
        count = round(NUM_DOTS * self.ball)
        for index in range(count):
            angle = 2.4 * index + 0.7 * self.time
            x = 360 + 430 * math.sin(angle)
            y = 230 + (index * 173) % 1010 + 14 * math.cos(angle)
            self._add(self.dots[index % len(self.dots)], x, y)

    def _hop(self, shift: float = 0.0) -> float:
        """0 to 1, with the beat"""
        return abs(math.sin(math.pi * (self.clock.beat + shift)))

    def _draw_star(self) -> None:
        upper_left, fore_left, upper_right, fore_right, crouch, step = self.pose
        beat = self.clock.beat
        x, feet = STAR_PLACE
        x += STAR_STEP * step + 7 * math.sin(math.pi * beat)
        self._blit(self.shadow, x, feet - 2)
        cheer = 34 * math.sin(math.pi * min(self.cheer / 0.35, 1.0))
        y = feet - (9 * self._hop() + cheer) * (1 - crouch)
        scale = STAR_SCALE
        middle = y - (sprites.STAR_FEET - 4) * scale
        body = self.star_bodies[round(crouch * (NUM_CROUCHES - 1))]
        self._blit(body, x, middle)
        down = sprites.CROUCH_DEPTH * crouch
        for sign, upper, fore in (
            (-1, upper_left, fore_left),
            (1, upper_right, fore_right),
        ):
            across, height = sprites.SHOULDERS
            shoulder = Vector(
                x + sign * across * scale, middle + (height + down) * scale
            )
            reach = Vector(0, sprites.UPPER_ARM * scale).rotate(-sign * upper)
            elbow = shoulder + reach
            for image, joint, angle in (
                (self.star_arms[0], shoulder, upper),
                (self.star_arms[1], elbow, fore),
            ):
                blit_arm(
                    self.screen,
                    image,
                    joint * self.zoom,
                    sign * angle,
                    scale * self.zoom,
                )

    def _draw_friend(self, index: int) -> None:
        if index >= len(self.friends):
            return
        age = self.friends[index]
        x, feet, size = PLACES[index]
        move = self._shown_move()
        beat = self.clock.beat
        pose = f"groove{(int(beat) + index) % 2}"
        hop = 16 * self._hop(0.5 * (index % 2))
        if age < ARRIVAL:  # Jumps onto the floor
            outside = -130 if x < 360 else 850
            ratio = age / ARRIVAL
            x = outside + (x - outside) * (1 - (1 - ratio) ** 2)
            hop = 60 * abs(math.sin(3 * math.pi * ratio))
            pose = ARMS_UP
        elif move in (STEP_LEFT, STEP_RIGHT):
            x += 46 * self.pose[5]
        elif move == WAVE:
            pose = f"wave{int(2 * beat + 0.5) % 2}"
        elif move:
            pose = move
            hop *= 0.4
        image = self.friend_images[index][pose]
        y = (feet - hop + (SIZE[1] / 2 - FEET) * size) * self.zoom
        self.screen.blit(image, image.get_rect(midbottom=(x * self.zoom, y)))

    def _draw_player(self) -> None:
        if self.countdown.visible or self.hint_time > 0 and not self.over:
            return  # The pictogram is there
        x, scale = self._player_x(), PLAYER_SCALE
        crouch = min(max(self.motion.crouch, 0.0), 1.0)
        level = round(crouch * (len(self.player) - 1))
        hop = (6 + 16 * self.game.groove) * self._hop()
        self._blit(self.shadow, x, PLAYER_Y)
        image = self.player[level]
        feet = PLAYER_Y - hop + (SIZE[1] / 2 - FEET) * scale
        place = image.get_rect(midbottom=(x * self.zoom, feet * self.zoom))
        self.screen.blit(image, place)
        height = 1 - 0.08 * level
        ground = (SIZE[1] / 2 - SHOULDER[1] - 14) * scale * height
        for side, sign in ((LEFT, -1), (RIGHT, 1)):
            shoulder = Vector(x + sign * SHOULDER[0] * scale, feet - ground)
            blit_arm(
                self.screen,
                self.player_arms[self.arms[side] > 120],
                shoulder * self.zoom,
                sign * self.arms[side],
                scale * self.zoom,
            )

    def _draw_notes(self) -> None:
        for x, y, age, color, sway in self.notes:
            size = 2 if 0.15 < age < 1.0 else 1 if 0.07 < age < 1.25 else 0
            image = self.note_images[color][size]
            self._blit(image, x + 14 * math.sin(3 * age + sway), y)

    def _draw_queue(self) -> None:
        """The next moves come from the right, and arrive in the frame on their beat"""
        self._blit(self.banner, 360, 95)
        beat = self.clock.beat
        for index in range(18):
            lit = (index + int(2 * beat)) % 3 == 0
            self._blit(self.bulbs[lit][index % len(TILES)], 20 + 40 * index, 184)
        self._blit(self.frame, QUEUE_X, QUEUE_Y)
        steps = self.game.steps
        if not steps:
            return
        past = [index for index, step in enumerate(steps) if step.beat <= beat]
        current = past[-1] if past else -1
        # Position in the list, moving smoothly from one to the next
        if current < 0:
            progress = -(steps[0].beat - beat) / 4
        else:
            part = (beat - steps[current].beat) / steps[current].length
            part = min(max(2 * part - 1, 0.0), 1.0)  # Stays in the frame, then leaves
            progress = current + part * part * (3 - 2 * part)
        for index, step in enumerate(steps):
            place = index - progress
            if not -1 < place < 4.6:
                continue
            x = QUEUE_X + QUEUE_STEP * place + 18 * min(max(place, 0), 1)
            size = 0
            if index == current:
                size = round(2 * (1 - beat % 1))
            self._blit(self.cards[step.move][size], x, QUEUE_Y)
            if step.state == DONE:
                self._blit(self.star_images[1], x + 46, QUEUE_Y + 44)

    def _draw_stars(self) -> None:
        """From the player to the sky"""
        for start, age in self.flying_stars:
            ratio = age / STAR_FLIGHT
            x = start.x + (360 - start.x) * ratio**2
            y = start.y - (start.y - 250) * ratio**1.5
            size = 2 if ratio < 0.4 else 1 if ratio < 0.8 else 0
            self._blit(self.star_images[size], x, y)

    # ------------------------------------------------------------- autopilot

    def autopilot(self, body: FakeBody) -> None:
        """Copies the moves a bit in advance: the camera is late. Jiggles between them"""
        game = self.game
        body.side, body.crouch, body.lean = 0.0, 0.0, 0.0
        swing = 0.25 * math.sin(2 * math.pi * self.clock.beat)
        body.hands = tuple((x, y - 0.3 + swing) for x, y in DOWN)
        for step in game.steps:
            start = game.delay(step.beat) - LATENCY
            if not -0.75 < start < 0.1:
                continue
            if step.move == ARMS_UP:
                body.hands = UP
            elif step.move == ARMS_WIDE:
                body.hands = WIDE
            elif step.move == LEFT_ARM:
                body.hands = UP[0], DOWN[1]
            elif step.move == RIGHT_ARM:
                body.hands = DOWN[0], UP[1]
            elif step.move == WAVE:
                body.flap(self.time, 0.6)
            elif step.move == CROUCH:
                body.crouch = 0.75
            else:
                body.side = -0.45 if step.move == STEP_LEFT else 0.45

"""A freestyle scooter race through the town, the park and the skatepark, with three friends."""

import math
import random
from bisect import bisect_right
from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, WIDE, FakeBody
from quatro.games.balance import balance_control
from quatro.games.rider_choice import CHOICE_SOUNDS, RiderChoice
from quatro.games.scooter_view import PAD_COLORS, TownView
from quatro.games.scooter_world import (
    BRAKING,
    CLIMB,
    FINALE,
    FINISH,
    GRIND,
    GRIND_END,
    GRIND_FALL,
    HOP_START,
    LAND,
    MAX_X,
    OVERTAKE,
    PAD,
    PUDDLE,
    RAMP_WIDTH,
    ROLL_LEFT,
    ROLL_RIGHT,
    SPEED,
    SPIN,
    STAR,
    SUPERMAN,
    TAILWHIP,
    TRICK,
    WALL,
    WALL_END,
    Race,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import race_sprites, scooter_sprites as sprites
from quatro.graphics.animation.race_sprites import ANIMALS, CAT, FOX, RABBIT, WHITE
from quatro.graphics.animation.unicorn_sprites import RAINBOW, compress
from quatro.graphics.balance_gauge import BalanceGauge
from quatro.graphics.pictograms import ARMS_UP, LEAN, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

SWEEP = 0.9  # seconds: a checkered flag hides the change of scene
ARRIVALS = (0.9, 0.6, 0.3, 0.0)  # seconds: the last one climbs first
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = [(255, 236, 150), (255, 200, 70), WHITE]
WATER = [(120, 196, 246), (190, 230, 255), WHITE]
DUST = [(240, 226, 220), (214, 196, 206)]
GESTURE_DELAY = 0.2  # seconds
CROUCH_MEMORY = 0.5
RIDERS = (FOX, RABBIT, CAT)  # Of the player. The bear is always a friend
TAG_STEPS = (1, 2, 4, 6, 9, 12)  # Tricks needed for each size of the sprayed star


class Podium:
    """The four friends jump on the podium"""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.picture = sprites.create_podium_scene(self.width, self.height)
        size = 0.92 * self.zoom
        self.friends = [
            [
                compress(scaled(sprites.create_podium_friend(kind, up), size))
                for up in (False, True)
            ]
            for kind in range(4)
        ]
        self.ranking: List[int] = []  # Kinds of animals
        self.player = FOX

    def draw(self, time: float) -> None:
        self.screen.blit(self.picture, (0, 0))
        for place, kind in enumerate(self.ranking):
            age = time - ARRIVALS[place] - 0.25
            x, y = sprites.PLACES[place]
            x = x / 720 * self.width
            y *= self.zoom
            if age < 0:
                continue
            drop = max(0.0, 1 - age / 0.35)
            hop = 26 * abs(math.sin(5.5 * age + kind)) * (drop == 0)
            y -= (900 * drop * drop + hop) * self.zoom
            image = self.friends[kind][
                int(2.2 * age + kind / 2) % 2 or kind == self.player
            ]
            self.screen.blit(image, image.get_rect(midbottom=(x, y + 8 * self.zoom)))


class TrickReader:
    """Finds the trick matching the gesture. It must last a little: both arms never go up at
    the same time"""

    def __init__(self):
        self.gesture: Optional[str] = None
        self.age = 0.0
        self.crouched = CROUCH_MEMORY  # seconds since the last time

    def update(self, dt: float, motion) -> Optional[str]:
        gesture = None
        if motion.arms_up:
            gesture = TAILWHIP
        elif motion.arms_wide:
            gesture = SUPERMAN
        elif motion.is_raised(LEFT) or motion.is_raised(RIGHT):
            gesture = ROLL_LEFT if motion.is_raised(LEFT) else ROLL_RIGHT
        self.age = self.age + dt if gesture == self.gesture else 0.0
        self.gesture = gesture
        self.crouched += dt
        if motion.crouch > 0.5:
            self.crouched = 0.0
        if gesture and self.age > GESTURE_DELAY:
            return gesture
        standing_up = motion.crouch < 0.25 and self.crouched < CROUCH_MEMORY
        return SPIN if motion.jumped or standing_up else None


class ScooterScene(WorldScene):
    MUSIC = "music_scooter"
    HINT = MOVE_SIDE
    SOUNDS = (
        "shimmer_win",
        "whoosh",
        "land",
        "magic",
        "sparkle",
        "splash",
        "combo",
        "pop",
        "slice_0",
        "bounce",
        *CHOICE_SOUNDS,
    )

    def load(self) -> None:
        self.race = Race(self.duration)
        self.view = TownView(self.screen, self.race)
        self.podium = Podium(self.screen)
        self.sparkles = Sparkles(self.zoom)
        heads = [sprites.create_punk_head(kind) for kind in range(4)]
        self.heads = [
            [compress(scaled(head, self.zoom * size)) for head in heads]
            for size in (0.66, 0.9)
        ]
        self.crown = scaled(sprites.create_crown(56), self.zoom).convert_alpha()
        self.gauge = BalanceGauge(self.zoom, 0.86)
        self.reader = TrickReader()
        self.tags = []  # Normal, then larger
        for level in range(1, sprites.NUM_TAGS + 1):
            tag = sprites.create_tag(level)
            sizes = [scaled(tag, self.zoom * size) for size in (0.85, 1.15)]
            self.tags.append([compress(image) for image in sizes])
        self.tag_age = 10.0
        self.slots = [3.0, 0.0, 1.0, 2.0]  # Place of each head in the row
        self.overtake_age = 10.0
        self.idle_time = 0.0
        self.kinds = [FOX, 1, 2, 3]  # Of the player, then of the friends
        self.choice = RiderChoice(
            self.screen,
            [sprites.create_rider(kind, 0.1, sprites.FRONT) for kind in RIDERS],
            [ANIMALS[kind].helmet for kind in RIDERS],
            self._set_rider,
            self._get_rider_place,
        )

    def _set_rider(self, index: int) -> None:
        kind = RIDERS[index]
        self.view.set_rider(kind)
        self.kinds = [kind, *[FOX if k == kind else k for k in (1, 2, 3)]]
        self.podium.player = kind

    def _get_rider_place(self) -> Tuple[float, float, float]:
        x, y, _ = self.view.project(self.race.position, self.race.x)
        return x, y, 0.85 * self.view.rider_height

    def touch(self, position: Sequence[float]) -> None:
        if not self.choice.done:
            self.choice.touch(position)

    def update(self, dt: float, keys=None) -> None:
        if self.choice.done:
            return super().update(dt, keys)
        self.time += dt
        self.motion.update(dt, keys)
        self.choice.update(dt, self.motion, keys)

    def draw(self) -> None:
        self.view.rider_visible = self.choice.done
        if self.choice.done:
            super().draw()
        else:
            self.choice.draw(self.view.draw)

    def play(self, dt: float, playing: bool) -> None:
        race, motion = self.race, self.motion
        side = 1.15 * motion.side + 0.4 * motion.lean
        trick = self.reader.update(dt, motion)
        control = balance_control(motion)
        args = side, trick is not None, playing, trick or TAILWHIP
        for event, item in race.update(dt, *args, control, motion.spread):
            self._handle(event)
        self.view.animate(dt)
        self.sparkles.update(dt)
        self.score = race.stars
        self.gauge.update(dt, race.rail is not None)
        self.overtake_age += dt
        self.tag_age += dt
        if race.rail is not None and random.random() < 45 * dt:
            x, y = self.view.rider_position
            x += random.uniform(-34, 34) * self.zoom
            args = 420 * self.zoom, 6 * self.zoom, 0.4
            self.particles.burst((x, y), GOLD, 3, *args)
        for place, index in enumerate(race.ranking):
            self.slots[index + 1] += (place - self.slots[index + 1]) * min(1.0, 7 * dt)
        for rival in race.rivals:
            if rival.splashed:
                self._splash(race.position + rival.gap, rival.x, 12)
        if race.boost > 0 and random.random() < 50 * dt:
            x, y = self.view.rider_position
            shift = random.uniform(-40, 40) * self.zoom
            self.sparkles.add(x + shift, y - 10 * self.zoom, 220)
        if playing:
            self._help(dt)
        if race.after_finish > BRAKING + 0.5 * SWEEP and not self.podium.ranking:
            self.podium.ranking = [self.kinds[index + 1] for index in race.ranking]
        if race.after_finish > FINALE - 2.0:
            self.win(3 if race.rank <= 2 else 2)

    def _help(self, dt: float) -> None:
        """Show the right gesture at the right time"""
        race = self.race
        if race.rail is not None:
            if race.balance.zone > 0:
                self.show_hint(LEAN, 0.3)
        elif race.tricks < 2 and not race.finished:
            ramp = race.next_ramp()
            near = ramp and ramp.position - race.position < 2.2 * SPEED
            if near and abs(ramp.x - race.x) < 1.3 * RAMP_WIDTH or race.hop:
                self.show_hint(ARMS_UP, 0.3)
        self.idle_time += dt
        if race.idle == 0:
            self.idle_time = 0.0
        if self.idle_time > 9 and not race.finished:
            self.idle_time = 0.0
            self.show_hint(MOVE_SIDE)

    def _handle(self, event: str) -> None:
        race, zoom = self.race, self.zoom
        x, y = self.view.rider_position
        middle = x, y - 130 * zoom
        burst = self.particles.burst
        if event == STAR:
            play_sound(CHIMES[min(race.combo, len(CHIMES)) - 1])
            burst(middle, GOLD, 8, 340 * zoom, 8 * zoom, 0.45)
        elif event == PAD:
            play_sound("whoosh")
            burst((x, y), PAD_COLORS, 26, 560 * zoom, 9 * zoom, 0.6)
        elif event == PUDDLE:
            play_sound("splash")
            self._splash(race.position, race.x, 34)
        elif event == HOP_START:
            play_sound("whoosh")
        elif event == TRICK:
            play_sound("magic")
            burst(middle, RAINBOW, 36, 720 * zoom, 10 * zoom, 0.8)
            for _ in range(20):
                self.sparkles.add(*middle, 420)
        elif event == GRIND:
            play_sound("slice_0")
            burst((x, y), GOLD, 20, 480 * zoom, 8 * zoom, 0.5)
        elif event in (GRIND_END, CLIMB):
            play_sound("combo")
            burst(middle, sprites.SPRAYS, 34, 680 * zoom, 11 * zoom, 0.8)
        elif event == GRIND_FALL:
            play_sound("bounce")
        elif event in (LAND, WALL_END):
            play_sound("land")
            burst((x, y), DUST, 20, 380 * zoom, 11 * zoom, 0.5)
        elif event == OVERTAKE and self.overtake_age > 1.5:
            self.overtake_age = 0.0
            play_sound("combo")
        elif event == FINISH:
            play_sound("sparkle")
            for side in (0.12, 0.88):
                place = side * self.width, 0.45 * self.height
                burst(place, RAINBOW, 60, 900 * zoom, 11 * zoom, 1.2)

        if event in (TRICK, GRIND_END, CLIMB):
            self.view.celebrate()
            self.tag_age = 0.0

    def _splash(self, position: float, x: float, count: int) -> None:
        place = self.view.project(position, x)
        if place:
            size = place[2] / self.view.rider_scale * self.zoom
            for side in (-1, 1):
                start = place[0] + 40 * side * size, place[1]
                self.particles.burst(start, WATER, count, 560 * size, 12 * size, 0.7)

    def draw_world(self) -> None:
        """A large checkered flag goes across the screen between the race and the podium"""
        time = self.race.after_finish - BRAKING
        if time <= 0:
            self._draw_race()
        elif time >= SWEEP:
            self.podium.draw(time - 0.5 * SWEEP)
        else:
            self._draw_sweep(time / SWEEP)

    def _draw_race(self) -> None:
        self.view.draw()
        self.sparkles.draw(self.screen)
        x, y = self.view.rider_position
        pivot = x, y - 150 * self.zoom
        self.gauge.draw(self.screen, pivot, self.race.balance.value)

    def _draw_sweep(self, ratio: float) -> None:
        screen, size = self.screen, self.width / 6
        columns = 4
        left = round(-columns * size + ratio * (self.width + columns * size))
        right = round(left + columns * size)
        if left > 0:
            screen.set_clip((0, 0, left, self.height))
            self.podium.draw(0.0)
        if right < self.width:
            screen.set_clip((right, 0, self.width - right, self.height))
            self._draw_race()
        screen.set_clip(None)
        for row in range(math.ceil(self.height / size)):
            for column in range(columns):
                color = WHITE if (row + column) % 2 else race_sprites.OUTLINE
                rect = (left + column * size, row * size, size + 1, size + 1)
                screen.fill(color, rect)

    def draw_hud(self) -> None:
        """The heads of the racers: the first one wears the crown"""
        if self.race.after_finish > BRAKING:
            return
        step, y = 104 * self.zoom, 92 * self.zoom
        left = self.width / 2 - 1.5 * step
        for index in (1, 2, 3, 0):
            slot = self.slots[index]
            player = index == 0
            image = self.heads[player][self.kinds[index]]
            pulse = max(0.0, 1 - 2 * self.overtake_age) if player else 0.0
            jump = 26 * self.zoom * math.sin(math.pi * pulse)
            self.screen.blit(
                image, image.get_rect(center=(left + slot * step, y - jump))
            )
        if self.race.style > 0:  # Sprayed star: it grows with the tricks
            level = bisect_right(TAG_STEPS, self.race.style) - 1
            image = self.tags[level][self.tag_age < 0.18]
            place = 0.87 * self.width, 236 * self.zoom
            self.screen.blit(image, image.get_rect(center=place))
        self.screen.blit(
            self.crown, self.crown.get_rect(center=(left, y - 56 * self.zoom))
        )

    def autopilot(self, body: FakeBody) -> None:
        if not self.choice.done:
            return self.choice.autopilot(body)
        race = self.race
        ahead = [
            item
            for item in race.items
            if 6 < item.position - race.position < 70
            and item.kind not in (PUDDLE, WALL)
        ]
        target = ahead[0].x if ahead else 0.0
        wall = next((w for w in race.walls if w.position < race.position < w.end), None)
        if race.rail is not None:
            target = race.rail.x
        elif wall is not None:
            target = MAX_X * wall.x
        body.side = min(max(target / MAX_X / 1.15, -0.95), 0.95)
        balance = race.balance.value if race.rail is not None else 0.0
        body.lean = min(max(-32 * balance, -16.0), 16.0)
        body.hands = DOWN
        body.crouch = 0.0
        ramp = race.next_ramp()
        distance = ramp.position - race.position if ramp is not None else 1000.0
        flying = race.hop is not None and race.hop.trick
        gestures = UP, WIDE, None, (DOWN[0], UP[1]), (UP[0], DOWN[1])
        hands = gestures[race.tricks % len(gestures)]
        if hands is None:  # Crouch, then stand up
            body.crouch = 0.9 * (10 < distance < 45)
        elif flying or distance < 20:
            body.hands = hands

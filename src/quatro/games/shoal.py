"""Yoga under the sea: a shoal shows a pose, then becomes a manta ray, a crab, a heart..."""

import math
import random
from typing import List

import numpy as np
import pygame

from quatro.control.body_motion import BodyMotion
from quatro.control.camera.fake import DOWN, FakeBody
from quatro.control.pose_control import PoseControl
from quatro.games import shoal_world as world
from quatro.games.shoal_world import Shoal, arm_directions, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import shoal_sprites as sprites
from quatro.graphics.animation.shoal_sprites import ANGLES, DIVER_SHOULDERS, TAILS
from quatro.graphics.pictograms import CROUCH, FLAP, SHOW_HANDS
from quatro.graphics.sparkles import Sparkles
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import remember

CHIMES = tuple(f"chime_{index}" for index in range(5))
FISH_SIZE = 30.0  # Length
HALO_SIZE = 46
DIVER_X, DIVER_Y = 360, 1010  # Shoulders
DIVER_ZOOM = 0.92
DIVER_FRAMES = 8
PLANKTON = 46
GOLD = [(255, 236, 150), (255, 255, 255), (150, 244, 240)]


class _LastPose:
    """The camera is already read by BodyMotion"""

    def __init__(self, motion: BodyMotion):
        self.motion = motion

    def process_webcam(self) -> None:
        pass

    @property
    def last_keypoints(self):
        return getattr(self.motion.body_control, "last_keypoints", None)


class ShoalScene(WorldScene):
    MUSIC = "music_shoal"
    HINT = SHOW_HANDS
    HINT_Y = 0.9
    SOUNDS = (
        "shimmer_win",
        "magic",
        "sparkle",
        "bubble",
        "whoosh",
        "combo",
        *CHIMES,
    )
    LOADING_COLOR = (90, 214, 222)

    def load(self) -> None:
        remember(self, self._load_images, (self.zoom, self.width))
        figures = sprites.create_figures()
        self.shoal = Shoal(self.duration, figures, sprites.create_bodies())
        reader = _LastPose(self.motion) if self.motion.body_control else None
        self.poses = PoseControl(reader)
        self.sparkles = Sparkles(self.zoom)
        self.bubbles: List[list] = []  # x, y, size, phase
        self.eyes: dict = {}  # Prepared when they are needed
        self.lanterns = np.arange(world.COUNT) % 4 < 2  # Enough light for everybody
        for step in range(-36, 37):
            for hand in (False, True):
                sprites.create_limb(hand, step % 72, self.zoom * DIVER_ZOOM)
        self.breath = 1.0
        self.wrong_time = 0.0
        rng = np.random.default_rng(5)
        self.plankton = rng.uniform((0, 0, 0.4), (720, 1400, 1.5), (PLANKTON, 3))

    def _load_images(self) -> None:
        zoom = self.zoom
        self.fishes = sprites.create_fishes(FISH_SIZE * zoom)
        self.halos = sprites.create_halos(max(4, round(HALO_SIZE * zoom)))
        sea = sprites.create_sea()
        size = self.width, round(sprites.LAND * zoom)
        if size != sea.get_size():
            sea = pygame.transform.smoothscale(sea, size)
        self.sea = sea.convert()
        self.ray = sprites.create_ray(round(330 * zoom), round(980 * zoom))
        self.divers = [
            self._scale(sprites.create_diver(index / DIVER_FRAMES), DIVER_ZOOM)
            for index in range(DIVER_FRAMES)
        ]
        self.drops = [
            sprites.create_bubble(max(4, round(size * zoom)))
            for size in (9, 14, 20, 28)
        ]

    def _scale(self, image, size: float) -> pygame.Surface:
        size = [max(1, round(side * size * self.zoom)) for side in image.get_size()]
        image = pygame.transform.smoothscale(image, size)
        image.set_alpha(255, pygame.RLEACCEL)
        return image

    # Game

    def update(self, dt: float, keys=None) -> None:
        self.cheat = bool(keys is not None and keys[pygame.K_SPACE])
        super().update(dt, keys)

    def play(self, dt: float, playing: bool) -> None:
        shoal, motion = self.shoal, self.motion
        self.poses.update(dt)
        cheat = self.cheat or motion.body_control is None and shoal.stage_time > 3
        for event, detail in shoal.update(
            dt,
            self.poses.pose,
            motion.crouch,
            motion.hands,
            motion.energy,
            playing,
            cheat,
        ):
            self._handle(event, detail)
        self._move_bubbles(dt)
        self.sparkles.update(dt)
        if shoal.matching and random.random() < 24 * dt:
            x, y = shoal.positions[random.randrange(world.COUNT)] * self.zoom
            self.sparkles.add(x, y, 150)
        self.score = shoal.copied
        if playing:
            self._help(dt)
            if shoal.finished:
                self.win(3 if shoal.copied >= 0.5 * shoal.done else 2)

    def _help(self, dt: float) -> None:
        shoal = self.shoal
        waiting = shoal.stage == world.POSE and not shoal.matching
        self.wrong_time = self.wrong_time + dt if waiting else 0.0
        if waiting and shoal.asana.crouch and shoal.stage_time > 1.2:
            self.show_hint(CROUCH, 0.2)
        elif waiting and self.hint == SHOW_HANDS:
            self.hint_time = 0.0  # The shoal is the picture to look at
        if shoal.stage == world.DANCE and shoal.stage_time < 2 and shoal.done:
            if self.motion.energy < 0.2:
                self.show_hint(FLAP, 0.2)

    def _handle(self, event: str, detail) -> None:
        zoom = self.zoom
        x, y = (world.SHOW * zoom).tolist()
        if event == world.SHOWN:
            play_sound("whoosh")
        elif event == world.GOOD_ARM:
            play_sound(CHIMES[1 + 2 * detail])
        elif event in (world.CHANGED, world.HELPED):
            play_sound("magic")
            play_sound("combo" if event == world.CHANGED else "sparkle")
            count = 60 if event == world.CHANGED else 20
            for _ in range(count):
                angle = random.uniform(0, 2 * math.pi)
                far = random.uniform(120, 300) * zoom
                place = x + far * math.cos(angle), y + far * math.sin(angle)
                self.sparkles.add(*place, 260)
            for _ in range(10):
                self._add_bubble(random.uniform(200, 520), 720)
        elif event == world.LEFT:
            play_sound("bubble")
        elif event == world.DANCING:
            play_sound("sparkle")
        elif event == world.GIANT:
            play_sound("magic")
            play_sound("whoosh")
            for _ in range(70):
                place = random.uniform(0.1, 0.9) * self.width, y
                self.sparkles.add(*place, 420)

    def _add_bubble(self, x: float, y: float) -> None:
        size = random.choice((0, 0, 1, 1, 2, 3))
        self.bubbles.append([x, y, size, random.uniform(0, 6)])

    def _move_bubbles(self, dt: float) -> None:
        self.breath -= dt
        if self.breath < 0:
            self.breath = random.choice((0.14, 0.14, 0.14, 1.8))
            self._add_bubble(DIVER_X + 48, self._diver_y() - 95)
        for bubble in self.bubbles:
            bubble[1] -= (110 + 32 * bubble[2]) * dt
            bubble[0] += 26 * math.sin(4 * self.time + bubble[3]) * dt
        self.bubbles = [bubble for bubble in self.bubbles if bubble[1] > -40]

    # Drawing

    def _diver_y(self) -> float:
        y = DIVER_Y + 11 * math.sin(1.6 * self.time) + 62 * self.motion.crouch
        if self.shoal.stage == world.WHALE:  # Goes up with the whale
            y -= 50 * ease(self.shoal.stage_time, 0, 3)
        return y

    def draw_world(self) -> None:
        zoom, shoal = self.zoom, self.shoal
        down = shoal.depth * sprites.TRAVEL
        top = min(round(down * zoom), self.sea.get_height() - self.height)
        self.screen.blit(self.sea, (0, -top))
        if down < 900:
            self._draw_rays(down)
        self._draw_plankton(down)
        self._draw_fishes()
        for x, y, size in shoal.find_eyes():
            self._draw_eye(x * zoom, y * zoom, size * zoom)
        self._draw_diver()
        for x, y, size, _ in self.bubbles:
            image = self.drops[size]
            self.screen.blit(image, (x * zoom, y * zoom))
        self.sparkles.draw(self.screen)

    def _draw_rays(self, down: float) -> None:
        for index in range(3):
            sway = 46 * math.sin(0.35 * self.time + 2.1 * index)
            x = (-60 + 230 * index + sway) * self.zoom
            y = (-60 - 0.9 * down - 60 * (index % 2)) * self.zoom
            self.screen.blit(self.ray, (x, y), special_flags=pygame.BLEND_RGB_ADD)

    def _draw_plankton(self, down: float) -> None:
        places = self.plankton
        y = (places[:, 1] - places[:, 2] * (0.9 * down + 16 * self.time)) % 1340 - 30
        x = places[:, 0] + 12 * np.sin(0.7 * self.time + places[:, 1])
        bright = int(120 + 100 * self.shoal.night)
        color = (bright, 250, 255 if bright > 150 else 244)
        for px, py, size in zip(
            (x * self.zoom).tolist(), (y * self.zoom).tolist(), places[:, 2].tolist()
        ):
            self.screen.fill(color, (px, py, 1 + 2 * size, 1 + 2 * size))

    def _draw_fishes(self) -> None:
        shoal, zoom = self.shoal, self.zoom
        heading = shoal.headings
        angles = np.arctan2(heading[:, 1], heading[:, 0])
        turns = np.round(angles * ANGLES / (2 * math.pi)).astype(int) % ANGLES
        speed = np.linalg.norm(shoal.velocities, axis=1)
        pace = 7 + 5 * (speed > 200)
        tails = (pace * self.time + 5 * shoal.angles).astype(int) % TAILS
        bright = shoal.glow > 0.5
        index = (((shoal.colors * 2 + bright) * TAILS) + tails) * ANGLES + turns
        centers = shoal.positions * zoom
        lit = (shoal.glow > 0.35) | ((shoal.night > 0.02) & self.lanterns)
        if lit.any():
            self._draw_halos(centers, lit)
        images = self.fishes
        sizes = self._half_sizes()
        corners = centers - sizes[index]
        self.screen.fblits(
            [
                (images[number], corner)
                for number, corner in zip(index.tolist(), corners.tolist())
            ]
        )

    def _draw_eye(self, x: float, y: float, size: float) -> None:
        closed = self.time % 3.1 < 0.14 or self.shoal.shape == "heart"
        key = 2 * round(size / 2), closed
        if key not in self.eyes:
            self.eyes[key] = sprites.create_eye(*key)
        image = self.eyes[key]
        self.screen.blit(image, image.get_rect(center=(x, y)))

    def _half_sizes(self) -> np.ndarray:
        """Of each image"""
        if not hasattr(self, "_halves"):
            sizes = [image.get_size() for image in self.fishes]
            self._halves = np.array(sizes, float) / 2
        return self._halves

    def _draw_halos(self, centers: np.ndarray, lit: np.ndarray) -> None:
        half = self.halos[0].get_width() / 2
        corners = (centers[lit] - half).tolist()
        colors = self.shoal.colors[lit].tolist()
        self.screen.fblits(
            [(self.halos[color], corner) for color, corner in zip(colors, corners)],
            pygame.BLEND_RGB_ADD,
        )

    def _draw_diver(self) -> None:
        zoom = self.zoom * DIVER_ZOOM
        x = (DIVER_X + 7 * math.sin(0.9 * self.time)) * self.zoom
        y = self._diver_y() * self.zoom
        arms = self.shoal.live_arms
        # The forearms first: the sleeves cover their joint
        joints = []
        for side in range(2):
            shoulder = pygame.Vector2(x + (1 if side else -1) * 33 * zoom, y + 8 * zoom)
            upper, fore = (pygame.Vector2(*part) for part in arms[side].tolist())
            elbow = shoulder + upper * 50 * zoom
            joints.append((elbow, fore, True))
            joints.append((shoulder, upper, False))
        for joint, direction, hand in joints:
            step = round(math.degrees(math.atan2(direction.y, direction.x)) / 5) % 72
            image = sprites.create_limb(hand, step, zoom)
            self.screen.blit(image, image.get_rect(center=joint))
        frame = int(0.8 * self.time * DIVER_FRAMES) % DIVER_FRAMES
        corner = x - DIVER_SHOULDERS[0] * zoom, y - DIVER_SHOULDERS[1] * zoom
        self.screen.blit(self.divers[frame], corner)

    def autopilot(self, body: FakeBody) -> None:
        shoal = self.shoal
        body.crouch = 0.0
        body.hands = DOWN
        if shoal.stage == world.POSE:
            asana = shoal.asana
            if asana.crouch:
                body.crouch = 0.8
            hold_pose(body, asana.pose.arms)
        elif shoal.stage == world.FLOW:
            turn = 2 * self.time
            body.hands = (
                (-1.2 + 0.4 * math.cos(turn), -0.2 + 0.9 * math.sin(turn)),
                (1.2 + 0.4 * math.cos(turn), -0.2 + 0.9 * math.sin(turn + 2)),
            )
        elif shoal.stage == world.DANCE:
            angle = 100 + 62 * math.sin(3.4 * self.time)
            other = 100 - 62 * math.sin(3.4 * self.time)
            hold_pose(body, ((angle, angle + 20), (other, other + 20)))
        else:
            body.flap(self.time)


def hold_pose(body: FakeBody, arms) -> None:
    """The imaginary player only has straight arms: the mean direction"""
    directions = arm_directions(arms)
    hands = []
    for side, sign in enumerate((-1, 1)):
        x, y = 0.95 * directions[side].sum(axis=0)
        hands.append((sign * 0.5 + x, y))
    body.hands = tuple(hands)

"""A zebra gallops through a land of black and white stripes, seen from behind. Its stripes
follow the arms of the child: with the same stripes as a gate, it goes through."""

import math
import random
from typing import List

import numpy as np
import pygame

from quatro.control.camera.fake import UP, WIDE, FakeBody
from quatro.games import zebra_ride_world as world
from quatro.games.world_scene import WorldScene
from quatro.games.zebra_ride_world import Ride, find_direction
from quatro.games.zebra_world import FALLING, HORIZONTAL, RISING, VERTICAL
from quatro.graphics.animation import zebra_ride_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import compress
from quatro.graphics.animation.zebra_ride_sprites import (
    COLORS,
    FarSprite,
    fog_amount,
    paint,
)
from quatro.graphics.animation.zebra_sprites import (
    ACCENT,
    INK,
    PAPER,
    create_hint,
    create_lion,
    create_sun,
)
from quatro.graphics.pictograms import MOVE_SIDE
from quatro.graphics.sparkles import Sparkles
from quatro.sound.sound import play_sound

CHIMES = tuple(f"chime_{index}" for index in range(5))
FOCAL, HORIZON = 700.0, 500.0  # For 1280 lines
CAMERA_BACK, CAMERA_UP = 8.0, 4.7
STRIPE = 3.2  # Meters
NUM_STRIPES = 36
NEAREST = 2.2
BULGE = 2.2  # Curve of the stripes
SIDES = np.array(
    [-95, -62, -44, -34, -27, -21, -16, -12, -9, -6, -4, -2.6, -1.3, 0]
    + [1.3, 2.6, 4, 6, 9, 12, 16, 21, 27, 34, 44, 62, 95],
    float,
)
RIVER = (96, 196, 232)
GATE_HALF, GATE_HEIGHT = 6.6, 8.4
GATE_PERIOD = 2.8
TUNNEL_RADIUS, TUNNEL_STEP, SECTORS = 7.6, 5.0, 10
ANGLES = np.linspace(0, math.pi, SECTORS + 1)
COS, SIN = np.cos(ANGLES), np.sin(ANGLES)
HERD = (
    (-5.4, 5.0, 0.2),
    (5.6, 7.0, 0.5),
    (-8.5, 11.0, 0.7),
    (8.0, 14.0, 0.0),
    (-4, 16, 0.4),
)
HINT_SIZE, HINT_PLACE = 230, (200, 190)
SUN = (530, 200)


class ZebraRideScene(WorldScene):
    MUSIC = "music_zebra"
    HINT = MOVE_SIDE
    HINT_Y = 0.9
    LOADING_COLOR = sprites.FOG
    SOUNDS = (
        "boing",
        "combo",
        "land",
        "magic",
        "pop",
        "shimmer_win",
        "sparkle",
        "whoosh",
        *CHIMES,
    )

    def load(self) -> None:
        zoom = self.zoom
        self.ride = Ride(self.duration)
        self.sparkles = Sparkles(zoom)
        self.phase = 0.0
        self.waves = [-1.0] * len(COLORS)  # Distance reached by each color
        self.flood = -1.0  # seconds since the beginning of the finale
        self.hint_size = self.turned = 0.0
        self.chime = 0
        self.focal = FOCAL * zoom
        self.horizon = HORIZON * zoom
        size = self.width, round(self.horizon + 60 * zoom)
        sun = SUN[0] * zoom, SUN[1] * zoom
        self.skies = [sprites.create_sky(*size, sun, colored) for colored in (0, 1)]
        self.suns = []
        for mood, color in ((0, PAPER), (1, (255, 204, 74))):
            image = create_sun(mood, color)
            ratio = 290 * zoom / image.get_width()
            self.suns.append(compress(pygame.transform.smoothscale_by(image, ratio)))
        directions = (None, VERTICAL, HORIZONTAL, RISING, FALLING)
        self.zebra_scale = 0.92 * zoom
        self.zebras = {
            direction: [self._scale(image, self.zebra_scale) for image in images]
            for direction, images in sprites.create_zebras(directions).items()
        }
        bright = sprites.create_zebras((None,), True)[None]
        self.bright = [self._scale(image, self.zebra_scale) for image in bright]
        self.herd = [FarSprite(image, 3.1) for image in bright[::2]]
        self.shadow = sprites.create_shadow((round(170 * zoom), round(44 * zoom)))
        self.lions = [FarSprite(create_lion(0.0, mood), 5.2) for mood in (1, 2)]
        self.scenery = self._create_scenery()
        self.objects = self._place_objects()
        self.paint_balls = [
            FarSprite(sprites.create_paint_ball(c), 1.3) for c in COLORS
        ]
        self.hints = {
            direction: create_hint(direction, round(HINT_SIZE * zoom))
            for direction in directions[1:]
        }

    def _scale(self, image: pygame.Surface, ratio: float) -> pygame.Surface:
        return compress(pygame.transform.smoothscale_by(image, ratio))

    def _create_scenery(self) -> List[List[FarSprite]]:
        """For each color then ink: balls and trees"""
        colors = (*COLORS, INK)
        kinds = [
            sprites.tint(lambda dark: sprites.create_ball(180, dark, 0.5), colors),
            sprites.tint(
                lambda dark: sprites.create_ball(200, dark, -0.7, 2.5), colors
            ),
            *(
                sprites.tint(lambda dark, k=kind: sprites.create_tree(k, dark), colors)
                for kind in range(3)
            ),
        ]
        sizes = (5.0, 7.5, 5.4, 5.4, 5.4)
        return [
            [FarSprite(images[i], size) for images, size in zip(kinds, sizes)]
            for i in range(len(colors))
        ]

    def _place_objects(self) -> list:
        """z, x, kind, color"""
        chooser = random.Random(5)
        objects = []
        for index in range(4, int(1.5 * self.duration * 11 / 6)):
            side = 1 if index % 2 else -1
            x = side * chooser.choice((9.5, 11, 14, 19, 25))
            kind = chooser.choice((0, 1, 2, 3, 4, 2, 4))
            z, color = 6.0 * index, chooser.randrange(len(COLORS))
            if not self._in_tunnel(z):
                objects.append((z, x, kind, color, float(world.height(x, z))))
        return objects

    # Game

    def play(self, dt: float, playing: bool) -> None:
        motion, ride = self.motion, self.ride
        self.phase = (self.phase + dt * (1.5 + 0.06 * (ride.speed - 8))) % 1.0
        before = ride.wanted
        steer = motion.side + 0.6 * motion.lean
        running = min(1.0, motion.energy) if motion.running else 0.0
        gesture = find_direction(motion) if motion.visible else None
        for event, detail in ride.update(
            dt, gesture, steer, running, motion.jumped, playing
        ):
            self._handle(event, detail)
        self.turned = max(0.0, self.turned - 4 * dt)
        if ride.wanted != before:
            self.turned = 1.0
        target = 1.0 if ride.active is not None and playing else 0.0
        self.hint_size += (target - self.hint_size) * min(1.0, 8 * dt)
        self.waves = [far + 55 * dt if far >= 0 else far for far in self.waves]
        if self.flood >= 0:
            self.flood += dt
            if random.random() < 5 * dt:
                x = random.uniform(0.1, 0.9) * self.width
                self.sparkles.add(
                    x, random.uniform(0.1, 0.5) * self.height, 30 * self.zoom
                )
        self.sparkles.update(dt)
        if playing and ride.progress >= 1:
            self.win(3)

    def _handle(self, event: str, detail) -> None:
        x, y = self._zebra_place()
        if event in (world.SOLVED, world.HELPED):
            play_sound("combo" if event == world.SOLVED else "sparkle")
            self._splash(x, y - 170 * self.zoom, 14 if event == world.SOLVED else 5)
        elif event == world.OPENED:
            play_sound("whoosh")
        elif event == world.PASSED:
            play_sound("magic")
            self.waves[detail.index % len(COLORS)] = 0.0
            self._splash(x, y - 220 * self.zoom, 20)
        elif event == world.LIONS:
            play_sound("boing")
        elif event == world.BALL:
            play_sound(CHIMES[self.chime % len(CHIMES)])
            self.chime += 1
            self._splash(x, y - 200 * self.zoom, 6)
        elif event == world.LEAPT:
            play_sound("whoosh")
        elif event == world.LANDED:
            play_sound("land" if detail else "pop")
        elif event == world.FLOOD:
            play_sound("shimmer_win")
            self.flood = 0.0
            self.waves = [max(0.0, far) for far in self.waves]

    def _splash(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            self.sparkles.add(x, y, 130 * self.zoom)

    # Drawing

    def _look(self) -> None:
        """Place of the camera"""
        position = self.ride.position
        self.eye_z = position - CAMERA_BACK
        self.slope = float(world.turn(position))
        self.eye_x = float(world.middle(position)) + 0.55 * self.ride.x
        self.eye_x -= self.slope * CAMERA_BACK
        self.eye_y = float(world.road_height(position)) * 0.9 + CAMERA_UP

    def _project(self, x, y, z):
        """x from the middle of the road, y = height"""
        ahead = np.maximum(z - self.eye_z, NEAREST)
        scale = self.focal / ahead
        far = world.middle(z) + x - self.eye_x - self.slope * ahead
        return (
            self.width / 2 + far * scale,
            self.horizon + (self.eye_y - y) * scale,
            scale,
        )

    def _zebra_place(self):
        self._look()
        position = self.ride.position
        ground = float(world.road_height(position))
        x, y, _ = self._project(self.ride.x, ground, position)
        return float(x), float(y)

    def draw_world(self) -> None:
        self._look()
        self._draw_sky()
        things = self._find_things()
        first = math.floor((self.eye_z + NEAREST) / STRIPE) - 1
        rows = first + np.arange(NUM_STRIPES + 1)
        z = rows[:, None] * STRIPE + BULGE * np.cos(SIDES / 5.5)[None]
        heights = world.height(SIDES[None], z)
        xs, ys, _ = self._project(SIDES[None], heights, z)
        xs = np.clip(xs, -3000, 4000)
        points = np.stack([xs, np.clip(ys, -3000, 5000)], axis=2)
        lefts, rights = ((xs < side).sum(axis=1).tolist() for side in (0, self.width))
        slopes = np.diff(world.road_height(rows * STRIPE)) / STRIPE
        for index in range(NUM_STRIPES - 1, -1, -1):
            row = first + index
            far = max(0.0, (row + 0.5) * STRIPE - self.eye_z)
            # Only the part inside the screen
            left = max(0, min(lefts[index], lefts[index + 1]) - 1)
            seen = slice(left, max(rights[index], rights[index + 1]) + 1)
            shape = np.concatenate([points[index, seen], points[index + 1, seen][::-1]])
            color = self._stripe_color(row, far, 1 + 0.35 * float(slopes[index]))
            if shape[:, 1].min() < self.height:
                pygame.draw.polygon(self.screen, color, shape.tolist())
            while things and things[0][0] >= row * STRIPE + BULGE:
                things.pop(0)[1]()
        self.sparkles.draw(self.screen)

    def _amount(self, color: int, far: float) -> float:
        """How much the color has reached this distance"""
        if self.waves[color] < 0:
            return 0.0
        return min(max((self.waves[color] - far + CAMERA_BACK) / 12, 0.0), 1.0)

    def _stripe_color(self, row: int, far: float, light: float) -> tuple:
        fog = fog_amount(far)
        if row % 2:
            return paint(PAPER, -1, fog, min(light, 1.0))
        color = (row // 2) % len(COLORS)
        return paint(COLORS[color], self._amount(color, far), fog, light)

    def _draw_sky(self) -> None:
        bright = self.flood / 1.5
        if bright < 1:
            self.screen.blit(self.skies[0], (0, 0))
        if bright > 0:
            self.skies[1].set_alpha(None if bright >= 1 else int(255 * bright))
            self.screen.blit(self.skies[1], (0, 0))
        sun = self.suns[bright > 0.5]
        y = SUN[1] + 8 * math.sin(2 * self.time)
        self.screen.blit(sun, sun.get_rect(center=(SUN[0] * self.zoom, y * self.zoom)))

    def _find_things(self) -> list:
        """(z, function which draws it), the furthest ones first"""
        ride, things = self.ride, []
        near, far = self.eye_z + NEAREST, self.eye_z + 100

        def add(z, draw, *args):
            if near < z < far:
                things.append((z, lambda: draw(z, *args)))

        for z, x, kind, color, ground in self.objects:
            if near < z < far:
                painted = self._amount(color, z - self.eye_z) > 0.5
                add(
                    z,
                    self._draw_sprite,
                    self.scenery[color if painted else -1][kind],
                    x,
                    0,
                    ground,
                )
        for index, (z, x, taken) in enumerate(ride.balls):
            if not taken:
                up = 0.9 + 0.3 * math.sin(3 * self.time + index)
                add(z, self._draw_sprite, self.paint_balls[index % len(COLORS)], x, up)
        for gate in ride.gates:
            if gate.z - 1 > far or gate.z + world.SPACING < near:
                continue
            add(gate.z, self._draw_gate, gate)
            looks = int(self.time) % 2
            add(
                gate.z + world.LION,
                self._draw_sprite,
                self.lions[looks],
                5.4 * gate.side,
            )
            if gate.gap is not None:
                add(gate.gap + world.GAP_LENGTH, self._draw_river, gate.gap)
                add(gate.z + world.ARCH, self._draw_arch, gate.index)
            else:
                start = gate.z + world.TUNNEL
                steps = round(world.TUNNEL_LENGTH / TUNNEL_STEP)
                for step in range(steps):
                    z = start + step * TUNNEL_STEP
                    if near - TUNNEL_STEP < z < far:
                        things.append((z, lambda z=z, s=step: self._draw_ring(z, s)))
                add(start - 0.01, self._draw_arch, gate.index)
        if self.flood >= 0:
            for index, (x, ahead, phase) in enumerate(HERD):
                late = 30 * (1 - min(self.flood / 3, 1.0)) ** 2
                frame = int((self.phase + phase) % 1.0 * len(self.herd))
                add(
                    ride.position + ahead + late, self._draw_sprite, self.herd[frame], x
                )
        things.append((ride.position - 1.8, self._draw_zebra))
        things.sort(key=lambda thing: -thing[0])
        return things

    def _in_tunnel(self, z: float) -> bool:
        gates = self.ride.gates
        start = gates[world.TUNNEL_SCENE].z + world.TUNNEL
        return start - 6 < z < start + world.TUNNEL_LENGTH + 3

    def _draw_sprite(
        self, z: float, sprite: FarSprite, x: float, up=0.0, ground=None
    ) -> None:
        if ground is None:
            ground = float(world.height(x, z))
        px, py, scale = (float(v) for v in self._project(x, ground + up, z))
        reach = 4 * scale
        if px + reach < 0 or px - reach > self.width:
            return
        image = sprite.get(min(scale, self.focal / 6), self.focal)
        self.screen.blit(image, image.get_rect(midbottom=(px, py + 0.25 * scale)))

    def _circle(self, radius: float, z: float):
        ground = world.road_height(z) - 0.6
        x, y, _ = self._project(radius * COS, ground + 1.12 * radius * SIN, z)
        return np.stack(
            [np.clip(x, -6000, 6000), np.clip(y, -6000, 6000)], axis=1
        ).tolist()

    def _sectors(self, inner, outer, shift: int, far: float, light: float) -> None:
        fog = fog_amount(far)
        plain = paint(PAPER, -1, fog, light)
        for index in range(SECTORS):
            number = index + shift
            color = plain
            if number % 2:
                band = number // 2 % len(COLORS)
                color = paint(COLORS[band], self._amount(band, far), fog, light)
            shape = (inner[index], inner[index + 1], outer[index + 1], outer[index])
            if min(p[0] for p in shape) > self.width or max(p[0] for p in shape) < 0:
                continue
            if max(p[1] for p in shape) < 0:
                continue
            pygame.draw.polygon(self.screen, color, shape)

    def _draw_ring(self, z: float, step: int) -> None:
        """Part of the tunnel: each ring turns a bit more, which makes a spiral"""
        end = z + TUNNEL_STEP
        if end < self.eye_z + NEAREST:
            return
        light = 0.94 if step % 2 else 0.86
        near, far = (self._circle(TUNNEL_RADIUS, side) for side in (z, end))
        self._sectors(far, near, step, max(0.0, z - self.eye_z), light)

    def _draw_arch(self, z: float, shift: int) -> None:
        far = z - self.eye_z
        inner, outer = (self._circle(TUNNEL_RADIUS + grow, z) for grow in (0, 2.0))
        self._sectors(inner, outer, shift, far, 1.0)
        width = max(1, round(0.13 * self.focal / far))
        edge = paint(INK, 0, fog_amount(far))
        for line in (inner, outer):
            pygame.draw.lines(self.screen, edge, False, line, width)

    def _draw_river(self, end: float, start: float) -> None:
        z = np.array([start, end])
        half = 13.0
        sides = np.linspace(-half, half, 9)
        rows = []
        for place in z:
            edge = place + 0.5 * np.sin(sides + 2 * self.time)
            x, y, _ = self._project(sides, world.height(sides, place), edge)
            rows.append(np.stack([x, y], axis=1).tolist())
        fog = fog_amount(start - self.eye_z)
        shape = rows[0] + rows[1][::-1]
        pygame.draw.polygon(self.screen, paint(RIVER, -1, fog), shape)
        width = max(2, round(0.25 * self.focal / max(start - self.eye_z, NEAREST)))
        for row in rows:
            pygame.draw.lines(
                self.screen, paint((255, 255, 255), -1, fog), False, row, width
            )

    def _draw_gate(self, z: float, gate) -> None:
        """Two striped doors, which slide to the sides"""
        ground = float(world.road_height(z))
        x, y, scale = (float(v) for v in self._project(0.0, ground, z))
        fog = 0.6 * fog_amount(z - self.eye_z)
        dark = COLORS[gate.index % len(COLORS)] if gate.solved else INK
        dark, light = paint(dark, -1, fog), paint(PAPER, -1, fog)
        half, height = GATE_HALF * scale, GATE_HEIGHT * scale
        slide = gate.open * gate.open * (3 - 2 * gate.open) * half * 1.02
        border = max(2, round(0.28 * scale))
        frame = paint(ACCENT, -1, fog)
        bounds = self.screen.get_rect()
        for side in (-1, 1):
            left = x - half if side < 0 else x
            door = pygame.Rect(left + side * slide, y - height, half + 1, height)
            seen = door.clip(bounds)
            if seen.width > 0 and seen.height > 0:
                self.screen.set_clip(seen)
                self.screen.fill(light)
                origin = x + side * slide, y - height / 2
                self._draw_gate_stripes(
                    gate.direction, origin, half, height, scale, dark
                )
                self.screen.set_clip(None)
                pygame.draw.rect(self.screen, frame, door, border)
        for side in (-1, 1):  # Posts with a ball
            post = pygame.Rect(0, 0, max(2, 0.8 * scale), height + 0.9 * scale)
            post.midbottom = round(x + side * half), round(y + 0.3 * scale)
            pygame.draw.rect(self.screen, frame, post, border_radius=int(0.3 * scale))
            pygame.draw.circle(self.screen, frame, post.midtop, 0.85 * scale)
            pygame.draw.circle(self.screen, light, post.midtop, 0.4 * scale)

    def _draw_gate_stripes(self, direction, origin, half, height, scale, dark) -> None:
        normal = {
            VERTICAL: (1.0, 0.0),
            HORIZONTAL: (0.0, 1.0),
            RISING: (math.sqrt(0.5), math.sqrt(0.5)),
            FALLING: (math.sqrt(0.5), -math.sqrt(0.5)),
        }[direction]
        normal = pygame.Vector2(normal)
        along = pygame.Vector2(-normal.y, normal.x) * (half + height)
        period = GATE_PERIOD * scale
        for index in range(-4, 5):
            middle = pygame.Vector2(origin) + normal * index * period
            thick = normal * period / 4
            shape = [middle + along + thick, middle + along - thick]
            shape += [middle - along - thick, middle - along + thick]
            pygame.draw.polygon(self.screen, dark, shape)

    def _draw_zebra(self) -> None:
        ride = self.ride
        x, y = self._zebra_place()
        zoom = self.zoom
        up = ride.up * self.focal / CAMERA_BACK
        self.screen.blit(self.shadow, self.shadow.get_rect(center=(x, y)))
        frames = self.zebras[ride.wanted]
        if self.flood >= 0.3 and ride.wanted is None:
            frames = self.bright
        frame = 2 if ride.jump is not None else int(self.phase * len(frames))
        image = frames[frame]
        if self.turned > 0:  # The new stripes pop
            grow = 1 + 0.09 * math.sin(math.pi * self.turned)
            image = pygame.transform.scale_by(image, (grow, 1 / grow))
        feet = sprites.ZEBRA_SIZE[1] - sprites.ZEBRA_FEET
        bottom = y + feet * self.zebra_scale - up + 4 * zoom
        self.screen.blit(image, image.get_rect(midbottom=(x, bottom)))

    def draw_hud(self) -> None:
        """The gesture, and how long it is already held"""
        ride = self.ride
        if self.hint_size < 0.05 or self.over or ride.gate is None:
            return
        images = self.hints[ride.gate.direction]
        image = images[int(5 * self.time) % len(images)]
        if self.hint_size < 0.97:
            image = pygame.transform.smoothscale_by(image, self.hint_size)
        center = [side * self.zoom for side in HINT_PLACE]
        self.screen.blit(image, image.get_rect(center=center))
        held = min(ride.held / world.HOLD, 1.0)
        if held > 0.05 and self.hint_size > 0.6:
            side = (HINT_SIZE + 22) * self.zoom
            rect = pygame.Rect(0, 0, side, side)
            rect.center = center
            end = math.pi / 2 + 2 * math.pi * held
            width = max(2, round(13 * self.zoom))
            pygame.draw.arc(self.screen, ACCENT, rect, math.pi / 2, end, width)

    def autopilot(self, body: FakeBody) -> None:
        """Takes the direction of the gates, jumps, and goes to the balls"""
        ride = self.ride
        body.stop()
        body.lean = body.side = 0.0
        gate = ride.gate
        if gate is not None and gate.z - ride.position < world.SIGHT - 5:
            if gate.z - ride.position > 2:
                body.hands = {
                    VERTICAL: UP,
                    HORIZONTAL: WIDE,
                    RISING: ((-1.0, 1.0), (1.0, -1.1)),
                    FALLING: ((-1.0, -1.1), (1.0, 1.0)),
                }[gate.direction]
                return
        for z, x, taken in ride.balls:
            if not taken and 0 < z - ride.position < 14:
                body.side = x / world.ROAD
                break
        gap = ride.next_gap()
        if gap is not None and 0 < gap - ride.position < world.NEAR + 0.75 * ride.speed:
            body.jump = 0.6

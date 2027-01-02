"""Arcade motorcycle race: hold the handlebars to turn, overtake, reach the checkpoints in time."""

import math
import random
from functools import lru_cache
from typing import Optional, Sequence, Tuple

import pygame

from quatro.control.body_motion import BodyMotion
from quatro.control.camera import create_camera_controller
from quatro.control.camera.fake import FakeBody
from quatro.control.lean_control import LeanControl
from quatro.control.properties import KEYBOARD
from quatro.engine.scene import Scene, run_scene
from quatro.games.common import DEFAULT_GAME_CONFIG
from quatro.games.moto_track import (
    CHECKPOINT,
    COIN,
    COINS_FOR_TURBO,
    CRASH,
    FINISH,
    LANES,
    NUM_STAGES,
    ROAD_WIDTH,
    SEGMENT,
    SPEED,
    STAGE_SEGMENTS,
    TIME_OUT,
    TRACK_LENGTH,
    TURBO,
    Race,
)
from quatro.games.rider_choice import CHOICE_SOUNDS, RiderChoice
from quatro.graphics.animation import moto_sprites, road_sprites
from quatro.graphics.depth_sprite import DepthSprite, fog_amount
from quatro.graphics.hud import draw_marker_status, draw_victory, format_time, get_font
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import (
    HOLD_HANDLEBARS,
    TIME_OUT as CLOCK,
    TURN_HANDLEBARS,
    WHERE,
    draw_pictogram,
)
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

BIKE_Z = 23.0  # Distance between the camera and the motorcycle
CAMERA_HEIGHT = 15.0
FOCAL = 700.0
HORIZON = 0.4  # Relative to the height of the screen
DRAW_SEGMENTS = 68
BIKE_WIDTH = 7.2
MAX_TILT = 30  # degrees
END_DURATION = 7.0
# In the adventure
SHORT_STAGES = 2
SHORT_EXTRA_TIME = 30.0  # seconds
SHORT_END_DURATION = 1.5
STAR_TIMES = (103.0, 115.0)  # Less than this for 3 stars, 2 stars

CONFETTI = [(255, 90, 90), (255, 210, 80), (110, 220, 140), (120, 180, 255)]
GOLD = [(255, 236, 130), (255, 206, 60), (255, 255, 255)]
SMOKE = [(120, 120, 130), (190, 190, 200), (255, 170, 80)]


class Theme:
    """Colors and decoration of a stage"""

    def __init__(self, key, name, haze, ground, road, border, decoration):
        self.key, self.name = key, name
        self.haze = haze
        self.ground, self.road, self.border = ground, road, border
        self.decoration = decoration


THEMES = [
    Theme(
        "beach",
        "LA PLAGE",
        (206, 236, 246),
        ((246, 220, 158), (240, 210, 144)),
        ((112, 116, 134), (106, 110, 128)),
        ((240, 84, 84), (255, 255, 255)),
        ("palm", "palm", "parasol"),
    ),
    Theme(
        "desert",
        "LE DÉSERT",
        (255, 222, 160),
        ((232, 152, 92), (224, 142, 82)),
        ((124, 104, 112), (118, 98, 106)),
        ((255, 246, 220), (190, 90, 70)),
        ("cactus", "cactus", "rock"),
    ),
    Theme(
        "forest",
        "LA FORÊT",
        (222, 238, 220),
        ((126, 196, 98), (116, 186, 90)),
        ((108, 114, 128), (102, 108, 122)),
        ((255, 255, 255), (240, 84, 84)),
        ("pine", "tree", "pine"),
    ),
    Theme(
        "city",
        "LA VILLE",
        (126, 60, 134),
        ((60, 52, 104), (54, 46, 96)),
        ((66, 66, 96), (61, 61, 90)),
        ((90, 240, 220), (255, 90, 170)),
        ("building0", "lamp", "building1", "lamp", "building2"),
    ),
]


@lru_cache(maxsize=200)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    image = pygame.transform.rotozoom(image, angle, 1.0)
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def mix(color, other, ratio: float) -> Tuple[int, int, int]:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


class RoadView:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.horizon = self.height * HORIZON
        self.particles = Particles()
        self.time = 0.0
        self.sky_x = 0.0
        self.sky_stage = 0
        self.sky_fade = 0.0  # Remaining part of the previous sky
        self.rider_visible = True
        self._load()

    def _load(self) -> None:
        sky_size = 2 * self.width, int(self.horizon + 60 * self.zoom)
        self.skies = [road_sprites.create_sky(t.key, *sky_size) for t in THEMES]
        images = {
            "palm": (road_sprites.create_palm(), 15.0),
            "parasol": (road_sprites.create_parasol(), 12.0),
            "cactus": (road_sprites.create_cactus(), 9.0),
            "rock": (road_sprites.create_rock(), 15.0),
            "pine": (road_sprites.create_pine(), 13.0),
            "tree": (road_sprites.create_tree(), 14.0),
            "lamp": (road_sprites.create_lamp(), 9.0),
        }
        for index in range(3):
            images[f"building{index}"] = (road_sprites.create_building(index), 22.0)
        cars = [road_sprites.create_car(color) for color in road_sprites.CAR_COLORS]
        truck = road_sprites.create_truck()
        signs = {side: road_sprites.create_turn_sign(side) for side in (-1, 1)}
        coin = road_sprites.create_coin()
        gates = [
            road_sprites.create_gate("CHECKPOINT", (70, 130, 230)),
            road_sprites.create_gate("ARRIVÉE", (232, 70, 80)),
        ]
        self.sprites = []  # One dictionary for each stage, as the haze is different
        self.ground_colors = []
        for theme in THEMES:

            def sprite(image, width, haze=theme.haze):
                return DepthSprite(image, width, cache_size=170, fog_color=haze)

            sprites = {name: sprite(*images[name]) for name in set(theme.decoration)}
            for index, car in enumerate(cars):
                sprites[f"car{index}"] = sprite(car, 8.0)
            sprites[f"car{len(cars)}"] = sprite(truck, 8.6)
            for side, image in signs.items():
                sprites[f"sign{side}"] = sprite(image, 7.0)
            sprites["coin"] = sprite(coin, 3.4)
            for name, image in zip(("gate", "finish"), gates):
                sprites[name] = sprite(image, 34.0)
            self.sprites.append(sprites)
            self.ground_colors.append(
                [
                    [
                        mix(color, theme.haze, fog_amount(n * SEGMENT))
                        for color in theme.ground + theme.road + theme.border
                    ]
                    for n in range(DRAW_SEGMENTS + 1)
                ]
            )
            for name in theme.decoration:  # Avoid slowdowns while playing
                sprites[name].preload(
                    self.focal / 400, min(self.focal / 34, 18 * self.zoom), self.focal
                )
        coin_size = round(44 * self.zoom), round(44 * self.zoom)
        self.coin_icon = pygame.transform.smoothscale(coin, coin_size)
        self.dark_coin = self.coin_icon.copy()
        self.dark_coin.fill((60, 60, 90, 130), special_flags=pygame.BLEND_RGBA_MULT)
        self.set_rider(moto_sprites.LION)

    def set_rider(self, kind: int) -> None:
        # Twice taller than the motorcycle: rotates around the wheel
        bike = moto_sprites.create_motorcycle(kind)
        scale = self.focal / BIKE_Z
        size = BIKE_WIDTH * scale, BIKE_WIDTH * scale * bike.get_height() / 250
        self.bike = pygame.Surface((size[0], 2 * size[1]), pygame.SRCALPHA)
        self.bike.blit(pygame.transform.smoothscale(bike, size), (0, 0))
        bike_icon = round(52 * self.zoom), round(79 * self.zoom)
        self.bike_icon = pygame.transform.smoothscale(bike, bike_icon)

    def update(self, race: Race, dt: float) -> None:
        self.time += dt
        self.particles.update(dt)
        # The landscape turns with the road
        turn = race.curve(race.position) * race.speed * dt
        self.sky_x -= turn * 42 * self.zoom
        if race.stage != self.sky_stage:
            self.previous_sky = self.sky_stage
            self.sky_stage = race.stage
            self.sky_fade = 1.0
        self.sky_fade = max(0.0, self.sky_fade - dt)
        if abs(race.x) > ROAD_WIDTH and random.random() < race.speed / 2 * dt:
            color = THEMES[race.stage].ground[1]
            dust = [mix(color, (255, 255, 255), 0.3), mix(color, (0, 0, 0), 0.2)]
            self.particles.burst(self.bike_position, dust, 4, 260 * self.zoom, 10, 0.5)
        if race.turbo > 0:
            x, y = self.bike_position
            self.particles.burst(
                (x, y - 60 * self.zoom),
                GOLD[:2] + SMOKE[2:],
                2,
                200 * self.zoom,
                9,
                0.3,
            )

    bike_position = (0.0, 0.0)

    def _draw_sky(self, slope: float) -> None:
        def draw(sky, alpha=255):
            width = sky.get_width()
            x = int(self.sky_x) % width
            sky.set_alpha(alpha if alpha < 255 else None)
            for left in (x - width, x):
                if left < self.width:
                    self.screen.blit(sky, (left, y))

        y = int(min(0, max(-60 * self.zoom, slope)))
        draw(self.skies[self.sky_stage])
        if self.sky_fade > 0:
            draw(self.skies[self.previous_sky], int(255 * self.sky_fade))

    def draw(self, race: Race) -> None:
        camera_position = race.position - BIKE_Z
        base = math.floor(camera_position / SEGMENT)
        camera_x = 0.72 * race.x
        ground = race.height(max(race.position, 0))
        camera_y = ground + CAMERA_HEIGHT
        slope = race.height(race.position + 60) - ground
        self._draw_sky(-30 * self.zoom + slope * self.zoom)
        haze = THEMES[race.stage].haze
        top = self.horizon - 30 * self.zoom
        self.screen.fill(haze, (0, top, self.width, self.height))

        # Project the limits of the segments, from the closest one
        center = self.width / 2
        ratio = camera_position / SEGMENT - base
        x, dx = 0.0, 0.0
        limits = []
        for n in range(DRAW_SEGMENTS + 1):
            index = max(base + n, 0)
            z = max((n - ratio) * SEGMENT, 7.0)
            scale = self.focal / z
            screen_y = self.horizon + (camera_y - race.heights[index]) * scale
            limits.append((center + (x - camera_x) * scale, screen_y, scale))
            if (n - ratio) * SEGMENT >= BIKE_Z:  # The motorcycle is the reference
                dx += race.curves[index]
                x += dx
        elements = self._place_elements(race, base)
        near_elements = []
        for n in range(DRAW_SEGMENTS - 1, -1, -1):
            index = base + n
            stage = min(max(index, 0) // STAGE_SEGMENTS, NUM_STAGES - 1)
            self._draw_segment(limits[n], limits[n + 1], index, n, stage)
            for ahead, name, offset, height in elements.get(index, ()):
                start, end = limits[n], limits[n + 1]
                # Perspective: the inverse of the scale is linear
                scale = 1 / ((1 - ahead) / start[2] + ahead / end[2])
                ratio_y = (scale - start[2]) / ((end[2] - start[2]) or 1.0)
                element_x = start[0] + (end[0] - start[0]) * ratio_y + offset * scale
                element_y = start[1] + (end[1] - start[1]) * ratio_y - height * scale
                item = self.sprites[stage][name], element_x, element_y, scale
                if scale > self.focal / BIKE_Z:
                    near_elements.append(item)
                else:
                    self._draw_sprite(*item)
        self._draw_bike(race, camera_x)
        for item in near_elements:
            self._draw_sprite(*item)
        self.particles.draw(self.screen)
        if race.turbo > 0:
            self._draw_speed_lines()

    def _draw_segment(self, start, end, index: int, n: int, stage: int) -> None:
        x1, y1, scale1 = start
        x2, y2, scale2 = end
        if y2 >= y1 or y2 > self.height:
            return  # Other side of a hill
        screen = self.screen
        parity = (index // 3) % 2
        colors = self.ground_colors[stage][n]
        pygame.draw.rect(screen, colors[parity], (0, y2, self.width, y1 - y2 + 2))

        def strip(left, right, color):
            points = [
                (x1 + left * scale1, y1 + 1),
                (x1 + right * scale1, y1 + 1),
                (x2 + right * scale2, y2),
                (x2 + left * scale2, y2),
            ]
            pygame.draw.polygon(screen, color, points)

        strip(-ROAD_WIDTH - 1.3, ROAD_WIDTH + 1.3, colors[4 + parity])
        finish = index in (TRACK_LENGTH // SEGMENT, TRACK_LENGTH // SEGMENT + 1)
        if finish:
            strip(-ROAD_WIDTH, ROAD_WIDTH, (30, 30, 40))
            for square in range(5):
                left = -ROAD_WIDTH + (2 * square + index % 2) * ROAD_WIDTH / 5
                strip(left, left + ROAD_WIDTH / 5, (255, 255, 255))
            return
        strip(-ROAD_WIDTH, ROAD_WIDTH, colors[2 + parity])
        if parity:
            line = mix((250, 250, 250), colors[2], n / DRAW_SEGMENTS)
            for lane in (-4.0, 4.0):
                strip(lane - 0.25, lane + 0.25, line)

    def _place_elements(self, race: Race, base: int) -> dict:
        """Segment -> list of (position in the segment, sprite, x, height)"""
        elements = {}

        def add(position, name, x, height=0.0):
            index, ahead = divmod(position / SEGMENT, 1.0)
            if base + 1 <= index < base + DRAW_SEGMENTS:
                elements.setdefault(int(index), []).append((ahead, name, x, height))

        for index in range(max(base, 0), base + DRAW_SEGMENTS):
            stage = min(index // STAGE_SEGMENTS, NUM_STAGES - 1)
            decoration = THEMES[stage].decoration
            curve = race.curves[index]
            sign = abs(curve) > 0.022 and index % 8 == 0
            if sign:  # Outside of the curve
                side = 1 if curve > 0 else -1
                add(index * SEGMENT, f"sign{side}", -side * (ROAD_WIDTH + 7))
            if index % 5 == 0:
                choice = (index * 7919) % 101
                for side in (-1, 1):
                    name = decoration[(choice + side) % len(decoration)]
                    distance = 13 + (choice * (3 + side)) % 15
                    if name.startswith("building"):
                        distance = 19
                    add(index * SEGMENT + 3, name, side * (ROAD_WIDTH + distance))
            if index > 0 and index % STAGE_SEGMENTS == 0:
                if index // STAGE_SEGMENTS <= NUM_STAGES:
                    last = index // STAGE_SEGMENTS == NUM_STAGES
                    add(index * SEGMENT, "finish" if last else "gate", 0.0)
        for car in race.cars:
            add(car.position, f"car{car.kind % 5}", car.x)
        for position, x in race.coin_positions:
            add(position, "coin", x, 1.2 + 0.5 * math.sin(self.time * 5 + position))
        for items in elements.values():  # The furthest first
            items.sort(key=lambda item: -item[0])
        return elements

    def _draw_sprite(self, sprite: DepthSprite, x: float, y: float, scale: float):
        half = sprite.image.get_width() / sprite.resolution * scale / 2
        if x + half < 0 or x - half > self.width or scale > self.focal / 9:
            return
        image = sprite.get(scale, self.focal)
        self.screen.blit(image, image.get_rect(midbottom=(x, y + 1)))

    def _draw_bike(self, race: Race, camera_x: float) -> None:
        if not self.rider_visible:
            return
        scale = self.focal / BIKE_Z
        x = self.width / 2 + (race.x - camera_x) * scale
        y = self.horizon + CAMERA_HEIGHT * scale
        self.bike_position = (x, y)
        ratio = race.speed / SPEED
        angle = -MAX_TILT * race.lean
        if abs(race.x) > ROAD_WIDTH:  # Shaken on the grass
            y -= 5 * self.zoom * ratio * abs(math.sin(self.time * 40))
        else:
            y -= 1.5 * self.zoom * ratio * abs(math.sin(self.time * 22))
        if race.safe > 0:
            angle += 18 * math.sin(self.time * 22) * min(1.0, race.safe)
            if race.safe % 0.2 < 0.06:
                return  # Blinks
        shadow = pygame.Rect(0, 0, 5.5 * scale, 1.1 * scale)
        shadow.center = (x + race.lean * 1.4 * scale, self.bike_position[1])
        color = mix(THEMES[race.stage].road[0], (0, 0, 0), 0.35)
        pygame.draw.ellipse(self.screen, color, shadow)
        image = rotate(self.bike, round(angle))
        self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_speed_lines(self) -> None:
        center = pygame.Vector2(self.width / 2, self.horizon)
        for _ in range(14):
            direction = pygame.Vector2(1, 0).rotate(random.uniform(0, 360))
            start = center + direction * random.uniform(0.45, 0.6) * self.height
            end = start + direction * random.uniform(60, 190) * self.zoom
            pygame.draw.line(self.screen, (255, 255, 255), start, end, 3)

    def draw_hud(self, race: Race) -> None:
        screen, zoom = self.screen, self.zoom
        # Remaining time
        hurry = race.time_left < 8 and not race.over
        size = 130 + (14 * abs(math.sin(self.time * 6)) if hurry else 0)
        color = (255, 90, 80) if hurry else (255, 236, 120)
        self._text(
            str(math.ceil(race.time_left)), size, color, (self.width / 2, 120 * zoom)
        )
        speed = f"{race.speed * 2.5:.0f} km/h"
        position = self.width / 2, self.height - 44 * zoom
        self._text(speed, 64, (255, 255, 255), position)
        # Progress: one color for each stage
        left, width, y = 60 * zoom, self.width - 120 * zoom, 34 * zoom
        for stage, theme in enumerate(THEMES):
            rect = (left + stage * width / 4, y - 8 * zoom, width / 4 - 4, 16 * zoom)
            pygame.draw.rect(screen, theme.ground[0], rect, border_radius=5)
            pygame.draw.rect(screen, (40, 34, 70), rect, 2, border_radius=5)
        x = left + width * min(race.position / TRACK_LENGTH, 1.0)
        screen.blit(self.bike_icon, self.bike_icon.get_rect(center=(x, y + 14 * zoom)))
        # Coins before the next turbo
        step = 48 * zoom
        left = (self.width - COINS_FOR_TURBO * step) / 2
        for index in range(COINS_FOR_TURBO):
            icon = self.coin_icon if index < race.coins else self.dark_coin
            screen.blit(icon, (left + index * step, 184 * zoom))

    def _text(self, text: str, size: float, color, center) -> None:
        font = get_font(round(size * self.zoom))
        shadow = font.render(text, True, (40, 30, 60))
        rect = shadow.get_rect(center=center)
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 5)):
            self.screen.blit(shadow, rect.move(dx, dy))
        self.screen.blit(font.render(text, True, color), rect)


def count_stars(duration: float) -> int:
    return 3 - sum(duration > limit for limit in STAR_TIMES)


def handle_events(events, race: Race, view: RoadView) -> None:
    """Sounds and effects"""
    x, y = view.bike_position
    position = x, y - 130 * view.zoom
    for event in events:
        if event == COIN:
            play_sound("beep")
            view.particles.burst(position, GOLD, 8, 300 * view.zoom, 7, 0.4)
        elif event == TURBO:
            play_sound("win")
            view.particles.burst(position, CONFETTI, 30, 700 * view.zoom, 9, 0.7)
            voice.say("turbo", now=True)
        elif event == CRASH:
            play_sound("rock_hits_lion")
            view.particles.burst(position, SMOKE, 40, 600 * view.zoom, 12, 0.9)
        elif event == CHECKPOINT:
            play_sound("win")
            view.particles.burst(position, CONFETTI, 50, 700 * view.zoom, 10, 1.0)
        elif event == FINISH:
            play_sound("shimmer_win")
            voice.say("win", now=True)
        elif event == TIME_OUT:
            play_sound("booing")
            voice.say("time_out", now=True)


class MotoScene(Scene):
    MUSIC = "music_moto"
    SOUNDS = (
        "beep",
        "win",
        "rock_hits_lion",
        "booing",
        "shimmer_win",
        *CHOICE_SOUNDS,
    )
    GOAL = "moto"

    def __init__(self, screen: pygame.Surface, body_control=None, *args, **kwargs):
        super().__init__(screen, body_control, *args, **kwargs)
        self.view = RoadView(screen)
        self.race = Race()
        self.control = LeanControl(body_control, use_hands=True)
        self.stages = NUM_STAGES  # Number of landscapes before leaving
        if self.short:
            self.stages = SHORT_STAGES
            self._start_from(random.randint(0, NUM_STAGES - SHORT_STAGES))
        self.hint_time = 4.0
        self.end_time = 0.0
        self.motion = BodyMotion(body_control)  # Only to choose
        fronts = [moto_sprites.create_motorcycle_front(k) for k in moto_sprites.RIDERS]
        colors = [style.bike for style in moto_sprites.STYLES]
        self.choice = RiderChoice(
            screen,
            [pygame.transform.smoothscale_by(image, 0.9) for image in fronts],
            colors,
            self.view.set_rider,
            self._get_rider_place,
        )

    def _get_rider_place(self) -> Tuple[float, float, float]:
        view = self.view
        scale = view.focal / BIKE_Z
        x = view.width / 2 + 0.28 * self.race.x * scale
        y = view.horizon + CAMERA_HEIGHT * scale
        return x, y, view.bike.get_height() / 2

    def touch(self, position: Sequence[float]) -> None:
        if not self.choice.done:
            self.choice.touch(position)

    def _update_choice(self, dt: float, keys) -> None:
        self.motion.update(dt, keys)
        self.choice.update(dt, self.motion, keys)
        if self.choice.done:  # The player is there, and has been measured
            self.control.set_neutral(self.choice.calibration.lean)

    def _start_from(self, stage: int) -> None:
        """Another landscape each time. No hurry"""
        self.race.position = float(stage * STAGE_SEGMENTS * SEGMENT)
        self.race.time_left += SHORT_EXTRA_TIME
        self.view.sky_stage = self.view.previous_sky = stage

    @property
    def leaving(self) -> bool:
        return self.race.over or self.stages == 0

    def update(self, dt: float, keys=None) -> None:
        if not self.choice.done:
            return self._update_choice(dt, keys)
        control, race = self.control, self.race
        control.update(dt, keys)
        playing = control.started and control.player_visible
        if not playing and not race.over:
            voice.remind("where")
        elif self.countdown.running and not control.ready:
            voice.remind("hold_handlebars")
        self.countdown.update(dt, playing, control.ready)
        racing = playing and not self.countdown.running
        if racing:
            self.hint_time -= dt
        events = race.update(dt, control.steering, racing)
        self.stages -= sum(event in (CHECKPOINT, FINISH) for event in events)
        handle_events(events, race, self.view)
        self.view.update(race, dt)
        self.score = int(100 * min(race.position / TRACK_LENGTH, 1.0))
        if self.leaving:
            self.end_time += dt
            self.won = not race.lost
            if self.won and random.random() < 8 * dt:
                position = (
                    random.uniform(0.1, 0.9) * self.screen.get_width(),
                    random.uniform(0.1, 0.5) * self.screen.get_height(),
                )
                self.view.particles.burst(position, CONFETTI, 40, 500, 9, 1.2)
            limit = SHORT_END_DURATION if self.short else END_DURATION
            self.finished = self.end_time > limit

    def draw(self) -> None:
        screen, race, control = self.screen, self.race, self.control
        self.view.rider_visible = self.choice.done
        if not self.choice.done:
            return self.choice.draw(lambda: self.view.draw(race))
        self.view.draw(race)
        self.view.draw_hud(race)
        if control.marker_angle is not None:
            draw_marker_status(screen, control.marker_angle)
        visible = control.started and control.player_visible
        if race.finished and not self.short:
            draw_victory(screen, count_stars(race.time), format_time(race.time))
        elif race.lost:
            draw_pictogram(screen, CLOCK, 0.4, 1.5)
        elif self.countdown.visible:
            self.countdown.draw(HOLD_HANDLEBARS if visible else WHERE)
        elif not visible:
            draw_pictogram(screen, WHERE)
        elif self.hint_time > 0:
            draw_pictogram(screen, TURN_HANDLEBARS, 0.87, 0.75)
        if self.debug:
            text = f"{control.steering:.2f} neutral {control.neutral:.1f}"
            screen.blit(get_font(36).render(text, True, (255, 0, 0)), (10, 300))

    def autopilot(self, body: FakeBody) -> None:
        if not self.choice.done:
            return self.choice.autopilot(body)
        race = self.race

        def danger(lane: float) -> float:
            gaps = [
                c.position - race.position for c in race.cars if abs(c.x - lane) < 5
            ]
            cars = sum(9 * (1 - gap / 130) for gap in gaps if -6 < gap < 130)
            return cars + abs(lane - race.x) / 50

        turn = (min(LANES, key=danger) - race.x) * 0.15
        tilt = math.radians(45 * min(max(turn, -1.0), 1.0))
        x, y = 0.8 * math.cos(tilt), 0.8 * math.sin(tilt)
        body.hands = (-x, 0.9 - y), (x, 0.9 + y)


def launch_moto_race(
    resolution: Optional[Tuple[int, int]] = None,
    debug: bool = False,
    audio: bool = True,
    game_config: dict = DEFAULT_GAME_CONFIG,
    controller: Sequence[str] = (KEYBOARD,),
    log_performance: bool = False,
) -> dict:
    return run_scene(
        MotoScene,
        lambda: create_camera_controller(track_marker=True),
        resolution,
        debug,
        audio,
        game_config,
        controller,
        log_performance,
    )

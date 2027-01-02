"""A space shuttle leaves the Earth, goes by the planets and builds a space station."""

import math
import random
from typing import List, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.rocket_world import (
    ASTEROID,
    ASTRONAUT,
    BOOST,
    BOOST_SPEED,
    BOOSTER,
    CLOUD,
    COMET,
    DECK_HALF,
    DOCKED,
    DOCKING_TIME,
    FINALE,
    GULL,
    HEIGHT,
    HINT,
    JUPITER,
    MARS,
    MAX_X,
    MOON,
    PEBBLE,
    POINT,
    SATELLITE,
    SATURN,
    SHOWER,
    SPACE_REACHED,
    SPEED,
    STAR,
    START_Y,
    STATION_Y,
    TAKE_OFF,
    TANK,
    WIDTH,
    Flight,
    Thing,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import rocket_sprites as sprites
from quatro.graphics.animation.rocket_sprites import (
    BOOSTER_NOZZLE,
    FULL,
    GOLD,
    NOZZLE,
    ORBITER,
    STATION_LAYERS,
    WITH_TANK,
)
from quatro.graphics.animation.unicorn_sprites import (
    WHITE,
    compress,
    create_cloud,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, create_twinkles, scaled
from quatro.sound.sound import play_sound

DAY_TRAVEL, SPACE_TRAVEL, LAST_TRAVEL = 700, 1400, 660  # Pixels of sky seen
TILTS = range(-21, 22, 3)  # degrees
PART_TILTS = range(0, 91, 5)  # Of the boosters and of the tank
SPINS = range(0, 360, 20)
PUFF_SIZES = range(20, 160, 10)
HUD_Y, HUD_SCALE = 92, 0.42
HUD_SIZE = (322, 172)
EARTH_RADIUS, EARTH_MARGIN = 900, 90
EARTH_Y, NIGHT_EARTH_Y = 850, 900  # Top of the Earth on the screen
SUN_X = 0.22  # Relative to the width
GIFT_INTERVAL = 0.14
CHIMES = 5
NUM_LAMPS = 8  # On the tower
FIRE = [(255, 120, 60), (255, 206, 90), (255, 240, 200)]
PLASMA = [(70, 130, 255), (130, 210, 255), (240, 250, 255)]
ROCKS = [(172, 152, 140), (206, 186, 170), (130, 116, 116)]
AIR_COLORS = {MOON: (150, 160, 190), MARS: (255, 170, 120), JUPITER: (255, 220, 180)}


class RocketView:
    """Draws a Flight. Its lengths are multiplied by the zoom"""

    def __init__(self, screen: pygame.Surface, flight: Flight):
        self.screen = screen
        self.flight = flight
        self.width, self.height = screen.get_size()
        self.zoom = self.height / HEIGHT
        self.left = self.width / 2 - WIDTH / 2 * self.zoom
        self.time = 0.0
        self.tilt = 0.0
        self.glow = 0.0  # Of the finished station
        self.puffs: List[list] = []
        self.flying_stars: List[list] = []
        self.sparkles = Sparkles(self.zoom)
        self.streaks = [
            [random.random(), random.random(), random.uniform(0.25, 1.0)]
            for _ in range(34)
        ]
        self.meteors: List[list] = []
        self._load_shuttle()
        self._load_sky()
        self._load_planets()
        self._load_things()
        self._load_station()

    def _prepare(self, image: pygame.Surface) -> pygame.Surface:
        return compress(scaled(image, self.zoom).convert_alpha())

    def _turn(self, image: pygame.Surface, angle: float) -> pygame.Surface:
        return compress(pygame.transform.rotozoom(image, -angle, self.zoom))

    def _load_shuttle(self) -> None:
        self.shuttles = {}
        for stage in (ORBITER, WITH_TANK, FULL):
            image = sprites.create_shuttle(stage)
            for tilt in TILTS:
                self.shuttles[stage, tilt] = self._turn(image, tilt)
        self.dropped = {}
        tank = sprites.create_tank()
        for side in (-1, 1):
            image = sprites.create_booster(side)
            for tilt in PART_TILTS:
                self.dropped[BOOSTER, side * tilt, side] = self._turn(
                    image, side * tilt
                )
                self.dropped[TANK, side * tilt, 0] = self._turn(tank, side * tilt)
        self.puff_images = []
        for color in ((252, 250, 252), (255, 226, 196)):
            images = [sprites.create_puff(size, color) for size in PUFF_SIZES]
            self.puff_images.append([self._prepare(image) for image in images])
        size = round(300 * self.zoom)
        self.fire_glow = sprites.create_glow(size, (120, 66, 24))
        self.plasma_glow = sprites.create_glow(size, (30, 64, 120))

    def _load_sky(self) -> None:
        zoom, width = self.zoom, self.width
        height = self.height + round(DAY_TRAVEL * zoom)
        self.day = sprites.create_day_sky(width, height, zoom)
        height = self.height + round((SPACE_TRAVEL + LAST_TRAVEL) * zoom)
        self.space = sprites.create_space(width, height, zoom)
        self.ground = self._prepare(sprites.create_launch_pad())
        self.arm = self._prepare(sprites.create_arm())
        deck = sprites.create_deck(round(width / zoom) + 2, round(2 * DECK_HALF))
        self.deck = self._prepare(deck)
        size = width, round(560 * zoom), EARTH_RADIUS * zoom, round(EARTH_MARGIN * zoom)
        self.earth = compress(sprites.create_horizon(*size).convert_alpha())
        size = width, round(500 * zoom), EARTH_RADIUS * zoom, round(EARTH_MARGIN * zoom)
        self.night_earth = sprites.create_horizon(*size, sun=SUN_X).convert_alpha()
        compress(self.night_earth)
        self.sun_glow = sprites.create_glow(round(900 * zoom), (255, 146, 60), 2.6)
        self.sun_light = sprites.create_glow(round(330 * zoom), (255, 236, 200), 1.5)

    def _load_planets(self) -> None:
        zoom = self.zoom
        images = {
            MOON: sprites.create_planet(
                round(230 * zoom), sprites.paint_moon, AIR_COLORS[MOON], 0.012
            ),
            MARS: sprites.create_planet(
                round(150 * zoom), sprites.paint_mars, AIR_COLORS[MARS], 0.03
            ),
            JUPITER: sprites.create_planet(
                round(305 * zoom), sprites.paint_jupiter, AIR_COLORS[JUPITER], 0.015
            ),
            SATURN: sprites.create_saturn(round(150 * zoom)),
            COMET: scaled(sprites.create_comet(round(293 * zoom)), 3),
        }
        self.landmarks = {k: compress(i.convert_alpha()) for k, i in images.items()}

    def _load_things(self) -> None:
        zoom = self.zoom
        white, shade = (255, 255, 255), (200, 220, 248)
        self.clouds = [
            self._prepare(create_cloud(size, white, shade, seed))
            for size, seed in ((330, 1), (290, 5), (420, 3))
        ]
        self.gulls = [self._prepare(sprites.create_gull(wing)) for wing in (0, 1, 2, 1)]
        self.satellites = [
            [
                self._turn(sprites.create_satellite(variant, lamp), (-18, 14)[variant])
                for lamp in (False, True)
            ]
            for variant in (0, 1)
        ]
        self.astronauts = [
            pygame.transform.rotozoom(sprites.create_astronaut(wave), 8, 0.86 * zoom)
            for wave in (0, 1, 2, 1)
        ]
        self.astronauts = [compress(image) for image in self.astronauts]
        self.rocks = {}
        for variant in range(3):
            size = round(62 * (1 - 0.14 * variant) * zoom) + 1
            images = sprites.create_asteroids(size, variant, SPINS)
            for spin, image in zip(SPINS, images):
                image = image.convert_alpha()
                self.rocks[PEBBLE, variant, spin] = compress(scaled(image, 0.32))
                self.rocks[ASTEROID, variant, spin] = compress(image)
        self.star = self._prepare(sprites.create_gold_star(78))

    def _load_station(self) -> None:
        """Small in its window, then large at the end. Each part: dark, lit, center"""
        self.small_parts, self.large_parts = [], []
        for image, center in sprites.create_station_parts():
            small = scaled(image, HUD_SCALE * self.zoom).convert_alpha()
            dark = sprites.create_silhouette(small, (70, 88, 156))
            self.small_parts.append((compress(dark), compress(small), center))
            large = scaled(image, self.zoom).convert_alpha()
            dark = large.copy()
            dark.fill((74, 82, 128, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.large_parts.append((compress(dark), compress(large), center))
        self.panel = self._prepare(sprites.create_hud_panel(*HUD_SIZE))

    def place(self, x: float, y: float) -> Tuple[float, float]:
        return self.left + x * self.zoom, y * self.zoom

    @property
    def shuttle_position(self) -> Tuple[float, float]:
        return self.place(self.flight.x, self.flight.y)

    @property
    def station_y(self) -> float:
        """Arrives from the top"""
        return STATION_Y - 720 * (1 - ease(self.flight.finale_time / 2.6))

    @property
    def stage(self) -> int:
        flight = self.flight
        return (
            FULL if flight.has_boosters else WITH_TANK if flight.has_tank else ORBITER
        )

    def place_part(self, index: int) -> Tuple[float, float]:
        """Center of a part of the station"""
        if self.flight.finale:
            x, y = self.large_parts[index][2]
            return self.place(WIDTH / 2 + x, self.station_y + y)
        x, y = self.small_parts[index][2]
        return self.place(WIDTH / 2 + HUD_SCALE * x, HUD_Y + HUD_SCALE * (y + 12))

    # Animation

    def update(self, dt: float) -> None:
        flight = self.flight
        self.time += dt
        if flight.wobble > 0:
            target = 13 * math.sin(13 * self.time) * flight.wobble
            self.tilt += (target - self.tilt) * min(1.0, 16 * dt)
        else:
            target = min(max(flight.velocity_x * 0.05, -21.0), 21.0)
            self.tilt += (target - self.tilt) * min(1.0, 7 * dt)
        if flight.docked and flight.lit_points == flight.points:
            self.glow = min(1.0, self.glow + dt / 1.2)
        self._update_puffs(dt)
        self._update_streaks(dt)
        self.sparkles.update(dt)
        x, y = self.get_nozzle()
        if flight.in_space and random.random() < 26 * flight.boost * dt:
            self.sparkles.add(x, y + 50 * self.zoom, 110, 4)
        for star in self.flying_stars:
            star[2] += dt / 0.65
            if star[2] >= 1:
                target = self.place_part(star[3])
                for _ in range(5):
                    self.sparkles.add(*target, 130)
        self.flying_stars = [star for star in self.flying_stars if star[2] < 1]

    def get_nozzle(self, x: float = 0, y: float = NOZZLE) -> pygame.Vector2:
        offset = pygame.Vector2(x, y).rotate(self.tilt) * self.zoom
        return offset + self.shuttle_position

    def _update_puffs(self, dt: float) -> None:
        """Smoke: on the ground before the take-off, then a trail behind the boosters"""
        flight, zoom = self.flight, self.zoom
        rate = 54 * flight.power if not flight.in_space else 0
        for side in (-1, 1):
            if random.random() > rate * dt:
                continue
            x, y = self.get_nozzle(side * BOOSTER_NOZZLE[0], BOOSTER_NOZZLE[1])
            size = random.uniform(36, 70) * (0.5 + 0.6 * flight.power)
            if flight.altitude < 260:  # Spreads on the ground
                y = (START_Y + 158 + flight.altitude) * zoom
                speed = side * random.uniform(80, 420) * (0.3 + flight.power)
            else:
                y += random.uniform(50, 90) * zoom
                speed = side * random.uniform(0, 50)
            tint = random.random() < 0.35
            self.puffs.append([x, y, speed, size, 1.6, int(tint)])
        for puff in self.puffs:
            puff[0] += puff[2] * zoom * dt
            puff[1] += (flight.speed - 20) * zoom * dt
            puff[2] *= math.exp(-1.7 * dt)
            puff[3] += (44 if puff[4] > 0.6 else -105) * dt
            puff[4] -= dt
        self.puffs = [puff for puff in self.puffs if puff[4] > 0]

    def _update_streaks(self, dt: float) -> None:
        flight = self.flight
        speed = flight.speed * (1 + 1.5 * flight.boost) / HEIGHT
        for streak in self.streaks:
            streak[1] += speed * streak[2] * dt
            if streak[1] > 1.1:
                streak[0], streak[1] = random.random(), -0.1
        if flight.in_shower and not flight.finale and random.random() < 5 * dt:
            x = random.uniform(0.1, 1.4) * self.width
            self.meteors.append([x, -60 * self.zoom, random.uniform(0.6, 1.2)])
        for meteor in self.meteors:
            meteor[0] -= 560 * meteor[2] * self.zoom * dt
            meteor[1] += 760 * meteor[2] * self.zoom * dt
        self.meteors = [m for m in self.meteors if m[1] < self.height * 1.2]

    def add_flying_star(self) -> None:
        index = min(self.flight.lit_points, self.flight.points - 1)
        x, y = self.shuttle_position
        self.flying_stars.append([x, y - 110 * self.zoom, 0.0, index])

    # Drawing

    def draw(self) -> None:
        flight, screen = self.flight, self.screen
        self._draw_sky()
        for landmark in flight.landmarks:
            image = self.landmarks[landmark.kind]
            center = self.place(landmark.x, landmark.y)
            screen.blit(image, image.get_rect(center=center))
        self._draw_streaks()
        if flight.finale:
            self._draw_sunrise()
            self._draw_station()
        self._draw_puffs()
        things = sorted(flight.things, key=lambda t: (t.kind != PEBBLE, t.depth))
        for thing in things:
            if thing.kind != STAR:
                self._draw_thing(thing)
        for thing in things:  # Nothing hides them
            if thing.kind == STAR:
                self._draw_thing(thing)
        self._draw_shuttle()
        self.sparkles.draw(screen)

    def _draw_sky(self) -> None:
        """The day below the thick clouds, the space above them"""
        flight, screen, zoom = self.flight, self.screen, self.zoom
        border = min(max(round(flight.deck_y * zoom), 0), self.height)
        if border > 0:
            screen.set_clip((0, 0, self.width, border))
            shift = SPACE_TRAVEL * flight.journey
            shift += LAST_TRAVEL * ease(flight.finale_time / 5)
            top = SPACE_TRAVEL + LAST_TRAVEL - shift
            screen.blit(self.space, (0, -round(top * zoom)))
            fall = 640 * max(0.0, flight.journey / 0.24) ** 1.3
            top = (EARTH_Y - EARTH_MARGIN + fall) * zoom
            if top < self.height:
                screen.blit(self.earth, (0, round(top)))
        if border < self.height:
            screen.set_clip((0, border, self.width, self.height - border))
            shift = min(0.3 * flight.altitude, DAY_TRAVEL)
            screen.blit(self.day, (0, round((shift - DAY_TRAVEL) * zoom)))
        screen.set_clip(None)
        top = sprites.PAD_IMAGE_TOP + flight.altitude
        if top < HEIGHT:
            self._draw_ground(top)
        if abs(flight.deck_y - HEIGHT / 2) < HEIGHT / 2 + DECK_HALF:
            rect = self.deck.get_rect(center=(self.width / 2, flight.deck_y * zoom))
            screen.blit(self.deck, rect)

    def _draw_ground(self, top: float) -> None:
        flight, screen = self.flight, self.screen
        screen.blit(self.ground, (self.left, top * self.zoom))
        fall = flight.altitude
        retreat = 74 * ease((flight.power - 0.45) / 0.35)
        x, y = WIDTH / 2 + 80 + retreat, sprites.ARM_Y + fall
        screen.blit(self.arm, self.arm.get_rect(center=self.place(x, y)))
        # The lamps of the tower count the energy of the engine
        bottom, height = sprites.TOWER_BOTTOM, sprites.TOWER_BOTTOM - sprites.TOWER_TOP
        for index in range(NUM_LAMPS):
            y = bottom - height * (index + 0.5) / NUM_LAMPS + fall
            center = self.place(WIDTH / 2 + sprites.TOWER_X, y)
            lit = flight.power * NUM_LAMPS > index + 0.5
            pygame.draw.circle(screen, (92, 50, 56), center, 13 * self.zoom)
            color = (255, 224, 110) if lit else (150, 96, 90)
            pygame.draw.circle(screen, color, center, 9.5 * self.zoom)
            if lit:
                pygame.draw.circle(screen, (255, 252, 226), center, 5 * self.zoom)

    def _draw_streaks(self) -> None:
        """Small stars, which become lines with the speed"""
        flight = self.flight
        if not flight.in_space:
            return
        boost = max(0.0, (flight.speed - SPEED) / BOOST_SPEED)
        clouds = (flight.deck_y - DECK_HALF) / HEIGHT
        for x, y, depth in self.streaks:
            if y > clouds:
                continue
            color = mix((70, 84, 150), (210, 230, 255), depth)
            start = x * self.width, y * self.height
            length = (3 + 100 * boost * depth) * self.zoom
            width = max(1, round(3 * depth * self.zoom))
            end = start[0], start[1] - length
            pygame.draw.line(self.screen, color, start, end, width)
        direction = pygame.Vector2(560, -760).normalize()
        for x, y, size in self.meteors:
            head = pygame.Vector2(x, y)
            side = pygame.Vector2(direction.y, -direction.x) * 4 * size * self.zoom
            for length, color in ((170, (84, 110, 190)), (80, (214, 232, 255))):
                tail = head + direction * length * size * self.zoom
                points = (head + side, head - side, tail)
                pygame.draw.polygon(self.screen, color, points)
            image = create_twinkles(self.sparkles.size_of(3))[4]
            self.screen.blit(image, image.get_rect(center=head))

    def _get_image(self, thing: Thing) -> pygame.Surface:
        if thing.kind == STAR:
            return self.star
        if thing.kind == CLOUD:
            return self.clouds[thing.variant]
        if thing.kind == GULL:
            return self.gulls[int(thing.age * 6 + 1.7 * thing.variant) % 4]
        if thing.kind == SATELLITE:
            period = 0.3 if thing.met else 1.0
            return self.satellites[thing.variant][thing.age % period < period / 2]
        if thing.kind == ASTRONAUT:
            return self.astronauts[int(thing.age / 0.22) % 4]
        if thing.kind in (BOOSTER, TANK):
            step = PART_TILTS.step
            angle = min(round(abs(thing.angle) / step) * step, PART_TILTS[-1])
            angle = angle if thing.angle > 0 else -angle
            return self.dropped[thing.kind, angle, thing.variant]
        step = SPINS.step
        spin = round(thing.angle / step) * step % 360
        return self.rocks[thing.kind, thing.variant, spin]

    def _draw_thing(self, thing: Thing) -> None:
        image = self._get_image(thing)
        y = thing.y
        if thing.kind == ASTRONAUT:
            y += 12 * math.sin(1.7 * thing.age)
        elif thing.kind == STAR:
            y += 6 * math.sin(4 * self.time + 0.02 * thing.x)
        self.screen.blit(image, image.get_rect(center=self.place(thing.x, y)))

    def _draw_puffs(self) -> None:
        last = len(PUFF_SIZES) - 1
        for x, y, _, size, _, tint in self.puffs:
            index = int((size - PUFF_SIZES.start) / PUFF_SIZES.step)
            if index >= 0:
                image = self.puff_images[tint][min(index, last)]
                self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_shuttle(self) -> None:
        flight = self.flight
        x, y = self.shuttle_position
        if not flight.flying:  # The engine makes everything tremble
            x += random.uniform(-3, 3) * flight.power**2 * self.zoom
            y += random.uniform(-2, 2) * flight.power**2 * self.zoom
        power = 0.4 + 0.6 * flight.boost if flight.flying else 0.7 * flight.power
        power *= 1 - ease((flight.finale_time - 1) / (DOCKING_TIME - 1.5))
        if power > 0.03:
            glow = self.fire_glow if flight.has_boosters else self.plasma_glow
            center = self.get_nozzle(0, NOZZLE + 30)
            rect = glow.get_rect(center=center)
            self.screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
            if flight.has_boosters:
                for side in (-1, 1):
                    start = self.get_nozzle(side * BOOSTER_NOZZLE[0], BOOSTER_NOZZLE[1])
                    self._draw_flame(start, 1.15 * power, 1.0, FIRE)
            self._draw_flame(self.get_nozzle(), power, 1.1, PLASMA)
        tilt = min(TILTS, key=lambda tilt: abs(tilt - self.tilt))
        image = self.shuttles[self.stage, tilt]
        self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_flame(self, start, power: float, scale: float, colors) -> None:
        phase = start[0]
        flicker = 1 + 0.12 * math.sin(47 * self.time + phase)
        flicker += 0.08 * math.sin(31 * self.time)
        for color, size in zip(colors, (1.0, 0.7, 0.4)):
            length = (16 + 150 * power) * size * flicker
            half = (8 + 11 * power) * (0.35 + 0.65 * size) * scale
            points = []
            for step in range(13):  # Drop: round near the engine, then sharp
                ratio = step / 12
                width = half * math.sin(math.pi * ratio**0.5) * (1.1 - 0.3 * ratio)
                sway = 4 * power * ratio * math.sin(23 * self.time + 4 * ratio + phase)
                points.append((width, length * ratio - 5, sway))
            shape = [(w + s, y) for w, y, s in points]
            shape += [(s - w, y) for w, y, s in reversed(points)]
            turned = [
                start + pygame.Vector2(point).rotate(self.tilt) * self.zoom
                for point in shape
            ]
            pygame.draw.polygon(self.screen, color, turned)

    # Finale

    def _draw_sunrise(self) -> None:
        """The Earth comes back, then the sun rises behind it"""
        screen, zoom, moment = self.screen, self.zoom, self.flight.finale_time
        top = NIGHT_EARTH_Y + 420 * (1 - ease(moment / 3.2))
        x = (SUN_X - 0.5) * self.width / zoom
        edge = top + EARTH_RADIUS - math.sqrt(EARTH_RADIUS**2 - x * x)
        rise = ease((moment - 2.2) / 6)
        center = SUN_X * self.width, (edge + 60 - 105 * rise) * zoom
        if moment > 1:
            rect = self.sun_glow.get_rect(center=center)
            glow = self.sun_glow
            screen.blit(glow, rect, special_flags=pygame.BLEND_RGB_ADD)
            rect = self.sun_light.get_rect(center=center)
            screen.blit(self.sun_light, rect, special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.circle(screen, (255, 252, 236), center, 46 * zoom)
        screen.blit(self.night_earth, (0, round((top - EARTH_MARGIN) * zoom)))

    def _draw_station(self) -> None:
        lit = self.flight.lit_points
        for index in STATION_LAYERS:
            image = self.large_parts[index][index < lit]
            rect = image.get_rect(center=self.place_part(index))
            self.screen.blit(image, rect)
        if self.glow > 0:  # Lights all around
            for index in range(self.flight.points):
                size = 3 + round(3 * self.glow * abs(math.sin(2.1 * self.time + index)))
                image = create_twinkles(self.sparkles.size_of(size))[2]
                x, y = self.place_part(index)
                if index in (6, 7, 9, 10):  # Solar panels
                    y -= (60 + 7 * index) * self.zoom
                else:
                    x += (34 if index % 2 else -34) * self.zoom
                self.screen.blit(image, image.get_rect(center=(x, y)))
        arrival = ease((self.flight.finale_time - 3.4) / 2.5)
        if arrival > 0:
            image = self.astronauts[int(self.time / 0.22) % 4]
            x = WIDTH + 150 - 285 * arrival
            y = 745 + 12 * math.sin(1.7 * self.time)
            self.screen.blit(image, image.get_rect(center=self.place(x, y)))

    def draw_hud(self) -> None:
        """Progress: the station is built with the stars"""
        if not self.flight.finale:
            center = self.place(WIDTH / 2, HUD_Y)
            self.screen.blit(self.panel, self.panel.get_rect(center=center))
            lit = self.flight.lit_points
            for index in STATION_LAYERS:
                image = self.small_parts[index][index < lit]
                self.screen.blit(image, image.get_rect(center=self.place_part(index)))
            if lit < self.flight.points:  # The next one
                x, y = self.place_part(lit)
                radius = (5 + 2.5 * math.sin(6 * self.time)) * self.zoom
                pygame.draw.circle(self.screen, GOLD, (x, y), radius)
        for x, y, ratio, index in self.flying_stars:
            target = self.place_part(index)
            position = pygame.Vector2(x, y).lerp(target, ease(ratio))
            side = 1 if x < self.width / 2 else -1
            position.x -= side * 110 * self.zoom * math.sin(math.pi * ratio)
            self.screen.blit(self.star, self.star.get_rect(center=position))


class RocketScene(WorldScene):
    MUSIC = "music_rocket"
    HINT = ARMS_UP
    LOADING_COLOR = (14, 22, 74)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "whoosh",
        "bump",
        "land",
        "pop",
        "engine",
        *(f"chime_{index}" for index in range(CHIMES)),
    )

    def load(self) -> None:
        self.flight = Flight(self.duration, len(sprites.STATION_PARTS))
        self.view = RocketView(self.screen, self.flight)
        self.gift_time = 0.0
        self.engine_time = 0.0

    def play(self, dt: float, playing: bool) -> None:
        flight, motion = self.flight, self.motion
        arms = (motion.is_raised(LEFT) + motion.is_raised(RIGHT)) / 2
        side = 1.35 * motion.side + 0.5 * motion.lean
        for event in flight.update(dt, side, arms, playing or self.over):
            self._handle(event)
        if playing and not flight.flying:
            self._warm_up(dt, arms)
        if flight.finale_time > DOCKING_TIME - 2.2:
            self._finish_station(dt)
        self.view.update(dt)
        self.score = flight.collected
        if flight.done and not self.over:
            self.win(self.stars)

    def _warm_up(self, dt: float, arms: float) -> None:
        self.hint_time = max(self.hint_time, 0.5)
        self.engine_time -= dt
        if arms > 0 and self.engine_time <= 0:
            self.engine_time = 0.9
            play_sound("engine")

    def _finish_station(self, dt: float) -> None:
        """The missing stars are given"""
        self.gift_time += dt
        if self.gift_time > GIFT_INTERVAL:
            self.gift_time = 0.0
            if self.flight.give_point():
                index = self.flight.lit_points - 1
                play_sound(f"chime_{index % CHIMES}")
                self._add_sparkles(self.view.place_part(index), 7, 240)

    def _handle(self, event: str) -> None:
        zoom, view = self.zoom, self.view
        position = view.shuttle_position
        if event == STAR:
            play_sound(f"chime_{min(self.flight.combo, CHIMES) - 1}")
            view.add_flying_star()
            self.particles.burst(position, [GOLD, WHITE], 9, 380 * zoom, 8 * zoom, 0.45)
        elif event == POINT:
            play_sound("sparkle")
        elif event == TAKE_OFF:
            play_sound("whoosh")
            play_sound("engine")
            self.show_hint(MOVE_SIDE, 4.0)
        elif event == BOOST:
            play_sound("whoosh")
        elif event in (SHOWER, HINT):
            self.show_hint(ARMS_UP, 3.0)
            if event == SHOWER:
                play_sound("magic")
        elif event == SPACE_REACHED:
            play_sound("magic")
        elif event in (BOOSTER, TANK):
            play_sound("land")
            self._add_sparkles(position, 14, 300)
        elif event in (SATELLITE, ASTRONAUT):
            play_sound("pop")
        elif event == ASTEROID:
            play_sound("bump")
            self.particles.burst(position, ROCKS, 18, 420 * zoom, 9 * zoom, 0.6)
        elif event == FINALE:
            # Before the gifts
            ratio = self.flight.lit_points / self.flight.points
            self.stars = 3 if ratio > 0.6 else 2
            self.hint_time = 0.0
            play_sound("magic")
        elif event == DOCKED:
            play_sound("land")
            play_sound("magic")
            self._add_sparkles(view.get_nozzle(0, -116), 40, 460)

    def _add_sparkles(self, position, count: int, spread: float) -> None:
        for _ in range(count):
            self.view.sparkles.add(*position, spread)

    def draw_world(self) -> None:
        self.view.draw()

    def draw_hud(self) -> None:
        self.view.draw_hud()

    def autopilot(self, body: FakeBody) -> None:
        flight = self.flight
        stars = [t for t in flight.things if t.kind == STAR and t.y < flight.y - 30]
        if stars:
            star = max(stars, key=lambda thing: thing.y)
            body.side = min(max((star.x - WIDTH / 2) / MAX_X / 1.35, -1.0), 1.0)
        boost = not flight.flying or int(flight.time) % 9 < 4
        body.hands = UP if boost else DOWN

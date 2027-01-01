"""A round rocket goes up through the sky, then in space, and draws a constellation."""

import math
import random
from typing import List, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.rocket_world import (
    ALIEN,
    ASTEROID,
    BIRD,
    BOOST,
    CLOUD,
    FINALE,
    HINT,
    MAX_X,
    NUM_PLANETS,
    PLANET,
    POINT,
    SHOWER,
    SPACE_REACHED,
    SPEED,
    STAR,
    TAKE_OFF,
    WIDTH,
    Flight,
    Thing,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import rocket_sprites as sprites
from quatro.graphics.animation.rocket_sprites import (
    BLINK,
    CONSTELLATIONS,
    CYAN,
    HAPPY,
    NOZZLE,
    PINK,
    PLANETS,
    STAR_COLORS,
    WOW,
    YELLOW,
    Constellation,
)
from quatro.graphics.animation.unicorn_sprites import (
    WHITE,
    compress,
    create_cloud,
    create_star,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, create_twinkles, scaled
from quatro.sound.sound import play_sound

TRAVEL = 2700  # Pixels of sky seen during the game
TILTS = range(-24, 25, 6)  # degrees
SPINS = range(0, 360, 15)
PUFF_SIZES = range(20, 150, 10)
GROUND_Y = 500  # Of the top of its image, before the take-off
LENS_RADIUS = 122
LENS_Y, FINAL_Y = 148, 470  # Center of the constellation
LENS_SCALE, FINAL_SCALE = 92, 250  # Pixels
REVEAL_DURATION = 1.4  # seconds: the constellation leaves the lens
GIFT_INTERVAL = 0.13
CHIMES = 5
FIRE = [(255, 120, 60), (255, 206, 90), (255, 240, 200)]
ROCKS = [(172, 150, 206), (206, 160, 160), WHITE]


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


class RocketView:
    """Draws a Flight. Its lengths are multiplied by the zoom"""

    def __init__(self, screen: pygame.Surface, flight: Flight, shape: Constellation):
        self.screen = screen
        self.flight = flight
        self.shape = shape
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.left = self.width / 2 - WIDTH / 2 * self.zoom
        self.time = 0.0
        self.tilt = 0.0
        self.reveal = 0.0  # 0 = in the lens, 1 = in the whole sky
        self.glow = 0.0  # Of the animal
        self.awake = False
        self.puffs: List[list] = []
        self.flying_stars: List[list] = []
        self.sparkles = Sparkles(self.zoom)
        self.streaks = [
            [random.random(), random.random(), random.uniform(0.25, 1.0)]
            for _ in range(34)
        ]
        self.meteors: List[list] = []
        self._load()

    def _load(self) -> None:
        zoom = self.zoom
        self.travel = round(TRAVEL * zoom)
        self.sky = sprites.create_sky(self.width, self.height + self.travel, zoom)
        self.ground = compress(scaled(sprites.create_ground(), zoom))
        self.rockets = {}
        for mood in (HAPPY, WOW, BLINK):
            image = sprites.create_rocket(mood)
            for tilt in TILTS:
                turned = pygame.transform.rotozoom(image, -tilt, zoom)
                self.rockets[mood, tilt] = compress(turned)
        self.planets = [
            [compress(scaled(sprites.create_planet(p, h), zoom)) for h in (False, True)]
            for p in PLANETS
        ]
        self.aliens = [compress(scaled(sprites.create_alien(i), zoom)) for i in (0, 1)]
        self.birds = []
        for wing in (0, 1, 2, 1):
            bird = scaled(sprites.create_bird(wing), zoom)
            both = pygame.transform.flip(bird, True, False), bird
            self.birds.append([compress(image) for image in both])
        self.asteroids = {}
        for variant in (0, 1):
            for dizzy in (False, True):
                image = sprites.create_asteroid(variant, dizzy)
                for spin in SPINS:
                    turned = pygame.transform.rotozoom(image, -spin, zoom)
                    self.asteroids[variant, dizzy, spin] = compress(turned)
        white, shade = (255, 255, 255), (206, 224, 250)
        self.clouds = [
            compress(scaled(create_cloud(size, white, shade, seed, face), zoom))
            for size, seed, face in ((330, 1, False), (290, 5, True), (400, 3, False))
        ]
        self.stars = [
            compress(scaled(create_star(84, color), zoom)) for color in STAR_COLORS
        ]
        self.puff_images = []
        for color in ((255, 250, 250), (255, 220, 190)):
            images = [sprites.create_puff(size, color) for size in PUFF_SIZES]
            self.puff_images.append([compress(scaled(image, zoom)) for image in images])
        self.lens = compress(scaled(sprites.create_lens(LENS_RADIUS), zoom))
        self.animals = [
            sprites.create_animal(self.shape, FINAL_SCALE, awake)
            for awake in (False, True)
        ]
        self.animals = [scaled(image, zoom).convert_alpha() for image in self.animals]

    def place(self, x: float, y: float) -> Tuple[float, float]:
        return self.left + x * self.zoom, y * self.zoom

    @property
    def rocket_position(self) -> Tuple[float, float]:
        return self.place(self.flight.x, self.flight.y)

    def place_point(self, index: int) -> Tuple[float, float]:
        """Of the constellation"""
        x, y = self.shape.points[index]
        ratio = ease(self.reveal)
        scale = LENS_SCALE + (FINAL_SCALE - LENS_SCALE) * ratio
        center = LENS_Y + (FINAL_Y - LENS_Y) * ratio
        center += 9 * math.sin(1.6 * self.time) * ratio
        return self.place(WIDTH / 2 + x * scale, center + (y + 0.1) * scale)

    # Animation

    def update(self, dt: float) -> None:
        flight = self.flight
        self.time += dt
        if flight.wobble > 0:
            target = 24 * math.sin(16 * self.time) * flight.wobble
            self.tilt += (target - self.tilt) * min(1.0, 20 * dt)
        else:
            target = min(max(flight.velocity_x * 0.055, -24.0), 24.0)
            self.tilt += (target - self.tilt) * min(1.0, 8 * dt)
        if flight.finale:
            self.reveal = min(1.0, self.reveal + dt / REVEAL_DURATION)
            if flight.lit_points == flight.points and self.reveal == 1.0:
                self.glow = min(1.0, self.glow + dt / 0.9)
        self._update_puffs(dt)
        self._update_streaks(dt)
        self.sparkles.update(dt)
        x, y = self.get_nozzle()
        if flight.flying and random.random() < (14 + 40 * flight.boost) * dt:
            self.sparkles.add(x, y + 50 * self.zoom, 150)
        for star in self.flying_stars:
            star[2] += dt / 0.65
            if star[2] >= 1:
                target = self.place_point(star[4])
                for _ in range(5):
                    self.sparkles.add(*target, 130)
        self.flying_stars = [star for star in self.flying_stars if star[2] < 1]

    def get_nozzle(self) -> pygame.Vector2:
        offset = pygame.Vector2(0, NOZZLE).rotate(self.tilt) * self.zoom
        return offset + self.rocket_position

    def _update_puffs(self, dt: float) -> None:
        """Smoke: on the ground before the take-off, then behind the rocket for a while"""
        flight = self.flight
        rate = 46 * flight.power if flight.altitude < 1100 else 0
        if random.random() < rate * dt:
            x, y = self.get_nozzle()
            side = random.choice((-1, 1))
            if not flight.flying:
                y += 26 * self.zoom
            speed = side * random.uniform(60, 330) * (0.4 + flight.power)
            size = random.uniform(40, 80) * (0.5 + 0.6 * flight.power)
            self.puffs.append([x, y, speed, size, 1.5, random.randrange(2)])
        for puff in self.puffs:
            puff[0] += puff[2] * self.zoom * dt
            puff[1] += (flight.speed - 24) * self.zoom * dt
            puff[2] *= math.exp(-2.0 * dt)
            puff[3] += (30 if puff[4] > 0.6 else -95) * dt
            puff[4] -= dt
        self.puffs = [puff for puff in self.puffs if puff[4] > 0]

    def _update_streaks(self, dt: float) -> None:
        speed = self.flight.speed / 1280
        for streak in self.streaks:
            streak[1] += speed * streak[2] * dt
            if streak[1] > 1.1:
                streak[0], streak[1] = random.random(), -0.1
        if self.flight.in_shower and random.random() < 7 * dt:
            x = random.uniform(-0.1, 1.2) * self.width
            color = random.choice(STAR_COLORS)
            self.meteors.append([x, -60 * self.zoom, random.uniform(0.8, 1.4), color])
        for meteor in self.meteors:
            meteor[0] -= 340 * meteor[2] * self.zoom * dt
            meteor[1] += 900 * meteor[2] * self.zoom * dt
        self.meteors = [m for m in self.meteors if m[1] < self.height * 1.2]

    def add_flying_star(self, variant: int) -> None:
        index = min(self.flight.lit_points, self.flight.points - 1)
        x, y = self.rocket_position
        self.flying_stars.append([x, y - 140 * self.zoom, 0.0, variant, index])

    # Drawing

    def draw(self) -> None:
        flight, screen = self.flight, self.screen
        ratio = flight.progress
        screen.blit(self.sky, (0, round((ratio - 1) * self.travel)))
        self._draw_streaks()
        top = (GROUND_Y + flight.altitude) * self.zoom
        if top < self.height:
            screen.blit(self.ground, (self.left, top))
        for thing in sorted(flight.things, key=lambda thing: thing.depth):
            self._draw_thing(thing)
        if self.reveal > 0:
            self._draw_constellation()
        self._draw_puffs()
        self._draw_rocket()
        self.sparkles.draw(screen)
        if flight.finale:
            self._draw_friends()

    def _draw_streaks(self) -> None:
        """Small stars, which become lines with the speed"""
        flight = self.flight
        light = min(max((flight.progress - 0.2) / 0.15, 0.0), 1.0)
        boost = max(0.0, flight.speed / SPEED - 1)
        colors = (WHITE, CYAN, PINK) if light > 0.5 else ((224, 240, 255),) * 3
        for index, (x, y, depth) in enumerate(self.streaks):
            if index > len(self.streaks) * max(light, 0.7 * boost):
                break
            color = mix((120, 150, 240), colors[index % 3], depth)
            start = x * self.width, y * self.height
            length = (3 + 130 * boost * depth) * self.zoom
            width = max(1, round(4 * depth * self.zoom))
            end = start[0], start[1] - length
            pygame.draw.line(self.screen, color, start, end, width)
        for x, y, size, color in self.meteors:
            length = 190 * size * self.zoom
            head = pygame.Vector2(x, y)
            direction = pygame.Vector2(340, -900).normalize()
            side = pygame.Vector2(direction.y, -direction.x) * 8 * size * self.zoom
            tail = head + direction * length
            pygame.draw.polygon(
                self.screen,
                mix((70, 50, 160), color, 0.6),
                (head + side, head - side, tail),
            )
            middle = head + direction * length * 0.5
            points = (head + side / 2, head - side / 2, middle)
            pygame.draw.polygon(self.screen, mix(color, WHITE, 0.6), points)
            image = create_twinkles(self.sparkles.size_of(5))[2]
            self.screen.blit(image, image.get_rect(center=head))

    def _get_image(self, thing: Thing) -> pygame.Surface:
        if thing.kind == STAR:
            return self.stars[thing.variant]
        if thing.kind == CLOUD:
            return self.clouds[thing.variant]
        if thing.kind == PLANET:
            return self.planets[thing.variant][thing.happy > 0]
        if thing.kind == ALIEN:
            period = 0.22 if thing.happy > 0 else 0.5
            return self.aliens[int(self.time / period) % 2]
        if thing.kind == BIRD:
            return self.birds[int(self.time * 9) % 4][thing.velocity > 0]
        step = SPINS.step
        spin = round(thing.age * thing.spin / step) * step % 360
        return self.asteroids[thing.variant, thing.happy > 0, spin]

    def _draw_thing(self, thing: Thing) -> None:
        image = self._get_image(thing)
        y = thing.y
        if thing.kind in (ALIEN, BIRD):
            y += 16 * math.sin(3 * thing.age)
        elif thing.kind == STAR:
            y += 7 * math.sin(5 * thing.age + thing.variant)
        elif thing.kind == PLANET and thing.happy > 0:
            y -= 12 * abs(math.sin(7 * self.time))
        self.screen.blit(image, image.get_rect(center=self.place(thing.x, y)))

    def _draw_puffs(self) -> None:
        sizes = len(PUFF_SIZES)
        for x, y, _, size, _, tint in self.puffs:
            index = int((size - PUFF_SIZES.start) / PUFF_SIZES.step)
            if index >= 0:
                image = self.puff_images[tint][min(index, sizes - 1)]
                self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_rocket(self) -> None:
        flight = self.flight
        x, y = self.rocket_position
        if not flight.flying:  # The engine makes everything tremble
            x += random.uniform(-5, 5) * flight.power**2 * self.zoom
            y += random.uniform(-3, 3) * flight.power**2 * self.zoom
        self._draw_flame()
        mood = HAPPY
        if (
            flight.wobble > 0
            or flight.boost > 0.6
            or flight.power > 0.6 > flight.altitude
        ):
            mood = WOW
        elif self.time % 3.1 < 0.16 or flight.finale:
            mood = BLINK
        tilt = min(TILTS, key=lambda tilt: abs(tilt - self.tilt))
        image = self.rockets[mood, tilt]
        self.screen.blit(image, image.get_rect(center=(x, y)))

    def _draw_flame(self) -> None:
        flight = self.flight
        power = 0.45 + 0.75 * flight.boost if flight.flying else 0.85 * flight.power
        if power < 0.04:
            return
        start = self.get_nozzle()
        flicker = 1 + 0.13 * math.sin(47 * self.time) + 0.08 * math.sin(31 * self.time)
        boosting = flight.boost > 0.3
        colors = (PINK if boosting else FIRE[0]), FIRE[1], FIRE[2]
        for color, size in zip(colors, (1.0, 0.68, 0.36)):
            length = (34 + 190 * power) * size * flicker
            half = (17 + 24 * power) * (0.35 + 0.65 * size)
            points = []
            for step in range(13):  # Drop: round near the rocket, then sharp
                ratio = step / 12
                width = half * math.sin(math.pi * ratio**0.55) * (1 - 0.25 * ratio)
                sway = 7 * power * ratio * math.sin(23 * self.time + 4 * ratio)
                points.append((width, length * ratio - 8, sway))
            shape = [(w + s, y) for w, y, s in points]
            shape += [(s - w, y) for w, y, s in reversed(points)]
            turned = [
                start + pygame.Vector2(point).rotate(self.tilt) * self.zoom
                for point in shape
            ]
            pygame.draw.polygon(self.screen, color, turned)

    def _draw_friends(self) -> None:
        """At the end, everybody looks at the constellation"""
        ratio = ease(self.reveal)
        for index, (side, y) in enumerate(((-1, 1130), (1, 1150))):
            image = self.planets[(index * 2 + 1) % NUM_PLANETS][1]
            x = WIDTH / 2 + side * (250 + 300 * (1 - ratio))
            jump = 22 * abs(math.sin(4 * self.time + index)) * self.glow
            rect = image.get_rect(center=self.place(x, y - jump))
            self.screen.blit(image, rect)
        image = self.aliens[int(self.time / 0.25) % 2]
        x = WIDTH / 2 + 235 * math.sin(0.9 * self.time)
        y = 1000 - 330 * (1 - ratio) - 240 * (1 - ratio) + 14 * math.sin(3 * self.time)
        if self.glow > 0:
            y = 790 + 14 * math.sin(3 * self.time)
            x = WIDTH / 2 + 620 - 385 * ease(self.glow)
            self.screen.blit(image, image.get_rect(center=self.place(x, y)))

    def draw_hud(self) -> None:
        """Progress: the constellation in its lens"""
        if self.reveal == 0:
            center = self.place(WIDTH / 2, LENS_Y)
            self.screen.blit(self.lens, self.lens.get_rect(center=center))
            self._draw_constellation()
        for x, y, ratio, variant, index in self.flying_stars:
            target = self.place_point(index)
            position = pygame.Vector2(x, y).lerp(target, ease(ratio))
            side = 1 if x < self.width / 2 else -1
            position.x -= side * 110 * self.zoom * math.sin(math.pi * ratio)
            image = self.stars[variant]
            self.screen.blit(image, image.get_rect(center=position))

    def _draw_constellation(self) -> None:
        lit = self.flight.lit_points
        points = [self.place_point(index) for index in range(self.flight.points)]
        count = len(self.shape.outline)
        zoom = self.zoom * (1 + 1.2 * ease(self.reveal))
        if self.glow > 0:
            self._draw_animal()
        color = mix((110, 130, 255), self.shape.color, self.glow)
        outline = points[:count]
        for index, (start, end) in enumerate(zip(outline, outline[1:] + outline[:1])):
            following = (index + 1) % count
            if index < lit and following < lit:
                pygame.draw.line(self.screen, color, start, end, round(7 * zoom) or 1)
                pygame.draw.line(self.screen, WHITE, start, end, round(3 * zoom) or 1)
        for index, point in enumerate(points):
            if index >= count and self.glow > 0.5:
                continue  # Real eyes
            if index < lit:
                size = 5 if self.reveal == 0 else 6
                size -= (int(3 * self.time) + index) % 4 == 0
                image = create_twinkles(self.sparkles.size_of(size))[2]
                self.screen.blit(image, image.get_rect(center=point))
                pygame.draw.circle(self.screen, (255, 250, 220), point, 4 * zoom)
            else:
                pulse = 2.5 * math.sin(7 * self.time) if index == lit else 0
                color_ = YELLOW if index == lit else (130, 136, 214)
                radius = (4.5 if index == lit else 4) + max(pulse, 0)
                pygame.draw.circle(self.screen, color_, point, radius * zoom)

    def _draw_animal(self) -> None:
        awake = self.awake and self.time % 2.6 > 0.14
        image = self.animals[awake]
        image.set_alpha(int(255 * self.glow))
        y = FINAL_Y + 0.1 * FINAL_SCALE + 9 * math.sin(1.6 * self.time)
        self.screen.blit(image, image.get_rect(center=self.place(WIDTH / 2, y)))


class RocketScene(WorldScene):
    MUSIC = "music_rocket"
    HINT = ARMS_UP
    LOADING_COLOR = (34, 34, 140)
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "whoosh",
        "boing",
        "pop",
        "engine",
        *(f"chime_{index}" for index in range(CHIMES)),
    )

    def load(self) -> None:
        shape = random.choice(CONSTELLATIONS)
        self.flight = Flight(self.duration, len(shape.points))
        self.view = RocketView(self.screen, self.flight, shape)
        self.gift_time = 0.0
        self.engine_time = 0.0

    def play(self, dt: float, playing: bool) -> None:
        flight, motion = self.flight, self.motion
        arms = (motion.is_raised(LEFT) + motion.is_raised(RIGHT)) / 2
        side = 1.35 * motion.side + 0.5 * motion.lean
        variant = flight.collected % len(STAR_COLORS)
        for event in flight.update(dt, side, arms, playing or self.over):
            self._handle(event, variant)
        if playing and not flight.flying:
            self._warm_up(dt, arms)
        if flight.finale:
            self._light_constellation(dt)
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

    def _light_constellation(self, dt: float) -> None:
        """The missing stars are given, then the animal wakes up"""
        view = self.view
        self.gift_time += dt
        if self.gift_time > GIFT_INTERVAL and view.reveal > 0.5:
            self.gift_time = 0.0
            if self.flight.give_point():
                index = self.flight.lit_points - 1
                play_sound(f"chime_{index % CHIMES}")
                position = view.place_point(index)
                self.particles.burst(position, STAR_COLORS, 8, 260 * self.zoom, 6, 0.5)
        if view.glow == 1.0 and not view.awake:
            view.awake = True
            play_sound("magic")
            for index in range(self.flight.points):
                for _ in range(4):
                    view.sparkles.add(*view.place_point(index), 420)

    def _handle(self, event: str, variant: int) -> None:
        zoom = self.zoom
        position = self.view.rocket_position
        if event == STAR:
            play_sound(f"chime_{min(self.flight.combo, CHIMES) - 1}")
            self.view.add_flying_star(variant)
            color = STAR_COLORS[variant]
            self.particles.burst(
                position, [color, WHITE], 9, 380 * zoom, 8 * zoom, 0.45
            )
        elif event == POINT:
            play_sound("sparkle")
        elif event == TAKE_OFF:
            play_sound("whoosh")
            play_sound("engine")
            nozzle = self.view.get_nozzle()
            self.particles.burst(nozzle, FIRE, 60, 900 * zoom, 15 * zoom, 0.9)
            self.show_hint(MOVE_SIDE, 4.0)
        elif event == BOOST:
            play_sound("whoosh")
        elif event in (SHOWER, HINT):
            self.show_hint(ARMS_UP, 3.0)
            if event == SHOWER:
                play_sound("magic")
        elif event == SPACE_REACHED:
            play_sound("magic")
            self._add_sparkles(position)
        elif event in (PLANET, ALIEN, BIRD):
            play_sound("pop")
        elif event == ASTEROID:
            play_sound("boing")
            self.particles.burst(position, ROCKS, 26, 620 * zoom, 12 * zoom, 0.7)
        elif event == FINALE:
            # Before the gifts
            ratio = self.flight.lit_points / self.flight.points
            self.stars = 3 if ratio > 0.6 else 2
            self.hint_time = 0.0
            play_sound("magic")
            self._add_sparkles(self.view.place(WIDTH / 2, LENS_Y))

    def _add_sparkles(self, position) -> None:
        for _ in range(34):
            self.view.sparkles.add(*position, 480)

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

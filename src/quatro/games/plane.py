"""A little biplane flies over the fields, the sea and the mountains, until the evening."""

import math
import random
from bisect import bisect_left
from functools import lru_cache
from typing import List

import pygame

from quatro.control.camera.fake import FakeBody
from quatro.games.plane_world import (
    CRUISE_Y,
    DIVE,
    GIANT,
    LANDED,
    LOW_Y,
    MAX_X,
    RING,
    RING_RADIUS,
    SHOW,
    SPEED,
    STAR,
    Flight,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import plane_sprites as sprites
from quatro.graphics.animation.plane_land import (
    DAY,
    DUSK,
    HAZES,
    SUNSET,
    TINTS,
    PlaneLand,
    get_mood,
    get_sky_mood,
)
from quatro.graphics.animation.plane_sprites import RAINBOW
from quatro.graphics.flight_view import Billboard, FlightView, fog_amount
from quatro.graphics.pictograms import DIVE as DIVE_HINT
from quatro.graphics.pictograms import PLANE
from quatro.graphics.sparkles import Sparkles
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached, remember

CAMERA_BACK, CAMERA_UP = 90.0, 56.0  # From the camera to the plane
HORIZON = 0.335  # Relative to the height of the screen
BANK_STEP, BANK_STEPS = 4, 9  # degrees: one image for each step
CAMERA_ROLL, CAMERA_YAW = 0.12, 0.07  # radians
LOW = 45.0  # Under this height, the plane raises dust or water
PUFF_INTERVAL = 1 / 26  # seconds
MILL_FRAMES = 4
GIANT_RADIUS = 72.0
WIND_LINES = 22
SMOKE = (255, 255, 255)
GOLD = [(255, 236, 130), (255, 206, 60), (255, 255, 255)]
MELODY = tuple(f"chime_{index}" for index in range(5))
FORMATION = ((-44, 46), (44, 46), (-80, 108), (80, 108))  # Friends: x, z
FRIEND_COLORS = (RAINBOW[4], RAINBOW[2], RAINBOW[3], RAINBOW[5])
SIZES = {  # Width in world units, and distance at which the sprites disappear
    "tree": (15, 70),
    "grove": (34, 70),
    "pines": (30, 70),
    "palm": (20, 70),
    "house": (23, 70),
    "church": (30, 80),
    "windmill": (38, 80),
    "lighthouse": (26, 80),
    "boat": (21, 70),
    "balloon": (62, 125),
    "hangar": (52, 60),
    "tower": (26, 60),
    "lamp": (11, 40),
    "flag": (9, 40),
    "cloud": (130, 150),
}


@lru_cache(maxsize=40)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    return pygame.transform.rotozoom(image, angle, 1.0)


class Firework:
    """Colored sparks falling slowly"""

    DURATION = 1.5

    def __init__(self, x: float, y: float, size: float):
        self.x, self.y, self.size, self.age = x, y, size, 0.0
        self.color = random.choice(RAINBOW)
        self.sparks = [
            (random.uniform(0, 2 * math.pi), random.choice((0.5, 0.75, 1.0, 1.0)))
            for _ in range(34)
        ]

    def draw(self, screen: pygame.Surface) -> None:
        ratio = self.age / self.DURATION
        far = self.size * (1 - (1 - ratio) ** 3)
        fall = 0.35 * self.size * ratio * ratio
        color = sprites.mix(self.color, (255, 255, 255), max(0.0, 0.8 - 2 * ratio))
        width = max(1, round(0.035 * self.size * (1 - ratio)))
        for angle, speed in self.sparks:
            dx, dy = math.cos(angle) * speed, math.sin(angle) * speed
            end = self.x + dx * far, self.y + dy * far + fall
            start = self.x + dx * far * 0.86, self.y + dy * far * 0.86 + fall * 0.8
            pygame.draw.line(screen, color, start, end, width)
            pygame.draw.circle(screen, color, end, width)


class Friend:
    """Another plane of the air show. Its place is relative to the plane"""

    def __init__(self, index: int):
        self.index = index
        self.x, self.ahead = FORMATION[index]
        self.age = -0.35 * (index // 2)
        self.leaving = 0.0
        self.trail: List[tuple] = []

    def place(self, time: float):
        """x, y, z, bank (degrees)"""
        side = 1 if self.x > 0 else -1
        coming = 1 - ease(self.age / 2.6)
        weave = math.sin(1.7 * time + 1.4 * self.index)
        x = self.x + side * (190 * coming + 75 * self.leaving**2) + 5 * weave
        y = 4 * math.sin(1.3 * time + self.index) + 26 * self.leaving**2 + 16 * coming
        ahead = self.ahead - (self.ahead + 130) * coming + 60 * self.leaving**2
        bank = side * (26 * min(self.leaving, 1.2) - 24 * math.sin(math.pi * coming))
        return x, y, ahead, bank + 9 * math.cos(1.7 * time + 1.4 * self.index)


class PlaneScene(WorldScene):
    MUSIC = "music_plane"
    HINT = PLANE
    SOUNDS = (
        "shimmer_win",
        "whoosh",
        "magic",
        "sparkle",
        "pop",
        "land",
        *MELODY,
    )
    LOADING_COLOR = (120, 190, 246)

    def load(self) -> None:
        self.flight = Flight(self.duration)
        length, zoom = self.flight.length, self.zoom
        name = f"PlaneLand-{length:.0f}-{zoom}"
        self.land = cached(name, lambda: PlaneLand(length, zoom))
        self.view = FlightView(self.screen, self.land.ground, self.land.sky)
        self.scale = self.view.focal / CAMERA_BACK
        remember(self, self._load_planes, zoom)
        remember(self, self._load_sprites, zoom)
        self.sparkles = Sparkles(self.zoom)
        self.trail: List[tuple] = []  # x, y, z, number of colors
        self.puff_time = 0.0
        self.colors = 0  # Of the smoke: one more after each ring
        self.friends: List[Friend] = []
        self.fireworks: List[Firework] = []
        self.firework_time = 0.0
        self.notes = 0
        self.looping = 0.0  # Remaining time
        self.heading, self.mood = 0.0, DAY
        self.altitude = self.flight.y  # Of the camera: a bit late
        self.wake: List[tuple] = []  # x, z: spray raised by the plane
        self.was_diving = False
        self.wind = [random.random() for _ in range(WIND_LINES)]
        self.move_camera()

    def _load_planes(self) -> None:
        self.planes = {}
        for step in range(BANK_STEPS + 1):
            angle = step * BANK_STEP
            image = sprites.create_biplane(0, self.scale, angle, 0, 0.25 * angle)
            self.planes[step] = image
            self.planes[-step] = pygame.transform.flip(image, True, False)
        self.others = []
        width, scale = 38.0, 4.2 * self.zoom
        for livery in range(1, 5):
            images = [sprites.create_biplane(livery, scale, b) for b in (0, 16)]
            images.append(pygame.transform.flip(images[1], True, False))
            self.others.append(
                [Billboard(i, width, HAZES[SUNSET], (0.5, 0.5)) for i in images]
            )

    def _load_sprites(self) -> None:
        self.sprites = {}

        def prepare(name: str, create, moods=(DAY, SUNSET, DUSK), soft=False):
            """create: image, or function called with True in the evening"""
            kind = name.rstrip("0123456789")
            width, nearest = SIZES[kind]
            for mood in moods:
                image = create(mood == DUSK) if callable(create) else create
                if mood != DAY and kind != "lamp":
                    image = sprites.tinted(image, TINTS[mood])
                anchor = (
                    (0.5, 0.5) if kind in ("balloon", "cloud", "lamp") else (0.5, 1)
                )
                sprite = Billboard(image, width, HAZES[mood], anchor, soft)
                # The largest sizes are prepared when they are needed
                sprite.preload(self.view.focal, nearest if width < 50 else 2 * nearest)
                self.sprites[f"{name}{mood}"] = sprite

        prepare("tree", sprites.create_tree())
        prepare("grove", sprites.create_grove())
        prepare("pines", sprites.create_pines())
        prepare("palm", sprites.create_palm(), (DAY,))
        prepare("house", sprites.create_house)
        prepare("church", sprites.create_church, (DAY,))
        for frame in range(MILL_FRAMES):
            image = sprites.create_windmill(90 * frame / MILL_FRAMES)
            prepare(f"windmill{frame}", image, (DAY,))
        prepare("lighthouse", sprites.create_lighthouse(), (DAY, SUNSET))
        prepare("boat", sprites.create_boat(), (DAY, SUNSET))
        for color in range(3):
            moods = (DAY, SUNSET) if color == 0 else (DAY,)
            prepare(f"balloon{color}", sprites.create_balloon(color), moods)
        prepare("hangar", sprites.create_hangar, (DUSK,))
        prepare("tower", sprites.create_tower(), (DUSK,))
        prepare("lamp", sprites.create_lamp(), (DUSK,), soft=True)
        prepare("flag", sprites.create_flag(sprites.RED), (DUSK,))
        prepare("cloud0", sprites.create_cloud(1), soft=True)
        prepare("cloud1", sprites.create_cloud(2), (DAY,), soft=True)
        haze = HAZES[DAY]
        middle = (0.5, 0.5)
        size = 2.15 * RING_RADIUS
        self.rings = [
            Billboard(sprites.create_ring(c), size, haze, middle) for c in RAINBOW
        ]
        self.star = Billboard(sprites.create_star(), 7.5, haze, middle)
        for sprite in (*self.rings, self.star):
            sprite.preload(self.view.focal, 85)
        self.puffs = {}
        for color in (SMOKE, *RAINBOW):
            image = sprites.create_puff(color)
            self.puffs[color] = Billboard(image, 1.0, HAZES[SUNSET], middle, True)

    def play(self, dt: float, playing: bool) -> None:
        motion, flight = self.motion, self.flight
        steering = motion.bank + 0.35 * motion.side + 0.15 * motion.lean
        for event, item in flight.update(
            dt, steering, motion.spread, playing, motion.dive
        ):
            self._react(event, item)
        limit = 0.3 if self.was_diving else 0.6
        diving = flight.diving > limit
        if diving and not self.was_diving:
            play_sound("whoosh")
        self.was_diving = diving
        self.looping = max(0.0, self.looping - dt)
        self.move_camera(dt)
        self._forget_scenery()
        self._blow_smoke(dt)
        self._move_friends(dt)
        self._launch_fireworks(dt)
        self.sparkles.update(dt)
        if playing and flight.landing == 0:
            self._help()
        if flight.landed and playing:
            self.win(3 if flight.passed >= 0.5 * flight.total else 2)

    def _help(self) -> None:
        flight = self.flight
        ring = flight.rings[0] if flight.rings else None
        ahead = ring.position - flight.position if ring else 0.0
        if ring and ring.low and ahead < 2.6 * SPEED:
            if ahead > 0.6 * SPEED and flight.diving < 0.4:
                self.show_hint(DIVE_HINT, 0.3)
        elif flight.lift < 0.45:  # Or the arms have been down for a while
            self.show_hint(PLANE, 0.4)

    def move_camera(self, dt: float = 0.0) -> None:
        flight, view = self.flight, self.view
        bank = flight.bank
        self.heading += 0.05 * bank * dt
        yaw = CAMERA_YAW * bank
        x = 0.58 * flight.x - 0.5 * CAMERA_BACK * math.sin(yaw)
        target = flight.y
        if flight.landing == 0:
            self.altitude += (target - self.altitude) * min(1.0, dt / 0.25)
        else:
            self.altitude += (target - self.altitude) * max(
                min(1.0, dt / 0.25), flight.landing
            )
        y = self.altitude + CAMERA_UP
        bump = 0.6 * math.sin(1.1 * self.time)
        # Looks at the ground during a dive
        view.horizon = (HORIZON + 0.085 * flight.pitch) * self.height
        z = flight.position - CAMERA_BACK
        view.look(x, y + bump, z, yaw, -CAMERA_ROLL * bank)
        view.heading = yaw + self.heading
        view.sky.set_mood(get_sky_mood(flight.progress))

    @property
    def plane_place(self):
        flight = self.flight
        wave = 0.7 * math.sin(2.3 * self.time) * (1 - flight.landing)
        return flight.x, flight.y + wave, flight.position

    def _react(self, event: str, item) -> None:
        zoom = self.zoom
        position = self.view.project(*self.plane_place)
        if position is None:
            return
        x, y, _ = position
        if event == STAR:
            self.notes = (self.notes + 1) % len(MELODY)
            play_sound(MELODY[self.notes])
            self.particles.burst((x, y), GOLD, 8, 360 * zoom, 7 * zoom, 0.5)
        elif event == RING:
            self.colors = min(self.colors + 1, len(RAINBOW))
            play_sound("sparkle")
            play_sound("whoosh")
            color = RAINBOW[item.color]
            self._celebrate(x, y, [color, (255, 255, 255)], 150 * zoom)
        elif event == GIANT:
            self.colors = len(RAINBOW)
            self.looping = 1.1
            play_sound("magic")
            self._celebrate(x, y, list(RAINBOW), GIANT_RADIUS * self.scale)
            for friend in self.friends:
                friend.leaving = 0.01
        elif event == SHOW:
            play_sound("magic")
            self.friends = [Friend(index) for index in range(len(FORMATION))]
        elif event == LANDED:
            play_sound("land")
            dust = [(226, 214, 236), (190, 178, 210)]
            for side in (-40, 40):
                wheel = x + side * zoom, y + 40 * zoom
                self.particles.burst(wheel, dust, 14, 260 * zoom, 12 * zoom, 0.6)

    def _celebrate(self, x, y, colors, radius: float) -> None:
        """Burst along the ring"""
        for step in range(18):
            direction = pygame.Vector2(radius, 0).rotate(20 * step)
            place = x + direction.x, y + direction.y
            self.sparkles.add(*place, 260)
            zoom = self.zoom
            self.particles.burst(place, colors, 2, 240 * zoom, 9 * zoom, 0.7)

    def _blow_smoke(self, dt: float) -> None:
        flight = self.flight
        self.puff_time += dt
        while self.puff_time > PUFF_INTERVAL:
            self.puff_time -= PUFF_INTERVAL
            x, y, z = self.plane_place
            if flight.landing < 0.9:
                behind = z - 11 - self.puff_time * flight.speed
                self.trail.append((x, y + 1, behind, self.colors))
            for friend in self.friends:
                fx, fy, ahead, _ = friend.place(self.time)
                if friend.age > 0:
                    place = fx, self._friends_y + fy, z + ahead - 11
                    friend.trail.append(place)
            if flight.y < CRUISE_Y - DIVE + LOW and flight.landing == 0:
                self.wake.append((x, z - 6))
        limit = self.view.z + 12
        self.wake = [puff for puff in self.wake if puff[1] > limit]
        self.trail = [puff for puff in self.trail if puff[2] > limit]
        for friend in self.friends:
            friend.trail = [puff for puff in friend.trail if puff[2] > limit]

    @property
    def _friends_y(self) -> float:
        """They dive too"""
        return CRUISE_Y - 0.9 * self.flight.sink * (1 - self.flight.landing)

    def _move_friends(self, dt: float) -> None:
        for friend in self.friends:
            friend.age += dt
            if friend.leaving:
                friend.leaving += 0.45 * dt
        self.friends = [friend for friend in self.friends if friend.leaving < 4]

    def _launch_fireworks(self, dt: float) -> None:
        self.firework_time -= dt
        if self.firework_time < 0 and self.flight.progress > 0.9:
            self.firework_time = random.uniform(0.28, 0.5)
            x = random.choice((-1, 1)) * random.uniform(0.1, 0.42) + 0.5
            y = random.uniform(0.06, 0.24)
            size = random.uniform(0.09, 0.16) * self.height
            self.fireworks.append(Firework(x * self.width, y * self.height, size))
            play_sound("pop")
        for firework in self.fireworks:
            firework.age += dt
        self.fireworks = [f for f in self.fireworks if f.age < f.DURATION]

    def draw_world(self) -> None:
        view, flight = self.view, self.flight
        view.add_facets(self.land.facets, -60)
        self._place_scenery()
        for ring in flight.rings:
            if ring.position - flight.position < 1400:
                place = ring.x, ring.y, ring.position
                if ring.giant:
                    depth = view.depth(ring.x, ring.position)
                    view.add(depth, self._draw_giant_ring, view.project(*place))
                    continue
                pulse = 1 + 0.03 * math.sin(6 * self.time)
                view.add_sprite(self.rings[ring.color], *place, 78, pulse)
        for star in flight.stars:
            if star.position - flight.position < 900:
                y = star.y + 1.5 * math.sin(4 * self.time + star.position)
                view.add_sprite(self.star, star.x, y, star.position)
        self._place_smoke()
        self._place_friends()
        depth = view.depth(flight.x, flight.position)
        view.add(depth, self._draw_plane)
        view.draw_background()
        for firework in self.fireworks:
            firework.draw(self.screen)
        view.draw_items()
        self._draw_wind()
        self.sparkles.draw(self.screen)

    def _draw_wind(self) -> None:
        """Lines of speed during a dive"""
        power = min(1.0, max(0.0, -2.2 * self.flight.pitch - 0.1))
        power = max(power, 0.55 * self.flight.diving)
        if power < 0.1:
            return
        center = pygame.Vector2(self.width / 2, 0.45 * self.height)
        for index, phase in enumerate(self.wind):
            ratio = (phase + 1.7 * self.time) % 1.0
            angle = 360 * index / len(self.wind) + 40 * phase
            direction = pygame.Vector2(1, 0).rotate(angle)
            direction.y *= 1.5
            start = (0.3 + 0.5 * ratio) * self.width
            length = (0.05 + 0.16 * ratio) * self.width * power
            ends = center + start * direction, center + (start + length) * direction
            width = max(1, round(4 * ratio * power * self.zoom))
            pygame.draw.line(self.screen, (255, 255, 255), *ends, width)

    def _draw_giant_ring(self, place) -> None:
        """Drawn directly, as it would be a huge picture"""
        x, y, scale = place
        fog = float(fog_amount(self.view.focal / scale))

        def draw(start, end, inside, outside, color):
            turns = [start + (end - start) * k / 3 for k in range(4)]
            points = [(outside, turn) for turn in turns]
            points += [(inside, turn) for turn in reversed(turns)]
            points = [
                (x + r * scale * math.cos(turn), y + r * scale * math.sin(turn))
                for r, turn in points
            ]
            color = sprites.mix(color, self.view.sky.haze, fog)
            pygame.draw.polygon(self.screen, color, points)

        part = 2 * math.pi / 24
        for index in range(24):
            start = index * part + 0.3 * self.time
            limits = start, start + 1.04 * part
            color = RAINBOW[index // 4] if index % 2 else (255, 236, 170)
            draw(*limits, GIANT_RADIUS - 6.4, GIANT_RADIUS + 6.4, sprites.OUTLINE)
            draw(*limits, GIANT_RADIUS - 5.6, GIANT_RADIUS + 5.6, color)
            light = sprites.mix(color, (255, 255, 255), 0.5)
            draw(*limits, GIANT_RADIUS + 1.5, GIANT_RADIUS + 3.5, light)

    def _forget_scenery(self) -> None:
        """Of the lands left behind"""
        mood = get_mood((self.view.z - 100) / self.flight.length)
        if mood != self.mood:
            for name, sprite in self.sprites.items():
                if int(name[-1]) < mood:
                    sprite.clear()
        self.mood = mood

    def _place_scenery(self) -> None:
        view, elements = self.view, self.land.elements
        first = bisect_left(elements, (view.z + 30,))
        last = bisect_left(elements, (view.z + 1450,))
        mill = int(1.2 * self.time * MILL_FRAMES) % MILL_FRAMES
        for index in range(first, last):
            z, name, x, y = elements[index]
            kind = name[:-1]
            if kind == "windmill":
                name = f"windmill{mill}{name[-1]}"
            elif kind == "cloud":
                name = f"cloud{index % 2 if name[-1] == '0' else 0}{name[-1]}"
            elif kind[:-1] == "balloon":
                y += 4 * math.sin(0.7 * self.time + z)
            view.add_sprite(self.sprites[name], x, y, z, SIZES[kind.rstrip("012")][1])

    def _place_smoke(self) -> None:
        here = self.flight.position
        for index, (x, z) in enumerate(self.wake):  # Close to the ground
            age = min((here - z) / SPEED, 1.0)
            side = (1 if index % 2 else -1) * (8 + 26 * age)
            place = x + side, 4 + 12 * age * (1 - age), z
            self._add_puff(SMOKE, *place, 7 + 12 * age)
        for x, y, z, count in self.trail:
            age = min((here - z) / SPEED, 1.0)
            size = 4.0 + 8 * age
            colors = RAINBOW[:count] or (SMOKE,)
            gap = (0.8 + 3.6 * age) if count > 1 else 0
            for index, color in enumerate(colors):
                shift = (index - (len(colors) - 1) / 2) * gap
                self._add_puff(color, x + shift, y, z, size)

    def _add_puff(self, color, x, y, z, size) -> None:
        self.view.add_sprite(self.puffs[color], x, y, z, 18, size)

    def _place_friends(self) -> None:
        view, flight = self.view, self.flight
        for friend in self.friends:
            x, y, ahead, bank = friend.place(self.time)
            image = self.others[friend.index][
                0 if abs(bank) < 8 else 1 if bank > 0 else 2
            ]
            y += self._friends_y
            view.add_sprite(image, x, y, flight.position + ahead)
            for px, py, pz in friend.trail:
                age = (flight.position + ahead - pz) / SPEED
                color = FRIEND_COLORS[friend.index]
                self._add_puff(color, px, py, pz, 4 + 5 * min(age, 2.0))

    def _draw_plane(self) -> None:
        flight, zoom = self.flight, self.zoom
        x, y, scale = self.view.project(*self.plane_place)
        if flight.y < 80:  # Shadow on the ground
            ground = self.view.project(flight.x, 0, flight.position)
            size = 1 - flight.y / 100
            shadow = pygame.Surface((250 * zoom, 60 * zoom), pygame.SRCALPHA)
            color = (30, 26, 60, int(120 * size))
            pygame.draw.ellipse(shadow, color, shadow.get_rect())
            self.screen.blit(shadow, shadow.get_rect(center=ground[:2]))
        step = round(36 * flight.bank / BANK_STEP)
        image = self.planes[step]
        if self.looping > 0:
            ratio = ease(1 - self.looping / 1.1)
            image = rotate(image, -round(ratio * 24) * 15 % 360)
        shake = 0.8 * zoom * math.sin(50 * self.time) * min(flight.speed / SPEED, 1)
        self.screen.blit(image, image.get_rect(center=(x, y + shake)))

    def autopilot(self, body: FakeBody) -> None:
        flight = self.flight
        ahead = [
            item
            for item in (*flight.stars, *flight.rings)
            if 30 < item.position - flight.position < 420
        ]
        first = min(ahead, key=lambda item: item.position) if ahead else None
        target = first.x if first else 0.0
        body.fly(min(max(1.1 * target / MAX_X, -1.0), 1.0))
        body.crouch = 0.9 if first and first.y < 0.5 * (LOW_Y + CRUISE_Y) else 0.0

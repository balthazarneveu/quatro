"""A stork glides along a river at dawn, gathers its friends and reaches its nest at sunset."""

import math
import random
from bisect import bisect_left
from functools import lru_cache
from typing import List

import pygame

from quatro.control.camera.fake import DOWN, FakeBody
from quatro.games.bird_world import (
    FLAP,
    FRIEND,
    HOME,
    LATE,
    LIGHT,
    MAX_X,
    NEST_Y,
    SWOOPED,
    THERMAL,
    Stork,
    Target,
    ease,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import bird_sprites as sprites
from quatro.graphics.animation.bird_land import (
    CANYON,
    EVENING,
    FOREST,
    HAZES,
    MEADOW,
    TINTS,
    BirdLand,
    get_region,
    get_sky_mood,
)
from quatro.graphics.animation.bird_sprites import BENDS, WING_LEVELS
from quatro.graphics.flight_view import Billboard, FlightView, fog_amount
from quatro.graphics.pictograms import DIVE
from quatro.graphics.pictograms import FLAP as FLAP_HINT
from quatro.graphics.pictograms import PLANE
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached, remember

CAMERA_BACK, CAMERA_UP = 90.0, 50.0  # From the camera to the bird
HORIZON = 0.335  # Relative to the height of the screen
CAMERA_ROLL, CAMERA_YAW = 0.1, 0.05  # radians
MAX_BANK = 28  # degrees
BEAT = 0.95  # seconds, of the wings of the friends
NUM_MOTES = 26
FISH_LEAP = 0.9  # seconds
SPRAY_Y = 24.0  # Under this height, the bird touches the water
WATER = [(255, 255, 255), (206, 240, 246), (150, 214, 226)]
GOLD = [(255, 232, 150), (255, 206, 100), (255, 250, 226)]
FEATHERS = [(255, 255, 255), (236, 232, 240), (214, 210, 226)]
MELODY = tuple(f"chime_{index}" for index in range(5))
# V formation: x, height, ahead. The player is at the end, the way stays clear
FORMATION = ((-35, 7, 30), (35, 7, 30), (-54, 12, 66), (54, 12, 66))
FORMATION += ((-72, 17, 108), (72, 17, 108), (-88, 22, 158), (88, 22, 158))
GREENS = ((86, 124, 92), (122, 158, 98), (178, 200, 118))
REDS = ((176, 98, 66), (222, 136, 72), (252, 194, 104))
OLIVES = (150, 150, 92)
SIZES = {  # Width in world units, and distance at which the sprites disappear
    "fir": (20, 62),
    "pine": (17, 62),
    "tree": (31, 62),
    "red": (30, 62),
    "bush": (17, 62),
    "flowers": (18, 62),
    "cottage": (32, 50),
    "mist": (150, 110),
}


@lru_cache(maxsize=60)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    return pygame.transform.rotozoom(image, angle, 1.0) if angle else image


def create_fish(angle: float) -> pygame.Surface:
    """Silver and pink, swimming to the right. angle: nose up, in degrees"""
    image = pygame.Surface((240, 240), pygame.SRCALPHA)
    dark, back, belly = (62, 92, 122), (132, 186, 208), (255, 214, 206)
    tail = [(70, 120), (22, 78), (38, 120), (22, 162)]
    fin = [(104, 92), (126, 62), (150, 92)]
    for points in (tail, fin):
        pygame.draw.polygon(image, (246, 150, 132), points)
        pygame.draw.polygon(image, dark, points, 6)
    body = pygame.Rect(52, 82, 160, 76)
    pygame.draw.ellipse(image, back, body)
    image.set_clip((0, 124, 240, 60))
    pygame.draw.ellipse(image, belly, body)
    image.set_clip(None)
    pygame.draw.ellipse(image, dark, body, 7)
    pygame.draw.circle(image, (255, 255, 255), (178, 110), 13)
    pygame.draw.circle(image, (30, 34, 60), (181, 110), 8)
    return pygame.transform.rotozoom(image, angle, 0.5)


@lru_cache(maxsize=60)
def fold_wings(image: pygame.Surface, level: int) -> pygame.Surface:
    """level: up to 4"""
    width, height = image.get_size()
    size = round(width * (1 - 0.14 * level)), round(height * (1 - 0.02 * level))
    return pygame.transform.smoothscale(image, size)


class Friend:
    """Another stork: waiting ahead, then flying with the player"""

    def __init__(self, slot: int, start, late: bool):
        """start: x, y and distance ahead, relative to the bird"""
        self.slot, self.start = slot, start
        self.age = -0.8 if late else 0.0
        self.phase = random.random()

    def place(self, time: float):
        ratio = ease(self.age / 2.4)
        target = FORMATION[self.slot]
        x, y, ahead = (a + (b - a) * ratio for a, b in zip(self.start, target))
        wave = 1.3 * time + 1.9 * self.slot
        return x + 1.6 * math.sin(wave), y + 1.8 * math.sin(1.3 * wave), ahead


class BirdScene(WorldScene):
    MUSIC = "music_bird"
    HINT = PLANE
    SOUNDS = (
        "shimmer_win",
        "flap",
        "whoosh",
        "splash",
        "magic",
        "sparkle",
        *MELODY,
    )
    LOADING_COLOR = (246, 200, 190)

    def load(self) -> None:
        self.stork = Stork(self.duration)
        course, zoom = self.stork.course, self.zoom
        name = f"BirdLand-{course.variant}-{course.length:.0f}-{zoom}"
        self.land = cached(name, lambda: BirdLand(course, zoom))
        self.view = FlightView(self.screen, self.land.ground, self.land.sky)
        self.scale = self.view.focal / CAMERA_BACK
        remember(self, self._load_storks, zoom)
        remember(self, self._load_sprites, zoom)
        self.friends: List[Friend] = []
        self.phases = [random.random() for _ in self.stork.friends]
        self.wings, self.wing_speed = 0.0, 0.0  # Height: -1 to 1
        self.beat = 0.0  # Phase of the wings when the hands are not visible
        self.since_tired = 0.0
        self.notes, self.region = 0, MEADOW
        self.icon_pulse = 0.0
        self.pitch = 0.0  # Of the camera
        self.party = 0.0  # Since the arrival
        self.wake: List[tuple] = []  # x, z: two lines on the river
        self.fish: List[list] = []  # x from the river, z, age (0 to 1)
        self.skimming = False
        self.flapping = False  # Autopilot
        self.motes = [self._create_mote(random.random()) for _ in range(NUM_MOTES)]
        self.move_camera()

    def _load_storks(self) -> None:
        self.poses = sprites.create_poses(self.scale)
        self.perched = sprites.create_perched_stork(self.scale)
        self.shadow = sprites.create_shadow(self.poses[WING_LEVELS // 2, 1])
        width = self.poses[0, 0].get_width() / self.scale
        # A whole beat of the wings, for the friends
        self.beats = []
        for step in range(12):
            turn = 2 * math.pi * step / 12
            level = round((0.5 + 0.42 * math.cos(turn)) * (WING_LEVELS - 1))
            speed = -math.sin(turn)
            bend = 1 if abs(speed) < 0.35 else (2 if speed < 0 else 0)
            sprite = Billboard(
                self.poses[level, bend], 0.68 * width, HAZES[CANYON], (0.5, 0.5)
            )
            self.beats.append(sprite)
        self.glide = Billboard(
            self.poses[WING_LEVELS // 2, 1], 0.68 * width, HAZES[CANYON], (0.5, 0.5)
        )
        for sprite in self.beats + [self.glide]:
            sprite.preload(self.view.focal, 112, 700)
        icon = self.poses[WING_LEVELS // 2 + 1, 1]
        icon = icon.subsurface(icon.get_bounding_rect())
        ratio = 76 * self.zoom / icon.get_width()
        self.icon = pygame.transform.smoothscale_by(icon, ratio)
        self.dark_icon = self.icon.copy()
        self.dark_icon.fill((0, 0, 0, 90), special_flags=pygame.BLEND_RGBA_MULT)
        self.dark_icon.fill((70, 60, 110, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _load_sprites(self) -> None:
        self.sprites = {}

        def prepare(name: str, image, regions, soft=False):
            width, nearest = SIZES[name]
            for region in regions:
                tinted = image.copy()
                tint = pygame.BLEND_RGBA_MULT
                tinted.fill((*TINTS[region], 255), special_flags=tint)
                sprite = Billboard(tinted, width, HAZES[region], (0.5, 0.97), soft)
                sprite.preload(self.view.focal, nearest)
                self.sprites[f"{name}{region}"] = sprite

        land = (MEADOW, FOREST)
        prepare("fir", sprites.create_fir(1), land)
        prepare("pine", sprites.create_fir(2), (FOREST, CANYON))
        prepare("tree", sprites.create_leafy_tree(1, GREENS), (*land, EVENING))
        prepare("red", sprites.create_leafy_tree(2, REDS), (EVENING,))
        prepare("bush", sprites.create_bush((116, 152, 96)), (*land, EVENING))
        prepare("bush", sprites.create_bush(OLIVES), (CANYON,))
        flowers = sprites.create_bush((126, 160, 102), (255, 190, 200))
        prepare("flowers", flowers, (MEADOW,))
        flowers = sprites.create_bush((150, 150, 84), (240, 96, 70))
        prepare("flowers", flowers, (EVENING,))
        prepare("cottage", sprites.create_cottage(), (EVENING,))
        for region in land:
            image = sprites.create_mist(region, HAZES[region])
            prepare("mist", image, (region,), soft=True)
        middle, haze = (0.5, 0.5), HAZES[EVENING]
        light = sprites.create_light((255, 206, 110))
        self.light = Billboard(light, 11, haze, middle, True)
        self.light.preload(self.view.focal, 85, 900)
        self.glow = Billboard(
            sprites.create_light((255, 226, 160)), 1, haze, middle, True
        )
        self.foam = Billboard(
            sprites.create_light((244, 252, 255)), 1, haze, middle, True
        )
        self.fishes = [
            Billboard(create_fish(angle), 19, haze, middle)
            for angle in (60, 32, 0, -32, -60)
        ]
        thermal = sprites.create_thermal((255, 226, 150))
        self.thermal = Billboard(thermal, 62, haze, (0.5, 1.0), True)
        self.tower = Billboard(sprites.create_bell_tower(), 33, haze)
        self.nest = [
            Billboard(sprites.create_nest(front), 46, haze, middle)
            for front in (False, True)
        ]
        self.chicks = [
            Billboard(sprites.create_chick(beak), 7.5, haze) for beak in (False, True)
        ]
        perched = sprites.create_perched_stork(9 * self.zoom)
        perched = pygame.transform.flip(perched, True, False)
        self.partner = Billboard(perched, 21, haze)

    def play(self, dt: float, playing: bool) -> None:
        motion, stork = self.motion, self.stork
        energy = min(motion.energy, 1.0)
        # The line between the hands is less reliable while they are moving
        steering = motion.bank * (1 - 0.6 * energy) + 0.15 * motion.lean
        steering += motion.side * (0.35 + 0.5 * energy)
        gestures = motion.spread, energy, motion.flapped, playing, motion.dive
        events = stork.update(dt, steering, *gestures)
        for event, target in events:
            self._react(event, target)
        for friend in self.friends:
            friend.age += dt
        self.icon_pulse = max(0.0, self.icon_pulse - 2 * dt)
        self._move_wings(dt, playing)
        self.move_camera()
        self._splash(dt)
        self._move_motes(dt)
        self._forget_scenery()
        if playing:
            self._help(dt)
        if stork.home:
            self.party += dt
            if self.party > 0.8 and playing:
                self.win(3 if stork.joined >= 0.5 * stork.total else 2)

    def _help(self, dt: float) -> None:
        """Show the right gesture at the right time"""
        stork, motion = self.stork, self.motion
        if stork.landing > 0 or self.play_time < 5:
            return
        target = stork.next_target(1.1)
        if target and target.height < 0 and stork.diving < 0.3:
            self.show_hint(DIVE, 0.3)
            return
        target = stork.next_target(4.5)
        if target and target.height - stork.height > 0.16 and stork.since_flap > 1.3:
            self.show_hint(FLAP_HINT, 0.3)
        lazy = motion.spread < 0.35 and motion.energy < 0.25
        lazy = lazy and (stork.diving < 0.3 or stork.height < 0)
        self.since_tired = self.since_tired + dt if lazy else 0.0
        if self.since_tired > 1.5 and self.hint_time <= 0:
            self.show_hint(PLANE, 0.3)

    def _move_wings(self, dt: float, playing: bool) -> None:
        """They follow the arms"""
        motion, stork = self.motion, self.stork
        hands = [hand.y for hand in motion.hands if hand is not None]
        active = max(motion.spread, min(2.2 * motion.energy, 1.0)) if playing else 0.0
        self.beat += dt / BEAT
        glide = 0.06 + 0.05 * math.sin(1.7 * self.time)
        slow = self.beat % 4 < 1  # A few beats from time to time
        if stork.landing > 0.3 or (active < 0.4 and slow) or stork.rise > 0.3:
            glide = 0.8 * math.cos(2 * math.pi * self.beat)
        target = glide
        if stork.diving > 0.3:
            target = -0.35  # Folded
        elif hands and active > 0.4:
            target = min(max(-sum(hands) / len(hands) / 0.95, -1.0), 1.0)
        elif motion.energy > 0.3:
            target = math.cos(2 * math.pi * self.beat * 1.2)
        previous = self.wings
        self.wings += (target - self.wings) * min(1.0, dt / 0.085)
        speed = (self.wings - previous) / max(dt, 1e-3)
        self.wing_speed += (speed - self.wing_speed) * min(1.0, dt / 0.06)

    def move_camera(self) -> None:
        stork, view = self.stork, self.view
        course, here = stork.course, stork.position
        yaw = math.atan(course.slope(here + 50)) * (1 - stork.landing)
        yaw += CAMERA_YAW * stork.bank
        x = course.x(here) + 0.56 * stork.x - CAMERA_BACK * math.sin(yaw)
        y = CAMERA_UP + 0.8 * stork.y + 0.2 * 72
        pitch = min(max(1.1 * stork.rise, -1.0), 1.0) * (1 - stork.landing)
        self.pitch += (pitch - self.pitch) * 0.12
        view.horizon = (HORIZON + 0.08 * self.pitch) * self.height
        z = here - CAMERA_BACK * math.cos(yaw)
        view.look(x, y, z, yaw, -CAMERA_ROLL * stork.bank)
        view.heading = yaw
        view.sky.set_mood(get_sky_mood(stork.progress))

    def _splash(self, dt: float) -> None:
        """The wings draw two lines on the river"""
        stork, zoom = self.stork, self.zoom
        low = stork.y < SPRAY_Y and stork.landing == 0
        if low:
            x, _, z = self.bird_place
            self.wake.append((x, z))
            x, y, _ = self._project_bird()
            if not self.skimming:
                play_sound("splash")
                self.particles.burst((x, y), WATER, 40, 620 * zoom, 10 * zoom, 0.8)
            if random.random() < 20 * dt:
                place = x + random.choice((-90, 90)) * zoom, y + 20 * zoom
                self.particles.burst(place, WATER, 3, 300 * zoom, 7 * zoom, 0.5)
            if random.random() < 3.2 * dt:
                side = random.choice((-1, 1)) * random.uniform(12, 20)
                self.fish.append([side, z + random.uniform(90, 190), 0.0])
        for fish in self.fish:
            fish[2] += dt / FISH_LEAP
        self.fish = [fish for fish in self.fish if fish[2] < 1]
        self.skimming = low
        self.wake = [place for place in self.wake if place[1] > self.view.z + 12]

    def _place_wake(self) -> None:
        here = self.stork.position
        for index, (x, z) in enumerate(self.wake):
            age = min((here - z) / 90, 1.0)
            side = (1 if index % 2 else -1) * (9 + 22 * age)
            self.view.add_sprite(self.foam, x + side, 2, z, 16, 6 + 7 * age)

    def _place_fish(self) -> None:
        """They leap out of the river, next to the bird"""
        for side, z, age in self.fish:
            x = self.stork.course.x(z) + side
            y = 1 + 4 * 30 * age * (1 - age)
            sprite = self.fishes[min(int(age * len(self.fishes)), 4)]
            self.view.add_sprite(sprite, x, y, z, 30)
            if age < 0.15 or age > 0.85:
                self.view.add_sprite(self.foam, x, 2, z, 30, 14)

    def _create_mote(self, depth: float) -> List[float]:
        """Pollen in the air: x and y relative to the bird, distance ahead, size"""
        x, y = random.uniform(-90, 90), random.uniform(-50, 60)
        return [x, y, 40 + 360 * depth, random.uniform(0.25, 0.6)]

    def _move_motes(self, dt: float) -> None:
        for mote in self.motes:
            mote[2] -= 1.15 * self.stork.speed * dt
            mote[0] += 5 * math.sin(self.time + mote[1]) * dt
            if mote[2] < -60:
                mote[:] = self._create_mote(1.0)

    def _react(self, event: str, target: Target) -> None:
        zoom, stork = self.zoom, self.stork
        x, y, _ = self._project_bird()
        burst = self.particles.burst
        if event == FLAP:
            play_sound("flap")
        elif event == LIGHT:
            self.notes = (self.notes + 1) % len(MELODY)
            play_sound(MELODY[self.notes])
            burst((x, y), GOLD, 9, 340 * zoom, 7 * zoom, 0.6)
        elif event in (FRIEND, LATE):
            slot = len(self.friends)
            start = target.x - stork.x, stork.to_y(target.height) - stork.y, 2.0
            if slot < len(FORMATION):
                friend = Friend(slot, start, event == LATE)
                friend.phase = self.phases[slot]
                self.friends.append(friend)
            self.icon_pulse = 1.0
            play_sound("sparkle")
            if event == FRIEND:
                play_sound("whoosh")
                burst((x, y), FEATHERS + GOLD, 34, 560 * zoom, 9 * zoom, 0.9)
        elif event == SWOOPED:
            play_sound("whoosh")
            burst((x, y), WATER, 26, 460 * zoom, 8 * zoom, 0.8)
        elif event == THERMAL:
            play_sound("magic")
            burst((x, y), GOLD, 26, 420 * zoom, 8 * zoom, 0.9)
        elif event == HOME:
            play_sound("magic")
            burst((x, y), GOLD + FEATHERS, 50, 640 * zoom, 10 * zoom, 1.0)

    @property
    def bird_place(self):
        stork = self.stork
        wave = 1.2 * math.sin(1.9 * self.time) * (1 - stork.landing)
        # The body goes up when the wings go down
        wave -= 0.22 * min(max(self.wing_speed, -6.0), 6.0) * (1 - stork.landing)
        x = stork.course.x(stork.position) + stork.x
        return x, stork.y + wave, stork.position

    def _project_bird(self):
        return self.view.project(*self.bird_place)

    def draw_world(self) -> None:
        view, stork = self.view, self.stork
        view.add_facets(self.land.facets, -60)
        self._place_scenery()
        self._place_targets()
        self._place_friends()
        self._place_motes()
        self._place_wake()
        self._place_fish()
        self._place_nest()
        if not stork.home:
            view.add(CAMERA_BACK, self._draw_bird)
        view.draw_background()
        view.draw_items()

    def _forget_scenery(self) -> None:
        """Of the lands left behind"""
        region = get_region((self.view.z - 200) / self.stork.length)
        if region != self.region:
            for name, sprite in self.sprites.items():
                if int(name[-1]) < region:
                    sprite.clear()
        self.region = region

    def _place_scenery(self) -> None:
        view, elements = self.view, self.land.elements
        first = bisect_left(elements, (view.z + 20,))
        last = bisect_left(elements, (view.z + 1450,))
        for z, name, x, y in elements[first:last]:
            view.add_sprite(self.sprites[name], x, y, z, SIZES[name[:-1]][1])
        for z, left, right in self.land.waterfalls:
            if 60 < z - view.z < 1300:
                depth = z - view.z - 1  # On the rock
                view.add(depth, self._draw_waterfall, left, right, depth)

    def _draw_waterfall(self, left, right, depth: float) -> None:
        """Points from the top of the canyon down to the river"""
        view = self.view
        haze, fog = view.sky.haze, float(fog_amount(depth))
        foot = (pygame.Vector3(left[-3]) + right[-3]) / 2
        left, right = ([view.project(*p)[:2] for p in side] for side in (left, right))
        stream = sprites.mix((112, 204, 198), haze, fog)
        pygame.draw.polygon(self.screen, stream, left[-3:] + right[:-4:-1])
        water = sprites.mix((196, 236, 240), haze, fog)
        pygame.draw.polygon(self.screen, water, left[:-2] + right[-3::-1])
        foam = sprites.mix((255, 255, 255), haze, fog)
        width = max(1, round(1.2 * view.focal / depth))
        for index in range(7):  # Streaks going down
            ratio = (index + 0.5) / 7
            line = [
                (a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio)
                for a, b in zip(left, right)
            ]
            fall = (1.1 * self.time + 0.37 * index) % 1.0
            for start, end in zip(line[:-2], line[1:-2]):
                points = [
                    (
                        start[0] + (end[0] - start[0]) * r,
                        start[1] + (end[1] - start[1]) * r,
                    )
                    for r in (fall, min(fall + 0.4, 1.0))
                ]
                pygame.draw.line(self.screen, foam, *points, width)
        for index in range(4):  # Spray
            wave = math.sin(5 * self.time + 2 * index)
            place = view.project(foot.x + 4 * (index - 1.5), foot.y + wave, foot.z)
            image = self.glow.get((17 + 3 * wave) * place[2], view.focal)
            self.screen.blit(image, image.get_rect(center=place[:2]))

    def _place_targets(self) -> None:
        view, stork = self.view, self.stork
        course = stork.course
        for light in stork.lights:
            if light.position - stork.position > 800:
                break
            x = course.x(light.position) + light.x
            y = stork.to_y(light.height) + 1.5 * math.sin(
                3 * self.time + light.position
            )
            pulse = 1 + 0.12 * math.sin(5 * self.time + light.position)
            view.add_sprite(self.light, x, y, light.position, 80, pulse)
        for index, friend in enumerate(stork.friends[:2]):
            ahead = stork.ahead(friend)
            if ahead > 620:
                break
            z = stork.position + ahead
            x = course.x(z) + friend.x
            slot = stork.total - len(stork.friends) + index
            self._add_stork(x, stork.to_y(friend.height), z, self.phases[slot], True)
            for step in range(3):  # Lights around the friend
                turn = 2.2 * self.time + 2.1 * step
                place = x + 20 * math.cos(turn), stork.to_y(friend.height)
                lift = 9 * math.sin(turn)
                view.add_sprite(self.glow, place[0], place[1] + lift, z, 80, 6)
        for thermal in stork.thermals:
            ahead = thermal.position - stork.position
            if -40 < ahead < 900:
                x, z = course.x(thermal.position) + thermal.x, thermal.position
                view.add_sprite(self.thermal, x, 0, z, 95)
                for step in range(12):
                    rise = (0.16 * self.time + step / 12) % 1.0
                    turn = 2.4 * self.time + 2.4 * step
                    mote = x + 20 * math.cos(turn), 8 + 150 * rise
                    size = 6.5 * math.sin(math.pi * rise) + 0.5
                    view.add_sprite(self.glow, *mote, z + 20 * math.sin(turn), 80, size)

    def _add_stork(self, x, y, z, phase: float, beating: bool) -> None:
        step = self.time / BEAT + phase
        sprite = self.glide
        if beating or step % 5 < 2:
            sprite = self.beats[int(step * 12) % 12]
        self.view.add_sprite(sprite, x, y, z, 100)

    def _place_friends(self) -> None:
        stork = self.stork
        leaving = self.party + max(0.0, 2.2 * stork.landing)
        for friend in self.friends:
            x, y, ahead = friend.place(self.time)
            # At the end, they go on towards the sun
            ahead += 34 * leaving**1.6
            z = stork.position + ahead
            x = stork.course.x(z) + 0.9 * stork.x + x * (1 - 0.1 * min(leaving, 4))
            y += stork.y + 11 * leaving
            self._add_stork(x, y, z, friend.phase, leaving > 0 or friend.age < 2.4)

    def _place_motes(self) -> None:
        x, y, z = self.bird_place
        for dx, dy, ahead, size in self.motes:
            self.view.add_sprite(self.glow, x + dx, y + dy, z + ahead, 30, 4 * size)

    def _place_nest(self) -> None:
        view, stork = self.view, self.stork
        end = stork.length
        if end - stork.position > 1300:
            return
        x = stork.course.x(end)
        view.add_sprite(self.tower, x, 0, end + 4, 60)
        view.add_sprite(self.nest[False], x, NEST_Y - 5.5, end + 3, 60)
        hop = abs(math.sin(5 * self.time)) if self.party else 0
        view.add_sprite(self.partner, x + 12, NEST_Y - 5 + hop, end + 2, 60)
        for index in range(3):
            wave = math.sin(6 * self.time + 2 * index)
            chick = self.chicks[wave > 0]
            dx = (-15.5, -8.5, 21)[index]
            y = NEST_Y - 6 + 1.2 * abs(wave) * (1 + self.party > 1)
            view.add_sprite(chick, x + dx, y, end + 1, 60)
        if stork.home:
            view.add(view.depth(x, end), self._draw_perched)
        view.add_sprite(self.nest[True], x, NEST_Y - 3.5, end - 1, 60)

    def _draw_perched(self) -> None:
        stork = self.stork
        x = stork.course.x(stork.length)
        hop = 1.4 * abs(math.sin(4.2 * self.time))
        place = self.view.project(x - 1, NEST_Y - 6 + hop, stork.length)
        self.screen.blit(self.perched, self.perched.get_rect(midbottom=place[:2]))

    def _draw_bird(self) -> None:
        stork = self.stork
        x, y, _ = self._project_bird()
        if stork.landing < 0.5:
            ground = self.view.project(self.bird_place[0], 0, stork.position)
            image = self.shadow
            fold = round(4 * min(stork.diving, 1.0))
            image = fold_wings(image, fold) if fold else image
            self.screen.blit(image, image.get_rect(center=ground[:2]))
        level = round((self.wings + 1) / 2 * (WING_LEVELS - 1))
        level = min(max(level, 0), WING_LEVELS - 1)
        bend = 1 if abs(self.wing_speed) < 1.6 else (0 if self.wing_speed > 0 else 2)
        image = self.poses[level, min(bend, BENDS - 1)]
        angle = round(MAX_BANK * stork.bank / 4) * 4
        fold = round(4 * min(stork.diving, 1.0))
        image = rotate(fold_wings(image, fold) if fold else image, -angle)
        self.screen.blit(image, image.get_rect(center=(x, y)))

    def draw_hud(self) -> None:
        """The friends"""
        total = self.stork.total
        step = min(92 * self.zoom, 0.95 * self.width / total)
        x = self.width / 2 - step * (total - 1) / 2
        y = 50 * self.zoom
        for index in range(total):
            joined = index < len(self.friends)
            image = self.icon if joined else self.dark_icon
            if index == len(self.friends) - 1 and self.icon_pulse > 0:
                size = 1 + 0.1 * round(5 * self.icon_pulse)
                image = pygame.transform.smoothscale_by(image, size)
            self.screen.blit(image, image.get_rect(center=(x + index * step, y)))

    def autopilot(self, body: FakeBody) -> None:
        stork = self.stork
        target = stork.next_target(3.0)
        x = target.x if target else 0.0
        height = target.height if target else 0.4
        margin = 0.14 if self.flapping else 0.0
        self.flapping = stork.height < height + margin and stork.landing == 0
        steering = min(max(x / MAX_X, -1.0), 1.0)
        body.side = 0.8 * steering
        if target and target.height < 0:
            body.hands = DOWN
        elif self.flapping:
            body.flap(self.time)
        else:
            body.fly(0.8 * steering)

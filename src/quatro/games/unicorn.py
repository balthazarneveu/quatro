"""A unicorn gallops on a rainbow road in the sky, and brings its colors back to the world."""

import math
import random
from bisect import bisect_left
from functools import lru_cache
from typing import List, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.unicorn_world import (
    ARCH,
    BOUNCE,
    COLOR,
    COLORS,
    FLIGHT,
    HINT,
    LAND,
    LEAP,
    MAX_X,
    RING,
    ROAD_WIDTH,
    SEGMENT,
    SPEED,
    STAR,
    Ride,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import unicorn_sprites as sprites
from quatro.graphics.animation.unicorn_sprites import (
    FLIGHT_PHASES,
    GALLOP_PHASES,
    RAINBOW,
    THEMES,
    UNICORN_CENTER,
    UNICORN_GROUND,
    WHITE,
    WING_PHASES,
    FadingSprite,
    compress,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, create_twinkles, scaled
from quatro.sound.sound import play_sound

UNICORN_Z = 26.0  # Distance to the camera
CAMERA_HEIGHT = 24.0  # High enough to see the road ahead, above the unicorn
UNICORN_SCALE = 0.64  # Of its images
FOCAL = 700.0
HORIZON = 0.415  # Relative to the height of the screen
DRAW_SEGMENTS = 54
NEAREST = 9.0
LANE = 2 * ROAD_WIDTH / COLORS
BORDER = 1.1
TILTS = (-14, -7, 0, 7, 14)  # degrees
WING_SIZES = 5
GALLOP_PERIOD = 0.46  # seconds
ARCH_RADIUS, ARCH_BAND = 334, 19  # pixels. Rainbow in the sky: the progress
ARCH_START = 7  # degrees above the horizon
THEME_DURATION = 3.5  # seconds, to go from one sky to the following one
MIX_STEPS = 24
SKY_BANDS = 4  # Updated one after the other, as mixing two skies is slow
GIANT_RADIUS, GIANT_BAND = 64.0, 3.0  # Rainbows under the long flight, world units
CASTLE_DISTANCE = 105.0  # From the unicorn, at the end
CHIMES = 5
GOLDEN = [(255, 236, 130), (255, 206, 60), (255, 255, 255)]
PEARL = ((250, 246, 255), (238, 232, 250))  # Road without color
DECORATION = (  # For each theme
    ("lollipop0", "cloud", "lollipop2"),
    ("lollipop1", "lollipop0", "cloud_face"),
    ("lollipop2", "cloud_face", "lollipop1"),
    ("crystals", "night_cloud", "lollipop2"),
    ("crystals", "crystals", "night_cloud"),
)
FAR_DECORATION = (
    ("waterfall", "castle_island", "balloon0"),
    ("balloon0", "waterfall", "balloon4"),
    ("castle_island", "balloon4", "waterfall"),
    ("waterfall", "whale", "night_castle"),
    ("night_castle", "whale", "waterfall"),
)
HEIGHTS = {"balloon0": 15.0, "balloon4": 22.0, "whale": 20.0, "waterfall": -8.0}


class UnicornView:
    """Draws a Ride"""

    def __init__(self, screen: pygame.Surface, ride: Ride):
        self.screen = screen
        self.ride = ride
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.body_zoom = UNICORN_SCALE * self.zoom
        self.horizon = round(self.height * HORIZON)
        self.time = 0.0
        self.theme = self.previous_theme = 0
        self.theme_age = THEME_DURATION
        self.camera_height = CAMERA_HEIGHT
        self.camera_x = 0.0
        self.gallop = 0.0  # Phase
        self.tilt = 0.0
        self.look = -1
        self.wings = 0.0  # 0 = hidden, 1 = open
        self.colors = 0.0  # Of the rainbow: follows the ride
        self.waves = [-1.0] * COLORS  # How far the color of each lane has gone
        self.unicorn_position = (self.width / 2, self.height * 0.7)
        self.sparkles = Sparkles(self.zoom)
        self.flying_stars: List[list] = []  # To the rainbow
        self.babies = False
        self._load_landscape()
        self._load_unicorn()
        self._load_rainbow()
        self._place_scenery()

    # Images

    def _load_landscape(self) -> None:
        size = self.width, self.height, self.horizon
        self.backgrounds = [sprites.create_background(t, *size) for t in THEMES]
        self.mixed_sky = self.backgrounds[0].copy()
        self.mixed_theme = self.sky_band = 0
        day, night = ((255, 244, 252), (226, 200, 238)), (
            (150, 140, 232),
            (84, 74, 176),
        )
        cloud = sprites.create_cloud
        images = {
            "cloud": (cloud(460, *day, 1), 26.0),
            "cloud_face": (cloud(400, *day, 5, True), 18.0),
            "night_cloud": (cloud(460, *night, 2), 26.0),
            "puffs": (sprites.create_puffs(*day), 2 * ROAD_WIDTH + 7),
            "night_puffs": (sprites.create_puffs(*night), 2 * ROAD_WIDTH + 7),
            "castle_island": (sprites.create_castle_island(False), 34.0),
            "night_castle": (sprites.create_castle_island(True), 34.0),
            "waterfall": (sprites.create_waterfall_island(), 34.0),
            "crystals": (sprites.create_crystals(), 9.0),
            "balloon0": (sprites.create_balloon(0), 13.0),
            "balloon4": (sprites.create_balloon(4), 13.0),
            "whale": (sprites.create_whale(), 30.0),
            "castle": (sprites.create_castle(), 58.0),
            "ring": (sprites.create_ring(), 25.0),
            "heart": (sprites.create_heart(), 5.2),
            "star": (sprites.create_star(), 5.4),
        }
        for index in range(3):
            images[f"lollipop{index}"] = (sprites.create_lollipop(index), 9.0)
        centered = ("ring", "heart", "star", "puffs", "night_puffs")
        self.sprites = {
            name: FadingSprite(image, width, 0.5 if name in centered else 1.0)
            for name, (image, width) in images.items()
        }
        nearest = dict.fromkeys(centered, 24)
        nearest["castle"] = CASTLE_DISTANCE
        nearest |= dict.fromkeys(("castle_island", "night_castle", "waterfall"), 52)
        for name, sprite in self.sprites.items():
            sprite.preload(nearest.get(name, 40), self.focal)

    def _load_unicorn(self) -> None:
        self.unicorns = {}
        center = UNICORN_CENTER - sprites.UNICORN_SIZE[1] / 2
        for flying, phases in ((False, GALLOP_PHASES), (True, FLIGHT_PHASES)):
            for phase in range(phases):
                image = sprites.create_unicorn(phase / phases, flying)
                for look in (-1, 1):
                    if look == 1:
                        image = pygame.transform.flip(image, True, False)
                    for tilt in TILTS:
                        turned = pygame.transform.rotozoom(image, -tilt, self.body_zoom)
                        compress(turned)
                        # Turns around the middle of the body, not of the image
                        offset = pygame.Vector2(0, center).rotate(tilt) * self.body_zoom
                        key = flying, phase, look, tilt
                        self.unicorns[key] = turned, offset
        self.wing_images = {}
        for phase in range(WING_PHASES):
            image = sprites.create_wing(phase / (WING_PHASES - 1))
            for size in range(1, WING_SIZES + 1):
                right = scaled(image, self.body_zoom * 1.05 * size / WING_SIZES)
                left = pygame.transform.flip(right, True, False)
                for side, wing in ((-1, left), (1, right)):
                    self.wing_images[phase, size, side] = compress(wing)
        candy = RAINBOW[4:] + RAINBOW[:1]
        sunny = RAINBOW[:3]
        self.baby_images = []
        for coat, colors in (((255, 226, 240), candy), ((228, 240, 255), sunny)):
            frames = []
            for phase in range(6):
                image = sprites.create_unicorn(phase / 6, False, coat, colors)
                frames.append(scaled(image, 0.55 * self.body_zoom).convert_alpha())
            self.baby_images.append(frames)

    def _load_rainbow(self) -> None:
        pale = [(255, 255, 255, 84 if i % 2 else 110) for i in range(COLORS)]
        self.arches = []
        for count in range(COLORS + 1):
            colors = [*RAINBOW[:count], *pale[count:]]
            image = sprites.create_arch(ARCH_RADIUS, ARCH_BAND, colors)
            self.arches.append(compress(scaled(image, self.zoom)))
        self.star_icon = scaled(sprites.create_star(72), self.zoom).convert_alpha()
        self.heart_icon = scaled(sprites.create_heart(72), self.zoom).convert_alpha()

    def _place_scenery(self) -> None:
        """Sorted list of (position, name, x, height)"""
        ride = self.ride
        items = []
        end = int(ride.length + CASTLE_DISTANCE)
        for index, position in enumerate(range(30, end + 240, 30)):
            theme = self.theme_at(position)
            side = 1 if index % 2 else -1
            name = DECORATION[theme][index % 3]
            shift = (index * 37) % 7
            if "cloud" in name:
                items.append((position, name, side * (29 + shift), -3.0))
            elif not ride.is_hole(position) and position < end:
                items.append((position, name, side * (ROAD_WIDTH + 7 + shift), -1.0))
            if index % 3 == 1:
                name = FAR_DECORATION[theme][(index // 3) % 3]
                x = -side * (44 + 3 * shift)
                items.append((position + 9, name, x, HEIGHTS.get(name, -4.0)))
        for index, position in enumerate(range(0, end + 240, 17)):  # Sea of clouds
            name = "night_cloud" if self.theme_at(position) >= 3 else "cloud"
            x = (-1 if index % 2 else 1) * (20 + (index * 29) % 41)
            items.append((position, name, x, -24.0 - index % 3))
            if ride.is_hole(position):
                items.append((position + 4, name, (index * 13) % 23 - 11, -21.0))
        for position in ride.arches:  # The rainbows come out of the clouds
            for x in (-60, -46, 46, 60):
                items.append((position - 1, "night_cloud", x, -25.0 - abs(x) % 7))
        for gap in ride.gaps:
            for position in (gap.start - 0.5, gap.end + 1.5):
                night = self.theme_at(position) >= 3
                items.append((position, "night_puffs" if night else "puffs", 0, 0.0))
        items.append((end, "castle", 0.0, -1.0))
        self.scenery = sorted(items)
        self.scenery_positions = [item[0] for item in self.scenery]

    def theme_at(self, position: float) -> int:
        """The starry sky comes with the long flight"""
        flight = self.ride.gaps[-1].start - 25
        if position >= flight:
            return len(THEMES) - 1
        return min(int((len(THEMES) - 1) * position / flight), len(THEMES) - 2)

    # Animation

    def update(self, dt: float) -> None:
        ride = self.ride
        self.time += dt
        ratio = ride.speed / SPEED
        flying = ride.flying and ride.height > 1.5
        period = 1.1 if flying else GALLOP_PERIOD
        before = self.gallop
        self.gallop = (self.gallop + dt * max(ratio, 0.35) / period) % 1.0
        if self.gallop < before and ratio > 0.3 and ride.leap is None:
            play_sound("hoof")
        target = min(max(ride.velocity_x * 1.1, -15.0), 15.0)
        self.tilt += (target - self.tilt) * min(1.0, 7 * dt)
        if abs(self.tilt) > 2.5:
            self.look = 1 if self.tilt > 0 else -1
        target = 1.0 if ride.flying else 0.0
        self.wings += (target - self.wings) * min(1.0, 7 * dt)
        target = CAMERA_HEIGHT + 0.72 * max(ride.height, 0.0)
        self.camera_height += (target - self.camera_height) * min(1.0, 4 * dt)
        self.camera_x = 0.55 * ride.x
        theme = self.theme_at(ride.position)
        self.theme_age += dt
        if theme != self.theme and self.theme_age > THEME_DURATION:
            self.previous_theme, self.theme = self.theme, theme
            self.theme_age = 0.0
        self.colors += (ride.colors - self.colors) * min(1.0, 5 * dt)
        for index in range(COLORS):
            if ride.colors >= index + 1 and self.waves[index] < 400:
                self.waves[index] = max(self.waves[index], 0.0) + 170 * dt
        self._update_sparkles(dt, flying)
        self._update_flying_stars(dt)

    def _update_sparkles(self, dt: float, flying: bool) -> None:
        self.sparkles.update(dt)
        x, y = self.unicorn_position
        count = (34 if flying else 24) * self.ride.speed / SPEED * dt
        for _ in range(int(count + random.random())):
            side = random.choice((-1, 1))
            if flying:
                dx, dy = side * random.uniform(20, 220) * self.wings, -190
                self.sparkles.add(x + dx * self.body_zoom, y + dy * self.body_zoom, 90)
            else:
                dx = side * random.uniform(24, 62) * self.body_zoom
                self.sparkles.add(x + dx, y - 6 * self.zoom, 170)

    def add_flying_star(self, heart: bool) -> None:
        x, y = self.unicorn_position
        self.flying_stars.append([x, y - 200 * self.body_zoom, 0.0, heart])

    def _update_flying_stars(self, dt: float) -> None:
        for star in self.flying_stars:
            star[2] += dt / 0.7
        for star in self.flying_stars:
            if star[2] >= 1:
                x, y = self.rainbow_tip()
                for _ in range(5):
                    self.sparkles.add(x, y, 150)
        self.flying_stars = [star for star in self.flying_stars if star[2] < 1]

    def rainbow_tip(self) -> Tuple[float, float]:
        """Where the next color grows"""
        band = min(int(self.colors), COLORS - 1)
        ratio = self.colors - band
        angle = math.radians(180 - ARCH_START - ratio * (180 - 2 * ARCH_START))
        radius = (ARCH_RADIUS - (band + 0.5) * ARCH_BAND) * self.zoom
        center = self.width / 2, self.arch_bottom
        return (
            center[0] + radius * math.cos(angle),
            center[1] - radius * math.sin(angle),
        )

    @property
    def arch_bottom(self) -> float:
        return self.horizon + 6 * self.zoom

    # Drawing

    def draw(self) -> None:
        self._draw_background()
        self._draw_rainbow()
        self._project_road()
        self._draw_world()
        self.sparkles.draw(self.screen)
        self._draw_flying_stars()

    def _draw_background(self) -> None:
        image = self.backgrounds[self.theme]
        if self.theme_age >= THEME_DURATION:
            self.screen.blit(image, (0, 0))
            return
        previous = self.backgrounds[self.previous_theme]
        if self.mixed_theme != self.theme:
            self.mixed_theme = self.theme
            self.mixed_sky.blit(previous, (0, 0))
        self.sky_band = (self.sky_band + 1) % SKY_BANDS
        size = math.ceil(self.height / SKY_BANDS)
        band = pygame.Rect(0, self.sky_band * size, self.width, size)
        self.mixed_sky.blit(previous, band, band)
        image.set_alpha(int(255 * self.theme_age / THEME_DURATION))
        self.mixed_sky.blit(image, band, band)
        image.set_alpha(None)
        self.screen.blit(self.mixed_sky, (0, 0))

    def _draw_rainbow(self) -> None:
        count = min(int(self.colors + 0.02), COLORS)
        image = self.arches[count]
        bottom = self.arch_bottom
        rect = image.get_rect(midbottom=(self.width / 2, bottom))
        self.screen.blit(image, rect)
        ratio = self.colors - count
        if count < COLORS and ratio > 0.02:
            outer = (ARCH_RADIUS - count * ARCH_BAND) * self.zoom
            inner = outer - ARCH_BAND * self.zoom
            start, sweep = 180 - ARCH_START, ratio * (180 - 2 * ARCH_START)
            steps = max(1, int(sweep / 4))
            angles = [math.radians(start - sweep * i / steps) for i in range(steps + 1)]
            points = []
            for radius, turns in ((outer, angles), (inner, angles[::-1])):
                for angle in turns:
                    x = self.width / 2 + radius * math.cos(angle)
                    points.append((x, bottom - radius * math.sin(angle)))
            pygame.draw.polygon(self.screen, RAINBOW[count], points)
        if count < COLORS:
            tip = self.rainbow_tip()
            size = 1 + round(2.5 + 2 * math.sin(6 * self.time))
            twinkle = create_twinkles(self.sparkles.size_of(size))[2]
            self.screen.blit(twinkle, twinkle.get_rect(center=tip))

    def _project_road(self) -> None:
        """Limits of the segments, from the closest one: (x, y, scale)"""
        ride = self.ride
        camera = ride.position - UNICORN_Z
        self.base = math.floor(camera / SEGMENT)
        ratio = camera / SEGMENT - self.base
        ground = ride.ground(ride.position)
        camera_y = ground + self.camera_height
        x = dx = 0.0
        self.limits = []
        for n in range(DRAW_SEGMENTS + 1):
            position = (self.base + n) * SEGMENT
            z = max((n - ratio) * SEGMENT, NEAREST)
            scale = self.focal / z
            y = self.horizon + (camera_y - ride.ground(position)) * scale
            self.limits.append((self.width / 2 + (x - self.camera_x) * scale, y, scale))
            if z >= UNICORN_Z:  # The unicorn is the reference
                dx += ride.curve(position)
                x += dx

    def project(self, position: float, x: float, height: float):
        """(x, y, scale) on the screen, None if it's not visible"""
        index, ahead = divmod(position / SEGMENT - self.base, 1.0)
        if not 0 <= index < DRAW_SEGMENTS:
            return None
        start, end = self.limits[int(index)], self.limits[int(index) + 1]
        # Perspective: the inverse of the scale is linear
        scale = 1 / ((1 - ahead) / start[2] + ahead / end[2])
        ratio = (scale - start[2]) / ((end[2] - start[2]) or 1.0)
        center = start[0] + (end[0] - start[0]) * ratio
        y = start[1] + (end[1] - start[1]) * ratio
        return center + x * scale, y - height * scale, scale

    def _get_items(self) -> List[tuple]:
        """Everything standing in the world, the furthest first"""
        ride = self.ride
        nearest = ride.position - UNICORN_Z + NEAREST + 1
        last = ride.position - UNICORN_Z + DRAW_SEGMENTS * SEGMENT
        first = bisect_left(self.scenery_positions, nearest)
        stop = bisect_left(self.scenery_positions, last)
        items = self.scenery[first:stop]
        for star in ride.stars:
            if star.position > last:
                break
            height = star.height + 2.4 + 0.5 * math.sin(4 * self.time + star.position)
            name = "heart" if star.heart else "star"
            items.append((star.position, name, star.x, height))
        for gap in ride.gaps:
            if gap.ring and nearest < gap.ring < last:
                items.append((gap.ring, "ring", ride.x * 0.8, 15.0))
        for position in ride.arches:
            if ride.position - 6 < position < last:
                items.append((position, "giant", 0.0, 0.0))
        # After the piece of road under its shadow
        items.append((ride.position - SEGMENT, "unicorn", 0.0, 0.0))
        if self.babies:
            for side in (-1, 1):
                items.append((ride.position + 8, "baby", side * 8.5, 0.0))
        return sorted(items, key=lambda item: -item[0])

    def _draw_world(self) -> None:
        """The road and the sprites, from the furthest ones"""
        items = self._get_items()
        following = 0
        top = DRAW_SEGMENTS
        for n in range(DRAW_SEGMENTS - 1, -1, -1):
            index = self.base + n
            hole = self._is_hole(index)
            # Thin pieces are drawn together
            thin = abs(self.limits[n][1] - self.limits[top][1]) < 2.5 * self.zoom
            if hole:
                top = n
            elif not thin or self._is_hole(index - 1) or n == 0:
                self._draw_road(n, top)
                top = n
            position = index * SEGMENT
            while following < len(items) and items[following][0] >= position:
                self._draw_item(*items[following])
                following += 1

    def _is_hole(self, index: int) -> bool:
        position = (index + 0.5) * SEGMENT
        end = self.ride.length + CASTLE_DISTANCE
        return position > end or self.ride.is_hole(position)

    def _draw_road(self, near: int, far: int) -> None:
        x1, y1, scale1 = self.limits[near]
        x2, y2, scale2 = self.limits[far]
        if y2 >= y1 or y2 > self.height:
            return  # Other side of a hill
        colors = self._road_colors(near, (self.base + near) // 2 % 2)
        bottom = y1 + 1
        limits = [-ROAD_WIDTH - BORDER]
        limits += [-ROAD_WIDTH + LANE * index for index in range(COLORS + 1)]
        limits.append(ROAD_WIDTH + BORDER)
        for left, right, color in zip(limits, limits[1:], colors):
            points = (
                (x1 + left * scale1, bottom),
                (x1 + right * scale1 + 1, bottom),
                (x2 + right * scale2 + 1, y2),
                (x2 + left * scale2, y2),
            )
            pygame.draw.polygon(self.screen, color, points)

    def _road_colors(self, n: int, parity: int) -> tuple:
        distance = n * SEGMENT - UNICORN_Z
        mask = 0
        for index, wave in enumerate(self.waves):
            if wave > distance and wave >= 0:
                mask |= 1 << index
        fade = min(self.theme_age / THEME_DURATION, 1.0)
        step = round(MIX_STEPS * fade)
        return road_colors(n, parity, mask, self.previous_theme, self.theme, step)

    def _draw_item(self, position: float, name: str, x: float, height: float) -> None:
        projection = self.project(position, x, height)
        if projection is None:
            return
        if name == "unicorn":
            self._draw_unicorn()
        elif name == "giant":
            self._draw_giant_rainbow(position)
        elif name == "baby":
            self._draw_baby(projection, x)
        else:
            sprite = self.sprites[name]
            # The big ones have already left the screen
            nearest = 32 if "cloud" in name else 20
            if projection[2] < self.focal / nearest:
                sprite.draw(self.screen, *projection, self.focal)

    def _draw_giant_rainbow(self, position: float) -> None:
        """Only its top can be seen from above: a band of the screen for each color"""
        x, y, scale = self.project(position, 0.0, 4.0 - self.ride.ground(position))
        radius = GIANT_RADIUS * scale
        band = GIANT_BAND * scale
        distance = self.focal / scale
        fade = min(max((DRAW_SEGMENTS * SEGMENT - distance) / 110, 0.0), 1.0)
        haze = THEMES[self.theme].haze
        half = min(radius, self.width / 2 + abs(x - self.width / 2))
        steps = 22
        offsets = [half * (2 * i / steps - 1) for i in range(steps + 1)]
        center = y + radius
        edges = []
        sea = y + 29 * scale
        for index in range(COLORS + 1):
            size = radius - index * band
            heights = [math.sqrt(max(size * size - dx * dx, 0.0)) for dx in offsets]
            edges.append(
                [(x + dx, min(center - h, sea)) for dx, h in zip(offsets, heights)]
            )
        for upper, lower, color in zip(edges, edges[1:], RAINBOW):
            if min(point[1] for point in upper) > self.height:
                break
            points = upper + lower[::-1]
            pygame.draw.polygon(self.screen, mix(haze, color, 0.92 * fade), points)

    def _draw_baby(self, projection: tuple, x: float) -> None:
        frames = self.baby_images[0 if x < 0 else 1]
        phase = self.time * 1.6 + (0.5 if x > 0 else 0)
        image = frames[int(phase * 6) % 6]
        jump = 46 * abs(math.sin(math.pi * phase)) * self.body_zoom
        rect = image.get_rect(midbottom=(projection[0], projection[1] - jump))
        self.screen.blit(image, rect)

    def _draw_unicorn(self) -> None:
        ride = self.ride
        x, ground, scale = self.project(ride.position, ride.x, 0.0)
        y = ground - ride.height * scale
        self.unicorn_position = (x, y)
        flying = ride.flying and ride.height > 1.5
        if not ride.is_hole(ride.position):
            size = max(0.4, 1 - abs(ride.height) / 22)
            shadow = pygame.Rect(
                0, 0, 190 * size * self.body_zoom, 34 * size * self.body_zoom
            )
            shadow.center = (x, ground)
            pygame.draw.ellipse(self.screen, (150, 120, 190), shadow)
        phases = FLIGHT_PHASES if flying else GALLOP_PHASES
        tilt = min(TILTS, key=lambda tilt: abs(tilt - self.tilt))
        if ride.leap and ride.leap.bounce and ride.leap.bounced:  # Funny wobble
            tilt = TILTS[int(2.5 + 2.4 * math.sin(14 * self.time))]
        phase = int(self.gallop * phases)
        image, offset = self.unicorns[flying, phase, self.look, tilt]
        body = pygame.Vector2(x, y - UNICORN_GROUND * self.body_zoom)
        self._draw_wings(body, tilt)
        center = body - offset
        self.screen.blit(image, image.get_rect(center=center))

    def _draw_wings(self, body: pygame.Vector2, tilt: float) -> None:
        size = round(self.wings * WING_SIZES)
        if size == 0:
            return
        beat = 0.5 + 0.5 * math.sin(2 * math.pi * self.time / 0.62)
        phase = round(beat * (WING_PHASES - 1))
        for side in (-1, 1):
            image = self.wing_images[phase, size, side]
            start = pygame.Vector2(side * 34, -28).rotate(tilt) * self.body_zoom + body
            if side == 1:
                rect = image.get_rect(midleft=start)
            else:
                rect = image.get_rect(midright=start)
            self.screen.blit(image, rect)

    def _draw_flying_stars(self) -> None:
        if not self.flying_stars:
            return
        target = pygame.Vector2(self.rainbow_tip())
        for x, y, ratio, heart in self.flying_stars:
            start = pygame.Vector2(x, y)
            position = start.lerp(target, ratio * ratio)
            side = 1 if x < self.width / 2 else -1
            position.x -= side * 130 * self.zoom * math.sin(math.pi * ratio)
            image = self.heart_icon if heart else self.star_icon
            self.screen.blit(image, image.get_rect(center=position))


@lru_cache(maxsize=4000)
def road_colors(n: int, parity: int, mask: int, previous: int, theme: int, step: int):
    """Colors of the strips from left to right, border included, fading in the distance"""
    haze = mix(THEMES[previous].haze, THEMES[theme].haze, step / MIX_STEPS)
    night = THEMES[previous].night
    night += (THEMES[theme].night - night) * step / MIX_STEPS
    far = min(1.0, max(0.0, n / DRAW_SEGMENTS - 0.12) * 1.25)
    contrast = parity * (1 - far)
    colors = []
    for index, color in enumerate(RAINBOW):
        if mask & (1 << index):
            color = mix(color, WHITE, 0.1 + 0.16 * contrast)
        else:
            color = mix(PEARL[index % 2], (206, 190, 236), 0.35 * contrast)
            color = mix(color, (120, 110, 200), 0.3 * night)
        colors.append(mix(color, haze, far**1.3))
    border = mix((255, 255, 255), (255, 214, 110), contrast)
    border = mix(border, haze, far**1.3)
    return (border, *colors, border)


class UnicornScene(WorldScene):
    MUSIC = "music_unicorn"
    HINT = MOVE_SIDE
    HINT_Y = 0.115  # The unicorn is at the bottom
    SOUNDS = (
        "shimmer_win",
        "sparkle",
        "magic",
        "whoosh",
        "boing",
        "land",
        "hoof",
        *(f"chime_{index}" for index in range(CHIMES)),
    )

    def load(self) -> None:
        self.ride = Ride(self.duration)
        self.view = UnicornView(self.screen, self.ride)
        self.gift_time = 0.0

    def play(self, dt: float, playing: bool) -> None:
        ride, motion = self.ride, self.motion
        arms = (motion.is_raised(LEFT) + motion.is_raised(RIGHT)) / 2
        if motion.jumped:
            arms = 1.0
        side = 1.35 * motion.side + 0.5 * motion.lean
        if self.over:
            self._finish(dt)
        for event in ride.update(dt, side, arms, playing):
            self._handle(event)
        self.view.update(dt)
        self.score = ride.collected
        if ride.done and not self.over:
            self.view.babies = True
            self.win(3 if ride.colors >= COLORS - 2 else 2)

    def _finish(self, dt: float) -> None:
        """The last colors appear one after the other"""
        self.gift_time += dt
        if self.gift_time > 0.3:
            self.gift_time = 0.0
            if self.ride.give_color():
                self._handle(COLOR)

    def _handle(self, event: str) -> None:
        zoom = self.zoom
        x, y = self.view.unicorn_position
        middle = (x, y - 190 * self.view.body_zoom)
        if event == STAR:
            play_sound(f"chime_{min(self.ride.combo, CHIMES) - 1}")
            self.view.add_flying_star(self.ride.combo % 2 == 0)
            self.particles.burst(middle, GOLDEN, 8, 320 * zoom, 8 * zoom, 0.45)
        elif event == COLOR:
            play_sound("magic")
            color = RAINBOW[min(int(self.ride.colors), COLORS) - 1]
            self.particles.burst(middle, [color, WHITE], 36, 700 * zoom, 11 * zoom, 0.8)
        elif event in (LEAP, FLIGHT):
            play_sound("magic" if event == FLIGHT else "whoosh")
            self._add_sparkles(middle, 24)
        elif event == RING:
            play_sound("sparkle")
            self.particles.burst(middle, RAINBOW, 44, 800 * zoom, 10 * zoom, 0.8)
        elif event == ARCH:
            play_sound("whoosh")
            self._add_sparkles(middle, 30)
        elif event == BOUNCE:
            play_sound("boing")
            clouds = [WHITE, (244, 226, 250), (226, 206, 246)]
            self.particles.burst((x, y), clouds, 34, 520 * zoom, 20 * zoom, 0.8)
        elif event == LAND:
            play_sound("land")
            self._add_sparkles((x, y), 16)
        elif event == HINT:
            leaps = self.ride.gaps.index(self.ride.next_gap)
            if leaps < 2 or self.ride.help > 0 or self.ride.next_gap.long:
                self.show_hint(ARMS_UP, 3.0)

    def _add_sparkles(self, position, count: int) -> None:
        for _ in range(count):
            self.view.sparkles.add(*position, 420)

    def draw_world(self) -> None:
        self.view.draw()

    def autopilot(self, body: FakeBody) -> None:
        ride = self.ride
        ahead = (s for s in ride.stars if s.position > ride.position + 8)
        star = next(ahead, None)
        if star:
            body.side = min(max(star.x / MAX_X / 1.35, -1.0), 1.0)
        gap = ride.next_gap
        ready = gap is not None and gap.start - 42 < ride.position < gap.end - 30
        body.hands = UP if ready else DOWN

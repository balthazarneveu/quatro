"""A penguin slides down the snowy hills on its sledge, and takes the little ones home."""

import math
import random
from functools import lru_cache
from typing import Callable, List, Optional, Sequence, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.penguin_world import (
    ARRIVAL,
    BABY,
    BANK_HEIGHT,
    FISH,
    FLOOR,
    HEAP,
    JUMP,
    LAND,
    NIGHT,
    SEGMENT,
    SNOWMAN,
    SNOWY_DURATION,
    SPEED,
    TRICK,
    TRICK_DURATION,
    TURBO,
    Slope,
    bank_height,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import penguin_sprites as sprites
from quatro.graphics.depth_sprite import DepthSprite, fog_amount
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE
from quatro.sound.sound import play_sound

CAMERA_Z = 20.0  # Behind the sledge
FOCAL = 700.0
PENGUIN_Y = 0.67  # Relative to the height of the screen
HORIZON = 0.325  # When the slope is flat
FOLLOW = 0.45  # The camera moves less than the sledge
DRAW_SEGMENTS = 52
DETAILED_SEGMENTS = 22  # The furthest ones are simpler
PAIRED_SEGMENTS = 22  # Further, two by two
NEAR = 6.0
RESOLUTION = 52.0  # Pixels of the pictures of the penguins per unit
MAX_TILT = 26  # degrees
AURORA_FRAMES, AURORA_PERIOD = 16, 5.5  # seconds
NUM_FLAKES = 46
IDLE_DELAY = 9.0

POWDER = [(255, 255, 255), (206, 226, 250), (176, 204, 240)]
GOLD = [(255, 236, 150), (255, 200, 70), (255, 255, 255)]
RAINBOW = ((255, 110, 120), (255, 180, 80), (255, 236, 110), (120, 226, 140))
RAINBOW += ((110, 190, 255), (190, 140, 255))
MELODY = tuple(f"chime_{index}" for index in range(5))

HAZES = ((218, 236, 250), (250, 206, 192), (72, 106, 166))
LIGHTS = ((252, 254, 255), (255, 236, 222), (168, 196, 242))
SHADOWS = ((150, 188, 234), (178, 140, 200), (62, 82, 156))
ICE = ((178, 232, 252), (222, 190, 240), (110, 160, 236))
TINTS = (None, (255, 226, 222), (136, 156, 224))  # Of the sprites
# The section of the slope: limits of the strips, and light falling on them
EDGES = (-15.5, -13.8, -11.6, -9.0, 9.0, 11.6, 13.8, 15.5)
FAR_STRIPS = ((0, 3, 1), (3, 4, 3), (4, 7, 5))  # First and last edges, color
EDGE_HEIGHTS = tuple(bank_height(edge) for edge in EDGES)
NEAR_STRIPS = tuple((index, index + 1, index) for index in range(7))
STRIP_LIGHTS = (0.42, 0.28, 0.5, 0.78, 0.92, 1.0, 0.96)
PLATEAU, TRACK, RAMP, CHEVRON = 7, 8, 9, 10  # After the strips
SLOPE_LIGHTS = 7  # The steep parts are darker
ARCH = ((15.5, 5), (18, 14), (15, 23), (8, 30), (0, 32.5))
ARCH += tuple((-x, y) for x, y in ARCH[-2::-1])
TUNNEL_COLORS = ((96, 176, 236), (70, 142, 218), (126, 204, 248), (92, 150, 232))
DECORATION = (
    ("fir0", "fir1", "fir0", "fir1", "bear", "fir0", "fir1", "igloo"),
    ("fir1", "fir0", "cabin", "fir1", "fir0", "fir1", "bear", "fir0"),
    ("fir0", "lantern", "fir1", "igloo", "lantern", "fir0", "fir1", "lantern"),
)
WIDTHS = {  # Of the sprites, in units
    "fir0": 12.0,
    "fir1": 15.0,
    "bear": 8.0,
    "igloo": 15.0,
    "cabin": 16.0,
    "lantern": 7.5,
    "tree": 24.0,
    SNOWMAN: 6.6,
    HEAP: 5.6,
    FISH: 3.3,
    "flag0": 3.0,
    "flag1": 3.0,
}


def mix(color, other, ratio: float) -> Tuple[int, int, int]:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


@lru_cache(maxsize=70)
def rotate(image: pygame.Surface, angle: int) -> pygame.Surface:
    image = pygame.transform.rotozoom(image, angle, 1.0)
    image.set_alpha(255, pygame.RLEACCEL)
    return image


class SlopeView:
    """Draws the slope, the landscape and the sprites standing there"""

    def __init__(self, screen: pygame.Surface, slope: Slope):
        self.screen = screen
        self.slope = slope
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        self.time = 0.0
        self.turn = 0.0  # Of the landscape, in pixels
        self.pitch = 0.28
        self.camera_x = 0.0
        self.sky_y = HORIZON * self.height
        self.camera_height = 15.0
        self._load_landscapes()
        self._load_colors()
        self._load_sprites()
        self.flakes = [self._create_flake(random.random()) for _ in range(NUM_FLAKES)]

    def _load_landscapes(self) -> None:
        width, height = self.width, self.height
        self.sky_height = int(0.35 * height)
        sky_size = 2 * width, self.sky_height
        self.skies = [sprites.create_sky(mood, *sky_size) for mood in (0, 1)]
        self.aurora = sprites.create_aurora(width, self.sky_height, AURORA_FRAMES)
        self.land_horizon = int(0.17 * height)  # In the pictures of the mountains
        size = 3 * width // 2, int(0.95 * height), self.land_horizon
        self.lands = [sprites.create_landscape(mood, *size) for mood in range(3)]

    def _load_colors(self) -> None:
        """colors[mood][distance][light of the slope][parity][strip]"""
        self.colors = []
        for haze, light, shadow, ice in zip(HAZES, LIGHTS, SHADOWS, ICE):
            by_distance = []
            for n in range(DRAW_SEGMENTS + 1):
                fog = fog_amount(n * SEGMENT)
                by_light = []
                for level in range(SLOPE_LIGHTS):
                    steep = 0.42 * (level / (SLOPE_LIGHTS - 1) - 0.5)
                    row = []
                    for dark in (0.0, 0.045):
                        lights = [s + steep - dark for s in (*STRIP_LIGHTS, 0.84)]
                        lights.append(lights[3] - 0.24)
                        lights = [min(max(value, 0.0), 1.0) for value in lights]
                        colors = [mix(shadow, light, value) for value in lights]
                        colors.append(mix(ice, (255, 255, 255), 0.2 + 5 * dark))
                        colors.append((255, 120, 130))
                        row.append([mix(color, haze, fog) for color in colors])
                    by_light.append(row)
                by_distance.append(by_light)
            self.colors.append(by_distance)

    def _load_sprites(self) -> None:
        images = {
            "fir0": sprites.create_fir(0),
            "fir1": sprites.create_fir(1),
            "bear": sprites.create_bear(),
            "cabin": sprites.create_cabin(),
            SNOWMAN: sprites.create_snowman(),
            HEAP: sprites.create_heap(),
            FISH: sprites.create_fish(),
            "flag0": sprites.create_flag(sprites.RED),
            "flag1": sprites.create_flag((90, 170, 250)),
        }
        igloos = [sprites.create_igloo(False), sprites.create_igloo(True)]
        shining = {
            "lantern": sprites.create_lantern(),
            "tree": sprites.create_fir(1, True),
        }
        babies = {}
        for index, hat in enumerate(sprites.HATS):
            for up in (0, 1):
                babies[f"baby{index}{up}"] = sprites.create_baby(hat, bool(up))
        colors = ((110, 210, 255), (190, 140, 255), (255, 150, 210))
        for index, color in enumerate(colors):
            shining[f"crystal{index}"] = sprites.create_crystal(color)
        self.sprites = []
        for mood, tint in enumerate(TINTS):
            used = {name: images[name] for name in images}
            used["igloo"] = igloos[mood > 0]
            used.update(babies)
            if tint:
                bright = (FISH, "igloo", *babies)
                used = {
                    name: image if name in bright else sprites.darken(image, tint)
                    for name, image in used.items()
                }
            used.update(shining)
            self.sprites.append(
                {
                    name: DepthSprite(
                        image, WIDTHS.get(name, 4.4), cache_size=90, fog_color=haze
                    )
                    for name, image in used.items()
                    for haze in (HAZES[mood],)
                }
            )
            for name in set(DECORATION[mood]):  # Avoid slowdowns while playing
                sprite = self.sprites[mood][name]
                for step in range(70):
                    scale = self.focal / 270 * math.exp(0.03 * step)
                    sprite.get(self._round_scale(scale), self.focal)

    def _create_flake(self, depth: float) -> List[float]:
        """Direction from the vanishing point, distance from 1 (far) to 0, size"""
        angle = random.uniform(0, 2 * math.pi)
        return [math.cos(angle), math.sin(angle), max(depth, 0.1), random.random()]

    def update(self, dt: float) -> None:
        slope = self.slope
        self.time += dt
        ratio = min(1.0, 3 * dt)
        here, ahead = slope.position, slope.position + 45
        start, end = slope.valley
        steep = (slope.height(here) - slope.height(ahead)) / 45
        flying = slope.jump is not None and slope.jump.giant
        if flying:
            steep = 0.1
        self.pitch += (min(max(steep, 0.0), 0.6) - self.pitch) * ratio
        self.sky_y = (HORIZON - 0.3 * self.pitch) * self.height
        # Lower in the sky: the world goes down when the penguin jumps
        rise = slope.air * (0.25 if flying else 0.45)
        penguin_y = PENGUIN_Y * self.height - rise * self.focal / CAMERA_Z
        self.camera_height = (penguin_y - self.sky_y) * CAMERA_Z / self.focal
        self.camera_x += (FOLLOW * slope.x - self.camera_x) * min(1.0, 8 * dt)
        self.turn -= slope.curve(here) * slope.speed * dt * 50 * self.zoom
        speed = slope.speed / SPEED
        for flake in self.flakes:
            flake[2] -= (0.12 + 0.5 * speed * flake[3]) * dt
            if flake[2] < 0.1:
                flake[:] = self._create_flake(1.0)

    def project(self, x: float, altitude: float, scale: float) -> Tuple[float, float]:
        """Only right next to the sledge: the curves are ignored"""
        camera_y = self.slope.altitude + self.camera_height
        return (
            self.width / 2 + (x - self.camera_x) * scale,
            self.sky_y + (camera_y - altitude) * scale,
        )

    def draw(self, draw_group: Callable[[], Sequence[Tuple[float, Callable]]]) -> None:
        """draw_group: returns the things next to the sledge: (scale, function)"""
        slope = self.slope
        mood = slope.mood(slope.position + 40)
        camera_position = slope.position - CAMERA_Z
        base = math.floor(camera_position / SEGMENT)
        ratio = camera_position / SEGMENT - base
        limits = self._project_limits(base, ratio)
        self._draw_landscape(mood, self._ground_top(base, limits))
        elements = self._place_elements(base)
        near_elements = list(draw_group())
        for n in range(DRAW_SEGMENTS - 1, -1, -1):
            index = base + n
            length = self._merge(index, n)
            if length:
                self._draw_segment(limits[n], limits[n + length], index, n)
            for ahead, name, offset, height in elements.get(index, ()):
                start, end = limits[n], limits[n + 1]
                # Perspective: the inverse of the scale is linear
                scale = 1 / ((1 - ahead) / start[2] + ahead / end[2])
                part = (scale - start[2]) / ((end[2] - start[2]) or 1.0)
                x = start[0] + (end[0] - start[0]) * part + offset * scale
                y = start[1] + (end[1] - start[1]) * part - height * scale
                sprite = self.sprites[slope.mood(index * SEGMENT)][name]
                if scale > self.focal / CAMERA_Z:
                    draw = self._later(sprite, x, y, scale)
                    near_elements.append((scale, draw))
                else:
                    self._draw_sprite(sprite, x, y, scale)
        for _, draw in sorted(near_elements, key=lambda element: element[0]):
            draw()
        self._draw_flakes()

    def _merge(self, index: int, n: int) -> int:
        """Number of segments drawn at once: 0 if already drawn with the previous one"""
        slope = self.slope
        start, end = slope.valley
        special = slope.in_tunnel(index * SEGMENT, 2 * SEGMENT)
        if special or start < (index + 2) * SEGMENT and index * SEGMENT <= end:
            return 1
        if index % 2:
            return 0 if n > PAIRED_SEGMENTS else 1
        return 2 if PAIRED_SEGMENTS <= n < DRAW_SEGMENTS - 1 else 1

    def _later(self, *args) -> Callable:
        return lambda: self._draw_sprite(*args)

    def _ground_top(self, base: int, limits) -> int:
        """Nothing else is visible below"""
        start, end = self.slope.valley
        if start - DRAW_SEGMENTS * SEGMENT < base * SEGMENT < end:
            return self.height
        margin = 70 * self.zoom  # The banks do not hide each other exactly
        return min(int(min(y for _, y, _ in limits) + margin), self.height)

    def _draw_landscape(self, mood: int, bottom: int) -> None:
        if mood == NIGHT:
            frame = int(self.time / AURORA_PERIOD * AURORA_FRAMES) % AURORA_FRAMES
            sky = self.aurora[frame]
            self.screen.blit(sky, (0, 0), (0, 0, self.width, self.sky_y))
        else:
            self._blit_around(self.skies[mood], 0.4 * self.turn, 0, self.sky_y)
        y = round(self.sky_y) - self.land_horizon
        land = self.lands[mood]
        end = y + land.get_height()
        if end < bottom:
            color = sprites.VALLEYS[mood][-1]
            self.screen.fill(color, (0, end, self.width, self.height))
        self._blit_around(land, self.turn, y, bottom)

    def _blit_around(self, image, x: float, y: int, bottom: float) -> None:
        width = image.get_width()
        x = int(x) % width
        for left in (x - width, x):
            if left < self.width:
                self.screen.blit(image, (left, y), (0, 0, width, bottom - y))

    def _project_limits(self, base: int, ratio: float) -> List[Tuple]:
        """Center and scale of the limits of the segments, from the closest one"""
        slope = self.slope
        camera_y = slope.altitude + self.camera_height
        center = self.width / 2
        x = dx = 0.0
        limits = []
        for n in range(DRAW_SEGMENTS + 1):
            index = max(base + n, 0)
            distance = (n - ratio) * SEGMENT
            scale = self.focal / max(distance, NEAR)
            y = self.sky_y + (camera_y - slope.heights[index]) * scale
            limits.append((center + (x - self.camera_x) * scale, y, scale))
            if distance >= CAMERA_Z:  # The sledge is the reference
                dx += slope.curves[index]
                x += dx
        return limits

    def _draw_segment(self, start, end, index: int, n: int) -> None:
        slope = self.slope
        position = index * SEGMENT
        valley_start, valley_end = slope.valley
        if valley_start <= position < valley_end:
            return
        x1, y1, scale1 = start
        x2, y2, scale2 = end
        if position == valley_end:
            self._draw_cliff(y1, scale1, n)
        tunnel = slope.in_tunnel(position)
        if tunnel:
            self._draw_tunnel(start, end, index, n)
        top = y2 - BANK_HEIGHT * scale2
        if top >= y1 or top > self.height:
            return
        visible = y2 < y1
        screen = self.screen
        index = max(index, 0)
        drop = (slope.heights[index] - slope.heights[index + 1]) / SEGMENT
        level = int(min(max(1 - drop / 0.56, 0.0), 0.99) * SLOPE_LIGHTS)
        colors = self.colors[slope.mood(position)][n][level][(index // 2) % 2]
        edges = []
        for edge, height in zip(EDGES, EDGE_HEIGHTS):
            bottom = (x1 + edge * scale1, y1 - height * scale1 + 1)
            edges.append((bottom, (x2 + edge * scale2, y2 - height * scale2)))
        if not tunnel:
            width, color = self.width, colors[PLATEAU]
            for (near, far), side in ((edges[0], -1), (edges[-1], width + 1)):
                if far[1] < near[1]:
                    points = [near, far, (side, far[1]), (side, near[1])]
                    pygame.draw.polygon(screen, color, points)
        detailed = n < DETAILED_SEGMENTS
        for first, last, color in NEAR_STRIPS if detailed else FAR_STRIPS:
            (near1, far1), (near2, far2) = edges[first], edges[last]
            if color != 3 or visible:
                points = (near1, far1, far2, near2)
                pygame.draw.polygon(screen, colors[color], points)
        if visible:
            self._draw_details(start, end, index, n, colors)

    def _draw_details(self, start, end, index: int, n: int, colors) -> None:
        """Tracks of other sledges, ramps, and small bumps showing the speed"""
        x1, y1, scale1 = start
        x2, y2, scale2 = end
        screen = self.screen

        def strip(left1, right1, left2, right2, color):
            points = [
                (x1 + left1 * scale1, y1 + 1),
                (x1 + right1 * scale1, y1 + 1),
                (x2 + right2 * scale2, y2),
                (x2 + left2 * scale2, y2),
            ]
            pygame.draw.polygon(screen, color, points)

        before_jump = self._segments_before_jump(index)
        if before_jump is not None:
            strip(-FLOOR, FLOOR, -FLOOR, FLOOR, colors[RAMP])
            if before_jump % 2:
                return
            for shift in (-5.4, 0.0, 5.4):  # Arrows
                for side in (-1, 1):
                    a, b = sorted((shift + side * 2.2, shift + side * 1.2))
                    strip(a, b, *sorted((shift + side * 0.9, shift)), colors[CHEVRON])
            return
        if n < DETAILED_SEGMENTS:
            for phase, size in ((0.0, 4.5), (2.0, 6.0)):
                here = size * math.sin(index * 0.13 + phase)
                there = size * math.sin((index + 1) * 0.13 + phase)
                for gap in (-0.9, 0.9):
                    a, b = here + gap, there + gap
                    strip(a - 0.14, a + 0.14, b - 0.14, b + 0.14, colors[TRACK])
        if n < DETAILED_SEGMENTS and index % 2 == 0:
            for step in range(2):
                x = (index * 7919 + step * 5641) % 180 / 10 - 9
                rect = pygame.Rect(0, 0, 1.3 * scale1, 0.32 * scale1)
                rect.center = x1 + x * scale1, (y1 + y2) / 2
                pygame.draw.ellipse(screen, colors[TRACK], rect)
                pygame.draw.ellipse(screen, colors[5], rect.move(0, -rect.height / 2))

    def _segments_before_jump(self, index: int) -> Optional[int]:
        for jump in self.slope.jumps:
            before = jump.start / SEGMENT - index
            if 0 < before <= 4:
                return int(before)
        return None

    def _draw_cliff(self, y: float, scale: float, n: int) -> None:
        """Other side of the valley: an island floating in the night"""
        fog = fog_amount(n * SEGMENT)
        y -= BANK_HEIGHT * scale
        for layer, light in ((1.0, 0.0), (0.62, 0.22), (0.3, 0.5)):
            color = mix(SHADOWS[NIGHT], LIGHTS[NIGHT], light)
            points = [(self.width + 9, y), (-9, y)]
            for step in range(-12, 13):
                x = self.width / 2 + (step * 7 - self.camera_x) * scale
                size = 10 + 5 * math.sin(step * 2.3) + 4 * math.sin(step * 4.1)
                size += 9 * math.exp(-((step / 4) ** 2))
                points.append((x, y + layer * size * scale))
            pygame.draw.polygon(self.screen, mix(color, HAZES[NIGHT], fog), points)

    def _draw_tunnel(self, start, end, index: int, n: int) -> None:
        """Walls made of ice. The entrance is at the beginning of the first segment"""
        x1, y1, scale1 = start
        x2, y2, scale2 = end
        near = [(x1 + x * scale1, y1 - y * scale1) for x, y in ARCH]
        far = [(x2 + x * scale2, y2 - y * scale2) for x, y in ARCH]
        haze = HAZES[self.slope.mood(index * SEGMENT)]
        fog = min(1.2 * fog_amount(n * SEGMENT), 1.0)
        for facet in range(len(ARCH) - 1):
            color = TUNNEL_COLORS[(index * 3 + facet * 5 + index // 2) % 4]
            color = mix(color, (255, 255, 255), 0.05 * ((index * 7 + facet * 3) % 5))
            points = (near[facet], far[facet], far[facet + 1], near[facet + 1])
            pygame.draw.polygon(self.screen, mix(color, haze, fog), points)
        if any(index * SEGMENT == start for start, _ in self.slope.tunnels):
            self._draw_entrance(near, x1, y1, scale1, mix((0, 0, 0), haze, fog), fog)

    def _draw_entrance(self, arch, x, y, scale, haze, fog: float) -> None:
        """Iceberg with a hole"""

        def place(points):
            return [(x + a * scale, y - b * scale) for a, b in points]

        mood = self.slope.mood(self.slope.position)
        white = mix(LIGHTS[mood], HAZES[mood], fog)
        light = mix(mix(ICE[mood], LIGHTS[mood], 0.45), HAZES[mood], fog)
        dark = mix(mix(ICE[mood], SHADOWS[mood], 0.45), HAZES[mood], fog)
        outside = {-1: [(0, 47), (-16, 52), (-31, 40), (-48, 28), (-74, -2)]}
        outside[1] = [(0, 47), (11, 44), (27, 49), (44, 30), (78, -2)]
        middle = len(arch) // 2
        for side, color in ((1, dark), (-1, light)):
            inside = arch[: middle + 1] if side == 1 else arch[middle:][::-1]
            foot = place([(side * 15.5, -2)])
            points = place(outside[side]) + foot + list(inside)
            pygame.draw.polygon(self.screen, color, points)
        facets = ((-31, 40), (-22, 24), (-48, 28)), ((44, 30), (30, 14), (27, 49))
        for facet in facets:
            pygame.draw.polygon(self.screen, mix(light, dark, 0.45), place(facet))
        snow = [(-48, 28), (-31, 40), (-16, 52), (0, 47), (11, 44), (27, 49), (44, 30)]
        snow += [(37, 33), (29, 41), (22, 37), (12, 39), (3, 41), (-5, 40), (-15, 45)]
        snow += [(-24, 36), (-33, 34), (-40, 27)]
        pygame.draw.polygon(self.screen, white, place(snow))
        thickness = max(2, round(1.5 * scale))
        if thickness < 200:
            pygame.draw.lines(self.screen, white, False, arch, thickness)
        for a, b, size in (
            (-9, 29, 6),
            (-4, 31, 8),
            (2, 32, 5),
            (7, 30, 8),
            (11, 26, 5),
        ):
            points = [(a - 1.3, b + 1), (a + 1.3, b + 1), (a, b - size)]
            pygame.draw.polygon(self.screen, white, place(points))

    def _place_elements(self, base: int) -> dict:
        """Segment -> list of (position in the segment, sprite, x, height)"""
        slope = self.slope
        elements: dict = {}

        def add(position, name, x, height=0.0):
            index, ahead = divmod(position / SEGMENT, 1.0)
            if base + 1 <= index < base + DRAW_SEGMENTS:
                elements.setdefault(int(index), []).append((ahead, name, x, height))

        valley_start, valley_end = slope.valley
        for index in range(max(base, 0), base + DRAW_SEGMENTS):
            position = index * SEGMENT
            if valley_start - 10 <= position <= valley_end:
                continue
            if slope.in_tunnel(position, SEGMENT):
                if index % 3 == 0 and slope.in_tunnel(position):
                    for side in (-1, 1):
                        name = f"crystal{(index // 3 + side) % 3}"
                        add(position, name, side * 13.6, bank_height(13.0))
            elif position > valley_end + 40:
                self._place_village(add, index)
            else:
                self._place_decoration(add, index)
        for item in slope.items:
            name, height = item.kind, item.height
            if item.kind == FISH:
                height += 0.9 + 0.5 * math.sin(self.time * 5 + item.position)
            elif item.kind == BABY:
                name = self._baby(item.hat, item.position)
                height += 0.9 * abs(math.sin(self.time * 6 + item.position))
            add(item.position, name, item.x, height + bank_height(item.x))
        for items in elements.values():  # The furthest first
            items.sort(key=lambda item: -item[0])
        return elements

    def _baby(self, hat: int, phase: float) -> str:
        return f"baby{hat}{int(self.time * 3 + phase) % 2}"

    def _place_decoration(self, add: Callable, index: int) -> None:
        position = index * SEGMENT
        mood = self.slope.mood(position)
        if index % 3 == 0:
            choice = (index * 7919) % 101
            for side in (-1, 1):
                names = DECORATION[mood]
                name = names[(choice + 3 * side) % len(names)]
                offset = 23 + (choice * (3 + side)) % 17
                if name == "lantern":
                    offset = 18.5
                add(position + 2, name, side * offset, BANK_HEIGHT)
        if index % 8 == 4:
            color = (index // 8) % 2
            for side in (-1, 1):
                add(position, f"flag{color}", side * 14.4, bank_height(14.4))

    def _place_village(self, add: Callable, index: int) -> None:
        """Lanterns, igloos and a cheering crowd"""
        position = index * SEGMENT
        end = round(self.slope.length / SEGMENT)
        for side in (-1, 1):
            if index % 2 == 0:
                hat = (index * 5 + side) % 6
                hop = 1.4 * abs(math.sin(self.time * 7 + index + side))
                x = side * (11.0 + (index * 3) % 4)
                add(position, self._baby(hat, index), x, hop + bank_height(x))
            if index % 4 == 1:
                add(position, "lantern", side * 17, BANK_HEIGHT)
            if index % 4 == 3:
                add(position, "igloo", side * (24 + index % 3 * 4), BANK_HEIGHT)
            if index % 5 == 0:
                add(position, "fir1", side * 40, BANK_HEIGHT)
        if index == end + 7:
            add(position, "tree", 0.0)
        if index == end + 5:
            for step in range(-3, 4):
                hop = 1.4 * abs(math.sin(self.time * 7 + step))
                add(
                    position + abs(step),
                    self._baby((step + 3) % 6, step),
                    step * 3.4,
                    hop,
                )

    def _round_scale(self, scale: float) -> float:
        """Fewer sizes are enough, above all when they are fast and big"""
        step = 0.08 if scale > self.focal / CAMERA_Z else 0.03
        return math.exp(round(math.log(scale) / step) * step)

    def _draw_sprite(self, sprite: DepthSprite, x: float, y: float, scale: float):
        half = sprite.image.get_width() / sprite.resolution * scale / 2
        if x + half < 0 or x - half > self.width or scale > self.focal / 9:
            return
        image = sprite.get(self._round_scale(scale), self.focal)
        self.screen.blit(image, image.get_rect(midbottom=(x, y + 1)))

    def _draw_flakes(self) -> None:
        """They come from the vanishing point"""
        slope = self.slope
        if slope.in_tunnel(slope.position):
            return
        center_x, center_y = self.width / 2, self.sky_y + 0.14 * self.height
        size = 0.09 * self.height
        fast = max(slope.tuck, min(slope.turbo, 1.0))
        stretch = (0.02 + 0.07 * fast) * slope.speed / SPEED
        for x, y, depth, kind in self.flakes:
            near = size / depth
            position = center_x + x * near, center_y + y * near
            width = max(2, round((2 + 3 * kind) * self.zoom * 0.5 / depth**0.6))
            if stretch > 0.03:
                far = size / (depth + stretch)
                start = center_x + x * far, center_y + y * far
                pygame.draw.line(self.screen, (255, 255, 255), start, position, width)
            else:
                pygame.draw.circle(self.screen, (255, 255, 255), position, width)


class PenguinScene(WorldScene):
    MUSIC = "music_penguin"
    HINT = MOVE_SIDE
    SOUNDS = (
        "shimmer_win",
        "snow",
        "whoosh",
        "land",
        "magic",
        "sparkle",
        "pop",
        *MELODY,
    )
    LOADING_COLOR = (150, 206, 246)

    def load(self) -> None:
        self.slope = Slope(self.duration)
        self.view = SlopeView(self.screen, self.slope)
        self._load_penguins()
        self.look, self.look_time = sprites.BACK, 0.0
        self.joining: List[list] = []  # Babies jumping to the train: [age, x, hat]
        self.hats: List[int] = []
        self.debris: List[list] = []  # Hats of the snowmen
        self.notes = 0  # Rising with the fish caught in a row
        self.since_fish = 0.0
        self.idle_time = 0.0
        self.last_steering = 0.0
        self.icon_pulse = 0.0
        self.party = 0.0  # Since the arrival

    def _load_penguins(self) -> None:
        scale = self.view.focal / CAMERA_Z / RESOLUTION

        def prepare(image):
            return pygame.transform.smoothscale_by(image, scale)

        self.penguins = {}
        for flutter in (0, 1):
            for look in range(4):
                for wings in range(3):
                    image = sprites.create_penguin(look, wings, flutter)
                    self.penguins[look, wings, flutter] = prepare(image)
        self.tucked = [
            prepare(sprites.create_tucked_penguin(flutter)) for flutter in (0, 1)
        ]
        self.hero = prepare(sprites.create_hero())
        width = 190 / RESOLUTION
        self.sliding = []
        for hat in sprites.HATS:
            pair = [sprites.create_sliding_baby(hat, up) for up in (False, True)]
            self.sliding.append(
                [DepthSprite(i, width, False, cache_size=50) for i in pair]
            )
        size = self.zoom * 0.34
        self.icons = [
            pygame.transform.smoothscale_by(sprites.create_baby(hat, True), size)
            for hat in sprites.HATS
        ]
        self.dark_icon = self.icons[0].copy()
        self.dark_icon.fill((40, 60, 120, 90), special_flags=pygame.BLEND_RGBA_MULT)
        self.dark_icon.fill((40, 60, 120, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.top_hat = pygame.transform.smoothscale_by(
            sprites.create_top_hat(), 0.8 * self.zoom
        )
        self.star = pygame.transform.smoothscale_by(
            sprites.create_star(), 0.7 * self.zoom
        )

    @property
    def penguin_scale(self) -> float:
        return self.view.focal / CAMERA_Z

    @property
    def penguin_position(self) -> Tuple[float, float]:
        slope = self.slope
        bank = bank_height(slope.x) if slope.jump is None else 0.0
        return self.view.project(slope.x, slope.altitude + bank, self.penguin_scale)

    def play(self, dt: float, playing: bool) -> None:
        motion, slope = self.motion, self.slope
        steering = motion.side + 0.5 * motion.lean
        arms = motion.arms_up or motion.arms_wide
        events = slope.update(dt, steering, motion.crouch, arms, playing)
        self.view.update(dt)
        self.since_fish += dt
        self.look_time -= dt
        self.icon_pulse = max(0.0, self.icon_pulse - 2 * dt)
        for event, item in events:
            self._react(event, item)
        self._throw_snow(dt)
        self._move_debris(dt)
        for baby in self.joining:
            baby[0] += 2.2 * dt
        self.joining = [baby for baby in self.joining if baby[0] < 1]
        if self.look_time <= 0:
            self.look = sprites.BACK
            if abs(slope.tilt) > 0.3:
                self.look = sprites.RIGHT if slope.tilt > 0 else sprites.LEFT
        if playing:
            self._help(dt, steering)
        if slope.arrived:
            self.party += dt
            if self.party > 1.0 and playing:
                missing = slope.num_babies - slope.babies
                self.win(3 if missing <= 2 else 2)

    def _help(self, dt: float, steering: float) -> None:
        """Show the right gesture at the right time"""
        slope = self.slope
        jump = slope.jump or slope.next_jump()
        if jump and slope.tricks < 2:
            near = slope.jump or 0 < jump.start - slope.position < 30
            if near:
                self.show_hint(ARMS_UP, 0.3)
        moved = abs(steering - self.last_steering) > 0.25
        if moved:
            self.last_steering = steering
        self.idle_time = 0.0 if moved else self.idle_time + dt
        if self.idle_time > IDLE_DELAY and slope.jump is None:
            self.idle_time = 0.0
            self.show_hint(MOVE_SIDE)

    def _react(self, event: str, item) -> None:
        zoom = self.zoom
        x, y = self.penguin_position
        middle = x, y - 110 * zoom
        burst = self.particles.burst
        if event == FISH:
            self.notes = 0 if self.since_fish > 1.2 else min(self.notes + 1, 4)
            self.since_fish = 0.0
            play_sound(MELODY[self.notes])
            burst(middle, GOLD, 9, 380 * zoom, 8 * zoom, 0.5)
        elif event == TURBO:
            play_sound("whoosh")
            burst(middle, RAINBOW, 30, 620 * zoom, 9 * zoom, 0.7)
        elif event == BABY:
            play_sound("sparkle")
            hat = item.hat
            self.hats.append(hat)
            self.joining.append([0.0, item.x - self.slope.x, hat])
            self.icon_pulse = 1.0
            self._look_back(1.0)
            burst(middle, GOLD, 24, 520 * zoom, 9 * zoom, 0.7)
        elif event in (SNOWMAN, HEAP):
            play_sound("snow")
            count = 60 if event == SNOWMAN else 34
            burst((x, y - 60 * zoom), POWDER, count, 760 * zoom, 19 * zoom, 0.9)
            if event == SNOWMAN:
                self.debris.append(
                    [
                        x,
                        y - 200 * zoom,
                        random.choice((-260, 260)) * zoom,
                        -760 * zoom,
                        0,
                    ]
                )
        elif event == JUMP:
            play_sound("whoosh")
            burst((x, y), POWDER, 36, 560 * zoom, 14 * zoom, 0.7)
            if self.slope.jump and self.slope.jump.giant:
                play_sound("magic")
        elif event == TRICK:
            play_sound("sparkle")
            burst(middle, RAINBOW, 34, 700 * zoom, 10 * zoom, 0.8)
        elif event == LAND:
            play_sound("land")
            burst((x, y), POWDER, 54, 700 * zoom, 16 * zoom, 0.8)
            self._look_back(0.9)
        elif event == ARRIVAL:
            play_sound("magic")

    def _look_back(self, duration: float) -> None:
        self.look, self.look_time = sprites.FACE, duration

    def _throw_snow(self, dt: float) -> None:
        slope, zoom = self.slope, self.zoom
        if slope.jump is not None or slope.speed < 8:
            return
        x, y = self.penguin_position
        amount = 0.25 + 1.6 * abs(slope.tilt) + 0.8 * slope.tuck
        if random.random() < 40 * amount * dt:
            side = -1 if slope.tilt > 0 else 1
            if abs(slope.tilt) < 0.15:
                side = random.choice((-1, 1))
            count = 1 + round(3 * abs(slope.tilt))
            start = x + side * 62 * zoom, y - 4 * zoom
            speed = (200 + 330 * abs(slope.tilt)) * zoom
            self.particles.burst(start, POWDER, count, speed, 13 * zoom, 0.6)

    def _move_debris(self, dt: float) -> None:
        for piece in self.debris:
            piece[0] += piece[2] * dt
            piece[1] += piece[3] * dt
            piece[3] += 1300 * self.zoom * dt
            piece[4] += 300 * dt
        self.debris = [p for p in self.debris if p[1] < 1.1 * self.height]

    def draw_world(self) -> None:
        self.view.draw(self._place_group)
        for x, y, _, _, angle in self.debris:
            image = rotate(self.top_hat, round(angle / 12) * 12 % 360)
            self.screen.blit(image, image.get_rect(center=(x, y)))

    def _place_group(self) -> List[Tuple[float, Callable]]:
        """Penguin and babies"""
        scale = self.penguin_scale
        group: List[Tuple[float, Callable]] = [(scale, self._draw_penguin)]
        for index, (position, x, air) in enumerate(self.slope.passengers()):
            distance = CAMERA_Z + position - self.slope.position
            waiting = len(self.slope.passengers()) - index <= len(self.joining)
            if not waiting:
                group.append(
                    (self.view.focal / distance, self._later(index, position, x, air))
                )
        return group

    def _later(self, *args) -> Callable:
        return lambda: self._draw_baby(*args)

    def _draw_shadow(self, x: float, altitude: float, scale: float, size: float):
        slope = self.slope
        start, end = slope.valley
        if start <= slope.position <= end:
            return
        rect = pygame.Rect(0, 0, size * scale, 0.26 * size * scale)
        rect.center = self.view.project(x, altitude, scale)
        mood = slope.mood(slope.position)
        color = mix(SHADOWS[mood], LIGHTS[mood], 0.25)
        pygame.draw.ellipse(self.screen, color, rect)

    def _draw_baby(self, index: int, position: float, x: float, air: float) -> None:
        slope = self.slope
        scale = self.view.focal / (CAMERA_Z + position - slope.position)
        ground = slope.height(position)
        bank = bank_height(x) if air < 1 else 0.0
        if air < 5:
            self._draw_shadow(x, ground + bank, scale, 2.3)
        wings_up = air > 1.5 or self.party > 0 or slope.turbo > 0
        sprite = self.sliding[self.hats[index]][wings_up]
        bounce = 0.12 * math.sin(self.time * 18 + index * 2)
        if self.over:
            bounce = 0.8 * abs(math.sin(self.time * 8 + index))
        wiggle = 0.25 * math.sin(self.time * 5 + index)
        center_x, y = self.view.project(x + wiggle, ground + air + bank + bounce, scale)
        # Still visible when the penguin dives
        y = max(y, self.penguin_position[1] + (26 + 30 * index) * self.zoom)
        image = sprite.get(scale, self.view.focal)
        self.screen.blit(image, image.get_rect(midbottom=(center_x, y + 0.3 * scale)))

    def _draw_penguin(self) -> None:
        slope, zoom = self.slope, self.zoom
        x, y = self.penguin_position
        scale = self.penguin_scale
        ground = slope.height(slope.position)
        if slope.jump is None:
            ground += bank_height(slope.x)
        self._draw_shadow(slope.x, ground, scale, 4.6 / (1 + 0.05 * slope.air))
        if slope.turbo > 0 or (slope.jump and slope.jump.giant):
            self._draw_rainbow(x, y)
        flutter = int(self.time * 9) % 2
        angle = round(-MAX_TILT * slope.tilt / 4) * 4
        if abs(angle) > 4:
            flutter = 0  # Fewer images to rotate
        if slope.trick > 0:
            ratio = 1 - slope.trick / TRICK_DURATION
            ratio = ratio * ratio * (3 - 2 * ratio)
            side = 1 if slope.tricks % 2 else -1
            image = self.penguins[sprites.BACK, sprites.UP, 0]
            turned = rotate(image, side * round(24 * ratio) * 15 % 360)
            center = x, y - image.get_height() / 2
            self.screen.blit(turned, turned.get_rect(center=center))
            for step in range(6):
                direction = pygame.Vector2(0, -170 * zoom).rotate(
                    side * -360 * ratio + step * 60
                )
                position = pygame.Vector2(center) + direction
                self.screen.blit(self.star, self.star.get_rect(center=position))
            return
        y -= 1.5 * zoom * slope.speed / SPEED * abs(math.sin(self.time * 22))
        if self.over:
            image = self.hero
            y -= 34 * zoom * abs(math.sin(self.time * 7))
        elif slope.tuck > 0.5 and slope.jump is None:
            image = self.tucked[flutter]
        else:
            wings = sprites.DOWN
            if slope.jump is not None:
                wings = sprites.UP if self.motion.arms_up else sprites.OPEN
            elif self.look == sprites.FACE or self.motion.arms_up:
                wings = sprites.UP
            elif self.motion.arms_wide or abs(slope.tilt) > 0.6:
                wings = sprites.OPEN
            image = self.penguins[self.look, wings, flutter]
        turned = rotate(image, angle)
        # Around the runners of the sledge
        center = pygame.Vector2(0, -image.get_height() / 2).rotate(-angle) + (x, y)
        self.screen.blit(turned, turned.get_rect(center=center))
        if slope.snowy > 0.1:
            self._draw_snow_on_penguin(x, y)

    def _draw_snow_on_penguin(self, x: float, y: float) -> None:
        ratio = min(self.slope.snowy / SNOWY_DURATION * 2, 1.0) * self.zoom
        for dx, dy, size in (
            (-30, -196, 17),
            (4, -210, 20),
            (34, -194, 15),
            (-44, -112, 15),
            (36, -98, 18),
            (-6, -76, 14),
        ):
            center = x + dx * self.zoom, y + dy * self.zoom
            pygame.draw.circle(self.screen, POWDER[1], center, (size + 3) * ratio)
            pygame.draw.circle(self.screen, POWDER[0], center, size * ratio)

    def _draw_rainbow(self, x: float, y: float) -> None:
        """Ribbon behind the sledge"""
        slope, zoom = self.slope, self.zoom
        fade = 1.0 if slope.jump else min(slope.turbo, 1.0)
        width = 13 * zoom * fade
        bottom = self.height + 10
        for index, color in enumerate(RAINBOW):
            shift = (index - 2.5) * width
            left, right = [], []
            for step in range(9):
                ratio = step / 8
                wave = 20 * zoom * ratio * math.sin(self.time * 7 - 5 * ratio)
                middle = x + wave + shift * (1 + 1.6 * ratio)
                row = y - 14 * zoom + (bottom - y) * ratio
                half = width * (1 + 1.6 * ratio) / 2 + 1
                left.append((middle - half, row))
                right.append((middle + half, row))
            pygame.draw.polygon(self.screen, color, left + right[::-1])

    def draw_hud(self) -> None:
        for age, x, hat in self.joining:  # Jumps over the sledge
            ratio = 1 - age
            sprite = self.sliding[hat][1]
            image = sprite.get(1.25 * self.penguin_scale, self.view.focal)
            left, top = self.penguin_position
            left += x * self.penguin_scale * ratio
            top += (70 - 330 * 4 * age * ratio * 0.8) * self.zoom
            self.screen.blit(image, image.get_rect(center=(left, top)))
        total = self.slope.num_babies
        step = min(66 * self.zoom, 0.96 * self.width / total)
        x = self.width / 2 - step * (total - 1) / 2
        y = 52 * self.zoom
        for index in range(total):
            image = self.dark_icon
            if index < len(self.hats):
                image = self.icons[self.hats[index]]
                if index == len(self.hats) - 1 and self.icon_pulse > 0:
                    size = 1 + 0.1 * round(8 * self.icon_pulse)
                    image = pygame.transform.scale_by(image, size)
            self.screen.blit(image, image.get_rect(center=(x + index * step, y)))

    def autopilot(self, body: FakeBody) -> None:
        slope = self.slope
        ahead = [
            item
            for item in slope.items
            if 2 < item.position - slope.position < 55
            and (item.kind != BABY or slope.babies < slope.num_babies)
        ]
        target = ahead[0].x if ahead else 0.0
        body.side = min(max(target / 12.5, -0.9), 0.9)
        body.hands = UP if slope.jump is not None else DOWN
        straight = (
            slope.next_jump() is not None
            and 0 < (slope.next_jump().start - slope.position) < 70
        )
        body.crouch = 0.8 if straight and slope.jump is None else 0.0

"""Moving water of a giant wave, seen from behind the surfer: open face, then barrel.

The wave is a tube of any shape, which goes away from the camera: for each pixel, its
direction around the vanishing point gives the place on the face of the wave, and its
distance to this point gives the depth. A small image is computed with tables, then enlarged.

Angles are in degrees: 0 = below the vanishing point, 90 = on the left (the wall of the
wave), 180 = above, -90 = the horizon, on the right.
"""

import math
from typing import Iterator, Optional, Sequence, Tuple

import numpy as np
import pygame

STEP = 5  # Size of the computed pixels, for a screen of 1280 lines
MARGIN = 37  # Computed pixels around the screen: the camera can move
CENTER = (0.52, 0.36)  # Vanishing point on the screen
SEA = 430.0  # Height of the camera above the sea, in pixels, at the depth 1
ANGLES = 1024  # Steps of the tables
TEXTURE = 512  # Texels
TEXEL = 2.6  # pixels
ALONG = 240.0  # Texels for one unit of depth
MAX_TRAIL_DEPTH = 2.0  # Longer than that, the trails would be seen twice
RINGS = 500  # Around the sun
NUM_STARS = 130
BAND = 24  # Columns computed together
LEVELS = 64  # Of light
RELIEFS = 128  # Levels of the texture
MAX_AGE = 0.25  # seconds, of a picture
DONE = object()

Color = Sequence[int]


def _noise(rng, low: float, high: float, stretch: float) -> np.ndarray:
    """Periodic texture, mean 0, deviation 1. stretch: along the second axis"""
    frequencies = np.fft.fftfreq(TEXTURE) * TEXTURE
    fx, fy = np.meshgrid(frequencies, frequencies * stretch, indexing="ij")
    radius = np.hypot(fx, fy)
    spectrum = np.fft.fft2(rng.standard_normal((TEXTURE, TEXTURE)))
    spectrum *= np.exp(-(((radius - (low + high) / 2) / (high - low)) ** 2) * 2)
    image = np.fft.ifft2(spectrum).real
    return (image - image.mean()) / image.std()


def _create_textures() -> Tuple[np.ndarray, np.ndarray]:
    """Veins of light, and soft ripples: 0 to 63"""
    rng = np.random.default_rng(3)
    veins = np.exp(-np.abs(_noise(rng, 6, 14, 2.4)) * 3.2)
    veins += 0.6 * np.exp(-np.abs(_noise(rng, 14, 26, 2.0)) * 3.5)
    veins = np.clip(veins / 1.35, 0, 1)
    ripples = np.clip(0.5 + 0.2 * _noise(rng, 4, 15, 3.0), 0, 1)
    return tuple((63 * layer).astype(np.uint8).ravel() for layer in (veins, ripples))


def gradient(stops: Sequence[Color], count: int) -> np.ndarray:
    places = np.linspace(0, 1, len(stops))
    ratios = np.linspace(0, 1, count)
    stops = np.array(stops, float)
    return np.stack([np.interp(ratios, places, stops[:, c]) for c in range(3)], -1)


class Light:
    """Colors of an hour of the day"""

    def __init__(self, water, foam, sky, sun, sun_place, sun_size=46.0, halo=1.0):
        """
        Args:
            water: from the dark trough to the water crossed by the sun
            sky: from the horizon to the top
            sun_place: relative to the vanishing point, in pixels
        """
        self.sky, self.sun = gradient(sky, 128), sun
        self.sun_place, self.sun_size, self.halo = sun_place, sun_size, halo
        self.palette = self._create_palette(np.array(foam, float), water)

    @staticmethod
    def _create_palette(foam: np.ndarray, water) -> np.ndarray:
        """For each light, then each relief"""
        levels = np.arange(LEVELS)[:, None] / (LEVELS - 1)
        relief = np.arange(RELIEFS)[None, :] / (RELIEFS - 1)
        # The veins catch more light
        light = np.clip(levels + 0.55 * (relief - 0.36) * (0.35 + levels), 0, 1)
        colors = gradient(water, 256)[(255 * light).astype(int)]
        white = np.clip((relief - 0.7) / 0.22, 0, 1)[..., None]
        shade = 0.72 + 0.28 * levels[..., None]
        return (colors + (foam * shade - colors) * white).reshape(-1, 3)


class WaveWater:
    """Change `curl`, `lip`, `mouth` and `camera`, then call `update` and `draw`.

    curl: 0 = open wave, 1 = barrel
    """

    def __init__(self, screen: pygame.Surface, lights: Sequence[Light]):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.size = round(self.width / self.zoom / STEP), round(1280 / STEP)
        self.small = pygame.Surface(self.size).convert()
        self.large = pygame.Surface((self.width, self.height)).convert()
        self.colors = np.zeros(self.size, np.uint32)
        self.foam = (70 * np.exp(-np.arange(ANGLES) / 9.0)).astype(np.int16)
        self.lights = lights
        self.hour = 0.0  # Index of the light, then of the next one...
        self.curl = 0.0
        self.mouth = 3.0  # Depth of the end of the barrel
        self.camera = pygame.Vector2()  # pixels
        self.swell = 0.0  # Moves the lip
        self.travel = self.climb = self.time = 0.0
        self.textures = _create_textures()
        self.trail = np.zeros(TEXTURE * TEXTURE, np.float32)
        self._prepare_maps()
        self._shown_hour = self._shown_curl = -1.0
        self._work: Optional[Iterator[None]] = None  # Started, to be finished
        self._start = -1.0  # Time of the last picture
        self._set_hour()
        self._shape()

    @property
    def center(self) -> pygame.Vector2:
        """Vanishing point, for a screen of 1280 lines"""
        width = self.width / self.zoom
        return pygame.Vector2(CENTER[0] * width, CENTER[1] * 1280) - self.camera

    def _prepare_maps(self) -> None:
        width, height = (side + 2 * MARGIN for side in self.size)
        center = CENTER[0] * self.size[0] * STEP, CENTER[1] * self.size[1] * STEP
        x = (np.arange(width) - MARGIN + 0.5) * STEP - center[0]
        y = (np.arange(height) - MARGIN + 0.5) * STEP - center[1]
        self.x, self.y = np.meshgrid(
            x.astype(np.float32), y.astype(np.float32), indexing="ij"
        )
        angle = np.degrees(np.arctan2(-self.x, self.y))  # -180 to 180
        angle = np.where(angle < -90, angle + 360, angle)
        self.angle_map = ((angle + 90) / 360 * (ANGLES - 1)).astype(np.intp)
        self.distance = np.hypot(self.x, self.y).astype(np.float32)
        height = np.clip(-self.y / 520, 0, 1) ** 0.8
        self.sky_level = (127 * height).astype(np.intp) * RINGS
        rng = np.random.default_rng(8)
        # Long thin clouds, which catch the color of the sun
        cloud = _noise(rng, 1, 7, 0.22)
        rows, columns = np.indices(height.shape) % TEXTURE
        cloud = np.clip(cloud[rows, columns] * 0.9 - 0.2, 0, 1) * (1 - height)
        self.clouds = 1 - 0.5 * cloud.astype(np.float32)
        rows = (height.shape[1] * 0.38 * rng.random(NUM_STARS)).astype(int)
        self.star_places = rng.integers(0, height.shape[0], NUM_STARS), rows
        self.star_lights = rng.uniform(0.25, 1.0, NUM_STARS)
        self.angles = np.linspace(-90, 270, ANGLES)

    def _set_hour(self) -> None:
        """Mix the colors of two lights. Only when they have changed"""
        hour = round(min(max(self.hour, 0.0), len(self.lights) - 1) * 50) / 50
        if hour == self._shown_hour:
            return
        self._shown_hour = hour
        index = min(int(hour), len(self.lights) - 2)
        ratio = hour - index
        first, second = self.lights[index : index + 2]

        def blend(a, b):
            a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
            return a + (b - a) * ratio

        def pack(colors):
            red, green, blue = (colors[..., c].astype(np.uint32) for c in range(3))
            return (red << 16) | (green << 8) | blue

        self.palette = pack(blend(first.palette, second.palette))
        place = blend(first.sun_place, second.sun_place)
        if (
            abs(first.sun_place[1] - second.sun_place[1]) > 200
        ):  # Sets, then the moon rises
            low = 130.0
            if ratio < 0.5:
                x, y = first.sun_place
                place = x, y + (low - y) * 2 * ratio
            else:
                x, y = second.sun_place
                place = x, y + (low - y) * 2 * (1 - ratio)
        self.sun_place = pygame.Vector2(*place)
        sun = blend(first.sun, second.sun)
        size = float(blend(first.sun_size, second.sun_size))
        halo = float(blend(first.halo, second.halo))
        # Everything with tables: there are many pixels
        levels = blend(first.sky, second.sky)
        far = np.arange(RINGS) * 2.0
        light = np.clip(
            halo * (0.75 * np.exp(-far / 90) + 0.35 * np.exp(-far / 330)), 0, 1
        )
        colors = levels[:, None] + (sun - levels[:, None]) * light[None, :, None]
        disc = np.clip((size - far) / 5 + 0.5, 0, 1)[None, :, None]
        colors = pack(colors + (np.minimum(sun + 20, 255) - colors) * disc).ravel()
        dx, dy = self.x - place[0], self.y - place[1]
        rings = np.sqrt(dx * dx + dy * dy) / 2
        edge = 0.5 * size + 4
        rings = np.where(rings > edge, np.maximum(rings * self.clouds, edge), rings)
        rings = np.minimum(rings, RINGS - 1).astype(np.intp)
        self.sky = colors.take(self.sky_level + rings)
        night = min(max(hour - len(self.lights) + 2, 0.0), 1.0)
        if night > 0.3:
            base = levels[self.sky_level[self.star_places] // RINGS]
            glow = self.star_lights[:, None] * (night - 0.3) / 0.7
            far = rings[self.star_places] > size  # Not in front of the moon
            stars = pack(base + (255 - base) * glow)
            self.sky[self.star_places] = np.where(
                far, stars, self.sky[self.star_places]
            )
        # Reflection of the sun on the sea
        spread = 26 + 0.34 * np.maximum(self.y, 0)
        column = np.exp(-((dx / spread) ** 2)) * (self.y > 0) * (24 * halo)
        self.glitter = column.astype(np.int16)

    # Shape of the wave

    def _shape(self) -> None:
        """Tables for each angle"""
        angles, curl = self.angles, round(self.curl * 200) / 200
        if curl == self._shown_curl:
            return
        self._shown_curl = curl
        flat = SEA / np.maximum(np.cos(np.radians(np.clip(angles, -89.9, 89.9))), 1e-3)
        wall = 490 - 105 * curl
        lean = np.clip(angles - 60, 0, 200)
        wall = wall + (1 - curl) * 1.1 * lean - 20 * curl * np.sin(np.radians(angles))
        # Soft minimum: the trough is round
        radius = (flat**-5.0 + wall**-5.0) ** (-1 / 5.0)
        self.radius = np.where(angles < -25, flat, radius).astype(np.float32)
        blend = np.clip((angles + 50) / 50, 0, 1)
        self.radius = (flat + (radius - flat) * blend).astype(np.float32)
        self.radius = np.minimum(self.radius, 60000)
        self.inverse = (1 / self.radius).astype(np.float32)
        x, y = -np.sin(np.radians(angles)), np.cos(np.radians(angles))
        x, y = x * self.radius, y * self.radius
        steps = np.hypot(np.diff(x), np.diff(y))
        middle = np.searchsorted(angles, 0)
        length = np.concatenate([[0], np.cumsum(np.minimum(steps, 400))])
        self.length = ((length - length[middle]) / TEXEL).astype(np.float32)
        # The water is thinner, and crossed by the light, near the lip
        high = np.clip((angles - 15) / 110, 0, 1)
        inside = np.clip((angles - 120) / 110, 0, 1)
        light = 13 + 34 * high**1.3 - 24 * curl * inside
        light += 7 * np.exp(-(((angles + 90) / 45) ** 2))
        self.light = light.astype(np.int16)

    def lip_angle(self, depth):
        """End of the water above, at this depth. Accepts an array"""
        ahead = depth * 2.6 + self.travel * 2.6
        wave = 4 * np.sin(ahead) + 2 * np.sin(2.3 * ahead + 1)
        wave = wave * np.minimum(1.0, 2 / depth) ** 2
        opened = 122 + 7 * self.swell + wave
        # Further than the mouth, the wave is not broken yet
        ratio = np.clip((self.mouth - depth) / (0.55 * self.mouth) + 0.5, 0, 1)
        ratio = ratio * ratio * (3 - 2 * ratio)
        closed = 104 + 136 * ratio + 0.8 * wave
        return opened + (closed - opened) * self.curl

    def radius_at(self, angle: float) -> float:
        return float(np.interp(angle, self.angles, self.radius))

    def project(self, angle: float, depth: float = 1.0) -> Tuple[float, float, float]:
        """(x, y, scale) on the screen, of a point of the wave"""
        radius = self.radius_at(angle) / depth
        turn = math.radians(angle)
        x = self.center.x - radius * math.sin(turn)
        y = self.center.y + radius * math.cos(turn)
        return x * self.zoom, y * self.zoom, self.zoom / depth

    def lip_places(self, depths: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """x and y on the screen of the end of the water"""
        angles = self.lip_angle(depths)
        radius = np.interp(angles, self.angles, self.radius) / depths
        turn = np.radians(angles)
        x = self.center.x - radius * np.sin(turn)
        y = self.center.y + radius * np.cos(turn)
        return x * self.zoom, y * self.zoom

    def slope(self, angle: float) -> float:
        """Of the water on the screen, in degrees: positive when it goes up on the left"""
        x1, y1, _ = self.project(angle - 2)
        x2, y2, _ = self.project(angle + 2)
        return math.degrees(math.atan2(y1 - y2, x1 - x2))

    # Trails

    def mark(self, angle: float, depth: float, size: float, strength: float) -> None:
        """Foam, or light in the night, which stays on the water. size: in pixels"""
        u = (depth + self.travel) * ALONG
        v = np.interp(angle, self.angles, self.length) + self.climb
        reach = max(1, math.ceil(2 * size / TEXEL))
        offsets = np.arange(-reach, reach + 1)
        du, dv = np.meshgrid(offsets, offsets, indexing="ij")
        spot = strength * np.exp(-(du**2 + dv**2) * (TEXEL / size) ** 2)
        rows = (int(u) + du) % TEXTURE
        index = (rows * TEXTURE + (int(v) + dv) % TEXTURE).ravel()
        self.trail[index] = np.maximum(self.trail[index], spot.ravel())

    # Each frame

    def update(self, dt: float, speed: float) -> None:
        """speed: in units of depth per second"""
        self.time += dt
        self.travel += speed * dt
        self.climb += 9 * speed * dt
        self.trail *= math.exp(-dt / 0.9)
        # The same texels come back later
        row = int((self.travel + MAX_TRAIL_DEPTH) * ALONG) % TEXTURE
        rows = (row + np.arange(max(2, math.ceil(speed * dt * ALONG) + 1))) % TEXTURE
        self.trail.reshape(TEXTURE, TEXTURE)[rows] = 0

    @staticmethod
    def _texels(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        index = u.astype(np.int32)
        index &= TEXTURE - 1
        index *= TEXTURE
        column = v.astype(np.int32)
        column &= TEXTURE - 1
        index += column
        return index.astype(np.intp)

    def _prepare_depths(self) -> None:
        """Tables for each depth, then for the height below the lip"""
        nearness = np.arange(256) / 110
        depths = 1 / np.maximum(nearness, 0.004)
        self.clear = (256 * np.clip(1.5 * nearness, 0, 1)).astype(np.int16)
        self.lip = self.lip_angle(depths) + 90
        self.lip = (self.lip / 360 * (ANGLES - 1)).astype(np.int16)
        self.glow = (np.exp(-2.6 * nearness) * (22 + 16 * self.curl)).astype(np.int16)
        recent = np.clip(3 * (MAX_TRAIL_DEPTH - depths), 0, 1)
        self.recent = recent.astype(np.float32)

    def _compute(self) -> Iterator[None]:
        """By bands: small arrays stay in the cache of the processor, twice as fast.

        Stops in the middle: both halves show the same moment.
        """
        self._prepare_depths()
        night = min(max(self.hour - (len(self.lights) - 2), 0.0), 1.0)
        self._moment = self.travel, self.climb, self.time, night
        pan_x = min(max(MARGIN + round(self.camera.x / STEP), 0), 2 * MARGIN)
        pan_y = min(max(MARGIN + round(self.camera.y / STEP), 0), 2 * MARGIN)
        rows = slice(pan_y, pan_y + self.size[1])
        for left in range(0, self.size[0], BAND):
            if left == BAND * round(self.size[0] / BAND / 2):
                yield
            right = min(left + BAND, self.size[0])
            columns = slice(pan_x + left, pan_x + right)
            # The sky above the wave is only copied
            coarse = columns, slice(rows.start, rows.stop, 8)
            angle = self.angle_map[coarse]
            nearness = self.distance[coarse] * self.inverse.take(angle)
            step = np.minimum(nearness * 110, 255).astype(np.intp)
            wet = (self.lip.take(step) > angle).any(axis=0)
            dry = max(0, 8 * (int(wet.argmax()) - 1))
            self.colors[left:right, :dry] = self.sky[columns, pan_y : pan_y + dry]
            band = self._compute_band((columns, slice(pan_y + dry, rows.stop)))
            self.colors[left:right, dry:] = band

    def _compute_band(self, window) -> np.ndarray:
        travel, climb, time, night = self._moment
        angle = self.angle_map[window]
        nearness = self.distance[window] * self.inverse.take(angle)  # 1 / depth
        np.maximum(nearness, 0.004, out=nearness)
        step = np.minimum(nearness * 110, 255).astype(np.intp)
        u = (1 / nearness + np.float32(travel % 64)) * np.float32(ALONG)
        v = self.length.take(angle) + np.float32(climb % TEXTURE)
        first = self._texels(u, v)
        flow = np.float32(70 * time % TEXTURE)
        second = self._texels(np.float32(1.5) * u, np.float32(1.5) * v + flow)
        veins, ripples = self.textures
        wavelets = ripples.take(second).astype(np.int16)
        relief = veins.take(first) + wavelets - 46
        relief = (relief * self.clear.take(step) >> 8) + 46
        below = self.lip.take(step) - angle.astype(np.int16)
        light = self.light.take(angle) + self.glow.take(step)
        light += (self.glitter[window] * wavelets) >> 5
        trail = self.trail.take(first) * self.recent.take(step)
        light += (trail * np.float32(18 + 34 * night)).astype(np.int16)
        relief += (trail * np.float32(80 - 66 * night)).astype(np.int16)
        relief += self.foam.take(np.maximum(below, 0))  # Under the lip
        np.clip(light, 0, LEVELS - 1, out=light)
        np.clip(relief, 0, RELIEFS - 1, out=relief)
        colors = self.palette.take(light.astype(np.intp) * RELIEFS + relief)
        np.copyto(colors, self.sky[window], where=below <= 0)
        return colors

    def _render(self) -> Iterator[None]:
        """New picture of the water, in two steps, or three when the colors change"""
        self._start = self.time
        shown = self._shown_hour
        self._set_hour()
        if self._shown_hour != shown:
            yield
        self._shape()
        yield from self._compute()
        pygame.surfarray.blit_array(self.small, self.colors)
        pygame.transform.smoothscale(self.small, self.large.get_size(), self.large)

    def draw(self) -> None:
        """One step at each frame: the whole picture would take too long"""
        if self.time - self._start > MAX_AGE:  # First picture, or after a pause
            for _ in self._render():
                pass
            self._work = None
        else:
            self._work = self._work or self._render()
            if next(self._work, DONE) is DONE:
                self._work = None
        self.screen.blit(self.large, (0, 0))

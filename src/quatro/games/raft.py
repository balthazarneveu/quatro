"""A red panda races on a raft down a giant natural waterslide, from waterfall to waterfall."""

import math
import random
from bisect import bisect_left
from concurrent.futures import Future, ThreadPoolExecutor
from functools import partial
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games import raft_world as world
from quatro.games.raft_world import CAMERA_BACK, RIM, WALL, Course, Race, ease
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import raft_sprites as sprites
from quatro.graphics.animation.raft_sprites import (
    BLOCK_ROWS,
    HORIZON,
    LEVEL_DEPTHS,
    LEVELS,
    PAD,
    RESOLUTION,
    ROWS,
)
from quatro.graphics.animation.unicorn_sprites import RAINBOW
from quatro.graphics.flight_view import POOL, run_together
from quatro.graphics.pictograms import ARMS_UP, CROUCH, FLAP, LEAN
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound
from quatro.system.disk_cache import cached

WHITE = (255, 255, 255)
WATER = [WHITE, (206, 248, 250), (130, 226, 232)]
PETALS = [(255, 120, 160), (255, 214, 90), WHITE]
LEAF_COLORS = [(122, 200, 90), (70, 160, 90), (186, 234, 130)]
WORKER = ThreadPoolExecutor(1)
CHIMES = tuple(f"chime_{index}" for index in range(5))

FOCAL = 700.0  # For a height of 1280 pixels
# The landscape is drawn in a reduced picture (even smaller at the bottom, where everything
# is close and blurry), with the help of a coarse grid of places in the texture
REDUCTION, NEAR_REDUCTION = 0.3, 0.2
CELL = 4  # Pixels of the reduced picture
MARGIN_X, MARGIN_Y = 48, 28
NEAREST, FURTHEST, NUM_RINGS = 4.5, 425.0, 50
FOG_START, FOG_END = 200.0, 420.0
BLURRY = 32.0  # Closer: a quarter of the resolution is enough
CEILING, VAULT = 24.0, 0.06  # Height of the roof = CEILING - VAULT * x²
NOTHING = 1e5
GRID_GAP = 4e5
RAFT_WIDTH = 9.0  # Units, for the whole image
TILT_STEP, MAX_TILT = 5, 60  # degrees
SPIN_FRAMES = 24
FRIEND_TILT, FRIEND_SIZE = 15, 0.1  # Steps
SCENERY_STEP = 14
STRIP = 14  # Pixels
PROP_STEP = 0.08  # Of the logarithm of the sizes
PROP_FADE, PROPS_END = 130.0, 210.0


def run_all(works: Sequence[Callable]) -> list:
    """Shared by three processors"""
    return [work.result() for work in [POOL.submit(work) for work in works]]


class Workshop:
    """Images resized by another processor: meanwhile, a similar one is used"""

    def __init__(self):
        self._images: Dict[tuple, pygame.Surface] = {}
        self._works: Dict[tuple, Future] = {}

    def get(self, key: tuple, others: Sequence[tuple], create: Callable):
        """others: keys of the images which can replace this one"""
        image = self._images.get(key)
        if image is not None:
            return image
        work = self._works.get(key)
        if work is None:
            other = next((k for k in others if k in self._images), None)
            if other is None:
                self._images[key] = image = create()
                return image
            self._works[key] = WORKER.submit(create)
            return self._images[other]
        if work.done():
            self._images[key] = image = self._works.pop(key).result()
            return image
        other = next((k for k in others if k in self._images), None)
        return self._images[other] if other else work.result()


def compress(image: pygame.Surface) -> pygame.Surface:
    """Faster to draw. In any thread"""
    image.set_alpha(255, pygame.RLEACCEL)
    pygame.Surface((1, 1)).blit(image, (0, 0))  # Compressed at the first use
    return image


class Prop:
    """Image of something standing along the slide, prepared for each distance"""

    def __init__(self, image: pygame.Surface, width: float, anchor: float = 0.97):
        self.image, self.width, self.anchor = image, width, anchor
        self._workshop = Workshop()

    def get(self, scale: float, focal: float) -> pygame.Surface:
        level = round(math.log(scale) / PROP_STEP)
        others = [(level + k,) for k in (-1, 1, -2, 2, -3)]
        create = partial(self._create, level, focal)
        return self._workshop.get((level,), others, create)

    def _create(self, level: int, focal: float) -> pygame.Surface:
        scale = math.exp(level * PROP_STEP)
        ratio = scale * self.width / self.image.get_width()
        size = [max(1, round(side * ratio)) for side in self.image.get_size()]
        image = pygame.transform.smoothscale(self.image, size)
        fade = (focal / scale - PROP_FADE) / (PROPS_END - PROP_FADE)
        if fade > 0:
            alpha = round(255 * max(1 - fade, 0.0))
            image.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
        return compress(image)

    def preload(self, focal: float, nearest: float) -> None:
        for level in range(
            round(math.log(focal / PROPS_END) / PROP_STEP),
            round(math.log(focal / nearest) / PROP_STEP),
        ):
            self.get(math.exp(level * PROP_STEP), focal)


class SlideView:
    """Draws the slide like a landscape of hills: for each column, the heights are projected
    from the closest to the furthest one. Exact silhouettes, and everything is textured.
    """

    def __init__(self, screen: pygame.Surface, course: Course):
        self.screen, self.course = screen, course
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.focal = FOCAL * self.zoom
        images = cached("raft-textures", partial(sprites.paint_textures, run_all))
        self.atlas = sprites.create_slide_atlas(images, run_all)
        create = partial(run_all, [partial(sprites.create_panorama, k) for k in (0, 1)])
        self.panoramas = cached("raft-valley", create)
        self.hour = 0
        size = self.size = tuple(round(REDUCTION * n) for n in screen.get_size())
        self.small_focal = REDUCTION * self.focal
        shape = size[1], size[0], 4
        self.sky_pixels = np.zeros(shape, np.uint8)
        self.pixels = np.zeros(shape, np.uint8)
        self.sky = pygame.image.frombuffer(self.sky_pixels, size, "BGRA")
        self.sky.set_alpha(None)
        self.land = pygame.image.frombuffer(self.pixels, size, "BGRA")
        self.near_pixels = np.zeros(
            [round(NEAR_REDUCTION * n) for n in (self.height, self.width)] + [4],
            np.uint8,
        )
        large = self.width, self.height
        self.large_pixels = np.zeros((*large[::-1], 4), np.uint8)
        self.picture = pygame.image.frombuffer(self.large_pixels, large, "BGRA")
        self.picture.set_alpha(None)
        self.rainbow = sprites.create_rainbow(round(660 * REDUCTION * self.zoom))
        self.columns = (
            np.arange(-MARGIN_X, 720 * REDUCTION + MARGIN_X + 1, CELL) * self.zoom
        )
        self.rows = (
            np.arange(-MARGIN_Y, 1280 * REDUCTION + MARGIN_Y + 1, CELL) * self.zoom
        )
        self.across = (self.columns - size[0] / 2).astype(np.float32)
        steps = np.linspace(0, 1, NUM_RINGS)
        self.ring_depths = NEAREST * (FURTHEST / NEAREST) ** steps
        special = [f.lip + k for f in course.falls for k in (-0.5, 0.0, 1.0, 2.0)]
        for start, end in course.tunnels:
            special += [start - 0.05, start, end, end + 0.05]
        self.special = np.array(sorted(special))
        gaps = np.arange(len(self.columns)) * GRID_GAP
        self.gaps = gaps
        self.floor_queries = (gaps[:, None] - self.rows[None, ::-1]).ravel()
        self.roof_queries = (gaps[:, None] + self.rows[None, :]).ravel()
        self.look(0.0, 0.0, 12.0, 0.3 * self.height, 0.0)

    def look(self, s: float, x: float, altitude: float, horizon: float, roll: float):
        """roll: in radians, positive when the world turns clockwise"""
        course = self.course
        self.s, self.x, self.altitude = s, x, altitude
        self.horizon, self.roll = horizon, roll
        self.small_horizon = REDUCTION * horizon
        self.cos, self.sin = math.cos(roll), math.sin(roll)
        self.heading = course.at(course.headings, s + CAMERA_BACK)
        self.offset = course.at(course.offsets, s)
        depths = self.ring_depths
        first, last = np.searchsorted(self.special, (s + NEAREST, s + FURTHEST))
        if first < last:
            depths = np.sort(np.concatenate([depths, self.special[first:last] - s]))
        self.depths = depths
        self.near_limits = (depths + 2.5).tolist()
        self._project_rings()

    def _sample(self, values: np.ndarray, s: np.ndarray) -> np.ndarray:
        places = np.clip(s, 0, len(values) - 1.001)
        index = places.astype(int)
        start = values[index]
        return start + (values[index + 1] - start) * (places - index)

    def _profile(self, x, flank, lagoon):
        """Height of the walls, then of the jungle"""
        size = np.abs(x)
        wall = WALL * np.minimum(size, RIM) ** 2
        land = (size - RIM) * np.sign(x) * flank
        land = np.clip(np.where(land > 0, 0.75 * land, 1.15 * land), -60, 34)
        return np.where(size > RIM, wall + land, wall) * (1 - 0.97 * lagoon)

    def _project_rings(self) -> None:
        course, depths = self.course, self.depths
        s = self.s + depths
        scale = (self.small_focal / depths)[:, None]
        offsets = self._sample(course.offsets, s)
        self.shifts = offsets - self.offset - self.heading * depths
        self.grounds = self._sample(course.heights, s)
        flank = self._sample(course.flank, s)[:, None]
        lagoon = self._sample(course.lagoon, s)[:, None]
        x = self.across[None, :] / scale + (self.x - self.shifts)[:, None]
        up = (self.altitude - self.grounds)[:, None]
        rows = self.small_horizon + (up - self._profile(x, flank, lagoon)) * scale
        self.floor = np.minimum.accumulate(np.clip(rows, -2e4, 2e4), axis=0)
        # Below this row (of the reduced picture), nothing is transparent
        far = int(np.searchsorted(depths, FOG_START)) - 1
        tilt = abs(self.sin) * self.size[0] / 2 + 6
        row = float(self.floor[far].max()) + tilt
        self.split = min(3 * max(int(row / 3), 1), self.size[1])
        # Below this one, everything is close
        close = int(np.searchsorted(depths, BLURRY)) - 1
        row = float(self.floor[close].max()) + tilt
        # A whole number of rows in all the pictures
        row = 3 * math.ceil(max(row, self.split) / 3)
        self.near_split = min(row, self.size[1])
        self.roofed = np.zeros(len(depths), bool)
        arch = np.zeros(len(depths), bool)
        for start, end in course.tunnels:
            inside = (s >= start - 1e-6) & (s <= end + 1e-6)
            self.roofed |= inside
            if (start, end) != course.cave:
                arch |= inside
        self.arch = arch
        self.roof = None
        if self.roofed.any():
            size = x * x
            roof = self.small_horizon + (up - CEILING + VAULT * size) * scale
            closed = self.roofed[:, None] & ~(arch[:, None] & (size > 1000))
            self.roof = np.maximum.accumulate(np.where(closed, roof, -2e4), axis=0)

    def project(self, s: float, x: float, altitude: float) -> Optional[tuple]:
        """Position on the screen, pixels per unit"""
        depth = s - self.s
        if depth < NEAREST:
            return None
        scale = self.focal / depth
        offset = self.course.at(self.course.offsets, s)
        shift = offset - self.offset - self.heading * depth
        right = (x + shift - self.x) * scale
        down = self.horizon + (self.altitude - altitude) * scale - self.height / 2
        return (
            self.width / 2 + self.cos * right - self.sin * down,
            self.height / 2 + self.sin * right + self.cos * down,
            scale,
        )

    def visible_rows(self, s: float, screen_x: float) -> Tuple[float, float]:
        """Part of the screen which is not hidden by something closer, in this column"""
        ring = bisect_left(self.near_limits, s - self.s) - 1
        if ring < 0:
            return -NOTHING, NOTHING
        column = (REDUCTION * screen_x - self.columns[0]) / (
            self.columns[1] - self.columns[0]
        )
        column = min(max(round(column), 0), len(self.columns) - 1)
        bottom = float(self.floor[ring, column]) / REDUCTION
        if self.roof is None:
            return -NOTHING, bottom
        return float(self.roof[ring, column]) / REDUCTION, bottom

    # Drawing

    def _find_floor(self) -> Tuple[np.ndarray, ...]:
        """For each cell of the grid: depth, place across the slide, and sky"""
        keys = (self.gaps[:, None] - self.floor.T).ravel()
        shape = len(self.columns), len(self.rows)
        # The sky has the same color as the top of the hills: clean borders
        rings = np.arange(len(self.depths))[None, :]
        rings = np.minimum(rings, self.floor.argmin(axis=0)[:, None])

        def read(values: np.ndarray) -> np.ndarray:
            """Perspective: a quotient by the depth is linear on the screen"""
            values = (values / self.depths)[rings].ravel()
            values = np.interp(self.floor_queries, keys, values)
            return values.reshape(shape)[:, ::-1].astype(np.float32)

        depth = 1 / read(np.ones(len(self.depths)))
        across = self.across[:, None] / self.small_focal
        x = depth * (across - read(self.shifts)) + self.x
        return depth, x, self.rows[None, :] < self.floor[-1][:, None]

    def _locate(self, index, ratio) -> Tuple[np.ndarray, np.ndarray]:
        """Perspective: the inverse of the depth is linear on the screen"""
        inverse = (1 / self.depths).astype(np.float32)
        shifts = (self.shifts / self.depths).astype(np.float32)
        slopes, moves = np.diff(inverse), np.diff(shifts)
        depth = 1 / (inverse[index] + slopes[index] * ratio)
        shift = shifts[index] + moves[index] * ratio
        across = self.across[:, None] / (self.small_focal)
        return depth, depth * (across - shift) + self.x

    def _find_roof(self) -> Tuple[np.ndarray, ...]:
        count = len(self.depths)
        keys = (self.gaps[:, None] + self.roof.T).ravel()
        places = np.interp(self.roof_queries, keys, np.arange(len(keys)))
        shape = len(self.columns), len(self.rows)
        places = places.reshape(shape) - count * np.arange(shape[0])[:, None]
        hit = places < count - 1.001
        places = np.clip(places, 0, count - 1)
        index = np.minimum(places.astype(np.int32), count - 2)
        ratio = (places - index).astype(np.float32)
        outside = ~self.roofed[index]
        ratio[outside] = 1.0  # Front of the rocks, just at the entrance
        depth, x = self._locate(index, ratio)
        height = self.altitude - self.grounds[index + 1]
        height = height - (self.rows[None, :] - self.small_horizon) * depth / (
            self.small_focal
        )
        above = np.maximum(height - (CEILING - VAULT * x * x), 0.0) * outside

        limit = np.where(self._near_cave(self.s + depth), 62.0, 40.0)
        bumps = 1.6 * np.sin(0.9 * x) + 2.2 * np.sin(0.37 * x + 1)
        hit &= height < limit - 0.022 * x * x + bumps
        return depth, x, above, hit, outside | self.arch[index]

    def _near_cave(self, s: np.ndarray) -> np.ndarray:
        start, end = self.course.cave
        return (s > start - 3) & (s < end + 3)

    def _turn(self, scale_x=1.0, scale_y=1.0, shift_x=0.0, shift_y=0.0) -> np.ndarray:
        """Matrix from the reduced picture to something straight"""
        c, s = self.cos, self.sin
        x, y = self.size[0] / 2, self.size[1] / 2
        return np.array(
            [
                [c * scale_x, s * scale_x, (x - c * x - s * y) * scale_x + shift_x],
                [-s * scale_y, c * scale_y, (y + s * x - c * y) * scale_y + shift_y],
            ]
        )

    def _paint(self, pixels: np.ndarray, first: int, scale=1.0) -> None:
        """Some rows of the reduced picture. scale: larger than 1 = even smaller"""
        step_x = self.columns[1] - self.columns[0]
        step_y = self.rows[1] - self.rows[0]
        matrix = self._turn(
            1 / step_x, 1 / step_y, -self.columns[0] / step_x, -self.rows[0] / step_y
        )
        matrix[:, 2] += matrix[:, 1] * first
        matrix[:, :2] *= scale
        size = pixels.shape[1], len(pixels)
        if not size[1]:
            return
        border = cv2.BORDER_REPLICATE
        smooth = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        sharp = cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP
        places = cv2.warpAffine(
            self.grid, matrix, size, flags=smooth, borderMode=border
        )
        places += cv2.warpAffine(
            self.blocks, matrix, size, flags=sharp, borderMode=border
        )
        # The furthest parts are already blurred
        method = (
            cv2.INTER_NEAREST if first + len(pixels) <= self.split else cv2.INTER_LINEAR
        )
        cv2.remap(
            self.atlas,
            places,
            None,
            method,
            dst=pixels,
            borderMode=cv2.BORDER_REPLICATE,
        )
        rows = self.split - first
        if rows > 0:
            size = size[0], min(rows, size[1])
            clear = cv2.warpAffine(
                self.clear, matrix, size, flags=smooth, borderMode=border
            )
            pixels[: size[1], :, 3] = clear

    def _prepare_grid(self) -> None:
        found = [None, None]

        def find(index: int) -> None:
            found[index] = (self._find_floor, self._find_roof)[index]()

        run_together([partial(find, k) for k in range(1 + (self.roof is not None))])
        depth, x, sky = found[0]
        s = self.s + depth
        course = self.course
        theme = np.zeros_like(depth)
        start, end = course.cave
        theme[s > start] = sprites.GROTTO
        theme[s > end] = sprites.GOLDEN
        theme[s > course.falls[2].lip] = sprites.LAGOON
        column = sprites.texture_column(x)
        if (
            self.s + FURTHEST > course.falls[2].lip
        ):  # Repeated on the sides, in a mirror
            wide = np.abs((5 * x + 240) % 960 - 480) + 16
            column = np.where(theme == sprites.LAGOON, wide, column)
        along = s
        if self.roof is not None:
            deep, place, above, hit, rocks = found[1]
            hit &= (deep < depth) | sky
            sky &= ~hit
            depth = np.where(hit, deep, depth)
            column = np.where(hit, sprites.texture_column(place), column)
            along = np.where(hit, self.s + deep - above, along)
            kind = np.where(rocks, sprites.ROCK, sprites.ROOF)
            theme = np.where(hit, kind, theme)
        # Small numbers: the computations are not exact with the large ones
        base = ROWS / RESOLUTION * math.floor(self.s * RESOLUTION / ROWS)
        along = (along - base) * RESOLUTION
        level = np.searchsorted(LEVEL_DEPTHS, depth)
        turns = np.floor(along * (1 / ROWS))
        blocks = (theme * LEVELS + level) * BLOCK_ROWS + PAD - turns * ROWS
        self.grid = np.empty((len(self.rows), len(self.columns), 2), np.float32)
        self.grid[..., 0], self.grid[..., 1] = column.T, along.T
        self.blocks = np.zeros_like(self.grid)
        self.blocks[..., 1] = blocks.T
        clear = (FOG_END - depth) * (255 / (FOG_END - FOG_START))
        clear = np.clip(clear, 0, 255).astype(np.uint8)
        clear[sky] = 0
        self.clear = np.ascontiguousarray(clear.T)

    def _turn_sky(self) -> None:
        turn = 0.7 * self.heading * self.small_focal
        scale = 0.5 / REDUCTION / self.zoom
        horizon = self.small_horizon
        matrix = self._turn(scale, scale, turn * scale, HORIZON - horizon * scale)
        cv2.warpAffine(
            self.panoramas[self.hour],
            matrix,
            (self.size[0], self.split),
            dst=self.sky_pixels[: self.split],
            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_WRAP,
        )

    def draw(self, rainbow: float = 0.0) -> None:
        """rainbow: 0 to 1"""
        rows, split = self.size[1], self.split
        self._prepare_grid()
        near = self.near_split
        ratio = NEAR_REDUCTION / REDUCTION
        first = round(near * ratio)
        close = self.near_pixels[first:]
        # Two parts of the same size
        self.middle = middle = (near + round(len(close) * ratio)) // 4 * 2
        self.middle = middle = min(middle, near)
        works = [
            partial(self._paint, close, near, 1 / ratio),
            partial(self._paint, self.pixels[middle:near], middle),
            partial(self._paint, self.pixels[:middle], 0),
        ]
        run_together(works + [self._turn_sky])
        if rainbow > 0:
            self.rainbow.set_alpha(round(255 * rainbow))
            center = self.size[0] / 2, self.small_horizon + 140 * REDUCTION * self.zoom
            self.sky.blit(self.rainbow, self.rainbow.get_rect(midbottom=center))
        self.sky.blit(self.land, (0, 0), (0, 0, self.size[0], split))
        large = self.large_pixels

        def enlarge(source: np.ndarray, start: float, end: float) -> None:
            part = large[round(start / REDUCTION) : round(end / REDUCTION)]
            if len(part):
                cv2.resize(source, part.shape[1::-1], dst=part)

        run_together(
            (
                partial(enlarge, self.sky_pixels[:split], 0, split),
                partial(enlarge, self.pixels[split:near], split, near),
                partial(enlarge, close, near, rows),
            )
        )
        self.screen.blit(self.picture, (0, 0))


class Podium:
    """Everybody cheers on water lilies, in front of the last waterfall"""

    PLACES = ((0.19, 0.66), (0.82, 0.67), (0.5, 0.61))  # Second, third, fourth

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        size = screen.get_size()
        create = partial(sprites.create_pool, size)
        self.background = cached(f"raft-pool-{size[0]}", create).convert()
        self.player = [
            compress(scaled(sprites.create_player_front(up), 0.95 * self.zoom))
            for up in (False, True)
        ]
        self.friends = [
            [
                compress(scaled(sprites.create_rival(kind, up), 0.66 * self.zoom))
                for up in (False, True)
            ]
            for kind in range(world.NUM_RIVALS)
        ]
        self.lily = compress(sprites.create_lily(round(380 * self.zoom)))
        self.small_lily = compress(sprites.create_lily(round(290 * self.zoom)))
        rng = random.Random(1)
        self.threads = [
            (rng.uniform(-1, 1), rng.random(), rng.uniform(0.5, 1), rng.randrange(3))
            for _ in range(46)
        ]

    def draw(self, time: float, ranking: List[int]) -> None:
        screen, zoom = self.screen, self.zoom
        screen.blit(self.background, (0, 0))
        self._draw_waterfall(time)
        others = [kind for kind in ranking if kind >= 0]
        for index, kind in enumerate(others):
            self._draw_friend(time, kind, index)
        x = 0.5 * self.width
        y = 0.86 * self.height + 5 * math.sin(2 * time) * zoom
        screen.blit(self.lily, self.lily.get_rect(center=(x, y)))
        hop = abs(math.sin(4.4 * time))
        image = self.player[hop > 0.35]
        foot = y + (14 - 70 * hop) * zoom
        screen.blit(image, image.get_rect(midbottom=(x, foot)))

    def _draw_friend(self, time: float, kind: int, index: int) -> None:
        zoom = self.zoom
        x, y = self.PLACES[index]
        x, y = x * self.width, y * self.height
        y += 4 * math.sin(1.7 * time + index) * zoom
        lily = self.small_lily
        self.screen.blit(lily, lily.get_rect(center=(x, y)))
        hop = max(0.0, math.sin(3.6 * time + 1.9 * index))
        image = self.friends[kind][hop > 0.2]
        foot = y + (44 - 34 * hop) * zoom
        self.screen.blit(image, image.get_rect(midbottom=(x, foot)))

    def _draw_waterfall(self, time: float) -> None:
        screen, zoom = self.screen, self.zoom
        top, bottom = 0.13 * self.height, 0.565 * self.height
        rect = pygame.Rect(0, top, 0.33 * self.width, bottom - top)
        rect.centerx = round(self.width / 2)
        pygame.draw.rect(screen, (120, 214, 226), rect, border_radius=round(26 * zoom))
        colors = (WHITE, (206, 246, 248), (160, 232, 238))
        for place, start, speed, color in self.threads:
            ratio = (start + 0.55 * speed * time) % 1.25
            length = 0.26 * rect.height
            y = rect.top + ratio * rect.height - length
            first = max(y, rect.top + 8 * zoom)
            last = min(y + length, rect.bottom)
            if last > first:
                x = rect.centerx + place * 0.46 * rect.width
                size = (7 + 9 * speed) * zoom
                line = (x, first, size, last - first)
                pygame.draw.rect(
                    screen, colors[color], line, border_radius=round(size / 2)
                )
        for index in range(15):  # Foam at the bottom
            x = rect.left + rect.width * (index / 14)
            radius = (27 + 9 * math.sin(5 * time + 2.3 * index)) * zoom
            color = colors[index % 2]
            pygame.draw.circle(screen, color, (x, rect.bottom + 4 * zoom), radius)


class RaftScene(WorldScene):
    MUSIC = "music_raft"
    HINT = LEAN
    SOUNDS = (
        "shimmer_win",
        "splash",
        "whoosh",
        "magic",
        "sparkle",
        "combo",
        "bubble",
        "pop",
        "bump",
        *CHIMES,
    )

    def load(self) -> None:
        self.race = Race(self.duration)
        self.course = self.race.course
        self.view = SlideView(self.screen, self.course)
        self.focal = self.view.focal
        self.podium = Podium(self.screen)
        self.sparkles = Sparkles(self.zoom)
        self._load_scenery()
        self._load_rafts()
        self.camera_altitude = self.race.altitude + 11
        self.pitch, self.roll = 0.28, 0.0
        self.shake = 0.0
        self.control = 0.0
        self.drops: List[list] = []  # On the lens: image, x, y, speed, life
        self.flash = 0.0
        self.podium_time: Optional[float] = None
        self.happy = 0.0  # seconds with the arms up
        self.garland: List[int] = []
        self.player_place = (self.width / 2, 0.8 * self.height)

    def _load_scenery(self) -> None:
        images = sprites.create_sprites()
        widths = {"palm": 15, "tree": 21, "tree2": 24, "plant": 13, "plant2": 12}
        widths.update(crystal=7, crystal2=6, mushroom=5, islet=44, lotus=8)
        self.scenery: Dict[str, Prop] = {
            name: Prop(image, widths[name.replace("warm_", "")])
            for name, image in images.items()
        }
        for greens, name in ((sprites.GREENS, "branch"), (sprites.WARM, "warm_branch")):
            self.scenery[name] = Prop(sprites.create_branch(greens), 40, 0.25)
        flower = sprites.create_flower()
        self.scenery["flower"] = Prop(flower, 3.6, 0.5)
        self.small_flowers = [
            compress(scaled(sprites.create_flower(color), 0.2 * self.zoom))
            for color in ((255, 92, 136), (255, 176, 60), (236, 130, 240))
        ]
        for prop in self.scenery.values():
            prop.preload(self.focal, 26.0)
        self.things = self._place_scenery()
        self.thing_places = np.array([thing[0] for thing in self.things])

    def _place_scenery(self) -> List[tuple]:
        """(position, x, altitude, name)"""
        rng, course = random.Random(6), self.course
        things: List[tuple] = []
        end = course.falls[2].lip - 6
        for place in range(12, int(end), SCENERY_STEP):
            for side in (-1, 1):
                s = place + rng.uniform(-3, 3)
                if any(-4 < s - f.lip < 20 for f in course.falls):
                    continue
                if course.in_cave(s):
                    x = side * rng.uniform(10.5, 13)
                    name = rng.choice(("crystal", "crystal2", "mushroom"))
                elif any(a - 7 < s < b + 7 for a, b in course.tunnels):
                    continue
                elif rng.random() < 0.45:
                    x = side * rng.uniform(RIM + 2.5, RIM + 7)
                    name = rng.choice(("plant", "plant2"))
                else:
                    x = side * rng.uniform(RIM + 8, RIM + 24)
                    name = rng.choice(("tree", "tree2", "palm"))
                if s > course.cave[1]:
                    name = "warm_" + name
                flank = np.array(course.at(course.flank, s))
                height = float(self.view._profile(np.array(x), flank, 0.0))
                altitude = course.at(course.heights, s) + height - 0.6
                things.append((s, x, altitude, name))
        lip = course.falls[2].lip
        level = course.at(course.heights, lip + 50) + 0.3
        for index in range(34):
            s, side = lip + 40 + 11 * index, 1 if index % 2 else -1
            if index % 5 == 2:
                things.append((s, side * rng.uniform(42, 85), level, "islet"))
            else:
                things.append((s, side * rng.uniform(13, 46), level, "lotus"))
        for s in course.branches:
            altitude = course.at(course.heights, s) + 13
            things.append((float(s), 0.0, altitude, "warm_branch"))
        return sorted(things)

    def _load_rafts(self) -> None:
        scale = self.focal / CAMERA_BACK * RAFT_WIDTH / sprites.RAFT_SIZE[0]
        center = sprites.RAFT_WATER / sprites.RAFT_SIZE[1]
        self.water_line = center * sprites.RAFT_SIZE[1] * scale
        self.players = {}
        masters = {
            (sprites.SIT, 0): sprites.create_player(sprites.SIT),
            (sprites.PADDLE, -1): sprites.create_player(sprites.PADDLE, -1),
            (sprites.PADDLE, 1): sprites.create_player(sprites.PADDLE, 1),
            (sprites.UP, 0): sprites.create_player(sprites.UP),
            (sprites.DUCK, 0): sprites.create_player(sprites.DUCK),
        }
        for key, image in masters.items():
            for tilt in range(-MAX_TILT, MAX_TILT + 1, TILT_STEP):
                turned = pygame.transform.rotozoom(image, tilt, scale)
                self.players[key, tilt] = compress(turned)
        flying = masters[sprites.UP, 0]
        self.spins = [
            compress(pygame.transform.rotozoom(flying, 360 * k / SPIN_FRAMES, scale))
            for k in range(SPIN_FRAMES)
        ]
        self.friends = [
            [sprites.create_rival(kind, up) for up in (False, True)]
            for kind in range(world.NUM_RIVALS)
        ]
        self.workshop = Workshop()
        self.last_keys: Dict[int, tuple] = {}
        ratio = self.focal / CAMERA_BACK * 9.6 / 330
        self.wakes = [
            compress(scaled(sprites.create_wake(frame), ratio)) for frame in range(4)
        ]
        self.lens = [
            sprites.create_lens_drop(round(size * self.zoom), index).convert_alpha()
            for index, size in enumerate((60, 84, 112, 150))
        ]

    # Simulation

    def play(self, dt: float, playing: bool) -> None:
        race, motion = self.race, self.motion
        self.flash = max(0.0, self.flash - 1.9 * dt)
        self.shake = max(0.0, self.shake - 2.5 * dt)
        self.happy = max(0.0, self.happy - dt)
        self.sparkles.update(dt)
        for drop in self.drops:
            drop[2] += drop[3] * dt
            drop[4] -= dt
        self.drops = [drop for drop in self.drops if drop[4] > 0]
        if self.podium_time is not None:
            self.podium_time += dt
            if self.podium_time > 3.0:
                self.win(3 if race.ranking.index(-1) < 2 else 2)
            return
        if self.countdown.running:
            return
        control = paddle = crouch = 0.0
        arms_up = False
        if playing:
            control = min(max(1.25 * motion.side + 0.45 * motion.lean, -1.0), 1.0)
            arms_up = motion.arms_up
            crouch = motion.crouch if motion.crouch > 0.2 else 0.0
            if not arms_up and crouch < 0.3:
                paddle = max(0.0, (motion.energy - 0.3) / 0.4)
        for event, detail in race.update(dt, control, arms_up, paddle, crouch):
            self._handle(event, detail)
        self._move_camera(dt)
        self._spray(dt)
        if playing:
            self._help()
        self.score = race.collected

    def _move_camera(self, dt: float) -> None:
        race, course = self.race, self.course
        s = race.position
        flying = race.flight is not None
        target = race.altitude + 11.0 - 0.55 * course.wall(s, race.x) * (not flying)
        if course.in_cave(s - 8) or course.in_cave(s + 6):
            target = min(target, course.at(course.heights, s) + 13)
        ground = course.at(course.heights, s - CAMERA_BACK)
        self.camera_altitude += (target - self.camera_altitude) * min(1.0, 13 * dt)
        lowest = ground + course.wall(s - CAMERA_BACK, 0.66 * race.x) + 5
        if not flying or race.flight_ratio < 0.2:
            self.camera_altitude = max(self.camera_altitude, lowest)
        if flying:
            pitch = 0.1 + 0.62 * math.sin(math.pi * min(1.2 * race.flight_ratio, 1.0))
            speed = 3.0
        else:
            index = int(s)
            pitch = float(course.slopes[index + 8 : index + 60].mean())
            speed = 3.5
        self.pitch += (pitch - self.pitch) * min(1.0, speed * dt)
        slope = math.atan(2 * WALL * race.x) * (not flying)
        roll = min(max(0.3 * slope + 0.004 * race.velocity, -0.2), 0.2)
        self.roll += (roll - self.roll) * min(1.0, 5 * dt)
        self.view.hour = int(s > course.cave[1] - 40)

    def _spray(self, dt: float) -> None:
        race, zoom = self.race, self.zoom
        if race.flight is not None or self.podium_time is not None:
            return
        x, y = self.player_place
        rate = 26 + 60 * race.boost + 2.0 * abs(race.velocity)
        if random.random() < rate * dt:
            side = random.choice((-1, 1))
            if abs(race.velocity) > 7:
                side = 1 if race.velocity > 0 else -1
            place = x + side * 120 * zoom, y
            self.particles.burst(place, WATER, 3, 420 * zoom, 9 * zoom, 0.5)

    def _help(self) -> None:
        """Show the right gesture at the right time"""
        race = self.race
        fall, branch = race.next_fall(), race.next_branch()
        if race.flight is not None or fall is not None and fall < 45:
            if not race.flip and race.flight_ratio < 0.6:
                self.show_hint(ARMS_UP, 0.2)
        elif branch is not None and branch < 75 and race.ducked < 2:
            self.show_hint(CROUCH, 0.2)
        elif 10 < race.time < 12.5 and race.lead < 8:
            self.show_hint(FLAP, 0.2)

    def _wet_lens(self, count: int) -> None:
        for _ in range(count):
            image = random.choice(self.lens)
            x, y = random.uniform(0, self.width), random.uniform(0, 0.85 * self.height)
            speed = random.uniform(20, 130) * self.zoom
            self.drops.append([image, x, y, speed, random.uniform(0.8, 2.2)])

    def _handle(self, event: str, detail) -> None:
        race, zoom = self.race, self.zoom
        x, y = self.player_place
        middle = x, y - 130 * zoom
        burst = self.particles.burst
        if event == world.FLOWER:
            play_sound(CHIMES[min(race.combo, len(CHIMES)) - 1])
            burst(middle, PETALS, 9, 360 * zoom, 8 * zoom, 0.5)
            if len(self.garland) < 9:
                self.garland.append(race.collected % 3)
        elif event == world.LAUNCH:
            play_sound("whoosh")
            burst((x, y), WATER, 50, 620 * zoom, 13 * zoom, 0.8)
        elif event == world.FLIP:
            play_sound("magic")
            burst(middle, RAINBOW, 40, 760 * zoom, 11 * zoom, 0.9)
            for _ in range(24):
                self.sparkles.add(*middle, 460)
        elif event == world.SPLASH:
            play_sound("splash")
            self.shake = 1.0
            self.happy = 1.4
            self.flash = 0.45 if detail < 60 else 0.8
            self._wet_lens(5 if detail < 60 else 12)
            for side in (-1, 0, 1):
                place = x + side * 130 * zoom, y
                burst(place, WATER, 50, 1150 * zoom, 19 * zoom, 1.1)
        elif event == world.BOOST:
            play_sound("whoosh")
        elif event == world.ENTER:
            play_sound("bubble")
        elif event == world.EXIT:  # Through a curtain of water
            play_sound("splash")
            self.flash = 0.7
            self._wet_lens(8)
        elif event == world.DUCK:
            play_sound("whoosh")
            burst((x, y - 260 * zoom), LEAF_COLORS, 16, 420 * zoom, 9 * zoom, 0.8)
        elif event == world.LEAVES:
            play_sound("pop")
            burst((x, y - 240 * zoom), LEAF_COLORS, 46, 560 * zoom, 13 * zoom, 1.0)
        elif event == world.OVERTAKE:
            play_sound("combo")
            self.happy = 0.9
        elif event == world.BUMP:
            play_sound("bump")
            side = 1 if detail.x > race.x else -1
            burst((x + side * 110 * zoom, y), WATER, 18, 420 * zoom, 10 * zoom, 0.5)
        elif event == world.PODIUM:
            play_sound("sparkle")
            self.podium_time = 0.0
            self.flash = 1.0
            self.drops.clear()
            self.particles.particles.clear()

    # Drawing

    def draw_world(self) -> None:
        if self.podium_time is not None:
            self.podium.draw(self.podium_time, self.race.ranking)
        else:
            self._draw_slide()

    def _draw_slide(self) -> None:
        race, view = self.race, self.view
        shake = 9 * self.shake**2 * math.sin(38 * self.time) * self.zoom
        horizon = (0.445 - FOCAL / 1280 * self.pitch) * self.height + shake
        s = race.position - CAMERA_BACK
        view.look(s, 0.66 * race.x, self.camera_altitude, horizon, self.roll)
        rainbow = 0.0
        if race.flight is not None and race.flight.drop > 60:
            ratio = race.flight_ratio
            rainbow = 0.85 * ease(ratio, 0.0, 0.2) * (1 - ease(ratio, 0.85, 1.0))
        view.draw(rainbow)
        items = self._get_items()
        items.sort(key=lambda item: -item[0])
        for _, draw, args in items:
            draw(*args)
        self.sparkles.draw(self.screen)

    def _get_items(self) -> List[tuple]:
        """(position, function, arguments)"""
        race, start = self.race, self.view.s
        first = np.searchsorted(self.thing_places, start + 7)
        last = np.searchsorted(self.thing_places, start + PROPS_END)
        items = [
            (thing[0], self._draw_thing, (thing,)) for thing in self.things[first:last]
        ]
        for flower in race.flowers:
            if start + 8 < flower.position < start + 260 and flower.age < 0:
                items.append((flower.position, self._draw_flower, (flower,)))
        for rival in race.rivals:
            place = race.position + rival.gap
            if start + 7.5 < place < start + 300:
                items.append((place, self._draw_rival, (rival, place)))
        items.append((race.position - 0.1, self._draw_player, ()))
        return items

    def _draw_sprite(self, sprite: Prop, s, x, altitude, size=1.0) -> None:
        """Hidden behind the hills and under the rocks"""
        place = self.view.project(s, x, altitude)
        if place is None:
            return
        px, py, scale = place
        scale *= size
        half = sprite.width * scale / 2
        if px + half < 0 or px - half > self.width:
            return
        image = sprite.get(scale, self.focal)
        self._blit_visible(image, s, px, py - sprite.anchor * image.get_height())

    def _blit_visible(self, image: pygame.Surface, s: float, x: float, top: float):
        width, height = image.get_size()
        left, top = round(x - width / 2), round(top)
        rows = self.view.visible_rows
        limits = [rows(s, left + ratio * width) for ratio in (0.05, 0.5, 0.95)]
        high = max(limit[0] for limit in limits)
        low = min(limit[1] for limit in limits)
        if high <= top and low >= top + height:
            self.screen.blit(image, (left, top))
            return
        if min(limit[0] for limit in limits) >= top + height:
            return
        if max(limit[1] for limit in limits) <= top:
            return
        # Partly hidden by a slope: thin slices
        step = max(STRIP, width // 14)
        begin, shown = 0, (0, 0)
        end = min(width, self.width - left)
        for start in [*range(max(0, -left), end, step), end]:
            part = 0, 0
            if start < end:
                high, low = rows(s, left + start + step / 2)
                part = max(0, round(high) - top), min(height, round(low) - top)
            if part != shown:  # The same slices are drawn together
                first, last = shown
                if last > first:
                    area = begin, first, start - begin, last - first
                    self.screen.blit(image, (left + begin, top + first), area)
                begin, shown = start, part

    def _draw_thing(self, thing: tuple) -> None:
        s, x, altitude, name = thing
        self._draw_sprite(self.scenery[name], s, x, altitude)

    def _draw_flower(self, flower) -> None:
        course, s = self.course, flower.position
        altitude = course.altitude(s, flower.x, 6.0) + 2.6
        altitude += 0.4 * math.sin(4 * self.time + s)
        size = 1.0 + 0.1 * math.sin(6 * self.time + s)
        self._draw_sprite(self.scenery["flower"], s, flower.x, altitude, size)

    def _draw_rival(self, rival, s: float) -> None:
        course = self.course
        flying = course.fall_at(s) is not None
        altitude = course.altitude(s, rival.x, 3.0)
        place = self.view.project(s, rival.x, altitude)
        if place is None:
            return
        px, py, scale = place
        slope = 0.0 if flying else math.degrees(math.atan(2 * WALL * rival.x))
        tilt = 0.8 * slope - math.degrees(self.roll)
        up = flying or math.sin(1.3 * self.time + 2 * rival.phase) > 0.55
        level = round(math.log(scale) / FRIEND_SIZE)
        turn = round(tilt / FRIEND_TILT)
        ratio = math.exp(level * FRIEND_SIZE) * RAFT_WIDTH / sprites.RAFT_SIZE[0]
        kind = rival.kind
        others = [(kind, not up, turn, level)]
        others += [(kind, up, turn + k, level) for k in (-1, 1)]
        others += [(kind, up, turn, level + k) for k in (-1, 1)]
        others += [(kind, up, 0, level), self.last_keys.get(kind)]
        tilt = FRIEND_TILT * turn
        master = self.friends[kind][up]
        create = partial(self._turn_friend, master, tilt, ratio)
        key = kind, up, turn, level
        image = self.workshop.get(key, others, create)
        self.last_keys[kind] = key
        arm = pygame.Vector2(0, -sprites.RAFT_WATER * ratio).rotate(-tilt)
        top = py + arm.y - image.get_height() / 2
        self._blit_visible(image, s, px + arm.x, top)

    @staticmethod
    def _turn_friend(master, tilt: float, ratio: float) -> pygame.Surface:
        return compress(pygame.transform.rotozoom(master, tilt, ratio))

    def _draw_player(self) -> None:
        race, zoom = self.race, self.zoom
        place = self.view.project(race.position, race.x, race.altitude)
        px, py, _ = place
        flying = race.flight is not None
        if not flying:
            py += 3 * math.sin(11 * self.time) * zoom
        self.player_place = (px, py)
        slope = 0.0 if flying else math.degrees(math.atan(2 * WALL * race.x))
        tilt = 0.85 * slope - math.degrees(self.roll) - 0.5 * race.velocity
        if flying and race.flip and race.spin < 1:
            image = self.spins[round(race.spin * SPIN_FRAMES) % SPIN_FRAMES]
            tilt = 360 * race.spin
        else:
            pose = sprites.SIT, 0
            if flying or self.happy > 0 or race.finished is not None:
                pose = sprites.UP, 0
            elif race.crouch > 0.35:
                pose = sprites.DUCK, 0
            elif race.paddling > 0.3:
                pose = sprites.PADDLE, 1 if math.sin(9 * self.time) > 0 else -1
            limit = MAX_TILT
            tilt = TILT_STEP * round(min(max(tilt, -limit), limit) / TILT_STEP)
            image = self.players[pose, tilt]
        arm = pygame.Vector2(0, -self.water_line).rotate(-tilt)
        center = pygame.Vector2(px, py) + arm
        if not flying:
            wake = self.wakes[int(14 * self.time) % len(self.wakes)]
            self.screen.blit(wake, wake.get_rect(center=(px, py - 8 * zoom)))
        self.screen.blit(image, image.get_rect(center=center))
        ratio = self.water_line / sprites.RAFT_WATER
        for index, color in enumerate(self.garland):
            shift = (index + 1) // 2 * (1 if index % 2 else -1) * 29
            shift = pygame.Vector2(shift, 88 + 5 * math.cos(2.4 * index)) * ratio
            flower = self.small_flowers[color]
            position = center + shift.rotate(-tilt)
            self.screen.blit(flower, flower.get_rect(center=position))
        if race.leaf > 0:
            shift = pygame.Vector2(10, -92) * ratio
            x, y = center + shift.rotate(-tilt)
            size = 50 * zoom, 22 * zoom
            pygame.draw.ellipse(self.screen, LEAF_COLORS[1], ((x - 30, y), size))
            pygame.draw.ellipse(self.screen, LEAF_COLORS[2], ((x - 4, y - 10), size))

    def draw_hud(self) -> None:
        for image, x, y, _, life in self.drops:
            image.set_alpha(round(255 * min(1.0, 2.5 * life)))
            self.screen.blit(image, image.get_rect(center=(x, y)))
        if self.flash > 0:
            light = round(255 * min(1.0, 1.15 * self.flash))
            self.screen.fill((light, light, light), special_flags=pygame.BLEND_RGB_ADD)

    def autopilot(self, body: FakeBody) -> None:
        race = self.race
        ahead = [
            f for f in race.flowers if f.age < 0 and f.position > race.position + 4
        ]
        target = 0.0
        if ahead and ahead[0].position < race.position + 60:
            outside = self.course.outside(ahead[0].position)
            target = (ahead[0].x - outside) / world.REACH
        body.side = min(max(target / 1.25, -0.9), 0.9)
        body.lean = 0.0
        branch, fall = race.next_branch(), race.next_fall()
        body.hands = DOWN
        body.crouch = 0.0
        if race.flight is not None:
            body.hands = UP
        elif branch is not None and branch < 40:
            body.crouch = 0.9
        elif fall is None or fall > 60:
            if race.time % 9 < 3:
                body.flap(race.time, 0.8)

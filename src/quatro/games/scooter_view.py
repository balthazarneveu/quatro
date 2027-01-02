"""Draws the race of the scooters: streets, park, skatepark, riders."""

import math
import random
from bisect import bisect_left
from typing import Dict, List

import pygame

from quatro.games.race_view import House, RaceView, fog_step
from quatro.games.scooter_world import (
    PAD,
    PARK,
    PUDDLE,
    RAIL,
    RAIL_HEIGHT,
    RAMP,
    RAMP_HEIGHT,
    RAMP_LENGTH,
    RAMP_WIDTH,
    ROAD_WIDTH,
    ROLL_LEFT,
    ROLL_RIGHT,
    SEGMENT,
    SKATE,
    SPEED,
    SPIN,
    SQUARE,
    STAR,
    STARTS,
    SUPERMAN,
    TAILWHIP,
    TOWN,
    WALL,
    WALL_ANGLE,
    WALL_RADIUS,
    WALL_X,
    Race,
)
from quatro.graphics.animation import race_sprites, scooter_sprites as sprites
from quatro.graphics.animation.race_sprites import WHITE, Sky
from quatro.graphics.animation.unicorn_sprites import FadingSprite, compress, mix
from quatro.graphics.sparkles import scaled

CAMERA_Z = 22.0  # Behind the player
CAMERA_HEIGHT = 19.0
HORIZON = 0.3
FOLLOW = 0.6  # The camera moves less than the player
FACADES = 18.5  # Distance between the houses and the center of the road
MAX_TILT, TILT_STEP = 16, 4  # degrees
RIVAL_PHASES = 6
RIVAL_SCALE_STEP = 0.075
PAD_COLORS = ((40, 196, 214), (140, 244, 240))
RAMP_COLORS = ((255, 150, 60), (255, 232, 170))

SKIES = (
    Sky(
        [(72, 158, 236), (134, 200, 248), (214, 238, 250)],
        (222, 238, 246),
        sun=(0.3, 0.36, (255, 250, 214)),
        hills=(((168, 206, 226), 120), ((138, 188, 196), 70)),
        town=(160, 184, 216),
    ),
    Sky(
        [(64, 164, 232), (124, 206, 244), (214, 242, 240)],
        (212, 238, 226),
        sun=(0.62, 0.34, (255, 252, 220)),
        hills=(((150, 204, 212), 150), ((120, 190, 168), 96), ((98, 172, 132), 50)),
        num_clouds=9,
    ),
    Sky(
        [(66, 138, 232), (128, 178, 246), (236, 206, 226), (255, 214, 190)],
        (244, 214, 214),
        sun=(0.5, 0.5, (255, 248, 206)),
        hills=(((196, 178, 222), 96),),
        town=(168, 146, 206),
        clouds=((255, 246, 242), (236, 202, 222)),
    ),
    Sky(
        [(96, 104, 192), (214, 130, 176), (255, 186, 142), (255, 226, 176)],
        (255, 216, 180),
        sun=(0.42, 0.72, (255, 244, 196)),
        hills=(((214, 148, 172), 110), ((190, 122, 158), 66)),
        town=(166, 104, 148),
        lights=((255, 232, 150), (255, 210, 120)),
        clouds=((255, 220, 206), (240, 170, 186)),
    ),
)
# Strips of each landscape, from the sides to the center: (from, to, two colors)
GROUNDS = (
    ((226, 212, 214), (218, 202, 208)),
    ((138, 202, 116), (128, 194, 110)),
    ((206, 198, 222), (198, 190, 216)),
    ((226, 176, 166), (218, 166, 162)),
)
ROADS = (
    (
        (14.2, ROAD_WIDTH, (244, 232, 226), (236, 222, 220)),
        (ROAD_WIDTH + 1.1, 0, (255, 250, 242), (255, 128, 130)),
        (ROAD_WIDTH, 0, (126, 130, 170), (121, 125, 165)),
    ),
    (
        (14.0, ROAD_WIDTH, (166, 218, 128), (158, 212, 122)),
        (ROAD_WIDTH + 0.8, 0, (255, 244, 220), (246, 230, 200)),
        (ROAD_WIDTH, 0, (226, 166, 128), (220, 158, 122)),
    ),
    (
        (14.2, ROAD_WIDTH, (224, 216, 236), (216, 208, 230)),
        (ROAD_WIDTH + 1.1, 0, (255, 246, 226), (255, 92, 160)),
        (ROAD_WIDTH, 0, (142, 142, 188), (136, 136, 182)),
    ),
    (
        (14.2, ROAD_WIDTH, (244, 204, 186), (236, 192, 180)),
        (ROAD_WIDTH + 1.1, 0, (255, 240, 214), (236, 120, 130)),
        (ROAD_WIDTH, 0, (150, 112, 148), (143, 105, 143)),
    ),
)
LINES = (
    (255, 255, 255),
    (250, 214, 178),
    (120, 226, 236),
    (232, 196, 206),
)  # In the middle
SHADOWS = ((96, 98, 140), (184, 124, 96), (106, 104, 150), (112, 80, 118))
WALLS = (
    ((255, 224, 178), (248, 190, 170), (196, 220, 232), (252, 240, 214)),
    (),
    (),
    ((250, 206, 152), (240, 164, 146), (232, 186, 184), (250, 222, 180)),
)
ROOFS = (
    ((206, 104, 92), (96, 120, 168), (176, 96, 110)),
    (),
    (),
    ((176, 84, 92), (140, 82, 120), (190, 106, 84)),
)
SHOPS = ((240, 84, 96), (60, 176, 180), (255, 176, 60), None)
BUNTING = (sprites.RED, (255, 206, 80), (70, 190, 200), WHITE, (150, 130, 236))
SIZES = {  # Width of the sprites, in world units
    "tree": 13.0,
    "blossom": 12.0,
    "autumn": 12.0,
    "poplar": 6.5,
    "bush": 8.0,
    "lamp": 6.0,
    "lit_lamp": 6.0,
    "bench": 9.0,
    "fountain": 17.0,
    "balloons": 7.0,
    "flag": 4.2,
    "start": 30.0,
    "finish": 30.0,
    "speakers": 8.0,
    "tyres": 7.0,
    STAR: 3.6,
}
NEAREST_LARGE, NEAREST = 24, 15  # Distance to the camera
PIECE = 20.0  # Length of the pieces of the rails and of the walls
WALL_STEPS = (0.0, 26.0, 50.0, WALL_ANGLE)  # degrees, from the foot to the top
CONCRETE = ((206, 196, 226), (222, 214, 238), (238, 232, 248))
WALL_TILTS = range(0, 61, 12)  # degrees, of the rider on a wall
GRIND_TILT, GRIND_STEP = 30, 6  # degrees
TURNS = 12  # Images of a complete turn
RAIL_COLORS = {  # Top, side and posts
    TOWN: ((255, 214, 70), (226, 150, 50), (110, 104, 150)),
    PARK: ((236, 166, 104), (190, 116, 78), (128, 84, 74)),
    SKATE: ((255, 96, 160), (206, 62, 130), (96, 88, 140)),
    SQUARE: ((110, 232, 236), (60, 168, 190), (110, 78, 122)),
}


class TownView(RaceView):
    """Draws the race"""

    def __init__(self, screen: pygame.Surface, race: Race):
        height = screen.get_height()
        size = 2 * screen.get_width(), round(HORIZON * height) + 2
        skies = [
            race_sprites.create_sky(sky, *size, seed=index + 3)
            for index, sky in enumerate(SKIES)
        ]
        super().__init__(screen, skies, [sky.haze for sky in SKIES], HORIZON)
        self.race = race
        self.camera_z = CAMERA_Z
        self.rider_scale = self.focal / CAMERA_Z
        self.rider_position = (self.width / 2, 0.77 * self.height)
        self.tilt = self.kick = 0.0
        self.rise = 0.0  # Of the camera, during the hops
        self._load_sprites()
        self.rider_visible = True
        self._load_common()
        self._load_riders(sprites.NINA)
        self._place_scenery()

    def _load_sprites(self) -> None:
        greens, pinks = sprites.GREENS, sprites.PINKS
        flowers = ((255, 120, 150), (255, 220, 110), (255, 250, 250))
        images = {
            "tree": race_sprites.create_tree(greens),
            "blossom": race_sprites.create_tree(pinks, seed=1),
            "autumn": race_sprites.create_tree(sprites.WARM_GREENS, seed=2),
            "poplar": race_sprites.create_poplar(greens),
            "bush": race_sprites.create_bush(greens, flowers),
            "lamp": race_sprites.create_lamp(False),
            "lit_lamp": race_sprites.create_lamp(True),
            "bench": sprites.create_bench(),
            "fountain": sprites.create_fountain(),
            "balloons": sprites.create_balloons(),
            "flag": sprites.create_flag(sprites.RED),
            "speakers": sprites.create_speakers(),
            "tyres": sprites.create_tyres(),
            "start": sprites.create_arch(False, (70, 190, 200)),
            "finish": sprites.create_arch(True),
            STAR: race_sprites.create_star(),
        }
        self.sprites = {
            name: FadingSprite(image, SIZES[name]) for name, image in images.items()
        }
        for name, sprite in self.sprites.items():
            sprite.preload(NEAREST_LARGE if SIZES[name] > 15 else NEAREST, self.focal)

    def set_rider(self, kind: int) -> None:
        """Nina takes the place of the chosen friend"""
        if kind != sprites.NINA:
            self._load_riders(kind)
            self._load_friend(kind - 1, sprites.NINA)

    @property
    def rider_height(self) -> float:
        return self.tricks[""][0].get_height()

    def _load_riders(self, kind: int) -> None:
        """Of the player: all the images"""
        ratio = self.rider_scale * sprites.RIDER_WIDTH / sprites.RIDER_SIZE[0]

        def turn(image, angle=0.0):
            return compress(pygame.transform.rotozoom(image, -angle, ratio))

        self.riders = {}
        for phase in range(sprites.KICK_PHASES):
            image = sprites.create_rider(kind, phase / sprites.KICK_PHASES)
            for tilt in range(-MAX_TILT, MAX_TILT + 1, TILT_STEP):
                self.riders[phase, tilt] = turn(image, tilt)
        standing = sprites.create_rider(kind, 0.1, sprites.HOP)
        self.on_walls = {
            side * tilt: turn(standing, -side * tilt)
            for side in (-1, 1)
            for tilt in WALL_TILTS
        }
        image = sprites.create_rider(kind, 0.1, sprites.GRIND)
        self.grinds = {
            tilt: turn(image, tilt)
            for tilt in range(-GRIND_TILT, GRIND_TILT + 1, GRIND_STEP)
        }
        # In the air: a complete turn for each trick
        fist = sprites.create_rider(kind, 0.1, sprites.FIST)
        flying = sprites.create_rider(kind, 0.1, sprites.SUPERMAN)
        self.tricks = {"": [], TAILWHIP: [], SPIN: [], ROLL_LEFT: [], SUPERMAN: []}
        for index in range(TURNS):
            part = index / TURNS
            for name, pose in (("", sprites.HOP), (TAILWHIP, sprites.NO_HANDS)):
                image = sprites.create_rider(kind, part, pose, part)
                self.tricks[name].append(turn(image))
            image = sprites.create_spinning_rider(kind, part)
            self.tricks[SPIN].append(turn(image))
            self.tricks[ROLL_LEFT].append(turn(fist, 360 * part))
            tilt = 14 * math.sin(2 * math.pi * part)
            self.tricks[SUPERMAN].append(turn(flying, tilt))
        self.tricks[ROLL_RIGHT] = self.tricks[ROLL_LEFT]

    def _load_common(self) -> None:
        """Paint, and friends: their images are resized when needed"""
        self.splats = [
            [
                compress(scaled(sprites.create_splat(color, index), self.zoom * size))
                for size in (0.45, 0.8, 1.0)
            ]
            for index, color in enumerate(sprites.SPRAYS)
        ]
        self.splat, self.splat_age = 0, 10.0
        self.friends: List[List[pygame.Surface]] = [[], [], []]
        self.friend_cache: Dict[tuple, pygame.Surface] = {}
        for index in range(3):
            self._load_friend(index, index + 1)

    def _load_friend(self, index: int, kind: int) -> None:
        frames = [
            sprites.create_rider(kind, phase / RIVAL_PHASES)
            for phase in range(RIVAL_PHASES)
        ]
        frames.append(sprites.create_rider(kind, 0.1, sprites.HOP))
        self.friends[index] = [*frames, sprites.create_rider(kind, 0, sprites.GRIND)]
        for key in [key for key in self.friend_cache if key[0] == index]:
            del self.friend_cache[key]
        nearest = round(math.log(self.rider_scale) / RIVAL_SCALE_STEP)
        levels = list(range(nearest - 9, nearest + 1))  # Avoid slowdowns while playing
        levels += [level for level in range(nearest, nearest + 9) if level % 2 == 0]
        for level in levels:
            for frame in range(RIVAL_PHASES + 2):
                self._resize_friend(index, frame, level)

    def celebrate(self) -> None:
        """Splash of paint behind the rider"""
        self.splat = (self.splat + 1) % len(self.splats)
        self.splat_age = 0.0

    def _resize_friend(self, index: int, frame: int, level: int) -> pygame.Surface:
        key = index, frame, level
        image = self.friend_cache.get(key)
        if image is None:
            if len(self.friend_cache) > 450:
                self.friend_cache.clear()
            size = math.exp(level * RIVAL_SCALE_STEP) * sprites.RIDER_WIDTH
            source = self.friends[index][frame]
            image = compress(scaled(source, size / sprites.RIDER_SIZE[0]))
            self.friend_cache[key] = image
        return image

    def _beside_wall(self, side: int, start: float, end: float):
        """Curved wall hiding this part of the side of the road"""
        for wall in self.race.walls:
            if wall.x == side and wall.position - 6 < end and start < wall.end + 4:
                return wall
        return None

    def _place_scenery(self) -> None:
        """Sorted list of (position, what, x). A house is hidden by the things before it"""
        rng = random.Random(7)
        length = self.race.length
        park, skate, square = (start * length for start in STARTS[1:])
        items: List[tuple] = [(6.0, "start", 0.0), (length, "finish", 0.0)]
        for start, end, land in (
            (-12, park - 10, TOWN),
            (square + 14, length + 330, SQUARE),
        ):
            for side in (-1, 1):
                position = start
                while position < end - 20:
                    size = rng.uniform(15, 23)
                    args = rng, WALLS[land], ROOFS[land], SHOPS
                    house = House(side, FACADES, size, *args)
                    # Drawn before the wall in front of it
                    wall = self._beside_wall(side, position, position + size)
                    place = position + size
                    if wall:
                        place = wall.end + 1 + 0.001 * (place - wall.position)
                    items.append((place, house, position))
                    position += size
                    if rng.random() < 0.25:  # Small garden
                        name = "blossom" if land == TOWN else "autumn"
                        place = position + 7
                        if not self._beside_wall(side, place, place):
                            items.append((place, name, side * 23.0))
                        position += 14
        self._place_skatepark(items, rng, skate, square)
        small: List[tuple] = []
        for index, position in enumerate(range(20, int(length) + 330, 20)):
            side = 1 if index % 2 else -1
            x = side * 15.2
            land = self.race.landscape(position)
            if any(abs(position - place) < 14 for place in (park, skate, square)):
                continue
            if land == PARK:
                self._place_park(small, rng, index, position, side)
            elif land == SKATE:
                name = ("speakers", "lamp", "tyres", "bush")[index // 2 % 4]
                small.append((position, name, x))
            elif index % 3 == 0:
                name = "lamp" if land == TOWN else "lit_lamp"
                small += [(position, name, x), (position, name, -x)]
            elif index % 3 == 1:
                name = rng.choice(("bush", "blossom" if land == TOWN else "autumn"))
                small.append((position, name, x))
            elif index % 6 == 2:
                small.append((position, "balloons", x))
            if land != PARK and index % 5 == 2:
                items.append((position + 5, "bunting", 0.0))
        for place in (park, skate, square, length - 60, length - 30, length + 20):
            for side in (-1, 1):
                small.append((place, "flag", side * 13.4))
        for item in small:
            side = 1 if item[2] > 0 else -1
            if abs(item[2]) > 19 or not self._beside_wall(side, item[0], item[0]):
                items.append(item)
        for wall in self.race.walls:
            pieces = math.ceil(wall.length / PIECE)
            for index in range(pieces):
                start = wall.position + index * PIECE
                end = min(start + PIECE, wall.end)
                items.append((end, WallPiece(wall, start, end, index, rng), 0.0))
        for rail in self.race.rails:
            for index in range(math.ceil(rail.length / PIECE)):
                start = rail.position + index * PIECE
                piece = RailPiece(rail, start, min(start + PIECE, rail.end), index == 0)
                items.append((piece.end, piece, 0.0))
        self.scenery = sorted(items, key=lambda item: item[0])
        self.scenery_positions = [item[0] for item in self.scenery]

    def _place_skatepark(self, items, rng, start: float, end: float) -> None:
        """Painted walls on both sides, and paint on the ground"""
        for side in (-1, 1):
            position = start + 10
            while position < end - 30:
                length = rng.uniform(20, 30)
                if not self._beside_wall(side, position, position + length):
                    mural = Mural(side, position, length, rng)
                    items.append((position + length, mural, 0.0))
                position += length + rng.uniform(3, 12)
        position = start + 30
        while position < end - 20:
            color = mix(rng.choice(sprites.SPRAYS), ROADS[SKATE][2][2], 0.45)
            items.append((position, "paint", (rng.uniform(-8, 8), color)))
            position += rng.uniform(26, 44)

    @staticmethod
    def _place_park(items, rng, index: int, position: float, side: int) -> None:
        if index % 9 == 4:
            items.append((position, "fountain", side * 27.0))
        else:
            name = rng.choice(("tree", "tree", "blossom", "poplar"))
            items.append((position, name, side * rng.uniform(20, 27)))
        name = rng.choice(("tree", "poplar", "tree"))
        items.append((position + 8, name, -side * rng.uniform(32, 50)))
        name = ("bush", "bench", "bush", "bush", "lamp")[index % 5]
        items.append((position + 3, name, -side * 15.6))
        items.append((position + 11, "bush", side * 15.6))

    # Animation

    def animate(self, dt: float) -> None:
        race = self.race
        position = race.position
        speed = race.speed * self.zoom
        self.update(dt, race.landscape(position + 50), race.curve(position) * speed * 9)
        target = min(
            max(race.velocity_x * 0.95 * (race.rail is None), -MAX_TILT), MAX_TILT
        )
        self.tilt += (target - self.tilt) * min(1.0, 8 * dt)
        pace = 1.35 * race.speed / SPEED if race.boost == 0 else 0.0
        self.kick = (self.kick + pace * dt) % 1.0
        self.rise += (0.5 * race.height - self.rise) * min(1.0, 7 * dt)
        self.splat_age += dt
        self.camera_x = FOLLOW * race.x

    # Drawing

    def draw(self) -> None:
        race = self.race
        height = CAMERA_HEIGHT + self.rise
        self.look(race.position, height, race.curve, race.ground)
        self.draw_sky()
        for near, far in self.merged_segments():
            self._draw_road(near, far)
        for item in self._get_items():
            self._draw_item(*item)

    def _draw_road(self, near: int, far: int) -> None:
        index = self.base + near
        scale = self.limits[near][2]
        land = self.race.landscape(index * SEGMENT)
        parity = index // 2 % 2
        self.fill_ground(near, far, self.color(GROUNDS[land][parity], scale))
        if near > 40:  # Only the road
            self.strip(
                near, far, -12, 12, self.color(ROADS[land][2][2 + parity], scale)
            )
            return
        for outer, _, *colors in ROADS[land]:
            self.strip(near, far, -outer, outer, self.color(colors[parity], scale))
        if near < 34 and index % 3 == 0:
            line = self.color(mix(LINES[land], ROADS[land][2][2], 0.25), scale)
            for x in (-3.7, 3.7):
                self.strip(near, far, x - 0.2, x + 0.2, line)

    def _get_items(self) -> List[tuple]:
        """Everything standing on the ground, the furthest first"""
        race = self.race
        first, last = self.first, self.last
        start = bisect_left(self.scenery_positions, first)
        stop = bisect_left(self.scenery_positions, last + 20)
        items: List[tuple] = [(*item, 0.0) for item in self.scenery[start:stop]]
        for item in race.items:
            if item.position > last:
                break
            if item.position > first:
                items.append((item.position, item.kind, item.x, item.height))
        for rival in race.rivals:
            items.append((race.position + rival.gap, "friend", rival, 0.0))
        items.append((race.position - 0.1, "player", 0.0, 0.0))
        return sorted(items, key=lambda item: -item[0])

    def _draw_item(self, position: float, what, x, height: float) -> None:
        if isinstance(what, House):
            self.draw_house(what, x, self.race.landscape(x) == SQUARE)
        elif isinstance(what, (WallPiece, RailPiece, Mural)):
            what.draw(self)
        elif what == "player":
            self._draw_player()
        elif what == "friend":
            self._draw_friend(x, position)
        elif what == RAMP:
            self._draw_ramp(position, x)
        elif what == PAD:
            self._draw_pad(position, x)
        elif what == PUDDLE:
            self._draw_puddle(position, x)
        elif what == "paint":
            self._draw_paint(position, *x)
        elif what == RAIL:
            self._draw_arrows(position - 13, x, sprites.PINK)
        elif what == WALL:
            self._draw_arrows(position - 9, 8.4 * x, sprites.SKY_BLUE, 1.5 * x)
        elif what == "bunting":
            self._draw_bunting(position)
        else:
            if what == STAR:
                height += 1.3 + 0.35 * math.sin(4 * self.time + position / 9)
            nearest = NEAREST_LARGE if SIZES[what] > 15 else NEAREST
            self.draw_sprite(self.sprites[what], position, x, height, nearest)

    def _draw_ramp(self, position: float, x: float) -> None:
        end, side = position + RAMP_LENGTH, RAMP_WIDTH
        top = RAMP_HEIGHT
        for a in (x - side, x + side):
            wall = [(position, a, 0), (end, a, 0), (end, a, top)]
            self.quad(wall, (196, 96, 60))
        slope = [(position, x - side, 0), (position, x + side, 0)]
        slope += [(end, x + side, top), (end, x - side, top)]
        self.quad(slope, RAMP_COLORS[0], outline=(140, 70, 60))
        for index in range(2):  # Arrows
            a = position + 1.0 + 2.9 * index
            b, c = a + 1.6, a + 2.9
            heights = [top * (p - position) / RAMP_LENGTH for p in (a, b, c)]
            for s in (-1, 1):
                arrow = [(a, x + 2.9 * s, heights[0]), (b, x, heights[1])]
                arrow += [(c, x, heights[2]), (b, x + 2.9 * s, heights[1])]
                self.quad(arrow, RAMP_COLORS[1])

    def _draw_arrows(self, position: float, x: float, color, shift=0.0) -> None:
        """Painted on the road before a rail or a wall. shift: of the next ones"""
        for index in range(3):
            a = position - 16 + 8 * index
            b = x + shift * (index - 2)
            for s in (-1, 1):
                arrow = [(a, b + 2.4 * s, 0), (a + 2.6, b + 0.4 * shift, 0)]
                arrow += [(a + 5, b + 0.4 * shift, 0), (a + 2.6, b + 2.4 * s, 0)]
                self.quad(arrow, color)

    def _draw_paint(self, position: float, x: float, color: tuple) -> None:
        """Stain on the ground"""
        place = self.project(position, x)
        if place is None:
            return
        x, y, scale = place
        color = self.color(color, scale)
        for dx, dy, size in ((0, 0, 5.0), (2.6, 0.5, 2.0), (-2.4, -0.4, 2.4)):
            rect = pygame.Rect(0, 0, size * scale, 0.28 * size * scale)
            rect.center = x + dx * scale, y + dy * scale
            pygame.draw.ellipse(self.screen, color, rect)

    def _draw_pad(self, position: float, x: float) -> None:
        """Arrows of light running on the ground"""
        half = 4.0
        mat = [(position - 5, x - half, 0), (position - 5, x + half, 0)]
        mat += [(position + 7, x + half, 0), (position + 7, x - half, 0)]
        self.quad(mat, PAD_COLORS[0], outline=WHITE)
        for index in range(3):
            shift = (index + (2.2 * self.time) % 1.0) * 4 - 5
            a = position + min(shift, 4.4)
            for s in (-1, 1):
                arrow = [(a, x + 3 * s, 0), (a + 1.2, x, 0), (a + 2.6, x, 0)]
                self.quad([*arrow, (a + 1.4, x + 3 * s, 0)], PAD_COLORS[1])

    def _draw_puddle(self, position: float, x: float) -> None:
        near, far = self.project(position - 4, x), self.project(position + 4, x)
        if near is None or far is None:
            return
        rect = pygame.Rect(0, 0, 7.4 * near[2], max(near[1] - far[1], 3))
        rect.center = (near[0] + far[0]) / 2, (near[1] + far[1]) / 2
        if rect.right < 0 or rect.left > self.width:
            return
        for size, color in ((1, (88, 156, 220)), (0.84, (126, 192, 242))):
            ring = rect.scale_by(size, size)
            pygame.draw.ellipse(self.screen, self.color(color, near[2]), ring)
        shine = rect.scale_by(0.34, 0.16).move(-rect.width * 0.14, -rect.height * 0.18)
        pygame.draw.ellipse(self.screen, self.color((226, 246, 255), near[2]), shine)

    def _draw_bunting(self, position: float) -> None:
        """Small flags from one roof to the other: never in front of the road"""
        left = self.project(position, -FACADES, 24.0)
        if left is None or left[2] > self.focal / 16:
            return
        scale, step = left[2], 2 * FACADES / 14
        points = []
        for index in range(15):
            sag = 2.4 * (1 - ((index - 7) / 7) ** 2)
            sway = 0.25 * math.sin(2 * self.time + index)
            y = left[1] + (sag + sway) * scale
            points.append((left[0] + index * step * scale, y))
        for index, (a, b) in enumerate(zip(points, points[1:])):
            tip = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 2.6 * scale
            color = self.color(BUNTING[index % 5], scale)
            pygame.draw.polygon(self.screen, color, [a, b, tip])
        pygame.draw.lines(self.screen, self.color(WHITE, scale), False, points, 2)

    def _draw_shadow(self, position: float, x: float, height: float) -> None:
        x, y, scale = self.project(position, x)
        size = scale * 4.4 / (1 + 0.06 * height)
        rect = pygame.Rect(0, 0, size, 0.26 * size)
        rect.center = x, y
        segment = position // SEGMENT * SEGMENT
        color = SHADOWS[self.race.landscape(segment)]
        pygame.draw.ellipse(self.screen, color, rect)

    def _draw_friend(self, rival, position: float) -> None:
        place = self.project(position, rival.x)
        if place is None:
            return
        x, y, scale = place
        if y - (rival.height + 10.5) * scale > self.height:
            return
        level = round(math.log(scale) / RIVAL_SCALE_STEP)
        pace = self.time * 1.25 + 0.3 * rival.index
        frame = int(pace * RIVAL_PHASES) % RIVAL_PHASES
        if rival.hop or rival.grinding:
            frame = RIVAL_PHASES + bool(rival.grinding)
        if self.race.speed < 3:
            frame = 0
        if scale > self.rider_scale:  # Behind the player: large, and fast
            level = 2 * round(level / 2)
        image = self._resize_friend(rival.index, frame, level)
        if fog_step(self.focal / scale) < 12:
            self._draw_shadow(position, rival.x, rival.height)
        top = y - rival.height * scale - sprites.RIDER_GROUND * image.get_height()
        self.screen.blit(image, (round(x - image.get_width() / 2), round(top)))

    def _draw_player(self) -> None:
        if not self.rider_visible:
            return
        race = self.race
        x, ground, scale = self.project(race.position, race.x)
        y = ground - race.height * scale
        self.rider_position = (x, y)
        if race.climb < 0.15 and race.rail is None:
            self._draw_shadow(race.position, race.x, race.height)
        hop, tilt = race.hop, 0
        if race.rail is not None:
            tilt = GRIND_STEP * round(race.balance.value * GRIND_TILT / GRIND_STEP)
            image = self.grinds[tilt]
        elif race.climb > 0.08 and race.wall:
            step = WALL_TILTS.step
            tilt = min(step * round(race.climb * 60 / step), 60) * race.wall.x
            image = self.on_walls[tilt]
            tilt = -tilt
        elif hop and race.height > 0.8:
            ratio = min(hop.ratio(race.position) * 1.15, 1.0)
            turns = {TAILWHIP: 2, SPIN: 2}.get(hop.style, 1) * (hop.trick or 0)
            index = int(turns * ratio * TURNS) % TURNS
            if hop.style == ROLL_LEFT:
                index = -index % TURNS
            image = self.tricks[hop.style][index]
            if hop.style in (ROLL_LEFT, ROLL_RIGHT):  # Around the middle of the body
                y -= 0.5 * self.grinds[0].get_height()
                self._draw_splat((x, y))
                self.screen.blit(image, image.get_rect(center=(x, y)))
                return
        else:
            tilt = TILT_STEP * round(self.tilt / TILT_STEP)
            image = self.riders[int(self.kick * sprites.KICK_PHASES), tilt]
        # Turns around the wheels
        height = self.tricks[""][0].get_height()
        arm = pygame.Vector2(0, -(sprites.RIDER_GROUND - 0.5) * height).rotate(tilt)
        self._draw_splat(arm + (x, y))
        self.screen.blit(image, image.get_rect(center=arm + (x, y)))

    def _draw_splat(self, center) -> None:
        age = self.splat_age
        if age < 0.75:
            size = min(int(age / 0.05), 2) if age < 0.6 else 1 if age < 0.68 else 0
            image = self.splats[self.splat][size]
            self.screen.blit(image, image.get_rect(center=center))


class Graffiti:
    """Colored shape sprayed on a wall: no letters"""

    def __init__(self, along: float, up: float, size: float, rng):
        """along: distance to the beginning of the wall. up: 0 (ground) to 1"""
        names = (sprites.STAR, sprites.BOLT, sprites.HEART, sprites.CROWN)
        colors = rng.sample(sprites.SPRAYS, 2)
        splash, name = sprites.shape_points(sprites.SPLASH, 7), rng.choice(names)
        self.layers = []
        for points, scale, color in (
            (splash, 1.0, colors[0]),
            (sprites.shape_points(name), 0.66, WHITE),
            (sprites.shape_points(name), 0.52, colors[1]),
        ):
            # Longer along the road: seen from the side
            shape = [
                (along + 1.5 * scale * size * x, up, -scale * y) for x, y in points
            ]
            self.layers.append(([(a, b, c * size) for a, b, c in shape], color))


class Mural:
    """Straight painted wall of the skatepark"""

    HEIGHT = 8.0

    def __init__(self, side: int, position: float, length: float, rng):
        self.x, self.position, self.end = 18.0 * side, position, position + length
        self.color = rng.choice(((150, 120, 214), (96, 150, 222), (236, 140, 150)))
        middle = self.HEIGHT / 2
        self.graffiti = [
            Graffiti(ratio * length, middle, 0.44 * self.HEIGHT, rng)
            for ratio in (0.26, 0.74)
        ]

    def draw(self, view: TownView) -> None:
        start, end = max(self.position, view.first + 1), min(self.end, view.last - 1)
        if end - start < 1:
            return
        x, top = self.x, self.HEIGHT
        view.quad(
            [(start, x, 0), (end, x, 0), (end, x, top), (start, x, top)], self.color
        )
        outer = x + math.copysign(1.2, x)
        edge = [(start, x, top), (end, x, top), (end, outer, top), (start, outer, top)]
        view.quad(edge, mix(self.color, WHITE, 0.6))
        front = [(start, x, 0), (start, x, top), (start, outer, top), (start, outer, 0)]
        view.quad(front, mix(self.color, (60, 50, 100), 0.35))
        distance = start - view.race.position
        if distance > 140:
            return
        for graffiti in self.graffiti:
            layers = graffiti.layers if distance < 70 else graffiti.layers[::2]
            for points, color in layers:
                place = [(self.position + a, x, b + c) for a, b, c in points]
                view.paint(place, start, end, color)


class WallPiece:
    """Curved wall beside the road: the scooter can climb on it"""

    def __init__(self, wall, start: float, end: float, index: int, rng):
        self.start, self.end, self.first = start, end, index == 0
        side = wall.x
        self.profile = []
        for angle in WALL_STEPS:
            x = WALL_X + WALL_RADIUS * math.sin(math.radians(angle))
            height = WALL_RADIUS * (1 - math.cos(math.radians(angle)))
            self.profile.append((side * x, height))
        self.side = side
        self.edge = sprites.SPRAYS[index % 4]
        self.graffiti = []
        if end - start > 0.8 * PIECE:
            graffiti = Graffiti(0.5 * (end - start), 0.0, 24.0, rng)
            for points, color in graffiti.layers:
                shape = []
                for a, _, c in points:  # c: degrees around the middle of the curve
                    angle = math.radians(44 + c)
                    x = WALL_X + WALL_RADIUS * math.sin(angle)
                    height = WALL_RADIUS * (1 - math.cos(angle))
                    along = start + (end - start) * (0.5 + 0.5 * (a - 9) / 40)
                    shape.append((along, side * x, height))
                self.graffiti.append((shape, color))

    def draw(self, view: TownView) -> None:
        start, end = max(self.start, view.first + 1), min(self.end, view.last - 1)
        if end - start < 1:
            return
        bands = list(zip(self.profile, self.profile[1:]))
        if start - view.race.position > 130:
            bands = [(self.profile[0], self.profile[-1])]
        for (a, b), color in zip(bands, CONCRETE):
            view.quad([(start, *a), (end, *a), (end, *b), (start, *b)], color)
        if start - view.race.position < 130:
            for points, color in self.graffiti:
                if max(points)[0] > start:
                    view.paint(points, start, end, color)
        x, top = self.profile[-1]
        outer = x + 1.0 * self.side
        edge = [(start, x, top), (end, x, top), (end, outer, top), (start, outer, top)]
        view.quad(edge, self.edge)
        if self.first and start == self.start:
            front = [(start, *place) for place in self.profile]
            front += [(start, outer, top), (start, outer, 0)]
            view.quad(front, (150, 138, 186), outline=(104, 92, 150))


class RailPiece:
    """Long bar on posts: the scooter slides on it"""

    def __init__(self, rail, start: float, end: float, first: bool):
        self.x, self.start, self.end = rail.x, start, end
        self.first = first

    def draw(self, view: TownView) -> None:
        start, end = max(self.start, view.first + 1), min(self.end, view.last - 1)
        if end - start < 1:
            return
        x, top, half = self.x, RAIL_HEIGHT, 0.7
        light, dark, post = RAIL_COLORS[view.race.landscape(self.start)]
        near = start - view.race.position < 120
        for place in (end - 1, (start + end) / 2) if near else ():
            sides = [(place, x - 0.3, 0), (place, x + 0.3, 0)]
            view.quad([*sides, (place, x + 0.3, top), (place, x - 0.3, top)], post)
        if start == self.start and self.first:  # Small slope
            a, b = start - 5, start
            slope = [(a, x - 1.6, 0), (a, x + 1.6, 0), (b, x + 1.6, top)]
            view.quad([*slope, (b, x - 1.6, top)], RAMP_COLORS[0], (140, 70, 60))
        face = [(start, x - half, top - 0.6), (start, x + half, top - 0.6)]
        view.quad([*face, (start, x + half, top), (start, x - half, top)], dark)
        for s in (-half, half):
            side = [(start, x + s, top - 0.6), (end, x + s, top - 0.6)]
            view.quad([*side, (end, x + s, top), (start, x + s, top)], dark)
        bar = [(start, x - half, top), (end, x - half, top)]
        view.quad([*bar, (end, x + half, top), (start, x + half, top)], light)

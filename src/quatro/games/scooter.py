"""A scooter race through the town and the park, against three friends."""

import math
import random
from bisect import bisect_left
from typing import Dict, List, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.race_view import House, RaceView, fog_step
from quatro.games.scooter_world import (
    FINALE,
    BRAKING,
    FINISH,
    HOP_START,
    LAND,
    MAX_X,
    OVERTAKE,
    PAD,
    PARK,
    PARK_START,
    PUDDLE,
    RAMP,
    RAMP_HEIGHT,
    RAMP_LENGTH,
    RAMP_WIDTH,
    ROAD_WIDTH,
    SEGMENT,
    SPEED,
    SQUARE,
    SQUARE_START,
    STAR,
    TOWN,
    TRICK,
    Race,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import race_sprites, scooter_sprites as sprites
from quatro.graphics.animation.race_sprites import FOX, WHITE, Sky
from quatro.graphics.animation.unicorn_sprites import (
    RAINBOW,
    FadingSprite,
    compress,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

CAMERA_Z = 22.0  # Behind the player
CAMERA_HEIGHT = 19.0
HORIZON = 0.3
FOLLOW = 0.6  # The camera moves less than the player
FACADES = 18.5  # Distance between the houses and the center of the road
MAX_TILT, TILT_STEP = 16, 4  # degrees
RIVAL_PHASES = 6
RIVAL_SCALE_STEP = 0.075
SWEEP = 0.9  # seconds: a checkered flag hides the change of scene
ARRIVALS = (0.9, 0.6, 0.3, 0.0)  # seconds: the last one climbs first
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = [(255, 236, 150), (255, 200, 70), WHITE]
WATER = [(120, 196, 246), (190, 230, 255), WHITE]
DUST = [(240, 226, 220), (214, 196, 206)]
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
        (14.2, ROAD_WIDTH, (244, 204, 186), (236, 192, 180)),
        (ROAD_WIDTH + 1.1, 0, (255, 240, 214), (236, 120, 130)),
        (ROAD_WIDTH, 0, (150, 112, 148), (143, 105, 143)),
    ),
)
LINES = ((255, 255, 255), (250, 214, 178), (232, 196, 206))  # In the middle
SHADOWS = ((96, 98, 140), (184, 124, 96), (112, 80, 118))
WALLS = (
    ((255, 224, 178), (248, 190, 170), (196, 220, 232), (252, 240, 214)),
    (),
    ((250, 206, 152), (240, 164, 146), (232, 186, 184), (250, 222, 180)),
)
ROOFS = (
    ((206, 104, 92), (96, 120, 168), (176, 96, 110)),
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
    STAR: 3.6,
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
        self._load_riders()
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
            "start": sprites.create_arch(False, (70, 190, 200)),
            "finish": sprites.create_arch(True),
            STAR: race_sprites.create_star(),
        }
        self.sprites = {
            name: FadingSprite(image, SIZES[name]) for name, image in images.items()
        }
        for name, sprite in self.sprites.items():
            sprite.preload(40 if SIZES[name] > 15 else 22, self.focal)

    def _load_riders(self) -> None:
        """Of the player: all the images. The ones of the friends are resized when needed"""
        ratio = self.rider_scale * sprites.RIDER_WIDTH / sprites.RIDER_SIZE[0]
        self.riders = {}
        for phase in range(sprites.KICK_PHASES):
            image = sprites.create_rider(FOX, phase / sprites.KICK_PHASES)
            for tilt in range(-MAX_TILT, MAX_TILT + 1, TILT_STEP):
                turned = pygame.transform.rotozoom(image, -tilt, ratio)
                self.riders[phase, tilt] = compress(turned)
        self.tricks = {}
        for big in (False, True):
            for index in range(sprites.SPIN_PHASES):
                spin = index / sprites.SPIN_PHASES
                image = sprites.create_rider(FOX, 0.1, spin, big)
                self.tricks[big, index] = compress(scaled(image, ratio))
        self.friends = []
        for kind in range(1, 4):
            frames = [
                sprites.create_rider(kind, phase / RIVAL_PHASES)
                for phase in range(RIVAL_PHASES)
            ]
            self.friends.append(frames + [sprites.create_rider(kind, 0.1, 0.0)])
        self.friend_cache: Dict[tuple, pygame.Surface] = {}
        nearest = round(math.log(self.rider_scale) / RIVAL_SCALE_STEP)
        for level in range(nearest - 9, nearest + 1):  # Avoid slowdowns while playing
            for index in range(3):
                for frame in range(RIVAL_PHASES + 1):
                    self._resize_friend(index, frame, level)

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

    def _place_scenery(self) -> None:
        """Sorted list of (position, what, x). A house is hidden by the things before it"""
        rng = random.Random(7)
        length = self.race.length
        park, square = PARK_START * length, SQUARE_START * length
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
                    items.append((position + size, house, position))
                    position += size
                    if rng.random() < 0.25:  # Small garden
                        name = "blossom" if land == TOWN else "autumn"
                        items.append((position + 7, name, side * 23.0))
                        position += 14
        for index, position in enumerate(range(20, int(length) + 330, 20)):
            side = 1 if index % 2 else -1
            x = side * 15.2
            land = self.race.landscape(position)
            if abs(position - park) < 14 or abs(position - square) < 14:
                continue
            if land == PARK:
                self._place_park(items, rng, index, position, side)
            elif index % 3 == 0:
                name = "lamp" if land == TOWN else "lit_lamp"
                items += [(position, name, x), (position, name, -x)]
            elif index % 3 == 1:
                name = rng.choice(("bush", "blossom" if land == TOWN else "autumn"))
                items.append((position, name, x))
            elif index % 6 == 2:
                items.append((position, "balloons", x))
            if land != PARK and index % 5 == 2:
                items.append((position + 5, "bunting", 0.0))
        for place in (park, square, length - 60, length - 30, length + 20):
            for side in (-1, 1):
                items.append((place, "flag", side * 13.4))
        self.scenery = sorted(items, key=lambda item: item[0])
        self.scenery_positions = [item[0] for item in self.scenery]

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
        target = min(max(race.velocity_x * 0.95, -MAX_TILT), MAX_TILT)
        self.tilt += (target - self.tilt) * min(1.0, 8 * dt)
        pace = 1.35 * race.speed / SPEED if race.boost == 0 else 0.0
        self.kick = (self.kick + pace * dt) % 1.0
        self.rise += (0.5 * race.height - self.rise) * min(1.0, 7 * dt)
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
        elif what == "bunting":
            self._draw_bunting(position)
        else:
            if what == STAR:
                height += 1.3 + 0.35 * math.sin(4 * self.time + position / 9)
            nearest = 24 if SIZES[what] > 15 else 15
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
        frame = RIVAL_PHASES if rival.hop else int(pace * RIVAL_PHASES) % RIVAL_PHASES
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
        race = self.race
        x, ground, scale = self.project(race.position, race.x)
        y = ground - race.height * scale
        self.rider_position = (x, y)
        self._draw_shadow(race.position, race.x, race.height)
        hop = race.hop
        if hop and race.height > 0.8:
            turns = 2 if hop.big else 1 if hop.trick else 0
            spin = turns * min(hop.ratio(race.position) * 1.15, 1.0)
            index = int(spin * sprites.SPIN_PHASES) % sprites.SPIN_PHASES
            image = self.tricks[hop.big, index]
            tilt = 0
        else:
            tilt = TILT_STEP * round(self.tilt / TILT_STEP)
            image = self.riders[int(self.kick * sprites.KICK_PHASES), tilt]
        # Turns around the wheels
        height = self.tricks[False, 0].get_height()
        arm = pygame.Vector2(0, -(sprites.RIDER_GROUND - 0.5) * height).rotate(tilt)
        self.screen.blit(image, image.get_rect(center=arm + (x, y)))


class Podium:
    """The four friends jump on the podium"""

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.picture = sprites.create_podium_scene(self.width, self.height)
        size = 0.92 * self.zoom
        self.friends = [
            [
                compress(scaled(race_sprites.create_cheering_friend(kind, up), size))
                for up in (False, True)
            ]
            for kind in range(4)
        ]
        self.ranking: List[int] = []  # Kinds of animals

    def draw(self, time: float) -> None:
        self.screen.blit(self.picture, (0, 0))
        for place, kind in enumerate(self.ranking):
            age = time - ARRIVALS[place] - 0.25
            x, y = sprites.PLACES[place]
            x = x / 720 * self.width
            y *= self.zoom
            if age < 0:
                continue
            drop = max(0.0, 1 - age / 0.35)
            hop = 26 * abs(math.sin(5.5 * age + kind)) * (drop == 0)
            y -= (900 * drop * drop + hop) * self.zoom
            image = self.friends[kind][int(2.2 * age + kind / 2) % 2 or kind == FOX]
            self.screen.blit(image, image.get_rect(midbottom=(x, y + 8 * self.zoom)))


class ScooterScene(WorldScene):
    MUSIC = "music_scooter"
    HINT = MOVE_SIDE
    SOUNDS = (
        "shimmer_win",
        "whoosh",
        "land",
        "magic",
        "sparkle",
        "splash",
        "combo",
        "pop",
        *CHIMES,
    )

    def load(self) -> None:
        self.race = Race(self.duration)
        self.view = TownView(self.screen, self.race)
        self.podium = Podium(self.screen)
        self.sparkles = Sparkles(self.zoom)
        heads = [race_sprites.create_head(kind) for kind in range(4)]
        self.heads = [
            [compress(scaled(head, self.zoom * size)) for head in heads]
            for size in (0.66, 0.9)
        ]
        self.crown = scaled(sprites.create_crown(56), self.zoom).convert_alpha()
        self.slots = [3.0, 0.0, 1.0, 2.0]  # Place of each head in the row
        self.overtake_age = 10.0
        self.idle_time = 0.0

    def play(self, dt: float, playing: bool) -> None:
        race, motion = self.race, self.motion
        side = 1.15 * motion.side + 0.4 * motion.lean
        arms = motion.arms_up or motion.jumped
        for event, item in race.update(dt, side, arms, playing):
            self._handle(event)
        self.view.animate(dt)
        self.sparkles.update(dt)
        self.score = race.stars
        self.overtake_age += dt
        for place, index in enumerate(race.ranking):
            self.slots[index + 1] += (place - self.slots[index + 1]) * min(1.0, 7 * dt)
        for rival in race.rivals:
            if rival.splashed:
                self._splash(race.position + rival.gap, rival.x, 12)
        if race.boost > 0 and random.random() < 50 * dt:
            x, y = self.view.rider_position
            shift = random.uniform(-40, 40) * self.zoom
            self.sparkles.add(x + shift, y - 10 * self.zoom, 220)
        if playing:
            self._help(dt)
        if race.after_finish > BRAKING + 0.5 * SWEEP and not self.podium.ranking:
            self.podium.ranking = [index + 1 for index in race.ranking]
        if race.after_finish > FINALE - 2.0:
            self.win(3 if race.rank <= 2 else 2)

    def _help(self, dt: float) -> None:
        """Show the right gesture at the right time"""
        race = self.race
        if race.tricks < 2 and not race.finished:
            ramp = race.next_ramp()
            near = ramp and ramp.position - race.position < 2.2 * SPEED
            if near and abs(ramp.x - race.x) < 1.3 * RAMP_WIDTH or race.hop:
                self.show_hint(ARMS_UP, 0.3)
        self.idle_time += dt
        if race.idle == 0:
            self.idle_time = 0.0
        if self.idle_time > 9 and not race.finished:
            self.idle_time = 0.0
            self.show_hint(MOVE_SIDE)

    def _handle(self, event: str) -> None:
        race, zoom = self.race, self.zoom
        x, y = self.view.rider_position
        middle = x, y - 130 * zoom
        burst = self.particles.burst
        if event == STAR:
            play_sound(CHIMES[min(race.combo, len(CHIMES)) - 1])
            burst(middle, GOLD, 8, 340 * zoom, 8 * zoom, 0.45)
        elif event == PAD:
            play_sound("whoosh")
            burst((x, y), PAD_COLORS, 26, 560 * zoom, 9 * zoom, 0.6)
        elif event == PUDDLE:
            play_sound("splash")
            self._splash(race.position, race.x, 34)
        elif event == HOP_START:
            play_sound("whoosh")
        elif event == TRICK:
            play_sound("magic")
            burst(middle, RAINBOW, 36, 720 * zoom, 10 * zoom, 0.8)
            for _ in range(20):
                self.sparkles.add(*middle, 420)
        elif event == LAND:
            play_sound("land")
            burst((x, y), DUST, 20, 380 * zoom, 11 * zoom, 0.5)
        elif event == OVERTAKE and self.overtake_age > 1.5:
            self.overtake_age = 0.0
            play_sound("combo")
        elif event == FINISH:
            play_sound("sparkle")
            for side in (0.12, 0.88):
                place = side * self.width, 0.45 * self.height
                burst(place, RAINBOW, 60, 900 * zoom, 11 * zoom, 1.2)

    def _splash(self, position: float, x: float, count: int) -> None:
        place = self.view.project(position, x)
        if place:
            size = place[2] / self.view.rider_scale * self.zoom
            for side in (-1, 1):
                start = place[0] + 40 * side * size, place[1]
                self.particles.burst(start, WATER, count, 560 * size, 12 * size, 0.7)

    def draw_world(self) -> None:
        """A large checkered flag goes across the screen between the race and the podium"""
        time = self.race.after_finish - BRAKING
        if time <= 0:
            self._draw_race()
        elif time >= SWEEP:
            self.podium.draw(time - 0.5 * SWEEP)
        else:
            self._draw_sweep(time / SWEEP)

    def _draw_race(self) -> None:
        self.view.draw()
        self.sparkles.draw(self.screen)

    def _draw_sweep(self, ratio: float) -> None:
        screen, size = self.screen, self.width / 6
        columns = 4
        left = round(-columns * size + ratio * (self.width + columns * size))
        right = round(left + columns * size)
        if left > 0:
            screen.set_clip((0, 0, left, self.height))
            self.podium.draw(0.0)
        if right < self.width:
            screen.set_clip((right, 0, self.width - right, self.height))
            self._draw_race()
        screen.set_clip(None)
        for row in range(math.ceil(self.height / size)):
            for column in range(columns):
                color = WHITE if (row + column) % 2 else race_sprites.OUTLINE
                rect = (left + column * size, row * size, size + 1, size + 1)
                screen.fill(color, rect)

    def draw_hud(self) -> None:
        """The heads of the racers: the first one wears the crown"""
        if self.race.after_finish > BRAKING:
            return
        step, y = 104 * self.zoom, 92 * self.zoom
        left = self.width / 2 - 1.5 * step
        for kind in (1, 2, 3, FOX):
            slot = self.slots[kind]
            player = kind == FOX
            image = self.heads[player][kind]
            pulse = max(0.0, 1 - 2 * self.overtake_age) if player else 0.0
            jump = 26 * self.zoom * math.sin(math.pi * pulse)
            self.screen.blit(
                image, image.get_rect(center=(left + slot * step, y - jump))
            )
        self.screen.blit(
            self.crown, self.crown.get_rect(center=(left, y - 56 * self.zoom))
        )

    def autopilot(self, body: FakeBody) -> None:
        race = self.race
        ahead = [
            item
            for item in race.items
            if 6 < item.position - race.position < 70 and item.kind != PUDDLE
        ]
        target = ahead[0].x if ahead else 0.0
        body.side = min(max(target / MAX_X / 1.15, -0.95), 0.95)
        ramp = race.next_ramp()
        near: Tuple[bool, bool] = (
            race.hop is not None and race.hop.trick,
            ramp is not None and ramp.position - race.position < 16,
        )
        body.hands = UP if any(near) else DOWN

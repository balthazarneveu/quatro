"""A train race on three tracks: change lane, jump over the obstacles, get more wagons."""

import math
import random
from bisect import bisect_left
from typing import Dict, List, Optional, Tuple

import pygame

from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.express_world import (
    AVOIDED,
    BARRIER,
    BOUNCE,
    BROKEN,
    BUMP,
    DAY,
    GAP,
    LAND,
    LANE,
    LANE_CHANGE,
    LEAP,
    LOG,
    LOW,
    NIGHT,
    NUM_WAGONS,
    OUTER_TRACK,
    OVER,
    RIBBON,
    SEGMENT,
    SPEED,
    STAR,
    TUNNEL,
    WAGON,
    Row,
    Track,
)
from quatro.games.race_view import House, RaceView, fog_step
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import express_sprites as sprites, race_sprites
from quatro.graphics.animation.race_sprites import WHITE, Sky
from quatro.graphics.animation.unicorn_sprites import (
    RAINBOW,
    FadingSprite,
    compress,
    mix,
)
from quatro.graphics.pictograms import ARMS_UP, CROUCH_JUMP, MOVE_SIDE
from quatro.graphics.sparkles import Sparkles, scaled
from quatro.sound.sound import play_sound

CAMERA_Z, CAMERA_Z_WAGONS = 30.0, 40.0  # Further when the train gets longer
CAMERA_HEIGHT, CAMERA_HEIGHT_WAGONS = 22.5, 29.0
HORIZON = 0.285
FOLLOW = 0.55
TILT_STEP, MAX_TILT = 4, 12  # degrees
TRAIN_SCALE_STEP = 0.04
WATER_DEPTH = 17.0  # Under the bridges
DECK = 20.5  # From the center of the tracks to the side
RAIL_GAP, RAIL = 1.55, 0.2  # From the middle of a track, half width
RAIL_POINTS = (1, 3, 5, 7, 10, 13, 17, 22, 28, 35, 43)  # Enough for smooth curves
SIGNAL_HEIGHT = 15.0
ARRIVAL_DURATION = 0.5  # seconds: a new wagon falls from the sky
RING = 12.0  # Length of the pieces of the tunnels
TUNNEL_SIZE, STATION_SIZE = (22.0, 36.0), (34.0, 42.0)  # Half width, height
STATION_BEFORE, STATION_AFTER = 18.0, 114.0  # From the ribbon
WINDMILL_FRAMES = 6
CHIMES = tuple(f"chime_{index}" for index in range(5))
GOLD = [(255, 236, 150), (255, 200, 70), WHITE]
SMOKE = [(255, 255, 255), (232, 232, 244)]

SKIES = (
    Sky(
        [(70, 160, 232), (136, 204, 246), (220, 242, 246)],
        (222, 240, 238),
        sun=(0.3, 0.38, (255, 251, 218)),
        hills=(((164, 206, 220), 150), ((140, 198, 180), 90), ((126, 190, 140), 46)),
        num_clouds=8,
    ),
    Sky(
        [(104, 92, 176), (226, 122, 150), (255, 178, 124), (255, 224, 166)],
        (255, 206, 164),
        sun=(0.3, 0.62, (255, 240, 190)),
        hills=(((208, 130, 160), 170), ((180, 106, 148), 110), ((160, 96, 130), 54)),
        clouds=((255, 212, 190), (236, 152, 166)),
    ),
    Sky(
        [(20, 24, 66), (44, 48, 110), (88, 80, 150)],
        (84, 84, 150),
        sun=(0.3, 0.4, (255, 246, 214)),
        hills=(((58, 60, 124), 130),),
        town=(44, 44, 98),
        lights=((255, 226, 140), (255, 196, 110), (160, 210, 255)),
        clouds=((96, 96, 168), (64, 64, 134)),
        num_clouds=5,
        stars=170,
        moon=True,
    ),
)
# Two colors each: one piece out of two
GRASS = (
    ((142, 206, 114), (132, 198, 108)),
    ((226, 156, 116), (218, 146, 114)),
    ((58, 84, 126), (54, 78, 120)),
)
FIELDS = (  # Rows of flowers and wheat
    ((176, 140, 224), (246, 214, 110), (240, 120, 130)),
    ((196, 104, 150), (250, 196, 110), (206, 110, 120)),
    ((72, 92, 140), (68, 96, 136), (76, 88, 142)),
)
BED = (
    ((206, 192, 184), (198, 184, 178)),
    ((206, 152, 138), (198, 144, 134)),
    ((96, 98, 142), (90, 92, 136)),
)
STONE = (
    ((224, 214, 208), (214, 204, 200)),
    ((226, 170, 150), (216, 160, 144)),
    ((112, 114, 160), (104, 106, 152)),
)
SLEEPERS = ((150, 112, 92), (140, 88, 92), (62, 58, 100))
RAILS = ((112, 118, 146), (112, 84, 116), (172, 180, 220))
WATER = (
    ((84, 176, 222), (92, 184, 228)),
    ((236, 142, 132), (242, 152, 136)),
    ((40, 58, 116), (44, 62, 122)),
)
CLIFFS = ((188, 160, 138), (178, 112, 112), (66, 70, 120))
ROCKS = ((124, 172, 128), (176, 112, 116), (60, 74, 122))
SHADOWS = ((150, 140, 142), (154, 106, 112), (62, 62, 104))
TUNNEL_WALLS = ((88, 84, 118), (78, 74, 108), (98, 92, 126), (84, 78, 112))
GLASS = ((64, 92, 158), (72, 104, 172), (58, 84, 150), (80, 112, 178))
STATION_WALLS = ((246, 196, 140), (238, 184, 132))
WALLS = ((126, 118, 176), (150, 120, 170), (104, 116, 176))
ROOFS = ((72, 62, 116), (88, 66, 116), (60, 70, 126))
DECORATION = (
    ("tree0", "poplar0", "tree0", "bush0", "cow", "tree0", "bush0", "cow"),
    ("tree1", "poplar1", "bush1", "tree1", "poplar1", "tree1"),
    ("tree2", "lamp", "bush2", "lamp"),
)
SIZES = {
    "tree": 14.0,
    "poplar": 7.0,
    "bush": 8.0,
    "cow": 9.0,
    "lamp": 6.5,
    "boat": 13.0,
    "night_boat": 13.0,
    "lighthouse": 21.0,
    "windmill": 24.0,
    "barrier": 6.6,
    LOG: 6.6,
    "trunk": 25.0,
    "signal": 4.0,
    "bow": 6.5,
    "clock": 15.0,
    "friend": 5.5,
    STAR: 3.5,
}


class TracksView(RaceView):
    """Draws the race"""

    def __init__(self, screen: pygame.Surface, track: Track):
        height = screen.get_height()
        size = 2 * screen.get_width(), round(HORIZON * height) + 2
        skies = [
            race_sprites.create_sky(sky, *size, seed=index + 11)
            for index, sky in enumerate(SKIES)
        ]
        super().__init__(screen, skies, [sky.haze for sky in SKIES], HORIZON)
        self.track = track
        self.camera_z = CAMERA_Z
        self.camera_height = CAMERA_HEIGHT
        self.tilt = 0.0
        self.train_position = (self.width / 2, 0.7 * self.height)
        self.wagon_age = ARRIVAL_DURATION  # Of the last wagon
        self.puffs: List[list] = []  # Steam: [x, y, age]
        self.next_puff = 0.0
        self.ring_limits: Dict[float, tuple] = {}
        self._load_sprites()
        self._load_trains()
        self._place_scenery()

    def _load_sprites(self) -> None:
        palettes = sprites.GREENS, sprites.SUNSET_GREENS, sprites.NIGHT_GREENS
        flowers = ((255, 120, 140), (255, 226, 120), WHITE)
        images = {
            "cow": sprites.create_cow(),
            "lamp": race_sprites.create_lamp(True, (52, 52, 96)),
            "boat": sprites.create_sailboat(False),
            "night_boat": sprites.create_sailboat(True),
            "lighthouse": sprites.create_lighthouse(),
            "barrier0": sprites.create_barrier(False),
            "barrier1": sprites.create_barrier(True),
            LOG: sprites.create_log(False),
            "trunk": sprites.create_log(True),
            "bow": sprites.create_bow(),
            "clock": sprites.create_clock(),
            STAR: race_sprites.create_star(),
        }
        for index, greens in enumerate(palettes):
            images[f"tree{index}"] = race_sprites.create_tree(greens, seed=index)
            images[f"poplar{index}"] = race_sprites.create_poplar(greens)
            colors = flowers if index == DAY else ()
            images[f"bush{index}"] = race_sprites.create_bush(greens, colors)
        for kind in ("stop", "go", "jump"):
            images[f"signal_{kind}"] = sprites.create_signal(kind)
        for frame in range(WINDMILL_FRAMES):
            angle = 90 * frame / WINDMILL_FRAMES
            images[f"windmill{frame}"] = sprites.create_windmill(angle)
        for kind in range(4):
            for up in (0, 1):
                image = race_sprites.create_cheering_friend(kind, bool(up), False)
                images[f"friend{kind}{up}"] = image
        self.sprites = {}
        for name, image in images.items():
            base = name.split("_sig")[0].rstrip("0123456789")
            if name.startswith("signal"):
                base = "signal"
            centered = name.startswith("signal") or name in ("bow", "clock")
            size = SIZES[base]
            self.sprites[name] = FadingSprite(image, size, 0.5 if centered else 1.0)
            self.sprites[name].preload(70 if size > 12 else 48, self.focal)

    def _load_trains(self) -> None:
        drivers = race_sprites.FOX, race_sprites.CAT, race_sprites.BEAR
        self.trains = [
            sprites.create_engine(color, driver)
            for color, driver in zip(sprites.ENGINE_COLORS, drivers)
        ]
        self.trains += [sprites.create_wagon(index) for index in range(NUM_WAGONS)]
        self.train_cache: Dict[tuple, pygame.Surface] = {}
        self.steam = []
        for step in range(8):
            size = max(4, round((22 + 6 * step) * self.zoom))
            self.steam.append(sprites.create_steam(size, 160 - 19 * step))

    def _place_scenery(self) -> None:
        """Sorted list of (position, what, x, height)"""
        track, rng = self.track, random.Random(3)
        items: List[tuple] = []
        station = track.length - STATION_BEFORE
        for index, position in enumerate(range(6, int(station) - 20, 18)):
            mood = track.mood(position)
            for side in (-1, 1):
                if track.in_tunnel(position, 16):
                    continue
                if track.on_bridge(position, 12):
                    self._place_sea(items, rng, index, position, side, mood)
                    continue
                if mood == NIGHT and position > station - 260:
                    continue  # Houses
                names = DECORATION[mood]
                name = names[(5 * index + 3 * side) % len(names)]
                x = 25.5 if name in ("lamp",) or "bush" in name else rng.uniform(28, 40)
                items.append((position, name, side * x, 0.0))
                if index % 9 == 4 and side == (-1) ** (index // 9) and mood != NIGHT:
                    items.append((position + 7, "windmill", side * 50.0, 0.0))
                elif index % 2:
                    name = f"tree{mood}"
                    items.append((position + 9, name, side * rng.uniform(46, 70), 0.0))
        for side in (-1, 1):
            position = station - 260
            while position < station - 34:
                length = rng.uniform(15, 22)
                house = House(side, 29.0, length, rng, WALLS, ROOFS, (None,))
                items.append((position + length, house, position, 0.0))
                items.append((position, "lamp", side * 24.5, 0.0))
                position += length + 2
        for start, end in track.tunnels:
            position = start
            while position < end:
                items.append((position + RING - 0.1, "tunnel", position, 0.0))
                position += RING
            items.append((start - 0.1, "mountain", 0.0, 0.0))
        position = station
        while position < track.length + STATION_AFTER:
            items.append((position + RING - 0.1, "station", position, 0.0))
            position += RING
        items.append((position, "end_wall", 0.0, 0.0))
        items.append((station - 0.1, "front", 0.0, 0.0))
        self.platform = station, position
        for index in range(24):
            place = track.length - 10 + 5.2 * index
            for side in (-1, 1):
                kind = (index + side) % 4
                x = side * (23.5 + 4.5 * ((index * 7 + side) % 3) / 2)
                items.append((place, "crowd", x, kind))
        items.append((track.length, "ribbon", 0.0, 0.0))
        self.scenery = sorted(items, key=lambda item: item[0])
        self.scenery_positions = [item[0] for item in self.scenery]

    @staticmethod
    def _place_sea(items, rng, index, position, side, mood) -> None:
        if index % 7 == 3 and side == 1:
            items.append((position, "lighthouse", 62.0, -WATER_DEPTH))
        elif (index + side) % 3 == 0:
            name = "boat" if mood == DAY else "night_boat"
            x = side * rng.uniform(34, 75)
            items.append((position, name, x, -WATER_DEPTH))

    # Animation

    def animate(self, dt: float) -> None:
        track = self.track
        turn = track.curve(track.position) * track.speed * 9 * self.zoom
        self.update(dt, track.mood(track.position + 20), turn)
        size = track.wagons / NUM_WAGONS
        ratio = min(1.0, 1.2 * dt)
        target = CAMERA_Z + (CAMERA_Z_WAGONS - CAMERA_Z) * size
        self.camera_z += (target - self.camera_z) * ratio
        target = CAMERA_HEIGHT + (CAMERA_HEIGHT_WAGONS - CAMERA_HEIGHT) * size
        target += 0.3 * track.height
        self.camera_height += (target - self.camera_height) * min(1.0, 3 * dt)
        self.camera_x = FOLLOW * track.x
        target = min(max(0.7 * track.velocity_x, -MAX_TILT), MAX_TILT)
        self.tilt += (target - self.tilt) * min(1.0, 9 * dt)
        self.wagon_age += dt
        self._blow_steam(dt)

    def _blow_steam(self, dt: float) -> None:
        speed = self.track.speed / SPEED
        self.next_puff -= dt * (0.4 + speed)
        if self.next_puff < 0:
            self.next_puff = 0.16
            x, y = self.train_position
            size = self.focal / self.camera_z
            self.puffs.append([x + random.uniform(-4, 4), y - 8.6 * size, 0.0])
        for puff in self.puffs:
            puff[0] += 70 * self.zoom * dt * (1 if puff[2] > 0.1 else 0)
            puff[1] -= (150 - 60 * speed) * self.zoom * dt
            puff[2] += dt / 0.9
        self.puffs = [puff for puff in self.puffs if puff[2] < 1]

    # Drawing

    def draw(self) -> None:
        track = self.track
        self.look(track.position, self.camera_height, track.curve, track.ground)
        self.ring_limits = {}
        self.draw_sky()
        self._draw_ground()
        self._draw_signs_on_tracks()
        self._draw_rails()
        for row in track.rows:
            self._draw_holes(row)
        for item in self._get_items():
            self._draw_item(*item)

    def _draw_ground(self) -> None:
        track = self.track
        was_bridge = True
        for near, far in self.merged_segments(5.0):
            index = self.base + near
            position = index * SEGMENT
            scale = self.limits[near][2]
            parity = index // 2 % 2
            mood = track.mood(position)
            bridge = track.on_bridge(position)
            if bridge:
                if not was_bridge:
                    _, y, size = self.limits[far]
                    rect = (0, y, self.width, WATER_DEPTH * size + 2)
                    self.screen.fill(self.color(CLIFFS[mood], size), rect)
                color = self.color(WATER[mood][parity], scale)
                self.fill_ground(near, far, color, WATER_DEPTH)
                self._draw_deck(near, far, mood, parity, scale)
            else:
                self._draw_land(near, far, mood, parity, scale)
            was_bridge = bridge

    def _draw_deck(self, near, far, mood, parity, scale) -> None:
        """Of a bridge, with a low wall on each side"""
        color = self.color(STONE[mood][parity], scale)
        self.strip(near, far, -DECK, DECK, color)
        x1, y1, scale1 = self.limits[near]
        x2, y2, scale2 = self.limits[far]
        light = self.color(mix(STONE[mood][0], WHITE, 0.35), scale)
        dark = self.color(mix(STONE[mood][1], (70, 50, 110), 0.25), scale)
        for side in (-DECK, DECK):
            a, b = x1 + side * scale1, x2 + side * scale2
            for low, high, tint in ((0, 2.2, dark), (2.0, 2.7, light)):
                points = [(a, y1 - low * scale1 + 1), (b, y2 - low * scale2)]
                points += [(b, y2 - high * scale2), (a, y1 - high * scale1 + 1)]
                pygame.draw.polygon(self.screen, tint, points)

    def _draw_land(self, near, far, mood, parity, scale) -> None:
        track = self.track
        position = (self.base + near) * SEGMENT
        start, end = self.platform
        in_station = start <= position < end
        in_tunnel = track.in_tunnel(position)
        ground = (82, 78, 104) if in_tunnel else GRASS[mood][parity]
        if in_station:
            ground = STATION_WALLS[parity]
        self.fill_ground(near, far, self.color(ground, scale))
        if near < 44 and not in_tunnel and not in_station and mood != NIGHT:
            block = int(position // 90)
            for side in (-1, 1):
                if (block + side) % 3 == 0:  # Rows of flowers
                    color = self.color(FIELDS[mood][(block + side) % 5 % 3], scale)
                    for row in range(4 if near < 26 else 1):
                        x = side * (42 + 6 * row)
                        width = 1.7 if near < 26 else 11
                        x = x if near < 26 else side * 51
                        self.strip(near, far, x - width, x + width, color)
        bed = BED[mood][parity]
        if in_tunnel:
            bed = mix(bed, (60, 56, 92), 0.6)
        self.strip(near, far, -DECK + 1.2, DECK - 1.2, self.color(bed, scale))
        middle = self.color(mix(bed, GRASS[mood][0], 0.55), scale)
        if near < 40 and not in_tunnel:
            for side in (-1, 1):  # Grass between the tracks of the others
                a, b = sorted((side * 10.3, side * 13.0))
                self.strip(near, far, a, b, middle)
        if in_station:
            edge = self.color((255, 232, 150), scale)
            for side in (-20.4, 20.4):
                self.strip(near, far, side - 0.5, side + 0.5, edge)

    def _draw_signs_on_tracks(self) -> None:
        """Seen early: red tracks are closed, yellow arrows mean jump"""
        for row in self.track.rows:
            if row.position < self.first:
                continue
            for lane, kind in enumerate(row.kinds):
                x = (lane - 1) * LANE
                if kind in (BARRIER, BROKEN):
                    self._draw_red_track(row.position, x)
                elif kind in LOW:
                    for index in range(4):
                        self._draw_arrow(row.position - 10 - 8 * index, x)

    def _draw_red_track(self, end: float, x: float) -> None:
        start, half = max(end - 46, self.first), 2.9
        if end - start < 2:
            return
        corners = [(start, x - half, 0), (start, x + half, 0)]
        corners += [(end, x + half, 0), (end, x - half, 0)]
        self.quad(corners, (244, 110, 104))

    def _draw_arrow(self, start: float, x: float) -> None:
        if start < self.first or start + 5 > self.last:
            return
        glow = 0.5 + 0.5 * math.sin(9 * self.time + start / 5)
        color = mix((255, 190, 40), (255, 244, 170), glow)
        for side in (-1, 1):
            arrow = [(start, x + 2.7 * side, 0), (start + 2.6, x, 0)]
            arrow += [(start + 5.2, x, 0), (start + 2.6, x + 2.7 * side, 0)]
            self.quad(arrow, color)

    def _draw_rails(self) -> None:
        track = self.track
        mood = track.mood(track.position)
        for n in range(26, 0, -1):  # Sleepers, drawn as simple rectangles
            index = self.base + n
            x, y, scale = self.limits[n]
            if y > self.height + 20:
                continue
            color = self.color(SLEEPERS[track.mood(index * SEGMENT)], scale)
            size = 5.0 * scale
            tracks = (-OUTER_TRACK, -LANE, 0, LANE, OUTER_TRACK)
            for shift in (0.0, 3.0):
                place = self.project(index * SEGMENT + shift)
                if place is None:
                    continue
                x, y, scale = place
                thickness = max(2, 0.032 * scale * scale)
                thickness = min(thickness, 0.5 * scale)
                for center in tracks:
                    left = x + center * scale - size / 2
                    self.screen.fill(color, (left, y, size, thickness))
        limits = [self.limits[n] for n in RAIL_POINTS]
        color = self.color(RAILS[mood], self.focal / 110)
        for center in (-OUTER_TRACK, -LANE, 0, LANE, OUTER_TRACK):
            for side in (-RAIL_GAP, RAIL_GAP):
                rail = center + side
                left = [(x + (rail - RAIL) * s, y) for x, y, s in limits]
                right = [(x + (rail + RAIL) * s + 1, y) for x, y, s in limits]
                pygame.draw.polygon(self.screen, color, left + right[::-1])

    def _draw_holes(self, row: Row) -> None:
        """Pieces of the bridge are missing"""
        if GAP not in row.kinds or row.position < self.first:
            return
        mood = self.track.mood(row.position)
        start, end = row.position, row.position + row.length(row.kinds.index(GAP))
        groups = [(-DECK + 2, DECK - 2)] if row.wide else []
        if not row.wide:
            groups = [
                ((lane - 1) * LANE - 3.1, (lane - 1) * LANE + 3.1)
                for lane, kind in enumerate(row.kinds)
                if kind == GAP
            ]
        for left, right in groups:
            hole = [(start, left, 0), (start, right, 0), (end, right, 0)]
            self.quad([*hole, (end, left, 0)], WATER[mood][0])
            wall = [(end, left, 0), (end, right, 0), (end, right, -3)]
            self.quad([*wall, (end, left, -3)], mix(CLIFFS[mood], (60, 40, 90), 0.3))
            if row.wide:  # The other trains have their own small bridge
                for center in (-OUTER_TRACK, OUTER_TRACK):
                    a, b = center - 2.6, center + 2.6
                    bridge = [(start, a, 0), (start, b, 0), (end, b, 0), (end, a, 0)]
                    self.quad(bridge, sprites.WOOD)

    def _get_items(self) -> List[tuple]:
        """Everything standing on the ground, the furthest first"""
        track = self.track
        first, last = self.first, self.last
        start = bisect_left(self.scenery_positions, first)
        stop = bisect_left(self.scenery_positions, last + 20)
        items = self.scenery[start:stop]
        for star in track.stars:
            if first < star.position < last:
                items.append((star.position, STAR, star.x, star.height))
        for row in track.rows:
            if first < row.position < last:
                items.append((row.position, "row", row, 0.0))
        items.append((track.position, "engine", 0.0, 0.0))
        for index, gap in enumerate(track.gaps):
            items.append((track.position + gap, "rival", index, 0.0))
        for index, (position, x, height) in enumerate(track.wagon_places()):
            if index == track.wagons - 1 and self.wagon_age < ARRIVAL_DURATION:
                fall = 1 - self.wagon_age / ARRIVAL_DURATION
                height += 9 * fall * fall
            items.append((position, "wagon", (index, x), height))
        return sorted(items, key=lambda item: -item[0])

    def _draw_item(self, position: float, what, x, height: float) -> None:
        if isinstance(what, House):
            self.draw_house(what, x, True)
        elif what == "row":
            self._draw_row(x)
        elif what == "engine":
            self._draw_engine()
        elif what == "wagon":
            index, x = x
            self._draw_train(3 + index, position, x, height, 0, sprites.WAGON_WIDTH)
        elif what == "rival":
            side = -1 if x == 0 else 1
            size = sprites.ENGINE_WIDTH
            self._draw_train(1 + x, position, side * OUTER_TRACK, 0.0, 0, size)
        elif what in ("tunnel", "station"):
            self._draw_ring(what, x)
        elif what in ("mountain", "front"):
            self._draw_entrance(what, position)
        elif what == "end_wall":
            self._draw_end_wall(position)
        elif what == "ribbon":
            self._draw_ribbon(position)
        elif what == "crowd":
            party = self.track.finished or self.track.position > self.track.length - 60
            up = int(3 * self.time + position) % 2 if party else 0
            hop = 1.2 * abs(math.sin(6 * self.time + position)) if party else 0.0
            name = f"friend{height}{up}"
            self.draw_sprite(self.sprites[name], position, x, hop)
        else:
            if what == "windmill":
                what = f"windmill{int(7 * self.time) % WINDMILL_FRAMES}"
            elif what == STAR:
                height += 1.4 + 0.35 * math.sin(4 * self.time + position / 9)
            elif "boat" in what:
                height += 0.5 * math.sin(1.5 * self.time + position)
            self.draw_sprite(self.sprites[what], position, x, height)

    # Obstacles

    def _draw_row(self, row: Row) -> None:
        position = row.position
        if row.kinds[0] == LOG and row.wide:
            self.draw_sprite(self.sprites["trunk"], position, 0.4, -0.3)
        else:
            blink = int(3.5 * self.time) % 2
            for lane, kind in enumerate(row.kinds):
                x = (lane - 1) * LANE
                if kind == BARRIER:
                    self.draw_sprite(self.sprites[f"barrier{blink}"], position, x)
                elif kind == LOG:
                    self.draw_sprite(self.sprites[LOG], position, x, -0.3)
                elif kind == BROKEN and row.hit_age < 1.2:  # Flies away
                    age = row.hit_age
                    height = 26 * age - 20 * age * age
                    place = self.project(position + 26 * age, x + 12 * age, height)
                    if place:
                        image = self.sprites["barrier1"].get(place[2], self.focal)
                        image = pygame.transform.rotate(image, 400 * age)
                        self.screen.blit(image, image.get_rect(center=place[:2]))
        self._draw_signals(row)

    def _draw_signals(self, row: Row) -> None:
        """A gantry with one light above each track"""
        place = self.project(row.position, 0.0, 0.0)
        if place is None or place[2] > self.focal / 17:
            return
        x, y, scale = place
        color = self.color(sprites.IRON, scale)
        # It rises quickly when the train arrives: nothing in front of the engine
        passed = max(0.0, self.track.position + 4 - row.position)
        height = SIGNAL_HEIGHT + 2.2 * passed
        top, width = y - height * scale, max(2, 0.6 * scale)
        for side in (-11.6, 11.6):
            rect = (x + side * scale - width / 2, top, width, height * scale)
            self.screen.fill(color, rect)
        self.screen.fill(color, (x - 11.6 * scale, top, 23.2 * scale, width))
        for lane, kind in enumerate(row.kinds):
            name = "jump" if kind in LOW else "stop" if kind else "go"
            sprite = self.sprites[f"signal_{name}"]
            center = x + (lane - 1) * LANE * scale, top + width / 2
            sprite.draw(self.screen, *center, scale, self.focal)

    # Tunnels and station

    def _project_arch(self, position: float, size: Tuple[float, float]):
        """Points of the section, from left to right"""
        key = position, size
        if key not in self.ring_limits:
            place = self.project(position)
            if place:
                x, y, scale = place
                width, height = size[0] * scale, size[1] * scale
                place = [(x + a * width, y - b * height) for a, b in ARCH]
            self.ring_limits[key] = place
        return self.ring_limits[key]

    def _draw_ring(self, kind: str, position: float) -> None:
        start = max(position, self.first + 0.1)
        end = min(position + RING, self.last - 0.1)
        size = TUNNEL_SIZE if kind == "tunnel" else STATION_SIZE
        near, far = self._project_arch(start, size), self._project_arch(end, size)
        if end - start < 1 or near is None or far is None:
            return
        scale = self.focal / (start - self.track.position + self.camera_z)
        index = round(position / RING)
        count = len(ARCH) - 1
        for facet in range(count):
            side = min(facet, count - 1 - facet)
            if kind == "tunnel":
                color = TUNNEL_WALLS[(3 * index + 5 * facet) % 4]
                if index % 2 == 0:  # Warm light of the lamps
                    color = mix(
                        color, (255, 190, 110), (0.34, 0.5, 0.3, 0.1)[side // 2]
                    )
            elif side < 2:
                color = STATION_WALLS[index % 2]
            else:
                color = GLASS[(3 * index + 5 * facet) % 4]
            points = (near[facet], far[facet], far[facet + 1], near[facet + 1])
            pygame.draw.polygon(self.screen, self.color(color, scale), points)
        if kind == "station":  # Iron ribs, and lamps
            color = self.color((255, 226, 160), scale)
            width = max(1, round(0.5 * scale))
            if width < 40:
                pygame.draw.lines(self.screen, color, False, near, width)
                for facet in range(3, count - 1, 2):
                    start_point, end_point = near[facet], far[facet]
                    thin = max(1, width // 2)
                    pygame.draw.line(self.screen, color, start_point, end_point, thin)
        elif index % 2 == 0:
            for facet in (3, count - 3):
                radius = max(2, 0.8 * scale)
                color = self.color((255, 236, 170), scale)
                pygame.draw.circle(self.screen, color, near[facet], radius)

    def _draw_entrance(self, kind: str, position: float) -> None:
        """Hill with a hole, or front of the station"""
        size = TUNNEL_SIZE if kind == "mountain" else STATION_SIZE
        arch = self._project_arch(position, size)
        place = self.project(position)
        if arch is None or place[2] > self.focal / 12:
            return
        x, y, scale = place
        mood = self.track.mood(position)

        def put(points):
            return [(x + a * scale, y - b * scale) for a, b in points]

        if kind == "mountain":
            outlines = (
                [(0, 66), (-20, 63), (-44, 50), (-66, 36), (-96, 16), (-130, -1)],
                [(0, 66), (16, 60), (40, 54), (62, 34), (100, 14), (140, -1)],
            )
            colors = ROCKS[mood], mix(ROCKS[mood], (60, 50, 110), 0.14)
            trim, width = STONE[mood][0], 2.4
        else:
            outlines = (
                [(0, 56), (-24, 56), (-26, 50), (-44, 50), (-48, 56), (-52, -1)],
                [(0, 56), (24, 56), (26, 50), (44, 50), (48, 56), (52, -1)],
            )
            colors = (238, 178, 132), (226, 164, 126)
            trim, width = (255, 240, 200), 1.8
        middle = len(arch) // 2
        for index, outline in enumerate(outlines):
            hole = arch[middle:] if index else arch[: middle + 1][::-1]
            foot = put([((1 if index else -1) * size[0], -1)])
            points = put(outline) + foot + list(hole)[::-1]
            pygame.draw.polygon(self.screen, self.color(colors[index], scale), points)
        thickness = max(2, round(width * scale))
        color = self.color(trim, scale)
        pygame.draw.lines(self.screen, color, False, arch, thickness)
        for point in arch[1:-1]:
            pygame.draw.circle(self.screen, color, point, thickness / 2)
        if kind == "front":
            sprite = self.sprites["clock"]
            sprite.draw(self.screen, x, y - 50 * scale, 0.62 * scale, self.focal)

    def _draw_end_wall(self, position: float) -> None:
        """Large window at the end of the station"""
        arch = self._project_arch(position, STATION_SIZE)
        place = self.project(position)
        if arch is None:
            return
        x, y, scale = place
        pygame.draw.polygon(self.screen, self.color(GLASS[1], scale), arch)
        color = self.color((255, 226, 160), scale)
        width = max(1, round(0.5 * scale))
        for point in arch[2:-2:2]:
            pygame.draw.line(self.screen, color, (x, y - 10 * scale), point, width)
        wall = (x - 34 * scale, y - 11 * scale, 68 * scale, 11 * scale + 2)
        self.screen.fill(self.color(STATION_WALLS[0], scale), wall)
        for index in range(-3, 4):
            door = (x + (9 * index - 2.4) * scale, y - 8 * scale, 4.8 * scale)
            self.screen.fill(self.color((255, 240, 190), scale), (*door, 8 * scale + 2))
        sprite = self.sprites["clock"]
        sprite.draw(self.screen, x, y - 21 * scale, 0.9 * scale, self.focal)

    def _draw_ribbon(self, position: float) -> None:
        """Across the three tracks. Falls on both sides when the train arrives"""
        place = self.project(position)
        if place is None or place[2] > self.focal / 11:
            return
        x, y, scale = place
        age = self.track.after_finish
        post = self.color((255, 232, 170), scale)
        for side in (-10.4, 10.4):
            rect = (x + (side - 0.4) * scale, y - 8 * scale, 0.8 * scale, 8 * scale)
            self.screen.fill(post, rect)
        color = self.color(sprites.RED, scale)
        for side in (-1, 1):
            points = []
            for step in range(9):
                ratio = step / 8
                angle = min(1.45, 4 * age) * (1 - 0.15 * ratio)
                a = side * (10.4 - 10.4 * ratio * math.cos(angle))
                b = 7 - 10.4 * ratio * math.sin(angle) * 0.62
                b += 0.35 * math.sin(7 * self.time + 5 * ratio) * ratio
                points.append((x + a * scale, y - b * scale))
            lower = [(a, b + 1.5 * scale) for a, b in points]
            pygame.draw.polygon(self.screen, color, points + lower[::-1])
        if not self.track.finished:
            bow = self.sprites["bow"]
            bow.draw(self.screen, x, y - 6 * scale, scale, self.focal)

    # Trains

    def _draw_train(self, index, position, x, height, tilt, width) -> None:
        place = self.project(position, x)
        if place is None or place[1] > self.height + 260 * self.zoom:
            return
        center, ground, scale = place
        level = round(math.log(scale) / TRAIN_SCALE_STEP)
        key = index, level, tilt
        image = self.train_cache.get(key)
        if image is None:
            if len(self.train_cache) > 200:
                self.train_cache.clear()
            source = self.trains[index]
            ratio = math.exp(level * TRAIN_SCALE_STEP) * width / source.get_width()
            if tilt:
                image = pygame.transform.rotozoom(source, -tilt, ratio)
            else:
                image = scaled(source, ratio)
            self.train_cache[key] = compress(image)
        if fog_step(self.focal / scale) < 12 and height < 12:
            rect = pygame.Rect(0, 0, 5.6 * scale, 1.5 * scale)
            rect.center = center, ground - 0.2 * scale
            color = SHADOWS[self.track.mood(position)]
            pygame.draw.ellipse(self.screen, color, rect)
        shake = 0.05 * math.sin(26 * self.time + 2 * index) * self.track.speed / SPEED
        bottom = ground - (height + shake) * scale
        rect = image.get_rect(midbottom=(center, bottom + 0.2 * scale))
        self.screen.blit(image, rect)

    def _draw_engine(self) -> None:
        track = self.track
        tilt, height = self.tilt, track.height
        if track.shock > 0:  # Funny bounce
            tilt += 13 * track.shock * math.sin(20 * track.shock)
            if track.leap is None:
                height += 2.4 * track.shock * abs(math.sin(11 * track.shock))
        tilt = min(max(TILT_STEP * round(tilt / TILT_STEP), -MAX_TILT), MAX_TILT)
        x, ground, scale = self.project(track.position, track.x)
        self.train_position = (x, ground - height * scale)
        size = sprites.ENGINE_WIDTH
        self._draw_train(0, track.position, track.x, height, tilt, size)
        for x, y, age in self.puffs:
            image = self.steam[min(int(age * len(self.steam)), len(self.steam) - 1)]
            self.screen.blit(image, image.get_rect(center=(x, y)))


ARCH = sprites.create_arch_section()


class ExpressScene(WorldScene):
    MUSIC = "music_express"
    HINT = MOVE_SIDE
    SOUNDS = (
        "shimmer_win",
        "whistle",
        "whoosh",
        "boing",
        "bump",
        "land",
        "magic",
        "sparkle",
        "pop",
        *CHIMES,
    )

    def load(self) -> None:
        self.track = Track(self.duration)
        self.view = TracksView(self.screen, self.track)
        self.sparkles = Sparkles(self.zoom)
        self._load_icons()
        self.warning: Optional[str] = None
        self.icon_pulse = 0.0
        self.whistled = False

    def _load_icons(self) -> None:
        """Small train at the top of the screen: the wagons appear one by one"""
        ratio = 0.3 * self.zoom
        self.engine_icon = compress(scaled(self.view.trains[0], ratio))
        self.icons, self.empty_icons = [], []
        for image in self.view.trains[3:]:
            icon = scaled(image, ratio).convert_alpha()
            empty = icon.copy()
            empty.fill((0, 0, 0, 90), special_flags=pygame.BLEND_RGBA_MULT)
            empty.fill((50, 54, 100, 0), special_flags=pygame.BLEND_RGBA_ADD)
            self.icons.append(icon)
            self.empty_icons.append(empty)

    def play(self, dt: float, playing: bool) -> None:
        track, motion = self.track, self.motion
        side = motion.side + 0.25 * motion.lean
        arms = motion.arms_up or motion.jumped
        if playing and not self.whistled:
            self.whistled = True
            play_sound("whistle")
        for event in track.update(dt, side, arms, playing):
            self._handle(event)
        self.view.animate(dt)
        self.sparkles.update(dt)
        self.score = track.collected
        self.icon_pulse = max(0.0, self.icon_pulse - 1.6 * dt)
        if playing:
            self._help()
        if track.after_finish > 2.4:
            self.win(3 if track.wagons >= NUM_WAGONS // 2 else 2)

    def _help(self) -> None:
        """Show the right gesture before the first obstacles, or after a bump"""
        track = self.track
        row = track.coming_row
        if row is None or not row.warned or track.leap:
            return
        kind = row.kinds[track.lane]
        if kind in LOW and (track.jumps < 2 or track.help > 0):
            self.show_hint(CROUCH_JUMP if track.jumps % 2 else ARMS_UP, 0.3)
        elif kind == BARRIER and (track.avoided < 2 or track.help > 0):
            self.show_hint(MOVE_SIDE, 0.3)

    def _handle(self, event: str) -> None:
        track, zoom = self.track, self.zoom
        x, y = self.view.train_position
        middle = x, y - 90 * zoom
        burst = self.particles.burst
        if event == STAR:
            play_sound(CHIMES[min(track.combo, len(CHIMES)) - 1])
            burst(middle, GOLD, 8, 320 * zoom, 8 * zoom, 0.45)
        elif event == WAGON:
            play_sound("magic")
            self.view.wagon_age = 0.0
            self.icon_pulse = 1.0
            burst(middle, RAINBOW, 34, 640 * zoom, 10 * zoom, 0.8)
        elif event == LANE_CHANGE:
            play_sound("whoosh")
            burst((x, y), GOLD, 10, 300 * zoom, 6 * zoom, 0.35)
        elif event == LEAP:
            play_sound("whoosh")
            burst((x, y), SMOKE, 18, 380 * zoom, 14 * zoom, 0.5)
        elif event in (OVER, AVOIDED):
            self._add_sparkles(middle, 16 if event == OVER else 6)
            if event == OVER:
                play_sound("sparkle")
        elif event == LAND:
            play_sound("land")
            burst((x, y), SMOKE, 20, 400 * zoom, 12 * zoom, 0.5)
        elif event in (BUMP, BOUNCE):
            play_sound("boing")
            burst(middle, [*SMOKE, *GOLD], 30, 560 * zoom, 14 * zoom, 0.7)
        elif event == TUNNEL:
            play_sound("whistle")
        elif event == RIBBON:
            play_sound("whistle")
            play_sound("sparkle")
            for place in ((0.2, 0.4), (0.8, 0.4), (0.5, 0.5)):
                place = place[0] * self.width, place[1] * self.height
                burst(place, RAINBOW, 50, 800 * zoom, 11 * zoom, 1.2)

    def _add_sparkles(self, position, count: int) -> None:
        for _ in range(count):
            self.sparkles.add(*position, 420)

    def draw_world(self) -> None:
        self.view.draw()
        self.sparkles.draw(self.screen)

    def draw_hud(self) -> None:
        track = self.track
        step, bottom = 72 * self.zoom, 122 * self.zoom
        x = self.width / 2 - step * NUM_WAGONS / 2
        rail = (x - 46 * self.zoom, bottom, step * NUM_WAGONS + 92 * self.zoom)
        self.screen.fill(sprites.DARK, (*rail, max(2, 5 * self.zoom)))
        self.screen.blit(
            self.engine_icon, self.engine_icon.get_rect(midbottom=(x, bottom))
        )
        for index, icon in enumerate(self.icons):
            x += step
            y = bottom
            if index == track.wagons - 1:
                y -= 30 * self.zoom * abs(math.sin(2 * math.pi * self.icon_pulse))
            rect = icon.get_rect(midbottom=(x, y))
            if index < track.wagons:
                self.screen.blit(icon, rect)
                continue
            self.screen.blit(self.empty_icons[index], rect)
            if index == track.wagons:  # Fills up with the stars
                height = round(track.filling * 0.72 * rect.height)
                part = (0, rect.height - height, rect.width, height)
                self.screen.blit(icon, (rect.left, rect.bottom - height), part)

    def autopilot(self, body: FakeBody) -> None:
        track = self.track
        row = track.coming_row
        lane = track.lane
        ready = False
        if row is not None and row.position - track.position < 95:
            kinds = row.kinds
            if None in kinds:
                lane = kinds.index(None)
            elif kinds[lane] not in LOW:
                lane = next(i for i, kind in enumerate(kinds) if kind in LOW)
            ready = kinds[lane] in LOW and row.position - track.position < 36
        body.side = 0.8 * (lane - 1)
        body.hands = UP if ready else DOWN

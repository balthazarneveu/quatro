"""A cat and her kittens run over the roofs of an old town, from sunset to a starry night."""

import math
import random
from typing import List, Optional, Sequence

import pygame

from quatro.control.body_motion import LEFT, RIGHT
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.games.roofs_world import (
    BIRDS,
    BOUNCE,
    CAUGHT,
    FALL,
    GAP,
    JOINED,
    JUMP,
    LANDED,
    LANTERN,
    MISSED,
    READY,
    ROPE,
    RUN,
    SIT,
    WAIT,
    Cat,
    Gap,
    RoofsWorld,
)
from quatro.games.world_scene import WorldScene
from quatro.graphics.animation import roofs_sprites as sprites
from quatro.graphics.animation.cat_sprites import (
    COATS,
    RUN_CYCLE,
    WALK_CYCLE,
    CatSprites,
)
from quatro.graphics.animation.roofs_sprites import MOODS, NIGHT, PARTY
from quatro.graphics.animation.unicorn_sprites import WHITE, create_twinkle, mix
from quatro.graphics.pictograms import ARMS_UP
from quatro.sound.sound import play_sound

Vector = pygame.Vector2

LEAD, LAST_LEAD = 262.0, 348.0  # Position of the mother on the screen
GOLD = [(255, 250, 220), (255, 224, 130), (255, 196, 96)]
DUST = [(255, 236, 214), (226, 196, 190)]
LANTERNS = ((255, 120, 96), (255, 190, 84), (120, 214, 190), (246, 140, 190))
FAR_SPEED, NEAR_SPEED = 0.09, 0.28  # Relative to the roofs
NUM_TURNS = 16  # Frames to repaint a layer
MOOD_TIMES = ((0.12, 0.0), (0.4, 1.0), (0.7, 2.0))  # (progress, mood)
MELODY = tuple(f"chime_{index}" for index in range(5))
# Sitting cat drawn by the stars, in a square. Each point is linked to the previous one
CAT = ((-0.04, 0.58), (-0.1, 0.76), (0.04, 0.92), (0.26, 0.9), (0.24, 0.66))
CAT += ((0.36, 0.44), (0.5, 0.28), (0.5, 0.12), (0.52, -0.06), (0.62, 0.04))
CAT += ((0.73, 0.04), (0.82, -0.06), (0.85, 0.14), (0.76, 0.27), (0.68, 0.34))
CAT += ((0.7, 0.6), (0.76, 0.93), (0.5, 0.94), (0.26, 0.9))
CAT_PLACE, CAT_SIZE = (214, 118), 330
SKY_RATIO = 0.62  # Part of the lights needed to complete it


def get_mood(progress: float) -> float:
    """0 = sunset, 1 = dusk, 2 = night"""
    previous = (0.0, 0.0)
    for point in MOOD_TIMES:
        if progress <= point[0]:
            ratio = (progress - previous[0]) / (point[0] - previous[0])
            return previous[1] + (point[1] - previous[1]) * ratio
        previous = point
    return float(NIGHT)


class LiveLayer:
    """Picture whose colors slowly change: a few rows are repainted at each frame"""

    def __init__(self, images: Sequence[pygame.Surface]):
        self.images = images
        self.image = images[0].copy()
        self.turn = 0
        self.changed = 0  # Turns left to repaint everything
        self.mood = 0.0

    def update(self, mood: float) -> None:
        if mood != self.mood:
            self.mood, self.changed = mood, NUM_TURNS
        if self.changed == 0:
            return
        self.changed -= 1
        width, height = self.image.get_size()
        first = min(int(mood), len(self.images) - 1)
        start = (self.turn * 7) % NUM_TURNS  # Scattered: nobody can see it
        areas = [(0, y, width, 2) for y in range(2 * start, height, 2 * NUM_TURNS)]
        for area in areas:
            self.image.fill((0, 0, 0, 0), area)
        self.image.blits([(self.images[first], area, area) for area in areas])
        if mood > first:
            second = self.images[first + 1]
            second.set_alpha(round(255 * (mood - first)))
            self.image.blits([(second, area, area) for area in areas])
            second.set_alpha(255)
        self.turn += 1

    def draw(self, screen: pygame.Surface, x: float, y: float) -> None:
        """Repeated on the sides"""
        width = self.image.get_width()
        left = -(round(x) % width)
        while left < screen.get_width():
            screen.blit(self.image, (left, round(y)))
            left += width


class RoofsScene(WorldScene):
    MUSIC = "music_roofs"
    HINT = ARMS_UP
    LOADING_COLOR = (120, 62, 120)
    SOUNDS = ("shimmer_win", "sparkle", "magic", "boing", "land", "flap", "whoosh")
    SOUNDS += ("pop", *MELODY)

    # --------------------------------------------------------------- loading

    def load(self) -> None:
        self.world = RoofsWorld(self.duration)
        self.lead = LEAD
        self.camera = -LEAD
        self.mood = 0.0
        self.note = 0
        self.sky_points = 0  # Lit stars of the constellation
        self.sky_age = 0.0  # Time of the last one
        self.comets: List[list] = []  # [start, age, index of the point]
        self.glints: List[list] = []  # [x, y, age, duration, size], in the world
        self.birds: List[list] = []  # [x, y, vx, vy, phase]
        self.last_raise = -9.0
        zoom = self.zoom
        size = self.width, round(sprites.SKY_HEIGHT * zoom)
        self.sky = LiveLayer([sprites.create_sky(mood, *size) for mood in MOODS])
        self.far = LiveLayer([sprites.create_far_city(mood, zoom) for mood in MOODS])
        near = [sprites.create_near_city(mood, zoom) for mood in MOODS]
        # The lower part is not transparent: faster
        self.street_top = round(sprites.STREET_TOP * zoom)
        area = pygame.Rect(0, 0, near[0].get_width(), self.street_top)
        self.near = LiveLayer([image.subsurface(area).copy() for image in near])
        area.update(0, area.bottom, area.width, near[0].get_height() - area.bottom)
        self.street = LiveLayer([image.subsurface(area).convert() for image in near])
        self.sun = sprites.create_sun(58 * zoom)
        self.moon = sprites.create_moon(178 * zoom)
        self.cats = [CatSprites(coat, zoom) for coat in COATS]
        self._load_houses()
        self._load_lights()

    def _get_light(self, x: float) -> tuple:
        """Color of the houses at this place, and part of the windows with a light"""
        mood = get_mood(min(max(x / self.world.goal, 0.0), 1.0))
        first = min(int(mood), NIGHT - 1)
        a, b, ratio = MOODS[first], MOODS[first + 1], mood - first
        return mix(a.light, b.light, ratio), a.windows + (b.windows - a.windows) * ratio

    def _load_houses(self) -> None:
        zoom = self.zoom
        self.houses = []
        for roof in self.world.roofs:
            light, lit = self._get_light((roof.start + roof.end) / 2)
            design = 0 if roof.last else sprites.choose_design(roof.index)
            house = round(roof.end - roof.start), design
            self.houses.append(sprites.create_house(*house, light, lit, zoom))
        self.party_house = sprites.create_house(*house, MOODS[PARTY].light, 1.0, zoom)
        self.nets = {}
        creators = sprites.create_awning, sprites.create_laundry
        for gap in self.world.gaps:
            if gap.kind == GAP:
                light = mix(self._get_light(gap.middle)[0], WHITE, 0.35)
                width = gap.end - gap.start + 24
                create = creators[gap.index % 2]
                self.nets[gap.index] = create(width, gap.index // 2, light, zoom)
        self.bird_images = []
        for mood in MOODS[:PARTY]:
            light = mix(mood.light, WHITE, 0.3)
            flaps = (None, 1, 0.5, -0.2, -0.8, -0.2, 0.5)
            self.bird_images.append(
                [sprites.create_bird(flap, light, zoom) for flap in flaps]
            )

    def _load_lights(self) -> None:
        zoom = self.zoom
        self.stars = sprites.create_star(19 * zoom)
        self.star_glow = sprites.create_halo(96 * zoom, (255, 190, 90), 0.62)
        self.lanterns = [
            [sprites.create_lantern(color, lit, zoom) for color in LANTERNS]
            for lit in (False, True)
        ]
        self.lantern_glows = [
            sprites.create_halo(150 * zoom, color, 0.62) for color in LANTERNS
        ]
        self.point_glow = sprites.create_halo(58 * zoom, (255, 226, 150), 0.8)
        self.twinkles = [
            create_twinkle(max(4, round(size * zoom)), (255, 232, 160))
            for size in range(6, 42, 6)
        ]
        goal = sum(not light.lantern for light in self.world.lights)
        self.lights_per_point = SKY_RATIO * goal / len(CAT)

    # ------------------------------------------------------------------ game

    def play(self, dt: float, playing: bool) -> None:
        motion, world = self.motion, self.world
        raised = motion.is_raised(LEFT) or motion.is_raised(RIGHT)
        for name, x, y in world.update(dt, playing, motion.jumped, raised):
            self._handle(name, x, y)
        gap = world.next_gap(world.mother.x)
        if playing and gap and gap.index == 0 and gap.start - world.mother.x < 420:
            self.show_hint(duration=0.3)
        lead = LAST_LEAD if gap is None else LEAD
        self.lead += (lead - self.lead) * min(1.0, 0.8 * dt)
        self.camera = world.mother.x - self.lead
        self._change_mood()
        self._move_effects(dt)
        if world.sitting > 0:
            self._complete_sky(dt)
        if world.finished:
            self.win(3)

    def _change_mood(self) -> None:
        self.mood = get_mood(self.world.progress)
        if self.world.sitting > 0:  # The whole town lights up
            self.mood = NIGHT + min(self.world.sitting / 3, 1.0)
        for layer in (self.sky, self.far, self.near, self.street):
            layer.update(self.mood)

    def _handle(self, name: str, x: float, y: float) -> None:
        if name in (CAUGHT, LANTERN):
            play_sound(MELODY[self.note % len(MELODY)])
            self.note += 1
            self._add_glints(x, y + (30 if name == LANTERN else 0), 6, 44)
        if name == CAUGHT:
            start = Vector(x - self.camera, y)
            self.comets.append([start, 0.0, self.sky_points % len(CAT)])
        elif name == JUMP:
            self.note = 0
            play_sound("whoosh")
            self._add_dust(x, y, 7)
        elif name == READY:
            self._add_glints(x, y - 10, 5, 50)
        elif name == LANDED:
            play_sound("land")
            self._add_dust(x + 20, y, 10)
        elif name == BOUNCE:
            play_sound("boing")
            self._add_glints(x, y, 5, 60)
        elif name == MISSED:
            self.show_hint(duration=3.5)
        elif name == JOINED:
            play_sound("sparkle")
            play_sound("pop")
            self._add_glints(x, y - 40, 14, 70)
        elif name == BIRDS:
            play_sound("flap")
            for k in range(6):
                speed = random.uniform(150, 260), -random.uniform(150, 290)
                self.birds.append([x + 34 * (k - 2), y - 12, *speed, random.random()])

    def _add_dust(self, x: float, y: float, count: int) -> None:
        zoom = self.zoom
        position = (x - self.camera) * zoom, (y - 3) * zoom
        self.particles.burst(position, DUST, count, 110 * zoom, 6 * zoom, 0.45)

    def _add_glints(self, x: float, y: float, count: int, spread: float) -> None:
        for _ in range(count):
            around = Vector(spread * random.uniform(0.2, 1), 0)
            point = Vector(x, y) + around.rotate(random.uniform(0, 360))
            delay, duration = -random.uniform(0, 0.25), random.uniform(0.35, 0.8)
            self.glints.append([*point, delay, duration, random.uniform(0.4, 1)])

    def _move_effects(self, dt: float) -> None:
        for glint in self.glints:
            glint[2] += dt
        self.glints = [glint for glint in self.glints if glint[2] < glint[3]]
        for comet in self.comets:
            comet[1] += 1.1 * dt
        if any(comet[1] >= 1 for comet in self.comets):
            points = int(self.world.caught / self.lights_per_point)
            self._light_sky(min(points, len(CAT)))
            self.comets = [comet for comet in self.comets if comet[1] < 1]
        for bird in self.birds:
            bird[0] += bird[2] * dt
            bird[1] += bird[3] * dt
            bird[2] += 90 * dt
            bird[4] += 2.6 * dt
        self.birds = [bird for bird in self.birds if bird[1] > -60]

    def _light_sky(self, points: int) -> None:
        if points > self.sky_points:
            self.sky_points = points
            self.sky_age = self.time

    def _complete_sky(self, dt: float) -> None:
        """The constellation is always complete at the end"""
        if self.sky_points < len(CAT) and self.time - self.sky_age > 0.16:
            self._light_sky(self.sky_points + 1)
            play_sound("magic" if self.sky_points == len(CAT) else "sparkle")
        if random.random() < 9 * dt:
            x, y = random.uniform(0, 720), random.uniform(60, 620)
            self._add_glints(x + self.camera, y, 1, 10)

    # --------------------------------------------------------------- drawing

    def draw_world(self) -> None:
        screen, zoom, world = self.screen, self.zoom, self.world
        screen.blit(self.sky.image, (0, 0))
        self._draw_sun_and_moon()
        self._draw_constellation()
        camera = self.camera * zoom
        self.far.draw(screen, FAR_SPEED * camera, sprites.FAR_TOP * zoom)
        top = round(sprites.NEAR_TOP * zoom)
        self.near.draw(screen, NEAR_SPEED * camera, top)
        self.street.draw(screen, NEAR_SPEED * camera, top + self.street_top)
        left, right = self.camera - 60, self.camera + 780
        gaps = [gap for gap in world.gaps if gap.end > left and gap.start < right]
        for gap in gaps:
            if gap.kind == GAP:
                x = (gap.start - 12 - self.camera) * zoom
                y = (gap.net - 42 + 1.2 * gap.push) * zoom
                screen.blit(self.nets[gap.index], (round(x), round(y)))
        for roof, image in zip(world.roofs, self.houses):
            if roof.end > left and roof.start < right:
                self._draw_house(roof, image)
        for gap in gaps:
            if gap.kind == ROPE:
                self._draw_rope(gap)
        self._draw_birds(left, right)
        for cat in reversed(world.cats):
            if left < cat.x < right:
                self._draw_cat(cat)
        self._draw_lights(left, right)
        self._draw_comets()
        for x, y, age, duration, size in self.glints:
            if age > 0:
                light = math.sin(math.pi * age / duration) * size
                image = self.twinkles[min(5, int(6 * light))]
                center = (x - self.camera) * zoom, y * zoom
                screen.blit(image, image.get_rect(center=center))

    def _draw_sun_and_moon(self) -> None:
        """Hidden by the town when they are low"""
        zoom, progress = self.zoom, self.world.progress
        if progress < 0.36:
            image, x, y = self.sun, 540, 600 + 900 * progress
        else:
            ratio = (progress - 0.36) / 0.64
            image, x, y = self.moon, 560 - 130 * ratio, 1010 - 340 * ratio**0.8
        self.screen.blit(image, image.get_rect(center=(x * zoom, y * zoom)))

    def _sky_point(self, index: int) -> Vector:
        x, y = CAT[index]
        return (Vector(CAT_PLACE) + Vector(x, y) * CAT_SIZE) * self.zoom

    def _draw_constellation(self) -> None:
        screen, zoom = self.screen, self.zoom
        lit = self.sky_points
        sky = self.sky.image.get_at((2, round(300 * zoom)))[:3]
        color = mix(sky, (255, 240, 196), 0.6)
        for index in range(1, lit):
            start, end = self._sky_point(index - 1), self._sky_point(index)
            if index == lit - 1:  # It is being drawn
                end = start + (end - start) * min((self.time - self.sky_age) / 0.3, 1)
            pygame.draw.line(screen, color, start, end, max(1, round(3 * zoom)))
        for index in range(len(CAT)):
            center = self._sky_point(index)
            if index < lit:
                rect = self.point_glow.get_rect(center=center)
                screen.blit(self.point_glow, rect, None, pygame.BLEND_RGB_ADD)
                size = 6.5 + 1.5 * math.sin(3 * self.time + 2 * index)
                pygame.draw.circle(screen, (255, 252, 232), center, size * zoom)
            else:
                pygame.draw.circle(screen, color, center, 3.2 * zoom)

    def _draw_house(self, roof, image: pygame.Surface) -> None:
        zoom = self.zoom
        x = round((roof.start - sprites.OVERHANG - 4 - self.camera) * zoom)
        y = round((roof.y - sprites.ROOM) * zoom)
        self.screen.blit(image, (x, y))
        if roof.last and self.world.sitting > 0:
            # The light spreads on both sides of the cats
            reach = min(self.world.sitting / 2.5, 1) ** 1.5 * 800 * zoom
            center = self.lead * zoom
            area = pygame.Rect(center - reach - x, 0, 2 * reach, image.get_height())
            area = area.clip(image.get_rect())
            self.screen.blit(self.party_house, (x + area.x, y), area)

    def _draw_rope(self, gap: Gap) -> None:
        zoom, screen = self.zoom, self.screen
        mother = self.world.mother.x

        def height(x):
            near = max(0.0, 1 - abs(x - mother) / 260)
            return gap.rope_height(x) + gap.push * near

        for index, light in enumerate(self.world.lights):
            if light.lantern and gap.start < light.x < gap.end:
                color = index % len(LANTERNS)
                x, y = (light.x - self.camera) * zoom, height(light.x) * zoom
                if light.caught:
                    glow = self.lantern_glows[color]
                    rect = glow.get_rect(center=(x, y + 27 * zoom))
                    screen.blit(glow, rect, None, pygame.BLEND_RGB_ADD)
                image = self.lanterns[light.caught][color]
                screen.blit(image, image.get_rect(center=(x, y)))
        xs = [gap.start + (gap.end - gap.start) * k / 24 for k in range(25)]
        points = [((x - self.camera) * zoom, (height(x) + 1) * zoom) for x in xs]
        for width, color in ((7, (48, 36, 70)), (3, (190, 150, 150))):
            pygame.draw.lines(screen, color, False, points, max(1, round(width * zoom)))

    def _draw_birds(self, left: float, right: float) -> None:
        zoom = self.zoom
        images = self.bird_images[min(round(self.mood), NIGHT)]
        for roof in self.world.roofs:
            if roof.birds is not None and left - 200 < roof.birds < right + 100:
                for k in range(6):
                    hop = 8 * max(0.0, math.sin(5 * self.time + 2.4 * k) - 0.6)
                    x = (roof.birds + 34 * (k - 2) + 5 * (k % 2) - self.camera) * zoom
                    y = (roof.y - 23 - hop) * zoom
                    self.screen.blit(images[0], images[0].get_rect(center=(x, y)))
        for x, y, _, _, phase in self.birds:
            image = images[1 + int(phase * 6) % 6]
            center = (x - self.camera) * zoom, y * zoom
            self.screen.blit(image, image.get_rect(center=center))

    def _draw_cat(self, cat: Cat) -> None:
        drawing = self.cats[cat.index]
        y = cat.y
        if cat.on_rope and cat.state == RUN:
            gap = self.world.next_gap(cat.x)
            y += gap.push if gap and gap.kind == ROPE else 0
        x = (cat.x - self.camera) * self.zoom
        frame = self._choose_frame(cat, drawing)
        drawing.draw(self.screen, frame, x, (y - 2) * self.zoom)

    def _choose_frame(self, cat: Cat, drawing: CatSprites) -> tuple:
        if cat.state == SIT and 14 * cat.sit < len(drawing.sit):
            return drawing.sit[int(14 * cat.sit)]
        if cat.state in (SIT, WAIT):
            return drawing.tail[int(8 * self.time + 4 * cat.index) % len(drawing.tail)]
        if cat.state in (JUMP, FALL, BOUNCE):
            ratio = min(max(cat.jump_ratio, 0.0), 1.0)
            if cat.state == FALL:
                ratio = 0.45 + 0.5 * ratio
            return drawing.jump[round(ratio * (len(drawing.jump) - 1))]
        if cat.landing < 0.07:
            return drawing.jump[-1]
        frames, cycle = drawing.run, RUN_CYCLE
        if cat.on_rope or self.world.speed < 110:
            frames, cycle = drawing.walk, WALK_CYCLE
        phase = cat.distance / (cycle * drawing.coat.size) + 0.37 * cat.index
        return frames[int(phase * len(frames)) % len(frames)]

    def _draw_lights(self, left: float, right: float) -> None:
        zoom, screen = self.zoom, self.screen
        for index, light in enumerate(self.world.lights):
            if light.caught or light.lantern or not left < light.x < right:
                continue
            y = light.y + 5 * math.sin(3 * self.time + 0.8 * index)
            center = (light.x - self.camera) * zoom, y * zoom
            rect = self.star_glow.get_rect(center=center)
            screen.blit(self.star_glow, rect, None, pygame.BLEND_RGB_ADD)
            image = self.stars[int(7 * self.time + index) % len(self.stars)]
            screen.blit(image, image.get_rect(center=center))

    def _draw_comets(self) -> None:
        """Lights going to the sky"""
        zoom = self.zoom
        for start, age, index in self.comets:
            goal = self._sky_point(index) / zoom
            for k in range(6):
                step = age - 0.03 * k
                if step > 0:
                    step = step * step * (3 - 2 * step)
                    point = start + (goal - start) * step
                    point.x += 70 * math.sin(math.pi * step)
                    color = mix(GOLD[0], GOLD[2], k / 6)
                    radius = (8 - 1.1 * k) * zoom
                    pygame.draw.circle(self.screen, color, point * zoom, radius)

    # ------------------------------------------------------------- autopilot

    def _find_jump(self) -> Optional[float]:
        """Distance before the next place where jumping is useful"""
        world, x = self.world, self.world.mother.x
        gap = world.next_gap(x)
        edge = gap.start if gap else world.goal
        places = [edge] if gap and gap.kind == GAP else []
        for light in world.lights:
            high = world.ground(light.x) - light.y > 110
            if high and not light.caught and x < light.x < edge - 150:
                places.append(light.x - 40)
        return min(places) - x if places else None

    def autopilot(self, body: FakeBody) -> None:
        distance = self._find_jump()
        if distance is not None and distance < 140 and self.world.mother.state == RUN:
            self.last_raise = self.time
        body.hands = UP if self.time - self.last_raise < 0.5 else DOWN

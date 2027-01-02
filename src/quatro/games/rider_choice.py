"""Choose one of three characters by raising an arm, before a race.

Left arm: the character on the left. Right arm: the one on the right. Both: in the middle.
Somebody is there for sure, as they have moved on purpose. Meanwhile, their usual place and
their usual lean are measured: nobody has to stand perfectly straight in the middle.
"""

import math
import threading
from collections import deque
from typing import Callable, Optional, Sequence, Tuple

import pygame

from quatro.control.body_motion import LEFT, RIGHT, BodyMotion
from quatro.control.camera.fake import DOWN, UP, FakeBody
from quatro.control.hands_control import IMAGE_WIDTH
from quatro.graphics.particles import Particles
from quatro.graphics.pictograms import (
    RAISE_BOTH,
    RAISE_LEFT,
    RAISE_RIGHT,
    STEP_BACK,
    WHERE,
    create_pictogram,
    draw_pictogram,
)
from quatro.sound.sound import play_sound
from quatro.sound.voice import voice

MIDDLE, LAST = 1, 2
CHOICE_SOUNDS = ("magic", "pop", "whoosh", *[f"chime_{index}" for index in range(5)])
CHARGE_DURATION = 0.9  # seconds, to keep the arm up
AUTO_DELAY = 14.0  # Somebody is there, but does not choose: the middle one starts
CHEER_DURATION = 1.1  # The chosen one jumps...
REVEAL_DURATION = 0.7  # ... then goes to the road
DEMO_STEP = 1.7  # The characters show their gesture one after the other
RAISED, ASIDE, ASIDE_HEIGHT = -0.3, 1.2, 0.35  # Of the hands. Pointing at it is enough
TOO_CLOSE = 0.27 * IMAGE_WIDTH  # Width of the shoulders: the hands are out of the image
NO_HANDS_DELAY = 4.0  # seconds
MIN_CONFIDENCE = 0.4
MAX_SAMPLES = 90  # Poses
GESTURES = (RAISE_LEFT, RAISE_BOTH, RAISE_RIGHT)
GESTURE_FRAMES = 16

# Places for a screen of 720 x 1280 pixels
COLUMNS = (126, 360, 594)
STAGES = (606, 566, 606)  # Top of the pedestals
FLOOR, STAGE_WIDTH = 800, 204
MIRROR_Y, MIRROR_UNIT = 1000, 72  # Shoulders of the player, and their width
DUSK, NIGHT = (104, 92, 164), (34, 24, 76)
WHITE, GOLD, OUTLINE = (255, 255, 255), (255, 214, 70), (40, 34, 70)
SKIN = (255, 250, 226)


def mix(color, other, ratio: float) -> tuple:
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def median(values: Sequence[float]) -> float:
    return sorted(values)[len(values) // 2] if values else 0.0


def read_choice(motion: BodyMotion) -> Optional[int]:
    """Number of the character shown by the arms"""
    reached = []
    for side, sign in ((LEFT, -1), (RIGHT, 1)):
        hand = motion.hands[side]
        aside = hand is not None and sign * hand.x > ASIDE and hand.y < ASIDE_HEIGHT
        reached.append(aside or hand is not None and hand.y < RAISED)
    if all(reached):
        return MIDDLE
    return {(True, False): 0, (False, True): LAST}.get(tuple(reached))


class Calibration:
    """Usual place and lean, while the arms are down: raising one of them moves the body"""

    def __init__(self):
        self._places, self._leans = deque(maxlen=MAX_SAMPLES), deque(maxlen=MAX_SAMPLES)
        self._pose = None

    def update(self, motion: BodyMotion, calm: bool) -> None:
        if motion.pose is self._pose or not calm:
            return
        self._pose = motion.pose
        self._places.append(motion.place)
        lean = getattr(motion.body_control, "current_lean", None)
        if lean is not None:
            self._leans.append(lean)

    @property
    def place(self) -> float:
        return median(self._places)

    @property
    def lean(self) -> float:
        """In degrees"""
        return median(self._leans)


class RiderChoice:
    """Update and draw it until it is `done`"""

    def __init__(
        self,
        screen: pygame.Surface,
        pictures: Sequence[pygame.Surface],
        colors: Sequence[tuple],
        prepare: Callable[[int], None],
        get_target: Callable[[], Tuple[float, float, float]],
    ):
        """
        Args:
            pictures: the three characters seen from the front, their feet at the bottom
            prepare: called in another thread with the choice: loads what is missing
            get_target: in the game, bottom (x, y) and height of the rider
        """
        self.screen = screen
        self.width, self.height = screen.get_size()
        self.zoom = self.height / 1280
        self.colors = colors
        self.prepare, self.get_target = prepare, get_target
        self.pictures = [self._resize(image, 1.0) for image in pictures]
        self.large = [self._resize(image, 1.12) for image in pictures]
        size = round(132 * self.zoom)
        self.gestures = [  # Not in the cache of the other pictograms
            [
                create_pictogram.__wrapped__(name, 3 * frame, size)
                for frame in range(GESTURE_FRAMES)
            ]
            for name in GESTURES
        ]
        self.particles = Particles()
        self.calibration = Calibration()
        self.time = self.visible_time = self.no_hands_time = 0.0
        self.charges = [0.0, 0.0, 0.0]
        self.wanted: Optional[int] = None
        self.chosen: Optional[int] = None
        self.age = 0.0  # Since the choice
        self.reveal = 0.0  # seconds
        self.visible = self.too_close = False
        self.autopilot_choice = LAST
        self._loader: Optional[threading.Thread] = None
        self._error: Optional[Exception] = None
        self._back: Optional[pygame.Surface] = None
        self._skeleton: dict = {}

    def _resize(self, image: pygame.Surface, scale: float) -> pygame.Surface:
        image = image.subsurface(image.get_bounding_rect())  # On the ground
        return pygame.transform.smoothscale_by(image, scale * self.zoom).convert_alpha()

    @property
    def done(self) -> bool:
        return self.reveal >= REVEAL_DURATION

    def _center_x(self, index: int) -> float:
        return COLUMNS[index] / 720 * self.width

    # Update

    def touch(self, position: Sequence[float]) -> None:
        """On the screen: the whole column of the character"""
        if 200 * self.zoom < position[1] < (FLOOR + 30) * self.zoom:
            self.choose(
                min(range(3), key=lambda i: abs(self._center_x(i) - position[0]))
            )

    def choose(self, index: int) -> None:
        if self.chosen is not None:
            return
        self.chosen, self.age = index, 0.0
        play_sound("magic")
        place = self._center_x(index), (STAGES[index] - 150) * self.zoom
        colors = [self.colors[index], GOLD, WHITE]
        self.particles.burst(place, colors, 60, 760 * self.zoom, 11 * self.zoom, 1.0)
        self._loader = threading.Thread(target=self._prepare, daemon=True)
        self._loader.start()

    def _prepare(self) -> None:
        try:
            self.prepare(self.chosen)
        except Exception as error:
            self._error = error

    def update(self, dt: float, motion: BodyMotion, keys=None) -> None:
        """motion: already updated"""
        self.time += dt
        self.particles.update(dt)
        self.visible = motion.visible
        self._update_skeleton(dt, motion)
        if self.chosen is not None:
            return self._update_start(dt, motion)
        if not motion.visible:
            self.charges = [0.0, 0.0, 0.0]
            return voice.remind("where")
        self.visible_time += dt
        self.no_hands_time = 0.0 if motion.hands_visible else self.no_hands_time + dt
        self.too_close = motion.unit > TOO_CLOSE or self.no_hands_time > NO_HANDS_DELAY
        self.wanted = read_choice(motion) if motion.body_control else None
        if keys is not None:
            for key, index in (
                (pygame.K_LEFT, 0),
                (pygame.K_UP, 1),
                (pygame.K_RIGHT, 2),
            ):
                if keys[key]:
                    self.wanted = index
        self.calibration.update(motion, self.wanted is None)
        for index in range(3):
            change = dt if index == self.wanted else -2 * dt
            before = self.charges[index]
            charge = self.charges[index] = max(0.0, before + change / CHARGE_DURATION)
            if int(4 * before) < int(4 * charge):
                play_sound(f"chime_{min(int(4 * charge), 4)}")
            if charge >= 1:
                return self.choose(index)
        if self.visible_time > AUTO_DELAY and self.wanted is None:
            self.choose(MIDDLE)

    def _update_start(self, dt: float, motion: BodyMotion) -> None:
        self.age += dt
        if self.age < CHEER_DURATION or self._loader.is_alive():
            return
        if self._error is not None:
            raise self._error
        if self.reveal == 0:
            play_sound("whoosh")
            motion.set_neutral_place(self.calibration.place)
        self.reveal += dt

    def _update_skeleton(self, dt: float, motion: BodyMotion) -> None:
        """The detection is slower than the screen: smooth moves between two poses"""
        points = {}
        if motion.body_control is None:
            hands = {0: (UP[0], DOWN[1]), 1: UP, 2: (DOWN[0], UP[1])}
            hands = hands.get(self.wanted, DOWN)
            for side, sign in enumerate((-1, 1)):
                points[5 + side] = (sign * 0.5, 0.0)
                points[9 + side] = hands[side]
                points[7 + side] = (
                    (sign * 0.8 + hands[side][0]) / 2,
                    hands[side][1] / 2,
                )
            points[0] = (0.0, -0.75)
        elif motion.pose is not None:
            left, right = (motion.pose[index] for index in (5, 6))
            x, y = (left[0] + right[0]) / 2, (left[1] + right[1]) / 2
            unit = max(motion.unit, 1.0)
            for index in (0, *range(5, 11)):
                if motion.pose[index][2] > MIN_CONFIDENCE:
                    a, b = motion.pose[index][:2]
                    points[index] = ((a - x) / unit, (b - y) / unit)
        ratio = min(1.0, dt / 0.07)
        self._skeleton = {
            index: pygame.Vector2(self._skeleton.get(index, point)).lerp(point, ratio)
            for index, point in points.items()
        }

    def autopilot(self, body: FakeBody) -> None:
        body.side = body.lean = body.crouch = body.jump = 0.0
        gestures = (UP[0], DOWN[1]), UP, (DOWN[0], UP[1])
        late = self.time > 1.2 and self.chosen is None
        body.hands = gestures[self.autopilot_choice] if late else DOWN

    # Drawing

    def _create_back(self, draw_game: Callable[[], None]) -> pygame.Surface:
        """The road waits in the dark, behind three pedestals under colored lights"""
        draw_game()
        back = self.screen.copy()
        back.fill(DUSK, special_flags=pygame.BLEND_RGB_MULT)
        zoom = self.zoom
        for index, color in enumerate(self.colors):
            x, top = self._center_x(index), STAGES[index] * zoom
            light = pygame.Surface(back.get_size())
            for step in range(6):  # Soft sides
                half = (118 - 13 * step) * zoom
                points = [(x - 0.2 * half, 0), (x + 0.2 * half, 0), (x + half, top)]
                points.append((x - half, top))
                shade = mix((0, 0, 0), color, 0.07 * (step + 1))
                pygame.draw.polygon(light, shade, points)
            back.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        for index in (1, 0, 2):
            self._draw_stage(back, index)
        return back

    def _draw_stage(self, image: pygame.Surface, index: int) -> None:
        zoom, color = self.zoom, self.colors[index]
        x, top = self._center_x(index), STAGES[index] * zoom
        width, thick = STAGE_WIDTH * zoom, 46 * zoom
        bottom = FLOOR * zoom
        dark = mix(color, NIGHT, 0.45)
        for grow, tint in ((5 * zoom, OUTLINE), (0, dark)):
            rect = pygame.Rect(0, 0, width + 2 * grow, bottom - top)
            rect.midtop = x, top
            pygame.draw.rect(image, tint, rect)
            for y in (top, bottom):
                oval = pygame.Rect(0, 0, width + 2 * grow, thick + 2 * grow)
                oval.center = x, y
                pygame.draw.ellipse(image, tint, oval)
        oval = pygame.Rect(0, 0, width, thick)
        oval.center = x, top
        pygame.draw.ellipse(image, color, oval)
        oval.inflate_ip(-34 * zoom, -14 * zoom)
        pygame.draw.ellipse(image, mix(color, WHITE, 0.45), oval)

    def draw(self, draw_game: Callable[[], None]) -> None:
        """draw_game: with its rider when it's `done` only"""
        if self._back is None:
            self._back = self._create_back(draw_game)
        if self.reveal > 0:
            draw_game()
            self._back.set_alpha(round(255 * (1 - ease(self.reveal / REVEAL_DURATION))))
        self.screen.blit(self._back, (0, 0))
        if self.reveal == 0:
            self._draw_gestures()
            if not self.visible:
                draw_pictogram(self.screen, WHERE, 0.81, 0.8)
            elif self.too_close and self.chosen is None:
                draw_pictogram(self.screen, STEP_BACK, 0.81, 0.8)
            else:
                self._draw_mirror()
        for index in range(3):
            if index != self.chosen:
                self._draw_rider(index)
        if self.chosen is not None:
            self._draw_chosen()
        self.particles.draw(self.screen)

    def _draw_gestures(self) -> None:
        frame = int(self.time / 2.4 * GESTURE_FRAMES) % GESTURE_FRAMES
        for index, images in enumerate(self.gestures):
            if self.chosen in (None, index):
                place = self._center_x(index), (STAGES[index] + 110) * self.zoom
                image = images[frame]
                self.screen.blit(image, image.get_rect(center=place))

    def _draw_halo(self, index: int, charge: float) -> None:
        """Ring of light around the character, complete when the choice is made"""
        zoom = self.zoom
        center = pygame.Vector2(self._center_x(index), (STAGES[index] - 168) * zoom)
        radius = 148 * zoom
        for bead in range(round(24 * min(charge, 1.0))):
            direction = pygame.Vector2(0, -radius).rotate(15 * bead)
            direction.x *= 0.76
            pygame.draw.circle(self.screen, OUTLINE, center + direction, 12 * zoom)
            pygame.draw.circle(self.screen, GOLD, center + direction, 9 * zoom)

    def _draw_rider(self, index: int) -> None:
        zoom, charge = self.zoom, self.charges[index]
        x, y = self._center_x(index), (STAGES[index] + 10) * zoom
        image = self.pictures[index]
        if self.chosen is not None:  # Leaves the stage
            y += 1400 * max(0.0, self.age - 0.15) ** 2 * zoom
            clip = self.screen.get_clip()
            area = pygame.Rect(0, 0, self.width, STAGES[index] * zoom + 10 * zoom)
            self.screen.set_clip(area.clip(clip))
            self.screen.blit(image, image.get_rect(midbottom=(x, y)))
            self.screen.set_clip(clip)
            return
        if charge > 0:
            image = self.large[index]
            hop = 16 * abs(math.sin(11 * self.time))
            self._draw_halo(index, charge)
        else:
            turn = self.time / DEMO_STEP
            showing = int(turn) % 3 == index and self.wanted is None
            hop = 46 * abs(math.sin(2 * math.pi * (turn % 1.0))) * showing
        self.screen.blit(image, image.get_rect(midbottom=(x, y - hop * zoom)))

    def _draw_chosen(self) -> None:
        index, zoom = self.chosen, self.zoom
        image = self.large[index]
        x, y = self._center_x(index), (STAGES[index] + 10) * zoom
        if self.reveal == 0:
            self._draw_halo(index, 1.0)
            y -= 70 * abs(math.sin(6 * self.age)) * zoom
        else:
            ratio = ease(self.reveal / REVEAL_DURATION)
            target_x, target_y, height = self.get_target()
            x += (target_x - x) * ratio
            y += (target_y - y) * ratio - 150 * math.sin(math.pi * ratio) * zoom
            scale = 1 + (height / image.get_height() - 1) * ratio
            size = [max(2, round(length * scale)) for length in image.get_size()]
            image = pygame.transform.scale(image, size)
        self.screen.blit(image, image.get_rect(midbottom=(x, y)))

    def _draw_mirror(self) -> None:
        """The player, like in a mirror: a raised hand sends light to its character"""
        points, zoom = self._skeleton, self.zoom
        if 5 not in points or 6 not in points:
            return
        unit = MIRROR_UNIT * zoom
        origin = pygame.Vector2(self.width / 2, MIRROR_Y * zoom)
        places = {index: origin + unit * point for index, point in points.items()}
        wanted = self.chosen if self.chosen is not None else self.wanted
        color = SKIN if wanted is None else mix(self.colors[wanted], WHITE, 0.35)
        hips = [origin + unit * pygame.Vector2(x, 1.35) for x in (-0.24, 0.24)]
        feet = [origin + unit * pygame.Vector2(x, 2.75) for x in (-0.34, 0.34)]
        limbs = [(hips[side], feet[side], 0.36) for side in (0, 1)]
        for side in (LEFT, RIGHT):
            chain = [places[i] for i in (5 + side, 7 + side, 9 + side) if i in places]
            limbs += [(start, end, 0.3) for start, end in zip(chain, chain[1:])]
        trunk = [places[5], places[6], hips[1], hips[0]]
        neck = (places[5] + places[6]) / 2
        head = places.get(0, neck - (0, 0.75 * unit))
        for grow, tint in ((5 * zoom, OUTLINE), (0, color)):
            for start, end, size in limbs:
                self._draw_limb(start, end, size * unit + 2 * grow, tint)
            for start, end in zip(trunk, trunk[1:] + trunk[:1]):
                self._draw_limb(start, end, 0.36 * unit + 2 * grow, tint)
            pygame.draw.polygon(self.screen, tint, trunk)
            self._draw_limb(neck, head, 0.3 * unit + 2 * grow, tint)
            pygame.draw.circle(self.screen, tint, head, 0.44 * unit + grow)
        for side in (LEFT, RIGHT):
            hand = places.get(9 + side)
            if hand is None:
                continue
            pygame.draw.circle(self.screen, OUTLINE, hand, 0.33 * unit)
            pygame.draw.circle(self.screen, GOLD, hand, 0.26 * unit)
            shown = wanted == MIDDLE or wanted == (LAST if side == RIGHT else 0)
            if shown and self.chosen is None:
                self._draw_beam(hand, wanted)

    def _draw_limb(self, start, end, width: float, color) -> None:
        pygame.draw.line(self.screen, color, start, end, max(1, round(width)))
        for point in (start, end):
            pygame.draw.circle(self.screen, color, point, width / 2)

    def _draw_beam(self, hand: pygame.Vector2, index: int) -> None:
        zoom = self.zoom
        end = pygame.Vector2(self._center_x(index), (STAGES[index] - 40) * zoom)
        for bead in range(7):
            ratio = (bead / 7 + 1.4 * self.time) % 1.0
            place = hand.lerp(end, ratio)
            size = (4 + 7 * math.sin(math.pi * ratio)) * zoom
            pygame.draw.circle(self.screen, mix(GOLD, WHITE, ratio), place, size)

"""Images of the scooter race."""

import math
import random
from typing import NamedTuple

import pygame

from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, dome, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import vertical_gradient

RIDER_SIZE = (290, 400)
RIDER_GROUND = 0.965  # Place of the wheels in the image, from the top
RIDER_WIDTH = 7.4  # World units
KICK_PHASES, SPIN_PHASES = 8, 12
RED, CREAM = (240, 84, 96), (255, 248, 232)
METAL, RUBBER = (206, 214, 232), (64, 60, 88)
GREENS = ((66, 140, 104), (98, 176, 112), (156, 212, 124))
WARM_GREENS = ((112, 138, 84), (164, 178, 92), (222, 206, 116))
PINKS = ((210, 120, 156), (240, 156, 184), (255, 200, 214))  # Cherry tree


class Outfit:
    """Street clothes of a friend"""

    def __init__(self, trousers, patches, shoe, emblem, sticker):
        self.trousers, self.patches = trousers, patches
        self.shoe = shoe
        self.emblem = emblem  # (shape, color) on the back of the t-shirt
        self.sticker = sticker  # (shape, color) on the helmet


STAR, BOLT, HEART, CROWN, SPLASH = "star", "bolt", "heart", "crown", "splash"
PINK, LIME, SKY_BLUE, SUN = (
    (255, 74, 150),
    (170, 232, 70),
    (70, 200, 250),
    (255, 214, 60),
)
SPRAYS = (PINK, LIME, SKY_BLUE, SUN)
BLACK = (46, 44, 58)
OUTFITS = (
    Outfit((58, 62, 84), (PINK, SUN), RED, (BOLT, PINK), (STAR, SUN)),
    Outfit((86, 80, 74), (LIME, SKY_BLUE), LIME, (CROWN, SUN), (BOLT, LIME)),
    Outfit((70, 92, 138), (SUN, RED), SUN, (STAR, SUN), (BOLT, RED)),
    Outfit((52, 50, 62), (SKY_BLUE, LIME), SKY_BLUE, (BOLT, LIME), (STAR, LIME)),
)
LONG, DREADLOCKS, AFRO, SPIKY = "long", "dreadlocks", "afro", "spiky"


class Person(NamedTuple):
    """Teenager of the skatepark"""

    skin: tuple
    hair: tuple
    style: str
    helmet: tuple  # And color of the scooter
    shirt: tuple
    shades: bool  # Sunglasses


NINA, MALIK, SACHA, KENJI = range(4)
PEOPLE = (
    Person((244, 196, 160), (255, 92, 168), LONG, (38, 190, 196), BLACK, False),
    Person(
        (140, 92, 66), (64, 42, 40), DREADLOCKS, (255, 126, 50), (240, 238, 230), True
    ),
    Person((176, 120, 84), (74, 46, 40), AFRO, (250, 196, 50), (224, 72, 84), False),
    Person((250, 214, 176), (70, 210, 250), SPIKY, (126, 92, 240), (72, 76, 104), True),
)
RIDE, HOP, NO_HANDS, SUPERMAN, FIST, GRIND, FRONT = range(7)  # Poses


def shape_points(shape: str, spikes: int = 10) -> list:
    """Between -1 and 1, y goes down. spikes: of the splash"""
    if shape == STAR:
        lengths = [1.0 if step % 2 == 0 else 0.48 for step in range(10)]
        angles = [math.pi * step / 5 for step in range(10)]
        return [(r * math.sin(a), -r * math.cos(a)) for r, a in zip(lengths, angles)]
    if shape == BOLT:
        points = [(0.3, -1), (-0.55, 0.15), (-0.05, 0.15), (-0.3, 1), (0.6, -0.25)]
        return [*points, (0.08, -0.25)]
    if shape == CROWN:
        points = [(-0.8, 0.6), (-1, -0.5), (-0.45, 0), (0, -0.8), (0.45, 0)]
        return [*points, (1, -0.5), (0.8, 0.6)]
    if shape == HEART:
        points = [(0, 0.9), (-0.9, -0.1), (-0.85, -0.6), (-0.45, -0.8), (0, -0.45)]
        return [*points, (0.45, -0.8), (0.85, -0.6), (0.9, -0.1)]
    rng = random.Random(4)
    points = []
    for step in range(2 * spikes):  # Splash of paint
        length = rng.uniform(0.8, 1.0) if step % 2 else rng.uniform(0.5, 0.64)
        angle = math.pi * step / spikes
        points.append((length * math.sin(angle), length * math.cos(angle)))
    return points


def draw_shape(canvas, shape, x, y, size, color, angle=0.0, outlined=False) -> None:
    turned = [pygame.Vector2(p).rotate(angle) * size for p in shape_points(shape)]
    canvas.polygon([(x + p.x, y + p.y) for p in turned], color, outlined)


def _draw_scooter(
    canvas, color, yaw: float = 0.0, lift=0.0, shift=0.0, bars=56.0
) -> None:
    """Seen from behind and from above.

    Args:
        yaw: in radians, turns around the front wheel
        shift: to the right
        bars: half of the width of the handlebars
    """
    front_x, front_y = shift, 104 - lift
    back_x = front_x + 74 * math.sin(yaw)
    back_y = front_y + 46 * math.cos(yaw)
    bar = -6 - lift * 0.4

    def wheel(x, y, size):
        canvas.ellipse(x, y + 6, size * (0.5 + 0.5 * abs(math.sin(yaw))), size, RUBBER)
        canvas.ellipse(x, y + 6, size * 0.2, size * 0.5, METAL, outlined=False)

    rear_last = back_y >= front_y
    for rear in (False, True) if rear_last else (True, False):
        if rear:
            stroke(canvas, [(front_x, front_y), (back_x, back_y)], color, 21)
            light = mix(color, WHITE, 0.4)
            canvas.line((front_x - 3, front_y), (back_x - 3, back_y), light, 6)
            wheel(back_x, back_y + 6, 28)
        else:
            wheel(front_x, front_y, 24)
            stroke(canvas, [(shift, 96 - lift), (shift, bar)], METAL, 8)
    stroke(canvas, [(shift - bars, bar), (shift + bars, bar)], METAL, 8)
    for side in (-1, 1):
        ends = [(shift + side * (bars - 8), bar), (shift + side * (bars + 8), bar)]
        stroke(canvas, ends, color, 13)


def _draw_shoe(canvas, x: float, y: float, color) -> None:
    """Large skate shoe with a white sole"""
    canvas.ellipse(x, y + 4, 38, 24, WHITE)
    canvas.ellipse(x, y - 1, 34, 21, color, outlined=False)
    canvas.ellipse(x, y - 4, 10, 11, WHITE, outlined=False)


def _draw_leg(canvas, outfit: Outfit, hip, knee, foot, side: int, wave: float) -> None:
    """Very loose trousers, moving with the wind"""
    _draw_shoe(canvas, foot[0], foot[1] + 5, outfit.shoe)
    cloth = outfit.trousers
    ankle = pygame.Vector2(foot) + (1.5 * wave, -7)
    stroke(canvas, [hip, knee, tuple(ankle)], cloth, 32)
    hem = [(-22 + 3 * wave, -8), (22 + 3 * wave, -8), (25 + 5 * wave, 6)]
    hem += [(8 + 4 * wave, 2), (-8 + 4 * wave, 7), (-25 + 3 * wave, 3)]
    canvas.polygon([(ankle.x + x, ankle.y + y) for x, y in hem], cloth)
    canvas.line(hip, knee, cloth, 30)
    canvas.line(knee, tuple(ankle), cloth, 30)
    fold = mix(cloth, OUTLINE, 0.35)
    canvas.line((ankle.x - 9, ankle.y - 12), (ankle.x + 6, ankle.y - 7), fold, 3)
    x, y = pygame.Vector2(knee).lerp(pygame.Vector2(hip), 0.1)
    canvas.ellipse(x, y, 24, 26, BLACK, outlined=False)  # Knee pads
    canvas.ellipse(x, y, 15, 17, outfit.patches[side > 0], outlined=False)


def _draw_shirt(canvas, kind: int, y: float, wave: float, front=False, cape=0.0):
    """Large t-shirt. wave: of the wind. cape: how much it flies"""
    color, outfit = PEOPLE[kind].shirt, OUTFITS[kind]
    hem = y + 42
    points = [(-34, y - 34), (34, y - 34), (43, y - 10)]
    for step in range(7):
        x = 1 - step / 3
        ripple = 4 * math.sin(2.6 * step + 2 * math.pi * wave)
        points.append(((49 + 9 * cape) * x, hem + ripple + 9 * cape * (1 - x * x)))
    points.append((-43, y - 10))
    canvas.polygon(points, color)
    shade = mix(color, OUTLINE, 0.18)
    for x in (-27, 29):
        canvas.line((x, y + 14), (1.15 * x, hem - 5), shade, 4)
    if front:  # Open shirt, on another t-shirt
        stripes = (CREAM, OUTLINE)
        for index in range(7):
            band = y - 30 + 10 * index
            canvas.box(0, band, 38, 10.5, stripes[index % 2], 1, False)
        for side in (-1, 1):
            flap = [(side * 10, y - 34), (side * 30, y - 34), (side * 40, hem - 3)]
            canvas.polygon([*flap, (side * 22, hem)], color)
    else:
        shape, tint = outfit.emblem
        draw_shape(canvas, SPLASH, 0, y + 2, 30, mix(color, WHITE, 0.45))
        draw_shape(canvas, shape, 0, y + 1, 21, OUTLINE)
        draw_shape(canvas, shape, 0, y, 17, tint)


def _draw_arm(canvas, kind: int, points) -> None:
    """From the shoulder to the hand, with a wristband"""
    person = PEOPLE[kind]
    stroke(canvas, points, person.skin, 18)
    elbow, hand = pygame.Vector2(points[-2]), pygame.Vector2(points[-1])
    band = [tuple(elbow.lerp(hand, ratio)) for ratio in (0.5, 0.72)]
    canvas.line(*band, OUTLINE, 24)
    band = [tuple(elbow.lerp(hand, ratio)) for ratio in (0.56, 0.66)]
    canvas.line(*band, OUTFITS[kind].patches[0], 24)
    sleeve = pygame.Vector2(points[0]).lerp(points[1], 0.66)
    stroke(canvas, [points[0], tuple(sleeve)], person.shirt, 30)


HEAD_SIZE = 0.8


def _draw_hair(canvas, person: Person, x, y, scale: float, front: bool, wave: float):
    """What goes out of the helmet, behind the head. wave: of the wind, -1 to 1"""
    hair = person.hair

    def place(a, b) -> tuple:
        return x + a * scale, y + b * scale

    if person.style == AFRO:
        for step in range(13):
            angle = math.radians(-24 + step * 19)
            puff = 58 * math.cos(angle), -6 + 46 * math.sin(angle)
            canvas.ellipse(*place(*puff), 40 * scale, 40 * scale, hair)
        canvas.ellipse(*place(0, 4), 108 * scale, 84 * scale, hair, outlined=False)
    elif person.style == DREADLOCKS:
        for index in range(7):
            a = -48 + 16 * index
            if front and abs(a) < 30:
                continue
            end = place(1.25 * a + 9 * wave, 74 - 0.16 * abs(a))
            points = [place(a, 0), place(1.12 * a + 3 * wave, 40), end]
            stroke(canvas, smooth_curve(points, 4), hair, 13 * scale)
            canvas.ellipse(*points[1], 14 * scale, 8 * scale, SUN, outlined=False)
    elif person.style == LONG:  # Down to the shoulders, with a few locks
        shade = mix(hair, OUTLINE, 0.22)
        ends = [(54, 66), (40, 80), (26, 70), (12, 82), (0, 72)]
        ends += [(-a, b) for a, b in reversed(ends[:-1])]
        sides = [(a + 5 * wave, b) for a, b in ends]
        outline = [place(-52, -4), place(52, -4), *[place(*end) for end in sides]]
        canvas.polygon(outline, hair)
        for a in (-38, -19, 0, 19, 38):
            lock = place(a, 10), place(1.05 * a + 4 * wave, 62 - 0.1 * abs(a))
            canvas.line(*lock, shade, 4 * scale)
    else:
        for a, tilt in ((-50, -16), (-30, -8), (-10, -2), (12, 4), (32, 10), (52, 18)):
            if front and abs(a) < 45:
                continue
            tip = place(a + tilt, 56 - 0.2 * abs(a) + 4 * wave)
            canvas.polygon([place(a - 15, 12), place(a + 15, 12), tip], hair)


def draw_rider_head(canvas, kind: int, x, y, scale=1.0, front=False, wave=0.0) -> None:
    """Skate helmet with stickers. About 100 pixels wide"""
    person, outfit = PEOPLE[kind], OUTFITS[kind]

    def place(a, b) -> tuple:
        return x + a * scale, y + b * scale

    def oval(a, b, width, height, color, angle=0.0, outlined=False) -> None:
        size = width * scale, height * scale
        canvas.ellipse(*place(a, b), *size, color, angle, outlined)

    under = front or person.style in (AFRO, LONG)  # The helmet hides a part of the hair
    if front:
        _draw_hair(canvas, person, x, y, scale, front, wave)
    canvas.box(
        *place(0, 44), 30 * scale, 34 * scale, mix(person.skin, OUTLINE, 0.15), 6
    )
    for side in (-1, 1):
        oval(side * 43, 8, 18, 24, person.skin, 0, True)
    if front:
        jaw = [(-42, -12), (42, -12), (40, 18), (22, 42), (0, 50), (-22, 42), (-40, 18)]
        canvas.polygon(
            smooth_curve([place(*p) for p in jaw], 4, closed=True), person.skin
        )
        shade = mix(person.skin, (150, 60, 50), 0.35)
        canvas.line(place(-3, 18), place(5, 20), shade, 4 * scale)
        if person.shades:
            canvas.line(place(-42, -1), place(42, -1), OUTLINE, 6 * scale)
            for side in (-1, 1):
                lens = [(4, -6), (36, -8), (33, 11), (20, 16), (7, 10)]
                canvas.polygon([place(side * a, b) for a, b in lens], BLACK, False)
                shine = place(side * 20 - 9, -2), place(side * 20 - 1, 8)
                canvas.line(*shine, outfit.patches[0], 5 * scale)
        else:
            for side in (-1, 1):
                oval(side * 19, 3, 17, 14, WHITE)
                oval(side * 19 + 2, 3, 10, 13, OUTLINE)
                brow = place(side * 9, -9), place(side * 30, -14)
                canvas.line(*brow, mix(person.hair, OUTLINE, 0.5), 6 * scale)
        smile = [place(-13, 30), place(0, 34), place(13, 31), place(19, 25)]
        for start, end in zip(smile, smile[1:]):  # Confident
            canvas.line(start, end, OUTLINE, 4.5 * scale)
    else:
        oval(0, 6, 88, 76, person.skin, 0, True)
        oval(0, 10, 84, 62, person.hair)
        if under:
            _draw_hair(canvas, person, x, y, scale, front, wave)
    top, height = (-8, 54) if front else (14, 72)
    points = dome(*place(0, top), 112 * scale, height * scale)
    canvas.polygon(points, person.helmet)
    rim = mix(person.helmet, OUTLINE, 0.45)
    canvas.box(*place(0, top - 2), 110 * scale, 9 * scale, rim, 4 * scale, False)
    for side in (-1, 0, 1):  # Air vents
        oval(side * 22, top - 0.74 * height, 10, 17, rim, side * 16)
    oval(-37, top - 0.52 * height, 10, 24, mix(person.helmet, WHITE, 0.6), 24)
    shape, color = outfit.sticker
    spot = place(28, top - 0.36 * height)
    draw_shape(canvas, shape, *spot, 15 * scale, OUTLINE, 18)
    draw_shape(canvas, shape, *spot, 11.5 * scale, color, 18)
    if not under:
        _draw_hair(canvas, person, x, y, scale, front, wave)


def create_rider_head(kind: int, size: int = 130) -> pygame.Surface:
    """Seen from the front, in a round frame"""
    canvas = create_soft_canvas(size, size, border=3, outline=OUTLINE)
    scale = size / 170
    color = mix(PEOPLE[kind].helmet, WHITE, 0.62)
    canvas.ellipse(0, 18 * scale, 126 * scale, 126 * scale, WHITE)
    canvas.ellipse(0, 18 * scale, 112 * scale, 112 * scale, color, outlined=False)
    draw_rider_head(canvas, kind, 0, 26 * scale, 0.86 * scale, True)
    return canvas.get()


ARMS = {  # Right arm of each pose, from the shoulder to the hand
    HOP: [(32, -14), (62, 10), (56, -6)],
    NO_HANDS: [(32, -14), (70, -36), (92, -88)],
    SUPERMAN: [(32, -16), (76, -24), (122, -30)],
}


def create_rider(
    kind: int, phase: float = 0.0, pose: int = RIDE, spin: float = 0.0
) -> pygame.Surface:
    """Seen from behind, except with the pose FRONT.

    Args:
        phase: 0 to 1, of the leg pushing the ground, or of the wind in the clothes
        spin: 0 to 1, in the air: the scooter turns around its handlebars
    """
    person, outfit = PEOPLE[kind], OUTFITS[kind]
    canvas = create_soft_canvas(
        *RIDER_SIZE, person.helmet, outline=OUTLINE, offset=(0, 10)
    )
    wave = math.sin(2 * math.pi * phase)
    bob = 3 * wave if pose == RIDE else 0
    front = pose == FRONT
    if pose == GRIND:
        _draw_scooter(canvas, person.helmet, math.pi / 2, shift=-37, bars=16)
        bob = 14
    elif not front:
        lift = 14 if pose == SUPERMAN else 0
        _draw_scooter(canvas, person.helmet, 2 * math.pi * spin, lift)
    # Arms
    for side in (-1, 1):
        points = [(32, -14 + bob), (62, 10 + bob), (56, -6)]
        points = ARMS.get(pose, points)
        if pose == FIST:
            points = ARMS[NO_HANDS] if side > 0 else ARMS[HOP]
        elif pose == GRIND:
            points = [(32, 0), (76, -16), (100, -62)]
            if side < 0:
                points = [(32, 0), (58, 16), (42, -4)]
        if not front:
            _draw_arm(canvas, kind, [(side * x, y) for x, y in points])
    # Legs: (hip, knee, foot)
    if pose == RIDE:
        lift = max(0.0, math.cos(2 * math.pi * phase))
        foot = (42 + 5 * wave, 138 + 10 * wave - 34 * lift)
        knee = (35 + 6 * lift, 94 - 12 * lift + bob)
        legs = [(-1, (-15, 56 + bob), (-20, 92 + bob / 2), (-11, 122))]
        legs.append((1, (15, 56 + bob), knee, foot))
    else:
        knee, foot = {
            NO_HANDS: ((48, 70), (76, 86)),
            SUPERMAN: ((38, 84), (60, 116)),
            GRIND: ((46, 90), (32, 100)),
            FRONT: ((36, 82), (26, 106)),
        }.get(pose, ((38, 74), (36, 92)))
        hip = 15, 52 + bob
        legs = [
            (side, *[(side * x, y) for x, y in (hip, knee, foot)]) for side in (-1, 1)
        ]
    for side, *places in legs:
        _draw_leg(canvas, outfit, *places, side, wave)
    canvas.box(0, 46 + bob, 74, 36, outfit.trousers, 14)
    _draw_shirt(canvas, kind, 10 + bob, phase, front, pose == SUPERMAN)
    if front:
        _draw_scooter(canvas, person.helmet, math.pi, shift=0)
        for side in (-1, 1):
            arm = [(side * 32, -14), (side * 66, 14), (side * 54, -6)]
            _draw_arm(canvas, kind, arm)
    draw_rider_head(canvas, kind, 0, -62 + 1.4 * bob, HEAD_SIZE, front, wave)
    return canvas.get()


def create_spinning_rider(kind: int, turn: float) -> pygame.Surface:
    """The whole rider turns around a vertical axis. turn: 0 to 1"""
    side = math.cos(2 * math.pi * turn)
    image = create_rider(kind, turn, HOP if side >= 0 else FRONT)
    width, height = image.get_size()
    thin = max(abs(side), 0.4)
    small = pygame.transform.smoothscale(image, (round(width * thin), height))
    image.fill((*PEOPLE[kind].helmet, 0))
    image.blit(small, small.get_rect(midtop=(width / 2, 0)))
    return image


def create_podium_friend(kind: int, up: bool) -> pygame.Surface:
    """Standing, seen from the front. The ground is at the bottom of the image"""
    canvas = create_soft_canvas(240, 350, outline=OUTLINE, offset=(0, 27))
    for side in (-1, 1):
        places = (side * 17, 74), (side * 24, 98), (side * 28, 122)
        _draw_leg(canvas, OUTFITS[kind], *places, side, side * 0.6)
        points = [(side * 32, 14), (side * 66, -8), (side * 76, -50)]
        if not up:
            points = [(side * 32, 14), (side * 70, 20), (side * 90, -12)]
        _draw_arm(canvas, kind, points)
    canvas.box(0, 70, 74, 34, OUTFITS[kind].trousers, 12)
    _draw_shirt(canvas, kind, 36, 0.3 * up, True)
    draw_rider_head(canvas, kind, 0, -36, HEAD_SIZE, True)
    return canvas.get()


# Spray paint


def create_splat(color, seed: int = 0) -> pygame.Surface:
    """Large splash of paint behind a successful trick"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(360, 360, color)
    points = []
    for step in range(26):
        angle = 2 * math.pi * step / 26
        length = rng.uniform(128, 172) if step % 2 else rng.uniform(84, 104)
        points.append((length * math.cos(angle), length * math.sin(angle)))
    canvas.polygon(smooth_curve(points, 5, True), color, False)
    light = mix(color, WHITE, 0.35)
    canvas.polygon([(0.66 * x, 0.66 * y) for x, y in points], light, False)
    for _ in range(16):
        angle, length = rng.uniform(0, 6.3), rng.uniform(136, 172)
        size = rng.uniform(6, 17)
        place = length * math.cos(angle), length * math.sin(angle)
        canvas.ellipse(*place, size, size, color, outlined=False)
    return canvas.get()


NUM_TAGS = 6


def create_tag(level: int) -> pygame.Surface:
    """Sprayed on the sky: it grows with the tricks. level: 1 to NUM_TAGS"""
    canvas = create_soft_canvas(190, 210, WHITE, outline=OUTLINE, border=3)
    size = 34 + 5.5 * level
    halo = SPRAYS[(level + 1) % 4]
    if level >= 3:
        draw_shape(canvas, SPLASH, 0, 6, 1.5 * size, halo, 12 * level)
    if level >= 5:
        draw_shape(canvas, SPLASH, 0, 6, 1.18 * size, SPRAYS[level % 4], 40)
    drips = ((-0.4, 0.7), (0.1, 1.0), (0.45, 0.6))[: max(0, level - 1)]
    draw_shape(canvas, STAR, 0, 6, size + 7, WHITE)
    for x, length in drips:  # Fresh paint
        end = (x * size, 12 + (0.5 + 0.55 * length) * size)
        stroke(canvas, [(x * size, 16), end], SUN, 7)
    draw_shape(canvas, STAR, 0, 6, size, SUN if level > 1 else CREAM, outlined=True)
    if level >= 2:
        draw_shape(canvas, STAR, 0, 6, 0.55 * size, mix(SUN, WHITE, 0.55))
    if level >= 4:
        y = 6 - 1.12 * size
        draw_shape(canvas, CROWN, 0, y, 0.52 * size, PINK, outlined=True)
        for x in (-0.3, 0, 0.3):
            canvas.ellipse(x * size, y + 0.17 * size, 7, 7, CREAM, outlined=False)
    return canvas.get()


# Scenery


def create_speakers() -> pygame.Surface:
    """Loudspeakers of the skatepark"""
    canvas = create_soft_canvas(150, 190, (74, 66, 110))
    for y, width, height, color in (
        (44, 120, 92, (74, 66, 110)),
        (-36, 100, 66, (92, 80, 134)),
    ):
        canvas.box(0, y, width, height, color, 7, False)
        canvas.box(0, y - height / 2 + 4, width, 8, mix(color, WHITE, 0.25), 4, False)
    for x, y, size in ((-27, 48, 46), (27, 48, 46), (-22, -34, 34), (22, -34, 34)):
        canvas.ellipse(x, y, size, size, (40, 36, 66), outlined=False)
        canvas.ellipse(x, y, size * 0.72, size * 0.72, (112, 104, 150), 0, False)
        canvas.ellipse(x, y, size * 0.3, size * 0.3, (48, 42, 76), outlined=False)
    draw_shape(canvas, BOLT, 0, 2, 13, PINK, 20)
    return canvas.get()


def create_tyres() -> pygame.Surface:
    canvas = create_soft_canvas(170, 120, (80, 74, 110))
    for x, y, color in ((-36, 30, PINK), (38, 30, SUN), (0, -8, SKY_BLUE)):
        for dy in (14, 0):
            canvas.ellipse(x, y + dy, 76, 34, (64, 58, 92), outlined=False)
        canvas.ellipse(x, y - 2, 66, 26, color, outlined=False)
        canvas.ellipse(x, y - 1, 36, 13, (48, 42, 76), outlined=False)
    return canvas.get()


def create_fountain() -> pygame.Surface:
    canvas = create_soft_canvas(380, 300, (214, 240, 252))
    stone, dark = (226, 216, 226), (186, 176, 204)
    canvas.box(0, 20, 30, 150, stone, 8, False)
    canvas.ellipse(0, -14, 170, 34, dark, outlined=False)
    canvas.ellipse(0, -20, 170, 28, (150, 214, 244), outlined=False)
    for side in (-1, 1):
        for reach in (40, 76, 108):
            previous = (0, -110)
            for step in range(1, 11):
                t = step / 10
                point = (side * reach * t, -110 - 90 * t + 250 * t * t)
                canvas.line(previous, point, (240, 252, 255), 6)
                previous = point
    canvas.ellipse(0, 88, 330, 84, dark, outlined=False)
    canvas.ellipse(0, 78, 330, 76, stone, outlined=False)
    canvas.ellipse(0, 76, 294, 56, (120, 196, 236), outlined=False)
    canvas.ellipse(-40, 74, 120, 16, (196, 234, 250), outlined=False)
    canvas.box(0, 36, 34, 70, stone, 6, False)
    return canvas.get()


def create_bench() -> pygame.Surface:
    canvas = create_soft_canvas(220, 120, (196, 132, 88))
    wood, dark = (214, 150, 98), (92, 84, 116)
    for side in (-1, 1):
        canvas.box(side * 78, 22, 10, 70, dark, 3, False)
    for y in (-36, -18):
        canvas.box(0, y, 196, 13, wood, 5, False)
    canvas.box(0, 14, 206, 16, mix(wood, WHITE, 0.2), 6, False)
    return canvas.get()


def create_balloons() -> pygame.Surface:
    """Tied to a post, along the road"""
    canvas = create_soft_canvas(190, 330)
    colors = ((255, 110, 130), (255, 206, 80), (96, 190, 246))
    places = ((-42, -92), (44, -84), (0, -128))
    canvas.box(0, 110, 8, 110, (226, 226, 240), 3, False)
    for (x, y), color in zip(places, colors):
        canvas.line((x, y + 40), (0, 62), (240, 240, 250), 3)
    for (x, y), color in zip(places, colors):
        canvas.polygon([(x - 7, y + 48), (x + 7, y + 48), (x, y + 38)], color, False)
        canvas.ellipse(x, y, 70, 84, color, outlined=False)
        light = mix(color, WHITE, 0.55)
        canvas.ellipse(x - 14, y - 18, 17, 26, light, 25, outlined=False)
    return canvas.get()


def create_arch(finish: bool, color=RED) -> pygame.Surface:
    """Inflatable arch over the whole road: 30 units wide"""
    canvas = create_soft_canvas(600, 400, color)
    for side in (-1, 1):
        for index in range(5):
            tint = color if index % 2 else CREAM
            canvas.box(side * 262, 177 - 44 * index, 58, 46, tint, 10, False)
    stripes = 22
    for index in range(stripes + 1):
        angle = math.pi * index / stripes
        x, y = -262 * math.cos(angle), 30 - 180 * math.sin(angle) ** 0.7
        tint = color if index % 2 else CREAM
        if index in (0, stripes):
            continue
        canvas.ellipse(x, y, 62, 62, tint, outlined=False)
    if finish:  # Checkered banner
        canvas.box(0, -88, 430, 84, WHITE, 8, False)
        for row in range(3):
            for column in range(16):
                if (row + column) % 2:
                    x, y = -196 + 26 * column, -114 + 26 * row
                    canvas.box(x, y, 26, 26, OUTLINE, 1, False)
    return canvas.get()


def create_flag(color) -> pygame.Surface:
    canvas = create_soft_canvas(90, 220, color)
    canvas.box(-28, 20, 7, 178, CREAM, 3, False)
    points = [(-26, -66), (40, -52), (22, -34), (40, -14), (-26, -22)]
    canvas.polygon(points, color, False)
    return canvas.get()


def create_crown(size: int) -> pygame.Surface:
    canvas = create_soft_canvas(size, size, (255, 210, 70), border=2, outline=OUTLINE)
    k = size / 60
    points = [(-22, 14), (-24, -12), (-10, 0), (0, -18), (10, 0), (24, -12), (22, 14)]
    canvas.polygon([(x * k, y * k) for x, y in points], (255, 208, 70))
    for x, y in ((-24, -13), (0, -19), (24, -13)):
        canvas.ellipse(x * k, y * k, 7 * k, 7 * k, (255, 120, 140), outlined=False)
    return canvas.get()


# The podium

# Feet of the winners in the picture of the podium: the last one is in front
PLACES = ((360, 864), (184, 938), (536, 990), (636, 1216))
STEPS = ((0, 250), (-172, 176), (172, 124))  # Place, height


def _draw_facade(image, x, width, top, bottom, color, roof, rng) -> None:
    """Old house of the square, seen from the front"""
    shade = mix(color, (120, 70, 120), 0.14)
    pygame.draw.rect(image, color, (x, top, width, bottom - top))
    pygame.draw.rect(image, shade, (x + width - 7, top, 7, bottom - top))
    pygame.draw.polygon(
        image,
        roof,
        [
            (x - 7, top),
            (x + 14, top - 54),
            (x + width - 14, top - 54),
            (x + width + 7, top),
        ],
    )
    columns = 2 if width < 130 else 3
    step = width / columns
    for row in range(3):
        for column in range(columns):
            a, b = x + (column + 0.5) * step, top + 52 + row * 92
            lit = rng.random() < 0.55
            glass = (255, 226, 140) if lit else (132, 150, 196)
            frame = pygame.Rect(0, 0, 38, 56)
            frame.center = a, b
            pygame.draw.rect(image, CREAM, frame, border_radius=5)
            pygame.draw.rect(image, glass, frame.inflate(-8, -8), border_radius=3)
            shutter = mix(roof, WHITE, 0.15)
            for side in (-1, 1):
                rect = pygame.Rect(0, 0, 11, 54)
                rect.center = a + side * 26, b
                pygame.draw.rect(image, shutter, rect, border_radius=2)
            if row == 1:
                for flower in range(5):
                    tint = rng.choice(
                        ((255, 110, 130), (255, 180, 200), (255, 220, 110))
                    )
                    pygame.draw.circle(image, tint, (a - 16 + 8 * flower, b + 32), 6)


def create_podium_scene(width: int = 720, height: int = 1280) -> pygame.Surface:
    """The square of the old town in the evening light. Fixed size, resized after"""
    rng = random.Random(5)
    colors = [(92, 110, 190), (206, 132, 176), (255, 186, 140), (255, 226, 170)]
    image = vertical_gradient(720, 1280, colors + [colors[-1]] * 3)
    walls = ((250, 212, 160), (244, 172, 150), (238, 196, 190), (252, 226, 186))
    roofs = ((186, 92, 92), (150, 88, 120), (196, 112, 84))
    x, index = -20, 0
    while x < 720:
        size = rng.choice((126, 150, 172))
        top = rng.randint(400, 480)
        color, roof = walls[index % 4], roofs[index % 3]
        _draw_facade(image, x, size, top, 900, color, roof, rng)
        x, index = x + size, index + 1
    # Shops
    for index in range(5):
        left = index * 150 - 10
        pygame.draw.rect(image, (110, 74, 110), (left + 8, 760, 126, 120))
        pygame.draw.rect(image, (255, 232, 160), (left + 16, 782, 110, 78))
        for stripe in range(7):
            tint = CREAM if stripe % 2 else (RED, (70, 170, 180))[index % 2]
            a = left + 2 + stripe * 20
            pygame.draw.rect(image, tint, (a, 744, 20, 34), border_bottom_left_radius=9)
    # Pavement in perspective
    ground = vertical_gradient(720, 420, [(226, 168, 158), (176, 126, 164)])
    image.blit(ground, (0, 860))
    for index in range(-9, 10):
        start = (360 + index * 44, 860)
        end = (360 + index * 170, 1280)
        pygame.draw.aaline(image, (196, 142, 156), start, end)
    for index in range(9):
        y = 860 + 420 * (index / 9) ** 1.7
        pygame.draw.line(image, (196, 142, 156), (0, y), (720, y), 2)
    _draw_bunting(image, (0, 330), (720, 250), 90, rng)
    _draw_bunting(image, (0, 190), (720, 330), 110, rng)
    _draw_podium(image)
    return pygame.transform.smoothscale(image, (width, height)).convert()


def _draw_bunting(image, start, end, sag: float, rng) -> None:
    colors = (RED, (255, 206, 80), (80, 190, 200), CREAM, (150, 130, 236))
    points = []
    for step in range(25):
        t = step / 24
        y = start[1] + (end[1] - start[1]) * t + 4 * sag * t * (1 - t)
        points.append((start[0] + (end[0] - start[0]) * t, y))
    for index, (a, b) in enumerate(zip(points, points[1:])):
        tip = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 36
        flag = [(a[0] + 3, a[1]), (b[0] - 3, b[1]), tip]
        pygame.draw.polygon(image, colors[index % 5], flag)
    pygame.draw.lines(image, CREAM, False, points, 3)


def _draw_podium(image: pygame.Surface) -> None:
    """Three steps, and a round carpet in front"""
    bottom = 1110
    shadow = pygame.Surface((640, 90), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (90, 50, 110, 70), shadow.get_rect())
    image.blit(shadow, (40, bottom - 46))
    medals = ((255, 208, 72), (206, 216, 232), (226, 150, 96))
    for index in (1, 2, 0):
        x, size = STEPS[index]
        rect = pygame.Rect(0, 0, 176, size)
        rect.midbottom = 360 + x, bottom
        pygame.draw.rect(image, CREAM, rect, border_radius=8)
        shade = pygame.Rect(rect.right - 22, rect.top, 22, size)
        pygame.draw.rect(image, (232, 212, 214), shade, border_radius=8)
        top = pygame.Rect(rect.left - 8, rect.top - 4, 192, 24)
        pygame.draw.rect(image, RED, top, border_radius=8)
        center = rect.centerx - 4, rect.top + 74
        pygame.draw.polygon(
            image,
            RED,
            [
                (center[0] - 24, center[1] + 50),
                center,
                (center[0] + 24, center[1] + 50),
            ],
        )
        pygame.draw.circle(image, mix(medals[index], OUTLINE, 0.3), center, 37)
        pygame.draw.circle(image, medals[index], center, 33)
        pygame.draw.circle(image, mix(medals[index], WHITE, 0.45), center, 23)
    x, y = PLACES[3]
    for size, color in ((1.0, mix(RED, OUTLINE, 0.25)), (0.9, RED), (0.62, CREAM)):
        rect = pygame.Rect(0, 0, 170 * size, 56 * size)
        rect.center = x, y
        pygame.draw.ellipse(image, color, rect)

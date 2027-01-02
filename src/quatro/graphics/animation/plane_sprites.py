"""Images of the little biplane and of the land below."""

import math

import cv2
import numpy as np
import pygame

from quatro.graphics.canvas import Canvas
from quatro.graphics.model import SMOOTHING, Model, rotation

OUTLINE = (44, 38, 72)
CREAM, RED, BLUE = (255, 244, 220), (232, 66, 62), (70, 120, 200)
WOOD, LEATHER, METAL = (196, 130, 76), (150, 92, 56), (190, 198, 214)
WHITE, TREE_OUTLINE = (255, 255, 255), (44, 76, 72)
RAINBOW = ((255, 96, 104), (255, 168, 66), (255, 226, 84), (110, 214, 124))
RAINBOW += ((90, 176, 255), (184, 128, 250))
BLADE = ((20, 0), (84, 0), (84, 20), (20, 16))  # Of the windmill
LIVERIES = (  # Body, wings, stripe
    (RED, CREAM, RED),
    ((64, 130, 220), (255, 250, 236), (64, 130, 220)),
    ((255, 190, 50), (255, 250, 236), (255, 150, 40)),
    ((70, 176, 120), (255, 250, 236), (70, 176, 120)),
    ((150, 100, 210), (255, 250, 236), (150, 100, 210)),
)


def mix(color, other, ratio: float):
    return tuple(int(a + (b - a) * ratio) for a, b in zip(color, other))


def _wing(model: Model, y, z, span, chord, colors, dihedral=0.05) -> None:
    """Rounded ends, a colored stripe near them"""
    wings, stripe = colors
    half = span / 2
    for side in (-1, 1):

        def point(x, part):
            return side * x, y + dihedral * x, z + chord * part

        def band(x1, x2, color, shape=None):
            points = shape or [(x1, 0.5), (x2, 0.5), (x2, -0.5), (x1, -0.5)]
            points = [point(*p) for p in points]
            model.slab(points if side > 0 else points[::-1], 0.5, color)

        band(0, half * 0.62, wings)
        band(half * 0.62, half * 0.8, stripe)
        x = half * 0.8
        tip = [(x, 0.5), (half * 0.93, 0.46), (half, 0.24), (half, -0.24)]
        tip += [(half * 0.93, -0.46), (x, -0.5)]
        band(0, 0, wings, tip)


def create_biplane_model(livery: int) -> Model:
    body, wings, stripe = LIVERIES[livery]
    model = Model()
    _wing(model, -1.7, 2.0, 27, 4.6, (wings, stripe))

    def paint(index, angle):
        if index >= 7:
            return METAL
        return wings if index in (2, 6) else body

    sections = [(-10.5, 0.7, 0.5, 1.2), (-8, 0.5, 1.6, 2.2), (-5, 0.3, 2.8, 3.3)]
    sections += [(-4.2, 0.25, 3.0, 3.5), (-1, 0.1, 3.9, 4.2), (2, 0, 4.3, 4.5)]
    sections += [(5, 0, 4.4, 4.5), (5.8, 0, 4.4, 4.5), (7.6, 0, 3.9, 4.0)]
    sections += [(8.4, 0, 1.2, 1.2), (9.6, 0, 0.2, 0.2)]
    model.tube(sections, paint)
    for side in (-1, 1):  # Tail
        points = [(0, 0.9, -7.2), (4.2, 0.9, -8.2), (5.3, 0.9, -9.4)]
        points += [(5.0, 0.9, -10.6), (0, 0.9, -10.8)]
        points = [(side * x, y, z) for x, y, z in points]
        model.slab(points if side > 0 else points[::-1], 0.45, wings)
        for z in (0.6, 3.6):  # Struts
            model.rod((side * 9.6, -1.2, z), (side * 9.6, 4.4, z), 0.42, WOOD)
            model.rod((side * 1.5, 1.6, z), (side * 2.6, 4.0, z), 0.42, WOOD)
    fin = [(-7.2, 1.3), (-8.6, 4.4), (-10.0, 5.3), (-11.2, 4.9), (-11.2, 0.7)]
    for x in (-0.25, 0.25):
        model.face([(x, y, z) for z, y in fin], stripe if x < 0 else body)
    cockpit = [
        (1.5 * math.cos(a), 2.12, -2.6 + 1.9 * math.sin(a))
        for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)
    ]
    model.face(cockpit[::-1], (74, 52, 58))
    head = [(-4.0, 3.7, 0.5, 0.5), (-3.7, 3.7, 1.7, 1.7), (-2.9, 3.75, 2.5, 2.5)]
    head += [(-2.0, 3.7, 2.2, 2.3), (-1.4, 3.6, 0.8, 0.8)]
    model.tube(head, lambda i, a: (88, 60, 44) if i == 1 and a < 180 else LEATHER, 12)
    _wing(model, 4.6, 2.4, 31, 4.8, (wings, stripe))
    return model


def create_biplane(livery: int, scale: float, bank: float, pitch=0.0, yaw=0.0):
    """Seen from behind. bank: degrees, positive when the right wing is down"""
    model = create_biplane_model(livery)
    side = round(38 * scale)
    matrix = rotation(pitch, yaw, bank)

    def add_propeller(image: pygame.Surface, project) -> None:
        """Blurred disc in front of the plane"""
        angles = np.linspace(0, 2 * math.pi, 28, endpoint=False)
        points = [(5 * math.cos(a), 5 * math.sin(a), 9.3) for a in angles]
        points = project(np.array(points))
        disc = pygame.Surface(image.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(disc, (255, 255, 255, 84), points)
        pygame.draw.polygon(disc, (255, 255, 255, 150), points, 2 * SMOOTHING)
        disc.blit(image, (0, 0))  # Behind everything
        image.blit(disc, (0, 0))

    return model.render(
        (side, round(0.92 * side)),
        scale,
        matrix,
        outline=OUTLINE,
        border=2.6 * scale / 7.8,
        decorate=add_propeller,
    )


def _shaded(canvas: Canvas, x, y, width, height, color, outlined=True) -> None:
    """Ball lit from the left"""
    light = mix(color, (255, 255, 200), 0.28)
    canvas.ellipse(x, y, width, height, mix(color, (20, 40, 90), 0.2), 0, outlined)
    shift = 0.07 * width, 0.06 * height
    size = 0.84 * width, 0.86 * height
    canvas.ellipse(x - shift[0], y - shift[1], *size, color, 0, False)
    size = 0.4 * width, 0.36 * height
    canvas.ellipse(x - 0.19 * width, y - 0.2 * height, *size, light, 0, False)


def create_tree() -> pygame.Surface:
    canvas = Canvas(110, 130, TREE_OUTLINE, 3)
    canvas.box(0, 48, 14, 34, WOOD, 3)
    _shaded(canvas, 0, -8, 92, 96, (104, 178, 82))
    return canvas.get()


def create_grove() -> pygame.Surface:
    """A few round trees"""
    canvas = Canvas(220, 140, TREE_OUTLINE, 3)
    trees = ((-36, -12, 84, (88, 160, 80)), (38, -16, 90, (112, 182, 84)))
    trees += ((-70, 16, 68, (122, 190, 88)), (2, 14, 80, (98, 172, 80)))
    trees += ((72, 20, 62, (134, 196, 90)),)
    for x, y, size, color in trees:
        canvas.box(x, y + 0.5 * size, 9, 22, WOOD, 2)
        _shaded(canvas, x, y, size, 0.94 * size, color)
    return canvas.get()


def create_pines() -> pygame.Surface:
    canvas = Canvas(170, 170, TREE_OUTLINE, 3)
    for x, base, tall, color in (
        (-36, 54, 104, (64, 130, 92)),
        (38, 58, 120, (72, 142, 96)),
        (0, 74, 138, (84, 158, 100)),
    ):
        canvas.box(x, base, 10, 20, WOOD, 2)
        for step in (0, 1, 2):
            bottom = base - step * tall * 0.26
            half = (30 - 7 * step) * tall / 120
            top = bottom - tall * 0.44
            canvas.polygon([(x - half, bottom), (x + half, bottom), (x, top)], color)
            light = mix(color, (255, 255, 200), 0.24)
            points = [(x - half * 0.86, bottom - 2), (x - half * 0.1, bottom - 2)]
            canvas.polygon([*points, (x, top + 3)], light, False)
    return canvas.get()


def create_palm() -> pygame.Surface:
    canvas = Canvas(130, 150, TREE_OUTLINE, 3)
    for start, end in (((8, 68), (2, 30)), ((2, 30), (0, -12))):
        canvas.line(start, end, TREE_OUTLINE, 17)
    for start, end in (((8, 68), (2, 30)), ((2, 30), (0, -12))):
        canvas.line(start, end, (206, 156, 100), 11)
    for angle, color in (
        (200, 0), (-20, 0), (235, 1), (-55, 1), (160, 1), (20, 1), (270, 0)
    ):  # fmt: skip
        turn = math.radians(angle)
        x, y = 30 * math.cos(turn), 24 * math.sin(turn)
        green = ((84, 168, 80), (112, 192, 86))[color]
        canvas.ellipse(x, y - 18, 66, 22, green, -angle)
    for x in (-6, 7):
        canvas.ellipse(x, -10, 13, 13, (160, 104, 62))
    return canvas.get()


def create_house(light: bool) -> pygame.Surface:
    """light: in the windows, in the evening"""
    canvas = Canvas(150, 130, OUTLINE, 3)
    glass = (255, 226, 120) if light else (130, 190, 226)
    canvas.box(34, -30, 15, 36, (214, 190, 170), 2)
    canvas.polygon([(-44, 54), (-44, 0), (4, 0), (4, 54)], (255, 246, 226))
    canvas.polygon([(4, 54), (4, 0), (28, -34), (54, 0), (54, 54)], (236, 218, 200))
    canvas.polygon([(-54, 4), (-26, -38), (30, -38), (4, 4)], (226, 92, 76))
    canvas.polygon([(-36, -8), (-25, -26), (21, -26), (10, -8)], (240, 116, 94), False)
    canvas.line((29, -38), (58, 4), (176, 62, 62), 8)
    canvas.box(-20, 28, 20, 20, glass, 3)
    canvas.box(28, 36, 18, 34, (150, 98, 70), 3)
    return canvas.get()


def create_church(light: bool) -> pygame.Surface:
    canvas = Canvas(150, 220, OUTLINE, 3)
    glass = (255, 226, 120) if light else (110, 150, 200)
    canvas.polygon([(-8, 100), (-8, 40), (62, 40), (62, 100)], (255, 246, 226))
    canvas.polygon([(-16, 44), (2, 6), (54, 6), (70, 44)], (196, 92, 84))
    canvas.polygon([(-52, 100), (-52, -20), (-8, -20), (-8, 100)], (244, 232, 212))
    canvas.polygon([(-60, -18), (-30, -84), (0, -18)], (92, 110, 168))
    canvas.line((-30, -84), (-30, -102), OUTLINE, 5)
    canvas.line((-38, -95), (-22, -95), OUTLINE, 5)
    canvas.ellipse(-30, 6, 22, 22, WHITE)
    canvas.line((-30, 6), (-30, -2), OUTLINE, 3)
    canvas.line((-30, 6), (-24, 6), OUTLINE, 3)
    for x in (14, 42):
        canvas.box(x, 72, 13, 28, glass, 6)
    canvas.box(-30, 82, 20, 36, (150, 98, 70), 8)
    return canvas.get()


def create_windmill(turn: float) -> pygame.Surface:
    """turn: angle of the blades, in degrees"""
    canvas = Canvas(190, 230, OUTLINE, 3)
    canvas.polygon([(-32, 110), (-22, 0), (22, 0), (32, 110)], (255, 246, 226))
    canvas.polygon([(6, 110), (4, 0), (22, 0), (32, 110)], (232, 214, 196), False)
    canvas.polygon([(-28, 4), (0, -38), (28, 4)], (206, 92, 80))
    canvas.box(0, 90, 18, 36, (150, 98, 70), 8)
    canvas.box(0, 42, 12, 16, (110, 150, 200), 3)
    center = pygame.Vector2(0, -14)
    for blade in range(4):
        direction = pygame.Vector2(1, 0).rotate(turn + 90 * blade)
        side = direction.rotate(90)
        points = [center + direction * a + side * b for a, b in BLADE]
        canvas.polygon(points, (252, 240, 214))
        canvas.line(center, center + direction * 84, WOOD, 5)
    canvas.ellipse(*center, 14, 14, WOOD)
    return canvas.get()


def create_lighthouse() -> pygame.Surface:
    canvas = Canvas(110, 240, OUTLINE, 3)
    canvas.ellipse(0, 104, 90, 26, (170, 160, 160))
    bands = ((100, 27), (62, 23.4), (24, 19.8), (-14, 16.2), (-50, 13))
    for index, ((low, a), (high, b)) in enumerate(zip(bands, bands[1:])):
        color = RED if index % 2 == 0 else (255, 250, 240)
        points = [(-a, low), (-b, high), (b, high), (a, low)]
        canvas.polygon(points, color)
        points = [(a * 0.3, low), (b * 0.3, high), (b, high), (a, low)]
        canvas.polygon(points, mix(color, (60, 40, 110), 0.2), False)
    canvas.box(0, -54, 42, 9, (92, 98, 128), 3)
    canvas.box(0, -70, 22, 26, (255, 236, 140), 3)
    canvas.polygon([(-20, -82), (0, -106), (20, -82)], RED)
    return canvas.get()


def create_boat() -> pygame.Surface:
    canvas = Canvas(150, 170, OUTLINE, 3)
    canvas.ellipse(0, 72, 136, 18, (236, 252, 255), 0, False)
    canvas.line((4, 50), (4, -70), WOOD, 6)
    canvas.polygon([(-4, 40), (-4, -66), (-52, 38)], (255, 252, 244))
    canvas.polygon([(12, 40), (12, -54), (50, 34)], (250, 130, 90))
    canvas.polygon([(-56, 46), (62, 46), (42, 72), (-42, 72)], (226, 76, 70))
    canvas.polygon([(-54, 48), (60, 48), (56, 54), (-50, 54)], WHITE, False)
    return canvas.get()


def create_balloon(kind: int) -> pygame.Surface:
    """Hot-air balloon"""
    colors = (
        ((236, 84, 80), (255, 236, 200), (255, 190, 70)),
        ((80, 150, 230), (255, 250, 236), (120, 210, 230)),
        ((160, 104, 214), (255, 206, 90), (250, 130, 160)),
    )[kind]
    canvas = Canvas(300, 400, OUTLINE, 4)
    for x in (-30, 30):
        canvas.line((x * 1.5, 84), (x * 0.9, 150), OUTLINE, 4)
    canvas.ellipse(0, -50, 270, 276, colors[0])
    points = [(-96, 46), (96, 46), (40, 112), (-40, 112)]
    canvas.polygon(points, colors[0])
    canvas.ellipse(0, -50, 270, 276, colors[0], 0, False)
    for width, color in ((214, 1), (140, 2), (62, 1)):
        canvas.ellipse(0, -50, width, 274, colors[color], 0, False)
        half = width * 0.35
        points = [(-half, 46), (half, 46), (half * 0.42, 112), (-half * 0.42, 112)]
        canvas.polygon(points, colors[color], False)
    canvas.box(0, 168, 62, 44, (190, 130, 76), 9)
    for y in (160, 174):
        canvas.line((-28, y), (28, y), (150, 96, 56), 4)
    canvas.box(0, 148, 70, 9, (140, 88, 52), 4)
    image = canvas.get()
    shade = pygame.Surface((75, 100))  # Volume: darker on the right
    for x in range(75):
        for y in range(100):
            dark = max(0.0, (x - 34) / 41) ** 1.5 + 0.4 * max(0.0, (y - 46) / 54)
            shade.set_at((x, y), mix(WHITE, (150, 120, 190), min(dark, 1.0)))
    shade = pygame.transform.smoothscale(shade, image.get_size())
    image.blit(shade, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return image


def create_hangar(light: bool) -> pygame.Surface:
    canvas = Canvas(260, 150, OUTLINE, 4)
    points = [
        (118 * math.cos(a), 64 - 118 * math.sin(a)) for a in np.linspace(0, math.pi, 15)
    ]
    canvas.polygon(points, (196, 206, 226))
    points = [
        (94 * math.cos(a), 64 - 94 * math.sin(a)) for a in np.linspace(0, math.pi, 15)
    ]
    canvas.polygon(points, (255, 222, 140) if light else (96, 104, 140))
    for side in (-1, 1):
        canvas.box(side * 62, 22, 50, 84, (226, 92, 80), 3)
        canvas.line((side * 62, -16), (side * 62, 60), (190, 66, 66), 5)
    return canvas.get()


def create_tower() -> pygame.Surface:
    """Of the airfield"""
    canvas = Canvas(130, 240, OUTLINE, 4)
    canvas.polygon([(-22, 112), (-18, -40), (18, -40), (22, 112)], (246, 238, 232))
    canvas.polygon([(4, 112), (4, -40), (18, -40), (22, 112)], (210, 200, 216), False)
    for y in (10, 50, 90):
        canvas.box(0, y, 40, 10, (232, 92, 84), 0, False)
    canvas.polygon([(-34, -42), (-46, -78), (46, -78), (34, -42)], (255, 228, 140))
    for x in (-15, 15):
        canvas.line((x, -44), (x * 1.3, -76), OUTLINE, 4)
    canvas.box(0, -84, 104, 13, (92, 104, 150), 5)
    canvas.line((0, -90), (0, -110), OUTLINE, 4)
    canvas.ellipse(0, -110, 10, 10, (255, 90, 80))
    return canvas.get()


def create_lamp() -> pygame.Surface:
    """Light on the side of the runway"""
    image = pygame.Surface((96, 96), pygame.SRCALPHA)
    for radius in range(48, 9, -1):
        alpha = int(150 * (1 - radius / 48) ** 2)
        pygame.draw.circle(image, (255, 206, 120, alpha), (48, 48), radius)
    pygame.draw.circle(image, (255, 246, 210), (48, 48), 11)
    return image


def create_flag(color) -> pygame.Surface:
    canvas = Canvas(70, 130, OUTLINE, 3)
    canvas.line((-22, 62), (-22, -54), OUTLINE, 7)
    canvas.line((-22, 62), (-22, -54), (240, 236, 246), 3)
    canvas.polygon([(-18, -54), (28, -40), (-18, -22)], color)
    return canvas.get()


def create_cloud(seed: int, size=(420, 220), shade=(178, 200, 232)) -> pygame.Surface:
    """Soft balls of light. White on the top, bluish below"""
    rng = np.random.default_rng(seed)
    width, height = size
    rows, columns = np.mgrid[:height, :width].astype(np.float32)
    cover = np.zeros((height, width), np.float32)
    light = np.zeros((height, width), np.float32)
    for _ in range(15):
        part = rng.uniform(-1, 1)
        radius = height * (0.3 - 0.14 * abs(part)) * rng.uniform(0.75, 1.1)
        x = width / 2 + part * (width / 2 - radius - 8)
        y = height * 0.66 - radius * rng.uniform(0.1, 1.0) * (1 - 0.5 * abs(part))
        distance = np.hypot(columns - x, (rows - y) * 1.1) / radius
        ball = np.clip((1.08 - distance) * 3.0, 0, 1)
        up = np.clip(
            0.62 - 0.55 * (rows - y) / radius - 0.2 * (columns - x) / radius, 0, 1
        )
        light += (up - light) * ball
        cover = np.maximum(cover, ball)
    cover = cv2.GaussianBlur(cover, (0, 0), 2.5)
    light = cv2.GaussianBlur(light, (0, 0), 3.5)[..., None]
    pixels = np.array(shade) * (1 - light) + np.array((255, 255, 255)) * light
    image = np.dstack([pixels, 244 * cover]).clip(0, 255).astype(np.uint8)
    return pygame.image.frombuffer(image.tobytes(), size, "RGBA").convert_alpha()


def create_ring(color) -> pygame.Surface:
    """Big hoop to fly through, with small lights"""
    side = 360
    canvas = Canvas(side, side, OUTLINE, 5)
    center = (side, side)  # The canvas is twice bigger
    light = mix(color, WHITE, 0.55)
    layers = ((172, OUTLINE), (167, color), (160, light), (152, color), (138, OUTLINE))
    for radius, tint in layers:
        pygame.draw.circle(canvas.image, tint, center, 2 * radius)
    pygame.draw.circle(canvas.image, (0, 0, 0, 0), center, 2 * 133)
    for step in range(12):
        x, y = pygame.Vector2(153, 0).rotate(30 * step)
        canvas.ellipse(x, y, 15, 15, (255, 252, 230), 0, False)
    return canvas.get()


def create_star() -> pygame.Surface:
    canvas = Canvas(120, 120, (190, 110, 30), 4)
    points = [
        pygame.Vector2(0, -(50 if k % 2 == 0 else 25)).rotate(36 * k) for k in range(10)
    ]
    canvas.polygon(points, (255, 214, 70))
    small = [point * 0.6 + pygame.Vector2(-3, -4) for point in points]
    canvas.polygon(small, (255, 240, 150), False)
    return canvas.get()


def create_puff(color) -> pygame.Surface:
    """Smoke"""
    image = pygame.Surface((96, 96), pygame.SRCALPHA)
    light = mix(color, WHITE, 0.3)
    for radius in range(48, 20, -1):
        alpha = int(235 * min(1.0, (48 - radius) / 13))
        pygame.draw.circle(image, (*color, alpha), (48, 48), radius)
    for radius in range(26, 0, -1):
        ratio = 1 - radius / 26
        tint = mix(color, light, ratio)
        pygame.draw.circle(image, (*tint, 235), (43, 41), radius)
    return image


def tinted(image: pygame.Surface, tint) -> pygame.Surface:
    image = image.copy()
    image.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image

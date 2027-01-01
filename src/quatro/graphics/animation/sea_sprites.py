"""Images of the boat game."""

import math
import random

import pygame

from quatro.graphics.canvas import Canvas, vertical_gradient

HAZE = (206, 230, 238)  # Color of the horizon
WHITE, BLACK = (255, 255, 255), (30, 26, 44)
SAND, SAND_SHADE = (246, 220, 160), (222, 188, 124)
# color, color of the face, kind of ears, color of the ring
ANIMALS = {
    "cat": ((250, 166, 76), (255, 232, 206), "pointy", (80, 160, 240)),
    "pig": ((255, 168, 186), (255, 196, 208), "floppy", (110, 210, 130)),
    "frog": ((122, 206, 96), (170, 230, 140), "eyes", (255, 120, 150)),
    "panda": ((250, 250, 252), (250, 250, 252), "round", (255, 170, 60)),
    "penguin": ((62, 72, 110), (250, 250, 255), None, (240, 84, 90)),
    "chick": ((255, 220, 80), (255, 236, 140), "tuft", (176, 120, 230)),
}


def create_animal(name: str) -> pygame.Surface:
    """Animal in a rubber ring. The bottom of the image is the water line."""
    color, face, ears, ring = ANIMALS[name]
    canvas = Canvas(200, 210, offset=(0, 10))
    dark = [int(c * 0.72) for c in color]
    for side in (-1, 1):
        if ears == "pointy":
            canvas.polygon(
                [(side * 14, -62), (side * 46, -88), (side * 50, -42)], color
            )
        elif ears == "floppy":
            canvas.ellipse(side * 38, -64, 30, 40, dark, side * 30)
        elif ears == "round":
            canvas.ellipse(side * 38, -70, 34, 34, BLACK)
    if ears == "tuft":
        for angle in (-25, 0, 25):
            x = 16 * math.sin(math.radians(angle))
            canvas.ellipse(x, -84, 10, 28, (250, 180, 50), -angle)
    canvas.ellipse(0, 30, 88, 90, color)
    for side in (-1, 1):  # Waving arms
        canvas.ellipse(
            side * 62, 2, 26, 56, dark if name != "panda" else BLACK, -side * 48
        )
    canvas.ellipse(0, -32, 108, 94, color)
    canvas.ellipse(0, -22, 78, 62, face, outlined=False)
    for side in (-1, 1):
        x, y = side * 21, -36
        if ears == "eyes":
            x, y = side * 27, -74
            canvas.ellipse(x, y, 38, 38, color)
            canvas.ellipse(x, y, 27, 27, WHITE, outlined=False)
        if name == "panda":
            canvas.ellipse(x, y, 30, 34, BLACK, -side * 20, outlined=False)
            canvas.ellipse(x, y, 17, 20, WHITE, outlined=False)
        canvas.ellipse(x, y, 13, 17, BLACK, outlined=False)
        canvas.ellipse(x + 2, y - 4, 5, 6, WHITE, outlined=False)
        canvas.ellipse(side * 36, -18, 15, 9, (255, 150, 160), outlined=False)
    if name in ("chick", "penguin"):
        canvas.polygon([(-12, -24), (12, -24), (0, -8)], (255, 160, 50))
    elif name == "pig":
        canvas.ellipse(0, -20, 30, 20, (255, 140, 165))
        for side in (-1, 1):
            canvas.ellipse(side * 6, -20, 5, 8, (180, 70, 100), outlined=False)
    else:
        canvas.ellipse(0, -14, 20, 12, (150, 50, 70), outlined=False)
        canvas.ellipse(0, -23, 12, 8, BLACK, outlined=False)
    # Ring, with white stripes
    canvas.ellipse(0, 66, 168, 52, ring)
    for x, angle in ((-58, 35), (0, 0), (58, -35)):
        canvas.ellipse(x, 68, 24, 44, WHITE, angle, outlined=False)
    canvas.ellipse(0, 54, 104, 14, [int(c * 0.6) for c in ring], outlined=False)
    return canvas.get()


def create_boat() -> pygame.Surface:
    """Small boat seen from behind, its captain is a bunny."""
    canvas = Canvas(300, 330)
    red, red_shade = (236, 74, 74), (190, 46, 62)
    wood, cream = (196, 132, 78), (252, 244, 226)
    # Mast and flag
    canvas.box(0, -96, 8, 130, wood, 3)
    canvas.polygon([(6, -158), (70, -140), (6, -118)], (255, 210, 70))
    # Cabin
    canvas.box(0, -8, 150, 92, cream, 14)
    canvas.box(0, -58, 176, 22, (70, 150, 220), 10)
    canvas.box(0, -10, 112, 56, (150, 214, 240), 10)
    # Captain, seen from behind through the window
    fur, pink = (236, 236, 248), (246, 184, 198)
    for side in (-1, 1):
        canvas.ellipse(side * 15, -48, 18, 56, fur, -side * 10)
        canvas.ellipse(side * 15, -48, 8, 38, pink, -side * 10, outlined=False)
    canvas.ellipse(0, 2, 58, 52, fur)
    canvas.ellipse(0, -18, 56, 18, (40, 60, 120))
    canvas.ellipse(0, -26, 46, 20, WHITE)
    canvas.box(0, 30, 112, 18, cream, 2, outlined=False)
    # Hull
    hull = [(-122, 42), (122, 42), (104, 116), (70, 146), (-70, 146), (-104, 116)]
    canvas.polygon(hull, red)
    canvas.polygon([(-108, 104), (108, 104), (70, 146), (-70, 146)], red_shade, False)
    canvas.box(0, 42, 256, 18, cream, 8)
    for side in (-1, 1):
        canvas.ellipse(side * 92, 78, 34, 34, WHITE)
        canvas.ellipse(side * 92, 78, 16, 16, red, outlined=False)
    # Engine
    canvas.box(0, 92, 46, 56, (78, 84, 112), 10)
    canvas.box(0, 76, 32, 8, (255, 210, 70), 3, outlined=False)
    return canvas.get()


def create_island(kind: int) -> pygame.Surface:
    """0: palm trees, 1: rocks, 2: small mountain"""
    rng = random.Random(kind)
    canvas = Canvas(520, 500, border=5)
    bottom = 235
    if kind != 1:
        canvas.ellipse(0, bottom - 32, 440, 74, SAND)
        canvas.ellipse(0, bottom - 20, 400, 44, SAND_SHADE, outlined=False)
        canvas.ellipse(-20, bottom - 48, 300, 38, (255, 236, 184), outlined=False)
    if kind == 2:
        green, light = (88, 170, 92), (130, 204, 110)
        canvas.ellipse(50, bottom - 120, 230, 190, green)
        canvas.ellipse(-60, bottom - 90, 190, 130, green)
        canvas.ellipse(34, bottom - 150, 120, 80, light, 15, outlined=False)
        canvas.ellipse(-76, bottom - 112, 90, 46, light, 10, outlined=False)
        canvas.ellipse(0, bottom - 34, 320, 40, SAND, outlined=False)
    if kind in (0, 2):
        trees = ((-70, 250, -14), (60, 300, 12)) if kind == 0 else ((-110, 200, -8),)
        for x, height, bend in trees:
            trunk = []
            for step in range(9):
                ratio = step / 8
                top_x = x + bend * 5 * ratio**2
                trunk.append((top_x, bottom - 50 - height * ratio))
                size = 30 - 12 * ratio
                canvas.ellipse(*trunk[-1], size, height / 8 + 8, (176, 122, 74))
            top_x, top_y = trunk[-1]
            for angle in (-165, -130, -90, -50, -15, 15, 195):
                dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                center = top_x + 56 * dx, top_y + 44 * dy + 8
                shade = rng.randint(150, 200)
                canvas.ellipse(*center, 124, 32, (60, shade, 84), -angle)
            for side in (-1, 1):
                canvas.ellipse(top_x + side * 12, top_y + 12, 22, 24, (130, 84, 50))
    if kind == 1:
        for x, width, height in (
            (-110, 170, 150),
            (100, 190, 200),
            (-10, 180, 290),
            (150, 120, 90),
        ):
            base = bottom - 14
            points = [
                (x - width / 2, base),
                (x - width * 0.4, base - height * 0.55),
                (x - width * 0.12, base - height),
                (x + width * 0.2, base - height * 0.9),
                (x + width * 0.42, base - height * 0.4),
                (x + width / 2, base),
            ]
            canvas.polygon(points, (128, 126, 146))
            light = [
                (x - width * 0.34, base - height * 0.5),
                (x - width * 0.1, base - height * 0.94),
                (x + width * 0.1, base - height * 0.88),
                (x - width * 0.1, base - height * 0.3),
            ]
            canvas.polygon(light, (164, 164, 182), outlined=False)
    # Foam on the shore
    canvas.ellipse(0, bottom, 456, 22, (236, 250, 255), outlined=False)
    return canvas.get()


def create_lighthouse() -> pygame.Surface:
    """The harbour where the animals have to be brought back"""
    canvas = Canvas(480, 640, border=5)
    bottom = 305
    canvas.ellipse(0, bottom - 34, 450, 80, SAND)
    canvas.ellipse(0, bottom - 46, 360, 46, (120, 196, 108), outlined=False)
    # House
    canvas.box(124, bottom - 92, 120, 88, (255, 240, 214), 6)
    roof = [(48, bottom - 132), (124, bottom - 190), (200, bottom - 132)]
    canvas.polygon(roof, (232, 92, 82))
    canvas.box(104, bottom - 74, 30, 52, (150, 96, 66), 4)
    canvas.box(150, bottom - 96, 30, 28, (150, 214, 240), 4)
    # Tower with red stripes
    x, base, top = -60, bottom - 50, bottom - 440
    for step in range(6):
        low, high = step / 6, (step + 1) / 6
        half_low, half_high = 62 - 26 * low, 62 - 26 * high
        y_low, y_high = base + (top - base) * low, base + (top - base) * high
        canvas.polygon(
            [
                (x - half_low, y_low),
                (x - half_high, y_high),
                (x + half_high, y_high),
                (x + half_low, y_low),
            ],
            WHITE if step % 2 else (236, 74, 74),
        )
    canvas.box(x, top - 6, 104, 16, (70, 80, 120), 5)
    canvas.box(x, top - 42, 58, 56, (255, 236, 130), 6)
    canvas.polygon(
        [(x - 44, top - 70), (x, top - 120), (x + 44, top - 70)], (236, 74, 74)
    )
    # Jetty
    for plank in range(4):
        canvas.box(-170 + plank * 32, bottom - 22, 24, 40, (186, 128, 80), 4)
    canvas.ellipse(0, bottom, 460, 20, (236, 250, 255), outlined=False)
    return canvas.get()


def create_shark() -> pygame.Surface:
    """Not that scary. The bottom of the image is the water line."""
    canvas = Canvas(260, 190)
    grey, light = (110, 132, 164), (150, 172, 200)
    canvas.polygon([(-16, -10), (22, -84), (48, -10)], grey)
    canvas.ellipse(0, 50, 200, 120, grey)
    canvas.ellipse(-20, 20, 110, 30, light, 5, outlined=False)
    canvas.ellipse(0, 74, 150, 54, (236, 240, 250), outlined=False)
    canvas.ellipse(0, 66, 110, 34, (120, 30, 54), outlined=False)
    for tooth in range(-3, 4):
        x = tooth * 15
        canvas.polygon([(x - 7, 52), (x + 7, 52), (x, 66)], WHITE, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 52, 22, 28, 28, WHITE)
        canvas.ellipse(side * 47, 24, 12, 14, BLACK, outlined=False)
        brow = (side * 32, 4), (side * 70, -4)
        canvas.line(*brow, canvas.outline, 6)
    # Hide what's under the water
    canvas.image.fill((0, 0, 0, 0), (0, 176 * 2, 520, 40))
    canvas.ellipse(0, 84, 230, 16, (236, 250, 255), outlined=False)
    return canvas.get()


def create_buoy(color) -> pygame.Surface:
    canvas = Canvas(120, 230)
    canvas.polygon([(-34, 70), (-12, -50), (12, -50), (34, 70)], color)
    canvas.polygon([(-26, 26), (-19, -12), (19, -12), (26, 26)], WHITE, outlined=False)
    canvas.ellipse(0, -72, 38, 38, (255, 220, 80))
    canvas.ellipse(0, 84, 104, 40, color)
    canvas.ellipse(0, 108, 112, 12, (236, 250, 255), outlined=False)
    return canvas.get()


def create_foam(alpha: int) -> pygame.Surface:
    """Flat bubbles, for the wake of the boat"""
    canvas = Canvas(96, 36)
    for x, y, width in ((-22, 2, 44), (20, -3, 50), (0, 6, 52)):
        canvas.ellipse(x, y, width, width * 0.42, (255, 255, 255, alpha), 0, False)
    return canvas.get()


def create_wavelet() -> pygame.Surface:
    """Small crest on the sea"""
    canvas = Canvas(128, 28)
    color = (190, 238, 246, 150)
    points = [(x, 7 - 9 * math.cos(x / 64 * math.pi / 2)) for x in range(-60, 61, 6)]
    thin = [(x, y + 5 * math.cos(x / 64 * math.pi / 2)) for x, y in reversed(points)]
    canvas.polygon(points + thin, color, outlined=False)
    return canvas.get()


def create_wheel() -> pygame.Surface:
    """Steering wheel"""
    canvas = Canvas(150, 150)
    wood, light = (176, 112, 62), (214, 152, 92)
    for spoke in range(8):
        angle = spoke * math.pi / 4
        dx, dy = math.cos(angle), math.sin(angle)
        # The handle on top is red, to see the rotation
        color = (236, 74, 74) if spoke == 6 else wood
        canvas.line((0, 0), (dx * 66, dy * 66), canvas.outline, 15)
        canvas.line((0, 0), (dx * 63, dy * 63), color, 8)
    center = canvas.image.get_rect().center
    for color, radius, width in ((canvas.outline, 104, 34), (light, 100, 26)):
        pygame.draw.circle(canvas.image, color, center, radius, width)
    canvas.ellipse(0, 0, 30, 30, (255, 210, 70))
    return canvas.get()


def create_arrow() -> pygame.Surface:
    """Pointing up"""
    canvas = Canvas(110, 110, outline=(120, 60, 20), border=5)
    points = [(0, -44), (40, 0), (17, 0), (17, 42), (-17, 42), (-17, 0), (-40, 0)]
    canvas.polygon(points, (255, 206, 60))
    return canvas.get()


def create_sky(width: int, height: int) -> pygame.Surface:
    """360 degrees panorama: the right side is connected to the left side."""
    rng = random.Random(2)
    sky = vertical_gradient(
        width, height, [(64, 150, 224), (110, 186, 238), (170, 216, 242), HAZE]
    )
    sun = (width // 2, height // 3)
    for radius, color in (
        (74, (255, 240, 190)),
        (60, (255, 246, 160)),
        (52, (255, 252, 210)),
    ):
        pygame.draw.circle(sky, color, sun, radius)
    for _ in range(16):
        canvas = Canvas(300, 130)
        for tint, shift in (((214, 230, 244), 8), (WHITE, 0)):
            for x, y, size in (
                (-80, 20, 80),
                (-30, -4, 110),
                (36, 0, 100),
                (90, 22, 76),
            ):
                canvas.ellipse(x, y + shift, size, size * 0.7, tint, outlined=False)
        cloud = canvas.get()
        scale = rng.uniform(0.5, 1.1)
        size = int(300 * scale), int(130 * scale)
        cloud = pygame.transform.smoothscale(cloud, size)
        x, y = rng.randint(0, width), rng.randint(10, int(height * 0.68))
        for copy in (x, x - width):
            sky.blit(cloud, (copy, y))
    for color, amplitude, waves in (
        ((176, 208, 224), 46, 9),
        ((152, 194, 208), 26, 17),
    ):
        points = []
        for x in range(0, width + 8, 8):
            angle = 2 * math.pi * x / width
            hills = math.sin(angle * waves) + 0.6 * math.sin(angle * waves * 2 + 1)
            points.append((x, height - amplitude * max(0.0, hills)))
        pygame.draw.polygon(sky, color, points + [(width, height), (0, height)])
    return sky

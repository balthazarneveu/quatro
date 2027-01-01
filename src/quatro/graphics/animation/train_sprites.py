"""Images of the little train, and of the poses."""

from typing import List, Optional, Sequence, Tuple

import pygame

from quatro.graphics.canvas import SMOOTHING, Canvas

DARK = (40, 34, 70)
UPPER_ARM, FOREARM, ARM_WIDTH = 52, 50, 26
# Each arm: directions of the upper arm and of the forearm
Arms = Sequence[Tuple[pygame.Vector2, pygame.Vector2]]


def get_arm_points(side: int, directions, profile: bool = False) -> List:
    """Shoulder, elbow, hand. The origin is between the shoulders"""
    shoulder = pygame.Vector2((1 if side else -1) * (6 if profile else 32), 6)
    elbow = shoulder + directions[0] * UPPER_ARM
    return [shoulder, elbow, elbow + directions[1] * FOREARM]


def draw_limb(surface, points, color, width: float) -> None:
    for start, end in zip(points, points[1:]):
        pygame.draw.line(surface, color, start, end, max(1, round(width)))
    for point in points:
        pygame.draw.circle(surface, color, point, width / 2)


def draw_figure(
    surface: pygame.Surface,
    center: Sequence[float],
    scale: float,
    arms: Arms,
    color,
    arm_colors: Optional[Sequence] = None,
    profile: bool = False,
    grow: float = 0.0,
) -> None:
    """Simple character. The center is between the shoulders.

    Args:
        grow: Makes everything thicker
    """
    center = pygame.Vector2(center)

    def place(x, y):
        return center + pygame.Vector2(x, y) * scale

    thick = 2 * grow
    half = 8 if profile else 20
    for side in (-1, 1):
        points = [place(side * half * 0.8, 90), place(side * half * 0.8, 176)]
        draw_limb(surface, points, color, (28 + thick) * scale)
    width, height = (2 * half + 36 + thick) * scale, (118 + thick) * scale
    body = pygame.Rect(0, 0, width, height)
    body.center = place(0, 50)
    radius = round(20 * scale)
    pygame.draw.rect(surface, color, body, border_radius=radius)
    draw_limb(surface, [place(0, 0), place(0, -40)], color, (22 + thick) * scale)
    pygame.draw.circle(surface, color, place(0, -58), (33 + grow) * scale)
    if profile:  # Nose
        pygame.draw.circle(surface, color, place(34, -54), (10 + grow) * scale)
        return
    for side, directions in enumerate(arms):
        points = [place(*point) for point in get_arm_points(side, directions)]
        tint = arm_colors[side] if arm_colors else color
        draw_limb(surface, points, tint, (ARM_WIDTH + thick) * scale)


DOOR_SIZE = (476, 560)
DOOR_CENTER = (238, 236)  # Of the shoulders of the hole
DOOR_SCALE = 1.5


def create_door(arms: Arms, profile: bool, color) -> pygame.Surface:
    """Wooden door with a hole which has the shape of the pose"""
    size = [side * SMOOTHING for side in DOOR_SIZE]
    image = pygame.Surface(size, pygame.SRCALPHA)
    image.fill(color)
    dark = [int(c * 0.86) for c in color]
    light = [int(c + (255 - c) * 0.22) for c in color]
    count = 8
    for index in range(count):
        x = index * size[0] / count
        if index % 2:
            image.fill(light, (x, 0, size[0] / count, size[1]))
        pygame.draw.line(image, dark, (x, 0), (x, size[1]), 5)
    center = [c * SMOOTHING for c in DOOR_CENTER]
    for grow, tint in ((19, DARK), (14, (255, 250, 226)), (9, (34, 40, 84, 190))):
        draw_figure(
            image,
            center,
            DOOR_SCALE * SMOOTHING,
            arms,
            tint,
            profile=profile,
            grow=grow,
        )
    return pygame.transform.smoothscale(image, DOOR_SIZE).convert_alpha()


def create_card(arms: Arms, profile: bool, color, size: int) -> pygame.Surface:
    """Small picture of the next pose"""
    big = size * 2
    image = pygame.Surface((big, big), pygame.SRCALPHA)
    pygame.draw.rect(image, DARK, (0, 0, big, big), border_radius=big // 8)
    inside = pygame.Rect(0, 0, big, big).inflate(-big // 14, -big // 14)
    pygame.draw.rect(image, color, inside, border_radius=big // 10)
    center = big / 2, big * 0.42
    for grow, tint in ((6, DARK), (0, (255, 250, 226))):
        draw_figure(image, center, big / 350, arms, tint, profile=profile, grow=grow)
    return pygame.transform.smoothscale(image, (size, size)).convert_alpha()


FUR, LIGHT_FUR = (176, 116, 70), (226, 178, 126)
CAP, JACKET = (52, 84, 170), (66, 108, 200)


def create_bear(profile: bool) -> pygame.Surface:
    """Driver of the train, without the arms. Same scale as the figures.

    The point between the shoulders is at the center of the image.
    """
    canvas = Canvas(190, 290)
    if profile:
        canvas.ellipse(4, 66, 84, 150, JACKET)
        canvas.ellipse(-12, -98, 26, 26, FUR)
        canvas.ellipse(0, -58, 84, 78, FUR)
        canvas.ellipse(40, -46, 42, 30, LIGHT_FUR)
        canvas.ellipse(58, -54, 15, 12, DARK, outlined=False)
        canvas.ellipse(20, -66, 9, 12, DARK, outlined=False)
        canvas.box(0, -96, 76, 26, CAP, 10)
        canvas.box(36, -84, 42, 10, DARK, 5, outlined=False)
        canvas.ellipse(4, 40, 30, 84, CAP)  # Arm along the body
        canvas.ellipse(4, 82, 26, 26, FUR)
        return canvas.get()
    canvas.ellipse(0, 62, 112, 154, JACKET)
    canvas.box(0, 60, 62, 9, CAP, 4, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 34, -90, 30, 30, FUR)
    canvas.ellipse(0, -56, 92, 80, FUR)
    canvas.box(0, -88, 80, 30, CAP, 12)
    canvas.box(0, -76, 84, 9, (255, 206, 70), 4, outlined=False)
    return canvas.get()


def create_engine() -> pygame.Surface:
    """Small locomotive, seen from behind. The wheels touch the bottom of the image"""
    canvas = Canvas(330, 260)
    red, dark_red, gold = (228, 62, 66), (170, 38, 54), (255, 206, 70)
    canvas.box(112, -62, 34, 90, (64, 66, 92), 6)  # Chimney
    canvas.box(112, -106, 52, 18, gold, 6)
    for side in (-1, 1):
        canvas.box(side * 92, 94, 34, 58, (64, 66, 92), 10)
        canvas.box(side * 92, 94, 12, 34, (130, 134, 160), 5, outlined=False)
    canvas.box(0, 86, 150, 24, (64, 66, 92), 6)
    canvas.box(0, 22, 264, 112, red, 18)
    canvas.box(0, 58, 252, 30, dark_red, 12, outlined=False)
    canvas.box(0, -28, 284, 20, gold, 9)
    for side in (-1, 1):
        canvas.ellipse(side * 96, 18, 38, 38, gold)
        canvas.ellipse(side * 96, 18, 22, 22, (255, 244, 190), outlined=False)
    points = []
    for step in range(10):
        length = 34 if step % 2 == 0 else 15
        point = pygame.Vector2(0, -length).rotate(step * 36)
        points.append((point.x, point.y + 20))
    canvas.polygon(points, gold)
    return canvas.get()


def create_sheep() -> pygame.Surface:
    canvas = Canvas(190, 150)
    for x in (-36, -14, 22, 42):
        canvas.box(x, 50, 11, 36, DARK, 4)
    wool = (255, 252, 244)
    puffs = ((-48, 6), (-28, -18), (4, -26), (34, -16), (50, 8), (26, 24), (-20, 24))
    for outlined in (True, False):
        for x, y in puffs:
            canvas.ellipse(x, y, 48, 46, wool, outlined=outlined)
    canvas.ellipse(0, 4, 90, 50, wool, outlined=False)
    canvas.ellipse(-64, -10, 38, 46, (84, 76, 104))
    canvas.ellipse(-46, -24, 24, 12, (84, 76, 104), -25)
    canvas.ellipse(-62, -32, 34, 22, wool)
    for x in (-72, -58):
        canvas.ellipse(x, -12, 9, 11, (255, 255, 255), outlined=False)
        canvas.ellipse(x - 1, -11, 4, 6, DARK, outlined=False)
    return canvas.get()


def create_house() -> pygame.Surface:
    canvas = Canvas(300, 290)
    canvas.box(66, -92, 32, 70, (190, 100, 84), 3)
    canvas.box(0, 60, 210, 150, (255, 240, 212), 6)
    canvas.polygon([(-132, -12), (0, -122), (132, -12)], (232, 96, 78))
    canvas.box(-44, 86, 54, 96, (120, 84, 60), 8)
    canvas.ellipse(-28, 88, 8, 8, (255, 206, 70), outlined=False)
    canvas.box(48, 54, 62, 58, (140, 206, 240), 6)
    canvas.line((48, 26), (48, 82), DARK, 4)
    canvas.line((18, 54), (78, 54), DARK, 4)
    canvas.box(48, 92, 74, 14, (255, 130, 150), 6)
    return canvas.get()

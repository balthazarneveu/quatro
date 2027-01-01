"""Small animated pictures showing what to do, for the children who can't read yet."""

import math
from functools import lru_cache

import pygame

from quatro.graphics.animation.train_sprites import draw_figure, draw_limb

WHERE = "where"  # Come in front of the camera
SHOW_HANDS = "show_hands"
STAND_STRAIGHT = "stand_straight"
LEAN = "lean"
HOLD_HANDLEBARS = "hold_handlebars"
TURN_HANDLEBARS = "turn_handlebars"
TWO_PLAYERS = "two_players"  # Somebody else can join by raising a hand
TIME_OUT = "time_out"

SIZE = 300  # Of the drawings, in pixels
SMOOTHING = 2
DURATION = 2.4  # seconds
NUM_FRAMES = 48
PANEL, BORDER = (52, 62, 128), (255, 255, 255)
BODY, FRIEND = (255, 250, 226), (255, 196, 110)
HANDS, ACCENT, DARK = (255, 214, 70), (110, 230, 120), (40, 34, 70)
DEFAULT_Y = 0.8  # Relative to the height of the screen


def _ease(ratio: float) -> float:
    ratio = min(max(ratio, 0.0), 1.0)
    return ratio * ratio * (3 - 2 * ratio)


def _arms(left: float, right: float, left_fore=None, right_fore=None) -> list:
    """Angles: 0 = down, 90 = outside, 180 = up"""
    arms = []
    for sign, upper, fore in ((-1, left, left_fore), (1, right, right_fore)):
        angles = upper, upper if fore is None else fore
        arms.append([pygame.Vector2(0, 1).rotate(-sign * angle) for angle in angles])
    return arms


class _Drawing:
    """Coordinates from 0 to SIZE"""

    def __init__(self):
        side = SIZE * SMOOTHING
        self.image = pygame.Surface((side, side), pygame.SRCALPHA)
        rect = self.image.get_rect()
        pygame.draw.rect(self.image, DARK, rect, border_radius=side // 6)
        rect = rect.inflate(-side // 40, -side // 40)
        pygame.draw.rect(self.image, BORDER, rect, border_radius=side // 7)
        rect = rect.inflate(-side // 20, -side // 20)
        pygame.draw.rect(self.image, PANEL, rect, border_radius=side // 8)

    def figure(self, x, y, arms, color=BODY, scale=0.78) -> None:
        center = x * SMOOTHING, y * SMOOTHING
        draw_figure(self.image, center, scale * SMOOTHING, arms, color)

    def circle(self, x, y, radius, color) -> None:
        center = x * SMOOTHING, y * SMOOTHING
        pygame.draw.circle(self.image, color, center, radius * SMOOTHING)

    def line(self, points, color, width) -> None:
        points = [pygame.Vector2(point) * SMOOTHING for point in points]
        draw_limb(self.image, points, color, width * SMOOTHING)

    def arrow(self, side: int, color) -> None:
        """On the left (-1) or on the right (1)"""
        x = SIZE / 2 + side * 112
        points = [(x - side * 12, 116), (x + side * 12, 140), (x - side * 12, 164)]
        self.line(points, color, 12)

    def get(self) -> pygame.Surface:
        return self.image


def _hand_position(arms, side, x, y, scale=0.78):
    shoulder = pygame.Vector2((1 if side else -1) * 32, 6)
    return (x, y) + (shoulder + arms[side][0] * 52 + arms[side][1] * 50) * scale


def _draw_where(drawing: _Drawing, phase: float) -> None:
    """Somebody walks to the middle of the picture"""
    ratio = _ease(phase / 0.6)
    there = phase > 0.6
    color = ACCENT if there else BORDER
    for x in (-1, 1):  # Viewfinder
        for y in (-1, 1):
            corner = pygame.Vector2(150 + x * 84, 150 + y * 108)
            points = [corner - (x * 30, 0), corner, corner - (0, y * 30)]
            drawing.line(points, color, 9)
    swing = 0 if there else 16 * math.sin(phase * 40)
    step = 0 if there else 5 * abs(math.sin(phase * 30))
    arms = _arms(20 + swing, 20 - swing)
    drawing.figure(76 + 74 * ratio, 122 - step, arms, scale=0.66)


def _draw_show_hands(drawing: _Drawing, phase: float) -> None:
    up = _ease(0.5 - 0.75 * math.cos(2 * math.pi * phase))
    arms = _arms(20 + 125 * up, 20 + 125 * up)
    drawing.figure(150, 128, arms)
    for side in (0, 1):
        x, y = _hand_position(arms, side, 150, 128)
        drawing.circle(x, y, 21 + 4 * up, HANDS)


def _draw_stand_straight(drawing: _Drawing, phase: float) -> None:
    drawing.figure(150, 128, _arms(14, 14))
    light = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
    color = [int(p + (a - p) * light) for p, a in zip(PANEL, ACCENT)]
    for x in (54, 246):  # Vertical, like the body
        drawing.line([(x, 76), (x, 232)], color, 11)


def _draw_lean(drawing: _Drawing, phase: float) -> None:
    swing = math.sin(2 * math.pi * phase)
    side = SIZE * SMOOTHING
    layer = pygame.Surface((side, side), pygame.SRCALPHA)
    draw_figure(layer, (side / 2, side * 0.43), 0.76 * SMOOTHING, _arms(22, 22), BODY)
    # Around the feet
    feet = pygame.Vector2(0, 0.38 * side)
    layer = pygame.transform.rotozoom(layer, -20 * swing, 1.0)
    center = (side / 2, side / 2) + feet - feet.rotate(20 * swing)
    drawing.image.blit(layer, layer.get_rect(center=center))
    if abs(swing) > 0.4:
        drawing.arrow(1 if swing > 0 else -1, ACCENT)


def _draw_handlebars(drawing: _Drawing, tilt: float) -> None:
    """Both hands on the handlebars, in front of the body"""
    drawing.figure(150, 116, _arms(-16, -16))  # Arms hidden by the body
    middle = pygame.Vector2(150, 168)
    half = pygame.Vector2(76, 0).rotate(tilt)
    for side in (-1, 1):
        shoulder = pygame.Vector2(150 + side * 30, 122)
        hand = middle + side * half
        elbow = (shoulder + hand) / 2 + (side * 16, 10)
        drawing.line([shoulder, elbow, hand], DARK, 27)
        drawing.line([shoulder, elbow, hand], BODY, 20)
    drawing.line([middle - half * 1.2, middle + half * 1.2], DARK, 20)
    drawing.line([middle - half * 1.2, middle + half * 1.2], (226, 72, 72), 12)
    for side in (-1, 1):
        drawing.circle(*(middle + side * half), 19, DARK)
        drawing.circle(*(middle + side * half), 15, HANDS)


def _draw_hold_handlebars(drawing: _Drawing, phase: float) -> None:
    _draw_handlebars(drawing, 0)


def _draw_turn_handlebars(drawing: _Drawing, phase: float) -> None:
    swing = math.sin(2 * math.pi * phase)
    _draw_handlebars(drawing, 32 * swing)
    if abs(swing) > 0.4:
        drawing.arrow(1 if swing > 0 else -1, ACCENT)


def _draw_two_players(drawing: _Drawing, phase: float) -> None:
    ratio = _ease(phase / 0.35)
    up = 150 * _ease((phase - 0.35) / 0.2)
    drawing.figure(100, 138, _arms(20, 20), scale=0.6)
    arms = _arms(20, 20 + up)
    x = 250 - 48 * ratio
    drawing.figure(x, 138, arms, FRIEND, scale=0.6)
    if up > 75:
        drawing.circle(*_hand_position(arms, 1, x, 138, 0.6), 17, HANDS)


def _draw_time_out(drawing: _Drawing, phase: float) -> None:
    """Alarm clock"""
    shake = 5 * math.sin(phase * 90) if phase < 0.5 else 0
    x, y = 150 + shake, 156
    for side in (-1, 1):
        drawing.line([(x + side * 52, y + 62), (x + side * 70, y + 88)], DARK, 16)
        drawing.circle(x + side * 56, y - 74, 29, DARK)
        drawing.circle(x + side * 56, y - 74, 23, HANDS)
    drawing.circle(x, y, 88, DARK)
    drawing.circle(x, y, 80, (236, 84, 78))
    drawing.circle(x, y, 62, BODY)
    drawing.line([(x, y - 42), (x, y), (x - 26, y - 20)], DARK, 9)


_DRAWINGS = {
    WHERE: _draw_where,
    SHOW_HANDS: _draw_show_hands,
    STAND_STRAIGHT: _draw_stand_straight,
    LEAN: _draw_lean,
    HOLD_HANDLEBARS: _draw_hold_handlebars,
    TURN_HANDLEBARS: _draw_turn_handlebars,
    TWO_PLAYERS: _draw_two_players,
    TIME_OUT: _draw_time_out,
}


@lru_cache(maxsize=3 * NUM_FRAMES)
def create_pictogram(name: str, frame: int, size: int) -> pygame.Surface:
    drawing = _Drawing()
    _DRAWINGS[name](drawing, frame / NUM_FRAMES)
    image = pygame.transform.smoothscale(drawing.get(), (size, size)).convert_alpha()
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def draw_pictogram(
    screen: pygame.Surface, name: str, y: float = DEFAULT_Y, scale: float = 1.0
) -> None:
    """Centered horizontally. y is relative to the height of the screen."""
    width, height = screen.get_size()
    frame = int(pygame.time.get_ticks() / 1000 / DURATION * NUM_FRAMES) % NUM_FRAMES
    size = max(8, round(SIZE * scale * height / 1280))
    image = create_pictogram(name, frame, size)
    screen.blit(image, image.get_rect(center=(width / 2, y * height)))

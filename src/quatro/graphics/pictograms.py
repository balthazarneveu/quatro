"""Small animated pictures showing what to do, for the children who can't read yet."""

import math
from functools import lru_cache, partial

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
MOVE_SIDE = "move_side"  # Step to the left and to the right
FLAP = "flap"  # Like wings
ARMS_UP = "arms_up"
CROUCH_JUMP = "crouch_jump"
CROUCH = "crouch"
SWIM = "swim"
PLANE = "plane"  # Straight arms on the sides, to turn
STATUE = "statue"  # Dance, then freeze
RUN = "run"  # On the spot
LEFT_RIGHT = "left_right"  # Raise one arm, then the other one
DIVE = "dive"  # Bend the back forward, arms along the body
TOUCH = "touch"  # Move the hands over the things
# To choose: one arm on the left of the picture, one on the right, or both
RAISE_LEFT, RAISE_RIGHT, RAISE_BOTH = "raise_left", "raise_right", "raise_both"
STEP_BACK = "step_back"  # Too close to the camera
WINDMILL = "windmill"  # Large circles with straight arms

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


@lru_cache(maxsize=1)
def _create_panel() -> pygame.Surface:
    side = SIZE * SMOOTHING
    image = pygame.Surface((side, side), pygame.SRCALPHA)
    rect = image.get_rect()
    pygame.draw.rect(image, DARK, rect, border_radius=side // 6)
    rect = rect.inflate(-side // 40, -side // 40)
    pygame.draw.rect(image, BORDER, rect, border_radius=side // 7)
    rect = rect.inflate(-side // 20, -side // 20)
    pygame.draw.rect(image, PANEL, rect, border_radius=side // 8)
    return image


class _Drawing:
    """Coordinates from 0 to SIZE"""

    def __init__(self):
        self.image = _create_panel().copy()

    def figure(self, x, y, arms, color=BODY, scale=0.78, lifted=None) -> None:
        center = x * SMOOTHING, y * SMOOTHING
        size = scale * SMOOTHING
        draw_figure(self.image, center, size, arms, color, lifted=lifted)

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
    layer = pygame.Surface((side // 2, side), pygame.SRCALPHA)
    draw_figure(layer, (side / 4, side * 0.43), 0.76 * SMOOTHING, _arms(22, 22), BODY)
    # Around the feet
    feet = pygame.Vector2(0, 0.38 * side)
    # Without smoothing: much faster, and the picture is reduced afterwards
    layer = pygame.transform.rotate(layer, -20 * swing)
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


def _draw_move_side(drawing: _Drawing, phase: float) -> None:
    swing = math.sin(2 * math.pi * phase)
    speed = math.cos(2 * math.pi * phase)
    step = 6 * abs(math.sin(phase * 40)) * min(1.0, 2 * abs(speed))
    drawing.figure(150 + 62 * swing, 138 - step, _arms(24, 24), scale=0.66)
    if abs(speed) > 0.3:
        side = 1 if speed > 0 else -1
        x = 150 + side * 62
        drawing.line([(x - side * 52, 272), (x + side * 24, 272)], ACCENT, 11)
        points = [(x + side * 6, 256), (x + side * 26, 272), (x + side * 6, 288)]
        drawing.line(points, ACCENT, 11)


def _draw_arms(drawing: _Drawing, angle: float, y=128.0, fore=None, scale=0.78):
    arms = _arms(angle, angle, fore, fore)
    drawing.figure(150, y, arms, scale=scale)
    for side in (0, 1):
        drawing.circle(*_hand_position(arms, side, 150, y, scale), 19, HANDS)


def _draw_flap(drawing: _Drawing, phase: float) -> None:
    """Two flaps: the body goes up when the arms go down"""
    swing = math.cos(4 * math.pi * phase)
    _draw_arms(drawing, 92 + 52 * swing, 128 + 9 * swing, 92 + 66 * swing)


def _draw_arms_up(drawing: _Drawing, phase: float) -> None:
    up = _ease(0.5 - 0.9 * math.cos(2 * math.pi * phase))
    _draw_arms(drawing, 18 + 150 * up)
    if up > 0.5:
        for side in (-1, 1):
            x = 150 + side * 96
            drawing.line([(x - 15, 84), (x, 66), (x + 15, 84)], ACCENT, 11)
            drawing.line([(x, 68), (x, 112)], ACCENT, 11)


def _draw_legs_moving(drawing: _Drawing, height: float, angle: float) -> None:
    """Knees bent when the height is negative, feet off the ground when it is positive"""
    ground = 262.0
    hips = 190.0 - height
    feet = ground - max(height, 0.0)
    knee = 14 + 0.75 * max(-height, 0.0)
    arms = _arms(angle, angle)
    shoulders = hips - 62
    for side in (-1, 1):
        points = [
            (150 + side * 11, hips),
            (150 + side * knee, (hips + feet) / 2),
            (150 + side * (13 + 0.25 * max(-height, 0.0)), feet),
        ]
        drawing.line(points, BODY, 21)
    drawing.line([(150, shoulders + 12), (150, hips)], BODY, 52)
    drawing.line([(150, shoulders), (150, shoulders - 30)], BODY, 17)
    drawing.circle(150, shoulders - 45, 25, BODY)
    for side, sign in enumerate((-1, 1)):
        shoulder = pygame.Vector2(150 + sign * 24, shoulders + 6)
        hand = shoulder + arms[side][0] * 74
        drawing.line([shoulder, hand], BODY, 17)
        drawing.circle(*hand, 15, HANDS)
    drawing.line([(84, 277), (216, 277)], ACCENT, 7)


def _draw_crouch_jump(drawing: _Drawing, phase: float) -> None:
    if phase < 0.5:
        height = -34 * _ease(phase / 0.25)
    else:
        height = -34 + 86 * math.sin(math.pi * min((phase - 0.5) / 0.4, 1.0))
        height = max(height, 0.0) if phase > 0.8 else height
    _draw_legs_moving(drawing, height, 30 + max(height, 0) * 1.6)


def _draw_crouch(drawing: _Drawing, phase: float) -> None:
    down = _ease(0.5 - 0.9 * math.cos(2 * math.pi * phase))
    _draw_legs_moving(drawing, -36 * down, 28)


def _draw_swim(drawing: _Drawing, phase: float) -> None:
    """Breaststroke: hands together in front of the head, then wide circles"""
    turn = 2 * phase % 1.0
    if turn < 0.55:
        upper = 172 - 122 * _ease(turn / 0.55)
        fore = upper
    else:
        ratio = _ease((turn - 0.55) / 0.45)
        upper = 50 + 122 * ratio
        fore = 50 + 122 * ratio + 75 * math.sin(math.pi * ratio)
    _draw_arms(drawing, upper, 132, fore)
    for side in (-1, 1):  # Waves
        points = [
            (150 + side * (62 + 11 * i), 246 + 7 * math.sin(i * 1.6 + phase * 12))
            for i in range(6)
        ]
        drawing.line(points, (120, 200, 255), 8)


def _draw_touch(drawing: _Drawing, phase: float) -> None:
    """One hand reaches a star, then the other one"""
    for side in (0, 1):
        ratio = math.sin(2 * math.pi * phase) * (1 if side else -1)
        center = pygame.Vector2(244 if side else 56, 84)
        size = 31 if ratio > 0.75 else 21
        points = [
            center + pygame.Vector2(0, -size * (0.45 if k % 2 else 1)).rotate(36 * k)
            for k in range(10)
        ]
        points = [point * SMOOTHING for point in points]
        pygame.draw.polygon(drawing.image, HANDS if ratio > 0.75 else ACCENT, points)
    swing = math.sin(2 * math.pi * phase)
    arms = _arms(24 + 98 * _ease(-swing * 1.3), 24 + 98 * _ease(swing * 1.3))
    drawing.figure(150, 138, arms)
    for side in (0, 1):
        drawing.circle(*_hand_position(arms, side, 150, 138), 18, HANDS)


def _draw_plane(drawing: _Drawing, phase: float) -> None:
    bank = 24 * math.sin(2 * math.pi * phase)
    drawing_arms = _arms(90 + bank, 90 - bank)
    drawing.figure(150, 122, drawing_arms)
    for side in (0, 1):
        drawing.circle(*_hand_position(drawing_arms, side, 150, 122), 18, HANDS)


def _draw_dive(drawing: _Drawing, phase: float) -> None:
    """Seen from the side: standing with open arms, then bent forward"""
    down = _ease(0.5 - 0.95 * math.cos(2 * math.pi * phase))
    hips = pygame.Vector2(136 - 18 * down, 184 + 10 * down)
    back = pygame.Vector2(0, -1).rotate(78 * down)
    shoulders = hips + 66 * back
    knee = 14 * down
    for foot in (-9, 9):
        legs = [hips, (136 + foot + knee, 226), (136 + foot, 264)]
        drawing.line(legs, BODY, 21)
    drawing.line([hips, shoulders], BODY, 46)
    head = shoulders + 44 * back
    drawing.circle(*head, 26, BODY)
    hand = shoulders + 78 * pygame.Vector2(0, -1).rotate(84 + 176 * down)
    drawing.line([shoulders, hand], DARK, 24)
    drawing.line([shoulders, hand], BODY, 17)
    drawing.circle(*hand, 16, HANDS)
    drawing.line([(84, 277), (196, 277)], ACCENT, 7)
    if down > 0.5:
        drawing.line([(246, 84), (246, 150)], ACCENT, 11)
        drawing.line([(230, 134), (246, 152), (262, 134)], ACCENT, 11)


def _draw_statue(drawing: _Drawing, phase: float) -> None:
    """Runs with the music, then does not move at all, on one leg"""
    dancing = phase < 0.55
    time = phase if dancing else 0.0
    swing = math.sin(2 * math.pi * time / 0.275)
    left, right = 62 + 45 * swing, 62 - 45 * swing
    if not dancing:
        left, right = 150, 60
    arms = _arms(left, right)
    lifted = int(swing > 0) if dancing else 1
    drawing.figure(150, 130, arms, lifted=lifted)
    for side in (0, 1):
        color = HANDS if dancing else (150, 220, 255)
        drawing.circle(*_hand_position(arms, side, 150, 130), 18, color)
    if dancing:  # Notes
        for x, y in ((52, 226 - 10 * swing), (238, 222 + 10 * swing)):
            drawing.circle(x, y, 11, ACCENT)
            drawing.line([(x + 9, y), (x + 9, y - 40), (x + 24, y - 30)], ACCENT, 6)
    else:  # Pause
        for x in (222, 246):
            drawing.line([(x, 196), (x, 236)], (255, 110, 110), 13)


def _draw_run(drawing: _Drawing, phase: float) -> None:
    """On the spot: one knee, then the other one"""
    swing = math.sin(2 * math.pi * phase * 4)
    arms = _arms(50 + 30 * swing, 50 - 30 * swing)
    y = 124 - 12 * abs(swing)
    drawing.figure(150, y, arms, lifted=int(swing > 0))
    for side in (0, 1):
        drawing.circle(*_hand_position(arms, side, 150, y), 18, HANDS)
    drawing.line([(96, 274), (204, 274)], ACCENT, 9)  # Ground


def _draw_left_right(drawing: _Drawing, phase: float) -> None:
    swing = math.sin(2 * math.pi * phase)
    arms = _arms(20 + 145 * _ease(-swing * 1.6), 20 + 145 * _ease(swing * 1.6))
    drawing.figure(150, 138, arms)
    for side in (0, 1):
        up = (swing if side else -swing) > 0.3
        color = ((255, 110, 150), (90, 200, 255))[side] if up else HANDS
        size = 24 if up else 18
        drawing.circle(*_hand_position(arms, side, 150, 138), size, color)


def _draw_windmill(drawing: _Drawing, phase: float) -> None:
    angle = 360 * (2 * phase % 1.0)
    arms = _arms(angle, angle)
    drawing.figure(150, 132, arms)
    for side, sign in enumerate((-1, 1)):
        hand = pygame.Vector2(_hand_position(arms, side, 150, 132))
        shoulder = pygame.Vector2(150 + sign * 25, 137)
        for step in range(1, 6):  # Trace of the hand
            point = shoulder + (hand - shoulder).rotate(sign * 17 * step)
            drawing.circle(*point, 11 - 1.6 * step, ACCENT)
        drawing.circle(*hand, 19, HANDS)


def _draw_raise(drawing: _Drawing, phase: float, sides) -> None:
    up = 145 * _ease(1.1 - 1.3 * math.cos(2 * math.pi * phase))
    arms = _arms(*[18 + up * (side in sides) for side in (0, 1)])
    drawing.figure(150, 146, arms, scale=0.84)
    for side in sides:
        x, y = _hand_position(arms, side, 150, 146, 0.84)
        drawing.circle(x, y, 27, HANDS)


def _draw_step_back(drawing: _Drawing, phase: float) -> None:
    """Too large for the viewfinder, then just right"""
    ratio = _ease(phase / 0.6)
    there = phase > 0.6
    step = 0 if there else 5 * abs(math.sin(phase * 30))
    drawing.figure(
        150, 150 - 20 * ratio - step, _arms(28, 28), scale=1.25 - 0.65 * ratio
    )
    for x in (-1, 1):
        for y in (-1, 1):
            corner = pygame.Vector2(150 + x * 92, 150 + y * 108)
            points = [corner - (x * 30, 0), corner, corner - (0, y * 30)]
            drawing.line(points, ACCENT if there else BORDER, 9)


_DRAWINGS = {
    WINDMILL: _draw_windmill,
    RAISE_LEFT: partial(_draw_raise, sides=(0,)),
    RAISE_RIGHT: partial(_draw_raise, sides=(1,)),
    RAISE_BOTH: partial(_draw_raise, sides=(0, 1)),
    STEP_BACK: _draw_step_back,
    PLANE: _draw_plane,
    DIVE: _draw_dive,
    STATUE: _draw_statue,
    RUN: _draw_run,
    LEFT_RIGHT: _draw_left_right,
    MOVE_SIDE: _draw_move_side,
    FLAP: _draw_flap,
    ARMS_UP: _draw_arms_up,
    CROUCH_JUMP: _draw_crouch_jump,
    CROUCH: _draw_crouch,
    SWIM: _draw_swim,
    TOUCH: _draw_touch,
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

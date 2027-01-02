"""Images of the Australian bush: the koala, those who overtake it, and the landscape."""

import math
import random
from functools import partial
from typing import List, Sequence

import cv2
import numpy as np
import pygame

from quatro.graphics.animation.race_sprites import OUTLINE, WHITE, stroke
from quatro.graphics.animation.unicorn_sprites import (
    create_soft_canvas,
    mix,
    smooth_curve,
)
from quatro.graphics.canvas import Canvas
from quatro.graphics.flight_view import run_together

Color = Sequence[int]
FUR, FUR_LIGHT, FUR_DARK = (154, 160, 180), (206, 210, 224), (112, 116, 142)
CREAM, NOSE = (248, 244, 240), (58, 50, 70)
PINK, MOUTH, TONGUE = (255, 170, 170), (150, 56, 76), (255, 132, 142)
LEAF, LEAF_LIGHT = (104, 158, 128), (176, 208, 172)
# Mouths
CALM, SMILE, YAWN, SHOUT, WOW = range(5)

# Koala


def fluff(x, y, width, height, count, size=0.13, turn=0.0) -> List[tuple]:
    """Round shape with tufts all around"""
    points = []
    for index in range(2 * count):
        angle = math.pi * index / count + turn
        radius = 1 + size * (index % 2)
        points.append(
            (
                x + 0.5 * width * radius * math.cos(angle),
                y + 0.5 * height * radius * math.sin(angle),
            )
        )
    return points


def _draw_eye(canvas, x, y, size, opening: float, look: float) -> None:
    """opening: 0 = closed, 1 = wide open"""
    if opening <= 0.1:
        curve = [(x - 13 * size, y), (x, y + 9 * size), (x + 13 * size, y)]
        curve = smooth_curve(curve, 5)
        for start, end in zip(curve, curve[1:]):
            canvas.line(start, end, OUTLINE, 5 * size)
        return
    big = 24 * size * (1.35 if opening > 1 else 1)
    if opening > 1:  # Astonished
        canvas.ellipse(x, y, 1.5 * big, 1.6 * big, WHITE)
    canvas.ellipse(x + look, y, big, 1.15 * big, NOSE, outlined=False)
    canvas.ellipse(
        x + look + 0.16 * big, y - 0.25 * big, 0.36 * big, 0.4 * big, WHITE, 0, False
    )
    if opening < 0.8:  # Heavy eyelid
        height = (1 - opening) * 1.5 * big
        canvas.ellipse(x, y - 0.62 * big, 1.5 * big, height, FUR, 0, False)
        line_y = y - 0.62 * big + height / 2
        canvas.line(
            (x - 0.62 * big, line_y), (x + 0.62 * big, line_y), OUTLINE, 4 * size
        )


def _draw_mouth(canvas, x, y, s, mouth: int) -> None:
    if mouth in (CALM, SMILE):
        up = 8 if mouth == SMILE else 3
        for side in (-1, 1):
            points = [(x, y), (x + side * 11 * s, y + up * s), (x + side * 23 * s, y)]
            curve = smooth_curve(points, 5)
            for start, end in zip(curve, curve[1:]):
                canvas.line(start, end, OUTLINE, 4 * s)
        return
    width, height = {YAWN: (54, 62), SHOUT: (64, 40), WOW: (30, 38)}[mouth]
    canvas.ellipse(x, y + 0.36 * height * s, width * s, height * s, MOUTH)
    canvas.ellipse(
        x, y + 0.58 * height * s, 0.62 * width * s, 0.4 * height * s, TONGUE, 0, False
    )


def draw_koala_head(
    canvas: Canvas, x, y, s=1.0, eyes=(1.0, 1.0), mouth=CALM, wind=0.0, look=0.0
) -> None:
    """Around 300 pixels wide, with the ears. wind: 0 to 1, ears blown behind"""
    for side in (-1, 1):
        ear_x, ear_y = x + side * (92 + 22 * wind) * s, y - (54 + 10 * wind) * s
        width, height = (106 + 16 * wind) * s, (104 - 54 * wind) * s
        turn = 0.3 * side
        canvas.polygon(fluff(ear_x, ear_y, width, height, 15, 0.14, turn), FUR)
        ear_x += side * 7 * s
        tufts = fluff(ear_x, ear_y + 7 * s, 0.68 * width, 0.66 * height, 11, 0.3, turn)
        canvas.polygon(tufts, mix(FUR_LIGHT, PINK, 0.3), False)
        canvas.ellipse(
            ear_x - side * 8 * s, ear_y + 11 * s, 40 * s, 0.36 * height, PINK, 0, False
        )
        canvas.polygon(
            fluff(
                ear_x + side * 9 * s, ear_y + 12 * s, 0.5 * width, 0.4 * height, 9, 0.5
            ),
            CREAM,
            False,
        )
    canvas.polygon(fluff(x, y + 4 * s, 200 * s, 168 * s, 24, 0.05), FUR)
    canvas.ellipse(
        x - 12 * s, y - 46 * s, 118 * s, 44 * s, mix(FUR, FUR_LIGHT, 0.5), 4, False
    )
    for dx in (-14, 0, 14):  # Hair
        canvas.polygon(
            [
                (x + (dx - 9) * s, y - 72 * s),
                (x + 1.5 * dx * s, y - (98 - abs(dx) * 0.7) * s),
                (x + (dx + 9) * s, y - 72 * s),
            ],
            mix(FUR, FUR_LIGHT, 0.35),
            False,
        )
    for side in (-1, 1):
        cheek = x + side * 57 * s, y + 42 * s
        canvas.polygon(fluff(*cheek, 78 * s, 62 * s, 10, 0.13), FUR_LIGHT, False)
        canvas.ellipse(x + side * 66 * s, y + 30 * s, 36 * s, 22 * s, PINK, 0, False)
    canvas.ellipse(x, y + 62 * s, 96 * s, 52 * s, CREAM, outlined=False)
    _draw_mouth(canvas, x, y + 64 * s, s, mouth)
    for side, opening in zip((-1, 1), eyes):
        _draw_eye(canvas, x + side * 52 * s, y - 6 * s, s, opening, look * 7 * s)
    canvas.ellipse(x, y + 19 * s, 50 * s, 78 * s, NOSE)
    canvas.ellipse(x - 8 * s, y - 2 * s, 17 * s, 26 * s, (132, 122, 150), 14, False)
    canvas.ellipse(x - 10 * s, y - 7 * s, 8 * s, 10 * s, WHITE, 14, False)


def create_koala_head(width: int, eyes=(0.0, 0.0), mouth=CALM) -> pygame.Surface:
    """Alone. Its nose is at 56 % of the height of the image"""
    s = width / 330
    canvas = create_soft_canvas(width, int(270 * s), FUR, border=max(1, round(3.2 * s)))
    draw_koala_head(canvas, 0, 0, s, eyes, mouth)
    return canvas.get()


def draw_paw(canvas, x, y, size, color=FUR, claws=1) -> None:
    canvas.ellipse(x, y, size, 0.82 * size, color)
    for step in (-1, 0, 1):
        start = x + 0.26 * step * size, y + 0.14 * size * claws
        end = x + 0.3 * step * size, y + 0.42 * size * claws
        canvas.line(start, end, OUTLINE, 4)


HUG_SIZE = (520, 560)
HUG_TRUNK = 96  # Middle of the trunk, from the middle of the image


def create_hug(eyes, mouth=CALM, arm=0, look=0.0) -> pygame.Surface:
    """Holding the trunk, which is on the right. arm: 0, or 1 and 2 to scratch the head"""
    canvas = create_soft_canvas(*HUG_SIZE, FUR, border=3)
    canvas.polygon(fluff(-32, 116, 226, 268, 24, 0.045), FUR)
    canvas.ellipse(-4, 132, 150, 200, CREAM, outlined=False)
    canvas.ellipse(-92, 110, 40, 150, mix(FUR, FUR_DARK, 0.4), 6, False)
    for y, size in ((212, 62), (168, 0)):  # Leg around the trunk
        if size:
            points = smooth_curve(
                [(-50, y - 18), (40, y + 8), (HUG_TRUNK + 34, y - 26)]
            )
            stroke(canvas, points, FUR, size)
            draw_paw(canvas, HUG_TRUNK + 44, y - 32, 58, FUR_DARK)
    points = smooth_curve([(-10, 66), (56, 84), (HUG_TRUNK + 36, 58)])
    stroke(canvas, points, FUR, 50)
    draw_paw(canvas, HUG_TRUNK + 46, 54, 52, FUR_DARK)
    if not arm:
        points = smooth_curve([(-96, 62), (-20, 122), (HUG_TRUNK + 14, 112)])
        stroke(canvas, points, mix(FUR, FUR_LIGHT, 0.15), 50)
        draw_paw(canvas, HUG_TRUNK + 26, 110, 52, FUR_DARK)
    draw_koala_head(canvas, -34, -56, 1.0, eyes, mouth, 0.0, look)
    if arm:
        x = -148 + 8 * arm
        points = smooth_curve([(-102, 66), (-174, 24), (x, -58 - 26 * arm)])
        stroke(canvas, points, mix(FUR, FUR_LIGHT, 0.15), 48)
        draw_paw(canvas, x + 6, -66 - 26 * arm, 50, FUR_DARK, -1)
    return canvas.get()


SIT_SIZE = (420, 470)


def create_sit(eyes, mouth=CALM, arms_up=False) -> pygame.Surface:
    """On the ground, in front of us, the legs apart"""
    canvas = create_soft_canvas(*SIT_SIZE, FUR, border=3)
    canvas.polygon(fluff(0, 120, 236, 214, 24, 0.045), FUR)
    canvas.ellipse(0, 130, 154, 176, CREAM, outlined=False)
    for side in (-1, 1):
        stroke(canvas, [(side * 62, 170), (side * 122, 196)], FUR, 62)
        canvas.ellipse(side * 142, 186, 62, 76, FUR_DARK, -14 * side)
        canvas.ellipse(side * 143, 192, 32, 36, PINK, -14 * side, False)
        for dx in (-16, 0, 16):
            canvas.ellipse(side * 143 + dx, 164 + abs(dx) / 4, 13, 15, PINK, 0, False)
        hand = (side * 146, -6) if arms_up else (side * 74, 134)
        elbow = (side * 140, 70) if arms_up else (side * 112, 98)
        points = smooth_curve([(side * 84, 46), elbow, hand])
        stroke(canvas, points, mix(FUR, FUR_LIGHT, 0.15), 46)
        draw_paw(canvas, *hand, 48, FUR_DARK, -1 if arms_up else 1)
    draw_koala_head(canvas, 0, -72, 1.0, eyes, mouth)
    return canvas.get()


RUN_SIZE = (460, 470)
RUN_FEET = 440  # From the top of the image
PHASES = 8
SLEEPY, AWAKE, FAST, ROCKET, DOZING = range(5)


def create_runner(mood: int, phase: float) -> pygame.Surface:
    """Coming toward us"""
    shift = RUN_FEET - RUN_SIZE[1] / 2
    canvas = create_soft_canvas(*RUN_SIZE, FUR, border=3, offset=(0, shift))
    turn = 2 * math.pi * phase
    if mood == ROCKET:
        _draw_rocket(canvas, turn)
        return canvas.get()
    lift = {SLEEPY: 13, AWAKE: 24, FAST: 42, DOZING: 9}[mood]
    sway = {SLEEPY: 16, AWAKE: 8, FAST: 4, DOZING: 20}[mood] * math.sin(turn)
    bounce = {FAST: 17, AWAKE: 7}.get(mood, 2) * abs(math.sin(turn))
    for side in (-1, 1):  # Back legs, far from us
        up = lift * max(0.0, -side * math.sin(turn))
        points = [(side * 72, -110), (side * 102, -62 - up), (side * 96, -38 - up)]
        stroke(canvas, points, FUR_DARK, 58)
        draw_paw(canvas, side * 98, -34 - up, 64, mix(FUR_DARK, OUTLINE, 0.25))
    rump = -0.5 * sway
    canvas.polygon(fluff(rump, -158 - bounce, 226, 210, 24, 0.045), FUR_DARK)
    canvas.ellipse(rump, -160 - bounce, 196, 184, mix(FUR, FUR_DARK, 0.4), 0, False)
    for side in (-1, 1):
        up = lift * max(0.0, side * math.sin(turn))
        foot = side * 54 + 0.4 * sway, -20 - up
        stroke(canvas, [(side * 58, -112 - bounce), foot], FUR, 60)
        draw_paw(canvas, foot[0], foot[1] + 2, 72, mix(FUR, FUR_DARK, 0.5))
    canvas.ellipse(0, -116 - bounce, 122, 92, CREAM, outlined=False)
    eyes, mouth = {
        SLEEPY: ((0.42, 0.34), CALM),
        AWAKE: ((0.9, 0.9), CALM),
        FAST: ((1, 1), SMILE),
        DOZING: ((0, 0), CALM),
    }[mood]
    nod = {SLEEPY: 10 * math.cos(turn), DOZING: 22 + 7 * math.sin(turn)}.get(mood, 0)
    head_y = -228 - 1.25 * bounce + nod
    draw_koala_head(canvas, sway, head_y, 1.0, eyes, mouth, 0.25 * (mood == FAST))
    return canvas.get()


def _draw_rocket(canvas, turn: float) -> None:
    """On two legs, faster than everybody"""
    swing = math.sin(turn)
    bounce = 16 * abs(math.cos(turn))
    for side in (-1, 1):  # Arms thrown backward
        points = [
            (side * 70, -196),
            (side * 132, -182),
            (side * 168, -226 + 14 * swing),
        ]
        stroke(canvas, smooth_curve([(x, y - bounce) for x, y in points]), FUR, 44)
        draw_paw(canvas, side * 172, -236 + 14 * swing - bounce, 46, FUR_DARK, -1)
    for side in (-1, 1):
        up = max(0.0, side * swing)
        knee = side * (60 + 22 * up), -74 - 50 * up
        foot = side * (52 - 6 * up), -20 - 74 * up
        stroke(canvas, [(side * 42, -118 - bounce), knee, foot], FUR, 54)
        canvas.ellipse(*foot, 76, 50 + 26 * up, FUR_DARK)
        canvas.ellipse(foot[0], foot[1] + 4, 42, 22 + 16 * up, PINK, 0, False)
    canvas.polygon(fluff(0, -150 - bounce, 176, 166, 20, 0.06), FUR)
    canvas.ellipse(0, -142 - bounce, 116, 128, CREAM, outlined=False)
    scarf = [(-64, -216), (64, -216), (52, -190), (-52, -190)]
    head = -262 - bounce
    canvas.polygon([(x, y - bounce) for x, y in scarf], (240, 92, 84))
    draw_koala_head(canvas, 0, head, 0.98, (1.1, 1.1), SHOUT, 1.0)


def create_leap(mood: int) -> pygame.Surface:
    """A star in the sky"""
    shift = RUN_FEET - RUN_SIZE[1] / 2
    canvas = create_soft_canvas(*RUN_SIZE, FUR, border=3, offset=(0, shift))
    for side in (-1, 1):
        stroke(canvas, [(side * 50, -130), (side * 118, -62)], FUR, 58)
        canvas.ellipse(side * 130, -52, 64, 64, FUR_DARK)
        canvas.ellipse(side * 131, -50, 34, 32, PINK, 0, False)
        stroke(canvas, [(side * 66, -198), (side * 158, -254)], FUR, 46)
        draw_paw(canvas, side * 168, -262, 48, FUR_DARK, -1)
    canvas.polygon(fluff(0, -150, 190, 182, 20, 0.05), FUR)
    canvas.ellipse(0, -144, 122, 136, CREAM, outlined=False)
    eyes = (0.5, 0.5) if mood == SLEEPY else (1, 1)
    draw_koala_head(canvas, 0, -258, 1.0, eyes, SHOUT, 0.55)
    return canvas.get()


# Those who overtake the koala, then the contrary. All of them come toward us

RACER_SIZE = (380, 470)
RACER_FEET = 446
SNAIL, WOMBAT, ECHIDNA, KANGAROO, EMU, JEEP = range(6)
RACER_WIDTHS = (150, 250, 230, 330, 330, 480)  # On the screen, beside the koala
STEPS = 4
QUIET, ASTONISHED, ASLEEP = range(3)


def _face(canvas, x, y, gap, s, mood: int) -> None:
    for side in (-1, 1):
        if mood == ASLEEP:
            _draw_eye(canvas, x + side * gap, y, 0.8 * s, 0, 0)
            continue
        if mood == ASTONISHED:
            canvas.ellipse(x + side * gap, y, 34 * s, 38 * s, WHITE)
            canvas.ellipse(x + side * gap, y, 12 * s, 14 * s, NOSE, 0, False)
        else:
            canvas.ellipse(x + side * gap, y, 20 * s, 24 * s, NOSE, 0, False)
            canvas.ellipse(
                x + side * gap + 3 * s, y - 5 * s, 7 * s, 8 * s, WHITE, 0, False
            )


def _draw_snail(canvas, swing, mood) -> None:
    shell, light = (232, 132, 96), (255, 206, 140)
    canvas.ellipse(0, -18, 170, 44, (232, 206, 150))
    canvas.ellipse(12, -92, 176, 168, shell)
    for size, color in ((130, light), (96, shell), (60, light), (28, shell)):
        canvas.ellipse(18, -96, size, 0.94 * size, color, outlined=False)
    body = (246, 224, 170)
    stroke(canvas, [(-42, -26), (-50, -74)], body, 62)
    for side in (-1, 1):
        tip = -50 + side * (34 + 3 * swing), -158 - (20 if mood == ASTONISHED else 0)
        stroke(canvas, [(-50 + side * 14, -96), tip], body, 13)
        size = 48 if mood == ASTONISHED else 34
        canvas.ellipse(*tip, size, size, WHITE)
        canvas.ellipse(tip[0], tip[1] + 2, 15, 17, NOSE, 0, False)
    canvas.ellipse(-50, -62, 20, 24 if mood == ASTONISHED else 7, MOUTH, outlined=False)
    for side in (-1, 1):
        canvas.ellipse(-50 + side * 21, -70, 14, 9, PINK, 0, False)


def _draw_wombat(canvas, swing, mood) -> None:
    fur, light = (150, 108, 84), (190, 148, 116)
    for side in (-1, 1):
        for x, up in ((92, -swing), (56, swing)):
            stroke(
                canvas,
                [(side * x, -60), (side * x, -16 - 12 * max(0, side * up))],
                fur,
                52,
            )
    canvas.polygon(fluff(0, -128, 262, 186, 26, 0.04), fur)
    canvas.ellipse(0, -172, 190, 70, light, outlined=False)
    for side in (-1, 1):
        points = [(side * 48, -176), (side * 74, -222), (side * 88, -164)]
        canvas.polygon(smooth_curve(points, 4, True), fur)
    canvas.polygon(fluff(0, -126, 196, 142, 22, 0.05), mix(fur, light, 0.3))
    canvas.ellipse(0, -98, 112, 72, light, outlined=False)
    _face(canvas, 0, -142, 52, 1.0, mood)
    canvas.ellipse(0, -116, 62, 36, NOSE)
    canvas.ellipse(-10, -123, 20, 8, (130, 118, 146), 0, False)
    _draw_mouth(canvas, 0, -86, 0.8, WOW if mood == ASTONISHED else CALM)


def _draw_echidna(canvas, swing, mood) -> None:
    dark, light = (104, 76, 70), (255, 224, 160)
    for layer, (radius, color) in enumerate(((1.0, dark), (0.84, light), (0.66, dark))):
        spikes = []
        for index in range(37):
            angle = math.pi * (1.06 - 1.12 * index / 36)
            size = (
                radius
                * (152 if index % 2 else 112)
                * (1.16 if mood == ASTONISHED else 1)
            )
            spikes.append((size * math.cos(angle), -66 - size * math.sin(angle)))
        canvas.polygon(spikes, color, layer == 0)
    for side in (-1, 1):
        foot = side * 62, -16 - 12 * max(0, side * swing)
        canvas.ellipse(*foot, 66, 44, (150, 112, 92))
    canvas.ellipse(0, -72, 156, 120, (176, 132, 104))
    _face(canvas, 0, -94, 44, 0.9, mood)
    stroke(canvas, [(0, -66), (0, -30)], (196, 152, 120), 32)
    canvas.ellipse(0, -18, 34, 26, NOSE)
    for side in (-1, 1):
        canvas.ellipse(side * 52, -62, 28, 18, PINK, 0, False)


def _draw_kangaroo(canvas, swing, mood) -> None:
    fur, light = (214, 138, 92), (255, 222, 184)
    tail = smooth_curve([(20, -60), (96, -40), (150, -76 - 20 * swing)])
    stroke(canvas, tail, mix(fur, OUTLINE, 0.15), 34)
    for side in (-1, 1):
        canvas.ellipse(side * 74, -76, 92, 116, fur, -8 * side)
        canvas.ellipse(side * 72, -14, 62, 34, mix(fur, OUTLINE, 0.2))
    canvas.ellipse(0, -142, 148, 202, fur)
    canvas.ellipse(0, -126, 104, 156, light, outlined=False)
    # Somebody in the pocket
    canvas.ellipse(0, -126, 56, 50, mix(fur, WHITE, 0.15))
    for side in (-1, 1):
        canvas.ellipse(side * 19, -160, 17, 36, mix(fur, WHITE, 0.15), -14 * side)
    _face(canvas, 0, -130, 13, 0.5, mood)
    canvas.ellipse(0, -117, 15, 10, NOSE, 0, False)
    pocket = [(-54, -118), (0, -104), (54, -118), (44, -64), (0, -48), (-44, -64)]
    canvas.polygon(smooth_curve(pocket, 5, True), mix(light, fur, 0.3))
    for side in (-1, 1):
        points = [(side * 58, -208), (side * 92, -174), (side * 66, -146 - 10 * swing)]
        stroke(canvas, smooth_curve(points), fur, 27)
        canvas.ellipse(side * 62, -142 - 10 * swing, 32, 28, mix(fur, OUTLINE, 0.25))
    for side in (-1, 1):
        canvas.ellipse(side * 40, -368, 42, 108, fur, -16 * side)
        canvas.ellipse(side * 41, -364, 21, 76, PINK, -16 * side, False)
    canvas.ellipse(0, -284, 122, 112, fur)
    canvas.ellipse(0, -254, 78, 66, light, outlined=False)
    _face(canvas, 0, -298, 35, 1.0, mood)
    canvas.ellipse(0, -270, 36, 24, NOSE)
    _draw_mouth(canvas, 0, -248, 0.8, WOW if mood == ASTONISHED else SMILE)


def _draw_emu(canvas, swing, mood) -> None:
    dark, light = (112, 90, 92), (164, 136, 126)
    leg = (196, 160, 130)
    for side in (-1, 1):
        up = max(0.0, side * swing)
        points = [(side * 34, -130), (side * (46 + 14 * up), -74 - 20 * up)]
        points += [(side * 42, -14 - 46 * up)]
        stroke(canvas, points, leg, 15)
        for toe in (-16, 0, 16):
            start = points[-1]
            canvas.line(start, (start[0] + toe, start[1] + 13), OUTLINE, 9)
    for size, color in ((1.0, dark), (0.82, light), (0.62, dark)):
        canvas.polygon(
            fluff(0, -178, 226 * size, 150 * size, 19, 0.17), color, size == 1
        )
    neck = [(0, -200), (-7 * swing, -268), (5 * swing, -340)]
    stroke(canvas, smooth_curve(neck), (122, 176, 204), 32)
    x = 5 * swing
    for dx in (-26, -13, 0, 13, 26):
        canvas.line(
            (x + dx * 0.4, -378), (x + dx * 1.2, -424 + abs(dx) / 2), OUTLINE, 7
        )
    canvas.ellipse(x, -358, 86, 78, (136, 190, 214))
    _face(canvas, x, -366, 27, 1.05, mood)
    beak = [(x - 23, -348), (x + 23, -348), (x, -322)]
    canvas.polygon(beak, (255, 190, 90))
    if mood == ASTONISHED:
        lower = [(x - 17, -322), (x + 17, -322), (x, -296)]
        canvas.polygon(lower, (255, 160, 80))
        canvas.ellipse(x, -324, 26, 13, MOUTH, outlined=False)


def _draw_jeep(canvas, swing, mood) -> None:
    """With a wallaby who drives"""
    paint, dark = (92, 178, 160), (60, 58, 78)
    for side in (-1, 1):
        canvas.box(side * 120, -44, 48, 84, dark, 14)
    y = -96 + 3 * swing
    for side in (-1, 1):  # Windscreen
        canvas.line((side * 104, y - 40), (side * 92, y - 146), OUTLINE, 15)
    canvas.line((-98, y - 146), (98, y - 146), OUTLINE, 15)
    fur = (230, 176, 120)
    for side in (-1, 1):
        canvas.ellipse(side * 24, y - 178, 22, 62, fur, -12 * side)
    canvas.ellipse(0, y - 112, 92, 84, fur)
    canvas.ellipse(0, y - 92, 52, 42, CREAM, outlined=False)
    _face(canvas, 0, y - 122, 23, 0.9, mood)
    canvas.ellipse(0, y - 102, 22, 15, NOSE)
    _draw_mouth(canvas, 0, y - 88, 0.6, WOW if mood == ASTONISHED else SMILE)
    canvas.box(0, y - 2, 262, 92, paint, 24)
    canvas.box(0, y - 30, 226, 26, mix(paint, WHITE, 0.35), 10, False)
    for dx in (-34, -17, 0, 17, 34):
        canvas.box(dx, y + 12, 9, 40, dark, 4, False)
    for side in (-1, 1):
        canvas.ellipse(side * 84, y + 10, 50, 50, (255, 244, 190))
        canvas.ellipse(side * 84 - 7, y + 2, 15, 13, WHITE, 0, False)
    canvas.box(0, y + 46, 272, 22, (206, 200, 196), 9)


def create_racer(kind: int, step: int, mood: int = QUIET) -> pygame.Surface:
    shift = RACER_FEET - RACER_SIZE[1] / 2
    canvas = create_soft_canvas(
        *RACER_SIZE, (150, 110, 90), border=3, offset=(0, shift)
    )
    swing = math.sin(2 * math.pi * step / STEPS)
    drawings = (_draw_snail, _draw_wombat, _draw_echidna)
    drawings += (_draw_kangaroo, _draw_emu, _draw_jeep)
    drawings[kind](canvas, swing, mood)
    return canvas.get()


# Plants and things


def _shade_trunk(size, points, width_at, seed, bark=(240, 226, 214)) -> pygame.Surface:
    """Smooth white bark of a ghost gum, with its pink and gray patches. Lit on the left"""
    w, h = size
    rows = np.arange(h, dtype=np.float32)
    ys = np.array([p[1] for p in points], np.float32)
    middle = np.interp(rows, ys, [p[0] for p in points])[:, None]
    half = np.interp(rows, ys, [width_at(y / h) for y in ys])[:, None] / 2
    across = (np.arange(w, dtype=np.float32)[None] - middle) / half
    rng = np.random.default_rng(seed)
    grid = rng.uniform(-1, 1, (h // 46 + 3, 9)).astype(np.float32)
    noise = cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC)
    fine = rng.uniform(-1, 1, (h // 7 + 2, w // 20 + 2)).astype(np.float32)
    fine = cv2.resize(fine, (w, h), interpolation=cv2.INTER_CUBIC)
    shade = np.clip(0.5 + 0.55 * across + 0.1 * fine, 0, 1)[..., None]
    light, dark = np.array(bark, np.float32), np.array((150, 116, 138), np.float32)
    image = light + (dark - light) * shade**1.5
    patch = np.clip((noise - 0.18) * 5, 0, 1)[..., None] * 0.6
    image += (np.array((236, 184, 158)) * (1.05 - 0.45 * shade) - image) * patch
    patch = np.clip((-noise - 0.34) * 5, 0, 1)[..., None] * 0.35
    image += (np.array((172, 176, 188)) * (1.05 - 0.45 * shade) - image) * patch
    edge = np.clip((np.abs(across) - 1) * half + 4.5, 0, 1)[..., None]
    image += (np.array(OUTLINE) - image) * edge
    alpha = np.clip((1 - np.abs(across)) * half + 1, 0, 1) * 255
    pixels = np.dstack([np.clip(image, 0, 255), alpha]).astype(np.uint8)
    return pygame.image.frombuffer(pixels.tobytes(), (w, h), "RGBA").convert_alpha()


def draw_gum_leaf(canvas, x, y, length, angle, color, width=0.2) -> None:
    """Sickle hanging from (x, y). angle: 90 = down"""
    turn = math.radians(angle)
    ux, uy = math.cos(turn), math.sin(turn)
    bend = 0.16 if ux > 0 else -0.16

    def place(s, t):
        t = t * width * math.sin(math.pi * min(1, s * 1.02) ** 0.8) + bend * 4 * s * (
            1 - s
        )
        return x + length * (s * ux - t * uy), y + length * (s * uy + t * ux)

    ratios = [0, 0.15, 0.35, 0.6, 0.82]
    outline = [place(s, 0.5) for s in ratios] + [place(1, 0)]
    outline += [place(s, -0.5) for s in reversed(ratios)]
    canvas.polygon(smooth_curve(outline, 3, True), color, False)
    half = [place(s, 0.5) for s in ratios] + [place(1, 0)]
    half += [place(s, 0.04) for s in reversed(ratios)]
    canvas.polygon(half, mix(color, (40, 70, 90), 0.16), False)


def draw_blossom(canvas, x, y, radius, color, rng, lines=150) -> None:
    """Pompom of thin stamens, facing down a little"""
    tips = []
    canvas.ellipse(
        x, y, 1.5 * radius, 1.5 * radius, mix(color, (120, 20, 60), 0.25), 0, False
    )
    for index in range(lines):
        angle = rng.uniform(0, 2 * math.pi)
        far = radius * math.sqrt(rng.uniform(0.25, 1.0))
        tip = x + far * math.cos(angle), y + far * math.sin(angle)
        tone = mix(mix(color, (120, 20, 60), 0.3), mix(color, WHITE, 0.4), rng.random())
        canvas.line((x, y), tip, tone, max(1.5, 0.05 * radius))
        tips.append(tip)
    for tip in tips:
        canvas.ellipse(*tip, 0.13 * radius, 0.13 * radius, (255, 232, 130), 0, False)
    canvas.ellipse(x, y, 0.5 * radius, 0.46 * radius, (206, 214, 130), 0, False)
    canvas.ellipse(x, y, 0.26 * radius, 0.24 * radius, (130, 160, 96), 0, False)


BLOSSOMS = ((255, 96, 110), (255, 150, 170), (255, 206, 150))


def create_bough(width, height, seed, blossoms=0, green=LEAF) -> pygame.Surface:
    """Hanging branch with its leaves and its flowers. The top is out of the image"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(width, height, green, border=0)
    w, h = width, height
    flowers = []
    for twig in range(7):
        x = (-0.42 + 0.14 * twig + rng.uniform(-0.04, 0.04)) * w
        long = rng.uniform(0.35, 0.72) * h
        points = [(x - 0.06 * w, -0.52 * h), (x, -0.5 * h + 0.5 * long)]
        points += [(x + rng.uniform(-0.05, 0.08) * w, -0.5 * h + long)]
        points = smooth_curve(points, 7)
        for start, end in zip(points, points[1:]):
            canvas.line(start, end, (168, 96, 92), 4)
        for index, (px, py) in enumerate(points[2:]):
            side = 1 if index % 2 else -1
            size = rng.uniform(0.16, 0.25) * h
            angle = 90 - side * rng.uniform(15, 62)
            tone = mix(
                green,
                rng.choice((LEAF_LIGHT, (64, 120, 120), (200, 200, 150))),
                rng.uniform(0, 0.6),
            )
            draw_gum_leaf(canvas, px, py, size, angle, tone)
        flowers.append(points[-1])
    rng.shuffle(flowers)
    for index, (x, y) in enumerate(flowers[:blossoms]):
        draw_blossom(canvas, x, y, 0.085 * h, BLOSSOMS[index % 3], rng)
    return canvas.get()


def create_trunk(height: int, width: int, seed: int) -> pygame.Surface:
    points = [
        (0.5 * 1.6 * width + 9 * math.sin(k * 1.3), height * k / 6) for k in range(7)
    ]
    size = int(1.6 * width), height
    return _shade_trunk(size, points, lambda s: width * (0.86 + 0.26 * s**3), seed)


def create_gum_tree(seed: int, size: int = 420) -> pygame.Surface:
    """Small one, in the landscape"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(size, size, LEAF, border=2)
    u = size / 420
    trunk = (242, 228, 218)
    top = rng.uniform(-30, 30) * u
    stroke(
        canvas,
        smooth_curve([(0, 205 * u), (8 * u, 90 * u), (top, -40 * u)]),
        trunk,
        26 * u,
    )
    shade = smooth_curve([(6 * u, 205 * u), (15 * u, 90 * u), (top + 6 * u, -40 * u)])
    for start, end in zip(shade, shade[1:]):
        canvas.line(start, end, (196, 160, 160), 9 * u)
    places = []
    for side, y in ((-1, 30), (1, -10), (-1, -50), (1, -70)):
        end = side * rng.uniform(70, 130) * u, (y - rng.uniform(50, 90)) * u
        stroke(canvas, [(4 * u, y * u + 40 * u), end], trunk, 12 * u)
        places.append(end)
    places += [(top, -130 * u), (top + 40 * u, -100 * u)]
    for shift, tone in (
        (14, (62, 116, 104)),
        (0, (98, 156, 116)),
        (-15, (160, 196, 134)),
    ):
        for x, y in places:
            for _ in range(8):
                dx, dy = rng.gauss(0, 32) * u, rng.gauss(0, 17) * u
                place = x + dx + 0.4 * shift * u, y + dy + shift * u
                canvas.ellipse(
                    *place,
                    rng.uniform(34, 62) * u,
                    rng.uniform(18, 32) * u,
                    tone,
                    -10,
                    False,
                )
    return canvas.get()


def create_tuft(seed: int, size: int = 200) -> pygame.Surface:
    """Spinifex: golden needles"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(size, int(0.62 * size), (214, 190, 104), border=0)
    bottom = 0.27 * size
    for index in range(130):
        angle = math.radians(rng.uniform(-82, 82))
        long = rng.uniform(0.3, 0.5) * size * (0.75 + 0.25 * math.cos(angle))
        tone = mix((150, 128, 66), (252, 232, 150), (index / 130 + rng.random()) / 2)
        start = rng.uniform(-0.1, 0.1) * size, bottom + 0.02 * size
        middle = start[0] + 0.55 * long * math.sin(
            angle
        ), bottom - 0.66 * long * math.cos(angle)
        end = start[0] + long * math.sin(angle), bottom - long * math.cos(angle) * 0.95
        canvas.line(start, middle, tone, 3)
        canvas.line(middle, end, tone, 2)
    return canvas.get()


def create_desert_flowers(seed: int) -> pygame.Surface:
    """Red desert peas"""
    rng = random.Random(seed)
    canvas = create_soft_canvas(190, 110, (96, 140, 100), border=0)
    for _ in range(26):
        x = rng.uniform(-76, 76)
        y = rng.uniform(16, 44)
        canvas.ellipse(
            x,
            y,
            30,
            15,
            mix((92, 138, 104), (170, 190, 130), rng.random()),
            rng.uniform(-30, 30),
            False,
        )
    for _ in range(11):
        x, y = rng.uniform(-64, 64), rng.uniform(-20, 24)
        canvas.ellipse(x, y - 11, 15, 30, (244, 66, 66), 12, False)
        canvas.ellipse(x + 3, y + 9, 13, 28, (206, 40, 60), -8, False)
        canvas.ellipse(x, y, 11, 11, (44, 26, 40), outlined=False)
    return canvas.get()


def create_rock(seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    canvas = create_soft_canvas(200, 120, (206, 100, 70), border=3)
    shape = [
        (-80, 44),
        (-70, 2),
        (-30, -32),
        (24, -40 + 8 * rng.random()),
        (66, -6),
        (80, 44),
    ]
    canvas.polygon(smooth_curve(shape, 4, True), (186, 84, 66))
    light = [(x * 0.84 - 7, y * 0.8 - 5) for x, y in shape]
    canvas.polygon(smooth_curve(light, 4, True), (228, 124, 84), False)
    canvas.ellipse(-20, -17, 62, 17, (250, 164, 112), -10, False)
    return canvas.get()


def create_mound() -> pygame.Surface:
    """House of the termites"""
    canvas = create_soft_canvas(190, 300, (210, 110, 76), border=3)
    shape = [
        (-76, 136),
        (-56, 40),
        (-44, -40),
        (-16, -120),
        (18, -132),
        (40, -52),
        (54, 30),
        (78, 136),
    ]
    canvas.polygon(smooth_curve(shape, 5), (200, 100, 72))
    for x, y, w, h in ((-26, 10, 26, 190), (-4, -40, 24, 130), (-44, 80, 20, 90)):
        canvas.ellipse(x, y, w, h, (236, 142, 96), 7, False)
    canvas.ellipse(26, 60, 26, 120, (164, 74, 66), -6, False)
    return canvas.get()


def create_sign() -> pygame.Surface:
    """Beware of the koalas"""
    canvas = create_soft_canvas(230, 380, (255, 210, 70), border=3)
    canvas.box(0, 80, 15, 210, (190, 180, 180), 5)
    canvas.polygon([(0, -174), (100, -74), (0, 26), (-100, -74)], (255, 208, 64))
    edge = [(0, -156), (82, -74), (0, 8), (-82, -74), (0, -156)]
    for start, end in zip(edge, edge[1:]):
        canvas.line(start, end, OUTLINE, 5)
    for side in (-1, 1):
        canvas.ellipse(side * 30, -96, 34, 34, OUTLINE, outlined=False)
    canvas.ellipse(0, -74, 66, 58, OUTLINE, outlined=False)
    canvas.ellipse(0, -66, 15, 24, (255, 208, 64), outlined=False)
    for side in (-1, 1):
        canvas.ellipse(side * 17, -80, 8, 9, (255, 208, 64), outlined=False)
    return canvas.get()


def create_log() -> pygame.Surface:
    """Across the path"""
    canvas = create_soft_canvas(440, 110, (170, 110, 84), border=3)
    canvas.box(0, 6, 380, 66, (176, 116, 88), 30)
    canvas.box(0, -12, 360, 20, (222, 168, 130), 10, False)
    for x, y, w in ((-90, 10, 90), (40, 18, 130), (130, 2, 60)):
        canvas.line((x - w / 2, y), (x + w / 2, y), (126, 76, 72), 4)
    canvas.ellipse(-188, 6, 34, 66, (236, 192, 146))
    canvas.ellipse(-188, 6, 17, 36, (196, 138, 104), outlined=False)
    stroke(canvas, [(96, -22), (126, -44)], (176, 116, 88), 18)
    return canvas.get()


def create_puff(color: Color, size: int = 128) -> pygame.Surface:
    """Soft dust"""
    rows, columns = np.mgrid[:size, :size].astype(np.float32)
    unit = size / 128
    alpha = np.zeros((size, size), np.float32)
    for x, y, r in ((50, 70, 38), (80, 66, 36), (64, 48, 36), (70, 82, 32)):
        far = np.hypot(columns - x * unit, rows - y * unit) / (r * unit)
        alpha = np.maximum(alpha, np.clip(1.6 * (1 - far), 0, 1))
    light = np.clip(1.1 - 0.35 * rows / size, 0, 1.1)[..., None]
    pixels = np.dstack([np.clip(np.array(color) * light, 0, 255), 205 * alpha])
    data = pixels.astype(np.uint8).tobytes()
    return pygame.image.frombuffer(data, (size, size), "RGBA").convert_alpha()


def create_bubble(size: int) -> pygame.Surface:
    """Of somebody who sleeps well"""
    canvas = create_soft_canvas(size, size, (210, 240, 255), border=0)
    layer = canvas.image
    center, radius = (size, size), size - 4
    pygame.draw.circle(layer, (200, 236, 255, 120), center, radius)
    pygame.draw.circle(layer, (240, 250, 255, 230), center, radius, max(2, size // 20))
    canvas.ellipse(
        -0.18 * size, -0.2 * size, 0.24 * size, 0.15 * size, WHITE, 35, False
    )
    canvas.ellipse(0.2 * size, 0.22 * size, 0.12 * size, 0.07 * size, WHITE, 35, False)
    return canvas.get()


# Landscape

HORIZON = 430
DAWN, NOON, EVENING = range(3)
SKIES = (
    ((92, 96, 176), (196, 130, 190), (255, 170, 160), (255, 224, 170)),
    ((48, 140, 222), (104, 188, 240), (176, 222, 244), (250, 232, 206)),
    ((110, 70, 150), (236, 104, 120), (255, 158, 88), (255, 226, 140)),
)
ROCKS = (  # Light, dark
    ((246, 138, 118), (126, 66, 118)),
    ((236, 120, 72), (164, 70, 66)),
    ((255, 124, 52), (142, 40, 70)),
)
GROUND_LIGHTS = ((1.0, 0.86, 0.95), (1.04, 1.02, 1.0), (1.1, 0.88, 0.76))


def create_backdrop(mood: int, horizon: int = HORIZON, plain: int = 20, sunny=True):
    """Sky, sun, red mountain, and the line of trees. 720 x (horizon + plain)"""
    size = 720, horizon + plain
    w, h = 360, size[1] // 2
    lower = horizon - HORIZON
    rows = np.linspace(0, size[1] / (horizon + 20), h)
    stops = np.array([0, 0.42, 0.75, 1.0])
    image = np.stack(
        [np.interp(rows, stops, [c[k] for c in SKIES[mood]]) for k in range(3)], 1
    )
    image = np.repeat(image[:, None], w, 1).astype(np.float32)
    ys, xs = 2 * np.mgrid[:h, :w].astype(np.float32) + 0.5
    sun = ((156, 300, 46), (560, 96, 40), (566, 318, 62))[mood]
    far = np.hypot(xs - sun[0], ys - sun[1] - lower)
    glow = np.exp(-((far / 210) ** 2))[..., None] * 0.75
    image += (np.array((255, 246, 200)) - image) * glow * (1 if sunny else 0.3)
    rng = np.random.default_rng(4 + mood)
    clouds = np.zeros((h, w), np.float32)
    for cell, power in ((9, 0.6), (18, 0.3), (40, 0.16)):
        grid = rng.uniform(-1, 1, (cell + 3, cell // 3 + 2)).astype(np.float32)
        clouds += power * cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC)
    clouds = np.clip(2.6 * clouds - 0.3, 0, 0.8) * np.clip(
        1.2 - ys / (0.85 * horizon), 0, 1
    )
    tint = ((255, 196, 196), (255, 255, 255), (255, 196, 150))[mood]
    image += (np.array(tint) - image) * clouds[..., None]
    disc = np.clip((sun[2] - far) / 2 + 0.5, 0, 1)[..., None] * sunny
    image += (np.array((255, 250, 226)) - image) * disc
    _paint_rock(image, mood, rng, horizon)
    if plain > 20:  # Red earth, far away
        down = np.clip((ys - horizon - 4) / 26, 0, 1)[..., None]
        earth = np.array((232, 126, 84)) * GROUND_LIGHTS[mood]
        pale = np.clip(1 - (ys - horizon) / (0.8 * plain), 0, 1)[..., None]
        earth = earth + (np.array(SKIES[mood][3]) - earth) * 0.6 * pale
        image += (earth - image) * down
    image = np.clip(image, 0, 255).astype(np.uint8)
    image = cv2.resize(image, size, interpolation=cv2.INTER_LINEAR)
    rng = random.Random(3)
    haze = SKIES[mood][3]
    for layer, (base, tall, fade) in enumerate(
        ((horizon - 1, 13, 0.55), (horizon + 5, 20, 0.25))
    ):
        green = mix(((88, 92, 110), (96, 136, 100), (112, 80, 82))[mood], haze, fade)
        for x in range(-10, 740, 17 - 3 * layer):
            if math.sin(0.016 * x + 2.4 * layer) < -0.45:
                continue
            high = tall * rng.uniform(0.6, 1.4)
            center = x + rng.randint(-6, 6), int(base - 0.4 * high)
            axes = int(0.8 * high) + 2, int(0.6 * high) + 1
            cv2.ellipse(image, center, axes, 0, 0, 360, green, -1, cv2.LINE_AA)
    return pygame.image.frombuffer(image.tobytes(), size, "RGB").convert()


def _paint_rock(image, mood: int, rng, horizon: int) -> None:
    """Large red rock, alone in the middle of the plain"""
    h, w = image.shape[:2]
    xs = 2 * np.arange(w, dtype=np.float32) + 0.5
    shape = (
        (70, 0),
        (112, 46),
        (150, 92),
        (210, 122),
        (300, 139),
        (380, 143),
        (470, 131),
    )
    shape += ((560, 122), (612, 88), (640, 44), (676, 0))
    top = np.interp(xs, [p[0] for p in shape], [p[1] for p in shape])
    top = cv2.GaussianBlur(top[None].astype(np.float32), (0, 0), 4.5)[0]
    grid = rng.uniform(-1, 1, (1, 74)).astype(np.float32)
    ridge = cv2.resize(grid, (w, 1), interpolation=cv2.INTER_CUBIC)[0]
    top = np.where(top > 1, top + 3.5 * ridge, 0)
    ys = (horizon - 2 * np.arange(h, dtype=np.float32) - 0.5)[:, None]
    light, dark = (np.array(c, np.float32) for c in ROCKS[mood])
    warp = xs + 9 * np.sin(ys / 30)  # Vertical furrows
    furrow = np.interp(warp, xs, ridge)
    side = xs / 720 if mood == DAWN else 1 - xs / 720
    shade = 0.28 + 0.34 * furrow + 0.5 * side - 0.3 * ys / 140
    shade = np.clip(shade + 0.1 * np.sin(ys / 5 + 2 * furrow), 0, 1)[..., None]
    color = light + (dark - light) * shade
    haze = np.array(SKIES[mood][3], np.float32)
    color += (haze - color) * (np.clip(1 - ys / 60, 0, 1) * 0.45)[..., None]
    mask = (np.clip((top - ys) / 2 + 0.5, 0, 1) * (ys >= 0))[..., None]
    image += (color - image) * mask


class RedEarth:
    """The path goes away behind the koala. Computed at a low resolution: it moves"""

    TILE = 512
    REPEAT = 320.0  # Length in the world
    LONG = 2 * TILE  # Rows: the slowest moves are smooth too

    def __init__(self, width: int, height: int, horizon: float, feet: float):
        """Pixels of the screen. feet: where the depth is 100"""
        self.size = width, height
        w, h = max(2, width // 3), max(2, height // 3)
        rows = (np.arange(h, dtype=np.float32) + 0.5) / h * height
        depth = np.minimum(100 * feet / rows, 1800)
        xs = ((np.arange(w, dtype=np.float32) + 0.5) / w - 0.5) * 720
        across = xs[None] * depth[:, None] / 100 * 0.72 + 256
        down = -depth * self.LONG / self.REPEAT % self.LONG
        # Positions in the texture, in pixels
        self.places = down.astype(np.int32)[:, None] * self.TILE
        self.places = self.places + (across % self.TILE).astype(np.int32)
        self.places = self.places.astype(np.int32)
        # Repeated: the position only adds a shift
        tile = self._paint()[..., ::-1]
        tile = np.concatenate([tile[-4:], tile, tile[:4]])
        size = self.TILE, 2 * len(tile)
        tile = cv2.resize(tile, size, interpolation=cv2.INTER_LINEAR)[8:-8]
        tile = np.concatenate([tile, tile])
        alpha = np.full((*tile.shape[:2], 1), 255, np.uint8)
        tile = np.ascontiguousarray(np.concatenate([tile, alpha], axis=2))
        self.texture = tile.view(np.uint32).reshape(-1)
        fog = np.clip((depth - 260) / 1300, 0, 1) ** 0.6 * 0.85
        self.fog = fog[:, None, None].astype(np.float32)
        self.colors = None
        self.factor = self.extra = None
        self.pixels = np.zeros((height, width, 4), np.uint8)
        # Shares the memory of the array
        self.image = pygame.image.frombuffer(self.pixels, self.size, "BGRA")
        self.image.set_alpha(None)

    def _paint(self) -> np.ndarray:
        size = self.TILE
        rng = np.random.default_rng(5)
        total = np.zeros((size, size), np.float32)
        for cells, power in ((6, 0.35), (16, 0.3), (44, 0.25), (120, 0.2)):
            grid = rng.uniform(-1, 1, (cells, cells)).astype(np.float32)
            grid = np.pad(grid, 2, "wrap")
            side = round(size * (cells + 4) / cells)
            big = cv2.resize(grid, (side, side), interpolation=cv2.INTER_CUBIC)
            start = (side - size) // 2
            total += power * big[start : start + size, start : start + size]
        xs = np.arange(size, dtype=np.float32)[None]
        ys = np.arange(size, dtype=np.float32)[:, None]
        wave = 10 * np.sin(2 * np.pi * ys / size) + 14 * total
        path = np.clip((105 + wave - np.abs(xs - 256)) / 26, 0, 1)
        color = np.array((212, 98, 62), np.float32) + total[..., None] * (52, 40, 30)
        sand = np.array((244, 158, 102), np.float32) + total[..., None] * (30, 30, 26)
        color += (sand - color) * (path * 0.8)[..., None]
        for middle in (-46, 46):  # Ruts
            rut = np.exp(-(((xs - 256 - middle - 0.4 * wave) / 11) ** 2))
            stripes = 0.8 + 0.35 * np.sin(2 * np.pi * ys * 32 / size)
            color *= (1 - 0.17 * rut * stripes)[..., None]
        return np.clip(color, 0, 255).astype(np.uint8)

    def draw(self, screen, position: float, y: float, light, haze) -> None:
        """position: how far the koala has run. light: RGB factors"""
        if self.colors != (tuple(light), tuple(haze)):
            self.colors = tuple(light), tuple(haze)
            self._mix(light, haze)
        shift = int(position * self.LONG / self.REPEAT) % self.LONG * self.TILE
        middle = len(self.places) // 2
        run_together(
            [
                partial(self._compute, shift, slice(0, middle)),
                partial(self._compute, shift, slice(middle, len(self.places))),
            ]
        )
        screen.blit(self.image, (0, y))

    def _compute(self, shift: int, part: slice) -> None:
        # No interpolation: everything is enlarged just after
        image = self.texture.take(self.places[part] + shift)
        image = image.view(np.uint8).reshape(*image.shape, 4)
        cv2.multiply(image, self.factor[part], dst=image, scale=1 / 200)
        cv2.add(image, self.extra[part], dst=image)
        last = len(self.places) == part.stop
        target = self.pixels[3 * part.start : None if last else 3 * part.stop]
        size = target.shape[1], target.shape[0]
        cv2.resize(image, size, dst=target, interpolation=cv2.INTER_LINEAR)

    def _mix(self, light, haze) -> None:
        """result = texture * factor / 200 + extra"""
        w = self.places.shape[1]
        light = np.array((*light[::-1], 1), np.float32)
        haze = np.array((*haze[::-1], 255), np.float32)
        factor = np.clip(200 * light * (1 - self.fog), 0, 255)
        self.factor = np.repeat(factor, w, 1).astype(np.uint8)
        self.extra = np.repeat(haze * self.fog, w, 1).astype(np.uint8)


def create_meadow(mood: int) -> pygame.Surface:
    """Ground at the foot of the tree: 720 x 420"""
    canvas = create_soft_canvas(720, 420, (226, 120, 80), border=0)
    light = GROUND_LIGHTS[mood]
    rng = random.Random(8)

    def lit(color):
        return tuple(min(255, int(c * k)) for c, k in zip(color, light))

    shape = [
        (-370, 220),
        (-370, -96),
        (-180, -122),
        (40, -106),
        (220, -128),
        (370, -100),
        (370, 220),
    ]
    canvas.polygon(
        smooth_curve(shape[1:-1], 10) + [shape[-1], shape[0]],
        lit((224, 116, 74)),
        False,
    )
    for index in range(150):
        y = rng.uniform(-90, 215)
        wide = rng.uniform(30, 120) * (0.6 + (y + 100) / 300)
        tone = rng.choice(((240, 142, 92), (206, 96, 66), (250, 170, 116)))
        canvas.ellipse(rng.uniform(-370, 370), y, wide, 0.1 * wide, lit(tone), 0, False)
    return canvas.get()


def create_perch(light) -> pygame.Surface:
    """Branch on the left of the trunk: 480 x 150"""
    canvas = create_soft_canvas(480, 150, (236, 220, 210), border=3)
    points = smooth_curve([(206, 46), (90, 22), (-60, 20), (-240, -40)], 8)
    color = [min(255, int(c * k)) for c, k in zip((238, 224, 212), light)]
    stroke(canvas, points, color, 46)
    for (x, y), (a, b) in zip(points, points[1:]):
        canvas.line((x, y + 14), (a, b + 14), mix(color, (120, 80, 120), 0.35), 15)
        canvas.line((x, y - 13), (a, b - 13), mix(color, WHITE, 0.5), 7)
    return canvas.get()


def create_galah(step: int) -> pygame.Surface:
    """Pink and gray cockatoo, flying to the left"""
    canvas = create_soft_canvas(110, 100, (250, 140, 160), border=2)
    up = (-38, -12, 24)[step]
    canvas.polygon([(20, 2), (50, 10), (48, -6)], (190, 192, 206))
    canvas.ellipse(0, 2, 56, 28, (250, 128, 150), 6)
    canvas.ellipse(-28, -6, 26, 24, (255, 196, 206))
    canvas.polygon([(-41, -8), (-50, -2), (-38, 2)], (240, 226, 200))
    canvas.ellipse(-30, -8, 4, 5, NOSE, outlined=False)
    canvas.polygon([(-10, 0), (16, 0), (26, up), (4, up * 1.1)], (186, 190, 208))
    return canvas.get()


def create_sun() -> pygame.Surface:
    """With its light: 300 x 300"""
    rows, columns = np.mgrid[:300, :300].astype(np.float32)
    far = np.hypot(columns - 149.5, rows - 149.5)
    alpha = 150 * np.clip(1 - far / 149, 0, 1) ** 1.8
    alpha += (255 - alpha) * np.clip(44 - far + 0.5, 0, 1)
    pixels = np.dstack([np.full((300, 300), c, np.float32) for c in (255, 250, 222)])
    data = np.dstack([pixels, alpha]).astype(np.uint8).tobytes()
    return pygame.image.frombuffer(data, (300, 300), "RGBA").convert_alpha()


def create_shadow() -> pygame.Surface:
    image = pygame.Surface((240, 60), pygame.SRCALPHA)
    for index in range(12):
        rect = image.get_rect().inflate(-14 * index, -4 * index)
        pygame.draw.ellipse(image, (70, 24, 50, 12 + 8 * index), rect)
    return image.convert_alpha()

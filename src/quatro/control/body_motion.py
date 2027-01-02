"""Simple gestures of one player: moving aside, flapping, jumping, crouching, raising arms.

The legs are ignored, as they are often out of the image. All the lengths are relative to
the width of the shoulders, whatever the size of the player and the distance to the camera.
"""

import math
from collections import deque
from typing import List, Optional

import pygame

from quatro.control.hands_control import (
    IMAGE_WIDTH,
    LOST_PLAYER_DELAY,
    SHOULDERS,
    find_hand,
    locate,
    measure_shoulders,
)
from quatro.control.lean_control import MAX_NEUTRAL_LEAN, steering_from_lean
from quatro.engine.smoothing import SmoothFollower

Vector = pygame.Vector2

LEFT, RIGHT = 0, 1  # On the screen, like in a mirror
SIDE_RANGE = 0.36  # Distance to the center of the image, relative to its width
HAND_MEMORY = 0.6  # seconds. The detection often misses a fast hand
RAISED = -0.35  # Height of the hands, y goes down
WIDE = 1.15  # Horizontal distance between a hand and the middle of the shoulders
FULL_SPEED = 4.0  # Of the hands: energy = 1
ENERGY_RISE, ENERGY_FALL = 0.12, 0.45  # seconds
MIN_STROKE = 0.5  # Downward move of the hands counting as a flap
JUMP_HEIGHT = 0.24  # Of the shoulders
JUMP_COOLDOWN = 0.6  # seconds
CROUCH_START, CROUCH_END = 0.2, 0.75
BEND_START, BEND_END = 0.25, 0.55  # The head comes down toward the shoulders
ARMS_DOWN_START, ARMS_DOWN_END = 0.8, 1.05  # Height of the hands
DIVE_RISE, DIVE_FALL = 0.18, 0.28  # seconds
LONG_CROUCH = 5.0  # seconds: it was not a crouch, the player has moved back
BASELINE_POSES = 40  # Usual height of the shoulders: median of the last ones
MAX_POSE_INTERVAL = 0.3  # seconds
FULL_BANK = 30.0  # degrees, of the line between the hands
SPREAD_START, SPREAD_END = 1.5, 2.5  # Distance between the hands
MOVING_POINTS = (0, *range(5, 11))  # Nose, shoulders, elbows, wrists
MIN_CONFIDENCE = 0.4
HIPS, KNEES, ANKLES = (11, 12), (13, 14), (15, 16)
MIN_BOUNCE, FULL_BOUNCE = 0.06, 0.13  # Of the shoulders of somebody who runs, or...
FULL_STEPS = 3.0  # ... speed of a knee relative to the other one
BOUNCE_POSES = 7  # Less than a second
RUN_RISE, RUN_FALL = 0.3, 0.6  # seconds
LIFTED = 0.35  # Height of a foot (or of a knee) above the other one
LEG_MEMORY = 0.5  # seconds
MAX_NEUTRAL_PLACE = 0.35  # The usual place of the player may not be the middle
STILL_NOISE = 0.05  # Move of a point between two images when nobody moves


class BodyMotion:
    """Call `update` at each frame, then read the attributes.

    side: -1 (left of the screen) to 1, follows the place of the player. Smooth
    lean: -1 to 1, how much the body leans. Smooth
    hands: position relative to the middle of the shoulders, [left, right] on the screen.
        x goes to the right, y goes down. None if unknown
    energy: 0 to 1 (or a bit more), how much both arms are moving. Smooth
    energies: same thing for each arm
    flapped: True during one frame, when both arms (or the only visible one) went down
    jumped: True during one frame, when the player jumps
    crouch: 0 to 1
    dive: 0 to 1, going down: crouching, bending the back forward, or both arms along
        the body. Smooth
    spread: 0 to 1, both arms straight on the sides, like a plane or a bird. Smooth
    bank: -1 to 1, tilt of the line between the hands: 1 = the right hand is down. Smooth.
        Keeps its value while a hand is lost, 0 when the arms are not spread
    movement: speed of the whole upper body, in shoulders per second. 0 = statue
    running: 0 to 1, running on the spot: the body bounces, and the knees when visible
    lifted: leg in the air, LEFT or RIGHT on the screen. None if both feet are on the
        ground, or if the legs are out of the image
    pose: last keypoints, in a mirrored image. None before the first ones
    place: -1 to 1 and more, place of the player in the image, without any correction
    unit: width of the shoulders, in pixels
    """

    def __init__(self, body_control=None):
        self.body_control = body_control
        self.side = self.lean = 0.0
        self.hands: List[Optional[Vector]] = [None, None]
        self.energies = [0.0, 0.0]
        self.crouch = 0.0
        self.spread = self.bank = self.movement = 0.0
        self.dive = self._bend = self._low_time = 0.0
        self._heads = deque(maxlen=BASELINE_POSES)  # Usual height above the shoulders
        self.flapped = self.jumped = False
        self.height = 0.0  # Of the shoulders above their usual height
        self.age = LOST_PLAYER_DELAY  # Of the last pose
        self.time = 0.0
        self._keypoints = None
        self.pose: Optional[list] = None
        self.place = self._neutral_place = 0.0
        self._side_follower, self._lean_follower = SmoothFollower(), SmoothFollower()
        self._target_side = self._target_lean = self._target_crouch = 0.0
        self._hand_ages = [HAND_MEMORY, HAND_MEMORY]
        self._speeds = [0.0, 0.0]
        self._strokes = [0.0, 0.0]
        self._can_flap = True
        self._leans, self._baseline = deque(maxlen=60), deque(maxlen=BASELINE_POSES)
        self._unit = 0.0
        self._jump_age = JUMP_COOLDOWN
        self._in_the_air = False
        self._key_flap = 0.0
        self._target_spread = 1.0 if body_control is None else 0.0
        self._target_bank = self._target_movement = 0.0
        self._bank_follower = SmoothFollower()
        self._previous_points = None
        self.running = self._target_running = 0.0
        self.lifted: Optional[int] = None
        self._leg_age = LEG_MEMORY
        self._heights = deque(maxlen=BOUNCE_POSES)
        self._previous_step: Optional[float] = None

    @property
    def visible(self) -> bool:
        return self.body_control is None or self.age < LOST_PLAYER_DELAY

    @property
    def unit(self) -> float:
        return self._unit

    def set_neutral_place(self, place: float) -> None:
        """Where the player stands to have side = 0. Until somebody else comes"""
        limit = MAX_NEUTRAL_PLACE
        self._neutral_place = min(max(place, -limit), limit)

    @property
    def hands_visible(self) -> bool:
        return self.body_control is None or any(h is not None for h in self.hands)

    @property
    def energy(self) -> float:
        return sum(self.energies) / 2

    def is_raised(self, side: int) -> bool:
        hand = self.hands[side]
        return hand is not None and hand.y < RAISED

    @property
    def arms_up(self) -> bool:
        return self.is_raised(LEFT) and self.is_raised(RIGHT)

    @property
    def arms_wide(self) -> bool:
        """Like a plane"""
        return all(
            hand is not None and abs(hand.x) > WIDE and abs(hand.y) < 0.8
            for hand in self.hands
        )

    @property
    def arms_down(self) -> float:
        """0 to 1, both hands along the body. 0 if one of them is not visible"""
        if any(hand is None or abs(hand.x) > WIDE for hand in self.hands):
            return 0.0
        height = min(hand.y for hand in self.hands)
        ratio = (height - ARMS_DOWN_START) / (ARMS_DOWN_END - ARMS_DOWN_START)
        return min(max(ratio, 0.0), 1.0)

    def update(self, dt: float, keys=None) -> None:
        """Keys: left and right (and bank), up = arms up and jump, down = crouch, space = flap"""
        self.time += dt
        self.age += dt
        self._jump_age += dt
        self.flapped = self.jumped = False
        for side in (LEFT, RIGHT):
            self._hand_ages[side] += dt
            if self._hand_ages[side] > HAND_MEMORY:
                self.hands[side] = None
        if self.body_control is not None:
            self.body_control.process_webcam()
            keypoints = getattr(self.body_control, "last_keypoints", None)
            if keypoints is not None and keypoints is not self._keypoints:
                interval = min(max(self.age, 0.03), MAX_POSE_INTERVAL)
                self._keypoints = keypoints
                self.pose = [(IMAGE_WIDTH - x, y, c) for x, y, c in keypoints]
                self._see(self.pose, interval)
                self.age = 0.0
        if self.age > MAX_POSE_INTERVAL:
            self._speeds = [0.0, 0.0]
            self._target_movement = self._target_running = 0.0
        self._leg_age += dt
        if self._leg_age > LEG_MEMORY:
            self.lifted = None
        running = self._target_running
        if self.body_control is not None and not self.hands_visible:
            self._target_spread = self._target_bank = 0.0
        bank, movement = self._target_bank, self._target_movement
        side, lean = self._target_side, self._target_lean
        crouch, speeds = self._target_crouch, self._speeds
        if keys is not None:
            direction = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
            if direction:
                side = lean = bank = float(direction)
                movement = 2.0
                self.age = 0.0
            if keys[pygame.K_DOWN]:
                crouch, self.age = 1.0, 0.0
            if keys[pygame.K_UP]:
                self.age = 0.0
                self.hands = [Vector(-0.8, -1.3), Vector(0.8, -1.3)]
                self._hand_ages = [0.0, 0.0]
                self._jump()
            if keys[pygame.K_SPACE]:
                movement, running = 2.0, 1.0
                speeds, self.age = [FULL_SPEED, FULL_SPEED], 0.0
                self._key_flap += dt
                if self._key_flap > 0.45:
                    self._key_flap = 0.0
                    self.flapped = True
        self.side = self._side_follower.update(self.side, side, dt)
        self.lean = self._lean_follower.update(self.lean, lean, dt)
        self.bank = self._bank_follower.update(self.bank, bank, dt)
        self.spread += (self._target_spread - self.spread) * min(1.0, dt / 0.2)
        self.movement += (movement - self.movement) * min(1.0, dt / 0.1)
        delay = RUN_RISE if running > self.running else RUN_FALL
        self.running += (running - self.running) * min(1.0, dt / delay)
        self.crouch += (crouch - self.crouch) * min(1.0, dt / 0.12)
        dive = max(crouch, self._bend, self.arms_down) if self.visible else 0.0
        delay = DIVE_RISE if dive > self.dive else DIVE_FALL
        self.dive += (dive - self.dive) * min(1.0, dt / delay)
        for index, speed in enumerate(speeds):
            energy = min(speed / FULL_SPEED, 1.3)
            rising = energy > self.energies[index]
            delay = ENERGY_RISE if rising else ENERGY_FALL
            self.energies[index] += (energy - self.energies[index]) * min(
                1.0, dt / delay
            )

    def _see(self, keypoints, interval: float) -> None:
        """Keypoints in a mirrored image"""
        center = locate(keypoints)
        if center is None:
            return
        unit = measure_shoulders([keypoints[index] for index in SHOULDERS])[1]
        if self.age > LOST_PLAYER_DELAY:  # Somebody else
            self._baseline.clear()
            self._leans.clear()
            self._heads.clear()
            self._unit = unit
            self._neutral_place = 0.0
        # The shoulders look closer when the player turns: do not trust it immediately
        self._unit += (unit - self._unit) * (0.3 if unit > self._unit else 0.05)
        self.place = (center.x / IMAGE_WIDTH - 0.5) / SIDE_RANGE
        offset = self.place - self._neutral_place
        self._target_side = min(max(offset * 1.35, -1.0), 1.0)
        self._see_lean()
        self._see_height(center.y)
        self._see_bend(keypoints[0], center.y)
        low = max(self._target_crouch, self._bend) > 0.5
        self._low_time = self._low_time + interval if low else 0.0
        self._see_hands(keypoints, center, interval)
        self._see_wings()
        self._see_movement(keypoints, interval)
        self._see_legs(keypoints, center.y, interval)

    def _see_wings(self) -> None:
        left, right = self.hands
        if left is None or right is None:
            return
        line = right - left
        ratio = (line.length() - SPREAD_START) / (SPREAD_END - SPREAD_START)
        on_the_sides = left.x < -0.5 and right.x > 0.5
        self._target_spread = min(max(ratio, 0.0), 1.0) if on_the_sides else 0.0
        if self._target_spread > 0.2:
            angle = math.degrees(math.atan2(line.y, line.x))
            self._target_bank = min(max(angle / FULL_BANK, -1.0), 1.0)
        else:
            self._target_bank = 0.0

    def _see_movement(self, keypoints, interval: float) -> None:
        """Average of the points seen in the last two images"""
        points = {
            index: Vector(keypoints[index][0], keypoints[index][1])
            for index in MOVING_POINTS
            if keypoints[index][2] > MIN_CONFIDENCE
        }
        previous, self._previous_points = self._previous_points, points
        common = [index for index in points if index in (previous or {})]
        if not common:
            return
        moves = [(points[i] - previous[i]).length() / self._unit for i in common]
        useful = [max(move - STILL_NOISE, 0.0) for move in moves]
        # A single arm is enough: the largest moves count more
        useful.sort(reverse=True)
        largest = useful[:3]
        self._target_movement = sum(largest) / len(largest) / interval

    def _see_legs(self, keypoints, height: float, interval: float) -> None:
        """Running and standing on one leg. Without the legs: only the bounces"""
        bounce = self._measure_bounce(height)
        steps = []
        for left, right in (ANKLES, KNEES):
            if min(keypoints[left][2], keypoints[right][2]) > MIN_CONFIDENCE:
                # y goes down: positive when the left one is higher
                steps.append((keypoints[right][1] - keypoints[left][1]) / self._unit)
        step = max(steps, key=abs) if steps else None
        previous, self._previous_step = self._previous_step, step
        if step is not None:
            self._leg_age = 0.0
            self.lifted = None
            if abs(step) > LIFTED:
                self.lifted = LEFT if step > 0 else RIGHT
            if previous is not None:
                move = max(abs(step - previous) - 2 * STILL_NOISE, 0.0)
                bounce = max(bounce, move / interval / FULL_STEPS)
        self._target_running = min(bounce, 1.0)

    def _measure_bounce(self, height: float) -> float:
        """Up and down again and again: crouching once is not running"""
        if self.age > LOST_PLAYER_DELAY:
            self._heights.clear()
        self._heights.append(height / self._unit)
        heights = list(self._heights)
        moves = [b - a for a, b in zip(heights, heights[1:])]
        moves = [move for move in moves if abs(move) > 0.02]
        turns = sum(a * b < 0 for a, b in zip(moves, moves[1:]))
        if turns < 2:
            return 0.0
        size = max(heights) - min(heights)
        return max(size - MIN_BOUNCE, 0.0) / (FULL_BOUNCE - MIN_BOUNCE)

    def _see_lean(self) -> None:
        lean = getattr(self.body_control, "current_lean", None)
        if lean is None:
            return
        self._leans.append(lean)
        neutral = sorted(self._leans)[len(self._leans) // 2]
        neutral = min(max(neutral, -MAX_NEUTRAL_LEAN), MAX_NEUTRAL_LEAN)
        self._target_lean = steering_from_lean(lean, neutral)

    def _see_height(self, y: float) -> None:
        # Staying down for a while is not the usual height
        low = self._target_crouch > 0.5 and self._low_time < LONG_CROUCH
        if not low or not self._baseline:
            self._baseline.append(y)
        usual = sorted(self._baseline)[len(self._baseline) // 2]
        self.height = (usual - y) / self._unit
        ratio = (-self.height - CROUCH_START) / (CROUCH_END - CROUCH_START)
        self._target_crouch = min(max(ratio, 0.0), 1.0)
        if self.height > JUMP_HEIGHT:
            self._jump()
        elif self.height < 0.5 * JUMP_HEIGHT:
            self._in_the_air = False

    def _see_bend(self, nose, height: float) -> None:
        """Toward the camera: the head comes down in front of the shoulders"""
        if nose[2] < MIN_CONFIDENCE:
            return
        head = (height - nose[1]) / self._unit
        low = self._bend > 0.5 and self._low_time < LONG_CROUCH
        if not low or not self._heads:
            self._heads.append(head)
        usual = sorted(self._heads)[len(self._heads) // 2]
        ratio = (usual - head - BEND_START) / (BEND_END - BEND_START)
        self._bend = min(max(ratio, 0.0), 1.0)

    def _jump(self) -> None:
        if not self._in_the_air and self._jump_age >= JUMP_COOLDOWN:
            self.jumped = True
            self._jump_age = 0.0
        # The keyboard jumps again and again
        self._in_the_air = self.body_control is not None

    def _see_hands(self, keypoints, center: Vector, interval: float) -> None:
        for side in (LEFT, RIGHT):
            found = find_hand(keypoints, side)
            if found is None:
                self._speeds[side] *= 0.6
                continue
            hand = (found - center) / self._unit
            previous = self.hands[side]
            self.hands[side] = hand
            self._hand_ages[side] = 0.0
            if previous is None:
                self._speeds[side] = self._strokes[side] = 0.0
                continue
            move = hand - previous
            self._speeds[side] = max(move.length() - 0.06, 0.0) / interval
            # Ends when the hand goes up again
            self._strokes[side] = max(self._strokes[side] + move.y, 0.0)
            if move.y < -0.05:
                self._strokes[side] = 0.0
                self._can_flap = True
        strokes = [
            stroke
            for stroke, hand in zip(self._strokes, self.hands)
            if hand is not None
        ]
        if self._can_flap and strokes and min(strokes) > MIN_STROKE:
            self.flapped = True
            self._can_flap = False  # Until the hands go up again

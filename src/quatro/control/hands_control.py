"""Both hands of one or two players, moving on the screen like in a mirror.

The positions are relative to the shoulders: the whole screen can be reached whatever
the size of the player and the distance to the camera. Two players share the screen:
each one is on their side, and can reach a bit more than half of it.
"""

from typing import Dict, List, Optional, Sequence, Tuple

import pygame

Vector = pygame.Vector2

IMAGE_WIDTH = 640  # Of the keypoints
# Indexes of the keypoints (COCO convention)
NOSE = 0
SHOULDERS, ELBOWS, WRISTS = (5, 6), (7, 8), (9, 10)
MIN_SHOULDERS, MIN_ELBOW, MIN_WRIST = 0.3, 0.25, 0.2  # Confidences
MIN_UNIT = 20.0  # Pixels between the shoulders. Less than this is a detection error

# The distance between the shoulders is the unit. All the screen can be reached without
# fully extending the arms, which may be out of the image.
REACH_X = 1.35  # From the center to the side of the screen
REACH_UP, REACH_DOWN = 1.35, 1.7
SHOULDERS_Y = 0.46  # Relative to the height of the screen
HAND_LENGTH = 0.35  # From the wrist, relative to the forearm
FOREARM_LENGTH = 0.9  # Relative to the arm, when the wrist is not visible

ANCHOR_SPEED = 0.07  # At each update: leaning and stepping aside also move the hands
NEW_PLAYER_DISTANCE = 1.5
STILL_DISTANCE = 0.25  # Smaller moves are progressively filtered
MAX_INTERVAL = 0.22  # seconds between two poses: 0.1 to 0.2 with the AI camera
HOLD_DURATION = 0.5  # seconds. The detection often misses a fast hand
LOST_HANDS_DELAY = 2.0
LOST_PLAYER_DELAY = 1.5

MAX_PLAYERS = 2
SHARED_CENTERS = (0.28, 0.72)  # Of the players on the screen
SHARED_REACH = 0.76  # Relative to the reach of a single player
PLACE_SPEED = 3.0  # To move to another place on the screen
LEAVE_DELAY = 3.0  # Before giving the whole screen to the other player
# Conditions to join the game: bystanders are ignored
JOIN_POSES = 4  # Images with a hand up
MIN_RELATIVE_SIZE = 0.55  # Smaller: somebody in the background
MIN_DISTANCE = 0.7  # Closer than this: the same person is detected twice
MAX_HAND_HEIGHT = 1.2  # Below the shoulders


class Hand:
    def __init__(self):
        self.position: Optional[Vector] = None  # On the screen
        self.previous: Optional[Vector] = None  # At the previous frame
        self.target: Optional[Vector] = None
        self.missing = 0.0
        self.remaining = 0.0  # Time to reach the target

    @property
    def visible(self) -> bool:
        return self.position is not None

    def see(self, target: Vector, duration: float, filter_distance: float) -> None:
        """New position from the camera, reached in a straight line"""
        self.missing = 0.0
        if self.position is None or self.target is None:
            self.position = self.target = Vector(target)
            self.previous = None
            return
        move = target - self.target
        ratio = min(1.0, 0.35 + 0.65 * move.length() / filter_distance)
        self.target = self.target + move * ratio
        self.remaining = duration

    def update(self, dt: float) -> None:
        self.missing += dt
        if self.missing > HOLD_DURATION:
            self.position = self.previous = self.target = None
        if self.position is None:
            return
        self.previous = self.position
        ratio = 1.0 if self.remaining <= dt else dt / self.remaining
        self.remaining = max(0.0, self.remaining - dt)
        self.position = self.position + (self.target - self.position) * ratio


def find_hand(keypoints: Sequence[Sequence[float]], side: int) -> Optional[Vector]:
    """Position in the image, guessed from the elbow when the wrist is not visible."""
    shoulder, elbow, wrist = (
        keypoints[pair[side]] for pair in (SHOULDERS, ELBOWS, WRISTS)
    )
    if wrist[2] >= MIN_WRIST:
        hand = Vector(wrist[:2])
        if elbow[2] >= MIN_ELBOW:
            hand += (hand - Vector(elbow[:2])) * HAND_LENGTH
        return hand
    if elbow[2] >= MIN_ELBOW and shoulder[2] >= MIN_SHOULDERS:
        arm = Vector(elbow[:2]) - Vector(shoulder[:2])
        return Vector(elbow[:2]) + arm * FOREARM_LENGTH
    return None


class Player:
    def __init__(self, index: int, size: Tuple[float, float]):
        self.index = index  # Of the color: does not change
        self.size = size
        self.hands = [Hand(), Hand()]
        self.joints: Dict[int, Vector] = {}  # Visible ones, on the screen
        self.anchor: Optional[Vector] = None  # Middle of the shoulders in the image
        self.unit = 0.0  # Width of the shoulders in the image
        self.position: Optional[Vector] = None  # Like the anchor, without any delay
        self.age = 0.0  # Since the last time the player was seen
        self.center = 0.5  # On the screen
        self.reach = 1.0

    def see(self, keypoints, interval: float) -> None:
        """Keypoints in a mirrored image"""
        self._follow_shoulders([keypoints[index] for index in SHOULDERS])
        self.age = 0.0
        if self.anchor is None:
            return
        joints = {}
        for index in (NOSE,) + SHOULDERS + ELBOWS:
            if keypoints[index][2] >= MIN_SHOULDERS:
                target = self.to_screen(Vector(keypoints[index][:2]))
                previous = self.joints.get(index, target)
                joints[index] = previous + (target - previous) * 0.6
        self.joints = joints
        found = [find_hand(keypoints, side) for side in (0, 1)]
        found = [None if p is None else self._clamp(self.to_screen(p)) for p in found]
        if None not in found and all(hand.target is not None for hand in self.hands):
            # The network sometimes confuses left and right
            left, right = (hand.target for hand in self.hands)
            straight = left.distance_to(found[0]) + right.distance_to(found[1])
            crossed = left.distance_to(found[1]) + right.distance_to(found[0])
            if crossed < 0.5 * straight:
                found.reverse()
        for hand, target in zip(self.hands, found):
            if target is not None:
                filter_distance = STILL_DISTANCE * self.size[0] / (2 * REACH_X)
                hand.see(target, interval, filter_distance)

    def _follow_shoulders(self, shoulders) -> None:
        if min(shoulder[2] for shoulder in shoulders) < MIN_SHOULDERS:
            return  # Nothing better than the previous position
        center, unit = measure_shoulders(shoulders)
        self.position = center
        if (
            self.anchor is None
            or self.age > LOST_PLAYER_DELAY
            or center.distance_to(self.anchor) > NEW_PLAYER_DISTANCE * self.unit
        ):
            self.anchor, self.unit = Vector(center), unit
            return
        self.anchor += (center - self.anchor) * ANCHOR_SPEED
        # The shoulders look closer when the player turns: do not trust it immediately
        self.unit += (unit - self.unit) * (0.3 if unit > self.unit else 0.03)

    def update(self, dt: float, center: float, reach: float) -> None:
        """
        :param center, reach: Place on the screen
        """
        self.age += dt
        ratio = min(1.0, PLACE_SPEED * dt)
        self.center += (center - self.center) * ratio
        self.reach += (reach - self.reach) * ratio
        if self.age > LOST_PLAYER_DELAY:
            self.joints = {}
        for hand in self.hands:
            hand.update(dt)

    def to_screen(self, point: Vector) -> Vector:
        width, height = self.size
        x, y = (point - self.anchor) / self.unit
        room = SHOULDERS_Y / REACH_UP if y < 0 else (1 - SHOULDERS_Y) / REACH_DOWN
        return Vector(
            width * (self.center + 0.5 * self.reach * x / REACH_X),
            height * (SHOULDERS_Y + y * room),
        )

    def _clamp(self, point: Vector) -> Vector:
        """The hands always stay on the screen"""
        margin = 0.03 * self.size[1]
        return Vector(
            min(max(point.x, margin), self.size[0] - margin),
            min(max(point.y, margin), self.size[1] - margin),
        )


def measure_shoulders(shoulders) -> Tuple[Vector, float]:
    """Center and width"""
    left, right = (Vector(shoulder[:2]) for shoulder in shoulders)
    return (left + right) / 2, max(left.distance_to(right), MIN_UNIT)


def locate(keypoints) -> Optional[Vector]:
    """Position of somebody, None if the shoulders are not visible"""
    shoulders = [keypoints[index] for index in SHOULDERS]
    if min(shoulder[2] for shoulder in shoulders) < MIN_SHOULDERS:
        return None
    return measure_shoulders(shoulders)[0]


class HandsControl:
    def __init__(self, size: Tuple[float, float], body_control=None):
        """
        :param size: of the screen, which defines the unit of the positions of the hands
        :param body_control: Camera controller. None to use the mouse only
        """
        self.size = size
        self.body_control = body_control
        self.players = [Player(0, size)]  # The first one is always there
        self.mouse = Hand()  # Or a touch screen
        self.people = None
        self.interval = 0.1  # Between two updates of the camera
        self.elapsed = 0.0  # Since the last update
        self.hands_missing = LOST_HANDS_DELAY
        self.candidate: Optional[Vector] = None  # Position of somebody who may join
        self.candidate_poses = 0

    @property
    def hands(self) -> List[Hand]:
        """Of all the players"""
        return [hand for player in self.players for hand in player.hands]

    @property
    def player_visible(self) -> bool:
        if self.body_control is None or self.mouse.visible:
            return True
        return any(
            player.anchor is not None and player.age < LOST_PLAYER_DELAY
            for player in self.players
        )

    @property
    def hands_visible(self) -> bool:
        return self.body_control is None or self.hands_missing < LOST_HANDS_DELAY

    @property
    def segments(self) -> List[Tuple[Vector, Vector, int]]:
        """Moves of the hands during the last frame, and index of the player"""
        hands = [(hand, p.index) for p in self.players for hand in p.hands]
        return [
            (hand.previous, hand.position, index)
            for hand, index in hands + [(self.mouse, self.players[0].index)]
            if hand.visible and hand.previous is not None
        ]

    def update(self, dt: float, mouse: Optional[Tuple[float, float]] = None) -> None:
        """
        :param mouse: Position on the screen, None if no button is pressed
        """
        self.elapsed += dt
        if self.body_control is not None:
            self.body_control.process_webcam()
            self._read_camera()
        if len(self.players) > 1:
            self.players = [p for p in self.players if p.age < LEAVE_DELAY] or [
                min(self.players, key=lambda player: player.age)
            ]
        for player, place in zip(self.players, self._places()):
            player.update(dt, *place)
        if mouse is None:
            self.mouse = Hand()
        else:
            self.mouse.see(Vector(mouse), 0.0, 1.0)
            self.mouse.update(dt)
        seen = any(hand.visible for hand in self.hands + [self.mouse])
        self.hands_missing = 0.0 if seen else self.hands_missing + dt

    def _places(self) -> List[Tuple[float, float]]:
        """Center and reach of each player on the screen: same order as in the mirror"""
        if len(self.players) == 1:
            return [(0.5, 1.0)]
        first, second = self.players
        # Anchors are stable: no exchange when the players only lean
        left, right = SHARED_CENTERS
        if first.anchor.x > second.anchor.x:
            left, right = right, left
        return [(left, SHARED_REACH), (right, SHARED_REACH)]

    def _read_camera(self) -> None:
        # In this order, as they are updated by another thread
        people = getattr(self.body_control, "last_people", None)
        selected = getattr(self.body_control, "last_keypoints", None)
        if people is None:  # Only one person is supported by this camera
            people = selected
        if people is None or len(people) == 0 or people is self.people:
            return
        self.people = people
        everybody = [selected] if people is selected else people
        elapsed = min(max(self.elapsed, 0.03), MAX_INTERVAL)
        self.interval += 0.3 * (elapsed - self.interval)
        self.elapsed = 0.0
        others = []
        mirrored = []
        for person in everybody:
            keypoints = [(IMAGE_WIDTH - x, y, c) for x, y, c in person]
            if len(self.players) == 1 and person is selected:
                self.players[0].see(keypoints, self.interval)
            else:
                others.append(keypoints)
            mirrored.append(keypoints)
        if len(self.players) > 1:
            self._follow_players(mirrored)
        else:
            self._look_for_player(others)

    def _follow_players(self, people) -> None:
        """Each player is the closest person to their previous position"""
        pairs = []
        for index, keypoints in enumerate(people):
            position = locate(keypoints)
            if position is not None:
                for player in self.players:
                    distance = position.distance_to(player.position) / player.unit
                    if distance < NEW_PLAYER_DISTANCE:
                        pairs.append((distance, index, player))
        used = set()
        for _, index, player in sorted(pairs, key=lambda pair: pair[0]):
            if index not in used and player not in used:
                used |= {index, player}
                player.see(people[index], self.interval)

    def _look_for_player(self, people) -> None:
        """Somebody next to the first player joins by raising a hand"""
        ready = [p for p in map(self._get_ready_position, people) if p is not None]
        if not ready:
            self.candidate_poses = max(0, self.candidate_poses - 1)
            return
        first = self.players[0]
        reference = self.candidate if self.candidate_poses else first.position
        position = min(ready, key=reference.distance_to)
        if self.candidate_poses and (
            position.distance_to(self.candidate) > NEW_PLAYER_DISTANCE * first.unit
        ):
            self.candidate_poses = 0  # Somebody else
        self.candidate = position
        self.candidate_poses += 1
        if self.candidate_poses >= JOIN_POSES:
            self.candidate_poses = 0
            player = Player(1 - first.index, self.size)
            player.position = player.anchor = Vector(position)
            player.unit = first.unit  # Measured at the next image
            player.age = LOST_PLAYER_DELAY + 0.01
            # Comes from the side
            player.center = 1.2 if position.x > first.position.x else -0.2
            player.reach = SHARED_REACH
            self.players.append(player)

    def _get_ready_position(self, keypoints) -> Optional[Vector]:
        first = self.players[0]
        position = locate(keypoints)
        if position is None or first.position is None:
            return None
        unit = measure_shoulders([keypoints[index] for index in SHOULDERS])[1]
        if unit < MIN_RELATIVE_SIZE * first.unit:
            return None
        if position.distance_to(first.position) < MIN_DISTANCE * first.unit:
            return None
        hands = [find_hand(keypoints, side) for side in (0, 1)]
        lowest = position.y + MAX_HAND_HEIGHT * unit
        if any(hand is not None and hand.y < lowest for hand in hands):
            return position
        return None

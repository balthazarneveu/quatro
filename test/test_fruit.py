import random

import numpy as np
import pygame
import pytest

from quatro.control.hands_control import (
    IMAGE_WIDTH,
    LOST_HANDS_DELAY,
    REACH_DOWN,
    REACH_UP,
    REACH_X,
    SHOULDERS_Y,
    HandsControl,
    find_hand,
)
from quatro.control.properties import WEBCAM
from quatro.games import fruit_ninja
from quatro.games.common import SCORE, WIN
from quatro.games.fruit_world import (
    BOMB,
    BOMB_POINTS,
    COMBO,
    DURATION,
    EXPLOSION,
    FRENZY,
    GOLDEN,
    HEIGHT,
    SLICE,
    START,
    TIME_OUT,
    Fruit,
    FruitWorld,
)

SIZE = (720.0, HEIGHT)
SHOULDERS_CENTER = (320, 220)
UNIT = 110  # Pixels between the shoulders


def create_pose(hands, wrists=0.8, elbows=0.8, shoulders=0.8):
    """Keypoints (not mirrored) of a player with the hands at these screen positions"""
    keypoints = np.zeros((17, 3))
    x, y = SHOULDERS_CENTER
    keypoints[0] = (x, y - 80, shoulders)
    for side, hand in enumerate(hands):
        # Left of the screen = left shoulder = right of the image
        shoulder = np.array((x + (0.5 - side) * UNIT, y))
        dx = (hand[0] / SIZE[0] - 0.5) * 2 * REACH_X
        dy = hand[1] / SIZE[1] - SHOULDERS_Y
        dy *= REACH_UP / SHOULDERS_Y if dy < 0 else REACH_DOWN / (1 - SHOULDERS_Y)
        tip = np.array((x - dx * UNIT, y + dy * UNIT))
        elbow = (shoulder + tip) / 2
        wrist = elbow + (tip - elbow) / 1.35
        keypoints[5 + side] = (*shoulder, shoulders)
        keypoints[7 + side] = (*elbow, elbows)
        keypoints[9 + side] = (*wrist, wrists)
    return keypoints


class FakeBody:
    def __init__(self, keypoints=None):
        self.last_keypoints = keypoints
        self.released = False

    def process_webcam(self):
        pass

    def release_resources(self):
        self.released = True


def test_hands_are_mirrored_and_reach_their_target():
    left, right = (150, 300), (600, 900)
    body = FakeBody(create_pose((left, right)))
    control = HandsControl(SIZE, body)
    control.update(1 / 60)
    assert control.hands[0].position.distance_to(left) < 2
    assert control.hands[1].position.distance_to(right) < 2
    assert control.segments == [] or all(a == b for a, b in control.segments)
    # A fast move between two images of the camera is drawn continuously
    body.last_keypoints = create_pose(((600, 400), right))
    path = []
    for _ in range(12):
        control.update(1 / 60)
        path += control.segments[:1]
    assert control.hands[0].position.distance_to((600, 400)) < 2
    assert all(a[1] == b[0] for a, b in zip(path, path[1:]))
    assert max(a.distance_to(b) for a, b in path) < 250


def test_wrists_not_visible():
    pose = create_pose(((150, 300), (600, 900)), wrists=0.0)
    control = HandsControl(SIZE, FakeBody(pose))
    control.update(1 / 60)
    for hand, target in zip(control.hands, ((150, 300), (600, 900))):
        assert hand.visible and hand.position.distance_to(target) < 60
    hidden = create_pose(((150, 300), (600, 900)), wrists=0.0, elbows=0.0)
    assert find_hand(hidden, 0) is None
    # Keeps working, but the game waits for the hands
    control.body_control.last_keypoints = hidden
    for _ in range(int((LOST_HANDS_DELAY + 1) * 60)):
        control.body_control.last_keypoints = hidden.copy()
        control.update(1 / 60)
    assert control.player_visible and not control.hands_visible


def test_player_leaves():
    control = HandsControl(SIZE, FakeBody())
    control.update(1 / 60)
    assert not control.player_visible
    control.body_control.last_keypoints = create_pose(((150, 300), (600, 900)))
    control.update(1 / 60)
    assert control.player_visible and control.hands_visible
    for _ in range(180):
        control.update(1 / 60)
    assert not control.player_visible and not control.joints


def test_left_and_right_confused():
    pose = create_pose(((150, 300), (600, 900)))
    control = HandsControl(SIZE, FakeBody(pose))
    control.update(1 / 60)
    swapped = pose.copy()
    swapped[[7, 8, 9, 10]] = pose[[8, 7, 10, 9]]
    control.body_control.last_keypoints = swapped
    for _ in range(10):
        control.update(1 / 60)
    assert control.hands[0].position.distance_to((150, 300)) < 5


def create_started_world(*fruits):
    world = FruitWorld()
    world.started = True
    world.fruits = list(fruits)
    return world


def names(events):
    return [event.name for event in events]


def test_start_by_slicing():
    world = FruitWorld()
    for _ in range(600):
        world.update(1 / 60)
    assert not world.started and world.time == 0 and len(world.fruits) == 1
    fruit = world.fruits[0]
    still = [((fruit.x, fruit.y), (fruit.x + 1, fruit.y))]
    assert world.update(1 / 60, still) == []
    fast = [((0, fruit.y - 50), (700, fruit.y + 50))]  # Goes through the fruit
    assert names(world.update(1 / 60, fast)) == [SLICE, START]
    assert world.started and world.points == 0


def test_combo():
    world = create_started_world(*[Fruit("kiwi", 150 * i, 500) for i in range(1, 5)])
    events = world.update(1 / 60, [((0, 500), (700, 500))])
    assert names(events) == [SLICE] * 4 and world.points == 4
    for _ in range(60):
        events += world.update(1 / 60)
    assert names(events).count(COMBO) == 1 and world.points == 7


def test_bomb_is_not_the_end():
    world = create_started_world(Fruit(BOMB, 300, 500))
    world.points = 10
    assert world.update(1 / 60, [((0, 555), (700, 555))]) == []  # Close: forgiven
    assert names(world.update(1 / 60, [((0, 500), (700, 500))])) == [EXPLOSION]
    assert world.points == 10 - BOMB_POINTS and not world.over


def test_golden_fruit():
    world = create_started_world(Fruit(GOLDEN, 300, 500), Fruit(BOMB, 600, 900))
    assert FRENZY in names(world.update(1 / 60, [((0, 500), (400, 500))]))
    assert world.frenzy > 0 and world.fruits == []


def test_time_stops_without_hands():
    world = create_started_world()
    for _ in range(300):
        world.update(1 / 60, playing=False)
    assert world.time == 0 and world.fruits == []


class Player:
    """Sees the fruits with a delay, moves at a limited speed, misses a part of them"""

    def __init__(self, speed=1100.0, skill=0.8):
        self.speed, self.skill = speed, skill
        self.hands = [pygame.Vector2(200, 800), pygame.Vector2(520, 800)]
        self.goals = [None, None]
        self.decided = {}

    def update(self, world, dt):
        reachable = [f for f in world.fruits if 200 < f.y < 950 and f.kind != BOMB]
        for index, hand in enumerate(self.hands):
            goal = self.goals[index]
            if goal is None or hand.distance_to(goal) < 5:
                side = [f for f in reachable if (f.x < SIZE[0] / 2) == (index == 0)]
                fruits = [
                    f
                    for f in side
                    if self.decided.setdefault(f.spin, random.random()) < self.skill
                    or f.floating
                ]
                if not fruits:
                    self.goals[index] = None
                    continue
                fruit = min(fruits, key=lambda f: hand.distance_to((f.x, f.y)))
                move = pygame.Vector2(fruit.x, fruit.y) - hand
                move = move.normalize() if move.length() > 1 else pygame.Vector2(1, 0)
                # Goes past the fruit, with some imprecision
                goal = pygame.Vector2(fruit.x, fruit.y) + 130 * move
                goal += (random.gauss(0, 45), random.gauss(0, 45))
                goal.x = min(max(goal.x, 50), 670)
                self.goals[index] = goal
            hand.move_towards_ip(goal, self.speed * dt)


def play_with_camera(seed, speed, skill, period=6, **pose):
    """The whole chain: player, slow camera, hands, game"""
    random.seed(seed)
    world, player = FruitWorld(), Player(speed, skill)
    body = FakeBody()
    control = HandsControl(SIZE, body)
    frame = 0
    while not world.over and frame < 60 * (DURATION + 30):
        player.update(world, 1 / 60)
        if frame % period == 0:  # 10 images per second by default
            noise = np.zeros((17, 3))
            noise[:, :2] = np.random.default_rng(frame).normal(0, 2, (17, 2))
            body.last_keypoints = create_pose(player.hands, **pose) + noise
        control.update(1 / 60)
        world.update(1 / 60, control.segments, control.hands_visible)
        frame += 1
    return world


@pytest.mark.parametrize("seed", range(5))
def test_game_can_be_won_by_a_slow_player(seed):
    assert play_with_camera(seed, speed=900, skill=0.7).won


def test_game_can_be_won_without_the_wrists():
    assert play_with_camera(1, speed=1100, skill=0.8, wrists=0.0).won


def test_game_can_be_won_with_a_slow_camera():
    assert play_with_camera(1, speed=1100, skill=0.8, period=12).won


def test_doing_nothing_is_not_enough():
    world = create_started_world()
    events = []
    while not world.over:
        # Hands trembling in the middle of the screen
        y = 600 + random.uniform(-1, 1)
        events += world.update(1 / 60, [((300, 600), (300, y)), ((500, 600), (500, y))])
    assert names(events) == [TIME_OUT] and world.points == 0


class FakeClock:
    def tick(self, _fps=0):
        return 1000 / 30


def test_win_in_front_of_the_camera(monkeypatch):
    random.seed(1)

    class PlayingBody(FakeBody):
        world, frame = None, 0

        def process_webcam(self):
            self.frame += 1
            player.update(self.world, 1 / 30)
            if self.frame % 3 == 0:
                self.last_keypoints = create_pose(player.hands)

    body, player = PlayingBody(), Player()

    def create_world(width):
        body.world = FruitWorld(width)
        return body.world

    monkeypatch.setattr(pygame.time, "Clock", FakeClock)
    monkeypatch.setattr(fruit_ninja, "FruitWorld", create_world)
    monkeypatch.setattr(fruit_ninja, "create_camera_controller", lambda: body)
    context = fruit_ninja.launch_fruit_ninja(
        (180, 320), audio=False, controller=(WEBCAM,)
    )
    assert context[WIN] and context[SCORE] > 0 and body.released


def test_pose_is_inside_the_image():
    """The gestures needed by the game can be seen by the camera"""
    pose = create_pose(((60, 200), (660, 1000)))
    assert (pose[:, 0] >= 0).all() and (pose[:, 0] <= IMAGE_WIDTH).all()
    assert (pose[:, 1] >= 0).all() and (pose[:, 1] <= 480).all()

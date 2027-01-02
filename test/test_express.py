"""The train race on three tracks"""

import random

import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games.express import ExpressScene
from quatro.games.express_world import (
    BARRIER,
    BOUNCE,
    BUMP,
    LANE,
    LEAP,
    LOG,
    NUM_WAGONS,
    OVER,
    RIBBON,
    ROW_STEP,
    SPEED,
    WARN_JUMP,
    WARN_SIDE,
    Row,
    Track,
)

DT = 1 / 30


@pytest.fixture(autouse=True)
def seed():
    random.seed(0)


def drive(track, duration, **gestures):
    events = []
    for _ in range(round(duration / DT)):
        events += track.update(DT, **gestures)
    return events


def create_track(*kinds):
    """A single row of obstacles, far enough, at full speed"""
    track = Track(60)
    track.next_row = track.length
    drive(track, 4)
    if kinds:
        track.rows = [Row(track.position + 3 * SPEED, list(kinds))]
    return track


@pytest.mark.parametrize("duration", [60, 110])
def test_idle_race(duration):
    track = Track(duration)
    events = drive(track, duration + 4)
    assert events.count(RIBBON) == 1
    assert track.speed < 1
    # The obstacles leave somebody who does not move alone
    assert 1 <= events.count(BUMP) <= 0.5 * track.num_rows


def test_lanes():
    track = create_track()
    drive(track, 1, side=0.6)
    assert track.lane == 2 and track.x == pytest.approx(LANE, abs=0.3)
    drive(track, 1, side=0.33)  # Hysteresis
    assert track.lane == 2
    drive(track, 1, side=0.1)
    assert track.lane == 1
    drive(track, 1, side=0.33)
    assert track.lane == 1
    drive(track, 1, side=-1.0)
    assert track.lane == 0


def test_barrier():
    track = create_track(None, BARRIER, None)
    events = drive(track, 4)
    assert WARN_SIDE in events and BUMP in events
    track = create_track(None, BARRIER, None)
    assert BUMP not in drive(track, 2.7) + drive(track, 1, side=1.0)


@pytest.mark.parametrize("advance", [1.4, 0.8, 0.2])
def test_jump(advance):
    """A short gesture, with a wide tolerance"""
    track = create_track(LOG, LOG, LOG)
    events = drive(track, 3 - advance) + drive(track, 0.1, arms=True) + drive(track, 3)
    assert WARN_JUMP in events and LEAP in events and OVER in events
    assert BOUNCE not in events


def test_arms_already_up():
    track = create_track(LOG, LOG, LOG)
    assert OVER in drive(track, 4, arms=True)


def test_forgotten_jump():
    track = create_track(LOG, LOG, LOG)
    assert BOUNCE in drive(track, 4)
    assert track.speed > 0.6 * SPEED


@pytest.mark.parametrize("seed_", range(8))
def test_rows_are_always_possible(seed_):
    random.seed(seed_)
    track = Track(110)
    rows = {}
    while not track.finished:
        track.update(DT)
        for row in track.rows:
            if row.position not in rows:  # Seen early
                assert row.position - track.position > 4 * SPEED
                rows[row.position] = row, list(row.kinds)
    positions = sorted(rows)
    assert len(rows) > 15
    assert all(b - a >= ROW_STEP - 1 for a, b in zip(positions, positions[1:]))
    for row, kinds in rows.values():
        assert any(kind != BARRIER for kind in kinds)
        assert not track.in_tunnel(row.position, 30)


def test_wagons_follow_the_engine():
    track = create_track()
    track.wagons = 4
    drive(track, 0.4, side=1.0)
    places = track.wagon_places()
    assert len(places) == 4
    xs = [x for _, x, _ in places]
    assert track.x > xs[0] > xs[-1]
    drive(track, 2, side=1.0)
    assert track.wagon_places()[-1][1] == pytest.approx(LANE, abs=0.3)


def create_scene(short=True):
    pygame.init()
    screen = pygame.display.set_mode((180, 320))
    body = FakeBody()
    return ExpressScene(screen, body, short=short), body


def play(scene, body, duration, autopilot=True, visible=True):
    for frame in range(round(duration / DT)):
        if scene.finished:
            break
        body.visible = visible
        if autopilot:
            scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
        if frame % 15 == 0:
            scene.draw()


def test_autopilot():
    scene, body = create_scene()
    play(scene, body, 75)
    track = scene.track
    assert scene.finished and scene.won and scene.stars == 3
    assert track.wagons == NUM_WAGONS and track.bumps == 0
    assert track.jumps >= 3 and track.avoided >= 3
    assert 50 < scene.play_time < 66


def test_idle_player():
    scene, body = create_scene()
    play(scene, body, 80, autopilot=False)
    assert scene.finished and scene.won


def test_player_leaves_and_comes_back():
    scene, body = create_scene()
    play(scene, body, 10)
    play(scene, body, 6, visible=False)
    assert not scene.playing and not scene.over
    position = scene.track.position
    play(scene, body, 5)
    assert scene.playing and scene.track.position > position + 50

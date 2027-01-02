import pygame
import pytest

from quatro.control.camera.fake import FakeBody
from quatro.games import fox_world as world
from quatro.games.fox import FoxScene
from quatro.games.fox_world import River

STEP = 1 / 30


def travel(river, until=None, **moves):
    """Returns the events. moves: functions of the river"""
    events = []
    while not river.finished and not (until and until(river)):
        values = {name: move(river) for name, move in moves.items()}
        events += river.update(STEP, **values)
        assert river.clock < 130
    return events


def names(events):
    return [name for name, _ in events]


@pytest.mark.parametrize("duration, longest", ((60, 75), (120, 125)))
def test_idle_child_sees_everything(duration, longest):
    for _ in range(10):
        river = River(duration)
        seen = names(travel(river))
        assert river.time < longest
        assert river.climbs == len(river.falls) and river.leaps == 0
        assert len(river.friends) == 4
        for event in (world.RAIN, world.SUN, world.SHOOK, world.ARRIVED, world.OPENED):
            assert event in seen
        assert river.opening == 1 and river.rainbow > 0.9


def test_stones_can_be_reached():
    for _ in range(20):
        for row in River(60).rows:
            assert all(abs(x) <= world.REACH + 20 for x in row.places)
            if row.friend is not None:
                assert all(abs(x - row.friend_place) > 60 for x in row.places)


def test_side_chooses_the_stone_and_golden_leaves():
    def side(river):
        row = river.rows[min(river.row + 1, len(river.rows) - 1)]
        return 0 if row.gold is None else row.places[row.gold] / world.REACH

    river = River(60)
    count = sum(row.gold is not None for row in river.rows)
    travel(river, side=side)
    assert river.golds == count > 15


def test_jump_over_the_waterfalls():
    def near(river):
        return river.row + 1 < len(river.rows) and river.rows[river.row + 1].climb > 0

    river, idle = River(60), River(60)
    assert names(travel(river, jump=near)).count(world.JUMPED) == len(river.falls)
    travel(idle)
    assert river.climbs == 0 and river.time < idle.time


def test_early_jump_counts():
    river = River(60)
    travel(river, until=lambda r: r.rows[r.row + 1].climb > 0 or r.state == world.HOP)
    fall = next(i for i, row in enumerate(river.rows) if row.climb)
    travel(river, until=lambda r: r.row == fall - 2 and r.state == world.HOP)
    river.update(STEP, jump=True)
    travel(river, until=lambda r: r.row == fall)
    assert river.leaps == 1


def test_shelter_and_shake():
    still, lively = River(60), River(60)
    for river in (still, lively):
        travel(river, until=lambda r: r.state == world.SHELTER)
        assert river.raining and river.wet > 0.3
    events = travel(
        lively, until=lambda r: r.state == world.SHAKE, crouch=lambda _: 0.9
    )
    assert world.SNUGGLE in names(events) and not lively.raining
    travel(still, until=lambda r: r.state == world.SHAKE)
    assert not still.snuggled
    times = []
    for river, moving in ((still, 0.0), (lively, 1.0)):
        start = river.time
        travel(river, until=lambda r: r.state != world.SHAKE, moving=lambda _: moving)
        times.append(river.time - start)
        assert river.wet == 0
    assert times[1] < times[0] - 1


def test_open_arms_part_the_water():
    times = []
    for opened in (0.0, 1.0):
        river = River(60)
        travel(river, until=lambda r: r.state == world.OPENING)
        start = river.time
        travel(river, until=lambda r: r.met, opened=lambda _: opened)
        times.append(river.time - start)
    assert times[1] < 4 < times[0] < 10


def test_nothing_happens_without_the_child():
    river = River(60)
    for _ in range(300):
        river.update(STEP, playing=False)
    assert river.row == 0 and river.time == 0


@pytest.mark.parametrize("mode", ("autopilot", "idle", "leaves"))
def test_scene(mode):
    pygame.init()
    screen = pygame.display.set_mode((360, 640))
    body = FakeBody()
    scene = FoxScene(screen, body, short=True)
    frames = 0
    while not scene.finished:
        if mode != "idle":
            scene.autopilot(body)
        body.visible = mode != "leaves" or not 20 < frames * STEP < 28
        body.step(STEP)
        scene.update(STEP)
        if frames % 15 == 0:
            scene.draw()
        frames += 1
        assert frames * STEP < 110
    assert scene.won
    if mode == "autopilot":
        assert scene.river.leaps == len(scene.river.falls)
        assert scene.river.snuggled and scene.river.golds > 12

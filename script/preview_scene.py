"""Play a world without display nor camera, with its autopilot: contact sheet and timings.

python script/preview_scene.py unicorn --output /tmp/unicorn.png --shots 12
"""

import argparse
import os
import random
import statistics
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from quatro.control.camera.fake import FakeBody  # noqa: E402
from quatro.games.worlds import WORLDS  # noqa: E402

DT = 1 / 30  # The simulation is not slower than the real game

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("world", choices=list(WORLDS))
    parser.add_argument("-o", "--output")
    parser.add_argument("-s", "--shots", type=int, default=12)
    parser.add_argument("-l", "--long", action="store_true", help="Played alone")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--idle", action="store_true", help="The player does nothing")
    parser.add_argument("--zoom", type=float, default=0.5, help="Of the pictures")
    args = parser.parse_args()
    random.seed(args.seed)
    pygame.init()
    screen = pygame.display.set_mode((720, 1280))
    body = FakeBody()
    start = time.perf_counter()
    scene = WORLDS[args.world].load_class()(screen, body, short=not args.long)
    print(f"loaded in {time.perf_counter() - start:.1f} s")
    expected = getattr(scene, "duration", 60.0) + 4
    shots, draws, updates = [], [], []
    elapsed = 0.0
    while not scene.finished and elapsed < 300:
        if not args.idle:
            scene.autopilot(body)
        body.step(DT)
        start = time.perf_counter()
        scene.update(DT)
        middle = time.perf_counter()
        # Drawing is slow: 15 images per second are enough to measure it
        if round(elapsed / DT) % 2 == 0:
            scene.draw()
            draws.append(1000 * (time.perf_counter() - middle))
        updates.append(1000 * (middle - start))
        if elapsed >= (len(shots) + 0.5) * expected / args.shots:
            if len(shots) < args.shots:
                scene.draw()
                shots.append(pygame.transform.smoothscale_by(screen, args.zoom))
        elapsed += DT
    print(f"finished={scene.finished} won={scene.won} after {elapsed:.0f} s")
    for name, values in (("update", updates), ("draw", draws)):
        values.sort()
        p99 = values[int(0.99 * len(values))]
        mean = statistics.mean(values)
        print(f"{name}: mean {mean:.1f} ms, p99 {p99:.1f} ms, max {values[-1]:.1f} ms")
    with open("/proc/self/status") as file:
        print(next(line for line in file if line.startswith("VmRSS")).strip())
    if args.output and shots:
        columns = min(len(shots), 6)
        rows = -(-len(shots) // columns)
        width, height = shots[0].get_size()
        sheet = pygame.Surface((columns * width, rows * height))
        for index, shot in enumerate(shots):
            row, column = divmod(index, columns)
            sheet.blit(shot, (column * width, row * height))
        pygame.image.save(sheet, args.output)
        print(args.output)

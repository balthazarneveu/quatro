"""Paint the largest landscapes in advance, so that their worlds open quickly.

To run after each change of the code of the games. Otherwise the first player waits.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import random  # noqa: E402
import time  # noqa: E402

import pygame  # noqa: E402

from quatro.games.adventure import clear_caches  # noqa: E402
from quatro.games.bird_world import RIVERS  # noqa: E402
from quatro.games.worlds import WORLDS  # noqa: E402
from quatro.system import disk_cache  # noqa: E402

SIZE = (720, 1280)  # Of the screen
VARIANTS = {"bird": len(RIVERS)}
VARIANTS.update(
    dict.fromkeys(
        ("plane", "giant", "pizza", "paint", "panda", "camel", "sphinx", "raft"), 1
    )
)


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode(SIZE)
    disk_cache.saving = True
    choose = random.randrange
    for name, count in VARIANTS.items():
        for variant in range(count):
            # The course asks for a random river
            random.randrange = lambda *args: (
                variant if args == (len(RIVERS),) else choose(*args)
            )
            for short in (True, False):
                clear_caches()
                start = time.perf_counter()
                WORLDS[name].load_class()(screen, None, short=short)
                print(name, variant, short, f"{time.perf_counter() - start:.1f} s")
    random.randrange = choose


if __name__ == "__main__":
    main()

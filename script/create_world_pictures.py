"""Round pictures of the worlds, shown in the magic tunnel: taken from the games themselves.

python script/create_world_pictures.py unicorn
"""

import argparse
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from quatro.control.camera.fake import FakeBody  # noqa: E402
from quatro.games.adventure import PICTURES  # noqa: E402
from quatro.games.worlds import WORLDS  # noqa: E402

SIZE = 300
DT = 1 / 30
# Time of the picture in seconds, center and width relative to the width of the screen
VIEWS = {
    "tiger": (30.0, 0.5, 0.95, 0.95),
    "moto": (4.0, 0.5, 0.95, 0.8),
    "train": (6.5, 0.5, 0.9, 1.0),
    "bunny": (6.0, 0.5, 1.15, 0.75),
    "fruit": (1.0, 0.5, 0.92, 0.6),
    "unicorn": (57.0, 0.5, 1.42, 0.7),
    "butterfly": (9.0, 0.4, 0.75, 0.75),
    "turtle": (26.0, 0.5, 0.85, 0.85),
    "fireflies": (39.0, 0.5, 0.75, 0.95),
    "penguin": (20.0, 0.36, 1.13, 0.66),
    "frog": (12.0, 0.66, 0.98, 0.68),
    "rocket": (2.3, 0.5, 1.0, 0.76),
    "scooter": (8.1, 0.5, 0.9, 0.75),
    "express": (13.0, 0.5, 1.05, 0.95),
    "statue": (57.0, 0.5, 0.74, 0.92),
    "guitar": (36.6, 0.5, 0.66, 0.86),
    "plane": (12.3, 0.38, 1.05, 0.74),
    "bird": (31.5, 0.46, 0.88, 0.9),
    "tightrope": (29.0, 0.5, 1.08, 0.9),
    "orchestra": (31.0, 0.5, 0.68, 0.95),
    "dance": (54.0, 0.5, 0.78, 0.95),
    "snow": (57.2, 0.5, 0.92, 1.0),
    "roofs": (53.5, 0.52, 1.03, 0.8),
    "savanna": (12.4, 0.47, 1.0, 0.8),
    "weather": (44, 0.5, 0.98, 1.0),
    "paint": (7, 0.46, 0.66, 0.92),
    "giant": (27.5, 0.5, 0.7, 1.0),
    "pizza": (46.5, 0.5, 1.1, 1.0),
    "surf": (28.5, 0.5, 0.72, 0.95),
    "dino": (42.5, 0.5, 0.95, 0.98),
    "panda": (56.0, 0.5, 0.98, 0.98),
    "raindrop": (7.5, 0.4, 0.75, 0.8),
    "koala": (1.0, 0.47, 0.74, 0.88),
    "dolphin": (56.3, 0.5, 0.45, 0.88),
    "whale": (23.0, 0.5, 1.2, 1.0),
    "rooster": (37.0, 0.5, 0.8, 0.98),
    "shoal": (60.0, 0.5, 0.74, 1.0),
    "fox": (54.0, 0.5, 0.98, 1.0),
    "snails": (7.0, 0.5, 0.95, 0.98),
    "mushroom": (36.6, 0.37, 1.02, 0.72),
    "elephant": (51.0, 0.5, 0.93, 0.98),
    "camel": (20.0, 0.41, 0.93, 0.8),
    "zebra": (21.5, 0.44, 0.92, 0.78),
    "sphinx": (31.3, 0.5, 0.83, 0.9),
    "raft": (5.0, 0.52, 0.86, 0.95),
    "morning": (37.0, 0.47, 0.83, 0.85),
}
DEFAULT_VIEW = (9.0, 0.5, 1.0, 0.9)


def take_picture(name: str) -> pygame.Surface:
    time, x, y, width = VIEWS.get(name, DEFAULT_VIEW)
    random.seed(3)
    screen = pygame.display.set_mode((720, 1280))
    body = FakeBody()
    scene = WORLDS[name].load_class()(screen, body, short=True)
    if hasattr(scene, "choice"):  # The first character, without waiting
        scene.choice.choose(0)
        scene.choice._loader.join()
        while not scene.choice.done:
            scene.update(DT)
    for _ in range(round(time / DT)):
        scene.autopilot(body)
        body.step(DT)
        scene.update(DT)
    scene.draw()
    rect = pygame.Rect(0, 0, width * 720, width * 720)
    rect.center = (x * 720, y * 720)
    view = pygame.Surface(rect.size)
    view.blit(screen, (0, 0), rect)
    image = pygame.transform.smoothscale(view, (SIZE, SIZE)).convert_alpha()
    mask = pygame.Surface((4 * SIZE, 4 * SIZE), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255), (2 * SIZE, 2 * SIZE), 2 * SIZE)
    mask = pygame.transform.smoothscale(mask, (SIZE, SIZE))
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("worlds", nargs="*", default=list(WORLDS))
    args = parser.parse_args()
    pygame.init()
    PICTURES.mkdir(exist_ok=True)
    for world in args.worlds:
        pygame.image.save(take_picture(world), PICTURES / f"{world}.png")

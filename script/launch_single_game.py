from functools import partial

from quatro.control.properties import KEYBOARD, WEBCAM
from quatro.games.adventure import launch_adventure
from quatro.games.boat_rescue import launch_boat_rescue
from quatro.games.fruit_ninja import launch_fruit_ninja
from quatro.games.moto_race import launch_moto_race
from quatro.games.pose_train import launch_pose_train
from quatro.games.running_bunny import launch_running_bunny
from quatro.games.thirsty_lion import launch_thirsty_lion
from quatro.games.worlds import WORLDS, launch_world
from quatro.sound.voice import voice
from quatro.system.quit import QUIT
import pygame
import argparse
import sys

GAMES_LIST = {
    "adventure": launch_adventure,
    "bunny": launch_running_bunny,
    "lion": launch_thirsty_lion,
    "boat": launch_boat_rescue,
    "moto": launch_moto_race,
    "fruit": launch_fruit_ninja,
    "train": launch_pose_train,
}
for name in WORLDS:
    GAMES_LIST.setdefault(name, partial(launch_world, name))
GAMES_NAMES = list(GAMES_LIST.keys())


def populate_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("-g", "--game", type=str, default="lion", choices=GAMES_NAMES)
    parser.add_argument("-r", "--resolution", type=int, nargs=2, default=None)
    parser.add_argument("-d", "--debug", action="store_true")
    parser.add_argument("-m", "--mute", action="store_true")
    parser.add_argument(
        "-v", "--voice", action="store_true", help="Spoken instructions, in French"
    )
    parser.add_argument("-n", "--no-webcam", action="store_true")
    parser.add_argument("-l", "--log-performance", action="store_true")
    return parser


if __name__ == "__main__":
    parser = populate_parser()
    args = parser.parse_args(sys.argv[1:])
    game_func = GAMES_LIST[args.game]
    context = {}
    voice.enabled = args.voice
    controller = [KEYBOARD]
    if not args.no_webcam:
        controller.append(WEBCAM)
    while not context.get(QUIT, False):
        context = game_func(
            resolution=args.resolution,
            debug=args.debug,
            audio=not args.mute,
            controller=controller,
            log_performance=args.log_performance,
        )
    pygame.quit()

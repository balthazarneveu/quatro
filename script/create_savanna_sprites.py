"""Pictures of the savanna: the animals, the trees and the rocks are sculpted in 3D.

Each set of pictures is stored in a single image, described in index.json.
python script/create_savanna_sprites.py lion_run zebra_run
"""

import argparse
import json
import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"  # The game may be running

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from quatro.graphics.animation import savanna_animals as animals  # noqa: E402
from quatro.graphics.animation import savanna_plants as plants  # noqa: E402
from quatro.graphics.animation.savanna_sprites import FOLDER, INDEX  # noqa: E402

cv2.setNumThreads(1)
LIMIT = 2000  # Width of the images
MARGIN = 2
QUALITY = 93
LION_SCALE = 8.6  # Pixels per unit
LION_PHASES, LION_YAWS = 12, (0, 12, 24)
LEAP_STEPS, LEAP_YAWS = 7, (0, 14)


def lion(pose: dict, yaw: float, pitch: float = 28.0):
    shape = animals.create_lion(animals.LionPose(**pose))
    return shape.render((460, 560), LION_SCALE, yaw, pitch, 0.7)


def animal(name: str, gait: str, phase: float, scale: float, yaw: float, pitch: float):
    shape = animals.create_animal(name, gait, phase)
    return shape.render((420, 480), scale, yaw, pitch, 0.8)


def sculpt(name: str, arguments: tuple, scale: float, yaw=0.0, pitch=8.0):
    module = animals if hasattr(animals, name) else plants
    shape = getattr(module, name)(*arguments)
    stone = any(word in name for word in ("kopje", "rock", "mound", "baobab"))
    grain = 0.45 if stone else 0.0
    return shape.render((640, 560), scale, yaw, pitch, 0.85, grain=grain)


def grass(*arguments):
    return plants.create_grass(*arguments)


def list_sets() -> dict:
    """name: (pixels per unit, height of the ground in the image, [(function, arguments)])"""
    sets = {}
    poses = [
        (dict(gait="run", phase=k / LION_PHASES, tail=k / LION_PHASES), yaw)
        for yaw in LION_YAWS
        for k in range(LION_PHASES)
    ]
    sets["lion_run"] = LION_SCALE, 0.7, [(lion, pose) for pose in poses]
    poses = [
        (dict(gait="leap", leap=k / (LEAP_STEPS - 1), tail=0.5 * k / LEAP_STEPS), yaw)
        for yaw in LEAP_YAWS
        for k in range(LEAP_STEPS)
    ]
    sets["lion_leap"] = LION_SCALE, 0.7, [(lion, pose) for pose in poses]
    # On the rock: looks around, breathes in, then roars
    poses = [
        (dict(gait="stand", tail=k / 8, wind=0.35, gaze=(4, 8)), 50, 20)
        for k in range(8)
    ]
    for roar, wind in ((-0.6, 0.3), (-1.0, 0.3), (0.55, 0.7)):
        poses.append((dict(gait="stand", roar=roar, wind=wind), 50, 20))
    for k in range(4):
        roar = (1.0, 0.94)[k % 2]
        poses.append((dict(gait="stand", roar=roar, tail=k / 4, wind=1.15), 50, 20))
    sets["lion_roar"] = LION_SCALE, 0.7, [(lion, pose) for pose in poses]
    for name, near, far in (
        ("impala", 6.5, 4.0),
        ("zebra", 6.0, 4.0),
        ("giraffe", 4.0, 3.2),
        ("elephant", 4.4, 3.8),
    ):
        runs = [(name, "run", k / 8, near, 13, 17) for k in range(8)]
        sets[f"{name}_run"] = near, 0.8, [(animal, pose) for pose in runs]
        walks = [(name, "walk", k / 8, far, 82, 8) for k in range(8)]
        sets[f"{name}_walk"] = far, 0.8, [(animal, pose) for pose in walks]
        stills = [("drink", 76), ("drink", 128), ("stand", 142), ("stand", 100)]
        stills = [(name, gait, 0.1, far, yaw, 12) for gait, yaw in stills]
        sets[f"{name}_still"] = far, 0.8, [(animal, pose) for pose in stills]

    def add(name, function, all_arguments, scale, yaw=0.0, pitch=8.0):
        pictures = [
            (sculpt, (function, arguments, scale, yaw, pitch))
            for arguments in all_arguments
        ]
        sets[name] = scale, 0.85, pictures

    flights = [(True, k / 8) for k in range(8)]
    add("flamingo_fly", "create_flamingo", flights, 5.0, 50, 12)
    stills = (False,), (False, 0, True)
    add("flamingo_still", "create_flamingo", stills, 5.0, 80, 8)
    add("meerkat", "create_meerkat", ((False,), (True,)), 8.0, 165, 8)
    for state in (False, True):
        end = "green" if state else "dry"
        trees = [(seed, state) for seed in (1, 4)]
        add(f"acacia_{end}", "create_acacia", trees, 6.2)
        add(f"baobab_{end}", "create_baobab", [(state,)], 6.0)
        add(f"bush_{end}", "create_bush", [(state, 1), (state, 2)], 7.0)
        add(f"kopje_{end}", "create_kopje", [(2, state)], 5.0)
        add(f"rock_{end}", "create_roar_rock", [(state,)], 10.0, 0, 30)
        tufts = [(state, bend / 2, seed) for seed in (1, 2) for bend in range(-1, 3)]
        sets[f"grass_{end}"] = 200 / 30, 0.975, [(grass, tuft) for tuft in tufts]
    kinds = [(state, kind) for state in (False, True) for kind in range(3)]
    add("flower", "create_flower", kinds, 9.0, 0, 30)
    add("log", "create_log", [()], 8.5, 90, 28)
    add("mound", "create_mound", [()], 7.0)
    return sets


def store(name: str, images: list, scale: float, ground: float) -> dict:
    """Same crop for all the images: keep their common origin"""
    images = np.array(images)
    alphas = images[..., 3].max(axis=0)
    rows, columns = (np.flatnonzero(alphas.max(axis=axis) > 8) for axis in (1, 0))
    height, width = alphas.shape
    top, bottom = max(rows[0] - MARGIN, 0), min(rows[-1] + MARGIN + 1, height)
    left, right = max(columns[0] - MARGIN, 0), min(columns[-1] + MARGIN + 1, width)
    if left == 0 or top == 0 or right == width or bottom == height:
        print(f"{name}: the picture is too small")
    images = images[:, top:bottom, left:right]
    high, wide = bottom - top, right - left
    per_row = min(len(images), LIMIT // wide)
    sheet = np.zeros((-(-len(images) // per_row) * high, per_row * wide, 4), np.uint8)
    for index, image in enumerate(images):
        row, column = divmod(index, per_row)
        place = slice(row * high, (row + 1) * high)
        sheet[place, column * wide : (column + 1) * wide] = image
    path = str(FOLDER / f"{name}.webp")
    bgra = cv2.cvtColor(sheet, cv2.COLOR_RGBA2BGRA)
    cv2.imwrite(path, bgra, [cv2.IMWRITE_WEBP_QUALITY, QUALITY])
    anchor = (width / 2 - left) / wide, (ground * height - top) / high
    return {
        "size": [int(wide), int(high)],
        "count": len(images),
        "anchor": [round(float(a), 4) for a in anchor],
        "width": round(float(wide / scale), 3),
    }


if __name__ == "__main__":
    sets = list_sets()
    parser = argparse.ArgumentParser()
    parser.add_argument("sets", nargs="*", default=list(sets))
    args = parser.parse_args()
    FOLDER.mkdir(exist_ok=True)
    index = json.loads(INDEX.read_text()) if INDEX.exists() else {}
    for name in args.sets:
        scale, ground, works = sets[name]
        images = [function(*arguments) for function, arguments in works]
        index[name] = store(name, images, scale, ground)
        print(name, index[name], flush=True)
        INDEX.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")

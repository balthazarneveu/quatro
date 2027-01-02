"""Does the player understand the games? Short summary of the diary of the sessions.

python script/analyse_sessions.py            # last session
python script/analyse_sessions.py FILE ...   # See quatro.system.session_log
"""

import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from quatro.system.session_log import FOLDER, PREFIX

REACTION = 4.0  # seconds, to answer after the gesture has been shown
ARMS = ("left_up", "right_up")
SIDES, LEANS = ("side_left", "side_right"), ("lean_left", "lean_right")
EXPECTED = {  # Gestures which answer to a pictogram
    "arms_up": ARMS,
    "left_right": ARMS,
    "flap": ("flap",),
    "swim": ("flap",),
    "windmill": ("flap",),
    "touch": ("flap", *ARMS),
    "show_hands": ("flap", *ARMS),
    "move_side": SIDES,
    "lean": LEANS,
    "turn_handlebars": LEANS,
    "plane": ("plane",),
    "crouch": ("crouch", "dive"),
    "dive": ("dive", "crouch"),
    "crouch_jump": ("crouch", "jump"),
    "run": ("run",),
    "statue": ("still",),
}


def read(path: Path) -> list:
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            lines.append(json.loads(line))
        except ValueError:  # Power cut in the middle of a line
            pass
    return lines


def split_games(lines: list) -> list:
    """[(world, chosen, lines)], only while playing"""
    games, playing = [], False
    for line in lines:
        if "phase" in line:
            playing = line["phase"] == "play"
            if playing:
                games.append((line["world"], line["chosen"], []))
        if playing:
            games[-1][2].append(line)
    return games


def intervals(lines: list, name: str, start: float, end: float) -> list:
    """When a gesture was made"""
    found, begin = [], None
    for line in lines:
        if line.get("on") == name:
            begin = line["t"]
        elif line.get("off") == name:
            found.append((start if begin is None else begin, line["t"]))
            begin = None
    return found + ([(begin, end)] if begin is not None else [])


def answers(lines: list, gestures: dict, end: float) -> dict:
    """{pictogram: [delay, or None without any answer]}"""
    result: dict = {}
    for line in lines:
        names = EXPECTED.get(line.get("hint"))
        if not names:
            continue
        time = line["t"]
        if end - time < 1:
            continue
        delays = [
            max(begin - time, 0.0)
            for name in names
            for begin, stop in gestures[name]
            if stop > time and begin < time + REACTION
        ]
        result.setdefault(line["hint"], []).append(min(delays, default=None))
    return result


def describe(world: str, chosen, lines: list) -> None:
    start, end = lines[0]["t"], lines[-1]["t"]
    duration = max(end - start, 0.1)
    names = {name for values in EXPECTED.values() for name in values} | {"here"}
    gestures = {name: intervals(lines, name, start, end) for name in names}
    people = [line["people"] for line in lines if "points" in line]
    print(f"\n== {world}: {duration:.0f} s{', chosen in the menu' if chosen else ''}")
    shares = []
    for name, times in sorted(gestures.items()):
        total = sum(stop - begin for begin, stop in times)
        if times:
            shares.append(f"{name} x{len(times)} ({100 * total / duration:.0f}%)")
    print("  gestures:", ", ".join(shares) or "none")
    if people:
        several = sum(number > 1 for number in people) / len(people)
        print(f"  poses: {len(people)}, several people in {100 * several:.0f}%")
    for hint, delays in answers(lines, gestures, end).items():
        good = [delay for delay in delays if delay is not None]
        text = f"  shown {hint}: answered {len(good)}/{len(delays)}"
        if good:
            text += f", after {median(good):.1f} s"
        print(text)
    middle = (start + end) / 2
    for key in ("event", "sound"):
        halves = [
            Counter(x[key] for x in lines if key in x and (x["t"] >= middle) == second)
            for second in (False, True)
        ]
        common = (halves[0] + halves[1]).most_common(12)
        if common:
            texts = (
                f"{name} {halves[0][name]}>{halves[1][name]}" for name, _ in common
            )
            print(f"  {key}s (1st half>2nd half):", ", ".join(texts))
    last = {}
    for line in lines:
        last.update(line.get("change", {}))
    numbers = {k: v for k, v in last.items() if type(v) is int}
    print("  counters:", ", ".join(f"{k}={v}" for k, v in list(numbers.items())[:14]))
    for line in lines:
        if "error" in line:
            print("  DIARY STOPPED:", line["error"])


if __name__ == "__main__":
    paths = [Path(name) for name in sys.argv[1:]]
    paths = paths or sorted(FOLDER.glob(f"{PREFIX}*.jsonl"))[-1:]
    if not paths:
        print("No session yet in", FOLDER)
    for path in paths:
        print(path)
        for game in split_games(read(path)):
            describe(*game)

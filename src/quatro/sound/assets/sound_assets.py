from pathlib import Path

ASSET_FOLDER = Path(__file__).parent.parent.parent.parent.parent / "assets"
assert ASSET_FOLDER.exists(), f"Asset folder not found: {ASSET_FOLDER}"
PATH = "path"
DESCRIPTION = "description"
SOUNDS = {
    "booing": {
        PATH: ASSET_FOLDER / "sounds" / "booing.wav",
    },
    "shimmer_win": {
        PATH: ASSET_FOLDER / "sounds" / "shimmer_win.wav",
    },
    "beep": {
        PATH: ASSET_FOLDER / "sounds" / "beep.wav",
    },
    "win": {
        PATH: ASSET_FOLDER / "sounds" / "win.wav",
    },
    "bounce": {
        PATH: ASSET_FOLDER / "sounds" / "bounce.wav",
    },
    "chill_music": {
        PATH: ASSET_FOLDER / "sounds" / "chill_music.mp3",
    },
    "groovy_shake": {
        PATH: ASSET_FOLDER / "sounds" / "groovy_shake.mp3",
    },
    "rock_hits_lion": {
        PATH: ASSET_FOLDER / "sounds" / "rock_hits_lion.wav",
    },
    "rainfall": {
        PATH: ASSET_FOLDER / "sounds" / "rainfall.wav",
    },
    "roars": {
        PATH: ASSET_FOLDER / "sounds" / "lion_roars.wav",
    },
    "lion_roar": {
        PATH: ASSET_FOLDER / "sounds" / "lion_roar.wav",
    },
    "warm_rain": {
        PATH: ASSET_FOLDER / "sounds" / "warm_rain.wav",
    },
    "slice_0": {
        PATH: ASSET_FOLDER / "sounds" / "slice_0.wav",
    },
    "slice_1": {
        PATH: ASSET_FOLDER / "sounds" / "slice_1.wav",
    },
    "slice_2": {
        PATH: ASSET_FOLDER / "sounds" / "slice_2.wav",
    },
    "combo": {
        PATH: ASSET_FOLDER / "sounds" / "combo.wav",
    },
    "explosion": {
        PATH: ASSET_FOLDER / "sounds" / "explosion.wav",
    },
    "whistle": {
        PATH: ASSET_FOLDER / "sounds" / "whistle.wav",
    },
    "count": {
        PATH: ASSET_FOLDER / "sounds" / "count.wav",
    },
    "count_go": {
        PATH: ASSET_FOLDER / "sounds" / "count_go.wav",
    },
    "trumpet": {  # See script/create_elephant_sounds.py
        PATH: ASSET_FOLDER / "sounds" / "trumpet.wav",
    },
    "crow": {  # See script/create_rooster_sounds.py
        PATH: ASSET_FOLDER / "sounds" / "crow.wav",
    },
}
# Effects of the worlds of the adventure, see script/create_sounds.py
EFFECTS = (
    "sparkle",  # Something is collected
    "chime_0",  # Five rising notes, for several things collected in a row
    "chime_1",
    "chime_2",
    "chime_3",
    "chime_4",
    "magic",  # Something wonderful happens
    "portal",
    "bump",  # Soft: nothing serious
    "whoosh",
    "boing",
    "land",
    "flap",
    "bubble",
    "pop",
    "splash",
    "hoof",
    "snow",
    "croak",
    "engine",
    "gallop",  # See script/create_savanna_sounds.py
    "lion_growl",
)
# One for each world, played continuously, see script/create_music.py
MUSICS = tuple(
    f"music_{name}"
    for name in (
        "moto",
        "train",
        "bunny",
        "fruit",
        "unicorn",
        "butterfly",
        "penguin",
        "turtle",
        "frog",
        "fireflies",
        "rocket",
        "plane",
        "bird",
        "scooter",
        "express",
        "statue",
        "guitar",
        "tightrope",
        "orchestra",
        "dance",
        "snow",
        "roofs",
        "savanna",
        "surf",
        "dino",
        "giant",
        "pizza",
        "weather",
        "paint",
        "panda",
        "raindrop",
        "koala",
        "dolphin",
        "whale",
        "rooster",
        "shoal",
        "fox",
        "snails",
        "mushroom",
        "elephant",
        "camel",
        "zebra",
        "sphinx",
        "raft",
        "portal",
        "finale",
    )
)
# Sections of the orchestra, see script/create_rhythm_music.py
ORCHESTRA = tuple(
    f"music_orchestra_{name}"
    for name in ("strings", "winds", "brass", "drums", "finale", "crash", "applause")
)
for _name in EFFECTS:
    SOUNDS[_name] = {PATH: ASSET_FOLDER / "sounds" / f"{_name}.wav"}
for _name in MUSICS + ORCHESTRA:
    SOUNDS[_name] = {PATH: ASSET_FOLDER / "sounds" / "music" / f"{_name}.ogg"}

if __name__ == "__main__":
    assert all(
        [p[PATH].exists() for p in SOUNDS.values()]
    ), "Background assets not found"

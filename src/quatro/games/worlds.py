"""List of the worlds of the adventure."""

from dataclasses import dataclass
from importlib import import_module
from typing import Type

from quatro.control.camera import create_camera_controller
from quatro.engine.scene import Scene, run_scene


@dataclass(frozen=True)
class World:
    """The modules are imported when they are needed: it takes time"""

    module: str
    class_name: str
    color: tuple  # Of the light coming from its door
    active: bool  # Physical: to alternate with the quieter ones
    duo: bool = False  # Two people can play together: another section of the menu

    def load_class(self) -> Type[Scene]:
        return getattr(import_module(f"quatro.games.{self.module}"), self.class_name)


WORLDS = {
    "moto": World("moto_race", "MotoScene", (255, 120, 90), False),
    "train": World("pose_train", "TrainScene", (255, 200, 90), True),
    "bunny": World("running_bunny", "BunnyScene", (255, 236, 150), False),
    "fruit": World("fruit_ninja", "FruitScene", (255, 90, 110), True, True),
    "unicorn": World("unicorn", "UnicornScene", (255, 150, 230), True),
    "butterfly": World("butterfly", "ButterflyScene", (190, 130, 255), True),
    "penguin": World("penguin", "PenguinScene", (150, 220, 255), False),
    "turtle": World("turtle", "TurtleScene", (70, 220, 200), True),
    "frog": World("frog", "FrogScene", (130, 230, 100), True),
    "fireflies": World("fireflies", "FirefliesScene", (255, 240, 120), False, True),
    "rocket": World("rocket", "RocketScene", (110, 130, 255), False),
    "plane": World("plane", "PlaneScene", (120, 200, 255), True),
    "bird": World("bird", "BirdScene", (255, 190, 120), True),
    "scooter": World("scooter", "ScooterScene", (255, 110, 170), False),
    "express": World("express", "ExpressScene", (255, 90, 80), True),
    "statue": World("statue", "StatueScene", (255, 220, 60), True),
    "guitar": World("guitar", "GuitarScene", (210, 100, 255), True),
    "tightrope": World("tightrope", "TightropeScene", (255, 80, 80), False),
    "orchestra": World("orchestra", "OrchestraScene", (255, 200, 120), True),
    "dance": World("dance", "DanceScene", (255, 80, 200), True),
    "snow": World("snow", "SnowScene", (140, 210, 255), True, True),
    "roofs": World("roofs", "RoofsScene", (255, 150, 90), True),
    "savanna": World("savanna", "SavannaScene", (255, 180, 60), True),
    "surf": World("surf", "SurfScene", (60, 200, 230), False),
    "dino": World("dino", "DinoScene", (120, 220, 110), True),
    "giant": World("giant", "GiantScene", (255, 170, 130), True),
    "pizza": World("pizza", "PizzaScene", (255, 100, 70), True, True),
    "weather": World("weather", "WeatherScene", (150, 190, 255), True),
    "paint": World("paint", "PaintScene", (255, 110, 220), True, True),
    "panda": World("panda", "PandaScene", (255, 120, 130), True),
    "raindrop": World("raindrop", "RaindropScene", (150, 240, 220), False),
    "koala": World("koala", "KoalaScene", (240, 160, 100), True),
    "dolphin": World("dolphin", "DolphinScene", (70, 180, 255), True),
    "whale": World("whale", "WhaleScene", (90, 130, 240), True),
    "rooster": World("rooster", "RoosterScene", (255, 170, 70), True),
    "shoal": World("shoal", "ShoalScene", (80, 220, 230), True),
    "fox": World("fox", "FoxScene", (255, 140, 70), True),
    "snails": World("snails", "SnailsScene", (230, 90, 80), True),
    "mushroom": World("mushroom", "MushroomScene", (120, 220, 170), True),
    "elephant": World("elephant", "ElephantScene", (240, 190, 110), True),
    "camel": World("camel", "CamelScene", (255, 200, 120), False),
    "zebra": World("zebra_ride", "ZebraRideScene", (240, 240, 250), True),
    "sphinx": World("sphinx", "SphinxScene", (255, 206, 110), True),
    "raft": World("raft", "RaftScene", (90, 220, 210), False),
    "morning": World("morning", "MorningScene", (255, 190, 130), True),
    "tiger": World("tiger", "TigerScene", (255, 150, 60), True),
}


def launch_world(name: str, **options) -> dict:
    """Play a single world. Options: see run_scene"""
    return run_scene(WORLDS[name].load_class(), create_camera_controller, **options)

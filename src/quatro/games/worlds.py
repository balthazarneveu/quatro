"""List of the worlds of the adventure."""

from dataclasses import dataclass
from importlib import import_module
from typing import Type

from quatro.engine.scene import Scene


@dataclass(frozen=True)
class World:
    """The modules are imported when they are needed: it takes time"""

    module: str
    class_name: str
    color: tuple  # Of the light coming from its door

    def load_class(self) -> Type[Scene]:
        return getattr(import_module(f"quatro.games.{self.module}"), self.class_name)


WORLDS = {
    "moto": World("moto_race", "MotoScene", (255, 120, 90)),
    "train": World("pose_train", "TrainScene", (255, 200, 90)),
    "bunny": World("running_bunny", "BunnyScene", (255, 236, 150)),
    "fruit": World("fruit_ninja", "FruitScene", (255, 90, 110)),
    "unicorn": World("unicorn", "UnicornScene", (255, 150, 230)),
    "butterfly": World("butterfly", "ButterflyScene", (190, 130, 255)),
    "penguin": World("penguin", "PenguinScene", (150, 220, 255)),
    "turtle": World("turtle", "TurtleScene", (70, 220, 200)),
    "frog": World("frog", "FrogScene", (130, 230, 100)),
    "fireflies": World("fireflies", "FirefliesScene", (255, 240, 120)),
    "rocket": World("rocket", "RocketScene", (110, 130, 255)),
}

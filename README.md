# Quatro

| Quatro: 4 season game |
|:--:|
|[![Quatro python package](https://github.com/balthazarneveu/quatro/actions/workflows/pytest.yaml/badge.svg)](https://github.com/balthazarneveu/quatro/actions/workflows/pytest.yaml) |


# Games
Move in front of the camera (Raspberry Pi AI camera or webcam), or use the arrow keys.

- 🦁 `python script/launch_single_game.py -g lion`: collect water, move left and right.
- 🐰 `python script/launch_single_game.py -g bunny`: collect carrots, move left and right.
- ⛵ `python script/launch_single_game.py -g boat`: **lean** to steer the boat, rescue the animals
  and bring them back to the lighthouse.
- 🏍️ `python script/launch_single_game.py -g moto`: hold imaginary handlebars with both hands, and tilt them to turn.
  Overtake the cars and reach the checkpoints in time.

## Steering with a marker
For the boat and the motorcycle, print [the markers](docs/marker.pdf) (`script/create_marker.py`),
cut one out **with its white border**, and glue it on a stick, a plate or a toy steering wheel.
Show it to the camera and turn it: it takes over as soon as it is detected.

# Setup

```bash
git clone https://github.com/balthazarneveu/quatro.git
cd quatro
python -m pip install -e ".[full]"
```
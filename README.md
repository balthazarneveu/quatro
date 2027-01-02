# Quatro

| Quatro: 4 season game |
|:--:|
|[![Quatro python package](https://github.com/balthazarneveu/quatro/actions/workflows/pytest.yaml/badge.svg)](https://github.com/balthazarneveu/quatro/actions/workflows/pytest.yaml) |


# Games
Move in front of the camera (Raspberry Pi AI camera or webcam), or use the arrow keys.

- 🌈 `python script/launch_single_game.py -g adventure`: **the magic adventure**. On the touch screen, choose a single world
  or the big star: 8 worlds in a row, about one minute each, without any interruption, never the same ones twice until all
  of them have been visited. Between two worlds, a little star flies through a tunnel: raise a hand to choose the next door. Everything ends with fireworks.
  The little house in the corner goes back to the first screen.
- 🦁 `python script/launch_single_game.py -g lion`: collect water, move left and right.
- 🐰 `python script/launch_single_game.py -g bunny`: collect carrots, move left and right.
- ⛵ `python script/launch_single_game.py -g boat`: **lean** to steer the boat, rescue the animals
  and bring them back to the lighthouse.
- 🏍️ `python script/launch_single_game.py -g moto`: hold imaginary handlebars with both hands, and tilt them to turn. Before the start, raise the left arm, the right arm or both to choose the lion, the dinosaur or the unicorn: the place and the lean of the player are measured at the same time. Same choice before the scooter race.
  Overtake the cars and reach the checkpoints in time.
- 🍉 `python script/launch_single_game.py -g fruit`: slice the fruits with both hands to fill the glass with juice,
  and avoid the bombs. A friend can join at any time: stand next to each other and raise a hand. Without a camera: drag the mouse, or use a touch screen.
- 🚂 `python script/launch_single_game.py -g train`: copy the pose drawn on each gate with the arms to let the little train
  go through. A day trip of about 3 minutes: 20 gates, 4 landscapes, and a friend gets on at each station.
  Without a camera: hold the space bar.
- The other worlds of the adventure can also be played alone, a bit longer:
  🦄 `unicorn` (move, raise the arms to leap), 🦋 `butterfly` (flap the arms), 🐧 `penguin` (move, crouch to go faster),
  🐢 `turtle` (swim with the arms), 🐸 `frog` (crouch, then jump), ✨ `fireflies` (light up the forest with the hands),
  🚀 `rocket` (space shuttle: raise the arms to go faster), ✈️ `plane` (straight arms, tilt them to turn, bend down to dive),
  🪽 `bird` (same thing, and flap to go up), 🛴 `scooter` (freestyle: raise the arms or open them in the air, grind the rails, ride the walls), 🚄 `express` (train race: change
  lanes, jump), 🗿 `statue` (run on the spot, and freeze in a cool pose when the music stops), 🎸 `guitar` (raise the left or the right arm
  in rhythm), 🎪 `tightrope` (keep the balance), 🎻 `orchestra` (conduct it with both hands), 🕺 `dance` (copy the moves),
  ❄️ `snow` (slice the snowflakes), 🐈 `roofs` (raise the arms to leap from roof to roof), 🦁 `savanna` (move, leap, and roar
  with open arms: the rain and the animals come back),
  🏄 `surf` (lean on the giant wave), 🦕 `dino` (run on the spot through the jungle), 🌲 `giant` (a gentle giant moves like you
  and helps a tiny town), 🍕 `pizza` (one or two cooks), 🌦️ `weather` (each gesture changes the sky), 🎨 `paint` (one or two
  painters: what is painted comes alive),
  🐼 `panda` (bamboo forest and Japanese town: raise an arm to light the lanterns), 💧 `raindrop` (roll from leaf to leaf
  among the eucalyptus flowers), 🐨 `koala` (wake it up, then run), 🐬 `dolphin` (dive, then leap out of the water),
  🐋 `whale` (crouch to fill it, raise the arms to throw water), 🐓 `rooster` (flap to climb on the barn, then hands up,
  down, up... to raise the sun), 🐟 `shoal` (copy the poses drawn by a swarm of fishes), 🦊 `fox` (up the river, in the
  rain), 🐞 `snails` (a very serious race), 🍄 `mushroom` (bounce up through the wet forest), 🐘 `elephant` (the arm is its
  trunk), 🐪 `camel` (dunes and oasis), 🦓 `zebra` (hide among the stripes).

Add a world: see `src/quatro/games/world_scene.py`, `src/quatro/games/worlds.py` and `script/preview_scene.py`.
After a change, `python script/prepare_worlds.py` paints the largest landscapes in advance: they open faster.

Add `--voice` to hear the instructions in French, for the children who can't read yet: see `script/create_voice.py`. The voice was
trained on the [SIWIS database](https://datashare.is.ed.ac.uk/handle/10283/2353) (CC BY 4.0).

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
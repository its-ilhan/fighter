# Fighter

A 1v1 pixel fighting game for Windows where the fighters are the players.
Built with Godot 4.8 (standard version, GDScript).

**Status:** Step 3 of 5. A complete game, and one photo turns anybody into a
fighter. Making fighters only works from this project folder for now.

## Run the game

1. Open Godot, click **Import**, and choose `game/project.godot`.
2. Press **F5**, or the play button at the top right.

If the game opens small inside the Godot window, turn that off in
**Editor > Editor Settings > Run > Window Placement > Game Embed Mode > Disabled**.

## Make fighters from photos

Once per computer: double-click `setup_avatars.bat`. It downloads about 250 MB into
`pipeline/.venv` and `pipeline/models`, and ends with "It works".

Then, in the game, choose **2 Players**, **Vs Computer** or **Training**. The screen
splits in two, one half for each side, and both players can do this at the same time:

1. **Take my photo**, then **Male** or **Female**: the face, hair and build are drawn
   differently.
2. Use the laptop's camera, a phone, or a photo on this computer. Face the camera, from
   head to shoes. With the laptop's camera you can stand anywhere: the picture follows
   you and says when something is missing. The outline is only an example. The light
   doesn't have to be good. Two people in front of one camera each get their own picture,
   and one press starts the timer for both.
3. After a few seconds the game asks "Is this you?". Male or female, hair, glasses, beard,
   skin tone, a short or long shirt, trousers, shorts or a skirt, and all colours can be
   changed there.
4. **Save and play** also keeps the avatar for later. **Play, don't save** forgets it when
   the game closes.

Or pick one of the **Saved avatars**, or **No avatar**. **Avatars** in the main menu is
the gallery: add, rename and delete.

**With a phone.** Windows keeps phones out until you allow them, once. The game offers
this by itself (**Allow phones**, then **Yes** when Windows asks), or double-click
`allow_phones.bat`. It only lets devices on your own network reach the game's own copy of
Python, on ports 8720 to 8749. To undo it, run `allow_phones.bat undo`. If the page still
doesn't open:

- The phone must be on the same Wi-Fi as the laptop, not on mobile data.
- Some public and university Wi-Fi keeps devices apart. Turn on **Mobile hotspot** in
  Windows, connect the phone to that, and take a new code.
- Or use the laptop's camera, which needs no phone and no Wi-Fi.

**Where things are kept.** A photo is only in the laptop's memory for a few seconds, and
is never saved or sent anywhere else. Finished fighters are in
`%APPDATA%\Godot\app_userdata\Fighter\avatars`. Ask people before you photograph them.

**How it works.** Nothing from the photo is copied into the game. The photo is only
measured, and the fighter is drawn fresh. No key, no payment, no internet.

| File in `pipeline/avatar` | What it does |
| --- | --- |
| `photo.py` | Repairs the light, cuts the person out (U2-Net), finds the joints and the face (MediaPipe) |
| `looks.py` | Measures the head: face, hair, scarf, glasses, beard, skin |
| `body.py` | Measures the clothes: lengths, colours, stripes and checks, shoes, build |
| `colour.py` | Turns dull colours into strong ones, and makes the light and dark tones |
| `ink.py` | Drawing tools: shapes, light, folds, outlines |
| `head.py`, `puppet.py` | Draw the head with its moods, and the body in every stance |
| `sprite.py`, `make.py` | Shrink it to pixels, and put everything in one folder |

Good places to change the style: `FACE` in `puppet.py` (size of the head), `vivid` in
`colour.py` (how strong the colours are), `MOODS` in `make.py` (which face goes with
which move). To try one photo without the game, from the `pipeline` folder:

    .venv\Scripts\python.exe -m avatar.make photo.jpg output/me

## Controls

Every key and button can be changed in **Settings > Change controls**. Menus also work
with the mouse: **< Back** at the top left or the right button goes back, and **<** and
**>** next to a value change it.

| | Player 1 | Player 2 | Gamepad |
| --- | --- | --- | --- |
| Move, jump, crouch | W A S D | Arrow keys | Stick or D-pad |
| Light punch | F | K | X |
| Heavy punch | G | L | Y |
| Kick | V | , | A |
| Block (hold) | B | . | B or right bumper |
| Taunt | T | O | Left bumper |

With two players, one gamepad is player 2 and the keyboard is player 1. With two
gamepads, the first is player 1. Playing alone, the gamepad is always yours.

| Move | How |
| --- | --- |
| Run | Tap forward twice and hold |
| Crouch punch, uppercut, sweep | Hold down + light, heavy, kick |
| Jump kick | Any attack in the air |
| Throw | Light + heavy together. Beats blocking. Press it too to break free |
| Energy ball | Roll down, down-forward, forward, then light |
| Charge | Roll down, down-forward, forward, then heavy |
| Ground slam | Roll down, down-back, back, then light or heavy |
| Easy combo | Light, then heavy, then charge |

Standing block stops everything except sweeps, ground slams and throws, and you
can walk slowly while holding it. Crouching block stops everything except jump
kicks and throws, but you stay put.

| Key | What it does |
| --- | --- |
| Esc | Pause menu (restart the match, hide the key list and more), and back in menus |
| Tab | Shows hitboxes, move timing and the controls pressed |
| Space (paused) | Move one frame at a time |
| F11 | Full screen |

## Change how the fighting feels

- `game/data/template_fighter.json`: health, walking speed, jumping.
- `game/data/moves/*.json`: one file per move, with its speed, damage and frames.
- `game/data/boxes.json`: where every frame can be hit and hits. Easier to change
  with the hitbox editor: open `game/tools/hitbox_editor.tscn` and press **F6**.
- `game/scripts/cpu/cpu_player.gd`: the `LEVELS` table sets how good the computer is.

Save the file and start a new match to feel the change. 60 ticks = 1 second.

## Change the mannequin

`tools/mannequin/poses.json` holds the joints of all 72 poses. After changing it:

    pip install cairocffi opencv-python numpy
    python tools/mannequin/build.py

This redraws `game/art/mannequin`. Hitboxes you edited are kept. Fighters made from
photos use the same poses, but old ones have to be made again to change.

## Run the automatic checks

From the `game` folder, with the path to your own Godot file:

    & "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd

It should end with `0 failed`. To play the computer levels against each other,
use `res://tests/cpu_matches.gd` instead.

For the avatar maker and the photo server, from the main folder (about a minute):

    pipeline\.venv\Scripts\python.exe -m unittest discover -s pipeline/tests

It should end with `OK`.

## Folders

| Folder | What it holds |
| --- | --- |
| `game/scripts/core` | The rules of the fight, in whole numbers only. No drawing |
| `game/scripts/view` | Drawing the match |
| `game/scripts/avatars` | Saved avatars, the photo booth, and starting the photo helper |
| `game/scripts/screens` | Every menu page |
| `game/scripts/app` | Starts the game, settings and sound |
| `game/scripts/input` | Keyboard and gamepad |
| `game/scripts/cpu` | The computer opponent |
| `game/tests` | Automatic checks, including the replay test |
| `pipeline/avatar` | Photo to fighter, see above |
| `backend/server.py` | The photo helper: runs only while somebody can take a photo |
| `backend/allow_phones.py` | What `allow_phones.bat` changes in the Windows firewall |
| `capture-web` | The page the phone opens |
| `tools` | Makes the mannequin and the placeholder sounds |
| `docs` | Notes |

The font is Press Start 2P, under the SIL Open Font License (`game/fonts`).

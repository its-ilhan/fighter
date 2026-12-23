# Fighter

A 1v1 pixel fighting game for Windows where the fighters are the players.
Built with Godot 4.8 (standard version, GDScript).

**Status:** Step 2 of 5. A complete game with one mannequin fighter: 2 players,
three computer levels, training, menus and settings.

## Run the game

1. Open Godot, click **Import**, and choose `game/project.godot`.
2. Press **F5**, or the play button at the top right.

If the game opens small inside the Godot window, turn that off in
**Editor > Editor Settings > Run > Window Placement > Game Embed Mode > Disabled**.

## Controls

Every key and button can be changed in **Settings > Change controls**.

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

This redraws `game/art/mannequin`. Hitboxes you edited are kept.

## Run the automatic checks

From the `game` folder, with the path to your own Godot file:

    & "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd

It should end with `0 failed`. To play the computer levels against each other,
use `res://tests/cpu_matches.gd` instead.

## Folders

| Folder | What it holds |
| --- | --- |
| `game/scripts/core` | The rules of the fight, in whole numbers only. No drawing |
| `game/scripts/view` | Drawing the match. An avatar will be another `fighter_skin.gd` |
| `game/scripts/screens` | Every menu page |
| `game/scripts/app` | Starts the game, settings and sound |
| `game/scripts/input` | Keyboard and gamepad |
| `game/scripts/cpu` | The computer opponent |
| `game/tests` | Automatic checks, including the replay test |
| `pipeline`, `backend`, `capture-web` | Avatars, built in Step 3 |
| `tools` | Makes the mannequin and the placeholder sounds |
| `docs` | Notes |

The font is Press Start 2P, under the SIL Open Font License (`game/fonts`).

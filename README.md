# Fighter

A 1v1 pixel fighting game for Windows where the fighters are the players.
Built with Godot 4.8 (standard version, GDScript).

**Status:** Step 1 of 5, the fighting core. Two grey fighters, one keyboard.

## Run the game

1. Open Godot, click **Import**, and choose `game/project.godot`.
2. Press **F5**, or the play button at the top right.

If the game opens small inside the Godot window, turn that off in
**Editor > Editor Settings > Run > Window Placement > Game Embed Mode > Disabled**.

## Controls

| | Player 1 | Player 2 | Gamepad |
| --- | --- | --- | --- |
| Move, jump, crouch | W A S D | Arrow keys | Stick or D-pad |
| Light punch | F | K | X |
| Heavy punch | G | L | Y |
| Kick | V | , | A |
| Block (hold) | B | . | B or right bumper |

One gamepad controls player 2. With two, the first is player 1.
Gamepad buttons use Xbox names.

| Move | How |
| --- | --- |
| Crouch punch, uppercut, sweep | Hold down + light, heavy, kick |
| Jump kick | Any attack in the air |
| Lunge punch | Roll down, down-forward, forward, then light or heavy |
| Easy combo | Light, then heavy, then lunge |

Standing block stops everything except sweeps. Crouching block stops everything
except jump kicks.

| Key | Tool |
| --- | --- |
| Tab | Debug view: hitboxes, move timing, controls pressed |
| Esc | Pause menu |
| R (paused or match over) | Check the replay, then watch it |
| M (paused) | Player 2 stands, crouches, blocks or jumps by itself |
| Space (paused) | Move one frame at a time |
| F11 | Full screen |

## Change how the fighting feels

- `game/data/template_fighter.json`: health, walking speed, jumping, body boxes.
- `game/data/moves/*.json`: one file per move, with its speed, damage and reach.

Save the file, then press Esc and Enter in the game. The new match uses the new
numbers. 60 ticks = 1 second.

## Run the automatic checks

From the `game` folder, with the path to your own Godot file:

    & "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd

It should end with `0 failed`.

## Folders

| Folder | What it holds |
| --- | --- |
| `game/scripts/core` | The rules of the fight, in whole numbers only. No drawing |
| `game/scripts/view` | Drawing only. Avatars replace `fighter_view.gd` later |
| `game/scripts/input` | Keyboard and gamepad |
| `game/tests` | Automatic checks, including the replay test |
| `pipeline`, `backend`, `capture-web` | Avatars, built in Step 3 |
| `tools`, `docs` | Helper tools and notes |

The font is Press Start 2P, under the SIL Open Font License (`game/fonts`).

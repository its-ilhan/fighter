# Fighter

A 1v1 pixel fighting game for Windows where the fighters are the players.
Built with Godot 4.8 (standard version, GDScript).

**Status:** Step 4 of 5. A complete game with three locations in Dhaka, finishers, music,
English and Bangla. One photo turns anybody into a fighter. Making fighters and videos
only works from this project folder for now.

## Run the game

1. Open Godot, click **Import**, and choose `game/project.godot`.
2. Press **F5**, or the play button at the top right.

If the game opens small inside the Godot window, turn that off in
**Editor > Editor Settings > Run > Window Placement > Game Embed Mode > Disabled**.

## Make fighters from photos

Once per computer: double-click `setup_avatars.bat`. It downloads about 290 MB into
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

## Locations and finishers

After both players are ready, choose where to fight: **Old Dhaka rooftop**, **Buriganga
launch**, **Busy street**, or **Random**. A click only shows a location: **Fight here** or
the OK button starts the fight. **Change location** after a match goes there again.

When the last round ends with a knockout, the loser stands there, dizzy, for six seconds.
A new press of an attack button picks the ending:

| Button | Ending |
| --- | --- |
| Light punch | Depends on the location: a giant kite, into the river, or a rickshaw |
| Heavy punch | A pot of biryani |
| Kick | A cricket shot for six |

## Save the knockout as a video

**Save KO video** after a match makes an upright video (720 x 1280, about 12 seconds, with
sound) for a phone, and puts it in **Videos > Fighter**. It needs the package that
`setup_avatars.bat` installs: if the game asks for it, run that file once more.

## Language, sound and flashes

In **Settings**: English or Bangla, separate volumes for effects and music, and **Screen
shake and flashes** for people who don't like those. The page on the phone is only in English.

- Every Bangla text is in `game/scripts/app/lang.gd`: change the words on the right side.
- To use your own sound or music, put a file with the same name in `game/audio` (`.wav`) or
  `game/audio/music` (`.ogg`), and open the project once.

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
| Energy ball | Down, forward, then light |
| Charge | Down, forward, then heavy |
| Ground slam | Down, back, then light or heavy |
| Easy combo | Light, then heavy, then charge |

Forward is towards the other fighter, back is away. For the last three special moves you
can tap the keys one by one or roll from one to the next. Training shows the name of every
move you do, and **Moves** in the menu shows your own keys. How long you may take is
`motion_frames` in `game/data/template_fighter.json` (20 is a third of a second a step).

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

## Change the locations, sounds and music

Everything is made by scripts, so it can be made again after a change:

    pip install cairocffi opencv-python numpy pillow scipy
    pipeline\.venv\Scripts\python.exe tools/stages/people.py %TEMP%\people
    python tools/stages/build.py %TEMP%\people
    python tools/make_sounds.py
    python tools/make_music.py

| File in `tools` | What it does |
| --- | --- |
| `stages/build.py` | What is in each location, where it moves, its name and music |
| `stages/rooftop.py`, `launch.py`, `street.py` | The painted layers |
| `stages/props.py` | Everything that moves: kites, boats, rickshaws, sparks, the pot |
| `stages/people.py` | The onlookers. They are invented, no photo is used |
| `make_sounds.py`, `make_music.py` | Effects and four original loops. The music needs ffmpeg |

`python tools/stages/look.py rooftop 0 look.png`, run from `tools/stages`, shows one
location without the game. The timing of the finishers is in
`game/scripts/view/finisher_view.gd`, and their length in `match_sim.gd`.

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
| `game/art/stages`, `props`, `people` | The locations |
| `pipeline/avatar` | Photo to fighter, see above |
| `pipeline/make_clip.py` | Turns the pictures of a knockout into a video |
| `backend/server.py` | The photo helper: runs only while somebody can take a photo |
| `backend/allow_phones.py` | What `allow_phones.bat` changes in the Windows firewall |
| `capture-web` | The page the phone opens |
| `tools` | Makes the mannequin, the locations, the sounds and the music |
| `docs` | Notes |

The fonts are Press Start 2P and Baloo Da 2, and Atma on the shop signs, all under the SIL
Open Font License (`game/fonts`, `tools/stages/fonts`). Videos are made by ffmpeg, a separate
program under the GPL that the package `imageio-ffmpeg` downloads.

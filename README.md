# Fighter

A 1v1 pixel fighting game for Windows where the fighters are the players.
Built with Godot 4.8 (standard version, GDScript).

**Status:** Step 5 of 5. A complete game with three locations in Dhaka, finishers, music,
English and Bangla. One photo turns anybody into a fighter. Two people can play on one
computer or online, and `make_game.bat` makes a Windows game that you can share.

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

1. **Take my photo**, then **Male** or **Female**: it changes the shoulders and hands, and
   how long shirts, dresses and skirts are recognised.
2. Use the laptop's camera, a phone, or a photo on this computer. Face the camera, from
   head to shoes. With the laptop's camera you can stand anywhere: the picture follows
   you and says when something is missing. The outline is only an example. The light
   doesn't have to be good. Two people in front of one camera each get their own picture,
   and one press starts the timer for both. Let your arms hang down and keep your feet a
   little apart: then every sleeve and trouser leg can be seen.
3. After about ten seconds the game asks "Is this you?". Face, hair and clothes come from
   the photo. Brightness, glasses, a short or long shirt, trousers or a skirt, and shoes,
   sandals or bare feet can be corrected.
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

**How it works.** Photo, then anime character, then pixels. The person is cut out of the
photo and put in good light. Two small AI models draw them as an anime character, and the
colours of the photo go back on top. The face gets bigger eyes, and eyes, brows, mouth and
glasses are drawn for every expression. Then head, arms, legs and body become pieces that
are bent into all 72 stances, and are turned into pixels with 40 colours. Fists and shoes are
drawn, in the real colours, because a photo shows open hands and feet from the front. All of
this runs on this computer: no key, no payment, no internet. A fighter still shows who
somebody is: treat it like a photo of that person.

| File in `pipeline/avatar` | What it does |
| --- | --- |
| `photo.py` | Repairs the light, cuts the person out (U2-Net), finds the joints and the face (MediaPipe) |
| `looks.py`, `body.py` | Find out what is hair or a scarf, and how long shirts, skirts and sleeves are |
| `anime.py`, `anime_models` | Draws the photo again as an anime character, in good light |
| `pieces.py` | Cuts the body, arms and legs out of that drawing |
| `face.py` | The head: bigger eyes, all expressions, glasses, and turning it a little |
| `real.py` | Bends all pieces into a stance, with long shirts, skirts, fists and shoes |
| `stage.py` | Drawing tools: bent pieces of a photo, light, shadow, outlines |
| `pixel.py`, `make.py` | Turn it into pixels, and put everything in one folder |

Good places to change the style: `FACE` in `real.py` (size of the head), `character` in
`face.py` (how big the eyes are), `colours` in `anime.py` (how strong the colours are), `EDGE`
in `pixel.py` (the light line around a fighter), `MOODS` in `make.py` (which face goes with
which move). To try one photo without the game, from the `pipeline` folder:

    .venv\Scripts\python.exe -m avatar.make photo.jpg output/me

## Play online

**Online** in the main menu: choose your fighter, then

- **Play a friend** shows a code of four letters. Your friend chooses **Type a code**.
- **Quick match** finds anybody who is online. It needs Epic, see below.

Both of you choose a location, and one of the two is picked. The game sends your pixel
fighter, its name and the keys you press. Never the photo.

**On the same Wi-Fi** this works without any account. If your friend's game doesn't find
yours, choose **Same Wi-Fi but nothing happens?** under the code, then **Yes**. It lets
devices on your own network reach UDP ports 8750 to 8759. To try it alone, start the
finished game twice on one computer.

**Over the internet** it uses Epic Online Services, which is free. Do this once:

1. Make a free account at https://dev.epicgames.com/portal, and create a product.
2. In its **Product Settings**, make a client with the policy **Peer2Peer** (or a custom one
   that allows lobbies and peer-to-peer).
3. Copy the five values into `game/epic.cfg`. Git doesn't upload that file. Your friend
   needs the same file, but players don't: `make_game.bat` puts it inside the game.

Both players need the same version. After changing the fighting rules, give `VERSION` in
`game/scripts/online/line.gd` a new number.

**How it works.** Both computers play the same match and only send each other the keys.
Until the other player's keys arrive, the game guesses that nothing changed. When it was
wrong, it goes back a few ticks and plays them again before you see it (`rollback.gd`). The
number under the clock is the delay in milliseconds: under 100 feels like one computer.

| File in `game/scripts/online` | What it does |
| --- | --- |
| `online.gd` | Finds the other player, swaps the fighters, the votes, and who left |
| `rollback.gd` | Keeps both matches the same |
| `wifi_line.gd`, `epic_line.gd` | The two ways to connect |

## Make the game to share

Double-click `make_game.bat`. The first time it downloads about 250 MB. After a few minutes
the game is in `builds/Fighter-1.2-windows.zip`: unzip it anywhere and open `Fighter.exe`.
Godot, Python and this project are not needed there. If it can't find Godot, drag the Godot
program onto `make_game.bat`.

`docs/release` has the text and pictures for the itch.io page, the privacy page, and a list
for playtests. Fill in the parts in `[ ]`.

**Slow laptop?** In **Settings**, set **Picture** to **For slow laptops**. **F3** shows the
speed: 60 is perfect.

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
| F3 | Shows the speed (FPS) |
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
| `stages/people.py`, `stages/drawn` | The onlookers. They are invented, no photo is used |
| `make_sounds.py`, `make_music.py` | Effects and four original loops. The music needs ffmpeg |

`python tools/stages/look.py rooftop 0 look.png`, run from `tools/stages`, shows one
location without the game. The timing of the finishers is in
`game/scripts/view/finisher_view.gd`, and their length in `match_sim.gd`.

## Run the automatic checks

From the `game` folder, with the path to your own Godot file:

    & "C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe" --headless --path . --script res://tests/run_tests.gd

It should end with `0 failed`. `res://tests/online_tests.gd` plays online fights over bad
connections, and takes a minute. To play the computer levels against each other,
use `res://tests/cpu_matches.gd` instead.

For the avatar maker and the photo server, from the main folder (about three minutes):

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
| `game/scripts/online` | Playing with somebody on another computer |
| `game/addons` | The plugin for Epic Online Services, made by 3ddelano (MIT licence) |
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
| `tools/release` | Makes the finished Windows game |
| `docs` | Notes, and `docs/release` for the store page |

The fonts are Press Start 2P and Baloo Da 2, and Atma on the shop signs, all under the SIL
Open Font License (`game/fonts`, `tools/stages/fonts`). Videos are made by ffmpeg, a separate
program under the GPL that the package `imageio-ffmpeg` downloads.

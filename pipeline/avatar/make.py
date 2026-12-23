"""Makes one avatar from one photo.

    python -m avatar.make photo.jpg output_folder
"""
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from . import body, colour, photo, sprite
from .puppet import Puppet

POSES = Path(__file__).parent.parent.parent / "tools" / "mannequin" / "poses.json"
VERSION = 2
PREVIEW = ("idle_0", "idle_1", "idle_2", "idle_3", "heavy_1", "kick_2", "win_0", "win_1")

# What the face does in each stance.
MOODS = [("hurt", "hurt"), ("fall", "hurt"), ("lying", "out"), ("win", "happy"), ("taunt", "happy"),
         ("heavy_1", "shout"), ("heavy_2", "shout"), ("uppercut_1", "shout"), ("uppercut_2", "shout"), ("charge", "shout"), ("slam", "shout"),
         ("ball_1", "shout"), ("throw_2", "shout"), ("kick_2", "shout"), ("jump_kick_1", "shout"),
         ("light", "angry"), ("heavy", "angry"), ("kick", "angry"), ("jump_kick", "angry"), ("crouch_punch", "angry"), ("uppercut", "angry"),
         ("sweep", "angry"), ("ball", "angry"), ("throw", "angry"), ("block", "angry"), ("get_up", "angry"), ("run", "angry")]

COLOURS = {"RED": (0.56, 0.19, 0.45), "BLUE": (0.50, 0.17, -1.75), "GREEN": (0.56, 0.15, 2.45), "YELLOW": (0.82, 0.16, 1.55),
           "ORANGE": (0.68, 0.17, 0.95), "PURPLE": (0.48, 0.18, -1.05), "PINK": (0.70, 0.17, -0.10), "TEAL": (0.60, 0.11, -2.95),
           "BLACK": (0.27, 0.016, -1.45), "WHITE": (0.94, 0.006, -1.45), "GREY": (0.58, 0.012, -1.45)}


def poses():
    return json.loads(POSES.read_text())


def mood_of(name):
    return next((mood for start, mood in MOODS if name.startswith(start)), "calm")


def look_at(source):
    """What the person in a photo looks like. The photo isn't needed after this."""
    return body.measure(photo.read(source))


def draw_frames(looks, folder, names=None, progress=lambda share: None):
    """Draws the stances and writes them as one sheet."""
    puppet, every = Puppet(looks), poses()
    names = list(names or every)
    frames = {}
    for i, name in enumerate(names):
        canvas = puppet.draw(every[name], mood_of(name))
        frames[name] = (sprite.shrink(canvas), canvas.origin)
        progress((i + 1) / len(names))
    sheet, places = sprite.pack(frames, 2048 if len(names) > 12 else 1024)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / "body.png", sheet)
    (folder / "frames.json").write_text(json.dumps({"fine": sprite.FINE, "frames": places}))


def draw_portraits(looks, folder):
    """A big picture of the head and shoulders, and a small one of the face."""
    puppet = Puppet(looks)
    pose = dict(poses()["walk_3"], look=0.30)
    x, y = pose["head"]
    parts = ("torso", "head", "far_arm", "near_arm")
    pose["order"] = ["far_leg", "pelvis", "near_leg", "far_arm", "torso", "near_arm", "head"]
    for name, size, wide, up in (("portrait", 192, 44.0, 23.5), ("face", 56, 30.0, 19.5)):
        zoom = size * sprite.STEP / wide
        canvas = puppet.draw(pose, "calm", (x - wide / 2 - 0.5, y + up, wide, wide), zoom, parts)
        save(Path(folder) / f"{name}.png", sprite.shrink(canvas)[:size, :size])


def preview(looks, folder):
    """A few stances and the portrait, in a couple of seconds."""
    draw_frames(looks, folder, PREVIEW)
    draw_portraits(looks, folder)


def finish(looks, folder, name="", progress=lambda share: None):
    """Everything the game needs."""
    draw_frames(looks, folder, None, progress)
    draw_portraits(looks, folder)
    (Path(folder) / "info.json").write_text(json.dumps({"name": name, "made": int(time.time()), "version": VERSION}))


def save(path, image):
    """OpenCV can't write to folders with Bangla or accented names on Windows, so Python does."""
    ok, data = cv2.imencode(".png", image)
    if not ok:
        raise OSError(f"could not make {path.name}")
    Path(path).write_bytes(data.tobytes())


# --- Corrections by the player ----------------------------------------------------

def choices(looks):
    """What can be changed, with the present choice, in words for the menu."""
    return {"glasses": "SUNGLASSES" if looks.shades else "GLASSES" if looks.glasses else "NONE",
            "beard": ("NONE", "STUBBLE", "BEARD")[max(looks.beard, looks.moustache)],
            "skin": int(round(looks.skin)) + 1, "top": getattr(looks, "top_name", "PHOTO"), "bottom": getattr(looks, "bottom_name", "PHOTO")}


def change(looks, what, step):
    """Moves one choice forward or back."""
    def turn(options, now):
        return options[(options.index(now) + step) % len(options)]
    now = choices(looks)
    if what == "glasses":
        new = turn(["NONE", "GLASSES", "SUNGLASSES"], now["glasses"])
        looks.glasses, looks.shades = new != "NONE", new == "SUNGLASSES"
    elif what == "beard":
        looks.beard = looks.moustache = ["NONE", "STUBBLE", "BEARD"].index(turn(["NONE", "STUBBLE", "BEARD"], now["beard"]))
    elif what == "skin":
        looks.skin = float(np.clip(now["skin"] - 1 + step, 0, len(colour.SKIN) - 1))
    elif what in ("top", "bottom"):
        cloth = getattr(looks, what + "_cloth")
        if not hasattr(cloth, "from_photo"):
            cloth.from_photo = cloth.colours.copy()
        new = turn(["PHOTO", *COLOURS], now[what])
        setattr(looks, what + "_name", new)
        cloth.colours = cloth.from_photo.copy()
        if new != "PHOTO":
            L, C, h = COLOURS[new]
            main = np.array([L, C * np.cos(h), C * np.sin(h)])
            # A pattern keeps its light and dark, in the new colour.
            for k in range(len(cloth.colours)):
                away = cloth.from_photo[k] - cloth.from_photo[0]
                cloth.colours[k] = main + (away[0], away[1] * 0.3, away[2] * 0.3)
                cloth.colours[k][0] = np.clip(cloth.colours[k][0], 0.18, 0.96)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        started = time.time()
        found = look_at(sys.argv[1])
        finish(found, sys.argv[2], "", lambda share: print(f"\r{share:4.0%}", end="", flush=True))
        print(f"\rSaved in {sys.argv[2]} after {time.time() - started:.1f} seconds")
    except photo.PhotoProblem as problem:
        sys.exit(f"\r{problem}")

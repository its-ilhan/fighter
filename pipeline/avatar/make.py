"""Makes one avatar from one photo.

    python -m avatar.make photo.jpg output_folder
"""
import json
import multiprocessing
import os
import sys
import threading
import time
from concurrent.futures import BrokenExecutor, as_completed
from pathlib import Path

import cv2
import numpy as np

from . import body, colour, photo, sprite
from .looks import STYLES
from .puppet import Puppet

POSES = Path(__file__).parent.parent.parent / "tools" / "mannequin" / "poses.json"
VERSION = 5
PREVIEW = ("idle_0", "idle_1", "idle_2", "idle_3", "win_0", "win_1", "block_high")          # what "Is this you?" shows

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


def look_at(source, woman=False):
    """What the person in a photo looks like. The photo isn't needed after this."""
    return body.measure(photo.read(source), woman)


def draw_some(looks, names):
    """Draws a few stances. Runs in a helper process when there is a pool."""
    puppet, every, out = Puppet(looks), poses(), {}
    for name in names:
        canvas = puppet.draw(every[name], mood_of(name))
        out[name] = (sprite.shrink(canvas), canvas.origin)
    return out


def wake_up():
    """Gets a helper process ready, before it is needed."""
    cv2.setNumThreads(1)
    boss = multiprocessing.parent_process()

    def leave_with_the_boss():
        boss.join()
        os._exit(0)
    if boss is not None:
        threading.Thread(target=leave_with_the_boss, daemon=True).start()
    return True


def draw_frames(looks, folder, names=None, progress=lambda share: None, pool=None):
    """Draws the stances and writes them as one sheet."""
    names = list(names or poses())
    parts = [names[i:i + 3] for i in range(0, len(names), 3)]
    frames = {}
    if pool is not None:
        jobs = []
        try:
            jobs = [pool.submit(draw_some, looks, part) for part in parts]
            for job in as_completed(jobs):
                frames.update(job.result())
                progress(len(frames) / len(names))
        except InterruptedError:
            for job in jobs:
                job.cancel()
            raise
        except (BrokenExecutor, OSError, RuntimeError):
            frames = {}                      # no helpers after all: draw it here
    if len(frames) < len(names):
        for part in parts:
            frames.update(draw_some(looks, part))
            progress(len(frames) / len(names))
    frames = {name: frames[name] for name in names}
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


def finish(looks, folder, name="", progress=lambda share: None, pool=None):
    """Everything the game needs."""
    draw_frames(looks, folder, None, progress, pool)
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
    out = {"sex": "FEMALE" if looks.woman else "MALE", "hair": looks.hair_style, "hat": "NONE" if looks.cap is None else "CAP",
           "glasses": "SHADES" if looks.shades else "GLASSES" if looks.glasses else "NONE",
           "beard": ("NONE", "STUBBLE", "BEARD")[max(looks.beard, looks.moustache)],
           "skin": int(round(looks.skin)) + 1, "top": getattr(looks, "top_name", "PHOTO"), "length": "LONG" if looks.hem > 0.12 else "SHORT",
           "legs": looks.legs, "bottom": getattr(looks, "bottom_name", "PHOTO"), "feet": looks.feet}
    if looks.woman:
        out.pop("beard")
    if looks.hair_style == "SCARF":
        out.pop("hat")
    return out


def change(looks, what, step):
    """Moves one choice forward or back."""
    def turn(options, now):
        return options[(options.index(now) + step) % len(options)]
    now = choices(looks)
    if what == "sex":
        looks.woman = not looks.woman
        looks.beard, looks.moustache = (0, 0) if looks.woman else looks.grown
        looks.hair_style = looks.styles[looks.woman]
    elif what == "hair":
        looks.hair_style = turn(STYLES[looks.woman], now["hair"])
    elif what == "hat" and "hat" in now:
        if not hasattr(looks, "own_cap"):
            looks.own_cap = np.array([0.24, 0.0, -0.01]) if looks.cap is None else looks.cap
        looks.cap = looks.own_cap if looks.cap is None else None
    elif what == "feet":
        looks.feet = turn(["SHOES", "SANDALS", "BAREFOOT"], now["feet"])
    elif what == "legs":
        body.choose_legs(looks, turn(body.LEGS, now["legs"]))
    elif what == "length":
        looks.hem = 0.0 if now["length"] == "LONG" else looks.measured["hem"] or 0.95
    elif what == "glasses":
        new = turn(["NONE", "GLASSES", "SHADES"], now["glasses"])
        looks.glasses, looks.shades = new != "NONE", new == "SHADES"
    elif what == "beard" and not looks.woman:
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

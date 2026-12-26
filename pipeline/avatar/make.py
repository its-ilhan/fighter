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

from . import body, photo, pixel
from .real import Person, Puppet

POSES = Path(__file__).parent.parent.parent / "tools" / "mannequin" / "poses.json"
VERSION = 4
PREVIEW = ("idle_0", "idle_1", "idle_2", "idle_3", "heavy_1", "kick_2", "win_0", "win_1")

# What the face does in each stance.
MOODS = [("hurt", "hurt"), ("fall", "hurt"), ("lying", "out"), ("win", "happy"), ("taunt", "happy"),
         ("heavy_1", "shout"), ("heavy_2", "shout"), ("uppercut_1", "shout"), ("uppercut_2", "shout"), ("charge", "shout"), ("slam", "shout"),
         ("ball_1", "shout"), ("throw_2", "shout"), ("kick_2", "shout"), ("jump_kick_1", "shout"),
         ("light", "angry"), ("heavy", "angry"), ("kick", "angry"), ("jump_kick", "angry"), ("crouch_punch", "angry"), ("uppercut", "angry"),
         ("sweep", "angry"), ("ball", "angry"), ("throw", "angry"), ("block", "angry"), ("get_up", "angry"), ("run", "angry")]


def poses():
    return json.loads(POSES.read_text())


def mood_of(name):
    return next((mood for start, mood in MOODS if name.startswith(start)), "calm")


def look_at(source, woman=False):
    """Cuts the person out of a photo. The photo isn't needed after this."""
    return cut(photo.read(source), woman)


def cut(picture, woman=False):
    return Person(picture, body.measure(picture, woman))


def draw_some(person, names):
    """Draws a few stances. Runs in a helper process when there is a pool."""
    puppet, every, out = Puppet(person), poses(), {}
    for name in names:
        stage = puppet.draw(every[name], mood_of(name))
        out[name] = (pixel.finish(pixel.shrink(stage), person.palette, person.light, True), stage.origin)
    return out


def choose_colours(person):
    """One small set of colours for the whole fighter, so nothing flickers when it moves."""
    if person.palette is None:
        puppet, every = Puppet(person), poses()
        small = [pixel.shrink(puppet.draw(every[name], mood_of(name))) for name in ("idle_0", "heavy_1", "win_0")]
        person.palette = pixel.Palette(pixel.lively(np.concatenate([c[drawn & ~ink] for c, drawn, ink in small]), person.light))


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


def draw_frames(person, folder, names=None, progress=lambda share: None, pool=None):
    """Draws the stances and writes them as one sheet."""
    choose_colours(person)
    names = list(names or poses())
    parts = [names[i:i + 3] for i in range(0, len(names), 3)]
    frames = {}
    if pool is not None:
        jobs = []
        try:
            jobs = [pool.submit(draw_some, person, part) for part in parts]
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
            frames.update(draw_some(person, part))
            progress(len(frames) / len(names))
    frames = {name: frames[name] for name in names}
    sheet, places = pixel.pack(frames, 2048 if len(names) > 12 else 1024)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / "body.png", sheet)
    (folder / "frames.json").write_text(json.dumps({"fine": pixel.FINE, "frames": places}))


def draw_portraits(person, folder):
    """A big picture of the head and shoulders, and a small one of the face."""
    puppet = Puppet(person)
    pose = dict(poses()["walk_3"], look=0.30)
    x, y = pose["head"]
    parts = ("torso", "head", "far_arm", "near_arm")
    pose["order"] = ["far_leg", "pelvis", "near_leg", "far_arm", "torso", "near_arm", "head"]
    for name, size, wide, up in (("portrait", 192, 44.0, 23.5), ("face", 56, 30.0, 19.5)):
        zoom = size * pixel.STEP / wide
        stage = puppet.draw(pose, "calm", (x - wide / 2 - 0.5, y + up, wide, wide), zoom, parts)
        small = tuple(part[:size, :size] for part in pixel.shrink(stage))
        colours = pixel.Palette(pixel.lively(small[0][small[1] & ~small[2]], person.light), 56)
        save(Path(folder) / f"{name}.png", pixel.finish(small, colours, person.light))


def preview(person, folder):
    """A few stances and the portrait, in a couple of seconds."""
    draw_frames(person, folder, PREVIEW)
    draw_portraits(person, folder)


def finish(person, folder, name="", progress=lambda share: None, pool=None):
    """Everything the game needs."""
    draw_frames(person, folder, None, progress, pool)
    draw_portraits(person, folder)
    (Path(folder) / "info.json").write_text(json.dumps({"name": name, "made": int(time.time()), "version": VERSION}))


def save(path, image):
    """OpenCV can't write to folders with Bangla or accented names on Windows, so Python does."""
    ok, data = cv2.imencode(".png", image)
    if not ok:
        raise OSError(f"could not make {path.name}")
    Path(path).write_bytes(data.tobytes())


# --- Corrections by the player ----------------------------------------------------

FEET = ["SHOES", "SANDALS", "BAREFOOT"]
LIGHT = 3                    # steps lighter or darker


def choices(person):
    """What can be changed, with the present choice, in words for the menu. Face, hair and
    clothes are the real ones, so there is little left to correct."""
    out = {"sex": "FEMALE" if person.woman else "MALE", "light": f"{person.light:+d}" if person.light else "0",
           "glasses": person.head.wears, "feet": person.feet}
    if person.apron is not None:
        out["legs"] = person.legs_kind
        out["length"] = "LONG" if person.hem else "SHORT"
    return out


def change(person, what, step):
    """Moves one choice forward or back."""
    def turn(options, now):
        return options[(options.index(now) + step) % len(options)]
    if what not in choices(person):
        return
    seen = person.seen_as
    if what == "sex":
        person.woman = person.head.woman = not person.woman
        person.head.make_faces()
    elif what == "glasses":
        person.head.wears = turn(["NONE", "GLASSES", "SHADES"], person.head.wears)
        person.head.make_faces()
    elif what == "light":
        person.light = (person.light + LIGHT + step) % (2 * LIGHT + 1) - LIGHT
        person.palette = None
    elif what == "feet":
        person.feet = turn(FEET, person.feet)
    elif what == "legs":
        two = seen["legs"] if seen["legs"] in ("TROUSERS", "SHORTS") else "TROUSERS"
        person.legs_kind = turn([two, "SKIRT", "LONG SKIRT"], person.legs_kind)
        if person.legs_kind == seen["legs"]:
            person.skirt, person.hem = seen["skirt"], seen["hem"]
        else:
            person.skirt = {"SKIRT": 0.95, "LONG SKIRT": 1.80}.get(person.legs_kind, 0.0)
    elif what == "length":
        person.hem = 0.0 if person.hem else seen["hem"] or 0.95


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

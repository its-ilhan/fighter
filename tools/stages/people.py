"""The people who watch the fight. They are invented: no photo is used for them.

Runs with the avatar maker's Python, because that is what draws them.
"""
import copy
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "pipeline"))
from avatar import body, looks as reading, make                            # noqa: E402
from avatar.photo import plain_face                                         # noqa: E402
from drawn.pixels import shrink                                             # noqa: E402
from drawn.puppet import Puppet                                             # noqa: E402

BLACK, WHITE = "BLACK", "WHITE"
COLOURS = {"RED": (0.56, 0.19, 0.45), "BLUE": (0.50, 0.17, -1.75), "GREEN": (0.56, 0.15, 2.45), "YELLOW": (0.82, 0.16, 1.55),
           "ORANGE": (0.68, 0.17, 0.95), "PURPLE": (0.48, 0.18, -1.05), "PINK": (0.70, 0.17, -0.10), "TEAL": (0.60, 0.11, -2.95),
           "BLACK": (0.27, 0.016, -1.45), "WHITE": (0.94, 0.006, -1.45), "GREY": (0.58, 0.012, -1.45)}


def person(woman=False, hair="SHORT", skin=4.0, top="BLUE", bottom="BLACK", kind="plain", sleeve=0.6, legs="TROUSERS", hem=0.0,
           beard=0, glasses=False, wide=1.0, grey=False, shoe="BLACK", sandals=False):
    p = reading.Looks(woman)
    p.face = reading.even_out(reading.straighten(plain_face())[0])
    reading.no_hair(p)
    p.hair, p.hair_style, p.skin = True, hair, skin
    if grey:
        p.hair_colour = np.array([0.72, 0.0, 0.0])
    p.beard = p.moustache = beard
    p.glasses, p.shades, p.glasses_size = glasses, False, (0.185, 0.150)
    p.eye_colour = np.array([0.36, 0.045, 0.055])
    lab = {k: np.array([L, C * np.cos(h), C * np.sin(h)]) for k, (L, C, h) in COLOURS.items()}
    p.top_cloth = body.Cloth(None, 1, lab[top][None])
    if kind != "plain":
        a, b = lab[top].copy(), lab[WHITE].copy()
        p.top_cloth.kind, p.top_cloth.colours, p.top_cloth.line_share = kind, np.array([a, a * 0.52 + b * 0.48, b, a * 0.45 + b * 0.55]), 0.4
        p.top_cloth.along = kind == "checks"
    p.bottom_cloth = body.Cloth(None, 1, lab[bottom][None])
    p.torso_half = np.full(body.CELLS["torso"][0], (9.0 if woman else 11.0) * wide)
    p.shoulder = (10.5 if woman else 12.5) * wide
    p.sleeve, p.leg, p.hem = sleeve, 2.0, hem
    p.skirt, p.dress, p.legs = (1.8 if legs == "LONG SKIRT" else 0.0), False, legs
    p.widths = {part: np.full(body.CELLS[part][0], v * wide) for part, v in (("upper_arm", 6.2), ("forearm", 5.0), ("thigh", 8.4), ("shin", 6.2))}
    p.shoe, p.sandals, p.neckline, p.collar = lab[shoe], sandals, 0.5, kind == "checks" or hem > 0
    p.guessed = []
    return p


RIDER = person(top="WHITE", kind="checks", bottom="TEAL", skin=2.8, sleeve=0.6, beard=1, sandals=True)
CROWD = {
    "street": [person(top="YELLOW", kind="checks", bottom="BLUE", beard=1), person(True, "LONG", 5, "RED", "WHITE", hem=1.1, sleeve=1.2),
               person(top="WHITE", bottom="WHITE", hem=1.2, sleeve=2, beard=2, grey=True, skin=3.4, sandals=True), person(True, "SCARF", 5, "TEAL", "TEAL", legs="LONG SKIRT", sleeve=2),
               person(top="GREEN", bottom="GREY", skin=3, wide=1.15), person(top="PURPLE", kind="stripes", bottom="BLUE", glasses=True, skin=4.6)],
    "rooftop": [person(True, "PONYTAIL", 5, "ORANGE", "PURPLE", hem=1.0, sleeve=1.1), person(top="TEAL", bottom="GREY", skin=4)],
    "launch": [person(top="ORANGE", kind="checks", bottom="BLUE", skin=3), person(True, "BUN", 4.6, "PINK", "RED", legs="LONG SKIRT", sleeve=1),
               person(top="WHITE", bottom="BLACK", beard=2, skin=3.2, sleeve=2)],
}


def drawn(p, names, phone=False):
    """The stances side by side in one picture, and where the feet are in each of them."""
    done = [(f, (int(round(-o[0] * 2)), int(round(o[1] * 2)))) for f, o in frames(p, names)]
    left, up = max(o[0] for _, o in done), max(o[1] for _, o in done)
    wide = left + max(f.shape[1] - o[0] for f, o in done)
    tall = up + max(f.shape[0] - o[1] for f, o in done)
    sheet = np.zeros((len(done), tall, wide, 4), np.uint8)
    for i, (f, o) in enumerate(done):
        y, x = up - o[1], left - o[0]
        sheet[i, y:y + f.shape[0], x:x + f.shape[1]] = f
        if phone and names[i].startswith("film"):
            hx, hy = left + 2 * 11, up - 2 * 89 + (2 if names[i].endswith("1") else 0)
            sheet[i, hy:hy + 13, hx:hx + 23] = (34, 20, 22, 255)
            sheet[i, hy + 2:hy + 11, hx + 2:hx + 21] = (232, 200, 120, 255)
    # Without the empty edges.
    ys, xs = np.nonzero(sheet[..., 3].max(axis=0))
    y0, y1, x0, x1 = ys.min() // 2 * 2, (ys.max() + 2) // 2 * 2, xs.min() // 2 * 2, (xs.max() + 2) // 2 * 2
    sheet = np.concatenate(list(sheet[:, y0:y1, x0:x1]), axis=1)
    wide, tall, left, up = int(x1 - x0), int(y1 - y0), int(left - x0), int(up - y0)
    return sheet, wide, tall, (left, up)


def frames(p, names):
    every, out = POSES, []
    puppet = Puppet(p)
    for n in names:
        c = puppet.draw(every[n], "happy" if n.startswith("cheer") else "calm")
        out.append((shrink(c), c.origin))
    return out


def relaxed():
    """Standing about, cheering, and filming with a phone."""
    stand = {"head": [3.5, 91.0], "crown": [3.6, 102.6], "n_shoulder": [-12.0, 77.6], "n_elbow": [-17.5, 61.4], "n_wrist": [-15.0, 47.6], "n_hand": [-13.4, 42.8],
             "f_shoulder": [12.0, 77.6], "f_elbow": [16.6, 61.6], "f_wrist": [18.8, 48.4], "f_hand": [19.6, 43.4], "n_hip": [-6.8, 43.6], "n_knee": [-7.6, 25.8],
             "n_ankle": [-9.0, 8.5], "n_toe": [0.6, 4.2], "f_hip": [6.8, 43.8], "f_knee": [8.6, 26.0], "f_ankle": [8.0, 8.5], "f_toe": [18.6, 4.2], "look": 0.35}

    def other(low=0.0, **joints):
        out = {k: ([v[0], v[1] - (low if v[1] > 40 else 0)] if isinstance(v, list) else v) for k, v in stand.items()}
        out.update({k: list(v) for k, v in joints.items()})
        return out
    cheer = dict(n_elbow=(-26, 88), n_wrist=(-23, 104), n_hand=(-21, 109), f_elbow=(26, 88), f_wrist=(24, 104), f_hand=(23, 109))
    lower = {k: (x * 1.08, y - 7) for k, (x, y) in cheer.items()}
    clap = dict(n_elbow=(-15, 62), n_wrist=(1, 66), n_hand=(6, 69), f_elbow=(20, 62), f_wrist=(13, 67), f_hand=(9, 70))
    film = dict(n_elbow=(-11, 64), n_wrist=(9, 72), n_hand=(14, 75), f_elbow=(22, 64), f_wrist=(21, 74), f_hand=(19, 78))
    return {"stand_0": stand, "stand_1": other(1.0), "cheer_0": other(**cheer), "cheer_1": other(1.5, **lower), "clap_0": other(**clap),
            "film_0": other(**film), "film_1": other(1.0, **film), **{f"ride_{i}": ride(i) for i in range(4)}}


def ride(step):
    """Someone who pedals. The saddle is at the hips and the handlebar 34 pixels in front of them."""
    out = {"head": [17.0, 96.0], "crown": [18.0, 107.6], "n_shoulder": [2.0, 82.0], "n_elbow": [16.0, 68.0], "n_wrist": [30.0, 65.0], "n_hand": [34.5, 65.5],
           "f_shoulder": [15.0, 81.0], "f_elbow": [27.0, 68.0], "f_wrist": [36.0, 66.0], "f_hand": [40.0, 66.5], "n_hip": [-6.0, 50.0], "f_hip": [3.0, 50.0], "look": 0.75}
    for side, turn in (("n", 0.0), ("f", np.pi)):
        a = -step * np.pi / 2 + turn
        ankle = np.array([13.0 + np.cos(a) * 8, 17.0 + np.sin(a) * 8])
        hip = np.array(out[f"{side}_hip"])
        middle, gap = (hip + ankle) / 2, ankle - hip
        bend = np.sqrt(max(0.0, 20.5 ** 2 - (gap @ gap) / 4))
        knee = middle + np.array([-gap[1], gap[0]]) / np.linalg.norm(gap) * bend
        out[f"{side}_knee"], out[f"{side}_ankle"], out[f"{side}_toe"] = knee.tolist(), ankle.tolist(), (ankle + (10, -4)).tolist()
    return out


POSES = relaxed()



if __name__ == "__main__":
    import json
    out = Path(sys.argv[1])
    places = {}
    jobs = [(f"{place}_{i}", p) for place, group in CROWD.items() for i, p in enumerate(group)]
    for name, p in jobs + [("rider", RIDER)]:
        names = ("ride_0", "ride_1", "ride_2", "ride_3") if name == "rider" else \
            ("film_0", "film_1", "cheer_0", "cheer_1") if name in ("street_5", "launch_1", "rooftop_1") else ("stand_0", "stand_1", "cheer_0", "cheer_1")
        sheet, wide, tall, origin = drawn(p, names, True)
        make.save(out / f"{name}.png", sheet)
        places[name] = {"size": [wide, tall], "origin": list(origin)}
    (out / "people.json").write_text(json.dumps(places))

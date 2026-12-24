"""Makes the three locations: draws every layer and writes down what moves where.

    pipeline/.venv/Scripts/python tools/stages/people.py <a folder>      (the onlookers)
    python tools/stages/build.py <the same folder>                       (needs cairocffi)
"""
import importlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

import props
from look import together

GAME = Path(__file__).parent.parent.parent / "game" / "art"


# x and y are where a thing is, "depth" is how much it moves with the camera: 0 is the sky
# and 1 is where the fighters are. Times are in seconds and speeds in pixels per second.

def crowd(place, spots, light):
    return [{"image": f"people/{place}_{i}", "at": [x, y], "depth": 0.97, "crowd": True, "flip": x > 0, "light": light, "grow": 0.93, "phase": i * 1.37} for i, (x, y) in enumerate(spots)]


def flock(images, middle, size, seconds, depth):
    return [{"image": f"props/{name}", "at": [middle[0], middle[1]], "depth": depth, "fps": 9 + i % 3, "phase": i * 0.62 + (i % 3) * 0.2,
             "circle": [size[0] - (i * 23) % 37, size[1] - (i * 7) % 12, seconds]} for i, name in enumerate(images)]


STAGES = {
    "rooftop": {
        "name": "OLD DHAKA ROOFTOP", "about": "SUNSET. KITES. NO SHOES PLEASE.", "music": "rooftop", "ground": "stone", "finisher": "kite",
        "items": ["sky", "far",
                  {"image": "props/kite_green", "at": [-60, -196], "depth": 0.2, "path": [26, 9, 7.0], "sway": [14, 5.0], "string": [40, -62]},
                  {"image": "props/kite_blue", "at": [238, -214], "depth": 0.24, "path": [20, 11, 8.3], "sway": [12, 6.0], "phase": 3.4, "string": [150, -66]},
                  "middle",
                  *flock(["pigeon", "pigeon_grey", "pigeon", "pigeon_grey", "pigeon", "pigeon", "pigeon_grey"], (130, -176), (120, 26), 13.0, 0.6),
                  {"image": "props/kite_red", "at": [-196, -186], "depth": 0.55, "path": [34, 14, 6.1], "sway": [18, 4.4], "phase": 1.6, "string": [-120, -60]},
                  {"image": "props/kite_pink", "at": [44, -226], "depth": 0.5, "path": [30, 10, 7.7], "sway": [15, 5.3], "phase": 5.2, "string": [90, -70]},
                  "near",
                  {"image": "props/laundry", "at": [-380, -128], "depth": 1.0, "fps": 7},
                  {"image": "props/bulbs_wide", "at": [-244, -126], "depth": 1.0, "fps": 1.6},
                  *crowd("rooftop", [(-300, -8), (330, -8)], "cbaab2")]},
    "launch": {
        "name": "BURIGANGA LAUNCH", "about": "MIDNIGHT ON THE RIVER.", "music": "launch", "ground": "steel", "finisher": "splash", "rock": [1.6, 6.5],
        "items": ["sky", "far",
                  *[{"image": "props/car_light", "depth": 0.12, "phase": i * 0.143, "go": {"from": [-112, -100], "to": [380, -114], "seconds": 21}} for i in range(7)],
                  {"image": "props/far_ship", "depth": 0.2, "phase": 0.3, "bob": [1, 4.0], "go": {"from": [-470, -52], "to": [470, -52], "seconds": 80}},
                  {"effect": "glitter", "area": [-376, -66, 752, 40], "depth": 0.12, "colours": ["9aa4e0", "ffd890", "5a68b0"], "count": 26},
                  {"effect": "smoke", "at": [-314, -124], "depth": 0.30, "colour": "4a4a78"},
                  {"effect": "smoke", "at": [309, -126], "depth": 0.30, "colour": "4a4a78", "phase": 2.5},
                  "middle",
                  {"image": "props/rowing_boat", "depth": 0.45, "fps": 3, "bob": [1.5, 3.1], "go": {"from": [-540, -24], "to": [540, -24], "seconds": 46}},
                  {"image": "props/rowing_boat", "depth": 0.6, "fps": 3, "flip": True, "bob": [1.5, 2.7], "phase": 0.6, "go": {"from": [560, -15], "to": [-560, -15], "seconds": 58}},
                  {"effect": "glitter", "area": [-420, -40, 840, 32], "depth": 0.5, "colours": ["7a88d0", "ffcf80", "3a4a90"], "count": 34},
                  "near",
                  {"image": "props/bulbs_deck", "at": [-382, -168], "depth": 1.0, "fps": 1.8},
                  *crowd("launch", [(-345, -8), (-318, -7), (318, -8)], "9296c0")]},
    "street": {
        "name": "BUSY STREET", "about": "TEA, TRAFFIC AND A CROWD.", "music": "street", "ground": "stone", "finisher": "rickshaw",
        "items": ["sky", "far",
                  *flock(["crow", "crow", "crow"], (-60, -206), (150, 18), 15.0, 0.2),
                  "metro",
                  {"image": "props/train", "depth": 0.30, "light": "f0f2ea", "go": {"from": [-620, -145], "to": [620, -145], "seconds": 7, "wait": 9}},
                  {"image": "props/train", "depth": 0.30, "flip": True, "light": "dfe4dc", "phase": 0.5, "go": {"from": [620, -146], "to": [-620, -146], "seconds": 7, "wait": 13}},
                  "shops",
                  {"image": "props/rickshaw", "depth": 0.88, "fps": 7, "light": "a09cae", "quiet": True, "phase": 0.6, "go": {"from": [-560, -12], "to": [560, -12], "seconds": 9, "wait": 34}},
                  "near",
                  {"effect": "steam", "at": [-440, -80], "depth": 1.0, "colour": "ffffff"},
                  {"image": "props/crow_sitting", "at": [-314, -203], "depth": 1.0, "fps": 1.3},
                  {"image": "props/crow_sitting", "at": [329, -203], "depth": 1.0, "fps": 0.9, "flip": True, "phase": 0.4},
                  *crowd("street", [(-372, -8), (-344, -6), (-212, -8), (236, -8), (266, -6), (356, -7)], "bcb8c6"),
                  {"image": "props/cng", "depth": 1.22, "front": True, "fps": 9, "go": {"from": [-640, 112], "to": [640, 112], "seconds": 6.5, "wait": 9}},
                  {"image": "props/car", "depth": 1.22, "front": True, "fps": 7, "flip": True, "phase": 0.6, "go": {"from": [640, 104], "to": [-640, 104], "seconds": 5.5, "wait": 14}}]},
}


def main(people):
    places = {f"props/{k}": v for k, v in props.build(GAME / "props", people).items()}
    (GAME / "people").mkdir(exist_ok=True)
    for name, place in json.loads((people / "people.json").read_text()).items():
        if name != "rider":
            shutil.copy(people / f"{name}.png", GAME / "people" / f"{name}.png")
            places[f"people/{name}"] = {"size": [v / 2 for v in place["size"]], "origin": [v / 2 for v in place["origin"]], "frames": 4}
    stages = {}
    for place, stage in STAGES.items():
        layers = {name: (depth, draw()) for name, depth, draw in importlib.import_module(place).LAYERS}
        for name, (_, art) in layers.items():
            art.save(GAME / "stages" / f"{place}_{name}.png")
        together(place).convert("RGB").resize((320, 180), Image.LANCZOS).save(GAME / "stages" / f"{place}_small.png")
        items = []
        for item in stage["items"]:
            if isinstance(item, str):
                depth, art = layers[item]
                name = f"stages/{place}_{item}"
                places[name] = {"size": [art.w, art.h], "origin": [-art.x0, -art.y0], "frames": 1}
                item = {"image": name, "at": [0, 0], "depth": depth}
            items.append(item)
        stages[place] = {**stage, "items": items}
    text = json.dumps({"images": places, "stages": stages}, indent=1)
    (GAME / "stages" / "stages.json").write_text(text)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

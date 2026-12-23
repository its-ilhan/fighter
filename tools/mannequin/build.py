"""Turns poses.json into the sprites and hitboxes the game uses.

    pip install cairocffi opencv-python numpy
    python build.py             sprites only
    python build.py --boxes     also start the hitboxes again from the poses
    python build.py --guides    also save large poses on green, for the avatar step

Hitboxes edited in the game's hitbox editor are kept unless --boxes is used.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from draw import Canvas, draw_pose

HERE = Path(__file__).parent
GAME = HERE.parent.parent / "game"
ART = GAME / "art" / "mannequin"
BOXES = GAME / "data" / "boxes.json"
WIDTH, HEIGHT, GROUND, ZOOM = 176, 152, 140, 8
FINE = 2          # sprite pixels per game pixel, the same as fighters made from photos

# These share one set of boxes, so standing still, walking or being hit never
# makes anybody easier or harder to hit.
STANDING = ("idle_", "walk_", "block_high", "block_walk_", "hurt_0", "hurt_1", "taunt_", "win_")
CROUCHING = ("crouch", "block_low", "hurt_low")
STAND_BOXES = [[-17, 42, 36, 56], [-22, 0, 46, 42]]
CROUCH_BOXES = [[-19, 0, 42, 63]]

# The part of the body that hits, for the poses that attack.
STRIKES = {
    "light_1": ("f_hand", 14, 9), "heavy_1": ("n_hand", 14, 12), "kick_2": ("n_toe", 14, 14),
    "crouch_punch_1": ("f_hand", 14, 9), "sweep_1": ("n_toe", 12, 13),
}
HITS = {
    "uppercut_1": [[4, 58, 36, 38]], "uppercut_2": [[2, 72, 34, 62]],
    "jump_kick_1": [[2, 10, 50, 30]], "charge_1": [[8, 36, 46, 38]], "charge_2": [[8, 36, 46, 38]],
    "slam_2": [[-4, 0, 80, 26]], "slam_3": [[-4, 0, 80, 26]],
}


def sprite(pose, zoom=ZOOM):
    canvas = Canvas(WIDTH, HEIGHT, WIDTH // 2, GROUND, zoom)
    draw_pose(canvas, pose)
    return canvas.pixels(0), canvas.pixels(1)


def to_pixel_art(layers):
    """Shrinks both layers to game size with hard edges and a few flat tones."""
    small = [cv2.resize(layer, (WIDTH * FINE, HEIGHT * FINE), interpolation=cv2.INTER_AREA).astype(np.float32) for layer in layers]
    alpha = np.stack([s[..., 3] for s in small])
    solid = alpha.sum(axis=0) > 118
    colour_wins = alpha[1] > alpha[0]
    out = []
    for i, layer in enumerate(small):
        grey = layer[..., :3] / np.maximum(layer[..., 3:], 1) * 255
        mine = solid & (colour_wins if i else ~colour_wins)
        image = np.zeros((HEIGHT * FINE, WIDTH * FINE, 4), np.uint8)
        image[..., :3] = np.clip(grey, 0, 255)
        image[..., 3] = mine * 255
        out.append(image)
    return out


def lock_palette(images, count):
    """Every frame uses the same few colours, so nothing flickers."""
    pixels = np.concatenate([im[im[..., 3] > 0][:, :3] for im in images]).astype(np.float32)
    cv2.setRNGSeed(1)
    sample = pixels[:: max(1, len(pixels) // 60000)]
    _, _, centres = cv2.kmeans(sample, count, None, (3, 40, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    for im in images:
        mask = im[..., 3] > 0
        near = ((im[mask][:, None, :3].astype(np.float32) - centres[None]) ** 2).sum(axis=2).argmin(axis=1)
        im[mask, :3] = centres[near].round().astype(np.uint8)


def round_box(left, bottom, right, top):
    return [round(left), round(bottom), round(right - left), round(top - bottom)]


def suggest_boxes(name, pose):
    if name in CROUCHING:
        return {"hurt": CROUCH_BOXES, "hit": []}
    if name.startswith(STANDING):
        return {"hurt": STAND_BOXES, "hit": []}
    body = [pose[j] for j in ("n_shoulder", "f_shoulder", "n_hip", "f_hip", "head")]
    legs = [pose[j] for j in ("n_hip", "f_hip", "n_knee", "f_knee", "n_ankle", "f_ankle")]
    if name.startswith(("kick_", "sweep_", "jump_kick_")):
        legs = [pose[j] for j in ("f_hip", "f_knee", "f_ankle", "n_hip")]   # the kicking leg gets its own box
    xs, ys = [p[0] for p in body], [p[1] for p in body]
    top = max(pose["crown"][1] - 1, max(ys) + 5)
    upper = round_box(min(xs) - 6, min(ys) - 2, max(xs) + 7, top)
    lx, ly = [p[0] for p in legs], [p[1] for p in legs]
    grounded = min(ly) < 14
    lower = round_box(max(min(lx), -20) - 3, 0 if grounded else min(ly) - 5, min(max(lx), 22) + 3, max(ly))
    if name.startswith("crouch_punch") or name.startswith("uppercut_0"):
        hurt = [list(b) for b in CROUCH_BOXES]
    elif name in ("lying", "fall_0", "fall_1"):
        every = [p for k, p in pose.items() if k not in ("order", "look")]
        hurt = [round_box(min(p[0] for p in every) + 6, max(0, min(p[1] for p in every)),
                          max(p[0] for p in every) - 10, max(p[1] for p in every) - 8)]
    else:
        hurt = [upper, lower]
    hit = HITS.get(name, [])
    if name in STRIKES:
        joint, start, half = STRIKES[name]
        x, y = pose[joint]
        hit = [round_box(start, max(0, y - half), x + 7, y + half)]
        # The outstretched arm or leg can be hit as well, but not its very tip.
        hurt.append(round_box(start, max(0, y - half + 2), x - 6, y + half - 2))
    return {"hurt": hurt, "hit": hit}


def main():
    poses = json.loads((HERE / "poses.json").read_text())
    bodies, colours = [], []
    for name, pose in poses.items():
        body, colour = to_pixel_art(sprite(pose))
        bodies.append(body)
        colours.append(colour)
    lock_palette(bodies, 12)
    lock_palette(colours, 7)

    # Pack the frames into one sheet, row by row.
    frames, x, y, row, sheet_width = {}, 0, 0, 0, 2048
    for name, body, colour in zip(poses, bodies, colours):
        ys, xs = np.nonzero(body[..., 3] | colour[..., 3])
        left, top, right, bottom = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        w, h = int(right - left), int(bottom - top)
        if x + w + 1 > sheet_width:
            x, y, row = 0, y + row + 1, 0
        # offset = from the fighter's position on the ground to the top-left corner
        frames[name] = {"rect": [x, y, w, h], "offset": [int(left) - WIDTH // 2 * FINE, int(top) - GROUND * FINE]}
        x, row = x + w + 1, max(row, h)
    height = y + row
    ART.mkdir(parents=True, exist_ok=True)
    for file, images in (("body.png", bodies), ("colour.png", colours)):
        sheet = np.zeros((height, sheet_width, 4), np.uint8)
        for name, image in zip(poses, images):
            rx, ry, w, h = frames[name]["rect"]
            ox, oy = frames[name]["offset"]
            sheet[ry:ry + h, rx:rx + w] = image[oy + GROUND * FINE:, ox + WIDTH // 2 * FINE:][:h, :w]
        cv2.imwrite(str(ART / file), sheet)
    lines = [f'\t{json.dumps(n)}: {json.dumps(f)}' for n, f in frames.items()]
    (ART / "frames.json").write_text(f'{{"fine": {FINE}, "frames": {{\n' + ",\n".join(lines) + "\n}}\n", newline="\n")

    boxes = {} if "--boxes" in sys.argv or not BOXES.exists() else json.loads(BOXES.read_text())
    boxes = {name: boxes.get(name) or suggest_boxes(name, pose) for name, pose in poses.items()}
    lines = [f'\t{json.dumps(n)}: {json.dumps(b)}' for n, b in boxes.items()]
    BOXES.write_text("{\n" + ",\n".join(lines) + "\n}\n", newline="\n")

    if "--guides" in sys.argv:
        out = HERE.parent.parent / "pipeline" / "output" / "guides"
        out.mkdir(parents=True, exist_ok=True)
        for name, pose in poses.items():
            body, colour = sprite(pose, 6)
            image = np.full((*body.shape[:2], 3), (0, 255, 0), np.float32)
            for layer in (body, colour):
                image = image * (1 - layer[..., 3:] / 255.0) + layer[..., :3]
            cv2.imwrite(str(out / f"{name}.png"), image.astype(np.uint8))
    print(f"{len(poses)} poses, sheet {sheet_width}x{height}")


if __name__ == "__main__":
    main()

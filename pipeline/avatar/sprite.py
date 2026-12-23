"""Step 5 of an avatar: turn the drawings into pixel art, two pixels per game pixel."""
import cv2
import numpy as np

from . import colour
from .puppet import ZOOM

FINE = 2                      # sprite pixels per game pixel
STEP = ZOOM // FINE           # canvas pixels per sprite pixel


def shrink(canvas):
    """One flat colour per pixel: the one that covers most of it. Ink wins early, so
    outlines never break."""
    h, w = canvas.shape[0] // STEP, canvas.shape[1] // STEP
    solid = canvas.colour >= 0
    code = np.where(solid, canvas.colour.astype(np.int32) * 5 + canvas.tone, -1)
    code[canvas.ink] = -2
    blocks = code[:h * STEP, :w * STEP].reshape(h, STEP, w, STEP).transpose(0, 2, 1, 3).reshape(h, w, STEP * STEP)
    inked = (blocks == -2).sum(axis=2)
    empty = (blocks == -1).sum(axis=2)
    order = np.sort(blocks, axis=2)
    # The most common number in each block.
    best, count, run = order[..., 0].copy(), np.ones((h, w), int), np.ones((h, w), int)
    top = np.ones((h, w), int)
    for k in range(1, STEP * STEP):
        same = order[..., k] == order[..., k - 1]
        run = np.where(same, run + 1, 1)
        better = (run > top) & (order[..., k] >= 0)
        better |= (best < 0) & (order[..., k] >= 0)
        top = np.where(better, run, top)
        best = np.where(better, order[..., k], best)
    out = np.zeros((h, w, 4), np.uint8)
    table = np.array(canvas.ramps).reshape(-1, 3)
    drawn = empty < STEP * STEP * 0.55
    paint = drawn & (best >= 0)
    out[paint, :3], out[paint, 3] = table[best[paint]], 255
    ink = drawn & ((inked >= STEP * STEP * 0.42) | (best < 0))
    out[ink, :3], out[ink, 3] = colour.INK, 255
    return out


def pack(frames, sheet_width=2048):
    """All frames on one sheet, and where each one sits. frames holds, for each name, the
    picture and the game pixel in its top left corner."""
    x = y = row = 0
    places, cuts = {}, {}
    for name, (image, origin) in frames.items():
        ys, xs = np.nonzero(image[..., 3])
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        w, h = int(x1 - x0), int(y1 - y0)
        if x + w > sheet_width:
            x, y, row = 0, y + row + 1, 0
        places[name] = {"rect": [x, y, w, h], "offset": [int(x0) + origin[0] * FINE, int(y0) - origin[1] * FINE]}
        cuts[name] = image[y0:y1, x0:x1]
        x, row = x + w + 1, max(row, h)
    sheet = np.zeros((y + row, sheet_width, 4), np.uint8)
    for name, cut in cuts.items():
        px, py, w, h = places[name]["rect"]
        sheet[py:py + h, px:px + w] = cut
    return sheet, places

"""Turns the drawings into pixel art, two pixels per game pixel."""
import numpy as np

from avatar import colour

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

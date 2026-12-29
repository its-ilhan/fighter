"""Finds hair, skin and clothes on a photo.

A small AI model does it, on this computer: "Skin-Clothes-Hair-Segmentation-using-SMP" by
Kazuhito Takahashi (MIT licence, see models_small/LICENSE.txt). It looks twice: at the whole
person, and again closely at the head.
"""
from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).parent / "models_small" / "parts.onnx"
SIZE = 512
_session = None


def look(image):
    """How much every pixel is skin, cloth and hair, from 0 to 1. The picture is a square."""
    global _session
    if _session is None:
        import onnxruntime
        _session = onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    x = cv2.cvtColor(cv2.resize(image, (SIZE, SIZE), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    x = (x / 255.0 - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    out = _session.run(None, {_session.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    return cv2.resize(out.transpose(1, 2, 0), (image.shape[1], image.shape[0]), interpolation=cv2.INTER_LINEAR)


def square(image, x, y, size):
    """A square piece of the picture, also when it goes over the edge."""
    x, y, size = int(round(x)), int(round(y)), int(round(size))
    h, w = image.shape[:2]
    pad = max(0, -x, -y, x + size - w, y + size - h)
    big = cv2.copyMakeBorder(image, pad, pad, pad, pad, cv2.BORDER_REPLICATE) if pad else image
    return big[y + pad:y + pad + size, x + pad:x + pad + size], (x, y, size)


def paste(whole, part, box, soft=0.0):
    """Puts a piece back in its place. Its edges fade into what was there."""
    x, y, size = box
    h, w = whole.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + size), min(h, y + size)
    if x1 <= x0 or y1 <= y0:
        return
    piece = part[y0 - y:y1 - y, x0 - x:x1 - x]
    if soft:
        ramp = np.clip(np.minimum(np.arange(size), np.arange(size)[::-1]) / (size * soft), 0, 1)
        fade = np.minimum.outer(ramp, ramp)[y0 - y:y1 - y, x0 - x:x1 - x, None]
        piece = piece * fade + whole[y0:y1, x0:x1] * (1 - fade)
    whole[y0:y1, x0:x1] = piece


def find(image, mask, face):
    """Skin, cloth and hair of the person, as three maps in one picture."""
    h, w = image.shape[:2]
    out = np.zeros((h, w, 3), np.float32)
    size = max(h, w)
    piece, box = square(image, (w - size) / 2, (h - size) / 2, size)
    paste(out, look(piece), box)
    # The upper and the lower half again, twice as large.
    ys = np.flatnonzero((mask > 0.5).any(axis=1))
    top, tall = (ys[0], ys[-1] - ys[0]) if len(ys) else (0, h)
    middle = np.flatnonzero((mask > 0.5).any(axis=0)).mean() if len(ys) else w / 2
    half = tall * 0.60
    for y in (top - tall * 0.04, top + tall * 0.46):
        piece, box = square(image, middle - half / 2, y, half)
        near = np.zeros_like(out)
        paste(near, look(piece), box, 0.10)
        inside = np.zeros((h, w, 1), np.float32)
        paste(inside, np.ones((box[2], box[2], 1), np.float32), box, 0.10)
        out = out * (1 - inside * 0.6) + near * 0.6
    # The head again, even larger.
    low, high = face[:, :2].min(axis=0), face[:, :2].max(axis=0)
    wide = max(high[0] - low[0], (high[1] - low[1]) * 0.75)
    cx, cy = (low + high) / 2
    size = wide * 3.4
    piece, box = square(image, cx - size / 2, cy - size * 0.44, size)
    near = np.zeros_like(out)
    paste(near, look(piece), box, 0.12)
    inside = np.zeros((h, w, 1), np.float32)
    paste(inside, np.ones((box[2], box[2], 1), np.float32), box, 0.12)
    out = out * (1 - inside * 0.75) + near * 0.75
    return out


# --- Glasses

GLASSES = Path(__file__).parent / "models_small" / "glasses.onnx"
_glasses = None


def glasses(close):
    """How sure it is that somebody wears nothing, glasses or sunglasses: three numbers that
    add up to 1. close is the picture of the face from photo.close_up.

    A tiny network, made for this game. It learned from glasses that were drawn on faces.
    """
    global _glasses
    if _glasses is None:
        import onnxruntime
        _glasses = onnxruntime.InferenceSession(str(GLASSES), providers=["CPUExecutionProvider"])
    grey = cv2.cvtColor(close, cv2.COLOR_BGR2GRAY)[0:175, 20:320]
    grey = cv2.resize(grey, (96, 56), interpolation=cv2.INTER_AREA).astype(np.float32)
    grey = (grey - grey.mean()) / max(grey.std(), 6)
    both = np.stack([grey, grey[:, ::-1]])[:, None]                # also as a mirror image
    return _glasses.run(None, {_glasses.get_inputs()[0].name: both.astype(np.float32)})[0].mean(axis=0)

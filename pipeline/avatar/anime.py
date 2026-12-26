"""Step 2 of an avatar: draw the photo again as an anime character.

Two small AI models do the drawing, on this computer: one makes flat colours with ink
lines, the other paints like an illustrator. They are the AnimeGANv2 generators by Bryan
Lee (MIT licence, see anime_models/LICENSE.txt). Light and lines come from the drawing.
The colours come from the photo, a bit stronger and in good light, so clothes keep theirs.
"""
from pathlib import Path

import cv2
import numpy as np

from . import colour

MODELS = Path(__file__).parent / "anime_models"
PAPER = (210, 205, 205)      # what is behind the person while drawing
TALL = 800                   # height of the picture for the whole body
# Each model puts its drawing a few pixels beside the photo: in the middle, and how much
# more at the edges (x, y). Measured with many photos.
BESIDE = {"anime_lines": ((-2.9, 2.0), (-3.2, 3.4)), "anime_paint": ((-0.4, 2.0), (0.0, 2.4))}
_models = {}


def draw(image, paint=0.5):
    """The picture as a drawing. paint: 0 is only flat colours and lines, 1 only paint."""
    h, w = image.shape[:2]
    big = cv2.copyMakeBorder(image, 16, 16 + (-h) % 32, 16, 16 + (-w) % 32, cv2.BORDER_REPLICATE)
    x = cv2.cvtColor(big, cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None] / 127.5 - 1
    out = 0
    for name, share in (("anime_lines", 1 - paint), ("anime_paint", paint)):
        if share <= 0:
            continue
        if name not in _models:
            import onnxruntime
            _models[name] = onnxruntime.InferenceSession(str(MODELS / f"{name}.onnx"), providers=["CPUExecutionProvider"])
        one = _models[name].run(None, {"x": x})[0][0].transpose(1, 2, 0)
        H, W = one.shape[:2]
        (cx, sx), (cy, sy) = BESIDE[name]
        place = np.array([[1 + sx / W, 0, cx - sx / 2], [0, 1 + sy / H, cy - sy / 2]])
        out = out + cv2.warpAffine(one, place, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE) * share
    out = np.clip((out + 1) * 127.5, 0, 255).astype(np.uint8)
    return cv2.cvtColor(out, cv2.COLOR_RGB2BGR)[16:16 + h, 16:16 + w]


class Light:
    """Puts everything in good light: how much lighter it has to be, and the skin."""

    def __init__(self, photo):
        self.skin = colour.to_lab(photo.skin)
        goal = np.interp(self.skin[0], [0.35, 0.60, 0.82], [0.58, 0.70, 0.84])
        self.curve = float(np.clip(np.log(goal) / np.log(np.clip(self.skin[0], 0.1, 0.97)), 0.45, 1.15))
        hue = np.arctan2(self.skin[2], self.skin[1])
        # Warm and healthy, never grey, pink or green.
        self.hue, self.strong = float(np.clip(hue, 0.86, 1.04)), float(np.clip(np.hypot(*self.skin[1:]) * 1.7, np.interp(goal, [0.70, 0.84], [0.092, 0.076]), 0.108))

    def better(self, image):
        lab = colour.to_lab(image)
        lab[..., 0] = np.clip(lab[..., 0], 0, 1) ** self.curve
        return np.clip(colour.to_bgr(lab), 0, 255).astype(np.uint8)

    def colours(self, drawn, photo, keep=0.25):
        """The drawing with the colours of the photo (already in good light)."""
        a = colour.to_lab(drawn)
        b = colour.to_lab(cv2.bilateralFilter(photo, 9, 34, 6))
        L = a[..., 0] * (1 - keep) + b[..., 0] * keep
        ab = b[..., 1:]
        strong = np.hypot(ab[..., 0], ab[..., 1])
        more = strong * (1.08 + 0.45 * np.clip((0.11 - strong) / 0.07, 0, 1))      # dull colours need it most
        more = np.where(more > 0.16, 0.16 + (more - 0.16) * 0.6, more)
        new = ab * (more / np.maximum(strong, 1e-4))[..., None]
        # Skin, wherever it is.
        far = np.hypot(ab[..., 0] - self.skin[1], ab[..., 1] - self.skin[2])
        lit = b[..., 0] - np.clip(self.skin[0], 0.1, 0.97) ** self.curve
        skin = np.exp(-(far / 0.030) ** 2 - (np.where(lit < 0, lit / 0.24, lit / 0.16)) ** 2)[..., None]
        tone = self.strong * np.array([np.cos(self.hue), np.sin(self.hue)])
        new = new * (1 - skin) + tone * skin
        # Ink lines and white shine have less colour.
        new = new * np.clip(L / np.maximum(b[..., 0], 0.05), 0.35, 1.05)[..., None] * np.clip((1.05 - L) / 0.12, 0.1, 1)[..., None]
        return np.clip(colour.to_bgr(np.dstack([L, new])), 0, 255).astype(np.uint8)

    def one(self, bgr):
        """The same for one colour."""
        patch = np.full((9, 9, 3), np.clip(bgr, 0, 255), np.uint8)
        lit = self.better(patch)
        return self.colours(lit, lit)[4, 4].astype(np.float32)


def body(photo, light):
    """The whole person as a drawing, with the same size and place as on the photo."""
    lit = light.better(photo.natural)
    m = np.clip((photo.mask - 0.35) / 0.3, 0, 1)[..., None]
    alone = (lit * m + np.array(PAPER) * (1 - m)).astype(np.uint8)
    ys, xs = np.nonzero(photo.mask > 0.5)
    h, w = photo.mask.shape
    y0, y1, x0, x1 = max(0, ys.min() - 24), min(h, ys.max() + 24), max(0, xs.min() - 24), min(w, xs.max() + 24)
    part = alone[y0:y1, x0:x1]
    s = min(1.0, TALL / part.shape[0])
    small = cv2.resize(part, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    drawn = cv2.resize(draw(small, 0.35), (part.shape[1], part.shape[0]), interpolation=cv2.INTER_CUBIC)
    out = lit.copy()
    out[y0:y1, x0:x1] = light.colours(drawn, lit[y0:y1, x0:x1])
    return out

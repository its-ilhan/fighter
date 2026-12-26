"""Step 5 of an avatar: turn the drawings into pixel art, two pixels per game pixel."""
import cv2
import numpy as np

from . import colour
from .stage import INK

FINE = 2                      # sprite pixels per game pixel
STEP = 6 // FINE              # canvas pixels per sprite pixel
EDGE = (166, 200, 219)        # a thin light line around everything, for dark clothes at night


def blocks(x):
    h, w = x.shape[0] // STEP, x.shape[1] // STEP
    x = x[:h * STEP, :w * STEP].reshape(h, STEP, w, STEP, *x.shape[2:])
    return x.sum(axis=(1, 3))


def shrink(stage):
    """One colour per pixel: the average of the photo there. Ink wins early, so outlines
    never break. Returns colours as numbers with fractions, what is drawn, and the ink."""
    paint = stage.solid & ~stage.ink
    count = blocks(paint.astype(np.float32))
    colours = blocks(stage.rgb * paint[..., None]) / np.maximum(count, 1)[..., None]
    ink = blocks(stage.ink.astype(np.float32))
    full = STEP * STEP
    drawn = count + ink > full * 0.45
    ink = drawn & ((ink >= full * 0.45) | (count < 0.5))
    return colours, drawn, ink


def lively(colours, light=0):
    """A little more colour, as on a good screen. The hue never changes. light goes from
    -3 to 3, for a player who finds the fighter too dark or too light."""
    lab = colour.to_lab(colours)
    lab[..., 1:] *= 1.16
    # Black cloth gets a little lighter than the ink of the outlines, so its shape and
    # pattern can be seen.
    lab[..., 0] += 0.075 * np.clip(1 - lab[..., 0] / 0.46, 0, 1)
    if light:
        lab[..., 0] = np.clip(lab[..., 0], 0, 1) ** (1 - 0.13 * light)
    return np.clip(colour.to_bgr(lab), 0, 255)


def crisp(colours, drawn, strength=0.55):
    """Small details get a little stronger, because a pixel averages them away."""
    m = drawn.astype(np.float32)
    soft = cv2.GaussianBlur(colours * m[..., None], (0, 0), 1.3) / np.maximum(cv2.GaussianBlur(m, (0, 0), 1.3), 1e-3)[..., None]
    return np.clip(colours + (colours - soft) * strength, 0, 255)


class Palette:
    """The colours of one fighter. Pixel art has few of them, and they are all taken from
    the photo."""

    def __init__(self, samples, count=40):
        samples = samples[::max(1, len(samples) // 24000)]
        lab = colour.to_lab(samples).astype(np.float32) * (1.0, 1.7, 1.7)
        lab = lab.astype(np.float32)
        cv2.setRNGSeed(1)
        _, _, centres = cv2.kmeans(lab, min(count, len(lab)), None, (3, 30, 1e-4), 2, cv2.KMEANS_PP_CENTERS)
        self.centres = centres
        self.bgr = np.clip(colour.to_bgr(centres / (1.0, 1.7, 1.7)), 0, 255).round().astype(np.uint8)

    def paint(self, colours):
        """The nearest colour of the palette for each of a list of colours."""
        lab = (colour.to_lab(colours) * (1.0, 1.7, 1.7)).astype(np.float32)
        return self.bgr[(2 * lab @ self.centres.T - (self.centres ** 2).sum(axis=1)).argmax(axis=1)]


def finish(small, palette, light=0, edge=False):
    colours, drawn, ink = small
    out = np.zeros((*drawn.shape, 4), np.uint8)
    body = drawn & ~ink
    out[body, :3] = palette.paint(crisp(lively(colours, light), body)[body])
    out[ink, :3] = INK.astype(np.uint8)
    out[drawn, 3] = 255
    if edge:
        around = cv2.dilate(drawn.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)), iterations=2).astype(bool) & ~drawn
        out[around] = (*EDGE, 255)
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

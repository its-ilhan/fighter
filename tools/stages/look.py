"""Puts the layers of a location together, the way the game shows them:  look.py rooftop 0 out.png"""
import importlib
import sys

import numpy as np
from PIL import Image

from paint import FINE


def together(place, cam=0, zoom=1):
    out = Image.new("RGBA", (640 * FINE, 360 * FINE))
    for name, depth, draw in importlib.import_module(place).LAYERS:
        a = draw()
        p = a.pixels()
        im = Image.fromarray(np.dstack([p[..., 2], p[..., 1], p[..., 0], np.where(p[..., 3] > 127, 255, 0).astype(np.uint8)]))
        x = 320 - cam * depth + a.x0
        out.alpha_composite(im.crop((max(0, int(-x * FINE)), max(0, int(-(268 + a.y0) * FINE)), im.width, im.height)), (max(0, int(x * FINE)), max(0, int((268 + a.y0) * FINE))))
    return out


if __name__ == "__main__":
    together(sys.argv[1], float(sys.argv[2])).convert("RGB").save(sys.argv[3])

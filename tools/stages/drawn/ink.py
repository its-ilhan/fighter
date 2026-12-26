"""Drawing tools: smooth shapes, light, folds and outlines.

Every shape is a mask with a colour number. Light is worked out as if each shape were
softly rounded, then cut into five flat tones, which gives the look of drawn art.
"""
import cv2
import numpy as np

LIGHT = np.array([0.46, -0.66, 0.60])         # from the front and above; fighters face right
LIGHT = LIGHT / np.linalg.norm(LIGHT)
DEEP, SHADE, BASE, LIT, SHINE = range(5)


def spline(points, closed=True, steps=8):
    """A smooth curve through some points."""
    p = np.asarray(points, float)
    n = len(p)
    if closed:
        a, b, c, d = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    else:
        q = np.vstack([p[:1] * 2 - p[1:2], p, p[-1:] * 2 - p[-2:-1]])
        a, b, c, d = q[:-3], q[1:-2], q[2:-1], q[3:]
    t = np.linspace(0, 1, steps, endpoint=False)[None, :, None]
    a, b, c, d = (v[:, None] for v in (a, b, c, d))
    out = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
    out = out.reshape(-1, 2)
    return out if closed else np.vstack([out, p[-1:]])


class Canvas:
    """The drawing. Kept as numbers (which colour, which tone), so it stays flat and clean."""

    def __init__(self, width, height):
        self.shape = (height, width)
        self.colour = np.full(self.shape, -1, np.int16)
        self.tone = np.zeros(self.shape, np.int8)
        self.ink = np.zeros(self.shape, bool)
        self.head = np.zeros(self.shape, bool)
        self.ramps = []

    def add_ramp(self, tones):
        self.ramps.append(np.asarray(tones, np.uint8))
        return len(self.ramps) - 1

    def fill(self, points):
        """The mask of a closed curve."""
        m = np.zeros(self.shape, np.uint8)
        cv2.fillPoly(m, [np.round(np.asarray(points) * 16).astype(np.int32)], 1, cv2.LINE_8, 4)
        return m.astype(bool)

    def tube(self, points, radii):
        """The mask of a line with a changing thickness."""
        m = np.zeros(self.shape, np.uint8)
        p, r = np.asarray(points, float), np.asarray(radii, float)
        for (x, y), q in zip(p, r):
            cv2.circle(m, (int(round(x * 16)), int(round(y * 16))), int(round(q * 16)), 1, -1, cv2.LINE_8, 4)
        d = np.diff(p, axis=0)
        size = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        side = np.stack([-d[:, 1], d[:, 0]], axis=1) / size
        for i in range(len(d)):
            quad = np.array([p[i] + side[i] * r[i], p[i + 1] + side[i] * r[i + 1], p[i + 1] - side[i] * r[i + 1], p[i] - side[i] * r[i]])
            cv2.fillConvexPoly(m, np.round(quad * 16).astype(np.int32), 1, cv2.LINE_8, 4)
        return m.astype(bool)

    def stroke(self, points, thick, taper=True):
        """The mask of a pen line. Tapered lines get thin at both ends."""
        p = np.asarray(points, float)
        t = np.linspace(0, 1, len(p))
        r = thick / 2 * (np.clip(np.sin(np.pi * np.clip(t, 0.04, 0.96)) * 1.5, 0.35, 1) if taper else np.ones(len(p)))
        return self.tube(p, r)

    def light(self, mask, round_by, folds=None, light=LIGHT):
        """How much light falls on a softly rounded shape, from -1 to 1."""
        ys, xs = np.nonzero(mask)
        if not len(ys):
            return np.zeros(self.shape, np.float32)
        y0, y1, x0, x1 = max(0, ys.min() - 3), ys.max() + 4, max(0, xs.min() - 3), xs.max() + 4
        part = np.pad(mask[y0:y1, x0:x1], 1, mode="edge")      # a shape goes on past the edge of the picture
        d = cv2.distanceTransform(part.astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1]
        d = np.minimum(d, round_by)
        height = np.sqrt(np.maximum(d * (2 * round_by - d), 0))
        soft = max(1.0, round_by * 0.16)
        height = cv2.GaussianBlur(height, (0, 0), soft)
        if folds is not None:
            height = height + folds[y0:y1, x0:x1]
        gx = cv2.Sobel(height, cv2.CV_32F, 1, 0, ksize=3) / 8
        gy = cv2.Sobel(height, cv2.CV_32F, 0, 1, ksize=3) / 8
        size = np.sqrt(gx * gx + gy * gy + 1)
        out = np.zeros(self.shape, np.float32)
        out[y0:y1, x0:x1] = (-gx * light[0] - gy * light[1] + light[2]) / size
        return out

    def outline(self, mask, thick, skip=None):
        """Ink around a shape, on whatever is behind it."""
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(thick) * 2 + 1,) * 2)
        ring = cv2.dilate(mask.astype(np.uint8), k).astype(bool) & ~mask
        if skip is not None:
            ring &= ~skip
        self.ink |= ring

    def paint(self, mask, colour, tone, darker=0):
        """Puts a shape on top. colour is a number or a map of numbers, tone a map."""
        self.colour[mask] = colour[mask] if isinstance(colour, np.ndarray) else colour
        level = tone[mask] if isinstance(tone, np.ndarray) else tone
        self.tone[mask] = np.clip(level - darker, 0, 4)
        self.ink[mask] = False

    def shadow(self, mask, by=1):
        """Darkens what is already there, for example under an arm."""
        inside = mask & (self.colour >= 0)
        self.tone[inside] = np.maximum(self.tone[inside] - by, 0)

    def picture(self, ink_colour):
        """The finished drawing in colours, and which pixels are drawn."""
        solid = self.colour >= 0
        table = np.array(self.ramps)
        out = np.zeros((*self.shape, 3), np.uint8)
        out[solid] = table[self.colour[solid], self.tone[solid]]
        out[self.ink] = ink_colour
        return out, solid | self.ink


def tones(light, cuts=(0.16, 0.42, 0.90, 0.985)):
    """Cuts smooth light into the five flat tones."""
    return np.digitize(light, cuts).astype(np.int8)

"""A small pixel painter for the backgrounds.

Everything is measured in game pixels, like the match itself: x = 0 is the middle of the
stage, y = 0 is the ground and up is negative. Each game pixel is two art pixels wide, the
same as on the fighters. Edges are always hard, and soft light is made of dots.
"""
import math
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FINE = 2
FONTS = {"sign": Path(__file__).parent / "fonts/Atma-Bold.ttf",
         "plain": Path(__file__).parent.parent.parent / "game/fonts/BalooDa2-Bold.ttf"}
BAYER = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
                  [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                  [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64.0


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(c[:3])


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def dark(c, t=0.25):
    return mix(c, (0.05, 0.03, 0.12), t)


def light(c, t=0.25):
    return mix(c, (1.0, 0.97, 0.88), t)


class Art:
    """One layer. Covers x0..x0+w and y0..y0+h in game pixels."""

    def __init__(self, x0, y0, w, h, seed=1):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.random = np.random.default_rng(seed)
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * FINE, h * FINE)
        self.c = self._context(self.surface)
        self.haze = None            # (colour, amount): everything is mixed with this

    def _context(self, surface):
        c = cairo.Context(surface)
        c.set_antialias(cairo.ANTIALIAS_NONE)
        c.scale(FINE, FINE)
        c.translate(-self.x0, -self.y0)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        return c

    def _use(self, color):
        color = rgb(color)
        if self.haze:
            color = mix(color, *self.haze)
        self.c.set_source_rgb(*color)

    def pick(self, options):
        return options[int(self.random.integers(len(options)))]

    def between(self, a, b):
        return float(self.random.uniform(a, b))

    def chance(self, p):
        return self.random.random() < p

    # --- Shapes

    def rect(self, x, y, w, h, color):
        self._use(color)
        self.c.rectangle(x, y, w, h)
        self.c.fill()

    def poly(self, points, color):
        self._use(color)
        self.c.move_to(*points[0])
        for p in points[1:]:
            self.c.line_to(*p)
        self.c.close_path()
        self.c.fill()

    def oval(self, x, y, rx, ry, color, start=0.0, end=2 * math.pi):
        self._use(color)
        self.c.save()
        self.c.translate(x, y)
        self.c.scale(rx, ry)
        self.c.arc(0, 0, 1, start, end)
        self.c.close_path()
        self.c.restore()
        self.c.fill()

    def ring(self, x, y, rx, ry, color, width=1.0, start=0.0, end=2 * math.pi):
        self._use(color)
        self.c.save()
        self.c.translate(x, y)
        self.c.scale(rx, ry)
        self.c.arc(0, 0, 1, start, end)
        self.c.restore()
        self.c.set_line_width(width)
        self.c.stroke()

    def line(self, points, color, width=1.0):
        self._use(color)
        self.c.move_to(*points[0])
        for p in points[1:]:
            self.c.line_to(*p)
        self.c.set_line_width(width)
        self.c.stroke()

    def curve(self, a, b, sag, color, width=0.5):
        """A wire that hangs between two points."""
        self.line([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 28)], color, width)

    # --- Pixels

    def pixels(self):
        """The layer as an array that can be changed: blue, green, red, alpha."""
        self.surface.flush()
        return np.frombuffer(self.surface.get_data(), np.uint8).reshape(self.h * FINE, self.w * FINE, 4)

    def grid(self):
        """The game position of every art pixel."""
        yy, xx = np.mgrid[:self.h * FINE, :self.w * FINE]
        return xx / FINE + self.x0, yy / FINE + self.y0, np.tile(BAYER, (self.h * FINE // 8 + 1, self.w * FINE // 8 + 1))[:self.h * FINE, :self.w * FINE]

    def _part(self, x, y, w, h):
        a, b = max(0, int((x - self.x0) * FINE)), max(0, int((y - self.y0) * FINE))
        return slice(b, max(b, min(self.h * FINE, int((y + h - self.y0) * FINE)))), slice(a, max(a, min(self.w * FINE, int((x + w - self.x0) * FINE))))

    def sky(self, stops, tones=22):
        """From top to bottom, in flat tones that run into each other with dots."""
        p = self.pixels()
        _, y, dots = self.grid()
        t = (y - self.y0) / self.h
        where = [s[0] for s in stops]
        n = len(p)
        ramp = np.array([[np.interp(k / tones, where, [rgb(s[1])[c] for s in stops]) for c in (2, 1, 0)] for k in range(tones + 1)])
        level = np.clip(np.floor(t * tones + dots), 0, tones).astype(int)
        p[..., :3] = np.round(ramp[level] * 255)
        p[..., 3] = 255
        return n

    def blend(self, amount, color, inside=None, steps=4):
        """Mixes a colour in, for each pixel by an amount from 0 to 1, in a few dotted steps."""
        p = self.pixels()
        _, _, dots = self.grid()
        a = np.floor(np.clip(amount, 0, 1) * steps + dots) / steps
        a = np.clip(a, 0, 1) * (p[..., 3] > 0)
        if inside is not None:
            a = a * inside
        c = np.array(rgb(color))[::-1] * 255
        p[..., :3] = np.round(p[..., :3] * (1 - a[..., None]) + c * a[..., None])

    def glow(self, x, y, r, color, strength=0.7, steps=4):
        xx, yy, _ = self.grid()
        d = np.hypot(xx - x, yy - y) / r
        self.blend(np.clip(1 - d, 0, 1) ** 1.6 * strength, color, steps=steps)

    def shade(self, x, y, w, h, color, top, bottom, steps=4):
        """A vertical shadow or light over a part of the layer."""
        _, yy, _ = self.grid()
        inside = np.zeros(yy.shape, bool)
        inside[self._part(x, y, w, h)] = True
        self.blend(top + (bottom - top) * np.clip((yy - y) / h, 0, 1), color, inside, steps)

    def dirt(self, x, y, w, h, color, amount=0.05, size=2.0, strength=0.65):
        """Stains and wear."""
        rows, cols = self._part(x, y, w, h)
        p = self.pixels()[rows, cols]
        if p.size == 0:
            return
        noise = cv2.GaussianBlur(self.random.normal(0, 1, p.shape[:2]).astype(np.float32), (0, 0), size)
        cut = np.quantile(noise, 1 - amount)
        c = np.array(mix(color, *self.haze) if self.haze else rgb(color))[::-1] * 255
        m = (noise > cut) & (p[..., 3] > 0)
        p[m, :3] = np.round(p[m, :3] * (1 - strength) + c * strength)

    def mirror(self, line, deep, tint, amount=0.45, wobble=2.0):
        """What stands above the line is seen again in the water below it, broken up by the waves."""
        p = self.pixels()
        n = int((line - self.y0) * FINE)
        above = p.copy()
        for k in range(min(deep * FINE, len(p) - n)):
            up = n - 1 - int(k * 1.15)
            if up < 0:
                break
            shift = int(round(np.sin(k * 0.9) * wobble * (0.4 + k / 40) + np.sin(k * 0.37 + 1) * wobble))
            row = np.roll(above[up], shift, axis=0)
            seen = (row[:, 3] > 0) & ((k % 7) < 5 if k > 16 else True)
            t = min(0.93, amount + k / (deep * FINE) * 0.5)
            c = np.array(rgb(tint))[::-1] * 255
            p[n + k, seen, :3] = np.round(row[seen, :3] * (1 - t) + c * t)
            p[n + k, seen, 3] = 255

    # --- Groups

    def group(self):
        return Group(self)

    def text(self, words, x, y, size, color, font="sign", stretch=1.0):
        """Words, centred on x, with y as the middle."""
        face = ImageFont.truetype(str(FONTS[font]), int(size * FINE), layout_engine=ImageFont.Layout.RAQM)
        box = face.getbbox(words)
        image = Image.new("L", (box[2] - box[0] + 4, box[3] - box[1] + 4))
        ImageDraw.Draw(image).text((2 - box[0], 2 - box[1]), words, 255, font=face)
        m = np.asarray(image.resize((max(1, int(image.width * stretch)), image.height))) > 110
        a, b = int((x - self.x0) * FINE) - m.shape[1] // 2, int((y - self.y0) * FINE) - m.shape[0] // 2
        p = self.pixels()
        ys, xs = np.nonzero(m)
        ys, xs = ys + b, xs + a
        ok = (ys >= 0) & (xs >= 0) & (ys < p.shape[0]) & (xs < p.shape[1])
        c = mix(color, *self.haze) if self.haze else rgb(color)
        p[ys[ok], xs[ok]] = [*(int(v * 255) for v in c[::-1]), 255]
        return m.shape[1] / FINE

    def save(self, path):
        p = self.pixels()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.dstack([p[..., 2], p[..., 1], p[..., 0], np.where(p[..., 3] > 127, 255, 0).astype(np.uint8)])).save(path)


class Group:
    """Shapes that get one dark outline together:  with art.group(): ..."""

    def __init__(self, art, ink="1a1426", width=1):
        self.art, self.ink, self.width = art, ink, width

    def __enter__(self):
        art = self.art
        self.old = art.surface, art.c
        art.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, art.w * FINE, art.h * FINE)
        art.c = art._context(art.surface)
        return art

    def __exit__(self, *_):
        art = self.art
        mine = art.pixels().copy()
        art.surface, art.c = self.old
        solid = (mine[..., 3] > 127).astype(np.uint8)
        wide = cv2.dilate(solid, cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)), iterations=self.width)
        p = art.pixels()
        ink = mix(self.ink, *art.haze) if art.haze else rgb(self.ink)
        p[wide > 0] = [*(int(v * 255) for v in ink[::-1]), 255]
        p[solid > 0] = mine[solid > 0]

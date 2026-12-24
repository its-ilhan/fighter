"""Things that move in the locations, and the things that the finishers use.

Every prop is a strip of frames. Its origin is the point that is placed in the world.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from paint import FINE, Art, dark, light, mix

PROPS = {}


def prop(name, x0, y0, w, h, frames=1, outline=True):
    """x0, y0 is the top left corner, seen from the origin."""
    def keep(draw):
        PROPS[name] = (x0, y0, w, h, frames, draw, outline)
        return draw
    return keep


def make_strip(name, people):
    x0, y0, w, h, frames, draw, outline = PROPS[name]
    out = Image.new("RGBA", (w * FINE * frames, h * FINE))
    for i in range(frames):
        a = Art(x0, y0, w, h, 5)
        if outline:
            with a.group():
                draw(a, i)
        else:
            draw(a, i)
        after = globals().get(f"{name}_after")
        if after:
            after(a, i)
        p = a.pixels()
        picture = Image.fromarray(np.dstack([p[..., 2], p[..., 1], p[..., 0], np.where(p[..., 3] > 127, 255, 0).astype(np.uint8)]))
        if name == "rickshaw":
            picture = with_rider(picture, i, people)
        out.paste(picture, (i * w * FINE, 0))
    return out, {"size": [w, h], "origin": [-x0, -y0], "frames": frames}


# --- In the sky ----------------------------------------------------------------

def kite(a, one, two, s=1.0):
    a.poly([(0, -17 * s), (15 * s, 0), (0, 17 * s), (-15 * s, 0)], one)
    a.poly([(0, -17 * s), (15 * s, 0), (0, 0)], two)
    a.poly([(0, 17 * s), (-15 * s, 0), (0, 0)], two)
    a.poly([(-4 * s, 21 * s), (4 * s, 21 * s), (0, 14 * s)], one)
    a.line([(0, -17 * s), (0, 17 * s)], "3a2438", 0.5)
    a.line([(-15 * s, 0), (0, -7 * s), (15 * s, 0)], "3a2438", 0.5)


for _name, _one, _two in (("kite_red", "e8404a", "ffd84a"), ("kite_blue", "2f7ad8", "f4f0e4"), ("kite_green", "2fa85a", "ff8a3c"), ("kite_pink", "d83c9a", "5ad8d8")):
    prop(_name, -10, -11, 20, 25)(lambda a, i, p=_one, q=_two: kite(a, p, q, 0.55))


@prop("big_kite", -80, -92, 160, 200)
def big_kite(a, i):
    kite(a, "e8404a", "ffd84a", 4.6)
    a.oval(-17, -14, 6, 8, "ffffff")
    a.oval(17, -14, 6, 8, "ffffff")
    a.oval(-15, -13, 2.5, 4, "1a1426")
    a.oval(19, -13, 2.5, 4, "1a1426")
    a.oval(0, 10, 18, 12, "3a1a2a", 0, np.pi)
    a.rect(-13, 10, 26, 4, "ffffff")
    for k in range(6):
        x = np.sin(k * 1.2) * 5
        a.poly([(x - 9, 84 + k * 4), (x + 9, 88 + k * 4), (x + 9, 84 + k * 4), (x - 9, 88 + k * 4)], ["2f7ad8", "ffd84a", "2fa85a"][k % 3])


def bird(a, i, body, wing, beak):
    lift = [-7, -2, 5, -1][i]
    a.poly([(-9, 1), (-3, -1.5), (-3, 2)], dark(body, 0.2))
    a.oval(0, 0, 5, 2.4, body)
    a.oval(5, -1.4, 2, 1.8, body)
    a.poly([(6.5, -2), (9, -1), (6.5, -0.5)], beak)
    a.poly([(-3, -1), (3, -1), (-1, lift)], wing)
    a.poly([(-1, -1), (3, -1), (-6, lift * 0.9)], wing)


prop("pigeon", -10, -9, 20, 17, 4)(lambda a, i: bird(a, i, "e9e6f0", "b9bcd2", "f0a040"))
prop("pigeon_grey", -10, -9, 20, 17, 4)(lambda a, i: bird(a, i, "8e94ae", "6c7290", "f0a040"))
prop("crow", -10, -9, 20, 17, 4)(lambda a, i: bird(a, i, "2a2838", "3c3a50", "6a6878"))


@prop("crow_sitting", -9, -13, 18, 14, 2)
def crow_sitting(a, i):
    a.poly([(-3, -4), (-8, 0), (-6, -5)], "2a2838")
    a.oval(-0.5, -4.5, 4, 3, "2a2838")
    a.oval(3, -8.5 + i, 2.2, 2.1, "2a2838")
    a.poly([(4.5, -9 + i), (8, -7.5 + i * 2), (4.5, -7.4 + i)], "6a6878")
    a.rect(0, -2, 0.5, 2, "6a6878")
    a.rect(3.4, -9 + i, 0.5, 0.5, "ffffff")


# --- On the roof -----------------------------------------------------------------

@prop("laundry", -4, -4, 142, 70, 6)
def laundry(a, i):
    t = i / 6 * 2 * np.pi
    line = lambda x: 5 * 4 * (x / 134) * (1 - x / 134)
    things = [(6, 22, 48, "c8404a", "checks"), (32, 17, 30, "f4f0e8", "shirt"), (53, 30, 55, "2fa89a", "saree"), (87, 18, 28, "f0b83c", "shirt"), (109, 20, 40, "3c6ac8", "checks")]
    for n, (x, w, h, c, kind) in enumerate(things):
        for k in range(int(h * 2)):
            d = k / (h * 2)
            push = np.sin(t - d * 2.6 + n) * 5.0 * d ** 1.4 + 2.5 * d
            y = line(x + w / 2) + k / 2
            grow = 0.0
            if kind == "shirt" and k < 22:
                grow = 4
            a.rect(x + push - grow, y, w + grow * 2, 0.6, c)
            if kind == "checks":
                if (k // 3) % 4 == 0:
                    a.rect(x + push, y, w, 0.6, light(c, 0.45))
                for q in range(3, w, 6):
                    a.rect(x + push + q, y, 1.5, 0.6, light(c, 0.35))
            if kind == "saree":
                a.rect(x + push, y, 3, 0.6, "f0c84a")
                a.rect(x + push + w - 3, y, 3, 0.6, "f0c84a")
                if k > h * 2 - 10:
                    a.rect(x + push, y, w, 0.6, "f0c84a")
            shade_at = (0.5 + 0.35 * np.sin(t - d * 2.0 + n)) * w
            a.rect(x + push + shade_at, y, w * 0.14, 0.6, dark(c, 0.22))
        for q in (x + 2, x + w - 3):
            a.rect(q, line(q) - 2, 1.5, 4, "e8c89a")
    a.line([(x, line(x)) for x in np.linspace(0, 134, 30)], "3a2a40", 0.5)


def bulbs(a, i, w, sag, colours, step=13):
    pts = [(x, sag * 4 * (x / w) * (1 - x / w)) for x in np.linspace(0, w, 60)]
    a.line(pts, "2a2038", 0.5)
    n = int(w / step)
    for k in range(1, n):
        x = k * w / n
        y = sag * 4 * (x / w) * (1 - x / w)
        c = colours[k % len(colours)]
        on = (k + i) % 2 == 0
        a.rect(x - 0.5, y, 1, 2, "2a2038")
        if on:
            for r, every in ((10, 4), (7, 2)):
                for u in range(-r, r + 1):
                    for v in range(-r, r + 1):
                        px, py = int(2 * x) + u, int(2 * (y + 3.5)) + v
                        if u * u + v * v < r * r and py % 2 == 0 and (px + py) % every == 0:
                            a.rect(px / 2, py / 2, 0.5, 0.5, c)
        a.oval(x, y + 3.5, 1.8, 2.2, light(c, 0.55) if on else dark(c, 0.35))


prop("bulbs_wide", -4, -4, 516, 44, 2, False)(lambda a, i: bulbs(a, i, 508, 26, ["ffd84a", "ff6a5a", "6ae07a", "5ab8ff"]))
prop("bulbs_deck", -4, -4, 764, 48, 2, False)(lambda a, i: bulbs(a, i, 756, 28, ["ffd84a", "ff7a4a", "ffe9a0", "ff5a7a", "5ad8ff"], 14))


# --- On the river -----------------------------------------------------------------

@prop("rowing_boat", -52, -40, 104, 48, 4)
def rowing_boat(a, i):
    lean = [0, 2, 3, 1][i]
    a.poly([(-48, -9), (-34, 0), (30, 0), (50, -11), (30, -5), (-32, -4)], "6a4434")
    a.poly([(-46, -8), (-33, -4.5), (30, -5.5), (48, -10.5), (30, -3), (-33, -2)], "9a6a48")
    a.oval(-8, -4, 19, 14, "b08444", np.pi, 2 * np.pi)
    for k in range(5):
        a.line([(-26 + k * 9, -5), (-22 + k * 7, -16)], "8a6434", 0.5)
    a.oval(4, -4, 8, 11, "3a2434", np.pi, 2 * np.pi)
    # The boatman and his long oar.
    a.rect(29 + lean, -28, 6, 13, "e8e0d0")
    a.rect(29, -16, 6, 11, "3a7a9a")
    a.oval(32 + lean * 1.3, -31.5, 3.2, 3.6, "8a5a3c")
    a.rect(29 + lean * 1.3, -35.5, 6.5, 2.5, "d8483c")
    a.line([(33 + lean, -24), (40 + lean, -20)], "8a5a3c", 1.5)
    a.line([(38 + lean * 1.4, -27), (46 - lean * 2, 5)], "c89a64", 1)


def rowing_boat_after(a, i):
    a.rect(15, -18, 1, 8, "c89a64")
    a.oval(15.5, -11, 2.4, 3, "ffe08a")
    a.glow(15.5, -11, 20, "ffc060", 0.75, 4)


@prop("far_ship", -62, -46, 124, 50, 1, False)
def far_ship(a, i):
    from launch import ship
    a.haze = None
    c = a.c
    c.save()
    c.scale(0.5, 0.5)
    ship_text = a.text
    a.text = lambda *args, **more: None
    ship(a, -112, 0, 220, "", "2f5a94")
    a.text = ship_text
    c.restore()


prop("car_light", -3, -1, 6, 2, 1, False)(lambda a, i: (a.rect(1, -1, 2, 1.5, "fff4c8"), a.rect(-1, -0.5, 2, 1, "c8b890"), a.rect(-3, -0.5, 1, 1, "ff5a4a")))


# --- On the street -----------------------------------------------------------------

@prop("train", -190, -30, 380, 32)
def train(a, i):
    for k in range(4):
        x = -188 + k * 94
        a.rect(x, -26, 92, 23, "eef0f0")
        a.rect(x, -26, 92, 3, "c0c8cc")
        a.rect(x, -10, 92, 3, "1f9a8a")
        a.rect(x, -7, 92, 1.5, "e8483c")
        for q in range(4):
            a.rect(x + 5 + q * 22.5, -21, 13, 8, "2a3a50")
            a.rect(x + 5 + q * 22.5, -21, 13, 2, "5a7a98")
            a.rect(x + 19.5 + q * 22.5, -22, 6, 18, "d0d8da")
            a.rect(x + 22.3 + q * 22.5, -22, 0.5, 18, "8a949a")
        a.rect(x + 6, -3, 14, 3, "3a3a48")
        a.rect(x + 70, -3, 14, 3, "3a3a48")
    a.poly([(182, -26), (190, -14), (190, -3), (182, -3)], "eef0f0")
    a.poly([(180, -23), (184, -22), (189, -13), (180, -13)], "2a3a50")
    a.rect(186, -8, 4, 2, "ffe98a")


@prop("cng", -46, -74, 92, 78, 2)
def cng(a, i):
    green = "1f9a4a"
    y = -i * 0.5
    a.poly([(-42, -12 + y), (-42, -60 + y), (-36, -70 + y), (18, -70 + y), (30, -42 + y), (42, -34 + y), (42, -10 + y)], green)
    a.poly([(-42, -60 + y), (-36, -70 + y), (18, -70 + y), (22, -61 + y)], light(green, 0.25))
    a.rect(-38, -56 + y, 25, 26, "24303a")
    for k in range(4):
        a.rect(-36 + k * 6, -56 + y, 0.8, 26, "b8c4c0")
    a.poly([(-9, -56 + y), (15, -56 + y), (24, -36 + y), (-9, -36 + y)], "9cd0dc")
    a.poly([(-3, -56 + y), (3, -56 + y), (10, -36 + y), (4, -36 + y)], "d8f0f4")
    a.oval(4, -40 + y, 5, 6, "8a5a3c")
    a.rect(-1, -35 + y, 13, 9, "4a6a9a")
    a.rect(-42, -24 + y, 84, 3, "f0d03c")
    a.rect(38, -30 + y, 4, 5, "fff4b0")
    a.rect(-43, -20 + y, 3, 6, "e8483c")
    for x in (-27, 30):
        a.oval(x, -8, 9, 9, "22202c")
        a.oval(x, -8, 4, 4, "b8b8c4")


def cng_after(a, i):
    a.text("প্রাইভেট", -14, -15.5 - i * 0.5, 7, "ffffff")


@prop("car", -62, -46, 124, 50, 2)
def car(a, i):
    c, y = "e8e4dc", -i * 0.5
    a.poly([(-58, -10 + y), (-58, -24 + y), (-42, -28 + y), (-28, -42 + y), (14, -42 + y), (32, -27 + y), (54, -23 + y), (58, -10 + y)], c)
    a.poly([(-38, -28 + y), (-26, -39 + y), (-8, -39 + y), (-8, -28 + y)], "2c3a4c")
    a.poly([(-5, -28 + y), (-5, -39 + y), (12, -39 + y), (25, -28 + y)], "2c3a4c")
    a.poly([(2, -39 + y), (7, -39 + y), (14, -28 + y), (9, -28 + y)], "8ab0c4")
    a.rect(-58, -17 + y, 116, 2, dark(c, 0.25))
    a.rect(53, -22 + y, 5, 4, "ffe98a")
    a.rect(-58, -23 + y, 4, 5, "e8483c")
    for x in (-36, 35):
        a.oval(x, -9, 9, 9, "22202c")
        a.oval(x, -9, 4.5, 4.5, "c0c0cc")


HUB = (-46, -21)         # back wheel of the rickshaw
FRONT = (62, -21)


def wheel(a, x, y, r, turn):
    a.ring(x, y, r - 1, r - 1, "22202c", 2.6)
    a.ring(x, y, r - 3, r - 3, "c8c8d4", 0.5)
    for k in range(8):
        t = turn + k * np.pi / 4
        a.line([(x, y), (x + np.cos(t) * (r - 3), y + np.sin(t) * (r - 3))], "b0b0c0", 0.5)
    a.oval(x, y, 2.4, 2.4, "e8483c")


@prop("rickshaw", -78, -126, 170, 128, 4)
def rickshaw(a, i):
    turn = i * np.pi / 16
    wheel(a, *HUB, 21, turn)
    wheel(a, *FRONT, 20, turn)
    # The frame of the bicycle.
    a.line([(-34, -24), (16, -22)], "2f8a5a", 2)
    a.line([(16, -22), (24, -50)], "2f8a5a", 2)
    a.line([(24, -46), (48, -50)], "2f8a5a", 2)
    a.line([(16, -22), (48, -46)], "2f8a5a", 2)
    a.line([(49, -68), (62, -21)], "2f8a5a", 2)
    a.line([(49, -68), (58, -72)], "c8c8d4", 1.6)
    a.ring(16, -22, 5, 5, "c8c8d4", 1.2)
    a.poly([(15, -52), (30, -53), (29, -49), (18, -49)], "3a2a34")
    # The seat for two, with painted flowers, and its folding roof.
    a.poly([(-72, -38), (-20, -38), (-14, -26), (-68, -26)], "e8404a")
    a.rect(-72, -46, 46, 9, "2f6ad8")
    a.poly([(-76, -72), (-66, -72), (-62, -44), (-72, -44)], "2f6ad8")
    a.poly([(-78, -70), (-72, -96), (-54, -108), (-30, -106), (-18, -92), (-26, -84), (-44, -92), (-60, -82), (-64, -68)], "e8404a")
    for k, c in enumerate(("ffd84a", "2fa85a", "ffd84a", "5ab8ff", "ffd84a")):
        t = k / 4
        a.oval(-73 + t * 48, -76 - np.sin(np.pi * (0.15 + t * 0.75)) * 26, 3.4, 3.4, c)
        a.oval(-73 + t * 48, -76 - np.sin(np.pi * (0.15 + t * 0.75)) * 26, 1.2, 1.2, "ffffff")
    a.line([(-70, -44), (-60, -84)], "c8c8d4", 0.8)
    a.line([(-34, -44), (-42, -92)], "c8c8d4", 0.8)
    for k in range(6):
        a.poly([(-70 + k * 9, -26), (-61 + k * 9, -26), (-65.5 + k * 9, -20)], ["ffd84a", "2fa85a", "5ab8ff"][k % 3])
    for k in range(4):
        a.oval(-62 + k * 12, -32, 3.2, 3.2, "ffd84a")
        a.oval(-62 + k * 12, -32, 1.4, 1.4, "2f6ad8")


def with_rider(picture, i, people):
    """The puller sits on the saddle, in front of the frame."""
    place = json.loads((people / "people.json").read_text())["rider"]
    strip = Image.open(people / "rider.png")
    w, h = place["size"]
    one = strip.crop((i * w, 0, (i + 1) * w, h))
    out = picture.copy()
    # Hips above the saddle; the feet turn around the pedals.
    out.alpha_composite(one, (int((78 + 23) * FINE - place["origin"][0]), int((126 - 6) * FINE - place["origin"][1])))
    return out


@prop("seat_front", -78, -40, 70, 24)
def seat_front(a, i):
    """The part of the rickshaw that is in front of a passenger."""
    a.poly([(-72, -38), (-20, -38), (-14, -26), (-68, -26)], "e8404a")
    for k in range(6):
        a.poly([(-70 + k * 9, -26), (-61 + k * 9, -26), (-65.5 + k * 9, -20)], ["ffd84a", "2fa85a", "5ab8ff"][k % 3])
    for k in range(4):
        a.oval(-62 + k * 12, -32, 3.2, 3.2, "ffd84a")
        a.oval(-62 + k * 12, -32, 1.4, 1.4, "2f6ad8")


# --- For the finishers ---------------------------------------------------------------

@prop("pot", -52, -66, 104, 70)
def pot(a, i):
    """A huge cooking pot, upside down."""
    metal = "c8ccd8"
    for x in (-46, 46):
        a.ring(x, -34, 6, 8, dark(metal, 0.15), 2.5)
    a.poly([(-34, -58), (-26, -63), (26, -63), (34, -58), (44, -30), (42, -8), (-42, -8), (-44, -30)], metal)
    a.poly([(12, -63), (26, -63), (34, -58), (44, -30), (42, -8), (24, -8), (27, -32), (20, -54)], dark(metal, 0.22))
    a.poly([(-28, -54), (-22, -58), (-26, -34), (-27, -14), (-34, -14), (-36, -32)], "ffffff")
    a.rect(-48, -9, 96, 7, light(metal, 0.3))
    a.rect(-48, -4, 96, 2, dark(metal, 0.35))
    a.rect(-14, -36, 34, 2, dark(metal, 0.12))
    for k, (x, y) in enumerate(((-8, -20), (18, -46), (4, -50), (-14, -44), (34, -20))):
        a.oval(x, y, 2.5, 1.6, dark(metal, 0.16))


@prop("rice", -60, -20, 120, 22)
def rice(a, i):
    for k in range(150):
        x = a.random.normal(0, 24)
        y = -abs(a.random.normal(0, 1)) * max(0, 11 - abs(x) * 0.2)
        a.oval(x, y, 3.0, 1.6, a.pick(["fff4d8", "ffe9b0", "f8c860", "fffaf0", "f0a840"]))
    for x, y in ((-28, -5), (16, -10), (34, -3)):
        a.oval(x, y, 6, 4, "b8602c")
        a.rect(x + 4, y - 4, 7, 2, "f8f0e0")
        a.oval(x + 11, y - 3.5, 1.8, 1.8, "f8f0e0")
    for x, y in ((-10, -9), (4, -5), (26, -7)):
        a.oval(x, y, 2.6, 1.8, "3f9a4a")


@prop("bat", -8, -74, 16, 84)
def bat(a, i):
    a.rect(-2, -18, 4, 26, "2a2a40")
    for k in range(6):
        a.rect(-2, -16 + k * 4, 4, 1, "5a5a80")
    a.poly([(-6, -72), (6, -72), (7, -24), (2, -17), (-2, -17), (-7, -24)], "e8c890")
    a.poly([(2, -72), (6, -72), (7, -24), (2, -17)], "c89a60")
    a.rect(-5, -60, 7, 12, "e8404a")
    a.rect(-4, -58, 5, 1.5, "ffffff")


@prop("life_ring", -14, -14, 28, 28)
def life_ring(a, i):
    from launch import ring
    ring(a, 0, 0, 13)


def life_ring_after(a, i):
    p = a.pixels()
    xx, yy, _ = a.grid()
    p[np.hypot(xx, yy) < 6.4] = 0


@prop("stool", -10, -16, 20, 17)
def stool(a, i):
    a.rect(-9, -16, 18, 3, "3c8ad8")
    for x in (-8, 6):
        a.rect(x, -13, 2, 13, "2a68a8")
    a.rect(-7, -7, 14, 1.5, "2a68a8")


# --- Hits, dust and water ------------------------------------------------------------

@prop("disc", -18, -18, 36, 36, 16, False)
def disc(a, i):
    a.oval(0, 0, 1 + i * 1.1, 1 + i * 1.1, "ffffff")


def star(a, r, inner, points, c, turn=0.0, seed=0):
    shape = []
    wild = np.random.default_rng(seed)
    for k in range(points * 2):
        t = turn + k * np.pi / points
        q = (r * wild.uniform(0.72, 1.12)) if k % 2 == 0 else inner
        shape.append((np.cos(t) * q, np.sin(t) * q))
    a.poly(shape, c)


def burst(a, i, n, r, colours, points, seed):
    """A flash that opens, and then falls apart into pieces."""
    t = i / (n - 1)
    size = r * (0.55 + 0.45 * min(1, t * 2.4))
    if t < 0.62:
        star(a, size, size * (0.42 - t * 0.25), points, colours[0], 0.2, seed)
        star(a, size * 0.74, size * (0.32 - t * 0.25), points, colours[1], 0.2, seed)
        star(a, size * (0.52 - t * 0.5), size * 0.18, points, colours[2], 0.2, seed)
    wild = np.random.default_rng(seed + 9)
    for k in range(points + 4):
        d = wild.uniform(0, 2 * np.pi)
        q = r * (0.35 + t * wild.uniform(0.55, 0.95))
        long = r * 0.30 * (1 - t) + 1
        x, y = np.cos(d) * q, np.sin(d) * q
        a.line([(x, y), (x + np.cos(d) * long, y + np.sin(d) * long)], colours[k % 2], max(0.5, 2.4 * (1 - t)))


prop("hit_light", -24, -24, 48, 48, 6, False)(lambda a, i: burst(a, i, 6, 20, ("ff9a2c", "ffe14a", "ffffff"), 7, 3))
prop("hit_heavy", -42, -42, 84, 84, 7, False)(lambda a, i: burst(a, i, 7, 37, ("f0442c", "ffb42c", "fff8d0"), 9, 5))
prop("hit_ko", -80, -80, 160, 160, 9, False)(lambda a, i: burst(a, i, 9, 74, ("e5304a", "ffc83c", "ffffff"), 13, 8))
prop("hit_ball", -42, -42, 84, 84, 7, False)(lambda a, i: burst(a, i, 7, 36, ("5a7aff", "9ae0ff", "ffffff"), 11, 11))


@prop("guard", -26, -34, 52, 68, 6, False)
def guard(a, i):
    """A shield of light, in front of someone who faces left."""
    t = i / 5
    for r, c, w in ((26, "2f6ae8", 3.4), (23, "7ac0ff", 2.4), (20.5, "ffffff", 1.2)):
        q = r * (0.8 + 0.25 * t)
        a.ring(12, 0, q, q * 1.2, c, max(0.5, w * (1 - t)), np.pi * (0.62 + t * 0.2), np.pi * (1.38 - t * 0.2))
    for k in range(6):
        d = np.pi * (0.68 + k * 0.13)
        q = 20 + t * 14
        a.rect(round(12 + np.cos(d) * q), round(np.sin(d) * q * 1.2), 2 * (1 - t) + 0.5, 2 * (1 - t) + 0.5, "bfe4ff")


@prop("dust", -26, -20, 52, 22, 7, False)
def dust(a, i):
    """Dust that rolls to both sides. White, so the ground can give it a colour."""
    t = i / 6
    for side in (-1, 1):
        for k in range(4):
            x = side * (4 + k * 3.4 + t * (9 + k * 2.2))
            r = (4.6 - k * 0.7) * (1 - t) ** 0.7 * (0.75 + 0.5 * min(1, t * 3))
            if r > 0.6:
                a.oval(x, -r * 0.8 - t * (5 - k), r, r * 0.86, ["ffffff", "d8d8d8", "f0f0f0", "c8c8c8"][k])


@prop("splash", -56, -92, 112, 96, 9, False)
def splash(a, i):
    t = i / 8
    wild = np.random.default_rng(4)
    for k in range(17):
        x = (k - 8) * 4.6
        h = 80 * (1 - abs(k - 8) / 10) * wild.uniform(0.6, 1.1)
        y = h * np.sin(np.pi * min(1, t * 1.05 + 0.06))
        c = ["bfe6ff", "ffffff", "7ab8ec"][k % 3]
        a.poly([(x - 3.4, 2), (x * (1 + 0.35 * t), -y), (x + 3.4, 2)], c)
        a.oval(x * (1.2 + 0.9 * t), -y * 1.05 + 40 * t * t, 1.8, 2.2, c)


@prop("star", -7, -7, 14, 14)
def star_prop(a, i):
    a.poly([(np.cos(k * np.pi / 5 - np.pi / 2) * (5.6 if k % 2 == 0 else 2.5), np.sin(k * np.pi / 5 - np.pi / 2) * (5.6 if k % 2 == 0 else 2.5)) for k in range(10)], "ffd84a")


@prop("twinkle", -16, -16, 32, 32, 5, False)
def twinkle(a, i):
    r = [4, 10, 15, 9, 3][i]
    a.poly([(0, -r), (1.4, -1.4), (r, 0), (1.4, 1.4), (0, r), (-1.4, 1.4), (-r, 0), (-1.4, -1.4)], "fff6c0")
    a.oval(0, 0, r * 0.2 + 1, r * 0.2 + 1, "ffffff")


def build(out, people):
    places = {}
    for name in PROPS:
        picture, place = make_strip(name, Path(people))
        out.mkdir(parents=True, exist_ok=True)
        picture.save(out / f"{name}.png")
        places[name] = place
    return places


if __name__ == "__main__":
    out = Path(sys.argv[1])
    places = build(out, sys.argv[2])
    y, big = 0, Image.new("RGB", (1560, 2600), (120, 130, 150))
    x = line = 0
    for name in places:
        im = Image.open(out / f"{name}.png")
        if x + im.width > 1560:
            x, y, line = 0, y + line + 6, 0
        big.paste(im, (x, y), im)
        x, line = x + im.width + 6, max(line, im.height)
    big.crop((0, 0, 1560, y + line)).save(sys.argv[3])

"""Location 3: a busy street with shops, in the middle of the day."""
import numpy as np

from city import air_conditioner, antenna, house, plant, tank, window
from paint import Art, dark, light, mix


def sky():
    a = Art(-344, -292, 688, 320, 31)
    a.sky([(0, "3f93d8"), (0.35, "6fb8ea"), (0.65, "b4dff2"), (0.85, "e8f2e6"), (1, "f6ecd0")], 24)
    a.glow(220, -262, 150, "fffbe0", 0.8, 6)
    # Fat summer clouds.
    for cx, cy, s in ((-240, -190, 1.25), (-52, -226, 0.8), (110, -172, 1.0), (300, -206, 1.15), (-330, -136, 0.8), (20, -140, 0.7)):
        balls = [(a.between(-46, 46) * s, a.between(-13, 4) * s, a.between(12, 22) * s) for _ in range(13)]
        for x, y, r in balls:
            a.oval(cx + x, cy + y + 4, r * 1.05, r * 0.8, "bcd8ec")
        for x, y, r in balls:
            a.oval(cx + x, cy + y, r, r * 0.78, "e9f3f8")
        for x, y, r in balls:
            a.oval(cx + x + r * 0.15, cy + y - r * 0.2, r * 0.72, r * 0.5, "ffffff")
        a.rect(cx - 62 * s, cy + 13 * s, 124 * s, 20 * s, "bcd8ec") if False else None
    return a


def tower(a, x, w, h, wall, kind):
    y = -h
    a.rect(x, y, w, h + 10, wall)
    a.rect(x + w * 0.82, y, w * 0.18, h + 10, dark(wall, 0.14))
    if kind == 0:
        for r in range(int(h / 9)):
            a.rect(x + 3, y + 5 + r * 9, w - 6, 4.5, "6f9cb8")
            a.rect(x + 3, y + 5 + r * 9, (w - 6) * 0.4, 4.5, "9cc4d8")
    elif kind == 1:
        for r in range(int(h / 11)):
            for q in range(int((w - 6) / 8)):
                a.rect(x + 4 + q * 8, y + 6 + r * 11, 5, 6, "5f7f98" if (r * 3 + q) % 4 else "a8ccd8")
    else:
        a.rect(x + 3, y + 4, w - 6, h, "7fb0c8")
        for q in range(int((w - 6) / 5)):
            a.rect(x + 3 + q * 5, y + 4, 0.5, h, "c8e0e8")
        for r in range(int(h / 8)):
            a.rect(x + 3, y + 4 + r * 8, w - 6, 0.5, "c8e0e8")
    a.rect(x - 1, y - 2, w + 2, 3, light(wall, 0.2))


def far():
    a = Art(-376, -240, 752, 260, 32)
    a.haze = ("cfe6ee", 0.52)
    x, k = -376, 0
    while x < 376:
        w, h = a.between(30, 56), a.between(96, 178)
        tower(a, x, w, h, a.pick(["b8a898", "a8b0b8", "c8b8a0", "98a8b8", "c0a8a0"]), k % 3)
        if a.chance(0.3):          # still being built
            for i in range(4):
                a.rect(x + 4 + i * (w - 8) / 3, -h - 12, 0.5, 12, "8a6a5a")
        if a.chance(0.25):
            antenna(a, x + w / 2, -h, 24, "8a8a98")
        x += w + a.between(-2, 5)
        k += 1
    # A crane.
    a.rect(60, -224, 3, 90, "d8a83c")
    a.rect(28, -222, 92, 2.5, "d8a83c")
    a.rect(28, -220, 10, 7, "8a7a6a")
    a.line([(61, -232), (110, -221)], "d8a83c", 0.5)
    a.line([(61, -232), (34, -221)], "d8a83c", 0.5)
    a.line([(100, -220), (100, -196)], "8a7a6a", 0.5)
    a.shade(-376, -80, 752, 90, "f2ead0", 0.0, 0.6, 5)
    return a


RAIL = -142


def metro():
    """The metro line that runs high above the street."""
    a = Art(-416, -170, 832, 190, 33)
    a.haze = ("d8e4e0", 0.20)
    grey = "b4b4b8"
    a.rect(-416, RAIL, 832, 5, light(grey, 0.35))
    a.rect(-416, RAIL + 5, 832, 11, grey)
    a.rect(-416, RAIL + 16, 832, 3, dark(grey, 0.35))
    a.rect(-416, RAIL - 4, 832, 4, dark(grey, 0.12))
    for i in range(52):
        a.rect(-416 + i * 16, RAIL - 4, 0.5, 20, dark(grey, 0.25))
    for px in (-330, -190, -50, 90, 230, 370):
        a.poly([(px - 26, RAIL + 19), (px + 26, RAIL + 19), (px + 9, RAIL + 36), (px - 9, RAIL + 36)], dark(grey, 0.1))
        a.rect(px - 9, RAIL + 36, 18, 110, dark(grey, 0.1))
        a.rect(px + 4, RAIL + 34, 5, 112, dark(grey, 0.28))
        a.rect(px - 8, RAIL + 36, 2, 110, light(grey, 0.15))
        a.rect(px - 9, -40, 18, 7, "d8b03c")
        for s in range(3):
            a.poly([(px - 9 + s * 6, -33), (px - 6 + s * 6, -33), (px - 3 + s * 6, -40), (px - 6 + s * 6, -40)], "2a2438")
        a.rect(px - 7, -62, 14, 17, a.pick(["e8e0c8", "d8e8e0", "f0d8a0"]))
        a.rect(px - 5, -59, 10, 2, "b84a4a")
        a.rect(px - 5, -55, 7, 1, "6a6a78")
        a.rect(px - 5, -52, 9, 1, "6a6a78")
    a.dirt(-416, RAIL, 832, 19, "7a7a80", 0.10, 3, 0.3)
    return a


SHOPS = [
    ("ঝাল মুড়ি", "c83c3c", "fff0b0", "tea"),
    ("সোনালি বই ঘর", "2f6a4a", "ffe08a", "books"),
    ("রূপসী শাড়ি", "a82f78", "ffe9f2", "saree"),
    ("মোবাইল হাসপাতাল", "2a5aa8", "ffffff", "phones"),
    ("ফাইট ক্লাব জিম", "22202e", "ff5a3c", "gym"),
    ("মিষ্টি কথা", "e8902c", "6a1f1f", "sweets"),
    ("তাজা ফল", "2f8a4a", "ffffff", "fruit"),
    ("কাচ্চি ঘর", "8a2430", "ffd84a", "food"),
]


def goods(a, kind, x, y, w, h):
    if kind in ("books", "phones", "sweets"):
        for r in range(4):
            yy = y + 5 + r * h / 4.4
            a.rect(x + 2, yy + 8, w - 4, 1.5, "8a6a4a")
            q = x + 3
            while q < x + w - 6:
                ww = {"books": 2, "phones": 4, "sweets": 6}[kind]
                hh = {"books": a.between(5, 8), "phones": 6.5, "sweets": a.between(3, 5)}[kind]
                c = a.pick({"books": ["c84a3c", "3c6ac8", "e8c04a", "4a9a5a", "d8d0c0", "8a4a9a"], "phones": ["22222c", "3c3c50", "7ac8e8", "e85a7a"], "sweets": ["f0d8a0", "ffffff", "e89a3c", "f0a0a8", "a8d080"]}[kind])
                a.rect(q, yy + 8 - hh, ww - 0.5, hh, c)
                q += ww + (0 if kind == "books" else 1)
    elif kind == "saree":
        for i in range(int((w - 6) / 6)):
            c = a.pick(["d83c5a", "3c8ac8", "e8b03c", "5aa86a", "9a4ac8", "e86a3c", "f0e0d0"])
            a.rect(x + 3 + i * 6, y + 3, 5, h - 8, c)
            a.rect(x + 3 + i * 6, y + h - 9, 5, 3, "f0d070")
            a.rect(x + 6 + i * 6, y + 3, 0.5, h - 8, dark(c, 0.3))
    elif kind == "gym":
        a.rect(x + 3, y + 4, w - 6, h * 0.5, "6a6a80")
        a.rect(x + 7, y + 14, w - 14, 1.5, "c8c8d8")
        for s in (x + 9, x + w - 14):
            a.rect(s, y + 8, 4, 13, "1a1a24")
        a.oval(x + w / 2, y + h - 14, 5, 10, "b83c3c")
        a.rect(x + w / 2 - 0.5, y, 1, h - 24, "c8c8d8")
    elif kind == "food":
        for i in range(2):
            a.oval(x + 14 + i * 22, y + h - 9, 11, 9, "c8a050")
            a.rect(x + 3 + i * 22, y + h - 19, 22, 3, "e8c878")
            a.oval(x + 14 + i * 22, y + h - 20, 9, 3, "f8e8c0")
        for i in range(4):
            a.oval(x + 9 + i * 10, y + 13, 2.6, 6, "c87a3c")
            a.rect(x + 9 + i * 10, y, 0.5, 8, "3a2a2a")
    elif kind == "tea":
        a.rect(x + 2, y + h - 20, w - 4, 20, "7a4a30")
        a.rect(x + 1, y + h - 22, w - 2, 3, "b07a4a")
        a.oval(x + 14, y + h - 28, 7, 6, "c0c0cc")
        a.rect(x + 19, y + h - 31, 6, 2, "c0c0cc")
        for i in range(6):
            a.rect(x + 27 + i * 3.4, y + h - 26, 2.4, 4, ["c8763c", "e8e8f0"][i % 2])
        for i in range(5):
            a.rect(x + 5 + i * 8.5, y + 2, 6, 10, a.pick(["e8b03c", "d84a4a", "4a9ac8", "7ac85a"]))
    elif kind == "fruit":
        for r in range(3):
            c = ["f0a030", "d83c3c", "a8c83c"][r]
            for q in range(int((w - 6) / 4)):
                for v in range(2):
                    a.oval(x + 5 + q * 4 + v * 2, y + h - 6 - r * 12 - v * 3, 2.3, 2.3, a.pick([c, light(c, 0.2), dark(c, 0.12)]))
            a.rect(x + 1, y + h - 5 - r * 12, w - 2, 4, "a87a4a")
        for q in range(4):
            a.oval(x + 9 + q * 9, y + 10, 4, 5, "e8d040")


def shops():
    a = Art(-464, -250, 928, 262, 34)
    a.haze = ("e4dccc", 0.24)
    x = -470
    for k in range(10):
        name, sign, ink, kind = SHOPS[k % 8]
        w = [92, 88, 96, 98, 94, 86, 84, 96, 92, 88][k]
        wall = ["d8b48a", "9ab8b0", "d89a8a", "c8c0a0", "a8a0c0", "e0c088", "b8c8a0", "c88a78", "d8b48a", "9ab8b0"][k]
        floors = [2, 1, 2, 1, 3, 1, 2, 1, 2, 2][k]
        base, front = -14, 62
        house(a, x, base - front, w, floors, wall, 0.0, floor_h=30)
        a.rect(x, base - front - 2, w, front + 2, dark(wall, 0.12))
        a.rect(x + 5, base - 42, w - 10, 42, "3a2a38")
        goods(a, kind, x + 7, base - 40, w - 14, 40)
        a.rect(x + 5, base - 42, w - 10, 3, "8a8a94")
        for i in range(int((w - 10) / 3)):
            a.rect(x + 5 + i * 3, base - 42, 0.5, 3, "5a5a68")
        # The sign.
        a.rect(x + 2, base - 65, w - 4, 20, dark(sign, 0.4))
        a.rect(x + 3, base - 64, w - 6, 18, sign)
        a.rect(x + 3, base - 64, w - 6, 1, light(sign, 0.35))
        a.text(name, x + w / 2, base - 55, 11.5 if len(name) > 13 else 13.5, ink)
        # A striped roof of cloth.
        if k % 2 == 0:
            n = int((w - 4) / 7)
            for i in range(n):
                c = sign if i % 2 else "f4ecdc"
                x0 = x + 2 + i * (w - 4) / n
                a.poly([(x0, base - 45), (x0 + (w - 4) / n, base - 45), (x0 + (w - 4) / n + (i - n / 2) * 0.7 + 1, base - 34), (x0 + (i - n / 2) * 0.7, base - 34)], c)
                a.oval(x0 + (w - 4) / n / 2 + (i - n / 2) * 0.7, base - 34, (w - 4) / n / 2, 2.5, c)
            a.rect(x, base - 31, w, 1, "2a1a28")
        # A board that sticks out over the street.
        if k % 3 == 1:
            a.rect(x + w - 11, base - 108, 14, 40, "2a2438")
            a.rect(x + w - 10, base - 107, 12, 38, a.pick(["d83c3c", "2a6ab8", "e8a82c"]))
            for i, word in enumerate(["চা", "ঢাকা", "চল"][(k // 3) % 3:][:1] * 3):
                a.text(word, x + w - 4, base - 100 + i * 12, 7, "ffffff")
        x += w
    # Wires in front of the houses.
    a.haze = None
    for i in range(16):
        xa = a.between(-464, 280)
        ya = a.between(-128, -88)
        a.curve((xa, ya), (xa + a.between(120, 260), ya + a.between(-14, 14)), a.between(6, 20), "2a2434", 0.5)
    a.rect(-464, -14, 928, 26, "8a8488")
    a.shade(-464, -30, 928, 18, "3a2a40", 0.0, 0.38, 4)
    return a


def pole(a, x, top=-214):
    a.rect(x - 2.5, top, 5, -7 - top, "8a8078")
    a.rect(x + 1, top, 1.5, -7 - top, "5a5254")
    a.rect(x - 20, top + 12, 40, 2.5, "5a5254")
    a.rect(x - 15, top + 24, 30, 2, "5a5254")
    for i in range(5):
        a.rect(x - 18 + i * 8.6, top + 8, 2, 4, "c8d8d8")
    a.rect(x - 14, top + 42, 11, 18, "6a7a80")
    a.rect(x - 13, top + 44, 9, 1, "4a5a60")


def near():
    a = Art(-500, -292, 1000, 392, 35)
    road, path = "77727c", "b9a894"
    # The footpath with its coloured blocks, and then the road.
    a.rect(-500, -14, 1000, 116, road)
    rows = [-12, -7, 0, 9, 21]
    for r in range(4):
        y0, y1 = rows[r], rows[r + 1]
        s0, s1 = 1 + (y0 + 12) / 95, 1 + (y1 + 12) / 95
        for i in range(-52, 52):
            c = ["c8705a", "d0b89a", "c4ac90", "b8606a"][0 if (i + r) % 4 == 0 else 1 + (i * 3 + r) % 2]
            o = 0.5 * (r % 2)
            a.poly([((i + o) * 14 * s0, y0), ((i + 1 + o) * 14 * s0, y0), ((i + 1 + o) * 14 * s1, y1), ((i + o) * 14 * s1, y1)], c)
            a.line([((i + o) * 14 * s0, y0), ((i + o) * 14 * s1, y1)], "8a7468", 0.5)
        a.rect(-500, y0, 1000, 0.5, "8a7468")
    a.rect(-500, 21, 1000, 3, "e0d8cc")
    for i in range(-22, 22):
        a.rect(i * 26, 24, 26, 7, "e8c03c" if i % 2 else "2e2a38")
        a.rect(i * 26, 24, 26, 1, "fff0a0" if i % 2 else "4a4658")
    a.rect(-500, 31, 1000, 3, dark(road, 0.4))
    a.dirt(-500, -12, 1000, 33, "7a5a50", 0.05, 5, 0.25)
    a.dirt(-500, 34, 1000, 68, dark(road, 0.4), 0.10, 6, 0.3)
    a.dirt(-500, 34, 1000, 68, light(road, 0.3), 0.06, 1.2, 0.3)
    for i in range(-6, 7):
        a.poly([(i * 90 - 22, 60), (i * 90 + 24, 60), (i * 90 + 28, 67), (i * 90 - 26, 67)], "d8d4cc")
    a.oval(-60, 48, 17, 4, dark(road, 0.4))
    a.oval(-60, 47.5, 15, 3.2, dark(road, 0.18))
    for i in range(5):
        a.rect(-70 + i * 5, 46, 2, 3, dark(road, 0.45))
    # The tea stall on the left.
    with a.group():
        a.rect(-486, -52, 92, 46, "8a5a38")
        for i in range(8):
            a.rect(-485 + i * 11.4, -51, 10.4, 44, ["a06a42", "94603c"][i % 2])
        a.rect(-492, -57, 104, 6, "c08a54")
        for x in (-488, -396):
            a.rect(x, -132, 4, 78, "6a4430")
        for i in range(12):
            c = ["d8483c", "f4e8d0"][i % 2]
            a.poly([(-494 + i * 9, -140), (-485 + i * 9, -140), (-489 + i * 9.8, -120), (-499 + i * 9.8, -120)], c)
        a.rect(-500, -121, 120, 2, "5a3a2c")
    a.text("চা ৫ টাকা", -440, -32, 14, "ffe9b0")
    with a.group():
        a.oval(-462, -68, 13, 11, "b8b8c6")
        a.rect(-472, -83, 20, 5, "9a9aac")
        a.oval(-462, -85, 3, 2.5, "5a5a6a")
        a.poly([(-451, -70), (-440, -78), (-438, -75), (-450, -63)], "b8b8c6")
        a.rect(-474, -60, 24, 4, "3a3444")
    a.oval(-466, -72, 4, 3.4, "e0e0ec")
    for i in range(6):
        with a.group():
            a.rect(-432 + i * 7, -65, 5, 8, "e8f0f0")
        a.rect(-431.5 + i * 7, -63, 4, 5.5, "c0702c")
    for i in range(7):
        with a.group():
            a.rect(-484 + i * 12, -118, 8, a.between(12, 17), a.pick(["e8b03c", "d84a4a", "4a9ac8", "7ac85a", "e87ab0"]))
    # The fuchka cart on the right.
    with a.group():
        a.rect(398, -50, 84, 32, "d83c4a")
        a.rect(398, -50, 84, 4, "f0c84a")
        a.rect(398, -22, 84, 3, "f0c84a")
        for x in (398, 478):
            a.rect(x, -118, 3, 70, "3a6ab0")
        a.poly([(388, -118), (494, -118), (484, -134), (398, -134)], "2f8a5a")
        for i in range(6):
            a.poly([(388 + i * 17.7, -118), (396.8 + i * 17.7, -118), (405 + i * 14.3, -134), (398 + i * 14.3, -134)], "f4ecd8")
        a.rect(402, -96, 76, 46, "cfe4e8")
        a.rect(404, -94, 72, 42, "9cc0cc")
    for r in range(4):
        for i in range(12):
            a.oval(409 + i * 5.6 + (r % 2) * 2, -56 - r * 5, 3.1, 2.8, a.pick(["e0a04a", "eab05a", "d08c3c"]))
    a.line([(408, -92), (420, -76)], "ffffff", 1)
    a.line([(414, -92), (432, -68)], "ffffff", 1)
    a.text("ফুচকা", 440, -35, 17, "fff4d0")
    for x in (414, 466):
        with a.group():
            a.oval(x, -14, 11, 11, "2a2430")
            a.oval(x, -14, 8, 8, "c8c0b8")
            a.oval(x, -14, 6.5, 6.5, "4a4450")
        for k in range(6):
            a.line([(x, -14), (x + np.cos(k * np.pi / 3) * 8, -14 + np.sin(k * np.pi / 3) * 8)], "c8c0b8", 0.5)
    # Two poles, and far too many wires.
    for x in (-300, 316):
        with a.group():
            pole(a, x)
    for i in range(13):
        y = a.between(-203, -160)
        a.curve((-300, y), (316, y + a.between(-3, 3)), a.between(16, 48), "1e1a28", 0.5)
        a.curve((-300, y), (-530, y + a.between(-20, 10)), a.between(8, 26), "1e1a28", 0.5)
        a.curve((316, y), (540, y + a.between(-20, 10)), a.between(8, 26), "1e1a28", 0.5)
    # Rolled up cable that nobody ever takes away.
    for k in range(7):
        a.ring(-303 + a.between(-2, 2), -128 + a.between(-2, 2), 7 + a.between(-1.5, 2.5), 9 + a.between(-1.5, 2.5), "1e1a28", 0.5)
    for x, s, f in ((-352, 1.1, "f05a78"), (356, 1.0, None)):
        with a.group():
            plant(a, x, -6, s, "4a78a0", "3c8a4c", f)
    # Mangoes in a basket.
    with a.group():
        a.poly([(-268, -20), (-230, -20), (-235, -5), (-263, -5)], "a8743c")
        for i in range(7):
            a.oval(-264 + i * 5, -22, 4, 3.4, ["f0b030", "f0c040", "a8c040"][i % 3])
        for i in range(5):
            a.oval(-259 + i * 5, -26, 4, 3.4, ["f0c040", "f0a030"][i % 2])
    for i in range(6):
        a.line([(-266 + i * 6.4, -18), (-262 + i * 5.2, -6)], "7a5028", 0.5)
    a.shade(-500, 40, 1000, 60, "2a2440", 0.0, 0.45, 5)
    return a


LAYERS = [("sky", 0.0, sky), ("far", 0.12, far), ("metro", 0.30, metro), ("shops", 0.75, shops), ("near", 1.0, near)]

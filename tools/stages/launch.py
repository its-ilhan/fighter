"""Location 2: the open deck of a launch on the Buriganga, at night."""
import numpy as np

from city import dome, house, mosque, palm
from paint import Art, dark, light, mix

WATER = "16244e"
LAMP = "ffcf70"


def sky():
    a = Art(-344, -292, 688, 320, 21)
    a.sky([(0, "0b1030"), (0.3, "141c4a"), (0.55, "2a2f6b"), (0.7, "4a3f7c"), (0.8, "6d4c80"), (1, "7a5580")], 24)
    for _ in range(210):
        x, y = a.between(-344, 344), a.between(-290, -110)
        c = a.pick(["8f9ae0", "c9cff5", "ffffff", "6a74c0"])
        a.rect(round(x * 2) / 2, round(y * 2) / 2, 0.5, 0.5, c)
        if a.chance(0.06):
            a.rect(round(x) - 1, round(y), 2.5, 0.5, c)
            a.rect(round(x), round(y) - 1, 0.5, 2.5, c)
    a.glow(-128, -196, 150, "7f8ad8", 0.55, 7)
    a.oval(-128, -196, 24, 24, "f4efd2")
    a.oval(-133, -200, 5, 4, "dcd5bc")
    a.oval(-121, -191, 6.5, 5, "dcd5bc")
    a.oval(-132, -186, 3, 2.5, "dcd5bc")
    a.oval(-117, -204, 3, 2.4, "dcd5bc")
    for i in range(20):
        x, y, w = a.between(-340, 340), a.between(-240, -110), a.between(50, 150)
        c = mix("2b3372", "5a4a88", a.between(0, 1))
        for k in range(5):
            ww = w * a.between(0.3, 1.0)
            a.rect(round(x + a.between(-w, w) * 0.35 - ww / 2), round(y) + k * 1.5, ww, 1.5, c)
        a.rect(round(x - w * 0.35), round(y) - 0.5, w * 0.6, 0.5, "7d7fc0")
    return a


def far():
    a = Art(-376, -230, 752, 250, 22)
    a.rect(-376, -72, 752, 92, WATER)
    a.haze = ("3a3a78", 0.55)
    x = -376
    while x < 376:
        w = a.between(16, 36)
        house(a, x, -70, w, int(a.between(1, 5)), a.pick(["3a3460", "443a68", "332f58", "4a3a60"]), 0.6, "ffd070", floor_h=17)
        x += w + a.between(-2, 6)
    a.haze = ("3a3a78", 0.35)
    mosque(a, -262, -70, "5a5488", 0.95)
    palm(a, -196, -70, 40, "26305a", 5)
    palm(a, -186, -70, 32, "26305a", -5)
    # The bridge over the river.
    a.haze = ("3a3a78", 0.25)
    a.poly([(-110, -98), (376, -112), (376, -104), (-110, -90)], "4c4878")
    a.poly([(-110, -99.5), (376, -113.5), (376, -112), (-110, -98)], "8a80a8")
    for i in range(7):
        px = -80 + i * 74
        top = -91 - (px + 110) * 14 / 486
        a.rect(px - 4, top, 8, -66 - top, "3c3868")
        a.rect(px - 8, top, 16, 4, "4c4878")
        a.rect(px - 7, -70, 14, 5, "2e2c58")
    a.haze = None
    for i in range(27):
        px = -104 + i * 18
        top = -99.5 - (px + 110) * 14 / 486
        a.rect(px, top - 9, 0.5, 9, "6a6494")
        a.rect(px - 1, top - 10, 2.5, 1.5, "ffe9a8")
    a.mirror(-70, 46, WATER, 0.42, 2.2)
    # The moon on the water.
    for k in range(64):
        y = -69 + k * 1.3
        for _ in range(3):
            w = a.between(3, 12) * (0.6 + k / 50)
            x = -116 + a.between(-1, 1) * (10 + k * 0.55)
            a.rect(round(x - w / 2), round(y), w, 0.5, a.pick(["c8c8e8", "8f98d0", "6a74b8"]))
    for _ in range(260):
        y = a.between(-68, 18)
        w = a.between(4, 18) * (0.5 + (y + 70) / 60)
        a.rect(round(a.between(-376, 376)), round(y), w, 0.5, a.pick(["24366e", "2c4080", "111c40", "111c40"]))
    a.shade(-376, -40, 752, 60, "0b1230", 0.0, 0.7, 6)
    return a


def ship(a, x, line, length, name, hull="b8433a", cabin="e8e4e0", way=1, lit=0.8):
    """One of the big river launches, seen from the side. The front is on the right when way is 1."""
    def X(v):
        return x + (v if way > 0 else length - v)

    def box(v, y, w, h, c):
        a.rect(X(v) if way > 0 else X(v) - w, y, w, h, c)
    night = ("20264e", 0.42)
    old, a.haze = a.haze, night
    a.poly([(X(0), line - 14), (X(length + 16), line - 20), (X(length - 4), line), (X(6), line)], hull)
    a.poly([(X(0), line - 14), (X(length + 16), line - 20), (X(length + 14), line - 17), (X(0), line - 11)], light(hull, 0.35))
    a.poly([(X(4), line - 4), (X(length - 1), line - 4), (X(length - 4), line), (X(6), line)], "7a2a34")
    for d, (start, end) in enumerate(((4, length - 14), (8, length - 30), (14, length - 48))):
        y = line - 14 - (d + 1) * 15
        box(start, y, end - start, 15, cabin)
        box(start - 3, y - 1, end - start + 8, 2, light(cabin, 0.4))
        box(start, y + 13, end - start, 2, ["3b78b8", "3b9a78", "c8a03c"][d])
        n = int((end - start) / 8)
        for i in range(n):
            a.haze = None if a.chance(lit) else night
            c = a.pick([LAMP, "ffe2a0", "ffb84e"]) if a.haze is None else "3a3858"
            box(start + 3 + i * 8, y + 4, 5, 6, c)
            a.haze = night
        box(start, y + 11, end - start, 0.5, "8a88a8")
    top = line - 59
    box(length - 74, top - 13, 24, 13, cabin)
    a.haze = None
    box(length - 71, top - 10, 18, 5, "bfe8ff")
    a.haze = night
    box(length - 76, top - 15, 28, 2, "3b78b8")
    box(length * 0.32, top - 20, 13, 20, "c8a03c")
    box(length * 0.32, top - 20, 13, 5, "2a2438")
    box(length - 60, top - 34, 1, 20, "d8d4e0")
    a.haze = None
    a.text(name, x + length * 0.5, line - 9, 8, "ffffff")
    for i in range(int(length / 9)):
        a.rect(X(i * 9), top - 1.5 + np.sin(i * 0.9) * 1.2, 1, 1, ["ff5a5a", "ffd84a", "5ad87a", "5ab8ff"][i % 4])
    a.haze = old


def middle():
    a = Art(-416, -200, 832, 220, 23)
    line = -44
    ship(a, -396, line, 236, "এম ভি জলতরঙ্গ", "a83c3a", way=1)
    ship(a, 170, line - 2, 224, "এম ভি রাতের তারা", "2f5a94", way=-1, lit=0.7)
    # Small boats that wait for passengers.
    a.haze = ("20264e", 0.45)
    for x, s in ((-96, 1.0), (96, 0.9)):
        a.poly([(x - 30 * s, line + 2), (x - 20 * s, line + 9), (x + 20 * s, line + 9), (x + 34 * s, line - 1), (x + 18 * s, line + 4), (x - 18 * s, line + 5)], "5a3a30")
        a.oval(x - 2, line + 4, 14 * s, 10 * s, "a8783c", np.pi, 2 * np.pi)
        a.oval(x - 2, line + 4, 9 * s, 7 * s, "3a2430", np.pi, 2 * np.pi)
    a.haze = None
    a.mirror(line + 8, 40, WATER, 0.5, 2.4)
    return a


def ring(a, x, y, r=11):
    a.oval(x, y, r, r, "f0ece4")
    a.oval(x, y, r * 0.55, r * 0.55, "1b2650")
    for k in range(4):
        s = k * np.pi / 2 + 0.45
        a._use("e8552e")
        for t in np.linspace(s, s + 0.7, 10):
            for q in np.linspace(r * 0.58, r * 0.96, 8):
                a.rect(x + np.cos(t) * q, y + np.sin(t) * q, 1, 1, "e8552e")


def near():
    a = Art(-500, -292, 1000, 392, 24)
    floor, white = "3f6a62", "dcdce6"
    a.rect(-500, -9, 1000, 110, floor)
    rows = [-9, -3, 6, 19, 37, 62, 101]
    for r in range(len(rows) - 1):
        y0, y1 = rows[r], rows[r + 1]
        s0, s1 = 1 + (y0 + 9) / 95, 1 + (y1 + 9) / 95
        for i in range(-16, 16):
            o = 0.5 * (r % 2)
            c = [floor, light(floor, 0.06), dark(floor, 0.08)][(i * 5 + r * 3) % 3]
            q = [((i + o) * 56 * s0, y0), ((i + 1 + o) * 56 * s0, y0), ((i + 1 + o) * 56 * s1, y1), ((i + o) * 56 * s1, y1)]
            a.poly(q, c)
            a.line([q[0], q[3]], dark(floor, 0.4), 0.5)
            for k in range(1, 8):
                bx = q[0][0] + (q[1][0] - q[0][0]) * k / 8
                a.rect(bx, y0 + 1.5, 1, 0.5 + r * 0.1, light(floor, 0.3))
        a.rect(-500, y0, 1000, 0.5, dark(floor, 0.45))
        a.rect(-500, y0 + 0.5, 1000, 0.5, light(floor, 0.18))
    # A worn yellow safety line.
    for i in range(-20, 21):
        a.poly([(i * 26, -5), (i * 26 + 16, -5), (i * 26 + 16.6, -3), (i * 26 + 0.4, -3)], "d8b03c")
    a.dirt(-500, -9, 1000, 110, dark(floor, 0.5), 0.05, 7, 0.25)
    a.dirt(-500, -9, 1000, 110, "8a5a3c", 0.03, 2.5, 0.45)
    # The lamps shine on the wet steel.
    for x, c in ((-250, "ffd070"), (-20, "ffb85a"), (230, "ffd070"), (440, "ff9a5a")):
        xx, yy, _ = a.grid()
        d = np.hypot((xx - x) / 120, (yy - 22) / 34)
        a.blend(np.clip(1 - d, 0, 1) * 0.42 * (yy > -9), c, steps=5)
        for k in range(26):
            y = -4 + k * 3.4
            w = a.between(4, 22)
            a.rect(round(x + a.between(-9, 9) - w / 2), round(y), w, 0.5, mix(c, floor, 0.35 + k / 60))
    # The railing: see-through, with the river behind it.
    with a.group():
        for i in range(-13, 14):
            a.rect(i * 40 - 1.5, -46, 3, 40, white)
        for y in (-47, -34, -22):
            a.rect(-500, y, 1000, 3 if y == -47 else 1.5, white)
        a.rect(-500, -10, 1000, 4, dark(white, 0.25))
    for i in range(-13, 14):
        a.rect(i * 40 + 0.5, -46, 1, 38, dark(white, 0.35))
        if a.chance(0.5):
            a.rect(i * 40 - 1.5, a.between(-30, -12), 2, a.between(2, 6), "a8603c")
    a.rect(-500, -47, 1000, 0.5, "ffffff")
    for x in (-180, 60, 300):
        with a.group():
            ring(a, x, -29, 12)
    # The cabin on the left.
    with a.group():
        a.rect(-500, -170, 116, 164, white)
        a.rect(-396, -170, 12, 164, dark(white, 0.25))
        a.rect(-500, -178, 126, 9, "3b78b8")
        a.rect(-500, -178, 126, 2, "7ab0e0")
        a.rect(-500, -34, 116, 5, "3b78b8")
        a.rect(-446, -96, 36, 90, "2f5f94")
        a.rect(-443, -93, 30, 84, "3b78b8")
        a.oval(-428, -72, 9, 9, "2a3a60")
        a.oval(-428, -72, 7, 7, LAMP)
        a.oval(-418, -48, 1.6, 1.6, "f0d070")
        a.oval(-477, -72, 13, 13, "8a8aa0")
        a.oval(-477, -72, 10, 10, LAMP)
        a.oval(-474, -68, 5, 6, "8a5a40")
        a.rect(-498, -126, 100, 17, "1f2f5a")
        a.rect(-404, -160, 5, 3, "8a8aa0")
        a.poly([(-409, -157), (-394, -157), (-397, -151), (-406, -151)], "4a4a60")
    a.oval(-401.5, -150, 5, 3, "fff2c0")
    a.text("এম ভি নীলপরী", -448, -117.5, 13, "ffd84a")
    a.dirt(-500, -170, 116, 164, "a8603c", 0.03, 2.5, 0.5)
    a.glow(-401, -146, 60, "ffd890", 0.55, 5)
    a.shade(-500, -110, 116, 104, "1a1f4a", 0.0, 0.42, 5)
    # The mast with the lamp, a winch, sacks and crates on the right.
    with a.group():
        a.rect(371, -214, 5, 206, "c8c8d4")
        a.rect(352, -196, 43, 3, "c8c8d4")
        a.rect(364, -12, 19, 5, "6a6a80")
        a.poly([(355, -193), (366, -193), (364, -187), (357, -187)], "4a4a60")
    a.rect(374, -214, 2, 206, "8a8aa8")
    a.oval(360.5, -186, 4, 2.6, "fff2c0")
    a.glow(360, -184, 46, "ffe0a0", 0.8, 5)
    with a.group():
        a.rect(404, -44, 44, 38, "a8743c")
        for i in range(4):
            a.rect(405, -43 + i * 9.5, 42, 7.5, "bf8a4c")
        a.poly([(404, -44), (412, -44), (448, -6), (440, -6)], "8a5a30")
        a.rect(412, -74, 34, 30, "a8743c")
        for i in range(3):
            a.rect(413, -73 + i * 9.8, 32, 7.8, "c8944e")
    a.text("আম", 429, -59, 15, "5a3420")
    for x, y in ((462, -6), (488, -6), (475, -22)):
        with a.group():
            a.oval(x, y - 9, 15, 10, "c9b083")
            a.poly([(x + 9, y - 16), (x + 17, y - 21), (x + 16, y - 11)], "c9b083")
            a.rect(x - 7, y - 11, 13, 1, "a88a5c")
    for x in (326, 344):
        with a.group():
            a.rect(x - 8, -34, 16, 28, "3a68a8")
            a.rect(x - 9, -35, 18, 3, "5a88c8")
            a.rect(x - 9, -22, 18, 2, "28508a")
            a.rect(x - 9, -9, 18, 3, "28508a")
            a.rect(x - 5, -32, 2, 24, "7aa8e0")
    a.shade(-500, 30, 1000, 70, "0a1028", 0.0, 0.7, 6)
    return a


LAYERS = [("sky", 0.0, sky), ("far", 0.12, far), ("middle", 0.30, middle), ("near", 1.0, near)]

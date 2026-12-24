"""Location 1: a rooftop in Old Dhaka, when the sun goes down and the kites are up."""
import numpy as np

from city import antenna, dish, dome, house, mosque, palm, plant, tank
from paint import Art, dark, light, mix

SUN = (118, -112)
WARM = "ff9a5c"


def sky():
    a = Art(-344, -292, 688, 320, 11)
    a.sky([(0, "33265f"), (0.22, "5a3478"), (0.42, "a8487c"), (0.58, "e4695f"), (0.72, "ff9f57"), (0.86, "ffd07c"), (1, "ffe6a6")], 24)
    a.glow(*SUN, 190, "ffd98a", 0.75, 7)
    a.oval(*SUN, 31, 31, "ffe9a8")
    a.oval(*SUN, 27, 27, "fff6d2")
    # Long flat clouds, lit from below.
    for i in range(26):
        x, y = a.between(-340, 340), a.between(-262, -92)
        w = a.between(40, 130) * (0.6 + (y + 262) / 300)
        c = mix(mix("7a3f86", "d85f6c", np.clip((y + 240) / 130, 0, 1)), "ffb070", a.between(0, 0.25))
        for k in range(5):
            ww = w * a.between(0.35, 1.0)
            a.rect(round(x + a.between(-w, w) * 0.35 - ww / 2), round(y) + k * 1.5, ww, 1.5, c)
        a.rect(round(x - w * 0.4), round(y) + 7.5, w * 0.8, 1, mix(c, "ffd48a", 0.65))
    return a


def far():
    a = Art(-380, -230, 760, 250, 12)
    a.haze = ("e8776a", 0.62)
    x = -380
    while x < 380:
        w = a.between(14, 34)
        house(a, x, 10, w, int(a.between(3, 7)), a.pick(["6a4a78", "7a5078", "8a5a78", "5f4672"]), 0.10, "ffe08a")
        x += w + a.between(-3, 4)
    a.haze = ("d8646e", 0.45)
    mosque(a, -170, 4, "8a5a80", 1.35)
    # A palace by the river, with its big dome.
    a.rect(176, -62, 130, 66, "8a4a6a")
    for i in range(11):
        a.rect(181 + i * 11.4, -52, 6, 18, "4a2a50")
        a.rect(181 + i * 11.4, -28, 6, 22, "4a2a50")
    a.rect(172, -65, 138, 4, "b06a7c")
    a.rect(222, -84, 38, 20, "8a4a6a")
    dome(a, 241, -84, 17, "9a5270")
    for x, h in ((-330, 60), (-60, 52), (46, 66), (338, 58)):
        palm(a, x, 6, h, "4a3a58", a.between(-6, 8))
    # The low sun makes everything near the horizon pale.
    a.shade(-380, -90, 760, 100, "ffb878", 0.0, 0.75, 6)
    return a


def middle():
    a = Art(-428, -250, 856, 270, 14)
    a.haze = ("b04f6c", 0.26)
    x, k = -428, 0
    heights = [5, 4, 6, 3, 5, 4, 3, 4, 3, 5, 4, 6, 5, 3, 5, 6, 4, 5, 4, 6]
    while x < 428:
        w = a.between(34, 58)
        floors = heights[k % len(heights)] - (1 if abs(x + w / 2 - 60) < 130 else 0)
        house(a, x, 16, w, max(2, floors), None, 0.42)
        x += w + a.between(-1, 2)
        k += 1
    # Wires, wires, wires.
    a.haze = ("6a3058", 0.2)
    for i in range(20):
        xa = a.between(-430, 300)
        ya = a.between(-128, -70)
        a.curve((xa, ya), (xa + a.between(90, 260), ya + a.between(-22, 22)), a.between(8, 26), "2a1a3a", 0.5)
    # Sunlight from the right, shade towards the street.
    a.shade(-428, -70, 856, 90, "4a2450", 0.0, 0.62, 5)
    xx, _, _ = a.grid()
    a.blend(np.clip((xx - SUN[0] * 0.6 + 40) / 420, 0, 0.35) * (xx < 330), "ffb070", steps=5)
    return a


def near():
    a = Art(-500, -292, 1000, 392, 15)
    floor, wall = "a4604f", "c98262"
    # The floor: old tiles that go away from us.
    a.rect(-500, -9, 1000, 110, floor)
    rows = [-9, -5, 1, 9, 20, 35, 55, 80, 101]
    for r in range(len(rows) - 1):
        y0, y1 = rows[r], rows[r + 1]
        spread0, spread1 = 1 + (y0 + 9) / 95, 1 + (y1 + 9) / 95
        for i in range(-34, 34):
            c = [floor, light(floor, 0.09), dark(floor, 0.10), "b0705a"][(i * 7 + r * 5 + (i * r) % 3) % 4]
            a.poly([(i * 26 * spread0, y0), ((i + 1) * 26 * spread0, y0), ((i + 1) * 26 * spread1, y1), (i * 26 * spread1, y1)], c)
        for i in range(-34, 34):
            a.line([(i * 26 * spread0, y0), (i * 26 * spread1, y1)], dark(floor, 0.32), 0.5)
        a.rect(-500, y0, 1000, 0.5, dark(floor, 0.32))
    a.dirt(-500, -9, 1000, 110, dark(floor, 0.5), 0.05, 7, 0.22)
    a.dirt(-500, -9, 1000, 110, dark(floor, 0.5), 0.02, 1.6, 0.3)
    a.dirt(-500, -9, 1000, 110, light(floor, 0.35), 0.04, 5, 0.25)
    # The wall around the roof, with holes in a pattern.
    top = -47
    a.rect(-500, top, 1000, 39, wall)
    for i in range(-20, 21):
        x = i * 25
        a.rect(x - 11, top + 9, 22, 20, dark(wall, 0.30))
        for p in range(3):
            for q in range(3):
                cx, cy = x - 7 + p * 7, top + 12.5 + q * 6.5
                a.poly([(cx, cy - 2.6), (cx + 2.8, cy), (cx, cy + 2.6), (cx - 2.8, cy)], mix("ffb070", "6a2f50", 0.35))
        a.rect(x + 11.5, top + 6, 2.5, 33, light(wall, 0.14))
        a.rect(x + 13.5, top + 6, 0.5, 33, dark(wall, 0.4))
    a.rect(-500, top + 5, 1000, 1, dark(wall, 0.45))
    a.rect(-500, top - 2, 1000, 7, light(wall, 0.25))
    a.rect(-500, top - 2.5, 1000, 1, "ffd9a0")
    a.rect(-500, -13, 1000, 5, dark(wall, 0.2))
    a.dirt(-500, top, 1000, 39, dark(wall, 0.6), 0.09, 4, 0.3)
    a.dirt(-500, top + 26, 1000, 13, "4f6a48", 0.10, 2, 0.4)
    a.shade(-500, -9, 1000, 7, "3a1838", 0.65, 0.0, 4)          # its shadow on the floor
    # The little house over the stairs.
    blue = "5f9fa8"
    with a.group():
        a.rect(-500, -152, 118, 146, blue)
        a.rect(-394, -152, 12, 146, dark(blue, 0.24))
        a.rect(-500, -158, 125, 8, light(blue, 0.3))
        a.rect(-452, -92, 38, 86, "6a3a2c")
        a.rect(-449, -89, 32, 83, "8a4c34")
        for q in (0, 1):
            for p in (0, 1):
                a.rect(-446 + p * 15, -85 + q * 38, 11, 30, "743e2c")
                a.rect(-446 + p * 15, -85 + q * 38, 11, 1, "a8623f")
        a.oval(-421, -48, 1.6, 1.6, "f0cf6a")
        a.rect(-496, -118, 26, 28, "2f2440")
        for i in range(6):
            a.rect(-494 + i * 4.4, -118, 0.8, 28, "cfd8d0")
        a.rect(-498, -90, 30, 3, light(blue, 0.35))
        tank(a, -480, -158, 40, 44, "2b2834")
        tank(a, -432, -158, 32, 34, "3b5078")
    a.dirt(-500, -152, 118, 146, light(blue, 0.45), 0.05, 5, 0.22)
    a.dirt(-500, -152, 118, 146, dark(blue, 0.5), 0.08, 6, 0.22)
    a.shade(-500, -60, 118, 54, "2f2048", 0.0, 0.55, 4)
    a.rect(-463, -112, 60, 13, "2f3f58")
    a.text("জুতা খুলে আসুন", -433, -105.5, 7.5, "ffe9b0", "sign")
    # The pigeon house on its legs.
    wood = "a8663a"
    with a.group():
        for x in (386, 448):
            a.rect(x, -72, 4, 66, dark(wood, 0.3))
        a.rect(378, -124, 82, 54, wood)
        for r in range(2):
            for q in range(4):
                x, y = 383 + q * 19, -119 + r * 25
                a.rect(x, y, 15, 19, "3a2030")
                a.oval(x + 7.5, y + 6, 6, 5, "24121e")
                a.rect(x - 1, y + 18, 17, 2, light(wood, 0.3))
        a.poly([(372, -124), (466, -124), (456, -140), (382, -140)], "c24f3c")
        for i in range(12):
            a.line([(375 + i * 7.7, -124), (384 + i * 6.1, -140)], "9a3a34", 0.8)
    for x, y, c in ((391, -102, "e9e4ee"), (428, -102, "9aa0b8"), (447, -77, "e9e4ee"), (398, -141, "b8b4cc"), (438, -141, "e9e4ee")):
        with a.group():
            a.oval(x, y - 3, 4.2, 2.7, c)
            a.oval(x + 3.6, y - 6, 1.9, 1.9, c)
            a.poly([(x + 5, y - 6.2), (x + 7.2, y - 5.5), (x + 5, y - 5)], "f0a040")
            a.poly([(x - 3, y - 4), (x - 8, y - 2), (x - 3, y - 1.5)], dark(c, 0.2))
    # Plants along the wall.
    for x, s, flower in ((-352, 1.15, "f05a78"), (-322, 0.9, None), (-296, 1.0, "ffd24a"), (322, 1.0, "f05a78"), (350, 1.2, None), (478, 1.1, "ff8a4a"), (-60, 0.75, None), (150, 0.7, "ffd24a")):
        with a.group():
            plant(a, x, -5, s, a.pick(["b5583c", "c96a44", "4a78a0"]), "3c7a4c", flower)
    # Poles for the washing line and the lamps.
    for x in (-244, 262):
        with a.group():
            a.rect(x - 1.5, -128, 3, 122, "5a4a5c")
            a.rect(x - 9, -122, 18, 2, "5a4a5c")
            a.rect(x - 4, -10, 8, 4, "8a7f88")
    with a.group():
        antenna(a, 300, -47, 60, "4a3a50")
    dish(a, -268, -47, 11, "e0d4cc")
    # Evening light on everything that faces the sun.
    xx, yy, _ = a.grid()
    a.blend(np.clip(1 - np.abs(yy + 4) / 60, 0, 1) * np.clip(1 - np.abs(xx - 110) / 420, 0, 1) * 0.42, "ffb870", steps=5)
    a.shade(-500, 30, 1000, 70, "2a1438", 0.0, 0.62, 6)
    return a


LAYERS = [("sky", 0.0, sky), ("far", 0.18, far), ("middle", 0.45, middle), ("near", 1.0, near)]

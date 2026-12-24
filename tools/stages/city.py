"""Houses, tanks, wires and plants, used by more than one location."""
import numpy as np

from paint import dark, light, mix

WALLS = ["c98d6b", "b8736a", "d3a875", "8fa89a", "a98fb0", "c7b299", "9c7f8f", "d69a6a", "7f9db0", "bfa07a"]


def tank(art, x, y, w=22, h=24, color="23202e"):
    """A water tank: every roof has one."""
    art.rect(x + 3, y - 4, 2, 4, dark(color, 0.4))
    art.rect(x + w - 5, y - 4, 2, 4, dark(color, 0.4))
    y -= 4
    art.rect(x, y - h + 5, w, h - 5, color)
    art.poly([(x, y - h + 5), (x + w * 0.3, y - h), (x + w * 0.7, y - h), (x + w, y - h + 5)], color)
    art.rect(x + w * 0.38, y - h - 2, w * 0.24, 2.5, color)
    for i in range(3):
        art.rect(x, y - h + 9 + i * 5, w, 1, dark(color, 0.35))
    art.rect(x + 3, y - h + 5, 2, h - 6, light(color, 0.25))


def antenna(art, x, y, h=26, color="2c2440"):
    art.rect(x, y - h, 1, h, color)
    for i in range(4):
        art.rect(x - 7 + i, y - h + 1 + i * 3, 15 - i * 2, 0.5, color)


def dish(art, x, y, r=7, color="cfc6c0"):
    art.line([(x, y), (x + 2, y - r)], dark(color, 0.6), 1)
    art.oval(x + 1, y - r - 2, r, r * 0.75, color)
    art.oval(x + 2, y - r - 1.5, r * 0.75, r * 0.52, dark(color, 0.22))
    art.line([(x + 1, y - r - 2), (x + 6, y - r - 7)], dark(color, 0.6), 0.5)


def window(art, x, y, w, h, wall, lit=None):
    glass = lit or dark(wall, 0.68)
    art.rect(x - 1, y - 1, w + 2, h + 2, light(wall, 0.28))
    art.rect(x, y, w, h, glass)
    if lit:
        art.rect(x, y + h * 0.65, w, h * 0.35, mix(lit, "c25a30", 0.35))
        if art.chance(0.4):
            art.rect(x + w * art.between(0.15, 0.5), y + h * 0.3, w * 0.22, h * 0.7, mix(lit, "3a1c2c", 0.75))      # somebody inside
    bars = dark(wall, 0.5) if lit else mix(wall, "ffffff", 0.05)
    for i in range(1, int(w / 3)):
        art.rect(x + i * 3, y, 0.5, h, bars)
    art.rect(x, y + h / 2, w, 0.5, bars)
    art.rect(x - 2, y + h + 1, w + 4, 1.5, dark(wall, 0.25))
    art.rect(x - 2, y - 3, w + 4, 2, dark(wall, 0.12))
    art.rect(x - 2, y - 1, w + 4, 0.5, dark(wall, 0.5))


def balcony(art, x, y, w, wall, rail="4a3b52"):
    art.rect(x, y, w, 15, dark(wall, 0.55))
    art.rect(x + w * 0.2, y + 2, w * 0.25, 13, dark(wall, 0.72))
    art.rect(x - 2, y + 15, w + 4, 2.5, light(wall, 0.22))
    art.rect(x - 2, y + 17.5, w + 4, 1, dark(wall, 0.4))
    for i in range(int(w / 2.5) + 1):
        art.rect(x - 1 + i * 2.5, y + 7, 0.5, 8, rail)
    art.rect(x - 2, y + 6.5, w + 4, 1, rail)
    if art.chance(0.6):
        for i in range(int(art.between(1, 4))):
            c = art.pick(["d8574f", "f0c24b", "4f8fc0", "e8e2d8", "6fae7a", "b0558f"])
            art.rect(x + 2 + i * 6, y + 4, 4.5, art.between(6, 10), c)


def air_conditioner(art, x, y, wall):
    art.rect(x, y, 9, 6, "d8d2ca")
    art.rect(x, y + 5, 9, 1, "9a92a0")
    art.oval(x + 3.4, y + 3, 2.2, 2.2, "8a8494")
    art.rect(x + 7, y + 1, 1, 3, "8a8494")
    art.line([(x + 8, y + 6), (x + 9, y + 14)], dark(wall, 0.35), 0.5)


def house(art, x, base, w, floors, wall=None, lit_share=0.35, lamp="ffd27a", roof=True, floor_h=24):
    """One of the narrow, crowded houses of the old town."""
    wall = wall or art.pick(WALLS)
    h = floors * floor_h + 6
    y = base - h
    art.rect(x, y, w, h, wall)
    art.rect(x + w - max(3, w * 0.12), y, max(3, w * 0.12), h, dark(wall, 0.22))
    art.rect(x, y, 1.5, h, light(wall, 0.22))
    kind = art.pick(["windows", "balconies", "mixed"])
    n = max(1, int((w - 6) // 15))
    gap = (w - n * 9) / (n + 1)
    for f in range(floors):
        fy = y + 8 + f * floor_h
        art.rect(x, fy - 5, w, 1.5, light(wall, 0.16))
        art.rect(x, fy - 3.5, w, 0.5, dark(wall, 0.3))
        for i in range(n):
            wx = x + gap + i * (9 + gap)
            lit = mix(lamp, art.pick(["ffb35a", "ffe9b0", "9fd8ff"]), 0.35) if art.chance(lit_share) else None
            if kind == "balconies" or (kind == "mixed" and (i + f) % 2 == 0 and w > 30):
                balcony(art, wx - 2, fy - 1, 13, wall)
            else:
                window(art, wx, fy + 1, 8, 11, wall, lit)
                if art.chance(0.22):
                    air_conditioner(art, wx, fy + 15, wall)
    if art.chance(0.7):
        px = x + w * art.pick([0.08, 0.86])
        art.rect(px, y + 2, 1, h, dark(wall, 0.38))
    art.dirt(x, y, w, h, dark(wall, 0.45), 0.055, 3)
    art.dirt(x, y, w, 12, dark(wall, 0.6), 0.10, 2)
    # The bare bricks where the plaster has gone.
    if art.chance(0.5):
        bx, by = x + art.between(2, max(3, w - 14)), y + art.between(6, h * 0.7)
        for r in range(4):
            for q in range(3):
                art.rect(bx + q * 4 + (r % 2) * 2, by + r * 2.5, 3.5, 2, mix("a8523f", wall, 0.25))
    if roof:
        art.rect(x - 1.5, y - 5, w + 3, 5, light(wall, 0.12))
        art.rect(x - 1.5, y - 5.5, w + 3, 1, light(wall, 0.4))
        for i in range(int(w // 5)):
            art.rect(x + 2 + i * 5, y - 3.5, 2, 2.5, dark(wall, 0.35))
        top = y - 5
        if art.chance(0.6):
            tank(art, x + art.between(1, max(2, w - 20)), top, art.between(13, 18), art.between(14, 19), art.pick(["262231", "3a4a66", "2d2836"]))
        if art.chance(0.6):
            antenna(art, x + art.between(3, w - 3), top, art.between(16, 30))
        if art.chance(0.35):
            dish(art, x + art.between(6, w - 8), top, art.between(4, 6))
        if art.chance(0.5):
            for i in range(int(art.between(2, 5))):          # rods for a floor that may still come
                art.rect(x + w - 3 - i * 2, top - art.between(5, 9), 0.5, 9, "6a4038")
    return y


def dome(art, x, y, r, color, spire="e8c86a"):
    art.poly([(x - r, y), (x - r * 1.12, y - r * 0.55), (x - r * 0.75, y - r * 1.15), (x, y - r * 1.75), (x + r * 0.75, y - r * 1.15), (x + r * 1.12, y - r * 0.55), (x + r, y)], color)
    art.poly([(x - r * 0.75, y), (x - r * 0.85, y - r * 0.55), (x - r * 0.5, y - r * 1.05), (x - r * 0.1, y - r * 1.5), (x - r * 0.35, y - r * 0.6), (x - r * 0.35, y)], light(color, 0.25))
    art.rect(x - 0.5, y - r * 1.75 - 8, 1, 9, spire)
    art.oval(x, y - r * 1.75 - 3, 1.5, 1.5, spire)


def minaret(art, x, base, h, color):
    art.rect(x - 4, base - h, 8, h, color)
    art.rect(x - 4, base - h, 2, h, light(color, 0.25))
    for k in (0.34, 0.66, 1.0):
        art.rect(x - 6, base - h * k - 2, 12, 2.5, light(color, 0.16))
        art.rect(x - 5, base - h * k + 0.5, 10, 1, dark(color, 0.3))
    art.rect(x - 3, base - h - 12, 6, 11, dark(color, 0.12))
    art.rect(x - 1, base - h - 10, 2, 8, dark(color, 0.6))
    dome(art, x, base - h - 12, 4, light(color, 0.1))


def mosque(art, x, base, color="d8c8c0", s=1.0):
    w = 92 * s
    art.rect(x - w / 2, base - 40 * s, w, 40 * s, color)
    art.rect(x - w / 2 - 2, base - 42 * s, w + 4, 3, light(color, 0.2))
    for i in range(5):
        ax = x - w / 2 + (i + 0.5) * w / 5
        r = 5.5 * s
        art.rect(ax - r, base - 20 * s, r * 2, 20 * s, dark(color, 0.55))
        art.poly([(ax - r, base - 20 * s), (ax - r * 0.6, base - 27 * s), (ax, base - 31 * s), (ax + r * 0.6, base - 27 * s), (ax + r, base - 20 * s)], dark(color, 0.55))
    dome(art, x, base - 42 * s, 19 * s, light(color, 0.1))
    dome(art, x - 30 * s, base - 42 * s, 11 * s, color)
    dome(art, x + 30 * s, base - 42 * s, 11 * s, color)
    minaret(art, x - w / 2 - 5, base, 74 * s, color)
    minaret(art, x + w / 2 + 5, base, 74 * s, color)


def palm(art, x, base, h, color="2f5a4a", lean=6):
    art.line([(x, base), (x + lean * 0.3, base - h * 0.5), (x + lean, base - h)], mix(color, "5a3d38", 0.7), 2)
    for a in np.linspace(-2.9, -0.25, 9):
        r = art.between(13, 18)
        tip = (x + lean + np.cos(a) * r, base - h + np.sin(a) * r * 0.55 + abs(np.cos(a)) * 7)
        art.poly([(x + lean, base - h - 1), ((x + lean + tip[0]) / 2, base - h + np.sin(a) * r * 0.75 - 1), tip, ((x + lean + tip[0]) / 2, base - h + np.sin(a) * r * 0.75 + 2.5)], art.pick([color, light(color, 0.12), dark(color, 0.15)]))


def plant(art, x, y, s=1.0, pot="b5583c", leaf="3f8a4f", flower=None):
    art.poly([(x - 6 * s, y - 9 * s), (x + 6 * s, y - 9 * s), (x + 4.5 * s, y), (x - 4.5 * s, y)], pot)
    art.rect(x - 7 * s, y - 11 * s, 14 * s, 3 * s, light(pot, 0.18))
    art.rect(x + 2 * s, y - 8 * s, 2 * s, 8 * s, dark(pot, 0.25))
    for i in range(13):
        a = art.between(-2.9, -0.25)
        r = art.between(7, 17) * s
        c = art.pick([leaf, light(leaf, 0.2), dark(leaf, 0.25)])
        tip = (x + np.cos(a) * r, y - 11 * s + np.sin(a) * r)
        art.line([(x, y - 11 * s), tip], dark(leaf, 0.3), 0.5)
        art.oval(tip[0], tip[1], 3 * s, 2.2 * s, c)
        if flower and i % 4 == 0:
            art.oval(tip[0], tip[1] - 1, 1.6 * s, 1.6 * s, flower)

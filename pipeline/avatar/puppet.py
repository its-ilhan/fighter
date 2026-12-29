"""Step 4 of an avatar: draw the whole person in any of the game's stances.

The stances are the joints of the mannequin, so fists and feet land exactly where the
hitboxes are. x goes forward, y up, in game pixels.
"""
import cv2
import numpy as np

from . import colour
from .body import CELLS, FROM, OVER, TO
from .head import draw_head
from .ink import BASE, DEEP, LIT, SHADE, SHINE, Canvas, spline, tones

WIDTH, HEIGHT, GROUND, ZOOM = 176, 152, 140, 6
FACE = 18.6                  # width of the face, in game pixels
LINE = 3.6                   # thickness of the pen, in canvas pixels
SKIN_CUTS = (0.10, 0.44, 0.93, 0.992)
CLOTH_CUTS = (0.10, 0.45, 0.92, 0.99)


def mix(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-6)


class Puppet:
    def __init__(self, looks):
        self.looks = looks
        self.face = FACE
        self.look_at((-WIDTH // 2, GROUND, WIDTH, HEIGHT), ZOOM)

    def look_at(self, view, zoom):
        """Which part of the world is drawn: left, top, width and height in game
        pixels, and how large."""
        self.view, self.z = view, zoom
        self.line = LINE * (zoom / ZOOM) ** 0.75

    def place(self, p):
        """From game pixels to canvas pixels."""
        return np.array([(p[0] - self.view[0]) * self.z, (self.view[1] - p[1]) * self.z])

    # --- Colours

    def colours(self, canvas):
        looks = self.looks
        skin = colour.skin(looks.skin)
        hair = np.array(looks.hair_colour, float)
        strong = np.hypot(hair[1], hair[2])
        if strong < 0.035:
            # Black hair with a cool shine, or grey and white hair as it is.
            hair = np.array([np.clip(hair[0] - 0.10, 0.215, 0.85), 0.006, -0.024])
        else:
            hair = np.array([np.clip(hair[0], 0.24, 0.85), hair[1] * 1.35, hair[2] * 1.35])
        beard = mix(skin, hair, 0.22 if max(looks.beard, looks.moustache) < 2 else 0.80)
        r = {"skin": colour.ramp(skin), "hair": colour.ramp(hair, 1.15), "brow": colour.ramp(np.array([0.24, 0.012, 0.012]) if looks.hair_style in ("SCARF", "NONE") else hair * (0.92, 1, 1)), "beard": colour.ramp(beard),
             "line": np.tile(colour.INK, (5, 1)), "white": [[190, 168, 162], [226, 212, 208], [252, 248, 246], [255, 255, 255], [255, 255, 255]],
             "iris": colour.ramp(looks.eye_colour), "lip": colour.ramp(mix(skin, [0.55, 0.165, 0.045], 0.62) if looks.woman else mix(skin, [0.56, 0.10, 0.045], 0.42)),
             "blush": colour.ramp(mix(skin, [0.68, 0.145, 0.045], 0.30)), "band": colour.ramp(looks.top_cloth.colours[0]),
             "mouth": colour.ramp([0.36, 0.10, 0.04]), "frame": np.tile(np.array([52, 40, 38], np.uint8), (5, 1)),
             "glint": np.tile(np.array([128, 104, 92], np.uint8), (5, 1)), "shoe": colour.ramp(looks.shoe)}
        light_shoe = looks.shoe[0] > 0.80
        r["sole"] = colour.ramp([0.62, 0.0, -0.01] if light_shoe else ([0.95, 0.0, 0.0] if looks.shoe[0] > 0.42 and looks.feet == "SHOES" else looks.shoe * (0.8, 1, 1)))
        if looks.cap is not None:
            r["cap"] = colour.ramp(colour.clean(looks.cap))
        self.r = {k: canvas.add_ramp(v) for k, v in r.items()}
        for name, cloth in (("top", looks.top_cloth), ("bottom", looks.bottom_cloth)):
            self.r[name] = np.array([canvas.add_ramp(colour.ramp(c)) for c in cloth.colours], np.int16)
        if looks.bare:
            self.r["top"] = np.full(len(self.r["top"]), self.r["skin"], np.int16)

    # --- Cloth

    def pattern(self, canvas, cloth, ramp, along, across, half, part=None):
        """The colour numbers of a cloth for each pixel. along and across are in game
        pixels, across counts from the middle of the limb."""
        if cloth.kind == "plain":
            return np.full(along.shape, ramp[0], np.int16)
        if cloth.kind == "print":
            m = cloth.maps.get(part)
            if m is None and part[1:] in (("forearm",), ("shin",)):              # a sleeve that ends below the elbow
                m = cloth.maps.get((part[0], {"forearm": "upper_arm", "shin": "thigh"}[part[1]]))
            if m is None:
                m = next(iter(cloth.maps.values()))
            rows = np.clip(self.row, 0, 1) * (m.shape[0] - 1)
            cols = across / np.maximum(half, 0.5) * 0.5 + 0.5
            cols = (1 - np.abs(cols % 2 - 1)) * (m.shape[1] - 1)          # wider than the photo: mirrored
            return ramp[m[rows.round().astype(int), cols.round().astype(int)]]
        p = cloth.period
        wide = np.clip(cloth.line_share * p, 1.0, p * 0.45)
        bend = across + 0.06 * across * np.abs(across) / np.maximum(half, 1)      # lines get closer at the edges
        a = np.abs((bend + p * 0.5) % p - p * 0.5) < wide / 2
        b = np.abs((along + p * 0.5) % p - p * 0.5) < wide / 2
        if cloth.kind == "stripes":
            return np.where(a if cloth.along else b, ramp[2], ramp[0])
        out = np.where(a & b, ramp[2], np.where(a | b, ramp[1], ramp[0]))
        thin_a = np.abs((bend) % p - p * 0.5) < 0.34
        thin_b = np.abs((along) % p - p * 0.5) < 0.34
        return np.where((thin_a | thin_b) & ~(a | b), ramp[3], out)

    def limb_colours(self, canvas, mask, cloth, ramp, joints, lengths, names, radius):
        """Which colour each pixel of a sleeve or trouser leg has."""
        ys, xs = np.nonzero(mask)
        p = np.stack([xs, ys], axis=1).astype(np.float32)
        best = np.full(len(p), 1e9)
        along, across, row = np.zeros(len(p)), np.zeros(len(p)), np.zeros(len(p))
        which = np.zeros(len(p), int)
        start = 0.0
        for k in range(2):
            a, b = joints[k], joints[k + 1]
            d = b - a
            size = max(np.linalg.norm(d), 1.0)
            u = d / size
            t = (p - a) @ u / size
            s = (p - a) @ np.array([u[1], -u[0]])
            far = np.hypot(np.maximum(0, np.maximum(-t, t - 1)) * size, s)
            closer = far < best
            best[closer] = far[closer]
            along[closer] = start + t[closer] * lengths[k]
            across[closer] = s[closer] / self.z
            row[closer] = (np.clip(t[closer], -OVER, 1 + OVER) + OVER) / (1 + 2 * OVER)
            which[closer] = k
            start += lengths[k]
        out = np.zeros(canvas.shape, np.int16)
        for k in range(2):
            m = which == k
            self.row = row[m]
            out[ys[m], xs[m]] = self.pattern(canvas, cloth, ramp, along[m], across[m], radius[k], names[k])
        return out

    # --- Folds

    def crease(self, folds, a, b, deep, wide):
        """A soft dent in the cloth from a to b."""
        grow = self.z / ZOOM
        deep, wide = deep * grow, wide * grow
        a, b = np.asarray(a, float), np.asarray(b, float)
        middle = (a + b) / 2 + np.array([-(b - a)[1], (b - a)[0]]) * 0.10
        pts = spline([a, middle, b], closed=False)
        size = np.array(folds.shape[::-1])
        x0, y0 = np.clip(pts.min(axis=0) - wide * 5, 0, size).astype(int)
        x1, y1 = np.clip(pts.max(axis=0) + wide * 5, 0, size).astype(int)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        line = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.polylines(line, [np.round((pts - (x0, y0)) * 16).astype(np.int32)], False, 255, max(1, int(wide * 0.8)), cv2.LINE_8, 4)
        folds[y0:y1, x0:x1] -= cv2.GaussianBlur(line.astype(np.float32) / 255, (0, 0), wide) * deep

    def joint_folds(self, folds, a, b, c, radius):
        """Creases on the inside of a bent elbow or knee, fanning out."""
        u, v = unit(a - b), unit(c - b)
        bend = np.degrees(np.arccos(np.clip(-(u @ v), -1, 1)))
        if bend < 22:
            return bend
        inside = unit(u + v)
        corner = b + inside * radius * 0.75
        deep = np.interp(bend, [22, 90], [3, 7])
        for way, long in ((u, 1.0), (v, 0.9), (u * 0.45 + v * 0.55, 0.55)):
            end = b - inside * radius * 0.25 + way * radius * long * 0.95
            self.crease(folds, corner, end, deep, 3.0)
        return bend

    # --- Parts

    def limb(self, canvas, joints, radii, dark, folds=None):
        """The mask of a whole arm or leg: a tube through three joints, soft at the bend."""
        a, b, c = joints
        t = np.linspace(0, 1, 26)
        first, second = a + (b - a) * t[:, None], b + (c - b) * t[1:, None]
        line = np.vstack([first, second])
        # Round the corner a little.
        k = np.ones(5) / 5
        soft = np.stack([np.convolve(np.pad(line[:, i], 2, mode="edge"), k, "valid") for i in (0, 1)], axis=1)
        return soft, radii

    def arm(self, canvas, p, side):
        looks, r = self.looks, self.r
        dark = 0 if side == "n" else 1
        s, e, w, h = (self.place(p[f"{side}_{j}"]) for j in ("shoulder", "elbow", "wrist", "hand"))
        up, fore = looks.widths["upper_arm"], looks.widths["forearm"]
        t = np.linspace(0, 1, 26)
        rows = lambda m, q: np.interp((q + OVER) / (1 + 2 * OVER), np.linspace(0, 1, len(m)), m) * self.z
        line, _ = self.limb(canvas, (s, e, w), None, dark)
        cloth = np.concatenate([rows(up, t) * np.interp(t, [0, 0.25, 1], [1.10, 1.14, 1.0]), rows(fore, t[1:]) * np.interp(t[1:], [0, 0.3, 1], [1.10, 1.08, 0.96])])
        # Bare arms have muscles: shoulder, biceps, then a full forearm and a thin wrist.
        if looks.woman:
            base = np.clip(np.median(up) * 0.80, 4.0, 6.2) * self.z
            cloth = cloth * 0.88
            bare = np.concatenate([base * np.interp(t, [0, 0.2, 0.6, 1], [1.08, 1.06, 0.92, 0.84]), base * np.interp(t[1:], [0, 0.28, 0.7, 1], [0.84, 0.88, 0.70, 0.60])])
        else:
            base = np.clip(np.median(up) * 0.92, 4.4, 7.4) * self.z
            bare = np.concatenate([base * np.interp(t, [0, 0.18, 0.5, 0.85, 1], [1.12, 1.16, 1.04, 0.84, 0.82]),
                                   base * np.interp(t[1:], [0, 0.28, 0.7, 1], [0.84, 0.92, 0.70, 0.58])])
        far = np.concatenate([t, 1 + t[1:]])
        sleeve = looks.sleeve
        cloth_part = far <= sleeve + 1e-6
        near_body = canvas.colour >= 0
        fist = self.fist_mask(canvas, w, h)
        sleeve_cut = self.cut(canvas, line[cloth_part], cloth[cloth_part]) if cloth_part.sum() > 3 else None
        skin_line = far >= max(0, sleeve - 0.25)
        skin_mask = canvas.tube(line[skin_line], bare[skin_line]) if skin_line.sum() > 1 and sleeve < 1.97 else np.zeros(canvas.shape, bool)
        cloth_mask = canvas.tube(line[cloth_part], cloth[cloth_part]) if cloth_part.sum() > 1 else np.zeros(canvas.shape, bool)
        if sleeve_cut is not None:
            cloth_mask &= sleeve_cut
        whole = skin_mask | cloth_mask | fist["mask"]
        if side == "n" and near_body.any():
            drop = np.roll(np.roll(whole, int(2.2 * self.z), 0), -int(1.6 * self.z), 1)
            canvas.shadow(drop & ~whole & near_body & ~canvas.head)
        # No line where the sleeve joins the shoulder.
        yy, xx = np.ogrid[:canvas.shape[0], :canvas.shape[1]]
        joint = (xx - s[0]) ** 2 + (yy - s[1]) ** 2 < (cloth[0] * 0.92) ** 2
        canvas.outline(whole, self.line * 1.25, joint if sleeve > 0 else None)
        self.fist(canvas, fist, dark)
        if skin_mask.any():
            canvas.outline(skin_mask, self.line * 0.6, ~fist["mask"])
            light = canvas.light(skin_mask, base * 0.9)
            canvas.paint(skin_mask, r["skin"], tones(light, SKIN_CUTS), dark)
        if cloth_mask.any():
            folds = np.zeros(canvas.shape, np.float32)
            if sleeve > 1.15:
                self.joint_folds(folds, s, e, w, cloth[25])
                along = unit(w - e)
                side_ = np.array([-along[1], along[0]])
                for q, z in ((0.80, 1), (0.64, -1)):
                    if sleeve > 1 + q:
                        c = e + (w - e) * q
                        self.crease(folds, c - side_ * cloth[-1] * z, c + side_ * cloth[-1] * 0.3 * z + along * 5, 5, 2.6)
            along = unit(e - s)
            side_ = np.array([-along[1], along[0]])
            c = s + (e - s) * 0.42
            self.crease(folds, c - side_ * cloth[10] * 0.9, c + side_ * cloth[10] * 0.1 + along * 12, 5, 3.0)
            light = canvas.light(cloth_mask, cloth.mean() * 0.95, folds)
            colours = self.limb_colours(canvas, cloth_mask, looks.top_cloth, r["top"], (s, e, w), (18.0, 16.0), ((side, "upper_arm"), (side, "forearm")),
                                        (np.median(cloth[:26]) / self.z, np.median(cloth[26:]) / self.z))
            if fist["mask"].any() or skin_mask.any():
                canvas.outline(cloth_mask, self.line * 0.9, ~(fist["mask"] | skin_mask))
            canvas.paint(cloth_mask, colours, tones(light, CLOTH_CUTS), dark)
            self.cuff(canvas, line[cloth_part], cloth[cloth_part], cloth_mask, r["top"], dark)

    def cut(self, canvas, line, radii):
        """Everything before the end of a sleeve or trouser leg, so cloth ends straight."""
        end, d = line[-1], unit(line[-1] - line[max(0, len(line) - 5)])
        yy, xx = np.mgrid[:canvas.shape[0], :canvas.shape[1]]
        beyond = (xx - end[0]) * d[0] + (yy - end[1]) * d[1]
        near = (xx - end[0]) ** 2 + (yy - end[1]) ** 2 < (radii[-1] * 1.7) ** 2
        return ~(near & (beyond > 1.0))

    def cuff(self, canvas, line, radii, mask, ramp, dark):
        """A darker band at the end of a sleeve or trouser leg."""
        end, back = line[-1], line[max(0, len(line) - 4)]
        d = unit(end - back)
        s = np.array([-d[1], d[0]])
        c = end - d * 2.0 * self.z
        band = canvas.stroke([c - s * radii[-1] * 1.2, c + d * 2, c + s * radii[-1] * 1.2], self.line * 0.75, taper=False) & mask
        canvas.paint(band, canvas.colour, DEEP)

    def fist_mask(self, canvas, wrist, hand):
        d = unit(hand - wrist)
        up = np.array([d[1], -d[0]])
        if up[1] > 0:
            up = -up
        c = hand - d * 0.4 * self.z
        z = (5.3 if self.looks.woman else 6.0) * self.z
        shape = np.array([(-1.02, 0.62), (-0.35, 0.90), (0.38, 0.92), (0.90, 0.66), (1.02, 0.10), (0.92, -0.52), (0.50, -0.90), (-0.20, -0.92), (-0.80, -0.70), (-1.10, -0.10)])
        put = lambda q: c + np.asarray(q, float)[:, :1] * d * z + np.asarray(q, float)[:, 1:] * up * z
        mask = canvas.fill(spline(put(shape))) | canvas.tube(np.array([wrist, c]), np.array([3.4 * self.z, 4.0 * self.z]))
        return {"mask": mask, "put": put, "z": z}

    def fist(self, canvas, f, dark):
        """A closed hand: four fingers in front, the thumb across them."""
        skin, put, mask = self.r["skin"], f["put"], f["mask"]
        light = canvas.light(mask, f["z"] * 0.80)
        canvas.paint(mask, skin, tones(light, SKIN_CUTS), dark)
        for y in (0.44, 0.0, -0.42):
            canvas.paint(canvas.stroke(put([(0.18, y * 0.92), (0.62, y), (1.00, y * 0.95)]), self.line * 0.75) & mask, skin, DEEP, dark)
        knuckle = canvas.stroke(put([(0.18, 0.80), (0.08, 0.35), (0.12, -0.10)]), self.line * 0.75) & mask
        canvas.paint(knuckle, skin, DEEP, dark)
        thumb = canvas.fill(spline(put([(-0.55, -0.12), (0.00, -0.18), (0.48, -0.30), (0.62, -0.55), (0.42, -0.74), (-0.10, -0.66), (-0.62, -0.58)])))
        canvas.outline(thumb & mask, self.line * 0.5, ~mask)
        canvas.paint(thumb & mask, skin, BASE, dark)

    def leg_shape(self, canvas, p, side):
        looks = self.looks
        h, k, a = (self.place(p[f"{side}_{j}"]) for j in ("hip", "knee", "ankle"))
        t = np.linspace(0, 1, 26)
        rows = lambda m, q: np.interp((q + OVER) / (1 + 2 * OVER), np.linspace(0, 1, len(m)), m) * self.z
        line, _ = self.limb(canvas, (h, k, a), None, 0)
        thigh, shin = looks.widths["thigh"], looks.widths["shin"]
        cloth = np.concatenate([rows(thigh, t) * np.interp(t, [0, 0.3, 1], [1.12, 1.12, 1.0]), rows(shin, t[1:]) * np.interp(t[1:], [0, 0.35, 1], [1.08, 1.10, 1.0])])
        cloth[24:29] = np.maximum(cloth[24:29], max(cloth[20], cloth[32]) * 0.98)
        base = np.clip(np.median(thigh) * 0.92, 6.2, 9.8) * self.z
        if looks.woman:
            cloth = cloth * np.interp(np.linspace(0, 2, len(cloth)), [0, 0.5, 1, 2], [1.02, 0.98, 0.90, 0.88])
            base = base * 0.95
        bare = np.concatenate([base * np.interp(t, [0, 0.3, 0.8, 1], [1.10, 1.10, 0.84, 0.78]), base * np.interp(t[1:], [0, 0.32, 0.75, 1], [0.76, 0.80, 0.54, 0.46])])
        return (h, k, a), line, cloth, bare, np.concatenate([t, 1 + t[1:]])

    def leg(self, canvas, p, side, pelvis=None):
        looks, r = self.looks, self.r
        dark = 0 if side == "n" else 1
        joints, line, cloth, bare, far = self.leg_shape(canvas, p, side)
        h, k, a = joints
        end = min(looks.leg, 1.97 if looks.feet == "SHOES" else 1.90)
        part = far <= end + 1e-6
        cloth_mask = canvas.tube(line[part], cloth[part]) & self.cut(canvas, line[part], cloth[part])
        skin_part = far >= max(0, end - 0.25)
        ankle_bare = looks.feet != "SHOES" or end < 1.9
        skin_mask = canvas.tube(line[skin_part], bare[skin_part]) if skin_part.sum() > 1 and ankle_bare else np.zeros(canvas.shape, bool)
        if pelvis is not None:
            cloth_mask |= pelvis
        foot = self.foot_shape(canvas, self.place(p[f"{side}_ankle"]), self.place(p[f"{side}_toe"]))
        whole = cloth_mask | skin_mask | foot["mask"]
        behind = canvas.colour >= 0
        if side == "n" and behind.any():
            drop = np.roll(np.roll(whole, int(1.5 * self.z), 0), -int(1.8 * self.z), 1)
            canvas.shadow(drop & ~whole & behind)
        canvas.outline(whole, self.line * 1.25)
        if skin_mask.any():
            canvas.paint(skin_mask, r["skin"], tones(canvas.light(skin_mask, np.median(bare) * 0.95), SKIN_CUTS), dark)
        self.foot(canvas, foot, dark)
        folds = np.zeros(canvas.shape, np.float32)
        if end > 1.1:
            bend = self.joint_folds(folds, h, k, a, cloth[25])
            along = unit(a - k)
            side_ = np.array([-along[1], along[0]])
            # Cloth that piles up above the shoe, and long folds in the shin.
            for q, z, deep in ((0.90, 1, 7), (0.76, -1, 6), (0.45, 1, 4)):
                if end > 1 + q * 0.95:
                    c = k + (a - k) * q
                    w = cloth[min(50, 26 + int(q * 24))]
                    self.crease(folds, c - side_ * w * z, c + side_ * w * 0.25 * z + along * 7, deep, 2.8)
        along = unit(k - h)
        side_ = np.array([-along[1], along[0]])
        w = cloth[8]
        self.crease(folds, h + along * 6 + side_ * w * 0.95, h + along * 26 - side_ * w * 0.15, 7, 3.2)
        self.crease(folds, h + along * 2 - side_ * w * 0.95, h + along * 34 - side_ * w * 0.2, 6, 3.2)
        light = canvas.light(cloth_mask, np.median(cloth) * 1.0, folds)
        colours = self.limb_colours(canvas, cloth_mask, looks.bottom_cloth, r["bottom"], joints, (27.0, 26.0), ((side, "thigh"), (side, "shin")),
                                    (np.median(cloth[:26]) / self.z, np.median(cloth[26:]) / self.z))
        canvas.outline(cloth_mask, self.line * 0.9, ~(foot["mask"] | skin_mask))
        canvas.paint(cloth_mask, colours, tones(light, CLOTH_CUTS), dark)
        self.cuff(canvas, line[part], cloth[part], cloth_mask, r["bottom"], dark)

    def foot_shape(self, canvas, ankle, toe):
        d = unit(toe - ankle)
        up = np.array([d[1], -d[0]])
        if up[1] > 0:
            up = -up
        size = max(np.linalg.norm(toe - ankle), 9 * self.z) / self.z
        put = lambda q: ankle + np.asarray(q, float)[:, :1] * d * self.z + np.asarray(q, float)[:, 1:] * up * self.z
        tip = size + 2.7
        if self.looks.feet != "SHOES":
            shape = [(-5.4, -1.8), (-4.9, 1.8), (-3.4, 5.0), (3.4, 5.0), (5.4, 1.8), (tip * 0.66, 0.2), (tip * 0.92, -0.8), (tip, -2.0), (tip * 0.96, -3.0), (-4.6, -3.0)]
        else:
            shape = [(-6.2, -1.6), (-6.0, 2.4), (-4.9, 5.6), (4.2, 5.8), (5.6, 3.4), (tip * 0.62, 1.9), (tip * 0.88, 1.2), (tip + 0.6, -0.6), (tip + 0.7, -2.4), (-6.0, -2.6)]
        sole = [(-6.0, -2.0), (tip * 0.5, -2.2), (tip + 0.9, -2.0), (tip + 0.9, -3.8), (tip * 0.4, -4.0), (-6.2, -4.0)]
        body, bottom = canvas.fill(spline(put(shape), steps=5)), canvas.fill(spline(put(sole), steps=5))
        return {"mask": body | bottom, "body": body, "sole": bottom, "put": put, "tip": tip}

    def foot(self, canvas, f, dark):
        r, put, tip = self.r, f["put"], f["tip"]
        light = canvas.light(f["body"], 4.4 * self.z)
        if self.looks.feet != "SHOES":
            canvas.paint(f["body"], r["skin"], tones(light, SKIN_CUTS), dark)
            # Toes, then the straps from the toe to both sides of the foot.
            for x in (0.80, 0.90):
                canvas.paint(canvas.stroke(put([(tip * x, -0.2), (tip * x - 0.4, -2.4)]), self.line * 0.6) & f["body"], r["skin"], DEEP, dark)
            if self.looks.feet == "BAREFOOT":
                canvas.paint(f["sole"], r["skin"], SHADE, dark)
                return
            strap = canvas.tube(put(np.array([(tip * 0.80, -0.6), (tip * 0.52, 1.0), (tip * 0.26, -1.6)])), np.array([1.0, 1.35, 1.2]) * self.z) & f["mask"]
            canvas.outline(strap, self.line * 0.4, ~f["body"])
            canvas.paint(strap, r["shoe"], BASE, dark)
            canvas.paint(f["sole"], r["shoe"], SHADE, dark)
            top = canvas.stroke(put([(-5.6, -2.4), (tip * 0.5, -2.6), (tip + 0.4, -2.4)]), self.line * 0.9, taper=False) & f["sole"]
            canvas.paint(top, r["shoe"], LIT, dark)
            return
        canvas.paint(f["body"], r["shoe"], tones(light, CLOTH_CUTS), dark)
        cap = canvas.stroke(put([(tip * 0.74, 1.4), (tip * 0.70, -1.0), (tip * 0.76, -2.4)]), self.line * 0.7) & f["body"]
        canvas.paint(cap, r["shoe"], DEEP, dark)
        for x in (0.36, 0.48, 0.60):
            lace = canvas.stroke(put([(tip * x - 0.9, 3.4 - x * 4.2), (tip * x + 1.0, 1.3 - x * 2.2)]), self.line * 0.8) & f["body"]
            canvas.paint(lace, r["shoe"], SHINE if self.looks.shoe[0] < 0.75 else DEEP, dark)
        canvas.paint(canvas.stroke(put([(-5.6, 2.6), (-2.5, 1.4), (-0.6, 3.8)]), self.line * 0.7) & f["body"], r["shoe"], DEEP, dark)
        canvas.outline(f["sole"], self.line * 0.5, ~f["body"])
        canvas.paint(f["sole"], r["sole"], BASE, dark)
        canvas.paint(canvas.stroke(put([(-6.2, -3.8), (tip * 0.4, -3.8), (tip + 0.9, -3.6)]), self.line * 0.9, taper=False) & f["sole"], r["sole"], SHADE, dark)

    def drape(self, canvas, p, hem):
        """The mask of cloth that hangs around both legs."""
        points, ends, legs = [], [], np.zeros(canvas.shape, bool)
        for side in "nf":
            _, line, width, _, far = self.leg_shape(canvas, p, side)
            ends.append(line[int(np.abs(far - hem).argmin())])
            part = far <= max(0.15, hem - 0.30)          # the hem itself stays straight
            legs |= canvas.tube(line[part], width[part] * (1.04 if self.looks.woman or self.looks.skirt else 0.94))
            for q in np.linspace(0, hem, 7):
                i = int(np.abs(far - q).argmin())
                d = unit(line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)])
                s = np.array([-d[1], d[0]]) * width[i] * ((1.0 + 0.42 * q / hem + 0.10 * q) if self.looks.woman or self.looks.skirt else (0.90 + 0.12 * q / hem))
                points += [line[i] + s, line[i] - s]
        hull = cv2.convexHull(np.array(points, np.float32))[:, 0]
        mask = canvas.fill(hull) | legs
        if self.looks.woman or self.looks.skirt:
            mask |= self.pelvis(canvas, p)
        # The hem is one line from leg to leg, not a ball.
        a, b = ends
        d = b - a
        if hem > 0.3 and abs(d[0]) < 6 * self.z and abs(d[1]) < 8 * self.z:
            mask[max(0, int((a[1] + b[1]) / 2 + self.z)):] = False              # legs together
        elif hem > 0.3 and abs(d[1]) < abs(d[0]) * 0.8:
            yy, xx = np.mgrid[:canvas.shape[0], :canvas.shape[1]]
            line = a[1] + d[1] / d[0] * (xx - a[0]) + 0.05 * abs(d[0]) * (1 - ((xx - (a[0] + b[0]) / 2) / max(abs(d[0]), 1)) ** 2)
            mask &= yy < line + 1.5 * self.z
        return mask

    def pelvis(self, canvas, p):
        n, f = self.place(p["n_hip"]), self.place(p["f_hip"])
        middle = (n + f) / 2
        up = unit((self.place(p["n_shoulder"]) + self.place(p["f_shoulder"])) / 2 - middle)
        build = np.clip(np.median(self.looks.widths["thigh"]) / 8.4, 0.85, 1.18)
        return canvas.tube(np.array([n * 0.9 + middle * 0.1, middle + up * 3 * self.z, f * 0.9 + middle * 0.1]), np.array([8.0, 9.0, 7.4]) * self.z * build)

    def skirt(self, canvas, p, hem, ramp, cloth, part):
        """A lungi, sari or skirt."""
        mask = self.drape(canvas, p, hem)
        behind = canvas.colour >= 0
        canvas.shadow(np.roll(mask, int(2 * self.z), 0) & ~mask & behind)
        hips = (self.place(p["n_hip"]) + self.place(p["f_hip"])) / 2
        knees = (self.place(p["n_knee"]) + self.place(p["f_knee"])) / 2
        folds = np.zeros(canvas.shape, np.float32)
        d = unit(knees - hips)
        s = np.array([-d[1], d[0]])
        long = np.linalg.norm(knees - hips) * hem
        for q in (-0.62, -0.22, 0.20, 0.60):
            self.crease(folds, hips + s * q * 7 * self.z + d * long * 0.18, hips + s * q * 13 * self.z + d * long * 1.05, 8, 3.6)
        canvas.outline(mask, self.line * 1.25)
        ys, xs = np.nonzero(mask)
        v = np.stack([xs, ys], axis=1) - hips
        along, across = v @ d / self.z + 33, v @ s / self.z
        self.row = np.clip((v @ d) / max(long, 1), 0, 1)
        colours = np.zeros(canvas.shape, np.int16)
        colours[ys, xs] = self.pattern(canvas, cloth, ramp, along, across, 12.0, part)
        canvas.paint(mask, colours, tones(canvas.light(mask, 11 * self.z, folds), CLOTH_CUTS))

    def torso(self, canvas, p):
        looks, r = self.looks, self.r
        ns, fs, nh, fh = (self.place(p[k]) for k in ("n_shoulder", "f_shoulder", "n_hip", "f_hip"))
        chest, hips = (ns + fs) / 2, (nh + fh) / 2
        spine = hips - chest
        tall = max(np.linalg.norm(spine), 1.0)
        down = spine / tall
        level = np.array([down[1], -down[0]])

        def tilt(a, b, strength):
            size = np.linalg.norm(b - a)
            v = (b - a) / max(size, 1)
            if size < 6 * self.z:
                return level, size / 2
            v = v if v @ level > 0 else -v
            return unit(level * (1 - strength) + v * strength), size / 2
        top_axis, spread = tilt(ns, fs, 0.8)
        low_axis, _ = tilt(nh, fh, 0.6)
        n = len(looks.torso_half)
        ts = np.linspace(FROM, TO, n)
        # The person's own shape on the mannequin's shoulders.
        own = looks.torso_half / max(looks.shoulder, 1)
        build = np.clip(looks.shoulder / 11.6, 0.88, 1.16)
        turned = np.clip(spread / (14.7 * self.z), 0.72, 1.04)
        half = np.interp(ts, [FROM, 0.0, 0.10, 0.34, 0.68, 0.95, 1.1, TO], [0.50, 1.00, 1.08, 1.03, 0.84, 0.86, 0.90, 0.92])
        shape = np.clip(own / np.maximum(np.interp(0.3, ts, own), 0.4), 0.8, 1.25)
        if looks.woman:
            # Narrow shoulders and waist, wider hips.
            half = np.interp(ts, [FROM, 0.0, 0.10, 0.30, 0.62, 0.92, 1.1, TO], [0.46, 0.90, 0.98, 0.94, 0.74, 0.92, 1.00, 1.00])
            shape = shape * 0.6 + 0.4
        half = half * (0.55 + 0.45 * shape) * 16.2 * build * self.z * np.interp(ts, [0, 1], [turned, turned * 0.5 + 0.48])
        if looks.hem > 0.12:
            # Long shirts and coats hang straight down from the chest.
            half = half * (np.interp(ts, [0.4, 0.7, 1.1], [1.0, 1.10, 1.16]) if looks.woman else np.interp(ts, [0.2, 0.45, 0.68, 0.95, 1.1], [1.0, 1.08, 1.24, 1.22, 1.17]))
        hem = 1.10
        rows = np.linspace(0.02, hem, 14)
        axis = lambda t: unit(top_axis * (1 - np.clip(t, 0, 1)) + low_axis * np.clip(t, 0, 1))
        wide = lambda t: np.interp(t, ts, half)
        at = lambda t, s: chest + spine * t + axis(t) * s
        left = [at(t, -wide(t)) for t in rows]
        right = [at(t, wide(t)) for t in rows]
        neck_n, neck_f = at(-0.14, -5.0 * self.z), at(-0.13, 5.0 * self.z)
        shape = [neck_n, at(-0.07, -wide(0.1) * 0.72), *left, at(hem + 0.02, 0), *right[::-1], at(-0.07, wide(0.1) * 0.72), neck_f]
        mask = canvas.fill(smooth_outline(shape))
        long = looks.hem > 0.12
        if long:
            # A kameez, panjabi or coat: the shirt goes on over the legs.
            skirt = self.drape(canvas, p, looks.hem)
            behind = canvas.colour >= 0
            canvas.shadow(np.roll(skirt, int(2 * self.z), 0) & ~skirt & behind)
            mask |= skirt
        # Neck
        head, crown = self.place(p["head"]), self.place(p["crown"])
        up = unit(crown - head)
        chin = head - up * 8.5 * self.z
        neck = canvas.tube(np.array([at(0.06, 0), at(-0.10, 0.5 * self.z), chin + up * 5 * self.z]), np.array([4.8, 4.1, 3.9] if looks.woman else [5.6, 5.0, 4.7]) * self.z)
        canvas.outline(mask | neck, self.line * 1.25)
        canvas.paint(neck, r["skin"], SHADE)

        folds = np.zeros(canvas.shape, np.float32)
        for t0, s0, t1, s1, deep in ((0.24, -0.92, 0.46, -0.25, 7), (0.22, 0.92, 0.42, 0.35, 6), (0.74, -0.95, 0.88, -0.10, 8), (0.90, 0.95, 0.78, 0.25, 7),
                                     (0.97, -0.9, 1.04, -0.05, 6), (0.60, 0.95, 0.66, 0.45, 5)):
            self.crease(folds, at(t0, s0 * wide(t0)), at(t1, s1 * wide(t1)), deep, 3.4)
        if long:
            for q in (-0.7, -0.25, 0.2, 0.65):
                self.crease(folds, at(0.95, q * wide(0.95) * 0.8), at(1.1 + looks.hem * 0.75, q * wide(1.1) * 1.4), 7, 3.6)
        light = canvas.light(mask, 13.5 * self.z, folds)
        ys, xs = np.nonzero(mask)
        v = np.stack([xs, ys], axis=1) - chest
        t = v @ down / tall
        a = level
        across = (v @ a) / self.z
        self.row = 1 - np.abs(1 - np.clip((t - FROM) / (TO - FROM), 0, 2))       # below the hips it goes back up
        colours = np.zeros(canvas.shape, np.int16)
        colours[ys, xs] = self.pattern(canvas, looks.top_cloth, r["top"], t * 33.0, across, 12.0 * build, "torso")
        canvas.outline(mask, self.line * 0.8, ~neck)
        canvas.paint(mask, colours, tones(light, CLOTH_CUTS))
        if looks.bare:
            # No shirt: the chest, the middle line and the belly.
            for side in (-1, 1):
                chest_line = [at(0.40, side * wide(0.4) * 0.10), at(0.455, side * wide(0.4) * 0.42), at(0.40, side * wide(0.4) * 0.80), at(0.28, side * wide(0.3) * 0.94)]
                canvas.paint(canvas.stroke(spline(chest_line, closed=False), self.line * 1.2) & mask, r["top"][0], DEEP)
                canvas.paint(canvas.stroke([at(0.66, side * wide(0.7) * 0.10), at(0.68, side * wide(0.7) * 0.46)], self.line * 0.9) & mask, r["top"][0], SHADE)
                canvas.paint(canvas.stroke([at(0.79, side * wide(0.7) * 0.10), at(0.81, side * wide(0.7) * 0.42)], self.line * 0.9) & mask, r["top"][0], SHADE)
            canvas.paint(canvas.stroke([at(0.20, 0), at(0.50, 0), at(0.92, 0)], self.line * 0.9) & mask, r["top"][0], SHADE)
        else:
            self.neckline(canvas, at, mask, neck, r, wide)
        if long:
            ring = mask & ~cv2.erode(mask.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
            yy = np.mgrid[:canvas.shape[0], :canvas.shape[1]][0]
            canvas.paint(ring & (yy > at(1.2, 0)[1]), canvas.colour, DEEP)
            return
        if looks.bare:
            return
        # The hem of the shirt.
        edge = spline([at(hem - 0.075, -wide(hem)), at(hem - 0.045, 0), at(hem - 0.075, wide(hem))], closed=False)
        canvas.paint(canvas.stroke(edge, self.line * 0.8, taper=False) & mask, canvas.colour, DEEP)

    def neckline(self, canvas, at, mask, neck, r, wide):
        looks = self.looks
        ramp = r["top"][0]
        if looks.collar:
            # A standing collar or hood around the neck, open at the front.
            open_to = np.interp(looks.neckline, [0.5, 1.1, 1.45], [0.10, 0.18, 0.30])
            back = canvas.fill(spline([at(0.05, -8.4 * self.z), at(-0.13, -7.6 * self.z), at(-0.235, -5.4 * self.z), at(-0.16, 0), at(-0.215, 5.6 * self.z), at(-0.11, 7.0 * self.z), at(0.04, 7.4 * self.z), at(0.12, 1.0 * self.z)]))
            canvas.outline(back, self.line * 0.9, None)
            canvas.paint(back, ramp, BASE)
            canvas.paint(back & canvas.fill([at(-0.4, -20 * self.z), at(-0.4, -4 * self.z), at(0.2, -5 * self.z), at(0.2, -20 * self.z)]), ramp, SHADE)
            gap = canvas.fill(spline([at(-0.20, -3.6 * self.z), at(-0.19, 4.4 * self.z), at(open_to * 0.4, 2.6 * self.z), at(open_to, 1.0 * self.z), at(open_to * 0.4, -1.6 * self.z)]))
            canvas.outline(gap, self.line * 0.7, ~back)
            canvas.paint(gap, r["skin"], SHADE)
            canvas.paint(canvas.stroke([at(open_to, 1.0 * self.z), at(open_to + 0.16, 1.0 * self.z)], self.line * 0.8) & mask, ramp, DEEP)
            return
        deep = np.interp(looks.neckline, [0.5, 1.0, 1.45], [0.02, 0.10, 0.30])
        cut = canvas.fill(spline([at(-0.20, -5.2 * self.z), at(-0.20, 5.4 * self.z), at(deep * 0.45, 4.4 * self.z), at(deep, 0.8 * self.z), at(deep * 0.45, -3.4 * self.z)]))
        canvas.outline(cut & mask, self.line * 1.1, ~mask)
        canvas.paint(cut & mask, r["skin"], BASE)
        canvas.paint(cut & mask & canvas.fill([at(-0.5, -20 * self.z), at(-0.5, 20 * self.z), at(deep * 0.25, 20 * self.z), at(deep * 0.25, -20 * self.z)]), r["skin"], SHADE)

    # --- Everything together

    def around(self, pose):
        """The smallest view that holds the whole fighter, hair and shoes included."""
        joints = np.array([v for k, v in pose.items() if k not in ("order", "look")], float)
        low, high = joints.min(axis=0), joints.max(axis=0)
        hair = {"LONG": 17, "PONYTAIL": 20, "SHOULDER": 8, "BUN": 8}.get(self.looks.hair_style, 0)
        left, right = int(low[0] - 17 - hair), int(high[0] + 17 + hair // 2)
        bottom, top = int(low[1] - 14 - hair), int(high[1] + 17 + hair // 3)
        return (left, top, right - left, top - bottom)

    def joints(self, pose):
        """The stance, with a woman's narrower shoulders. Hands and feet stay where the
        hitboxes are."""
        p = {k: np.array(v, float) for k, v in pose.items() if k not in ("order", "look")}
        if self.looks.woman:
            for a, b, strength in (("n_shoulder", "f_shoulder", 0.13), ("n_hip", "f_hip", 0.0)):
                middle = (p[a] + p[b]) / 2
                p[a], p[b] = mix(p[a], middle, strength), mix(p[b], middle, strength)
        return p

    def draw(self, pose, mood="calm", view=None, zoom=ZOOM, only=None):
        looks = self.looks
        self.look_at(view or self.around(pose), zoom)
        canvas = Canvas(int(self.view[2] * zoom), int(self.view[3] * zoom))
        canvas.origin = self.view[:2]
        self.colours(canvas)
        p = self.joints(pose)
        canvas.ground = self.place((0, -3.2))[1]
        order = list(pose.get("order", ["far_leg", "pelvis", "near_leg", "torso", "head", "far_arm", "near_arm"]))
        if looks.hem > 0.12 or looks.skirt:
            # A long shirt or skirt always goes over the legs, also when lying down.
            last = max(order.index(k) for k in ("far_leg", "pelvis", "near_leg"))
            late = [k for k in ("torso", "head") if order.index(k) < last]
            order = [k for k in order[:last + 1] if k not in late] + late + order[last + 1:]
        joined = max(order.index("pelvis"), order.index("near_leg"))
        after_legs = max(order.index(k) for k in ("pelvis", "near_leg", "far_leg"))

        def head():
            base, crown = self.place(p["head"]), self.place(p["crown"])
            up = unit(crown - base)
            draw_head(canvas, looks, self.r, base - up * 10.4 * self.z, up * (1, 1), self.face * self.z, 14 + 25 * pose.get("look", 0.75), mood, self.line)
        for i, step in enumerate(order):
            if only and step not in only:
                continue
            if step == "far_leg":
                self.leg(canvas, p, "f")
            elif i == joined:
                self.leg(canvas, p, "n", self.pelvis(canvas, p))
            elif step == "torso":
                self.torso(canvas, p)
            elif step == "head":
                head()
            elif step == "far_arm":
                self.arm(canvas, p, "f")
            elif step == "near_arm":
                self.arm(canvas, p, "n")
            if i == after_legs:
                if looks.skirt:
                    self.skirt(canvas, p, looks.skirt, self.r["bottom"], looks.bottom_cloth, ("n", "thigh"))
        return canvas


def smooth_outline(points):
    p = np.asarray(points, float)
    q = (np.roll(p, 1, 0) + 4 * p + np.roll(p, -1, 0)) / 6
    return spline(q, steps=5)

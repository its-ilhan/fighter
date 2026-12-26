"""Step 4 of an avatar: the head.

It is the real head from the photo, drawn as an anime character: hair, beard, scarf and the
shape of the face stay. The eyes get bigger, and eyes, brows, mouth and glasses are drawn
again on top, in the place and shape they have on the photo. So it can also shout, smile or
close its eyes, although the photo has only one expression.
"""
import cv2
import numpy as np

from . import anime
from .looks import find_hair
from .pieces import OVAL, smooth, spread

UNIT = 100                   # pixels per width of the face
FINER = 2                    # the drawing is made with twice as many
MIDDLE = 130                 # where the middle of the face is
HANG = 42                    # how far below the chin hair still moves with the head
MOODS = ("calm", "angry", "shout", "hurt", "out", "happy")
LIPS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
EYES = {"r": [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246], "l": [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]}
BROWS = {"r": [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], "l": [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]}


def magnify(place, middle, size, rx, ry):
    """Makes one spot of a picture bigger, softly. place says for every pixel where on the
    photo it comes from."""
    h, w = place[0].shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.clip(1 - np.hypot((xs - middle[0]) / rx, (ys - middle[1]) / ry), 0, 1)
    f = 1 + (1 / size - 1) * k * k * (3 - 2 * k)
    x, y = (middle[0] + (xs - middle[0]) * f).astype(np.float32), (middle[1] + (ys - middle[1]) * f).astype(np.float32)
    return [cv2.remap(v, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for v in place]


def forward(place, points):
    """Where points of the photo are after magnify."""
    q = points.astype(np.float32).copy()
    for _ in range(25):
        now = np.stack([cv2.remap(v, q[:, :1], q[:, 1:], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[:, 0] for v in place], axis=1) * FINER
        q += (points - now) * 0.7
    return q


class Head:
    def __init__(self, photo, light, looks):
        face = photo.face
        left, right = face[234, :2], face[454, :2]
        middle, wide = (left + right) / 2, np.linalg.norm(right - left)
        tilt = np.arctan2(right[1] - left[1], right[0] - left[0])
        hair, info = find_hair(photo, middle, wide, tilt)
        self.points = pts = info["points"]
        self.woman, self.wears = looks.woman, "SHADES" if looks.shades else "GLASSES" if looks.glasses else "NONE"
        self.real_shades = looks.shades                   # then the eyes were never seen
        a, b = looks.glasses_size if looks.glasses else (0.185, 0.150)
        self.lens_size = (max(a, b * 1.18, 0.185), b)     # never higher than wide
        self.mask = self.cut(photo, hair, info)
        self.chin = pts[152]
        self.hair = hair
        # The same crop, twice as fine: that is what gets drawn.
        h, w = hair.shape
        ys, xs = np.mgrid[0:h * FINER, 0:w * FINER].astype(np.float32) / FINER
        place = [xs, ys]
        for spot, size, rx, ry in self.character():
            place = magnify(place, np.asarray(spot) * FINER, size, rx * FINER, ry * FINER)
        self.big = forward(place, pts * FINER)            # where eyes, nose and mouth are now
        c, s = np.cos(tilt), np.sin(tilt)
        gx, gy = (place[0] - MIDDLE) / UNIT, (place[1] - MIDDLE) / UNIT
        x, y = (middle[0] + (gx * c - gy * s) * wide).astype(np.float32), (middle[1] + (gx * s + gy * c) * wide).astype(np.float32)
        crop = np.clip(photo.close(x, y), 0, 255).astype(np.uint8)
        person = cv2.remap(photo.mask.astype(np.float32), x, y, cv2.INTER_LINEAR)
        lit = light.better(crop)
        m = np.clip((person - 0.35) / 0.3, 0, 1)[..., None]
        rows = int(min(h, self.chin[1] + 90)) * FINER     # nothing below the shoulders is needed
        alone = (lit * m + np.array(anime.PAPER) * (1 - m)).astype(np.uint8)[:rows]
        there = np.flatnonzero(self.mask.any(axis=0))
        x0, x1 = max(0, there[0] - 16) * FINER, min(w, there[-1] + 17) * FINER
        drawn = alone.copy()
        drawn[:, x0:x1] = light.colours(anime.draw(alone[:, x0:x1], 0.55), lit[:rows, x0:x1], 0.12)
        good = cv2.erode((person[:rows] > 0.85).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        oval = cv2.resize(self.oval.astype(np.uint8), None, fx=FINER, fy=FINER, interpolation=cv2.INTER_NEAREST)[:rows].astype(bool)
        drawn = spread(drawn, good | oval)
        self.drawn = np.concatenate([drawn, np.repeat(drawn[-1:], h * FINER - rows, axis=0)])
        self.soften_edge()
        cheeks = [self.drawn[int(p[1]) - 5:int(p[1]) + 6, int(p[0]) - 5:int(p[0]) + 6].reshape(-1, 3) for p in self.big[[50, 280, 205, 425]]]
        self.skin = np.median(np.concatenate(cheeks), axis=0).astype(np.float32)
        area = cv2.resize(hair.astype(np.uint8), None, fx=FINER, fy=FINER, interpolation=cv2.INTER_NEAREST).astype(bool) & (self.fine_rows() < self.chin[1] * FINER)
        self.brow = np.minimum(np.percentile(self.drawn[area], 25, axis=0), (62, 66, 84)) if area.sum() > 800 else np.array([40, 38, 46], float)
        lips = self.drawn[self.fill([self.big[LIPS]])]
        self.lips = np.median(lips, axis=0) if len(lips) else self.skin * 0.8
        self.make_faces()

    def make_faces(self):
        """All expressions. Again after a correction by the player."""
        self.blank = self.without_features()
        h, w = self.mask.shape
        self.faces = {mood: cv2.resize(self.express(mood), (w, h), interpolation=cv2.INTER_AREA) for mood in MOODS}
        self.blank = None
        self.turned = {}

    @property
    def glasses(self):
        return self.wears == "GLASSES"

    @property
    def shades(self):
        return self.wears == "SHADES"

    @property
    def hidden(self):
        """The eyes can't be seen on the photo, and the real sunglasses stay."""
        return self.shades and self.real_shades

    def __getstate__(self):
        """What goes to the helper processes: they turn the head themselves."""
        return self.__dict__ | {"turned": {}, "drawn": None}

    def cut(self, photo, hair, info):
        """Which part of the crop is the head."""
        pts, (h, w) = self.points, hair.shape
        ys, xs = np.mgrid[0:h, 0:w]
        person = info["person"] > 0.55
        oval = np.zeros((h, w), np.uint8)
        cv2.fillPoly(oval, [np.round(pts[OVAL]).astype(np.int32)], 1)
        self.oval = oval = cv2.dilate(oval, np.ones((5, 5), np.uint8)).astype(bool)
        lobe = pts[[177, 401], 1].mean()                 # below this height, the neck is next to the face
        mask = person & ((ys < lobe) | oval | hair)
        mask |= oval & (info["person"] > 0.3)
        # A scarf in a colour that wasn't recognised: there is cloth next to the ears, and
        # further down the person is much wider than a jaw and neck can be.
        chin = pts[152, 1]
        raised = any(photo.points[f"{side}_elbow"][1] < photo.points[f"{side}_shoulder"][1] for side in "nf")
        beside = person & ~oval & ~hair & (not raised)            # not an arm beside the head
        for side in (xs < MIDDLE, xs >= MIDDLE):
            if (beside & side & (ys < lobe) & (ys > lobe - 40)).sum() > 14 * 40 and (beside & side & (ys >= lobe) & (ys < chin)).sum() > 14 * (chin - lobe):
                mask |= person & side & (ys >= lobe) & (ys < chin + HANG)
        # Long hair and scarves go on over the shoulders, but there they belong to the body.
        mask &= ys < chin + HANG * np.sqrt(np.clip(1 - ((xs - MIDDLE) / 135) ** 2, 0, 1))
        mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        keep = labels[int(np.clip(pts[4, 1], 0, h - 1)), int(np.clip(pts[4, 0], 0, w - 1))]
        big = [k for k in range(1, count) if k == keep or (stats[k, cv2.CC_STAT_AREA] > 300 and stats[k, cv2.CC_STAT_TOP] < lobe)]
        mask = np.isin(labels, big)
        return cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 2.0) > 0.5

    def character(self):
        """What makes a game character of a face: big eyes, a small nose and mouth. The
        places, how much bigger, and how far around it."""
        p = self.points
        eyes = 1.0 if self.real_shades else 1.44
        return [(p[4], 0.88, 20, 26), (p[13], 0.92, 26, 18), *((p[EYES[side]].mean(axis=0), eyes, 32, 30) for side in "rl")]

    def fine_rows(self):
        return np.arange(self.drawn.shape[0])[:, None]

    def soften_edge(self):
        """Light from behind makes a white edge around the head, as if the hair were white."""
        core = cv2.erode(self.mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
        core = cv2.resize(core, None, fx=FINER, fy=FINER, interpolation=cv2.INTER_NEAREST).astype(bool)
        if core.any():
            near = cv2.GaussianBlur(spread(self.drawn, core), (0, 0), 6).astype(np.float32).max(axis=2) + 1
            now = self.drawn.astype(np.float32).max(axis=2) + 1
            self.drawn = (self.drawn * np.where(core, 1, np.minimum(1, near * 1.08 / now))[..., None]).astype(np.uint8)

    # --- Eyes, brows and mouth, drawn like an anime character's

    def fill(self, shapes):
        m = np.zeros(self.drawn.shape[:2], np.uint8)
        for q in shapes:
            cv2.fillPoly(m, [np.round(np.asarray(q) * 16).astype(np.int32)], 1, cv2.LINE_8, 4)
        return m.astype(bool)

    def lens(self, side, grow=1.0):
        """The edge of one glass of a pair of glasses."""
        e = self.big[EYES[side]].mean(axis=0)
        a, b = self.lens_size[0] * UNIT * FINER * 1.06 * grow, self.lens_size[1] * UNIT * FINER * 1.12 * grow
        g = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        out = -1 if side == "r" else 1
        return np.stack([e[0] + out * 3 + np.sign(np.cos(g)) * np.abs(np.cos(g)) ** 0.75 * a, e[1] + 5 + np.sign(np.sin(g)) * np.abs(np.sin(g)) ** 0.75 * b], axis=1)

    def without_features(self):
        """The face without eyes, brows and mouth, to draw them again for every mood."""
        p, gone = self.big, []
        if not self.hidden:
            for side in "rl":
                e = p[EYES[side]]
                c = e.mean(axis=0)
                gone += [c + (e - c) * (1.22, 1.9) + (0, -2), cv2.convexHull(p[BROWS[side]].astype(np.float32))[:, 0]]
                if self.wears != "NONE":
                    gone.append(self.lens(side, 1.10))
            if self.wears != "NONE":
                gone.append(np.array([p[133] + (-6, -10), p[362] + (6, -10), p[362] + (6, 16), p[133] + (-6, 16)]))
        gone.append(p[LIPS[:11] + LIPS[11:]])
        m = cv2.dilate(self.fill(gone).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
        m &= cv2.erode(self.fill([p[OVAL]]).astype(np.uint8), np.ones((5, 5), np.uint8)) | self.fill(gone[-1:]).astype(np.uint8)
        # Skin of the cheeks and the forehead flows into the hole.
        x, hole = self.drawn.astype(np.float32), m > 0
        known = cv2.erode((~hole).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
        tone = np.linalg.norm(x - self.skin, axis=2)
        known *= (tone < 95)
        total, weight = np.zeros_like(x), np.zeros(x.shape[:2], np.float32)
        for size in (6, 14, 30):
            k = 1 / size ** 2
            total += cv2.GaussianBlur(x * known[..., None], (0, 0), size) * k
            weight += cv2.GaussianBlur(known, (0, 0), size) * k
        soft = total / np.maximum(weight, 1e-6)[..., None]
        soft = np.where(weight[..., None] > 1e-5, soft, self.skin)
        a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.0)[..., None]
        a = np.maximum(a, hole[..., None])
        return x * (1 - a) + soft * a

    def express(self, mood):
        """The face with an expression. Everything is a flat shape with a smooth edge."""
        p, out = self.big, self.blank.copy()
        h, w = out.shape[:2]
        skin, dark = self.skin, self.skin * (0.42, 0.50, 0.62)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

        def shape(points, colour_, by=1.0, inside=None):
            m = np.zeros((h, w), np.uint8)
            cv2.fillPoly(m, [np.round(np.asarray(points) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
            put(m, colour_, by, inside)

        def line(points, thick, colour_, by=1.0, ends=0.35, inside=None):
            """A brush stroke: thinner at its ends."""
            q = np.asarray(points, float)
            t = np.linspace(0, 1, 48)
            along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
            q = np.stack([np.interp(t * along[-1], along, q[:, i]) for i in (0, 1)], axis=1)
            q = np.stack([smooth(q[:, i], 9) for i in (0, 1)], axis=1)
            m = np.zeros((h, w), np.uint8)
            if ends >= 1:
                cv2.polylines(m, [np.round(np.asarray(points) * 16).astype(np.int32)], False, 255, int(round(thick)), cv2.LINE_AA, 4)
                return put(m, colour_, by, inside)
            size = thick / 2 * np.clip(np.sin(np.pi * np.clip(t, 0.02, 0.98)) ** 0.6, ends, 1)
            for (x, y), r in zip(q, size):
                cv2.circle(m, (int(round(x * 16)), int(round(y * 16))), int(round(r * 16)), 255, -1, cv2.LINE_AA, 4)
            put(m, colour_, by, inside)

        def put(m, colour_, by, inside):
            x0, y0, wide, tall = cv2.boundingRect(m)
            at = (slice(y0, y0 + tall), slice(x0, x0 + wide))
            a = m[at].astype(np.float32)[..., None] / 255 * by
            if inside is not None:
                a = a * inside[at]
            out[at] = out[at] * (1 - a) + np.asarray(colour_, np.float32) * a

        if self.glasses:
            for side in "rl":                              # the shine of the glass is behind the eyes, so they stay clear
                ring = self.lens(side)
                c, a, b = ring.mean(axis=0), np.ptp(ring[:, 0]) / 2, np.ptp(ring[:, 1]) / 2
                shape(ring, (250, 246, 240), 0.10)
                shape([c + (-0.62 * a, -0.78 * b), c + (-0.30 * a, -0.78 * b), c + (-0.62 * a, 0.30 * b), c + (-0.80 * a, 0.10 * b)], (255, 252, 246), 0.22)
        if not self.hidden:
            for side in "rl":
                self.eye(side, mood, shape, line, skin, dark)
        self.mouth(mood, shape, line, skin, dark)
        if self.wears != "NONE" and not self.hidden:
            frame = (44, 36, 34)
            for side in "rl":
                ring = self.lens(side)
                if self.shades:
                    c, a, b = ring.mean(axis=0), np.ptp(ring[:, 0]) / 2, np.ptp(ring[:, 1]) / 2
                    shape(ring, (40, 30, 28))
                    shape([c + (-0.60 * a, -0.70 * b), c + (-0.15 * a, -0.70 * b), c + (-0.60 * a, 0.35 * b), c + (-0.80 * a, 0.05 * b)], (122, 104, 96), 0.75)
                line(np.vstack([ring, ring[:2]]), 6.2, frame, ends=1)
                ear, edge = p[234 if side == "r" else 454], ring[ring[:, 0].argmin() if side == "r" else ring[:, 0].argmax()]
                line([edge, (ear[0], edge[1] - 4)], 5.5, frame, ends=1)
            r, l = self.lens("r"), self.lens("l")
            r, l = r[r[:, 0].argmax()], l[l[:, 0].argmin()]
            line([r + (0, -5), (r + l) / 2 + (0, -11), l + (0, -5)], 5.5, frame, ends=1)
        return np.clip(out, 0, 255).astype(np.uint8)

    def eye(self, side, mood, shape, line, skin, dark):
        p, woman = self.big, self.woman
        outer, inner = p[EYES[side][0]], p[EYES[side][8]]
        c, r = (outer + inner) / 2, max(16.0, np.linalg.norm(outer - inner) / 2)
        way = (inner - outer) / max(np.linalg.norm(inner - outer), 1e-6)
        out = -1.0 if side == "r" else 1.0                  # towards the ear, on the picture
        way = way * (1 if way[0] * -out > 0 else -1)
        up = np.array([way[1], -way[0]]) * (1 if -way[0] < 0 else -1)
        if up[1] > 0:
            up = -up
        place = lambda q: c + np.asarray(q, float)[:, :1] * way * r + np.asarray(q, float)[:, 1:] * up * r     # x: to the nose, y: up
        seen = p[EYES[side]]
        opened = np.ptp((seen - c) @ up) / (2 * r)
        opened = np.clip(opened * 1.35, 0.52, 0.78) if woman else np.clip(opened * 1.30, 0.45, 0.60)
        opened *= {"angry": 0.80, "shout": 0.95, "happy": 0.92}.get(mood, 1.0)
        q = np.linspace(-1, 1, 25)
        top = place(np.stack([q, 1.15 * opened * (1 - np.abs(q) ** 2.3) ** 0.75 - 0.06 * q], axis=1))
        low = place(np.stack([q, -0.62 * opened * (1 - np.abs(q) ** 2.6) ** 0.8 - 0.06 * q], axis=1))
        lash = np.array([30, 24, 28], np.float32)
        thick = r * (0.32 if woman else 0.27)
        if mood in ("hurt", "out"):
            bow = -0.30 if mood == "out" else 0.26
            line(place(np.stack([q, bow * (1 - q ** 2) - 0.05], axis=1)), thick * 1.05, lash)
            line(place(np.stack([q * 0.8, 0.62 - 0.12 * q ** 2], axis=1)), r * 0.10, dark, 0.45)
        else:
            shape(np.vstack([top, low[::-1]]), (246, 246, 248))
            m = np.zeros(self.blank.shape[:2], np.uint8)
            cv2.fillPoly(m, [np.round(np.vstack([top, low[::-1]]) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
            white = m.astype(np.float32)[..., None] / 255
            line(top + up * -r * 0.13, r * 0.22, (196, 188, 190), 0.8, inside=white)            # the lid throws a shadow
            g = np.linspace(0, 2 * np.pi, 32, endpoint=False)
            look = c + np.array([0.10 * r, 0]) + up * r * 0.26 * opened                         # looks a little ahead
            rx, ry = r * (0.52 if woman else 0.48), r * max(opened * 1.05, 0.50)
            ring = lambda k, dy=0.0: look + np.stack([np.cos(g) * rx * k, np.sin(g) * ry * k + dy * r], axis=1)
            shape(ring(1.0), (26, 30, 44), inside=white)
            shape(ring(0.66, 0.20), (40, 66, 112), inside=white)
            shape(ring(0.50), (18, 16, 22), inside=white)
            shape(look + np.array([-0.17 * r, -0.30 * ry]) + np.stack([np.cos(g), np.sin(g)], axis=1) * r * 0.17, (255, 255, 255), inside=white)
            line(low[4:-3], r * 0.11, dark, 0.75 if woman else 0.55)
            line(top, thick, lash, ends=0.55)
            if woman:
                line([top[2], place([(-1.22, 0.30)])[0]], thick * 0.75, lash)
            line(top[3:-3] + up * r * 0.30, r * 0.09, dark, 0.45)
        # Brows keep their own shape. The mood moves their ends.
        b = p[BROWS[side]]
        middle = (b[:5] + b[[9, 8, 7, 6, 5]]) / 2                                             # from the outside to the nose
        t = np.linspace(0, 1, 5)[:, None]
        move = {"angry": (-3, 11), "shout": (-6, 14), "hurt": (5, -9), "out": (0, -3), "happy": (-4, -5)}.get(mood, (0, 0))
        middle = middle + np.array([0, 1.0]) * (move[0] * (1 - t) + move[1] * t)
        if self.wears != "NONE":
            # Above the frame, or they can't be seen.
            middle[:, 1] -= max(0.0, middle[:, 1].mean() - (self.lens(side)[:, 1].min() - 7))
        line(middle, 9.5 if woman else 12.5, self.brow, 0.97, ends=0.45)

    def mouth(self, mood, shape, line, skin, dark):
        p, woman = self.big, self.woman
        a, b = p[61], p[291]
        c, half, u = (a + b) / 2, np.linalg.norm(b - a) / 2, UNIT * FINER
        c = np.array([c[0], (c[1] + p[[13, 14], 1].mean()) / 2])
        half = np.clip(half, 0.15 * u, 0.22 * u)
        q = np.linspace(-1, 1, 21)
        ink, deep = np.array([44, 34, 66], np.float32), np.array([44, 30, 96], np.float32)
        red = np.clip(self.lips * 0.4 + np.array([112, 104, 214]) * 0.6, 0, 255) if woman else skin * (0.72, 0.76, 0.90)
        at = lambda x, y: np.stack([c[0] + np.asarray(x) * half, c[1] + np.asarray(y) * u], axis=1)
        if mood in ("calm", "angry"):
            corner = 0.012 if mood == "angry" else -0.012
            y = corner * q ** 2
            if woman:
                shape(np.vstack([at(q * 0.86, y - 0.050 * (1 - np.abs(q)) ** 0.7 + 0.012 * np.exp(-(q / 0.2) ** 2)), at(q[::-1] * 0.86, y[::-1] + 0.062 * (1 - q[::-1] ** 2))]), red)
            else:
                line(at(q[4:-4] * 0.9, y[4:-4] + 0.052), 0.030 * u, red, 0.8)
            line(at(q * 0.94, y), 0.026 * u, ink, ends=0.4)
            return
        # Angry and hurt mouths are wider at the bottom, happy ones at the top.
        tall, wide, bow = {"shout": (0.155, 0.62, 0.0), "hurt": (0.075, 0.74, 0.0), "out": (0.060, 0.50, 0.0), "happy": (0.105, 1.04, 0.045)}[mood]
        top = at(q * wide, -0.020 + bow * (1 - q ** 2) * 0.4 - bow * 0.6)
        if mood in ("shout", "hurt"):
            low = at(q[::-1] * wide * (1.42 if mood == "shout" else 1.32), -0.020 + tall * (0.80 + 0.20 * (1 - q[::-1] ** 2)))
        else:
            low = at(q[::-1] * wide, -0.020 - bow * 0.6 + tall * (1 - np.abs(q[::-1]) ** 2.4))
        edge = np.vstack([top, low])
        if woman:
            line(np.vstack([edge, edge[:2]]), 0.050 * u, red, ends=1)
        shape(edge, deep)
        if mood != "out":
            teeth = 0.62 if mood == "hurt" else 0.30 if mood == "shout" else 0.40
            shape(np.vstack([top[2:-2], at(q[::-1][2:-2] * wide * 0.96, -0.020 + bow * 0.1 + tall * teeth * (1 - np.abs(q[::-1][2:-2]) ** 3))]), (246, 246, 246))
        if mood in ("shout", "happy"):
            shape(at(q * wide * 0.5, tall * 0.62 + tall * 0.24 * np.where(np.arange(21) % 2, 1, 1) * (1 - q ** 2)).tolist() + at(q[::-1] * wide * 0.5, tall * 0.80 - 0.01 * (1 - q[::-1] ** 2)).tolist(), (104, 96, 214))
        line(np.vstack([edge, edge[:2]]), 0.020 * u, ink, ends=1)

    # --- Turning

    def turn(self, mood, yaw):
        """The head seen a little from the side. Every row of the picture is treated as a
        slice of an egg."""
        key = (mood, int(round(yaw / 4)) * 4)
        if key not in self.turned:
            h, w = self.mask.shape
            angle = np.radians(key[1])
            c, s = np.cos(angle), np.sin(angle)
            xs = np.arange(w, dtype=np.float64)
            mx = np.zeros((h, w), np.float32)
            ys_ = np.arange(h)
            deep = 47 * np.interp(ys_, [10, 50, 130, self.chin[1], self.chin[1] + 40, h], [0.55, 0.9, 1.0, 0.80, 0.35, 0.25])
            rows = np.flatnonzero(self.mask.any(axis=1))
            left, right = np.full(h, MIDDLE - 50.0), np.full(h, MIDDLE + 50.0)
            for y in rows:
                line = np.flatnonzero(self.mask[y])
                left[y], right[y] = line[0], line[-1]
            first, last = rows[0], rows[-1]
            left[:first], right[:first], left[last:], right[last:] = left[first], right[first], left[last], right[last]
            k = np.hanning(17)[1:-1]
            left, right = (np.convolve(np.pad(v, 7, mode="edge"), k / k.sum(), "valid") for v in (left, right))
            nose = 9 * np.exp(-((ys_ - self.points[4, 1]) / 9) ** 2)
            for y in range(h):
                a, b = MIDDLE - left[y] + 1, right[y] - MIDDLE + 1
                x = xs - MIDDLE
                q = np.where(x < 0, x / max(a, 1.0), x / max(b, 1.0))
                z = deep[y] * np.sqrt(np.clip(1 - q * q, 0, 1)) + nose[y] * np.exp(-(x / 6) ** 2)
                new = x * c + z * s - 47 * s * 0.55
                good = (x >= -a) & (x <= b)
                top = int(np.argmax(np.where(good, new, -1e9)))
                start = int(np.argmax(good))
                nx = np.maximum.accumulate(new[start:top + 1])
                mx[y] = np.interp(x, nx, xs[start:top + 1], left=-50, right=-50)
            my = np.repeat(ys_[:, None], w, axis=1).astype(np.float32)
            image = cv2.remap(self.faces[mood], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            mask = cv2.remap(self.mask.astype(np.uint8) * 255, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            self.turned[key] = (image, mask)
        return self.turned[key]

    def draw(self, stage, chin, up, size, yaw, mood):
        """Puts the head on the picture with its chin at a place. size is the width of the
        face in pixels."""
        image, mask = self.turn(mood, yaw)
        right = np.array([-up[1], up[0]])
        z = size / UNIT
        m = np.array([[right[0] * z, -up[0] * z, 0], [right[1] * z, -up[1] * z, 0]])
        m[:, 2] = np.asarray(chin) - m[:, :2] @ np.array([MIDDLE + (self.chin[0] - MIDDLE) * 0.5, self.chin[1]])
        h, w = stage.shape
        rgb = cv2.warpAffine(image, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        full = cv2.warpAffine(mask, m, (w, h), flags=cv2.INTER_LINEAR) > 127
        return rgb, full

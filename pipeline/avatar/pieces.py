"""Step 2 of an avatar: cut the person in the photo into pieces that can move.

Every piece is a strip of the photo along a line of bones: an arm from the shoulder to
the wrist, a leg from the hip to the ankle, the body from the chin to the crotch. For each
point of the line we know how far the person goes to both sides. The colours are the real
ones, so whatever somebody wears is in there without having to understand it.
"""
import cv2
import numpy as np

from . import colour

ROWS = 64                    # points along each strip
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21,
        54, 103, 67, 109]


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-6)


def smooth(values, size):
    k = np.hanning(size + 2)[1:-1]
    return np.convolve(np.pad(np.asarray(values, float), size // 2, mode="edge"), k / k.sum(), "valid")


def bend(points, count, soft=5):
    """A line through some joints, a little rounded at each one. Also says how far along
    each point is: 0 is the first joint, 1 the second."""
    p = np.asarray(points, float)
    n = len(p) - 1
    t = np.linspace(0, n, count)
    line = np.stack([np.interp(t, np.arange(n + 1), p[:, i]) for i in (0, 1)], axis=1)
    if n > 1:
        pad = soft // 2
        ends = np.vstack([line[:1] - (line[1] - line[0]) * np.arange(pad, 0, -1)[:, None], line, line[-1:] + (line[-1] - line[-2]) * np.arange(1, pad + 1)[:, None]])
        k = np.hanning(soft + 2)[1:-1]
        line = np.stack([np.convolve(ends[:, i], k / k.sum(), "valid") for i in (0, 1)], axis=1)
    return line, t


def sideways(line):
    """The direction to the right of a line, seen along it, at every point. For a line
    that goes down, that is the left side of the picture."""
    d = np.gradient(line, axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    return np.stack([-d[:, 1], d[:, 0]], axis=1)


class Strip:
    """A piece of the photo along a line: how wide it is on each side (a: right of the
    line, b: left of it), in photo pixels."""

    def __init__(self, line, t, a, b, image="body"):
        self.line, self.t, self.a, self.b, self.image = line, t, np.asarray(a, float), np.asarray(b, float), image
        self.side = sideways(line)


def reach(mask, start, way, limit):
    """How far the person goes from a point in one direction."""
    steps = np.arange(0, max(limit, 1.0), 0.5)
    x, y = start[0] + way[0] * steps, start[1] + way[1] * steps
    xi, yi = np.round(x).astype(int), np.round(y).astype(int)
    ok = (xi >= 0) & (yi >= 0) & (xi < mask.shape[1]) & (yi < mask.shape[0])
    solid = np.zeros(len(steps), bool)
    solid[ok] = mask[yi[ok], xi[ok]]
    gap = np.flatnonzero(~solid)
    return float(steps[gap[0]]) if len(gap) else float(limit)


def spread(image, good):
    """Colours outside of "good" are replaced by the nearest good ones, so an edge never
    shows the wall behind."""
    if good.all() or not good.any():
        return image
    _, labels = cv2.distanceTransformWithLabels((~good).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(good)
    order = np.zeros(labels.max() + 1, int)
    order[labels[ys, xs]] = np.arange(len(ys))
    near = order[labels]
    out = image[ys[near], xs[near]]
    out[good] = image[good]
    return out


def steady(values, size=21, most=1.30):
    """A sudden bump on a leg or arm isn't the person: a bag, or somebody else's hand."""
    v = np.asarray(values, float)
    pad = np.pad(v, size // 2, mode="edge")
    usual = np.median(np.lib.stride_tricks.sliding_window_view(pad, size), axis=1)
    return np.minimum(v, usual * most)


def full_again(values, size=23):
    """Fills short dents in a line of widths."""
    v = np.pad(np.asarray(values, float), size, mode="edge")
    see = np.lib.stride_tricks.sliding_window_view
    high = see(np.pad(v, size // 2, mode="edge"), size).max(axis=1)
    return see(np.pad(high, size // 2, mode="edge"), size).min(axis=1)[size:-size]


def is_skin(bgr, skin):
    a, b = colour.to_lab(bgr), colour.to_lab(skin)
    return (np.hypot(a[..., 1] - b[1], a[..., 2] - b[2]) < 0.045) & (np.abs(a[..., 0] - b[0]) < 0.24)


def behind(image, hole, good, hips):
    """Fills what a hand covers with the cloth above and below it, like in a mirror: so a
    pattern goes on, and a shirt stays a shirt. Also returns which colours are good now."""
    out, now = image.copy(), good & ~hole
    hole = hole | ~good & cv2.dilate(hole.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    h = image.shape[0]
    for x in np.flatnonzero(hole.any(axis=0)):
        rows = np.flatnonzero(np.diff(np.concatenate([[0], hole[:, x].astype(int), [0]])))
        for a, b in zip(rows[::2], rows[1::2]):
            y = np.arange(a, b)
            up, down = 2 * a - 1 - y, 2 * b - y
            can_up = (up >= 0) & good[np.clip(up, 0, h - 1), x] & ~hole[np.clip(up, 0, h - 1), x]
            can_down = (down < h) & good[np.clip(down, 0, h - 1), x] & ~hole[np.clip(down, 0, h - 1), x]
            # Below the hips it can only be trousers, never the shirt above them.
            can_up &= y <= hips
            use_down = np.where(can_up & can_down, y - a > b - y, can_down)
            fine = can_up | can_down
            out[y[fine], x] = image[np.where(use_down, down, up)[fine], x]
            now[y[fine], x] = True
    return out, now


class Pieces:
    def __init__(self, photo, drawn, skin, woman=False):
        self.woman = woman
        p, seen = photo.points, photo.seen
        h, w = self.size = photo.mask.shape
        self.p = p
        mask = photo.mask > 0.55
        solid = photo.mask > 0.90
        solid = cv2.erode(solid.astype(np.uint8), np.ones((7, 7))).astype(bool)
        self.wide = max(10.0, p["f_shoulder"][0] - p["n_shoulder"][0])

        def visible(name):
            x, y = p[name]
            return seen[name] > 0.35 and -5 < x < w + 5 and y < h - 2
        self.visible = visible
        eyes = (p["l_eye"][1] + p["r_eye"][1]) / 2
        hips = (p["n_hip"][1] + p["f_hip"][1]) / 2
        tall = max(p["n_ankle"][1], p["f_ankle"][1]) - eyes if visible("n_ankle") or visible("f_ankle") else (hips - eyes) * 2.0
        self.scale = 85.0 / max(tall, 20.0)               # game pixels per photo pixel

        self.arms = {}
        for side, outer in (("n", 1), ("f", -1)):
            if visible(f"{side}_elbow") and visible(f"{side}_wrist"):
                self.arms[side] = self.arm(mask, side, outer)
        for side, other in (("n", "f"), ("f", "n")):
            if side not in self.arms and other in self.arms:
                self.arms[side] = "mirror"
        # What hangs in front of the clothes: hands on the hips or thighs.
        hands = np.zeros((h, w), np.uint8)
        for side in "nf":
            wrist, tip = p[f"{side}_wrist"], p[f"{side}_index"]
            if seen[f"{side}_wrist"] > 0.3:
                size = max(np.linalg.norm(tip - wrist), self.wide * 0.15)
                end = wrist + unit(tip - wrist) * size * 1.9
                cv2.line(hands, tuple(np.round(wrist).astype(int)), tuple(np.round(end).astype(int)), 1, max(3, int(size * 1.25)))
        front = self.whole_hands(hands, drawn, skin)
        for strip in self.arms.values():
            if isinstance(strip, Strip):
                front |= self.area(strip, strip.t > 0.45, 3)
        self.legs = {}
        for side, outer in (("n", 1), ("f", -1)):
            if visible(f"{side}_knee") and visible(f"{side}_ankle"):
                self.legs[side] = self.leg(mask, mask & ~front, side, outer)
        for side, other in (("n", "f"), ("f", "n")):
            if side not in self.legs and other in self.legs:
                self.legs[side] = "mirror"
        self.torso = self.body(photo, mask)
        self.apron = self.hanging()
        cloth, good = behind(drawn, front, solid, self.hips[1] - self.tall * 0.08)
        whole = spread(cloth, good)
        low = int(np.clip(self.hips[1] + self.tall * 0.15, 0, h - 1))
        if good[low:].any():
            whole[low:] = spread(cloth[low:], good[low:])            # legs only get colours of the legs
        self.images = {"arm": spread(drawn, solid & ~self.beside_bare_arms(drawn, skin)), "body": whole}
        self.photo = photo

    def whole_hands(self, hands, drawn, skin):
        """All of the hands: fingers point anywhere, but they have the colour of skin."""
        near = cv2.dilate(hands, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(self.wide * 0.22) | 1,) * 2)) > 0
        ys, xs = np.nonzero(near)
        like = np.zeros(hands.shape, np.uint8)
        if len(ys):
            like[ys, xs] = is_skin(drawn[ys, xs], skin)
        return (hands > 0) | (cv2.dilate(like, np.ones((7, 7), np.uint8)) > 0)

    def beside_bare_arms(self, drawn, skin):
        """What isn't skin right beside a bare arm: a bit of the shirt or trousers behind it."""
        h, w = drawn.shape[:2]
        wrong = np.zeros((h, w), bool)
        for strip in self.arms.values():
            if not isinstance(strip, Strip):
                continue
            q = np.linspace(-0.45, 0.45, 9)[None, :, None] * np.where(np.linspace(-1, 1, 9)[None, :, None] > 0, strip.a[:, None, None], strip.b[:, None, None])
            at = np.round(strip.line[:, None] + strip.side[:, None] * q).astype(int)
            bare = is_skin(drawn[np.clip(at[..., 1], 0, h - 1), np.clip(at[..., 0], 0, w - 1)], skin).mean(axis=1) > 0.6
            wrong |= self.area(strip, bare, 2)
        ys, xs = np.nonzero(wrong)
        if len(ys):
            wrong[ys, xs] = ~is_skin(drawn[ys, xs], skin)
        return cv2.dilate(wrong.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0

    def area(self, strip, rows, more):
        """Where some rows of a strip are on the photo."""
        m = np.zeros(self.size, np.uint8)
        for i in range(len(rows) - 1):
            if rows[i] and rows[i + 1]:
                quad = [strip.line[k] + strip.side[k] * r for k, r in ((i, strip.a[i] + more), (i + 1, strip.a[i + 1] + more), (i + 1, -strip.b[i + 1] - more), (i, -strip.b[i] - more))]
                cv2.fillPoly(m, [np.round(quad).astype(np.int32)], 1)
        return m > 0

    def widths(self, mask, line, side, t, limit_a, limit_b):
        """How far the person goes to both sides of a line."""
        a = np.array([reach(mask, c, s, l) for c, s, l in zip(line, side, np.broadcast_to(limit_a, len(line)))])
        b = np.array([reach(mask, c, -s, l) for c, s, l in zip(line, side, np.broadcast_to(limit_b, len(line)))])
        return a, b

    def arm(self, mask, side, outer):
        p = self.p
        line, t = bend([p[f"{side}_{j}"] for j in ("shoulder", "elbow", "wrist")], ROWS, 9)
        way = sideways(line)
        big = self.wide * np.interp(t, [0, 1, 2], [0.42, 0.36, 0.30])
        a, b = self.widths(mask, line, way, t, big, big)
        out, inn = (a, b) if outer > 0 else (b, a)
        # Against the body there is no gap to see: then the inside is like the outside.
        inn = np.minimum(inn, np.maximum(out * 1.15, self.wide * 0.13))
        out, inn = smooth(steady(out), 7), smooth(steady(inn), 7)
        return Strip(line, t, *((out, inn) if outer > 0 else (inn, out)), "arm")

    def leg(self, mask, alone, side, outer):
        p = self.p
        joints = [p[f"{side}_{j}"].astype(float) for j in ("hip", "knee", "ankle")]
        other = "f" if side == "n" else "n"
        line, t = bend(joints, ROWS, 9)
        way = sideways(line)
        second, _ = bend([p[f"{other}_{j}"] for j in ("hip", "knee", "ankle")], ROWS, 9)
        middle = np.array([abs(x - np.interp(y, second[:, 1], second[:, 0])) / 2 for x, y in line])
        big = self.wide * np.interp(t, [0, 1, 2], [0.62, 0.52, 0.50])
        limits = big if outer > 0 else np.minimum(big, middle), big if outer < 0 else np.minimum(big, middle)
        a, b = self.widths(mask, line, way, t, *limits)
        # A hand beside the leg isn't the leg. One in front of it leaves a dent, which is filled.
        without = [full_again(v) for v in self.widths(alone, line, way, t, *limits)]
        a, b = np.minimum(a, without[0]), np.minimum(b, without[1])
        return Strip(line, t, smooth(steady(a), 7), smooth(steady(b), 7), "body")

    def hanging(self):
        """The outer edges of both legs together, from the hips (0) over the knees (1) to the
        ankles (2): where long shirts, coats, skirts and lungis hang."""
        if not all(isinstance(self.legs.get(s), Strip) for s in "nf"):
            return None
        n, f = self.legs["n"], self.legs["f"]
        return n.t, n.line + n.side * n.a[:, None] * 0.95, f.line - f.side * f.b[:, None] * 0.95

    def body(self, photo, mask):
        """From the chin to the crotch. The arms are left out."""
        p, wide = self.p, self.wide
        chest, hips = (p["n_shoulder"] + p["f_shoulder"]) / 2, (p["n_hip"] + p["f_hip"]) / 2
        tall = max(10.0, np.linalg.norm(hips - chest))
        chin = photo.face[152, :2]
        up = np.clip((chest[1] - chin[1]) / tall, 0.08, 0.55)
        ts = np.linspace(-up, 1.42, ROWS + 16)
        line = np.where(ts[:, None] < 0, chest + (chest - chin) * (ts[:, None] / up), chest + (hips - chest) * ts[:, None])
        side = np.repeat(sideways(np.array([chest, (chest + hips) / 2, hips]))[1:2], len(ts), axis=0)
        a, b = self.widths(mask, line, side, ts, wide, wide)
        shoulders = {}
        for name, values, hand in (("n", a, 1), ("f", b, -1)):
            # Everything beyond the inner side of the arm is the arm.
            limit = np.full(len(ts), wide * 0.78)
            joint = p[f"{name}_shoulder"]
            reach_ = abs((joint - chest) @ side[0])
            limit = np.where(ts < 0.22, np.minimum(limit, reach_ + wide * 0.06), limit)
            limit = np.minimum(limit, np.interp(ts, [-up, -up * 0.55, -0.02], [wide * 0.30, wide * 0.46, wide * 0.9]))
            arm = self.arms.get(name)
            if isinstance(arm, Strip):
                inner = arm.line - arm.side * arm.b[:, None] if hand > 0 else arm.line + arm.side * arm.a[:, None]
                # Both edges as heights and distances from the middle line.
                rows, far = inner[:, 1], (inner - chest) @ side[0] * hand
                order = np.argsort(rows)
                bound = np.interp(line[:, 1], rows[order], far[order], left=np.nan, right=np.nan)
                use = ~np.isnan(bound) & (ts > 0.22)
                limit[use] = np.minimum(limit[use], np.maximum(bound[use], wide * 0.30))
            values[:] = np.minimum(values, limit)
            shoulders[name] = reach_
        strip = Strip(line, ts, smooth(a, 7), smooth(b, 7), "body")
        strip.side = side
        self.chest, self.hips, self.tall, self.shoulders = chest, hips, tall, shoulders
        return strip

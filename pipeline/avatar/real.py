"""Step 4 of an avatar: bend the pieces of the photo into any of the game's stances.

The stances are the joints of the mannequin, so fists and feet land exactly where the
hitboxes are. x goes forward, y up, in game pixels.
"""
import cv2
import numpy as np

from . import anime, colour
from .face import Head
from .looks import sample
from .pieces import Pieces, Strip, bend, sideways, smooth, unit
from .stage import Stage

WIDTH, HEIGHT, GROUND, ZOOM = 176, 152, 140, 6
FACE = 17.0                  # width of the face, in game pixels
BROAD = 1.24                 # people are drawn a little broader than they are, like the mannequin
LINE = 3.6                   # thickness of the pen, in canvas pixels
FAR = 0.70                   # how light the arm and leg behind the body are
TURN = 22                    # degrees the body is turned to the side
COLUMNS = np.linspace(-1, 1, 9)


def mix(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


class Person:
    """Everything that is kept of the photo: the pieces, the head and a few colours."""

    def __init__(self, photo, looks):
        self.woman = looks.woman
        light = anime.Light(photo)
        pieces = Pieces(photo, anime.body(photo, light), light.one(photo.skin), looks.woman)
        self.images = pieces.images
        self.arms, self.legs, self.torso = pieces.arms, pieces.legs, pieces.torso
        self.scale, self.wide, self.up = pieces.scale, pieces.wide, -pieces.torso.t[0]
        self.shoulder = np.mean(list(pieces.shoulders.values()))
        self.head = Head(photo, light, looks)
        self.skin = self.head.skin
        self.feet, self.shoe = self.measure_feet(photo, pieces, light)
        self.apron = pieces.apron
        # How far cloth hangs down over the legs: 1 is the knees, 2 the ankles.
        self.hem = looks.hem if looks.hem > 0.12 else 0.0
        self.skirt = looks.skirt
        self.belt = waist(pieces)
        self.legs_kind = looks.legs
        self.seen_as = {"legs": self.legs_kind, "hem": self.hem, "skirt": self.skirt}
        self.light = 0
        self.palette = None
        self.guessed = [part for part, there in (("ARMS", self.arms), ("LEGS", self.legs)) if not there]
        self.trim()

    @property
    def waist(self):
        """Where the shirt ends. A long one goes on over the legs."""
        return 1.04 if self.hem else self.belt

    def trim(self):
        """Forgets the empty part of the photo around the person."""
        strips = [s for s in [self.torso, *self.arms.values(), *self.legs.values()] if isinstance(s, Strip)]
        reach = np.concatenate([np.concatenate([s.line + s.side * s.a[:, None], s.line - s.side * s.b[:, None]]) for s in strips])
        h, w = self.images["body"].shape[:2]
        x0, y0 = np.clip(np.floor(reach.min(axis=0)).astype(int) - 12, 0, (w - 2, h - 2))
        x1, y1 = np.clip(np.ceil(reach.max(axis=0)).astype(int) + 12, (x0 + 2, y0 + 2), (w, h))
        self.images = {k: v[y0:y1, x0:x1].copy() for k, v in self.images.items()}
        for s in strips:
            s.line = s.line - (x0, y0)
        if self.apron is not None:
            t, left, right = self.apron
            self.apron = t, left - (x0, y0), right - (x0, y0)

    def measure_feet(self, photo, pieces, light):
        """SHOES, SANDALS or BAREFOOT, and their colour."""
        lab, bgr = [], []
        natural = colour.to_lab(photo.natural)
        for side in "nf":
            ankle, toe = photo.points[f"{side}_ankle"], photo.points[f"{side}_toe"]
            if not pieces.visible(f"{side}_ankle") or toe[1] > photo.mask.shape[0] + 6:
                continue
            size = max(8.0, np.linalg.norm(toe - ankle))
            gx, gy = np.meshgrid(np.linspace(-0.55, 0.55, 26), np.linspace(0.42, 1.30, 26))
            x, y = ankle[0] + (toe[0] - ankle[0]) * gy + gx * size, ankle[1] + (toe[1] - ankle[1]) * gy
            good = sample(photo.solid, x, y) > 0.8
            lab.append(sample(natural, x, y)[good])
            bgr.append(sample(photo.natural, x, y)[good])
        lab, bgr = (np.concatenate(v) if v else np.zeros((0, 3)) for v in (lab, bgr))
        if len(lab) < 60:
            return "SHOES", np.array([238, 238, 240], np.float32)
        skin = light.skin
        turn = np.angle(np.exp(1j * (np.arctan2(lab[:, 2], lab[:, 1]) - np.arctan2(skin[2], skin[1]))))
        strong = np.hypot(lab[:, 1], lab[:, 2]) / max(np.hypot(skin[1], skin[2]), 0.045)
        # Feet are redder than the face. What is yellower is a tan shoe.
        bare = (turn > -0.80) & (turn < 0.12) & (strong > 0.42) & (strong < 1.55) & (lab[:, 0] > skin[0] - 0.32)
        self.debug_bare = float(bare.mean())
        kind = "BAREFOOT" if bare.mean() > 0.86 else "SANDALS" if bare.mean() > 0.24 else "SHOES"
        rest = ~bare if (~bare).sum() > 40 else np.ones(len(bare), bool)
        cv2.setRNGSeed(1)
        _, labels, centres = cv2.kmeans(lab[rest].astype(np.float32), min(3, int(rest.sum())), None, (3, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS)
        share = np.bincount(labels[:, 0], minlength=len(centres)) / len(labels)
        best = (share * (0.35 + np.hypot(centres[:, 1], centres[:, 2]) * (6 if kind != "SHOES" else 2))).argmax()
        return kind, light.one(np.median(bgr[rest][labels[:, 0] == best], axis=0))


def waist(pieces):
    """Where the shirt ends and the trousers start: 0 is the shoulders, 1 the hips. Colours
    of the chest and of the thighs are compared row by row."""
    torso, legs = pieces.torso, [s for s in pieces.legs.values() if isinstance(s, Strip)]
    if not legs:
        return 1.10
    lab = colour.to_lab(cv2.GaussianBlur(pieces.images["body"], (0, 0), 1.2))
    h, w = lab.shape[:2]

    def row(strip, i, inner=0.7):
        s = np.linspace(-strip.b[i] * inner, strip.a[i] * inner, 25)
        q = np.round(strip.line[i] + strip.side[i] * s[:, None]).astype(int)
        return lab[np.clip(q[:, 1], 0, h - 1), np.clip(q[:, 0], 0, w - 1)]
    top = np.concatenate([row(torso, i) for i in np.flatnonzero((torso.t > 0.15) & (torso.t < 0.55))])
    low = np.concatenate([row(s, i) for s in legs for i in np.flatnonzero((s.t > 0.40) & (s.t < 0.85))])
    grid = np.array([0.07, 0.028, 0.028])

    def counts(x):
        table = {}
        for k in map(tuple, np.round(x / grid).astype(int)):
            table[k] = table.get(k, 0) + 1 / len(x)
        return table
    a, b = counts(top), counts(low)

    def like(table, x):
        out = np.zeros(len(x))
        base = np.round(x / grid).astype(int)
        for d in ((0, 0, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            out += np.array([table.get(tuple(k), 0) for k in base + d]) * (1.0 if d == (0, 0, 0) else 0.5)
        return out + 0.004
    rows = np.flatnonzero(torso.t > 0.45)
    score = np.array([np.mean(np.log(like(a, row(torso, i))) - np.log(like(b, row(torso, i)))) for i in rows])
    if np.mean(np.log(like(a, top)) - np.log(like(b, top))) < 0.35:
        return 1.10                               # the same cloth above and below
    total = np.concatenate([[0], np.cumsum(score)])
    return float(np.clip(torso.t[rows[min(int(total.argmax()), len(rows) - 1)]], 0.55, 1.42))


class Puppet:
    def __init__(self, person):
        self.person = person
        self.look_at((-WIDTH // 2, GROUND, WIDTH, HEIGHT), ZOOM)

    def look_at(self, view, zoom):
        self.view, self.z = view, zoom
        self.line = LINE * (zoom / ZOOM) ** 0.75

    def place(self, p):
        """From game pixels to canvas pixels."""
        return np.array([(p[0] - self.view[0]) * self.z, (self.view[1] - p[1]) * self.z])

    # --- Pieces

    def limb(self, stage, strip, other, joints, grow, thin, thick, start=0.0, below=0.0):
        """An arm or leg: the strip of the photo along three new joints."""
        mirror = strip == "mirror"
        strip = other if mirror else strip
        k = self.person.scale * self.z * grow
        line, t = bend(joints, len(strip.line), 9)
        side = sideways(line)
        a, b = (strip.b, strip.a) if mirror else (strip.a, strip.b)
        keep = t >= start
        line, side, t = line[keep], side[keep], t[keep]
        turned = -1 if mirror else 1
        sa, sb, s_line, s_side = strip.a[keep], strip.b[keep], strip.line[keep], strip.side[keep]
        if below:
            # The trousers as they are where the shirt has ended.
            u = np.where(t < below, np.minimum(2 * below - t, 1.9), t)
            sa, sb = np.interp(u, t, sa), np.interp(u, t, sb)
            s_line, s_side = (np.stack([np.interp(u, t, v[:, i]) for i in (0, 1)], axis=1) for v in (s_line, s_side))
        a, b = a[keep] * k, b[keep] * k
        # Nobody is thinner than a bone or thicker than a barrel, whatever the photo shows.
        low, high = np.interp(t, [0, 1, 2], thin) * self.z, np.interp(t, [0, 1, 2], thick) * self.z
        fit = np.clip(a + b, low, high) / np.maximum(a + b, 1e-3)
        a, b = a * fit, b * fit

        def across(centre, way, right, left, columns):
            return centre[:, None] + way[:, None] * np.where(columns >= 0, columns * right[:, None], columns * left[:, None])[..., None]
        dst = across(line, side, a, b, COLUMNS)
        src = across(s_line, s_side, sa * 0.95, sb * 0.95, COLUMNS * turned)
        if not start:
            # A round end at the shoulder or hip. It shows the arm or leg itself, mirrored:
            # beyond the joint the photo can show hair, a bag or the other leg.
            q = np.radians([82, 62, 42, 22])
            for d_line, d_side, r1, r2, out, columns, inner in ((line, side, a, b, "dst", COLUMNS, 1.0), (s_line, s_side, sa * 0.95, sb * 0.95, "src", COLUMNS * turned, 1.0)):
                back = unit(d_line[3] - d_line[0]) * (-1 if out == "dst" else 1)
                size = (r1[0] + r2[0]) / 2 * (0.86 if strip.image == "arm" else 1)
                cap = np.stack([(d_line[0] + back * size * np.sin(g))[None] + d_side[0][None] * (np.where(columns >= 0, columns * r1[0], columns * r2[0]) * np.cos(g))[:, None] for g in q])
                if out == "dst":
                    dst = np.concatenate([cap, dst])
                else:
                    src = np.concatenate([cap, src])
        rgb, mask = stage.piece(self.person.images[strip.image], dst, src)
        return rgb, mask, line, a, b

    def arm(self, stage, p, side):
        person = self.person
        shoulder, elbow, wrist, hand = (self.place(p[f"{side}_{j}"]) for j in ("shoulder", "elbow", "wrist", "hand"))
        fist = self.fist_mask(stage, wrist, hand)
        other = person.arms.get("f" if side == "n" else "n")
        strip = person.arms.get(side)
        light = 1.0 if side == "n" else FAR + 0.08
        if strip is None:
            full = stage.tube([shoulder, elbow, wrist], np.array([5.5, 5.0, 3.8]) * self.z)
            rgb = np.broadcast_to(person.skin, (*stage.shape, 3)).copy()
            whole = full | fist["mask"]
        else:
            rgb, full, line, a, b = self.limb(stage, strip, other, (shoulder, elbow, wrist), BROAD, (8.4, 7.4, 6.0), (17, 15, 13))
            whole = full | fist["mask"]
            # The sleeve flows over into the shirt, without a lump on the shoulder.
            both = full & stage.body & ~stage.head
            if both.any():
                own = stage.along(shoulder, elbow, 0.5 * self.z, 8.5 * self.z)
                rgb[both] = (rgb * own + stage.rgb * (1 - own))[both]
        near_body = stage.solid.copy()
        if side == "n":
            drop = np.roll(np.roll(whole, int(2.0 * self.z), 0), -int(1.4 * self.z), 1)
            stage.shade(drop & ~whole & near_body & ~stage.head, 0.62)
        yy, xx = np.ogrid[:stage.shape[0], :stage.shape[1]]
        joint = (xx - shoulder[0]) ** 2 + (yy - shoulder[1]) ** 2 < (7.0 * self.z) ** 2
        stage.outline(whole, self.line * 1.15, joint & near_body)
        self.fist(stage, fist, light)
        stage.outline(full, self.line * 0.55, ~fist["mask"])
        lit = stage.round_light(full, 5.2 * self.z) * light
        if strip is not None and both.any():
            lit[both] = (1 + (lit - 1) * own[..., 0])[both]
        stage.paint(full, rgb, lit)

    def fist_mask(self, stage, wrist, hand):
        d = unit(hand - wrist)
        up = np.array([d[1], -d[0]])
        if up[1] > 0:
            up = -up
        c = hand - d * 0.4 * self.z
        z = (4.7 if self.person.woman else 5.3) * self.z
        shape = np.array([(-1.02, 0.62), (-0.35, 0.90), (0.38, 0.92), (0.90, 0.66), (1.02, 0.10), (0.92, -0.52), (0.50, -0.90), (-0.20, -0.92), (-0.80, -0.70), (-1.10, -0.10)])
        put = lambda q: c + np.asarray(q, float)[:, :1] * d * z + np.asarray(q, float)[:, 1:] * up * z
        mask = stage.fill(spline(put(shape))) | stage.tube([wrist, c], np.array([3.0, 3.5]) * self.z)
        for y in (0.62, 0.21, -0.20, -0.60):                          # the knuckles
            mask |= stage.tube(put([(0.55, y), (0.80 - 0.10 * abs(y), y)]), np.array([0.26, 0.26]) * z)
        return {"mask": mask, "put": put, "z": z, "c": c, "d": d, "up": up}

    def fist(self, stage, f, light):
        """A closed hand in the person's own skin colour. Photos show open hands."""
        put, mask, skin = f["put"], f["mask"], self.person.skin
        shadow = np.array([0.36, 0.44, 0.58], np.float32)           # skin gets redder in the shade
        shape = stage.round_light(mask, f["z"] * 0.8, 0.30, 0.16)
        # Four fingers next to each other, each one round, then the thumb across them.
        ys, xs = np.nonzero(mask)
        q = np.stack([xs, ys], axis=1) - f["c"]
        x, y = q @ f["d"] / f["z"], q @ f["up"] / f["z"]
        finger = np.abs(((y + 0.81) / 0.41) % 1 - 0.5) * 2
        front = np.clip((x - 0.02) / 0.10, 0, 1)
        deep = front * np.clip((finger - 0.66) / 0.22, 0, 1) * 0.95
        deep = np.maximum(deep, 0.85 * (np.abs(x - 0.06 - 0.05 * y) < 0.055) * (y > -0.28) * (y < 0.72))
        deep = np.maximum(deep, 0.55 * (np.abs(x - 0.50) < 0.05) * (finger < 0.66) * (y > -0.28))       # the first joint of each finger
        lit = 0.12 * front * np.exp(-((x - 0.30) / 0.14) ** 2) * (1 - finger)
        across = (y + 0.50) / 0.24 - 0.12 * np.sin(x * 2.2)
        thumb = (np.abs(across) < 1) & (x > -0.62) & (x < 0.60 + 0.12 * np.sqrt(np.clip(1 - across ** 2, 0, 1)))
        rim = (np.abs(across) < 1.42) & (x > -0.55) & (x < 0.78) & ~thumb & (y > -0.60)
        deep = np.where(thumb, 0.18 * np.clip(-across, 0, 1), np.where(rim, 0.95, deep))
        rgb = np.zeros((*stage.shape, 3), np.float32)
        rgb[ys, xs] = skin * (1 - deep[:, None] * (1 - shadow)) * (1 + lit[:, None])
        stage.paint(mask, rgb, shape * light)

    def leg(self, stage, p, side, pelvis=None):
        person = self.person
        joints = [self.place(p[f"{side}_{j}"]) for j in ("hip", "knee", "ankle")]
        foot = self.foot_shape(stage, joints[2], self.place(p[f"{side}_toe"]))
        strip = person.legs.get(side)
        other = person.legs.get("f" if side == "n" else "n")
        light = 1.0 if side == "n" else FAR
        if strip is None:
            full = stage.tube(joints, np.array([8.5, 7.0, 5.0]) * self.z)
            rgb = np.full((*stage.shape, 3), (70, 52, 44), np.float32)
        else:
            hidden = person.skirt or person.hem           # what is under the cloth can't be seen
            rgb, full, line, a, b = self.limb(stage, strip, other, joints, BROAD * 1.02, (12.5, 9.5, 7.0), (20, 20, 26), min(0.4, hidden * 0.5) if hidden > 0.3 else 0.0,
                                              min(person.hem + 0.10, 1.75) if person.hem else 0.30)       # not the hands and the shirt at the hips
            if hidden > 0.6:
                pelvis = None
        light_map = stage.round_light(full, 7.0 * self.z)
        if pelvis is not None:
            extra = pelvis[1] & ~full
            rgb[extra] = pelvis[0][extra]
            both = pelvis[1] & full
            if both.any():
                own = stage.along(joints[0], joints[1], -1.0 * self.z, 9.0 * self.z)
                rgb[both] = (rgb * own + pelvis[0] * (1 - own))[both]
                light_map = 1 + (light_map - 1) * np.where(both, own[..., 0], 1)
            full = full | pelvis[1]
        whole = full | foot["mask"]
        behind = stage.solid.copy()
        if side == "n":
            drop = np.roll(np.roll(whole, int(1.5 * self.z), 0), -int(1.8 * self.z), 1)
            stage.shade(drop & ~whole & behind, 0.68)
        stage.outline(whole, self.line * 1.15)
        self.foot(stage, foot, light)
        stage.outline(full, self.line * 0.5, ~foot["mask"])
        stage.paint(full, rgb, light_map * light)

    def foot_shape(self, stage, ankle, toe):
        d = unit(toe - ankle)
        up = np.array([d[1], -d[0]])
        if up[1] > 0:
            up = -up
        size = max(np.linalg.norm(toe - ankle), 9 * self.z) / self.z
        put = lambda q: ankle + np.asarray(q, float)[:, :1] * d * self.z + np.asarray(q, float)[:, 1:] * up * self.z
        tip = size + 2.7
        if self.person.feet != "SHOES":
            shape = [(-5.0, -1.8), (-4.5, 1.8), (-3.4, 5.0), (3.2, 5.0), (5.4, 1.8), (tip * 0.66, 0.2), (tip * 0.92, -0.8), (tip, -2.0), (tip * 0.96, -3.0), (-4.6, -3.0)]
        else:
            shape = [(-6.2, -1.6), (-6.0, 2.4), (-4.9, 5.6), (4.2, 5.8), (5.6, 3.4), (tip * 0.62, 1.9), (tip * 0.88, 1.2), (tip + 0.6, -0.6), (tip + 0.7, -2.4), (-6.0, -2.6)]
        sole = [(-6.0, -2.0), (tip * 0.5, -2.2), (tip + 0.9, -2.0), (tip + 0.9, -3.8), (tip * 0.4, -4.0), (-6.2, -4.0)]
        body, bottom = stage.fill(spline(put(shape), steps=5)), stage.fill(spline(put(sole), steps=5))
        if self.person.feet == "BAREFOOT":
            bottom &= body
        return {"mask": body | bottom, "body": body, "sole": bottom, "put": put, "tip": tip}

    def foot(self, stage, f, light):
        put, tip, person = f["put"], f["tip"], self.person
        shine = stage.round_light(f["body"], 4.4 * self.z, 0.42, 0.14) * light
        shoe, skin = person.shoe, person.skin
        if person.feet != "SHOES":
            stage.paint(f["body"], skin, shine)
            for x in (0.80, 0.90):
                stage.paint(stage.stroke(put([(tip * x, -0.2), (tip * x - 0.4, -2.4)]), self.line * 0.55) & f["body"], skin * 0.5 * light)
            if person.feet == "BAREFOOT":
                return
            strap = stage.tube(put(np.array([(tip * 0.80, -0.6), (tip * 0.52, 1.0), (tip * 0.26, -1.6)])), np.array([0.7, 0.95, 0.85]) * self.z) & f["mask"]
            stage.outline(strap, self.line * 0.3, ~f["body"])
            stage.paint(strap, shoe * light)
            stage.paint(f["sole"], shoe * 0.72 * light)
            stage.paint(stage.stroke(put([(-5.6, -2.4), (tip * 0.5, -2.6), (tip + 0.4, -2.4)]), self.line * 0.9) & f["sole"], np.minimum(shoe * 1.12, 255) * light)
            return
        light_shoe = shoe.mean() > 185
        stage.paint(f["body"], shoe, shine)
        line = shoe * 0.45 if shoe.mean() > 60 else shoe * 0.4 + 60
        stage.paint(stage.stroke(put([(tip * 0.74, 1.4), (tip * 0.70, -1.0), (tip * 0.76, -2.4)]), self.line * 0.6) & f["body"], line * light)
        lace = np.minimum(shoe * 0.35 + 150, 245) if not light_shoe else shoe * 0.62
        for x in (0.36, 0.48, 0.60):
            stage.paint(stage.stroke(put([(tip * x - 0.9, 3.4 - x * 4.2), (tip * x + 1.0, 1.3 - x * 2.2)]), self.line * 0.7) & f["body"], lace * light)
        sole = shoe * 0.70 if light_shoe else (np.array([225, 228, 230], np.float32) if shoe.mean() > 75 else shoe * 0.6 + 26)
        stage.outline(f["sole"], self.line * 0.4, ~f["body"])
        stage.paint(f["sole"], sole * light)

    # --- Body

    def frame(self, p):
        """The middle line of the body in this stance, and its directions."""
        ns, fs, nh, fh = (self.place(p[k]) for k in ("n_shoulder", "f_shoulder", "n_hip", "f_hip"))
        chest, hips = (ns + fs) / 2, (nh + fh) / 2
        down = unit(hips - chest)
        level = np.array([down[1], -down[0]])

        def tilt(a, b, strength):
            size = np.linalg.norm(b - a)
            if size < 6 * self.z:
                return level, size / 2
            v = (b - a) / size
            v = v if v @ level > 0 else -v
            return unit(level * (1 - strength) + v * strength), size / 2
        top, spread = tilt(ns, fs, 0.8)
        low, _ = tilt(nh, fh, 0.6)
        head, crown = self.place(p["head"]), self.place(p["crown"])
        return chest, hips, top, low, spread, unit(crown - head), head

    def chin(self, p):
        *_, up, head = self.frame(p)
        return head - up * 7.0 * self.z, up

    def trunk(self, stage, p, first, last, below=None):
        """The body between two heights: 0 is the shoulders, 1 the hips. Above 0 is the neck.
        Only what is below a height on the photo is shown, if that is given."""
        ts = np.linspace(first, last, 40)
        dst, src = self.grid(p, ts)
        if below is not None:
            src = self.grid(p, np.maximum(ts, min(below, last - 0.05)))[1]
        rgb, mask = stage.piece(self.person.images["body"], dst, src)
        if last > 1.2:
            # The hips are round at the bottom, where the legs go on.
            q = np.clip((ts - 0.95) / (last - 0.95), 0, 1)
            q = np.sqrt(np.clip(1 - q ** 2.2 * 0.97, 0, 1))[:, None]
            middle = dst[:, len(COLUMNS) // 2]
            mask &= stage.fill(np.concatenate([middle + (dst[:, 0] - middle) * q, (middle + (dst[:, -1] - middle) * q)[::-1]]))
        return rgb, mask

    def grid(self, p, ts):
        """Points of the body in this stance, and where they are on the photo."""
        person, strip = self.person, self.person.torso
        chest, hips, top, low, spread, up, head = self.frame(p)
        chin, _ = self.chin(p)
        spine = hips - chest
        k = person.scale * self.z
        # The shoulders reach the joints of the stance; everything else keeps its own shape.
        turned = np.clip(spread / (person.shoulder * k * BROAD), 0.72, 1.12)
        grow = BROAD * np.interp(ts, [-person.up, -0.12, 0.0, 0.45, 1.0], [1.12, 1.10, turned, 0.5 + 0.47 * turned, 0.98])
        a, b = np.interp(ts, strip.t, strip.a) * k * grow, np.interp(ts, strip.t, strip.b) * k * grow
        slim = np.interp(ts, [-person.up, -0.1, 0.0, 0.5, 1.0], [6.0, 6.5, 17.0, 16.0, 18.0]) * self.z
        fit = np.maximum(1.0, slim / np.maximum(a + b, 1e-3))
        a, b = a * fit, b * fit
        # Round shoulders.
        shoulder = person.shoulder * k * BROAD * turned
        slope = np.interp(ts, [-person.up, -0.17, -0.08, 0.0, 0.10, 0.2], [0.42, 0.48, 0.74, 0.92, 1.05, 9.0]) * shoulder
        a, b = np.minimum(a, slope), np.minimum(b, slope)
        neck = np.clip(-ts / max(person.up, 0.05), 0, 1)
        line = np.where(ts[:, None] < 0, chest + (chin - chest) * neck[:, None], chest + spine * ts[:, None])
        flat = np.array([-up[1], up[0]])
        way = []
        for t, n in zip(ts, neck):
            if t < 0:
                way.append(unit(mix(top, flat, n)))
            else:
                way.append(unit(mix(top, low, min(t, 1.0))))
        way = np.array(way)
        # Turned a little to the side, like a tin with a label.
        angle = np.radians(TURN)
        seen = np.sin(np.arcsin(np.clip(COLUMNS, -1, 1)) - angle)
        dst = line[:, None] + way[:, None] * np.where(COLUMNS >= 0, COLUMNS * b[:, None], COLUMNS * a[:, None])[..., None]
        middle = np.stack([np.interp(ts, strip.t, strip.line[:, i]) for i in (0, 1)], axis=1)
        sa, sb = np.interp(ts, strip.t, strip.a) * 0.95, np.interp(ts, strip.t, strip.b) * 0.95
        src = middle[:, None] - strip.side[0] * np.where(seen >= 0, seen * sb[:, None], seen * sa[:, None])[..., None]
        return dst, src

    def drape(self, stage, p, end, start):
        """Cloth that hangs around both legs: the photo between the outer edges of the legs,
        stretched over the legs of the stance. start says how much of the body goes with it."""
        person = self.person
        if person.apron is None:
            return None
        t, left, right = person.apron
        qs = np.linspace(0.10, end, 26)
        lines = {}
        k = person.scale * self.z * BROAD * 1.02
        for side in "nf":
            line, tt = bend([self.place(p[f"{side}_{j}"]) for j in ("hip", "knee", "ankle")], 64, 15)
            strip = person.legs[side]
            lines[side] = (line, sideways(line), strip.a * k * 1.04, strip.b * k * 1.04, tt)
        chest, hips, top, low, *_ = self.frame(p)
        # The hem hangs straight: both legs go down equally far, the cloth follows softly.
        down = unit(hips - chest)
        thighs = [np.arctan2((line[31] - line[0]) @ low, (line[31] - line[0]) @ down) for line, *_ in lines.values()]
        lift = float(np.interp(abs(thighs[0] - thighs[1]), np.radians([80, 105]), [0, 1]))
        rows = []
        for q in qs:
            ends = []
            for line, way, a, b, tt in lines.values():
                c, w = (np.array([np.interp(q, tt, v[:, i]) for i in (0, 1)]) for v in (line, way))
                ends += [c + w * np.interp(q, tt, a), c - w * np.interp(q, tt, b)]
            ends = np.array(ends)
            far = ends @ low if lift < 0.5 else np.arctan2((ends - hips) @ low, (ends - hips) @ down)
            rows.append((ends[far.argmin()], ends[far.argmax()]))
        rows = np.array(rows)
        for i in (0, 1):
            for j in (0, 1):
                rows[:, i, j] = smooth(rows[:, i, j], 5)
        dst_body, src_body = self.grid(p, np.linspace(start, 1.02, 8))
        # From the waist down it gets wider little by little, not at once.
        slow = min(0.45, end * 0.8)
        far = np.clip((qs - 0.04) / (slow - 0.04), 0, 1)[:, None, None]
        edge = np.stack([np.interp(slow, qs, rows[:, i, j]) for i in (0, 1) for j in (0, 1)]).reshape(2, 2)
        cone = dst_body[-1][[0, -1]] * (1 - far) + edge * far
        rows = np.where(far < 1, cone, rows)
        c = (COLUMNS + 1) / 2
        dst = rows[:, :1] * (1 - c[None, :, None]) + rows[:, 1:] * c[None, :, None]
        # With one leg high in the air the cloth opens like a fan.
        v = rows - hips
        angle, far = np.arctan2(v @ low, v @ down), np.linalg.norm(v, axis=2)
        fan = angle[:, :1] * (1 - c) + angle[:, 1:] * c
        size = far[:, :1] * (1 - c) + far[:, 1:] * c
        fan = hips + size[..., None] * (np.sin(fan)[..., None] * low + np.cos(fan)[..., None] * down)
        dst = mix(dst, fan, lift)
        a, b = (np.stack([np.interp(qs, t, e[:, i]) for i in (0, 1)], axis=1) for e in (left, right))
        src = a[:, None] * (1 - c[None, :, None]) + b[:, None] * c[None, :, None]
        return stage.piece(person.images["body"], np.concatenate([dst_body, dst]), np.concatenate([src_body, src]))

    def skirt(self, stage, p):
        cloth = self.drape(stage, p, self.person.skirt, 0.72)
        if cloth is None:
            return
        rgb, mask = cloth
        stage.shade(np.roll(mask, int(2 * self.z), 0) & ~mask & stage.solid, 0.66)
        stage.outline(mask, self.line * 1.15)
        stage.paint(mask, rgb, stage.round_light(mask, 11 * self.z, 0.36, 0.08))

    def torso(self, stage, p):
        rgb, mask = self.trunk(stage, p, -self.person.up, self.person.waist)
        if self.person.hem:
            # A panjabi, kameez, coat or dress: the shirt goes on over the legs.
            cloth = self.drape(stage, p, self.person.hem, 0.90)
            if cloth is not None:
                rgb[cloth[1]] = cloth[0][cloth[1]]
                mask = mask | cloth[1]
        behind = stage.solid.copy()
        stage.shade(np.roll(mask, int(1.6 * self.z), 0) & ~mask & behind, 0.70)
        stage.outline(mask, self.line * 1.15)
        stage.paint(mask, rgb, stage.round_light(mask, 11 * self.z, 0.34, 0.08))
        stage.body = mask

    def head(self, stage, p, yaw, mood):
        chin, up = self.chin(p)
        rgb, mask = self.person.head.draw(stage, chin, up, FACE * self.z, yaw, mood)
        # Where long hair or a scarf goes on over the shirt there is no edge.
        flows = stage.body & (stage.along(chin, chin - up, 0.24 * FACE * self.z, 0.25 * FACE * self.z)[..., 0] > 0.5)
        flows &= cv2.dilate((flows & mask).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        drop = np.roll(mask, int(2.4 * self.z), 0)
        stage.shade(drop & ~mask & stage.solid & ~flows, 0.62)
        stage.outline(mask, self.line * 1.15, flows)
        stage.paint(mask, rgb)
        stage.head |= mask

    # --- Everything together

    def around(self, pose):
        """The smallest view that holds the whole fighter, hair and shoes included."""
        joints = np.array([v for k, v in pose.items() if k not in ("order", "look")], float)
        low, high = joints.min(axis=0), joints.max(axis=0)
        left, right = int(low[0] - 24), int(high[0] + 22)
        bottom, top = int(low[1] - 20), int(high[1] + 20)
        return (left, top, right - left, top - bottom)

    def joints(self, pose):
        """The stance, with shoulders of a person: the mannequin's are very broad."""
        p = {k: np.array(v, float) for k, v in pose.items() if k not in ("order", "look")}
        for a, b, strength in (("n_shoulder", "f_shoulder", 0.24 if self.person.woman else 0.15), ("n_hip", "f_hip", 0.08)):
            middle = (p[a] + p[b]) / 2
            p[a], p[b] = mix(p[a], middle, strength), mix(p[b], middle, strength)
        return p

    def draw(self, pose, mood="calm", view=None, zoom=ZOOM, only=None):
        self.look_at(view or self.around(pose), zoom)
        stage = Stage(int(self.view[2] * zoom), int(self.view[3] * zoom))
        stage.origin = self.view[:2]
        p = self.joints(pose)
        order = list(pose.get("order", ["far_leg", "pelvis", "near_leg", "torso", "head", "far_arm", "near_arm"]))
        person = self.person
        if person.hem or person.skirt:
            # A long shirt or skirt always goes over the legs, also when lying down.
            last = max(order.index(k) for k in ("far_leg", "pelvis", "near_leg"))
            late = [k for k in ("torso", "head") if order.index(k) < last]
            order = [k for k in order[:last + 1] if k not in late] + late + order[last + 1:]
        joined = max(order.index("pelvis"), order.index("near_leg"))
        after_legs = max(order.index(k) for k in ("pelvis", "near_leg", "far_leg"))
        for i, step in enumerate(order):
            if only and step not in only:
                continue
            if step == "far_leg":
                self.leg(stage, p, "f")
            elif i == joined:
                # Trousers, without the end of the shirt.
                first = 0.70 if "torso" in order[i:] else max(0.70, person.waist - 0.03)
                self.leg(stage, p, "n", self.trunk(stage, p, first, max(1.26, first + 0.14), person.waist + 0.05))
            elif step == "torso":
                self.torso(stage, p)
            elif step == "head":
                self.head(stage, p, 8 + 16 * pose.get("look", 0.75), mood)
            elif step == "far_arm":
                self.arm(stage, p, "f")
            elif step == "near_arm":
                self.arm(stage, p, "n")
            if i == after_legs and person.skirt:
                self.skirt(stage, p)
        return stage


def spline(points, steps=8):
    """A smooth closed curve through some points."""
    p = np.asarray(points, float)
    a, b, c, d = (v[:, None] for v in (np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)))
    t = np.linspace(0, 1, steps, endpoint=False)[None, :, None]
    out = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
    return out.reshape(-1, 2)

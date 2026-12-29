"""Step 3 of an avatar: draw the head from its looks, turned to any side and with any
expression. Everything is drawn fresh with clean shapes, nothing is copied."""
import cv2
import numpy as np

from . import colour
from .ink import BASE, DEEP, LIT, SHADE, SHINE, spline, tones
from .looks import ANGLES, BROW, EYE, LIPS, SKULL

JAW_NEAR = [132, 58, 172, 136, 150, 149, 176, 148, 152]
JAW_FAR = [152, 377, 400, 378, 379, 365, 397, 288, 361, 323, 454, 356]


class Pen:
    """Turns points on the head (face widths, 3D) into points on the canvas."""

    def __init__(self, at, up, size, yaw):
        self.at, self.size = np.asarray(at, float), size
        up = np.asarray(up, float)
        self.up = up / np.linalg.norm(up)
        self.right = np.array([-self.up[1], self.up[0]])      # towards the face
        self.c, self.s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))

    def flat(self, p):
        """3D to the plane of the picture, still in face widths."""
        p = np.atleast_2d(np.asarray(p, float))
        return np.stack([p[:, 0] * self.c + p[:, 2] * self.s, p[:, 1]], axis=1)

    def put(self, xy):
        xy = np.atleast_2d(np.asarray(xy, float))
        return self.at + (xy[:, :1] * self.right - xy[:, 1:2] * self.up) * self.size

    def __call__(self, p):
        return self.put(self.flat(p))


def on_skull(x, y, grow=1.0):
    """The depth of a point on the front of the skull."""
    inside = 1 - (x / (SKULL["wide"] * grow)) ** 2 - ((y - SKULL["y"]) / (SKULL["tall"] * grow)) ** 2
    return SKULL["z"] + SKULL["deep"] * grow * np.sqrt(np.maximum(inside, 0))


def skull_outline(looks, pen, grow=0.0):
    """The outline of hair around the turned skull, as angle and distance."""
    wide = np.hypot(SKULL["wide"] * pen.c, SKULL["deep"] * pen.s)
    middle = np.array([SKULL["z"] * pen.s, SKULL["y"]])
    base = 1 / np.hypot(np.sin(ANGLES) / wide, np.cos(ANGLES) / SKULL["tall"])
    thick = looks.hair_thick.copy()
    # The back of the head is out of sight in the photo: like the side, but calmer.
    back = (ANGLES < np.radians(-35)) & (ANGLES > np.radians(-150))
    calm = np.median(thick[(ANGLES < np.radians(-20)) & (ANGLES > np.radians(-90))])
    weight = pen.s
    thick[back] = thick[back] * (1 - 0.6 * weight) + calm * 0.6 * weight
    r = base * (1 + thick + grow)
    return middle + np.stack([np.sin(ANGLES) * r, -np.cos(ANGLES) * r], axis=1)


def scaled(points, middle, x, y):
    return (points - middle) * (x, y) + middle


def soften(face):
    """A woman's face: a narrower jaw, a smaller chin and nose, larger eyes."""
    p = face.copy()
    y = p[:, 1]
    p[:, 0] *= np.interp(y, [-0.45, 0.05, 0.22, 0.42, 0.62], [0.99, 0.985, 0.94, 0.86, 0.80])
    p[:, 1] = np.where(y > 0.18, 0.18 + (y - 0.18) * 0.94, y)
    nose = [1, 2, 4, 5, 6, 19, 44, 45, 48, 49, 64, 94, 98, 115, 168, 174, 193, 195, 196, 197, 220, 278, 294, 327, 344]
    root = p[168].copy()
    p[nose, 0] *= 0.86
    p[nose, 2] = root[2] + (p[nose, 2] - root[2]) * 0.84
    return p


def draw_head(canvas, looks, ramps, at, up, size, yaw, mood="calm", unit=6.0, bare=False):
    """Draws the head with its chin near "at". size is the width of the face in canvas
    pixels, unit how many canvas pixels make one line width."""
    lady = looks.woman
    face = soften(looks.face) if lady else looks.face
    style = looks.hair_style
    haired = style != "NONE"
    pen = Pen(at, up, size, yaw)
    # "at" is the chin, so move the middle of the face up.
    pen.at = pen.at + pen.up * face[152, 1] * size
    skin, hair, line = ramps["skin"], ramps["hair"], unit * 0.5
    flat = pen.flat(face)
    everything = np.zeros(canvas.shape, bool)

    # --- Hair behind the face
    back_hair = np.zeros(canvas.shape, bool)
    if haired:
        shape = skull_outline(looks, pen)
        middle_x = SKULL["z"] * pen.s
        # From the back of the head, over the top, to the far temple.
        angle = np.arctan2(shape[:, 0] - middle_x, SKULL["y"] - shape[:, 1])
        order = np.argsort(angle)
        shape, angle = shape[order], angle[order]
        over = shape[(angle > np.radians(-118)) & (angle < np.radians(100))]
        edge = far_side(flat)
        limit = np.interp(over[:, 1], edge[:, 1], edge[:, 0]) + 0.045
        blend = np.clip((over[:, 1] + 0.62) / 0.30, 0, 1)
        tight = np.minimum(over[:, 0], limit)
        over[:, 0] = np.where(over[:, 0] > 0, over[:, 0] * (1 - blend) + tight * blend, over[:, 0])
        # Big curls stand out less to the front than to the back.
        front = over[:, 0] > limit
        over[front, 0] = limit[front] + (over[front, 0] - limit[front]) * 0.45
        over = over[~((over[:, 0] > 0) & (over[:, 1] > -0.14))]
        back = over[0]
        ear = pen.flat([[-0.545, 0.02, -0.10]])[0]
        nape = [[ear[0] + 0.05, 0.10], [ear[0] + 0.02, 0.34], [ear[0] - 0.10, 0.43], [back[0] * 0.55 + (ear[0] - 0.1) * 0.45, 0.36],
                [back[0] * 0.9 + ear[0] * 0.1, (back[1] + 0.36) * 0.52]]
        if style in ("PONYTAIL", "BUN", "TIED"):
            # Combed back and up: the neck is free.
            nape = [[ear[0] + 0.06, 0.06], [ear[0] - 0.02, 0.20], [back[0] * 0.45 + ear[0] * 0.55, 0.16], [back[0] * 0.88 + ear[0] * 0.12, (back[1] - 0.05) * 0.5]]
        outline = np.vstack([over, [[edge[np.abs(edge[:, 1] + 0.12).argmin(), 0] - 0.05, -0.10]], nape])
        hair_mask = canvas.fill(spline(pen.put(outline), steps=5))
        back_hair = hanging_hair(canvas, looks, pen, style, back[0], ear[0], far_side(flat)[:, 0].max())
    else:
        hair_mask = np.zeros(canvas.shape, bool)

    # --- The skin: hairline, temple, ear side, jaw, far cheek
    line3 = np.array([[x, y, max(on_skull(x, y), 0.28)] for x, y in looks.hairline]) if haired else None
    far = flat[JAW_FAR]
    far_edge = far_side(flat)
    ear_x, ear_y = pen.flat([[-0.545, 0.02, -0.10]])[0]
    jaw = flat[JAW_NEAR]
    # A clear corner in the jaw, which smoothing would take away.
    if not lady:
        jaw = jaw + np.array([[-0.02, 0.0], [-0.035, 0.012], [-0.035, 0.03], [-0.02, 0.03]] + [[0.0, 0.015]] * (len(jaw) - 4))
    if line3 is not None:
        top = pen.flat(line3)
        # Only the part of the hairline that is in front of the far edge.
        burn = pen.flat([[-0.50, looks.hairline[0, 1] + 0.06, 0.30], [-0.525, -0.16, 0.14], [-0.53, -0.02, 0.04]])
        near_top = np.vstack([burn[::-1], top])
    else:
        crown = skull_outline_bald(pen)
        near_top = crown
    skin_points = np.vstack([near_top, far_edge, jaw[::-1], [[ear_x + 0.02, ear_y + 0.20]]])
    skin_mask = canvas.fill(pen.put(smooth(skin_points)))
    neck_patch = canvas.fill(spline(pen.put([[ear_x - 0.10, ear_y - 0.02], [ear_x + 0.12, ear_y], [ear_x + 0.16, ear_y + 0.34],
                                             [ear_x - 0.02, ear_y + 0.30]])))
    ear = canvas.fill(spline(pen.put(np.array([[-0.075, -0.09], [-0.02, -0.135], [0.045, -0.10], [0.06, 0.02], [0.035, 0.12],
                                               [-0.01, 0.165], [-0.05, 0.10], [-0.085, 0.0]]) * (1.05, 1.05) + (ear_x, ear_y + 0.01))))
    if style == "SCARF":
        # A scarf goes around the face and down over the neck.
        x = far_edge[:, 0].max()
        wrap = canvas.fill(spline(pen.put([[ear_x - 0.16, -0.25], [ear_x - 0.20, 0.25], [ear_x - 0.16, 0.72], [ear_x + 0.16, 1.02], [x * 0.75, 1.04], [x + 0.10, 0.84],
                                           [x + 0.05, 0.40], [x + 0.06, 0.0], [x + 0.04, -0.30]])))
        hair_mask |= wrap
        ear = neck_patch = np.zeros(canvas.shape, bool)
    if back_hair.any():
        # Hair behind the head and neck, with its own outline.
        canvas.outline(back_hair, unit)
        canvas.paint(back_hair, hair, np.maximum(hair_tones(canvas, looks, pen, back_hair, unit) - 1, 0).astype(np.int8))
    everything = hair_mask | skin_mask | neck_patch | ear
    canvas.outline(everything, unit, back_hair & (hair_mask if style != "PONYTAIL" else np.zeros(canvas.shape, bool)))

    # Hair first, then the skin over it.
    if haired:
        canvas.paint(hair_mask, hair, hair_tones(canvas, looks, pen, hair_mask, unit))
    round_by = size * 0.46
    light = canvas.light(skin_mask | neck_patch | (hair_mask & ~skin_mask), round_by)
    level = np.full(canvas.shape, BASE, np.int8)
    if not lady:                 # on a woman's cheek or chin, a shade looks like a beard
        level[light < 0.40] = SHADE
    if style == "SCARF":
        fold = canvas.stroke(pen.put(spline([[ear_x - 0.05, 0.55], [ear_x + 0.22, 0.80], [far_edge[:, 0].max() * 0.8, 0.86]], closed=False)), unit * 0.9) & hair_mask
        canvas.paint(fold, hair, DEEP)
    canvas.paint(neck_patch & ~skin_mask, skin, SHADE)
    canvas.paint(skin_mask, skin, level)
    shade_face(canvas, looks, ramps, pen, flat, skin_mask, unit)
    if style == "SCARF":
        return finish(canvas, looks, ramps, pen, face, flat, mood, unit, everything, skin_mask)
    # Ear
    canvas.paint(ear, skin, BASE)
    inner = canvas.fill(spline(pen.put(np.array([[-0.04, -0.06], [0.015, -0.085], [0.035, 0.0], [0.0, 0.085], [-0.035, 0.03]]) + (ear_x, ear_y + 0.01))))
    canvas.paint(inner, skin, SHADE)
    rim = canvas.stroke(pen.put(spline(np.array([[0.045, -0.10], [-0.02, -0.135], [-0.078, -0.07], [-0.075, 0.03], [-0.035, 0.13]]) + (ear_x, ear_y + 0.01), closed=False)), unit * 0.55)
    canvas.paint(rim & ~hair_mask | (rim & skin_mask), skin, DEEP)
    if style in ("LONG", "SHOULDER"):
        # Hair falls over the ear and in front of the shoulder.
        low = 0.98 if style == "LONG" else 0.52
        x = ear_x
        top_y = looks.hairline[0, 1]
        lock = pen.put([[x - 0.20, ear_y - 0.42], [x + 0.06, top_y - 0.08], [x + 0.17, top_y + 0.10], [x + 0.13, ear_y + 0.05], [x + 0.17, ear_y + low * 0.40], [x + 0.13, ear_y + low * 0.72],
                        [x + 0.02, ear_y + low], [x - 0.07, ear_y + low * 0.86], [x - 0.16, ear_y + low * 0.93], [x - 0.22, ear_y + low * 0.5], [x - 0.24, ear_y]])
        lock = canvas.fill(spline(hang(lock, pen, (x, ear_y + 0.25)))) & above_ground(canvas)
        canvas.outline(lock, unit * 0.7, hair_mask)
        canvas.paint(lock, hair, hair_tones(canvas, looks, pen, lock | hair_mask, unit))
        everything |= lock
    if style in ("PONYTAIL", "BUN"):
        # The band around the tied hair.
        spot = tie_spot(looks, pen)
        band = canvas.stroke(pen.put([spot + (0.045, -0.115), spot + (0.0, 0.0), spot + (0.02, 0.115)]), unit * 2.0, taper=False)
        canvas.paint(band & (hair_mask | back_hair), ramps["band"], BASE)
    if looks.cap is not None and style != "SCARF":
        everything |= draw_cap(canvas, looks, ramps, pen, far_edge[:, 0].max(), unit)
    return finish(canvas, looks, ramps, pen, face, flat, mood, unit, everything | back_hair, skin_mask)


def draw_cap(canvas, looks, ramps, pen, far, unit):
    """A cap: a round crown over the hair and a visor above the eyes."""
    shape = skull_outline(looks, pen)
    middle = SKULL["z"] * pen.s
    edge = max(looks.hairline[len(looks.hairline) // 2, 1], -0.42) + 0.02          # where it sits on the forehead
    size = np.hypot(shape[:, 0] - middle, shape[:, 1] - SKULL["y"])
    angle = np.arctan2(shape[:, 0] - middle, SKULL["y"] - shape[:, 1])
    order = np.argsort(angle)
    calm = np.clip(np.median(size[np.abs(angle) < 1.2]) / np.hypot(SKULL["wide"], SKULL["tall"]) * 1.41, 1.04, 1.16)
    wide = np.hypot(SKULL["wide"] * pen.c, SKULL["deep"] * pen.s) * calm
    a = np.linspace(np.radians(-97), np.radians(86), 16)
    dome = np.stack([middle + np.sin(a) * wide, SKULL["y"] - np.cos(a) * SKULL["tall"] * calm - 0.03], axis=1)
    front = min(dome[-1, 0], far + 0.05)
    dome[:, 0] = np.where(dome[:, 0] > 0, np.minimum(dome[:, 0], front), dome[:, 0])
    back = dome[0]
    outline = np.vstack([dome, [[front, edge], [middle + 0.10, edge + 0.05], [back[0] * 0.75, edge + 0.10], [back[0] + 0.01, edge + 0.10]]])
    crown = canvas.fill(spline(pen.put(outline), steps=5))
    visor = canvas.fill(spline(pen.put([[front - 0.52, edge - 0.02], [front - 0.12, edge - 0.09], [front + 0.20, edge - 0.03], [front + 0.33, edge + 0.045], [front + 0.22, edge + 0.075],
                                        [front - 0.10, edge + 0.05], [front - 0.46, edge + 0.07]]), steps=5))
    ramp = ramps["cap"]
    canvas.outline(crown | visor, unit)
    canvas.paint(crown, ramp, tones(canvas.light(crown, pen.size * 0.42), (0.10, 0.44, 0.93, 0.99)))
    for x in (-0.16, 0.20):                                  # seams
        seam = canvas.stroke(pen.put(spline([[middle + x * 0.4, SKULL["y"] - SKULL["tall"] * calm], [middle + x * 1.5, SKULL["y"] - 0.36], [middle + x * 1.9, edge + 0.02]], closed=False)), unit * 0.55) & crown
        canvas.paint(seam, ramp, SHADE)
    canvas.outline(visor, unit * 0.7, ~crown)
    canvas.paint(visor, ramp, SHADE)
    canvas.paint(canvas.stroke(pen.put(spline([[front - 0.40, edge - 0.005], [front - 0.05, edge - 0.055], [front + 0.24, edge + 0.0]], closed=False)), unit * 0.9) & visor, ramp, LIT)
    return crown | visor


def smooth(points):
    """Rounds a closed outline a little without losing its corners."""
    p = np.asarray(points, float)
    q = (np.roll(p, 1, 0) + 6 * p + np.roll(p, -1, 0)) / 8
    return spline(q, steps=5)


def far_side(flat):
    """The outline of the far cheek, from the temple down to the chin."""
    ys = np.linspace(-0.42, flat[152, 1] - 0.02, 12)
    out = []
    for y in ys:
        near = np.abs(flat[:, 1] - y) < 0.07
        out.append((flat[near, 0].max() if near.any() else flat[152, 0], y))
    out = np.array(out)
    # The nose must not count as cheek.
    nose = np.interp(out[:, 1], [-0.05, 0.05, 0.22, 0.32], [0, 1, 1, 0])
    cheek = np.interp(out[:, 1], [ys[0], -0.10, 0.10, 0.40, ys[-1]], [flat[OVAL_FAR_TOP, 0].max(), flat[356, 0], flat[[454, 323, 361], 0].max(), flat[[288, 397], 0].max(), flat[152, 0] + 0.10])
    out[:, 0] = np.where(nose > 0, np.minimum(out[:, 0], np.maximum(cheek, flat[[280, 352], 0].max())), out[:, 0])
    return np.vstack([out, flat[[152]]])


OVAL_FAR_TOP = [251, 389, 356]


def skull_outline_bald(pen):
    wide = np.hypot(SKULL["wide"] * pen.c, SKULL["deep"] * pen.s)
    a = np.radians(np.arange(-100, 81, 12))
    return np.stack([SKULL["z"] * pen.s + np.sin(a) * wide, SKULL["y"] - np.cos(a) * SKULL["tall"]], axis=1)


def above_ground(canvas):
    """Hair may lie on the floor, but not go through it."""
    rows = np.arange(canvas.shape[0])[:, None] < getattr(canvas, "ground", 1e9)
    return np.broadcast_to(rows, canvas.shape)


def hang(points, pen, root):
    """Lets hair hang down, also when the head leans over: points far from the root turn
    towards the ground."""
    root = pen.put([root])[0]
    down = -pen.up * (1, 1)
    lean = np.arctan2(down[0], down[1])                  # 0 when the head is upright
    lean = np.clip((lean + np.pi) % (2 * np.pi) - np.pi, -1.9, 1.9)
    v = points - root
    below = v @ down / pen.size                          # in face widths under the root
    turn = lean * 0.80 * np.clip(below / 0.45, 0, 1)
    c, s = np.cos(turn), np.sin(turn)
    return root + np.stack([v[:, 0] * c + v[:, 1] * -s, v[:, 0] * s + v[:, 1] * c], axis=1)


def tie_spot(looks, pen):
    """Where hair is tied together, high at the back of the head."""
    shape = skull_outline(looks, pen)
    return shape[np.abs(ANGLES - np.radians(-76)).argmin()] + (0.03, 0.0)


def hanging_hair(canvas, looks, pen, style, back, ear, far):
    """The mask of the hair that hangs behind the head: long, tied in a tail, or a bun."""
    if style in ("PONYTAIL", "BUN"):
        x, y = tie_spot(looks, pen)
        if style == "BUN":
            a = np.radians(np.arange(0, 360, 30))
            return canvas.fill(spline(pen.put(np.stack([x - 0.15 + np.cos(a) * 0.235, y - 0.05 + np.sin(a) * 0.225], axis=1))))
        tail = np.array([[0.04, -0.12], [-0.12, -0.17], [-0.29, -0.06], [-0.37, 0.20], [-0.35, 0.52], [-0.27, 0.86], [-0.30, 1.13], [-0.17, 0.98], [-0.09, 0.70],
                         [-0.08, 0.40], [-0.03, 0.14]]) + (x, y)
        return canvas.fill(spline(hang(pen.put(tail), pen, (x - 0.2, y - 0.05)))) & above_ground(canvas)
    if style not in ("LONG", "SHOULDER"):
        return np.zeros(canvas.shape, bool)
    low = 1.34 if style == "LONG" else 0.66
    near = [[back + 0.10, -0.62], [back - 0.05, -0.30], [back - 0.10, 0.10], [back - 0.11, low * 0.48], [back - 0.06, low * 0.80], [back + 0.03, low + 0.02], [back + 0.12, low * 0.92],
            [back + 0.22, low + 0.08], [back + 0.33, low * 0.93], [ear + 0.10, low + 0.01], [ear + 0.22, low * 0.78], [ear + 0.26, 0.30], [ear + 0.2, -0.3]]
    mask = canvas.fill(spline(hang(pen.put(near), pen, (ear, 0.20))))
    # On the far side of the face.
    drop = low * (0.80 if style == "LONG" else 1.0)
    other = [[far - 0.16, -0.42], [far - 0.01, -0.36], [far + 0.05, -0.05], [far + 0.05, 0.25], [far + 0.06, drop * 0.72], [far - 0.01, drop], [far - 0.10, drop * 0.86], [far - 0.20, drop * 0.80], [far - 0.24, 0.2]]
    mask |= canvas.fill(spline(hang(pen.put(other), pen, (far, 0.25))))
    return mask & above_ground(canvas)


def look_up(picture, x, y, outside=None):
    """Values between the pixels of a picture, for a long list of points."""
    n = len(x)
    wide = 4096                                  # OpenCV takes no lists longer than 32767
    pad = -n % wide
    gx, gy = (np.pad(v, (0, pad)).astype(np.float32).reshape(-1, wide) for v in (x, y))
    edge = cv2.BORDER_REPLICATE if outside is None else cv2.BORDER_CONSTANT
    return cv2.remap(picture, gx, gy, cv2.INTER_LINEAR, borderMode=edge, borderValue=outside or 0).ravel()[:n] / 255.0


def hair_tones(canvas, looks, pen, mask, unit):
    """Waves and shine from the photo, laid around the turned head, in flat tones."""
    ys, xs = np.nonzero(mask)
    p = (np.stack([xs, ys], axis=1) - pen.at) / pen.size
    x, y = p @ pen.right, -(p @ pen.up)
    wide = np.hypot(SKULL["wide"] * pen.c, SKULL["deep"] * pen.s) * 1.18
    # Which angle around the head is this, counted from its front?
    across = np.clip((x - SKULL["z"] * pen.s) / wide, -0.999, 0.999)
    around = np.arcsin(across) - np.arctan2(pen.s, pen.c)
    # The photo shows the front half. The back repeats the side, mirrored.
    around = np.where(around < -1.35, -2.7 - around, around)
    fx = np.sin(np.clip(around, -1.45, 1.45)) * SKULL["wide"] * 1.12
    shine = look_up(looks.hair_shine, fx * 100 + 130, y * 100 + 130)
    known = look_up(looks.hair_mask, fx * 100 + 130, y * 100 + 130, outside=0)
    # Strands for the parts the photo doesn't show.
    scarf = looks.hair_style == "SCARF"
    fan = np.sin(np.arctan2(x - SKULL["z"] * pen.s, SKULL["y"] - y + 0.9) * 26 + 3 * y)
    falls = np.sin(x * 34 + 1.3 * np.sin(y * 4.5))           # below the ears, strands run down
    strand = 0.5 if scarf else 0.5 + 0.5 * np.where(y > 0.05, falls, fan)
    value = shine * known + (0.25 + 0.4 * strand) * (1 - known)
    field = np.zeros(canvas.shape, np.float32)
    field[ys, xs] = value
    weight = mask.astype(np.float32)
    s = unit * (0.75 if looks.woman else 0.32)
    field = cv2.GaussianBlur(field, (0, 0), s) / np.maximum(cv2.GaussianBlur(weight, (0, 0), s), 1e-3)
    light = canvas.light(mask, pen.size * 0.42)
    value = field * 0.75 + np.clip((light - 0.25) * 0.55, 0, 0.5)
    out = np.digitize(value, (0.24, 0.48, 0.80, 0.98)).astype(np.int8)
    out[light < 0.12] = np.minimum(out[light < 0.12], SHADE)
    return out


def shade_face(canvas, looks, ramps, pen, flat, skin_mask, unit):
    """Soft planes of the face, a shadow under the hair, and the beard."""
    skin = ramps["skin"]

    def patch(points, tone, colour_=skin):
        m = canvas.fill(spline(pen.put(points))) & skin_mask
        canvas.paint(m, colour_, tone)
        return m
    # The side of the face, away from the light.
    ear = pen.flat([[-0.53, 0.0, 0.0]])[0]
    lady = looks.woman
    if lady:
        # No shade on the cheek, jaw or chin: only a little blush, and light on the forehead.
        a = np.radians(np.arange(0, 360, 30))
        patch(flat[[50, 205]].mean(axis=0) + (0.015, 0.0) + np.stack([np.cos(a) * 0.088, np.sin(a) * 0.050], axis=1), BASE, ramps["blush"])
        patch(scaled(flat[[107, 336, 297, 10, 67]], flat[151], 0.70, 0.55) + (0.03, 0.0), LIT)
    side = np.vstack([[ear + (-0.12, -0.30)], [ear + (0.06, -0.28)], [ear + (0.10, 0.02)], [flat[58] + (0.09, -0.02)], [flat[136] + (0.05, -0.045)],
                      [flat[149] + (0.03, -0.035)], [flat[152] + (0.0, -0.012)], [flat[152] + (0.05, 0.10)], [flat[172] + (-0.1, 0.12)], [ear + (-0.14, 0.2)]])
    if not lady:
        patch(side, SHADE)
        # Light on the forehead, cheekbone and nose.
        patch(scaled(flat[[107, 336, 297, 10, 67]], flat[151], 0.80, 0.62) + (0.03, 0.0), LIT)
        cheek = flat[[50, 101, 100, 36, 205, 187, 123]]
        patch(scaled(cheek, cheek.mean(axis=0), 0.72, 0.55), LIT)
    if looks.hair_style != "NONE":
        # The hair throws a small shadow.
        top = np.array([[x, y, max(on_skull(x, y), 0.28)] for x, y in looks.hairline])
        band = canvas.stroke(pen.put(pen.flat(top) + (0, 0.02)), unit * 1.5, taper=False) & skin_mask
        canvas.paint(band, skin, SHADE)
    beard = ramps["beard"]
    if looks.beard:
        ring = np.vstack([[ear + (0.05, 0.16)], [flat[132] + (0.03, 0.02)], flat[[172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397]] + (0, 0.03),
                          [flat[288] + (0.02, 0)], [flat[434] + (0, 0.0)], [flat[422]], [flat[405] + (0, 0.045)], [flat[17] + (0, 0.045)], [flat[181] + (0, 0.045)],
                          [flat[202]], [flat[214] + (0.0, 0.0)], [flat[213] + (0.02, -0.04)]])
        m = canvas.fill(pen.put(smooth(ring))) & skin_mask
        canvas.paint(m, beard, np.where(canvas.tone <= SHADE, SHADE, BASE).astype(np.int8))
    if looks.moustache:
        lip = np.vstack([flat[[61]] + (-0.03, 0.03), flat[[40, 37]] + (0, -0.062), flat[[0]] + (0, -0.05), flat[[267, 270]] + (0, -0.062), flat[[291]] + (0.02, 0.03),
                         flat[[270, 267, 0, 37, 40]] + (0, 0.0)])
        m = canvas.fill(pen.put(smooth(lip))) & skin_mask
        canvas.paint(m, beard, BASE if looks.moustache == 1 else SHADE)


MOODS = {
    #          inner brow, outer brow, eyes open, mouth
    "calm": (0.030, -0.010, 1.00, "closed"),
    "angry": (0.050, -0.030, 0.92, "teeth"),
    "shout": (0.055, -0.035, 1.05, "shout"),
    "happy": (-0.005, 0.000, 0.95, "smile"),
    "hurt": (-0.020, 0.030, 0.0, "ouch"),
    "out": (-0.010, 0.015, 0.0, "open"),
}


def finish(canvas, looks, ramps, pen, face, flat, mood, unit, everything, skin_mask):
    """Eyes, brows, nose, mouth and glasses."""
    skin, ink, white, iris, lip = (ramps[k] for k in ("skin", "line", "white", "iris", "lip"))
    inner, outer, open_by, mouth = MOODS[mood]
    lady = looks.woman

    # Nose: a side plane, the tip and the nostrils.
    tip, wing_n, wing_f = flat[4], flat[98], flat[327]
    side = canvas.fill(spline(pen.put([flat[193] + (0.0, 0.03), flat[196] + (0.01, 0), flat[45] + (0.0, 0.0), flat[44] + (0, 0.02), wing_n + (-0.015, 0.005),
                                       flat[49] + (-0.01, -0.01), flat[174]])))
    if not lady:
        canvas.paint(side & skin_mask, skin, SHADE)
    canvas.paint(canvas.fill(spline(pen.put([flat[197] + (-0.012, 0), flat[197] + (0.02, 0), tip + (0.03, -0.01), tip + (0, 0.012), tip + (-0.03, -0.01)]))) & skin_mask, skin, LIT)
    under = canvas.stroke(pen.put(spline([wing_n + (-0.028, -0.028), wing_n + (-0.005, 0.012), flat[2] + (0, 0.018), wing_f + (0.0, 0.006)], closed=False)), unit * 0.62)
    canvas.paint(under, skin, SHADE if lady else DEEP)
    for spot in (wing_n * 0.62 + flat[2] * 0.38, wing_f * 0.55 + flat[2] * 0.45):
        canvas.paint(canvas.stroke(pen.put([spot + (-0.018, 0.004), spot + (0.018, 0.004)]), unit * 0.55), ink, BASE)

    for name in ("near", "far"):
        eye = flat[EYE[name]]
        middle = eye.mean(axis=0)
        wide = np.ptp(eye[:, 0])
        outer_x = eye[0, 0]
        inner_x = eye[8, 0]
        toward = 1 if inner_x > outer_x else -1
        brow = flat[BROW[name]]
        brow_middle = brow.mean(axis=0)
        # Brows a little thicker than in life, and lower towards the nose when angry.
        b = scaled(brow, brow_middle, 1.02, 0.78) if lady else scaled(brow, brow_middle, 1.06, 1.35)
        along = np.clip((b[:, 0] - outer_x) / (inner_x - outer_x + 1e-6), 0, 1.2)
        b[:, 1] += (inner * along + outer * (1 - along)) * (0.75 if lady else 1.0)
        if lady:
            b[:, 1] -= 0.012 + 0.022 * np.sin(np.pi * np.clip(1 - along, 0, 1) ** 0.8)       # an arch
        b[:, 1] = np.minimum(b[:, 1] - 0.012, middle[1] - 0.075)
        if open_by > 0:
            # Sockets, then the eye itself: bigger and simpler than in the photo.
            tall = max(np.ptp(eye[:, 1]), wide * 0.38)
            w, h = wide * 0.66, tall * 0.95 * open_by
            if lady:
                w, h = w * 1.10, h * 1.16
            top = [(-w, h * 0.35), (-w * 0.62, -h * 0.62), (0.0, -h), (w * 0.62, -h * 0.72), (w, h * 0.10)]
            low = [(w * 0.55, h * 0.72), (0.0, h * 0.92), (-w * 0.6, h * 0.74)]
            shape = np.array(top + low)
            if toward < 0:
                shape = shape * (-1, 1)
            shape = shape + middle
            lid = shape[:5]
            socket = canvas.fill(spline(pen.put(scaled(shape, middle, 1.22, 1.35) + (0, -0.018)))) & skin_mask
            canvas.paint(socket, skin, SHADE)
            ball = canvas.fill(spline(pen.put(shape)))
            canvas.paint(ball, white, BASE)
            canvas.paint(ball & canvas.fill(pen.put([(middle[0] - 1, middle[1] - 1), (middle[0] + 1, middle[1] - 1), (middle[0] + 1, middle[1] - h * 0.35), (middle[0] - 1, middle[1] - h * 0.35)])), white, SHADE)
            look = middle + (wide * 0.10, -h * 0.02)
            r = max(h * 0.90, wide * (0.30 if lady else 0.27))
            angle = np.linspace(0, 2 * np.pi, 20)
            ring = np.stack([look[0] + np.cos(angle) * r * 0.86, look[1] + np.sin(angle) * r], axis=1)
            canvas.paint(canvas.fill(pen.put(ring)) & ball, iris, BASE)
            canvas.paint(canvas.fill(pen.put(scaled(ring, look, 0.52, 0.52))) & ball, ink, BASE)
            glint = look + (r * 0.38, -r * 0.40)
            canvas.paint(canvas.fill(pen.put(scaled(ring, look, 0.30, 0.30) - look + glint)) & ball, white, LIT)
            canvas.paint(canvas.stroke(pen.put(spline(lid + (0, -0.004), closed=False)), unit * (1.35 if lady else 0.95)), ink, BASE)
            if lady:
                # Lashes: a small wing at the outer corner.
                corner = lid[0] if abs(lid[0][0] - outer_x) < abs(lid[-1][0] - outer_x) else lid[-1]
                way = np.sign(corner[0] - middle[0])
                canvas.paint(canvas.stroke(pen.put([corner + (-way * 0.045, -0.012), corner + (way * 0.012, -0.014), corner + (way * 0.052, -0.050)]), unit * 0.95), ink, BASE)
            canvas.paint(canvas.stroke(pen.put(spline(np.array([shape[5], shape[6], shape[7]]), closed=False)), unit * 0.40), skin, DEEP)
        else:
            # Squeezed shut.
            w = wide * 0.55
            if mood == "hurt":
                x = -w if name == "near" else w
                shut = [middle + (x, -0.045), middle + (-x * 0.9, 0.0), middle + (x, 0.045)]
                canvas.paint(canvas.stroke(pen.put(np.array(shut)), unit * 0.95, taper=False), ink, BASE)
            else:
                shut = [middle + (-w, -0.01), middle + (0, 0.03), middle + (w, -0.01)]
                canvas.paint(canvas.stroke(pen.put(spline(np.array(shut), closed=False)), unit * 0.95), ink, BASE)
        canvas.paint(canvas.fill(pen.put(smooth(b))), ramps["brow"], BASE)

    draw_mouth(canvas, ramps, pen, flat, mouth, unit, looks)
    if looks.glasses:
        draw_glasses(canvas, looks, ramps, pen, face, unit)
    canvas.head |= everything
    return everything


def draw_mouth(canvas, ramps, pen, flat, kind, unit, looks):
    skin, ink, white, lip = (ramps[k] for k in ("skin", "line", "white", "lip"))
    a, b = flat[61], flat[291]
    middle, wide = (a + b) / 2, abs(b[0] - a[0])
    seam = (flat[13] + flat[14]) / 2
    if kind in ("closed", "smile"):
        lift = -0.045 if kind == "smile" else 0.012
        stretch = 1.16 if kind == "smile" else 1.0
        a2, b2 = middle + (a - middle) * (stretch, 1) + (0, lift), middle + (b - middle) * (stretch, 1) + (0, lift)
        full = np.vstack([a2, flat[[40, 37, 0, 267, 270]], b2, flat[[321, 314, 17, 84, 91]]])
        if kind == "smile":
            grin = canvas.fill(spline(pen.put([a2, seam + (-wide * 0.2, -0.02), seam + (wide * 0.2, -0.02), b2, seam + (wide * 0.25, 0.085), seam + (-wide * 0.25, 0.085)])))
            canvas.outline_inside = None
            canvas.paint(canvas.fill(spline(pen.put(scaled(np.array([a2, seam + (0, -0.02), b2, seam + (0, 0.09)]), seam, 1.12, 1.25)))), ink, BASE)
            canvas.paint(grin, white, BASE)
        else:
            if looks.woman:
                full = scaled(full, seam, 0.94, 1.45)
            canvas.paint(canvas.fill(spline(pen.put(full))), lip, BASE)
            low = canvas.fill(spline(pen.put([seam + (-wide * 0.30, 0.012), seam + (wide * 0.30, 0.012), seam + (wide * 0.18, 0.055), seam + (-wide * 0.18, 0.055)])))
            canvas.paint(low, lip, LIT)
            canvas.paint(canvas.stroke(pen.put(spline([a2, seam + (-wide * 0.18, 0), seam + (wide * 0.18, 0), b2], closed=False)), unit * 0.72), ink, BASE)
        shade = canvas.stroke(pen.put([flat[17] + (-wide * 0.22, 0.045), flat[17] + (0, 0.055), flat[17] + (wide * 0.22, 0.045)]), unit * 0.8)
        if not looks.woman:
            canvas.paint(shade, ramps["beard"] if looks.beard else skin, SHADE)
        return
    tall = {"teeth": 0.055, "shout": 0.125, "ouch": 0.085, "open": 0.06}[kind]
    w = wide * {"teeth": 0.56, "shout": 0.50, "ouch": 0.44, "open": 0.34}[kind]
    c = seam + (0, tall * 0.45)
    hole = np.array([[-w, -tall * 0.2], [-w * 0.55, -tall], [w * 0.55, -tall], [w, -tall * 0.2], [w * 0.62, tall], [-w * 0.62, tall]]) + c
    canvas.paint(canvas.fill(spline(pen.put(scaled(hole, c, 1.16, 1.0) + (0, 0)))) | canvas.fill(spline(pen.put(scaled(hole, c, 1.1, 1.26)))), ink, BASE)
    m = canvas.fill(spline(pen.put(hole)))
    if looks.woman:
        canvas.paint(canvas.stroke(pen.put(spline(np.vstack([scaled(hole, c, 1.12, 1.30), scaled(hole, c, 1.12, 1.30)[:1]]), closed=False)), unit * 1.1, taper=False), lip, BASE)
    canvas.paint(m, ramps["mouth"], BASE)
    teeth = canvas.fill(pen.put([c + (-w, -tall * 1.2), c + (w, -tall * 1.2), c + (w, -tall * 0.25), c + (-w, -tall * 0.25)]))
    if kind == "teeth":
        canvas.paint(m, white, BASE)
        canvas.paint(canvas.stroke(pen.put([c + (-w, 0), c + (w, 0)]), unit * 0.45, taper=False) & m, ink, BASE)
    elif kind in ("shout", "ouch"):
        canvas.paint(m & teeth, white, BASE)


def glass_shape(looks):
    wide, tall = getattr(looks, "glasses_size", (0.185, 0.150))
    a = np.radians(np.arange(0, 360, 12))
    c, s = np.cos(a), np.sin(a)
    n = 0.72
    return np.stack([np.sign(c) * np.abs(c) ** n * wide, np.sign(s) * np.abs(s) ** n * tall], axis=1)


def draw_glasses(canvas, looks, ramps, pen, face, unit):
    frame = ramps["frame"]
    ring = glass_shape(looks)
    front = max(face[EYE["near"], 2].max(), face[168, 2]) + 0.02
    middles = {}
    for name, way in (("near", -1), ("far", 1)):
        eye = face[EYE[name]].mean(axis=0)
        x = way * max(abs(eye[0]), looks_width(looks) + 0.035)
        # The frame bends back a little at the sides.
        pts = np.stack([ring[:, 0] + x, ring[:, 1] + eye[1] + 0.025, front - np.maximum(np.abs(ring[:, 0] + x) - 0.16, 0) * 0.45], axis=1)
        flat = pen(pts)
        inside = canvas.fill(flat)
        glare = canvas.fill(pen(np.array([[x + 0.02, eye[1] - 0.14, front], [x + 0.085, eye[1] - 0.14, front], [x + 0.0, eye[1] + 0.17, front], [x - 0.065, eye[1] + 0.17, front]])))
        if getattr(looks, "shades", False):
            canvas.paint(inside, ramps["frame"], BASE)
            canvas.paint(inside & glare, ramps["glint"], BASE)
        shine = inside & glare & (canvas.colour == ramps["skin"])
        canvas.tone[shine] = np.minimum(canvas.tone[shine] + 1, 4)
        edge = canvas.stroke(np.vstack([flat, flat[:1]]), unit * 0.92, taper=False)
        canvas.paint(edge, frame, BASE)
        middles[name] = (x, eye[1] + 0.0)
    y = (middles["near"][1] + middles["far"][1]) / 2
    gap = looks_width(looks) + 0.035 - ring[:, 0].max()
    canvas.paint(canvas.stroke(pen(np.array([[-abs(middles["near"][0]) + ring[:, 0].max(), y, front], [0, y - 0.03, front + 0.03], [abs(middles["far"][0]) - ring[:, 0].max(), y, front]])), unit * 0.85, taper=False), frame, BASE)
    x = middles["near"][0] - ring[:, 0].max()
    canvas.paint(canvas.stroke(pen(np.array([[x, y - 0.02, front - 0.12], [-0.53, y - 0.01, 0.05], [-0.55, y + 0.02, -0.08]])), unit * 0.85, taper=False), frame, BASE)


def looks_width(looks):
    """Half the frame plus half the bridge."""
    return getattr(looks, "glasses_size", (0.185, 0.150))[0]

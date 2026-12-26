"""Step 2 of an avatar: what does this person look like?

The photo is only measured here, never copied into the game. The result is a set of
"looks": the shape of the face and hair, glasses, beard, skin, and the colours and
patterns of the clothes. The drawing code then makes a clean character from them.
"""
import cv2
import numpy as np

from . import colour
from .photo import CHEEKS

# Face points, by MediaPipe's numbers. "near" is the side that ends up nearest to
# the viewer when the fighter faces right: the person's right, left in the photo.
EYE = {"near": [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7],
       "far": [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249]}
BROW = {"near": [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], "far": [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]}
LIPS = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
        148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]

ANGLES = np.radians(np.arange(-180, 180, 4))    # around the head: 0 is up, clockwise
SKULL = {"y": -0.26, "wide": 0.545, "tall": 0.63, "deep": 0.69, "z": -0.06}


class Looks:
    """Plain values only, so they can be kept after the photo is gone."""

    def __init__(self, woman=False):
        self.woman = woman       # decides the build, the face and how hair is drawn
        self.guessed = []        # things the photo didn't show


def sample(image, x, y):
    return cv2.remap(image, np.asarray(x, np.float32), np.asarray(y, np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def smooth_ring(values, size):
    pad = np.concatenate([values[-size:], values, values[:size]])
    return np.convolve(pad, np.ones(2 * (size // 2) + 1) / (2 * (size // 2) + 1), "same")[size:-size]


# --- The face -------------------------------------------------------------------

def straighten(face):
    """Turns the face points so that they look straight ahead. One unit is the width
    of the face; x goes right, y down, z towards the viewer."""
    p = face * (1, 1, -1)
    left, right = p[234], p[454]
    x = right - left
    wide = np.linalg.norm(x)
    x = x / wide
    y = p[152] - p[10]
    y = y - x * (y @ x)
    y = y / np.linalg.norm(y)
    z = np.cross(x, y)
    if z[2] < 0:
        z = -z
    middle = (left + right) / 2
    # The model guesses depth. The line from forehead to chin leans the same way in
    # everybody, so a camera held high or low can be taken out.
    turned = (p - middle) @ np.stack([x, y, z], axis=1) / wide
    lean = np.radians(4) - np.arctan2(turned[152, 2] - turned[10, 2], turned[152, 1] - turned[10, 1])
    c, s = np.cos(lean), np.sin(lean)
    turned = turned @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    return turned, middle, wide, np.arctan2(right[1] - left[1], right[0] - left[0])


def even_out(points):
    """Halfway to a mirror image: camera lenses and shadows make faces look crooked."""
    mirror = points.copy()
    pairs = [(EYE["near"], EYE["far"]), (BROW["near"], BROW["far"])]
    ring = OVAL[1:18]
    pairs.append((ring, OVAL[:18:-1]))
    pairs.append(([61, 185, 40, 39, 37, 146, 91, 181, 84], [291, 409, 270, 269, 267, 375, 321, 405, 314]))
    pairs.append(([98, 48, 64], [327, 278, 294]))
    out = points.copy()
    for a, b in pairs:
        for i, j in zip(a, b):
            both = (points[i] * (-1, 1, 1) + points[j]) / 2
            out[j] = points[j] * 0.35 + both * 0.65
            out[i] = points[i] * 0.35 + both * (-1, 1, 1) * 0.65
    for i in (10, 152, 0, 17, 1, 2, 4, 5, 6, 168, 195, 197, 13, 14):
        out[i] = points[i] * (0.3, 1, 1)
    return out


def find_hair(photo, middle, wide, tilt):
    """Which pixels are hair (or a cap, or a scarf), as a mask around the head.

    Returns the mask on a straightened grid of 2.6 x 4.2 face widths, 100 pixels per
    face width, with the middle of the face at (130, 130).
    """
    size = 100
    gx, gy = np.meshgrid((np.arange(260) - 130) / size, (np.arange(420) - 130) / size)
    c, s = np.cos(tilt), np.sin(tilt)
    x, y = middle[0] + (gx * c - gy * s) * wide, middle[1] + (gx * s + gy * c) * wide
    crop = sample(photo.image, x, y)
    person = sample(photo.mask.astype(np.float32), x, y)
    outside = (x < 0) | (y < 0) | (x >= photo.mask.shape[1]) | (y >= photo.mask.shape[0])
    person[outside] = 0
    face2 = ((photo.face[:, :2] - middle[:2]) @ np.array([[c, -s], [s, c]])) / wide * size + 130
    oval = face2[OVAL].astype(np.int32)
    face = np.zeros(person.shape, np.uint8)
    cv2.fillPoly(face, [oval], 1)
    brow = min(face2[BROW["near"], 1].min(), face2[BROW["far"], 1].min())
    chin, top = face2[152, 1], face2[10, 1]
    lab = colour.to_lab(cv2.GaussianBlur(crop, (0, 0), 1.2)).astype(np.float32)
    ys, xs = np.mgrid[0:420, 0:260]

    skin_seed = np.zeros_like(face)
    for i in CHEEKS + [4, 5, 195, 151, 9]:
        cv2.circle(skin_seed, tuple(face2[i].astype(int)), 5, 1, -1)
    skin_seed = (skin_seed > 0) & ((person > 0.8) | (face > 0))
    crown = (person > 0.85) & (ys < top - 5) & (np.abs(xs - 130) < 45)
    info = {"crop": crop, "person": person, "face": face, "chin": chin, "top": top, "brow": brow, "points": face2, "skin": skin_seed}
    skin_lab = np.median(lab[skin_seed], axis=0) if skin_seed.any() else np.array([0.6, 0.04, 0.06])
    if crown.sum() < 60:
        return np.zeros(person.shape, bool), info                      # nothing above the forehead: bald
    hair_lab = np.median(lab[crown], axis=0)
    weight = np.array([1.0, 1.6, 1.6])
    to_hair = np.linalg.norm((lab - hair_lab) * weight, axis=2)
    to_skin = np.linalg.norm((lab - skin_lab) * weight, axis=2)
    if np.linalg.norm((hair_lab - skin_lab) * weight) < 0.05:
        return np.zeros(person.shape, bool), info                      # the crown is skin

    seeds = np.full(person.shape, cv2.GC_PR_BGD, np.uint8)
    seeds[(to_hair < to_skin) & (person > 0.5)] = cv2.GC_PR_FGD
    neck = (np.abs(xs - 130) < 30) & (ys > chin - 4)
    under = neck & (ys > chin + 6) & (ys < chin + 26) & (person > 0.8)
    wrapped = under.sum() > 50 and np.mean(to_hair[under] < to_skin[under]) > 0.75 and np.median(to_hair[under]) < 0.10
    if not wrapped:                       # a head scarf goes on under the chin
        seeds[neck] = cv2.GC_BGD
    lower_face = (face > 0) & (ys > brow + 6)
    seeds[lower_face] = cv2.GC_BGD
    seeds[person < 0.35] = cv2.GC_BGD
    seeds[skin_seed] = cv2.GC_BGD
    seeds[crown & (to_hair < to_skin)] = cv2.GC_FGD
    # Shoulders and clothes start below the chin, unless hair falls over them.
    seeds[(ys > chin + 25) & (to_hair > 0.10)] = cv2.GC_BGD
    try:
        cv2.setRNGSeed(1)
        cv2.grabCut(crop, seeds, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        pass
    hair = ((seeds == cv2.GC_FGD) | (seeds == cv2.GC_PR_FGD)) & (person > 0.45)
    hair = cv2.morphologyEx(hair.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
    hair = cv2.morphologyEx(hair, cv2.MORPH_CLOSE, np.ones((7, 7)))
    # Only what hangs together with the crown is hair.
    count, labels = cv2.connectedComponents(hair)
    keep = np.unique(labels[crown & (hair > 0)])
    hair = np.isin(labels, keep[keep > 0])
    info["hair_lab"] = np.median(lab[hair], axis=0) if hair.sum() > 100 else hair_lab
    info["lab"], info["skin_lab"] = lab, skin_lab
    return hair, info


STYLES = {False: ("SHORT", "LONG", "SCARF", "NONE"), True: ("LONG", "SHOULDER", "PONYTAIL", "BUN", "SHORT", "SCARF")}


def no_hair(looks):
    """What is drawn when the photo shows no hair and the player chooses some anyway."""
    looks.hair_long, looks.covered, looks.one_side = 0.0, False, False
    looks.hair_colour = np.array([0.24, 0.0, 0.0])
    looks.hair_thick = np.where(np.abs(ANGLES) < np.radians(100), 0.10, 0.06)
    x = np.arange(-46, 47, 4) / 100
    looks.hairline = np.stack([x, -0.50 + 0.9 * x ** 2], axis=1)
    looks.hair_shine, looks.hair_mask = np.full((260, 260), 120, np.uint8), np.zeros((260, 260), np.uint8)


def hair_style(looks):
    """The nearest of the drawn hair styles."""
    if looks.covered:
        return "SCARF"
    if not looks.woman:
        return "NONE" if not looks.hair else "LONG" if looks.hair_long else "SHORT"
    if looks.hair_long:
        return "LONG" if looks.hair_long > 0.80 else "SHOULDER"
    if looks.hair and np.median(looks.hair_thick[np.abs(ANGLES) < np.radians(80)]) > 0.42:
        return "SHORT"                       # curls that stand out all around
    # No hair beside the neck: it is tied at the back.
    return "PONYTAIL"


def measure_hair(looks, hair, info):
    looks.hair = hair.sum() > 250
    if not looks.hair:
        return
    cx, cy = 130.0, 130 + SKULL["y"] * 100
    reach = []
    for a in ANGLES:
        r = np.arange(20, 200)
        x, y = (cx + np.sin(a) * r).astype(int), (cy - np.cos(a) * r).astype(int)
        good = (x >= 0) & (x < 260) & (y >= 0) & (y < 420)
        line = np.zeros(len(r), bool)
        line[good] = hair[y[good], x[good]]
        skull = 100 / np.hypot(np.sin(a) / SKULL["wide"], np.cos(a) / SKULL["tall"])
        reach.append((r[np.flatnonzero(line)[-1]] / skull - 1) if line.any() else 0.0)
    reach = np.array(reach)
    # Below the ears the outline no longer tells how thick the hair is.
    top = np.abs(ANGLES) < np.radians(100)
    side = np.median(reach[(np.abs(ANGLES) > np.radians(60)) & top])
    reach[~top] = side
    looks.hair_thick = smooth_ring(np.clip(reach, 0.03, 0.85), 2)
    # The hairline: going down each column, where the hair stops above the eyes.
    line = []
    limit = int(info["points"][EYE["near"], 1].mean())
    for x in range(-46, 47, 4):
        column = hair[:limit, 130 + x]
        spots = np.flatnonzero(column)
        y = spots[-1] + 1 if len(spots) else info["top"]
        # A gap of skin higher up counts as the hairline, not a stray strand below it.
        gaps = np.flatnonzero(~column[spots[0]:]) if len(spots) else []
        if len(gaps) and abs(x) < 36:
            first = spots[0] + gaps[0]
            if (~column[first:first + 8]).all():
                y = first
        line.append((x / 100, (y - 130) / 100))
    line = np.array(line)
    line[:, 1] = np.convolve(np.pad(line[:, 1], 2, mode="edge"), np.ones(5) / 5, "valid")
    top_y, brow_y = (info["top"] - 130) / 100, (info["brow"] - 130) / 100
    line[:, 1] = np.clip(line[:, 1], top_y - 0.20, brow_y + 0.04)
    looks.hairline = line
    # Long hair: how far it hangs down beside the neck.
    chin = int(info["chin"])
    lengths = []
    for way in (-1, 1):
        best = -20
        for x in (42, 52, 62):
            column = hair[chin - 20:, 130 + way * x]
            gap = np.flatnonzero(~column)
            down = (gap[0] if len(gap) else len(column)) - 20
            # Hair that goes on behind the shoulder is longer than what can be seen.
            if len(gap) and down > 4 and info["person"][min(chin + down + 6, 419), 130 + way * x] > 0.6:
                down = max(down, 62)
            best = max(best, down)
        lengths.append(best)
    looks.hair_long = float(max(lengths) / 100) if min(lengths) > 4 and max(lengths) > 18 else 0.0
    looks.debug_lengths = lengths
    # A scarf that also covers the neck has the same colour under the chin.
    neck = info["lab"][chin + 8:chin + 24, 116:144].reshape(-1, 3)
    near = np.linalg.norm((neck - info["hair_lab"]) * (1.0, 1.6, 1.6), axis=1) < np.linalg.norm((neck - info["skin_lab"]) * (1.0, 1.6, 1.6), axis=1)
    looks.debug_cover = (round(float(near.mean()), 2), lengths, round(float(np.linalg.norm(np.median(neck, axis=0) - info["hair_lab"])), 3))
    bare = np.linalg.norm((info["hair_lab"] - info["skin_lab"]) * (1.0, 1.6, 1.6)) < 0.12        # fair hair on fair skin
    under = hair[chin + 8:chin + 24, 116:144].mean() > 0.6
    looks.covered = bool(under and not bare and near.mean() > 0.8 and max(lengths) > 4 and min(lengths) > -19 and looks.debug_cover[2] < 0.09)
    if looks.covered:
        looks.hair_long = 0.0
    looks.hair_colour = info["hair_lab"]
    # Light and dark inside the hair, for its shine and waves.
    grey = cv2.GaussianBlur(info["lab"][..., 0], (0, 0), 1.6)
    grey = grey - cv2.GaussianBlur(grey, (0, 0), 14)
    inside = grey[hair]
    low, high = np.percentile(inside, [8, 94])
    shine = np.clip((grey - low) / max(high - low, 0.01), 0, 1)
    shine[~hair] = 0.45
    looks.hair_shine = (shine[:260] * 255).astype(np.uint8)
    looks.hair_mask = (hair[:260] * 255).astype(np.uint8)


def skin_of(photo):
    """The person's skin colour: the usual colour of the face, without glasses, beard
    and shadows."""
    picks = np.concatenate([photo.image[max(0, int(y) - 3):int(y) + 4, max(0, int(x) - 3):int(x) + 4].reshape(-1, 3)
                            for x, y in photo.face[CHEEKS, :2]])
    lab = colour.to_lab(picks)
    good = lab[:, 0] >= np.percentile(lab[:, 0], 45)
    return np.median(lab[good], axis=0)


def measure_skin(looks, photo):
    """How light the skin is: 0 is the deepest tone, 8 the lightest."""
    light, sure = photo.skin_level
    tone = float(np.interp(light, [0.45, 0.55, 0.62, 0.70, 0.78, 0.85, 0.93], [1.2, 2.5, 3.6, 4.5, 5.6, 6.8, 7.6]))
    looks.skin = 4.5 + (tone - 4.5) * sure


def measure_beard(looks, info):
    """0 is none, 1 stubble, 2 a beard. Moustache and chin are measured apart."""
    lab, f, unit = info["lab"], info["points"], 100
    skin = info["skin_lab"]

    def darkness(spots):
        picks = []
        for x, y in spots:
            x, y = int(x), int(y)
            picks.append(lab[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3))
        L = np.median(np.concatenate(picks)[:, 0])
        return (skin[0] - L) / max(skin[0] - info["hair_lab"][0] if "hair_lab" in info else 0.35, 0.12)
    chin = darkness([f[i] for i in (199, 200, 208, 428, 201, 421)] + [f[152] + (0, -7)])
    lip = darkness([(f[i] + f[j]) / 2 for i, j in ((37, 98), (267, 327), (39, 98), (269, 327))])
    jaw = darkness([f[i] for i in (135, 364, 210, 430, 192, 416)])
    level = lambda d: 0 if d < 0.17 else (1 if d < 0.42 else 2)
    looks.beard, looks.moustache = level(chin * 0.6 + jaw * 0.4), level(lip)
    if looks.woman:
        looks.beard = looks.moustache = 0          # what looks like one is a shadow
    looks.debug_beard = (round(chin, 2), round(lip, 2), round(jaw, 2))


def measure_glasses(looks, photo, middle, wide, tilt):
    """Lays frames of many sizes over the eyes and checks if there are lines there.

    A frame counts when a thin dark line follows most of its lower half around both
    eyes and crosses the nose. Skin next to it shows how strong a line by chance is.
    """
    size, unit = 340, 300.0                     # 300 pixels are one face width
    gx, gy = np.meshgrid((np.arange(size) - 170) / unit, (np.arange(size) - 130) / unit)
    c, s = np.cos(tilt), np.sin(tilt)
    x, y = middle[0] + (gx * c - gy * s) * wide, middle[1] + (gx * s + gy * c) * wide
    face = ((photo.face[:, :2] - middle[:2]) @ np.array([[c, -s], [s, c]])) / wide * unit + (170, 130)
    grey = cv2.cvtColor(sample(photo.image, x, y), cv2.COLOR_BGR2GRAY).astype(np.float32)
    grey = cv2.GaussianBlur(grey, (0, 0), 2.2)
    dark = cv2.morphologyEx(grey, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))) - grey
    dark = cv2.dilate(dark, np.ones((5, 5)))    # the frame may be a little off
    eyes = [face[EYE[n]].mean(axis=0) for n in ("near", "far")]
    apart = np.linalg.norm(eyes[1] - eyes[0])
    cheeks = np.concatenate([dark[int(face[i][1]) - 9:int(face[i][1]) + 10, int(face[i][0]) - 9:int(face[i][0]) + 10].ravel() for i in (151, 108, 337, 205, 425)])
    noise = np.median(cheeks) + 1.4826 * np.median(np.abs(cheeks - np.median(cheeks))) + 1.0
    best = (0.0, None)
    turn = np.radians(np.arange(-20, 201, 10))   # the lower half and both sides
    cs, sn = np.cos(turn), np.sin(turn)
    for a in (0.30, 0.34, 0.38, 0.42, 0.46):
        for b in (0.20, 0.25, 0.30, 0.35, 0.40):
            for drop in (0.02, 0.08, 0.14):
                shape = np.stack([np.sign(cs) * np.abs(cs) ** 0.72 * a, np.sign(sn) * np.abs(sn) ** 0.72 * b + drop], axis=1) * apart
                follow = []
                for eye, way in zip(eyes, (-1, 1)):
                    q = eye + shape * (way, 1)
                    follow.append(sample(dark, q[:, 0][None], q[:, 1][None])[0])
                low = min((np.minimum(f, noise * 4) > noise * 1.6).mean() for f in follow)
                power = min(np.median(f) for f in follow) / noise
                value = low * min(power, 4.0)
                if value > best[0]:
                    best = (value, (a, b, drop, low, power))
    # The clearest sign: a line down each side of the nose, from the brow to the nostril.
    thin = cv2.morphologyEx(grey, cv2.MORPH_CLOSE, np.ones((1, 19), np.uint8)) - grey
    sides = []
    for inner, way in ((133, 1), (362, -1)):
        top, low = int(face[inner][1] - apart * 0.10), int(face[inner][1] + apart * 0.24)
        x0, x1 = sorted((int(face[inner][0] - way * apart * 0.02), int(face[inner][0] + way * apart * 0.20)))
        rows = thin[top:low, x0:x1].max(axis=1)
        sides.append(float((rows > noise * 1.9).mean()))
    line = min(sides)
    looks.debug_glasses = (round(best[0], 2), round(line, 2), round(max(sides), 2), round(float(noise), 1))
    looks.glasses = bool(best[0] > 0.8 or best[0] + 2 * line > 2.2)
    # Sunglasses: both eyes sit in an even, dark patch.
    skin_level = np.median(np.concatenate([grey[int(face[i][1]) - 5:int(face[i][1]) + 6, int(face[i][0]) - 5:int(face[i][0]) + 6].ravel() for i in (205, 425, 4)]))
    lens = [grey[int(e[1] - apart * 0.10):int(e[1] + apart * 0.16), int(e[0] - apart * 0.22):int(e[0] + apart * 0.22)] for e in eyes]
    looks.shades = bool(all(q.size and np.percentile(q, 75) < skin_level * 0.62 for q in lens))
    looks.glasses = looks.glasses or looks.shades
    looks.glasses_size = (0.185, 0.150)
    if looks.glasses and best[1]:
        a, b = best[1][:2]
        real = apart / unit
        looks.glasses_size = (float(np.clip(a * real, 0.145, 0.205)), float(np.clip(b * real * 1.05, 0.105, 0.175)))


def measure_head(looks, photo):
    points, middle, wide, tilt = straighten(photo.face)
    looks.face = even_out(points)
    hair, info = find_hair(photo, middle, wide, tilt)
    if "lab" not in info:
        info["lab"] = colour.to_lab(cv2.GaussianBlur(info["crop"], (0, 0), 1.2)).astype(np.float32)
        info["skin_lab"] = np.median(info["lab"][info["skin"]], axis=0)
    no_hair(looks)
    measure_hair(looks, hair, info)
    looks.hair_style = hair_style(looks)
    measure_skin(looks, photo)
    measure_beard(looks, info)
    measure_glasses(looks, photo, middle, wide, tilt)
    looks.eye_colour = np.array([0.36, 0.045, 0.055])
    return hair, info

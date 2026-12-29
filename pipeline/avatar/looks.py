"""Step 2 of an avatar: what does this person look like?

The photo is only measured here, never copied into the game. The result is a set of
"looks": the shape of the face and hair, glasses, beard, skin, and the colours and
patterns of the clothes. The drawing code then makes a clean character from them.
"""
import cv2
import numpy as np

from . import colour, parts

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
        self.cap = self.scarf = None                 # their colours
        self.bare, self.feet = False, "SHOES"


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


def close_mouth(points):
    """Many people smile in a photo. The fighter starts with a closed mouth."""
    gap = points[14, 1] - points[13, 1]
    if gap > 0.015:
        low = [375, 321, 405, 314, 17, 84, 181, 91, 146, 14, 87, 178, 317, 402, 95, 88, 324, 318, 78, 308]
        share = np.interp(np.abs(points[low, 0] - points[13, 0]), [0.0, 0.17], [1.0, 0.45])
        points[low, 1] -= gap * share
    return points


def find_hair(photo, middle, wide, tilt):
    """Which pixels are hair, as a mask around the head, and what else there is.

    Everything is on a straightened grid of 2.6 x 4.2 face widths, 100 pixels per face
    width, with the middle of the face at (130, 130).
    """
    size = 100
    gx, gy = np.meshgrid((np.arange(260) - 130) / size, (np.arange(420) - 130) / size)
    c, s = np.cos(tilt), np.sin(tilt)
    x, y = middle[0] + (gx * c - gy * s) * wide, middle[1] + (gx * s + gy * c) * wide
    crop = sample(photo.image, x, y)
    person, kinds = sample(photo.mask.astype(np.float32), x, y), sample(photo.parts, x, y)
    outside = (x < 0) | (y < 0) | (x >= photo.mask.shape[1]) | (y >= photo.mask.shape[0])
    person[outside], kinds[outside] = 0, 0
    face2 = ((photo.face[:, :2] - middle[:2]) @ np.array([[c, -s], [s, c]])) / wide * size + 130
    face = np.zeros(person.shape, np.uint8)
    cv2.fillPoly(face, [face2[OVAL].astype(np.int32)], 1)
    brow = min(face2[BROW["near"], 1].min(), face2[BROW["far"], 1].min())
    lab = colour.to_lab(cv2.GaussianBlur(crop, (0, 0), 1.2)).astype(np.float32)
    ys, xs = np.mgrid[0:420, 0:260]
    hair = (kinds[..., 2] > 0.5) & (kinds[..., 2] > kinds[..., 1]) & (person > 0.15)
    hair &= ~((face > 0) & (ys > brow + 4) & (np.abs(xs - 130) < 38))         # brows and beards are something else
    hair = cv2.morphologyEx(hair.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
    hair = cv2.morphologyEx(hair, cv2.MORPH_CLOSE, np.ones((7, 7)))
    # Only what hangs together with the head is hair, not that of somebody behind.
    count, labels, stats, _ = cv2.connectedComponentsWithStats(hair)
    near = cv2.dilate(face, np.ones((31, 31), np.uint8)) > 0
    keep = [k for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 120 and (near & (labels == k)).any()]
    hair = np.isin(labels, keep)
    skin = (kinds[..., 0] > 0.7) & (face > 0)
    info = {"crop": crop, "person": person, "parts": kinds, "face": face, "chin": face2[152, 1], "top": face2[10, 1], "brow": brow, "points": face2, "lab": lab,
            "skin_lab": np.median(lab[skin], axis=0) if skin.sum() > 50 else photo.skin}
    core = cv2.erode(hair.astype(np.uint8), np.ones((5, 5))) > 0
    if core.sum() < 80:
        core = hair
    if core.any():
        # The part in the light: that is the colour people would name.
        sure = core & (kinds[..., 2] > 0.8) & (person > 0.8)
        own = lab[sure if sure.sum() > 80 else core]
        low, high = np.percentile(own[:, 0], [42, 84])
        info["hair_lab"] = np.median(own[(own[:, 0] >= low) & (own[:, 0] <= high)], axis=0)
    return hair, info


STYLES = {False: ("SHORT", "SHOULDER", "LONG", "BUN", "SCARF", "NONE"), True: ("LONG", "SHOULDER", "TIED", "PONYTAIL", "BUN", "SHORT", "SCARF", "NONE")}


def no_hair(looks):
    """What is drawn when the photo shows no hair and the player chooses some anyway."""
    looks.hair, looks.cap, looks.styles = False, None, {True: "NONE", False: "NONE"}
    looks.hair_colour = np.array([0.24, 0.0, 0.0])
    looks.hair_thick = np.where(np.abs(ANGLES) < np.radians(100), 0.10, 0.06)
    x = np.arange(-46, 47, 4) / 100
    looks.hairline = np.stack([x, -0.50 + 0.9 * x ** 2], axis=1)
    looks.hair_shine, looks.hair_mask = np.full((260, 260), 120, np.uint8), np.zeros((260, 260), np.uint8)


def measure_cover(looks, info):
    """A head scarf or a cap: cloth above the forehead."""
    looks.cap = looks.scarf = None
    ys, xs = np.mgrid[0:420, 0:260]
    skin, cloth, hair = (info["parts"][..., k] for k in range(3))
    there = info["person"] > 0.3
    crown = there & (np.abs(xs - 130) < 34) & (ys < info["brow"] - 12) & (ys > info["brow"] - 78)
    looks.debug_cover = (0.0, 0.0, 0.0)
    if crown.sum() < 300:
        return
    above = float((cloth[crown] > np.maximum(hair[crown], 0.40)).mean())
    # A scarf goes all the way around: over the head, along both cheeks and under the chin,
    # in one colour. The model often takes a black one for hair.
    chin, mouth = int(info["chin"]), int(info["points"][13, 1])
    under = (np.abs(xs - 130) < 14) & (ys > chin + 6) & (ys < chin + 22)
    open_skin = float((skin[under] > 0.4).mean())
    colours, cover = [np.median(info["lab"][under], axis=0)], []
    for way in (-1, 1):
        side = (np.abs((xs - 130) * way - 56) < 8) & (ys > mouth - 25) & (ys < chin)
        cover.append(float((np.maximum(cloth[side], hair[side]) > 0.45).mean()))
        colours.append(np.median(info["lab"][side], axis=0))
    top = there & (np.abs(xs - 130) < 30) & (ys < info["top"] - 2) & (ys > info["top"] - 22)
    if top.sum() > 100:
        colours.append(np.median(info["lab"][top], axis=0))
    apart = max(np.linalg.norm((c - colours[0]) * (0.7, 1.5, 1.5)) for c in colours[1:])
    looks.debug_cover = (round(above, 2), round(open_skin, 2), [round(c, 2) for c in cover], round(float(apart), 2))
    from_skin = np.linalg.norm((colours[0] - info["skin_lab"]) * (0.7, 1.5, 1.5))
    if open_skin < 0.25 and from_skin > 0.045 and ((min(cover) > 0.6 and apart < 0.13) or (min(cover) > 0.25 and apart < (0.20 if above > 0.3 else 0.06))):
        spot = there & (cloth + hair > 0.6) & (ys < chin + 40)
        looks.scarf = np.median(info["lab"][spot], axis=0)
    elif above > 0.5:
        # The colour of most of it, not of the sign on the front.
        own = info["lab"][crown & (cloth > 0.5)].astype(np.float32)
        cv2.setRNGSeed(1)
        _, labels, centres = cv2.kmeans(own, 3, None, (3, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS)
        looks.cap = centres[np.bincount(labels[:, 0], minlength=3).argmax()].astype(float)


def measure_hair(looks, hair, info):
    measure_cover(looks, info)
    ys, xs = np.mgrid[0:420, 0:260]
    crown = (np.abs(xs - 130) < 42) & (ys < info["top"] - 2) & (info["person"] > 0.5)
    looks.debug_crown = round(float(hair[crown].mean()), 2) if crown.any() else 0.0
    looks.hair = bool(hair.sum() > 250) and (looks.debug_crown > 0.22 or looks.cap is not None)
    if not looks.hair:
        if looks.scarf is not None:
            looks.styles, looks.hair_colour = {True: "SCARF", False: "SCARF"}, looks.scarf
        return
    cx, cy = 130.0, 130 + SKULL["y"] * 100
    full = hair | (info["parts"][..., 1] > 0.5) if looks.cap is not None else hair
    reach = []
    for a in ANGLES:
        r = np.arange(20, 200)
        x, y = (cx + np.sin(a) * r).astype(int), (cy - np.cos(a) * r).astype(int)
        good = (x >= 0) & (x < 260) & (y >= 0) & (y < 420)
        line = np.zeros(len(r), bool)
        line[good] = full[y[good], x[good]]
        skull = 100 / np.hypot(np.sin(a) / SKULL["wide"], np.cos(a) / SKULL["tall"])
        reach.append((r[np.flatnonzero(line)[-1]] / skull - 1) if line.any() else 0.0)
    reach = np.array(reach)
    # Below the ears the outline no longer tells how thick the hair is.
    top = np.abs(ANGLES) < np.radians(100)
    side = np.median(reach[(np.abs(ANGLES) > np.radians(60)) & top])
    crown = np.abs(ANGLES) < np.radians(40)
    looks.debug_reach = (round(float(np.median(reach[crown])), 2), round(float(side), 2), round(float(reach[crown].max()), 2))
    # A bun on top of the head would make the whole head larger.
    bun = reach[crown].max() > np.median(reach[top]) + 0.32 and reach[crown].max() > 0.42
    if bun:
        reach = np.minimum(reach, np.median(reach[top]) + 0.06)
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
    looks.hair_colour = info["hair_lab"]
    looks.styles = {woman: find_style(looks, hair, info, bun, float(side), woman) for woman in (True, False)}
    if looks.scarf is not None:
        looks.styles, looks.hair_colour = {True: "SCARF", False: "SCARF"}, looks.scarf
    # Light and dark inside the hair, for its shine and waves.
    grey = cv2.GaussianBlur(info["lab"][..., 0], (0, 0), 1.6)
    grey = grey - cv2.GaussianBlur(grey, (0, 0), 14)
    low, high = np.percentile(grey[hair], [8, 94])
    shine = np.clip((grey - low) / max(high - low, 0.01), 0, 1)
    shine[~hair] = 0.45
    looks.hair_shine = (shine[:260] * 255).astype(np.uint8)
    looks.hair_mask = (hair[:260] * 255).astype(np.uint8)


def find_style(looks, hair, info, bun, side, woman):
    """The nearest of the drawn hair styles, from where there is hair below the ears."""
    chin = int(info["chin"])
    below = hair[chin:min(chin + 150, 420)]
    lengths = []
    for way in (-1, 1):
        half = below[:, 130:] if way > 0 else below[:, :131][:, ::-1]
        rows = half[:, 18:115].sum(axis=1) > 5
        gap = np.flatnonzero(~rows)
        lengths.append(int(gap[0]) if len(gap) else len(rows))
    cheeks = [hair[int(info["points"][13, 1]) - 8:chin, 130 + way * 40:130 + way * 66:way].any(axis=1).mean() for way in (-1, 1)]
    looks.debug_lengths = (lengths, [round(float(c), 2) for c in cheeks], round(below.sum() / 1e4, 2))
    longest, both = max(lengths), min(lengths)
    if not woman:
        if longest > 25 and both > 8:
            return "LONG" if longest > 85 else "SHOULDER"
        return "SHORT"
    if longest > 14 and (both > 4 or (below.sum() > 3200 and min(cheeks) > 0.3) or (max(cheeks) > 0.8 and longest < 45)):
        return "LONG" if longest > 62 else "SHOULDER"
    if longest > 45:
        return "PONYTAIL"                    # hair on one side only, the other side is free
    if min(cheeks) > 0.55 and side < 0.6:
        return "SHOULDER"                    # a bob: next to the cheeks, down to the chin
    if bun:
        return "BUN"
    # Short hair stands out around the head. Combed back and tied, it lies flat.
    return "SHORT" if side > 0.20 or np.median(looks.hair_thick[np.abs(ANGLES) < np.radians(50)]) > 0.30 or side < 0.06 else "TIED"


def close_points(photo):
    """The points of the face on the close picture of it (see photo.close_up)."""
    left, right = photo.face[234, :2], photo.face[454, :2]
    along = (right - left) / 300
    back = np.linalg.inv(np.array([[along[0], -along[1]], [along[1], along[0]]]))
    return (photo.face[:, :2] - (left + right) / 2) @ back.T + (170, 130)


def measure_beard(looks, photo):
    """0 is none, 1 stubble, 2 a beard. A beard is darker than the cheeks and has less colour."""
    lab, f = colour.to_lab(cv2.GaussianBlur(photo.close, (0, 0), 2.5)), close_points(photo)

    def spot(names, dy=0):
        out = []
        for i in names:
            x, y = int(np.clip(f[i, 0], 6, 333)), int(np.clip(f[i, 1] + dy, 6, 333))
            out.append(lab[y - 5:y + 6, x - 5:x + 6].reshape(-1, 3))
        return np.median(np.concatenate(out), axis=0)
    cheek = (spot((50, 117, 101)) + spot((280, 346, 330))) / 2

    def grown(at):
        return float(cheek[0] - at[0] + 0.35 * (1 - np.hypot(at[1], at[2]) / max(np.hypot(cheek[1], cheek[2]), 0.02)))
    chin, lip = grown(spot((199, 200, 175))), grown((spot((92,), -8) + spot((322,), -8)) / 2)
    looks.debug_beard = (round(chin, 2), round(lip, 2))
    full = chin + lip / 2 > 0.46                   # a beard is dark, and nearly always has a moustache
    lip = max(lip, chin * 0.8)
    looks.grown = (2 if full else 1 if chin > 0.17 else 0, 0 if lip < 0.15 else 1 if lip < 0.30 or not full else 2)
    looks.beard, looks.moustache = (0, 0) if looks.woman else looks.grown          # on a woman it is a shadow


def measure_glasses(looks, photo):
    """Glasses or sunglasses, and how large they are."""
    none, clear, dark = parts.glasses(photo.close)
    looks.debug_glasses = (round(float(none), 2), round(float(clear), 2), round(float(dark), 2))
    looks.glasses = bool(none < 0.60)
    looks.shades = bool(looks.glasses and dark > clear)
    looks.glasses_size = (0.195, 0.150) if looks.shades else (0.185, 0.150)
    if not looks.glasses or looks.shades:
        return
    # Lay frames of many sizes over the eyes: which one has dark lines under it?
    face = close_points(photo)
    grey = cv2.GaussianBlur(cv2.cvtColor(photo.close, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 2.2)
    lines = cv2.morphologyEx(grey, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))) - grey
    lines = cv2.dilate(lines, np.ones((5, 5)))    # the frame may be a little off
    eyes = [face[EYE[n]].mean(axis=0) for n in ("near", "far")]
    apart = np.linalg.norm(eyes[1] - eyes[0])
    noise = max(float(np.median(lines)), 1.0)
    turn = np.radians(np.arange(-20, 201, 10))   # the lower half and both sides
    cs, sn = np.cos(turn), np.sin(turn)
    best = (0.0, 0.40, 0.32)
    for a in (0.30, 0.34, 0.38, 0.42, 0.46):
        for b in (0.20, 0.25, 0.30, 0.35, 0.40):
            for drop in (0.02, 0.08, 0.14):
                shape = np.stack([np.sign(cs) * np.abs(cs) ** 0.72 * a, np.sign(sn) * np.abs(sn) ** 0.72 * b + drop], axis=1) * apart
                follow = [sample(lines, (eye + shape * (way, 1))[:, 0][None], (eye + shape * (way, 1))[:, 1][None])[0] for eye, way in zip(eyes, (-1, 1))]
                value = min((np.minimum(f, noise * 4) > noise * 1.6).mean() for f in follow) * min(min(np.median(f) for f in follow) / noise, 4.0)
                if value > best[0]:
                    best = (value, a, b)
    real = apart / 300
    looks.glasses_size = (float(np.clip(best[1] * real, 0.155, 0.205)), float(np.clip(best[2] * real * 1.05, 0.115, 0.175)))


def measure_head(looks, photo):
    points, middle, wide, tilt = straighten(photo.face)
    looks.face = close_mouth(even_out(points))
    hair, info = find_hair(photo, middle, wide, tilt)
    no_hair(looks)
    measure_hair(looks, hair, info)
    looks.hair_style = looks.styles[looks.woman]
    looks.skin = photo.tone
    measure_beard(looks, photo)
    measure_glasses(looks, photo)
    looks.eye_colour = np.array([0.36, 0.045, 0.055])
    return hair, info

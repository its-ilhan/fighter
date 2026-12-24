"""Step 2b of an avatar: measure the clothes and the build.

Each piece of clothing becomes a small map of which colour goes where, with at most
four clean colours. Light and folds from the photo are taken out, so a stripe or check
stays crisp however bad the photo was.
"""
import cv2
import numpy as np

from . import colour
from .looks import sample, skin_of

# How many cells each map has: about one per game pixel, twice as fine.
CELLS = {"torso": (84, 52), "upper_arm": (40, 24), "forearm": (38, 20), "thigh": (58, 30), "shin": (56, 26)}
OVER = 0.18
FROM, TO = -0.10, 1.30          # the torso map runs from above the shoulders to the crotch


def reach(mask, x, y, dx, dy, limit):
    """How far the person goes from a point in one direction."""
    steps = np.arange(0, limit, 0.5)
    line = sample(mask, (x + dx * steps)[None], (y + dy * steps)[None])[0] > 0.5
    gap = np.flatnonzero(~line)
    return float(steps[gap[0]]) if len(gap) else float(limit)


def limb_grid(photo, a, b, outer, limit_out, limit_in, cells):
    """Photo positions along one arm or leg part, and its width at each point."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = b - a
    length = max(4.0, np.linalg.norm(along))
    along = along / length
    across = np.array([along[1], -along[0]])
    ts = np.linspace(-OVER, 1 + OVER, cells[0])
    mask = photo.mask.astype(np.float32)
    half, shift = [], []
    for t in ts:
        x, y = a + along * length * np.clip(t, -0.05, 1.05)
        out = reach(mask, x, y, across[0] * outer, across[1] * outer, limit_out)
        inn = min(reach(mask, x, y, -across[0] * outer, -across[1] * outer, limit_in), max(out * 1.15, limit_in * 0.45))
        half.append(max(2.0, (out + inn) / 2))
        shift.append(outer * (out - inn) / 2)
    k = np.ones(11) / 11
    half = np.convolve(np.pad(half, 5, mode="edge"), k, "valid")
    shift = np.convolve(np.pad(shift, 5, mode="edge"), k, "valid")
    s = np.linspace(-0.88, 0.88, cells[1])
    off = shift[:, None] + s[None] * half[:, None]
    x = a[0] + along[0] * length * ts[:, None] + across[0] * off
    y = a[1] + along[1] * length * ts[:, None] + across[1] * off
    return x, y, half


def row_edges(mask, y, near):
    line = mask[int(np.clip(round(y), 0, mask.shape[0] - 1))] > 0.5
    near = int(np.clip(near, 0, len(line) - 1))
    if not line[near]:
        spots = np.flatnonzero(line)
        if not len(spots):
            return near - 1.0, near + 1.0
        near = spots[np.abs(spots - near).argmin()]
    left = near - np.argmax(~line[near::-1]) if (~line[near::-1]).any() else 0
    right = near + np.argmax(~line[near:]) if (~line[near:]).any() else len(line) - 1
    return float(left), float(right)


def torso_grid(photo, cells):
    p = photo.points
    chest, hips = (p["n_shoulder"] + p["f_shoulder"]) / 2, (p["n_hip"] + p["f_hip"]) / 2
    wide = max(10.0, p["f_shoulder"][0] - p["n_shoulder"][0])
    tall = max(10.0, hips[1] - chest[1])
    ts = np.linspace(FROM, TO, cells[0])
    half = []
    for t in ts:
        y, middle = chest[1] + tall * t, chest[0] + (hips[0] - chest[0]) * t
        l, r = row_edges(photo.mask, y, middle)
        half.append(((middle - l) + (r - middle)) / 2 if max(middle - l, r - middle) < wide * 0.72 else np.nan)
    half = np.array(half)
    low = ~np.isnan(half) & (ts > 0.35) & (ts < 1.1)
    typical = np.median(half[low]) if low.sum() > 5 else wide * 0.47
    guess = np.interp(ts, [0.0, 0.15, 0.55, 1.3], [wide * 0.52, wide * 0.50, typical, typical])
    half = np.where(np.isnan(half) | (ts < 0.2), guess, half)
    half = np.convolve(np.pad(half, 5, mode="edge"), np.ones(11) / 11, "valid")
    s = np.linspace(-0.90, 0.90, cells[1])
    x = (chest[0] + (hips[0] - chest[0]) * ts)[:, None] + s[None] * half[:, None]
    y = np.repeat((chest[1] + tall * ts)[:, None], cells[1], axis=1)
    return x, y, half, wide


def pick(photo, soft, x, y):
    """Average colours around each cell, without the wall behind."""
    weight = sample(cv2.GaussianBlur(photo.solid, (0, 0), soft), x, y)
    return sample(cv2.GaussianBlur(photo.lab * photo.solid[..., None], (0, 0), soft), x, y) / np.maximum(weight, 0.02)[..., None]


def is_skin(lab, skin_lab):
    """1 where a colour is the person's skin in any light, 0 where it is cloth."""
    L, C, h = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), np.arctan2(lab[..., 2], lab[..., 1])
    sC, sh = np.hypot(skin_lab[1], skin_lab[2]), np.arctan2(skin_lab[2], skin_lab[1])
    turn = np.abs((h - sh + np.pi) % (2 * np.pi) - np.pi)
    good = (turn < 0.40) & (np.abs(C - sC) < 0.045 + sC * 0.25) & (np.abs(L - skin_lab[0]) < 0.20) & (C > 0.028)
    return good.astype(np.float32)


def skin_rows(part, cloth, skin_lab):
    """For each row of a limb: is it nearer to skin (1) or to this cloth (0)?"""
    weight = np.array([0.45, 1.5, 1.5])
    rows = np.median(part[:, part.shape[1] // 5:-part.shape[1] // 5], axis=1)
    to_skin = np.linalg.norm((rows - skin_lab) * weight, axis=1)
    to_cloth = np.linalg.norm((rows - cloth) * weight, axis=1)
    turn = np.arccos(np.clip(np.cos(np.arctan2(rows[:, 2], rows[:, 1]) - np.arctan2(skin_lab[2], skin_lab[1])), -1, 1))
    strength, usual = np.hypot(rows[:, 1], rows[:, 2]), np.hypot(skin_lab[1], skin_lab[2])
    warm = turn < np.where(strength > usual * 1.4, 0.60, 0.42)
    coloured = strength > max(0.030, 0.62 * usual)          # white trousers are not skin
    return ((to_skin < to_cloth) & (to_cloth > 0.045) & warm & coloured).astype(np.float32)


def change_point(share):
    """Where cloth stops and skin starts, for shares of skin along a limb, and how well
    that fits. 1 = never."""
    n = len(share)
    before = np.concatenate([[0], np.cumsum(1 - share)])
    after = np.concatenate([np.cumsum(share[::-1])[::-1], [0]])
    score = before + after
    best = int(score.argmax())
    return (best / n, score[best] / n) if score[best] > score[n] + n * 0.05 else (1.0, score[n] / n)


def flatten(lab, soft):
    """Takes folds and shadows out of a cloth: only quick changes in lightness stay."""
    L = lab[..., 0].astype(np.float32)
    slow = cv2.GaussianBlur(L, (0, 0), soft, borderType=cv2.BORDER_REFLECT)
    out = lab.copy()
    out[..., 0] = np.median(L) + (L - slow) * 1.15
    return out


def few_colours(maps, most=4):
    """The main colours of a piece of clothing and, per map, which cell has which."""
    flat = [flatten(m, min(m.shape[:2]) * 0.33) for m in maps]
    cells = np.concatenate([m.reshape(-1, 3) for m in flat]).astype(np.float32)
    weight = np.array([1.0, 1.5, 1.5], np.float32)
    cv2.setRNGSeed(1)
    _, labels, centres = cv2.kmeans(cells * weight, most + 1, None, (3, 40, 1e-4), 4, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(labels[:, 0], minlength=most + 1) / len(labels)
    groups = [[c, s] for c, s in zip(centres, share)]
    while len(groups) > 1:
        # Colours that are nearly the same are one colour with noise on it.
        best = min(((np.linalg.norm(a[0] - b[0]) * (1.0 if min(a[1], b[1]) > 0.05 else 0.35), i, j)
                    for i, a in enumerate(groups) for j, b in enumerate(groups) if i < j), key=lambda v: v[0])
        if best[0] > 0.062:
            break
        a, b = groups[best[1]], groups[best[2]]
        total = a[1] + b[1]
        groups[best[1]] = [(a[0] * a[1] + b[0] * b[1]) / total, total]
        groups.pop(best[2])
    groups.sort(key=lambda g: -g[1])
    groups = groups[:most]
    centres = np.array([g[0] for g in groups])
    out = []
    for m in flat:
        near = np.linalg.norm(m[:, :, None] * weight - centres[None, None], axis=3).argmin(axis=2).astype(np.uint8)
        out.append(tidy(near, len(centres)))
    colours = centres / weight
    # A pattern should read from a distance: push its colours apart.
    middle = (colours * np.array([g[1] for g in groups])[:, None]).sum(axis=0) / sum(g[1] for g in groups)
    colours = middle + (colours - middle) * 1.30
    return np.array([colour.vivid(c) for c in colours]), np.array([g[1] for g in groups]), out, centres / weight


def tidy(labels, count):
    """Removes single stray cells."""
    votes = np.stack([cv2.blur((labels == k).astype(np.float32), (3, 3)) for k in range(count)])
    lonely = np.take_along_axis(votes, labels[None].astype(int), 0)[0] < 0.23
    return np.where(lonely, votes.argmax(axis=0), labels).astype(np.uint8)


def inner(part, start, end):
    """The clean middle of a map, with its own rows repeated towards the ends."""
    n = len(part)
    a, b = int(n * start), max(int(n * start) + 6, int(n * end))
    piece = part[a:b]
    rows = np.abs((np.arange(n) - a) % (2 * len(piece)) - np.where((np.arange(n) - a) % (2 * len(piece)) >= len(piece), 2 * len(piece) - 1, 0))
    return piece[rows.astype(int)]


class Cloth:
    """One piece of clothing: its colours and its pattern.

    kind is "plain", "stripes" (along or around the limb), "checks" or "print".
    Stripes and checks are drawn fresh, a print keeps its own map of colours.
    """

    def __init__(self, parts, scale, colours=None, skin_lab=None, hands=False):
        self.hands = hands            # hands may hang in front of this
        self.kind, self.maps, self.period, self.along = "plain", {}, 7.0, True
        if parts is None:
            self.colours = colours
            return
        names, maps = list(parts), list(parts.values())
        self.colours, self.share, labels, raw = few_colours(maps)
        if len(self.colours) == 1:
            return
        across, down, wave_across, wave_down = self.waves(names, maps)
        contrast = float(np.ptp(raw[self.share > 0.10][:, 0])) if (self.share > 0.10).sum() > 1 else 0.0
        self.debug = (round(across, 2), round(down, 2), round(wave_across, 1), round(wave_down, 1), round(contrast, 3))
        labels = self.without_folds(labels, raw, skin_lab)
        if len(self.colours) == 1:
            return
        dark = int(np.argmin(self.colours[:, 0]))
        spread = np.ptp(self.colours[:, 0])
        rhythm = max(across, down) > 4.6 and (wave_across if across >= down else wave_down) < 7.8
        if contrast > 0.10 and rhythm:
            both = self.crossing(names, maps) > 0.42
            self.kind = "checks" if both else "stripes"
            self.along = across >= down
            wave = wave_across if across >= down else wave_down
            self.period = float(np.clip(wave, 4.0, 13.0))
            light = int(np.argmax(self.colours[:, 0]))
            main = int(np.argmax(self.share))
            base = main if main != light else dark
            line = light if base != light else dark
            strong = np.hypot(self.colours[:, 1], self.colours[:, 2])
            rest = [k for k in range(len(self.colours)) if k not in (base, line)]
            accent = max(rest, key=lambda k: strong[k]) if rest else line
            a, b = self.colours[base].copy(), self.colours[line].copy()
            # Lines have to stand out from the cloth.
            need = 0.42 - abs(b[0] - a[0])
            if need > 0:
                way = 1 if b[0] > a[0] else -1
                b[0], a[0] = np.clip(b[0] + way * need * 0.7, 0.2, 0.95), np.clip(a[0] - way * need * 0.3, 0.2, 0.95)
            self.line_share = float(np.clip(self.share[line] / max(self.share[line] + self.share[base], 0.01), 0.22, 0.5))
            self.colours = np.array([a, a * 0.52 + b * 0.48, b, self.accent(maps, a * 0.45 + b * 0.55)])
        else:
            self.colours, self.share = self.flat_colours, self.flat_share
            if len(self.colours) > 1:
                self.kind = "print"
                # The second colour has to be seen from a distance.
                for k in range(1, len(self.colours)):
                    gap = self.colours[k][0] - self.colours[0][0]
                    if abs(gap) < 0.11 and np.linalg.norm(self.colours[k][1:] - self.colours[0][1:]) < 0.10:
                        self.colours[k][0] = np.clip(self.colours[0][0] + (0.11 if gap >= 0 else -0.11), 0.2, 0.95)
                self.maps = dict(zip(names, labels))

    def without_folds(self, labels, raw, skin_lab):
        """Leaves only colours that belong to the cloth.

        A fold, a patch of sunlight or an arm in front of the shirt makes a few large
        blots. A real print is busy: its colours change every few cells.
        """
        main = int(np.argmax(self.share))
        keep = []
        for k in range(len(raw)):
            if k == main:
                keep.append(True)
                continue
            edge = cells = 0
            for m in labels:
                mine = m == k
                cells += mine.sum()
                inner_ = cv2.erode(mine.astype(np.uint8), np.ones((3, 3), np.uint8))
                edge += mine.sum() - inner_.sum()
            busy = edge / max(cells, 1)
            same_hue = np.linalg.norm(raw[k][1:] - raw[main][1:]) < 0.045
            darker = raw[k][0] < raw[main][0]
            arm = skin_lab is not None and is_skin(raw[k], skin_lab) > 0.5 and is_skin(raw[main], skin_lab) < 0.5 and self.share[k] < 0.4
            if self.hands and skin_lab is not None and self.share[k] < 0.2:
                turn = np.arctan2(raw[k][2], raw[k][1]) - np.arctan2(skin_lab[2], skin_lab[1])
                arm |= bool(np.cos(turn) > 0.85 and np.hypot(*raw[k][1:]) > 0.025)
            # A blot at the end of a leg is a shoe or the hem of the shirt.
            inside = sum((m == k)[int(len(m) * 0.25):int(len(m) * 0.75)].sum() for m in labels) / max(cells, 1)
            arm |= self.share[k] < (0.09 if self.hands else 0.04)          # too little to be part of a pattern
            keep.append(not arm and (inside > 0.2 or self.share[k] > 0.25) and busy > (0.80 if same_hue and darker else 0.62 if same_hue else 0.45))
        keep = np.array(keep)
        new = np.cumsum(keep) - 1
        table = np.array([new[k] if keep[k] else new[main] for k in range(len(keep))], np.uint8)
        self.flat_colours, self.flat_share = self.colours[keep], self.share[keep]
        return [table[m] for m in labels]

    def accent(self, maps, other):
        """A thin coloured line in the pattern, when there is one."""
        cells = np.concatenate([m.reshape(-1, 3) for m in maps])
        strong = np.hypot(cells[:, 1], cells[:, 2])
        few = strong > np.percentile(strong, 95)
        middle = np.median(cells[few], axis=0)
        if np.hypot(middle[1], middle[2]) < np.median(strong) + 0.016 or np.hypot(middle[1], middle[2]) < 0.030:
            return other
        return colour.vivid(np.array([max(middle[0], 0.5), middle[1] * 1.5, middle[2] * 1.5]))

    def crossing(self, names, maps):
        """0 when all lines run one way, near 1 when they run both ways."""
        a = b = 0.0
        for name, m in zip(names, maps):
            if name != "torso":
                L = flatten(m, min(m.shape[:2]) * 0.33)[..., 0]
                a += np.abs(np.diff(L, axis=1)).mean()
                b += np.abs(np.diff(L, axis=0)).mean()
        self.debug += (round(float(min(a, b) / max(a, b, 1e-9)), 2),)
        return min(a, b) / max(a, b, 1e-9)

    def waves(self, names, maps):
        """How strongly the lightness repeats across and along the cloth, and how often."""
        best = {}
        for axis in (1, 0):
            power, unit, each = None, 0, []
            for name, m in zip(names, maps):
                if name == "torso":
                    continue
                L = flatten(m, min(m.shape[:2]) * 0.33)[..., 0]
                L = L - L.mean()
                n = L.shape[axis]
                window = np.hanning(n) if axis == 1 else np.hanning(n)[:, None]
                spectrum = (np.abs(np.fft.rfft(L * window, 96, axis=axis)) ** 2).mean(axis=1 - axis)
                each.append(spectrum / max(spectrum[3:30].sum(), 1e-12))
                power = each[-1] if power is None else power + each[-1]
                unit = 0.5                      # game pixels per cell
            if power is None:
                best[axis] = (0.0, 7.0)
                continue
            k = np.arange(len(power))
            ok = (k >= 6) & (k <= 28)
            peak = k[ok][power[ok].argmax()]
            around = np.median(power[ok])
            best[axis] = (float(np.sqrt(power[peak] / max(around, 1e-9))), 96 / peak * unit)
        return best[1][0], best[0][0], best[1][1], best[0][1]


def waist_of(torso, shirt, below):
    """Where the shirt ends on the torso map: trousers can sit high."""
    if below is None:
        return 0.72
    weight, n = np.array([1.0, 1.5, 1.5]), len(torso)
    if np.linalg.norm((below - shirt) * weight) < 0.12:
        return 0.72
    rows = torso[:, 6:-6]
    trousers = (np.linalg.norm((rows - below) * weight, axis=2) < np.linalg.norm((rows - shirt) * weight, axis=2)).mean(axis=1) > 0.18
    first = np.flatnonzero(trousers[int(n * 0.45):int(n * 0.72)])
    return 0.72 if not len(first) else max(0.40, 0.45 + first[0] / n - 0.03)


def measure_body(looks, photo):
    p, seen = photo.points, photo.seen
    h, w = photo.mask.shape
    photo.lab = colour.to_lab(photo.image).astype(np.float32)
    photo.solid = cv2.erode((photo.mask > 0.6).astype(np.uint8), np.ones((5, 5))).astype(np.float32)
    skin_lab = skin_of(photo)
    wide = max(10.0, p["f_shoulder"][0] - p["n_shoulder"][0])
    looks.guessed = []

    def visible(name):
        x, y = p[name]
        return seen[name] > 0.35 and -5 < x < w + 5 and y < h - 2
    eyes = (p["l_eye"][1] + p["r_eye"][1]) / 2
    hips = (p["n_hip"][1] + p["f_hip"][1]) / 2
    if visible("n_ankle") or visible("f_ankle"):
        tall = max(p["n_ankle"][1], p["f_ankle"][1]) - eyes
    else:
        tall = (hips - eyes) * 2.0
    looks.scale = 85.0 / max(tall, 20.0)              # game pixels per photo pixel
    soft = max(0.8, 0.30 / looks.scale)

    x, y, half, _ = torso_grid(photo, CELLS["torso"])
    torso = pick(photo, soft, x, y)
    looks.torso_half = half * looks.scale
    looks.shoulder = wide / 2 * looks.scale

    parts, widths = {}, {}
    middle_x = (p["n_knee"][0] + p["f_knee"][0]) / 2
    for side, outer in (("n", -1), ("f", 1)):
        j = {k: p[f"{side}_{k}"] for k in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")}
        gap = max(6.0, abs(j["knee"][0] - middle_x))
        for part, a, b, out, inn, need in (("upper_arm", "shoulder", "elbow", 0.40, 0.28, "elbow"), ("forearm", "elbow", "wrist", 0.36, 0.36, "wrist"),
                                           ("thigh", "hip", "knee", 0.48, None, "knee"), ("shin", "knee", "ankle", 0.42, None, "ankle")):
            if not visible(f"{side}_{need}"):
                continue
            x, y, half = limb_grid(photo, j[a], j[b], outer, wide * out, wide * inn if inn else gap, CELLS[part])
            parts[side, part], widths[side, part] = pick(photo, soft, x, y), half * looks.scale
    # What one side doesn't show is taken from the other side, mirrored.
    for part in ("upper_arm", "forearm", "thigh", "shin"):
        for side, other in (("n", "f"), ("f", "n")):
            if (side, part) not in parts and (other, part) in parts:
                parts[side, part], widths[side, part] = parts[other, part][:, ::-1], widths[other, part]

    def length(first, second, cloth):
        """How far a sleeve or trouser leg goes: 1 is the elbow or knee, 2 the end."""
        found = []
        for side in "nf":
            if (side, first) in parts and (side, second) in parts:
                cut = lambda m: skin_rows(m, cloth, skin_lab)[int(len(m) * 0.16):int(len(m) * 0.86)]
                found.append(change_point(np.concatenate([cut(parts[side, first]), cut(parts[side, second])])))
        if not found:
            return None
        # A hand on the hip or a bag can hide one side: the clearer one counts.
        best = max(fit for _, fit in found)
        return 2 * float(np.mean([where for where, fit in found if fit > best - 0.04]))
    chest_cloth = np.median(torso[int(len(torso) * 0.22):int(len(torso) * 0.6), 8:-8].reshape(-1, 3), axis=0)
    tops = [parts[s, "thigh"][int(CELLS["thigh"][0] * 0.16):int(CELLS["thigh"][0] * 0.42)].reshape(-1, 3) for s in "nf" if (s, "thigh") in parts]
    looks.sleeve = length("upper_arm", "forearm", chest_cloth)
    looks.leg = length("thigh", "shin", np.median(np.concatenate(tops), axis=0)) if tops else None
    if looks.sleeve is None:
        looks.sleeve = 0.55
        looks.guessed.append("ARMS")
    looks.sleeve = float(np.clip(looks.sleeve, 0.35, 2.0)) if looks.sleeve > 0.12 else 0.0
    if looks.leg is None:
        looks.leg = 2.0
    looks.leg = float(np.clip(looks.leg, 0.45, 2.0))

    # A long shirt, kameez or panjabi hangs over the legs: find where its colour ends.
    looks.hem = 0.0
    thighs = [parts[s, "thigh"] for s in "nf" if (s, "thigh") in parts]
    shins = [parts[s, "shin"] for s in "nf" if (s, "shin") in parts]
    belly = np.median(torso[int(len(torso) * 0.42):int(len(torso) * 0.66)].reshape(-1, 3), axis=0)
    if thighs and shins:
        legs = np.concatenate([np.mean([np.median(t[int(len(t) * 0.14):int(len(t) * 0.86)], axis=1) for t in thighs], axis=0),
                               np.mean([np.median(t[int(len(t) * 0.14):int(len(t) * 0.86)], axis=1) for t in shins], axis=0)])
        weight = np.array([0.7, 1.6, 1.6])
        low = np.median(legs[int(len(legs) * 0.62):int(len(legs) * (0.98 if looks.leg > 1.6 else 0.75))], axis=0)
        if np.linalg.norm((belly - low) * weight) > 0.075:
            like_top = np.linalg.norm((legs - belly) * weight, axis=1) < np.linalg.norm((legs - low) * weight, axis=1)
            cut = change_point(1 - like_top.astype(np.float32))[0]
            if 0.10 < cut < 0.95 and like_top[:max(2, int(cut * len(legs)))].mean() > 0.75:
                looks.hem = float(cut * 2)
    measure_lower(looks, photo, wide, skin_lab, visible("n_ankle") and visible("f_ankle"))

    # Colours: the top with its sleeves, then the bottom. The ends of each map can
    # show a hand, a foot or the next piece of clothing, so they are left out.
    top = {"torso": inner(torso, 0.17, waist_of(torso, chest_cloth, np.median(np.concatenate(tops), axis=0) if tops else None))}
    for side in "nf":
        if (side, "upper_arm") in parts and looks.sleeve > 0.5:
            top[side, "upper_arm"] = inner(parts[side, "upper_arm"], 0.14, 0.86 if looks.sleeve > 1.2 else 0.5)
        if (side, "forearm") in parts and looks.sleeve > 1.5:
            top[side, "forearm"] = inner(parts[side, "forearm"], 0.10, 0.74)
    bottom = {}
    for side in "nf":
        if (side, "thigh") in parts and looks.hem < 0.7:
            bottom[side, "thigh"] = inner(parts[side, "thigh"], 0.16 + looks.hem * 0.5, 0.86 if looks.leg > 1.2 else 0.6)
        if (side, "shin") in parts and looks.leg > 1.5:
            bottom[side, "shin"] = inner(parts[side, "shin"], 0.12 + max(0, looks.hem - 1) * 0.6, 0.72)
    looks.top_cloth = Cloth(top, looks.scale, skin_lab=skin_lab)
    if bottom and not looks.dress:
        looks.bottom_cloth = Cloth(bottom, looks.scale, skin_lab=skin_lab, hands=True)
    else:
        looks.bottom_cloth = Cloth(None, 1, np.array([[0.40, -0.01, -0.09]]))
        if not looks.dress:
            looks.guessed.append("LEGS")

    limits = {"upper_arm": (5.0, 8.6), "forearm": (4.0, 7.0), "thigh": (6.4, 11.5), "shin": (4.6, 9.0)}
    looks.widths = {}
    for part, (thin, thick) in limits.items():
        both = [widths[s, part] for s in "nf" if (s, part) in widths]
        usual = np.full(CELLS[part][0], (thin + thick) / 2 * 0.95)
        measured = np.mean(both, axis=0) * 1.40 if both else usual
        looks.widths[part] = np.clip(np.median(measured) * 0.35 + measured * 0.65, thin, thick)
    measure_feet(looks, photo, skin_lab, visible)
    measure_neck(looks, photo, skin_lab)


LEGS = ("TROUSERS", "SHORTS", "SKIRT", "LONG SKIRT")


def leg_lines(photo):
    """Both legs from hip (0) over knee (1) to ankle (2), and where they are at a height."""
    lines = {side: np.array([photo.points[f"{side}_{j}"] for j in ("hip", "knee", "ankle")]) for side in "nf"}
    for line in lines.values():
        line[:, 1] = np.maximum.accumulate(line[:, 1] + [0, 1, 2])
    return lines


def daylight(photo, wide):
    """For heights from the crotch to the ankles: how far apart the legs are, whether the
    wall or floor can be seen between them, and how wide the person is there."""
    lines, (h, w) = leg_lines(photo), photo.mask.shape
    ts = np.linspace(0.30, 1.90, 65)
    apart, opened, across = np.zeros(65), np.zeros(65, bool), np.zeros(65)
    weight = np.array([1.0, 1.5, 1.5])
    need = max(2, int(wide * 0.035))
    for i, t in enumerate(ts):
        at = {side: np.array([np.interp(t, [0, 1, 2], line[:, k]) for k in (0, 1)]) for side, line in lines.items()}
        y = int(np.clip(round((at["n"][1] + at["f"][1]) / 2), 0, h - 1))
        n, f = (np.interp(y, lines[s][:, 1], lines[s][:, 0]) for s in "nf")
        n, f = min(n, f), max(n, f)
        apart[i] = (f - n) / wide
        left, right = row_edges(photo.mask, y, (n + f) / 2)
        for side in (n, f):                          # the row of each leg, when there is a gap
            a, b = row_edges(photo.mask, y, side)
            left, right = min(left, a), max(right, b)
        across[i] = (right - left) / wide
        a, b = int(n + (f - n) * 0.10), int(np.ceil(f - (f - n) * 0.10))
        a, b = max(0, a), min(w, b)
        if b - a < need:
            continue
        row, solid = photo.lab[y, a:b], photo.mask[y, a:b]
        # The mask is coarse, so the colours are asked too: is this the wall, or cloth?
        beside = np.concatenate([photo.lab[y, max(0, int(left - wide * 0.35)):max(1, int(left - wide * 0.08))], photo.lab[y, min(w - 1, int(right + wide * 0.08)):int(right + wide * 0.35)]])
        cloth = np.concatenate([photo.lab[y, max(0, int(s - wide * 0.05)):int(s + wide * 0.05) + 1] for s in (n, f)])
        see = solid < 0.5
        if len(beside) > 4 and len(cloth) > 2:
            to_wall = np.minimum(np.linalg.norm((row - np.percentile(beside, 30, axis=0)) * weight, axis=1), np.linalg.norm((row - np.percentile(beside, 70, axis=0)) * weight, axis=1))
            to_cloth = np.linalg.norm((row - np.median(cloth, axis=0)) * weight, axis=1)
            see |= (to_wall < 0.055) & (to_cloth > 0.09)
        run = np.convolve(see, np.ones(need), "valid")
        opened[i] = run.max() >= need - 0.5
    return ts, apart, opened, across


def measure_lower(looks, photo, wide, skin_lab, seen):
    """Trousers, shorts or a skirt?

    Trousers are by far the most common, and loose ones hide the gap between the legs. So
    it is only a skirt when that can really be seen: the feet are apart, nothing shows
    between the legs, and the cloth is wide at the bottom.
    """
    if looks.hem > 0.5 and looks.leg > looks.hem + 0.25:
        looks.leg = 2.0                    # trousers go on under a long shirt
    looks.skirt, looks.dress = 0.0, False
    looks.legs = "TROUSERS" if looks.leg > 1.45 else "SHORTS"
    if not seen:
        keep_measured(looks)
        return
    ts, apart, opened, across = daylight(photo, wide)
    width = lambda t: float(np.median(across[np.abs(ts - t) < 0.06]))
    closed = lambda a, b, need: (lambda m: m.sum() >= 4 and not opened[m].any())((ts > a) & (ts < b) & (apart > need))
    end = looks.leg
    looks.debug_lower = (round(end, 2), round(float(opened.mean()), 2), round(float(apart.max()), 2))
    if end > 1.45:
        if looks.woman and looks.hem == 0:
            # A kameez with trousers of the same colour: closed to the hem, then much narrower.
            for t in np.arange(0.55, 1.45, 0.05):
                if closed(t - 0.30, t - 0.04, 0.10) and opened[(ts > t + 0.02) & (ts < t + 0.30)].mean() > 0.6 and width(t - 0.08) > width(t + 0.12) * 1.22:
                    looks.hem = float(t)
                    break
        if closed(0.75, 1.80, 0.50) and ((ts > 0.9) & (apart > 0.50)).sum() > 16 and width(1.65) > width(0.60) * 1.10 and looks.hem < 1.2:
            looks.skirt, looks.legs = 1.80, "LONG SKIRT"
    elif looks.woman and looks.hem > 0.5:
        # A dress: a long top over bare legs.
        looks.legs, looks.dress = "SKIRT", True
        looks.hem, looks.leg = float(np.clip(max(looks.hem, min(end, 1.6)), 0.55, 1.6)), 0.45
    elif looks.woman and end > 0.40:
        flare = width(max(0.36, end - 0.08)) / max(width(min(1.84, end + 0.16)), 0.1)
        if closed(max(0.30, end - 0.40), end - 0.06, 0.10) and flare > 1.20:
            looks.legs, looks.skirt, looks.leg = "SKIRT", float(np.clip(end, 0.55, 1.45)), 0.45
    keep_measured(looks)


def keep_measured(looks):
    """Remembers the lengths from the photo, for when the player goes through the choices."""
    looks.measured = {"legs": looks.legs, "skirt": looks.skirt, "leg": looks.leg, "hem": looks.hem}


def choose_legs(looks, kind):
    """The player says what it is."""
    m = looks.measured
    looks.legs = kind
    if kind == m["legs"]:
        looks.skirt, looks.leg, looks.hem = m["skirt"], m["leg"], m["hem"]
    else:
        looks.skirt = {"SKIRT": 0.95, "LONG SKIRT": 1.80}.get(kind, 0.0)
        looks.leg = {"TROUSERS": 2.0, "SHORTS": 0.85, "SKIRT": 0.45, "LONG SKIRT": 2.0}[kind]


def measure_feet(looks, photo, skin_lab, visible):
    """Shoes or sandals, and their colour."""
    p = photo.points
    cells = []
    for side in "nf":
        toe, ankle = p[f"{side}_toe"], p[f"{side}_ankle"]
        if not visible(f"{side}_ankle") or toe[1] > photo.mask.shape[0] + 6:
            continue
        size = max(8.0, np.linalg.norm(toe - ankle))
        gx, gy = np.meshgrid(np.linspace(-0.55, 0.55, 26), np.linspace(0.42, 1.30, 26))
        x, y = ankle[0] + (toe[0] - ankle[0]) * gy + gx * size, ankle[1] + (toe[1] - ankle[1]) * gy
        good = sample(photo.solid, x, y) > 0.8
        cells.append(sample(photo.lab, x, y)[good])
    cells = np.concatenate(cells) if cells else np.zeros((0, 3))
    if len(cells) < 60:
        looks.shoe, looks.sandals = np.array([0.93, 0.0, -0.005]), False
        looks.guessed.append("SHOES")
        return
    # Feet are often in the shade, so only the hue counts here.
    hue, strong = np.arctan2(cells[:, 2], cells[:, 1]), np.hypot(cells[:, 1], cells[:, 2])
    bare = (np.abs(hue - np.arctan2(skin_lab[2], skin_lab[1])) < 0.33) & (strong > 0.022) & (strong < 0.13) & (cells[:, 0] > skin_lab[0] - 0.34)
    looks.debug_feet = float(bare.mean())
    looks.sandals = bool(bare.mean() > 0.22)
    rest = cells[~bare] if (~bare).sum() > 40 else cells
    cv2.setRNGSeed(1)
    _, labels, centres = cv2.kmeans(rest.astype(np.float32), 3, None, (3, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(labels[:, 0], minlength=3) / len(labels)
    colourful = np.hypot(centres[:, 1], centres[:, 2])
    looks.shoe = colour.vivid(centres[(share * (0.35 + colourful * (6 if looks.sandals else 2))).argmax()])


def measure_neck(looks, photo, skin_lab):
    """How high the collar goes: 1 up to the chin, 0 at the shoulders, below 0 open."""
    chin = photo.face[152, :2]
    chest = (photo.points["n_shoulder"] + photo.points["f_shoulder"]) / 2
    down = np.linspace(0.12, 1.55, 40)
    x = chin[0] + (chest[0] - chin[0]) * np.clip(down, 0, 1)
    y = chin[1] + (chest[1] - chin[1]) * down
    wide = abs(photo.points["f_shoulder"][0] - photo.points["n_shoulder"][0])
    share = np.mean([is_skin(sample(photo.lab, x[None] + s * wide * 0.05, y[None])[0], skin_lab) for s in (-1, 0, 1)], axis=0)
    n = len(share)
    score = np.concatenate([[0], np.cumsum(share)]) + np.concatenate([np.cumsum((1 - share)[::-1])[::-1], [0]])
    cut = down[min(int(score.argmax()), n - 1)]
    beside = []
    for s in (-1, 1):
        q, r = (x + s * wide * 0.17)[None], y[None]
        cloth = (sample(photo.mask.astype(np.float32), q, r)[0] > 0.6) & (is_skin(sample(photo.lab, q, r)[0], skin_lab) < 0.5)
        beside.append(cloth[(down > 0.40) & (down < 0.80)].mean())
    looks.neckline = float(np.clip(cut, 0.35, 1.45))
    looks.collar = bool(np.mean(beside) > 0.65)          # cloth beside the neck: a collar or hood


def measure(photo, woman=False):
    """All the looks of the person in a photo."""
    from .looks import Looks, measure_head
    looks = Looks(woman)
    measure_head(looks, photo)
    measure_body(looks, photo)
    return looks

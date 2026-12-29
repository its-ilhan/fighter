"""Step 2b of an avatar: measure the clothes and the build.

Each piece of clothing becomes a small map of which colour goes where, with at most
four clean colours. Light and folds from the photo are taken out, so a stripe or check
stays crisp however bad the photo was.
"""
import cv2
import numpy as np

from . import colour
from .looks import sample

# How many cells each map has: about one per game pixel, twice as fine.
CELLS = {"torso": (84, 52), "upper_arm": (40, 24), "forearm": (38, 20), "thigh": (58, 30), "shin": (56, 26)}
OVER = 0.18
FROM, TO = -0.10, 1.30          # the torso map runs from above the shoulders to the crotch


def turned(lab, other):
    """How far the hue is from another one, from -pi to pi."""
    return (np.arctan2(lab[..., 2], lab[..., 1]) - np.arctan2(other[2], other[1]) + np.pi) % (2 * np.pi) - np.pi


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


class Soft:
    """The photo with a little blur, so that one cell of a map is one average colour. Only
    pixels that count are mixed: no wall, and for clothes no hands or hair either."""

    def __init__(self, photo, soft):
        blur = lambda v: cv2.GaussianBlur(v, (0, 0), soft)
        # The model takes white tights for legs. Skin always has the hue of the face.
        near = np.abs(turned(photo.lab, photo.skin))
        warm = np.clip((np.hypot(photo.lab[..., 1], photo.lab[..., 2]) / max(np.hypot(*photo.skin[1:]), 0.03) - 0.22) / 0.2, 0, 1) * np.clip((1.3 - near) / 0.4, 0, 1)
        skin, worn = photo.parts[..., 0] * warm, photo.parts[..., 1] + photo.parts[..., 0] * (1 - warm)
        cloth = photo.solid * np.clip((worn - 0.35) / 0.3, 0, 1)
        self.weights = {"all": blur(photo.solid), "cloth": blur(cloth)}
        self.colours = {"all": blur(photo.lab * photo.solid[..., None]), "cloth": blur(photo.lab * cloth[..., None])}
        self.skin, self.cloth = blur(skin * photo.solid), blur(worn * photo.solid)

    def colour(self, kind, x, y):
        """Average colours, and how much of each cell counted."""
        weight = sample(self.weights[kind], x, y)
        return sample(self.colours[kind], x, y) / np.maximum(weight, 0.02)[..., None], weight

    def clothes(self, x, y):
        """The colours of the cloth. Where a hand or a bag is in front, the nearest cloth is used."""
        out, weight = self.colour("cloth", x, y)
        bad = weight < 0.25
        if bad.all() or not bad.any():
            return out, float(1 - bad.mean())
        _, labels = cv2.distanceTransformWithLabels(bad.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        seat = np.zeros(labels.max() + 1, int)
        seat[labels[~bad]] = np.flatnonzero(~bad.ravel())
        out[bad] = out.reshape(-1, 3)[seat[labels[bad]]]
        return out, float(1 - bad.mean())

    def bare(self, x, y, outer=0):
        """For each row of a limb the share of skin, from 0 to 1. An arm often touches the
        shirt, so only its outer half counts."""
        n = x.shape[1]
        part = slice(n // 5, n - n // 5) if not outer else slice(n // 10, n * 11 // 20) if outer < 0 else slice(n - n * 11 // 20, n - n // 10)
        skin, cloth = (np.median(sample(v, x, y)[:, part], axis=1) for v in (self.skin, self.cloth))
        known = skin + cloth > 0.25
        share = skin / np.maximum(skin + cloth, 0.01)
        if known.sum() < 3:
            return np.full(len(share), 0.5)
        rows = np.arange(len(share))
        return np.interp(rows, rows[known], share[known])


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
    return centres / weight, np.array([g[1] for g in groups]), out, flat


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

    def __init__(self, parts, colours=None, chest=None, skin=None):
        self.kind, self.maps, self.period, self.along = "plain", {}, 7.0, True
        if parts is None:
            self.colours = colours
            return
        names, maps = list(parts), list(parts.values())
        self.read(names, maps, skin)
        if chest and "torso" in self.maps:
            # The map goes on above and below the part of the shirt that was measured.
            m, (a, b, n) = self.maps["torso"], chest
            if self.textured:
                rows = np.arange(n) - a
                rows = np.abs(rows % (2 * len(m)) - np.where(rows % (2 * len(m)) >= len(m), 2 * len(m) - 1, 0)).astype(int)
                self.maps["torso"] = m[rows]
            else:
                usual = np.array([np.bincount(column).argmax() for column in m.T], np.uint8)
                self.maps["torso"] = np.vstack([np.tile(usual, (a, 1)), m, np.tile(usual, (n - b, 1))])

    def read(self, names, maps, skin):
        """Works out the colours and the pattern."""
        cells = np.concatenate([m.reshape(-1, 3) for m in maps])
        # The colour people would name: the part of the cloth in the light.
        low, high = np.percentile(cells[:, 0], [42, 90])
        main = np.median(cells[(cells[:, 0] >= low) & (cells[:, 0] <= high)], axis=0)
        self.colours = np.array([colour.clean(main)])
        raw, share, labels, flat = few_colours(maps)
        # How much the colours change from cell to cell. Folds and shade change slowly.
        steps = np.concatenate([np.linalg.norm(np.concatenate([(m[2:, 1:-1] - m[:-2, 1:-1]).reshape(-1, 3), (m[1:-1, 2:] - m[1:-1, :-2]).reshape(-1, 3)]) * (1, 1.5, 1.5), axis=1)
                                for m in (f[3:-3, 3:-3] for f in flat)])
        busy = float(np.median(steps))
        self.textured = False
        self.debug = (round(busy, 3),)
        if len(raw) == 1:
            return
        across, down, wave_across, wave_down = self.waves(names, maps)
        L = np.concatenate([m[..., 0].ravel() for m in flat])
        contrast = float(np.percentile(L, 93) - np.percentile(L, 7))
        rhythm = max(across, down) > 4.6 and (wave_across if across >= down else wave_down) < 7.8
        self.debug = (round(busy, 3), round(across, 2), round(down, 2), round(wave_across, 1), round(wave_down, 1), round(contrast, 3))
        if contrast > 0.10 and rhythm and busy > 0.032:
            self.weave(names, maps, raw, share, across >= down, wave_across if across >= down else wave_down)
            return
        # Faded jeans change as much as a finely knitted sweater, so trousers need more.
        self.textured = busy > (0.026 if "torso" in names else 0.032)
        if not self.textured:
            self.quiet(names, maps, flat, skin)
            return
        keep = self.real_colours(raw, share, labels, flat)
        if keep.sum() < 2 and "torso" in names:
            # A pattern in nearly the same colours: the two that are most common.
            step = np.abs(raw[:, 0] - raw[int(np.argmax(share)), 0])
            keep[int(np.argmax(np.where(step > 0.04, share, 0)))] = True
        if keep.sum() < 2:
            return
        # A real print or a logo: every other colour becomes the nearest one of these.
        weight = np.array([1.0, 1.5, 1.5])
        kept = np.flatnonzero(keep)
        table = np.array([k if keep[k] else kept[np.linalg.norm((raw[kept] - raw[k]) * weight, axis=1).argmin()] for k in range(len(raw))])
        number = np.cumsum(keep) - 1
        self.maps = dict(zip(names, [number[table[m]].astype(np.uint8) for m in labels]))
        self.colours = np.array([colour.clean(c) for c in raw[keep]])
        first = int(np.argmax(share[keep]))
        if first:                                   # the main colour comes first
            swap = np.arange(len(self.colours))
            swap[[0, first]] = first, 0
            self.colours = self.colours[swap]
            self.maps = {name: swap[m].astype(np.uint8) for name, m in self.maps.items()}
        # A busy print should read from a distance.
        middle = (self.colours * share[keep][:, None]).sum(axis=0) / share[keep].sum()
        self.colours[:, 0] = np.clip(middle[0] + (self.colours[:, 0] - middle[0]) * 1.35, 0.20, 0.96)
        for k in range(1, len(self.colours)):
            gap = self.colours[k][0] - self.colours[0][0]
            if abs(gap) < 0.10 and np.linalg.norm(self.colours[k][1:] - self.colours[0][1:]) < 0.08:
                self.colours[k][0] = np.clip(self.colours[0][0] + (0.10 if gap >= 0 else -0.10), 0.2, 0.96)
        self.kind = "print"

    def real_colours(self, raw, share, labels, flat):
        """Which colours are in the cloth itself.

        Folds, shade and sunlight change the lightness slowly. A print or a logo has another
        hue, or edges that are sharp.
        """
        main = int(np.argmax(share))
        keep, self.debug_colours = np.zeros(len(raw), bool), []
        keep[main] = True
        for k in range(len(raw)):
            if k == main:
                continue
            hue = float(np.linalg.norm(raw[k][1:] - raw[main][1:]))
            step = float(abs(raw[k][0] - raw[main][0]))
            jumps = []
            for m, colours in zip(labels, flat):
                for axis in (0, 1):
                    a, b = (np.take(m, np.arange(o, m.shape[axis] - 2 + o), axis) for o in (0, 2))
                    x, y = (np.take(colours, np.arange(o, m.shape[axis] - 2 + o), axis) for o in (0, 2))
                    edge = ((a == k) & (b == main)) | ((a == main) & (b == k))
                    jumps.append(np.linalg.norm((x - y)[edge] * (1, 1.5, 1.5), axis=1))
            jumps = np.concatenate(jumps)
            sharp = float(np.median(jumps)) if len(jumps) > 12 else 0.0
            self.debug_colours.append((round(float(share[k]), 2), round(hue, 3), round(step, 2), round(sharp, 3), len(jumps)))
            keep[k] = share[k] > 0.035 and (hue > 0.055 or step > 0.13)
        return keep

    def quiet(self, names, maps, flat, skin):
        """A plain shirt can have a picture on the chest, sleeves in another colour, or be an
        open jacket with something else under it."""
        weight = np.array([1.0, 1.5, 1.5])
        self.debug_colours = []
        if "torso" not in names:
            return
        chest, chest_raw = flat[names.index("torso")], maps[names.index("torso")]
        h, w = chest.shape[:2]
        main = np.median(chest.reshape(-1, 3), axis=0)
        other = np.linalg.norm((chest - main) * weight, axis=2) > 0.13
        slope = np.maximum(np.linalg.norm((np.roll(chest, 1, 0) - np.roll(chest, -1, 0)) * weight, axis=2), np.linalg.norm((np.roll(chest, 1, 1) - np.roll(chest, -1, 1)) * weight, axis=2))
        count, spots, stats, middle = cv2.connectedComponentsWithStats(cv2.morphologyEx(other.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
        keep = np.zeros((h, w), bool)
        for k in range(1, count):
            mine = spots == k
            ring = cv2.dilate(mine.astype(np.uint8), np.ones((3, 3), np.uint8)) - cv2.erode(mine.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            ring[:, [0, -1]] = ring[[0, -1]] = False
            sharp, share = float(np.median(slope[ring])) if ring.any() else 0.0, float(mine.mean())
            wide, x = stats[k, cv2.CC_STAT_WIDTH] / w, middle[k, 0] / w
            self.debug_colours.append((round(share, 3), round(wide, 2), round(float(x), 2), round(sharp, 3)))
            # Something small at the side is the shadow under an arm. At the top or right
            # across it is skin: an open collar, or a short top.
            edge = share < 0.07 and not 0.2 < x < 0.8
            own = np.median(chest_raw[mine], axis=0)
            turn = turned(own, skin)
            throat = (stats[k, cv2.CC_STAT_TOP] < h * 0.12 or wide > 0.45) and abs(turn) < 0.35 and 0.45 < np.hypot(*own[1:]) / max(np.hypot(*skin[1:]), 0.02) < 1.7
            if share > 0.018 and sharp > 0.105 and not edge and not throat:
                keep |= mine & other
        colours = [main]
        chest_map = np.zeros((h, w), np.uint8)
        if keep.mean() > 0.012:
            cells = (chest[keep] * weight).astype(np.float32)
            cv2.setRNGSeed(1)
            most = min(3, len(cells))
            _, labels, centres = cv2.kmeans(cells, most, None, (3, 30, 1e-4), 4, cv2.KMEANS_PP_CENTERS)
            size = np.bincount(labels[:, 0], minlength=most)
            number = {}
            for k in np.argsort(-size):
                near = [n for n in range(1, len(colours)) if np.linalg.norm(colours[n] * weight - centres[k]) < 0.10]
                if not near:
                    colours.append(centres[k] / weight)
                number[int(k)] = near[0] if near else len(colours) - 1
            chest_map[keep] = np.array([number[k] for k in range(most)], np.uint8)[labels[:, 0]]
        maps = {"torso": chest_map}
        usual = {name: np.median(m.reshape(-1, 3), axis=0) for name, m in zip(names, flat) if name != "torso"}
        for name, m in zip(names, flat):
            if name != "torso":
                # Both arms wear the same. When only one looks different, that is the light.
                pair = [usual[side, name[1]] for side in "nf" if (side, name[1]) in usual]
                own = min(pair, key=lambda c: np.linalg.norm((c - main) * weight))
                away = [float(np.linalg.norm((own - c) * weight)) for c in colours]
                if away[0] > 0.15 and min(away) > 0.10 and len(colours) < 5:
                    colours.append(own)
                    away.append(0.0)
                maps[name] = np.full(m.shape[:2], int(np.argmin(away)) if away[0] > 0.15 else 0, np.uint8)
        if len(colours) > 1:
            self.kind, self.maps = "print", maps
            # The part in the light, only where the shirt has its main colour.
            own = chest_raw[chest_map == 0]
            low, high = np.percentile(own[:, 0], [42, 90])
            own = np.median(own[(own[:, 0] >= low) & (own[:, 0] <= high)], axis=0)
            self.colours = np.array([colour.clean(c) for c in [own] + colours[1:]])

    def weave(self, names, maps, raw, share, along, wave):
        """Stripes or checks, drawn fresh with the colours and the width from the photo."""
        colours = np.array([colour.clean(c) for c in raw])
        self.kind = "checks" if self.crossing(names, maps) > 0.42 else "stripes"
        self.along = along
        self.period = float(np.clip(wave, 4.0, 13.0))
        light, dark, main = int(np.argmax(colours[:, 0])), int(np.argmin(colours[:, 0])), int(np.argmax(share))
        base = main if main != light else dark
        line = light if base != light else dark
        strong = np.hypot(colours[:, 1], colours[:, 2])
        rest = [k for k in range(len(colours)) if k not in (base, line)]
        a, b = colours[base].copy(), colours[line].copy()
        # Lines have to stand out from the cloth.
        need = 0.34 - abs(b[0] - a[0])
        if need > 0:
            way = 1 if b[0] > a[0] else -1
            b[0], a[0] = np.clip(b[0] + way * need * 0.7, 0.2, 0.95), np.clip(a[0] - way * need * 0.3, 0.2, 0.95)
        self.line_share = float(np.clip(share[line] / max(share[line] + share[base], 0.01), 0.22, 0.5))
        self.colours = np.array([a, a * 0.52 + b * 0.48, b, self.accent(maps, a * 0.45 + b * 0.55)])

    def accent(self, maps, other):
        """A thin coloured line in the pattern, when there is one."""
        cells = np.concatenate([m.reshape(-1, 3) for m in maps])
        strong = np.hypot(cells[:, 1], cells[:, 2])
        few = strong > np.percentile(strong, 95)
        middle = np.median(cells[few], axis=0)
        if np.hypot(middle[1], middle[2]) < np.median(strong) + 0.016 or np.hypot(middle[1], middle[2]) < 0.030:
            return other
        return colour.clean(np.array([max(middle[0], 0.5), middle[1] * 1.3, middle[2] * 1.3]))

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
        return 0.76
    weight, n = np.array([0.8, 1.6, 1.6]), len(torso)
    if np.linalg.norm((below - shirt) * weight) < 0.09:
        return 0.76
    rows = torso[int(n * 0.30):int(n * 0.90), 6:-6]
    trousers = (np.linalg.norm((rows - below) * weight, axis=2) < np.linalg.norm((rows - shirt) * weight, axis=2)).mean(axis=1)
    cut = change_point(trousers)[0]
    return float(np.clip(0.30 + cut * 0.60 - 0.02, 0.32, 0.80))


def measure_body(looks, photo):
    p, seen = photo.points, photo.seen
    h, w = photo.mask.shape
    photo.lab = colour.to_lab(photo.image).astype(np.float32)
    photo.solid = cv2.erode((photo.mask > 0.6).astype(np.uint8), np.ones((5, 5))).astype(np.float32)
    skin_lab = photo.skin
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
    soft = Soft(photo, max(0.8, 0.30 / looks.scale))

    x, y, half, _ = torso_grid(photo, CELLS["torso"])
    torso, covered = soft.clothes(x, y)
    looks.torso_half = half * looks.scale
    looks.shoulder = wide / 2 * looks.scale
    middle = slice(int(len(torso) * 0.30), int(len(torso) * 0.62)), slice(12, -12)
    chest_skin, chest_cloth_share = sample(soft.skin, x, y)[middle], sample(soft.cloth, x, y)[middle]
    looks.debug_bare = float(np.median(chest_skin) / max(np.median(chest_skin) + np.median(chest_cloth_share), 0.05))
    looks.bare = bool(looks.debug_bare > 0.75 and not looks.woman)        # no shirt at all

    parts, widths, skins, until = {}, {}, {}, {}
    middle_x = (p["n_knee"][0] + p["f_knee"][0]) / 2
    for side, outer in (("n", -1), ("f", 1)):
        j = {k: p[f"{side}_{k}"] for k in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")}
        gap = max(6.0, abs(j["knee"][0] - middle_x))
        for part, a, b, out, inn in (("upper_arm", "shoulder", "elbow", 0.40, 0.28), ("forearm", "elbow", "wrist", 0.36, 0.36),
                                     ("thigh", "hip", "knee", 0.48, None), ("shin", "knee", "ankle", 0.42, None)):
            if not visible(f"{side}_{b}"):
                # A photo that ends at the thighs still shows the trousers.
                if part != "thigh" or j["hip"][1] > h - 8 or j["knee"][1] < j["hip"][1] + 4:
                    continue
            x, y, half = limb_grid(photo, j[a], j[b], outer, wide * out, wide * inn if inn else gap, CELLS[part])
            inside = (y[:, y.shape[1] // 2] < h - 4) & (sample(photo.solid, x, y).mean(axis=1) > 0.3)
            gone = np.flatnonzero(~inside[8:])
            end = 8 + int(gone[0]) if len(gone) else len(inside)
            if part == "thigh" and end < len(inside) * 0.36:
                continue
            cloth, share = soft.clothes(x, y)
            parts[side, part], widths[side, part], until[side, part] = cloth, half * looks.scale, end / len(inside)
            skins[side, part] = soft.bare(x, y, outer if part in ("upper_arm", "forearm") else 0)
            parts[side, part, "all"] = soft.colour("all", x, y)[0]
            if end < len(inside):
                skins[side, part][end:] = np.median(skins[side, part][max(0, end - 5):end])
                widths[side, part][end:] = widths[side, part][end - 1]
    # What one side doesn't show is taken from the other side, mirrored.
    for part in ("upper_arm", "forearm", "thigh", "shin"):
        for side, other in (("n", "f"), ("f", "n")):
            if (side, part) not in parts and (other, part) in parts:
                for where in ((), ("all",)):
                    parts[(side, part, *where)] = parts[(other, part, *where)][:, ::-1]
                widths[side, part], skins[side, part], until[side, part] = widths[other, part], skins[other, part], until[other, part]

    def length(first, second):
        """How far a sleeve or trouser leg goes: 1 is the elbow or knee, 2 the end."""
        found = []
        for side in "nf":
            if (side, first) in parts:
                n = len(skins[side, first])
                rows = [skins[side, first][int(n * 0.16):int(n * 0.86)]]
                if (side, second) in parts:
                    n = len(skins[side, second])
                    rows.append(skins[side, second][int(n * 0.16):int(n * 0.86)])
                where, fit = change_point(np.concatenate(rows))
                if where < 1 and len(rows) == 1:
                    where /= 2
                found.append((where, fit))
        if not found:
            return None
        if first == "upper_arm" and max(fit for _, fit in found) < 0.86 and np.mean([np.mean(skins[s, first]) for s in "nf" if (s, first) in parts]) > 0.6:
            return 0.0                                # pale skin in hard light, but mostly skin
        # An arm that hangs in front of the shirt can look covered, but never the other way
        # round: when the sides differ a lot, the side with more skin is right.
        if first == "upper_arm" and len(found) == 2 and abs(found[0][0] - found[1][0]) > 0.2 and min(found)[1] > 0.90:
            return 2 * float(min(found)[0])
        # A hand on the hip or a bag can hide one side: the clearer one counts.
        best = max(fit for _, fit in found)
        return 2 * float(np.mean([where for where, fit in found if fit > best - 0.04]))
    chest_cloth = np.median(torso[int(len(torso) * 0.22):int(len(torso) * 0.6), 8:-8].reshape(-1, 3), axis=0)
    tops = [parts[s, "thigh"][int(CELLS["thigh"][0] * 0.16):int(CELLS["thigh"][0] * 0.42)].reshape(-1, 3) for s in "nf" if (s, "thigh") in parts]
    looks.sleeve = length("upper_arm", "forearm")
    looks.leg = length("thigh", "shin") if tops else None
    if looks.sleeve is None:
        looks.sleeve = 0.55
        looks.guessed.append("ARMS")
    looks.sleeve = 0.0 if looks.bare or looks.sleeve <= 0.12 else float(np.clip(looks.sleeve, 0.35, 2.0))
    if looks.leg is None:
        looks.leg = 2.0
    looks.leg = float(np.clip(looks.leg, 0.45, 2.0))

    # A long shirt, kameez or panjabi hangs over the legs: find where its colour ends.
    looks.hem = 0.0
    belly = np.median(torso[int(len(torso) * 0.42):int(len(torso) * 0.66)].reshape(-1, 3), axis=0)
    rows = []
    for part in ("thigh", "shin"):
        both = []
        for side in "nf":
            if (side, part) in parts:
                n = len(parts[side, part])
                cloth, seen_ = (np.median(parts[(side, part, *w)], axis=1) for w in ((), ("all",)))
                both.append(np.where(skins[side, part][:, None] > 0.5, seen_, cloth)[int(n * 0.14):int(n * 0.86)])
        if both:
            rows.append(np.mean(both, axis=0))
    weight = np.array([0.7, 1.6, 1.6])
    # Trousers and skirts that go up to the waist aren't a long shirt.
    high = looks.scarf is None and np.linalg.norm((belly - chest_cloth) * weight) > 0.22
    if rows and not looks.bare and not high:
        legs = np.concatenate(rows)
        end = int(len(legs) * (0.98 if looks.leg > 1.6 else 0.75))
        if len(rows) == 1:
            end = int(len(legs) * np.clip((min(until[s, "thigh"] for s in "nf" if (s, "thigh") in until) - 0.14) / 0.72, 0.2, 1))
            low = np.median(legs[int(end * 0.65):end], axis=0)
        else:
            low = np.median(legs[int(len(legs) * 0.62):end], axis=0)
        if np.linalg.norm((belly - low) * weight) > 0.075:
            to_top = np.linalg.norm((legs - belly) * weight, axis=1)
            like_top = (to_top < np.linalg.norm((legs - low) * weight, axis=1)) & (to_top < 0.20)
            cut = change_point(1 - like_top[:end].astype(np.float32))[0] * end / len(legs)
            if 0.10 < cut * (2 / len(rows)) / 2 and cut < 0.95 and like_top[:max(2, int(cut * len(legs)))].mean() > 0.75:
                looks.hem = float(cut * len(rows))
        if looks.hem < (0.42 if len(rows) == 2 else 0.55):          # an ordinary shirt that isn't tucked in
            looks.hem = 0.0
    measure_lower(looks, photo, wide, skin_lab, visible("n_ankle") and visible("f_ankle"))

    # Colours: the top with its sleeves, then the bottom. The ends of each map can
    # show a hand, a foot or the next piece of clothing, so they are left out.
    first = int(len(torso) * 0.10)
    last = max(first + 12, int(len(torso) * waist_of(torso, chest_cloth, np.median(np.concatenate(tops), axis=0) if tops else None)))
    top = {"torso": torso[first:last]}
    for side in "nf":
        if (side, "upper_arm") in parts and looks.sleeve > 0.2:
            top[side, "upper_arm"] = inner(parts[side, "upper_arm"], 0.14, float(np.clip((looks.sleeve + OVER) / (1 + 2 * OVER) - 0.06, 0.28, 0.86)))
        if (side, "forearm") in parts and looks.sleeve > 1.5:
            top[side, "forearm"] = inner(parts[side, "forearm"], 0.10, 0.74)
    bottom = {}
    for side in "nf":
        if (side, "thigh") in parts and looks.hem < 0.7:
            start = 0.16 + looks.hem * 0.5
            bottom[side, "thigh"] = inner(parts[side, "thigh"], start, max(start + 0.1, min(until[side, "thigh"] - 0.03, 0.86 if looks.leg > 1.2 else np.clip(looks.leg * 0.72 + 0.10, 0.3, 0.86))))
        if (side, "shin") in parts and looks.leg > 1.5:
            bottom[side, "shin"] = inner(parts[side, "shin"], 0.12 + max(0, looks.hem - 1) * 0.6, 0.72 if until[side, "shin"] > 0.8 else max(0.3, until[side, "shin"] - 0.08))
    looks.top_cloth = Cloth(None, np.array([colour.skin(looks.skin)])) if looks.bare else Cloth(top, chest=(first, last, len(torso)), skin=skin_lab)
    if bottom and not looks.dress:
        looks.bottom_cloth = Cloth(bottom)
    else:
        looks.bottom_cloth = Cloth(None, np.array([[0.40, -0.01, -0.09]]))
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
    measure_neck(looks, photo)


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
    apart, opened, across = np.zeros(65), np.zeros(65, bool), np.full(65, np.nan)
    weight = np.array([1.0, 1.5, 1.5])
    need = max(2, int(wide * 0.035))
    for i, t in enumerate(ts):
        at = {side: np.array([np.interp(t, [0, 1, 2], line[:, k]) for k in (0, 1)]) for side, line in lines.items()}
        y = int(max(0, round((at["n"][1] + at["f"][1]) / 2)))
        if y > h - 4:
            break                                     # below the end of the photo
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
        body = photo.parts[y, a:b, 0] + photo.parts[y, a:b, 1]
        see = (solid < 0.5) | (body < 0.30)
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
    ts, apart, opened, across = daylight(photo, wide)
    width = lambda t: float(np.nanmedian(across[np.abs(ts - t) < 0.06]))
    closed = lambda a, b, need: (lambda m: m.sum() >= 4 and not opened[m].any())((ts > a) & (ts < b) & (apart > need))
    end = looks.leg
    looks.debug_lower = (round(end, 2), round(float(opened.mean()), 2), round(float(np.nanmax(apart)), 2))
    if end > 1.45:
        if not seen:
            keep_measured(looks)                      # the end of the legs isn't in the photo
            return
        if looks.woman and looks.hem == 0:
            # A kameez with trousers of the same colour: closed to the hem, then much narrower.
            for t in np.arange(0.55, 1.45, 0.05):
                if closed(t - 0.30, t - 0.04, 0.10) and opened[(ts > t + 0.02) & (ts < t + 0.30)].mean() > 0.6 and width(t - 0.08) > width(t + 0.12) * 1.22:
                    looks.hem = float(t)
                    break
        if closed(0.75, 1.80, 0.50) and ((ts > 0.9) & (apart > 0.50)).sum() > 16 and width(1.65) > width(0.60) * 1.10 and looks.hem < 1.2:
            looks.skirt, looks.legs = 1.80, "LONG SKIRT"
    elif looks.woman and looks.hem > 0.42:
        # A dress: a long top over bare legs.
        looks.legs, looks.dress = "SKIRT", True
        looks.hem, looks.leg = float(np.clip(max(looks.hem, min(end, 1.6)), 0.55, 1.6)), 0.45
    elif looks.woman and end > 0.40:
        # Shorts show a gap between the legs before they end. A skirt never does.
        below = width(min(1.84, end + 0.14))
        flare = width(max(0.36, end - 0.08)) / max(below, 0.1) if np.isfinite(below) else 1.1
        looks.debug_lower += (round(flare, 2), closed(max(0.30, end - 0.40), end - 0.06, 0.10))
        if closed(max(0.26, end - 0.40), end - 0.05, 0.10) and flare > 1.02:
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
    """Shoes, sandals or bare feet, and their colour."""
    p = photo.points
    cells, toes = [], []
    for side in "nf":
        toe, ankle = p[f"{side}_toe"], p[f"{side}_ankle"]
        if not visible(f"{side}_ankle") or toe[1] > photo.mask.shape[0] + 6:
            continue
        size = max(8.0, np.linalg.norm(toe - ankle))
        gx, gy = np.meshgrid(np.linspace(-0.55, 0.55, 26), np.linspace(0.42, 1.30, 26))
        x, y = ankle[0] + (toe[0] - ankle[0]) * gy + gx * size, ankle[1] + (toe[1] - ankle[1]) * gy
        good = sample(photo.solid, x, y) > 0.8
        cells.append(sample(photo.lab, x, y)[good])
        toes.append(sample(photo.lab, x, y)[good & (gy > 0.78) & (gy < 1.16) & (np.abs(gx) < 0.3)])
    cells = np.concatenate(cells) if cells else np.zeros((0, 3))
    looks.feet = "SHOES"
    if len(cells) < 60:
        looks.shoe = np.array([0.93, 0.0, -0.005])
        looks.guessed.append("SHOES")
        return

    def like_skin(lab):
        """Feet are redder than the face. What is yellower is a tan shoe."""
        turn = turned(lab, skin_lab)
        strong = np.hypot(lab[:, 1], lab[:, 2]) / max(np.hypot(skin_lab[1], skin_lab[2]), 0.045)
        return (turn > -0.80) & (turn < 0.12) & (strong > 0.42) & (strong < 1.55) & (lab[:, 0] > skin_lab[0] - 0.32)
    bare, toes = like_skin(cells), like_skin(np.concatenate(toes))
    looks.debug_feet = (round(float(bare.mean()), 2), round(float(toes.mean()), 2) if len(toes) else 0.0)
    # Low shoes show the foot too, but not the toes.
    if bare.mean() > 0.24 and (len(toes) < 20 or toes.mean() > 0.25):
        looks.feet = "BAREFOOT" if bare.mean() > 0.93 else "SANDALS"
    rest = cells[~bare] if (~bare).sum() > 40 else cells
    cv2.setRNGSeed(1)
    _, labels, centres = cv2.kmeans(rest.astype(np.float32), 3, None, (3, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(labels[:, 0], minlength=3) / len(labels)
    colourful = np.hypot(centres[:, 1], centres[:, 2])
    looks.shoe = colour.clean(centres[(share * (0.35 + colourful * (2 if looks.feet == "SHOES" else 6))).argmax()])


def measure_neck(looks, photo):
    """How high the collar goes: 1 up to the chin, 0 at the shoulders, below 0 open."""
    chin = photo.face[152, :2]
    chest = (photo.points["n_shoulder"] + photo.points["f_shoulder"]) / 2
    down = np.linspace(0.12, 1.55, 40)
    x = chin[0] + (chest[0] - chin[0]) * np.clip(down, 0, 1)
    y = chin[1] + (chest[1] - chin[1]) * down
    wide = abs(photo.points["f_shoulder"][0] - photo.points["n_shoulder"][0])
    skin, cloth = (sample(photo.parts[..., k], np.array([x + s * wide * 0.05 for s in (-1, 0, 1)]), np.array([y] * 3)).mean(axis=0) for k in (0, 1))
    share = skin / np.maximum(skin + cloth, 0.05)
    n = len(share)
    score = np.concatenate([[0], np.cumsum(share)]) + np.concatenate([np.cumsum((1 - share)[::-1])[::-1], [0]])
    cut = down[min(int(score.argmax()), n - 1)]
    beside = []
    for s in (-1, 1):
        cloth = sample(photo.parts[..., 1], (x + s * wide * 0.17)[None], y[None])[0] > 0.5
        beside.append(cloth[(down > 0.40) & (down < 0.80)].mean())
    looks.neckline = float(np.clip(cut, 0.35, 1.45))
    looks.collar = bool(np.mean(beside) > 0.65) and not looks.bare          # cloth beside the neck: a collar or hood


def measure(photo, woman=False):
    """All the looks of the person in a photo."""
    from .looks import Looks, measure_head
    looks = Looks(woman)
    measure_head(looks, photo)
    measure_body(looks, photo)
    return looks

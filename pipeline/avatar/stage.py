"""Drawing tools: puts bent pieces of the photo on a picture, with light, shadow and ink."""
import cv2
import numpy as np

INK = np.array([26, 16, 18], np.float32)      # nearly black, a little blue


def cells(dst, src):
    """For a grid of points on the picture and the same grid on the photo: which photo
    position belongs to each pixel. Returns the box on the picture, the positions there
    and which pixels are covered."""
    rows, cols = dst.shape[:2]
    low = np.floor(dst.reshape(-1, 2).min(axis=0)).astype(int) - 2
    high = np.ceil(dst.reshape(-1, 2).max(axis=0)).astype(int) + 3
    w, h = high - low
    label = np.zeros((h, w), np.int32)
    a, b, c, d = dst[:-1, :-1], dst[:-1, 1:], dst[1:, :-1], dst[1:, 1:]
    A, B, C, D = src[:-1, :-1], src[:-1, 1:], src[1:, :-1], src[1:, 1:]
    tri = np.stack([np.stack([a, b, c], 2), np.stack([d, c, b], 2)], 2).reshape(-1, 3, 2) - low
    tex = np.stack([np.stack([A, B, C], 2), np.stack([D, C, B], 2)], 2).reshape(-1, 3, 2)
    area = np.abs(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
    fixed = np.round(tri * 16).astype(np.int32)
    for i in np.flatnonzero(area > 1e-3):
        cv2.fillConvexPoly(label, fixed[i], int(i + 1), cv2.LINE_8, 4)
    # The photo position is a flat function of the picture position in every triangle.
    m = np.concatenate([tri, np.ones((len(tri), 3, 1))], axis=2)
    m[area <= 1e-3] = np.eye(3)
    f = np.linalg.solve(m, tex)                       # (triangles, 3, 2)
    ys, xs = np.nonzero(label)
    g = f[label[ys, xs] - 1]
    spot = g[:, 0] * xs[:, None] + g[:, 1] * ys[:, None] + g[:, 2]
    maps = np.full((h, w, 2), -10, np.float32)
    maps[ys, xs] = spot
    return low, maps, label > 0


class Stage:
    """The picture: colours, what is drawn, and where the ink is."""

    def __init__(self, width, height):
        self.shape = (height, width)
        self.rgb = np.zeros((height, width, 3), np.float32)
        self.solid = np.zeros(self.shape, bool)
        self.ink = np.zeros(self.shape, bool)
        self.head = np.zeros(self.shape, bool)
        self.body = np.zeros(self.shape, bool)       # the shirt, where an arm can flow into it

    def window(self, low, mask):
        """The part of a small mask that is inside the picture."""
        y0, x0 = max(0, low[1]), max(0, low[0])
        y1, x1 = max(y0, min(self.shape[0], low[1] + mask.shape[0])), max(x0, min(self.shape[1], low[0] + mask.shape[1]))
        if y1 == y0 or x1 == x0:
            return (slice(0, 0), slice(0, 0)), (slice(0, 0), slice(0, 0))      # completely outside
        return (slice(y0, y1), slice(x0, x1)), (slice(y0 - low[1], y1 - low[1]), slice(x0 - low[0], x1 - low[0]))

    def piece(self, image, dst, src):
        """A bent piece of the photo, ready to paint: its colours and its mask."""
        low, maps, mask = cells(dst, src)
        colours = cv2.remap(image, maps[..., 0], maps[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        rgb, full = np.zeros((*self.shape, 3), np.float32), np.zeros(self.shape, bool)
        there, here = self.window(low, mask)
        rgb[there], full[there] = colours[here], mask[here]
        return rgb, full

    def fill(self, points):
        m = np.zeros(self.shape, np.uint8)
        cv2.fillPoly(m, [np.round(np.asarray(points) * 16).astype(np.int32)], 1, cv2.LINE_8, 4)
        return m.astype(bool)

    def tube(self, points, radii):
        """The mask of a line with a changing thickness."""
        m = np.zeros(self.shape, np.uint8)
        p, r = np.asarray(points, float), np.asarray(radii, float)
        for (x, y), q in zip(p, r):
            cv2.circle(m, (int(round(x * 16)), int(round(y * 16))), int(round(q * 16)), 1, -1, cv2.LINE_8, 4)
        d = np.diff(p, axis=0)
        size = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        side = np.stack([-d[:, 1], d[:, 0]], axis=1) / size
        for i in range(len(d)):
            quad = np.array([p[i] + side[i] * r[i], p[i + 1] + side[i] * r[i + 1], p[i + 1] - side[i] * r[i + 1], p[i] - side[i] * r[i]])
            cv2.fillConvexPoly(m, np.round(quad * 16).astype(np.int32), 1, cv2.LINE_8, 4)
        return m.astype(bool)

    def stroke(self, points, thick):
        p = np.asarray(points, float)
        t = np.linspace(0, 1, len(p))
        return self.tube(p, thick / 2 * np.clip(np.sin(np.pi * np.clip(t, 0.04, 0.96)) * 1.5, 0.35, 1))

    def round_light(self, mask, by, deep=0.30, lit=0.10):
        """A soft shine and shade, as if a flat piece were round: 1 is unchanged. Black cloth
        needs it most, see paint()."""
        ys, xs = np.nonzero(mask)
        out = np.ones(self.shape, np.float32)
        if not len(ys):
            return out
        y0, y1, x0, x1 = max(0, ys.min() - 3), ys.max() + 4, max(0, xs.min() - 3), xs.max() + 4
        part = np.pad(mask[y0:y1, x0:x1], 1, mode="edge")
        d = np.minimum(cv2.distanceTransform(part.astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1], by)
        height = cv2.GaussianBlur(np.sqrt(np.maximum(d * (2 * by - d), 0)), (0, 0), max(1.0, by * 0.18))
        gx, gy = cv2.Sobel(height, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(height, cv2.CV_32F, 0, 1, ksize=3) / 8
        towards = (-gx * 0.55 + gy * -0.80) / np.sqrt(gx * gx + gy * gy + 1)      # light from the front and above
        out[y0:y1, x0:x1] = 1 + np.where(towards > 0, towards * lit, towards * deep)
        return out

    def outline(self, mask, thick, skip=None):
        """Ink around a shape, on whatever is behind it."""
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(thick) * 2 + 1,) * 2)
        ring = cv2.dilate(mask.astype(np.uint8), k).astype(bool) & ~mask
        if skip is not None:
            ring &= ~skip
        self.ink |= ring

    def paint(self, mask, colours, light=1.0):
        """colours is a picture, or one colour."""
        c = colours[mask] if getattr(colours, "ndim", 1) == 3 else np.asarray(colours, np.float32)
        l = light[mask][:, None] if isinstance(light, np.ndarray) else light
        # On dark cloth a shine adds light, otherwise black arms vanish on a black shirt.
        extra = np.clip(l - 1, 0, 1) * 170 * np.clip(1 - c.mean(axis=-1, keepdims=True) / 110, 0, 1) if isinstance(light, np.ndarray) else 0
        self.rgb[mask] = np.clip(c * l + extra, 0, 255)
        self.solid |= mask
        self.ink[mask] = False

    def along(self, start, towards, first, last):
        """0 near a point, 1 further on in a direction: how much a sleeve or trouser leg has
        its own colours. Before that, it flows over into the body."""
        way = np.asarray(towards, float) - start
        way = way / max(np.linalg.norm(way), 1e-6)
        yy, xx = np.ogrid[:self.shape[0], :self.shape[1]]
        far = (xx - start[0]) * way[0] + (yy - start[1]) * way[1]
        return np.clip((far - first) / (last - first), 0, 1).astype(np.float32)[..., None]

    def shade(self, mask, by):
        """Darkens what is already there, for example under an arm."""
        self.rgb[mask & self.solid] *= by

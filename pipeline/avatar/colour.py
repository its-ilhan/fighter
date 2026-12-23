"""Colours for drawn characters: always bright and clean, however dull the photo was.

Works in OKLab, where equal steps look equal to the eye. L is lightness (0 to 1),
C is how colourful something is, h is the hue. Pictures are blue, green, red.
"""
import numpy as np

INK = np.array([34, 20, 22], np.uint8)      # nearly black, a little blue


def to_lab(bgr):
    x = np.asarray(bgr, np.float64)[..., ::-1] / 255
    x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                  [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(x @ m.T)
    n = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                  [0.0259040371, 0.7827717662, -0.8086757660]])
    return lms @ n.T


def to_bgr(lab):
    lab = np.asarray(lab, np.float64)
    n = np.array([[1, 0.3963377774, 0.2158037573], [1, -0.1055613458, -0.0638541728], [1, -0.0894841775, -1.2914855480]])
    lms = (lab @ n.T) ** 3
    m = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965],
                  [-0.0041960863, -0.7034186147, 1.7076147010]])
    x = lms @ m.T
    x = np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)
    return x[..., ::-1] * 255


def lch(lab):
    return float(lab[0]), float(np.hypot(lab[1], lab[2])), float(np.arctan2(lab[2], lab[1]))


def from_lch(L, C, h):
    """The nearest colour a screen can show: less colourful if needed, never another hue."""
    for _ in range(40):
        bgr = to_bgr(np.array([L, C * np.cos(h), C * np.sin(h)]))
        if bgr.min() >= -0.5 and bgr.max() <= 255.5:
            break
        C *= 0.94
    return np.clip(bgr, 0, 255)


def vivid(lab):
    """A brighter, stronger version of a colour from the photo. True greys stay grey."""
    L, C, h = lch(lab)
    L = float(np.clip(0.56 + (L - 0.52) * 1.15, 0.25, 0.95))
    strength = float(np.clip((C - 0.010) / 0.014, 0, 1))
    if strength <= 0:
        # Black and grey clothes get a cool tint, so they don't look dead.
        return np.array([L, *(0.016 * np.array([np.cos(-1.45), np.sin(-1.45)]))])
    # Dark colours need the biggest push to be seen at all; beige should stay beige.
    push = float(np.interp(L, [0.42, 0.72], [0.080, 0.018]))
    C = min(0.016 * (1 - strength) + strength * (push + C * 1.65), 0.225)
    if L < 0.46:
        L += 0.07 * strength                    # dark blue should read as blue, not black
    if L > 0.86:
        C *= 0.55                               # nearly white stays nearly white
    return np.array([L, C * np.cos(h), C * np.sin(h)])


def ramp(lab, soft=1.0):
    """Five tones of one colour, from deep shadow to highlight.

    Shadows lean towards purple and highlights towards yellow, as in drawn art.
    """
    L, C, h = lch(lab)
    down = (0.075 + 0.105 * L) * soft
    up = (0.050 + 0.055 * (1 - L)) * soft

    def lean(target, amount):
        away = (target - h + np.pi) % (2 * np.pi) - np.pi
        return h + np.clip(away, -amount, amount)
    purple, yellow = -1.25, 1.75
    out = [from_lch(max(L - 2.0 * down, 0.12), C * 1.02 + 0.010, lean(purple, 0.30)),
           from_lch(max(L - down, 0.16), C * 1.06 + 0.006, lean(purple, 0.16)),
           from_lch(L, C, h),
           from_lch(min(L + up, 0.98), C * 0.98, lean(yellow, 0.08)),
           from_lch(min(L + 2.1 * up, 0.99), C * 0.86, lean(yellow, 0.14))]
    return np.array(out).round().astype(np.uint8)


# Skin tones from deep to light. Every one is warm and healthy looking.
SKIN = [(0.40, 0.068, 0.86), (0.47, 0.082, 0.88), (0.54, 0.093, 0.92), (0.61, 0.098, 0.97),
        (0.68, 0.097, 1.02), (0.74, 0.090, 1.05), (0.80, 0.078, 1.07), (0.86, 0.060, 1.08), (0.90, 0.045, 1.08)]


def skin(depth):
    """Skin for a lightness between 0 (deepest) and 8 (lightest)."""
    depth = float(np.clip(depth, 0, len(SKIN) - 1))
    i = min(int(depth), len(SKIN) - 2)
    a, b = np.array(SKIN[i]), np.array(SKIN[i + 1])
    L, C, h = a + (b - a) * (depth - i)
    return np.array([L, C * np.cos(h), C * np.sin(h)])

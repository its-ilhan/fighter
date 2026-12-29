"""Repairs the light in a photo, so that every colour is what it was in real life.

A dark room, haze, a yellow lamp and a weak camera all change colours. The one thing that is
known in every photo is the face: skin has nearly the same hue in everybody, from the deepest
to the lightest. So the light is worked out from the skin first, and only then from white
things in the room, because a wall can have any colour.
"""
import cv2
import numpy as np

from . import colour

OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
        148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
EYES = ([33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
        [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466])


def area(shape, points):
    out = np.zeros(shape, np.uint8)
    cv2.fillPoly(out, [np.round(points).astype(np.int32)], 1)
    return out > 0


def face_skin(photo):
    """Which pixels are the skin of the face."""
    oval = area(photo.mask.shape, photo.face[OVAL, :2])
    skin = oval & (photo.parts[..., 0] > 0.75) & (photo.parts[..., 2] < 0.25)
    if skin.sum() < 60:                            # a beard, a mask or a very small face
        middle = photo.face[OVAL, :2].mean(axis=0)
        skin = area(photo.mask.shape, middle + (photo.face[OVAL, :2] - middle) * 0.7)
    return skin


def usual(pixels):
    """The colour of a surface without its shadows and shiny spots."""
    level = pixels.mean(axis=1)
    low, high = np.percentile(level, [40, 95])
    return np.median(pixels[(level >= low) & (level <= high)], axis=0)


def haze(x, person, eyes):
    """What a dirty lens or bright air adds to every pixel: nothing is darker than this.
    Somebody with fair hair in white clothes may have nothing dark but the eyes."""
    calm = cv2.GaussianBlur(x, (0, 0), 1.6)
    low = np.minimum(np.percentile(calm[person], 0.8, axis=0), np.percentile(calm[::3, ::3].reshape(-1, 3), 0.4, axis=0))
    if eyes.sum() > 12:
        low = np.minimum(low, np.percentile(cv2.GaussianBlur(x, (0, 0), 0.8)[eyes], 4, axis=0))
    low = np.minimum(low, low.min() * 1.25)         # haze is grey: something dark red isn't haze
    return np.maximum(low - 7, 0) * np.interp(low.mean(), [14, 34], [0, 1])


def ratios(bgr):
    """Red and blue next to green. The brightness doesn't matter here."""
    x = np.maximum(np.asarray(bgr, float), 1.0)
    return np.stack([np.log(x[..., 2] / x[..., 1]), np.log(x[..., 0] / x[..., 1])], axis=-1)


def tint(x, skin, person, white):
    """The colour of the light, as red and blue next to green."""
    s = ratios(skin)
    small = cv2.resize(x, None, fx=0.2, fy=0.2, interpolation=cv2.INTER_AREA)
    own = cv2.resize(person.astype(np.uint8), (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    level = small.mean(axis=2)
    bright = (level > white * 0.42) & (small.max(axis=2) < 250)
    spots, weight = ratios(small[bright]), np.where(own[bright], 0.6, 1.0) * level[bright] / white
    if len(spots) < 30:
        spots, weight = np.zeros((1, 2)), np.zeros(1)
    step = max(1, len(spots) // 2500)
    spots, weight = spots[::step], weight[::step] / max(weight[::step].sum(), 1e-6)
    r, b = np.meshgrid(np.arange(-0.60, 0.61, 0.03), np.arange(-0.99, 0.70, 0.03))
    # Skin lies on a line: the redder it is, the less blue it has. Light skin is less red.
    red, blue = s[0] - r, s[1] - b
    light = colour.to_lab(skin / white * 240)[0]
    expected = np.interp(light, [0.45, 0.58, 0.72, 0.86], [0.42, 0.36, 0.26, 0.18])
    cost = 0.5 * ((blue + 0.60 * red + 0.02) / 0.050) ** 2 + 0.5 * ((red - expected) / 0.11) ** 2
    cost += 8 * np.maximum(0.12 - red, 0) / 0.05
    # Most light is white, then yellow or blue; green and pink light is rare.
    warm = (r * 0.42 - b * 0.91)
    odd = (r * 0.91 + b * 0.42)
    cost += 0.5 * (warm / 0.40) ** 2 + 0.5 * (odd / 0.13) ** 2 + 1.6 * np.minimum(np.hypot(r, b) / 0.06, 1)
    # Things that would be white in this light.
    away = ((spots[:, 0, None, None] - r) ** 2 + (spots[:, 1, None, None] - b) ** 2) / 0.055 ** 2
    cost -= 2.4 * np.sqrt((np.exp(-0.5 * away) * weight[:, None, None]).sum(axis=0))
    # And nothing white or cream should turn blue.
    cold = lambda red, blue: 1 / (1 + np.exp(-(blue - red - 0.10) / 0.02))
    was = cold(spots[:, 0], spots[:, 1])
    cost += 4.0 * (np.maximum(cold(spots[:, 0, None, None] - r, spots[:, 1, None, None] - b) - was[:, None, None], 0) * weight[:, None, None]).sum(axis=0) ** 0.5
    i, j = np.unravel_index(cost.argmin(), cost.shape)
    return np.array([r[i, j], b[i, j]])


def skin_tone(clues):
    """How light the skin is, from 0 (deepest) to 8 (lightest).

    The clues: how light it is next to the brightest thing in the photo, how red it is, and
    how much whiter the eyes are. In a dark photo everything looks deeper than it is.
    """
    light, red, eye, dark = clues
    return float(np.clip(5.2 + 5.0 * (light - 0.75) - 3.0 * (red - 0.24) - 3.4 * (eye - 1.05) + 0.5 * dark, 0.3, 7.6))


def finish(x, dark):
    """The last touch: a dark photo has shadows that are too deep, a bright one white spots."""
    if dark > 0:
        middle = 150.0                             # about where the face is, so that stays
        x = x * np.minimum(np.maximum(x.max(axis=2, keepdims=True), 1) / middle, 1) ** (-0.22 * dark)
    top = x.max(axis=2, keepdims=True)             # bright spots get calmer, not white: the colour stays
    x = x * np.where(top > 200, 200 + 52 * (1 - np.exp(-(top - 200) / 52)), top) / np.maximum(top, 1)
    return np.clip(x, 0, 255).astype(np.uint8)


def repair(photo):
    """Fills in the repaired image, how light the skin is (tone) and its colour (skin)."""
    raw = photo.raw
    person = photo.mask > 0.8
    if person.sum() < 1000:
        person = photo.mask > 0.5
    skin_area = face_skin(photo)
    # Grain: what changes from one pixel to the next on the person.
    grey = cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY).astype(np.float32)
    grain = 1.48 * float(np.median(np.abs(grey - cv2.GaussianBlur(grey, (0, 0), 1.2))[person]))
    x = cv2.bilateralFilter(raw, 7, 22, 5).astype(np.float32)
    eyes = area(photo.mask.shape, photo.face[EYES[0], :2]) | area(photo.mask.shape, photo.face[EYES[1], :2])
    bright = haze(x, person, eyes)
    x = np.maximum(x - bright, 0)
    calm = cv2.GaussianBlur(x, (0, 0), 1.5)
    skin = usual(calm[skin_area])
    white = max(np.percentile(calm[::4, ::4].max(axis=2), 98.5), np.percentile(calm[person].max(axis=1), 97), 20.0)
    first = white
    red, blue = tint(calm, skin, person, white)
    gain = np.exp([-blue, 0.0, -red])
    gain /= gain @ (0.15, 0.60, 0.25)
    x, calm, skin = x * gain, calm * gain, skin * gain
    white = max(np.percentile(calm[::4, ::4].max(axis=2), 98.5), np.percentile(calm[person].max(axis=1), 97), 20.0)
    eye = np.percentile(calm[eyes].mean(axis=1), 92) / max(skin.mean(), 1) if eyes.sum() > 12 else 1.05
    photo.clues = (float(colour.to_lab(np.clip(skin / white * 240, 0, 255))[0]), float(ratios(skin)[0]), float(np.clip(eye, 0.6, 1.4)), float(np.interp(first, [90, 190], [1, 0])))
    photo.tone = skin_tone(photo.clues)
    # The face becomes as light as this skin is in daylight, and everything else with it.
    goal = colour.skin(photo.tone)[0] * 0.98
    levels = np.linspace(0.2, 8.0, 400)
    lift = float(levels[np.abs(colour.to_lab(np.clip(skin * levels[:, None], 0, 255))[:, 0] - goal).argmin()])
    photo.dark = photo.clues[3]
    x = finish(x * lift, photo.dark)
    if grain * lift > 2.6:
        # Grain in the dark is mostly coloured, so only the colours are smoothed a lot.
        x = cv2.bilateralFilter(x, 9, min(20 * grain * lift / 2.6, 60), 6)
        ycc = cv2.cvtColor(x, cv2.COLOR_BGR2YCrCb)
        small = cv2.resize(ycc[..., 1:], None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        small = np.dstack([cv2.medianBlur(small[..., k].copy(), 5) for k in (0, 1)])
        small = cv2.resize(small, (ycc.shape[1], ycc.shape[0]), interpolation=cv2.INTER_LINEAR)
        keep = np.clip((np.abs(ycc[..., 1:].astype(np.float32) - small).max(axis=2, keepdims=True) - 26) / 20, 0, 1)      # a real pattern stays
        ycc[..., 1:] = (small * (1 - keep) + ycc[..., 1:] * keep).astype(np.uint8)
        x = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)
    photo.image, photo.light, photo.grain = x, (gain * lift, white * lift), grain * lift
    photo.skin = colour.to_lab(usual(cv2.GaussianBlur(x, (0, 0), 1.0)[skin_area].astype(np.float32)))
    photo.close = finish(np.maximum(photo.head - bright, 0) * gain * lift, photo.dark)

"""People drawn with simple shapes, so the avatar maker can be tested without anybody's
photo. Their joints and faces are known, so no body model is needed either."""
import cv2
import numpy as np

from avatar.looks import BROW, EYE, LIPS, OVAL
from avatar.photo import Photo, close_up, plain_face

H, W = 1200, 760
WALL = (214, 218, 222)


def person(skin=(110, 150, 200), hair=(28, 26, 30), hair_length=0.0, bald=False, scarf=None, beard=False, top=(60, 60, 200), stripes=None,
           bottom=(120, 70, 40), checks=None, sleeve=2.0, leg=2.0, hem=0.0, lungi=False, loose=1.0, shoe=(240, 240, 240), sandals=False, wide=1.0):
    """Colours are blue, green, red. sleeve and leg go to 2, as in the avatar maker."""
    image, mask = np.full((H, W, 3), WALL, np.uint8), np.zeros((H, W), np.uint8)
    x, w = W / 2, 96 * wide

    def line(a, b, thick, colour):
        for on, c in ((image, colour), (mask, 255)):
            cv2.line(on, tuple(map(int, a)), tuple(map(int, b)), c, int(thick), cv2.LINE_AA)

    def shape(points, colour):
        for on, c in ((image, colour), (mask, 255)):
            cv2.fillPoly(on, [np.array(points, np.int32)], c, cv2.LINE_AA)

    def patterned(points, colour, lines, both):
        """A shape with lines on it."""
        shape(points, colour)
        if lines is None:
            return
        area = np.zeros((H, W), np.uint8)
        cv2.fillPoly(area, [np.array(points, np.int32)], 255)
        over = image.copy()
        for q in range(0, W, 44):
            cv2.line(over, (q, 0), (q, H), lines, 14)
        if both:
            for q in range(0, H, 44):
                cv2.line(over, (0, q), (W, q), lines, 14)
        image[area > 0] = over[area > 0]
    p = {}
    for side, s in (("n", -1), ("f", 1)):
        p |= {f"{side}_shoulder": (x + s * w, 290), f"{side}_elbow": (x + s * (w + 48), 455), f"{side}_wrist": (x + s * (w + 66), 600), f"{side}_index": (x + s * (w + 70), 655),
              f"{side}_hip": (x + s * w * 0.58, 610), f"{side}_knee": (x + s * w * 0.72, 840), f"{side}_ankle": (x + s * w * 0.76, 1065),
              f"{side}_heel": (x + s * w * 0.72, 1090), f"{side}_toe": (x + s * w * 0.90, 1140)}
    p = {k: np.array(v, float) for k, v in p.items()}

    def limb(a, b, c, size1, size2, until, cloth, lines, both):
        """An arm or leg in skin, with cloth up to a point."""
        line(a, b, size1 * 0.86, skin)
        line(b, c, size2 * 0.80, skin)
        if until <= 0:
            return
        for i, (m, n, size) in enumerate(((a, b, size1), (b, c, size2))):
            t = np.clip(until - i, 0, 1)
            if t > 0:
                d = (n - m) / np.linalg.norm(n - m)
                q, e = np.array([-d[1], d[0]]) * size / 2, m + (n - m) * t
                patterned([m + q, m - q, e - q, e + q], cloth, lines, both)
                if t == 1 and until > 1 and i == 0:
                    line(n, n, size * 0.98, cloth)
    if hair_length:
        shape([(x - 88, 130), (x + 88, 130), (x + 100, 235 + hair_length * 180), (x - 100, 235 + hair_length * 180)], hair)
    for s in "nf":
        toe, ankle = p[f"{s}_toe"], p[f"{s}_ankle"]
        line(ankle, toe, 46, skin if sandals else shoe)
        if sandals:
            line(toe + (-22, 14), toe + (22, 14), 12, shoe)
            line(toe + (0, 4), toe + (-20, -34), 12, shoe)
            line(toe + (0, 4), toe + (20, -34), 12, shoe)
        limb(p[f"{s}_hip"], p[f"{s}_knee"], ankle, 92 * wide * loose, 74 * wide * loose, 0 if lungi else leg, bottom, checks, True)
        line(p[f"{s}_wrist"], p[f"{s}_index"], 32, skin)
        limb(p[f"{s}_shoulder"], p[f"{s}_elbow"], p[f"{s}_wrist"], 62 * wide, 50 * wide, sleeve, top, stripes, False)
    if lungi:
        patterned([(x - w * 0.95, 590), (x + w * 0.95, 590), (x + w * 1.25, 1040), (x - w * 1.25, 1040)], bottom, checks, True)
    line((x, 225), (x, 300), 62, scarf or skin)
    if hem:
        patterned([(x - w * 0.9, 560), (x + w * 0.9, 560), (x + w * 1.22, 610 + 230 * hem), (x - w * 1.22, 610 + 230 * hem)], top, stripes, False)
    patterned([(x - w - 10, 278), (x - 44, 252), (x + 44, 252), (x + w + 10, 278), (x + w * 0.88, 640), (x - w * 0.88, 640)], top, stripes, False)

    face = plain_face()
    face = (face - face[[234, 454]].mean(axis=0)) / np.ptp(face[[234, 454], 0]) * 150 + (x, 150, 0)
    if not bald:
        cover = scarf or hair
        for on, c in ((image, cover), (mask, 255)):
            cv2.ellipse(on, (int(x), 122), (92, 104), 0, 0, 360, c, -1, cv2.LINE_AA)
        if scarf:
            shape([(x - 90, 130), (x + 90, 130), (x + 80, 285), (x, 330), (x - 80, 285)], scarf)
    elif True:
        for on, c in ((image, skin), (mask, 255)):
            cv2.ellipse(on, (int(x), 122), (80, 94), 0, 0, 360, c, -1, cv2.LINE_AA)
    shape(face[OVAL, :2], skin)
    if not bald:
        shape([(x - 74, 128), (x - 62, 78), (x, 66), (x + 62, 78), (x + 74, 128), (x + 88, 90), (x + 40, 28), (x - 40, 28), (x - 88, 90)], scarf or hair)
    if beard:
        jaw = face[[132, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397, 288, 361], :2]
        shape(np.vstack([jaw, face[[287, 270, 0, 40, 57], :2] - (0, 12)]), tuple(int(c * 1.1) for c in hair))
    # What the recogniser would say: skin, cloth and hair.
    same = lambda colour: np.abs(image.astype(int) - np.array(colour)).max(axis=2) < 12
    is_hair = same(hair) | same([int(c * 1.1) for c in hair])
    parts = np.dstack([same(skin), ~same(skin) & ~is_hair, is_hair & ~same(skin)]).astype(np.float32) * (mask[..., None] > 128)
    parts = cv2.GaussianBlur(parts, (0, 0), 1.5)
    for side in ("near", "far"):
        cv2.fillPoly(image, [face[EYE[side], :2].astype(np.int32)], (235, 238, 240), cv2.LINE_AA)
        cv2.circle(image, tuple(face[EYE[side], :2].mean(axis=0).astype(int)), 6, (30, 30, 40), -1, cv2.LINE_AA)
        cv2.fillPoly(image, [cv2.convexHull(face[BROW[side], :2].astype(np.int32))], tuple(int(c) for c in hair), cv2.LINE_AA)
    cv2.fillPoly(image, [face[LIPS, :2].astype(np.int32)], (95, 95, 185), cv2.LINE_AA)
    p |= {"nose": face[1, :2], "r_eye": face[EYE["near"], :2].mean(axis=0), "l_eye": face[EYE["far"], :2].mean(axis=0),
          "r_ear": face[234, :2], "l_ear": face[454, :2], "mouth_r": face[61, :2], "mouth_l": face[291, :2]}
    return photo_of(image, mask.astype(np.float32) / 255, p, face, parts)


def photo_of(image, mask, points, face, parts):
    return Photo(image, mask, points, {k: 1.0 for k in points}, face, parts, close_up(image, face, (0, 0), 1.0))


WOMEN = {"long hair, kameez", "scarf", "stripes, blond"}
PEOPLE = {
    "shirt and jeans": {},
    "t-shirt, shorts, broad": dict(sleeve=0.6, leg=1.05, top=(60, 170, 70), bottom=(70, 70, 75), skin=(58, 82, 128), wide=1.25, shoe=(40, 40, 45)),
    "long hair, kameez": dict(hair_length=1.0, hem=1.1, top=(150, 60, 170), bottom=(235, 235, 235), skin=(125, 165, 215), sandals=True, shoe=(60, 150, 220), wide=0.88),
    "scarf": dict(scarf=(170, 120, 40), top=(90, 40, 120), hem=0.8, bottom=(50, 45, 45), skin=(130, 172, 220), wide=0.88),
    "lungi, no hair, beard": dict(bald=True, beard=True, lungi=True, checks=(210, 215, 220), bottom=(110, 60, 40), sleeve=0.0, top=(240, 240, 240), sandals=True, shoe=(40, 40, 160)),
    "stripes, blond": dict(hair=(90, 160, 205), stripes=(235, 235, 240), top=(170, 80, 30), skin=(165, 195, 235), sleeve=1.0),
    "panjabi": dict(hem=1.0, top=(70, 60, 160), bottom=(225, 230, 235), beard=True, skin=(85, 120, 170), sandals=True, shoe=(35, 55, 90)),
}

"""Step 1 of an avatar: open one photo, repair the light, and find the person.

Dark, hazy, tinted or grainy photos are normal, so everything after this works on a
repaired copy.
"""
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from . import colour

MODEL = Path(__file__).parent.parent / "models" / "silueta.onnx"
WORK_HEIGHT = 1200           # the person is always brought to this size first
BIGGEST = 2000               # larger photos are made smaller, which loses nothing
SMALLEST_FACE = 13           # pixels in the photo itself; below this a face is only a blot
CHEEKS = [50, 280, 205, 425, 187, 411, 36, 266, 4, 195, 151, 108, 337]     # face points that show skin

# MediaPipe's numbers. "n" is the side nearest to the viewer once the fighter faces
# right, which is the person's own right side.
POINTS = {
    "nose": 0, "l_eye": 2, "r_eye": 5, "l_ear": 7, "r_ear": 8, "mouth_l": 9, "mouth_r": 10,
    "f_shoulder": 11, "n_shoulder": 12, "f_elbow": 13, "n_elbow": 14, "f_wrist": 15, "n_wrist": 16,
    "f_index": 19, "n_index": 20, "f_hip": 23, "n_hip": 24, "f_knee": 25, "n_knee": 26,
    "f_ankle": 27, "n_ankle": 28, "f_heel": 29, "n_heel": 30, "f_toe": 31, "n_toe": 32,
}


class PhotoProblem(Exception):
    """The photo can't be used. The message is written for the player."""


class Photo:
    def __init__(self, image, mask, points, seen, face, raw=None):
        self.image = image      # repaired; blue, green, red
        self.mask = mask        # 0 to 1: how much a pixel belongs to the person
        self.points = points    # name -> np.array([x, y])
        self.seen = seen        # name -> 0 to 1, how sure the model is
        self.face = face        # 468 points of the face: x, y and depth, in pixels
        # How light the skin is, and how sure that is. Repairing the light would hide it.
        self.skin_level = skin_level(image if raw is None else raw, mask, face)

    def __getitem__(self, name):
        return self.points[name]


def open_image(source):
    """Opens a photo the right way up, in normal screen colours."""
    image = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source)
    profile = image.info.get("icc_profile")
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
    image = image.convert("RGB")
    if profile:
        try:
            image = ImageCms.profileToProfile(image, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                              ImageCms.createProfile("sRGB"))
        except ImageCms.PyCMSError:
            pass
    rgb = np.asarray(image)[..., ::-1]
    scale = min(1.0, BIGGEST / max(rgb.shape[:2]))
    return cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else rgb.copy()


def stretch(image, area=None, black=0.6, white=97.0, most=5.0, tint=None):
    """Sets the darkest part to black and the brightest to white. The darks are set per
    colour, which removes haze. tint works out how to take a colour cast away, before
    anything is cut off at white."""
    x = image.astype(np.float32)
    part = x[area] if area is not None else x.reshape(-1, 3)
    part = part[:: max(1, len(part) // 200000)]
    low = np.percentile(part, black, axis=0)
    x -= np.maximum(low - 6, 0)
    x = np.maximum(x, 0)
    if tint is not None:
        x *= tint(x).astype(np.float32)
    top = np.percentile(x[::4, ::4].reshape(-1, 3).mean(axis=1), white)
    if area is not None:
        # In front of a dark wall, the person is the brightest thing there is.
        top = max(top, np.percentile(x[area][:: max(1, area.sum() // 50000)].mean(axis=1), 95))
    return np.clip(x * np.clip(222 / max(top, 1.0), 1.0, most), 0, 255).astype(np.uint8)


def white_balance(face, mask):
    """Finds the yellow, green or blue tint of the light, from the brightest surface
    behind the person.

    A coloured wall is not a coloured light: the tint is only taken out as far as that
    makes the skin look more like skin.
    """
    def gains(x):
        small = x[::4, ::4][mask[::4, ::4] < 0.1]
        if len(small) < 400:
            return np.ones(3)
        level = small.mean(axis=1)
        bright = small[(level > np.percentile(level, 78)) & (level < np.percentile(level, 99))]
        wall = np.median(bright, axis=0)
        spots = np.concatenate([x[max(0, int(p[1]) - 3):int(p[1]) + 4, max(0, int(p[0]) - 3):int(p[0]) + 4].reshape(-1, 3) for p in face[CHEEKS]])
        spots = spots[spots.mean(axis=1) >= np.percentile(spots.mean(axis=1), 45)]
        cheek = np.median(spots, axis=0)
        lift = 222 / max(wall.mean(), 1.0)
        best, out = None, np.ones(3)
        _, C0, h0 = colour.lch(colour.to_lab(np.clip(cheek * lift, 0, 255)))
        # When the skin already has a skin colour, it is the wall that is blue, not the light.
        wrong = max(np.clip((abs(h0 - 0.92) - 0.22) / 0.2, 0, 1), np.clip((C0 - 0.095) / 0.035, 0, 1))
        for strength in np.linspace(0, 1, 11):
            g = (wall.mean() / np.maximum(wall, 1.0)) ** strength
            _, C, h = colour.lch(colour.to_lab(np.clip(cheek * g * lift, 0, 255)))
            w = colour.to_lab(np.clip(wall * g * lift, 0, 255))
            cost = (max(0.0, abs(h - 0.90) - 0.10) * 0.8 + 5 * max(0.0, C - 0.085) + 6 * max(0.0, 0.028 - C)
                    + (0.8 + 2.4 * wrong) * float(np.hypot(w[1], w[2])) + 0.12 * strength * (1 - wrong))
            if best is None or cost < best - 1e-4:
                best, out = cost, g
        return out
    return gains


def repair(image, mask, face):
    """The photo as it would look in good light."""
    person = mask > 0.9
    image = cv2.bilateralFilter(image, 7, 22, 5)
    # Never lighter than the face can take: a purple shirt is not a badly lit white one.
    cheek = np.median(np.concatenate([image[max(0, int(p[1]) - 3):int(p[1]) + 4, max(0, int(p[0]) - 3):int(p[0]) + 4].reshape(-1, 3) for p in face[CHEEKS]]).mean(axis=1))
    most = float(np.clip(190 / max(cheek, 1.0), 1.0, 5.0))
    image = stretch(image, person if person.sum() > 2000 else None, 0.8, most=most, tint=white_balance(face, mask))
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    middle = np.median(grey[person]) if person.any() else 128
    if middle < 60:
        # Still dark: a curve that lifts the middle and leaves black and white alone.
        gamma = np.clip(np.log(74 / 255) / np.log(max(middle, 4) / 255), 0.55, 1.0)
        image = (255 * (image / 255.0) ** gamma).astype(np.uint8)
    return image


_session = None


def cut_out(image):
    """How much each pixel belongs to the person, from 0 to 1 (U2-Net, small version)."""
    global _session
    if _session is None:
        import onnxruntime
        _session = onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    size = 320
    small = cv2.resize(image[..., ::-1], (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)
    small = (small / max(small.max(), 1e-6) - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    data = small.transpose(2, 0, 1)[None].astype(np.float32)
    out = _session.run(None, {_session.get_inputs()[0].name: data})[0][0, 0]
    out = (out - out.min()) / max(out.max() - out.min(), 1e-6)
    return np.clip(cv2.resize(out, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_CUBIC), 0, 1)


def only_person(mask, points):
    """Keeps the shape that holds the body, not the chair next to it."""
    solid = (mask > 0.5).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(solid)
    if count < 2:
        return mask
    votes = np.zeros(count)
    for name in ("nose", "n_shoulder", "f_shoulder", "n_hip", "f_hip"):
        x, y = points[name]
        if 0 <= int(y) < mask.shape[0] and 0 <= int(x) < mask.shape[1]:
            votes[labels[int(y), int(x)]] += 1
    votes[0] = 0
    best = votes.argmax() if votes.max() > 0 else 1 + stats[1:, cv2.CC_STAT_AREA].argmax()
    return mask * cv2.dilate((labels == best).astype(np.uint8), np.ones((9, 9)))


def find_joints(image):
    import mediapipe as mp
    h, w = image.shape[:2]
    top, side = h // 16, w // 7
    roomy = cv2.copyMakeBorder(image, top, top, side, side, cv2.BORDER_REPLICATE)
    with mp.solutions.pose.Pose(static_image_mode=True, model_complexity=1, min_detection_confidence=0.35) as model:
        found = model.process(roomy[..., ::-1])
    if not found.pose_landmarks:
        return None, None
    marks = found.pose_landmarks.landmark
    points = {name: np.array([marks[i].x * roomy.shape[1] - side, marks[i].y * roomy.shape[0] - top])
              for name, i in POINTS.items()}
    return points, {name: marks[i].visibility for name, i in POINTS.items()}


def body_box(points, seen, size):
    """The part of a picture that holds the whole person, with some room around it:
    left, top, right and bottom."""
    h, w = size
    there = np.array([p for name, p in points.items() if seen[name] > 0.3 and -0.1 * w < p[0] < 1.1 * w and -0.1 * h < p[1] < 1.1 * h])
    if len(there) < 4:
        there = np.array(list(points.values()))
    neck = (points["n_shoulder"] + points["f_shoulder"]) / 2
    head = max(np.linalg.norm(points["nose"] - neck), h * 0.02)
    left, top = there.min(axis=0) - (head * 0.9, 0)
    right, bottom = there.max(axis=0) + (head * 0.9, head * 0.45)
    top = min(top, points["nose"][1] - head * 1.55)              # room for hair, a bun or a cap
    if min(seen["n_ankle"], seen["f_ankle"]) < 0.3:
        bottom = max(bottom, h)                                  # the legs may go on where the model lost them
    tall, middle = bottom - top, (left + right) / 2
    wide = max(right - left, tall * 0.42)
    left, right = min(left, middle - wide / 2), max(right, middle + wide / 2)
    return (int(max(0, left)), int(max(0, top)), int(np.ceil(min(w, right))), int(np.ceil(min(h, bottom))))


def find_person(image):
    """Looks for somebody anywhere in the picture, near or far, and returns the box
    around them. It doesn't matter where they stand."""
    h, w = image.shape[:2]
    windows = [(0, 0, w, h)]
    if w > h * 0.8:
        # A wide picture: also look at parts of it, where a small person is larger.
        part = min(w, int(h * 0.8))
        windows += [(int((w - part) * t), 0, int((w - part) * t) + part, h) for t in (0.5, 0.0, 1.0, 0.25, 0.75)]
    windows += [(int(w * 0.2), int(h * 0.2), int(w * 0.8), h)]
    for soften in (0, 1.6):
        for x0, y0, x1, y1 in windows:
            part = image[y0:y1, x0:x1]
            scale = min(1.0, 900 / max(part.shape[:2]))
            part = cv2.resize(part, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            points, seen = find_joints(cv2.GaussianBlur(part, (0, 0), soften) if soften else part)
            if points is None or min(seen["nose"], seen["n_shoulder"], seen["f_shoulder"]) < 0.4:
                continue
            points = {name: p / scale + (x0, y0) for name, p in points.items()}
            return body_box(points, seen, (h, w))
    return None


def find_face(image, points):
    """468 points of the face with their depth. Looks at close-ups of the head, turned
    upright and in better light, until a face is found."""
    import mediapipe as mp
    eyes = points["l_eye"] - points["r_eye"]
    tilt = np.arctan2(eyes[1], max(eyes[0], 1e-3))
    tilt = tilt if abs(tilt) < 1.0 else 0.0
    middle = (points["l_eye"] + points["r_eye"]) * 0.3 + (points["mouth_l"] + points["mouth_r"]) * 0.2
    neck = (points["n_shoulder"] + points["f_shoulder"]) / 2
    reach = max(np.linalg.norm(points["l_ear"] - points["r_ear"]) * 1.4, np.linalg.norm(neck - points["nose"]) * 0.75, 24)
    size = 560
    for grow, better in ((1.0, False), (1.45, False), (1.0, True), (0.75, True), (1.45, True), (2.2, True)):
        wide = reach * grow * 2
        c, s = np.cos(tilt) * wide / size, np.sin(tilt) * wide / size
        back = np.array([[c, -s, middle[0] - (c - s) * size / 2], [s, c, middle[1] - (s + c) * size / 2]])
        crop = cv2.warpAffine(image, back, (size, size), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        if better:
            lab = cv2.cvtColor(cv2.bilateralFilter(crop, 9, 30, 7), cv2.COLOR_BGR2LAB)
            lab[..., 0] = cv2.createCLAHE(2.5, (4, 4)).apply(lab[..., 0])
            crop = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, refine_landmarks=False, min_detection_confidence=0.25) as model:
            found = model.process(crop[..., ::-1])
        if found.multi_face_landmarks:
            marks = np.array([[m.x * size, m.y * size, m.z * wide] for m in found.multi_face_landmarks[0].landmark])
            flat = np.column_stack([marks[:, :2], np.ones(len(marks))]) @ back.T
            return np.column_stack([flat, marks[:, 2]])
    return None


def plain_face():
    """An average face of nobody in particular: 468 points, x right, y down.

    It is the canonical face model of MediaPipe (Apache License 2.0).
    """
    p = np.array(json.loads((Path(__file__).parent / "plain_face.json").read_text()))
    return np.stack([p[:, 0], -p[:, 1], -p[:, 2]], axis=1)


def guess_face(points):
    """When a face is too small or blurred to be measured: an average face, laid over the
    eyes, nose and mouth of the person."""
    face = plain_face()
    there = np.array([points[k] for k in ("r_eye", "l_eye", "nose", "mouth_r", "mouth_l")])
    here = np.array([face[[33, 133], :2].mean(axis=0), face[[263, 362], :2].mean(axis=0), face[4, :2], face[61, :2], face[291, :2]])
    a, b = here - here.mean(axis=0), there - there.mean(axis=0)
    size = (a ** 2).sum()
    c, s = (a * b).sum() / size, (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / size
    flat = (face[:, :2] - here.mean(axis=0)) @ np.array([[c, s], [-s, c]]) + there.mean(axis=0)
    return np.column_stack([flat, face[:, 2] * np.hypot(c, s)])


def swap(name):
    """The same joint on the other side of the body."""
    return {"n_": "f_", "f_": "n_"}.get(name[:2], name[:2]) + name[2:]


def fill_body(mask, points, seen):
    """A white shirt on a white wall can be missed. Between the shoulders and the hips,
    and along the bones, there is always a body."""
    wide = np.linalg.norm(points["f_shoulder"] - points["n_shoulder"])
    chest, hips = (points["n_shoulder"] + points["f_shoulder"]) / 2, (points["n_hip"] + points["f_hip"]) / 2
    body = np.zeros(mask.shape, np.uint8)
    corners = [chest + (points[a] - chest) * 0.80 + (0, wide * 0.10) for a in ("n_shoulder", "f_shoulder")]
    corners += [hips + (points[a] - hips) * 1.15 for a in ("f_hip", "n_hip")]
    cv2.fillConvexPoly(body, np.round(corners).astype(np.int32), 1)
    for a, b, thick in (("shoulder", "elbow", 0.12), ("elbow", "wrist", 0.09), ("hip", "knee", 0.16), ("knee", "ankle", 0.10)):
        for side in "nf":
            if min(seen[f"{side}_{a}"], seen[f"{side}_{b}"]) > 0.6:
                cv2.line(body, *(tuple(int(round(v)) for v in points[f"{side}_{j}"]) for j in (a, b)), 1, max(2, int(wide * thick)))
    return np.maximum(mask, cv2.GaussianBlur(body.astype(np.float32), (0, 0), 2.0))


def skin_level(image, mask, face):
    """How light the skin is in the photo, from 0 to 1, and how sure that is.

    The camera already evens out most light, so only as much is corrected as the
    brightest surface needs. In a dark photo that is a guess.
    """
    x = image.astype(np.float32)
    person = mask > 0.9
    haze = np.percentile(x[person], 0.8, axis=0) if person.sum() > 2000 else np.zeros(3)
    x = np.maximum(x - np.maximum(haze - 28, 0), 0)
    top = np.percentile(x[::4, ::4].reshape(-1, 3).mean(axis=1), 97)
    if person.any():
        top = max(top, np.percentile(x[person].mean(axis=1), 95))
    gain = float(np.clip(222 / max(top, 1.0), 1.0, 6.0))
    spots = np.concatenate([x[max(0, int(p[1]) - 3):int(p[1]) + 4, max(0, int(p[0]) - 3):int(p[0]) + 4].reshape(-1, 3) for p in face[CHEEKS]])
    light = colour.to_lab(np.clip(spots * gain, 0, 255))[:, 0]
    return float(np.median(light[light >= np.percentile(light, 45)])), float(np.interp(gain, [1.25, 3.0], [1.0, 0.4]))


def check(points, seen, face, mask, scale):
    """Only refuses photos that really can't work."""
    if (mask > 0.5).mean() < 0.02:
        raise PhotoProblem("I can't tell you apart from the background. Stand in front of a plainer wall.")
    across = (points["f_shoulder"][0] - points["n_shoulder"][0])
    down = np.linalg.norm((points["n_shoulder"] + points["f_shoulder"]) / 2 - (points["n_hip"] + points["f_hip"]) / 2)
    if face is None or min(seen[k] for k in ("nose", "l_eye", "r_eye")) < 0.6:
        raise PhotoProblem("I can't see your face. Look at the camera, with nothing in front of your face.")
    if across < down * 0.12:
        raise PhotoProblem("Turn to the camera and take it again.")
    if np.ptp(face[:, 0]) / scale < SMALLEST_FACE:
        raise PhotoProblem("You are too far away. Come a little closer.")


def read(source):
    """Opens, repairs and checks one photo of somebody who faces the camera, standing
    anywhere in the picture."""
    try:
        whole = open_image(source)
    except (UnidentifiedImageError, Image.DecompressionBombError):
        raise PhotoProblem("I can't open this photo. Take a new one.") from None
    # The models find people more easily once the light is roughly right.
    box = find_person(stretch(whole))
    if box is None:
        raise PhotoProblem("I can't see a person. Step back until your whole body fits, and turn on a light.")
    # From here on, everybody has the same size and stands in the middle.
    image = whole[box[1]:box[3], box[0]:box[2]]
    scale = WORK_HEIGHT / image.shape[0]
    image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    rough = stretch(image)
    points, seen = find_joints(rough)
    if points is None:
        points, seen = find_joints(cv2.GaussianBlur(rough, (0, 0), 2.0))
    if points is None:
        raise PhotoProblem("I can't see a person. Step back until your whole body fits, and turn on a light.")
    mask = fill_body(only_person(cut_out(rough), points), points, seen)
    face = find_face(rough, points)
    if face is not None and points["f_shoulder"][0] < points["n_shoulder"][0]:
        # The model can take somebody with a head scarf for a person seen from behind.
        points, seen = ({name: values[swap(name)] for name in values} for values in (points, seen))
    if face is None and points["l_eye"][0] > points["r_eye"][0]:
        face = guess_face(points)
    check(points, seen, face, mask, scale)
    whole_face = np.zeros(mask.shape, np.uint8)
    cv2.fillConvexPoly(whole_face, cv2.convexHull(np.round(face[:, :2]).astype(np.int32)), 1)
    mask = np.maximum(mask, whole_face.astype(np.float32))
    if box[1] == 0 and face[:, 1].min() < 2:
        raise PhotoProblem("Your head is cut off. Leave some space above it.")
    fixed = repair(image, mask, face)
    better = find_face(fixed, points)
    return Photo(fixed, mask, points, seen, better if better is not None else face, image)

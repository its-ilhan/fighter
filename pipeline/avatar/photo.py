"""Step 1 of an avatar: open one photo, repair the light, and find the person.

Dark, hazy, tinted or grainy photos are normal, so everything after this works on a
repaired copy.
"""
import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from . import colour

MODEL = Path(__file__).parent.parent / "models" / "silueta.onnx"
WORK_HEIGHT = 1200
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
    def __init__(self, image, mask, points, seen, face):
        self.image = image      # repaired; blue, green, red
        self.mask = mask        # 0 to 1: how much a pixel belongs to the person
        self.points = points    # name -> np.array([x, y])
        self.seen = seen        # name -> 0 to 1, how sure the model is
        self.face = face        # 468 points of the face: x, y and depth, in pixels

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
    rgb = np.asarray(image)
    scale = WORK_HEIGHT / rgb.shape[0]
    how = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=how)[..., ::-1].copy()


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
    return np.clip(x * np.clip(222 / max(top, 1.0), 1.0, most), 0, 255).astype(np.uint8)


def white_balance(face):
    """Finds the yellow, green or blue tint of the light, from the brightest surface.

    A coloured wall is not a coloured light: the tint is only taken out as far as that
    makes the skin look more like skin.
    """
    def gains(x):
        small = x[::4, ::4].reshape(-1, 3)
        level = small.mean(axis=1)
        bright = small[(level > np.percentile(level, 78)) & (level < np.percentile(level, 99))]
        wall = np.median(bright, axis=0)
        spots = np.concatenate([x[max(0, int(p[1]) - 3):int(p[1]) + 4, max(0, int(p[0]) - 3):int(p[0]) + 4].reshape(-1, 3) for p in face[CHEEKS]])
        spots = spots[spots.mean(axis=1) >= np.percentile(spots.mean(axis=1), 45)]
        cheek = np.median(spots, axis=0)
        lift = 222 / max(wall.mean(), 1.0)
        best, out = None, np.ones(3)
        for strength in np.linspace(0, 1, 11):
            g = (wall.mean() / np.maximum(wall, 1.0)) ** strength
            _, C, h = colour.lch(colour.to_lab(np.clip(cheek * g * lift, 0, 255)))
            w = colour.to_lab(np.clip(wall * g * lift, 0, 255))
            cost = (abs(h - 0.86) * 0.8 + 5 * max(0.0, C - 0.085) + 6 * max(0.0, 0.028 - C) + 3.2 * float(np.hypot(w[1], w[2])))
            if best is None or cost < best - 1e-4:
                best, out = cost, g
        return out
    return gains


def repair(image, mask, face):
    """The photo as it would look in good light."""
    person = mask > 0.9
    image = cv2.bilateralFilter(image, 7, 22, 5)
    image = stretch(image, person if person.sum() > 2000 else None, 0.8, tint=white_balance(face))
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


def find_face(image, points):
    """468 points of the face with their depth, looked for in a close-up."""
    import mediapipe as mp
    middle = (points["l_ear"] + points["r_ear"]) / 2
    reach = max(np.linalg.norm(points["l_ear"] - points["r_ear"]) * 1.5, 40)
    h, w = image.shape[:2]
    for grow in (1.0, 1.45, 0.8):
        r = reach * grow
        x0, y0, x1, y1 = max(0, int(middle[0] - r)), max(0, int(middle[1] - r)), min(w, int(middle[0] + r)), min(h, int(middle[1] + r))
        crop = image[y0:y1, x0:x1]
        if crop.size == 0:
            continue
        zoom = 560 / max(crop.shape[:2])
        crop = cv2.resize(crop, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)
        with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, refine_landmarks=False, min_detection_confidence=0.25) as model:
            found = model.process(crop[..., ::-1])
        if found.multi_face_landmarks:
            marks = found.multi_face_landmarks[0].landmark
            wide = x1 - x0
            return np.array([[m.x * wide + x0, m.y * (y1 - y0) + y0, m.z * wide] for m in marks])
    return None


def check(points, seen, face, mask, size):
    """Only refuses photos that really can't work."""
    h, w = size
    if (mask > 0.5).mean() < 0.02:
        raise PhotoProblem("I can't tell you apart from the background. Stand in front of a plainer wall.")
    across = (points["f_shoulder"][0] - points["n_shoulder"][0])
    down = np.linalg.norm((points["n_shoulder"] + points["f_shoulder"]) / 2 - (points["n_hip"] + points["f_hip"]) / 2)
    if across < down * 0.28:
        raise PhotoProblem("Face the camera and take it again.")
    if face is None:
        raise PhotoProblem("I can't see your face. Look at the camera, with nothing in front of your face.")
    if face[:, 1].min() < 2:
        raise PhotoProblem("Your head is cut off. Leave some space above it.")
    if np.ptp(face[:, 0]) < h * 0.035:
        raise PhotoProblem("You are too far away. Come closer, until you fill most of the picture.")


def read(source):
    """Opens, repairs and checks one photo of somebody who faces the camera."""
    try:
        image = open_image(source)
    except (UnidentifiedImageError, Image.DecompressionBombError):
        raise PhotoProblem("I can't open this photo. Take a new one.") from None
    # The models find people more easily once the light is roughly right.
    rough = stretch(image)
    points, seen = find_joints(rough)
    if points is None:
        points, seen = find_joints(cv2.GaussianBlur(rough, (0, 0), 2.0))
    if points is None:
        raise PhotoProblem("I can't see a person. Step back until your whole body fits, and turn on a light.")
    mask = only_person(cut_out(rough), points)
    face = find_face(rough, points)
    check(points, seen, face, mask, image.shape[:2])
    fixed = repair(image, mask, face)
    better = find_face(fixed, points)
    return Photo(fixed, mask, points, seen, better if better is not None else face)

"""Draws the jointed mannequin for one pose.

A pose is a set of joints in game pixels: x points forward from the middle of the
hips, y is the height above the ground. "n" joints are on the side nearest to the
viewer, "f" joints are on the far side.
"""
import math

import cairocffi as cairo
import cv2
import numpy as np

JOINTS = ["head", "crown",
          "n_shoulder", "n_elbow", "n_wrist", "n_hand", "f_shoulder", "f_elbow", "f_wrist", "f_hand",
          "n_hip", "n_knee", "n_ankle", "n_toe", "f_hip", "f_knee", "f_ankle", "f_toe"]

# Shadow, middle, light. The far arm and leg use the darker set.
NEAR = [(0.37, 0.38, 0.46), (0.60, 0.62, 0.69), (0.80, 0.82, 0.87)]
FAR = [(0.27, 0.28, 0.36), (0.43, 0.45, 0.53), (0.58, 0.60, 0.67)]
JOINT = [(0.25, 0.26, 0.33), (0.40, 0.42, 0.49), (0.55, 0.57, 0.63)]
# Gloves, shoes and headband are drawn in greys on their own layer, so the game
# can give each player a colour.
ACCENT = [(0.50, 0.50, 0.50), (0.80, 0.80, 0.80), (1.0, 1.0, 1.0)]
ACCENT_FAR = [(0.36, 0.36, 0.36), (0.58, 0.58, 0.58), (0.74, 0.74, 0.74)]
LINE = (0.09, 0.09, 0.14)
FACE = (0.16, 0.17, 0.23)


class Canvas:
    """Two layers of the same size: the grey body, and the coloured parts."""

    def __init__(self, width, height, origin_x, ground, zoom):
        self.surfaces = [cairo.ImageSurface(cairo.FORMAT_ARGB32, width * zoom, height * zoom) for _ in range(2)]
        self.contexts = []
        for surface in self.surfaces:
            c = cairo.Context(surface)
            c.scale(zoom, zoom)
            c.translate(origin_x, ground)
            c.scale(1, -1)
            self.contexts.append(c)

    def part(self, path, tones, accent=False, line=1.1, depth=1.0):
        """Fills a shape with three flat tones lit from the upper left."""
        body, colour = self.contexts
        for c in (body, colour):
            # The other layer is cut away, so parts still cover each other.
            target = c is (colour if accent else body)
            c.save()
            c.set_operator(cairo.OPERATOR_OVER if target else cairo.OPERATOR_CLEAR)
            path(c)
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.set_line_width(line * 2)
            c.set_source_rgb(*LINE)
            c.stroke_preserve()
            c.set_source_rgb(*tones[0])
            c.fill_preserve()
            if target:
                c.clip()
                for tone, shift, shrink in ((tones[1], 1.5 * depth, 1.0), (tones[2], 3.4 * depth, 1.0)):
                    c.save()
                    c.translate(-shift * 0.8, shift)
                    path(c)
                    c.set_source_rgb(*tone)
                    c.fill()
                    c.restore()
            c.new_path()
            c.restore()

    def pixels(self, layer):
        s = self.surfaces[layer]
        s.flush()
        data = np.frombuffer(s.get_data(), np.uint8).reshape(s.get_height(), s.get_stride() // 4, 4)
        return data[:, :s.get_width()].copy()


def limb(a, b, ra, rb):
    """A tapered capsule from a to b."""
    def path(c):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 0.01:
            c.arc(a[0], a[1], max(ra, rb), 0, 2 * math.pi)
            return
        angle = math.atan2(dy, dx)
        spread = math.acos(max(-1, min(1, (ra - rb) / length)))
        c.new_sub_path()
        c.arc(a[0], a[1], ra, angle + spread, angle - spread + 2 * math.pi)
        c.arc(b[0], b[1], rb, angle - spread, angle + spread)
        c.close_path()
    return path


def hull(circles):
    """The rubber-band shape around some circles (x, y, radius)."""
    points = np.array([(x + r * math.cos(t), y + r * math.sin(t)) for x, y, r in circles
                       for t in np.linspace(0, 2 * math.pi, 25)[:-1]], np.float32)
    outline = cv2.convexHull(points)[:, 0]

    def path(c):
        c.move_to(*map(float, outline[0]))
        for p in outline[1:]:
            c.line_to(*map(float, p))
        c.close_path()
    return path


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def draw_pose(canvas, pose):
    p = {k: tuple(v) for k, v in pose.items() if k in JOINTS}

    def leg(side):
        tones, shoe = (NEAR, ACCENT) if side == "n" else (FAR, ACCENT_FAR)
        hip, knee, ankle, toe = (p[f"{side}_{j}"] for j in ("hip", "knee", "ankle", "toe"))
        canvas.part(limb(hip, knee, 8.4, 6.2), tones)
        canvas.part(limb(knee, ankle, 6.0, 4.4), tones)
        canvas.part(limb(knee, knee, 3.4, 3.4), JOINT if side == "n" else FAR, line=0.5)
        # The heel sits behind the ankle, in line with the toe.
        dx, dy = toe[0] - ankle[0], toe[1] - ankle[1]
        size = max(0.1, math.hypot(dx, dy))
        heel = (ankle[0] - dx / size * 1.5, ankle[1] - dy / size * 1.5)
        canvas.part(limb(heel, toe, 4.6, 3.5), shoe, accent=True)

    def arm(side):
        tones, glove = (NEAR, ACCENT) if side == "n" else (FAR, ACCENT_FAR)
        shoulder, elbow, wrist, hand = (p[f"{side}_{j}"] for j in ("shoulder", "elbow", "wrist", "hand"))
        canvas.part(limb(shoulder, elbow, 6.8, 5.0), tones)
        canvas.part(limb(elbow, wrist, 5.0, 3.9), tones)
        canvas.part(limb(elbow, elbow, 2.8, 2.8), JOINT if side == "n" else FAR, line=0.5)
        canvas.part(limb(mix(wrist, hand, 0.25), hand, 4.6, 5.6), glove, accent=True)

    def head():
        neck = mix(p["n_shoulder"], p["f_shoulder"], 0.5)
        canvas.part(limb(neck, p["head"], 4.2, 4.0), JOINT)
        up = (p["crown"][0] - p["head"][0], p["crown"][1] - p["head"][1])
        size = max(0.1, math.hypot(*up))
        up = (up[0] / size, up[1] / size)
        side = (up[1], -up[0])                       # towards the face
        look = pose.get("look", 0.75)                 # 1 = pure side view, 0 = to the viewer

        def at(forward, upward):
            return (p["head"][0] + side[0] * forward + up[0] * upward, p["head"][1] + side[1] * forward + up[1] * upward)

        canvas.part(hull([(*at(-0.8, 3.2), 8.6), (*at(1.0, -3.6), 6.0), (*at(2.6 * look, -6.0), 4.0)]), NEAR)
        # Eye line and mouth show which way the head is turned.
        body = canvas.contexts[0]
        body.set_line_cap(cairo.LINE_CAP_BUTT)
        body.set_source_rgb(*FACE)
        body.set_line_width(2.6)
        body.move_to(*at(-1.0 + 2.6 * look, 0.2))
        body.line_to(*at(5.0 + 2.4 * look, 0.2))
        body.stroke()
        body.set_line_width(1.2)
        body.move_to(*at(0.8 + 2.4 * look, -5.4))
        body.line_to(*at(3.6 + 2.0 * look, -5.4))
        body.stroke()

        def band(c):
            for i, q in enumerate([at(-9.2, 3.4), at(8.0, 4.6), at(7.2, 8.0), at(-8.8, 7.2)]):
                (c.line_to if i else c.move_to)(*q)
            c.close_path()
        canvas.part(band, ACCENT, accent=True, line=0.5, depth=0.5)

    chest_n, chest_f = p["n_shoulder"], p["f_shoulder"]
    hips = mix(p["n_hip"], p["f_hip"], 0.5)
    chest = mix(chest_n, chest_f, 0.5)
    waist = mix(hips, chest, 0.36)

    def torso():
        canvas.part(hull([(*mix(waist, chest, 0.1), 9.2), (*mix(hips, chest, 0.12), 9.2)]), JOINT)
        canvas.part(hull([(*mix(chest_n, chest, 0.02), 7.4), (*mix(chest_f, chest, 0.02), 7.4),
                          (*mix(chest, waist, 0.72), 10.4)]), NEAR, depth=1.5)

    def pelvis():
        canvas.part(hull([(*mix(p["n_hip"], hips, 0.1), 7.0), (*mix(p["f_hip"], hips, 0.1), 7.0),
                          (*mix(hips, waist, 0.4), 7.6)]), NEAR)

    # Back to front. A pose can list its own order when limbs cross differently.
    steps = {"far_leg": lambda: leg("f"), "near_leg": lambda: leg("n"), "far_arm": lambda: arm("f"),
             "near_arm": lambda: arm("n"), "torso": torso, "pelvis": pelvis, "head": head}
    for step in pose.get("order", ["far_leg", "pelvis", "near_leg", "torso", "head", "far_arm", "near_arm"]):
        steps[step]()

"""Checks the avatar maker and the photo server. No photos and no internet needed.

    pipeline\\.venv\\Scripts\\python.exe -m unittest discover -s pipeline/tests
"""
import http.client
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "backend"), str(Path(__file__).parent)]

import server  # noqa: E402
from avatar import body, colour, make, photo  # noqa: E402
from drawn_person import PEOPLE, person  # noqa: E402

MANNEQUIN = json.loads((ROOT / "game/art/mannequin/frames.json").read_text())["frames"]
SOME = ["idle_0", "walk_1", "heavy_1", "kick_2", "crouch", "uppercut_2", "sweep_1", "hurt_1", "lying", "win_1"]


def bad_light(picture, kind):
    """The same photo, taken badly."""
    x = picture.astype(np.float32)
    noise = np.random.default_rng(1).normal(0, 4, x.shape)
    if kind == "hazy":
        x = x * (0.50, 0.56, 0.52) + (58, 66, 60)
    elif kind == "dark":
        x = (x / 255) ** 1.5 * 95
    elif kind == "yellow":
        x = x * (0.45, 0.80, 1.0) * 0.8
    return np.clip(x + noise, 0, 255).astype(np.uint8)


class Looking(unittest.TestCase):
    """Does it see what somebody wears and looks like?"""

    @classmethod
    def setUpClass(cls):
        cls.looks = {name: body.measure(person(**what)) for name, what in PEOPLE.items()}

    def test_sleeves_and_trousers(self):
        for name, sleeve, leg in (("shirt and jeans", 2.0, 2.0), ("t-shirt, shorts, broad", 0.6, 1.05), ("stripes, blond", 1.0, 2.0)):
            self.assertAlmostEqual(self.looks[name].sleeve, sleeve, delta=0.25, msg=name)
            self.assertAlmostEqual(self.looks[name].leg, leg, delta=0.25, msg=name)

    def test_long_shirts_and_lungi(self):
        self.assertAlmostEqual(self.looks["panjabi"].hem, 1.0, delta=0.2)
        self.assertAlmostEqual(self.looks["long hair, kameez"].hem, 1.1, delta=0.2)
        self.assertEqual(self.looks["shirt and jeans"].hem, 0)
        self.assertGreater(self.looks["lungi, no hair, beard"].skirt, 1)
        self.assertEqual(self.looks["shirt and jeans"].skirt, 0)
        self.assertEqual(self.looks["lungi, no hair, beard"].bottom_cloth.kind, "checks")

    def test_hair_scarf_and_beard(self):
        self.assertGreater(self.looks["long hair, kameez"].hair_long, 0.5)
        self.assertEqual(self.looks["shirt and jeans"].hair_long, 0)
        self.assertTrue(self.looks["scarf"].covered)
        self.assertFalse(any(k.covered for name, k in self.looks.items() if name != "scarf"))
        self.assertFalse(self.looks["lungi, no hair, beard"].hair)
        self.assertEqual({name for name, k in self.looks.items() if k.beard == 2}, {"lungi, no hair, beard", "panjabi"})
        self.assertFalse(any(k.glasses for k in self.looks.values()))

    def test_skin_keeps_its_order(self):
        tones = [self.looks[name].skin for name in ("t-shirt, shorts, broad", "panjabi", "shirt and jeans", "long hair, kameez", "stripes, blond")]
        self.assertEqual(tones, sorted(tones))
        self.assertGreater(tones[-1] - tones[0], 3)

    def test_shoes_and_sandals(self):
        self.assertTrue(self.looks["panjabi"].sandals)
        self.assertFalse(self.looks["shirt and jeans"].sandals)

    def test_bad_light_gives_the_same_person(self):
        good = person()
        for kind in ("hazy", "dark", "yellow"):
            bad = person()
            bad.image = photo.repair(bad_light(good.image, kind), good.mask, good.face)
            found, right = body.measure(bad), self.looks["shirt and jeans"]
            self.assertAlmostEqual(found.skin, right.skin, delta=1.3, msg=kind)
            self.assertEqual((found.sleeve > 1.7, found.leg > 1.7, found.hem, found.hair), (True, True, 0, True), kind)
            for cloth in ("top_cloth", "bottom_cloth"):
                a, b = getattr(found, cloth).colours[0], getattr(right, cloth).colours[0]
                turn = np.angle(np.exp(1j * (np.arctan2(a[2], a[1]) - np.arctan2(b[2], b[1]))))
                self.assertLess(abs(turn), 0.5, f"{kind}: the {cloth} is still the same colour")
                self.assertGreater(np.hypot(a[1], a[2]), 0.08, f"{kind}: and still a strong one")


class Drawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.made = {}
        for i, (name, what) in enumerate(PEOPLE.items()):
            folder = Path(cls.temp.name) / str(i)
            looks = body.measure(person(**what))
            make.draw_frames(looks, folder, None if i == 0 else SOME)
            make.draw_portraits(looks, folder)
            data = json.loads((folder / "frames.json").read_text())
            cls.made[name] = (cv2.imread(str(folder / "body.png"), cv2.IMREAD_UNCHANGED), data["frames"], folder, looks)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_same_frames_as_the_mannequin(self):
        self.assertEqual(list(self.made["shirt and jeans"][1]), list(MANNEQUIN))

    def test_size_matches_the_hitboxes(self):
        """Fists, feet and head must be where the mannequin has them, in half game pixels."""
        for name, (_, frames, _, looks) in self.made.items():
            for frame, mine in frames.items():
                his = MANNEQUIN[frame]
                front = mine["offset"][0] + mine["rect"][2] - his["offset"][0] - his["rect"][2]
                bottom = mine["offset"][1] + mine["rect"][3] - his["offset"][1] - his["rect"][3]
                top = mine["offset"][1] - his["offset"][1]
                loose = looks.hair_long or looks.hem or looks.skirt or looks.covered
                self.assertLessEqual(abs(front), 24 if loose else 14, f"{name} {frame}: reach")
                self.assertLessEqual(abs(bottom), 14 if loose else 9, f"{name} {frame}: ground")
                self.assertLessEqual(abs(top), 26, f"{name} {frame}: height")

    def test_flat_colours_and_hard_edges(self):
        for name, (sheet, _, _, _) in self.made.items():
            self.assertEqual(set(np.unique(sheet[..., 3])), {0, 255}, name)
            self.assertLessEqual(len(np.unique(sheet[sheet[..., 3] > 0][:, :3], axis=0)), 100, name)

    def test_menu_pictures(self):
        for _, _, folder, _ in self.made.values():
            self.assertEqual(cv2.imread(str(folder / "portrait.png"), cv2.IMREAD_UNCHANGED).shape, (192, 192, 4))
            self.assertEqual(cv2.imread(str(folder / "face.png"), cv2.IMREAD_UNCHANGED).shape, (56, 56, 4))

    def test_build_shows(self):
        def pixels(name):
            sheet, frames, _, _ = self.made[name]
            x, y, w, h = frames["idle_0"]["rect"]
            return (sheet[y:y + h, x:x + w, 3] > 0).sum()
        self.assertGreater(pixels("t-shirt, shorts, broad"), pixels("shirt and jeans"))

    def test_changes_by_the_player(self):
        looks = body.measure(person())
        before = make.choices(looks)
        for what in ("glasses", "beard", "skin", "top", "bottom"):
            make.change(looks, what, 1)
            self.assertNotEqual(make.choices(looks)[what], before[what])
            make.change(looks, what, -1)
        self.assertEqual(make.choices(looks), before)

    def test_all_colours_can_be_shown(self):
        for L in np.linspace(0.1, 0.98, 8):
            for h in np.linspace(-3, 3, 12):
                tones = colour.ramp(colour.vivid(np.array([L, 0.1 * np.cos(h), 0.1 * np.sin(h)])))
                self.assertEqual(tones.shape, (5, 3))
                level = tones.astype(int).sum(axis=1)
                self.assertTrue((np.diff(level) >= -6).all(), "from dark to light")


class Opening(unittest.TestCase):
    def test_empty_photo_is_refused(self):
        with self.assertRaises(photo.PhotoProblem):
            photo.read(cv2.imencode(".png", np.full((800, 600, 3), 190, np.uint8))[1].tobytes())

    def test_sideways_phone_photos_are_turned(self):
        from PIL import Image
        image = Image.fromarray(np.zeros((300, 400, 3), np.uint8))
        tags = image.getexif()
        tags[274] = 6                       # "turn me a quarter"
        data = io.BytesIO()
        image.save(data, "JPEG", exif=tags)
        opened = photo.open_image(data.getvalue())
        self.assertGreater(opened.shape[0], opened.shape[1])


class PhotoServer(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.studio = server.Studio(self.temp.name)

        class Handler(server.Handler):
            studio, key = self.studio, "secret"
        self.http = server.Server(("127.0.0.1", 0), Handler)
        Handler.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.temp.cleanup()

    def ask(self, method, path, body=None, key=None):
        line = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=60)
        line.request(method, path, body, {"X-Key": key} if key else {})
        reply = line.getresponse()
        data = reply.read()
        line.close()
        return reply.status, data

    def start(self):
        status, data = self.ask("POST", "/game/start?source=phone", "{}", "secret")
        self.assertEqual(status, 200)
        return "/p/" + json.loads(data)["links"][0].split("/p/")[1]

    def test_only_the_game_has_the_key(self):
        for key in (None, "wrong"):
            self.assertEqual(self.ask("GET", "/game/state", key=key)[0], 403)
            self.assertEqual(self.ask("POST", "/game/quit", "", key)[0], 403)

    def test_old_and_guessed_pages_are_refused(self):
        old = self.start()
        new = self.start()
        self.assertEqual(self.ask("GET", new)[0], 200)
        self.assertEqual(self.ask("GET", old)[0], 404)
        self.assertEqual(self.ask("POST", old + "/photo", b"x")[0], 410)
        self.assertEqual(self.ask("GET", "/p/guess/state")[0], 410)

    def test_no_other_files_are_served(self):
        page = self.start()
        for path in ("/", "/.env", "/../.env", "/p/../.env", page + "/../../.env", "/backend/server.py"):
            self.assertIn(self.ask("GET", path)[0], (404, 410), path)

    def state(self):
        return json.loads(self.ask("GET", "/game/state", key="secret")[1])

    def test_bad_uploads(self):
        page = self.start()
        status, data = self.ask("POST", page + "/photo", b"this is not a photo")
        self.assertEqual((status, json.loads(data)["ok"]), (200, False))
        self.assertFalse(json.loads(self.ask("POST", "/game/finish", "{}", "secret")[1])["ok"])

    def test_from_photo_to_fighter(self):
        page = self.start()
        session, real = self.studio.session, make.look_at
        make.look_at = lambda source: body.measure(person())     # no real photo in here
        try:
            self.assertTrue(json.loads(self.ask("POST", page + "/photo?name=rafi", b"photo")[1])["ok"])
        finally:
            make.look_at = real
        state = self.state()
        self.assertEqual((state["stage"], state["name"], state["version"]), ("look", "RAFI", 1))
        self.assertTrue((Path(state["folder"]) / "portrait.png").exists())
        changed = json.loads(self.ask("POST", "/game/change?what=glasses&step=1", "{}", "secret")[1])
        self.assertEqual((changed["choices"]["glasses"], changed["version"]), ("GLASSES", 2))
        self.assertFalse(Path(state["folder"]).exists(), "the old preview is gone")
        self.assertTrue(json.loads(self.ask("POST", "/game/finish", json.dumps({"name": "  <b>rafi!  99999999"}), "secret")[1])["ok"])
        for _ in range(900):
            state = self.state()
            if state["stage"] in ("ready", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual((state["stage"], state["name"]), ("ready", "BRAFI 9999"))
        self.assertEqual({p.name for p in Path(state["folder"]).iterdir()}, {"body.png", "face.png", "frames.json", "info.json", "portrait.png"})
        self.assertEqual([p.name for p in Path(self.temp.name).iterdir()], [session.token])
        self.assertFalse(any(isinstance(v, (bytes, photo.Photo)) for v in vars(session.looks).values()), "no photo is kept")
        self.assertNotIn("folder", json.loads(self.ask("GET", page + "/state")[1]))


if __name__ == "__main__":
    unittest.main()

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

import allow_phones  # noqa: E402
import server  # noqa: E402
from avatar import body, colour, head, make, photo  # noqa: E402
from avatar.looks import EYE, STYLES  # noqa: E402
from drawn_person import PEOPLE, WOMEN, person, photo_of  # noqa: E402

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
        cls.looks = {name: body.measure(person(**what), name in WOMEN) for name, what in PEOPLE.items()}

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

    def test_trousers_are_not_a_skirt(self):
        """However loose they are, for men and women, with feet together or apart."""
        for woman in (False, True):
            for loose in (0.8, 1.0, 1.3, 1.6, 2.0):
                for wide in (0.85, 1.0, 1.25):
                    looks = body.measure(person(loose=loose, wide=wide), woman)
                    self.assertEqual((looks.legs, looks.skirt), ("TROUSERS", 0), (woman, loose, wide))
        self.assertEqual(self.looks["long hair, kameez"].legs, "TROUSERS")
        self.assertEqual(self.looks["panjabi"].legs, "TROUSERS")
        self.assertEqual(self.looks["t-shirt, shorts, broad"].legs, "SHORTS")
        self.assertEqual(self.looks["lungi, no hair, beard"].legs, "LONG SKIRT")

    def test_women(self):
        for name in WOMEN:
            self.assertEqual((self.looks[name].beard, self.looks[name].moustache), (0, 0), name)
            self.assertNotIn("beard", make.choices(self.looks[name]))
        self.assertIn(self.looks["long hair, kameez"].hair_style, ("LONG", "SHOULDER"))
        self.assertEqual(self.looks["scarf"].hair_style, "SCARF")
        self.assertIn(self.looks["stripes, blond"].hair_style, ("TIED", "SHORT"), "no hair beside the neck, and no tail to be seen")
        self.assertEqual(self.looks["shirt and jeans"].hair_style, "SHORT")

    def test_hair_scarf_and_beard(self):
        self.assertEqual([name for name, k in self.looks.items() if k.scarf is not None], ["scarf"])
        self.assertFalse(any(k.cap is not None for k in self.looks.values()))
        self.assertFalse(self.looks["lungi, no hair, beard"].hair)
        self.assertEqual({name for name, k in self.looks.items() if k.beard == 2}, {"lungi, no hair, beard", "panjabi"})
        self.assertFalse(any(k.glasses for k in self.looks.values()))

    def test_glasses(self):
        """Drawn on every face: a frame, and then with dark glass in it."""
        for name, what in PEOPLE.items():
            there = person(**what)
            for dark in (False, True):
                image, eyes = there.raw.copy(), [there.face[EYE[side], :2].mean(axis=0).astype(int) for side in ("near", "far")]
                for eye in eyes:
                    cv2.ellipse(image, tuple(int(v) for v in eye), (30, 22), 0, 0, 360, (20, 20, 22), -1 if dark else 4, cv2.LINE_AA)
                cv2.line(image, (int(eyes[0][0]) + 30, int(eyes[0][1])), (int(eyes[1][0]) - 30, int(eyes[1][1])), (20, 20, 22), 4)
                looks = body.measure(photo_of(image, there.mask, there.points, there.face, there.parts), name in WOMEN)
                self.assertEqual((looks.glasses, looks.shades), (True, dark), name)

    def test_skin_keeps_its_order(self):
        tones = [self.looks[name].skin for name in ("t-shirt, shorts, broad", "panjabi", "shirt and jeans", "long hair, kameez", "stripes, blond")]
        self.assertEqual(tones, sorted(tones))
        self.assertGreater(tones[-1] - tones[0], 3)

    def test_shoes_and_sandals(self):
        self.assertIn(self.looks["panjabi"].feet, ("SANDALS", "BAREFOOT"), "thin straps are easily missed")
        self.assertEqual(self.looks["shirt and jeans"].feet, "SHOES")

    def test_bad_light_gives_the_same_person(self):
        good = person()
        for kind in ("hazy", "dark", "yellow"):
            bad = photo_of(bad_light(good.raw, kind), good.mask, good.points, good.face, good.parts)
            found, right = body.measure(bad), self.looks["shirt and jeans"]
            self.assertAlmostEqual(found.skin, right.skin, delta=1.3, msg=kind)
            self.assertEqual((found.sleeve > 1.7, found.leg > 1.7, found.hem, found.hair), (True, True, 0, True), kind)
            for cloth in ("top_cloth", "bottom_cloth"):
                a, b = getattr(found, cloth).colours[0], getattr(right, cloth).colours[0]
                self.assertLess(np.linalg.norm((a - b) * (0.6, 1, 1)), 0.075, f"{kind}: the {cloth} is still the same colour")

    def test_colours_are_the_real_ones(self):
        """Grey stays grey and blue stays blue: nothing gets another colour to look nicer."""
        for real in ((128, 128, 128), (46, 46, 48), (240, 240, 240), (170, 90, 40), (60, 60, 190), (150, 190, 215)):
            found = body.measure(person(top=real)).top_cloth
            self.assertEqual(found.kind, "plain")
            self.assertLess(np.linalg.norm((found.colours[0] - colour.to_lab(np.array(real))) * (0.6, 1, 1)), 0.075, real)

    def test_a_coloured_wall_is_not_a_coloured_light(self):
        good = person(top=(230, 230, 230), skin=(128, 158, 205))
        for wall in ((205, 190, 230), (225, 215, 150), (170, 205, 160)):
            image = np.where(good.mask[..., None] > 0.5, good.raw, np.array(wall, np.uint8)).astype(np.uint8)
            found = body.measure(photo_of(image, good.mask, good.points, good.face, good.parts))
            self.assertLess(np.hypot(*found.top_cloth.colours[0][1:]), 0.045, wall)


class Drawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.made = {}
        for i, (name, what) in enumerate(PEOPLE.items()):
            folder = Path(cls.temp.name) / str(i)
            looks = body.measure(person(**what), name in WOMEN)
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
                loose = looks.hem or looks.skirt or looks.scarf is not None or looks.woman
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

    def test_the_preview_has_what_the_page_shows(self):
        """Otherwise the fighter blinks away on "Is this you?"."""
        page = (ROOT / "game/scripts/avatars/photo_booth.gd").read_text(encoding="utf-8")
        shown = json.loads(page.split("const SHOWS := ")[1].split("]")[0] + "]")
        for name in shown:
            self.assertTrue([k for k in make.PREVIEW if k.startswith(name)], name)

    def test_build_shows(self):
        def pixels(name):
            sheet, frames, _, _ = self.made[name]
            x, y, w, h = frames["idle_0"]["rect"]
            return (sheet[y:y + h, x:x + w, 3] > 0).sum()
        self.assertGreater(pixels("t-shirt, shorts, broad"), pixels("shirt and jeans"))

    def test_changes_by_the_player(self):
        looks = body.measure(person())
        before = make.choices(looks)
        self.assertEqual(set(before), set(server.CHANGES))
        for what in server.CHANGES:
            make.change(looks, what, 1)
            self.assertNotEqual(make.choices(looks)[what], before[what])
            make.change(looks, what, -1)
            self.assertEqual(make.choices(looks), before, what)

    def test_no_shade_on_a_womans_jaw(self):
        """It looks like a beard."""
        from avatar.head import SHADE
        from avatar.puppet import Puppet
        for woman, most in ((True, 0.10), (False, 1.0)):
            for skin in ((58, 82, 128), (125, 165, 215)):
                looks = body.measure(person(skin=skin), woman)
                looks.beard = looks.moustache = 0
                puppet, seen = Puppet(looks), {}
                real = head.finish

                def spy(canvas, looks_, ramps, pen, face, flat, mood, unit, everything, skin_mask):
                    seen["dark"] = [(canvas.tone[canvas.fill(pen.put(flat[at] + np.array([[-.03, -.03], [.03, -.03], [.03, .02], [-.03, .02]]))) & skin_mask] <= SHADE).mean()
                                    for at in (136, 149, 148)]
                    return real(canvas, looks_, ramps, pen, face, flat, mood, unit, everything, skin_mask)
                head.finish = spy
                try:
                    puppet.draw(make.poses()["idle_0"], "calm")
                finally:
                    head.finish = real
                self.assertLessEqual(max(seen["dark"]), most, (woman, skin))
                if not woman:
                    self.assertGreater(max(seen["dark"]), 0.5, "men keep theirs")

    def test_every_choice_can_be_drawn(self):
        for woman in (False, True):
            for bald in (False, True):
                looks = body.measure(person(bald=bald), woman)
                pictures = set()
                for what in ("hair", "hat", "legs", "length", "feet"):
                    for _ in range({"hair": len(STYLES[woman]), "hat": 2, "legs": 4, "length": 2, "feet": 3}[what]):
                        make.change(looks, what, 1)
                        for frame in ("idle_0", "lying", "hurt_1"):
                            image, _ = make.draw_some(looks, [frame])[frame]
                            self.assertGreater((image[..., 3] > 0).sum(), 5000)
                            pictures.add(image.tobytes())
                self.assertGreater(len(pictures), 20)

    def test_all_colours_can_be_shown(self):
        for L in np.linspace(0.1, 0.98, 8):
            for h in np.linspace(-3, 3, 12):
                tones = colour.ramp(colour.clean(np.array([L, 0.1 * np.cos(h), 0.1 * np.sin(h)])))
                self.assertEqual(tones.shape, (5, 3))
                level = tones.astype(int).sum(axis=1)
                self.assertTrue((np.diff(level) >= -6).all(), "from dark to light")


class Opening(unittest.TestCase):
    def test_empty_photo_is_refused(self):
        with self.assertRaises(photo.PhotoProblem):
            photo.read(cv2.imencode(".png", np.full((800, 600, 3), 190, np.uint8))[1].tobytes())

    def test_a_face_can_be_guessed(self):
        """When the face is too small to be measured, eyes, nose and mouth are enough."""
        there = person()
        guess = photo.guess_face(there.points)
        self.assertLess(np.abs(guess[:, :2] - there.face[:, :2]).max(), 12)

    def test_sideways_phone_photos_are_turned(self):
        from PIL import Image
        image = Image.fromarray(np.zeros((300, 400, 3), np.uint8))
        tags = image.getexif()
        tags[274] = 6                       # "turn me a quarter"
        data = io.BytesIO()
        image.save(data, "JPEG", exif=tags)
        opened = photo.open_image(data.getvalue())
        self.assertGreater(opened.shape[0], opened.shape[1])


class Helpers(unittest.TestCase):
    def test_helpers_draw_the_same(self):
        """Several processes give exactly the same fighter as one."""
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing
        looks = body.measure(person())
        with tempfile.TemporaryDirectory() as temp, ProcessPoolExecutor(2, mp_context=multiprocessing.get_context("spawn")) as pool:
            shares = []
            make.draw_frames(looks, Path(temp) / "one", SOME)
            make.draw_frames(looks, Path(temp) / "two", SOME, shares.append, pool)
            for file in ("body.png", "frames.json"):
                self.assertEqual((Path(temp) / "one" / file).read_bytes(), (Path(temp) / "two" / file).read_bytes())
        self.assertEqual(shares[-1], 1)


class PhoneFirewall(unittest.TestCase):
    def test_only_what_it_says(self):
        """Never runs the real Windows command: looks at what it would run."""
        told, real = [], allow_phones.firewall
        allow_phones.firewall = lambda *words: told.append(words) or True
        try:
            self.assertTrue(allow_phones.allow())
        finally:
            allow_phones.firewall = real
        added = [words for words in told if words[0] == "add"]
        self.assertEqual({w for words in added for w in words if w.startswith("name=")}, {"name=" + allow_phones.RULE})
        for words in added:
            self.assertIn("remoteip=localsubnet", words)
            if "protocol=UDP" in words:      # a friend's game on the same Wi-Fi
                self.assertIn("localport=8750-8759", words)
            else:
                self.assertIn("localport=8720-8749", words)
                self.assertTrue(any(w.startswith("program=") for w in words))
        self.assertEqual(sum("protocol=UDP" in words for words in added), 1)
        for words in told:
            if words[0] == "delete":
                self.assertTrue("name=" + allow_phones.RULE in words or any(w.startswith("program=") for w in words), words)


class Camera(unittest.TestCase):
    """Nobody has to stand in an exact place."""

    SIZE = (720, 1280)

    def setUp(self):
        self.follower = server.Follower(type("Nothing", (), {"open": False})())

    def stand(self, slot, x, tall, y=40.0, **changed):
        """The joints of somebody at a place in the picture."""
        there, scale = person(), tall / 1140
        points = {name: (p - (380, 0)) * scale + (x, y) for name, p in there.points.items()}
        self.follower.look(slot, points, there.seen | changed, self.SIZE, photo)
        return self.follower.seats[slot]

    def test_the_view_goes_along(self):
        for x in (120, 400, 640, 900, 1160):
            for tall in (350, 500, 640):
                self.setUp()
                seat = self.stand(0, x, tall)
                x0, y0, x1, y1 = self.follower.view(0, self.SIZE)
                self.assertTrue(0 <= x0 < x1 <= 1280 and 0 <= y0 < y1 <= 720)
                self.assertTrue(x0 <= max(0, x - tall * 0.12) and x1 >= min(1280, x + tall * 0.12), (x, tall))
                a0, b0, a1, b1 = self.follower.room_for(0, self.SIZE)
                self.assertTrue(a0 <= x <= a1 and b0 <= 40 and b1 >= min(720, 40 + tall), (x, tall))
                if 200 < x < 1100 and tall > 400:
                    self.assertTrue(seat.good, seat.hint)

    def test_hints(self):
        self.assertIn("HEAD", self.stand(0, 640, 640, y=-120).hint)
        self.setUp()
        self.assertIn("SHOES", self.stand(0, 640, 900).hint)
        self.assertIn("SHOES", self.stand(0, 640, 600, n_ankle=0.1).hint)
        self.assertIn("CLOSER", self.stand(0, 640, 220).hint)
        self.assertIn("LEFT", self.stand(0, 40, 600).hint)
        self.assertIn("RIGHT", self.stand(0, 1240, 600).hint)

    def test_two_people_on_one_camera(self):
        size = self.SIZE
        for slot in (0, 1):
            self.follower.view(slot, size)
        # Player 1 is on the left of the screen, a mirror, so on the right of the picture.
        self.assertGreater(self.follower.area(0, size)[0], 600)
        self.assertLess(self.follower.area(1, size)[2], 680)
        for _ in range(30):                              # both on the same side
            self.stand(0, 1120, 560)
            self.stand(1, 800, 560)
            self.follower.share(size)
        for slot in (0, 1):
            self.follower.view(slot, size)
        self.assertAlmostEqual(self.follower.split * 1280, 960, delta=25)
        first, second = self.follower.room_for(0, size), self.follower.room_for(1, size)
        self.assertGreaterEqual(first[0], second[2], "nobody is in the other one's photo")


class PhotoServer(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.studio = server.Studio(self.temp.name)
        phones = type("Phones", (server.PhoneDoor,), {"studio": self.studio})
        self.phone_door = server.Server(("127.0.0.1", 0), phones)
        opener = staticmethod(lambda: self.phone_door.server_address[1])
        game = type("Game", (server.GameDoor,), {"studio": self.studio, "key": "secret", "phones": opener})
        self.game_door = server.Server(("127.0.0.1", 0), game)
        for door in (self.phone_door, self.game_door):
            threading.Thread(target=door.serve_forever, daemon=True).start()

    def tearDown(self):
        for door in (self.phone_door, self.game_door):
            door.shutdown()
            door.server_close()
        self.temp.cleanup()

    def ask(self, method, path, body=None, key=None, door=None):
        door = door or (self.game_door if path.startswith("/game") else self.phone_door)
        line = http.client.HTTPConnection("127.0.0.1", door.server_address[1], timeout=60)
        line.request(method, path, body, {"X-Key": key} if key else {})
        reply = line.getresponse()
        data = reply.read()
        line.close()
        return reply.status, data

    def start(self, slot=0, sex="male"):
        status, data = self.ask("POST", f"/game/start?slot={slot}&source=phone&sex={sex}", "{}", "secret")
        self.assertEqual(status, 200)
        return "/p/" + json.loads(data)["links"][0].split("/p/")[1]

    def test_only_the_game_has_the_key(self):
        for key in (None, "wrong"):
            self.assertEqual(self.ask("GET", "/game/state", key=key)[0], 403)
            self.assertEqual(self.ask("POST", "/game/quit", "", key)[0], 403)

    def test_phones_only_reach_their_own_page(self):
        page = self.start()
        for path in ("/game/state", "/game/start?source=webcam", "/game/webcam.jpg"):
            self.assertEqual(self.ask("GET", path, key="secret", door=self.phone_door)[0], 404)
        self.assertEqual(self.ask("GET", page, key="secret", door=self.game_door)[0], 404)

    def test_two_players_at_once(self):
        first, second = self.start(0), self.start(1, "female")
        self.assertNotEqual(first, second)
        self.assertEqual((self.ask("GET", first)[0], self.ask("GET", second)[0]), (200, 200))
        real = make.look_at
        asked = []
        make.look_at = lambda source, woman: asked.append(woman) or body.measure(person(), woman)
        try:
            self.assertTrue(json.loads(self.ask("POST", second + "/photo?name=mim", b"photo")[1])["ok"])
        finally:
            make.look_at = real
        self.assertEqual((self.state(0)["stage"], self.state(1)["stage"], self.state(1)["name"]), ("waiting", "look", "MIM"))
        self.assertEqual((asked, self.state(1)["choices"]["sex"]), ([True], "FEMALE"), "what was chosen in the game counts")
        self.ask("POST", "/game/drop?slot=1", "{}", "secret")
        self.assertEqual((self.ask("GET", first)[0], self.ask("GET", second)[0]), (200, 404))
        self.assertEqual(list(Path(self.temp.name).iterdir()), [], "nothing is left behind")

    def test_photo_file(self):
        self.start()
        for path in ("no such file.jpg", self.temp.name, __file__):
            reply = json.loads(self.ask("POST", "/game/file", json.dumps({"path": path}), "secret")[1])
            self.assertFalse(reply["ok"], path)
            self.assertTrue(reply["message"])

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

    def state(self, slot=0):
        return json.loads(self.ask("GET", f"/game/state?slot={slot}", key="secret")[1])

    def test_bad_uploads(self):
        page = self.start()
        status, data = self.ask("POST", page + "/photo", b"this is not a photo")
        self.assertEqual((status, json.loads(data)["ok"]), (200, False))
        self.assertFalse(json.loads(self.ask("POST", "/game/finish", "{}", "secret")[1])["ok"])

    def test_from_photo_to_fighter(self):
        page = self.start()
        session, real = self.studio.sessions[0], make.look_at
        make.look_at = lambda source, woman: body.measure(person(), woman)     # no real photo in here
        try:
            self.assertTrue(json.loads(self.ask("POST", page + "/photo?name=rafi", b"photo")[1])["ok"])
        finally:
            make.look_at = real
        state = self.state()
        self.assertEqual((state["stage"], state["name"], state["version"]), ("look", "RAFI", 1))
        self.assertTrue((Path(state["folder"]) / "portrait.png").exists())
        self.assertFalse(any(isinstance(v, (bytes, photo.Photo)) for v in vars(session.looks).values()), "no photo is kept")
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
        self.assertIsNone(session.looks, "nothing is kept once the fighter is ready")
        self.assertNotIn("folder", json.loads(self.ask("GET", page + "/state")[1]))


if __name__ == "__main__":
    unittest.main()

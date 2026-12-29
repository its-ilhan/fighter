"""The photo helper: a small program the game starts when somebody wants to take a photo.

    laptop camera or photo file  -->  this helper  --sprites-->  the game
    phone  --photo over Wi-Fi-->  this helper

It has two doors. The game's own door can only be reached from this computer. The door
for phones only opens when a player chooses "phone", and only shows the page behind the
code on the screen, whose address changes every time.

Two players can make a fighter at the same time: slot 0 and slot 1.

A photo is only kept in memory for the few seconds it takes to look at it, and is never
written to disk.
"""
import argparse
import ipaddress
import json
import re
import secrets
import shutil
import socket
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import allow_phones

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

BIGGEST_UPLOAD = 25 * 1024 * 1024
GAME_GONE = 40          # seconds without a word from the game before this closes
NAME_LENGTH = 10
CHANGES = ("sex", "hair", "hat", "glasses", "beard", "skin", "top", "length", "legs", "bottom", "feet")


def clean_name(name):
    """Letters and digits the game's font can show."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 .\-]", "", name.upper())).strip()[:NAME_LENGTH].strip()


def addresses():
    """The laptop's own addresses, most likely one first."""
    found, way_out = [], ""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Sends nothing. It only asks which way traffic would leave.
        probe.connect(("10.254.254.254", 1))
        way_out = probe.getsockname()[0]
        found.append(way_out)
    except OSError:
        pass
    finally:
        probe.close()
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    usable = [a for a in dict.fromkeys(found) if not a.startswith(("127.", "169.254."))]

    def unlikely(a):
        """A VPN, or the inside of a virtual machine, can't be reached by a phone."""
        inside = a.startswith("192.168.56.") or (a.startswith("172.") and a != way_out)
        return (not ipaddress.ip_address(a).is_private, inside, a != way_out)
    return sorted(usable, key=unlikely) or ["127.0.0.1"]


class Session:
    """One person making one fighter."""

    def __init__(self, woman=False):
        self.token = secrets.token_urlsafe(9)
        self.woman = woman            # chosen in the game, before the photo
        self.name = ""
        self.stage = "waiting"        # waiting, checking, look, making, ready, failed
        self.problem = ""             # why the last photo can't be used
        self.looks = None             # what the person looks like: numbers, no photo
        self.version = 0              # goes up with every new preview
        self.share = 0.0
        self.folder = ""
        self.phone_seen = False
        self.open = True
        self.busy = threading.Lock()

    def view(self):
        looks = self.looks            # another thread may forget it any moment
        return {"stage": self.stage, "problem": self.problem, "share": round(self.share, 3), "folder": self.folder, "name": self.name,
                "phone": self.phone_seen, "version": self.version, "guessed": looks.guessed if looks else [],
                "choices": make().choices(looks) if looks else {}}


def make():
    from avatar import make as module
    return module


class Studio:
    """Does the work for both players."""

    def __init__(self, out):
        self.out = Path(out)
        self.sessions = {}
        self.eyes = threading.Lock()      # the photo models can only look at one photo at a time
        self.last_word = time.time()
        self.webcam = None
        self.pool = None

    def start(self, slot, woman=False):
        self.drop(slot)
        self.sessions[slot] = Session(woman)
        return self.sessions[slot]

    def drop(self, slot):
        """Forgets a session, with its preview. A finished fighter belongs to the game."""
        session = self.sessions.pop(slot, None)
        if session:
            session.open = False
            if session.folder and session.stage != "ready":
                shutil.rmtree(session.folder, ignore_errors=True)

    def by_token(self, token):
        return next((s for s in self.sessions.values() if secrets.compare_digest(token, s.token)), None)

    def add_photo(self, session, data):
        """Looks at a photo, then forgets it. Returns what is wrong with it, or None."""
        from avatar import photo
        with session.busy:
            if not session.open or session.stage in ("making", "ready"):
                return "This page is out of date. Scan the new code on the laptop."
            session.stage, session.problem = "checking", ""
            try:
                with self.eyes:
                    looks = make().look_at(data, session.woman)
                self._preview(session, looks)
                return None
            except photo.PhotoProblem as problem:
                session.problem = str(problem)
            except Exception:
                traceback.print_exc()
                session.problem = "That didn't work. Take the photo again."
            session.stage = "look" if session.looks else "waiting"
            return session.problem

    def _preview(self, session, looks):
        folder = self.out / f"{session.token}_{session.version + 1}"
        make().preview(looks, folder)
        old = session.folder
        session.looks, session.folder, session.version, session.stage = looks, str(folder), session.version + 1, "look"
        if old:
            shutil.rmtree(old, ignore_errors=True)
        if not session.open:
            shutil.rmtree(folder, ignore_errors=True)

    def change(self, session, what, step):
        """A correction by the player, such as glasses on or off."""
        with session.busy:
            if not session.open or session.stage != "look":
                return False
            make().change(session.looks, what, step)
            self._preview(session, session.looks)
            return True

    def finish(self, session):
        """Starts drawing every stance."""
        if not session.open or session.stage != "look":
            return False
        session.stage, session.share = "making", 0.0
        threading.Thread(target=self._finish, args=(session,), daemon=True).start()
        return True

    def _finish(self, session):
        folder = self.out / session.token

        def progress(share):
            session.share = share
            if not session.open:
                raise InterruptedError
        with session.busy:
            try:
                make().finish(session.looks, folder, session.name, progress, self.pool)
                shutil.rmtree(session.folder, ignore_errors=True)
                session.folder, session.stage, session.looks = str(folder), "ready", None
            except InterruptedError:
                shutil.rmtree(folder, ignore_errors=True)
            except Exception:
                traceback.print_exc()
                shutil.rmtree(folder, ignore_errors=True)
                session.stage = "failed"

    # --- Laptop camera

    def start_webcam(self):
        if self.webcam is None:
            self.webcam = Webcam()
        return self.webcam

    def stop_webcam(self):
        if self.webcam is not None:
            self.webcam.close()
            self.webcam = None


class Webcam:
    def __init__(self):
        self.frame, self.error, self.open = None, "", True
        self.follower = Follower(self)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        camera = self._connect()
        if camera is None:
            if self.open:
                self.error = "No camera found, or another app is using it."
            return
        import cv2
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        misses = 0
        while self.open and misses < 60:
            good, frame = camera.read()
            if not good:
                misses += 1
                time.sleep(0.05)
                continue
            misses = 0
            self.frame = frame.copy()
        camera.release()
        if self.open:
            self.error = "The camera stopped."

    def _connect(self):
        """Tries a few times: after a photo the camera can need a moment to let go."""
        import cv2
        ways = [cv2.CAP_DSHOW, cv2.CAP_MSMF] if sys.platform == "win32" else [cv2.CAP_ANY]
        for turn in range(4):
            for way in ways:
                if not self.open:
                    return None
                camera = cv2.VideoCapture(0, way)
                if camera.isOpened():
                    return camera
                camera.release()
            time.sleep(0.5)
        return None

    def preview(self, slot):
        """A small mirrored picture that follows the player around."""
        import cv2
        frame = self.frame
        if frame is None:
            return None
        x0, y0, x1, y1 = self.follower.view(slot, frame.shape[:2])
        part = frame[y0:y1, x0:x1]
        scale = min(240 / part.shape[0], 320 / part.shape[1])
        small = cv2.resize(part, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)[:, ::-1]
        return cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()

    def shoot(self, slot):
        """The sharpest of a few pictures, so that a blink of movement does no harm."""
        import cv2
        best = None
        for _ in range(5):
            frame = self.frame
            if frame is None:
                return None
            x0, y0, x1, y1 = self.follower.room_for(slot, frame.shape[:2])
            part = frame[y0:y1, x0:x1]
            grey = cv2.cvtColor(part, cv2.COLOR_BGR2GRAY)
            sharp = cv2.Laplacian(cv2.GaussianBlur(grey, (0, 0), 1.2), cv2.CV_32F).var()
            if best is None or sharp > best[0]:
                best = (sharp, part.copy())
            time.sleep(0.07)
        return cv2.imencode(".png", best[1])[1].tobytes()

    def close(self):
        self.open = False


class Seat:
    """What the camera sees of one player."""

    def __init__(self):
        self.asked = 0.0            # when the game last showed this player's picture
        self.seen = 0.0             # when the player was last found
        self.box = None             # around the player: left, top, right, bottom
        self.hint, self.good = "", False


class Follower:
    """Finds the players in the live picture. Nobody has to stand in an exact place: the
    view goes along with them, and a hint says when something is out of the picture."""

    def __init__(self, camera):
        self.camera = camera
        self.seats = {0: Seat(), 1: Seat()}
        self.split = 0.5            # two players: where one's part ends and the other's begins
        self.lonely = 0             # looks in which one of two players could not be found
        threading.Thread(target=self._run, daemon=True).start()

    def playing(self):
        now = time.time()
        return [slot for slot, seat in self.seats.items() if now - seat.asked < 2.0]

    def area(self, slot, size, players=None):
        """The part of the picture that belongs to a player. The game shows a mirror image,
        so player 1, on the left of the screen, is on the right of the picture."""
        h, w = size
        if len(self.playing() if players is None else players) < 2:
            return 0, 0, w, h
        cut = int(w * self.split)
        return (cut, 0, w, h) if slot == 0 else (0, 0, cut, h)

    def _run(self):
        try:
            import cv2
            import mediapipe as mp
            from avatar import photo
        except Exception:
            traceback.print_exc()
            return
        models = {}
        last = None
        while self.camera.open:
            frame, players = self.camera.frame, self.playing()
            if frame is None or frame is last or not players:
                time.sleep(0.05)
                continue
            last, started = frame, time.time()
            size = frame.shape[:2]
            for slot in players:
                x0, y0, x1, y1 = self.area(slot, size, players)
                part = frame[y0:y1, x0:x1]
                scale = min(1.0, 480 / part.shape[0])
                small = cv2.resize(part, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
                if slot not in models:
                    models[slot] = mp.solutions.pose.Pose(model_complexity=1, min_detection_confidence=0.5, min_tracking_confidence=0.5)
                found = models[slot].process(small[..., ::-1])
                points = seen = None
                if found.pose_landmarks:
                    marks = found.pose_landmarks.landmark
                    points = {name: np_array(marks[i].x * (x1 - x0) + x0, marks[i].y * (y1 - y0) + y0) for name, i in photo.POINTS.items()}
                    seen = {name: marks[i].visibility for name, i in photo.POINTS.items()}
                self.look(slot, points, seen, size, photo)
            if len(players) == 2:
                self.share(size)
            time.sleep(max(0.02, 0.15 - (time.time() - started)))
        for model in models.values():
            model.close()

    def look(self, slot, points, seen, size, photo):
        """Takes in one look at a player: where they are, and what is missing."""
        seat, (h, w) = self.seats[slot], size
        if points is None or min(seen["nose"], seen["n_shoulder"], seen["f_shoulder"]) < 0.5:
            if time.time() - seat.seen > 1.0:
                seat.box, seat.good, seat.hint = None, False, "I DON'T SEE YOU YET"
            return
        box = photo.body_box(points, seen, size)
        seat.box = box if seat.box is None else tuple(a * 0.65 + b * 0.35 for a, b in zip(seat.box, box))
        seat.seen = time.time()
        neck = (points["n_shoulder"] + points["f_shoulder"]) / 2
        hips = (points["n_hip"] + points["f_hip"]) / 2
        head = float(abs(neck[1] - points["nose"][1]))
        feet = max(points["n_ankle"][1], points["f_ankle"][1])
        sides = [points[name][0] for name in ("n_shoulder", "f_shoulder", "n_elbow", "f_elbow", "n_wrist", "f_wrist") if seen[name] > 0.3]
        seat.good = False
        if points["nose"][1] - head * 1.05 < 0:
            seat.hint = "STEP BACK: SHOW YOUR WHOLE HEAD"
        elif min(seen["n_ankle"], seen["f_ankle"]) < 0.5 or feet > h * 0.985:
            seat.hint = "STEP BACK: SHOW YOUR SHOES"
        elif min(sides) < 0 or max(sides) > w:
            # In a mirror, left is left: the picture's right edge is the player's left side.
            seat.hint = "MOVE A BIT TO YOUR LEFT" if min(sides) < 0 else "MOVE A BIT TO YOUR RIGHT"
        elif abs(points["f_shoulder"][0] - points["n_shoulder"][0]) < abs(hips[1] - neck[1]) * 0.25:
            seat.hint = "TURN TO THE CAMERA"
        elif feet - points["nose"][1] < h * 0.38:
            seat.hint = "COME A BIT CLOSER"
        else:
            seat.hint, seat.good = "PERFECT. STAY THERE!", True

    def share(self, size):
        """Two players: keeps the line between them in the middle of the gap."""
        w = size[1]
        first, second = self.seats[0].box, self.seats[1].box         # 1 is on the left of the picture
        if first and second:
            self.lonely = 0
            goal = (first[0] + second[2]) / 2 / w
            self.split += (min(max(goal, 0.22), 0.78) - self.split) * 0.3
            return
        # Perhaps both stand on the same side: look for a better line.
        self.lonely += 1
        if self.lonely % 8 == 0:
            self.split = (0.5, 0.36, 0.64, 0.26, 0.74)[self.lonely // 8 % 5]

    def view(self, slot, size):
        """What the game shows: the player from head to toe, or everything while looking."""
        self.seats[slot].asked = time.time()
        h, w = size
        box = self.seats[slot].box
        if box is None:
            return self.area(slot, size)
        tall = min(h, max((box[3] - box[1]) * 1.10, (box[2] - box[0]) * 1.30, h * 0.45))
        wide = min(w, tall * 0.75)
        x = min(max((box[0] + box[2]) / 2 - wide / 2, 0), w - wide)
        y = min(max((box[1] + box[3]) / 2 - tall / 2, 0), h - tall)
        return int(x), int(y), int(x + wide), int(y + tall)

    def room_for(self, slot, size):
        """The part of the picture that is looked at for the photo: all around the player,
        but nothing of the other one."""
        x0, y0, x1, y1 = self.area(slot, size)
        box = self.seats[slot].box
        if box is None or not x0 < (box[0] + box[2]) / 2 < x1:
            return x0, y0, x1, y1
        side, up = (box[2] - box[0]) * 0.5, (box[3] - box[1]) * 0.15
        return int(max(x0, box[0] - side)), int(max(y0, box[1] - up)), int(min(x1, box[2] + side)), int(min(y1, box[3] + up))


def np_array(*values):
    import numpy as np
    return np.array(values, float)


class Handler(BaseHTTPRequestHandler):
    """What both doors have in common."""

    studio = None
    protocol_version = "HTTP/1.1"
    timeout = 30

    def log_message(self, *_args):
        pass

    # --- Answers

    def send(self, data, kind="application/json", status=200):
        if isinstance(data, (dict, list)):
            data = json.dumps(data).encode()
        elif isinstance(data, str):
            data = data.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def refuse(self, status=404, words="Not here."):
        self.close_connection = True
        self.send({"error": words}, status=status)

    def body(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > BIGGEST_UPLOAD:
            return None
        return self.rfile.read(size) if size else b""

    # --- Requests

    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        self.answer("POST")

    def answer(self, method):
        try:
            address = urlparse(self.path)
            parts = [p for p in address.path.split("/") if p]
            self.open_door(method, parts, {k: v[0] for k, v in parse_qs(address.query).items()})
        except (BrokenPipeError, ConnectionError, TimeoutError):
            pass
        except Exception:
            traceback.print_exc()
            self.refuse(500, "Something went wrong on the laptop.")


class GameDoor(Handler):
    """Only for the game itself, on this computer, with the key it chose."""

    key = ""
    phones = None           # starts the other door, and returns its port

    def open_door(self, method, parts, asked):
        if self.client_address[0] != "127.0.0.1" or not secrets.compare_digest(self.headers.get("X-Key", ""), self.key):
            return self.refuse(403, "Only for the game.")
        if len(parts) != 2 or parts[0] != "game" or asked.get("slot", "0") not in ("0", "1"):
            return self.refuse()
        studio, what, slot = self.studio, parts[1], int(asked.get("slot", "0"))
        studio.last_word = time.time()
        data = self.body() if method == "POST" else b""
        if what == "start" and method == "POST":
            session, links, codes = studio.start(slot, asked.get("sex") == "female"), [], []
            if asked.get("source") == "phone":
                import segno
                port = self.phones()
                links = [f"http://{a}:{port}/p/{session.token}" for a in addresses()]
                codes = [["".join("1" if dot else "0" for dot in row) for row in segno.make(link, error="m", micro=False).matrix] for link in links]
            elif asked.get("source") == "webcam":
                studio.start_webcam()
            return self.send({"links": links, "codes": codes})
        if what == "hello":
            return self.send({})
        if what == "allowed":
            return self.send({"allowed": allow_phones.allowed()})
        if what == "webcam_off" and method == "POST":
            studio.stop_webcam()
            return self.send({})
        if what == "quit" and method == "POST":
            self.send({})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        session = studio.sessions.get(slot)
        if session is None:
            return self.refuse(409, "Nothing started.")
        if what == "drop" and method == "POST":
            studio.drop(slot)
            return self.send({})
        if what == "state":
            view = session.view()
            if studio.webcam is not None:
                seat = studio.webcam.follower.seats[slot]
                view["camera_error"], view["hint"], view["good"] = studio.webcam.error, seat.hint, seat.good
            return self.send(view)
        if what == "webcam.jpg":
            picture = studio.webcam.preview(slot) if studio.webcam else None
            return self.send(picture, "image/jpeg") if picture else self.refuse(503, "No picture yet.")
        if what == "shoot" and method == "POST":
            shot = studio.webcam.shoot(slot) if studio.webcam else None
            if shot is None:
                return self.refuse(503, "No picture yet.")
            message = studio.add_photo(session, shot)
            return self.send({"ok": message is None, "message": message or ""})
        if what == "file" and method == "POST":
            path = Path(json.loads(data or b"{}").get("path", ""))
            try:
                if path.stat().st_size > BIGGEST_UPLOAD:
                    raise OSError
                photo = path.read_bytes()
            except OSError:
                return self.send({"ok": False, "message": "I can't open this file."})
            message = studio.add_photo(session, photo)
            return self.send({"ok": message is None, "message": message or ""})
        if what == "change" and method == "POST" and asked.get("what") in CHANGES:
            return self.send({"ok": studio.change(session, asked["what"], -1 if asked.get("step") == "-1" else 1), **session.view()})
        if what == "finish" and method == "POST":
            session.name = clean_name(json.loads(data or b"{}").get("name", ""))
            return self.send({"ok": studio.finish(session)})
        return self.refuse()


class PhoneDoor(Handler):
    """For phones on the same Wi-Fi: one page, and one photo."""

    def open_door(self, method, parts, asked):
        if parts == ["font.ttf"]:
            return self.send((ROOT / "game/fonts/PressStart2P-Regular.ttf").read_bytes(), "font/ttf")
        if len(parts) < 2 or parts[0] != "p":
            return self.refuse()
        session, parts = self.studio.by_token(parts[1]), parts[2:]
        if session is None:
            if method == "GET" and not parts:
                return self.send((ROOT / "capture-web/old.html").read_text("utf-8"), "text/html; charset=utf-8", 404)
            return self.refuse(410, "This page is out of date. Scan the new code on the laptop.")
        session.phone_seen = True
        if method == "GET" and not parts:
            return self.send((ROOT / "capture-web/index.html").read_text("utf-8"), "text/html; charset=utf-8")
        if method == "GET" and parts == ["state"]:
            view = session.view()
            view.pop("folder")
            return self.send(view)
        if method == "POST" and parts == ["photo"]:
            data = self.body()
            if not data:
                return self.refuse(413, "This photo is too big.")
            session.name = clean_name(asked.get("name", ""))
            message = self.studio.add_photo(session, data)
            return self.send({"ok": message is None, "message": message or ""})
        return self.refuse()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this would let two programs share a port.
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, _request, _client):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            traceback.print_exc()


def open_server(host, ports, door):
    for port in [*ports, 0]:
        try:
            return Server((host, port), door)
        except OSError:
            continue
    raise OSError("no free port")


def phone_opener(studio):
    """Opens the door for phones the first time somebody asks for it."""
    running, lock = [], threading.Lock()

    def port():
        with lock:
            if not running:
                door = type("Door", (PhoneDoor,), {"studio": studio})
                running.append(open_server("0.0.0.0", allow_phones.PORTS, door))
                threading.Thread(target=running[0].serve_forever, daemon=True).start()
        return running[0].server_address[1]
    return port


def start_pool(studio):
    """Several processes, so that drawing uses more than one core. Works without, too."""
    import multiprocessing
    import os
    from concurrent.futures import ProcessPoolExecutor
    workers = min(4, (os.cpu_count() or 2) - 1)
    if workers < 2:
        return
    pool = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    try:
        for ready in [pool.submit(make().wake_up) for _ in range(workers)]:
            ready.result(60)
        studio.pool = pool
    except Exception:
        traceback.print_exc()
        pool.shutdown(wait=False, cancel_futures=True)


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--out", required=True, help="folder for finished fighters")
    ask.add_argument("--key", required=True, help="secret shared with the game")
    args = ask.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # The game starts this without a window, so messages go to a file.
    log = open(out / "server.log", "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log

    studio = Studio(out)
    door = type("Door", (GameDoor,), {"studio": studio, "key": args.key, "phones": staticmethod(phone_opener(studio))})
    server = open_server("127.0.0.1", range(8717, 8720), door)
    note = out / f"port_{args.key[:8]}.txt"
    note.write_text(str(server.server_address[1]))

    def warm_up():
        """Loads the slow libraries while the player is still reading."""
        try:
            import mediapipe  # noqa: F401
            from avatar import make as _make, photo  # noqa: F401
        except Exception:
            traceback.print_exc()
        start_pool(studio)

    def watch():
        while time.time() - studio.last_word < GAME_GONE:
            time.sleep(2)
        server.shutdown()

    threading.Thread(target=warm_up, daemon=True).start()
    threading.Thread(target=watch, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        for slot in list(studio.sessions):
            studio.drop(slot)
        studio.stop_webcam()
        note.unlink(missing_ok=True)
        if studio.pool:
            studio.pool.shutdown(cancel_futures=True)


if __name__ == "__main__":
    main()

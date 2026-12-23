"""The photo helper: a small web server that only runs while the "New fighter"
page is open in the game.

    phone  --photo over Wi-Fi-->  this server  --sprites-->  the game

The game starts it and asks it how things are going. Phones on the same Wi-Fi can
only reach the page behind the QR code, whose address changes every time.

A photo is only kept in memory for the few seconds it takes to look at it, and is never
written to disk.
"""
import argparse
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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

BIGGEST_UPLOAD = 25 * 1024 * 1024
GAME_GONE = 40          # seconds without a word from the game before this closes
NAME_LENGTH = 10


def clean_name(name):
    """Letters and digits the game's font can show."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 .\-]", "", name.upper())).strip()[:NAME_LENGTH].strip()


def addresses():
    """The laptop's own addresses, most likely one first."""
    found = []
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Sends nothing. It only asks which way traffic would leave.
        probe.connect(("10.254.254.254", 1))
        found.append(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    usable = [a for a in dict.fromkeys(found) if not a.startswith(("127.", "169.254."))]
    return usable or ["127.0.0.1"]


class Session:
    """One person making one fighter."""

    def __init__(self):
        self.token = secrets.token_urlsafe(9)
        self.name = ""
        self.stage = "waiting"        # waiting, checking, look, making, ready, failed
        self.problem = ""             # why the last photo can't be used
        self.looks = None             # what the person looks like: numbers, no photo
        self.version = 0              # goes up with every new preview
        self.share = 0.0
        self.folder = ""
        self.phone_seen = False

    def view(self):
        return {"stage": self.stage, "problem": self.problem, "share": round(self.share, 3), "folder": self.folder, "name": self.name,
                "phone": self.phone_seen, "version": self.version, "guessed": self.looks.guessed if self.looks else [],
                "choices": make().choices(self.looks) if self.looks else {}}


def make():
    from avatar import make as module
    return module


class Studio:
    """Does the work, one thing at a time."""

    def __init__(self, out):
        self.out = Path(out)
        self.session = None
        self.work = threading.Lock()
        self.last_word = time.time()
        self.webcam = None

    def start(self):
        self.stop_webcam()
        self.drop()
        self.session = Session()
        return self.session

    def drop(self):
        """Forgets a session, with its preview. A finished fighter belongs to the game."""
        session, self.session = self.session, None
        if session and session.folder and session.stage != "ready":
            shutil.rmtree(session.folder, ignore_errors=True)

    def add_photo(self, session, data):
        """Looks at a photo, then forgets it. Returns what is wrong with it, or None."""
        from avatar import photo
        with self.work:
            if session is not self.session or session.stage in ("making", "ready"):
                return "This page is out of date. Scan the new code on the laptop."
            session.stage, session.problem = "checking", ""
            try:
                looks = make().look_at(data)
                self._preview(session, looks)
                return None
            except photo.PhotoProblem as problem:
                session.problem = str(problem)
            except Exception:
                traceback.print_exc()
                session.problem = "That didn't work. Take the photo again."
            session.stage = "waiting"
            return session.problem

    def _preview(self, session, looks):
        folder = self.out / f"{session.token}_{session.version + 1}"
        make().preview(looks, folder)
        old = session.folder
        session.looks, session.folder, session.version, session.stage = looks, str(folder), session.version + 1, "look"
        if old:
            shutil.rmtree(old, ignore_errors=True)

    def change(self, session, what, step):
        """A correction by the player, such as glasses on or off."""
        with self.work:
            if session is not self.session or session.stage != "look":
                return False
            make().change(session.looks, what, step)
            self._preview(session, session.looks)
            return True

    def finish(self, session):
        """Starts drawing every stance."""
        if session is not self.session or session.stage != "look":
            return False
        session.stage, session.share = "making", 0.0
        threading.Thread(target=self._finish, args=(session,), daemon=True).start()
        return True

    def _finish(self, session):
        folder = self.out / session.token

        def progress(share):
            session.share = share
            if session is not self.session:
                raise InterruptedError
        with self.work:
            try:
                make().finish(session.looks, folder, session.name, progress)
                shutil.rmtree(session.folder, ignore_errors=True)
                session.folder, session.stage = str(folder), "ready"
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
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        import cv2
        camera = cv2.VideoCapture(0, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(0)
        if not camera.isOpened():
            self.error = "No camera found, or another app is using it."
            return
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
            h, w = frame.shape[:2]
            width = min(w, int(h * 0.75))           # only the middle, where the person stands
            self.frame = frame[:, (w - width) // 2:(w + width) // 2].copy()
        camera.release()
        if self.open:
            self.error = "The camera stopped."

    def preview(self):
        """A small mirrored picture, so moving feels like looking in a mirror."""
        import cv2
        if self.frame is None:
            return None
        h, w = self.frame.shape[:2]
        small = cv2.resize(self.frame, (int(w * 240 / h), 240), interpolation=cv2.INTER_AREA)[:, ::-1]
        return cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()

    def shoot(self):
        import cv2
        return None if self.frame is None else cv2.imencode(".png", self.frame)[1].tobytes()

    def close(self):
        self.open = False


class Handler(BaseHTTPRequestHandler):
    studio = None
    key = ""
    port = 0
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
            asked = {k: v[0] for k, v in parse_qs(address.query).items()}
            if parts and parts[0] == "game":
                self.game(method, parts[1:], asked)
            elif parts and parts[0] == "p" and len(parts) >= 2:
                self.phone(method, parts[1], parts[2:], asked)
            elif parts == ["font.ttf"]:
                self.send((ROOT / "game/fonts/PressStart2P-Regular.ttf").read_bytes(), "font/ttf")
            else:
                self.refuse()
        except (BrokenPipeError, ConnectionError, TimeoutError):
            pass
        except Exception:
            traceback.print_exc()
            self.refuse(500, "Something went wrong on the laptop.")

    def game(self, method, parts, asked):
        """Only for the game itself, on this computer, with the key it chose."""
        if self.client_address[0] != "127.0.0.1" or not secrets.compare_digest(self.headers.get("X-Key", ""), self.key):
            return self.refuse(403, "Only for the game.")
        studio = self.studio
        studio.last_word = time.time()
        what = parts[0] if parts else ""
        data = self.body() if method == "POST" else b""
        if what == "start":
            session = studio.start()
            import segno
            links = [f"http://{a}:{self.port}/p/{session.token}" for a in addresses()]
            codes = [["".join("1" if dot else "0" for dot in row) for row in segno.make(link, error="m", micro=False).matrix] for link in links]
            if asked.get("source") == "webcam":
                studio.start_webcam()
            return self.send({"links": links, "codes": codes})
        if what == "quit":
            self.send({})
            studio.drop()
            studio.stop_webcam()
            threading.Timer(0.3, self.server.shutdown).start()
            return None
        session = studio.session
        if session is None:
            return self.refuse(409, "Nothing started.")
        if what == "state":
            view = session.view()
            if studio.webcam is not None:
                view["camera_error"] = studio.webcam.error
            return self.send(view)
        if what == "webcam.jpg":
            picture = studio.webcam.preview() if studio.webcam else None
            return self.send(picture, "image/jpeg") if picture else self.refuse(503, "No picture yet.")
        if what == "shoot" and method == "POST":
            shot = studio.webcam.shoot() if studio.webcam else None
            if shot is None:
                return self.refuse(503, "No picture yet.")
            message = studio.add_photo(session, shot)
            return self.send({"ok": message is None, "message": message or ""})
        if what == "change" and method == "POST" and asked.get("what") in ("glasses", "beard", "skin", "top", "bottom"):
            return self.send({"ok": studio.change(session, asked["what"], -1 if asked.get("step") == "-1" else 1), **session.view()})
        if what == "finish" and method == "POST":
            session.name = clean_name(json.loads(data or b"{}").get("name", ""))
            return self.send({"ok": studio.finish(session)})
        return self.refuse()

    def phone(self, method, token, parts, asked):
        session = self.studio.session
        if session is None or not secrets.compare_digest(token, session.token):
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


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--out", required=True, help="folder for finished fighters")
    ask.add_argument("--key", required=True, help="secret shared with the game")
    ask.add_argument("--local", action="store_true", help="laptop camera only: phones can't connect")
    args = ask.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # The game starts this without a window, so messages go to a file.
    log = open(out / "server.log", "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log

    studio = Studio(out)
    Handler.studio, Handler.key = studio, args.key
    server = None
    for port in [*range(8717, 8730), 0]:
        try:
            server = Server(("127.0.0.1" if args.local else "0.0.0.0", port), Handler)
            break
        except OSError:
            continue
    Handler.port = server.server_address[1]
    (out / f"port_{args.key[:8]}.txt").write_text(str(Handler.port))

    def warm_up():
        """Loads the slow libraries while the player is still reading."""
        try:
            import mediapipe  # noqa: F401
            from avatar import make, photo  # noqa: F401
        except Exception:
            traceback.print_exc()

    def watch():
        while time.time() - studio.last_word < GAME_GONE:
            time.sleep(2)
        server.shutdown()

    threading.Thread(target=warm_up, daemon=True).start()
    threading.Thread(target=watch, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        studio.drop()
        studio.stop_webcam()
        (out / f"port_{args.key[:8]}.txt").unlink(missing_ok=True)


if __name__ == "__main__":
    main()

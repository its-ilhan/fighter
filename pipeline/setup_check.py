"""The last step of setup_avatars.bat: gets the cut-out model, then makes a test
fighter from a drawn person to see that everything works on this computer."""
import hashlib
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "models" / "silueta.onnx"
LINK = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/silueta.onnx"
SHA256 = "75da6c8d2f8096ec743d071951be73b4a8bc7b3e51d9a6625d63644f90ffeedb"


def is_good(path):
    return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA256


def get_model():
    if is_good(MODEL):
        return
    print("Downloading the cut-out model (42 MB)")
    MODEL.parent.mkdir(exist_ok=True)
    part = MODEL.with_suffix(".part")
    with urllib.request.urlopen(LINK, timeout=60) as reply, open(part, "wb") as file:
        total, done = int(reply.headers.get("Content-Length") or 0), 0
        while chunk := reply.read(1 << 18):
            file.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {done / total:4.0%}", end="", flush=True)
    print()
    if not is_good(part):
        part.unlink(missing_ok=True)
        sys.exit("The download was damaged. Run setup_avatars.bat again.")
    part.replace(MODEL)


def try_it():
    print("Making a test fighter")
    sys.path[:0] = [str(HERE), str(HERE / "tests")]
    try:
        import numpy as np
        from avatar import body, make, parts, photo
        from drawn_person import person
        import imageio_ffmpeg
        imageio_ffmpeg.get_ffmpeg_exe()     # makes the knockout videos
        blank = np.full((400, 300, 3), 200, np.uint8)
        photo.cut_out(blank)
        parts.look(blank)
        photo.find_joints(blank)       # finds nobody, but shows that the model runs
    except ImportError as error:
        sys.exit(f"{error}\n\nWindows is missing a Microsoft file. Install this, then run setup_avatars.bat again:\n"
                 "https://aka.ms/vs/17/release/vc_redist.x64.exe")
    started = time.time()
    with tempfile.TemporaryDirectory() as folder:
        looks = body.measure(person())
        make.finish(looks, folder)
    print(f"It works. One fighter takes about {time.time() - started + 4:.0f} seconds on this computer.")


if __name__ == "__main__":
    get_model()
    try_it()

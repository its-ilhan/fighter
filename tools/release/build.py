"""Builds the game that people can download: one folder, and a .zip of it, with everything
inside. Nobody needs Godot or Python to play it.

    python tools/release/build.py [path of the Godot program]

It needs Python 3.12, and downloads the missing parts once (about 250 MB) into builds/parts:
Godot's empty game program, a Python for Windows, and the packages of the avatar maker.
"""
import compileall
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDS = ROOT / "builds"
PARTS = BUILDS / "parts"
GAME = BUILDS / "Fighter"
MAKER = GAME / "avatar_maker"
GODOT = "4.8"
TEMPLATES = f"https://github.com/godotengine/godot/releases/download/{GODOT}-stable/Godot_v{GODOT}-stable_export_templates.tpz"
PYTHON = ("https://github.com/astral-sh/python-build-standalone/releases/download/20260718/"
          "cpython-3.12.13%2B20260718-x86_64-pc-windows-msvc-install_only_stripped.tar.gz")
# Microsoft's C++ files. Most computers have them, but not all.
RUNTIME = "msvc-runtime==14.51.36231"
RUNTIME_FILES = ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll", "msvcp140_codecvt_ids.dll",
                 "concrt140.dll", "vcomp140.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll")
# What the avatar maker never uses.
NOT_NEEDED = ("include", "libs", "tcl", "share", "Lib/test", "Lib/idlelib", "Lib/tkinter", "Lib/turtledemo", "Lib/ensurepip", "Lib/lib2to3",
              "Lib/site-packages/pip", "DLLs/tcl86t.dll", "DLLs/tk86t.dll", "DLLs/_tkinter.pyd", "Scripts",
              "Lib/site-packages/cv2/data", "Lib/site-packages/matplotlib/tests", "Lib/site-packages/matplotlib/mpl-data/sample_data",
              "Lib/site-packages/numpy/tests", "Lib/site-packages/numpy/core/tests", "Lib/site-packages/numpy/f2py/tests")


class Far(io.RawIOBase):
    """A file on a server, read in pieces: only one small part of the 1.3 GB is needed."""

    def __init__(self, link):
        with urllib.request.urlopen(urllib.request.Request(link, method="HEAD")) as reply:
            self.link, self.size = reply.url, int(reply.headers["Content-Length"])
        self.at = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, whence=0):
        self.at = to + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, into):
        if self.at >= self.size or not len(into):
            return 0
        end = min(self.size, self.at + len(into)) - 1
        with urllib.request.urlopen(urllib.request.Request(self.link, headers={"Range": f"bytes={self.at}-{end}"})) as reply:
            data = reply.read()
        into[:len(data)] = data
        self.at += len(data)
        return len(data)


def say(words):
    print("  " + words, flush=True)


def stop(words):
    sys.exit("\n  " + words + "\n")


def find_godot(given):
    """The same Godot that is used to work on the game."""
    if given:
        return given
    if sys.platform != "win32":
        return shutil.which("godot") or stop("Say where Godot is: build.py <path>")
    home = Path.home()
    places = [ROOT, ROOT.parent, home / "Downloads", home / "Desktop", home / "OneDrive" / "Desktop", home / "Documents", Path("C:/Tools"),
              Path("C:/Godot"), Path("C:/dev"), Path("C:/Program Files"), Path("D:/")]
    for place in places:
        for depth in ("", "*/", "*/*/"):
            try:
                found = sorted(place.glob(f"{depth}Godot_v{GODOT}*win64*.exe"), key=lambda p: "console" not in p.name)
            except OSError:
                continue
            if found:
                return str(found[0])
    return None


def get_template():
    target = PARTS / f"windows_release_x86_64_{GODOT}.exe"
    if not target.exists():
        say("Downloading Godot's empty game program (35 MB)")
        with zipfile.ZipFile(io.BufferedReader(Far(TEMPLATES), 1 << 20)) as z:
            part = target.with_suffix(".part")
            part.write_bytes(z.read("templates/windows_release_x86_64.exe"))
            part.replace(target)
    return target


def get_python():
    target = PARTS / "python.tar.gz"
    if not target.exists():
        say("Downloading Python for Windows (21 MB)")
        with urllib.request.urlopen(PYTHON) as reply:
            part = target.with_suffix(".part")
            part.write_bytes(reply.read())
            part.replace(target)
    return target


def get_wheels():
    """The same versions that setup_avatars.bat installs."""
    folder = PARTS / "wheels"
    wanted = [line.split("#")[0].strip() for line in (ROOT / "pipeline/requirements.txt").read_text().splitlines()]
    wanted = [line for line in wanted if line] + [RUNTIME]
    note = folder / "list.txt"
    if note.exists() and note.read_text() == "\n".join(wanted):
        return folder
    say("Downloading the packages of the avatar maker (175 MB)")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    words = ["download", "--quiet", "--platform", "win_amd64", "--python-version", "3.12", "--only-binary=:all:", "--no-deps", "-d", str(folder), *wanted]
    # The .venv that uv makes has no pip of its own.
    if subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True).returncode != 0:
        subprocess.run([sys.executable, "-m", "ensurepip"], check=True, capture_output=True)
    if subprocess.run([sys.executable, "-m", "pip", *words]).returncode != 0:
        stop("The packages could not be downloaded. Is the internet working?")
    note.write_text("\n".join(wanted))
    return folder


def make_python(archive, wheels):
    say("Putting Python and its packages together")
    with tarfile.open(archive) as tar:
        tar.extractall(MAKER, filter="data")
    python = MAKER / "python"
    packages = python / "Lib/site-packages"
    for wheel in sorted(wheels.glob("*.whl")):
        with zipfile.ZipFile(wheel) as z:
            if wheel.name.startswith("msvc_runtime"):
                for name in z.namelist():
                    file = name.rsplit("/", 1)[-1]
                    if file in RUNTIME_FILES and "/Scripts/" in name:
                        (python / file).write_bytes(z.read(name))
                        # The online part of the game needs these three too.
                        if file in ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
                            (GAME / file).write_bytes(z.read(name))
                continue
            for item in z.infolist():
                # Files for other folders are in "<name>.data/...". Only the code matters here.
                inside = re.sub(r"^[^/]+\.data/(purelib|platlib)/", "", item.filename)
                if not item.is_dir() and ".data/" not in inside:
                    to = packages / inside
                    to.parent.mkdir(parents=True, exist_ok=True)
                    to.write_bytes(z.read(item))
    for name in NOT_NEEDED:
        thing = python / name
        shutil.rmtree(thing) if thing.is_dir() else thing.unlink(missing_ok=True)
    for thing in [*packages.glob("pip-*"), *packages.glob("cv2/opencv_videoio_ffmpeg*.dll")]:
        shutil.rmtree(thing) if thing.is_dir() else thing.unlink()
    if sys.version_info[:2] == (3, 12):
        # Prepared now, so the first photo doesn't take longer than the others.
        compileall.compile_dir(python / "Lib", quiet=2, workers=os.cpu_count() or 1, stripdir=str(python), invalidation_mode=__import__("py_compile").PycInvalidationMode.UNCHECKED_HASH)


def make_maker():
    """The same folders as in the project, with only what the finished game needs."""
    say("Adding the avatar maker")
    model = ROOT / "pipeline/models/silueta.onnx"
    if not model.exists():
        stop("The cut-out model is missing. Double-click setup_avatars.bat first.")
    skip = shutil.ignore_patterns("__pycache__", "*.import", "*.md")
    for folder in ("pipeline/avatar", "capture-web", "game/audio"):
        shutil.copytree(ROOT / folder, MAKER / folder, ignore=skip)
    for file in ("backend/server.py", "backend/allow_phones.py", "pipeline/make_clip.py", "pipeline/models/silueta.onnx",
                 "tools/mannequin/poses.json", "allow_phones.bat"):
        (MAKER / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / file, MAKER / file)


def export_game(godot, template):
    say("Exporting the game")
    presets = ROOT / "game/export_presets.cfg"
    before = presets.read_text(encoding="utf-8")
    # Godot wants the full path of the empty game program.
    presets.write_text(re.sub(r'custom_template/release="[^"]*"', lambda _: f'custom_template/release="{template.as_posix()}"', before), encoding="utf-8")
    try:
        for step in (["--import"], ["--export-release", "Windows", str(GAME / "Fighter.exe")]):
            done = subprocess.run([godot, "--headless", "--path", str(ROOT / "game"), *step], stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, errors="replace")
    finally:
        presets.write_text(before, encoding="utf-8")
    if not (GAME / "Fighter.exe").exists() or not (GAME / "Fighter.pck").exists():
        stop("Godot could not export the game:\n\n" + (done.stdout + done.stderr)[-3000:])


def make_zip(version):
    target = BUILDS / f"Fighter-{version}-windows.zip"
    say(f"Zipping it as {target.name}")
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for file in sorted(GAME.rglob("*")):
            if file.is_file():
                z.write(file, "Fighter/" + file.relative_to(GAME).as_posix())
    return target


def main():
    if sys.version_info[:2] != (3, 12):
        say("Note: with Python 3.12 the avatar maker would start faster the first time.")
    godot = find_godot(sys.argv[1] if len(sys.argv) > 1 else "")
    if not godot:
        stop(f"Godot {GODOT} was not found. Put it in your Downloads folder, or drag the file\n"
             "  Godot_v4.8-stable_win64.exe onto make_game.bat.")
    version = re.search(r'const VERSION := "([^"]+)"', (ROOT / "game/scripts/online/line.gd").read_text(encoding="utf-8"))[1]
    print(f"\n  Making Fighter {version}. This takes a few minutes.\n", flush=True)
    PARTS.mkdir(parents=True, exist_ok=True)
    template, python, wheels = get_template(), get_python(), get_wheels()
    if GAME.exists():
        shutil.rmtree(GAME)
    MAKER.mkdir(parents=True)
    export_game(godot, template)
    make_maker()
    make_python(python, wheels)
    privacy = (ROOT / "docs/release/privacy.md").read_text(encoding="utf-8")
    texts = {name: (ROOT / "tools/release" / name).read_text(encoding="utf-8") for name in ("READ ME FIRST.txt", "LICENSES.txt")}
    texts["PRIVACY.txt"] = privacy.replace("**", "").replace("`", "")
    for name, words in texts.items():
        (GAME / name).write_text(words, encoding="utf-8", newline="\r\n")
    target = make_zip(version)
    size = sum(f.stat().st_size for f in GAME.rglob("*") if f.is_file())
    online = json.dumps((ROOT / "game/epic.cfg").exists() and '=""' not in (ROOT / "game/epic.cfg").read_text(encoding="utf-8").replace(" ", ""))
    print(f"\n  Done: builds\\{target.name} ({target.stat().st_size / 1e6:.0f} MB, {size / 1e6:.0f} MB unpacked)")
    print("  Playing over the internet is " + ("switched on." if online == "true" else "OFF: game\\epic.cfg isn't filled in yet. The same Wi-Fi works."))
    if "[YOUR" in privacy or "[DATE]" in privacy:
        print("  Before you share it: fill in the [ ] in docs\\release\\privacy.md.")
    print()


if __name__ == "__main__":
    main()

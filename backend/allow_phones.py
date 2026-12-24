"""Lets phones on your own Wi-Fi reach the photo helper. Started by allow_phones.bat,
because Windows only lets an administrator change its firewall.

What it does, and nothing else:
  - removes the Windows rules for the game's own copy of Python (one of them can say "block")
  - lets devices on the same network reach that Python, only on the game's own ports
"""
import ctypes
import os
import subprocess
import sys

PORTS = range(8720, 8750)
RULE = "Fighter game photos"        # its name in the Windows firewall


def firewall(*words):
    done = subprocess.run(["netsh", "advfirewall", "firewall", *words], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return done.returncode == 0


def allowed():
    """Whether this has been done already."""
    if sys.platform != "win32":
        return True
    try:
        return firewall("show", "rule", f"name={RULE}")
    except (OSError, subprocess.SubprocessError):
        return True                 # can't tell, so don't bother the player


def programs():
    """Python as Windows sees it. The one in .venv only starts the real one."""
    running = [getattr(sys, "_base_executable", "") or sys.executable]
    if sys.platform == "win32":
        name = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetModuleFileNameW(None, name, 1024):
            running.append(name.value)
    folders = dict.fromkeys(place for exe in running for place in (os.path.dirname(os.path.realpath(exe)), os.path.dirname(os.path.abspath(exe))))
    return [os.path.join(folder, name) for folder in folders for name in ("pythonw.exe", "python.exe")]


def undo():
    firewall("delete", "rule", f"name={RULE}")


def allow():
    undo()
    good = True
    for program in programs():
        firewall("delete", "rule", "name=all", "dir=in", f"program={program}")
    for program in programs():
        good &= firewall("add", "rule", f"name={RULE}", "dir=in", "action=allow", f"program={program}", "protocol=TCP",
                         f"localport={PORTS[0]}-{PORTS[-1]}", "remoteip=localsubnet", "profile=any")
    return good


if __name__ == "__main__":
    if sys.argv[1:] == ["undo"]:
        undo()
        print("\n  Done. Phones can no longer reach the game.")
    elif allow():
        print("\n  Done. Phones on your Wi-Fi can now send a photo to the game.")
    else:
        print("\n  That did not work. Send a picture of this window to Claude.")
        sys.exit(1)

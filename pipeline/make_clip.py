"""Turns the pictures of a knockout into a video with sound, for the page "SAVE KO VIDEO".

    python make_clip.py <folder with the pictures and clip.json> <video.mp4>

The game draws every picture itself. This script only mixes the sounds at the right
moments and calls ffmpeg, which comes with the package imageio-ffmpeg.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 44100
AUDIO = Path(__file__).resolve().parent.parent / "game" / "audio"


def read_wav(path):
    with wave.open(str(path), "rb") as file:
        x = np.frombuffer(file.readframes(file.getnframes()), "<i2").astype(np.float32) / 32768
        if file.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(axis=1)
        rate = file.getframerate()
    if rate != RATE:
        x = np.interp(np.arange(0, len(x), rate / RATE), np.arange(len(x)), x).astype(np.float32)
    return x


def mix_sounds(sounds, seconds, audio=AUDIO):
    """Every sound at its own time, in one long track."""
    track = np.zeros(int(RATE * seconds), np.float32)
    known = {}
    for at, name in sounds:
        path = audio / f"{name}.wav"
        if name not in known and path.exists():
            known[name] = read_wav(path)
        start = int(at * RATE)
        if name in known and 0 <= start < len(track):
            piece = known[name][:len(track) - start]
            track[start:start + len(piece)] += piece
    return np.tanh(track * 0.95)


def main(folder, out):
    import imageio_ffmpeg
    folder, out = Path(folder), Path(out)
    about = json.loads((folder / "clip.json").read_text(encoding="utf-8"))
    seconds = about["pictures"] / about["fps"]
    track = mix_sounds(about["sounds"], seconds)
    with wave.open(str(folder / "sounds.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((track * 32767).astype("<i2").tobytes())
    out.parent.mkdir(parents=True, exist_ok=True)
    fade = max(0.0, seconds - 0.7)
    words = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-nostdin",
             "-framerate", str(about["fps"]), "-i", str(folder / "%05d.jpg"),
             "-i", str(folder / "sounds.wav"),
             "-stream_loop", "-1", "-ss", "8", "-i", str(AUDIO / "music" / f"{about['music']}.ogg"),
             "-filter_complex", f"[2:a]aformat=channel_layouts=stereo,volume=0.42,afade=t=in:d=0.4[m];[1:a]aformat=channel_layouts=stereo[s];[s][m]amix=inputs=2:normalize=0,afade=t=out:st={fade:.2f}:d=0.7,alimiter=limit=0.95[a]",
             "-map", "0:v", "-map", "[a]", "-t", f"{seconds:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
    # On Windows, ffmpeg would open a black window.
    hidden = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    done = subprocess.run(words, capture_output=True, text=True, errors="replace", **hidden)
    if done.returncode != 0:
        raise RuntimeError(done.stderr[-800:])


if __name__ == "__main__":
    note = Path(sys.argv[1]) / "result.txt"
    try:
        main(sys.argv[1], sys.argv[2])
        note.write_text("ok")
    except Exception as problem:                      # the game reads this file
        note.write_text(f"{type(problem).__name__}: {problem}", encoding="utf-8")
        sys.exit(1)

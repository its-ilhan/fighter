"""Makes the simple placeholder sounds in game/audio. Real sound comes in Step 4.

    pip install numpy
    python tools/make_sounds.py
"""
import wave
from pathlib import Path

import numpy as np

RATE = 22050
OUT = Path(__file__).parent.parent / "game" / "audio"
noise = np.random.default_rng(7)


def time(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def sweep(start, end, seconds, square=False):
    t = time(seconds)
    phase = 2 * np.pi * np.cumsum(np.geomspace(start, end, len(t))) / RATE
    return np.sign(np.sin(phase)) * 0.5 if square else np.sin(phase)


def hiss(seconds, smooth):
    raw = noise.uniform(-1, 1, int(RATE * seconds) + smooth)
    return np.convolve(raw, np.ones(smooth) / smooth, "valid")[: int(RATE * seconds)] * smooth ** 0.5


def fade(sound, speed):
    return sound * np.exp(-time(len(sound) / RATE)[: len(sound)] * speed)


def save(name, sound, volume=0.6):
    sound = sound / np.abs(sound).max() * volume
    sound[-200:] *= np.linspace(1, 0, 200)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((sound * 32767).astype("<i2").tobytes())


OUT.mkdir(parents=True, exist_ok=True)
save("hit_light", fade(hiss(0.12, 3), 38) + fade(sweep(240, 90, 0.12), 30), 0.55)
save("hit_heavy", fade(hiss(0.26, 6), 18) + 1.4 * fade(sweep(190, 45, 0.26), 14), 0.8)
save("block", fade(sweep(620, 420, 0.1, True), 40) + 0.6 * fade(hiss(0.1, 2), 50), 0.4)
save("whoosh", hiss(0.14, 9) * np.sin(np.linspace(0, np.pi, int(RATE * 0.14))) ** 2, 0.22)
save("ball", fade(sweep(300, 900, 0.3, True), 9) + 0.3 * fade(hiss(0.3, 4), 12), 0.35)
save("slam", fade(hiss(0.4, 14), 9) + 1.5 * fade(sweep(120, 32, 0.4), 8), 0.85)
save("ko", fade(sweep(500, 40, 0.9, True), 3.5) + fade(hiss(0.9, 10), 6), 0.7)
save("move", fade(sweep(520, 560, 0.05, True), 40), 0.2)
save("choose", np.concatenate([fade(sweep(520, 520, 0.06, True), 15), fade(sweep(780, 780, 0.12, True), 18)]), 0.28)
save("back", np.concatenate([fade(sweep(520, 520, 0.05, True), 15), fade(sweep(340, 340, 0.1, True), 18)]), 0.25)
save("bell", fade(sweep(880, 880, 0.7) + 0.6 * sweep(1320, 1320, 0.7) + 0.4 * sweep(2217, 2217, 0.7), 6), 0.45)

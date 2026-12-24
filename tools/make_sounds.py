"""Makes every sound effect in game/audio out of plain numbers: no recordings are used.

    pip install numpy scipy
    python tools/make_sounds.py

To use a recording instead, save it in game/audio under the same name.
"""
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

RATE = 44100
OUT = Path(__file__).parent.parent / "game" / "audio"
rng = np.random.default_rng(7)


def clock(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def noise(seconds):
    return rng.uniform(-1, 1, int(RATE * seconds))


def band(x, low, high, order=2):
    return sosfilt(butter(order, [low, high], "band", fs=RATE, output="sos"), x)


def below(x, f, order=2):
    return sosfilt(butter(order, f, "low", fs=RATE, output="sos"), x)


def above(x, f, order=2):
    return sosfilt(butter(order, f, "high", fs=RATE, output="sos"), x)


def die(x, speed, start=0.0):
    t = np.arange(len(x)) / RATE
    return x * np.exp(-np.maximum(t - start, 0) * speed) * np.minimum(1, t / 0.0015 + 0.02)


def tone(frequency, seconds=None, phase=0.0):
    """frequency is a number, or one number for each sample."""
    f = np.full(int(RATE * seconds), float(frequency)) if np.isscalar(frequency) else frequency
    return np.sin(2 * np.pi * np.cumsum(f) / RATE + phase)


def glide(start, end, seconds, curve=1.0):
    t = np.linspace(0, 1, int(RATE * seconds)) ** curve
    return start * (end / start) ** t


def add(*parts):
    """Parts are sounds, or (sound, start in seconds, volume)."""
    parts = [p if isinstance(p, tuple) else (p, 0.0, 1.0) for p in parts]
    out = np.zeros(max(int(s * RATE) + len(x) for x, s, _ in parts))
    for x, s, v in parts:
        out[int(s * RATE):int(s * RATE) + len(x)] += x * v
    return out


def ring(frequency, partials, seconds, speed):
    """Struck metal: each partial is (how many times the pitch, volume, how fast it dies)."""
    return sum(v * die(tone(frequency * k, seconds, rng.uniform(0, 6)), speed * d) for k, v, d in partials)


def sweep_noise(seconds, start, middle, end, width=0.35, steps=40):
    """Air: noise through a filter that moves."""
    n = int(RATE * seconds)
    out, x = np.zeros(n), rng.uniform(-1, 1, n)
    size = n // steps
    window = np.hanning(size * 2)
    for i in range(-1, steps):
        a = i * size
        t = np.clip((i + 1) / steps, 0, 1)
        f = np.interp(t, [0, 0.5, 1], [start, middle, end])
        piece = np.zeros(size * 2)
        lo, hi = max(0, a), min(n, a + size * 2)
        piece[lo - a:hi - a] = x[lo:hi]
        out[lo:hi] += (band(piece, f * (1 - width), min(f * (1 + width), RATE * 0.45)) * window)[lo - a:hi - a]
    return out


def save(name, x, volume=0.7):
    x = x - x.mean()
    x = x / np.abs(x).max() * volume
    x[-400:] *= np.linspace(1, 0, 400)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((x * 32767).astype("<i2").tobytes())


def punch(weight, seed):
    """Skin, body and floor: a slap, a thump and, for heavy hits, a deep boom."""
    global rng
    rng = np.random.default_rng(seed)
    slap = die(band(noise(0.09), 900 - 300 * weight, 5200 - 1400 * weight), 62 - 22 * weight)
    crack = die(above(noise(0.02), 3000), 260)
    low = rng.uniform(0.9, 1.1)
    thump = die(tone(glide(230 * low, 78 * low, 0.16, 0.5)), 30 - 10 * weight)
    parts = [(slap, 0, 0.75), (crack, 0, 0.5), (thump, 0.002, 1.0)]
    if weight > 0.5:
        parts += [(die(tone(glide(130 * low, 38, 0.42, 0.4)), 9), 0.004, 1.25), (die(below(noise(0.3), 900), 16), 0.01, 1.1)]
    return np.tanh(add(*parts) * (1.4 + weight * 1.4))


CLANG = [(1, 1, 1), (1.51, 0.8, 1.2), (2.27, 0.7, 1.5), (2.83, 0.5, 2.2), (3.9, 0.42, 3), (5.3, 0.3, 4.2), (6.7, 0.2, 6)]
BELL = [(1, 1, 1), (2.0, 0.55, 1.4), (3.01, 0.4, 1.9), (4.2, 0.28, 2.6), (5.43, 0.2, 3.4)]


def crowd(seconds):
    """Forty voices that shout, and hands that clap."""
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    out = np.zeros(n)
    for _ in range(46):
        start, long = rng.uniform(0, 0.4), rng.uniform(0.7, seconds - 0.5)
        f = rng.uniform(150, 420) * (1 + 0.16 * np.sin(np.pi * np.clip((t - start) / long, 0, 1)) + 0.012 * np.sin(2 * np.pi * rng.uniform(4, 7) * t + rng.uniform(0, 6)))
        phase = np.cumsum(f) / RATE
        saw = 2 * (phase % 1) - 1
        shape = np.clip((t - start) / 0.09, 0, 1) * np.clip((start + long - t) / 0.45, 0, 1)
        mouth = rng.uniform(0.85, 1.2)
        out += (band(saw, 620 * mouth, 980 * mouth) + 0.6 * band(saw, 1080 * mouth, 1500 * mouth) + 0.2 * band(saw, 2400 * mouth, 3100 * mouth)) * shape * rng.uniform(0.4, 1)
    air = band(noise(seconds), 700, 3800) * np.interp(t, [0, 0.25, seconds * 0.5, seconds], [0, 1, 0.7, 0])
    out = out / np.abs(out).max() + air * 0.22
    for _ in range(int(seconds * 34)):
        clap = die(band(noise(0.05), 900, 3000), 90)
        a = int(rng.uniform(0.15, seconds - 0.1) * RATE)
        out[a:a + len(clap)] += clap[:n - a] * rng.uniform(0.08, 0.3)
    return out * np.interp(t, [0, 0.1, seconds * 0.55, seconds], [0, 1, 0.8, 0])


def slide(start, end, seconds):
    f = glide(start, end, seconds, 0.8) * (1 + 0.012 * np.sin(2 * np.pi * 7 * clock(seconds)))
    f = f[:len(clock(seconds))]
    x = tone(f) + 0.18 * tone(f * 2) + 0.06 * tone(f * 3)
    return (x + 0.05 * band(noise(seconds), 1500, 5000)) * np.interp(np.linspace(0, 1, len(x)), [0, 0.05, 0.85, 1], [0, 1, 0.9, 0])


def boing():
    t = clock(0.7)
    f = 210 * (1 + 0.55 * np.exp(-t * 5) * np.sin(2 * np.pi * 15 * t)) * (1 + 0.6 * t)
    return die(tone(f) + 0.5 * tone(f * 2.01) + 0.25 * tone(f * 3.02), 5)


def splash():
    t = clock(1.3)
    body = band(noise(1.3), 350, 6500) * np.interp(t, [0, 0.03, 0.2, 1.3], [0, 1, 0.45, 0]) ** 1.3
    parts = [(body, 0, 1.0), (die(tone(glide(190, 55, 0.35)), 8), 0, 0.9)]
    for _ in range(26):
        f = rng.uniform(500, 1900)
        parts.append((die(tone(glide(f, f * 1.7, 0.05)), 60), rng.uniform(0.2, 1.1), rng.uniform(0.05, 0.22)))
    return add(*parts)


def horn():
    t = clock(1.9)
    x = sum(2 * ((f * t + p) % 1) - 1 for f, p in ((110, 0), (110.7, 0.3), (138.8, 0.5), (164.8, 0.1), (55, 0.2)))
    return below(x, 700) * np.interp(t, [0, 0.12, 1.5, 1.9], [0, 1, 0.9, 0])


def rickshaw_bell():
    parts = []
    for start in (0.0, 0.34):
        for i in range(5):
            parts.append((ring(2150 * (1.0 if i % 2 else 1.06), BELL[:4], 0.5, 15), start + i * 0.052, 1 - i * 0.08))
    return add(*parts)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        save("hit_light" + ("", "_2", "_3")[i], punch(0.25, 20 + i), 0.62)
        save("hit_heavy" + ("", "_2", "_3")[i], punch(1.0, 40 + i), 0.9)
    for i in range(2):
        save("block" + ("", "_2")[i], add((die(band(noise(0.09), 700, 3000), 55), 0, 1), (ring(560 + i * 70, CLANG[:4], 0.2, 26), 0, 0.5), (die(tone(glide(180, 90, 0.1)), 32), 0, 0.9)), 0.5)
        save("whoosh" + ("", "_2")[i], sweep_noise(0.2, 500 + i * 120, 1900 + i * 300, 700) * np.hanning(int(RATE * 0.2)), 0.26)
    t = clock(0.5)
    save("ball", die(np.sin(2 * np.pi * np.cumsum(glide(260, 980, 0.5, 0.7)) / RATE + 2.2 * np.sin(2 * np.pi * 61 * t)), 6) + 0.5 * die(sweep_noise(0.5, 900, 3000, 5200)[:len(t)], 7), 0.5)
    save("slam", np.tanh(2.2 * add((die(tone(glide(115, 30, 0.7, 0.4)), 6), 0, 1.3), (die(below(noise(0.5), 1400), 11), 0, 1.0),
                                  *[(die(band(noise(0.06), 500, 2600), 70), rng.uniform(0.08, 0.5), 0.35) for _ in range(12)])), 0.9)
    save("ko", np.tanh(1.9 * add((punch(1.0, 77), 0, 1.0), (die(tone(glide(150, 26, 1.3, 0.35)), 3.2), 0, 1.0), (ring(98, CLANG, 1.6, 2.6), 0.02, 0.5),
                                (die(band(noise(1.4), 300, 5000), 4.5), 0.02, 0.5))), 0.95)
    save("move", die(tone(660, 0.06) + 0.4 * tone(1980, 0.06), 62), 0.22)
    save("choose", add((die(tone(587, 0.2) + 0.35 * tone(2349, 0.2), 22), 0, 0.8), (die(tone(880, 0.3) + 0.35 * tone(3520, 0.3), 15), 0.07, 1)), 0.34)
    save("back", add((die(tone(587, 0.15) + 0.3 * tone(1174, 0.15), 28), 0, 1), (die(tone(392, 0.2) + 0.3 * tone(784, 0.2), 22), 0.06, 1)), 0.3)
    ding = ring(840, BELL, 1.1, 5) + 0.3 * die(band(noise(1.1), 2000, 7000), 90)
    save("bell", add((ding, 0, 1), (ding, 0.17, 0.9)), 0.55)
    save("land", add((die(below(noise(0.12), 700), 38), 0, 1), (die(tone(glide(110, 60, 0.1)), 36), 0, 0.8)), 0.34)
    save("fall", np.tanh(1.6 * add((die(below(noise(0.3), 1000), 17), 0, 1), (die(tone(glide(120, 42, 0.28)), 15), 0, 1.3), (die(below(noise(0.15), 1200), 30), 0.13, 0.5))), 0.68)
    save("gong", add((ring(82, CLANG, 3.0, 1.1), 0, 1), (ring(83.1, CLANG, 3.0, 1.2), 0, 0.8), (die(below(noise(0.2), 900), 24), 0, 0.5)), 0.75)
    save("cheer", crowd(2.8), 0.55)
    save("whistle", add((slide(1700, 2500, 0.24), 0, 0.8), (slide(1900, 2900, 0.3), 0.26, 1.0), (slide(2850, 1900, 0.25), 0.52, 0.9)), 0.36)
    save("boing", boing(), 0.6)
    save("slide_up", slide(420, 1900, 0.85), 0.4)
    save("slide_down", slide(1900, 330, 0.62), 0.4)
    save("splash", splash(), 0.8)
    save("plop", add((die(tone(glide(240, 1050, 0.09)), 26), 0, 1), (die(tone(glide(420, 1500, 0.06)), 45), 0.12, 0.5)), 0.6)
    save("horn", horn(), 0.6)
    save("rickshaw_bell", rickshaw_bell(), 0.42)
    save("clang", np.tanh(1.5 * add((ring(236, CLANG, 1.7, 3.4), 0, 1), (ring(241, CLANG, 1.7, 3.6), 0, 0.7), (die(band(noise(0.05), 800, 6000), 80), 0, 0.9), (die(tone(glide(140, 55, 0.2)), 18), 0, 1))), 0.85)
    save("pot_small", add((ring(410, CLANG[:5], 0.5, 12), 0, 1), (die(band(noise(0.03), 1000, 5000), 120), 0, 0.5)), 0.4)
    save("bat", np.tanh(2 * add((die(above(noise(0.012), 1500), 330), 0, 1.4), (die(tone(1120, 0.14), 42), 0, 1), (die(tone(1730, 0.1), 60), 0, 0.6), (die(tone(glide(420, 190, 0.2)), 24), 0, 1.0))), 0.92)
    save("ting", ring(3136, BELL[:3], 1.4, 3.6), 0.34)


if __name__ == "__main__":
    main()

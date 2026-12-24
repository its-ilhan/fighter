"""Plays the game's four pieces of music on made-up instruments and saves them as loops.

    pip install numpy scipy      (and ffmpeg, to save .ogg files)
    python tools/make_music.py [menu rooftop launch street]

The pieces are original. The tunes are written below as numbers: 1 is the home note of the
scale, 1' is one octave higher and 7, one lower. Every step is an eighth note, "-" holds a
note and "." is silence. To use other music, save it as game/audio/music/<name>.ogg.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

RATE = 44100
OUT = Path(__file__).parent.parent / "game" / "audio" / "music"
rng = np.random.default_rng(3)


def filtered(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=RATE, output="sos"), x)


# --- Instruments. Each gives one note: (frequency, seconds) -> sound --------------------

def pluck(f, long, bright=0.5, stay=0.996):
    """A plucked string, like a dotara: a burst of noise that goes round and round."""
    n = int(RATE * (long + 0.5))
    period = RATE / f - 0.5            # the softening below takes half a sample itself
    size = int(period)
    x = np.zeros(n)
    burst = rng.uniform(-1, 1, size)
    burst = np.convolve(np.concatenate([burst, burst]), [1 - bright * 0.5, bright * 0.5], "same")[:size]
    burst -= burst.mean()
    x[:size] = burst
    part = period - size
    a = np.zeros(size + 3)
    a[0] = 1
    # Between two samples, so that the note is in tune.
    for k, v in ((0, (1 - part) * 0.5), (1, 0.5), (2, part * 0.5)):
        a[size + k] -= v * stay
    y = lfilter([1], a, x)
    body = y + 0.5 * filtered(y, "band", [180, 420]) + 0.35 * filtered(y, "band", [900, 1900])
    return body * np.minimum(1, (n - np.arange(n)) / (RATE * 0.12)) * 0.75


def flute(f, long, before=None):
    """A bamboo flute: soft, with breath, and it slides from the note before."""
    n = int(RATE * (long + 0.08))
    t = np.arange(n) / RATE
    pitch = np.full(n, float(f))
    if before:
        pitch = f * (before / f) ** np.exp(-t / 0.035)
    shake = np.clip((t - 0.18) / 0.25, 0, 1) * 0.0075
    pitch = pitch * (1 + shake * np.sin(2 * np.pi * 5.3 * t))
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    x = np.sin(phase) + 0.30 * np.sin(2 * phase + 0.4) + 0.13 * np.sin(3 * phase) + 0.04 * np.sin(5 * phase)
    breath = filtered(rng.uniform(-1, 1, n), "band", [f * 0.9, min(f * 5, 9000)]) * (0.08 + 0.35 * np.exp(-t * 26))
    loud = np.interp(t, [0, 0.045, long * 0.5 + 0.05, long, long + 0.08], [0, 1, 0.86, 0.72, 0])
    return (x * (1 + 0.10 * np.sin(2 * np.pi * 5.3 * t)) + breath) * loud * 0.42


def reed(f, long, before=None):
    """A harmonium or a small reed horn."""
    n = int(RATE * (long + 0.06))
    t = np.arange(n) / RATE
    out = np.zeros(n)
    for k, v in ((1.0, 1), (1.004, 0.8), (2.0, 0.35)):
        p = f * k * t + rng.uniform()
        out += v * (2 * (p % 1) - 1)
    out = filtered(out, "low", min(f * 7, 6000)) + 0.4 * filtered(out, "band", [900, 2200])
    return out * np.interp(t, [0, 0.03, long, long + 0.06], [0, 1, 0.85, 0]) * 0.24


def bass(f, long, before=None):
    n = int(RATE * (long + 0.05))
    t = np.arange(n) / RATE
    saw = 2 * ((f * t) % 1) - 1
    x = np.sin(2 * np.pi * f * t) + 0.55 * filtered(saw, "low", 420) + 0.12 * np.sin(4 * np.pi * f * t)
    return np.tanh(x * 1.3) * np.interp(t, [0, 0.008, 0.12, long, long + 0.05], [0, 1, 0.8, 0.55, 0]) * 0.62


def pad(f, long, before=None):
    n = int(RATE * (long + 0.7))
    t = np.arange(n) / RATE
    out = sum(v * (2 * ((f * k * t + rng.uniform()) % 1) - 1) for k, v in ((1, 1), (1.006, 1), (0.995, 1), (0.5, 0.6)))
    return filtered(out, "low", 900) * np.interp(t, [0, 0.5, long, long + 0.7], [0, 1, 0.9, 0]) * 0.12


def lead(f, long, before=None):
    """A bright synth line for the fights."""
    n = int(RATE * (long + 0.05))
    t = np.arange(n) / RATE
    pitch = f * (1 + 0.006 * np.sin(2 * np.pi * 5.8 * t) * np.clip((t - 0.15) / 0.2, 0, 1))
    if before:
        pitch = pitch * (before / f) ** np.exp(-t / 0.018)
    phase = np.cumsum(pitch) / RATE
    x = np.sign(np.sin(2 * np.pi * phase) - 0.3) * 0.55 + (2 * ((phase * 1.005) % 1) - 1) * 0.6
    return filtered(x, "low", min(f * 9, 7500)) * np.interp(t, [0, 0.006, 0.1, long, long + 0.05], [0, 1, 0.75, 0.6, 0]) * 0.3


# --- Drums --------------------------------------------------------------------------------

def drum(start, end, long, speed, snap=0.0, low=800, high=3000):
    n = int(RATE * long)
    t = np.arange(n) / RATE
    f = end + (start - end) * np.exp(-t * 34)
    x = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * speed)
    if snap:
        x += snap * filtered(rng.uniform(-1, 1, n), "band", [low, high]) * np.exp(-t * 62)
    return x * np.minimum(1, t / 0.001)


def hiss(long, low, high, speed):
    n = int(RATE * long)
    t = np.arange(n) / RATE
    return filtered(rng.uniform(-1, 1, n), "band", [low, high]) * np.exp(-t * speed)


def clap():
    x = np.zeros(int(RATE * 0.3))
    for d in (0, 0.011, 0.023, 0.034):
        h = hiss(0.22, 900, 3400, 26 if d > 0.03 else 90)
        x[int(d * RATE):int(d * RATE) + len(h)] += h[:len(x) - int(d * RATE)]
    return x


def cymbals():
    n = int(RATE * 0.7)
    t = np.arange(n) / RATE
    return sum(v * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, v, d in ((3520, 0.5, 7), (5290, 0.6, 9), (7130, 0.4, 12), (8990, 0.3, 15)))


DRUMS = {
    "D": lambda: np.tanh(1.6 * drum(130, 62, 0.42, 9, 0.35)),            # dhol, the deep side
    "g": lambda: drum(85, 118, 0.26, 12),                                # deep, sliding up
    "T": lambda: drum(420, 330, 0.16, 26, 0.7, 1500, 6000) * 0.8,        # dhol, the high side
    "t": lambda: drum(400, 340, 0.10, 42, 0.5, 1800, 6500) * 0.38,
    "K": lambda: np.tanh(2.0 * drum(170, 46, 0.34, 11, 0.25, 1500, 5000)),
    "S": lambda: drum(240, 180, 0.2, 22, 1.3, 900, 7000) * 0.8,
    "C": lambda: clap() * 1.1,
    "h": lambda: hiss(0.08, 7000, 14000, 60) * 0.7,
    "H": lambda: hiss(0.3, 6500, 14000, 14) * 0.7,
    "x": lambda: hiss(0.09, 4500, 9500, 45) * np.hanning(int(RATE * 0.09)) * 1.1,
    "m": lambda: cymbals() * 0.35,
    "r": lambda: hiss(1.6, 500, 9000, 3) * 0.7,                          # crash
}


# --- Putting a piece together ----------------------------------------------------------------

class Song:
    def __init__(self, speed, bars, home, scale):
        self.step = 60 / speed / 2
        self.bars, self.home, self.scale = bars, home, scale
        self.long = bars * 8 * self.step
        self.n = int(round(self.long * RATE))
        self.tracks = []

    def pitch(self, word):
        degree = int(word[0])
        octave = word.count("'") - word.count(",")
        sharp = word.count("#") - word.count("b")
        return self.home * 2 ** (octave + (self.scale[degree - 1] + sharp) / 12)

    def play(self, instrument, tune, volume, side=0.0, octave=0, from_bar=0, legato=0.96, **more):
        """tune has bars with | between them. It starts at from_bar."""
        track = np.zeros(self.n)
        steps = [w for bar in tune.split("|") for w in bar.split()]
        before, i = None, 0
        while i < len(steps):
            word = steps[i]
            size = 1
            while i + size < len(steps) and steps[i + size] == "-":
                size += 1
            if word not in ".-":
                chord = [self.pitch(w) * 2 ** octave for w in word.split("+")]
                at = int((from_bar * 8 + i) * self.step * RATE)
                for f in chord:
                    slide = {"before": before} if instrument in (flute, lead) and before else {}
                    self._add(track, instrument(f, size * self.step * legato, **slide, **more), at)
                before = chord[0]
            else:
                before = None
            i += size
        self.tracks.append((track * volume, side))

    def beat(self, name, pattern, volume, side=0.0, from_bar=0, to_bar=None, swing=0.0):
        """pattern has 16 letters a bar: sixteenth notes. A capital X is loud, x is soft."""
        track = np.zeros(self.n)
        hits = [w for w in pattern.replace("|", "").replace(" ", "")]
        to_bar = self.bars if to_bar is None else to_bar
        for k in range((to_bar - from_bar) * 16):
            c = hits[k % len(hits)]
            if c == ".":
                continue
            at = int((from_bar * 16 + k + (swing if k % 2 else 0)) * self.step / 2 * RATE + rng.uniform(0, 0.004) * RATE)
            self._add(track, DRUMS[name]() * (1.0 if c == "X" else 0.5) * rng.uniform(0.88, 1.0), at)
        self.tracks.append((track * volume, side))

    def _add(self, track, x, at):
        """What rings on after the end comes back at the start, so the loop has no seam."""
        at %= self.n
        while len(x):
            piece = x[:self.n - at]
            track[at:at + len(piece)] += piece
            x, at = x[len(piece):], 0

    def mix(self, room=0.16):
        left, right = np.zeros(self.n), np.zeros(self.n)
        for x, side in self.tracks:
            angle = (side + 1) * np.pi / 4
            left += x * np.cos(angle)
            right += x * np.sin(angle)
        t = np.arange(int(RATE * 1.1)) / RATE
        out = []
        for x in (left, right):
            echo = filtered(rng.normal(0, 1, len(t)) * np.exp(-t * 5.2), "band", [250, 5200])
            echo /= np.sqrt((echo ** 2).sum())
            wet = fftconvolve(np.concatenate([x[-len(t):], x]), echo)[len(t):len(t) + self.n]
            out.append(filtered(x + wet * room, "high", 32))
        both = np.stack(out, axis=1)
        both /= np.percentile(np.abs(both), 99.7)
        both = np.tanh(both * 0.95)
        return both / np.abs(both).max() * 0.89


KAFI = [0, 2, 3, 5, 7, 9, 10]          # minor, with a bright sixth
BHAIRAVI = [0, 1, 3, 5, 7, 8, 10]      # dark
KHAMAJ = [0, 2, 4, 5, 7, 9, 10]        # happy
MINOR = [0, 2, 3, 5, 7, 8, 10]


def rooftop():
    """Sunset: a quick dotara, a flute and a dhol. 116 beats a minute."""
    s = Song(116, 32, 146.83, KAFI)
    line = "1 5 1' 5 3' 5 1' 5 | 1 5 1' 5 4' 5 3' 5 | 4, 1 4 1 6 1 4 1 | 5, 2 5 2 7 2 5 2 | " \
           "1 5 1' 5 3' 5 1' 5 | 7, 4 7 4 2' 4 7 4 | 6, 3 6 3 1' 3 6 3 | 5, 2 5 2 7 5 4 2"
    s.play(pluck, " | ".join([line] * 4), 0.85, -0.35, 1, bright=0.35)
    low = "1 - . 1 - . 1 - | 1 - . 1 - . 3 - | 4 - . 4 - . 4 - | 5 - . 5 - . 5 - | " \
          "1 - . 1 - . 1 - | 7, - . 7, - . 7, - | 6, - . 6, - . 6, - | 5, - . 5, - 5, 5, 7,"
    s.play(bass, " | ".join([low] * 4), 0.60, 0.0, -1)
    tune = "5 - - 4 3 - 4 - | 5 - - - . 1' 7 5 | 6 - - 5 4 - 3 - | 2 - - - - - . . | " \
           "5 - - 4 3 - 4 - | 5 - 7 - 1' - - - | 7 - 6 5 4 - 3 - | 1 - - - - - . ."
    high = "1' - - 2' 3' - 2' 1' | 7 - 1' - 5 - - - | 6 - - 7 1' - 7 6 | 5 - - - . 5 6 7 | " \
           "1' - - 2' 3' - 4' 3' | 2' - 1' 7 1' - - - | 6 - 7 6 5 - 4 3 | 1 - - - - - . ."
    s.play(flute, tune, 0.55, 0.15, 2, 4)
    s.play(flute, high, 0.58, 0.15, 2, 16)
    s.play(lead, tune, 0.30, 0.25, 1, 24)
    s.play(flute, tune, 0.34, -0.2, 2, 24)
    answer = ". . . . . . . . | . . . . 5 7 1' 7 | . . . . . . . . | . . . . 2' 1' 7 5 | . . . . . . . . | . . . . 1' 7 5 4 | . . . . . . . . | . . 5 5 6 7 1' 2'"
    s.play(pluck, " | ".join([answer] * 2), 0.5, 0.45, 2, 8, bright=0.2)
    s.beat("D", "X.....X...X.....", 0.58, -0.05)
    s.beat("g", "..........x...x.", 0.55, 0.05, 4)
    s.beat("T", "....X.......X..x", 0.55, 0.2, 2)
    s.beat("t", "..x...xx..x...x.", 0.60, 0.25)
    s.beat("x", "x.x.X.x.x.x.X.x.", 0.30, -0.4, 4)
    s.beat("C", "....X.......X...", 0.34, 0.1, 16, 32)
    s.beat("m", "X.......x.......", 0.30, 0.5, 8)
    s.beat("r", "X" + "." * 127, 0.28, 0.0, 0)
    return s


def launch():
    """Night on the river: slow chords, a boat song on the flute, and a deep pulse. 100."""
    s = Song(100, 28, 110.0, MINOR)
    chords = ["1+3+5", "6,+1+3", "4,+6,+1", "5,+7,+2"]
    s.play(pad, " | ".join(f"{c} - - - - - - -" for c in chords * 7), 0.52, -0.15, 1)
    low = "1 . 1 1 . 1 . 1 | 6, . 6, 6, . 6, . 6, | 4, . 4, 4, . 4, . 4, | 5, . 5, 5, . 5, 7, 5,"
    s.play(bass, " | ".join([low] * 7), 0.66, 0.0, -1, legato=0.7)
    drops = "1' . 5 . 3' . 5 . | 1' . 6 . 3' . 1' . | 1' . 6 . 4' . 1' . | 7 . 5 . 2' . 7 5"
    s.play(pluck, " | ".join([drops] * 7), 0.75, 0.45, 1, bright=0.6)
    boat = "5 - - - 4 3 4 - | 3 - 1 - - - . . | 4 - - 5 6 - 5 4 | 5 - - - - - . . | " \
           "1' - - 7 1' 2' 1' - | 6 - 5 - 3 - - - | 4 - 5 4 3 - 2 - | 1 - - - - - . ."
    s.play(flute, boat, 0.62, 0.1, 2, 4)
    more = "3' - - 2' 1' - 2' - | 1' - 7 6 - - . . | 6 - 7 1' - - 7 6 | 5 - - - . 5 6 7 | " \
           "1' - 2' 3' - 2' 1' - | 6 - 1' - - - 6 - | 4 - 3 4 5 - 7, 2 | 1 - - - - - . ."
    s.play(flute, more, 0.62, 0.1, 2, 12)
    s.play(lead, boat, 0.34, -0.1, 1, 20)
    s.play(reed, boat, 0.30, 0.3, 1, 20)
    s.beat("K", "X..x..X...x.....", 0.62, 0)
    s.beat("S", "....X.......X...", 0.42, 0.05, 4)
    s.beat("t", "..x..x....x..x.x", 0.60, -0.3, 0)
    s.beat("h", "x.xxx.xxx.xxx.xx", 0.32, 0.35, 8)
    s.beat("g", "X.........x.....", 0.55, -0.1, 12)
    s.beat("m", "X...............", 0.30, 0.45)
    s.beat("r", "X" + "." * 255, 0.30, 0, 4)
    return s


def street():
    """Noon in the crowd: a wedding band in a hurry. 138 beats a minute."""
    s = Song(138, 40, 130.81, KHAMAJ)
    low = "1 . 1 5, 1 . 5, . | 1 . 1 5, 1 . 2 3 | 4 . 4 1 4 . 1 . | 4 . 4 1 5 . 5, . | " \
          "1 . 1 5, 1 . 5, . | 7b, . 7b, 4, 7b, . 4, . | 4 . 4 1 5 . 5 2 | 1 . 5, . 1 . . ."
    low = low.replace("7b", "7")
    s.play(bass, " | ".join([low] * 5), 0.62, 0, -1, legato=0.75)
    chop = ". 3+5+1' . 3+5+1' . 3+5+1' . 3+5+1'"
    four = ". 4+6+1' . 4+6+1' . 4+6+1' . 4+6+1'"
    five = ". 4+6+1' . 4+6+1' . 5+7+2' . 5+7+2'"
    seven = ". 4+7+2' . 4+7+2' . 4+7+2' . 4+7+2'"
    chords = " | ".join([chop, chop, four, five, chop, seven, five, chop])
    s.play(reed, " | ".join([chords] * 5), 0.50, -0.4, 1, legato=0.45)
    tune = "5 5 6 5 3 - 5 - | 1' - 7 6 5 - - . | 4 4 5 4 2 - 4 - | 6 - 5 4 5 - - . | " \
           "5 5 6 5 3 - 5 - | 1' - 2' 1' 7 - 6 - | 4 5 6 7 5 4 3 2 | 1 - 1 - 1 - . ."
    s.play(reed, tune, 1.1, 0.15, 2, 8)
    s.play(reed, tune, 0.95, 0.15, 2, 32)
    s.play(lead, tune, 0.30, -0.15, 1, 32)
    second = "3' - 2' 1' 2' - 1' 7 | 1' - 5 - 5 6 7 1' | 2' - 1' 7 1' - 7 6 | 5 - - - . 5 6 7 | " \
             "3' - 2' 1' 2' - 1' 7 | 1' - 4' - 3' 2' 1' 7 | 6 7 1' 2' 7 - 5 - | 1' - 1' - 1' - . ."
    s.play(lead, second, 0.52, 0.1, 1, 16)
    s.play(flute, second, 0.40, 0.35, 2, 16)
    run = "1 3 5 3 1' 5 3 5 | 1 3 5 3 1' 5 3 5 | 4 6 1' 6 4' 1' 6 1' | 4 6 1' 6 5 7 2' 7 | " \
          "1 3 5 3 1' 5 3 5 | 7, 2 4 2 7 4 2 4 | 4 6 1' 6 5 7 2' 7 | 1' 5 3 5 1 . . ."
    s.play(pluck, " | ".join([run] * 3), 0.8, 0.45, 1, 0, bright=0.2)
    s.play(pluck, " | ".join([run] * 2), 0.8, 0.45, 1, 24, bright=0.2)
    s.beat("D", "X..X..X...X.X...", 0.52, -0.1)
    s.beat("T", "....X..x....X..x", 0.62, 0.2)
    s.beat("t", "x.xx.xx.x.xx.xxx", 0.62, 0.3)
    s.beat("K", "X.......X.......", 0.55, 0, 8)
    s.beat("C", "....X.......X.X.", 0.42, -0.2, 8)
    s.beat("x", "x.x.x.x.x.x.x.x.", 0.30, -0.45, 0)
    s.beat("m", "X...x...X...x...", 0.32, 0.5, 8)
    s.beat("r", "X" + "." * 127, 0.28, 0)
    return s


def menu():
    """Before the fight: relaxed, but ready. 92 beats a minute."""
    s = Song(92, 24, 146.83, KAFI)
    line = "1 . 5 1' . 5 3' . | 1 . 5 1' . 5 2' 1' | 6, . 3 6 . 3 1' . | 7, . 4 7 . 4 2' ."
    s.play(pluck, " | ".join([line] * 6), 0.66, -0.3, 1, bright=0.45)
    s.play(pad, " | ".join(f"{c} - - - - - - -" for c in ["1+3+5", "1+3+5", "6,+1+3", "7,+2+4"] * 6), 0.62, 0.1, 1)
    low = "1 - . 1 . . 1 5, | 1 - . 1 . . 5, 7, | 6, - . 6, . . 6, 3, | 7, - . 7, . . 7, 2"
    s.play(bass, " | ".join([low] * 6), 0.60, 0, -1)
    tune = "5 - - - 4 - 3 4 | 5 - - 7 5 - - . | 6 - - 5 3 - 1 - | 2 - - - - - . . | " \
           "5 - - - 4 - 3 4 | 5 - 7 - 1' - - - | 1' - 7 6 5 - 3 - | 4 - 3 2 1 - - ."
    s.play(flute, tune, 0.52, 0.15, 2, 8)
    s.play(flute, tune, 0.44, 0.15, 2, 16)
    s.play(reed, tune, 0.22, -0.2, 1, 16)
    s.beat("K", "X......x..X.....", 0.62, 0, 4)
    s.beat("t", "..x.x..x..x.x.x.", 0.62, 0.25)
    s.beat("T", "....X.......X...", 0.38, 0.1, 4)
    s.beat("x", "x.x.x.x.x.x.x.x.", 0.26, -0.4, 8)
    s.beat("g", "X.........x.....", 0.42, -0.1)
    s.beat("m", "X...............", 0.24, 0.5)
    return s


def main(names):
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        both = globals()[name]().mix()
        raw = (np.clip(both, -1, 1) * 32767).astype("<i2").tobytes()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "libvorbis", "-q:a", "3.5", str(OUT / f"{name}.ogg")],
                       input=raw, check=True)
        print(name, f"{len(both) / RATE:.1f} seconds")


if __name__ == "__main__":
    main(sys.argv[1:] or ["menu", "rooftop", "launch", "street"])

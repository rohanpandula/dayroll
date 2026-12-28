"""Render a local arrangement of the original Dayroll theme on the delivery frame grid."""

import argparse
from delivery import RATES
from pathlib import Path
import hashlib
import numpy as np
from scipy.io import wavfile
from scipy import signal
import subprocess as sp
from functools import lru_cache

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("output", type=Path)
ap.add_argument("--fps", choices=RATES, default="23.976")
ap.add_argument("--bars", type=int, default=30, help="4/4 bars, including the cadence")
ap.add_argument(
    "--fpb", type=int, default=None, choices=range(12, 24), help="frames per beat"
)
ap.add_argument("--lead", type=int, default=5, help="frames to the first bass note")
ap.add_argument(
    "--accents", type=int, nargs="*", default=[], help="zero-based beat numbers"
)
args = ap.parse_args()
if not 4 <= args.bars <= 56 or args.lead < 2 or args.lead > 48:
    ap.error("Use 4–56 bars and a lead of 2–48 frames")
if args.output.exists():
    ap.error("Choose a new WAV filename")
p = Path(
    "/Library/Application Support/Logic/EXS Factory Samples/01 Acoustic Pianos/Steinway Piano_consolidated.caf"
)
if not p.is_file():
    raise SystemExit(
        "Missing the Logic Steinway library. Use an available local instrument or your own score."
    )
with p.open("rb") as f:
    h = hashlib.sha256()
    for data in iter(lambda: f.read(1048576), b""):
        h.update(data)
if h.hexdigest() != "8815a180e04d867911fd8009cd5d8313880f1fc8311986ade135d559ddd570a2":
    raise SystemExit("Different piano sample layout. Use another local instrument.")
pf = np.memmap(p, dtype=">i2", mode="r", offset=4096).reshape(-1, 2)
s = 48000
fps = RATES[args.fps]
fpb, lead = args.fpb or round(fps * 60 / 103), args.lead
T = 1 / float(fps)
frames = lead + 4 * args.bars * fpb
N = round(frames * s / fps)
rng = np.random.default_rng(17)
keys = np.zeros((N, 2))
bow = keys.copy()


def filt(a, f, kind="lowpass", order=2):
    return signal.sosfilt(
        signal.butter(order, f, fs=s, btype=kind, output="sos"), a, axis=0
    )


def rate(x, r):
    nd = np.arange(0, len(x) - 2, r)
    if x.ndim == 1:
        x = np.column_stack((x, x))
    ax = np.arange(len(x))
    return np.column_stack([np.interp(nd, ax, c) for c in x.T])


def put(bus, t, x, db, pan=0):
    k = round(t * s)
    x = x[: N - k]
    if x.ndim == 1:
        x = x[:, None]
    bus[k : k + len(x)] += x * np.sqrt([1 - pan, 1 + pan]) * 10 ** (db / 20)


notes = {
    36: (46298, 346),
    39: (46644, 346),
    42: (46990, 346),
    45: (47336, 346),
    48: (47682, 346),
    51: (48028, 346),
    54: (48374, 260),
    57: (48634, 260),
    60: (48894, 260),
    63: (49154, 260),
    66: (49414, 260),
    69: (49674, 260),
    72: (49934, 260),
    75: (50194, 218),
    78: (50412, 218),
}


def strike(t, m, v=0, ped=2.7):
    ref = min(notes, key=lambda a: abs(m - a))
    a, b = notes[ref]
    x = pf[a * 512 : (a + b - 1) * 512].astype(float) / 32768.0
    x = rate(x, 44100 / s * 2 ** ((m - ref - 0.055) / 12))
    u = np.arange(len(x)) / s
    x = filt(filt(x, 38, "highpass"), max(710, 750 + 30 * (m - 46)), "lowpass", 2)
    x = filt(x, 3100)
    x = x / (np.std(x[: s // 2]) + 0.00001)
    x *= (
        (1 - np.exp(-u / 0.018)) ** 1.55
        * np.minimum(1, np.maximum(0, (u[-1] - u) / 0.45)) ** 1.6
        * np.exp(-np.maximum(0, u - ped) / 0.25)
    )[:, None]
    put(keys, t, x, -26 + v, (m - 56) * 0.012)


@lru_cache(None)
def pluck(m):
    base = {
        28: "1E1X01",
        33: "2A1X03",
        36: "1C2X06",
        41: "2F2X03",
        45: "2A2X02",
        50: "1D3X03",
    }
    k = min(base, key=lambda i: abs(i - m))
    p = (
        "/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files/Upright Jazz Bass/KBLONS"
        + base[k]
    )
    if not Path(p).is_file():
        raise SystemExit(
            "Missing the GarageBand Upright Jazz Bass library. Use an available local instrument or your own score."
        )
    b = np.frombuffer(
        sp.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                p,
                "-ac",
                "1",
                "-ar",
                "48000",
                "-f",
                "f32le",
                "-",
            ]
        ),
        np.float32,
    ).astype(float)
    b = b[max(0, np.argmax(abs(b) > abs(b).max() * 0.09) - 300) :]
    b = rate(b[: s * 3], 2 ** ((m - k - 0.08) / 12))
    b = filt(filt(b, 34, "highpass"), 1800)
    return b / (b[: s // 3].std() + 0.00001)


def bass(t, m, d, v):
    x = pluck(m)[: int(d * s)].copy()
    u = np.arange(len(x)) / s
    x *= np.clip(np.minimum(u / 0.007, (u[-1] - u) / 0.135), 0, 1)[:, None]
    put(bow, t, x, -22 + v, -0.06)


# Player Three theme, Bb major. Vary the piano phrasing and cadence to each sequence.
chords = [
    (34, 41, 53, 57, 62),
    (38, 41, 53, 57, 60),
    (39, 46, 55, 58, 62),
    (41, 36, 55, 57, 63),
    (38, 45, 53, 57, 60),
    (43, 38, 53, 58, 62),
    (36, 43, 51, 55, 62),
    (41, 36, 51, 57, 60),
    (34, 41, 50, 57, 60),
    (31, 38, 53, 58, 62),
    (36, 43, 51, 55, 62),
    (41, 36, 51, 57, 60),
    (34, 41, 53, 57, 62),
]
intro = [chords[k] for k in (0, 1, 2, 5, 6, 7)]
chords = [chords[k] for k in [0, 1, 2, 3, 4, 5, 6, 7, 8, 2, 4, 10, 11, 12]]
theme = [
    [(1, 65), (1.63, 67), (2.54, 69)],
    [(0.13, 72), (1.54, 69), (3, 65)],
    [(0.12, 62), (2, 67), (3.6, 70)],
    [(0.1, 72), (1.64, 69), (3, 65)],
    [(0.6, 62), (2, 65), (3, 69)],
    [(0.7, 67), (2, 62)],
    [(0.02, 63), (1.65, 67), (2.54, 70)],
    [(0.06, 69), (2.15, 65)],
    [(0.02, 62), (1.6, 65), (2, 69)],
    [(0.1, 70), (1.63, 67), (3, 65)],
    [(0.16, 62), (2, 65), (3.58, 69)],
    [(0.05, 70), (1.6, 72), (2.18, 75)],
    [(0, 72), (1.63, 69), (3.02, 65)],
    [(0, 62), (0.35, 65), (0.69, 70)],
]
# Six bars of prelude. Leave space around the title, then come back in on the family wide.
chords = intro + chords
theme = [
    [(1, 65), (1.63, 67), (2.54, 69)],
    [(0.13, 72), (2, 69)],
    [(0.06, 67), (1.64, 65), (3.1, 62)],
    [(0.08, 62), (1.65, 65), (2.5, 67)],
    [(0.48, 63), (2, 70)],
    [(0, 69), (2.05, 65)],
] + theme
# Extend the Bb piano theme over the handoff, the upward glance, and the lift.
chords[8:8] = [
    (39, 46, 55, 58, 62),
    (38, 45, 53, 57, 60),
    (36, 43, 51, 55, 62),
    (41, 36, 51, 57, 60),
    (34, 41, 50, 57, 60),
    (38, 45, 53, 57, 60),
    (39, 46, 55, 58, 62),
    (43, 38, 53, 58, 62),
    (36, 43, 51, 55, 62),
    (41, 36, 51, 57, 60),
]
theme[8:8] = [
    [(0.08, 67), (1.61, 65), (3, 62)],
    [(0.65, 60), (2.02, 65), (3.63, 69)],
    [(0.12, 67), (1.62, 63), (2.96, 60)],
    [(0.61, 65), (1.58, 67), (2, 69), (3.58, 72)],
    [(0.12, 74), (2.57, 72)],
    [(0.48, 69), (1.64, 65), (3.56, 62)],
    [(0.04, 67), (1, 70), (1.65, 72), (2.08, 75)],
    [(0.13, 74), (2.05, 70), (3.61, 67)],
    [(0.56, 63), (1.04, 65), (2.63, 67)],
    [(0.07, 69), (1.59, 65), (3, 62)],
]

# Preserve the final ii–V–I. Trim or develop the middle for different footage lengths.
nbar = args.bars - 1
middle = args.bars - 3
order = ([*range(27)] + [*range(8, 26)] * 2)[:middle] + [27, 28, 29]
chords = [chords[i] for i in order]
theme = [theme[i] for i in order]
cuts = set(args.accents)
B = fpb * T


def at(b):
    return lead * T + b * B


for j, (lo, dom, a, b, c) in enumerate(chords):
    t = at(j * 4)
    bass(
        t - 0.012,
        lo,
        1.95 * B if j == nbar else B * 1.98,
        -1.8 if 4 * j in cuts else -2.6,
    )
    if j != nbar:
        bass(at(4 * j + 2) - 0.012, dom, 1.54 * B, -2.2 if 4 * j + 2 in cuts else -4.2)
    if j < nbar and j not in (9, 15, 21) and (j % 2 or j in [3, nbar - 1]):
        bass(t + 3.31 * B, chords[j + 1][0] + 1, 0.63 * B, -6)
    if j == nbar:
        pulses = [0.03]
    elif j in [4, 5]:
        pulses = [0.04]
    elif j in [4, 8, 12, 15, 18, 21]:
        pulses = [0.58]
    else:
        pulses = [0.52, 2.95] if j % 2 == 0 else [0.04, 2.57]
    for p in pulses:
        for k, m in enumerate([a, b, c]):
            strike(t + p * B + k * 0.022, m, -5 - k, 2.55 if j == nbar else 0.67)
    for p, m in theme[j]:
        strike(
            t + p * B - 0.026,
            m,
            -1.5 + rng.uniform(-1.4, 0.75),
            2.54 if j == nbar else 1.06,
        )
# Carry a quieter answer into the last beat, including at slower tempi.
bass(at(4 * nbar + 2), lo, 1.94 * B, -5.4)
for delay, note, velocity in [
    (2.04, 53, -7),
    (2.12, 58, -7),
    (2.20, 62, -6),
    (2.55, 70, -4),
]:
    strike(at(4 * nbar + delay), note, velocity, 2 * B)
music = keys + bow
for c in range(2):
    u = np.arange(int(s * 4)) / s
    ir = (
        filt(rng.normal(size=len(u)), [130, 4600], "bandpass")
        * np.clip((u - 0.028) * 44, 0, 1)
        * np.exp(-u * 1.91)
    )
    ir /= np.linalg.norm(ir)
    room = signal.fftconvolve(keys.mean(1) + 0.56 * bow.mean(1), ir)[:N]
    music[:, c] += 0.47 * room * keys.std() / room.std()

fade = round(s * min(0.48, 0.8 * B))
music[-fade:] *= np.cos(np.linspace(0, np.pi / 2, fade))[:, None] ** 2
music *= min(0.118 / music.std(), 0.90 / abs(music).max())
with args.output.open("xb") as f:
    wavfile.write(f, s, (music * 32767).astype(np.int16))
print(f"{frames} frames, {frames * T:.3f}s, {60 / B:.2f} BPM, {N} samples/channel")

"""Apply measured moving notches and level automation to one 48 kHz PCM16 stem."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

RATE = 48000
WINDOW = 6144
HOP = 384


def points(rows, width, duration):
    keys = np.asarray(rows, dtype=float)
    if (
        keys.ndim != 2
        or keys.shape[1] != width
        or len(keys) < 2
        or not np.isfinite(keys).all()
        or not (np.diff(keys[:, 0]) > 0).all()
        or keys[0, 0] < 0
        or keys[-1, 0] > duration + 0.5 / RATE
    ):
        raise ValueError(
            f"Expected increasing in-range times and {width} numbers per point"
        )
    return keys.T


def gain(times, levels, seconds):
    """Smoothly interpolate dB. Hold the first and last levels outside the keys."""
    u = np.interp(seconds, times, np.arange(len(times)))
    i = np.minimum(u.astype(int), len(times) - 2)
    frac = u - i
    eased = frac**2 * (3 - 2 * frac)
    return 10 ** ((levels[i] + (levels[i + 1] - levels[i]) * eased) / 20)


def notch(x, curve):
    """Process only the marked interval and include window handles for reconstruction."""
    times, hz, depth = points(curve["keys"], 3, len(x) / RATE)
    width = curve.get("width_hz", 12)
    if (
        not 3 <= width <= 100
        or np.any((hz < 20) | (hz > RATE / 2))
        or np.any((depth < 0) | (depth > 48))
        or depth[0]
        or depth[-1]
    ):
        raise ValueError(
            "Check the notch width, frequency and depth. Start and end at 0 dB."
        )
    start = max(0, round(times[0] * RATE) - WINDOW)
    stop = min(len(x), round(times[-1] * RATE) + WINDOW)
    if stop - start < WINDOW:
        raise ValueError("Stem is too short for the analysis window")
    opts = dict(fs=RATE, nperseg=WINDOW, noverlap=WINDOW - HOP)
    for channel in x.T:
        f, t, z = signal.stft(channel[start:stop], **opts)
        t += start / RATE
        # Work only on the part of the spectrum near the measured line.
        band = (f >= hz.min() - 5 * width) & (f <= hz.max() + 5 * width)
        distance = (f[band, None] - np.interp(t, times, hz)) / width
        reduction = np.exp(-0.5 * distance**2) * np.interp(t, times, depth)
        z[band] *= 10 ** (-reduction / 20)
        y = signal.istft(z, **opts)[1]
        channel[start:stop] = y[: stop - start]


def process(samples, plan):
    if (
        not isinstance(plan, dict)
        or set(plan) - {"notches", "gain_db"}
        or not any(plan.values())
    ):
        raise ValueError("Supply notches or gain_db in the mix plan")
    if samples.dtype != np.int16 or samples.ndim not in (1, 2) or not len(samples):
        raise ValueError("Use a nonempty 16-bit PCM WAV")
    x = samples.astype(float).reshape(len(samples), -1)
    for curve in plan.get("notches", []):
        notch(x, curve)
    if "gain_db" in plan:
        times, db = points(plan["gain_db"], 2, len(x) / RATE)
        if np.any((db < -100) | (db > 12)):
            raise ValueError("Use level changes between -100 and +12 dB")
        for start in range(0, len(x), RATE):
            part = x[start : start + RATE]
            part *= gain(times, db, (start + np.arange(len(part))) / RATE)[:, None]
    x = np.rint(x)
    if not np.isfinite(x).all() or x.min() < -32768 or x.max() > 32767:
        raise ValueError("Processing would clip. Lower the gain or adjust the source.")
    return x.reshape(samples.shape).astype(np.int16)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("stem", "plan", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if (
        args.output.suffix.lower() != ".wav"
        or args.output.exists()
        or args.output.is_symlink()
    ):
        parser.error("Choose a fresh WAV output path")
    sr, samples = wavfile.read(args.stem)
    if sr != RATE:
        parser.error("Use a 48 kHz stem")
    result = process(samples, json.loads(args.plan.read_text()))
    with args.output.open("xb") as f:
        wavfile.write(f, sr, result)
    print(f"Wrote {len(result)} samples per channel, {len(result) / RATE:.3f}s")


if __name__ == "__main__":
    main()

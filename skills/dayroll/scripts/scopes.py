"""Compare Rec. 709 frames locally on a luma waveform, RGB parade and vectorscope."""

import argparse
import json
from pathlib import Path
import subprocess as sp

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from delivery import probe


def sample(path, at):
    """Take a 10-bit legal-range SDR sample. The analysis copy is 960 x 540."""
    if not np.isfinite(at) or at < 0:
        raise ValueError("Use nonnegative timestamps in seconds")
    buf = sp.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-ss",
            f"{at:.6f}",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-vf",
            "scale=960:540:flags=area+accurate_rnd:out_color_matrix=bt709:out_range=tv,format=yuv444p10le",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    if len(buf) != 960 * 540 * 6:
        raise ValueError(f"No decoded frame at {at}s")
    return np.frombuffer(buf, dtype="<u2").reshape(3, 540, 960).astype(np.float32)


def signals(frame):
    y = (frame[0] - 64.0) / 876.0
    cb, cr = (frame[1:] - 512.0) / 896.0
    rgb = np.stack(
        (y + 1.5748 * cr, y - 0.187324 * cb - 0.468124 * cr, y + 1.8556 * cb), axis=-1
    )
    return y, cb, cr, rgb


def measure(frame, region=None):
    y, cb, cr, rgb = signals(frame)
    result = {
        "ire_p01_p50_p99": np.round(np.percentile(y * 100, [1, 50, 99]), 2).tolist(),
        "percent_at_or_beyond_limits": [
            round(float(np.mean(y <= 0) * 100), 4),
            round(float(np.mean(y >= 1) * 100), 4),
        ],
    }
    if region is not None:
        x0, y0, x1, y1 = region
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError("Supply normalized left, top, right, bottom coordinates")
        h, w = y.shape
        roi = np.s_[
            int(y0 * h) : int(np.ceil(y1 * h)), int(x0 * w) : int(np.ceil(x1 * w))
        ]
        result["sample"] = {
            "bounds": list(region),
            "ire": round(float(np.median(y[roi]) * 100), 2),
            "cb": float(np.median(cb[roi])),
            "cr": float(np.median(cr[roi])),
            "rgb_percent": np.round(np.median(rgb[roi], axis=(0, 1)) * 100, 1).tolist(),
        }
    return result


def density(x, y, w, h, tint):
    ix = np.clip((x * w).astype(int), 0, w - 1)
    iy = np.clip(((1 - y) * h).astype(int), 0, h - 1)
    bins = np.bincount((iy * w + ix).ravel(), minlength=w * h).reshape(h, w)
    return np.clip(
        np.log1p(bins)[:, :, None] * np.array(tint) + [11, 15, 20], 0, 255
    ).astype("uint8")


def row(frame, metrics, label):
    y, cb, cr, rgb = signals(frame)
    x = np.arange(y.shape[1])[None, :] / y.shape[1]
    wave = density(x, y, 321, 180, [30, 36, 39])
    parade = np.hstack(
        [
            density(x, c, 107, 180, tint)
            for c, tint in zip(
                rgb.transpose(2, 0, 1), [(33, 9, 9), (9, 33, 12), (11, 15, 36)]
            )
        ]
    )
    for chart in (wave, parade):
        for v in [0, 45, 90, 135, 179]:
            chart[v] = np.maximum(chart[v], [55, 65, 75])
    vec = Image.fromarray(density(0.5 + cb, 0.5 + cr, 180, 180, [21, 24, 26]))
    pen = ImageDraw.Draw(vec, "RGBA")
    for r in (22, 45, 67, 89):
        pen.ellipse((90 - r, 90 - r, 90 + r, 90 + r), outline=(200, 210, 220, 72))
    pen.line((0, 90, 179, 90), fill=(160, 180, 200, 90))
    pen.line((90, 0, 90, 179), fill=(160, 180, 200, 90))
    for R, G, B in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1)]:
        Y = 0.2126 * R + 0.7152 * G + 0.0722 * B
        i = 90 + 135 * (B - Y) / 1.8556
        j = 90 - 135 * (R - Y) / 1.5748
        pen.rectangle(
            (i - 3, j - 3, i + 3, j + 3),
            outline=(R * 180 + 65, G * 180 + 65, B * 180 + 65),
        )
    view = Image.fromarray(np.clip(rgb * 255 + 0.5, 0, 255).astype("uint8")).resize(
        (320, 180), Image.Resampling.LANCZOS
    )
    if "sample" in metrics:
        s = metrics["sample"]
        i, j = 90 + 180 * s["cb"], 90 - 180 * s["cr"]
        pen.ellipse((i - 5, j - 5, i + 5, j + 5), outline="#ffbb55", width=2)
        x0, y0, x1, y1 = s["bounds"]
        ImageDraw.Draw(view).rectangle(
            (320 * x0, 180 * y0, 320 * x1, 180 * y1), outline="#ffbb55"
        )
        label += f"    {s['ire']:.1f} IRE"
    out = Image.new("RGB", (1232, 236), "#14191f")
    pen = ImageDraw.Draw(out)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 17)
    except OSError:
        font = ImageFont.load_default()
    for i, title, image in [
        (16, label, view),
        (358, "Waveform   /   0 to 100 IRE", Image.fromarray(wave)),
        (698, "RGB parade", Image.fromarray(parade)),
        (1036, "Vectorscope", vec),
    ]:
        pen.text((i, 10), title, font=font, fill="#e9e5db")
        out.paste(image, (i, 40))
    return out


def report(video, output, times, region=None, before=None, prior=None):
    if not times or (prior is not None and (not before or len(prior) != len(times))):
        raise ValueError("Supply one comparison timestamp per current frame")
    for path in [video] + ([before] if before else []):
        info = probe(path)["video"]
        if (
            info.get("color_transfer") in ("smpte2084", "arib-std-b67")
            or info.get("color_space") not in (None, "bt709", "unknown")
            or info.get("color_primaries") not in (None, "bt709", "unknown")
        ):
            raise ValueError("Supply an SDR Rec. 709 conversion first")
        if info.get("color_space") != "bt709":
            print(
                "Untagged matrix. Assuming SDR Rec. 709. Confirm the source before interpreting."
            )
    output.mkdir(parents=True, exist_ok=False)
    results = []
    panels = []
    for idx, t in enumerate(times):
        pairs = [("Current", video, t)]
        if before:
            pairs.insert(0, ("Before", before, (prior or times)[idx]))
        for label, file, at in pairs:
            frame = sample(file, at)
            values = measure(frame, region)
            results.append(dict(version=label, seconds=at, **values))
            panels.append(row(frame, values, f"{label}    {at:.3f}s"))
        if len(panels) >= 6 or idx == len(times) - 1:
            page = Image.new("RGB", (1232, len(panels) * 236))
            for n, panel in enumerate(panels):
                page.paste(panel, (0, n * 236))
            page.save(output / f"scopes-{(len(results) - 1) // 6 + 1:02d}.png")
            panels.clear()
    (output / "measurements.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"Measured {len(results)} frames in {output}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument(
        "output", type=Path, help="Fresh directory for private charts and measurements"
    )
    ap.add_argument(
        "--times",
        nargs="+",
        type=float,
        required=True,
        help="Seconds in the current cut",
    )
    ap.add_argument("--before", type=Path)
    ap.add_argument("--before-times", nargs="+", type=float)
    ap.add_argument(
        "--region", nargs=4, type=float, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM")
    )
    a = ap.parse_args()
    report(a.video, a.output, a.times, a.region, a.before, a.before_times)


if __name__ == "__main__":
    main()

"""Render the Dayroll ivory title as a transparent QuickTime layer from tracked contours."""

import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile

from delivery import Format

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
FONTS = Path("/System/Library/Fonts/Supplemental")


def lettering(cfg):
    wipe = cfg["wipe"]
    cx, cy = wipe.get("center", [960, 561])
    size = wipe.get("size", 119)
    if not 65 <= size <= 150 or not cfg["title"].strip():
        raise ValueError("Check title and size for phone legibility")
    scale = 3
    image = Image.new("RGBA", (W * scale, H * scale))
    pen = ImageDraw.Draw(image)

    def line(text, face, index, px, y, ink, space=0):
        font = ImageFont.truetype(
            str(FONTS / (face + ".ttc")), round(px * scale), index=index
        )
        x0, y0, x1, y1 = font.getbbox(text)
        width = x1 - x0 + space * scale * (len(text) - 1)
        if (
            width / scale / 2 + abs(cx - W / 2) > W * 0.45
            or (y1 - y0) / scale / 2 + abs(y - H / 2) > H * 0.45
        ):
            raise ValueError(
                "Title outside safe area. Shorten, resize or reposition it."
            )
        x = cx * scale - x0 - width / 2
        top = y * scale - (y0 + y1) / 2
        if space:
            for i, ch in enumerate(text):
                dx = (
                    font.getlength(text[: i + 1])
                    - font.getlength(ch)
                    + space * scale * i
                )
                pen.text((x + dx, top), ch, font=font, fill=ink, stroke_width=1)
        else:
            pen.text((x, top), text, font=font, fill=ink, stroke_width=1)
        return (y0 + top) / scale, (y1 + top) / scale

    _, bottom = line(cfg["title"], "Baskerville", 2, size, cy, "#fff5df")
    date = cfg.get("date", "").strip().upper()
    divider = H
    if date:
        top, _ = line(
            date, "GillSans", 0, 33, max(cy + 75, bottom + 36), "#ffe5b5", 5.5
        )
        divider = round((top + bottom) / 2)
    return image.resize((W, H), Image.Resampling.LANCZOS), divider


def contours(wipe, bbox, fps=24):
    """Interpolate per-row leading edges. Never reveal erased letters on a backward step."""
    keys = np.asarray(wipe["keys"], float)
    rows = np.asarray(wipe["rows"], float)
    left, top, right, bottom = bbox
    if (
        rows.ndim != 1
        or len(rows) < 2
        or not np.isfinite(rows).all()
        or np.any(np.diff(rows) <= 0)
        or rows[0] < 0
        or rows[-1] >= H
        or rows[0] > top
        or rows[-1] < bottom
    ):
        raise ValueError(f"Sorted rows must span the ink at y={top} to {bottom}")
    if (
        keys.ndim != 2
        or keys.shape[1] != len(rows) + 1
        or len(keys) < 2
        or not np.isfinite(keys).all()
        or keys[0, 0] != 0
        or np.any(np.diff(keys[:, 0]) <= 0)
        or np.any(keys[:, 0] % 1)
        or keys[-1, 0] > 24000
    ):
        raise ValueError("Use increasing integer frames from zero and one x per row")
    sign = 1 if keys[-1, 1] > keys[0, 1] else -1
    start, finish = (left, right) if sign > 0 else (right, left)
    if np.any((keys[0, 1:] - start) * sign > -5) or np.any(
        (keys[-1, 1:] - finish) * sign < 5
    ):
        raise ValueError(
            f"Need a full crossing of x={left} to {right}, with clear margins"
        )
    if np.any(np.diff(keys[:, 1:] * sign, axis=0) < -16):
        raise ValueError("Recheck tracking or choose a cleaner crossing")
    frames = np.arange(int(keys[-1, 0]) + 1)
    coords = np.stack([np.interp(frames, keys[:, 0], c) for c in keys[:, 1:].T], axis=1)
    edges = np.maximum.accumulate(coords * sign, axis=0) * sign
    touched = np.flatnonzero(((edges - start) * sign >= -3).any(axis=1))
    if touched[0] < round(1.5 * fps):
        raise ValueError("Give the title more reading time before contact")
    print(
        f"Title bounds {bbox}, first contact near frame {touched[0]}, {len(edges)} layer frames"
    )
    return sign, rows, edges


def ease(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def frames(cfg, limit):
    art, divider = lettering(cfg)
    ink = art.getchannel("A")
    bbox = ink.point(lambda p: 255 if p > 15 else 0).getbbox()
    if bbox is None:
        raise ValueError("No visible lettering")
    wipe = cfg["wipe"]
    fps = float(Format.plan(cfg).rate)
    sign, rows, edges = contours(wipe, bbox, fps)
    if len(edges) > limit:
        raise ValueError("Wipe exceeds available shot length or runs into a transition")
    cx, cy = wipe.get("center", [960, 561])
    y0, y1 = max(0, bbox[1] - 270), min(H, bbox[3] + 270)
    yy, xx = np.ogrid[y0:y1, :W]
    xx = xx.astype("float32")
    alpha = np.asarray(ink, dtype="float32")[y0:y1] / 255
    rgb = np.asarray(art, dtype="float32")[y0:y1, :, :3]

    def blur(radius):
        return (
            np.asarray(ink.filter(ImageFilter.GaussianBlur(radius)), dtype="float32")[
                y0:y1
            ]
            / 255
        )

    shade = 0.275 * np.exp(-(((yy - cy) / 182) ** 2) - ((xx - cx) / 850) ** 4)
    shadow = (
        1
        - (1 - 0.72 * np.roll(blur(4), 3, axis=0)) * (1 - 0.85 * blur(19)) * (1 - shade)
    ).astype("float32")
    dark = np.array([26, 23, 17], dtype="float32")
    out = np.zeros((H, W, 4), dtype="uint8")
    for n, edge in enumerate(edges):
        dx = sign * (xx - np.interp(yy, rows, edge).astype("float32"))
        fades = np.where(
            yy >= divider, ease((n * 24 / fps - 10) / 15), ease(n * 24 / fps / 16)
        ).astype("float32")
        fg = alpha * np.clip((dx + 2) / 5, 0, 1) * fades
        # Let only the soft shading fade away at the far end of the crossing.
        bg = (
            shadow
            * ease((dx + 75) / 265)
            * (1 - fg)
            * float(
                ease(n * 24 / fps / 15) * ease((len(edges) - 1 - n) * 24 / fps / 10)
            )
        )
        opacity = fg + bg
        rgba = out[y0:y1]
        rgba[:, :, 3] = np.clip(opacity * 255 + 0.5, 0, 255).astype("uint8")
        rgba[:, :, :3] = dark
        y, x = np.nonzero(fg > 0.0001)
        rgba[y, x, :3] = np.minimum(
            255, dark + (rgb[y, x] - dark) * (fg[y, x] / opacity[y, x])[:, None] + 0.5
        )
        rgba[rgba[:, :, 3] == 0] = 0
        yield out.tobytes()


def render(cfg, path):
    """Return the zero-based shot index, local start frame, and rendered frame count."""
    fmt = Format.plan(cfg)
    wipe = cfg["wipe"]
    shot = wipe.get("shot", 1)
    offset = wipe.get("offset", 0)
    shots = cfg["shots"]
    if (
        cfg.get("title_frames", 0)
        or type(shot) is not int
        or not 1 <= shot <= len(shots)
    ):
        raise ValueError("Use a valid one-based shot and omit the separate card")
    j = shot - 1
    incoming = shots[j - 1].get("dissolve", 0) if j else 0
    outgoing = shots[j].get("dissolve", 0) if j + 1 < len(shots) else 0
    if type(offset) is not int or offset < (incoming + 1) // 2:
        raise ValueError("Start the layer on a clean frame after the incoming dissolve")
    limit = shots[j]["frames"] - offset - (outgoing + 1) // 2
    path = Path(path)
    if path.suffix.lower() != ".mov" or path.exists() or path.is_symlink():
        raise ValueError("Choose a fresh .mov path")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        movie = Path(temp) / "title.mov"
        stream = frames(cfg, limit)
        first = next(stream)
        cmd = [
            "ffmpeg",
            "-n",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            "1920x1080",
            "-r",
            str(fmt.rate),
            "-i",
            "-",
            "-an",
            "-vf",
            f"scale={fmt.width}:{fmt.height}:flags=lanczos",
            "-c:v",
            "qtrle",
            "-pix_fmt",
            "argb",
            "-video_track_timescale",
            str(fmt.rate.numerator),
            str(movie),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as p:
            p.stdin.write(first)
            n = 1
            for raw in stream:
                p.stdin.write(raw)
                n += 1
            p.stdin.close()
            if p.wait():
                raise RuntimeError("FFmpeg title encoding failed")
        path.hardlink_to(movie)
    return j, offset, n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("layer", type=Path)
    args = parser.parse_args()
    j, offset, n = render(json.loads(args.plan.read_text()), args.layer)
    print(f"Place layer on shot {j + 1}, offset {offset} frames, duration {n} frames")

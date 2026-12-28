"""Compose a still background for an editable Drift closing title."""

from pathlib import Path
import subprocess as sp
import tempfile

from delivery import probe


def layout(card):
    # The editor marks the subject in the oriented photograph. Keep the full frame.
    subject = float(card["subject_x"])
    if not 0 <= subject <= 1:
        raise ValueError("subject_x is a fraction of the oriented image width")
    return "left" if subject >= 0.5 else "right"


def render(card, fmt, target):
    side = layout(card)
    path = Path(card["path"]).expanduser().resolve(strict=True)
    count = card.get("frames", round(6 * fmt.rate))
    if type(count) is not int or count * fmt.step < 2:
        raise ValueError("Use at least two seconds for the closing photo")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    w, h = fmt.width, fmt.height
    anchor = "ow-iw" if side == "left" else "0"
    x = "X/W" if side == "left" else "(W-1-X)/W"
    # Work in 4:4:4 so all three planes see identical gradient coordinates.
    fade = f"clip(({x}-0.18)/0.40,0,1)"
    background = "0x20150f"
    graph = (
        f"[0:v:0]scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2:out_range=tv:out_color_matrix=bt709,format=yuv444p10le,"
        f"setsar=1,pad={w}:{h}:{anchor}:(oh-ih)/2:color={background}[im];"
        f"color={background}:s={w}x{h}:r=25:d=0.04,format=yuv444p10le[bg];"
        f"[bg][im]blend=all_expr='st(0,{fade});A+(B-A)*ld(0)*ld(0)*(3-2*ld(0))':shortest=1,"
        f"format=yuv422p10le,loop=loop={count - 1}:size=1:start=0,"
        f"settb=expr={fmt.rate.denominator}/{fmt.rate.numerator},setpts=N[v]"
    )
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        mov = Path(work) / "still.mov"
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-i",
                str(path),
                "-filter_complex",
                graph,
                "-map",
                "[v]",
                "-map_metadata",
                "-1",
                "-frames:v",
                str(count),
                "-r",
                str(fmt.rate),
                "-c:v",
                "prores_ks",
                "-profile:v",
                "2",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-colorspace",
                "bt709",
                "-color_range",
                "tv",
                str(mov),
            ],
            check=True,
        )
        info = probe(mov)["video"]
        if (
            int(info["nb_frames"]) != count
            or abs(float(info["duration"]) - count * fmt.step) > 0.002
        ):
            raise RuntimeError("Unexpected still duration")
        target.hardlink_to(mov)
    return {"path": str(target), "in": 0, "frames": count, "finished": True}

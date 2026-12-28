"""Shared picture clock, Drift export and checks for both delivery sizes."""

from dataclasses import dataclass
from fractions import Fraction
import json
import subprocess as sp
import time

RATES = {
    "23.976": Fraction(24000, 1001),
    "24": Fraction(24),
    "25": Fraction(25),
    "29.97": Fraction(30000, 1001),
    "30": Fraction(30),
}


@dataclass(frozen=True)
class Format:
    height: int = 1080
    fps: str = "23.976"

    def __post_init__(self):
        if self.height not in (1080, 2160) or self.fps not in RATES:
            raise ValueError("Use 1080 or 2160 and one of " + ", ".join(RATES))

    @property
    def rate(self):
        return RATES[self.fps]

    @property
    def width(self):
        return self.height * 16 // 9

    @property
    def step(self):
        return 1 / float(self.rate)

    @property
    def codec(self):
        return "hevc" if self.height == 2160 else "h264"

    @classmethod
    def plan(cls, cfg):
        preset = cfg.get("preset", "sunshine")
        if preset not in ("sunshine", "keepsake"):
            raise ValueError("Choose the sunshine or keepsake preset")
        keep = preset == "keepsake"
        rate = str(cfg.get("fps", "30" if keep else "23.976"))
        for key, value in RATES.items():
            if rate == str(value):
                rate = key
        return cls(cfg.get("height", 2160 if keep else 1080), rate)


def export(op, path, fmt=Format()):
    uhd = fmt.height == 2160
    op(
        "export_video",
        path=str(path),
        video="h265_videotoolbox" if uhd else "h264_videotoolbox",
        audio="aac",
        audio_bitrate=320,
        rate="bitrate",
        bitrate=78000 if uhd else 17000,
        scale="source",
        fps=fmt.fps,
        work_area=False,
        audio_only=False,
        gif=False,
    )
    until = time.monotonic() + 1800
    while time.monotonic() < until:
        time.sleep(1)
        state = op("export_status")
        if not state.get("busy"):
            if state.get("progress", 0) < 0.999 or not path.is_file():
                raise RuntimeError(state)
            return
    raise TimeoutError("Drift export exceeded 30 minutes")


def probe(path, *opts):
    data = sp.check_output(
        ["ffprobe", "-v", "error", *opts, "-show_streams", "-of", "json", str(path)]
    )
    return {s["codec_type"]: s for s in json.loads(data)["streams"]}


def validate(path, frames, fmt, audio=False):
    streams = probe(path)
    video = streams["video"]
    ideal = float(frames / fmt.rate)
    if (
        (video["width"], video["height"]) != (fmt.width, fmt.height)
        or video["codec_name"] != fmt.codec
        or int(video["nb_frames"]) != frames
        or Fraction(video["avg_frame_rate"]) != fmt.rate
        or abs(float(video["duration"]) - ideal) > 0.002
        or abs(float(video["start_time"])) > 0.001
    ):
        raise RuntimeError(
            f"Unexpected video size, codec, duration, origin or frame rate in {path}"
        )
    if audio or "audio" in streams:
        a = streams.get("audio")
        if (
            not a
            or a["codec_name"] != "aac"
            or abs(float(a["duration"]) - ideal) > fmt.step
            or abs(float(a["start_time"])) > 0.002
        ):
            raise RuntimeError(f"Missing or misaligned AAC in {path}")
    data = sp.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_packets",
            "-show_entries",
            "packet=pts,flags",
            "-of",
            "json",
            str(path),
        ]
    )
    packets = json.loads(data)["packets"]
    ticks = Fraction(video["time_base"]) * fmt.rate
    if (
        len(packets) != frames
        or any("D" in p["flags"] for p in packets)
        or any(
            abs(pts * ticks - i) > ticks / 2
            for i, pts in enumerate(sorted(p["pts"] for p in packets))
        )
    ):
        raise RuntimeError(
            f"Discarded frame or discontinuous video timestamps in {path}"
        )
    print(f"Verified {frames} frames, {ideal:.3f}s at {fmt.rate} fps in {path}")


def finish(raw, video, frames, fmt=Format(), audio=False):
    """Remux with a zero video origin. Preserve the original AAC edit list."""
    old = probe(raw)
    v = old["video"]
    ideal = float(frames / fmt.rate)
    if int(v["nb_frames"]) != frames or (v["width"], v["height"]) != (
        fmt.width,
        fmt.height,
    ):
        raise RuntimeError(f"Unexpected source render, inspect {raw}")
    fix = abs(float(v["duration"]) - ideal + fmt.step) < 0.002
    cmd = ["ffmpeg", "-nostdin", "-n", "-v", "error"]
    if fix:
        origin = probe(raw, "-ignore_editlist", "1")["video"]["start_time"]
        cmd += [
            "-itsoffset",
            str(-float(origin)),
            "-ignore_editlist",
            "1",
            "-i",
            str(raw),
            "-i",
            str(raw),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0?",
        ]
    else:
        cmd += ["-i", str(raw), "-map", "0:v:0", "-map", "0:a:0?"]
    if fmt.codec == "hevc":
        cmd += ["-tag:v", "hvc1"]
    sp.run(cmd + ["-c", "copy", "-movflags", "+faststart", str(video)], check=True)
    validate(video, frames, fmt, audio or "audio" in old)
    print(f"Edit-list correction: {fix}")


def sharing(master, path, frames, fmt):
    """Derive the H.264 copy from the approved master, retaining its AAC."""
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-n",
            "-i",
            str(master),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            "scale=1920:1080:flags=lanczos,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-maxrate",
            "14500k",
            "-bufsize",
            "18500k",
            "-r",
            str(fmt.rate),
            "-fps_mode",
            "cfr",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(path),
        ],
        check=True,
    )
    validate(path, frames, Format(1080, fmt.fps), "audio" in probe(master))

"""Build a fresh edit from a human-selected shot list using local Drift on macOS."""

from contextlib import contextmanager
from pathlib import Path
import argparse
import json
import os
import subprocess as sp
import time

T = 1001 / 24000
DRIFT = "/Applications/Drift.app/Contents/MacOS/Drift"


@contextmanager
def session():
    """Yield a callable for the running Drift build. Close only the process we started."""
    p = sp.Popen(
        [os.getenv("DRIFT_BIN", DRIFT), "--headless", "--mcp-stdio"],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        text=True,
    )
    counter = 0

    def rpc(method, params, reply=True):
        nonlocal counter
        counter += 1
        message = dict(jsonrpc="2.0", method=method, params=params)
        if reply:
            message["id"] = counter
        p.stdin.write(json.dumps(message, allow_nan=False) + "\n")
        p.stdin.flush()
        if not reply:
            return
        for line in p.stdout:
            if not line.startswith("{"):
                continue
            response = json.loads(line)
            if response.get("id") != counter:
                continue
            if "error" in response:
                raise RuntimeError(response["error"])
            return response["result"]
        raise RuntimeError("Drift stopped before responding")

    def op(tool, **args):
        if tool == "tools/list":
            return rpc(tool, {})["tools"]
        res = rpc("tools/call", dict(name=tool, arguments=args))
        text = res["content"][0]["text"]
        if res.get("isError"):
            raise RuntimeError(text[:800])
        value = json.loads(text)
        if isinstance(value, dict) and value.get("ok") is False:
            raise RuntimeError((tool, value))
        return value

    try:
        rpc(
            "initialize",
            dict(
                protocolVersion="2025-03-26",
                capabilities={},
                clientInfo=dict(name="DayFilm", version="1"),
            ),
        )
        rpc("notifications/initialized", {}, False)
        yield op
    finally:
        p.terminate()
        try:
            p.wait(timeout=5)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()


def card(op, title, date, start, dur):
    for text, font, size, color, y, space, offset in [
        (
            title,
            "Baskerville",
            min(123, round(2440 / max(1, len(title)))),
            "#FFF1D9",
            492,
            -1,
            0,
        ),
        (date.upper(), "Gill Sans", 35, "#E8C190", 641, 6, 0.34),
    ]:
        if not text.strip():
            continue
        op("add_track", type="text")
        c = op("add_text", at=start + offset, text=text)
        if abs(c["start"] - start - offset) > T:
            raise RuntimeError("Title snapped off cue")
        cid = c["id"]
        op("set_duration", clip=cid, duration=dur - offset)
        op(
            "set_text",
            clip=cid,
            style=dict(
                fontFamily=font,
                pixelSize=size,
                fontWeight=400,
                align="center",
                italic=offset == 0,
                color=color,
                letterSpacing=space,
                outlineEnabled=False,
                shadowEnabled=False,
                boxEnabled=False,
                wordWrap=False,
            ),
        )
        op("set_transform", clip=cid, positionX=960, positionY=y)
        op("set_fade", **{"clip": cid, "in": 0.72, "out": 0.63})


def build(op, cfg, layer_path=None):
    shots = cfg["shots"]
    audio = cfg.get("audio", [])
    wipe = "wipe" in cfg
    gap = cfg.get("title_frames", 0 if wipe else 84)
    if wipe and (gap or layer_path is None):
        raise ValueError("A wipe requires its own .mov path and no separate card")
    after = cfg.get("after", 2)
    if not shots or (gap and not 0 < after < len(shots)):
        raise ValueError("Check title placement")
    paths = list(
        dict.fromkeys(str(Path(x["path"]).resolve(strict=True)) for x in shots + audio)
    )
    if len({Path(x).name.casefold() for x in paths}) != len(paths):
        raise ValueError("Use unique local media basenames for this adapter")
    op("set_project_setup", width=1920, height=1080, fps=24)
    op("set_background", color="#ff151511")
    op("set_metadata", title=cfg["title"], description=cfg.get("date", ""))
    media = op("import_media", paths=paths, previews=False)["assets"]
    ids = {x["name"]: x["id"] for x in media}

    def asset(x):
        return ids[Path(x["path"]).resolve().name]

    edl = []
    starts = []
    frame = 0
    for j, x in enumerate(shots):
        if gap and j == after:
            title_at = frame * T
            frame += gap
        starts.append(frame * T)
        speed = x.get("speed", 1)
        if not (
            0 < speed <= 1
            and type(x["frames"]) is int
            and x["frames"] > 0
            and x["in"] >= 0
        ):
            raise ValueError("Check speed, in point and output frame count")
        edl.append(
            dict(
                asset=asset(x),
                start=x["in"],
                end=x["in"] + x["frames"] * T * speed - 0.000075,
            )
        )
        frame += x["frames"]
    clips = op("assemble", edl=edl, declick=0)["clips"]
    if len(clips) != len(shots):
        raise RuntimeError("Unexpected assembly count")
    for a in audio:
        c = op("place_clip", asset=asset(a), at=a.get("at", 0), new_track=True)
        op("set_volume", clip=c["id"], value=a.get("volume", 0.79))
    actions = []

    def add(tool, **args):
        actions.append(dict(tool=tool, args=args))

    for j in reversed(range(len(shots))):
        cid = clips[j]["id"]
        if j:
            add("move_clip", clip=cid, at=starts[j] - 0.00006)
        speed = shots[j].get("speed", 1)
        if speed != 1:
            add("set_clip_speed", clip=cid, speed=speed)
    for j, x in enumerate(shots):
        cid = clips[j]["id"]
        add("set_volume", clip=cid, value=x.get("volume", 0))
        if "transform" in x:
            add("set_transform", clip=cid, **x["transform"])
        if x.get("keys"):
            keys = {
                k: [[starts[j] + f * T, v] for f, v in pairs]
                for k, pairs in x["keys"].items()
            }
            add(
                "set_keyframes",
                clip=cid,
                keys=keys,
                interpolation="linear",
                replace=True,
            )
        fades = {}
        if gap and j == after:
            fades["in"] = 0.46
        if gap and j == after - 1:
            fades["out"] = 0.5
        if j == len(shots) - 1:
            fades["out"] = min(0.92, x["frames"] * T * 0.45)
        if fades:
            add("set_fade", clip=cid, **fades)
        fx = [
            (
                "color.grade",
                dict(
                    {"highlights": -0.2, "whites": -0.04, "shadows": 0.055},
                    **x.get("grade", {}),
                ),
            )
        ]
        stock = x.get("stock", cfg.get("stock"))
        if stock is not None:
            fx.append(
                (
                    "user.rp_film_stocks",
                    dict(stock=stock, strength=x.get("strength", 0.38)),
                )
            )
        fx.append(
            (
                "film_grain",
                dict(
                    amount=x.get("grain", 0.084),
                    size=1.12,
                    softness=0.36,
                    colored=0.075,
                    lumaResponse=0.68,
                ),
            )
        )
        for i, (effect, params) in enumerate(fx):
            add("add_effect", clip=cid, effect=effect)
            for key, value in params.items():
                add("set_effect_param", clip=cid, index=i, key=key, value=value)
    result = op("apply", ops=actions)
    if "ignored" in str(result):
        raise RuntimeError(str(result)[:600])
    for j, x in enumerate(shots[:-1]):
        n = x.get("dissolve", 0)
        if n and not (gap and j == after - 1):
            op(
                "add_transition",
                clip=clips[j]["id"],
                kind="crossfade",
                duration=T * n,
                linked_audio=False,
            )
    if gap:
        card(op, cfg["title"], cfg.get("date", ""), title_at, gap * T)
    state = op("inspect", clips=True, detail=True)
    video = next(t["items"] for t in state["tracks"] if t["type"] == "video")
    if len(video) != len(shots) or abs(state["dur"] - frame * T) > T:
        raise RuntimeError("Unexpected duration. Check source bounds and stem lengths.")
    for j, x in enumerate(video):
        if (
            abs(x["start"] - starts[j]) > T / 2
            or abs(x["duration"] - shots[j]["frames"] * T) > T / 2
        ):
            raise RuntimeError(f"Timeline drift at shot {j + 1}")
    if wipe:
        from title_wipe import render

        if layer_path.name.casefold() in {Path(p).name.casefold() for p in paths}:
            raise ValueError("Use a unique title layer name")
        j, offset, count = render(cfg, layer_path)
        ref = op("import_media", paths=[str(layer_path)], previews=False)["assets"][0]
        at = starts[j] + offset * T
        placed = op("place_clip", asset=ref["id"], at=at, new_track=True)
        if abs(placed["start"] - at) > T / 2 or abs(placed["dur"] - count * T) > T / 2:
            raise RuntimeError("Check the wipe's placement and frame rate")
        state = op("inspect", clips=True)
        video_tracks = [t["items"] for t in state["tracks"] if t["type"] == "video"]
        if (
            len(video_tracks) < 2
            or video_tracks[0][0]["name"] != layer_path.name
            or abs(state["dur"] - frame * T) > T
        ):
            raise RuntimeError("Check layer and base track order and duration")
    check = op("validate_project")
    if check.get("n") or check.get("problems"):
        raise RuntimeError(check)
    return frame


def export(op, path):
    op(
        "export_video",
        path=str(path),
        video="h264_videotoolbox",
        audio="aac",
        audio_bitrate=320,
        rate="bitrate",
        bitrate=17000,
        scale="source",
        fps="23.976",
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


def finish(raw, video, frames):
    """Check Drift's one-frame MP4 edit-list quirk before remuxing. Never modify the raw render."""

    def probe(path):
        result = json.loads(
            sp.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
            )
        )
        return {q["codec_type"]: q for q in result["streams"]}

    old = probe(raw)
    v = old["video"]
    ideal = frames * T
    if int(v["nb_frames"]) != frames or (v["width"], v["height"]) != (1920, 1080):
        raise RuntimeError(f"Unexpected source render, inspect {raw}")
    fix = (
        abs(float(v["duration"]) - ideal + T) < 0.002
        and v["avg_frame_rate"] != "24000/1001"
    )
    cmd = ["ffmpeg", "-n", "-v", "error"]
    if fix:
        cmd += [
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
    sp.run(cmd + ["-c", "copy", "-movflags", "+faststart", str(video)], check=True)
    new = probe(video)
    v = new["video"]
    if (
        int(v["nb_frames"]) != frames
        or abs(float(v["duration"]) - ideal) > 0.002
        or v["avg_frame_rate"] != "24000/1001"
    ):
        raise RuntimeError(
            f"Unexpected encoded duration or rate in {video}. Inspect {raw}"
        )
    if "audio" in old and abs(float(new["audio"]["duration"]) - ideal) > T:
        raise RuntimeError("Check audio alignment")
    print(f"Verified {frames} frames, {ideal:.3f}s. Edit-list correction: {fix}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("plan", "project", "video"):
        ap.add_argument(k, type=Path)
    args = ap.parse_args()
    project, video = args.project.absolute(), args.video.absolute()
    if project.suffix != ".drift" or video.suffix != ".mp4":
        ap.error("Use .drift and .mp4 paths")
    raw = video.with_name(video.stem + ".raw.mp4")
    for f in [project, video, raw]:
        if f.exists() or f.is_symlink():
            ap.error(f"Choose a new path for {f}")
        f.parent.mkdir(parents=True, exist_ok=True)
    with session() as op:
        frames = build(
            op,
            json.loads(args.plan.read_text()),
            project.with_name(project.stem + " - Title.mov"),
        )
        op("save_project", path=str(project))
        print(
            f"Planned {frames} frames at 24000/1001. Check encoded timing.", flush=True
        )
        export(op, raw)
    finish(raw, video, frames)


if __name__ == "__main__":
    main()

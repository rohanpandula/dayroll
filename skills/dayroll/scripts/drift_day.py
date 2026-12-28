"""Build or revise a film from a local Dayroll plan in Drift on macOS."""

from contextlib import contextmanager
from pathlib import Path
import argparse
import json
import os
import subprocess as sp
from delivery import Format, export, finish, sharing
import photo
from editorial import check_ranges, default_opening, expand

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
                clientInfo=dict(name="Dayroll", version="2"),
            ),
        )
        rpc("notifications/initialized", {}, False)
        yield op
    finally:
        # The child can flush and exit on EOF. Never terminate another editor.
        try:
            p.stdin.close()
        except BrokenPipeError:
            pass
        try:
            p.wait(timeout=2)
        except sp.TimeoutExpired:
            p.terminate()
            try:
                p.wait(timeout=5)
            except sp.TimeoutExpired:
                p.kill()
                p.wait()
        finally:
            p.stdout.close()


def card(op, title, date, start, dur, fmt, side="center"):
    if dur < 1.5:
        raise ValueError("Allow at least 1.5 seconds to read a title")
    scale = fmt.height / 1080
    center = {"left": 480, "right": 1440, "center": 960}[side]
    span = 2440 if side == "center" else 1200
    T = fmt.step
    for text, font, size, color, y, space, offset in [
        (
            title,
            "Baskerville",
            min(123, round(span / max(1, len(title)))),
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
                pixelSize=round(size * scale),
                fontWeight=400,
                align="center",
                italic=offset == 0,
                color=color,
                letterSpacing=space * scale,
                outlineEnabled=False,
                shadowEnabled=True,
                shadowColor="#231911",
                shadowOffsetX=0,
                shadowOffsetY=round(2 * scale),
                shadowBlur=round(6 * scale),
                shadowOpacity=0.8,
                boxEnabled=False,
                wordWrap=False,
            ),
        )
        op("set_transform", clip=cid, positionX=center * scale, positionY=y * scale)
        op("set_fade", **{"clip": cid, "in": 0.72, "out": 0.63})


def build(op, cfg, layer_path=None):
    fmt = Format.plan(cfg)
    T = fmt.step
    shots = list(cfg["shots"])
    end = cfg.get("end_card")
    if not shots:
        raise ValueError("Choose at least one shot")
    check_ranges(cfg, fmt)
    opening = cfg.get("opening")
    if (cfg.get("preset") == "keepsake" or len(shots) == 1) and not any(
        k in cfg for k in ("opening", "wipe", "title_frames")
    ):
        opening = default_opening(shots[0], fmt)
    audio = cfg.get("audio", [])
    wipe = "wipe" in cfg
    gap = cfg.get("title_frames", 0 if wipe or opening else round(3.5 * fmt.rate))
    if type(gap) is not int or gap < 0 or (opening and (wipe or gap)):
        raise ValueError("Choose one opening treatment")
    if opening:
        offset = opening.get("offset", 0)
        length = opening["frames"]
        if (
            type(offset) is not int
            or type(length) is not int
            or offset < 0
            or length * T < 1.5
            or offset + length
            > shots[0]["frames"] - (shots[0].get("dissolve", 0) + 1) // 2
        ):
            raise ValueError("Fit the opening title inside the clean part of shot one")
    if wipe and (gap or layer_path is None):
        raise ValueError("A wipe requires its own .mov path and no separate card")
    after = cfg.get("after", min(2, len(cfg["shots"]) - 1))
    if gap and (type(after) is not int or not 0 < after < len(shots)):
        raise ValueError("Check title placement")
    if end:
        if layer_path is None:
            raise ValueError("The still needs a stable project media path")
        shots.append(
            photo.render(
                end, fmt, layer_path.with_name(layer_path.stem + " - Photo.mov")
            )
        )
    paths = list(
        dict.fromkeys(
            str(Path(x["path"]).expanduser().resolve(strict=True))
            for x in shots + audio
        )
    )
    if len({Path(x).name.casefold() for x in paths}) != len(paths):
        raise ValueError("Use unique local media basenames for this adapter")
    op("set_project_setup", width=fmt.width, height=fmt.height, fps=round(fmt.rate))
    op("set_snap", enabled=False)
    op("set_background", color="#ff151511")
    op("set_metadata", title=cfg["title"], description=cfg.get("date", ""))
    media = op("import_media", paths=paths, previews=False)["assets"]
    ids = {x["name"]: x["id"] for x in media}

    def asset(x):
        return ids[Path(x["path"]).expanduser().resolve().name]

    edl = []
    starts = []
    frame = 0
    for j, x in enumerate(shots):
        if gap and j == after:
            title_at = frame * T
            frame += gap
        starts.append(frame * T)
        speed = x.get("speed", 1)
        edl.append(
            dict(
                asset=asset(x),
                start=x["in"],
                end=x["in"] + x["frames"] * T * speed - 0.000075,
            )
        )
        frame += x["frames"]
    # Drift coalesces overlapping ranges in a single assembly call, even when
    # the overlap is shorter than one frame on a fractional timebase.
    clips = []
    for entry, start in zip(edl, starts):
        clips.extend(op("assemble", edl=[entry], at=start, declick=0, track=0)["clips"])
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
        if x.get("finished"):
            continue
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
        card(op, cfg["title"], cfg.get("date", ""), title_at, gap * T, fmt)
    elif opening:
        card(
            op,
            cfg["title"],
            cfg.get("date", ""),
            offset * T,
            length * T,
            fmt,
            opening.get("side", "center"),
        )
    if end:
        card(
            op,
            end.get("title", cfg["title"]),
            end.get("date", cfg.get("date", "")),
            starts[-1],
            shots[-1]["frames"] * T,
            fmt,
            photo.layout(end),
        )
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


def check_project(op):
    for tool in ("validate_project", "list_missing_media"):
        result = op(tool)
        if result.get("n") or result.get("problems") or result.get("missing"):
            raise RuntimeError(result)
    return op("inspect", clips=True, detail=True)


def compare(old, new, changes=None):
    """Require all properties except the requested source substitutions to survive."""
    import copy

    expected = copy.deepcopy(old["tracks"])
    for track in expected:
        for item in track["items"]:
            if changes and item.get("assetId") in changes:
                item["path"] = changes[item["assetId"]]
    if expected != new["tracks"] or any(
        old.get(k) != new.get(k)
        for k in ("bookmarks", "w", "h", "dur", "fps", "background")
    ):
        raise RuntimeError(
            "The revision changed timing, track settings or other approved content"
        )


def revise(op, cfg, fmt):
    supported = {"revise", "replacements", "height", "fps", "preset", "share"}
    if set(cfg) - supported or not cfg.get("replacements"):
        raise ValueError(
            "Use replacements for locked revisions or shots for a new assembly"
        )
    op("load_project", path=str(Path(cfg["revise"]).expanduser().resolve(strict=True)))
    old = check_project(op)
    if (old["w"], old["h"], old["fps"]) != (fmt.width, fmt.height, round(fmt.rate)):
        raise ValueError(
            "Match the original project height and fps in the revision plan"
        )
    changes = {}
    for name, path in cfg["replacements"].items():
        matches = [v for v in old["assets"] if v["name"] == name or v["id"] == name]
        if len(matches) != 1 or matches[0]["id"] in changes:
            raise ValueError(f"Choose a unique original asset name or id for {name}")
        item = matches[0]
        replacement = str(Path(path).expanduser().resolve(strict=True))
        if not any(
            c.get("assetId") == item["id"] for t in old["tracks"] for c in t["items"]
        ):
            raise ValueError("Replacement must be used on the timeline")
        result = op("replace_asset", asset=item["id"], path=replacement)["assets"][0]
        if result["kind"] != item["kind"] or abs(result["dur"] - item["dur"]) > 0.001:
            raise ValueError(f"Replacement must match the kind and duration of {name}")
        changes[item["id"]] = replacement
    compare(old, check_project(op), changes)
    return round(old["dur"] * fmt.rate)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("plan", "project", "video"):
        ap.add_argument(k, type=Path)
    ap.add_argument(
        "--scopes", type=Path, help="Fresh private folder for per-shot color checks"
    )
    args = ap.parse_args()
    if args.scopes and (args.scopes.exists() or args.scopes.is_symlink()):
        ap.error("Choose a fresh directory for scopes")
    original = json.loads(args.plan.read_text())
    cfg = expand(original)
    fmt = Format.plan(cfg)
    project, video = args.project.absolute(), args.video.absolute()
    if project.suffix != ".drift" or video.suffix != ".mp4":
        ap.error("Use .drift and .mp4 paths")
    raw = video.with_suffix(".raw.mp4")
    share = (
        video.with_name(video.stem + " - 1080p.mp4")
        if fmt.height == 2160 and cfg.get("share", True)
        else None
    )
    plan_copy = video.with_suffix(".expanded.json") if "extend" in original else None
    for f in (project, video, raw, share, plan_copy):
        if f is None:
            continue
        if f.exists() or f.is_symlink():
            ap.error(f"Choose a new path for {f}")
        f.parent.mkdir(parents=True, exist_ok=True)
    with session() as op:
        if "revise" in cfg:
            frames = revise(op, cfg, fmt)
        else:
            frames = build(op, cfg, project.with_name(project.stem + " - Title.mov"))
        op("save_project", path=str(project), saveAs="revise" in cfg)
        saved = check_project(op)
        if saved["dirty"] or Path(saved["path"]) != project:
            raise RuntimeError("Check saved project path and status")
        op("load_project", path=str(project))
        compare(saved, check_project(op))
        print(
            f"Reopened {project}. Exporting {frames} frames at {fmt.rate} fps",
            flush=True,
        )
        export(op, raw, fmt)
    if plan_copy:
        with plan_copy.open("x") as plan:
            json.dump(cfg, plan, indent=2)
    finish(
        raw,
        video,
        frames,
        fmt,
        any(t["type"] == "audio" and t["items"] for t in saved["tracks"]),
    )
    if share:
        sharing(video, share, frames, fmt)
    if args.scopes:
        from scopes import report

        times = sorted(
            {
                item["start"] + item["duration"] / 2
                for t in saved["tracks"]
                if t["type"] == "video" and not t.get("hidden")
                for item in t["items"]
                if item.get("enabled", True)
            }
        )
        report(video, args.scopes, times)


if __name__ == "__main__":
    main()

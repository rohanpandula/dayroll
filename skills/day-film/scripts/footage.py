"""Inventory camera footage and optionally make verified, non-overwriting local copies."""

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

VIDEO = {
    ".mov",
    ".mp4",
    ".m4v",
    ".mxf",
    ".mts",
    ".m2ts",
    ".avi",
    ".mkv",
    ".webm",
    ".insv",
    ".r3d",
    ".braw",
}
UTC = dt.timezone.utc


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verified(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        raise ValueError(f"Symlink at destination: {dst}")
    if dst.exists():
        h = digest(src)
        if not dst.is_file() or digest(dst) != h:
            raise FileExistsError(f"Conflicting file: {dst}")
        return h
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        shutil.copy2(src, temp)
        h = digest(src)
        if digest(temp) != h:
            raise IOError(f"Verification failed: {src}")
        os.link(temp, dst)
        return h
    finally:
        temp.unlink(missing_ok=True)


def parse(value, zone):
    if not value:
        return None
    try:
        d = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=zone)
        return d.astimezone(zone)
    except (ValueError, AttributeError):
        return None


def probe(path, zone):
    p = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:format_tags=creation_time,com.apple.quicktime.creationdate:stream=codec_type,duration,width,height,avg_frame_rate,color_transfer:stream_tags=creation_time:stream_side_data=rotation",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=90,
        check=True,
    )
    result = json.loads(p.stdout)
    streams = result.get("streams", [])
    v = next(s for s in streams if s["codec_type"] == "video")
    fmt = result.get("format", {})
    tags = fmt.get("tags", {})
    candidates = []
    sidecars = []
    for tail in (
        "M01.XML",
        "M01.xml",
        ".XML",
        ".xml",
        ".xmp",
        ".XMP",
        ".srt",
        ".SRT",
        ".THM",
        ".thm",
    ):
        side = path.with_name(path.stem + tail)
        if (
            side.is_symlink()
            or not side.is_file()
            or any(side.samefile(x) for x in sidecars)
        ):
            continue
        sidecars.append(side)
        if tail.lower().endswith(".xml") and side.stat().st_size < 8 * 1024 * 1024:
            try:
                node = ET.parse(side).find(".//{*}CreationDate")
                if node is not None:
                    candidates.append(("sidecar", node.get("value") or node.text))
            except ET.ParseError:
                pass
    candidates.extend(
        [
            ("quicktime", tags.get("com.apple.quicktime.creationdate")),
            ("container", tags.get("creation_time")),
            ("stream", v.get("tags", {}).get("creation_time")),
        ]
    )
    times = [(k, parse(x, zone)) for k, x in candidates]
    times = [(k, t) for k, t in times if t and t.year > 1904]
    source, start = times[0] if times else ("unknown", None)
    try:
        duration = float(fmt.get("duration") or v.get("duration"))
    except (TypeError, ValueError):
        duration = None
    info = dict(
        path=str(path),
        start=start.isoformat() if start else None,
        source=source,
        seconds=duration,
        size=[v.get("width"), v.get("height")],
        fps=v.get("avg_frame_rate"),
        transfer=v.get("color_transfer"),
        rotation=next(
            (q["rotation"] for q in v.get("side_data_list", []) if "rotation" in q), 0
        ),
        audio=any(s["codec_type"] == "audio" for s in streams),
        sidecars=list(map(str, sidecars)),
    )
    if start and any(abs(start.timestamp() - t.timestamp()) > 120 for _, t in times):
        info["clock_conflict"] = {k: t.isoformat() for k, t in times}
    return info, start, duration, sidecars


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--tz", help="IANA time zone, defaults to Mac local time")
    ap.add_argument("--start", help="ISO date or timestamp inclusive")
    ap.add_argument("--end", help="ISO date or timestamp exclusive")
    ap.add_argument(
        "--copy-to",
        type=Path,
        help="Optional dedicated local originals folder outside the sources",
    )
    args = ap.parse_args()
    zone = ZoneInfo(args.tz) if args.tz else None
    start, end = [parse(x, zone) for x in (args.start, args.end)]
    if (
        (args.start and not start)
        or (args.end and not end)
        or (start and end and end.timestamp() <= start.timestamp())
    ):
        ap.error("Invalid ISO window")
    if not shutil.which("ffprobe"):
        ap.error("ffprobe is required")
    dest = args.copy_to.resolve() if args.copy_to else None
    paths = {}
    for arg in args.paths:
        root = arg.expanduser().resolve(strict=True)
        if dest and (dest == root or root in dest.parents or dest in root.parents):
            ap.error("Keep the destination separate from input paths")
        for f in root.rglob("*") if root.is_dir() else [root]:
            if (
                f.is_symlink()
                or not f.is_file()
                or f.suffix.lower() not in VIDEO
                or f.name.startswith("._")
            ):
                continue
            rel = f.relative_to(root) if root.is_dir() else Path(f.name)
            if len(args.paths) > 1:
                rel = Path(root.name if root.is_dir() else root.parent.name) / rel
            paths.setdefault(f, rel)
    items = []
    for f, rel in sorted(paths.items()):
        try:
            item, stamp, seconds, sides = probe(f, zone)
        except (subprocess.SubprocessError, ValueError, OSError, StopIteration) as err:
            items.append(dict(path=str(f), status="review", error=str(err)))
            continue
        status = "selected"
        if start or end:
            if stamp is None or "clock_conflict" in item:
                status = "review"
            else:
                t = stamp.timestamp()
                if end and t >= end.timestamp():
                    status = "outside"
                elif start and t < start.timestamp() and not seconds:
                    status = "review"
                elif start and t + (seconds or 0) <= start.timestamp():
                    status = "outside"
                else:
                    item["use_seconds"] = [
                        round(max(0, start.timestamp() - t), 4) if start else 0,
                        round(min(seconds or float("inf"), end.timestamp() - t), 4)
                        if end
                        else seconds,
                    ]
        item["status"] = status
        if status == "selected" and dest:
            copies = []
            for src in [f] + sides:
                target = dest / rel.parent / src.name
                if dest not in target.resolve().parents:
                    raise ValueError("Unsafe copy destination")
                copies.append(dict(path=str(target), sha256=verified(src, target)))
            item["copies"] = copies
        items.append(item)
    items.sort(
        key=lambda x: (
            parse(x.get("start"), zone).timestamp() if x.get("start") else float("inf")
        )
    )
    print(
        json.dumps(
            dict(
                selected=sum(x["status"] == "selected" for x in items),
                review=sum(x["status"] == "review" for x in items),
                clips=items,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

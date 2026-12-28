"""Prepare a full plan or insert new scenes into an approved shot order."""

from pathlib import Path
import json
import math

from delivery import Format


def expand(cfg):
    if "extend" not in cfg:
        return cfg
    extra = set(cfg) - {"extend", "insertions", "audio", "exclude", "end_card", "share"}
    if extra:
        raise ValueError(
            f"Extended plans inherit the approved settings. Unexpected fields {sorted(extra)}"
        )
    base = json.loads(Path(cfg["extend"]).expanduser().read_text())
    if "shots" not in base or not cfg.get("insertions"):
        raise ValueError("Use an approved full shot plan and at least one insertion")
    if base.get("audio") and "audio" not in cfg:
        raise ValueError("Supply retimed stems for the longer film")
    shots = base["shots"]
    inserts = {}
    for item in cfg["insertions"]:
        n = item["after"]
        if (
            type(n) is not int
            or not 1 <= n <= len(shots)
            or n in inserts
            or not item.get("shots")
        ):
            raise ValueError(
                "Group insertions by unique, one-based original shot number"
            )
        if shots[n - 1].get("dissolve"):
            raise ValueError(
                "Choose a straight cut to keep the approved transition intact"
            )
        inserts[n] = item["shots"]

    def shift(n):
        return n + sum(len(v) for j, v in inserts.items() if j < n)

    if "wipe" in base:
        base["wipe"]["shot"] = shift(base["wipe"].get("shot", 1))
    if len(shots) == 1 and not any(
        k in base for k in ("wipe", "opening", "title_frames")
    ):
        base["opening"] = default_opening(shots[0], Format.plan(base))
    base["after"] = shift(base.get("after", min(2, len(shots) - 1)))
    base["shots"] = [
        part for n, shot in enumerate(shots, 1) for part in [shot, *inserts.get(n, [])]
    ]
    base["exclude"] = base.get("exclude", []) + cfg.get("exclude", [])
    for key in ("end_card", "share", "audio"):
        if key in cfg:
            base[key] = cfg[key]
    return base


def default_opening(shot, fmt):
    available = shot["frames"] - (shot.get("dissolve", 0) + 1) // 2
    return {"frames": min(available, round(4 * fmt.rate))}


def check_ranges(cfg, fmt):
    """Ranges are half-open in source seconds, including any transition handles."""
    banned = {}
    for item in cfg.get("exclude", []):
        lo, hi = item.get("in", 0), item.get("out", math.inf)
        if not 0 <= lo < hi:
            raise ValueError("Check excluded source interval")
        banned.setdefault(Path(item["path"]).expanduser().resolve(), []).append(
            (lo, hi)
        )
    prior = 0
    for j, shot in enumerate(cfg["shots"], 1):
        n = shot.get("dissolve", 0)
        count = shot["frames"]
        speed = shot.get("speed", 1)
        start = shot["in"]
        if not (
            type(count) is int
            and count > 0
            and 0 < speed <= 1
            and 0 <= start < math.inf
        ):
            raise ValueError(
                f"Check speed, in point and output frame count for shot {j}"
            )
        if type(n) is not int or n < 0 or (n + 1) // 2 + (prior + 1) // 2 >= count:
            raise ValueError(f"Check transition length at shot {j}")
        if n and j == len(cfg["shots"]):
            raise ValueError("Use a clean cut or fade into the end card")
        tick = fmt.step * speed
        lo = start - ((prior + 1) // 2) * tick
        hi = start + (count + (n + 1) // 2) * tick
        path = Path(shot["path"]).expanduser().resolve()
        if any(lo < b and a < hi for a, b in banned.get(path, ())):
            raise ValueError(f"Shot {j} or a transition touches excluded footage")
        prior = n

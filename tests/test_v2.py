"""Synthetic Dayroll tests. No camera clips or live editor required."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "dayroll" / "scripts")
)
import delivery
from delivery import Format
import drift_day
from editorial import check_ranges, expand
import photo
import scopes
import title_wipe


class Delivery(unittest.TestCase):
    def test_presets_and_exact_cadence(self):
        self.assertEqual(Format.plan({}), Format(1080, "23.976"))
        self.assertEqual(Format.plan({"preset": "keepsake"}), Format(2160, "30"))
        self.assertEqual(
            Format.plan({"fps": "30000/1001", "height": 1080}).rate * 1001, 30000
        )
        for height in (2160, 1080):
            fmt = Format.plan({"height": height, "fps": 30})
            self.assertEqual(3900 / fmt.rate, 130)
        for plan in [{"fps": 15}, {"height": 720}, {"preset": "typo"}]:
            with self.assertRaises(ValueError):
                Format.plan(plan)

    def test_detect_timing_errors_and_discard(self):
        video = dict(
            width=3840,
            height=2160,
            nb_frames="3",
            codec_name="hevc",
            duration="0.10",
            avg_frame_rate="30/1",
            start_time="0",
            time_base="1/30000",
        )
        streams = dict(
            video=video, audio=dict(codec_name="aac", start_time="0", duration="0.10")
        )
        packets = [dict(pts=p, flags="__") for p in [0, 2000, 1000]]
        fmt = Format(2160, "30")
        with (
            patch.object(delivery, "probe", return_value=streams),
            patch.object(
                delivery.sp,
                "check_output",
                side_effect=lambda *a, **kw: json.dumps(dict(packets=packets)),
            ),
        ):
            delivery.validate("valid", 3, fmt, True)
            for key, value in [("pts", 1000), ("flags", "_D")]:
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    with patch.dict(packets[1], {key: value}):
                        delivery.validate("damaged", 3, fmt, True)
            for key, value in [
                ("avg_frame_rate", "24/1"),
                ("start_time", ".02"),
                ("width", 1920),
            ]:
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    with patch.dict(video, {key: value}):
                        delivery.validate("damaged", 3, fmt, True)
            streams.pop("audio")
            with self.assertRaises(RuntimeError):
                delivery.validate("muted", 3, fmt, True)

    def test_remux_preserves_audio_origin(self):
        streams = {
            "video": dict(nb_frames="90", duration="2.966667", width=3840, height=2160)
        }
        with (
            patch.object(
                delivery,
                "probe",
                side_effect=[streams, {"video": {"start_time": "0.066667"}}],
            ),
            patch.object(delivery.sp, "run") as run,
            patch.object(delivery, "validate") as validate,
        ):
            delivery.finish("raw.mp4", "film.mp4", 90, Format(2160, "30"))
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[cmd.index("-itsoffset") + 1], "-0.066667")
            self.assertIn("1:a:0?", cmd)
            self.assertIn("hvc1", cmd)
            validate.assert_called_once()

    def test_interrupted_session_owns_only_its_child(self):
        p = MagicMock()
        p.wait.side_effect = [subprocess.TimeoutExpired("Drift", 2), 0]
        p.stdout = MagicMock()
        p.stdout.__iter__.return_value = iter(['{"id":1,"result":{}}\n'])
        with patch.object(drift_day.sp, "Popen", return_value=p):
            with self.assertRaises(KeyboardInterrupt), drift_day.session():
                raise KeyboardInterrupt
        p.stdin.close.assert_called_once()
        p.terminate.assert_called_once()
        p.kill.assert_not_called()


class Continuity(unittest.TestCase):
    def test_extension_keeps_takes_and_moves_wipe_with_its_source(self):
        old = {
            "shots": [{"path": "one"}, {"path": "two", "keys": {"scaleX": [[0, 1]]}}],
            "wipe": {"shot": 2},
            "audio": [{"path": "short.wav"}],
            "exclude": [{"path": "omit"}],
            "end_card": {"path": "last.jpg"},
        }
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "prior.json"
            source.write_text(json.dumps(old))
            change = dict(
                extend=str(source), insertions=[dict(after=1, shots=[dict(path="new")])]
            )
            with self.assertRaises(ValueError):
                expand(change)
            cfg = expand(dict(change, audio=[{"path": "long.wav"}]))
            self.assertEqual([s["path"] for s in cfg["shots"]], ["one", "new", "two"])
            self.assertEqual(cfg["shots"][-1], old["shots"][-1])
            self.assertEqual(cfg["wipe"]["shot"], 3)
            self.assertEqual(cfg["exclude"], old["exclude"])
            self.assertEqual(cfg["end_card"], old["end_card"])
            self.assertEqual(json.loads(source.read_text()), old)

    def test_exclusions_cover_handles(self):
        shots = [
            {"path": "first.mov", "in": 0, "frames": 30},
            {"path": "next.mov", "in": 1, "frames": 30},
        ]
        for clip, b, e in [("first.mov", 1, 1.1), ("next.mov", 0.9, 1)]:
            cfg = {
                "shots": deepcopy(shots),
                "exclude": [{"path": clip, "in": b, "out": e}],
            }
            check_ranges(cfg, Format(1080, "30"))
            cfg["shots"][0]["dissolve"] = 8
            with self.assertRaises(ValueError):
                check_ranges(cfg, Format(1080, "30"))

    def test_revision_allows_only_selected_path(self):
        old = {
            "tracks": [{"items": [dict(assetId="A", path="a", duration=2, start=1)]}],
            "bookmarks": [1, 2],
        }
        new = deepcopy(old)
        item = new["tracks"][0]["items"][0]
        item["path"] = "b"
        drift_day.compare(old, new, {"A": "b"})
        item["start"] = 1.033
        with self.assertRaises(RuntimeError):
            drift_day.compare(old, new, {"A": "b"})
        self.assertEqual(old["tracks"][0]["items"][0]["path"], "a")

    def test_two_takes_stay_distinct(self):
        shots = [{"path": __file__, "in": n, "frames": 60} for n in (0, 2)]
        cfg = dict(title="Test", title_frames=0, shots=shots, fps="29.97")
        entries = []

        def op(tool, **args):
            if tool == "import_media":
                return {"assets": [{"id": "A", "name": Path(__file__).name}]}
            if tool == "assemble":
                self.assertEqual(len(args["edl"]), 1)
                entries.append(dict(start=args["at"], duration=2.002))
                return {"clips": [{"id": str(len(entries))}]}
            if tool == "inspect":
                return {"tracks": [dict(type="video", items=entries)], "dur": 4.004}
            return {}

        self.assertEqual(drift_day.build(op, cfg), 120)
        self.assertAlmostEqual(entries[1]["start"], 2.002)


class Picture(unittest.TestCase):
    def test_levels_and_region(self):
        grid = np.full((3, 4, 8), 512, dtype=float)
        grid[0, :, :4] = 64
        grid[0, :, 4:] = 940
        m = scopes.measure(grid, (0, 0, 0.5, 1))
        self.assertEqual(m["percent_at_or_beyond_limits"], [50, 50])
        self.assertEqual(m["sample"]["ire"], 0)
        self.assertEqual(
            scopes.measure(grid, (0.5, 0, 1, 1))["sample"]["rgb_percent"],
            [100, 100, 100],
        )
        with self.assertRaises(ValueError):
            scopes.measure(grid, (0.4, 0.2, 0.2, 0.9))

    def test_photo_sides_and_reading_time(self):
        self.assertEqual(photo.layout({"subject_x": 0.84}), "left")
        self.assertEqual(photo.layout({"subject_x": 0.21}), "right")
        with self.assertRaises(ValueError):
            photo.layout({"subject_x": 1.2})
        wipe = {
            "rows": [350, 720],
            "keys": [[0, 50, 50], [37, 50, 50], [42, 1850, 1850]],
        }
        title_wipe.contours(wipe, (500, 450, 1450, 660), 24)
        with self.assertRaises(ValueError):
            title_wipe.contours(wipe, (500, 450, 1450, 660), 30)

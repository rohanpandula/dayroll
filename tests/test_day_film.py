"""Local tests. Audio samples are generated in memory and discarded."""

import datetime as dt
from pathlib import Path
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

import numpy as np

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "day-film" / "scripts")
)
import footage
import sound
import title_wipe


class Collection(unittest.TestCase):
    def test_local_day(self):
        value = footage.parse("2026-01-02T02:00:00Z", ZoneInfo("America/Los_Angeles"))
        self.assertEqual(value.date(), dt.date(2026, 1, 1))

    def test_copy_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            a, b = [Path(temp) / n for n in ("source", "copy")]
            a.write_text("original")
            self.assertEqual(footage.verified(a, b), footage.verified(a, b))
            b.write_text("different")
            with self.assertRaises(FileExistsError):
                footage.verified(a, b)
            self.assertEqual(b.read_text(), "different")


class Sound(unittest.TestCase):
    def test_engine_sweep(self):
        t = np.arange(2 * sound.RATE) / sound.RATE
        engine = np.sin(2 * np.pi * (125 * t + 25 * t**2))
        other = np.sin(2 * np.pi * 905 * t)
        x = np.column_stack([6000 * (engine + other), 6000 * other]).astype(np.int16)
        plan = {
            "notches": [
                {
                    "width_hz": 14,
                    "keys": [
                        [0.25, 137.5, 0],
                        [0.5, 150, 24],
                        [1.5, 200, 24],
                        [1.75, 212.5, 0],
                    ],
                }
            ]
        }
        y = sound.process(x, plan)
        self.assertEqual(y.shape, x.shape)
        np.testing.assert_array_equal(y[:4800], x[:4800])
        np.testing.assert_array_equal(y[-4800:], x[-4800:])
        np.testing.assert_allclose(y[:, 1], x[:, 1], atol=1)
        mid = slice(sound.RATE // 2, 3 * sound.RATE // 2)
        self.assertLess(
            np.std(y[mid, 0] - y[mid, 1]), 0.12 * np.std(x[mid, 0] - x[mid, 1])
        )

    def test_music_recovers(self):
        x = np.full(2 * sound.RATE, 10000, np.int16)
        y = sound.process(x, {"gain_db": [[0, 0], [0.5, -12], [1, -12], [1.5, 0]]})
        self.assertAlmostEqual(y[sound.RATE], 2512, delta=1)
        self.assertEqual(y[-1], 10000)
        for bad in [[[0, 0], [0.1, 12]], [[0, 0], [3, -4]], [[0, 0], [0, 0]]]:
            with self.assertRaises(ValueError):
                sound.process(x, {"gain_db": bad})


class Titles(unittest.TestCase):
    def test_contours(self):
        bounds = (500, 450, 1400, 680)
        for start, end, direction in [(0, 1920, 1), (1920, 0, -1)]:
            wipe = {
                "rows": [430, 690],
                "keys": [[0, start, start], [45, start, start], [132, end, end]],
            }
            sign, _, edge = title_wipe.contours(wipe, bounds)
            self.assertEqual(sign, direction)
            self.assertTrue(np.all(np.diff(edge, axis=0) * direction >= 0))
            wipe["keys"][-1] = [132, 720, 820]
            with self.assertRaises(ValueError):
                title_wipe.contours(wipe, bounds)

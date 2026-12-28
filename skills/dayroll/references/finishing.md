# Revisions and delivery

## Choose a workflow

Use `drift_day.py PLAN.json PROJECT.drift work/film.mp4 --scopes work/checks` from a consistent working directory. Supply fresh destinations. Resolve relative paths against that directory, including paths in referenced plans. Keep the full approved plan locally alongside the project for future edits. For an existing film inspect Drift first and check that the plan still matches it.

The default preset is `sunshine`. Set `"preset": "keepsake"` for Cinematic Keepsake. For either preset, `height` accepts 1080 or 2160 (16:9). `fps` accepts 23.976, 24, 25, 29.97 or 30. The fractional rates use 24000/1001 and 30000/1001. Drift 0.9.4 uses an integer project setting. Keep the exact export rate in the plan. Match any earlier export with ffprobe before revising. Never reinterpret existing frame counts at a different rate.

### Fresh Keepsake

This short example shows timing and layout. Choose source moments, lengths and sound from the real footage.

```json
{
  "preset": "keepsake",
  "title": "Late Summer",
  "date": "August 2026",
  "opening": {"offset": 12, "frames": 108, "side": "right"},
  "shots": [
    {"path": "coast.mov", "in": 1.0, "frames": 150, "dissolve": 12},
    {"path": "porch.mov", "in": 2.0, "frames": 180, "finished": true}
  ],
  "end_card": {"path": "portrait.jpg", "subject_x": 0.72, "frames": 180},
  "audio": [{"path": "mix.wav", "volume": 1.0}]
}
```

This plan spans 510 frames, 17 seconds at 30 fps. The overlay and dissolve add no time. `opening` places editable lettering in the first shot. Use `left`, `center` or `right` for the clear side. Keepsake defaults to a centered overlay up to four seconds. Use `title_frames: 0` to suppress it. A separate card, wipe and overlay are alternatives. A `finished` shot already has its grade and grain baked in.

For a closing still, inspect the oriented photo first. Mark the subject’s horizontal centre from 0 (left) to 1 (right) with `subject_x`. The helper places the full photo against the opposite title area and feathers a dark backing under the text. It creates a linked ProRes still beside the project. The graphic uses editable title and date tracks. Override either in `end_card` or supply an empty string to omit that line. Check the actual fade, subject, edges and text at small size. For a group filling the frame, prepare a custom layout with room for text. The default hold is six seconds. A still adds its full frame count.

### Extend an approved plan

Find gaps in the story first. Map source times and preserve the unbroken gestures. This mode rebuilds from the approved JSON. If somebody edited Drift manually since then, reconcile those changes before rebuilding or work on a saved duplicate in Drift.

```json
{
  "extend": "approved.json",
  "insertions": [
    {"after": 2, "shots": [{"path": "garden.mov", "in": 3.0, "frames": 120}]}
  ],
  "exclude": [{"path": "garden.mov", "in": 8, "out": 11}],
  "audio": [{"path": "longer-mix.wav", "volume": 1.0}]
}
```

Each `after` names the one-based shot in the original full plan. Group inserts at the same position. Choose a straight cut so the previous transition stays intact. Later shots shift together. The tracked wipe follows its shot. The end card stays last unless explicitly overridden. Replace the full-length stems when the duration changes. Pass `audio: []` only for deliberate omission. The adapter writes a private `.expanded.json` beside the new video. Use it as the full plan for the next extension in the same working directory.

The `exclude` list applies to new and extended shot plans. Intervals are source seconds, inclusive start and exclusive end. Omit both times to prohibit an entire path. The check covers transition handles for matching paths. Review alternate angles, proxies and audio stems separately.

### Locked replacement

For an isolated correction, render a new source with the same media kind and duration. Keep its timing and framing aligned. Match the approved preset, size and rate. This example revises a project exported at 4K30.

```json
{
  "preset": "keepsake",
  "revise": "approved.drift",
  "replacements": {"porch.mov": "porch-balanced.mov"}
}
```

Each key is an existing bin name or asset ID. All timeline uses of that asset change. The helper loads the original in an isolated session, checks for changed trims, timing, transforms, fades, track state and bookmarks, and uses Save As. A different take length, a replacement for just one occurrence, a changed title layout or edits to an existing effect require direct work in a duplicate. For an audio-only delivery see [sound editing](sound.md) to retain the original encoded video.

## Check color

Start with normalized SDR Rec. 709 media. Review the per-shot pages from `--scopes` across both presets. Check selected frames at full resolution as well. Match a corrected shot against the adjacent lighting, skin and a consistent light fabric. Keep distinct lighting intentional. For a change, compare the same source frames under identical color management.

```sh
python3 "$SK/scripts/scopes.py" work/revised.mp4 work/comparison \
  --before work/previous.mp4 --times 4.2 5.8 7.1 --region 0.30 0.25 0.34 0.31
```

Replace those coordinates with a visible, consistent patch. Bounds are normalized left, top, right, bottom. Use `--before-times` with one time per new frame when shots moved. If the subject moves, sample separately or track the patch. Avoid motion blur, highlights and mixed backgrounds. A fixed region is only meaningful while it covers the same feature.

- The **waveform** plots luma by horizontal position. Check the dark end, midtone continuity and bright detail. A flat band at the top can signal lost detail. Inspect the camera original before promising recovery.
- The **RGB parade** shows channel separation. Inspect known neutral surfaces in the same light before adjusting white balance.
- The **vectorscope** shows chroma distribution. The gold ring marks the selected region’s median chroma. Compare skin hue across matching shots. Preserve individual complexions and wardrobe colors. Avoid imposing a universal skin brightness or hue.

Use a restrained secondary correction if a global shift would harm the rest of the picture. Feather it, track motion and review edges, shadows, highlights and grain throughout the take. For a finished intermediate preserve source cadence, stabilization and framing. Check the final encoded file again. Pages and `measurements.json` use downscaled 960×540 10-bit samples. They cannot certify a calibrated display, recover missing highlight detail or rule out single-pixel clipping.

## Deliver and recover

The adapter reopens the project, validates media and tracks, then renders in its own Drift process. Keep other sessions open. If using Drift’s separate instance controls, record the ID you launched, verify the project is saved and export is idle, and close just that ID without discarding changes.

1080p produces H.264. 2160p produces HEVC plus a 1080p H.264 copy from the master unless `share: false`. Each file retains available AAC audio and is checked for format, running time and uninterrupted presentation timestamps. Review actual playback, decode all frames and listen near both ends and across the changed sections. Container timing alone cannot establish lip sync. Compare against the approved cut at matching source times.

If interrupted, keep the last approved cut. Inspect any saved project and raw export before retrying. Use fresh paths, including a new project stem for linked layers. If only the share encode failed, validate the master and call `delivery.sharing` on it with a new destination. Scope pages, mix notes, camera originals, generated media and project files stay private.

# Local production on the Mac

Use the skill directory as `SK` and run commands from the current project workspace. Prefer absolute paths in plans. Keep replaceable analysis in `work/` and place stable media, the final film and project in the user's delivery location. The scripts depend on Python 3.10+, FFmpeg and ffprobe. Check tools and available disk first.

See [revisions and delivery](finishing.md) for the Keepsake preset, extensions, asset replacements, photo endings, color scopes and both output sizes.

## Collect the right clips

```sh
mkdir -p work
python3 "$SK/scripts/footage.py" "$SOURCE" --tz "$ZONE" --start "$START" --end "$END" > work/inventory.json
```

Pass multiple paths as separate arguments. Use ISO timestamps and an IANA zone. For one day use local midnight to the next midnight. For a date range ending Sunday use Monday midnight as the exclusive end. For a selected folder with no filter omit the window. The default zone is the Mac's local zone. Compare capture offsets with the requested location when travel crosses zones. Inspect `review`, unknown times and clock conflicts. File times alone can be misleading. Unsupported formats and library-only assets may need a local original export.

For removable media repeat the inventory with `--copy-to "$LOCAL_ORIGINALS"` and redirect its JSON to a new work file. It copies full source files, verifies SHA-256, preserves associated sidecars and refuses conflicting targets. Only `selected` records copy. Use `copies[0].path` for editing and honor `use_seconds` including audio. Keep a source mapping if duplicate camera filenames need unique local names. Do not let previous exports, proxies or the copy directory become source candidates. Use clip handles inside the allowed window.

## Review picture and sound together

**Before choosing shots.** Inspect the prior cut first on revisions. Start at any timestamp the viewer flagged. Sample across the eligible source footage for context, then look more closely at the strongest candidates and alternatives. Identify what draws the eye, when the gesture resolves, who speaks and how the other person responds. Record source time, action, sound and the reason to keep or reject each candidate in private edit notes.

Use OpenAI Video Understanding for both passes when available and authorized. Keep local-only projects offline. A local path passed to a connector may upload the entire file, even for a short requested window. For private footage, use only authorized material. Trim exclusions and out-of-range footage locally first. Prefer small MP4 review copies with the original audio, timing and orientation. Strip location metadata and keep a local map from reel time to source time, including speed changes. Keep media, transcripts, links and service identifiers out of the skill repository.

- In Codex, use the Video Understanding skill when installed. For an uploaded `sediment://` pointer use `video_view` directly. For a local file call `get_metadata` once and reuse the returned `source_ref`. Use a fresh reference for each new render. For a configured Responses API integration, use the native `video_read` tool following the [OpenAI guide](https://developers.openai.com/api/docs/guides/tools-video-understanding). The interfaces have different arguments.
- Start with roughly 8–12 distributed frames per overview. Sample short scenes individually if the overview misses them. For dialogue and reactions, request frames and audio together when supported. Scrub 2–3 seconds either side of a questionable cut, increasing frame rate for fast motion. Read actual timestamps. Follow pagination with the returned cursor and unchanged parameters. Check which modalities actually arrived.
- Watch for two takes that repeat a gesture, an answer cut off by the next scene, a gaze that jumps across the frame or a loud sound that masks a line. Try a single uninterrupted take before adding a dissolve. Keep the music present through speech. Check any borderline join in motion at real speed when possible.
- When the service is unavailable or offline review is required, use local timed contact sheets, dense frame sequences and synchronized audio extracts. For a 12-frame overview of D seconds substitute the duration in `fps=12/D,scale=320:-2,tile=4x3`. For a missing modality use the corresponding local check. State any gaps, including when only sampled frames were inspected.

**After export.** Inspect the delivered file or a time-matched review copy made from it. Sample across the film, then inspect the opening, revised joins, important dialogue, title crossing and end with their surrounding sound. Compare the same actions in the previous version using source times. Confirm the edit solved the observed problem. Check exact cuts, motion and exposure against the full-resolution export locally. Listen through the mix and check the quietest score passages under speech in mono. Correct problems and recheck affected windows on the new export.

## Time the edit and score

Match the score clock to the plan. For any rate, round the total frame count times 48000 divided by the exact fps once to get the stereo sample count per channel. On a 24000/1001 timeline, a frame is 2002 audio samples at 48 kHz. Fourteen frames per beat gives 102.75 BPM. For softer or quicker variants try 15 or 13. Put beat zero five frames in. An edit on beat b lands at output frame `lead + b * fpb`. An overlay adds zero frames. Only count a gap for a separate card. A dissolve straddles the cut. A 30-bar cue is 1685 frames or 70.28 seconds with these defaults.

```sh
python3 "$SK/scripts/score.py" "$MUSIC" --bars 30 --fpb 14 --lead 5 --accents 10 18 24 32 44 52 86 106
```

Supply the actual arrangement length and zero-based bass accents, usually even beats. The helper renders a new stereo WAV using NumPy, SciPy and locally installed Logic Steinway and GarageBand Upright Jazz Bass instruments. It adapts the original theme to 4–56 bars. For different melodies, rests or durations, adapt a project-local copy of the score. If the local samples differ or are unavailable, use equivalent available instruments or user-provided music. Follow [sound editing](sound.md) for dialogue, traffic, score automation and the final cadence. Keep dialogue and ambience on separate 48 kHz stems. Use short audio overlaps and fades. An initial mix around −18 to −16 LUFS integrated with true peaks below −1 dBTP worked well for the reference. Check the actual mix.

## Build the Drift project

`scripts/drift_day.py` uses the installed Mac Drift app in its own headless session. It accepts an editorial plan in JSON. For Sunshine, first assess [the preferred title wipe](title-wipe.md). This example shows the **fallback card** with 30 bars and eight shots. For a wipe, use the substitutions in that workflow. Replace its paths, timings, grade and sequence after reviewing the real material. The first shot includes the five-frame lead. Use an empty audio list only if intentional. Source audio defaults to muted.

```json
{
  "title": "The Long Way Home",
  "date": "October 3–4, 2026",
  "after": 2,
  "title_frames": 84,
  "audio": [{"path": "music.wav", "volume": 0.79}, {"path": "ambience.wav", "volume": 0.82}],
  "shots": [
    {"path": "arrival.mov", "in": 1.001, "speed": 0.8, "frames": 145, "dissolve": 9},
    {"path": "door.mov", "in": 2.002, "speed": 0.8, "frames": 112},
    {"path": "light.mov", "in": 1.001, "speed": 0.8, "frames": 112, "dissolve": 10},
    {"path": "wide.mov", "in": 0.0, "speed": 0.8, "frames": 168},
    {"path": "detail.mov", "in": 3.003, "speed": 0.8, "frames": 112, "grade": {"exposure": -0.14}},
    {"path": "play.mov", "in": 2.002, "speed": 0.8, "frames": 476, "dissolve": 8},
    {"path": "return.mov", "in": 1.001, "speed": 0.8, "frames": 280, "dissolve": 9},
    {"path": "smile.mov", "in": 0.0, "speed": 0.8, "frames": 196}
  ]
}
```

- `in` is source seconds, `frames` is output duration, `speed` defaults to 1. The included adapter accepts positive speeds up to 1. Snap in points to the source grid. Check source length against `in + frames * speed / fps` plus dissolve handles. For mixed rates verify cadence and sync. Conform variable frame rate footage to stable intermediates when necessary. Match the total stem duration to the picture including the title. A stem can have an `at` time in seconds. A shot can specify `volume` when source audio is useful.
- `after` counts shots before the card. `title_frames: 0` omits the card. A `wipe` also suppresses the card by default. Leave the generated transparent MOV alongside the project. For title-only, bespoke layout or other output formats use a project-local adjustment. Keep local media basenames unique.
- A shot can have `"transform": {"rotation": 180}` or `"keys": {"scaleX": [[0,1],[60,1.03],[120,1.06]],"scaleY": [[0,1],[60,1.03],[120,1.06]]}`. Keys use shot-relative output frames. Sample an ease curve at intermediate points for a slow push. For stabilization, track static background features outside the subjects, fit robust similarity transforms, compensate only unwanted motion, and keyframe position, scale and roll. Check all corners in the final orientation. The canvas centre is (960, 540) at 1080p and (1920, 1080) at 4K.
- Use `grade` per shot for exposure, gammaLuma, highlights, whites and shadow adjustments. If the local `user.rp_film_stocks` effect is installed, try `"stock": 0` for Kodak 250D or `7` for Portra 400 at strength 0.35–0.42. Without it, omit stock. Fine grain defaults to 0.084. Inspect actual footage before using a look.

```sh
python3 "$SK/scripts/drift_day.py" work/plan.json "$PROJECT" work/render.mp4 --scopes work/checks
```

Use fresh filenames. The adapter saves a .drift file, renders a .raw.mp4 beside the requested MP4, checks for Drift's one-frame timing discrepancy, remuxes without re-encoding and validates timing. Keep the raw intermediate in work. Check the MP4 visually and aurally before promoting it. Both formats use a 16:9 canvas. For other builds inspect `op("tools/list")` inside `with session() as op` from the module. Use installed capabilities or the editor UI if necessary.

For QA, inspect the saved project via `op("load_project",path=absolute_path)`, `op("validate_project")` and `op("inspect",clips=True,detail=True)`. Check decoded output with `ffprobe`, `ffmpeg -v error -xerror -i work/render.mp4 -f null -` and `ffmpeg -i work/render.mp4 -vn -af ebur128=peak=true -f null -`. Sample the frames surrounding each cut and the midpoint of each action. Report only checks actually performed.

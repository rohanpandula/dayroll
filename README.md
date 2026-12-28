# Dayroll v2

**Turn everyday footage into little films worth keeping.**

Dayroll is a Codex skill for editing a day, a weekend or a few selected clips into a short film in Drift on macOS. Choose a treatment by name or describe the film you want. Both presets produce an editable Drift project and use the voices and ambience from the day.

| Preset | Editorial direction | Default delivery |
| --- | --- | --- |
| Sunshine in December (default) | A playful short with piano, upright bass and a tracked title when a passing subject allows | 1080p H.264 at 23.976 fps |
| Cinematic Keepsake | A chronological story with room for dialogue, an original score, a title over the opening scene and an optional photo ending | 4K HEVC at 30 fps plus a 1080p H.264 copy |

The [v2 guide](skills/dayroll/references/finishing.md) includes plan examples for extending an approved film, replacing one asset, choosing a frame rate, positioning titles and comparing grades. Existing shot plans still default to Sunshine. All media processing runs locally unless you authorize a connected service.

> Use $dayroll on Saturday’s clips from the SD card between 2 and 6 pm. Let the walk open the film. Keep the conversation by the water and give the last smile room to finish.

## How the edit takes shape

The agent checks capture times, copies selected card originals to local storage, verifies the copies and reviews the footage. It looks for an opening, a change and a payoff. A small collection can end early. Sunshine often fits in 60–75 seconds. Keepsake follows the story for as long as it needs.

Dayroll uses [OpenAI Video Understanding](skills/dayroll/references/production.md#review-picture-and-sound-together) when available and authorized. It reviews the footage before choosing takes and checks the finished export for awkward cuts, unfinished reactions and music that disappears under voices. The connector can upload the supplied file. For private footage, request video review explicitly or keep the review local using FFmpeg.

The **Production Toolbox** gives the agent choices. A person walking across open space can erase an ivory title as they pass. A laugh can arrive just before the cut to the person laughing. A strong continuous take can carry the whole middle of the film. The agent chooses what fits and keeps the simple cut when it works better.

| When the footage offers… | Try… |
| --- | --- |
| A clean foreground crossing | A [tracked title wipe](skills/dayroll/references/title-wipe.md) or a cut hidden by the passing subject |
| A shared gesture or gaze | A match cut that keeps attention in the same part of the frame |
| A conversation worth keeping | Real-time sync sound, a quieter score and a sound bridge into the reaction |
| A loud vehicle behind a voice | [Targeted noise reduction](skills/dayroll/references/sound.md) on the affected stem |
| A face in uneven light | Selective grading, matched exposure and restrained grain |
| A return to the opening scene | A visual bookend with the last chord ringing into the fade |

Both styles use a waveform, RGB parade and vectorscope to compare shots. The editor can mark a face or fabric and compare it with the same region in a previous cut. These local charts guide editorial judgment. They cannot validate a display or choose a correct skin tone automatically.

The agent reviews shots and makes editorial decisions. The Python helpers handle inventory, timing, compositing, audio processing and the Drift timeline. Some choices require measurements from the actual footage, including the moving title mask and engine frequencies.

## Install on a Mac

Use Codex, Python 3.10 or later, FFmpeg with `ffprobe`, and a Drift build that supports `--headless --mcp-stdio`. The project adapter was tested with Drift 0.9.4. It expects `/Applications/Drift.app` and accepts `DRIFT_BIN` pointing to another compatible executable.

For a fresh install, run these commands in a directory where you keep code.

```sh
git clone https://github.com/rohanpandula/dayroll.git
cd dayroll
python3 -m venv .venv
.venv/bin/python -m pip install --no-user -r requirements.txt
dest="${CODEX_HOME:-$HOME/.codex}/skills/dayroll"
mkdir -p "$(dirname "$dest")"
if [ -e "$dest" ] || [ -L "$dest" ]; then
  echo "Existing skill preserved at $dest"
else
  cp -R skills/dayroll "$dest"
fi
```

Open a new Codex chat and invoke `$dayroll`. Make the virtual environment available to the agent by activating it before starting Codex from this shell or by giving the agent the absolute path to `.venv/bin/python`. Keep the checkout if you use its environment. The installed skill is a copy. After pulling updates, compare the installed folder with `skills/dayroll` and preserve any local customizations before replacing it.

### Optional local assets

- The reference score uses a particular Logic Steinway sample layout and GarageBand Upright Jazz Bass library. The score helper checks the piano file before reading it. If those instruments are unavailable, use another local instrument or supply a score.
- The title helper uses the Mac’s Baskerville and Gill Sans fonts. A quiet title card is the fallback when a crossing would be hard to read.
- Film stock presets require the local Drift effect `user.rp_film_stocks`. Omit `stock` in the plan when the effect is unavailable.

## Try it

- “Use $dayroll in Cinematic Keepsake style. Open on the landscape, leave the singing clear and end on my selected photo. Give me a 4K master and a sharing copy.”
- “Extend this cut with the afternoon clips in capture order. Keep my opening, leave out the rejected take and preserve the ending.”
- “Match this scene to its neighbours and show me the same frame before and after with scopes.”
- “Use $dayroll on this folder. Make a warm 40-second film and keep the piano audible through the last shot.”
- “Use $dayroll for Friday through Sunday in the local time zone. Group the story by place and use the actual dates.”
- “Use $dayroll to revise the sound only. Keep the dialogue, soften the passing engine and preserve every frame.”

Work in a separate project directory. Keep originals, linked stems and the title layer available for future edits. The skill keeps media local by default. LAN playback is optional and requires an authorized local player or setup.

## What’s included

| File | Purpose |
| --- | --- |
| [SKILL.md](skills/dayroll/SKILL.md) | Editorial direction and Production Toolbox |
| [Production guide](skills/dayroll/references/production.md) | Timeline plan, score timing, rendering and validation |
| [footage.py](skills/dayroll/scripts/footage.py) | Capture windows, Sony sidecars and SHA-256 verified copies |
| [score.py](skills/dayroll/scripts/score.py) | Piano and bass arrangement on a frame grid |
| [sound.py](skills/dayroll/scripts/sound.py) | Time-varying filters and music level automation |
| [title_wipe.py](skills/dayroll/scripts/title_wipe.py) | Transparent title layer from measured contours |
| [editorial.py](skills/dayroll/scripts/editorial.py) | Preserve source order on extension and check exclusions including transition handles |
| [photo.py](skills/dayroll/scripts/photo.py) | Compose a still background beside editable lettering |
| [scopes.py](skills/dayroll/scripts/scopes.py) | Compare SDR Rec. 709 samples and export local charts |
| [delivery.py](skills/dayroll/scripts/delivery.py) | Exact timing, master encoding, sharing copies and timestamp checks |
| [drift_day.py](skills/dayroll/scripts/drift_day.py) | Assemble, save, render and check the project |

## Check the installation

From the repository root, run the tests and inspect the helper commands.

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python skills/dayroll/scripts/footage.py --help
.venv/bin/python skills/dayroll/scripts/drift_day.py --help
```

The tests cover dates, copies, extensions, exclusions, revision safety, timebases, packet timing, session cleanup, color measurements, title direction and sound automation. They generate signals in memory and require no footage, instrument library or running editor. A real export still needs the local applications and source clips.

This repository contains only text. Its Git ignore rules allow skill source, documentation, dependencies and tests. Keep footage, photos, recordings, transcripts, instrument samples, editing projects and exports outside the repository.

# A passing subject wipes away the title

## Choose the shot

In *Sunshine in December*, the title sat over the lawn. The stroller arrived first. The lettering stayed put until the leading contour of the walker's face and shoulder reached it. Each part disappeared behind her and stayed gone as she walked on. The date vanished along the same moving contour. Preserve that relationship in a new setting.

- Look through the selects for an action with a clear direction, a quiet background and enough time to read before contact. A walker, train or foreground trunk during a camera move can work. Favour a person connected to the story. Keep the title out of eyes and important details. Test short wording, position and scale before rejecting a promising shot.
- Aim for about two seconds of reading time and a clean beat of movement after the last letter disappears. The wipe ends with the crossing. A cut can land on the next musical accent. Avoid stretching movement, forcing the chronology, or cutting away in mid-gesture. For revisions, reclaim the old card's time through useful handles on the opening shots or rescore the opening.
- Reject partial crossings, erratic reversals, busy overlapping subjects or a tiny subject that cannot plausibly erase both lines. Try another candidate, then use the fallback card. Respect a user request to keep a specific opening or title treatment.

## Measure the silhouette

1. Lock orientation, crop, stabilization, speed, zoom and cut timing first. Make a clean draft with `"title_frames": 0` and no `wipe`. Inspect a 1920×1080 analysis copy at the exact delivery rate, preserving all frames. Use that coordinate grid even for 4K. The layer renderer scales it to the chosen output and uses the plan’s frame rate. Re-track after any change in framing or timing.
2. Position the text in the path of the subject. Default title centre is (960,561) in output pixels, with a 119 px italic face and a 33 px date below it. The helper measures ink bounds. Shorten a long title before reducing size. Ensure the first line and the date both read against changing light.
3. Pick horizontal rows covering the lettering and date. At each row, mark the leading silhouette's x coordinate. Sample closely around the forehead, nose, hair and shoulder, with extra rows where shape changes. For a long crossing, use local optical flow or template matching on a distinctive patch to move a hand-traced contour. Inspect overlays for drift and correct with fresh contours. Check every frame in which ink meets the subject. For straight rigid edges, sparse keys may suffice. Never reuse an example path for new footage.
4. Keep each erased pixel gone. The helper interpolates across rows and frames, feathers the edge by a few pixels, and suppresses small reversals. It rejects a partial crossing, very early contact, large backward jumps or a layer extending through a transition. If it rejects a shot, inspect the measurements, try a better placement or switch to the fallback. Do not invent a crossing to satisfy the checks.

## Add to the Drift plan

Use the [production guide](production.md) plan. For its example only, change the first two lengths from 145 and 112 to 201 and 140 frames **if source handles allow**, remove the 84-frame gap and change the first two score accents from 10 and 18 to 14 and 24. Later cuts retain their timing. On real material adapt the plan to the action. Add these top-level fields, replacing the sample coordinates with measurements from the current film.

```json
{
  "title_frames": 0,
  "wipe": {
    "shot": 1,
    "offset": 0,
    "center": [960, 561],
    "size": 119,
    "rows": [450, 520, 560, 600, 660, 700],
    "keys": [
      [0,   35, 44, 46, 43, 60, 80],
      [45,  480, 490, 492, 480, 490, 498],
      [86,  912, 921, 922, 922, 940, 955],
      [146, 1560, 1568, 1570, 1568, 1574, 1598]
    ]
  }
}
```

- `shot` is one-based. `offset` counts output frames from that shot's start, after the incoming dissolve has cleared. Each key lists the layer-relative frame followed by one x per row, top to bottom. Start at layer frame zero with all x values clear of the ink. For a right-to-left pass, x decreases. Supply the first measured approach, the full crossing and a few frames past the last letter so the soft shadow clears. The final key is the last layer frame.
- Run `scripts/drift_day.py` as usual with a fresh project name. It calls `scripts/title_wipe.py` using Pillow, NumPy, FFmpeg and the Mac's Baskerville and Gill Sans fonts. It saves an alpha QuickTime animation beside the project and places it on a separate video track. Keep the MOV with the project. Retain plan and track coordinates locally for revisions. For an existing custom timeline, generate the layer separately with `python3 "$SK/scripts/title_wipe.py" work/plan.json "$LAYER_MOV"` and place it at the shot start plus the offset on a new upper track.
- Reopen the saved project. Check before contact, each contour change, the date, the last letter, and the cut. Look for mask jitter, floating slivers, text on skin, lingering shadows, a second title, dark frames or a displaced music cue. Watch at normal speed and phone size. If no convincing version survives, remove `wipe`, restore the card and retime accordingly.

# Dialogue, passing noise and the last chord

## Start with the words

Listen to the whole exchange, including the breath before it and the reaction after it. Use the original exchange at real speed. Keep lip movement and visible impacts in sync. Let a sentence continue over a relevant reaction if that helps it land. A local transcript can locate a phrase. Verify the actual words before quoting them or writing captions.

Keep three time-aligned stereo stems at 48 kHz for dialogue, location sound and score. Leave silence where a stem has no material. Check the combined result at the volumes in the Drift plan. Avoid layering a second copy of sync audio underneath. Keep approved takes and work on copies.

## Reduce a passing vehicle

Solo the stems first. If the sound is in ambience alone, lower that section or crossfade to quiet room tone from the same location. When an engine overlaps a voice, trace the rising and falling lines in a spectrogram of the dialogue stem. Mark frequency, time and depth for each dominant tone. Preserve the rest of the spectrum. Start with a shallow cut, ease it in and out and narrow the affected band wherever it approaches a speech harmonic. Leave some natural background when further reduction makes words hollow.

Use `scripts/sound.py` with a new output path. It takes a 48 kHz PCM16 WAV and a local JSON plan. Times are seconds from the start of that WAV. Both channels receive the same treatment. It preserves channel count and sample count. The example numbers are synthetic. Replace them with measurements for this take.

```json
{
  "notches": [
    {
      "width_hz": 12,
      "keys": [[2.1, 120, 0], [2.6, 148, 10], [3.4, 187, 16], [4.0, 165, 0]]
    }
  ]
}
```

Each key gives time, centre frequency in Hz and positive attenuation in dB. Start and end each curve at zero depth. Add a separate curve only for another measured tone. `width_hz` is the standard deviation of the Gaussian attenuation profile. Adjacent curves can overlap, so check the total effect. The helper performs the specified edits. It does not detect cars or identify speakers.

```sh
python3 "$SK/scripts/sound.py" "$DIALOGUE" work/traffic.json work/dialogue-clean.wav
```

## Leave space for voices and keep the ending musical

On the score stem, shape the arrangement first. Keep a gentle pulse under speech, answer a pause with a short piano phrase and let the bass return as the last sentence ends. Begin a level change before the first syllable. Ride through small pauses to avoid audible pumping. For example, save this separate music plan as `work/duck.json` and adapt the timings to the real exchange.

```json
{
  "gain_db": [[0, 0], [4.2, 0], [4.6, -1.5], [7.2, -1.5], [8.1, 0]]
}
```

```sh
python3 "$SK/scripts/sound.py" "$MUSIC" work/duck.json work/music-shaped.wav
```

Start with a small reduction under speech and adjust by ear. Compare the music stem with the voices over short intervals, especially in mono. If the piano vanishes, restore a note or lift the phrase before lowering the voice. Check the export with the picture. Level points use time and signed gain in dB. The helper holds the first and last values outside the keys. Return to the desired music level explicitly. If an input is silent, level changes cannot restore it. Extend the arrangement and render again. Keep the closing phrase audible during the last action, then let the chord decay with the picture. Check the last few seconds separately for premature silence or a clipped note.

## Finish an audio revision

Keep the picture locked when the request only concerns sound. Save the original media and plan. Promote the revised stems to stable paths, update the Drift project and reopen it to verify track lengths, routing and sync. If the original picture is already final, remux its video stream with a full-length stereo mix. Check duration and start time first. This example assumes a single picture stream and a replacement mix starting at zero.

```sh
ffmpeg -n -i "$APPROVED" -i "$MIX" -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 320k -ar 48000 -movflags +faststart "$NEW_FILM"
```

Compare the video stream hashes using `ffmpeg -v error -i "$FILE" -map 0:v:0 -c copy -f hash -hash sha256 -` on both files. Check timing, loudness and peaks on the encoded output. Compare the original and revised sections at matched playback levels, including mono. Listen for missing syllables, pumping, metallic artifacts and a smooth return to music. Distinguish measured results from listening checks. If listening is unavailable, say so.

## Longer films and live sound

Map each approved music phrase, entrance and reaction to the picture before extending it. Preserve the opening and move later cues with the action. Add music in complete phrases. For the local piano and bass arrangement, set the same `--fps` as the edit and change the number of bars to develop the middle while retaining the cadence. Supply `--fpb` to override the nearest whole-frame beat to 103 BPM. Match final samples to the new runtime and check the last decay.

For an original Keepsake score, plan gentle piano, a light string lift at the reveal and a quieter return at the ending. Use the approved continuation if available. Keep recognizable music confined to authorized supplied recordings. Edit the real singing and applause as recorded. Give live music space by fading the instrumental down or out before the first full line. Let a breath or applause bridge the return. Avoid a second rhythm under the singing. Use the gain automation above to bring back the score deliberately.

For thin voices audition the camera channels before EQ. Compare at equal loudness. Remove only the rumble or harsh resonance you can hear and measure. Check the lower mids, consonants and stereo phase in mono. Keep laughter, breaths and short transients natural. Review head and tail syllables at every dialogue join.

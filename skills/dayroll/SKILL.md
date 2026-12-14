---
name: dayroll
description: Edit a folder, camera card, selected clips, or a capture date or time range into a warm cinematic short in Drift. Use for Dayroll edits, family or trip recaps, or a Sunshine in December style edit with natural moments, piano and upright bass, and a dated title wiped away by a passing subject when the shot allows. Also use when revising one of these films.
---

# Dayroll

Make one finished film unless the user requests variants. Aim for the feel of *Sunshine in December*. The pleasure comes from watching a gesture develop and seeing someone react. Keep the images warm, the rhythm playful and the performances unforced. Treat the following choices as defaults the user can change.

## Find the day

- Resolve the source from the request, attachments, current project or identified mounted card. Accept individual files, folders, a single day, a trip, or a precise window. Resolve relative dates against the user's current date and local time. If the source or time zone is genuinely ambiguous and changes what qualifies, ask one focused question. If the user gives a collection without dates, use the collection.
- Inventory locally with `scripts/footage.py`. For exact commands and the Drift plan format, read [references/production.md](references/production.md). Check capture times, offsets and Sony XML, particularly around midnight. Include only the eligible portion of a recording that crosses a boundary. Check handles on both sides of dissolves and matching audio. Flag unresolved timestamps rather than guessing from a copy date.
- Copy selected removable footage and its sidecars to stable local storage and verify checksums before editing. Keep the source card untouched. Use existing verified local originals in place. Keep personal media local by default. Use OpenAI Video Understanding for source selection and export review when available and authorized. A request to use it on this project covers that review. For other private media, confirm before sending footage to an external service unless already authorized. Respect offline requests.
- For revisions, inspect the current project, preserve the previous cut, and carry forward approved sequences, exclusions, name spellings, and delivery settings. Keep other films unchanged unless asked.

## Find the story

1. Follow the [video review workflow](references/production.md#review-picture-and-sound-together) before choosing shots. For a revision, start with the last cut and revisit relevant sources. Review each eligible recording for a new film. Inspect the lead-in, gesture and reaction together. Inspect audio for laughs, footsteps, exchanges and usable ambience. Check actual orientation visually even when rotation metadata looks correct. For large sets, work in batches with a running selects log.
2. Record source paths, in/out points, who or what is in frame, motion, usable sound, and the reason each shot earns a place. Mark exclusions as forbidden ranges including transition handles. Omit lookalike angles of excluded moments. Favour a clean, sustained action over several nearly identical fragments.
3. Find an opening, a change and a payoff. Look for an opening action that can carry the title, then a sensory detail, a shared activity, a reaction and a final look or laugh. Let a person turning, reaching or looking motivate the next shot. Preserve screen direction, clothes and time of day. For several days, group by location or activity and let a recurring visual or sound connect them. Avoid jumping back and forth between unrelated moments.
4. Aim for 60–75 seconds when the footage supports it. Let a small set finish earlier. Extend a favourite cut by finding unseen moments, preserving a whole gesture and allowing a reaction to finish. Avoid padding and repeating shots. Never assume the park, stroller, people or shot order of a prior film belong to the next one.
5. Keep one strong, continuous take for the emotional centre, even across several bars. Removing time from the middle of a fixed shot can make people jump. If a real time change is necessary, find a motivated cutaway or a clearly different angle.

## Production Toolbox

Survey the footage and sound for opportunities while selecting shots. Use your judgment and apply a technique where it helps the viewer follow the action, feel a reaction, or understand the passage of time. There is no quota. Preserve the strongest takes and the user's favourite sequences. Compare each change with the simpler cut at normal speed. Remove anything that calls attention away from the people or makes the story harder to follow.

- **Tracked title wipe.** Prefer the ivory title treatment below when a subject crosses enough clear space to erase it. Follow the silhouette in either direction.
- **Invisible transitions.** When a foreground object naturally covers the view, hide the cut at maximum coverage. Match motion, light and direction on both sides. Watch for a jump as the view opens.
- **Match cuts.** Connect shots with a shared gesture, shape or gaze. Align the point of attention, cut during the motion, and avoid repeating the action. Use a straight cut if a dissolve creates two faces.
- **Sound bridges.** Bring in the next scene's real sound early or carry a laugh or footsteps across the cut. Use the day's recordings. Keep visible speech and impacts in sync, avoid stray conversation and never invent a reaction. Check the mix on small speakers when available.
- **Dialogue and passing noise.** Listen for a real exchange that gives the film a point of view. Keep it intact and at natural speed. Let the camera stay with the speaker or carry the line into a related reaction. Keep dialogue, ambience and music on separate stems. For a passing engine or other brief intrusion, measure the offending sound and reduce it locally. Protect consonants and the speaker’s tone. See [sound editing](references/sound.md).
- **Selective grading.** When a face falls into shade or clothing is too bright, use restrained secondary corrections. Track local masks as needed and check for halos, flicker and unnatural skin.
- **Musical phrasing.** Shape the score around a look, step, lift or smile. Use a bass accent, a piano answer or a rest. Let a real sound take the lead when it carries more feeling than the score. Keep a quiet musical thread under conversation, let the piano answer in the gaps, and restore the bass as the last line ends. Keep music audible through the closing action and let the last chord decay with the picture fade.
- **Foreground depth.** Favour naturally layered compositions. Keep a soft near object in the frame when it guides attention to the subject. Check that reframing leaves room for the gesture.
- **Visual bookends.** If the footage offers a genuine return to the opening place, movement or framing, try it as an ending. Keep the final reaction if it lands more strongly. Avoid replaying a shot to manufacture symmetry.

## Picture, title and sound

- Default to 1920×1080 landscape, 24000/1001 fps. Protect faces, hands and feet. Reframe portrait sources individually. Use 80% speed for smooth 29.97 fps material when it suits the movement. Keep speech and important sync sound at real speed. Check frame rates and variable timing before conforming mixed footage.
- Stabilize distracting jitter. Preserve intentional camera motion and avoid warped edges. Use up to two slow, eased zooms when they follow a change of attention. Check every corner during rotation and stabilization.
- Match exposure and white balance between neighbours using faces and consistent light fabrics. Preserve detail in the sky and clothing. Respect natural shade and backlight. Handle log or HDR before the creative grade. Use soft contrast, slightly warm highlights, natural skin, restrained saturation and fine, subtle film grain.
- **Prefer the title wipe from option A of *Sunshine in December*.** During selects, look for a person or solid foreground object crossing readable space in either direction. Use the best natural crossing that can open the story, even if recorded later. Respect explicit chronology and approved sequences. Follow [the tracked title workflow](references/title-wipe.md) whenever a candidate exists. Make the wipe once, with no additional card. Let the action complete before cutting. Preserve subsequent musical cues when revising.
- Keep the short title fixed in warm ivory Baskerville italic on one line. Bring in the real date or range a beat later in smaller, spaced gold Gill Sans. As the subject passes in front, erase both lines along the moving silhouette. Keep faces free of lettering. Verify on a phone-sized preview. Omit an uncertain date unless the user needs it confirmed.
- If no opening shot allows a legible, convincing wipe, use the same typography on a warm near-black card after shot two for about 3–4 seconds with gentle fades. For very short films without a natural break, use a quiet title over clear space. End on a human moment or meaningful closing image.
- Build an original acoustic piano and upright bass arrangement around 103 BPM with gentle swing. Use `scripts/score.py` for the reference sound on this Mac. Vary the phrasing, rests, tempo and accents with the footage. Give the title space. Resolve the final phrase under the closing shot. Avoid stock corporate cues and heavy percussion.
- Align important cuts with bass attacks and let smaller movements answer piano notes. Adjust the music if an important gesture needs more time. Use short 8–12 frame dissolves for changes of time or light where useful. Check for doubled faces and jumps. Keep park, room, street or other location sound low underneath. Let laughs or dialogue come through clearly and duck the music when needed.

## Deliver and check

Use Drift for the editable timeline. The included adapter creates a real project from an editorial plan. Make the creative decisions before running it. Keep music, dialogue and ambience stems with stable media paths. For audio-only changes, preserve approved frames, refresh the linked WAVs, and use the audio revision checks in [sound editing](references/sound.md). Save an editable project and a fast-start H.264/AAC MP4. Keep drafts, analysis and logs in work storage.

Reopen the project and validate it. Repeat the [video review](references/production.md#review-picture-and-sound-together) on the actual export, including lead-ins and tails around changed cuts. Check the render at every seam and title fade, the start and finish, excluded content, orientation, stabilization, brightness, musical accents, duration, decoded frame count and A/V sync. Verify audio levels and listen when available. Correct problems and rerender. State any material review limitation.

Deliver direct links and the runtime. If requested or revising an already authorized LAN collection, update its player, poster, duration, cache versions and download. Limit access to the intended local network and final media. Verify playback, seeking and download integrity. Keep new projects local by default.

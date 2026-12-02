# Lessons from the first video (automatic mahjong table)

Each item is something that went wrong or that the user flagged, why it happened, and what to do instead.
Read this before building the scene and again before the final render.

## What the user pushed back on (fix these before showing a preview)

| Feedback | Cause | Do this instead |
|---|---|---|
| "Stuff close to us is in focus but most things are out of focus" | f/2.8 at real metric scale on 2-30 cm subjects gives millimetres of depth of field | Default `fstop` 8-11 in `camera_for`. Use shallow focus (f/4-6) only on a deliberate hero macro, and always set `focus` to the subject |
| "Weird cut / fast camera change going into the spinning disc" | Shot B started on its own pose while shot A was somewhere else | Every shot eases in from the previous shot's live camera (`TIN`, 0.7-1.0 s). Only use `TIN 0` where one keyed `hermite` path spans both shots |
| "Camera moving too fast to a different position" | Big moves squeezed into one word's duration | No more than one major move per shot. Spread a move over 0.8-1.5 s with `eio`/`sm`. Prefer a slow drift (a few cm/s) to a reframe |
| "Magnet wheel physics look janky" | Objects teleported between path segments, or speed jumped | Make every motion C1-continuous: derive position from one continuous parameter (arc length, angle) and ease its speed. Never switch paths without matching position and velocity |
| "Tiles randomly go backwards on the belt at the end of the shot" | A conveyor parameter computed as `t - t0` was clamped or re-based when the belt stopped, so it ran backwards | Conveyor and rotation parameters must be monotonic in t. When something stops, freeze the parameter at its stop value (`min(t, t_stop)`) |
| "The hands are overlapping" | Two hands driven toward the same centre point | Give each hand its own lane (x offset, yaw), stop it short of the centre, and check the closest approach in stills at the peak time |
| "Weird window artifact that flickers" | Thin, distant, high-contrast geometry (lattice slats) aliasing and z-fighting from frame to frame | Keep fine repeating detail away from the far background, separate coplanar surfaces by at least 1 cm, and measure frame-to-frame differences in still holds (see the QA section) |
| "Make the room more visually interesting" | A bare floor and void behind the hero | Build a real set: walls with panelling, shelves of props, practical lights (lamps, neon, lanterns), and secondary furniture out of focus. Keep it darker and less saturated than the hero |
| "Weird whirring noise in the background" | A continuous `hum:` motor-drone cue under the middle 24 s, about 12 dB below the mix | Don't put continuous drones or beds under the narration. Use short, event-tied cues only (clack, tap, tick, whoosh, brief washes). `hum:` is still in mix.py but should stay unused unless the user asks for it |
| "The final shot looks good" | A slow pull-back to a high 3/4 diorama with the reveal colour glowing | Reuse this ending: pull back and up over 1.5-2 s, then drift slowly under the last line |

## EEVEE and Blender (5.x, headless, macOS)

- **Crashes in `render_read_result`.** Changing a material's `default_value` per frame recompiles shaders, and EEVEE crashes after a few hundred frames. Drive every animated shader value with `ShotScene.wire()` / `setp()`, which use view-layer attributes. Never toggle `hide_viewport` per frame; use `show()` (`hide_render`). Even so, crashes still happen occasionally, so always render through `run_frames.py`, which relaunches and resumes.
- **Motion blur samples subframes before frame 0.** If `t < 0` falls through to the last shot, frame 0 is a smear. The base handler clamps `t >= 0`; keep `shot()` clamped too.
- **Colour.** Use AgX with the "Punchy" look and exposure -0.6. Saturated hero colours wash out to cream under AgX plus strong key light, so pick deeper base colours than you think (gold `#E8A800`, not `#FFD34A`) and keep the key light near 70 W.
- **X-ray / ghosted cabinets.** Use BLENDED materials with an alpha attribute. A solid shell casting opaque shadows makes the interior black: make the shell hollow (separate panels) and give the ghosted surfaces transparent shadows.
- **Speed (1080x1920, M-series Mac).**

  | Setting | Seconds per frame | Note |
  |---|---|---|
  | 40 spp, full-res ray tracing | ~15 | |
  | 24 spp, `RT_SCALE=2` | ~9 | The default; no visible loss |
  | 16 spp, 1 shadow ray | ~4.5 | Visible grain |
  | Preview: 40%, 12 spp | ~1 | |

  A 36 s video is about 1100 frames, which takes about 2.5 hours at the default. Tell the user the estimate before starting, and run `tools/progress.sh <id>` in a Terminal tab.
- **Frame numbering.** `make.sh` renders to `END + 2.4 s` so the end card has room. `END` is the last word's end time plus `END_PAD`.

## Voiceover and timing

- Whisper splits hyphenated numbers ("thirty" + "-four"); `voiceover.py` merges tokens that start with "-". If a key word is a number, check `data/<id>/heard.json`.
- Whisper sometimes stamps a short word's start at the beginning of the pause before it ("So" at 26.08 s when the sound starts at 26.78 s). `voiceover.py` snaps this, but only when there is at most 0.1 s of sound followed by at least 0.3 s of silence. Check the beats of short sentence-opening words.
- After importing, print `matched` (it should be close to 100%) and look at any beat word that the alignment had to interpolate.
- The animation re-times to any recording, so the user can read naturally. Keep the script's beat words unchanged, or re-key `beats()`.
- The placeholder voice is macOS `say` (free). Use ElevenLabs only with the user's go-ahead, because it spends their credits. Only spend them on videos the user has approved.

## QA before sending anything

- **Contact sheets.** `tools/sheet.sh out.jpg 6 frame1.png frame2.png ...` numbers the thumbnails. Make one sheet per shot boundary (5 frames before and 5 after) and one per beat word.
- **Flicker check on holds.** Compute the mean absolute difference between consecutive frames in a static stretch. Anything above about 1 (on a 0-255 scale) in a hold is a flicker to hunt down.
  ```bash
  ffmpeg -i out/<id>/<id>.mp4 -vf "select='between(t,30,33)',tblend=all_mode=difference,signalstats" -f null - 2>&1 | grep YAVG
  ```
- **Camera continuity.** Plot or print the camera position per frame. There should be no step larger than about 3x the median step.
- **Captions.** Read `out/<id>/captions.json`. Check for lone words, captions ending on "the/a/to/and", and captions that stay up across a long pause.
- **Audio.** Check that the output is 48 kHz stereo (mix.py forces it; loudnorm otherwise outputs 96 kHz mono). Check the narration peak and that loudness is close to -14 LUFS (mix.py applies loudnorm). Make sure no sound cue lands in the middle of a word on a beat that has no visual action.
- With ultracode on, have independent reviewer agents watch the finished file frame by frame (glitches, sync, mix) before delivery, and fix what they confirm.

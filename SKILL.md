---
name: zack-explainer
description: Make a Zack D. Films style 3D explainer short (vertical 1080x1920, about 30 s) in headless Blender. It covers a researched mechanism, an abrupt mid-action opening line, continuous cinematic camera moves keyed to the narration's words, bold captions, synthesized sound effects and a brand end card. Use this whenever the user wants a "how X actually works" short, a Zack D. Films / zackdfilms-style video, a 3D animated explainer of a machine, gadget, historical system or process, a promo short built from a 3D model, or wants to re-time, re-voice or re-render one of these videos, even if they don't name the style.
---

# Zack D. Films style 3D explainer shorts

This skill packages the pipeline that produced the automatic-mahjong-table short. A video is one Python scene in which every object and the camera are a pure function of time `t`. Beats are keyed to the narration's word timings, so swapping a placeholder voice for the user's recording re-times the whole animation.

```
script.json --tts.py / voiceover.py--> data/<id>/timeline.json + narration.wav
videos/<id>/scene.py (ShotScene) --blender render.py--> out/<id>/beats.json, frames
frames --comp/comp.mjs (captions + end card)--> <id>.silent.mp4
beats --videos/<id>/sfx.py + tools/mix.py--> <id>.mp4
```

Read these before starting. They hold the hard-won knowledge:
- `references/style_bible.md`: a frame-by-frame study of two Zack D. Films shorts.
  - §1 covers the script, §2 the camera, §3 voice sync, §4 the look and §5 captions.
  - §8 is the mahjong shot plan, kept as a worked example.
- `references/lessons.md`: everything the user pushed back on, plus the EEVEE crash and colour fixes, render speeds and QA checks. Read it before animating and again before the final render.
- `examples/autotable/`: the finished first video.
  - `scene.py` is about 1100 lines of shots, mechanism and camera.
  - Also `table.py` (the model), `sfx.py`, `script.json`, `VOICEOVER_SCRIPT.md` and `mechanism_final.md`, the verified research brief.
  - It predates the template, so its paths differ (`studio/…`, a single hard-coded id). Use it for patterns, not as code to run.

## 0. Project setup

Videos live in a project folder, not in the skill. If the user has no project yet, ask where to put one, then run:

```bash
bash <skill-dir>/scripts/new_project.sh <project-dir>
```

This copies `template/` and runs `setup.sh`.
- `setup.sh` checks for Blender, ffmpeg and node.
- It builds `.venv` with numpy, soundfile and mlx-whisper.
- It installs Playwright Chromium for the captions.
- It downloads the CC0 Human Base Meshes bundle for realistic hands. Set `NO_HANDS=1` to skip that download.

Smoke-test with `./preview.sh demo 20 4` (about 1 min). The demo is also the smallest complete example of a scene.

Layout:
- `videos/<id>/`: script.json, scene.py, sfx.py and any model modules.
- `data/<id>/`: narration and timeline (generated).
- `out/<id>/`: stills, frames, logs and mp4s.
- `brand.json`: end card name, tagline, CTA, icon and colours. Set `"endcard": false` for no end card.
- `blender/`: lib.py (materials, boxes, lights, camera, AgX render setup), anim.py (ShotScene base), hands.py, render.py and run_frames.py.

The default brand is the user's app, Mahjong Dojo. Its end-card rules:
- The CTA reads "Try it free for 7 days", never just "free".
- Don't name the NMJL anywhere.

## 1. Research the mechanism

A Zack-style video works because the mechanism is true and specific. Find out exactly how the thing works before writing a word:
- what each part is called;
- the order of operations;
- counts and dimensions;
- what is hidden inside.

Use several sources (patents, teardown videos, manuals) and resolve conflicts between them. With ultracode on, run a research workflow with independent verification. Write `notes/<id>_mechanism.md` with the steps, real dimensions and sources. `examples/autotable/mechanism_final.md` shows the depth needed. If something can't be verified, choose the most likely version and tell the user it's a guess.

## 2. Write the script (show the user before building)

Rules (style bible §1):
- **Opening.** The first words are the procedure, already in motion, as an abrupt surprising line. Mahjong: "The tiles get pushed into the center before they drop onto a spinning disc…". Never open with a title, a question or "Did you know".
- **Structure.**
  - Use 3-5 sentences, one stage of the mechanism each.
  - Chain them with connectives (then / before / which / until / so). Each connective is a camera event.
  - Use flat, matter-of-fact present tense ("the tiles get…"), or past-habitual "would" for historical systems.
- **Length.** About 3 words per second, 25-36 s, 75-100 words.
- **Ending.** Withhold the most surprising fact for the last sentence: a twist ("the wall that rises next isn't the tiles you just pushed in") or a clean payoff.

Write `videos/<id>/script.json` (format in `template/videos/demo/script.json`; per-line `pause` sets gaps for the placeholder voice). Then list the **beat words** that shots and actions key on. Give the user the script and the shot plan, and get their approval before modelling.

## 3. Plan the shots

Write the shot list as a table: shot name, start word, camera move, action, emissive highlight. Camera grammar (style bible §2):
- one continuous virtual camera, with no hard cuts;
- one major move per shot, landing on its beat word;
- a crane or dive on the connective words;
- macro push-ins for the hidden part;
- X-ray or ghosted shells to show insides;
- a pull-back diorama for the ending.

Shots are windows `[start, end)` in seconds, built from word times minus about 0.1 s, so a move lands just as the word is heard.

## 4. Build the model and the set

- **Scale.** Use real metric scale (lens, depth of field and motion blur all behave correctly). Use `lib.rounded_box` bevels everywhere, because sharp edges read as CG.
- **Detail.** Model what the camera will see in macro: fasteners, seams, cable runs, labels.
- **The room.** A bare void reads as cheap, so build a real, lived-in set. Use practical lights, props and out-of-focus secondary furniture, kept darker and less saturated than the hero.
- **Look-dev.** Render stills at 30-50% resolution and 8-16 samples, and make contact sheets:
  ```bash
  blender -b --python blender/render.py -- <id> stills 0.5,3.2,7.9 40 16
  tools/sheet.sh out/<id>/sheet.jpg 6 out/<id>/stills/*.png
  ```
  Look at every still yourself before showing anything.
- **Hands.** For hands or people, use `blender/hands.py` (the realistic CC0 hand plus a sleeve). Procedural skin-modifier hands looked like mitts.

## 5. Animate (`videos/<id>/scene.py`)

Subclass `anim.ShotScene` (see the demo) and implement four methods:
- `beats()`: `self.B` from `self.tl.at(line, "word")`, `self.shots`, and `B["END"] = last word end + END_PAD`.
- `build()`: the models, lights and `self.make_camera()`.
- `update(t)`: the pose of everything at time t.
- `camera_for(t, name, s0, s1)`: returns `(pos, look, lens, roll, focus, fstop)`.

The base class takes care of the frame handler (with motion-blur subframes and `t >= 0`) and of easing every shot in from the previous camera over `TIN[name]` seconds. Use `hermite()` for multi-key paths and `wire()`/`setp()` for anything that glows or fades.

Rules that came straight from user feedback (details in lessons.md):
- **Focus.** Keep most of the frame in focus: f/8-11 by default.
- **Camera speed.** Ease every shot in (TIN 0.7-1.0 s). Keep moves slow; never jump the camera.
- **Smooth motion.** Every motion must be continuous in position and velocity. Mechanisms run on one monotonic parameter, so nothing ever runs backwards when it stops.
- **Hands.** Keep hands and moving parts out of each other. Check the closest approach in stills.
- **Flicker.** Keep thin, high-contrast, repeating detail out of the far background.
- **Pure functions.** `update(t)` must not depend on the previous frame, because frames render out of order and Blender is relaunched after crashes.

## 6. Preview and iterate with the user

```bash
.venv/bin/python tools/tts.py <id>     # free placeholder voice (macOS say); estimated word timings
./preview.sh <id>                      # 40%, 12 spp, about 1 s/frame -> out/<id>/preview.mp4
```

Watch it yourself first. Make shot-boundary contact sheets and run the flicker check from lessons.md. Then send `preview.mp4` and ask for notes. Expect two or three rounds. Delete `out/<id>/frames` after scene changes, because the runner skips frames that already exist.

## 7. Voiceover

- **The user's own recording (the usual path).** Write `out/<id>/VOICEOVER_SCRIPT.md`; copy the format of `examples/autotable/VOICEOVER_SCRIPT.md`. It holds the exact lines, delivery notes (flat, quick, about 3 words/s, no lead-in), the list of beat words to keep unchanged, and accepted file formats.
  - Send the file, then wait. **Don't start the final render until the user's recording arrives.**
  - Import it with `.venv/bin/python tools/voiceover.py <id> <file>`. Check the "matched" percentage and `data/<id>/heard.json` for beat words.
- **ElevenLabs.** `tools/tts.py <id> --eleven` (Adam voice, cached per line). Only use it after the user approves, because it spends their credits. It needs `ELEVENLABS_API_KEY` from the environment or the project `.env`. Never go looking through dotfiles or the keychain for keys.

## 8. Final render

Tell the user the estimate first: frames = (END + 2.4) × 30, at about 9 s per frame with the defaults. A 33 s video takes about 2.5 hours.

Run it in the background:
```bash
./make.sh <id> --vo <recording>       # or: ./make.sh <id>  (reuses data/<id>/ timeline)
./tools/progress.sh <id>              # live one-line bar with ETA; run it in a Terminal tab for the user
```

`make.sh` runs these steps:
1. Import the narration.
2. Compute the beats.
3. Render the frames through the crash-tolerant runner (24 spp, half-res ray tracing via `RT_SCALE=2`).
4. Write the sound cues (`videos/<id>/sfx.py`, `def cues(B, EC, cue, r)`; kinds: clack, tap, tick, chime, low, whoosh, `wash:<dur>`; avoid `hum:<dur>`, because the user disliked a background motor drone).
5. Composite the captions and end card.
6. Mix to -14 LUFS, producing `out/<id>/<id>.mp4`.

Music is optional. Write `data/<id>/music.json` with `{"file", "delay", "skip", "gain_db", "duck_db", "fade_out"}` and re-run `tools/mix.py <id>`; this only remixes, so nothing re-renders. Find the song's biggest hit (an onset right after a quiet gap) and pick `delay`/`skip` so the hit lands on the video's biggest camera move. Keep the music 10-15 dB under the voice and let it duck under speech (`duck_db` 4).

It is resumable: re-running skips finished frames. If the narration timing or the scene changed since the last run, delete `out/<id>/final_frames_<pct>` first, or old frames will be reused. If the user wants it faster:
- `--spp 16` with `SHADOW_RAYS=1` takes about 4.5 s per frame but shows grain.
- Lower `--pct` makes a smaller video.

## 9. QA and delivery

Before sending, check the finished mp4 for:
- glitches at every shot boundary;
- flicker in holds;
- caption chunks in `out/<id>/captions.json`;
- that each beat action lands on its word;
- the audio level and that the sound cues make sense.

With ultracode on, run independent frame-by-frame reviewers and fix what they confirm, re-rendering only the affected frames (delete them and re-run `make.sh`). Then send the video with a short summary of what's in it.

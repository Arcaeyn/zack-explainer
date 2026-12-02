# zack-explainer

A [Claude Code](https://claude.com/claude-code) skill for making Zack D. Films style 3D explainer shorts in headless Blender. Each short is a vertical 1080x1920 "how X actually works" video, about 30 seconds long, with:

- an abrupt line that starts mid-action;
- continuous cinematic camera moves keyed to the narration's words;
- bold captions;
- synthesized sound effects;
- a brand end card.

Each video is one Python scene in which every object and the camera are a pure function of time. Beats are keyed to word timings, so swapping the placeholder voice for a real recording re-times the whole animation.

```
script.json --tts / voiceover--> word timeline
scene.py (Blender, EEVEE) --render--> frames (crash-tolerant, resumable)
frames --Playwright--> captions + end card
beats --sfx + mix--> final mp4
```

## Install

```bash
git clone https://github.com/Arcaeyn/zack-explainer ~/.claude/skills/zack-explainer
```

Then ask Claude Code something like *"make a Zack D. Films style video about how a revolving door works"*.

## Requirements

- macOS on Apple Silicon. Whisper runs through `mlx-whisper`, and the placeholder voice is macOS `say`.
- Blender 4.2 or later (tested on 5.3), ffmpeg, Node.js and Python 3.
- Optional: an ElevenLabs API key, for AI narration instead of your own recording.

## Start a project by hand

```bash
bash ~/.claude/skills/zack-explainer/scripts/new_project.sh ~/videos/explainers
cd ~/videos/explainers
./preview.sh demo 20 4                                # smoke test: ~1 min low-res preview
./make.sh demo --vo my_recording.mp3                  # final build -> out/demo/demo.mp4
./tools/progress.sh demo                              # live progress bar with ETA
```

Edit `brand.json` to change the end card: name, tagline, call-to-action, icon and colours. Set `"endcard": false` to leave it out.

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The process Claude follows: research, script, shot plan, model, animate, preview, voiceover, final render, QA |
| `references/style_bible.md` | Frame-by-frame study of the style: script arc, camera grammar, picture-voice sync, look and captions |
| `references/lessons.md` | Pitfalls and fixes: focus, camera continuity, EEVEE crashes, colour, flicker, render speeds, QA checks |
| `template/` | The pipeline copied into each project: Blender helpers, the `ShotScene` animation base, renderer, voiceover alignment, captions and end card, sound mixer and a demo video |
| `examples/autotable/` | The first finished video, "How an automatic mahjong table works": scene, model, sound cues and research brief. It predates the template, so it serves as reference code rather than something to run |

## License

The code and docs are released under the MIT License (see `LICENSE`). Two exceptions:

- The Inter fonts keep their SIL Open Font License.
- The Mahjong Dojo name and app icon in the default `brand.json` and `template/comp/assets/icon.png` are not covered by the MIT License. Replace them with your own brand.

## Credits

- **Fonts:** Inter and Inter Tight, under the SIL Open Font License (`template/comp/fonts/LICENSE-Inter.txt`).
- **Hands:** the realistic hand comes from Blender Studio's CC0 [Human Base Meshes](https://www.blender.org/download/demo/asset-bundles/) bundle, downloaded by `setup.sh` rather than stored in this repo.
- **Style:** the style is studied from Zack D. Films shorts for reference only. No footage from them is included.

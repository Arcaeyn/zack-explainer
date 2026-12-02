"""Import a recorded voiceover: python tools/voiceover.py <id> <audio file>
Transcribes with Whisper (word timestamps), maps the words onto the script lines, and writes
data/<id>/narration.wav + timeline.json in the same format as tts.py, so every animation beat re-times to it."""
import json, re, subprocess, sys, tempfile, difflib
from pathlib import Path
import numpy as np, soundfile as sf
import mlx_whisper

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
vid, src = sys.argv[1], sys.argv[2]
spec = json.loads((ROOT / "videos" / vid / "script.json").read_text())
out = ROOT / "data" / vid
out.mkdir(parents=True, exist_ok=True)
# normalize audio: mono 44.1k, trim leading/trailing silence, small lead-in, peak -1 dB
with tempfile.TemporaryDirectory() as d:
    w = Path(d) / "a.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", str(SR),
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse",
                    str(w)], check=True)
    a, _ = sf.read(w, dtype="float32")
LEAD = 0.25
a = np.concatenate([np.zeros(int(LEAD * SR), "float32"), a, np.zeros(int(0.3 * SR), "float32")])
a = a / (np.abs(a).max() or 1) * 0.89
sf.write(out / "narration.wav", a, SR)
r = mlx_whisper.transcribe(str(out / "narration.wav"), path_or_hf_repo="mlx-community/whisper-small.en-mlx", word_timestamps=True,
                           initial_prompt=" ".join(l["text"] for l in spec["lines"]))
heard = [(w["word"].strip(), w["start"], w["end"]) for s in r["segments"] for w in s["words"]]
# merge split tokens like "thirty" + "-four"
merged = []
for w in heard:
    if merged and w[0].startswith("-"):
        p_ = merged.pop(); merged.append((p_[0] + w[0], p_[1], w[2]))
    else:
        merged.append(w)
heard = merged
# short words that Whisper stretched across a pause: snap the start to the actual sound onset
win = int(0.02 * SR)
rms = np.array([np.sqrt(np.mean(a[i:i + win] ** 2)) for i in range(0, len(a) - win, win)])
th = max(0.01, np.percentile(rms, 60) * 0.25)
fixed = []
for w, s_, e_ in heard:
    if e_ - s_ > 0.45 and len(re.sub(r"[^a-z]", "", w.lower())) <= 4:
        i0, i1 = int(s_ / 0.02), int(e_ / 0.02)
        seg_ = rms[i0:i1] > th
        onset = None
        # Whisper grabbed the pause before the word: at most ~0.1 s of sound (a tail/breath), then >= 0.3 s silence, then the word
        j = 0
        while j < len(seg_) and seg_[j]:
            j += 1
        k = j
        while k < len(seg_) and not seg_[k]:
            k += 1
        if j <= 5 and (k - j) >= 15 and k < len(seg_):
            onset = (i0 + k) * 0.02
        if onset is not None and onset < e_ - 0.05:
            s_ = onset
    fixed.append((w, s_, e_))
heard = fixed
norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
# align script words to heard words; unmatched script words get interpolated times
script = [(li, wd) for li, l in enumerate(spec["lines"]) for wd in l["text"].split()]
A = [norm(w) for _, w in script]; Bw = [norm(w[0]) for w in heard]
sm = difflib.SequenceMatcher(a=A, b=Bw, autojunk=False)
times = [None] * len(script)
for blk in sm.get_matching_blocks():
    for k in range(blk.size):
        times[blk.a + k] = heard[blk.b + k][1:]
known = [i for i, t in enumerate(times) if t]
matched = len(known) / len(script)
for i in range(len(times)):
    if times[i] is None:
        lo = max([j for j in known if j < i], default=None); hi = min([j for j in known if j > i], default=None)
        if lo is None: times[i] = (times[hi][0] - 0.3 * (hi - i), times[hi][0] - 0.3 * (hi - i) + 0.2)
        elif hi is None: times[i] = (times[lo][1] + 0.3 * (i - lo), times[lo][1] + 0.3 * (i - lo) + 0.2)
        else:
            f = (i - lo) / (hi - lo); s_ = times[lo][1] + f * (times[hi][0] - times[lo][1]); times[i] = (s_, s_ + 0.15)
lines = []
for li, l in enumerate(spec["lines"]):
    ws = [{"w": wd, "s": round(times[i][0], 3), "e": round(times[i][1], 3)} for i, (lj, wd) in enumerate(script) if lj == li]
    lines.append({"i": li, "id": l.get("id", str(li)), "text": l["text"], "start": ws[0]["s"], "end": ws[-1]["e"], "words": ws})
tl = {"id": vid, "engine": "voiceover", "source": str(src), "duration": round(len(a) / SR, 3), "lines": lines}
(out / "timeline.json").write_text(json.dumps(tl, indent=1))
json.dump([{"w": w, "s": s_, "e": e_} for w, s_, e_ in heard], open(out / "heard.json", "w"))
print(f"{vid}: {tl['duration']:.1f}s, {matched:.0%} of script words matched")
print("heard:", " ".join(w[0] for w in heard))

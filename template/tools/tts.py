"""Narration -> data/<id>/narration.wav + timeline.json (line and word timings).

  python tools/tts.py v1                 # free placeholder voice (macOS `say`), word timings estimated
  python tools/tts.py v1 --eleven        # ElevenLabs, real word timings. Needs ELEVENLABS_API_KEY (env or .env)

ElevenLabs lines are cached by text + voice + settings in tools/cache/, so re-running never pays twice for the same line.
"""
import base64, hashlib, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
LEAD_IN = 0.35
PLACEHOLDER_VOICE = "Reed (English (US))"
# "Adam" - Radio Announcer, ElevenLabs voice library. Override with ELEVEN_VOICE_ID if your library copy has another id.
ELEVEN_VOICE = os.environ.get("ELEVEN_VOICE_ID", "wBXNqKUATyqu0RtYt25i")
ELEVEN_MODEL = os.environ.get("ELEVEN_MODEL", "eleven_multilingual_v2")
SETTINGS = {"stability": 0.42, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}


def api_key():
    k = os.environ.get("ELEVENLABS_API_KEY")
    env = ROOT / ".env"
    if not k and env.exists():
        for ln in env.read_text().splitlines():
            if ln.startswith("ELEVENLABS_API_KEY="):
                k = ln.split("=", 1)[1].strip().strip('"')
    if not k:
        sys.exit("ELEVENLABS_API_KEY is not set (env or .env in the project folder)")
    return k


def load(path):
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != SR:
        n = int(len(a) * SR / sr)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype("float32")
    return a


def trim(a, thr=0.004):
    idx = np.where(np.abs(a) > thr)[0]
    if not len(idx):
        return a, 0.0
    s, e = max(0, idx[0] - 200), min(len(a), idx[-1] + 2000)
    return a[s:e], s / SR


def estimate_words(text, dur):
    words = text.split()
    w = [len(x) + (6 if re.search(r"[.,?!…:;]$", x) else 0) + 2 for x in words]
    tot, t, out = sum(w), 0.0, []
    for x, k in zip(words, w):
        d = dur * k / tot
        out.append({"w": x, "s": round(t, 3), "e": round(t + d * 0.85, 3)})
        t += d
    return out


def say_line(text, rate):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "l.aiff"
        subprocess.run(["say", "-v", PLACEHOLDER_VOICE, "-r", str(rate), "-o", str(f), text], check=True)
        a, off = trim(load(f))
    return a, estimate_words(text, len(a) / SR)


def eleven_line(text, prev, nxt, key):
    h = hashlib.sha1(json.dumps([text, prev, nxt, ELEVEN_VOICE, ELEVEN_MODEL, SETTINGS]).encode()).hexdigest()[:16]
    cache = ROOT / "tools" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    cj = cache / f"{h}.json"
    if not cj.exists():
        body = {"text": text, "model_id": ELEVEN_MODEL, "voice_settings": SETTINGS}
        if prev: body["previous_text"] = prev
        if nxt: body["next_text"] = nxt
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}/with-timestamps?output_format=mp3_44100_128",
            data=json.dumps(body).encode(), headers={"xi-api-key": key, "content-type": "application/json"})
        with urllib.request.urlopen(req) as r:
            cj.write_text(r.read().decode())
        print("  eleven:", text[:60])
    d = json.loads(cj.read_text())
    mp3 = cache / f"{h}.mp3"
    mp3.write_bytes(base64.b64decode(d["audio_base64"]))
    wav = cache / f"{h}.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", str(SR), "-ac", "1", str(wav)], check=True)
    a = load(wav)
    al = d["alignment"]
    chars, cs, ce = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, s0, e0 = [], "", None, None
    for ch, s, e in zip(chars, cs, ce):
        if ch.isspace():
            if cur: words.append({"w": cur, "s": s0, "e": e0})
            cur, s0 = "", None
            continue
        if s0 is None: s0 = s
        cur += ch; e0 = e
    if cur: words.append({"w": cur, "s": s0, "e": e0})
    a2, off = trim(a)
    for w in words:
        w["s"] = round(max(0, w["s"] - off), 3); w["e"] = round(max(0, w["e"] - off), 3)
    return a2, words


def check_voice(key):
    """Free call: confirm the voice id before spending credits. Falls back to searching the library for 'Adam' radio."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/voices/{ELEVEN_VOICE}", headers={"xi-api-key": key})) as r:
            v = json.loads(r.read())
        print(f"voice: {v.get('name')} ({ELEVEN_VOICE}) {v.get('labels', {})}")
        return True
    except urllib.error.HTTPError as e:
        print(f"voice {ELEVEN_VOICE} not found in your account ({e.code}). Library matches for 'Adam radio':")
        q = urllib.request.Request("https://api.elevenlabs.io/v1/shared-voices?search=adam%20radio&page_size=10", headers={"xi-api-key": key})
        with urllib.request.urlopen(q) as r:
            for v in json.loads(r.read()).get("voices", []):
                print(f"  {v.get('voice_id')}  {v.get('name')}  {v.get('descriptive') or ''} {v.get('use_case') or ''}")
        print("Add the one you want to My Voices, then: ELEVEN_VOICE_ID=<id> python tools/tts.py <video> --eleven")
        return False


def main():
    vid = sys.argv[1]
    if "--check" in sys.argv:
        sys.exit(0 if check_voice(api_key()) else 1)
    eleven = "--eleven" in sys.argv
    spec = json.loads((ROOT / "videos" / vid / "script.json").read_text())
    lines = spec["lines"]
    key = api_key() if eleven else None
    if eleven and not check_voice(key):
        sys.exit(1)
    out = ROOT / "data" / vid
    out.mkdir(parents=True, exist_ok=True)
    pieces, tl, t = [np.zeros(int(LEAD_IN * SR), "float32")], [], LEAD_IN
    for i, ln in enumerate(lines):
        text = ln["text"]
        if eleven:
            prev = lines[i - 1]["text"] if i else None
            nxt = lines[i + 1]["text"] if i + 1 < len(lines) else None
            a, words = eleven_line(text, prev, nxt, key)
        else:
            a, words = say_line(text, spec.get("rate", 182))
        dur = len(a) / SR
        tl.append({"i": i, "id": ln.get("id", str(i)), "text": text, "start": round(t, 3), "end": round(t + dur, 3),
                   "words": [{"w": w["w"], "s": round(t + w["s"], 3), "e": round(t + w["e"], 3)} for w in words]})
        pieces.append(a)
        gap = ln.get("pause", spec.get("pause", 0.32))
        pieces.append(np.zeros(int(gap * SR), "float32"))
        t += dur + gap
    audio = np.concatenate(pieces)
    peak = np.abs(audio).max() or 1
    audio = audio / peak * 0.89
    sf.write(out / "narration.wav", audio, SR)
    timeline = {"id": vid, "engine": "eleven" if eleven else "placeholder", "duration": round(len(audio) / SR, 3), "lines": tl}
    (out / "timeline.json").write_text(json.dumps(timeline, indent=1))
    print(f"{vid}: {len(tl)} lines, {timeline['duration']:.1f}s narration ({timeline['engine']})")


if __name__ == "__main__":
    main()

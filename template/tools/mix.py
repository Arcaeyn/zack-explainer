"""Mix narration + synthesized sound cues (+ optional music from data/<id>/music.json), mux onto the silent render.

  python tools/mix.py v1  ->  out/v1/v1.mp4
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
SR = 44100


def env(n, decay):
    t = np.arange(n) / SR
    return np.exp(-t / decay)


def bandnoise(n, lo, hi, rng):
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def clack(rng, bright=1.0):
    """Hard tile-on-tile click: a noisy transient plus two short resonances."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    f1, f2 = rng.uniform(2100, 2800) * bright, rng.uniform(3600, 4600) * bright
    body = 0.55 * np.sin(2 * np.pi * f1 * t) * env(n, 0.012) + 0.3 * np.sin(2 * np.pi * f2 * t) * env(n, 0.008)
    hit = bandnoise(n, 1500, 9000, rng) * env(n, 0.004)
    return (body + 0.8 * hit) * 0.6


def tap(rng):
    """A tile set down on felt: soft, low, short."""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(700, 950)
    s = 0.5 * np.sin(2 * np.pi * f * t) * env(n, 0.015) + 0.5 * bandnoise(n, 300, 3500, rng) * env(n, 0.01)
    return s * 0.55


def tick(rng):
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    return 0.35 * np.sin(2 * np.pi * 1850 * t) * env(n, 0.006)


def chime(rng):
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * t) * env(n, d) for f, a, d in [(1046.5, 0.5, 0.5), (1568, 0.25, 0.35), (2093, 0.12, 0.25)])
    return s * 0.28 * np.minimum(1, t / 0.004)


def low(rng):
    """Soft low hit for big reveals."""
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    f = 55 * np.exp(-t * 1.5)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return 0.6 * np.sin(ph) * env(n, 0.35) * np.minimum(1, t / 0.01)


def whoosh(rng, dur=0.45):
    n = int(dur * SR)
    t = np.arange(n) / SR
    shape = np.sin(np.pi * t / dur) ** 2
    return 0.18 * bandnoise(n, 400, 5000, rng) * shape


def wash(rng, dur):
    """Tiles being shuffled: many quiet overlapping clacks."""
    n = int(dur * SR)
    out = np.zeros(n + SR)
    k = int(dur * 34)
    for _ in range(k):
        at = int(rng.uniform(0, dur) * SR)
        c = clack(rng, rng.uniform(0.75, 1.05)) * rng.uniform(0.12, 0.38)
        out[at:at + len(c)] += c
    t = np.arange(len(out)) / SR
    fade = np.minimum(1, t / 0.3) * np.clip((dur + 0.15 - t) / 0.4, 0, 1)
    return out * fade


def hum(rng, dur):
    """Motor whir inside the table: low tone + gear buzz + soft noise, faded in and out."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    wob = 1 + 0.01 * np.sin(2 * np.pi * 0.7 * t)
    s = 0.35 * np.sin(2 * np.pi * 92 * wob * t) + 0.18 * np.sin(2 * np.pi * 184 * wob * t) + 0.06 * np.sign(np.sin(2 * np.pi * 46 * t))
    s += 0.12 * bandnoise(n, 200, 1800, rng)
    fade = np.minimum(1, t / 0.25) * np.clip((dur - t) / 0.3, 0, 1)
    return 0.22 * s * fade


def load_music(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def smooth(x, sec):
    n = max(1, int(sec * SR))
    return np.convolve(x, np.ones(n) / n, "same")


def music_bed(cfg, voice, total):
    """Music track under the narration. music.json keys:
      file, delay (s into the video the song starts), skip (s cut from the song's start), gain_db (overall level),
      duck_db (extra dip while the voice is speaking), fade_in, fade_out (s)."""
    m = load_music(ROOT / cfg["file"])
    m = m[int(cfg.get("skip", 0.0) * SR):]
    out = np.zeros((total, 2))
    d = int(cfg.get("delay", 0.0) * SR)
    n = min(len(m), total - d)
    out[d:d + n] = m[:n]
    t = np.arange(total) / SR
    fi, fo = cfg.get("fade_in", 0.05), cfg.get("fade_out", 1.5)
    end = total / SR - 0.5   # the mix runs 0.5 s past the video; fade out by the video's last frame
    g = np.clip((t - cfg.get("delay", 0.0)) / max(fi, 1e-3), 0, 1) * np.clip((end - t) / fo, 0, 1)
    # duck under the voice: smoothed voice envelope -> gain dip, quick attack, slow release
    v = np.zeros(total); v[:min(total, len(voice))] = np.abs(voice[:total])
    active = (smooth(v, 0.08) > 0.02).astype(float)
    duck = 10 ** (-cfg.get("duck_db", 4.0) / 20)
    dk = 1 - (1 - duck) * np.clip(smooth(active, 0.35) * 1.6, 0, 1)
    return out * (g * dk * 10 ** (cfg.get("gain_db", -10.0) / 20))[:, None]


def main():
    vid = sys.argv[1]
    out = ROOT / "out" / vid
    meta = json.loads((out / "sfx.json").read_text())
    data = ROOT / "data" / vid
    nar, sr = sf.read(data / "narration.wav", dtype="float32")
    assert sr == SR
    total = int((meta["duration"] + 0.5) * SR)
    mix = np.zeros(total)
    mix[:min(total, len(nar))] += nar[:total]
    fx = np.zeros(total)
    rng = np.random.default_rng(3)
    for c in meta["sfx"]:
        typ, g, at = c["type"], c.get("gain", 1), int(c["t"] * SR)
        if typ.startswith("wash:"):
            s = wash(rng, float(typ.split(":")[1]))
        elif typ.startswith("hum:"):
            s = hum(rng, float(typ.split(":")[1]))
        else:
            s = {"clack": lambda: clack(rng), "tap": lambda: tap(rng), "tick": lambda: tick(rng), "chime": lambda: chime(rng),
                 "low": lambda: low(rng), "whoosh": lambda: whoosh(rng)}[typ]()
        s = s[: max(0, total - at)]
        fx[at:at + len(s)] += s * g
    mix += fx * 0.55
    st = np.stack([mix, mix], axis=1)
    mj = data / "music.json"
    if mj.exists() and "--no-music" not in sys.argv:
        st += music_bed(json.loads(mj.read_text()), nar, total)
    st /= max(1.0, np.abs(st).max() / 0.95)
    wav = out / "mix.wav"
    sf.write(wav, st.astype("float32"), SR)
    final = out / f"{vid}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out / f"{vid}.silent.mp4"), "-i", str(wav),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
                    "-shortest", "-movflags", "+faststart", str(final)], check=True)
    print("final ->", final)


if __name__ == "__main__":
    main()

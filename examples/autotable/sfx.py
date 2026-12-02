"""Sound cues for the automatic-table short, keyed to the same beats as the animation (out/autotable/beats.json)."""
import json, random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "autotable"
B = json.load(open(OUT / "beats.json"))["beats"]
EC = float(sys.argv[1]) if len(sys.argv) > 1 else B["END"]
DUR = EC + 2.4
r = random.Random(5)
S = []
cue = lambda t, k, g=1.0: S.append({"t": round(t, 3), "type": k, "gain": g})
# push: tiles sliding on felt, a few dropping into the hole
cue(0.0, "wash:%.2f" % (B["before"] + 0.1), 0.55)
for i in range(7):
    cue(B["center"] - 0.25 + i * 0.13 + r.uniform(-0.03, 0.03), "clack", 0.45)
# dive: whoosh through the hole, tiles raining onto the disc, motor hum inside
cue(B["before"] - 0.35, "whoosh", 1.0)
cue(B["drop"] - 0.1, "wash:%.2f" % (B["where"] - B["drop"] + 0.5), 0.9)
cue(B["drop"], "hum:%.2f" % (B["so"] - B["drop"] + 0.2), 0.8)
# flip: taps as tiles turn, the hero flip is a crisp clack; magnets reveal
for i in range(12):
    cue(B["flip"] - 0.1 + i * (B["same"] - B["flip"] + 0.1) / 12 + r.uniform(-0.04, 0.04), "tap", 0.6)
cue(B["flip"] + 0.28, "clack", 0.9)
cue(B["magnets"] - 0.02, "tick", 0.6)
cue(B["magnet"] - 0.02, "chime", 0.45)
# wheels: crane whoosh on "Then", ticks for the four wheels, clacks for each pick
cue(B["then"] - 0.15, "whoosh", 0.9)
for k in range(4):
    cue(B["four"] - 0.02 + 0.11 * k, "tick", 0.7)
for i in range(4):
    cue(B["pick"] + 0.05 + i * 0.42, "clack", 0.55)
# belt ride + pull out
cue(B["each"] - 0.12, "whoosh", 0.7)
# counter: a tick per count, chime at 34, then tiles sliding back
c0, c1 = B["counting"] - 0.02, B["t34"]
for m in range(7):
    cue(c0 + (m + 1) * (c1 - c0) / 7, "tick", 0.75)
cue(c1, "chime", 0.6)
cue(c1 + 0.15, "low", 0.35)  # belt stops: side is full
# stacking: two real-time cycles then the fast build
cyc = (B["pairs"] + 0.35 - B["stacked"] + 0.1) / 2
for j in range(2):
    t0 = B["stacked"] - 0.1 + j * cyc
    cue(t0 + 0.05 * cyc, "tap", 0.8); cue(t0 + 0.32 * cyc, "clack", 0.8); cue(t0 + 0.78 * cyc, "clack", 0.6)
n = 15
for j in range(n):
    cue(B["pairs"] + 0.35 + (B["long"] + 0.25 - B["pairs"] - 0.35) * (j / n) ** 0.8, "clack", 0.45)
cue(B["parked"] - 0.3, "whoosh", 0.6)
# rise: last tiles in, console drops, walls rise and lock flush
for i in range(4):
    cue(B["so"] - 0.6 + i * 0.15, "clack", 0.45)
cue(B["so"] + 0.15, "tap", 0.9)
cue(B["wall"] - 0.05, "low", 0.8)
cue(B["next"] + 0.1, "clack", 1.0)
cue(B["isnt"] - 0.1, "whoosh", 0.5)
# final: reveal + the other set churning below
cue(B["its"] - 0.05, "whoosh", 0.7)
cue(B["other"] - 0.05, "chime", 0.5)
cue(B["shuffled"] - 0.2, "wash:%.2f" % (EC - B["shuffled"] + 0.4), 0.35)
cue(EC + 0.1, "chime", 0.4)
json.dump({"duration": DUR, "sfx": sorted(S, key=lambda c: c["t"])}, open(OUT / "sfx.json", "w"), indent=1)
print(len(S), "cues, duration", round(DUR, 2))

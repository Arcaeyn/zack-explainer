"""Sound cues keyed to the scene's beats:  python tools/sfx.py <id> <endcard_start>  -> out/<id>/sfx.json
Each video supplies videos/<id>/sfx.py with  def cues(B, EC, cue, r):  calling cue(t, kind, gain).
Kinds (synthesized in tools/mix.py): clack tap tick chime low whoosh  wash:<dur>  hum:<dur>"""
import json, random, sys, importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
vid = sys.argv[1]
OUT = ROOT / "out" / vid
B = json.load(open(OUT / "beats.json"))["beats"]
EC = float(sys.argv[2]) if len(sys.argv) > 2 else B["END"]
TAIL = float(sys.argv[3]) if len(sys.argv) > 3 else 2.4
S = []
cue = lambda t, k, g=1.0: S.append({"t": round(max(0.0, t), 3), "type": k, "gain": g})
spec = importlib.util.spec_from_file_location("vsfx", ROOT / "videos" / vid / "sfx.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.cues(B, EC, cue, random.Random(5))
json.dump({"duration": EC + TAIL, "sfx": sorted(S, key=lambda c: c["t"])}, open(OUT / "sfx.json", "w"), indent=1)
print(len(S), "cues, duration", round(EC + TAIL, 2))

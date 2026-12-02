def cues(B, EC, cue, r):
    cue(B["drops"] + 0.25, "clack", 0.8)
    cue(B["snaps"] + 0.1, "clack", 1.0)
    cue(B["then"] - 0.15, "whoosh", 0.8)
    cue(B["rolls"], "wash:0.8", 0.3)
    cue(B["other"], "chime", 0.4)
    cue(EC + 0.1, "chime", 0.4)

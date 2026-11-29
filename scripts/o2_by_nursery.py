"""O2 attendance judged by nursery (relay item C, 2026-11-28; plan-occupations "Rung C,
rounds 4-7"). Per round and arm: the mean over nurseries of each nursery's mean attendance
(the raced hall entries' "optional"), its SE, and the paired brains-minus-control gap by
nursery index (n0..n5 share seeds across arms), plus the round-to-round gain.

    python scripts/o2_by_nursery.py runs/o2-loopC-2d.json runs/o2-loopC-4d.json
"""
import json, sys
import numpy as np
for path in sys.argv[1:]:
    s = json.load(open(path)); print(path)
    prev = None
    for rec in s["rounds"]:
        if rec["round"] == 0: continue
        per = {}
        for b in rec["brains"]:
            arm, _, nk = b["nursery"].split(" ")
            per.setdefault(arm, {}).setdefault(nk, []).append(b["optional"])
        m = {a: {k: float(np.nanmean(v)) for k, v in d.items()} for a, d in per.items()}
        def ms(a):
            x = np.array(list(m[a].values())); return x.mean(), x.std(ddof=1) / np.sqrt(len(x))
        (bm, bse), (cm, cse) = ms("brains"), ms("control")
        gaps = [m["brains"][k] - m["control"][k] for k in m["brains"] if k in m["control"]]
        gain = "" if prev is None else f" gain {bm - prev:+.3f}"
        prev = bm
        print(f"  r{rec['round']}: brains {bm:.3f}+-{bse:.3f}  control {cm:.3f}+-{cse:.3f}  "
              f"gap {np.mean(gaps):+.3f} (brains ahead in {sum(g > 0 for g in gaps)}/{len(gaps)} nurseries){gain}")

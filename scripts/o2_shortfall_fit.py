"""O2 shortfall fit (docs/plan-occupations.md "Shortfall results"): which
measure puts the hunger arm and the reward arm on one curve?

Reads the floor probe's runs/o2-shortfall.json and runs/o2-shortfall-base.json,
fits hunger collapses, all collapses and the selection differential against
the starving share and the mean lowest nutrient through the hunger arm and
the base, and prints how far the reward arm lands from each line.

    python scripts/o2_shortfall_fit.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import o2_floor as floor  # noqa: E402

rows = []
for name in ("runs/o2-shortfall.json", "runs/o2-shortfall-base.json"):
    saved = json.loads((ROOT / name).read_text())
    for g in saved["groups"]:
        cells = [c for c in saved["cells"] if c["group"] == g]
        s = floor.summarize(cells)
        arm = "reward" if "rewards" in g else ("base" if "x0.02" in g else "hunger")
        hunger_share = s["cause_shares"].get("nutrient_starve", np.nan)
        rows.append(dict(group=g, arm=arm, starving=s["starving"], thin=s["thin"], low=s["low_nutrient"],
                         body=s["body"], collapse=s["collapse_rate"], hunger_collapse=s["collapse_rate"] * hunger_share,
                         hunger_share=hunger_share, diff=s["diff_both"], rho_rate=s["rho_within_rate"],
                         fed=None))

print(f"{'group':38s} {'arm':6s} {'starving':>9s} {'thin':>7s} {'low':>6s} {'body':>6s} {'collapse':>9s} "
      f"{'hunger col':>10s} {'diff':>8s}")
for r in rows:
    print(f"{r['group'][:38]:38s} {r['arm']:6s} {r['starving']:9.4f} {r['thin']:7.4f} {r['low']:6.3f} {r['body']:6.3f} "
          f"{r['collapse']:9.3f} {r['hunger_collapse']:10.3f} {r['diff']:+8.4f}")

fit_rows = [r for r in rows if r["arm"] in ("hunger", "base")]
test_rows = [r for r in rows if r["arm"] == "reward"]
for x in ("starving", "low"):
    for y in ("hunger_collapse", "collapse", "diff"):
        X = np.array([r[x] for r in fit_rows])
        Y = np.array([r[y] for r in fit_rows])
        a, b = np.polyfit(X, Y, 1)
        r2 = 1 - ((Y - (a * X + b)) ** 2).sum() / ((Y - Y.mean()) ** 2).sum()
        res = [(r[y] - (a * r[x] + b)) for r in test_rows]
        rel = [(r[y] - (a * r[x] + b)) / (a * r[x] + b) for r in test_rows] if y != "diff" else None
        print(f"\n{y} ~ {x}: fit on hunger arm + base, R^2 {r2:.3f}; reward arm residuals "
              + ", ".join(f"{v:+.3f}" for v in res)
              + (" (" + ", ".join(f"{v:+.0%}" for v in rel) + " of the line)" if rel else ""))

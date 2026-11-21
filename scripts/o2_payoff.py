"""O2 payoff of attendance, read within each nursery (plan-occupations O2
"Payoff results", 2026-11-20). Reads `o2_floor.py` outputs (per-life records)
and reports, per file and per nursery averaged:
- quarter gaps: (low-attendance quarter - high quarter) / the nursery's sd,
  for collapse rate, starving, body, lowest nutrient, lifetime (a positive
  rate gap = high attenders collapse less);
- Spearman of attendance with each, within nursery;
- the selection differential within nursery (offspring + hall copies), and
  how many nurseries it is positive in; hall members' attendance minus mean.
`o2_floor`'s own report pools lives across nurseries, which mixes in
differences between nurseries (the correction in the plan); read this one.

    python scripts/o2_payoff.py runs/o2-payoff-harder-2d.json runs/o2-floor-ladder.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from o2_floor import spearman  # noqa: E402

KEYS = ("rate", "starving", "body", "low_nutrient", "lifetime")
MIN_LIVES = 20


def within(cells: list[dict]) -> dict:
    """Per-nursery payoff numbers, averaged over nurseries with MIN_LIVES lives."""
    gaps = {k: [] for k in KEYS}
    rhos = {k: [] for k in KEYS}
    diffs, hall = [], []
    for c in cells:
        lives = c["lives"]
        if len(lives) < MIN_LIVES:
            continue
        a = np.array([x["attendance"] for x in lives])
        lo, hi = a <= np.quantile(a, 0.25), a >= np.quantile(a, 0.75)
        for k in KEYS:
            v = np.array([x[k] for x in lives], float)
            sd = v.std()
            gaps[k].append((v[lo].mean() - v[hi].mean()) / sd if sd else np.nan)
            rhos[k].append(spearman(a, v))
        w = np.array([x["offspring"] + x["copies"] for x in lives], float)
        diffs.append((w * a).sum() / w.sum() - a.mean() if w.sum() else np.nan)
        h = np.array([x["hall"] for x in lives])
        hall.append(a[h > 0].mean() - a.mean() if h.sum() else np.nan)
    d = np.array(diffs, float)
    return {"nurseries": len(diffs), "diff": float(np.nanmean(d)) if d.size else np.nan,
            "diff_up": int((d > 0).sum()), "hall": float(np.nanmean(hall)) if hall else np.nan,
            "gap": {k: float(np.nanmean(v)) for k, v in gaps.items()},
            "rho": {k: float(np.nanmean(v)) for k, v in rhos.items()}}


def main() -> None:
    for path in sys.argv[1:]:
        saved = json.loads(Path(path).read_text())
        for group in saved["groups"]:
            s = within([c for c in saved["cells"] if c["group"] == group])
            print(f"{Path(path).name} | {group}: {s['nurseries']} nurseries, differential {s['diff']:+.4f} "
                  f"({s['diff_up']} up), hall minus mean {s['hall']:+.4f}")
            for k in KEYS:
                print(f"    {k:12s} gap/sd (low - high) {s['gap'][k]:+.2f}   rho {s['rho'][k]:+.3f}")


if __name__ == "__main__":
    main()

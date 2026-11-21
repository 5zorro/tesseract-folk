"""M2's goals read from an `m3_ladder.py` CSV (plan-occupations O2 "M2
recheck", 2026-11-21): does each nursery pool still pass M2 under the rules
that run was made with?

Per source (mean over seeds), against `ladder.py`'s goals: collapses below
the same dimension's scratch worlds, lowest nutrient >= MIN_NUTRIENT, diet >=
min_diet(dims), food types per life >= MIN_TYPES, and "seeks diet" (approach
excess above 0 in every world and above scratch, paired by seed). m3_ladder
reads its measures over the whole run, ladder.py over its scoring window, so
the two are close, not equal.

    python scripts/m2_verdict.py runs/m2-recheck-plain.csv runs/m2-recheck-o2.csv
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ladder import MIN_NUTRIENT, MIN_TYPES, min_diet  # noqa: E402
from m3_ladder import read, short  # noqa: E402


def mean(rows: list[dict], key: str) -> float:
    vals = [r[key] for r in rows if not math.isnan(r[key])]
    return float(np.mean(vals)) if vals else math.nan


def verdicts(rows: list[dict]) -> list[dict]:
    """One line per (dims, source) other than scratch."""
    out = []
    for dims in sorted({r["dims"] for r in rows}):
        mine = [r for r in rows if r["dims"] == dims]
        scratch = {r["seed"]: r for r in mine if r["source"] == "scratch"}
        for source in sorted({r["source"] for r in mine} - {"scratch"}):
            cell = [r for r in mine if r["source"] == source]
            paired = [r["approach_excess"] - scratch[r["seed"]]["approach_excess"]
                      for r in cell if r["seed"] in scratch]
            line = {"dims": dims, "source": source, "runs": len(cell),
                    "collapses": mean(cell, "collapse_rate"),
                    "scratch_collapses": mean(list(scratch.values()), "collapse_rate"),
                    "min_nutrient": mean(cell, "min_nutrient"), "diet": mean(cell, "diet_diversity"),
                    "types": mean(cell, "zone_types_per_life"), "excess": mean(cell, "approach_excess"),
                    "excess_vs_scratch": float(np.nanmean(paired)) if paired else math.nan}
            line["goals"] = {
                "collapses": line["collapses"] < line["scratch_collapses"],
                "nutrient": line["min_nutrient"] >= MIN_NUTRIENT,
                "diet": line["diet"] >= min_diet(dims),
                "types": line["types"] >= MIN_TYPES,
                "seeks diet": all(r["approach_excess"] > 0 for r in cell) and line["excess_vs_scratch"] > 0,
            }
            out.append(line)
    return out


def main() -> None:
    for path in sys.argv[1:]:
        print(f"== {Path(path).name} (goals: nutrient >= {MIN_NUTRIENT}, types >= {MIN_TYPES}, "
              f"diet >= 2D {min_diet(2)} / 4D {min_diet(4)})")
        print(f"{'dims':>4} {'source':16s} {'collapses':>15s} {'lowest':>6s} {'diet':>5s} {'types':>5s} "
              f"{'excess':>7s} {'vs scr':>7s}  failed")
        for v in verdicts(read(Path(path))):
            failed = [k for k, ok in v["goals"].items() if not ok]
            print(f"{v['dims']:>4} {short(v['source']):16s} {v['collapses']:6.3f} vs {v['scratch_collapses']:5.3f} "
                  f"{v['min_nutrient']:6.3f} {v['diet']:5.3f} {v['types']:5.2f} {v['excess']:+7.3f} "
                  f"{v['excess_vs_scratch']:+7.3f}  {', '.join(failed) or 'none (passes M2)'}")


if __name__ == "__main__":
    main()

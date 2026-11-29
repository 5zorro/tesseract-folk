"""Mean pairwise weight distance of a race loop's kept pools, round by round (relay item Z,
2026-11-29: the neuroevolution expert's check of whether Z3's 4D pools sat past 4D's crossover
break, docs/research-tuning.md "A crossover child breaks"). Distance is `o2_race_loop.distance`
(|a - b| over the mean of |a| and |b|, every net's weights). Needs the loop's nursery snapshots.

    python scripts/pool_distance.py runs/relay-Z/z3-4d.json runs/o2-loopZ-4d.json --arm brains
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from m3_ladder import ROOT  # noqa: E402
from o2_race_loop import ARMS, build_pool, distance  # noqa: E402


def mean_distance(brains: list) -> float:
    d = [distance(a, b) for a, b in itertools.combinations(brains, 2)]
    return float(np.mean(d)) if d else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csvs", nargs="+")
    ap.add_argument("--arm", choices=ARMS, default="brains")
    a = ap.parse_args()
    for csv in a.csvs:
        saved = json.loads((ROOT / csv).read_text())
        cells = []
        for rec in saved["rounds"]:
            try:
                pool = build_pool(rec["kept"][a.arm], rec["paths"])
            except FileNotFoundError:
                cells.append(f"r{rec['round']} missing")
                continue
            cells.append(f"r{rec['round']} {mean_distance([e['brain'] for e in pool]):.2f}")
        print(f"{csv} ({a.arm} kept pools): " + ", ".join(cells))


if __name__ == "__main__":
    main()

"""O2 step 2 (docs/plan-occupations.md, "Calibration on two measures"): from a
calibration grid to the wild food and wage that give a target hardness.

Hardness is two numbers read from the naive M2 pools (5zorro, 2026-11-19):
- **normalized starving:** starving per life over the never-eater ceiling
  (`o2_calibrate.ceiling`), which puts 2D and 4D on one scale;
- **fed to mate:** the share of adults at `reproduce_min_mass`.
Each grid cell's means are interpolated (bilinear in log2 wild food and
wage) over a fine mesh inside the range where starving still rises
(--min-food per dimension), and the mesh point nearest the target (errors
scaled by --tolerance) is the setting. The report also gives the spread of
settings within tolerance: a wide spread means the two knobs act almost as
one there, and noise moves the answer a lot.

    python scripts/o2_target.py --targets 0.25,0.22 0.35,0.08
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import Config  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_calibrate import ceiling  # noqa: E402


def bilinear(xs: np.ndarray, ys: np.ndarray, z: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """z[i, j] at (xs[i], ys[j]) (both ascending), read at points (x, y) inside the grid."""
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    j = np.clip(np.searchsorted(ys, y) - 1, 0, len(ys) - 2)
    tx = (x - xs[i]) / (xs[i + 1] - xs[i])
    ty = (y - ys[j]) / (ys[j + 1] - ys[j])
    return ((1 - tx) * (1 - ty) * z[i, j] + tx * (1 - ty) * z[i + 1, j]
            + (1 - tx) * ty * z[i, j + 1] + tx * ty * z[i + 1, j + 1])


def surfaces(rows: list[dict], min_food: float) -> tuple[np.ndarray, np.ndarray, dict]:
    """Per-cell means of normalized starving and fed to mate, on (log2 food, wage)."""
    rows = [r for r in rows if r["food"] >= min_food]
    foods = sorted({r["food"] for r in rows})
    wages = sorted({r["wage"] for r in rows})
    out = {}
    for key in ("norm", "fed"):
        z = np.full((len(foods), len(wages)), np.nan)
        for a, f in enumerate(foods):
            for b, w in enumerate(wages):
                here = [r for r in rows if r["food"] == f and r["wage"] == w]
                if key == "norm":
                    z[a, b] = np.mean([r["starving_life"] / ceiling(Config(nutrient_decay=r["nutrient_decay"],
                                                                           **r.get("set", {}))) for r in here])
                else:
                    z[a, b] = np.mean([r["fed"] for r in here])
        out[key] = z
    return np.log2(foods), np.array(wages, float), out


def solve(xs, ys, z: dict, target: tuple[float, float], tolerance: tuple[float, float], steps: int = 301) -> dict:
    """The mesh point nearest the target, and the spread of points within tolerance."""
    gx, gy = np.meshgrid(np.linspace(xs[0], xs[-1], steps), np.linspace(ys[0], ys[-1], steps), indexing="ij")
    x, y = gx.ravel(), gy.ravel()
    norm, fed = bilinear(xs, ys, z["norm"], x, y), bilinear(xs, ys, z["fed"], x, y)
    err = np.hypot((norm - target[0]) / tolerance[0], (fed - target[1]) / tolerance[1])
    k = int(np.argmin(err))
    near = err <= 1.0
    spread = ({"food": [float(2 ** x[near].min()), float(2 ** x[near].max())],
               "wage": [float(y[near].min()), float(y[near].max())], "points": int(near.sum())}
              if near.any() else None)
    return {"food": float(2 ** x[k]), "wage": float(y[k]), "norm": float(norm[k]), "fed": float(fed[k]),
            "error": float(err[k]), "within": spread}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grid", default="runs/o2-calibrate-grid.json")
    ap.add_argument("--targets", nargs="+", default=["0.25,0.22", "0.35,0.08"],
                    help="normalized starving,fed to mate pairs")
    ap.add_argument("--min-food", nargs="+", default=["2=0.005", "4=0.002"],
                    help="per dimension: the lowest wild food where starving still rises")
    ap.add_argument("--tolerance", type=float, nargs=2, default=[0.03, 0.02], metavar=("NORM", "FED"))
    a = ap.parse_args()
    rows = json.loads((ROOT / a.grid).read_text())["rows"]
    floors = {int(k): float(v) for k, v in (s.split("=") for s in a.min_food)}
    for t in a.targets:
        target = tuple(float(v) for v in t.split(","))
        print(f"\ntarget: normalized starving {target[0]:.2f}, fed to mate {target[1]:.0%}")
        for dims in sorted({r["dims"] for r in rows}):
            xs, ys, z = surfaces([r for r in rows if r["dims"] == dims], floors.get(dims, 0.0))
            s = solve(xs, ys, z, target, tuple(a.tolerance))
            w = s["within"]
            spread = (f"within tolerance: food x{w['food'][0]:.4g}-{w['food'][1]:.4g}, wage {w['wage'][0]:.2f}-"
                      f"{w['wage'][1]:.2f}" if w else "nothing within tolerance")
            print(f"  {dims}D: food x{s['food']:.4g} wage {s['wage']:.2f} -> normalized {s['norm']:.3f}, "
                  f"fed {s['fed']:.3f} (error {s['error']:.2f}); {spread}")


if __name__ == "__main__":
    main()

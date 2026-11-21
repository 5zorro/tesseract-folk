"""O2 long-term race (5zorro, 2026-11-20: "lets do the long term test"): does a
nursery that jumped keep a good hall of fame as it runs on, and do its
siblings ever jump later?

Each nursery (`--nurseries`, one world) continues under its own rules for
--extra ticks, saved every --every ticks (`--out`; kept if already there),
and every checkpoint's hall of fame, the starting snapshot's included, is
raced the o2_race way on the same shared scenarios (clonal worlds). Report:
per nursery and checkpoint, the hall's mean race attendance, the share of
its entries above the starting checkpoint's group median, its best entry,
fed to mate and collapses.

    python scripts/o2_longterm.py --nurseries "snapshots/o2a-harder-2d/*-a-n*" --csv runs/o2-long-2d.json
    python scripts/o2_longterm.py --report-only --csv runs/o2-long-2d.json
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim.snapshot import load_snapshot, save_snapshot  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import SEED_BASE, play, world_of  # noqa: E402


def checkpoint(out: Path, path: Path, plus: int) -> Path:
    return out / f"{path.name}-plus{plus}"


def run_on(task: tuple) -> list[str]:
    """Continue one nursery, saving each checkpoint (kept ones are reused)."""
    path, out, extra, every = task
    path, out = Path(path), Path(out)
    wanted = list(range(every, extra + 1, every))
    if all(checkpoint(out, path, p).exists() for p in wanted):
        return [f"kept {path.name}"]
    sim = load_snapshot(path, log_every=1000)
    for plus in wanted:
        sim.run(every)
        save_snapshot(sim, checkpoint(out, path, plus))
    return [f"ran {path.name} to +{extra}"]


def report(saved: dict) -> None:
    rows = saved["rows"]
    print(f"settings: { {k: v for k, v in saved['settings'].items() if k != 'nurseries'} }")
    brains = {}
    for r in rows:
        brains.setdefault((r["nursery"], r["entry"]), []).append(r)
    mean = {k: {m: float(np.nanmean([r[m] for r in v])) for m in ("optional", "fed", "collapses")}
            for k, v in brains.items()}
    start = [v["optional"] for (n, _), v in mean.items() if n.endswith("@+0")]
    median = float(np.nanmedian(start))
    print(f"starting group median attendance {median:.3f}")
    names = sorted({n.rsplit("@", 1)[0] for n, _ in brains})
    pluses = sorted({int(n.rsplit("@+", 1)[1]) for n, _ in brains})
    print(f"{'nursery':48s} " + " ".join(f"{'+' + str(p // 1000) + 'k':>27s}" for p in pluses))
    print(f"{'':48s} " + " ".join(f"{'attend  >med  best   fed':>27s}" for _ in pluses))
    for n in names:
        cells = []
        for p in pluses:
            here = [v for (m, _), v in mean.items() if m == f"{n}@+{p}"]
            if not here:
                cells.append(f"{'-':>27s}")
                continue
            o = np.array([v["optional"] for v in here])
            cells.append(f"{o.mean():7.3f} {np.mean(o > median):5.0%} {o.max():5.2f} "
                         f"{np.mean([v['fed'] for v in here]):5.2f}")
        print(f"{n[-48:]:48s} " + " ".join(f"{c:>27s}" for c in cells))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nurseries", nargs="+", default=[])
    ap.add_argument("--extra", type=int, default=60_000)
    ap.add_argument("--every", type=int, default=30_000)
    ap.add_argument("--out", default="snapshots/o2-long")
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=1200)
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--csv", default="runs/o2-long.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    paths = sorted({Path(p) for spec in a.nurseries for p in glob.glob(str(ROOT / spec))})
    if not paths:
        ap.error("no nurseries matched")
    world = world_of(paths[0])
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    seeds = [SEED_BASE + k for k in range(a.scenarios)]
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        for msgs in pool.map(run_on, [(str(p), str(out), a.extra, a.every) for p in paths]):
            print(" ", *msgs, flush=True)
        races = [(f"{p.name}@+0", str(p), world, seeds, a.ticks, a.founders) for p in paths]
        races += [(f"{p.name}@+{plus}", str(checkpoint(out, p, plus)), world, seeds, a.ticks, a.founders)
                  for p in paths for plus in range(a.every, a.extra + 1, a.every)]
        print(f"racing {len(races)} halls of fame x {a.scenarios} scenarios", flush=True)
        rows = [r for part in pool.map(play, races) for r in part]
    saved = {"settings": vars(a), "rows": rows}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()

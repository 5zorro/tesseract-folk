"""O2 floor probe (docs/plan-occupations.md, after rung A): at the top-up
floor, does attendance decide who gets into the next generation?

Continues each trained rung A nursery (o2_rung_a's snapshots, 2D and 4D pool
n100 as the contrast) for --ticks under its own rules, and records:
- **every finished life** (died during the probe, at least --min-ticks
  optional-half ticks on shift): its attendance in the optional half,
  collapses per 1,000 ticks (what the top-up tournament scores), offspring,
  whether its life entered the hall of fame, and the top-up copies made from
  its hall entry;
- **why it collapses:** the share of its probe ticks on a cell whose stink is
  above `stink_threshold` (it hurts there), and its mean lowest nutrient;
- **where new NPCs came from:** births, copies of hall-of-fame entries
  (attributed by `source`), copies of the living (not attributable).
Reported as Spearman correlations of attendance with each outcome, and the
selection differential: mean attendance weighted by the next generation each
life produced (offspring + attributed copies) minus the plain mean.

    python scripts/o2_floor.py
    python scripts/o2_floor.py --report-only
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import work  # noqa: E402
from sim.population import ORIGINS  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import ROOT  # noqa: E402

BIRTH, COPY, CROSS = ORIGINS.index("birth"), ORIGINS.index("copy"), ORIGINS.index("cross")
OUTCOMES = (("collapse rate", "rate"), ("offspring", "offspring"), ("in hall", "hall"), ("copies", "copies"),
            ("in stink", "stink"), ("low nutr", "low_nutrient"))


def rank(x: np.ndarray) -> np.ndarray:
    """Ranks, ties averaged (for Spearman without scipy)."""
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    r[order] = np.arange(len(x), dtype=float)
    for v in np.unique(x):
        tie = x == v
        if tie.sum() > 1:
            r[tie] = r[tie].mean()
    return r


def spearman(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(rank(a), rank(b))[0, 1])


class Lives:
    """Per-life records of one world, read after each tick."""

    def __init__(self, sim, min_ticks: int):
        self.sim, self.min_ticks = sim, min_ticks
        self.cells = np.array([c for c, _ in sim.posts], dtype=np.int64)
        self.starts = np.array([t for _, t in sim.posts], dtype=np.int64)
        self.opt = {}                       # id -> [optional ticks, within reach]
        self.last = {}                      # id -> (lifetime, collapses, offspring) as last seen
        self.exposure = {}                  # id -> [probe ticks, ticks in stink, sum of lowest nutrient]
        self.seen = set(int(i) for i in sim.pop.id[sim._by_id(sim.pop.live(sim.index))])
        self.lives: list[dict] = []
        self.copies: dict[int, int] = {}    # hall entry id -> top-up copies made from it
        self.new = {"birth": 0, "hall copy": 0, "living copy": 0, "other": 0}

    def after_tick(self) -> None:
        sim, P, cfg = self.sim, self.sim.pop, self.sim.cfg
        live = sim._by_id(P.live(sim.index))
        ids = P.id[live]
        for slot, i in zip(live.tolist(), ids.tolist()):
            if i in self.seen:
                continue
            self.seen.add(i)
            origin, source = int(P.origin[slot]), int(P.source[slot])
            if origin == BIRTH:
                self.new["birth"] += 1
            elif origin in (COPY, CROSS):
                if source >= 0:
                    self.new["hall copy"] += 1
                    self.copies[source] = self.copies.get(source, 0) + 1
                else:
                    self.new["living copy"] += 1
            else:
                self.new["other"] += 1
        workers = live[P.post[live] >= 0]
        if workers.size:
            post = P.post[workers]
            offset = (sim.tick - self.starts[post]) % cfg.day_length
            optional = (offset < cfg.shift_length) & (offset >= work.forced_ticks(cfg))
            near = np.abs(wrapped_delta(P.pos[workers], self.cells[post], cfg.size)).sum(axis=1) <= 1
            for i, n in zip(P.id[workers[optional]].tolist(), near[optional].tolist()):
                rec = self.opt.setdefault(i, [0, 0])
                rec[0] += 1
                rec[1] += n
        over = sim.world.stink[tuple(P.pos[live].T)] > cfg.stink_threshold
        low = P.nutrients[live].min(axis=1)
        for i, o, n in zip(ids.tolist(), over.tolist(), low.tolist()):
            rec = self.exposure.setdefault(i, [0, 0, 0.0])
            rec[0] += 1
            rec[1] += o
            rec[2] += n
        now = set(ids.tolist())
        hall = {int(e.get("id", -1)) for e in sim.hall_of_fame}
        for i in [i for i in self.last if i not in now]:          # died this tick
            lifetime, collapses, offspring = self.last.pop(i)
            ticks, near = self.opt.pop(i, (0, 0))
            seen, stink, low = self.exposure.pop(i, (1, 0, float("nan")))
            if ticks >= self.min_ticks:
                self.lives.append({"id": i, "attendance": near / ticks, "rate": 1000.0 * collapses / max(lifetime, 1),
                                   "offspring": offspring, "hall": float(i in hall), "lifetime": lifetime,
                                   "stink": stink / seen, "low_nutrient": low / seen})
        self.last = dict(zip(ids.tolist(), zip(P.lifetime[live].tolist(), P.collapses[live].tolist(),
                                               P.offspring[live].tolist())))

    def finish(self) -> list[dict]:
        for life in self.lives:
            life["copies"] = self.copies.get(life["id"], 0)
        return self.lives


def probe(task: tuple) -> dict:
    path, ticks, min_ticks = task
    sim = load_snapshot(path, log_every=1000)
    lives = Lives(sim, min_ticks)
    for _ in range(ticks):
        sim.step()
        lives.after_tick()
    return {"nursery": Path(path).name, "dims": sim.cfg.dims, "lives": lives.finish(), "new": lives.new,
            "pop_end": len(sim.npcs)}


def summarize(cells: list[dict]) -> dict:
    lives = [life for c in cells for life in c["lives"]]
    new = {k: sum(c["new"][k] for c in cells) for k in cells[0]["new"]}
    a = np.array([life["attendance"] for life in lives])
    out = {"lives": len(lives), "new": new, "attendance": float(a.mean()) if a.size else float("nan")}
    for _, k in OUTCOMES:
        out[f"rho_{k}"] = spearman(a, [life[k] for life in lives])
    for name, key in (("births", ("offspring",)), ("hall copies", ("copies",)), ("both", ("offspring", "copies"))):
        w = np.array([sum(life[k] for k in key) for life in lives], float)
        out[f"diff_{name}"] = float((w * a).sum() / w.sum() - a.mean()) if w.sum() else float("nan")
    q = np.quantile(a, [0.25, 0.75]) if a.size else (np.nan, np.nan)
    for tag, mask in (("low", a <= q[0]), ("high", a >= q[1])):
        sub = [life for life, m in zip(lives, mask) if m]
        out[f"{tag}_q"] = {k: float(np.mean([life[k] for life in sub])) if sub else float("nan")
                           for _, k in OUTCOMES}
    return out


def report(saved: dict) -> None:
    print(f"settings: {saved['settings']}")
    for group in saved["groups"]:
        s = summarize([c for c in saved["cells"] if c["group"] == group])
        total = sum(s["new"].values())
        print(f"\n=== {group}: {s['lives']} finished lives, mean optional attendance {s['attendance']:.3f} ===")
        print("new NPCs: " + ", ".join(f"{k} {v} ({v / total:.0%})" for k, v in s["new"].items() if total))
        print("Spearman, attendance vs: " + ", ".join(f"{n} {s['rho_' + k]:+.3f}" for n, k in OUTCOMES))
        print("selection differential (weighted minus plain mean attendance): "
              + ", ".join(f"{n} {s['diff_' + n]:+.4f}" for n in ("births", "hall copies", "both")))
        for tag in ("low", "high"):
            print(f"  {tag} quarter of attendance: " + ", ".join(f"{n} {s[tag + '_q'][k]:.3g}" for n, k in OUTCOMES))
        for c in [c for c in saved["cells"] if c["group"] == group]:
            one = summarize([c])
            print(f"  {c['nursery'][-28:]}: lives {one['lives']}, pop end {c['pop_end']}, attendance "
                  f"{one['attendance']:.2f}, rho rate {one['rho_rate']:+.2f} offspring {one['rho_offspring']:+.2f}, "
                  f"new {c['new']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshots", default="snapshots/o2a")
    ap.add_argument("--ticks", type=int, default=20_000)
    ap.add_argument("--min-ticks", type=int, default=50)
    ap.add_argument("--csv", default="runs/o2-floor.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        report(json.loads(csv.read_text()))
        return
    paths = sorted(p for p in (ROOT / a.snapshots).iterdir() if "-a-n" in p.name
                   and (p.name.startswith("d2-") or "n100" in p.name))
    groups = {p: ("2D rung A" if p.name.startswith("d2-") else "4D n100 rung A") for p in paths}
    print(f"floor probe: {len(paths)} nurseries x {a.ticks} ticks", flush=True)
    tasks = sorted(((str(p), a.ticks, a.min_ticks) for p in paths), key=lambda t: "d2-" in Path(t[0]).name)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        cells = list(pool.map(probe, tasks))
    for c, t in zip(cells, tasks):
        c["group"] = groups[Path(t[0])]
    saved = {"settings": vars(a), "groups": sorted(set(groups.values())), "cells": cells}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()

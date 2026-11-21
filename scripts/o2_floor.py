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
  above `stink_threshold` (it hurts there), its mean lowest nutrient and body,
  and its shortfall: the share of ticks starving (lowest nutrient under
  `starving_threshold`) and thin (body under `min_body_mass`);
- **where new NPCs came from:** births, copies of hall-of-fame entries
  (attributed by `source`), copies of the living (not attributable).
Reported as Spearman correlations of attendance with each outcome, and the
selection differential: mean attendance weighted by the next generation each
life produced (offspring + attributed copies) minus the plain mean.

Levels (5zorro, 2026-11-19, "make the wild food scarcer and then ladder up
hunger"): --food sets wild food to x of the default growth rate and --hunger
multiplies each nursery's nutrient_decay, one group per hunger level
(set_rule on the loaded world; the rest of its rules stay). Equivalence
(5zorro, 2026-11-19): --scale-rewards k adds levels at hunger x 1 with wild
food and the wage both divided by k, to compare with hunger x k.

    python scripts/o2_floor.py
    python scripts/o2_floor.py --dims 2 --food 0.01 --hunger 1 1.25 1.5 2 3 --csv runs/o2-floor-ladder.json
    python scripts/o2_floor.py --dims 2 --food 0.01 --hunger 1.25 1.5 2 --scale-rewards 1.25 1.5 2 --csv runs/o2-floor-equivalence.json
    python scripts/o2_floor.py --snapshots snapshots/o2a-harder-4d --dims 4 --all-4d --csv runs/o2-payoff-harder-4d.json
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

from sim import Config, work  # noqa: E402
from sim.population import ORIGINS  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import ROOT  # noqa: E402

BIRTH, COPY, CROSS = ORIGINS.index("birth"), ORIGINS.index("copy"), ORIGINS.index("cross")
OUTCOMES = (("collapse rate", "rate"), ("offspring", "offspring"), ("in hall", "hall"), ("copies", "copies"),
            ("in stink", "stink"), ("low nutr", "low_nutrient"), ("body", "body"),
            ("starving", "starving"), ("thin", "thin"))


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
        self.exposure = {}                  # id -> [ticks, in stink, sum lowest nutrient, sum body, starving, thin]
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
        for i, o, n, b in zip(ids.tolist(), over.tolist(), low.tolist(), P.body[live].tolist()):
            rec = self.exposure.setdefault(i, [0, 0, 0.0, 0.0, 0, 0])
            rec[0] += 1
            rec[1] += o
            rec[2] += n
            rec[3] += b
            rec[4] += n < cfg.starving_threshold
            rec[5] += b < cfg.min_body_mass
        now = set(ids.tolist())
        hall = {int(e.get("id", -1)) for e in sim.hall_of_fame}
        for i in [i for i in self.last if i not in now]:          # died this tick
            lifetime, collapses, offspring = self.last.pop(i)
            ticks, near = self.opt.pop(i, (0, 0))
            seen, stink, low, body, starving, thin = self.exposure.pop(
                i, (1, 0, float("nan"), float("nan"), float("nan"), float("nan")))
            if ticks >= self.min_ticks:
                self.lives.append({"id": i, "attendance": near / ticks, "rate": 1000.0 * collapses / max(lifetime, 1),
                                   "offspring": offspring, "hall": float(i in hall), "lifetime": lifetime,
                                   "stink": stink / seen, "low_nutrient": low / seen, "body": body / seen,
                                   "starving": starving / seen, "thin": thin / seen})
        self.last = dict(zip(ids.tolist(), zip(P.lifetime[live].tolist(), P.collapses[live].tolist(),
                                               P.offspring[live].tolist())))

    def finish(self) -> list[dict]:
        for life in self.lives:
            life["copies"] = self.copies.get(life["id"], 0)
        return self.lives


def probe(task: tuple) -> dict:
    path, ticks, min_ticks, food, hunger, scale = task
    sim = load_snapshot(path, log_every=1000)
    if food is not None:
        sim.set_rule("food_growth_rate", round(Config().food_growth_rate * food, 10))
    if hunger != 1.0:
        sim.set_rule("nutrient_decay", sim.cfg.nutrient_decay * hunger)
    if scale != 1.0:                               # every reward / scale: wild food and the wage
        sim.set_rule("food_growth_rate", sim.cfg.food_growth_rate / scale)
        sim.set_rule("wage", sim.cfg.wage / scale)
    lives = Lives(sim, min_ticks)
    for _ in range(ticks):
        sim.step()
        lives.after_tick()
    causes: dict = {}
    for h in sim.stats.history:
        for k, v in h.items():
            if k.startswith("collapse_"):
                causes[k[9:]] = causes.get(k[9:], 0) + v
    return {"nursery": Path(path).name, "dims": sim.cfg.dims, "lives": lives.finish(), "new": lives.new,
            "pop_end": len(sim.npcs), "causes": causes}


def summarize(cells: list[dict]) -> dict:
    lives = [life for c in cells for life in c["lives"]]
    new = {k: sum(c["new"][k] for c in cells) for k in cells[0]["new"]}
    a = np.array([life["attendance"] for life in lives])
    out = {"lives": len(lives), "new": new, "attendance": float(a.mean()) if a.size else float("nan")}
    for _, k in OUTCOMES:
        out[f"rho_{k}"] = spearman(a, [life.get(k, np.nan) for life in lives])
    for name, key in (("births", ("offspring",)), ("hall copies", ("copies",)), ("both", ("offspring", "copies"))):
        w = np.array([sum(life[k] for k in key) for life in lives], float)
        out[f"diff_{name}"] = float((w * a).sum() / w.sum() - a.mean()) if w.sum() else float("nan")
    for k in ("rate", "offspring"):                 # within nursery, then averaged
        per = [spearman([x["attendance"] for x in c["lives"]], [x[k] for x in c["lives"]]) for c in cells]
        out[f"rho_within_{k}"] = float(np.nanmean(per)) if np.isfinite(per).any() else float("nan")
    out["collapse_rate"] = float(np.mean([life["rate"] for life in lives])) if lives else float("nan")
    for k in ("body", "starving", "thin", "low_nutrient"):
        out[k] = float(np.mean([life.get(k, np.nan) for life in lives])) if lives else float("nan")
    causes: dict = {}
    for c in cells:
        for k, v in c.get("causes", {}).items():
            causes[k] = causes.get(k, 0) + v
    total = sum(causes.values())
    out["cause_shares"] = {k: v / total for k, v in causes.items()} if total else {}
    q = np.quantile(a, [0.25, 0.75]) if a.size else (np.nan, np.nan)
    for tag, mask in (("low", a <= q[0]), ("high", a >= q[1])):
        sub = [life for life, m in zip(lives, mask) if m]
        out[f"{tag}_q"] = {k: float(np.mean([life.get(k, np.nan) for life in sub])) if sub else float("nan")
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


def ladder_table(saved: dict) -> None:
    print()
    print(f"{'group':34s} {'lives':>6s} {'births':>7s} {'collapse':>9s} {'attend':>7s} {'diff':>8s} "
          f"{'rho off':>8s} {'rho rate':>9s} {'low nutr lo/hi q':>17s} {'body':>6s} {'starving':>9s} {'thin':>6s} "
          f"{'hunger %':>9s} {'pop end':>8s}")
    for group in saved["groups"]:
        cells = [c for c in saved["cells"] if c["group"] == group]
        s = summarize(cells)
        total = sum(s["new"].values())
        births = s["new"]["birth"] / total if total else float("nan")
        print(f"{group:34s} {s['lives']:6d} {births:7.0%} {s['collapse_rate']:9.3f} {s['attendance']:7.3f} "
              f"{s['diff_both']:+8.4f} {s['rho_within_offspring']:+8.3f} {s['rho_within_rate']:+9.3f} "
              f"{s['low_q']['low_nutrient']:8.3f}/{s['high_q']['low_nutrient']:.3f} {s['body']:6.3f} "
              f"{s['starving']:9.4f} {s['thin']:6.4f} {s['cause_shares'].get('nutrient_starve', np.nan):9.0%} "
              f"{np.mean([c['pop_end'] for c in cells]):8.1f}")
    print("(collapse: per 1,000 ticks per life; diff: selection differential, all channels; "
          "rho: Spearman with attendance within nursery, averaged)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshots", default="snapshots/o2a")
    ap.add_argument("--ticks", type=int, default=20_000)
    ap.add_argument("--min-ticks", type=int, default=50)
    ap.add_argument("--dims", type=int, nargs="+", default=[2, 4], help="4 = pool n100 only (see --all-4d)")
    ap.add_argument("--all-4d", action="store_true", help="every 4D pool, not only n100")
    ap.add_argument("--food", type=float, default=None, help="wild food x the default (None: as trained)")
    ap.add_argument("--hunger", type=float, nargs="+", default=[1.0], help="x each nursery's nutrient_decay")
    ap.add_argument("--scale-rewards", type=float, nargs="*", default=[],
                    help="extra levels at hunger x 1 with wild food and wage / k")
    ap.add_argument("--csv", default="runs/o2-floor.json")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    csv = ROOT / a.csv
    if a.report_only:
        saved = json.loads(csv.read_text())
        report(saved)
        ladder_table(saved)
        return
    paths = sorted(p for p in (ROOT / a.snapshots).iterdir() if "-a-n" in p.name
                   and ((2 in a.dims and p.name.startswith("d2-"))
                        or (4 in a.dims and ("persist-n100" in p.name or (a.all_4d and "persist-n" in p.name)))))
    levels = a.food is not None or a.hunger != [1.0] or a.scale_rewards
    steps = [(h, 1.0) for h in a.hunger] + [(1.0, k) for k in a.scale_rewards]

    def group(p: Path, h: float, k: float) -> str:
        base = "2D rung A" if p.name.startswith("d2-") else ("4D rung A" if a.all_4d else "4D n100 rung A")
        if not levels:
            return base
        return f"{base}, hunger x{h:g}" + (f", rewards /{k:g}" if k != 1.0 else f", food x{a.food}")

    tasks = sorted(((str(p), a.ticks, a.min_ticks, a.food, h, k) for p in paths for h, k in steps),
                   key=lambda t: "d2-" in Path(t[0]).name)
    print(f"floor probe: {len(paths)} nurseries x {len(steps)} levels x {a.ticks} ticks", flush=True)
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        cells = list(pool.map(probe, tasks))
    for c, t in zip(cells, tasks):
        c["group"] = group(Path(t[0]), t[4], t[5])
    order = [group(p, h, k) for h, k in steps for p in paths]
    saved = {"settings": vars(a), "groups": list(dict.fromkeys(order)), "cells": cells}
    csv.parent.mkdir(parents=True, exist_ok=True)
    csv.write_text(json.dumps(saved, default=float))
    report(saved)
    ladder_table(saved)


if __name__ == "__main__":
    main()

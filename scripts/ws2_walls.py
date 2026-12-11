"""Relay item WS step WS2 (plan-wall-sense, archived: RELATIONSHIPS "Archived plans"): foragers on walls, with and without the wall sense.

A forager pool (an M2 nursery, the play world's brains) raced in clonal worlds (every founder runs one
pool entry; o2_race.clonal_world) in its own world (ladder.world at the dimension's "time" shape: 2D size
32, food radius 4; 4D size 10, radius 1.23), with Config.walls none or rooms and Config.wall_sight 0 or a
range. No posts, so no scripted walk: every move is a brain's own (gotchas "A brain's chosen action isn't
the action taken"; counted after the reaction queue, as done, not as chosen).

Per world: the founders' own collapses per 1,000 founder-ticks (item E1: pools that breed differently
crowd their worlds), collapses by cause, blocked moves per 1,000 moves attempted (after the reaction queue; a blocked
move is refused), eats and births per 1,000 NPC-ticks, the mean population. Only the founders' collapses are founders
only; blocked moves, moves, eats, births and causes count every NPC, the founders' children too. The report gives each arm's means over worlds, and the price check (relay rule R2): over the
entries of each walled arm, the Spearman link between an entry's blocked share and its outcomes. Near zero
means selection has nothing to grip on through walls.

    python scripts/ws2_walls.py --pool <nursery> --arms none:0 rooms:0 rooms:4 --out runs/relay-WS/x.json
    python scripts/ws2_walls.py --report-only --out runs/relay-WS/x.json
    python scripts/ws2_walls.py --summary runs/relay-WS/halls-2d-w4-s*.json runs/relay-WS/halls-2d-w0-s*.json
    python scripts/ws2_walls.py --ablation runs/relay-WS/ablate-2d-s*.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

from o2_floor import spearman  # noqa: E402
from t1_walls import se  # noqa: E402


def forager_world(dims: int, walls: str, sight: int, extra: dict) -> dict:
    """The M2 forager world for `dims` (the shape m3_ladder races its nurseries in), with walls and sight. `extra`
    (--set) may not set walls or wall_sight: the arm sets them, and a row's label must name what ran."""
    from ladder import WORLD_SETS, world
    from m3_ladder import HIDDEN
    clash = {"walls", "wall_sight"} & set(extra)
    if clash:
        raise ValueError(f"--set may not set {sorted(clash)}: the arms set them")
    return {**world((dims, *WORLD_SETS["time"][dims], HIDDEN, ())), **extra, "walls": walls, "wall_sight": sight}


def one(task: tuple) -> dict:
    """One clonal world: (pool, entry, dims, walls, sight, seed, ticks, founders, extra[, zeroed]) -> its counts.
    zeroed: the founders' ray weights (the "wall_rays" inputs) set to 0, the ablation of slow thinking's check (b),
    predictions.md "item WS step WS2"; the world, start cells and other weights as intact. Only the founders: their
    children may weight the rays again by mutation, so only the founders' collapses are a clean ablation."""
    from m3_ladder import ROOT
    from o2_race import clonal_world
    from sim.nursery import load_brain_pool
    from sim.brain import Brain
    from sim.simulation import Batch
    from sim.stats import CAUSES
    pool, k, dims, walls, sight, seed, ticks, founders, extra, *rest = task
    zeroed = bool(rest and rest[0])
    rules = forager_world(dims, walls, sight, extra)
    brain = load_brain_pool(ROOT / pool)[k]["brain"]
    sim = clonal_world(rules, seed, founders, brain, log_every=ticks + 1)
    if zeroed:
        if not sight:
            raise ValueError("zeroed rays need wall_sight on")
        b = sim.npcs[0].brain
        if b.memory is not None or b.worker is not None or not b.n_hidden:
            raise ValueError("the ablation handles one-net brains with hidden units (the forager pools)")
        w1 = b.w1.copy()
        w1[:, sim.sense_layout()["wall_rays"]] = 0.0
        blind = Brain(w1, b.b1.copy(), b.w2.copy(), b.b2.copy())
        for npc in sim.npcs:
            npc.brain = blind
    P = sim.pop
    founder_ids = np.sort(P.id[P.live(sim.index)])
    last = np.zeros(founder_ids.size, dtype=np.int64)
    c = {"moves": 0}
    n_moves = 2 * dims                              # actions 0 .. 2 x dims - 1 are the moves
    queued = Batch.queued

    def counting(self, order, decided):             # moves done (after the reaction queue), not chosen
        acts = queued(self, order, decided)
        c["moves"] += int((acts < n_moves).sum())
        return acts
    Batch.queued = counting
    npc_ticks = founder_ticks = 0
    try:
        for _ in range(ticks):
            sim.step()
            live = P.live(sim.index)
            npc_ticks += int(live.size)
            found = live[np.isin(P.id[live], founder_ids)]
            founder_ticks += int(found.size)
            last[np.searchsorted(founder_ids, P.id[found])] = P.collapses[found]
    finally:
        Batch.queued = queued
    w = sim.stats.window
    return {"entry": k, "walls": walls, "sight": sight, "zeroed": zeroed, "seed": seed, "npc_ticks": npc_ticks,
            "moves": c["moves"], "blocked": int(w.get("blocked_moves", 0)), "eats": int(w.get("eats", 0)),
            "births": int(w.get("births", 0)), "collapses": int(w.get("collapses", 0)),
            "population": npc_ticks / ticks, "founder_ticks": founder_ticks, "founder_collapses": int(last.sum()),
            "causes": {c: int(w.get(f"collapse_{c}", 0)) for c in CAUSES}}


def per_k(rows: list[dict], key: str, base: str) -> float:
    return 1000 * sum(x[key] for x in rows) / max(sum(x[base] for x in rows), 1)


def arm_of(x: dict) -> tuple:
    return x["walls"], x["sight"], x.get("zeroed", False)


def arm_name(walls: str, sight: int, zeroed: bool = False) -> str:
    return f"{walls or 'none'}:{sight}" + ("z" if zeroed else "")


def report(rows: list[dict]) -> str:
    out = [f"{'arm':<9} {'worlds':>6} {'founders/1k':>11} {'(se)':>6} {'blocked/1k mv':>13} {'moves/NPC-t':>11}"
           f" {'eats/1k':>8} {'births/1k':>9} {'mean pop':>8}"]
    arms = sorted({arm_of(x) for x in rows})
    for arm in arms:
        r = [x for x in rows if arm_of(x) == arm]
        fc = np.array([1000 * x["founder_collapses"] / max(x["founder_ticks"], 1) for x in r])
        out.append(f"{arm_name(*arm):<9} {len(r):>6} {fc.mean():>11.2f} {se(fc):>6.2f}"
                   f" {per_k(r, 'blocked', 'moves'):>13.1f} {sum(x['moves'] for x in r) / max(sum(x['npc_ticks'] for x in r), 1):>11.3f}"
                   f" {per_k(r, 'eats', 'npc_ticks'):>8.1f} {per_k(r, 'births', 'npc_ticks'):>9.2f}"
                   f" {np.mean([x['population'] for x in r]):>8.1f}")
    out.append("Collapse causes (every NPC, share of the arm's collapses):")
    for arm in arms:
        r = [x for x in rows if arm_of(x) == arm and "causes" in x]
        tot = {}
        for x in r:
            for c, n in x["causes"].items():
                tot[c] = tot.get(c, 0) + n
        n = sum(tot.values())
        out.append(f"  {arm_name(*arm):<9} " + (", ".join(
            f"{c} {v / n:.0%}" for c, v in sorted(tot.items(), key=lambda kv: -kv[1]) if v) if n else "none"))
    out.append("Price check (Spearman over entries, each entry's worlds pooled): blocked share vs outcome")
    for arm in arms:
        if not arm[0]:
            continue
        r = [x for x in rows if arm_of(x) == arm]
        entries = sorted({x["entry"] for x in r})
        e = [[x for x in r if x["entry"] == k] for k in entries]
        blocked = [per_k(g, "blocked", "moves") for g in e]
        fc = [per_k(g, "founder_collapses", "founder_ticks") for g in e]
        eats = [per_k(g, "eats", "npc_ticks") for g in e]
        births = [per_k(g, "births", "npc_ticks") for g in e]
        out.append(f"  {arm_name(*arm):<9} entries {len(entries)}: founders' collapses "
                   f"{spearman(blocked, fc):+.2f}, eats {spearman(blocked, eats):+.2f}, "
                   f"births {spearman(blocked, births):+.2f}")
    return "\n".join(out)


def hall_line(rows: list[dict], walls: str) -> dict:
    """One hall's numbers on one walls setting, pooled over its entries and worlds."""
    r = [x for x in rows if x["walls"] == walls]
    if not r:                                       # not measured: n/a, never a zero
        return {"founders": float("nan"), "blocked": float("nan"), "eats": float("nan"), "stink": float("nan")}
    collapses = sum(x["collapses"] for x in r)
    return {"founders": per_k(r, "founder_collapses", "founder_ticks"), "blocked": per_k(r, "blocked", "moves"),
            "eats": per_k(r, "eats", "npc_ticks"),
            "stink": sum(x.get("causes", {}).get("stink", 0) for x in r) / max(collapses, 1)}


def summary(paths: list[str]) -> str:
    """Several halls (one --out each, measured on rooms and none at one sight): a line per hall, then each sight's
    mean over its halls (halls are the unit: arms are compared by nursery, not by world)."""
    out = [f"{'hall':<34} {'sight':>5} {'rooms f/1k':>10} {'none f/1k':>9} {'blocked/1k mv':>13} {'stink':>6}"]
    by_sight: dict = {}
    for path in paths:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))["rows"]
        if len({x["sight"] for x in rows}) != 1 or any(x.get("zeroed") for x in rows):
            raise ValueError(f"{path}: --summary wants one sight and no zeroed rows (use --ablation for those)")
        sight = rows[0]["sight"]
        rooms, none = hall_line(rows, "rooms"), hall_line(rows, "")
        by_sight.setdefault(sight, []).append((rooms["founders"], none["founders"], rooms["blocked"], rooms["stink"]))
        none_text = f"{none['founders']:>9.2f}" if np.isfinite(none["founders"]) else f"{'n/a':>9}"
        out.append(f"{Path(path).stem:<34} {sight:>5} {rooms['founders']:>10.2f} {none_text}"
                   f" {rooms['blocked']:>13.1f} {rooms['stink']:>6.0%}")
    for sight, v in sorted(by_sight.items()):
        cols = [np.array([x[i] for x in v if np.isfinite(x[i])]) for i in range(4)]   # each column over the halls
        m = [c.mean() if c.size else float("nan") for c in cols]                       # that measured it
        e = [se(c) for c in cols]
        n_none = cols[1].size
        out.append(f"{'mean of ' + str(len(v)) + ' halls (se)':<34} {sight:>5} {m[0]:>6.2f} ({e[0]:.2f}) {m[1]:>5.2f}"
                   f" ({e[1]:.2f}) {m[2]:>7.1f} ({e[2]:.1f}) {m[3]:>6.0%}"
                   + (f"  [none: {n_none} of {len(v)} halls]" if n_none != len(v) else ""))
    return "\n".join(out)


def ablation(paths: list[str]) -> str:
    """Halls measured intact and with their rays zeroed (arms rooms:S and rooms:Sz, same worlds): per hall the pair,
    then how many halls rise when zeroed and the mean change (the paired test of whether a lineage uses its rays)."""
    out = [f"{'hall':<26} {'founders/1k intact':>18} {'zeroed':>7} {'blocked/1k mv intact':>20} {'zeroed':>7}"]
    pairs = []
    for path in paths:
        rows = [x for x in json.loads(Path(path).read_text(encoding="utf-8"))["rows"] if x["walls"]]
        intact = [x for x in rows if not x.get("zeroed")]
        zeroed = [x for x in rows if x.get("zeroed")]
        key = lambda x: (x["walls"], x["sight"], x["entry"], x["seed"])  # noqa: E731
        if not intact or sorted(map(key, intact)) != sorted(map(key, zeroed)):
            raise ValueError(f"{path}: --ablation wants the same walled worlds intact and zeroed (rooms:S rooms:Sz)")
        f = [per_k(r, "founder_collapses", "founder_ticks") for r in (intact, zeroed)]
        b = [per_k(r, "blocked", "moves") for r in (intact, zeroed)]
        pairs.append((*f, *b))
        out.append(f"{Path(path).stem:<26} {f[0]:>18.2f} {f[1]:>7.2f} {b[0]:>20.1f} {b[1]:>7.1f}")
    a = np.array(pairs)
    if len(a):
        for name, i in (("founders' collapses", 0), ("blocked share", 2)):
            d = a[:, i + 1] - a[:, i]
            out.append(f"{name}: up when zeroed in {int((d > 0).sum())} of {len(d)} halls; mean {a[:, i].mean():.2f} -> "
                       f"{a[:, i + 1].mean():.2f} ({d.mean() / a[:, i].mean() if a[:, i].mean() else float('nan'):+.0%}), "
                       f"paired se {se(d):.2f}")
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", default=None, help="the pool to measure (required unless --summary or --report-only)")
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--entries", type=int, default=12, help="the pool's first N entries (best first)")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=3000)
    ap.add_argument("--founders", type=int, default=60, help="Config.initial_npcs' default")
    ap.add_argument("--arms", nargs="+", default=["none:0", "rooms:0"], metavar="WALLS:SIGHT",
                    help="walls (none, border, rooms) and wall_sight range, e.g. rooms:4; a trailing z (rooms:4z) "
                    "zeroes the founders' ray weights (the ablation)")
    ap.add_argument("--seed-base", type=int, default=0, help="world seeds are seed-base .. seed-base + seeds - 1")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--set", default="", metavar="K=V,...", help="Config overrides for every world")
    ap.add_argument("--out", default=None)
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--summary", nargs="+", metavar="JSON", help="compare halls measured earlier (one --out each)")
    ap.add_argument("--ablation", nargs="+", metavar="JSON", help="pair halls measured intact and zeroed (rooms:Sz)")
    a = ap.parse_args(argv)
    if a.summary:
        print(summary(a.summary))
        return
    if a.ablation:
        print(ablation(a.ablation))
        return
    if not a.out:
        ap.error("--out is required (except with --summary or --ablation)")
    out = Path(a.out)
    if a.report_only:
        if not out.exists():
            sys.exit(f"no results at {out}: run without --report-only first")
        print(report(json.loads(out.read_text(encoding="utf-8"))["rows"]))
        return
    if not a.pool:
        ap.error("--pool is required to measure")
    from sim.config import parse_overrides
    extra = parse_overrides(a.set)
    arms = []
    for spec in a.arms:
        walls, _, sight = spec.partition(":")
        zeroed = sight.endswith("z")
        sight = sight[:-1] if zeroed else sight
        if walls not in ("none", "border", "rooms") or not sight.isdigit() or (zeroed and sight == "0"):
            ap.error(f"--arms {spec}: want WALLS:SIGHT[z], e.g. rooms:4 or rooms:4z")
        arms.append(("" if walls == "none" else walls, int(sight), zeroed))
    tasks = [(a.pool, k, a.dims, walls, sight, a.seed_base + s, a.ticks, a.founders, extra, zeroed)
             for walls, sight, zeroed in arms for k in range(a.entries) for s in range(a.seeds)]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(one, tasks))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"settings": vars(a), "rows": rows}, indent=1), encoding="utf-8")
    print(report(rows))


if __name__ == "__main__":
    main()

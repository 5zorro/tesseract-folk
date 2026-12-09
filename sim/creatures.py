"""Creatures: bodies in the world that are not NPCs, for hunters to hunt (docs/plan-hunting.md
slice HU1; 5zorro, 2026-12-08, cards HU-a to HU-d).

Level 1's creatures are scripted bodies (card HU-a): the environment, not learners, so rule 6
doesn't cover their script. Each has a kind, a cell, a body (mass) and health.

The rules (the AI-LLM's, recorded in the plan's "The rules"):
- **Kinds** come from `Config.creature_counts` ("6+6": kind A, then kind B, ...), with the same
  number of entries in `creature_move_every` and `creature_flees`.
- **Top-up:** after every action of the tick has resolved (and after the creatures' moves), each
  kind with fewer creatures than its count gets new ones, kind by kind, lowest kind first. A new
  creature's body is taken from the soil (`World.take_from_soil`, exact: rule 1) and it appears on
  a random open cell (keyed on its id, purpose CREATURE_SPAWN). If the soil can't pay, it waits
  (counted) and is tried again next tick.
- **Moves:** after every NPC action of the tick, in id order. A creature moves on the ticks where
  (tick + id) is a multiple of its kind's `creature_move_every`, so one kind doesn't step in
  lockstep. It steps to one of its open neighbours (`World.adjacent` minus walls), drawn keyed on
  its id (purpose CREATURE_MOVE); with none open it stays. A fleeing kind (`creature_flees` 1)
  with an NPC on its cell or next to it steps instead to the open neighbour with the fewest NPC
  cells on or next to it (ties drawn the same way). NPC cells are a set, so the order of
  `sim.npcs` doesn't matter (rule 7).
- Creatures don't eat, poop, age or block anyone in level 1: a body stays as it was made, and the
  only way out will be a kill (slice HU2).

State per world, shared by both engines through these helpers: `sim.creatures` (a list in id
order) and `sim.next_creature_id`. `mass(sim)` is counted in each engine's `total_mass`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import keyed

CREATURE_COUNTERS = ("creature_spawns", "creature_spawns_waiting", "creature_moves", "creature_flights")


@dataclass
class Creature:
    id: int
    kind: int
    cell: tuple
    body: float
    health: float


def _ints(text: str, name: str) -> list[int]:
    try:
        values = [int(v) for v in text.split("+")] if text.strip() else []
    except ValueError:
        raise ValueError(f"{name} must be whole numbers joined by "+", got {text!r}") from None
    return values


def kinds(cfg) -> list[tuple[int, int, bool]]:
    """(count, move_every, flees) per kind; [] when creatures are off."""
    counts = _ints(cfg.creature_counts, "creature_counts")
    if not counts:
        return []
    every = _ints(cfg.creature_move_every, "creature_move_every")
    flees = _ints(cfg.creature_flees, "creature_flees")
    return [(c, e, bool(f)) for c, e, f in zip(counts, every, flees)]


def check_settings(cfg) -> None:
    counts = _ints(cfg.creature_counts, "creature_counts")
    if not counts:
        return
    every = _ints(cfg.creature_move_every, "creature_move_every")
    flees = _ints(cfg.creature_flees, "creature_flees")
    if not (len(every) == len(flees) == len(counts)):
        raise ValueError(f"creature_counts, creature_move_every and creature_flees need one entry per kind; "
                         f"got {len(counts)}, {len(every)} and {len(flees)}")
    if any(c < 0 for c in counts):
        raise ValueError(f"creature_counts must be >= 0, got {cfg.creature_counts!r}")
    if any(e < 1 for e in every):
        raise ValueError(f"creature_move_every must be >= 1, got {cfg.creature_move_every!r}")
    if any(f not in (0, 1) for f in flees):
        raise ValueError(f"creature_flees must be 0 or 1 per kind, got {cfg.creature_flees!r}")
    for name in ("creature_body", "creature_health"):
        value = getattr(cfg, name)
        if not (math.isfinite(value) and value > 0):
            raise ValueError(f"{name} must be a number > 0, got {value!r}")


def mass(sim) -> float:
    """The creatures' bodies, summed in id order (both engines, so the totals match exactly)."""
    return sum(c.body for c in sim.creatures)


def _open_neighbours(world, cell) -> list:
    return [n for n in world.adjacent(cell) if not world.blocked(n)]


def _near_count(world, cell, npc_cells: set) -> int:
    """NPC cells on `cell` or next to it."""
    return (cell in npc_cells) + sum(n in npc_cells for n in world.adjacent(cell))


def step(sim, npc_cells: set) -> None:
    """After every NPC action of the tick: move the creatures, then top up each kind."""
    spec = kinds(sim.cfg)
    if not spec:
        return
    world, tick = sim.world, sim.tick
    for c in sim.creatures:
        _, every, flees = spec[c.kind]
        if (tick + c.id) % every:
            continue
        options = _open_neighbours(world, c.cell)
        if not options:
            continue
        draw = sim.keys.stream(tick, c.id, keyed.CREATURE_MOVE)
        if flees and _near_count(world, c.cell, npc_cells):
            near = [_near_count(world, n, npc_cells) for n in options]
            options = [n for n, k in zip(options, near) if k == min(near)]
            sim.stats.count("creature_flights")
        c.cell = options[int(draw.integers(0, len(options)))]
        sim.stats.count("creature_moves")
    _top_up(sim, spec)


def _top_up(sim, spec) -> None:
    alive = [0] * len(spec)
    for c in sim.creatures:
        alive[c.kind] += 1
    for kind, (count, _, _) in enumerate(spec):
        for _ in range(count - alive[kind]):
            body = sim.world.take_from_soil(sim.cfg.creature_body)
            if body <= 0.0:
                sim.stats.count("creature_spawns_waiting")
                return                              # the soil is short for every kind alike
            cid = sim.next_creature_id
            sim.next_creature_id += 1
            cell = sim.world.random_cell(sim.keys.stream(sim.tick, cid, keyed.CREATURE_SPAWN))
            sim.creatures.append(Creature(cid, kind, cell, body, float(sim.cfg.creature_health)))
            sim.stats.count("creature_spawns")


def to_state(sim) -> dict:
    return {"next_id": sim.next_creature_id,
            "creatures": [[c.id, c.kind, *c.cell, c.body, c.health] for c in sim.creatures]}


def from_state(sim, state: dict | None) -> None:
    """A shared snapshot is untrusted input (docs/SAFETY.md section 4): every field is checked."""
    sim.creatures, sim.next_creature_id = [], 0
    if not state:
        return
    n_kinds, dims = len(kinds(sim.cfg)), sim.cfg.dims
    try:
        next_id = int(state["next_id"])
        rows = state["creatures"]
        loaded = []
        for row in rows:
            if len(row) != 4 + dims:
                raise ValueError("a creature row has the wrong length")
            cid, kind = int(row[0]), int(row[1])
            cell = sim.world.check_cell(row[2:2 + dims])
            body, health = float(row[2 + dims]), float(row[3 + dims])
            if not 0 <= kind < n_kinds:
                raise ValueError(f"creature kind {kind} isn't one of this world's {n_kinds}")
            if sim.world.blocked(cell):
                raise ValueError(f"creature {cid} stands in a wall at {cell}")
            if not (math.isfinite(body) and body >= 0 and math.isfinite(health)):
                raise ValueError(f"creature {cid} has a body or health that isn't a real number")
            if not 0 <= cid < next_id or (loaded and cid <= loaded[-1].id):
                raise ValueError("creature ids must rise and stay below next_id")
            loaded.append(Creature(cid, kind, cell, body, health))
    except (KeyError, TypeError) as e:
        raise ValueError(f"saved creatures are malformed: {e}") from None
    sim.creatures, sim.next_creature_id = loaded, next_id

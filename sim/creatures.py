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
  only way out is a kill.

**Hunting** (`Config.hunting`, slice HU2; off by default): NPCs gain the `strike` action and the
creature senses.
- **Strike** resolves in the last phase (with `dig` and `sandbox`), one NPC at a time in the tick's
  priority order. Every strike costs `attack_effort` extra ticks of `nutrient_decay` at once, done
  or refused, as a sandbox press does (attacking at nothing hurts; no reward for hunting, rule 6).
  It hits one creature on the NPC's cell or next to it, the lowest health first, then the lowest
  id, for `strike_damage`. Nothing in reach: refused (counted).
- **The kill:** at health 0 or below, the body goes to the NPC whose strike killed it, into its
  pack, split evenly across the food types ("every kill gives all 3 nutrients", 5zorro
  2026-11-29), up to its carry room (`work.carry_room`). What doesn't fit becomes poop on the
  creature's cell, as a dead NPC's body does. Each part is an exact transfer: the body loses what
  the receiver gained (rule 1). The rounding remainder left in the body after the poop transfer
  (under one unit in the last place of the poop cell: measured 1e-6 at most in float32 on a poop
  cell of 123) leaves with the creature; the mass plug (`Config.mass_plug_every`) books it, as it
  does every other rounding step.
- **The scent** (card HU-d): two fields per world, `sim.creature_scent` = (plain, level-weighted).
  Each creature emits `creature_scent_emission` a tick into the plain field and that times its
  level into the other; both spread and fade with food scent's `scent_diffusion` and `scent_decay`,
  and walls hold none (as `World.step` does for food scent). Updated after the creatures' moves and
  top-up, so the senses read where the creatures are now.
- **The senses** (2 + dims, after every other sense): the scent's strength s / (s + scent_half);
  its gradient per axis, relative like food scent's (it points uphill at any distance); and the
  **relative level**: the mean level of what the NPC smells (weighted / plain at its cell) minus
  its own, 0 where the scent is below SCENT_FLOOR.
- **Level** (card HU-d: computed from stats, never set by hand): log2(health x body / (full health
  x npc_start_mass)), for a creature and for an NPC alike, so a default creature and a newborn NPC
  are both level 0 and each doubling of health x body is one level. Level 2 adds the damage a
  creature deals.

State per world, shared by both engines through these helpers: `sim.creatures` (a list in id
order), `sim.next_creature_id` and, with hunting, `sim.creature_scent`. `mass(sim)` is counted
in each engine's `total_mass`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import keyed, work

CREATURE_COUNTERS = ("creature_spawns", "creature_spawns_waiting", "creature_moves", "creature_flights",
                     "strikes", "strikes_refused", "kills", "kill_packed", "kill_poop")   # the last two: mass
SCENT_FLOOR = 1e-9     # below this the scent says nothing, so the relative level reads 0 (no 0/0)
LEVEL_FLOOR = 1e-3     # health x body below this counts as this (log2 of 0 is -inf); about level -10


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
        raise ValueError(f"{name} must be whole numbers joined by '+', got {text!r}") from None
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
    for name in ("creature_body", "creature_health", "strike_damage"):
        value = getattr(cfg, name)
        if not (math.isfinite(value) and value > 0):
            raise ValueError(f"{name} must be a number > 0, got {value!r}")
    for name in ("attack_effort", "creature_scent_emission"):
        value = getattr(cfg, name)
        if not (math.isfinite(value) and value >= 0):
            raise ValueError(f"{name} must be a number >= 0, got {value!r}")


def check_hunting(cfg) -> None:
    """Hunting needs creatures to hunt; called with check_settings by both engines."""
    if cfg.hunting and not kinds(cfg):
        raise ValueError("hunting needs creatures (Config.creature_counts)")


def inputs(cfg) -> int:
    """The creature senses' size: strength, gradient per axis, relative level."""
    return 2 + cfg.dims if cfg.hunting else 0


def level(cfg, health: float, body: float) -> float:
    return math.log2(max(float(health) * float(body), LEVEL_FLOOR) / cfg.npc_start_mass)


def fresh_scent(sim) -> np.ndarray | None:
    return np.zeros((2,) + sim.world.food.shape[1:]) if sim.cfg.hunting else None


def _update_scent(sim) -> None:
    cfg, w, field = sim.cfg, sim.world, sim.creature_scent
    for c in sim.creatures:
        field[(0,) + c.cell] += cfg.creature_scent_emission
        field[(1,) + c.cell] += cfg.creature_scent_emission * level(cfg, c.health, c.body)
    field += cfg.scent_diffusion * (w._spread_mean(field, first_axis=1) - field)
    field *= 1.0 - cfg.scent_decay
    if w.wall is not None:
        field[:, w.wall] = 0.0


def sense(sim, npc) -> np.ndarray:
    """The creature senses of one NPC (both engines call this, so they match exactly)."""
    cfg, w, field = sim.cfg, sim.world, sim.creature_scent
    p = tuple(int(v) for v in npc.pos)
    here, weighted = float(field[(0,) + p]), float(field[(1,) + p])
    s = field[0].reshape(-1)[w.flat_neighbors(p)]
    s_plus, s_minus = s[0::2], s[1::2]
    grad = (s_plus - s_minus) / (s_plus + s_minus + (1e-12 + cfg.scent_floor))
    rel = weighted / here - level(cfg, npc.health, npc.body) if here > SCENT_FLOOR else 0.0
    return np.concatenate([[here / (here + cfg.scent_half)], grad, [rel]])


def strike(sim, npc) -> bool:
    """The `strike` action (see the module docstring)."""
    cfg = sim.cfg
    if cfg.attack_effort:
        npc.nutrients[:] = np.maximum(npc.nutrients - cfg.attack_effort * cfg.nutrient_decay, 0.0)
    p = tuple(int(v) for v in npc.pos)
    reach = {p, *sim.world.adjacent(p)}
    targets = [c for c in sim.creatures if c.cell in reach]
    if not targets:
        sim.stats.count("strikes_refused")
        return False
    c = min(targets, key=lambda c: (c.health, c.id))
    c.health -= cfg.strike_damage
    sim.stats.count("strikes")
    if c.health <= 0.0:
        _kill(sim, npc, c)
    return True


def _kill(sim, npc, c: Creature) -> None:
    cfg, inv = sim.cfg, npc.inventory
    room = max(work.carry_room(cfg, npc.body) - float(inv.sum()), 0.0)
    share = min(c.body, room) / inv.size
    packed = 0.0
    for t in range(inv.size):                   # exact: the body loses what the pack gained
        before = float(inv[t])
        inv[t] += share
        gained = float(inv[t]) - before
        c.body -= gained
        packed += gained
    before = float(sim.world.poop[c.cell])
    sim.world.poop[c.cell] += c.body
    gained = float(sim.world.poop[c.cell]) - before
    c.body -= gained
    sim.creatures.remove(c)
    sim.stats.count("kills")
    sim.stats.count(f"kills_{c.kind}")
    sim.stats.count("kill_packed", packed)
    sim.stats.count("kill_poop", gained)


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
    if sim.cfg.hunting:
        _update_scent(sim)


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


def _whole(value) -> int:
    """A saved whole number; 2.5 or "2" is refused, not truncated."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"expected a whole number, got {value!r}")
    return value


def to_state(sim) -> dict:
    out = {"next_id": sim.next_creature_id,
           "creatures": [[c.id, c.kind, *c.cell, c.body, c.health] for c in sim.creatures]}
    if sim.cfg.hunting:
        out["scent"] = sim.creature_scent.tolist()
    return out


def from_state(sim, state: dict | None) -> None:
    """A shared snapshot is untrusted input (docs/SAFETY.md section 4): every field is checked."""
    sim.creatures, sim.next_creature_id, sim.creature_scent = [], 0, fresh_scent(sim)
    if not state:
        return
    n_kinds, dims = len(kinds(sim.cfg)), sim.cfg.dims
    try:
        next_id = _whole(state["next_id"])
        if next_id < 0:
            raise ValueError("next_id must be >= 0")
        rows = state["creatures"]
        loaded = []
        for row in rows:
            if len(row) != 4 + dims:
                raise ValueError("a creature row has the wrong length")
            cid, kind = _whole(row[0]), _whole(row[1])
            cell = sim.world.check_cell(row[2:2 + dims])
            body, health = float(row[2 + dims]), float(row[3 + dims])
            if not 0 <= kind < n_kinds:
                raise ValueError(f"creature kind {kind} isn't one of this world's {n_kinds}")
            if sim.world.blocked(cell):
                raise ValueError(f"creature {cid} stands in a wall at {cell}")
            if not (math.isfinite(body) and body >= 0 and math.isfinite(health) and health > 0):
                raise ValueError(f"creature {cid} needs a finite body >= 0 and a finite health > 0 (a dead one is gone)")
            if not 0 <= cid < next_id or (loaded and cid <= loaded[-1].id):
                raise ValueError("creature ids must rise and stay below next_id")
            loaded.append(Creature(cid, kind, cell, body, health))
        scent = None
        if sim.cfg.hunting:
            scent = np.asarray(state["scent"], dtype=float)
            if scent.shape != sim.creature_scent.shape or not np.isfinite(scent).all():
                raise ValueError("the saved creature scent doesn't fit this world")
    except (KeyError, TypeError) as e:
        raise ValueError(f"saved creatures are malformed: {e}") from None
    sim.creatures, sim.next_creature_id = loaded, next_id
    if scent is not None:
        sim.creature_scent = scent

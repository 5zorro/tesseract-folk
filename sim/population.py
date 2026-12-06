"""Every NPC's state as arrays (struct of arrays), one row ("slot") per NPC.

The array engine (simulation.py) works on whole columns at once. Scripts,
controllers and tests keep using NPC-shaped objects: `NPCView` reads and
writes one slot through the same attribute names as `npc.NPC`, the plain
record used for snapshots and for the reference engine (reference.py).

Slots are reused after deaths, so slot order means nothing; results never
depend on it (tests/test_tick_rules.py).
"""
from __future__ import annotations

import numpy as np

from .brain import Brain
from .npc import DAMAGE_CAUSES, NPC
from .work import check_worker

# Scalar columns: name -> dtype. Every NPC field that's a plain number or bool.
SCALARS = {
    "id": np.int64, "body": np.float64, "generation": np.int64, "bowel": np.float64,
    "health": np.float64, "age": np.int64, "lifetime": np.int64, "piety": np.float64,
    "smite": np.float64, "idle_streak": np.int64, "moved_last": np.bool_,
    "mate_ready_until": np.int64, "mate_cooldown_until": np.int64, "last_prayer": np.int64,
    "offspring": np.int64, "collapses": np.int64, "gifts_given": np.int64,
    "gifts_received": np.int64, "alive": np.bool_, "zone_switches": np.int64,
    "directed_hits": np.float64, "directed_chance": np.float64, "approach_sum": np.float64,
    "approach_null": np.float64, "approach_moves": np.int64, "mutations": np.float64,
    "parent_rate": np.float64, "lineage": np.float64, "source": np.int64, "source2": np.int64,
    "parent1": np.int64, "parent2": np.int64, "kids_alive": np.int64, "kid_lives": np.float64,
    "kid_excess_sum": np.float64, "trial_of": np.int64,
    "post": np.int64, "walking": np.bool_, "frazzled": np.int64, "on_post": np.bool_,
    "shift_clean": np.bool_, "shift_ticks": np.int64, "to_outhouse": np.bool_, "employed": np.bool_,
    "potty": np.int64,
}
VECTORS = ("nutrients", "satiation", "inventory", "memory", "eaten")   # float rows
INT_VECTORS = ("queue",)                                               # whole-number rows
SLOTS = ("mem_pos", "mem_tick", "mem_food", "mem_filled")             # memory slots (MR2)
MBRAIN = ("mw1", "mb1", "mw2", "mb2")                                  # the memory net's arrays
WBRAIN = ("ww1", "wb1", "ww2", "wb2")                                  # the worker net's (O3)
BRAIN = ("w1", "b1", "w2", "b2")
ORIGINS = ["", "birth", "copy", "cross", "trial"]
CAUSE = {c: i for i, c in enumerate(DAMAGE_CAUSES)}
# Within one tick, damage is taken in this order (smiting comes from praying,
# before metabolism; then metabolism's causes in its order). Used to rebuild a
# damage dict's insertion order, which picks the main cause when two tie.
_CAUSE_RANK = {"smite": 0, "nutrient_starve": 1, "body_starve": 2, "stink": 3, "pain": 4, "potty": 5, "elder": 6,
               "far": 7}      # far (LW3) after elder, so the older causes keep their numbers


class Population:
    def __init__(self, capacity: int, dims: int, sizes: dict, brain_shape: tuple, patches: int,
                 dtype=np.float64, world_size: int | None = None, n_actions: int | None = None,
                 memory_shape: tuple | None = None, n_posts: int | None = None, worker: bool = False):
        """sizes: row length of each VECTORS and INT_VECTORS column (a missing
        INT_VECTORS size is 0) and "slots", the memory slots (default 0);
        brain_shape: (n_in, hidden, n_out); memory_shape: the memory net's, or None;
        worker: whether brains carry a worker net (brain_shape again; Config.worker_net)
        without slots; dtype: the width of every float column; n_actions: to check
        queued actions (None: unchecked)."""
        self.dims, self.sizes, self.brain_shape, self.patches = dims, dict(sizes), brain_shape, patches
        for name in INT_VECTORS + ("slots",):
            self.sizes.setdefault(name, 0)
        self.memory_shape = memory_shape
        self.worker = worker                    # brains carry a worker net (the forager's shape)
        self.n_actions = n_actions
        self.n_posts = n_posts                  # to check records' posts (None: unchecked)
        self.float = np.dtype(dtype).type
        self.world_size = world_size            # cells per axis, to check records (None: unchecked)
        self.capacity = 0
        self._alloc(max(int(capacity), 1))

    # ------------------------------------------------------------ storage
    def _shapes(self) -> dict:
        n_in, hidden, n_out = self.brain_shape
        types = self.sizes["inventory"]
        f = self.float
        shapes = {name: ((), f if dtype is np.float64 else dtype) for name, dtype in SCALARS.items()}
        shapes.update({name: ((self.sizes[name],), f) for name in VECTORS})
        shapes.update({name: ((self.sizes[name],), np.int64) for name in INT_VECTORS})
        k = self.sizes["slots"]
        shapes.update(mem_pos=((k, self.dims), np.int64), mem_tick=((k,), np.int64),
                      mem_food=((k, types), f), mem_filled=((k,), np.bool_))
        m_in, m_hidden, m_out = self.memory_shape or (0, 0, 0)
        shapes.update(mw1=((m_hidden, m_in), f), mb1=((m_hidden,), f),
                      mw2=((m_out, Brain.w2_width(m_in, m_hidden)), f), mb2=((m_out,), f))
        w_in, w_hidden, w_out = self.brain_shape if self.worker else (0, 0, 0)
        shapes.update(ww1=((w_hidden, w_in), f), wb1=((w_hidden,), f),
                      ww2=((w_out, Brain.w2_width(w_in, w_hidden)), f), wb2=((w_out,), f))
        shapes.update(pos=((self.dims,), np.int64), known_secret=((), np.int64),
                      last_zone=((2,), np.int64), origin=((), np.int64),
                      damage=((len(DAMAGE_CAUSES),), f),
                      damage_seq=((len(DAMAGE_CAUSES),), np.int64),   # 0 = cause absent
                      zones_eaten=((types, self.patches), np.bool_),
                      world=((), np.int64),          # which world of a batch (not an NPC field)
                      w1=((hidden, n_in), f), b1=((hidden,), f),
                      w2=((n_out, Brain.w2_width(n_in, hidden)), f), b2=((n_out,), f))
        return shapes

    def _alloc(self, capacity: int) -> None:
        old, old_cap = {k: getattr(self, k) for k in self._shapes()} if self.capacity else {}, self.capacity
        for name, (shape, dtype) in self._shapes().items():
            arr = np.zeros((capacity,) + shape, dtype=dtype)
            if name in old:
                arr[:old_cap] = old[name]
            setattr(self, name, arr)
        self.capacity = capacity

    def live(self, world: int | None = None) -> np.ndarray:
        """Used slots (of one world, if given)."""
        return np.flatnonzero(self.alive if world is None else self.alive & (self.world == world))

    def count(self, world: int | None = None) -> int:
        return int(np.count_nonzero(self.alive if world is None else self.alive & (self.world == world)))

    def clear(self, world: int | None = None) -> None:
        if world is None:
            self.alive[:] = False
        else:
            self.alive[self.world == world] = False

    # ---------------------------------------------------- records in and out
    def check_record(self, npc: NPC) -> None:
        """Raise ValueError unless the record fits these arrays and this world.
        Records can come from shared snapshots (docs/SAFETY.md section 4), and a
        bad index would otherwise fail mid-run or, if negative, silently wrap."""
        def bad(what):
            raise ValueError(f"NPC {npc.id}: {what}")
        pos = tuple(npc.pos)
        if len(pos) != self.dims or (self.world_size is not None
                                     and not all(0 <= int(c) < self.world_size for c in pos)):
            bad(f"position {pos} isn't a cell of this {self.dims}D world")
        for name in VECTORS + INT_VECTORS:
            if np.shape(getattr(npc, name)) != (self.sizes[name],):
                bad(f"{name} has shape {np.shape(getattr(npc, name))}, expected ({self.sizes[name]},)")
        queue = np.asarray(npc.queue)
        if self.n_actions is not None and queue.size and not ((queue >= 0) & (queue < self.n_actions)).all():
            bad(f"a queued action is out of range (this world has {self.n_actions} actions)")
        k, types = self.sizes["slots"], self.sizes["inventory"]
        expected = {"mem_pos": (k, self.dims), "mem_tick": (k,), "mem_food": (k, types), "mem_filled": (k,)}
        for name, shape in expected.items():
            if np.shape(getattr(npc, name)) != shape:
                bad(f"{name} has shape {np.shape(getattr(npc, name))}, expected {shape}")
        if k and self.world_size is not None and not ((npc.mem_pos >= 0) & (npc.mem_pos < self.world_size)).all():
            bad(f"a remembered cell isn't a cell of this {self.dims}D world")
        types = self.sizes["inventory"]
        zones = list(npc.zones_eaten) + ([npc.last_zone] if npc.last_zone is not None else [])
        if not all(0 <= int(t) < types and 0 <= int(z) < self.patches for t, z in zones):
            bad(f"a zone (food type, patch) is out of range ({types} types, {self.patches} patches)")
        unknown = set(npc.damage) - set(CAUSE)
        if unknown:
            bad(f"unknown damage causes {sorted(unknown)}")
        if npc.origin not in ORIGINS:
            bad(f"unknown origin {npc.origin!r}")
        if self.n_posts is not None:
            check_worker(npc, self.n_posts)

    def add(self, npc: NPC, world: int = 0) -> int:
        """Store a record in the lowest free slot (growing if full); returns the slot."""
        self.check_record(npc)
        free = np.flatnonzero(~self.alive)
        if free.size == 0:
            self._alloc(self.capacity * 2)
            free = np.flatnonzero(~self.alive)
        slot = int(free[0])
        for name in SCALARS:
            getattr(self, name)[slot] = getattr(npc, name)
        for name in VECTORS + INT_VECTORS + SLOTS:
            getattr(self, name)[slot] = getattr(npc, name)
        self.pos[slot] = npc.pos
        self.known_secret[slot] = -1 if npc.known_secret is None else npc.known_secret
        self.last_zone[slot] = (-1, -1) if npc.last_zone is None else npc.last_zone
        self.origin[slot] = ORIGINS.index(npc.origin)
        self.set_damage(slot, npc.damage)
        self.zones_eaten[slot] = False
        for t, z in npc.zones_eaten:
            self.zones_eaten[slot, t, z] = True
        self.set_brain(slot, npc.brain)
        self.world[slot] = world
        self.alive[slot] = npc.alive
        return slot

    def record(self, slot: int) -> NPC:
        """A detached NPC record with this slot's state (copies, not views)."""
        v = NPCView(self, slot)
        data = {name: getattr(v, name) for name in SCALARS}
        data.update({name: getattr(self, name)[slot].copy() for name in VECTORS + INT_VECTORS + SLOTS})
        data.update(pos=v.pos, brain=v.brain, known_secret=v.known_secret, last_zone=v.last_zone,
                    origin=v.origin, damage=v.damage, zones_eaten=v.zones_eaten)
        return NPC(**data)

    def brain(self, slot: int) -> Brain:
        memory = Brain(*(getattr(self, k)[slot].copy() for k in MBRAIN)) if self.memory_shape else None
        worker = Brain(*(getattr(self, k)[slot].copy() for k in WBRAIN)) if self.worker else None
        return Brain(*(getattr(self, k)[slot].copy() for k in BRAIN), memory, worker)

    def set_brain(self, slot: int, brain: Brain) -> None:
        if (brain.memory is None) != (self.memory_shape is None):
            raise ValueError("this world's brains need a memory net" if self.memory_shape
                             else "this world has no memory slots for a memory net")
        if (brain.worker is None) == self.worker:
            raise ValueError("this world's brains need a worker net" if self.worker
                             else "this world has no worker net for this brain's")
        for k, a in zip(BRAIN, brain._arrays()):
            getattr(self, k)[slot] = a
        if brain.memory is not None:
            for k, a in zip(MBRAIN, brain.memory._arrays()):
                getattr(self, k)[slot] = a
        if brain.worker is not None:
            for k, a in zip(WBRAIN, brain.worker._arrays()):
                getattr(self, k)[slot] = a

    def damage_dict(self, slot: int) -> dict:
        seq = self.damage_seq[slot]
        present = [i for i in range(len(DAMAGE_CAUSES)) if seq[i] > 0]
        present.sort(key=lambda i: seq[i])
        return {DAMAGE_CAUSES[i]: float(self.damage[slot, i]) for i in present}

    def set_damage(self, slot: int, damage: dict) -> None:
        self.damage[slot] = 0.0
        self.damage_seq[slot] = 0
        for order, (cause, amount) in enumerate(damage.items(), start=1):
            self.damage[slot, CAUSE[cause]] = amount
            self.damage_seq[slot, CAUSE[cause]] = order      # loaded dicts keep their order

    def add_damage(self, slots: np.ndarray, cause: str, amounts, tick: int) -> None:
        """Damage several slots at once (each slot once): health falls, and a cause
        new since full health is stamped so it sorts after older causes."""
        i = CAUSE[cause]
        self.health[slots] -= amounts
        self.damage[slots, i] += amounts
        new = slots[self.damage_seq[slots, i] == 0]
        self.damage_seq[new, i] = 1_000 + 16 * tick + _CAUSE_RANK[cause]

    def main_damage_cause(self, slot: int) -> str:
        d = self.damage_dict(slot)
        return max(d, key=d.get) if d else "unknown"


class NPCView:
    """One slot of a Population, with NPC's attribute names. Number fields
    read back as Python scalars; nutrients, inventory and the other rows are
    views (writes go through); brain, damage and zones_eaten are copies (set
    them whole).

    A view belongs to one NPC: once that NPC's slot is reused (it died and a
    newcomer took the slot), using the view raises instead of quietly reading
    the newcomer. Keep ids, not views, across ticks."""

    __slots__ = ("_pop", "_slot", "_id", "_world")

    def __init__(self, pop: Population, slot: int):
        object.__setattr__(self, "_pop", pop)
        object.__setattr__(self, "_slot", int(slot))
        object.__setattr__(self, "_id", int(pop.id[slot]))
        object.__setattr__(self, "_world", int(pop.world[slot]))   # ids repeat across a batch's worlds

    def _check(self):
        pop, s = self._pop, self._slot
        if pop.id[s] != self._id or pop.world[s] != self._world:
            raise LookupError(f"NPC {self._id} of world {self._world} is gone (its slot now holds "
                              f"NPC {int(pop.id[s])} of world {int(pop.world[s])})")
        return pop, s

    def __getattr__(self, name):
        pop, s = self._check()
        if name in SCALARS:
            return getattr(pop, name)[s].item()
        if name in VECTORS or name in INT_VECTORS or name in SLOTS:
            return getattr(pop, name)[s]
        if name == "pos":
            return tuple(int(v) for v in pop.pos[s])
        if name == "known_secret":
            k = int(pop.known_secret[s])
            return None if k < 0 else k
        if name == "last_zone":
            t, z = (int(v) for v in pop.last_zone[s])
            return None if t < 0 else (t, z)
        if name == "origin":
            return ORIGINS[int(pop.origin[s])]
        if name == "damage":
            return pop.damage_dict(s)
        if name == "zones_eaten":
            return {(int(t), int(z)) for t, z in np.argwhere(pop.zones_eaten[s])}
        if name == "brain":
            return pop.brain(s)
        raise AttributeError(name)

    def __setattr__(self, name, value):
        pop, s = self._check()
        if name in SCALARS or name in VECTORS or name in INT_VECTORS or name in SLOTS or name == "pos":
            getattr(pop, name)[s] = value
        elif name == "known_secret":
            pop.known_secret[s] = -1 if value is None else value
        elif name == "last_zone":
            pop.last_zone[s] = (-1, -1) if value is None else value
        elif name == "origin":
            pop.origin[s] = ORIGINS.index(value)
        elif name == "damage":
            pop.set_damage(s, value)
        elif name == "zones_eaten":
            pop.zones_eaten[s] = False
            for t, z in value:
                pop.zones_eaten[s, t, z] = True
        elif name == "brain":
            pop.set_brain(s, value)
        else:
            raise AttributeError(f"NPC has no field {name!r}")

    def __eq__(self, other):
        return (isinstance(other, NPCView) and other._pop is self._pop
                and (other._world, other._id) == (self._world, self._id))

    def __hash__(self):
        return hash((id(self._pop), self._world, self._id))

    def __repr__(self):
        return f"NPCView(id={self._id}, slot={self._slot})"

    # The record's methods, reading through the view.
    fitness = NPC.fitness
    collapse_rate = NPC.collapse_rate

    def take_damage(self, cause: str, amount: float) -> None:
        """Single-NPC damage outside the tick's batches (e.g. smiting from a
        prayer): stamped like add_damage would with the current tick unknown,
        so it's given rank order within this NPC's existing causes."""
        pop, s = self._check()
        pop.health[s] -= amount
        i = CAUSE[cause]
        pop.damage[s, i] += amount
        if pop.damage_seq[s, i] == 0:
            pop.damage_seq[s, i] = int(pop.damage_seq[s].max()) + 1

    def main_damage_cause(self) -> str:
        return self._pop.main_damage_cause(self._check()[1])

    def record_zone(self, zone: tuple, still_in_last: bool) -> bool:
        rec = self._pop.record(self._check()[1])
        switched = rec.record_zone(zone, still_in_last)
        self.zones_eaten, self.zone_switches, self.last_zone = (
            rec.zones_eaten, rec.zone_switches, rec.last_zone)
        return switched

    def to_dict(self) -> dict:
        return self._pop.record(self._check()[1]).to_dict()

    def check_finite(self) -> None:
        self._pop.record(self._check()[1]).check_finite()

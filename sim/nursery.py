"""The nursery: start a fresh world from brains evolved somewhere else.

Selection needs deaths, but in play young NPCs must not die (DESIGN pillar 4).
So brains evolve offline under harsh rules (e.g. a big collapse_age_penalty),
get saved as a snapshot, and new worlds start from that snapshot's best
brains under the gentle play rules. See plan-m1 (archived; docs/RELATIONSHIPS.md), slice 4b.

A brain pool is a list of hall-of-fame entries ({"fitness", "generation", "rate",
"lineage", the track-record fields, "brain"}), best first by fitness.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import compost, creatures, keyed, sandbox, sight
from .brain import Brain
from .npc import NPC, random_memory_net, slot_inputs
from .work import work_inputs

# Outputs added after the base actions, newest last (eat_pack 2026-11-20, dig 2026-11-26,
# sandbox 2026-11-29): a brain from before them gains each missing one as a row with
# zero weights and the low new_output_bias.
TRAILING_ACTIONS = ("eat_pack", "dig", "sandbox", "strike")


def queue_start(sim) -> int:
    """Where the reaction queue's one-hots start in the sense vector. The groups
    after it are the memory slots, the work senses, the creature senses, then the "hole here"
    sense (Simulation.sense_layout is the reference; tests/test_compost.py and
    tests/test_creatures.py check the two agree)."""
    return (sim.n_inputs - sim.cfg.reaction_queue * sim.n_actions - slot_inputs(sim.cfg) - work_inputs(sim.cfg)
            - creatures.inputs(sim.cfg) - compost.inputs(sim.cfg))


def grow_to_world(brain: Brain, sim, rng) -> Brain:
    """A pool brain fitted to this world's hidden width (plan-brain-size BS1): a narrower one gains
    silent hidden units (`Brain.grow_hidden`); a wider one is refused (shrinking can't keep what it
    does). Call it before `split_worker`, so a split worker stays an exact copy of its forager.
    The one home of this rule: `seed_brains` and `o2_race.fit` both call it."""
    if brain.n_hidden > sim.cfg.hidden_units:
        raise ValueError(f"a pool brain doesn't fit this world: it has {brain.n_hidden} hidden units, the world "
                         f"{sim.cfg.hidden_units} (a narrower brain grows; a wider one can't shrink)")
    if 0 < brain.n_hidden < sim.cfg.hidden_units:
        brain = brain.grow_hidden(sim.cfg.hidden_units, rng)
    return brain


def add_new_outputs(brain: Brain, sim) -> Brain:
    """`brain` with the trailing outputs this world has and it lacks.

    With a reaction queue, each action is also an input: the queue sense is one
    block of n_actions one-hots per queued slot. So a brain lacking `missing`
    trailing actions also lacks `missing` inputs at the end of each block, and
    gains them there with zero weights (it senses its queue as before). Found
    2026-11-27: rung B's brains (99 inputs) didn't fit the compost world's 102
    (queue 3 x one new action); gotchas, "A new action is new inputs too".
    Call it before `Brain.widen`: widening first would append the missing
    columns at the end and shift every input after the queue."""
    trailing = 0
    while trailing < len(sim.actions) and sim.actions[-1 - trailing] in TRAILING_ACTIONS:
        trailing += 1
    missing = sim.brain_spec()[2] - brain.n_out
    if not 0 < missing <= trailing:
        return brain
    q, a_old = sim.cfg.reaction_queue, sim.n_actions - missing
    start = queue_start(sim)
    # Only a brain that has the old queue block (it may still lack the slot and
    # work senses after it, which widen appends later).
    if q and start + q * a_old <= brain.n_in <= sim.n_inputs - q * missing:
        brain = brain.insert_inputs([start + (i + 1) * a_old for i in range(q) for _ in range(missing)])
    for k in range(missing):
        brain = brain.add_output(sim.cfg.new_output_bias, at=sim.n_actions - missing + k)
    return brain


# Track-record fields of a hall-of-fame entry (plan-m2 slice R5) and their values
# for entries saved before they existed: one life of unknown merit, no copies.
TRACK_FIELDS = {"id": -1, "lives": 1.0, "excess_sum": 0.0, "copies": 0.0, "copy_excess_sum": 0.0,
                "kids": 0.0, "kids_alive": 0.0}   # children credited / still alive (child credit)


def hall_of_fame_entry(data: dict) -> dict:
    """A hall-of-fame entry from saved JSON (snapshots may be shared, so
    untrusted): known fields only, numbers checked finite."""
    entry = {"fitness": float(data["fitness"]), "generation": int(data["generation"]),
             "rate": float(data.get("rate", -1.0)), "lineage": float(data.get("lineage", -1.0)),
             **{k: float(data.get(k, v)) for k, v in TRACK_FIELDS.items()},
             "brain": Brain.from_dict(data["brain"])}
    entry["id"] = int(entry["id"])
    if data.get("raced"):                     # scripts/arena.py: the record is a race's
        entry["raced"] = float(data["raced"])
        if entry["raced"] != 1.0:             # a mark, not a score (it outranks merit)
            raise ValueError("a hall-of-fame entry's raced mark must be 0 or 1")
    numbers = [v for k, v in entry.items() if k != "brain"]
    if (not all(math.isfinite(v) for v in numbers) or entry["lives"] < 0 or entry["copies"] < 0
            or entry["kids"] < 0 or entry["kids_alive"] < 0):
        raise ValueError("a hall-of-fame entry holds a non-finite or negative number")
    return entry


def entry_to_dict(entry: dict) -> dict:
    return {**{k: v for k, v in entry.items() if k != "brain"}, "brain": entry["brain"].to_dict()}


def load_brain_pool(path: str | Path) -> list[dict]:
    """Every brain worth keeping from a snapshot folder, best first: the hall
    of fame plus the NPCs alive when it was saved."""
    state = json.loads((Path(path) / "state.json").read_text())
    pool = [hall_of_fame_entry(e) for e in state["hall_of_fame"]]
    for data in state["npcs"]:
        npc = NPC.from_dict(data)
        pool.append({"fitness": npc.fitness(), "generation": npc.generation,
                     "rate": npc.collapse_rate(), "lineage": npc.lineage, **TRACK_FIELDS,
                     "id": npc.id, "brain": npc.brain})
    pool.sort(key=lambda e: e["fitness"], reverse=True)   # stable, so ties keep file order
    return pool


def seed_brains(sim, pool: list[dict]) -> None:
    """Give a fresh world's NPCs the pool's brains, best first, and start its
    hall of fame from the pool's best.

    NPCs beyond the pool's size get mutated copies (keyed draws, so runs
    stay deterministic). Only brains and generations change, never mass.
    """
    if not pool:
        raise ValueError("the brain pool is empty")
    # Warm start (plan-memory-reaction MR1, MR2; plan-occupations O1): brains from
    # before the reaction queue, the memory slots or the work senses lack their
    # inputs, which come last in the sense vector (queue, then slots, then work),
    # so they gain them with zero weights and behave as before until mutation
    # uses them. A brain may lack any trailing run of these groups. A brain
    # without a memory net gets a new one (keyed by its pool index) when this
    # world has slots.
    # A brain from before eat_pack (5zorro, 2026-11-20), dig (2026-11-26), sandbox
    # (O5, 2026-11-29) or strike (HU2, 2026-12-08) lacks those outputs, the last actions: it gains a row each, and their
    # queue inputs (add_new_outputs). That comes first: widening first would shift the inputs.
    # The sandbox senses follow the other work senses as their own trailing group, so a brain
    # from a posts world without sandbox gains just them (fresh review 2026-11-29, F1).
    pool = [{**e, "brain": add_new_outputs(e["brain"], sim)} for e in pool]
    # The sandbox senses are themselves trailing groups (task, chime, chime buffer; G2b), so a pool
    # from a sandbox world without the chime seeds a chime world (review 2026-12-01).
    extra = sandbox.input_groups(sim.cfg) if sim.cfg.n_posts else ()
    groups = [g for g in (sim.cfg.reaction_queue * sim.n_actions, slot_inputs(sim.cfg),
                          work_inputs(sim.cfg) - sum(extra), *extra, creatures.inputs(sim.cfg),
                          compost.inputs(sim.cfg),       # the "hole here" sense: relay item PG
                          sight.inputs(sim.cfg)) if g]   # wall sight: relay item WS
    missing = {sum(groups[i:]) for i in range(len(groups))}
    pool = [{**e, "brain": e["brain"].widen(sim.n_inputs)}
            if sim.n_inputs - e["brain"].n_in in missing else e for e in pool]
    # The world's hidden width (plan-brain-size BS1: the width race starts every width from the same
    # hall): a narrower brain gains silent units, keyed by its pool index; a wider one is refused.
    pool = [{**e, "brain": grow_to_world(e["brain"], sim, sim.keys.stream(0, i, keyed.GROW_HIDDEN))}
            for i, e in enumerate(pool)]
    if sim.cfg.memory_slots:
        pool = [{**e, "brain": e["brain"].with_memory(
                    random_memory_net(sim.cfg, sim.n_inputs, sim.keys.stream(0, i, keyed.MEMORY_NET)))}
                if e["brain"].memory is None else e for i, e in enumerate(pool)]
    if sim.cfg.worker_net:       # O3: a pool without worker nets splits them off the forager
        pool = [{**e, "brain": e["brain"].split_worker()} if e["brain"].worker is None else e for e in pool]
    for entry in pool:
        try:
            entry["brain"].check(*sim.brain_spec())
        except ValueError as e:
            raise ValueError(
                f"a pool brain doesn't fit this world: {e}. dims, n_food_types, "
                f"n_nutrients, hidden_units, memory_units, food_scent, craving_sense, mate_sense, two_eat_actions "
                f"and worker_net (a pool with worker nets can't seed a one-net world) "
                f"must match the snapshot's (reaction_queue may be added to a pool without it; "
                f"pools saved before food scent need "
                f"food_scent=false).") from e
    cfg = sim.cfg
    # Their children live in another world. A race's mark stays with the race
    # (scripts/arena.py): here the entries earn their place like any other, or
    # a raced snapshot would pin its picks, frozen, in every world it seeds.
    pool = [{**{k: v for k, v in e.items() if k != "raced"}, "kids_alive": 0.0} for e in pool]
    if cfg.hall_of_fame_track_record:
        # Pool ids come from another world and could clash with this one's NPC
        # ids, so entries get fresh ones (only needed to credit the track record).
        for entry in pool:
            entry["id"], sim.next_id = sim.next_id, sim.next_id + 1
    for i, npc in enumerate(sim.npcs):
        entry = pool[i % len(pool)]
        brain = entry["brain"]
        if i >= len(pool):
            parent_rate = entry.get("rate", -1.0)
            brain, mutations, npc.lineage = sim.mutate_child(brain, parent_rate,
                                                             entry.get("lineage", -1.0), key_id=npc.id)
            npc.origin, npc.mutations, npc.parent_rate = "copy", mutations, parent_rate
        npc.source = int(entry.get("id", -1))     # an exact brain is a re-test of its entry
        npc.brain = brain
        npc.generation = entry["generation"]
    sim.hall_of_fame = pool[:cfg.hall_of_fame_size]

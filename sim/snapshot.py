"""Save and load whole simulations.

The plan: run the world without players until it stabilizes once, save that
as the baseline snapshot, and boot every new player from it instead of
re-deriving a fresh (and probably samey) world every time.

Format: a folder with world.npz (big arrays) and state.json (everything
else, including brains as plain lists so other engines can read them).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import creatures, sandbox, work
from .clock import SimClock
from .config import Config
from .npc import NPC
from .nursery import entry_to_dict, hall_of_fame_entry
from .simulation import Simulation
from .trials import MAX_TRIALS, TRIAL_KEYS
from .trials import limit as trial_limit

ARRAYS = ("soil", "food", "poop", "stink", "scent", "capacity", "profiles", "zones", "pheromone")
FORMAT = 4   # 2 added food scent (M1 slice 6); 3 added the zone map (M2);
             # 4: the G1 tick rules and keyed randomness (no rng state to save)

# Config fields added after snapshots existed, with the value that reproduces
# the behavior from before them. A snapshot saved without a field gets this
# value instead of today's default, so it resumes the way it was saved.
LEGACY = {
    "food_scent": False,           # M1 slice 6; without it, old brains wouldn't fit
    "busy_resets_idle": False,     # 2026-11-02
    "mutations_per_birth": 0.0,    # 2026-11-04: older worlds mutate per weight
    "mutation_lineage": False,     # 2026-11-04
    # Off by default today; listed so old snapshots stay off if a default flips.
    "hall_of_fame_track_record": False,   # 2026-11-04
    "two_eat_actions": False,             # 2026-11-05; old brains have one eat output
    "eat_pack_action": False,             # 2026-11-20; off by default too
    "compost_holes": False,               # 2026-11-26; off by default too
    "sandbox": False,                     # 2026-11-29 (O5a); off by default too
    "sandbox_chime": False,               # 2026-11-30 (relay item G1); off by default too
    "sandbox_chime_cue": 0.0,             # 2026-12-02 (relay item G2b); off by default too
    "sandbox_chime_memory": 0,            # 2026-12-02 (relay item G2b); off by default too
    "sandbox_filler": False,              # 2026-12-06 (relay item O5s step 2b); off by default too
    "sandbox_countup": False,             # 2026-12-06 (relay item O5s step 2c); off by default too
    "sandbox_margin": 0,                  # 2026-12-06 (relay item LW1); off by default too
    "post_moves": False,                  # 2026-12-06 (relay item LW2); off by default too
    "post_far_pain": 0.0,                 # 2026-12-06 (relay item LW3); off by default too
    "post_owners": 0,                     # 2026-12-11 (relay item LW8); off by default too
    "post_pain_others": False,            # 2026-12-11 (relay item LW8); off by default too
    "creature_counts": "",                # 2026-12-08 (plan-hunting HU1); off by default too
    "hunting": False,                     # 2026-12-08 (plan-hunting HU2); off by default too
    "hole_sense": False,                  # 2026-12-09 (relay item PG); off by default too
    "wall_sight": 0,                      # 2026-12-10 (relay item WS); off by default too
    "dole_satiation": 1.0,                # 2026-11-26: saved before the gate, the old rule
    "topup_crossover": False,             # 2026-11-06
    "hall_of_fame_frozen": False,         # 2026-11-06
    "hall_of_fame_birth_weight": 0.0,     # 2026-11-06
    "hall_of_fame_child_credit": False,   # 2026-11-06
    "hall_of_fame_trials": 0,             # 2026-11-06
    "craving_sense": False,               # 2026-11-06; old brains lack its inputs
    "mate_sense": False,                  # 2026-11-06; old brains lack its inputs
    "actions_off": "",                    # 2026-11-06
    "extra_stay_actions": 0,              # 2026-11-06
    "precision": "float64",               # 2026-11-06; research scripts default to float32
    "poop_diffusion": 0.0,                # 2026-11-08 (plan-m3 S3b)
    "soil_diffusion": 0.0,                # 2026-11-08: default 0.1 since; older worlds mined their soil
    "reaction_queue": 0,                  # 2026-11-10 (plan-memory-reaction MR1)
    "memory_slots": 0,                    # 2026-11-10 (plan-memory-reaction MR2)
}


def trial_candidate(data: dict) -> dict:
    """A hall-of-fame candidate on trial from saved JSON (untrusted, like entries)."""
    candidate = hall_of_fame_entry(data)
    for key in TRIAL_KEYS:
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_TRIALS + 1:
            raise ValueError(f"a hall-of-fame candidate's {key} must be a whole number within 0-{MAX_TRIALS + 1}")
        candidate[key] = value
    return candidate


def save_snapshot(sim: Simulation, path: str | Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path / "world.npz", **{k: getattr(sim.world, k) for k in ARRAYS})
    state = {
        "format": FORMAT,
        "config": sim.cfg.to_dict(),
        "tick": sim.tick,
        "holes": [[*cell, end] for cell, end in sorted(sim.holes.items())],
        "sandbox": sandbox.to_state(sim) if sim.cfg.sandbox else None,
        **({"creatures": creatures.to_state(sim)} if sim.cfg.creature_counts else {}),   # plan-hunting HU1
        **({"posts": [list(c) for c, _ in sim.posts]} if sim.cfg.post_moves else {}),   # LW2: they move
        "next_id": sim.next_id,
        "shrines": [list(s) for s in sim.world.shrines],
        "clock": sim.clock.to_dict(),
        "deity": sim.deity.to_dict(),
        "npcs": [n.to_dict() for n in sim.npcs],
        "hall_of_fame": [entry_to_dict(e) for e in sim.hall_of_fame],
        "trials": [entry_to_dict(c) for c in sim.trials],
    }
    (path / "state.json").write_text(json.dumps(state))
    return path


def _checked(name: str, loaded: np.ndarray, fresh: np.ndarray, cfg: Config) -> np.ndarray:
    """A world array from a (possibly shared, untrusted) snapshot must have the
    shape this config makes, hold real numbers, and (zones) valid patch indices."""
    if loaded.shape != fresh.shape:
        raise ValueError(f"world array {name} has shape {loaded.shape}, expected {fresh.shape}")
    if name == "zones":
        if not np.issubdtype(loaded.dtype, np.integer):
            raise ValueError(f"world array zones must hold integers, not {loaded.dtype}")
        if loaded.min() < -1 or loaded.max() >= cfg.food_patches_per_type:
            raise ValueError("world array zones holds patch indices out of range")
        return loaded.copy()
    if not np.issubdtype(loaded.dtype, np.floating) or not np.isfinite(loaded).all():
        raise ValueError(f"world array {name} must hold finite real numbers")
    return loaded.astype(float)


def load_snapshot(path: str | Path, log_every: int = 100) -> Simulation:
    path = Path(path)
    state = json.loads((path / "state.json").read_text())
    if state.get("format", 1) < 4:
        # Saved under the old tick rules: resuming would continue a different
        # world. Its brains still work as a pool (--brains-from).
        raise ValueError(f"{path} predates the G1 tick rules (format {state.get('format', 1)}); "
                         f"it can't be resumed, but its brains can seed a new world (--brains-from)")
    config = {**LEGACY, **state["config"]}   # fields the snapshot predates keep the old behavior
    sim = Simulation(Config.from_dict(config), populate=False, log_every=log_every)
    with np.load(path / "world.npz") as arrays:
        for k in ARRAYS:
            if k in arrays:   # older formats lack scent (stays zeros) or zones (World rebuilt them from the seed)
                # In place: the world's arrays are views into its batch's (simulation.py).
                getattr(sim.world, k)[...] = _checked(k, arrays[k], getattr(sim.world, k), sim.cfg)
    sim.world.shrines = [tuple(s) for s in state["shrines"]]
    if "posts" in state:                 # moved posts (Config.post_moves, LW2); the starts follow from the config
        if not sim.cfg.post_moves:       # as sandbox.from_state: no state a world's rules can't make
            raise ValueError("saved post cells in a world without post_moves")
        cells = work.check_posts(sim.cfg, state["posts"], sim.world.wall)
        sim.posts = [(c, start) for c, (_, start) in zip(cells, sim.posts)]
        sim.world.quiet = work.quiet_mask(sim.cfg, sim.posts, sim.world.wall)
    sim.world_changed()                  # also refreshes the batch's cached post cells
    sim.tick = state["tick"]
    sim.holes = {tuple(h[:-1]): h[-1] for h in state.get("holes", [])}   # open compost holes
    sandbox.from_state(sim, state.get("sandbox"))                          # sandbox tasks (O5)
    if "creatures" in state and not sim.cfg.creature_counts:             # as sandbox: no state the rules can't make
        raise ValueError("saved creatures in a world without creature_counts")
    creatures.from_state(sim, state.get("creatures"))                      # plan-hunting HU1
    sim.next_id = state["next_id"]
    sim.clock = SimClock.from_dict(state["clock"])
    sim.deity.load_dict(state["deity"])
    npcs = [NPC.from_dict(n) for n in state["npcs"]]
    hall_of_fame = [hall_of_fame_entry(e) for e in state["hall_of_fame"]]
    saved = state.get("trials", [])                                       # absent before trials
    if len(saved) > trial_limit(sim.cfg) + MAX_TRIALS:                   # + clones of the newest
        raise ValueError(f"{len(saved)} hall-of-fame candidates is more than this world allows")
    candidates = [trial_candidate(c) for c in saved]
    for brain in [n.brain for n in npcs] + [e["brain"] for e in hall_of_fame + candidates]:
        brain.check(*sim.brain_spec())                                    # before they're stored
    sim.npcs, sim.hall_of_fame, sim.trials = npcs, hall_of_fame, candidates
    sandbox.check_owners(sim)                                             # needs the NPCs
    return sim

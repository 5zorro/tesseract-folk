"""Compost holes (5zorro, 2026-11-26: "can there be an action to 'dig compost
hole' that protects stink the same way an outhouse does, but can only be done
outside of city limits?"; "a tiny hole can be dug in a single tick that takes up
only one poop"; "fills up and only lasts n ticks, whatever comes first").

With `compost_holes` on, brains get one more output, `dig` (the last action, after
`eat_pack`), and no new senses of their own (the optional "hole here" sense is `Config.hole_sense`,
`inputs` and `sense` below); but in a reaction-queue world the queue
sense has one more one-hot per slot (gotchas, "A new action is new inputs too"). `dig` makes the NPC's cell a hole for
`compost_hole_ticks` ticks (from the next tick: dig resolves after the
tick's poops), refused within `compost_city_radius` of any post (the city;
a world without posts has none) or where a hole is already open. The next `poop`
action on that cell goes straight into its soil (buried: no poop pool, so no
stink) and closes the hole. Accidents and the dead still drop poop as before.

Potty pain (Config.potty_pain, relay item D) is the consequence that makes a hole
worth digging; its settings are checked here with the holes', though it applies
with holes off too (then every poop outside an outhouse hurts).

Holes live per world in `sim.holes` ({cell: tick it closes}), shared by both
engines through these helpers. `dig` resolves in its own phase after every other
action, so a poop never lands in a hole dug the same tick.
"""
from __future__ import annotations

import math

import numpy as np

from .world import wrapped_delta

COMPOST_COUNTERS = ("holes_dug", "holes_refused", "holes_expired", "hole_poops")


def check_settings(cfg) -> None:
    if cfg.hole_sense and not cfg.compost_holes:
        raise ValueError("hole_sense needs compost_holes (there are no holes to sense)")
    if not (math.isfinite(cfg.compost_city_radius) and cfg.compost_city_radius >= 0):
        raise ValueError(f"compost_city_radius must be a number >= 0, got {cfg.compost_city_radius!r}")
    if int(cfg.compost_hole_ticks) != cfg.compost_hole_ticks or cfg.compost_hole_ticks < 1:
        raise ValueError(f"compost_hole_ticks must be a whole number >= 1, got {cfg.compost_hole_ticks!r}")
    if not (math.isfinite(cfg.potty_pain) and cfg.potty_pain >= 0):
        raise ValueError(f"potty_pain must be a number >= 0, got {cfg.potty_pain!r}")
    if int(cfg.potty_pain_ticks) != cfg.potty_pain_ticks or cfg.potty_pain_ticks < 1:
        raise ValueError(f"potty_pain_ticks must be a whole number >= 1, got {cfg.potty_pain_ticks!r}")


def inputs(cfg) -> int:
    """The "hole here" sense's size (Config.hole_sense; relay item PG)."""
    return 1 if cfg.hole_sense else 0


def sense(sim, npc) -> np.ndarray:
    """1.0 while `npc`'s cell holds an open hole (both engines call this, so they match exactly)."""
    return np.array([1.0 if tuple(int(v) for v in npc.pos) in sim.holes else 0.0])


def in_city(cfg, posts, cell) -> bool:
    """Within compost_city_radius (wrapped distance) of any post's cell (one
    array test over the posts: review 5b measured 46 us a call per-post in 4D)."""
    if not posts:
        return False
    d = wrapped_delta(np.asarray(cell), np.array([p[0] for p in posts]), cfg.size)
    return bool(np.any(np.sum(d.astype(float) ** 2, axis=-1) <= cfg.compost_city_radius ** 2))


def prune(sim) -> None:
    """At the start of a tick: close holes whose last tick has passed."""
    done = [cell for cell, end in sim.holes.items() if end < sim.tick]
    for cell in done:
        del sim.holes[cell]
    if done:
        sim.stats.count("holes_expired", len(done))


def dig(sim, pos) -> bool:
    cell = tuple(int(v) for v in pos)
    if cell in sim.holes or in_city(sim.cfg, sim.posts, cell):
        sim.stats.count("holes_refused")
        return False
    sim.holes[cell] = sim.tick + int(sim.cfg.compost_hole_ticks)
    sim.stats.count("holes_dug")
    return True


def bury(sim, pos, mass: float) -> float | None:
    """A poop onto an open hole: into the cell's soil, and the hole closes.
    Returns the mass the soil actually gained (exact transfer, rule 1: the
    caller takes that from the bowel), or None where there is no open hole."""
    cell = tuple(int(v) for v in pos)
    if cell not in sim.holes:
        return None
    before = sim.world.soil[cell]
    sim.world.soil[cell] += mass
    del sim.holes[cell]
    sim.stats.count("hole_poops")
    return float(sim.world.soil[cell] - before)

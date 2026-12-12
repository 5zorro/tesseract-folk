"""Sandbox duties at a post (docs/plan-occupations.md slice O5; 5zorro, 2026-11-03 and
2026-11-29): an occupation area bigger than the post's cell, with stations, and tasks
that open at the stations on a timer while the post's shift is on. O5a builds the area,
two stations and the first task kind, a decaying timer: a task opens at a station and
goes away if nobody works it within `sandbox_task_ticks`.

The rules (the AI-LLM's choices, recorded in the plan's O5 section):
- **Area:** `sandbox_width` x `sandbox_depth` cells along axes 0 and 1, from the post's
  cell upward (other axes: the post's own coordinate), plus a ring of `sandbox_margin` cells
  on every side along axes 0 and 1 (relay item LW1; 0 = no ring) that holds no station. With
  sandbox on, "at the post" (wages, the walk, post pain, the within-reach sense) means within
  reach of the post's cell or anywhere in the area, ring included (`at_post`).
- **Stations:** two, at the area's opposite corners: the post's cell (station 0, "bottom
  left") and the far corner (station 1, "top right").
- **Tasks (a script picks them):** one at a time per post, only on shift. A task opens at
  the first shift tick, then `sandbox_gap` ticks after the last one ended; stations
  alternate (the post's tasks so far, mod 2). A task is open for `sandbox_task_ticks`
  ticks, its opening tick included.
- **The action:** `sandbox` (a new output after `dig`). It works the open task when the NPC
  holds that post and stands on the task's station; the first such NPC in the tick's
  priority order gets it (first come, first served). It resolves with `dig`, after every
  other action. Anything else is refused (counted).
- **Effort** (`sandbox_effort`, card G2-a option a, 5zorro 2026-12-02; off by default): every
  press, done or refused, burns `sandbox_effort` extra ticks of `nutrient_decay` at once, so
  pressing is aversive as human effort is. Nutrients are levels, not mass, so rule 1 is untouched.
- **Pay:** each task done adds `sandbox_wage` to the worker's next wage payment (the meal
  breaks or the shift's end, graded wage rules "meal" and "pack"), out of the soil like the
  wage itself (rule 1).
- **Senses ("smell"):** with sandbox on, the work senses gain 2 + dims: a task is open at my
  post, its time left (/ sandbox_task_ticks), and the direction to its station (/ half the
  world, like the post's direction). All zero without a post or an open task.

State per world, shared by both engines through these helpers: `sim.tasks` (per post:
open station or -1, last open tick, next opening tick, tasks opened so far), with
`sandbox_per_npc` `sim.npc_tasks` instead (the same record per NPC id; "Per-NPC tasks" below), and
`sim.sandbox_done` ({NPC id: tasks done since its last payment}).

**The chime** (`sandbox_chime`, relay item G1, 5zorro 2026-11-30: a memory gym, "chime
first"; the AI-LLM's choices, recorded in docs/plan-memory-reaction.md "MR3"): when a task
is due, its station is drawn at random (keyed on the post, purpose CHIME), not alternated,
so the last task says nothing about the next. A chime names the station to the post's
workers on that tick only (2 more senses, a one-hot of the station, after the others), and
the task can be worked only `sandbox_chime_delay` ticks later; it then stays open
`sandbox_task_ticks` ticks. The other task senses stay dark (zero) with the chime on, so
nothing marks the task after the chime. The record's OPENED is the tick the task can be
worked from (the chime sounded `sandbox_chime_delay` ticks before it).

**G2b's two additions to the chime** (relay item G2b, 5zorro 2026-12-01, "race both"; the AI-LLM's
choices, recorded in docs/plan-memory-reaction.md "MR3"; both off by default):
- **The cue** (`sandbox_chime_cue`): the task senses (open, time left, direction to the station)
  shown at this strength alongside the chime, from the chime's tick until the task ends (0: dark,
  as above; 1: as without the chime). Rounds can fade it out. While the task waits out its delay,
  "time left" reads above 1 (it counts to the end of the workable window).
- **The chime buffer** (`sandbox_chime_memory` > 0): scripted short-term memory, anatomy like a
  sense (rule 6 holds: what the NPC does with it is learned). Each NPC holding the post when its
  chime sounds keeps its own copy, `sim.chime_heard` ({NPC id: (tick heard, station)}), filled only
  by its own hearing; it reads as N_STATIONS more senses (after the chime's): the heard station's
  slot is 1 - age / sandbox_chime_memory (1 on the chime's tick, 0 after that many ticks), whatever
  became of the task and wherever the NPC went, as long as it holds a post: an NPC without a post
  senses no sandbox senses, the buffer included (the array engine computes the work senses only for
  post holders; posts are never released today). A later chime overwrites it.

**Per-NPC tasks** (`sandbox_per_npc`, relay item O5s step 1, card O5r; the AI-LLM's choices, recorded in
docs/plan-occupations.md slice O5 "O5s"; off by default): each post holder keeps its own task record,
`sim.npc_tasks` ({NPC id: the same four numbers a post's record holds}), made the first tick it holds a post
and advanced by the same rules as a post's (opens at its first shift tick, then `sandbox_gap` after the last
ended; with the chime, its station is drawn keyed on the NPC's id and only the owner hears it). Only the owner
can work its task, at the post's shared stations (several NPCs may stand on one cell), and its senses read
its own task. The per-post records (`sim.tasks`) stay idle in this mode, so scripts that read them (the
viewer, the gym) see no task. Dead NPCs' records are dropped once a day, as the tallies are. A record is
not reset if its owner's post changes: posts are never released or swapped today; a rule that gives an NPC
another post must reset it. A post's place moving (Config.post_moves, relay item LW2) needs no reset: it moves at
its shift's first tick off, when every task record of that post is already closed. A chime buffer
(sandbox_chime_memory) that spans the move still names a station index, now at the new place.

**The filler** (`sandbox_filler`, relay item O5s step 2b, card O5r's "always-on filler", the accounting books;
the AI-LLM's choices, recorded in docs/plan-occupations.md slice O5 "O5s"; off by default): a third station,
FILLER_STATION, at the area's middle cell (offsets (width - 1) // 2 and (depth - 1) // 2 from the post's
cell, so the area must be bigger than 2 x 2), open to every post holder whenever its shift is on. A press
there pays `sandbox_filler_wage` (added to the next wage payment, as a task's pay is) at most once every
`sandbox_filler_ticks` ticks per NPC; a press during that wait is refused, so pressing on every tick is no
money pump. Its "needs work" smell is its own group of 2 + dims senses, after the chime's (the count-up's
comes after it): ready now (1 or 0),
the wait left (/ sandbox_filler_ticks; 0 when ready), and the direction to the filler station; all zero off
shift or without a post. State: `sim.filler` ({NPC id: [the first tick it pays again, presses owed pay]}),
per NPC in either task mode; dead NPCs' entries are dropped once a day.

**The count-up** (`sandbox_countup`, relay item O5s step 2c, card O5r's "count-up exact tick"; the AI-LLM's
choices, recorded in docs/plan-occupations.md slice O5 "O5s"; off by default; needs `sandbox_per_npc`, because
a shared count-up would be spoiled by any of a post's ~15 workers pressing early): each post holder's own
second task, `sim.countup` ({NPC id: [station, target tick, next opening tick, opened so far]}). It opens on
its owner's shift (first at the shift's first tick, then `sandbox_gap` after the last one ended) at a task
station, alternating and starting at station 1 (so at a shift's start it and the countdown sit at opposite
corners), with a target `sandbox_countup_ticks` ahead. A press on its station on the target tick does it
(`sandbox_wage`, through the same tally as a task); a press there before the target spoils it (closed, unpaid,
counted); it expires on the tick after the target. One press does one thing, in this order: the count-up on
its target, the filler, the countdown, then a count-up spoiled early (so working the countdown on a shared
station never spoils the count-up). Its smell is its own sense group (2 + dims, the last): open, the ticks to
the target (/ sandbox_countup_ticks; 0 on the target tick), the direction to its station. Dead owners' records
are dropped once a day, an open one counted unfinished.

With the chime on (the AI-LLM's choice, recorded after the fresh review of 2026-12-06): the filler's and the
count-up's senses stay lit, and the count-up's station alternates rather than being drawn: the chime makes only
the countdown a memory test. No world has run them together yet.
"""
from __future__ import annotations

import math

import numpy as np

from . import keyed
from .world import wrapped_delta

# With the chime, "opened" counts chimes: a task chimed but not yet workable when the shift ends
# counts as unfinished.
# sandbox_unfinished: still open when the shift ended, or (per-NPC tasks) when its dead owner's record was
# dropped (so opened = done + expired + unfinished, plus one for each task open now)
# sandbox_filler_done: filler presses paid (not tasks: outside the opened = done + ... sum)
SANDBOX_COUNTERS = ("sandbox_opened", "sandbox_done", "sandbox_expired", "sandbox_unfinished", "sandbox_refused",
                    "sandbox_filler_done")
# The count-up's own counters (opened = done + spoiled + expired + unfinished, plus one for each open now)
COUNTUP_COUNTERS = ("sandbox_countup_opened", "sandbox_countup_done", "sandbox_countup_spoiled",
                    "sandbox_countup_expired", "sandbox_countup_unfinished")
N_STATIONS = 2       # the task stations (the countdown's and the chime's); the filler's is apart
FILLER_STATION = N_STATIONS
FILLER_NEXT, FILLER_OWED = range(2)   # a filler record: the first tick a press pays again, presses owed pay
# A task record (a post's, sim.tasks[post], or an NPC's, sim.npc_tasks[id]) is a list of four whole numbers:
STATION, OPENED, NEXT, COUNT = range(4)   # open station (-1: none), tick it opened, next opening tick, opened so far
TARGET = OPENED      # a count-up record is laid out as a task's, with its target tick where OPENED is
MAX_TALLY = 10_000   # tasks one NPC may be owed pay for in a loaded snapshot (far above any real shift)


def check_settings(cfg) -> None:
    for name in ("sandbox_width", "sandbox_depth", "sandbox_task_ticks", "sandbox_gap", "sandbox_chime_delay",
                 "sandbox_chime_memory", "sandbox_filler_ticks", "sandbox_countup_ticks", "sandbox_margin"):
        v = getattr(cfg, name)
        low = 0 if name in ("sandbox_gap", "sandbox_chime_delay", "sandbox_chime_memory", "sandbox_margin") else 1
        if int(v) != v or v < low:
            raise ValueError(f"{name} must be a whole number >= {low}, got {v!r}")
    if cfg.sandbox_chime and not cfg.sandbox:
        raise ValueError("sandbox_chime needs sandbox")
    if cfg.sandbox_per_npc and not cfg.sandbox:
        raise ValueError("sandbox_per_npc needs sandbox")
    if cfg.sandbox_filler and not cfg.sandbox:
        raise ValueError("sandbox_filler needs sandbox")
    if cfg.sandbox_countup and not cfg.sandbox_per_npc:
        raise ValueError("sandbox_countup needs sandbox_per_npc (a shared count-up is spoiled by anyone pressing early)")
    if cfg.sandbox_countup and cfg.sandbox_countup_ticks >= cfg.shift_length:
        raise ValueError("sandbox_countup_ticks must be shorter than shift_length (else no count-up can be done)")
    if not (math.isfinite(cfg.sandbox_filler_wage) and cfg.sandbox_filler_wage >= 0):
        raise ValueError(f"sandbox_filler_wage must be a number >= 0, got {cfg.sandbox_filler_wage!r}")
    if not (math.isfinite(cfg.sandbox_chime_cue) and 0 <= cfg.sandbox_chime_cue <= 1):
        raise ValueError(f"sandbox_chime_cue must be within 0-1, got {cfg.sandbox_chime_cue!r}")
    if (cfg.sandbox_chime_cue or cfg.sandbox_chime_memory) and not cfg.sandbox_chime:
        raise ValueError("sandbox_chime_cue and sandbox_chime_memory need sandbox_chime")
    if cfg.sandbox_chime and cfg.sandbox_chime_delay >= cfg.shift_length:
        raise ValueError("sandbox_chime_delay must be shorter than shift_length (else no task can be worked)")
    if not (math.isfinite(cfg.sandbox_wage) and cfg.sandbox_wage >= 0):
        raise ValueError(f"sandbox_wage must be a number >= 0, got {cfg.sandbox_wage!r}")
    if not (math.isfinite(cfg.sandbox_effort) and cfg.sandbox_effort >= 0):
        raise ValueError(f"sandbox_effort must be a number >= 0, got {cfg.sandbox_effort!r}")
    if not cfg.sandbox:
        return
    if not cfg.n_posts:
        raise ValueError("sandbox needs posts (n_posts > 0)")
    if cfg.dims < 2:
        raise ValueError("sandbox needs dims >= 2 (the area spans axes 0 and 1)")
    if cfg.sandbox_width * cfg.sandbox_depth < 2:
        raise ValueError("sandbox needs an area of at least 2 cells (two stations)")
    if cfg.sandbox_filler and cfg.sandbox_width <= 2 and cfg.sandbox_depth <= 2:
        raise ValueError("sandbox_filler needs an area bigger than 2 x 2 (its middle cell would be a task station)")
    if max(cfg.sandbox_width, cfg.sandbox_depth) + 2 * cfg.sandbox_margin > cfg.size // 2:
        raise ValueError("sandbox area (with its ring, sandbox_margin) is wider than half the world")
    if cfg.wage_rule not in ("meal", "pack"):
        raise ValueError("sandbox pays with the graded wage: wage_rule must be meal or pack")


def input_groups(cfg) -> tuple:
    """The sandbox senses' groups, in sense order (see the module docstring): the open task's
    2 + dims, the chime's N_STATIONS with sandbox_chime, the chime buffer's N_STATIONS with
    sandbox_chime_memory, the filler's 2 + dims, the count-up's 2 + dims (`_layout`). Widening by appending (sim/nursery.py
    seed_brains, `o2_race.fit`) seats a pool correctly only when its missing groups are the last ones: a pool without
    the chime in a world with the filler or count-up needs `o2_race.insert_sandbox_groups` (gotchas.md)."""
    return tuple(size for _, _, size in _layout(cfg))


def layout(cfg) -> list[tuple]:
    """The sandbox sense groups in order, as (name, first index within the sandbox senses, size), present groups
    only: for scripts that place a group's columns in a brain (the public face of `_layout`)."""
    return _layout(cfg)


def _layout(cfg) -> list[tuple]:
    """The sandbox sense groups in order, as (name, first index, size), present groups only: the one place
    their order lives (input_groups and sense read it)."""
    if not cfg.sandbox:
        return []
    # The chime is tested again with the buffer: this may run before check_settings refuses a buffer
    # without the chime (a Simulation sizes its senses first).
    sizes = (("task", 2 + cfg.dims), ("chime", N_STATIONS if cfg.sandbox_chime else 0),
             ("buffer", N_STATIONS if cfg.sandbox_chime and cfg.sandbox_chime_memory else 0),
             ("filler", 2 + cfg.dims if cfg.sandbox_filler else 0),
             ("countup", 2 + cfg.dims if cfg.sandbox_countup else 0))
    out, start = [], 0
    for name, size in sizes:
        if size:
            out.append((name, start, size))
            start += size
    return out


def inputs(cfg) -> int:
    """Senses sandbox adds to the work senses (input_groups, summed)."""
    return sum(input_groups(cfg))


def pays(cfg) -> bool:
    """Whether sandbox work earns anything (a task's or the filler's pay), so a wage payment is due even at wage 0."""
    return bool(cfg.sandbox) and (cfg.sandbox_wage > 0 or (cfg.sandbox_filler and cfg.sandbox_filler_wage > 0))


def station_cell(cfg, post_cell, k: int) -> tuple:
    """Station k's cell for a post at `post_cell` (0: the post's cell, 1: the far corner,
    FILLER_STATION: the middle cell)."""
    cell = [int(v) for v in post_cell]
    if k == FILLER_STATION:
        cell[0] = (cell[0] + (cfg.sandbox_width - 1) // 2) % cfg.size
        cell[1] = (cell[1] + (cfg.sandbox_depth - 1) // 2) % cfg.size
    elif k:
        cell[0] = (cell[0] + cfg.sandbox_width - 1) % cfg.size
        cell[1] = (cell[1] + cfg.sandbox_depth - 1) % cfg.size
    return tuple(cell)


def in_area(cfg, pos, post_cell) -> np.ndarray:
    """Whether pos (one cell, or rows of cells) lies in the area of the post at post_cell
    (rows too), its ring (sandbox_margin) included. Works on one cell or on arrays (both engines use it)."""
    d = wrapped_delta(np.asarray(post_cell), np.asarray(pos), cfg.size)   # pos minus the post, wrapped
    m = int(cfg.sandbox_margin)
    inside = ((d[..., 0] >= -m) & (d[..., 0] < cfg.sandbox_width + m)
              & (d[..., 1] >= -m) & (d[..., 1] < cfg.sandbox_depth + m))
    if d.shape[-1] > 2:
        inside &= np.all(d[..., 2:] == 0, axis=-1)
    return inside


def fresh_task() -> list[int]:
    """A task record with no task open (STATION, OPENED, NEXT, COUNT)."""
    return [-1, 0, 0, 0]


def fresh_tasks(n_posts: int) -> list[list[int]]:
    """Per post: a task record."""
    return [fresh_task() for _ in range(n_posts)]


def step(sim) -> None:
    """At the start of a tick, after the workers are tended: per post, close a task whose
    time is up, then open one if the shift is on and its gap has passed. Off shift no
    task is open, and the next one opens at the shift's first tick."""
    cfg = sim.cfg
    if sim.tick % cfg.day_length == 0 and (sim.sandbox_done or sim.chime_heard or sim.npc_tasks or sim.filler
                                             or sim.countup):
        # once a day: drop what the dead left (tallies of NPCs that died before being paid, buffers,
        # per-NPC records), so it doesn't pile up; a dead owner's open task counts as unfinished
        alive = {int(n.id) for n in sim.npcs if n.alive}
        sim.sandbox_done = {k: v for k, v in sim.sandbox_done.items() if k in alive}
        sim.chime_heard = {k: v for k, v in sim.chime_heard.items()
                           if k in alive and sim.tick - v[0] < cfg.sandbox_chime_memory}
        for k, t in sim.npc_tasks.items():
            if k not in alive and t[STATION] >= 0:
                sim.stats.count("sandbox_unfinished")
        sim.npc_tasks = {k: v for k, v in sim.npc_tasks.items() if k in alive}
        sim.filler = {k: v for k, v in sim.filler.items() if k in alive}
        for k, c in sim.countup.items():
            if k not in alive and c[STATION] >= 0:
                sim.stats.count("sandbox_countup_unfinished")
        sim.countup = {k: v for k, v in sim.countup.items() if k in alive}
    if cfg.sandbox_per_npc:            # each holder's own record, on its post's shift
        for npc in sim.npcs:
            if npc.alive and npc.post >= 0:
                i = int(npc.id)
                start = sim.posts[int(npc.post)][1]
                _advance(sim, sim.npc_tasks.setdefault(i, fresh_task()), i, start, lambda i=i: (i,))
                if cfg.sandbox_countup:
                    _advance_countup(sim, sim.countup.setdefault(i, fresh_task()), start)
        return
    for k, (cell, start) in enumerate(sim.posts):
        _advance(sim, sim.tasks[k], k, start,
                 lambda k=k: [int(n.id) for n in sim.npcs if n.alive and int(n.post) == k])


def _advance(sim, t: list, key: int, start: int, hearers) -> None:
    """One task record at the start of a tick (a post's, or with sandbox_per_npc an NPC's): close
    a task whose time is up, then open one if the shift (which starts at `start`) is on and its gap
    has passed. `key` keys the chime's draw (the post, or the NPC's id); `hearers()` gives the ids
    that keep the chime in their buffer (the post's workers, or the owner)."""
    cfg = sim.cfg
    if (sim.tick - start) % cfg.day_length >= cfg.shift_length:
        if t[STATION] >= 0:
            sim.stats.count("sandbox_unfinished")
        t[STATION], t[NEXT] = -1, 0
        return
    if t[STATION] >= 0 and sim.tick >= t[OPENED] + cfg.sandbox_task_ticks:
        t[STATION], t[NEXT] = -1, sim.tick + cfg.sandbox_gap
        sim.stats.count("sandbox_expired")
    if t[STATION] < 0 and sim.tick >= t[NEXT]:
        if cfg.sandbox_chime:      # a random station, named now, workable after the delay
            station = int(sim.keys.uniform(sim.tick, key, keyed.CHIME)[0] * N_STATIONS)
            t[STATION], t[OPENED] = station, sim.tick + int(cfg.sandbox_chime_delay)
            if cfg.sandbox_chime_memory:    # each hearer keeps its own copy
                for i in hearers():
                    sim.chime_heard[i] = (sim.tick, station)
        else:
            t[STATION], t[OPENED] = t[COUNT] % N_STATIONS, sim.tick
        t[COUNT] += 1
        sim.stats.count("sandbox_opened")


def _advance_countup(sim, c: list, start: int) -> None:
    """One NPC's count-up record at the start of a tick: closed off shift (counted unfinished if open),
    expired the tick after its target, then opened if the shift is on and its gap has passed."""
    cfg = sim.cfg
    if (sim.tick - start) % cfg.day_length >= cfg.shift_length:
        if c[STATION] >= 0:
            sim.stats.count("sandbox_countup_unfinished")
        c[STATION], c[NEXT] = -1, 0
        return
    if c[STATION] >= 0 and sim.tick > c[TARGET]:
        c[STATION], c[NEXT] = -1, sim.tick + cfg.sandbox_gap
        sim.stats.count("sandbox_countup_expired")
    if c[STATION] < 0 and sim.tick >= c[NEXT]:
        c[STATION], c[TARGET] = (c[COUNT] + 1) % N_STATIONS, sim.tick + int(cfg.sandbox_countup_ticks)
        c[COUNT] += 1
        sim.stats.count("sandbox_countup_opened")


def task_of(sim, npc) -> list | None:
    """The task record an NPC works: its post's, or with sandbox_per_npc its own (None: no post,
    or no record yet)."""
    if npc.post < 0:
        return None
    if sim.cfg.sandbox_per_npc:
        return sim.npc_tasks.get(int(npc.id))
    return sim.tasks[int(npc.post)]


def _chiming(sim, t: list) -> bool:
    return bool(sim.cfg.sandbox_chime) and t[STATION] >= 0 and sim.tick == t[OPENED] - sim.cfg.sandbox_chime_delay


def record_chiming(sim, t: list) -> bool:
    """Whether task record t's chime sounds this tick (a post's or, with sandbox_per_npc, an NPC's record)."""
    return _chiming(sim, t)


def record_workable(sim, t: list) -> bool:
    """Whether a task record has a task that can be worked now (open, and past the chime's delay)."""
    return t[STATION] >= 0 and sim.tick >= t[OPENED]


def _post_task(sim, post: int) -> list:
    if sim.cfg.sandbox_per_npc:      # scripts that read per-post tasks would silently see none (gotchas.md)
        raise ValueError("per-post tasks are idle with sandbox_per_npc: read sandbox.task_of(sim, npc)")
    return sim.tasks[post]


def chiming(sim, post: int) -> bool:
    """Whether post's chime sounds this tick (its task was drawn this tick)."""
    return _chiming(sim, _post_task(sim, post))


def workable(sim, post: int) -> bool:
    """Whether post has a task that can be worked now (open, and past the chime's delay)."""
    return record_workable(sim, _post_task(sim, post))


def shift_is_on(tick, start, cfg):
    """Whether a post whose day starts at `start` is on shift at `tick`. Works elementwise on NumPy arrays of
    starts too (measuring scripts count shift ticks with it). Older copies of the expression remain in the engines
    and scripts (openitems, "Task gym, the fresh review")."""
    return (tick - start) % cfg.day_length < cfg.shift_length


def on_shift(sim, npc) -> bool:
    """Whether the NPC's post's shift is on this tick (the NPC holds a post)."""
    return shift_is_on(sim.tick, sim.posts[int(npc.post)][1], sim.cfg)


def filler_ready(sim, npc) -> bool:
    """Whether a filler press by this post holder would pay now (on shift, its wait over)."""
    rec = sim.filler.get(int(npc.id))
    return on_shift(sim, npc) and (rec is None or sim.tick >= rec[FILLER_NEXT])


def _close(sim, t: list) -> None:
    """Close a record by a press this tick (done or spoiled): the next opens sandbox_gap ticks after this one."""
    t[STATION], t[NEXT] = -1, sim.tick + 1 + sim.cfg.sandbox_gap


def _close_done(sim, npc, t: list) -> None:
    """Close a record whose task the press did, and owe its owner sandbox_wage (bonus pays it)."""
    _close(sim, t)
    sim.sandbox_done[int(npc.id)] = sim.sandbox_done.get(int(npc.id), 0) + 1


def act(sim, npc) -> bool:
    """The sandbox action: work the NPC's open task (its post's, or its own with sandbox_per_npc) from its
    station, or with sandbox_filler press the filler from its station."""
    cfg = sim.cfg
    if cfg.sandbox_effort:          # effort: every press costs, done or refused
        npc.nutrients[:] = np.maximum(npc.nutrients - cfg.sandbox_effort * cfg.nutrient_decay, 0.0)
    pos = tuple(int(v) for v in npc.pos)
    c = sim.countup.get(int(npc.id)) if cfg.sandbox_countup and npc.post >= 0 else None
    on_countup = c is not None and c[STATION] >= 0 and pos == station_cell(cfg, sim.posts[int(npc.post)][0], c[STATION])
    if on_countup and sim.tick == c[TARGET]:
        _close_done(sim, npc, c)
        sim.stats.count("sandbox_countup_done")
        return True
    if (cfg.sandbox_filler and npc.post >= 0 and pos == station_cell(cfg, sim.posts[int(npc.post)][0], FILLER_STATION)
            and filler_ready(sim, npc)):
        rec = sim.filler.setdefault(int(npc.id), [0, 0])
        rec[FILLER_NEXT] = sim.tick + int(cfg.sandbox_filler_ticks)
        rec[FILLER_OWED] += 1
        sim.stats.count("sandbox_filler_done")
        return True
    t = task_of(sim, npc)
    if t is None or not record_workable(sim, t) or pos != station_cell(cfg, sim.posts[int(npc.post)][0], t[STATION]):
        if on_countup:                  # pressed before its target: spoiled
            _close(sim, c)
            sim.stats.count("sandbox_countup_spoiled")
            return False
        sim.stats.count("sandbox_refused")
        return False
    _close_done(sim, npc, t)
    sim.stats.count("sandbox_done")
    return True


def bonus(sim, npc) -> float:
    """The sandbox wage owed to a worker now (its tasks done and filler presses since its last
    payment), cleared: the caller pays it with the wage."""
    if not sim.cfg.sandbox:
        return 0.0
    owed = sim.cfg.sandbox_wage * sim.sandbox_done.pop(int(npc.id), 0)
    rec = sim.filler.get(int(npc.id))
    if rec is not None and rec[FILLER_OWED]:
        owed += sim.cfg.sandbox_filler_wage * rec[FILLER_OWED]
        rec[FILLER_OWED] = 0
    return owed


def sense(sim, npc) -> np.ndarray:
    """One NPC's sandbox senses (see inputs)."""
    cfg = sim.cfg
    out = np.zeros(inputs(cfg))
    task = 2 + cfg.dims
    if npc.post < 0:                   # no post, no sandbox senses (as the array engine; module docstring)
        return out
    starts = {name: start for name, start, _ in _layout(cfg)}
    if cfg.sandbox_countup:            # the count-up's group
        c = sim.countup.get(int(npc.id))
        if c is not None and c[STATION] >= 0:
            u = starts["countup"]
            out[u] = 1.0
            out[u + 1] = (c[TARGET] - sim.tick) / cfg.sandbox_countup_ticks
            cell = station_cell(cfg, sim.posts[int(npc.post)][0], c[STATION])
            out[u + 2:] = wrapped_delta(np.asarray(npc.pos), np.asarray(cell), cfg.size) / (cfg.size / 2)
    if cfg.sandbox_filler and on_shift(sim, npc):   # the filler's group, after the chime's and the buffer's
        f = starts["filler"]
        rec = sim.filler.get(int(npc.id))
        wait = max(rec[FILLER_NEXT] - sim.tick, 0) if rec is not None else 0
        out[f] = 0.0 if wait else 1.0
        out[f + 1] = wait / cfg.sandbox_filler_ticks
        cell = station_cell(cfg, sim.posts[int(npc.post)][0], FILLER_STATION)
        out[f + 2:f + task] = wrapped_delta(np.asarray(npc.pos), np.asarray(cell), cfg.size) / (cfg.size / 2)
    if cfg.sandbox_chime and cfg.sandbox_chime_memory:   # the NPC's own buffer, whatever became of the task
        heard = sim.chime_heard.get(int(npc.id))
        if heard is not None and 0 <= sim.tick - heard[0] < cfg.sandbox_chime_memory:
            out[task + N_STATIONS + heard[1]] = 1.0 - (sim.tick - heard[0]) / cfg.sandbox_chime_memory
    t = task_of(sim, npc)
    if t is None or t[STATION] < 0:
        return out
    strength = 1.0
    if cfg.sandbox_chime:              # the chime on its tick; the task senses at the cue's strength
        if _chiming(sim, t):
            out[task + t[STATION]] = 1.0
        strength = float(cfg.sandbox_chime_cue)
        if not strength:
            return out
    cell = station_cell(cfg, sim.posts[int(npc.post)][0], t[STATION])
    out[0] = strength
    out[1] = strength * (t[OPENED] + cfg.sandbox_task_ticks - sim.tick) / cfg.sandbox_task_ticks
    out[2:task] = strength * wrapped_delta(np.asarray(npc.pos), np.asarray(cell), cfg.size) / (cfg.size / 2)
    return out


def to_state(sim) -> dict:
    out = {"tasks": [list(t) for t in sim.tasks],
           "done": [[k, v] for k, v in sorted(sim.sandbox_done.items())]}
    if sim.chime_heard:                # only with the chime buffer (snapshots without it are unchanged)
        out["heard"] = [[k, int(v[0]), int(v[1])] for k, v in sorted(sim.chime_heard.items())]
    if sim.npc_tasks:                  # only with per-NPC tasks (likewise)
        out["npc_tasks"] = [[k, *(int(v) for v in t)] for k, t in sorted(sim.npc_tasks.items())]
    if sim.filler:                     # only with the filler (likewise)
        out["filler"] = [[k, *(int(v) for v in r)] for k, r in sorted(sim.filler.items())]
    if sim.countup:                    # only with the count-up (likewise)
        out["countup"] = [[k, *(int(v) for v in c)] for k, c in sorted(sim.countup.items())]
    return out


COUNTUP_WINDOW_ERROR = "sandbox count-up records have a target outside their window"


def check_owners(sim) -> None:
    """The second half of from_state's count-up check, once a snapshot's NPCs and next_id are loaded (a loader
    must call both). A living post holder's open count-up has its target now or ahead (the rules expire it the
    tick after its target). Any other open record is a dead owner's: its id was issued (< next_id), and its
    target is no older than today's start, since the daily drop at the start of the day removed every owner dead
    by then, and a record open after its last advance has a target at or after that tick."""
    holders = {int(n.id) for n in sim.npcs if n.alive and n.post >= 0}
    day_start = sim.tick - sim.tick % sim.cfg.day_length
    for k, c in sim.countup.items():
        if c[STATION] < 0:
            continue
        if c[TARGET] < sim.tick if k in holders else (k >= sim.next_id or c[TARGET] < day_start):
            raise ValueError(COUNTUP_WINDOW_ERROR)


def from_state(sim, state: dict | None) -> None:
    """Restore the sandbox records from a snapshot's state, refusing any the rules can't make; the count-up's
    check ends in check_owners, which the loader calls once the NPCs are loaded."""
    sim.tasks = fresh_tasks(sim.cfg.n_posts)
    sim.sandbox_done = {}
    sim.chime_heard = {}
    sim.npc_tasks = {}
    sim.filler = {}
    sim.countup = {}
    if not state:
        return
    try:     # a shared snapshot is untrusted input (docs/SAFETY.md section 4)
        tasks = [[int(v) for v in t] for t in state.get("tasks", [])]
        done = {int(k): int(v) for k, v in state.get("done", [])}
        heard = {int(k): (int(when), int(station)) for k, when, station in state.get("heard", [])}
        own = {int(row[0]): [int(v) for v in row[1:]] for row in state.get("npc_tasks", [])}
        filler = {int(row[0]): [int(v) for v in row[1:]] for row in state.get("filler", [])}
        countup = {int(row[0]): [int(v) for v in row[1:]] for row in state.get("countup", [])}
    except (TypeError, ValueError, IndexError, KeyError) as e:
        raise ValueError(f"sandbox state is malformed: {e}") from e
    def fits(t):
        return len(t) == 4 and -1 <= t[STATION] < N_STATIONS and min(t[OPENED], t[NEXT], t[COUNT]) >= 0
    if len(tasks) != sim.cfg.n_posts or not all(fits(t) for t in tasks):
        raise ValueError("sandbox state doesn't fit this world's posts")
    if not all(fits(t) for t in own.values()):
        raise ValueError("sandbox per-NPC tasks don't fit this world's stations")
    if own and not sim.cfg.sandbox_per_npc:
        raise ValueError("sandbox per-NPC tasks in a world without sandbox_per_npc")
    if not all(len(r) == 2 and r[FILLER_NEXT] >= 0 and 0 <= r[FILLER_OWED] <= MAX_TALLY for r in filler.values()):
        raise ValueError("sandbox filler records don't fit")
    if not all(fits(c) for c in countup.values()):
        raise ValueError("sandbox count-up records don't fit this world's stations")
    if countup and not sim.cfg.sandbox_countup:
        raise ValueError("sandbox count-up records in a world without sandbox_countup")
    # an open count-up's target is at most its window ahead (fresh review 2026-12-06, F2: a far target gave a
    # huge "ticks to target" sense); a filler's wait is at most sandbox_filler_ticks. A past target is a state
    # the rules make: a dead owner's open record isn't advanced, only dropped at the next day's start (step),
    # so a snapshot saved mid-day holds it (relay item TL, 2026-12-10: the race loop's nurseries). Whether a
    # past target belongs to a living owner is checked once the NPCs are loaded (check_owners).
    if any(c[STATION] >= 0 and c[TARGET] > sim.tick + sim.cfg.sandbox_countup_ticks for c in countup.values()):
        raise ValueError(COUNTUP_WINDOW_ERROR)
    if any(r[FILLER_NEXT] > sim.tick + sim.cfg.sandbox_filler_ticks for r in filler.values()):
        raise ValueError("sandbox filler records wait longer than sandbox_filler_ticks")
    if filler and not sim.cfg.sandbox_filler:
        raise ValueError("sandbox filler records in a world without sandbox_filler")
    if any(not 0 <= v <= MAX_TALLY for v in done.values()):
        raise ValueError(f"sandbox tallies must be within 0-{MAX_TALLY}")
    if any(not 0 <= when <= sim.tick or not 0 <= station < N_STATIONS for when, station in heard.values()):
        raise ValueError("sandbox chime buffer doesn't fit this world's stations")
    if heard and not (sim.cfg.sandbox_chime and sim.cfg.sandbox_chime_memory):
        raise ValueError("sandbox chime buffer in a world without sandbox_chime_memory")
    sim.tasks = tasks
    sim.sandbox_done = done
    sim.chime_heard = heard
    sim.npc_tasks = own
    sim.filler = filler
    sim.countup = countup

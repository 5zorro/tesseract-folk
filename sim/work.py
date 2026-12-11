"""Occupations (docs/plan-occupations.md, O1): posts, shifts, the fallback walk,
the frazzled debuff and wages.

Shared by both engines. The rules run on NPC-like objects (the reference's
NPC records or the array engine's NPCViews); posts are few, so a loop over
workers is cheap. Senses and the walk step have array versions in
simulation.py that must match these exactly (tests/test_engines.py).

A day is `day_length` ticks; post i's shift starts at i x day / n_posts and
lasts `shift_length`. At a shift's first tick a worker within reach of its
post (its cell or one step away) is on time; one that isn't, or that leaves
during the shift, is walked there by the code and arrives frazzled. A shift
worked cleanly (on time, never walked) is paid at the first tick after it.

O2 (5zorro, 2026-11-19): a post can take many workers (`workers_per_post`, 0 =
no cap); the walk covers only the first `forced_share` of a shift, plus the
way in until a worker first arrives (`walk_to_shift`); with `wage_rule`
"meal" the wage is graded by the ticks spent within reach and eaten at the
shift's end (or in `meal_breaks` meals spread over the shift: one lump is
mostly wasted by satiation); `post_layout` "ring" puts posts evenly on a circle. A worker
within reach of its post on shift is busy, not idle: no idle hunger (5zorro:
"idling should not be penalized" for occupations).

The loiter world (relay item LW, 5zorro 2026-12-06; plan-occupations slice O5 "O5L"), off by
default: with `post_moves` a post's cell is drawn again at its first tick off shift (move_posts,
before its workers are tended), so everything computed from the cell (outhouse, area, stations,
the direction-to-post sense, the walk, post pain) follows it; with `post_far_pain` a post holder
off shift more than `post_far_distance` steps from its post's cell is hurt (too_far).
"""
from __future__ import annotations

import numpy as np

from . import keyed, sandbox
from .world import wrapped_delta

# Counts, except work_unpaid and work_dole, which add up mass.
WORK_COUNTERS = ("work_assigned", "work_on_time", "work_late", "work_left", "work_walk_ticks",
                 "work_paid", "work_shift_ticks", "work_post_ticks", "work_outhouse_poops",
                 "work_outhouse_walk_ticks", "work_unpaid", "work_pain_ticks", "work_dole",
                 "work_far_ticks",               # NPC-ticks of the too-far pain (LW3)
                 "worker_ticks")                 # NPC-ticks in the worker net's hours (O3; see
                                                 # Batch._worker_out for what it doesn't mean)
WAGE_RULES = ("clean", "meal", "pack")
POST_LAYOUTS = ("random", "ring")


def work_inputs(cfg) -> int:
    """Senses for Config.n_posts: has a post, on shift, time until the next
    shift starts (/ day), within reach, frazzled (/ frazzled_ticks), and the
    direction to the post (dims); with Config.sandbox, the sandbox senses after them
    (sim/sandbox.py)."""
    return 5 + cfg.dims + sandbox.inputs(cfg) if cfg.n_posts else 0


MAX_MEAL_BITES = 10_000   # work.meal eats one bite per loop step


def carry_room(cfg, body) -> float:
    """An NPC's whole carry room: carry_body_ratio x body mass (weight-based,
    5zorro 2026-11-21), or carry_capacity when the ratio is 0."""
    return cfg.carry_body_ratio * float(body) if cfg.carry_body_ratio > 0 else cfg.carry_capacity


def owner_ids(cfg, npcs) -> frozenset:
    """Config.post_owners (relay item LW8): each post's post_owners living holders with the lowest ids.
    Taken once a tick, before any damage, over the NPCs metabolising (both engines)."""
    k = int(cfg.post_owners)
    if k <= 0 or not cfg.n_posts:
        return frozenset()
    by_post: dict[int, list[int]] = {}
    for npc in npcs:
        if npc.alive and npc.post >= 0:
            by_post.setdefault(int(npc.post), []).append(int(npc.id))
    return frozenset(i for ids in by_post.values() for i in sorted(ids)[:k])


def in_pain(cfg, tick: int, npc, posts, relieved, owners: frozenset) -> bool:
    """Post pain (5zorro, 2026-11-21): within reach of its own post while its
    shift is off, and not on its way to or in the outhouse. Relay item LW8: an owner
    (owner_ids) is spared at its own post; with post_pain_others anyone else inside
    another post's area is hurt too, shift on or off. `owners` is required (owner_ids, or an
    empty set): a default would silently hurt owners in a caller that forgot it."""
    if cfg.post_pain <= 0 or npc.to_outhouse or int(npc.id) in relieved:
        return False
    if npc.post >= 0 and int(npc.id) not in owners:
        cell, start = posts[npc.post]
        if (tick - start) % cfg.day_length >= cfg.shift_length and at_post(cfg, npc.pos, cell):
            return True
    if cfg.post_pain_others:
        return any(at_post(cfg, npc.pos, cell) for p, (cell, _) in enumerate(posts) if p != npc.post)
    return False


def too_far(cfg, tick: int, npc, posts) -> bool:
    """The too-far pain (Config.post_far_pain, relay item LW3): a post holder off shift more than
    post_far_distance steps (wrapped, summed over axes) from its post's cell, not on its way to the outhouse."""
    if cfg.post_far_pain <= 0 or npc.post < 0 or npc.to_outhouse:
        return False
    cell, start = posts[npc.post]
    if (tick - start) % cfg.day_length < cfg.shift_length:
        return False
    return int(np.abs(wrapped_delta(npc.pos, cell, cfg.size)).sum()) > cfg.post_far_distance


def check_work_settings(cfg) -> None:
    if not (np.isfinite(cfg.carry_body_ratio) and cfg.carry_body_ratio >= 0):
        raise ValueError(f"carry_body_ratio must be a number >= 0, got {cfg.carry_body_ratio!r}")
    for name in ("post_pain", "dole_margin", "dole_satiation", "post_far_pain"):
        value = getattr(cfg, name)
        if not (np.isfinite(value) and value >= 0):
            raise ValueError(f"{name} must be a number >= 0, got {value!r}")
    if cfg.unemployment_dole and not cfg.n_posts:
        raise ValueError("unemployment_dole needs n_posts (it lasts until a worker's first shift tick)")
    if cfg.n_posts < 0:
        raise ValueError(f"n_posts must be >= 0, got {cfg.n_posts!r}")
    if cfg.worker_net and not cfg.n_posts:
        raise ValueError("worker_net needs n_posts (the worker net acts around a post's shift)")
    if cfg.post_moves and not cfg.n_posts:
        raise ValueError("post_moves needs n_posts")
    if not (isinstance(cfg.post_far_distance, (int, np.integer)) and cfg.post_far_distance >= 0):
        raise ValueError(f"post_far_distance must be a whole number >= 0, got {cfg.post_far_distance!r}")
    if cfg.post_far_pain and not cfg.n_posts:
        raise ValueError("post_far_pain needs n_posts")
    if not (isinstance(cfg.post_owners, (int, np.integer)) and not isinstance(cfg.post_owners, bool)
            and cfg.post_owners >= 0):
        raise ValueError(f"post_owners must be a whole number >= 0, got {cfg.post_owners!r}")
    if cfg.post_owners and not cfg.n_posts:
        raise ValueError("post_owners needs n_posts")
    if cfg.post_pain_others and not cfg.n_posts:
        raise ValueError("post_pain_others needs n_posts")
    for name in ("post_owners", "post_pain_others"):     # both only change who post_pain hurts
        if getattr(cfg, name) and cfg.post_pain <= 0:
            raise ValueError(f"{name} needs post_pain > 0 (it changes who post pain hurts)")
    if cfg.freeze_forager and not cfg.worker_net:
        raise ValueError("freeze_forager needs worker_net (otherwise nothing would mutate)")
    if not cfg.n_posts:
        return
    if cfg.day_length < 2:
        raise ValueError(f"day_length must be at least 2, got {cfg.day_length!r}")
    if not 0 < cfg.shift_length < cfg.day_length:     # a tick off shift is when wages are paid
        raise ValueError(f"shift_length must be within 1-{cfg.day_length - 1}, got {cfg.shift_length!r}")
    # The top of the range (day_length - shift_length) is allowed on purpose: the
    # worker net then acts all day and the forager never does (a one-net control).
    if cfg.worker_net and not (isinstance(cfg.worker_lead_ticks, (int, np.integer)) and
                               0 <= cfg.worker_lead_ticks <= cfg.day_length - cfg.shift_length):
        raise ValueError(f"worker_lead_ticks must be a whole number within 0-"
                         f"{cfg.day_length - cfg.shift_length}, got {cfg.worker_lead_ticks!r}")
    if cfg.frazzled_ticks < 0:
        raise ValueError(f"frazzled_ticks must be >= 0, got {cfg.frazzled_ticks!r}")
    for name, low in (("frazzled_hunger_multiplier", 0.0), ("wage", 0.0)):
        value = getattr(cfg, name)
        if not (np.isfinite(value) and value >= low):
            raise ValueError(f"{name} must be a number >= {low:g}, got {value!r}")
    if not (np.isfinite(cfg.frazzled_temperature) and cfg.frazzled_temperature > 0):
        raise ValueError(f"frazzled_temperature must be a number > 0, got {cfg.frazzled_temperature!r}")
    if not (np.isfinite(cfg.forced_share) and 0.0 <= cfg.forced_share <= 1.0):
        raise ValueError(f"forced_share must be within 0-1, got {cfg.forced_share!r}")
    if cfg.workers_per_post < 0:
        raise ValueError(f"workers_per_post must be >= 0 (0 = no cap), got {cfg.workers_per_post!r}")
    if cfg.wage_rule not in WAGE_RULES:
        raise ValueError(f"wage_rule must be one of {WAGE_RULES}, got {cfg.wage_rule!r}")
    if cfg.post_layout not in POST_LAYOUTS:
        raise ValueError(f"post_layout must be one of {POST_LAYOUTS}, got {cfg.post_layout!r}")
    if cfg.post_layout == "ring" and cfg.dims < 2:
        raise ValueError("post_layout 'ring' needs at least 2 dimensions")
    if not 1 <= cfg.meal_breaks <= cfg.shift_length:
        raise ValueError(f"meal_breaks must be within 1-{cfg.shift_length}, got {cfg.meal_breaks!r}")
    if cfg.outhouse_margin < 0:
        raise ValueError(f"outhouse_margin must be >= 0, got {cfg.outhouse_margin!r}")
    if cfg.wage_rule == "meal" and cfg.wage > MAX_MEAL_BITES * cfg.bite_size:
        raise ValueError(f"wage {cfg.wage!r} is more than {MAX_MEAL_BITES} bites of {cfg.bite_size!r} "
                         "(a meal is eaten bite by bite)")


def meal_offsets(cfg) -> set[int]:
    """Shift offsets of the meal breaks before the shift's end (meal_breaks - 1
    of them, evenly spaced); the last meal is at the first tick off shift."""
    n = cfg.meal_breaks
    return {k * cfg.shift_length // n for k in range(1, n)}


def outhouse_cell(post_cell, size: int, wall: np.ndarray | None = None) -> tuple:
    """A post's outhouse: the next cell along axis 0 (within reach of the post). With walls
    (World.wall), the first open cell of the post's neighbours in the order +axis 0, -axis 0,
    +axis 1, -axis 1, ... (5zorro, 2026-12-06: post 1 of the rooms world had its outhouse inside
    the border, so its workers could never reach it); the post's own cell if all are walls."""
    post = tuple(int(v) for v in post_cell)
    for axis in range(len(post)):
        for step in (1, -1):
            cell = post[:axis] + ((post[axis] + step) % size,) + post[axis + 1:]
            if wall is None or not wall[cell]:
                return cell
    return post


def quiet_mask(cfg, posts, wall: np.ndarray | None = None) -> np.ndarray | None:
    """World cells whose poop emits no stink (stink there still hurts, except
    the NPC that pooped there this tick: Simulation.relieved)."""
    if not (cfg.n_posts and cfg.outhouses):
        return None
    mask = np.zeros((cfg.size,) * cfg.dims, bool)
    for cell, _ in posts:
        mask[outhouse_cell(cell, cfg.size, wall)] = True
    return mask


def urgent(cfg, npc, toilet, steps: np.ndarray | None = None) -> bool:
    """Just in time: the ticks until the bowel overflows (at this body's rate)
    are no more than the way to the outhouse plus outhouse_margin. The way is the
    walk's: the path around walls when `steps` is given (walk_steps), else straight."""
    rate = cfg.metabolism_rate * float(npc.body)
    if rate <= 0:
        return False
    left = (cfg.bowel_capacity - float(npc.bowel)) / rate
    way = int(np.abs(wrapped_delta(npc.pos, toilet, cfg.size)).sum())
    if steps is not None:
        path = int(steps[tuple(int(v) for v in npc.pos)])
        way = path if path >= 0 else way                 # unreachable: the straight way, as before
    return left <= way + cfg.outhouse_margin


def toilet_visit(sim, npc, posts) -> None:
    """Outhouses: start the walk when it's time, and poop on arrival (the whole
    bowel, into the outhouse cell: mass as an accident moves it)."""
    cfg = sim.cfg
    toilet = outhouse_cell(posts[npc.post][0], cfg.size, sim.world.wall)
    if npc.to_outhouse and float(npc.bowel) <= 1e-12:    # an accident on the way emptied it
        npc.to_outhouse = False
    if not npc.to_outhouse and float(npc.bowel) > 1e-12 and urgent(cfg, npc, toilet, walk_steps(sim, toilet)):
        npc.to_outhouse = True
    if npc.to_outhouse and tuple(int(v) for v in npc.pos) == toilet:
        sim.world.poop[toilet] += npc.bowel
        npc.bowel = 0.0
        npc.to_outhouse = False
        sim.relieved.add(int(npc.id))          # stink doesn't hurt it this tick
        sim.stats.count("work_outhouse_poops")


def walk_target(sim, npc, posts):
    """Where the fallback walk takes this NPC now, or None: the outhouse first."""
    if npc.to_outhouse:
        return outhouse_cell(posts[npc.post][0], sim.cfg.size, sim.world.wall)
    if npc.walking:
        return posts[npc.post][0]
    return None


def forced_ticks(cfg) -> int:
    """The first ticks of a shift with the fallback walk (forced_share)."""
    return int(round(cfg.forced_share * cfg.shift_length))


def place_posts(cfg, world, keys) -> list[tuple[tuple, int]]:
    """Each post's cell (keyed, so it follows from the seed) and shift start."""
    starts = [i * cfg.day_length // cfg.n_posts for i in range(cfg.n_posts)]
    if cfg.post_layout == "ring":
        return list(zip(ring_cells(cfg), starts))
    return [(world.random_cell(keys.stream(0, i, keyed.POST)), starts[i]) for i in range(cfg.n_posts)]


def move_posts(sim) -> list[int]:
    """Config.post_moves (relay item LW2): at a post's first tick off shift its cell is drawn again
    (keyed on the tick and the post, off walls, as place_posts draws it), and the quiet cells follow
    the outhouses. Returns the posts moved (callers with cached cells refresh them)."""
    cfg = sim.cfg
    moved = []
    for k, (cell, start) in enumerate(sim.posts):
        if (sim.tick - start) % cfg.day_length == cfg.shift_length:
            sim.posts[k] = (sim.world.random_cell(sim.keys.stream(sim.tick, k, keyed.POST_MOVE)), start)
            moved.append(k)
    if moved:
        sim.world.quiet = quiet_mask(cfg, sim.posts, sim.world.wall)
    return moved


def check_posts(cfg, cells, wall) -> list[tuple]:
    """Saved post cells (a snapshot of a world with post_moves; untrusted, docs/SAFETY.md section 4):
    one cell per post, inside the world, not on a wall."""
    try:
        if not all(type(v) is int for c in cells for v in c):   # no bools, no floats cut short (2.7 -> 2)
            raise ValueError("cells must hold whole numbers")
        out = [tuple(c) for c in cells]
    except (TypeError, ValueError) as e:
        raise ValueError(f"saved post cells are malformed: {e}") from e
    if len(out) != cfg.n_posts or any(len(c) != cfg.dims or not all(0 <= v < cfg.size for v in c) for c in out):
        raise ValueError("saved post cells don't fit this world")
    if wall is not None and any(wall[c] for c in out):
        raise ValueError("a saved post cell is a wall")
    return out


def ring_cells(cfg) -> list[tuple]:
    """Posts evenly on a circle of radius size / 4 around the world's middle,
    in axes 0 and 1 (the other axes at the middle)."""
    mid, r = cfg.size // 2, cfg.size / 4
    cells = []
    for i in range(cfg.n_posts):
        a = 2 * np.pi * i / cfg.n_posts
        cell = [mid] * cfg.dims
        cell[0] = int(round(mid + r * np.cos(a))) % cfg.size
        cell[1] = int(round(mid + r * np.sin(a))) % cfg.size
        cells.append(tuple(cell))
    return cells


def check_worker(npc, n_posts: int) -> None:
    """A record's work fields (snapshots may be shared: docs/SAFETY.md section 4)."""
    post = int(npc.post)
    if not (post == -1 or 0 <= post < n_posts):
        raise ValueError(f"NPC {npc.id}: post {post} is out of range (this world has {n_posts})")
    if int(npc.frazzled) < 0:
        raise ValueError(f"NPC {npc.id}: frazzled must be >= 0")
    if int(npc.shift_ticks) < 0:
        raise ValueError(f"NPC {npc.id}: shift_ticks must be >= 0")
    if npc.potty != int(npc.potty) or int(npc.potty) < 0:    # a fraction would split the engines
        raise ValueError(f"NPC {npc.id}: potty must be a whole number >= 0")
    if bool(npc.to_outhouse) and post < 0:
        raise ValueError(f"NPC {npc.id}: to_outhouse without a post")


def within_reach(pos, post, size: int) -> bool:
    return int(np.abs(wrapped_delta(pos, post, size)).sum()) <= 1


def at_post(cfg, pos, post) -> bool:
    """Within reach of the post's cell, or, with Config.sandbox, anywhere in its
    occupation area (sim/sandbox.py)."""
    return within_reach(pos, post, cfg.size) or bool(cfg.sandbox and sandbox.in_area(cfg, pos, post))


def walk_steps(sim, target) -> np.ndarray | None:
    """The distance map the scripted walks follow to `target` (World.path_steps), or None for
    the straight walk: no walls, or Config.walk_around_walls off. Both engines call it."""
    if sim.world.wall is None or not sim.cfg.walk_around_walls:
        return None
    return sim.world.path_steps(target)


def walk_action(action_index: dict, pos, post, size: int, steps: np.ndarray | None = None) -> int:
    """One step of the fallback walk toward the post: along the axis with the farthest to go
    (the lowest such axis on a tie). With `steps` (walk_steps: walls, Config.walk_around_walls),
    a step to the neighbour nearest the post by the path around the walls instead: the straight
    step if it is one of the nearest, else the first in action order (the rule relay item WL's
    step 0 measured: docs/plan-sidescroller.md rung 1). If no neighbour can reach the post,
    the straight step."""
    delta = wrapped_delta(pos, post, size)
    axis = int(np.argmax(np.abs(delta)))
    straight = action_index[f"move{'+' if delta[axis] > 0 else '-'}{axis}"]
    if steps is None:
        return straight
    here = [int(v) for v in pos]
    best, nearest = [], None
    for ax in range(len(here)):
        for sign, step in (("+", 1), ("-", -1)):
            cell = list(here)
            cell[ax] = (cell[ax] + step) % size
            d = int(steps[tuple(cell)])
            if d < 0:
                continue
            act = action_index[f"move{sign}{ax}"]
            if nearest is None or d < nearest:
                best, nearest = [act], d
            elif d == nearest:
                best.append(act)
    return straight if not best or straight in best else min(best)


def worker_in_charge(tick, start, day_length, shift_length, lead):
    """Config.worker_net (O3): whether the worker net picks the action, for a post
    whose shift starts at `start` (the same clock as the "on shift" sense): from
    `lead` ticks before the shift until it ends. Works on scalars and on arrays
    (both engines use it)."""
    phase = (tick - start) % day_length
    return (phase < shift_length) | (phase >= day_length - lead)


def sense(cfg, tick: int, npc, posts) -> np.ndarray:
    """The work senses of one NPC (see work_inputs)."""
    d = cfg.dims
    out = np.zeros(5 + d)
    if cfg.frazzled_ticks:
        out[4] = npc.frazzled / cfg.frazzled_ticks
    if npc.post >= 0:
        cell, start = posts[npc.post]
        delta = wrapped_delta(npc.pos, cell, cfg.size)
        out[0] = 1.0
        out[1] = 1.0 if (tick - start) % cfg.day_length < cfg.shift_length else 0.0
        out[2] = ((start - tick) % cfg.day_length) / cfg.day_length
        out[3] = 1.0 if at_post(cfg, npc.pos, cell) else 0.0
        out[5:] = delta / (cfg.size / 2)
    return out


def assign(sim, counts: list[int], candidates: list) -> None:
    """Adults without a post (lowest id first) each take the post with the
    fewest workers (lowest index on a tie), up to workers_per_post (0 = no cap).
    `counts` is each post's workers now; it is updated."""
    cap = sim.cfg.workers_per_post
    for npc in candidates:
        k = min(range(len(counts)), key=lambda i: (counts[i], i))
        if cap and counts[k] >= cap:
            return
        npc.post = k
        counts[k] += 1
        sim.stats.count("work_assigned")


def tend(sim, npc, posts) -> None:
    """A worker's start-of-tick update: pay a finished shift, end a walk that
    arrived (or whose shift ended), and start the fallback walk for a worker
    who is late or has left its post while the walk applies (the forced part
    of the shift, or on the way in with walk_to_shift)."""
    cfg = sim.cfg
    if cfg.outhouses:
        toilet_visit(sim, npc, posts)
    cell, start = posts[npc.post]
    offset = (sim.tick - start) % cfg.day_length
    on = offset < cfg.shift_length
    reach = at_post(cfg, npc.pos, cell)
    if offset == cfg.shift_length:                # the first tick off shift
        if cfg.wage > 0 or sandbox.pays(cfg):     # O5: the bonus pays even at wage 0
            if cfg.wage_rule in ("meal", "pack"):
                extra = sandbox.bonus(sim, npc)          # tasks done (O5); 0 with sandbox off
                if npc.shift_ticks or extra:
                    # never more than the full wage (a stored count can't claim more)
                    paid = cfg.wage * min(npc.shift_ticks, cfg.shift_length) / cfg.shift_length + extra
                    (meal if cfg.wage_rule == "meal" else pack)(sim, npc, paid)
            elif npc.shift_clean:
                pay(sim, npc)
        npc.shift_clean = False
        npc.shift_ticks = 0
    if npc.walking and (reach or not on):
        npc.walking = False
    if not on:
        return
    npc.employed = True                  # its first occupation tick ends the unemployment wage
    sim.stats.count("work_shift_ticks")
    if cfg.wage_rule in ("meal", "pack") and cfg.meal_breaks > 1 and offset in meal_offsets(cfg):
        # A meal break pays the ticks so far and the tasks done so far (O5); the shift's end pays
        # the rest, as the wage itself is split. Both go through sandbox.bonus, which clears the tally.
        extra = sandbox.bonus(sim, npc)
        if (npc.shift_ticks and cfg.wage > 0) or extra:
            (meal if cfg.wage_rule == "meal" else pack)(sim, npc, cfg.wage * npc.shift_ticks / cfg.shift_length + extra)
        npc.shift_ticks = 0
    if offset == 0:
        npc.on_post = npc.shift_clean = reach
        npc.shift_ticks = 0
        if reach:
            sim.stats.count("work_on_time")
    if reach:
        npc.on_post = True
        npc.shift_ticks += 1
        npc.idle_streak = 0          # working at the post isn't idling (5zorro, 2026-11-19)
        sim.stats.count("work_post_ticks")
    elif not npc.walking:
        npc.shift_clean = False
        if offset < forced_ticks(cfg) or (cfg.walk_to_shift and not npc.on_post):
            sim.stats.count("work_left" if npc.on_post else "work_late")
            npc.walking = True
            npc.frazzled = cfg.frazzled_ticks


def dole_due(sim, npc) -> bool:
    """Whether the unemployment wage feeds this NPC now (see dole)."""
    cfg = sim.cfg
    if npc.employed:
        return False
    if float(npc.body) < cfg.min_body_mass + cfg.dole_margin:
        return True
    if float(np.min(npc.nutrients)) < cfg.starving_threshold + cfg.dole_margin:
        return float(npc.satiation[best_food(np.asarray(sim.world.profiles), npc)]) <= cfg.dole_satiation
    return False


def dole(sim, npc) -> None:
    """The unemployment wage (5zorro, 2026-11-21): an NPC not yet employed,
    within dole_margin of starving (body; or nutrient, when the bite would land
    on a stomach empty of that food, dole_satiation), eats one bite from the
    soil as a meal. Just enough to survive."""
    if dole_due(sim, npc):
        sim.stats.count("work_dole", meal(sim, npc, sim.cfg.bite_size, counter=None))   # mass, not a count


def best_food(profiles: np.ndarray, npc) -> int:
    """The food a bite of a meal picks: the one that best fixes the eater's
    deficits, discounted by satiation (eat's "need" rule)."""
    return int(np.argmax((profiles @ (1.0 - npc.nutrients)) * (1.0 - npc.satiation)))


def meal(sim, npc, amount: float, counter: str | None = "work_paid") -> float:
    """O2's wage, eaten at the end of the shift (5zorro: "eaten as a meal"):
    taken from the soil, then eaten bite by bite, each bite the food that best
    fixes the worker's deficits (eat's "need" rule, from any food type). The
    whole meal goes into the body, like food eaten."""
    cfg, w = sim.cfg, sim.world
    got = w.take_from_soil(amount)
    if got <= 0:
        return 0.0
    profiles = np.asarray(w.profiles)
    left = got
    while left > 1e-12:
        frac = min(cfg.bite_size, left) / cfg.bite_size
        t = best_food(profiles, npc)
        npc.nutrients = np.clip(
            npc.nutrients + frac * cfg.nutrition_per_bite * profiles[t] * (1.0 - npc.satiation[t]), 0.0, 1.0)
        npc.satiation[t] = min(1.0, npc.satiation[t] + cfg.satiation_gain * frac)
        npc.eaten[t] += frac * cfg.bite_size
        left -= frac * cfg.bite_size
    npc.body += got
    if counter:
        sim.stats.count(counter)
    return got


def pack(sim, npc, amount: float) -> None:
    """The "pack" wage (5zorro, 2026-11-20): into the inventory, up to carry
    room, half each of the foods rich in the worker's two lowest nutrients (all
    of it when there is one), out of the soil; what doesn't fit stays there."""
    cfg = sim.cfg
    room = carry_room(cfg, npc.body) - float(npc.inventory.sum())
    if amount > room:
        sim.stats.count("work_unpaid", amount - max(room, 0.0))      # mass, not a count
    amount = min(amount, room)
    if amount <= 1e-12:
        return
    rich = np.asarray(sim.world.rich)
    foods = []
    for n in np.argsort(np.asarray(npc.nutrients), kind="stable")[:2].tolist():
        wanted = np.flatnonzero(rich == n)
        if wanted.size and int(wanted[0]) not in foods:
            foods.append(int(wanted[0]))
    foods = foods or [0]
    got = sim.world.take_from_soil(amount)
    if not got:
        return
    first = got / len(foods)
    npc.inventory[foods[0]] += first
    if len(foods) > 1:
        npc.inventory[foods[1]] += got - first        # exact: the two parts add up to what left the soil
    sim.stats.count("work_paid")


def pay(sim, npc) -> None:
    """A wage of the food rich in the worker's lowest nutrient, into its hands
    (up to its carry room), out of the soil like a top-up's body."""
    cfg = sim.cfg
    rich = np.asarray(sim.world.rich)
    wanted = np.flatnonzero(rich == int(np.argmin(npc.nutrients)))
    t = int(wanted[0]) if wanted.size else 0
    room = carry_room(cfg, npc.body) - float(npc.inventory.sum())
    if cfg.wage > room:
        sim.stats.count("work_unpaid", cfg.wage - max(room, 0.0))      # mass, not a count
    amount = min(cfg.wage, room)
    if amount <= 1e-12:
        return
    got = sim.world.take_from_soil(amount)
    if got:
        npc.inventory[t] += got
        sim.stats.count("work_paid")

"""Watch a world live with Pygame (relay item V1, 5zorro 2026-11-29/30).

Worlds (--world):
    zero-food  item Z's zero-food race loop world (z_calibrate.world) at hunger --scale
    sandbox    O5's world: the same with sandbox duties (o5b_calibrate.world), plain wage
               cut to --fraction of the loop's, each task done paying --sandbox-wage
    plain      the default Config (no posts), random brains: the default, and the only one a fresh
               clone can show (brain pools live in snapshots/, which git ignores). It uses only
               --dims, --seed and --set (e.g. --set walls=rooms); the other world options are
               for zero-food and sandbox
    --load     a snapshot instead (every world option is ignored)

zero-food and sandbox are clonal worlds built as the races build them (o2_race.clonal_world):
--founders NPCs, every one running entry --entry of the brain pool --pool (by default z3-best-2d
in 2D, z5-best-4d in 4D). So what you watch is what was measured: no rule changes here. The
viewer only reads the world, and records each NPC's last actions by wrapping its world's own
batch `resolve` (see Recorder). Defaults: the rules, founders and sandbox wage are
o5b_calibrate's own; --fraction 0.25 and --scale 0.3 are the world Card O5b proposes for O5c's
rounds (plain wage x0.25, whose easy end is hunger x0.3: runs/relay-O5/calib-2d-fixed.json).

    python scripts/view.py --world zero-food --scale 0.3
    python scripts/view.py --world sandbox --scale 0.3 --fraction 0.25
    python scripts/view.py --world zero-food --dims 4 --scale 0.3

Controls:
    click   select an NPC (its details in the panel; in 4D the view follows it). If it dies,
            the selection is dropped and a 4D view stays where it was
    time    the speed of sim time, in ticks per second, from 0.5/s to 1920/s (the start is --speed,
            30/s by default: one tick a frame). The block at the bottom of the side panel shows the
            asked rate, the rate really measured (lower when the machine can't keep up), and:
              buttons  pause/play, step 1 tick, slower, faster
              bar      click a rate to jump to it (the lit one is the current rate)
            Keys and mouse do the same:
    SPACE   pause / resume
    .       one tick while paused
    + / -   faster / slower (also UP / DOWN arrows, and the mouse wheel anywhere in the window)
    A       toggle player AFK (aging pauses while AFK)
    F       turn the clock: fast-forward 500 ticks with aging on
    S       reveal / hide the deity's secrets (gold rings)
    L       show / hide the legend (bottom of the right-hand panel; hide it to see every sense row)
    hover   the right-hand panel shows the tile under the mouse: what is stored there (soil, each
            food type, poop, stink, scent; shrine, post, outhouse, sandbox, station, hole, NPCs)
            and every sense an NPC standing there would feel, by sense group, from the sim's own
            sense code (Simulation.sense_at). Each group is tagged by its source: tile (this cell
            and its neighbours), npc (the NPC's own state, borrowed from the selected NPC, else the
            first), both, or const. In 4D the hidden axes are the followed plane's
    TAB     4D: next pair of axes to show (the other two stay at the followed NPC's)
    P       4D: projection (everyone, squashed onto the shown axes; the default) or slice (the
            followed NPC's plane, as 4D Miner shows it, plus faint dots one step off it; ~1 NPC
            in 30 is on the plane)
    right-drag  pan the map (item V3): its content follows the mouse in whole cells, and the world's
            wrap shows as the map continuing past the edge (with Config.walls, a border wall shows
            where the world ends). In 4D the pan is kept per world axis, so TAB keeps it. Clicks and
            the hover follow the pan. The pan row above the time block shows it
    C, HOME recenter: back to the unpanned map (also the "recenter" button)
    ESC     drop the selection, or quit if nothing is selected

Drawn (the legend at the bottom of the right-hand panel draws each one, with only what this
world has; the colours and marks come from the same code that draws the map): food as red/green/blue (types 0/1/2), poop as brown, stink as
a haze, walls (Config.walls) as grey; shrines as white crosses; posts as white squares (filled while on shift); outhouses as light-blue huts; the sandbox area
as a tint, its two stations as diamonds, an open task as an orange diamond with a bar for its time
left. With one task per worker (sandbox_per_npc) the stations show the clicked worker's own tasks; with
nobody clicked (or a worker of another post), how many of the post's workers have a task open there (a
number, no bar). The filler (sandbox_filler, the always-ready task) is a green square at the area's middle,
filled while a press would pay (the clicked worker's wait; with nobody clicked, while the shift is on); a
count-up (sandbox_countup) is a teal ring round its station, with the ticks to its target for the clicked
worker or the count of open ones. The panel names each of the clicked worker's tasks. Compost holes as dark
rings. Creatures (Config.creature_counts, docs/plan-hunting.md) as diamonds in their kind's colour
(CREATURE_COLOURS; the legend names each kind); hovering a cell lists each creature there with its body and health. NPC colours by state, first match wins:
    red      collapsed within the last COLLAPSE_SHOW ticks
    magenta  its last chosen action was `sandbox`: tried, not done (the sim refuses it off the
             task's station or with no task open; a refusal can't be seen from here)
    amber    holds a post whose shift is on (it may be away from the post). Posts are handed
             out to adults (Config.adult_age, 300 ticks, one day by default)
    green to blue  off shift: no post, or a post whose shift is off, wherever it stands; by health
             (blue = hurt). A state, not a net: the panel names the net in charge.
A grey rim marks an elder. In 4D projection, NPCs off the followed NPC's plane are smaller, and a
number counts NPCs drawn on the same cell. The panel names the net in charge (forager or worker).
"""
from __future__ import annotations

import argparse
import itertools
import sys
import time
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from sim import Config, Simulation, creatures, sandbox, work  # noqa: E402
from sim.config import parse_overrides  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402

VIEW = 720            # pixels for the map's side
PANEL = 330           # pixels for the side panel
HOVER = 400           # pixels for the hover panel (item V2), right of the side panel
HISTORY = 8           # last actions kept per NPC
COLLAPSE_SHOW = 40    # ticks an NPC stays red after a collapse
FPS = 30              # frames drawn per second, at most (the clock's cap)
WORLDS = ("zero-food", "sandbox", "plain")
POOLS = {2: "snapshots/z3-best-2d", 4: "snapshots/z5-best-4d"}   # default --pool by dims

def off_shift_colour(health: float) -> tuple:
    """An off-shift NPC's colour: green when healthy, blue when hurt."""
    h = max(0.0, min(1.0, health))
    return 40, int(120 + 120 * h), int(255 - 120 * h)


COLOURS = {"collapsed": (235, 60, 60), "tried sandbox": (230, 80, 230), "on shift": (255, 180, 40),
           "off shift": off_shift_colour(1.0)}     # the healthy end, as on the map
# What each state means, for the legend; tests/test_view.py checks it names every COLOURS state.
STATE_LEGEND = {"collapsed": f"collapsed (last {COLLAPSE_SHOW} ticks)", "tried sandbox": "tried sandbox",
                "on shift": "on shift (may be away)", "off shift": None}   # off shift: green to blue, rows of its own


# ------------------------------------------------------------------ worlds
def build(a) -> Simulation:
    """The world to watch, from the command line (see the module docstring)."""
    if a.load:
        return load_snapshot(a.load)
    if a.world == "plain":
        return Simulation(Config(**{"seed": a.seed, "dims": a.dims,
                                    **parse_overrides(",".join(x for x in (a.set, a.add) if x))}))
    import o5b_calibrate
    import z_calibrate
    from m3_ladder import ROOT
    from o2_race import clonal_world
    d = o5b_calibrate.parser().parse_args([])       # the measured worlds' defaults, from their own script
    d.set = a.set if a.set is not None else d.set
    if a.add:              # rules on top of the measured world's own (view-2d.bat's presets), so no copy of them
        d.set = f"{d.set},{a.add}" if d.set else a.add
    if a.world == "sandbox":
        wage = a.sandbox_wage if a.sandbox_wage is not None else d.sandbox_wages[0]
        rules = o5b_calibrate.world(a.dims, d, a.scale, a.fraction, wage)
    else:
        d.wage = d.base_wage
        rules = z_calibrate.world(a.dims, d, a.scale)
    pool_path = a.pool or POOLS.get(a.dims)
    if pool_path is None or not (ROOT / pool_path / "state.json").exists():
        sys.exit(f"No brain pool at {pool_path} (snapshots/ is not in git: train one, or use --world plain)")
    pool = load_brain_pool(ROOT / pool_path)
    if not 0 <= a.entry < len(pool):
        sys.exit(f"--entry must be within 0-{len(pool) - 1} for {pool_path}")
    try:
        return clonal_world(rules, a.seed, a.founders if a.founders is not None else d.founders, pool[a.entry]["brain"])
    except ValueError as e:      # a brain's arrays don't fit this world's (measured: a 2D pool in 4D)
        sys.exit(f"{pool_path}'s brains don't fit a {a.dims}D {a.world} world ({e}): "
                 f"a pool from another number of dimensions?")


class Recorder:
    """Each NPC's last HISTORY actions and the tick of its last collapse, by id.

    It wraps this world's own batch's `resolve` (read only: the actions pass through
    unchanged; the class and other worlds are untouched). Why not a hook in sim/: a rule-free
    observer there would need both engines and a test for no viewer at all; here a change to
    resolve's signature fails tests/test_view.py loudly (it checks every NPC has actions)."""

    def __init__(self, sim: Simulation):
        self.sim = sim
        self.actions: dict[int, deque] = {}
        self.collapses: dict[int, tuple[int, int]] = {}   # id -> (collapse count, tick first seen)
        batch = sim.batch
        original = batch.resolve
        recorder = self

        def resolve(order, actions, births):
            for i, act in zip(batch.pop.id[order].tolist(), actions.tolist()):
                recorder.actions.setdefault(i, deque(maxlen=HISTORY)).append(act)
            return original(order, actions, births)

        batch.resolve = resolve

    def after_tick(self, flash: bool = True) -> None:
        """Note new collapses (shown red unless `flash` is off: after a fast-forward their
        tick is unknown), and once a day forget NPCs no longer alive."""
        alive = set()
        for n in self.sim.npcs:
            alive.add(n.id)
            seen = self.collapses.get(n.id)
            if seen is None or n.collapses != seen[0]:
                self.collapses[n.id] = (n.collapses, self.sim.tick if seen is not None and flash else -10**9)
        if self.sim.tick % self.sim.cfg.day_length == 0:
            self.actions = {k: v for k, v in self.actions.items() if k in alive}
            self.collapses = {k: v for k, v in self.collapses.items() if k in alive}

    def last(self, npc_id: int) -> list[str]:
        return [self.sim.actions[k] for k in self.actions.get(npc_id, ())]

    def state(self, npc) -> str:
        """The NPC's colour class (the legend's order: first match wins)."""
        seen = self.collapses.get(npc.id)
        if seen and self.sim.tick - seen[1] < COLLAPSE_SHOW:
            return "collapsed"
        acts = self.actions.get(npc.id)
        if acts and self.sim.actions[acts[-1]] == "sandbox":
            return "tried sandbox"
        if on_shift(self.sim, npc):
            return "on shift"
        return "off shift"


def shift_on(sim: Simulation, post: int, lead: int = 0):
    """Whether post `post`'s shift is on now, counting from `lead` ticks before it starts
    (work.worker_in_charge, the rule both engines use)."""
    cfg = sim.cfg
    return bool(work.worker_in_charge(sim.tick, sim.posts[post][1], cfg.day_length, cfg.shift_length, lead))


def on_shift(sim: Simulation, npc) -> bool:
    """Holds a post whose shift is on; with worker nets, from worker_lead_ticks before it (the
    worker net's hours). Why not "worker net in charge" alone: item Z's and O5's worlds have
    no worker net (measured, 2026-11-30), so it would never show."""
    return npc.post >= 0 and shift_on(sim, npc.post, sim.cfg.worker_lead_ticks if sim.cfg.worker_net else 0)


# Every net the sim can put in charge today. A manager choosing among more nets (occupation, forager,
# hunter, resting, bartering: 5zorro, 2026-12-06) adds its names here and its rule to net_in_charge; the
# panel's "nets in charge" rows follow.
NETS = ("forager", "worker")


def net_in_charge(sim: Simulation, npc) -> str:
    """Which net picks this NPC's next action (Config.worker_net)."""
    return "worker" if sim.cfg.worker_net and on_shift(sim, npc) else "forager"


def net_counts(sim: Simulation, npcs) -> Counter:
    """How many NPCs each net is in charge of now (every name in NETS, zeros included)."""
    counts = Counter({name: 0 for name in NETS})
    counts.update(net_in_charge(sim, n) for n in npcs)
    unknown = set(counts) - set(NETS)
    if unknown:                            # a net added to net_in_charge but not to NETS
        raise ValueError(f"nets not in NETS: {sorted(unknown)}")
    return counts


# ------------------------------------------------------------------ the slice
class Slice:
    """Which two axes are on screen (x, y) and where the others are held (4D: at the
    followed NPC's cell). In 2D it is the whole world.

    The pan (item V3, 5zorro 2026-12-05): `pan[d]` cells along world axis d are scrolled off the
    left/top edge, and come back in at the right/bottom, so the wrap shows as the map continuing
    (and a border wall shows where the world ends). It is kept per world axis, not per shown
    pair, so it is N-dimensional and TAB keeps each axis's pan. Whole cells only: every mark and
    the hover go through `plane`/`world_cell`, and a whole-cell shift keeps them on the grid."""

    def __init__(self, dims: int, size: int):
        if dims < 2:
            raise ValueError("the viewer draws worlds of 2 or more dimensions")
        self.pairs = list(itertools.combinations(range(dims), 2))   # each pair ascending
        self.k = 0
        self.size = size
        self.fixed = [0] * dims
        self.pan = [0] * dims
        self.project = dims > 2     # projection: draw everything; off-plane NPCs smaller

    def pan_by(self, dx: int, dy: int) -> None:
        """Move the map's content dx cells right and dy down on screen (the shown axes)."""
        ax, ay = self.axes
        self.pan[ax] = (self.pan[ax] - dx) % self.size
        self.pan[ay] = (self.pan[ay] - dy) % self.size

    def recenter(self) -> None:
        """Back to the unpanned map, on every axis (also the ones not shown now)."""
        self.pan = [0] * len(self.pan)

    def onscreen(self, field: np.ndarray) -> np.ndarray:
        """`flat(field)` as drawn: rolled by the pan, so [x, y] is screen cell (x, y)."""
        ax, ay = self.axes
        return np.roll(self.flat(field), (-self.pan[ax], -self.pan[ay]), axis=(0, 1))

    def world_cell(self, x: int, y: int) -> tuple[int, int]:
        """The shown axes' world coordinates of screen cell (x, y): `plane`'s inverse."""
        ax, ay = self.axes
        return (x + self.pan[ax]) % self.size, (y + self.pan[ay]) % self.size

    @property
    def axes(self) -> tuple[int, int]:
        return self.pairs[self.k]

    def next_pair(self) -> None:
        self.k = (self.k + 1) % len(self.pairs)

    def shown(self, pos) -> bool:
        return self.project or self.offset(pos) == 0

    def flat(self, field: np.ndarray) -> np.ndarray:
        """A world-shaped field as the shown [x, y] plane: the slice, or in projection the
        mean over the hidden axes. Pairs are ascending, so numpy keeps x before y."""
        if self.project:
            hidden = tuple(d for d in range(field.ndim) if d not in self.axes)
            return field.mean(axis=hidden) if hidden else field
        return field[tuple(slice(None) if d in self.axes else self.fixed[d] for d in range(field.ndim))]

    def offset(self, pos) -> int:
        """Cells off the followed plane along the hidden axes (the world wraps)."""
        return int(sum(min(abs(p - f), self.size - abs(p - f))
                       for d, (p, f) in enumerate(zip(pos, self.fixed)) if d not in self.axes))

    def plane(self, pos) -> tuple[int, int]:
        """The screen cell (x, y) where world cell `pos` is drawn, after the pan."""
        ax, ay = self.axes
        return (int(pos[ax]) - self.pan[ax]) % self.size, (int(pos[ay]) - self.pan[ay]) % self.size


# ------------------------------------------------------------------ drawing
def ground_rgb(food, poop, stink, wall=None) -> np.ndarray:
    """Tile colours, 0-255 RGB, from fractions (arrays of one shape): food types 0/1/2 as red,
    green and blue (1 = food_capacity, so brighter is fuller and mixes blend: 0 + 1 is yellow),
    then poop (brown, 1 = food_capacity), stink (a brown haze, 1 = twice stink_threshold) and
    walls (grey) mixed over. The map (draw_ground) and the legend both use it."""
    rgb = np.zeros(np.shape(poop) + (3,))
    for t in range(min(3, len(food))):
        rgb[..., t] = food[t]
    poop = np.clip(poop, 0, 1)[..., None]
    rgb = rgb * (1 - 0.7 * poop) + np.array([0.55, 0.35, 0.1]) * 0.7 * poop
    stink = np.clip(stink, 0, 1)[..., None]
    rgb = rgb * (1 - 0.4 * stink) + np.array([0.45, 0.3, 0.1]) * 0.4 * stink
    if wall is not None:                       # projection: the share of the hidden cells that are wall
        wall = np.asarray(wall, float)[..., None]
        rgb = rgb * (1 - wall) + np.array([0.6, 0.6, 0.62]) * wall
    return (np.clip(rgb, 0, 1) * 200 + 12).astype(np.uint8)


def draw_ground(screen, sim, view: Slice, cell: int) -> None:
    cfg, w = sim.cfg, sim.world
    food = [view.onscreen(w.food[t]) / cfg.food_capacity for t in range(min(3, cfg.n_food_types))]
    img = ground_rgb(food, view.onscreen(w.poop) / max(cfg.food_capacity, 1e-9),
                     view.onscreen(w.stink) / (2 * cfg.stink_threshold),
                     None if w.wall is None else view.onscreen(w.wall.astype(float)))
    surf = pygame.surfarray.make_surface(img)
    screen.blit(pygame.transform.scale(surf, (cfg.size * cell, cfg.size * cell)), (0, 0))


def centre(view: Slice, pos, cell: int) -> tuple[int, int]:
    x, y = view.plane(pos)
    return x * cell + cell // 2, y * cell + cell // 2


# The marks, each drawn by one function that the map and the legend share.
SANDBOX_TINT = (255, 230, 120, 45)
OPEN_TASK, STATION = (255, 140, 0), (200, 200, 120)


def mark_shrine(screen, c, r) -> None:
    cx, cy = c
    pygame.draw.line(screen, (255, 255, 255), (cx - r, cy), (cx + r, cy), 2)
    pygame.draw.line(screen, (255, 255, 255), (cx, cy - r), (cx, cy + r), 2)


def mark_post(screen, rect, on: bool) -> None:
    """A post: a white square, filled while its shift is on."""
    pygame.draw.rect(screen, (255, 255, 255), rect, 0 if on else 2)


OUTHOUSE = (120, 200, 255)


def mark_outhouse(screen, c, r) -> None:
    """An outhouse: a small light-blue hut (a roof over a box), beside its post."""
    cx, cy = c
    pygame.draw.polygon(screen, OUTHOUSE, [(cx - r, cy - r // 3), (cx, cy - r), (cx + r, cy - r // 3)])
    pygame.draw.rect(screen, OUTHOUSE, (cx - r + 1, cy - r // 3, 2 * r - 1, r + r // 3), 1)


def mark_tint(screen, rect) -> None:
    """The sandbox area's tint over one cell."""
    tint = pygame.Surface(rect.size, pygame.SRCALPHA)
    tint.fill(SANDBOX_TINT)
    screen.blit(tint, rect.topleft)


def mark_station(screen, c, r, open_here: bool, left: float = 1.0) -> None:
    """A sandbox station: a diamond, filled orange with a bar for the time left while its task is open."""
    cx, cy = c
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    pygame.draw.polygon(screen, OPEN_TASK if open_here else STATION, pts, 0 if open_here else 1)
    if open_here:
        pygame.draw.rect(screen, OPEN_TASK, (cx - r, cy + r + 2, int(2 * r * max(left, 0)), 3))


FILLER, COUNTUP = (90, 200, 120), (80, 200, 220)


def mark_filler(screen, c, r, ready: bool) -> None:
    """The filler station (the always-ready task): a green square, filled while a press would pay."""
    cx, cy = c
    pygame.draw.rect(screen, FILLER, (cx - r + 1, cy - r + 1, 2 * r - 2, 2 * r - 2), 0 if ready else 1)


def mark_countup(screen, c, r) -> None:
    """A count-up task open at this station: a teal ring round it."""
    pygame.draw.circle(screen, COUNTUP, c, r + 2, 2)


def mark_label(screen, font, c, r, text: str, rgb) -> None:
    """A small number beside a station (a count, or ticks to a target)."""
    screen.blit(font.render(text, True, rgb), (c[0] + r + 1, c[1] - r - 2))


def worker_tasks(sim, npc) -> dict:
    """The sandbox tasks one post holder sees (sim/sandbox.py): its countdown (the post's shared one, or its own
    with sandbox_per_npc), its count-up, and its filler. Each entry None when that kind isn't in this world or
    isn't open: countdown (station, ticks left), countup (station, ticks to the target), filler (ready, wait)."""
    cfg, out = sim.cfg, {"countdown": None, "countup": None, "filler": None}
    if npc is None or npc.post < 0:
        return out
    rec = sandbox.task_of(sim, npc)
    if rec is not None and rec[sandbox.STATION] >= 0:
        out["countdown"] = (rec[sandbox.STATION], rec[sandbox.OPENED] + cfg.sandbox_task_ticks - sim.tick)
    if cfg.sandbox_countup:
        c = sim.countup.get(int(npc.id))
        if c is not None and c[sandbox.STATION] >= 0:
            out["countup"] = (c[sandbox.STATION], c[sandbox.TARGET] - sim.tick)
    if cfg.sandbox_filler and sandbox.on_shift(sim, npc):
        f = sim.filler.get(int(npc.id))
        wait = 0 if f is None else max(f[sandbox.FILLER_NEXT] - sim.tick, 0)
        out["filler"] = (sandbox.filler_ready(sim, npc), wait)       # the sim's own rule for "ready"
    return out


def post_task_counts(sim, k: int, npcs) -> tuple[list[int], list[int]]:
    """Post k's workers with a countdown open, and with a count-up open, per task station (the map's
    numbers and the panel's post line both read this)."""
    counts = ([0] * sandbox.N_STATIONS, [0] * sandbox.N_STATIONS)
    for n in npcs:
        if n.post == k:
            w = worker_tasks(sim, n)
            for i, kind in enumerate(("countdown", "countup")):
                if w[kind] is not None:
                    counts[i][w[kind][0]] += 1
    return counts


def mark_hole(screen, c, r) -> None:
    pygame.draw.circle(screen, (20, 14, 8), c, r, 2)


def mark_secret(screen, c, r) -> None:
    pygame.draw.circle(screen, (255, 215, 0), c, r, 1)


# One colour per creature kind (plan-hunting HU1), cycled past the last; a diamond, so a
# creature never reads as an NPC's dot.
CREATURE_COLOURS = ((255, 150, 40), (200, 100, 255), (255, 90, 120), (120, 255, 200))
KIND_NAMES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def creature_colour(kind: int) -> tuple:
    return CREATURE_COLOURS[kind % len(CREATURE_COLOURS)]


def mark_creature(screen, c, r, rgb) -> None:
    x, y = c
    pygame.draw.polygon(screen, rgb, [(x, y - r), (x + r, y), (x, y + r), (x - r, y)])
    pygame.draw.polygon(screen, (20, 20, 20), [(x, y - r), (x + r, y), (x, y + r), (x - r, y)], 1)


def kind_name(kind: int) -> str:
    """A, B, ... Z, then K26, K27... (the config sets no limit on kinds)."""
    return KIND_NAMES[kind] if kind < len(KIND_NAMES) else f"K{kind}"


def kind_label(cfg, kind: int) -> str:
    """A kind's name and its script, from the config (sim/creatures.py kinds); short enough for a
    legend column ("step / 3 ticks": one step every 3 ticks)."""
    _, every, flees = creatures.kinds(cfg)[kind]
    return f"creature {kind_name(kind)}: step / {every} tick{'s' if every > 1 else ''}" + (", flees" if flees else "")


def mark_npc(screen, c, radius, rgb, elder: bool = False, selected_r: int | None = None) -> None:
    """An NPC: a dot in its state's colour, a grey rim if it is an elder, a white ring if selected."""
    pygame.draw.circle(screen, rgb, c, radius)
    if elder:
        pygame.draw.circle(screen, (150, 150, 150), c, radius, 2)
    if selected_r is not None:
        pygame.draw.circle(screen, (255, 255, 255), c, selected_r, 2)


def draw_shrines(screen, sim, view: Slice, cell: int) -> None:
    for s in sim.world.shrines:
        if view.shown(s):
            mark_shrine(screen, centre(view, s, cell), cell // 3)


def draw_work(screen, font, sim, view: Slice, cell: int, npc=None, npcs=()) -> None:
    """Posts, outhouses and the sandbox. `npc`: the clicked NPC, whose own tasks the stations show
    (sandbox_per_npc, count-up, filler); `npcs`: the live NPCs, counted per station when nobody of the
    post is clicked."""
    cfg = sim.cfg
    for k, (post, _start) in enumerate(sim.posts):
        on = shift_on(sim, k)
        if cfg.sandbox:
            held = post if view.project else view.fixed    # projection: the area at the post's own plane
            grid = np.stack(np.meshgrid(*[np.arange(cfg.size) if d in view.axes else np.array([held[d]])
                                          for d in range(cfg.dims)], indexing="ij"), axis=-1).reshape(-1, cfg.dims)
            for c in grid[sandbox.in_area(cfg, grid, post)]:
                x, y = view.plane(c)
                mark_tint(screen, pygame.Rect(x * cell, y * cell, cell, cell))
        if view.shown(post):
            x, y = view.plane(post)
            mark_post(screen, (x * cell + 2, y * cell + 2, cell - 4, cell - 4), on)
            screen.blit(font.render(f"P{k}", True, (255, 255, 255)), (x * cell + cell, y * cell - 4))
        if cfg.outhouses:
            toilet = work.outhouse_cell(post, cfg.size, sim.world.wall)
            if view.shown(toilet):
                mark_outhouse(screen, centre(view, toilet, cell), max(cell // 3, 3))
        if not cfg.sandbox:
            continue
        r = cell // 2 - 1
        mine = npc is not None and npc.post == k
        own = worker_tasks(sim, npc) if mine else None
        # with nobody of this post clicked: per station, how many of its workers have each kind open
        counts = (post_task_counts(sim, k, npcs) if not mine and (cfg.sandbox_per_npc or cfg.sandbox_countup)
                  else ([0] * sandbox.N_STATIONS, [0] * sandbox.N_STATIONS))
        for s in range(sandbox.N_STATIONS):
            st = sandbox.station_cell(cfg, post, s)
            if not view.shown(st):
                continue
            c = centre(view, st, cell)
            if mine or not cfg.sandbox_per_npc:      # one task to show: the post's, or the clicked worker's
                task = own["countdown"] if mine else (
                    (sim.tasks[k][sandbox.STATION], sim.tasks[k][sandbox.OPENED] + cfg.sandbox_task_ticks - sim.tick)
                    if sim.tasks[k][sandbox.STATION] >= 0 else None)
                open_here = task is not None and task[0] == s
                mark_station(screen, c, r, open_here, task[1] / cfg.sandbox_task_ticks if open_here else 1.0)
            else:
                mark_station(screen, c, r, counts[0][s] > 0, 0.0)
                if counts[0][s]:
                    mark_label(screen, font, c, r, str(counts[0][s]), OPEN_TASK)
            if cfg.sandbox_countup:
                if mine and own["countup"] is not None and own["countup"][0] == s:
                    mark_countup(screen, c, r)
                    mark_label(screen, font, (c[0], c[1] + 2 * r + 4), r, str(own["countup"][1]), COUNTUP)
                elif not mine and counts[1][s]:
                    mark_countup(screen, c, r)
                    mark_label(screen, font, (c[0], c[1] + 2 * r + 4), r, str(counts[1][s]), COUNTUP)
        if cfg.sandbox_filler:
            st = sandbox.station_cell(cfg, post, sandbox.FILLER_STATION)
            if view.shown(st):
                ready = own["filler"] is not None and own["filler"][0] if mine else on
                mark_filler(screen, centre(view, st, cell), r, bool(ready))


def draw_holes(screen, sim, view: Slice, cell: int) -> None:
    for c in sim.holes:
        if view.shown(c):
            mark_hole(screen, centre(view, c, cell), cell // 3)


def draw_creatures(screen, sim, view: Slice, cell: int) -> None:
    for c in sim.creatures:
        if view.shown(c.cell):
            mark_creature(screen, centre(view, c.cell, cell), cell // 3, creature_colour(c.kind))


def draw_secrets(screen, sim, view: Slice, cell: int) -> None:
    for secret in sim.deity.secrets.values():
        if view.shown(secret.pos):
            mark_secret(screen, centre(view, secret.pos, cell), cell // 3)


def colour(rec: Recorder, npc, state: str) -> tuple:
    if state != "off shift":
        return COLOURS[state]
    return off_shift_colour(npc.health)


def draw_npcs(screen, font, sim, rec: Recorder, view: Slice, cell: int, selected, npcs, states) -> None:
    cfg = sim.cfg
    stacked = Counter(view.plane(n.pos) for n in npcs if view.project)
    for n, state in zip(npcs, states):
        off = view.offset(n.pos)
        if off > 1 and not view.project:
            continue
        c = centre(view, n.pos, cell)
        if off and not view.project:              # slice: one step off the plane, drawn faint
            pygame.draw.circle(screen, tuple(v // 3 for v in colour(rec, n, state)), c, max(cell // 5, 2))
            continue
        radius = max(cell // 3, 3) if off == 0 else max(cell // 5, 3)   # projection: off-plane smaller
        mark_npc(screen, c, radius, colour(rec, n, state), n.age >= cfg.old_age,
                 cell // 2 + 2 if n.id == selected else None)
    for (x, y), count in stacked.items():
        if count > 1:
            screen.blit(font.render(str(count), True, (255, 255, 255)), (x * cell + 2, y * cell + 1))


def panel_lines(sim, rec: Recorder, view: Slice, selected, npcs, states) -> list[tuple]:
    """The panel's text, as (text, colour) rows. The speed of time has its own block (draw_time)."""
    cfg = sim.cfg
    white, dim = (230, 230, 230), (150, 150, 160)
    afk = "" if sim.clock.player_active else "   AFK (aging paused)"
    lines = [(f"tick {sim.tick}   pop {len(npcs)}{afk}", white)]
    if sim.stats.history:
        h = sim.stats.history[-1]
        lines.append((f"gen {h['max_generation']}   births {h['births']}   gives {h['gives']} (last window)", dim))
    if cfg.dims > 2:
        ax = view.axes
        held = ", ".join(f"axis {d}={view.fixed[d]}" for d in range(cfg.dims) if d not in ax)
        lines.append((f"{'projection' if view.project else 'slice'} (P): axes {ax[0]},{ax[1]} (TAB)", dim))
        lines.append((f"  followed plane: {held}", dim))
    counts = Counter(states)
    lines.append(("", white))
    for k, c in COLOURS.items():
        lines.append((f"  {k:<13} {counts[k]:>4}", c))
    if cfg.worker_net:                    # the nets in charge (one row per net in NETS)
        lines.append(("  nets in charge:", dim))
        for name, c in net_counts(sim, npcs).items():
            lines.append((f"    {name:<11} {c:>4}", white))
    else:
        lines.append(("  nets in charge: one net per NPC (no switching)", dim))
    lines.append((f"collapses since tick {sim.tick - sim.tick % sim.stats.log_every}: "
                  f"{sim.stats.window.get('collapses', 0)}", dim))
    for k, (_post, start) in enumerate(sim.posts):
        phase = (sim.tick - start) % cfg.day_length
        when = f"on, {cfg.shift_length - phase} left" if shift_on(sim, k) else f"off, starts in {cfg.day_length - phase}"
        task = ""
        if cfg.sandbox and not cfg.sandbox_per_npc:
            t = sim.tasks[k]
            task = f"; task at station {t[sandbox.STATION]}" if t[sandbox.STATION] >= 0 else "; no task"
        elif cfg.sandbox:             # per-post records are idle in this mode (gotchas.md): count the workers'
            open_ = sum(post_task_counts(sim, k, npcs)[0])
            task = f"; {open_} workers' tasks open"
        lines.append((f"post {k}: shift {when}{task}", dim))
    if cfg.compost_holes:
        lines.append((f"open holes {len(sim.holes)}", dim))
    lines.append(("", white))
    npc = next((n for n in npcs if n.id == selected), None)
    if npc is None:
        lines.append(("click an NPC to inspect it", dim))
        return lines
    lines += [
        (f"NPC {npc.id}  gen {npc.generation}  age {npc.age}  ({rec.state(npc)})", white),
        (f"health {npc.health:.2f}   body {npc.body:.2f}   bowel {npc.bowel:.2f}", white),
        ("nutrients " + " ".join(f"{v:.2f}" for v in npc.nutrients), white),
        ("satiation " + " ".join(f"{v:.2f}" for v in npc.satiation), white),
        ("pack " + " ".join(f"{v:.2f}" for v in npc.inventory), white),
        (f"post {npc.post}   net in charge: {net_in_charge(sim, npc)}", white),
    ]
    if cfg.sandbox and npc.post >= 0:
        w = worker_tasks(sim, npc)
        lines.append(((f"countdown task: station {w['countdown'][0]}, {w['countdown'][1]} ticks left"
                       if w["countdown"] else "countdown task: none open"), white))
        if cfg.sandbox_countup:
            lines.append(((f"count-up: station {w['countup'][0]}, press in exactly {w['countup'][1]} ticks"
                           if w["countup"] else "count-up: none open"), white))
        if cfg.sandbox_filler:
            lines.append(((("filler: ready" if w["filler"][0] else f"filler: pays again in {w['filler'][1]}")
                           if w["filler"] else "filler: shift off"), white))
    lines += [
        (f"collapses {npc.collapses}   kids {npc.offspring}   potty {npc.potty}", white),
        (f"pos {tuple(int(v) for v in npc.pos)}", dim),
        ("last actions (newest last):", dim),
    ]
    acts = rec.last(npc.id)
    for i in range(0, len(acts), 4):
        lines.append(("  " + " ".join(acts[i:i + 4]), white))
    return lines


# ------------------------------------------------------------------ legend
LEGEND_ROW = 16       # pixels per legend row


def legend_sections(sim) -> list[tuple[str, list]]:
    """The legend: (heading, [(swatch, label)]) with only what this world can show. A swatch
    draws itself into a small rect with the same functions as the map (ground_rgb, mark_*)."""
    cfg, w = sim.cfg, sim.world
    n_food = min(3, cfg.n_food_types)

    def tile(food=(0, 0, 0), poop=0.0, stink=0.0, wall=None, tint=False):
        rgb = tuple(int(v) for v in ground_rgb(list(food)[:n_food], np.array(poop), np.array(stink), wall))
        def swatch(screen, r):
            screen.fill(rgb, r)
            if tint:
                mark_tint(screen, r)
        return swatch

    def at_centre(fn, *args):
        return lambda screen, r: fn(screen, r.center, *args)

    tiles = [(tile(tuple(float(i == t) for i in range(3))), f"food type {t} ({'red green blue'.split()[t]})")
             for t in range(n_food)]
    if n_food >= 2:
        tiles.append((tile((1, 1, 0)), "food types 0 + 1 (mixes blend)"))
    tiles.append((tile((0.3, 0, 0)), "dim: 30% of food capacity"))
    tiles.append((tile(), "no food" + (f" (types 3-{cfg.n_food_types - 1} not drawn)" if cfg.n_food_types > 3 else "")))
    tiles.append((tile(poop=1.0), "poop"))
    tiles.append((tile(stink=1.0), "stink (brown haze)"))
    if w.wall is not None:
        tiles.append((tile(wall=1.0), "wall (can't be entered)"))
    if cfg.sandbox:
        tiles.append((tile(tint=True), "sandbox area (tint)"))

    marks = [(at_centre(mark_shrine, 5), "shrine")]
    if sim.posts:
        marks.append((lambda s, r: mark_post(s, r.inflate(-2, -2), False), "post, shift off"))
        marks.append((lambda s, r: mark_post(s, r.inflate(-2, -2), True), "post, shift on"))
        if cfg.outhouses:
            marks.append((at_centre(mark_outhouse, 5), "outhouse (its post's)"))
    if cfg.sandbox:
        marks.append((at_centre(mark_station, 6, False), "station, no task"))
        marks.append((lambda s, r: mark_station(s, (r.centerx, r.centery - 2), 5, True, 0.6),
                      "task open (bar = time left)" if not cfg.sandbox_per_npc else
                      "task open (clicked worker's; else a count)"))
        if cfg.sandbox_countup:
            marks.append((lambda s, r: (mark_station(s, r.center, 5, False), mark_countup(s, r.center, 5)),
                          "count-up open (press on its tick)"))
        if cfg.sandbox_filler:
            marks.append((at_centre(mark_filler, 6, True), "filler, a press pays (nobody clicked: shift on)"))
            marks.append((at_centre(mark_filler, 6, False), "filler, waiting"))
    if cfg.compost_holes:
        marks.append((lambda s, r: (s.fill((60, 40, 20), r), mark_hole(s, r.center, 5)), "compost hole"))
    marks.append((at_centre(mark_secret, 5), "secret (S shows)"))
    for k in range(len(creatures.kinds(cfg))):
        marks.append((at_centre(mark_creature, 5, creature_colour(k)), kind_label(cfg, k)))

    shown = {"tried sandbox": bool(cfg.sandbox), "on shift": bool(sim.posts)}   # states this world can have
    npcs = [(at_centre(mark_npc, 5, COLOURS[state]), label) for state, label in STATE_LEGEND.items()
            if label is not None and shown.get(state, True)]
    free = "off shift or no post, " if sim.posts else ""      # a world without posts has no shifts
    npcs += [(at_centre(mark_npc, 5, off_shift_colour(1.0)), f"{free}healthy"),
             (at_centre(mark_npc, 5, off_shift_colour(0.0)), f"{free}hurt"),
             (at_centre(mark_npc, 5, off_shift_colour(1.0), True), "elder (grey rim)"),
             (lambda s, r: mark_npc(s, r.center, 4, off_shift_colour(1.0), False, 7), "selected (click)")]
    if cfg.dims > 2:
        npcs.append((at_centre(mark_npc, 3, off_shift_colour(1.0)), "smaller: off the followed plane"))
    return [("map tiles: brighter = more   (L hides)", tiles), ("marks", marks), ("NPCs (first match wins)", npcs)]


def legend_rows(sections) -> list[tuple]:
    """The legend as rows, (None, heading) or (swatch, label), in reading order."""
    rows = []
    for heading, items in sections:
        rows.append((None, heading))
        rows += items
    return rows


def legend_height(sections) -> int:
    return 10 + LEGEND_ROW * ((len(legend_rows(sections)) + 1) // 2)


def draw_legend(screen, font, sections, x: int, top: int, width: int) -> None:
    """The legend in two columns, filled top to bottom then left to right."""
    rows = legend_rows(sections)
    per_col, col_w = (len(rows) + 1) // 2, width // 2
    pygame.draw.line(screen, (60, 60, 72), (x, top + 2), (x + width - 10, top + 2))
    for i, (swatch, label) in enumerate(rows):
        cx, cy = x + (i // per_col) * col_w, top + 8 + (i % per_col) * LEGEND_ROW
        if swatch is None:
            screen.blit(font.render(label, True, (150, 150, 160)), (cx, cy))
            continue
        swatch(screen, pygame.Rect(cx + 2, cy, 14, 14))
        screen.blit(font.render(label, True, (220, 220, 220)), (cx + 22, cy + 1))


def lender(npcs, selected):
    """The NPC whose own state the hover's senses borrow: the selected one, else the first."""
    return next((n for n in npcs if n.id == selected), npcs[0] if npcs else None)


def panel_x(cfg, cell: int) -> int:
    """The side panel's left edge (its text and the time controls); clicks use it too."""
    return cfg.size * cell + 10


def draw(screen, font, sim, rec, view, cell, selected, tc, secrets, hover=None, small=None, legend=True) -> None:
    npcs = sim.npcs                                # one read per frame (each read builds views)
    states = [rec.state(n) for n in npcs]
    screen.fill((10, 10, 14))
    draw_ground(screen, sim, view, cell)
    draw_shrines(screen, sim, view, cell)
    draw_work(screen, font, sim, view, cell, next((n for n in npcs if n.id == selected), None), npcs)
    draw_holes(screen, sim, view, cell)
    draw_creatures(screen, sim, view, cell)
    if secrets:
        draw_secrets(screen, sim, view, cell)
    draw_npcs(screen, font, sim, rec, view, cell, selected, npcs, states)
    x = panel_x(sim.cfg, cell)
    lines = panel_lines(sim, rec, view, selected, npcs, states)
    rows = (screen.get_height() - TIME_H - PAN_H - 8) // 18   # the pan row and time block keep the bottom
    if len(lines) > rows:
        lines = lines[:rows - 1] + [(f"... {len(lines) - rows + 1} more rows", (150, 150, 160))]
    for i, (text, c) in enumerate(lines):
        screen.blit(font.render(text, True, c), (x, 8 + 18 * i))
    draw_pan(screen, small or font, view, pan_widgets(x, screen.get_height()))
    draw_time(screen, small or font, tc, time_widgets(x, screen.get_height()))
    if small is not None:
        if hover is not None:
            hx, hy = view.plane(hover)
            pygame.draw.rect(screen, (255, 255, 255), (hx * cell, hy * cell, cell, cell), 1)
        x += PANEL
        sections = legend_sections(sim) if legend else []
        bottom = screen.get_height() - (legend_height(sections) if legend else 0)
        rows = (bottom - 8) // 15
        lines = hover_lines(sim, view, hover, lender(npcs, selected))
        if len(lines) > rows:
            lines = lines[:rows - 1] + [(f"... {len(lines) - rows + 1} more rows", (150, 150, 160))]
        for i, (text, c) in enumerate(lines):
            screen.blit(small.render(text, True, c), (x, 8 + 15 * i))
        if legend:
            draw_legend(screen, small, sections, x, bottom, HOVER)


def pick(sim, view: Slice, cell: int, mouse) -> int | None:
    """The shown NPC nearest the click (within one cell), by id; on the followed plane first."""
    mx, my = mouse[0] / cell - 0.5, mouse[1] / cell - 0.5
    best, best_d = None, 1.0
    for n in sim.npcs:
        if not view.shown(n.pos):
            continue
        x, y = view.plane(n.pos)
        d = abs(x - mx) + abs(y - my) + 0.01 * view.offset(n.pos)
        if d < best_d:
            best, best_d = n.id, d
    return best


# ------------------------------------------------------------------ the speed of time
# The rates the controls step through, in ticks per second. 30/s is one tick a frame (the old
# "x1", the slowest the viewer had); 1920/s is 64 ticks a frame, the old top speed.
RATES = (0.5, 1, 2, 5, 10, 30, 60, 120, 240, 480, 960, 1920)
TIME_H = 112          # pixels the time block takes at the bottom of the side panel


class TimeControl:
    """How fast sim time runs: a rate in ticks per second, paused or not. Each frame adds
    rate / FPS to a budget and runs its whole ticks, so 2 ticks/s runs one tick every 15th frame.
    The budget counts frames, not wall time, so what runs in N frames is the same on every
    machine; a slow machine just draws fewer frames a second, and `measured` (ticks run per
    second of wall time, updated each second) shows the rate it really got."""

    def __init__(self, rate: float):
        if not rate > 0:
            raise ValueError(f"the rate must be above 0 ticks per second, got {rate}")
        self.rate, self.paused, self.step_pending, self.budget = float(rate), False, False, 0.0
        self.ran, self.measured, self._mark = 0, None, None

    def slower(self) -> None:
        self.rate = max((r for r in RATES if r < self.rate), default=RATES[0])

    def faster(self) -> None:
        self.rate = min((r for r in RATES if r > self.rate), default=RATES[-1])

    def due(self) -> int:
        """Ticks to run this frame (call once a frame)."""
        if self.paused:
            n, self.budget = int(self.step_pending), 0.0
        else:
            self.budget += self.rate / FPS
            n = int(self.budget + 1e-9)            # 1e-9: so 15 x (2/30) counts as the 1 tick it is
            self.budget -= n
        self.step_pending = False                  # "." only steps while paused, as before
        self.ran += n
        return n

    def measure(self, now: float) -> None:
        """Update `measured` once a second of wall time has passed (`now` in seconds)."""
        if self._mark is None or self.paused:
            self._mark = (now, self.ran)
            self.measured = None if self.paused else self.measured
            return
        t0, r0 = self._mark
        if now - t0 >= 1.0:
            self.measured, self._mark = (self.ran - r0) / (now - t0), (now, self.ran)

    def apply(self, action: tuple) -> None:
        """Do one control's action (see time_widgets)."""
        kind = action[0]
        if kind == "pause":
            self.paused = not self.paused
        elif kind == "step":
            self.paused, self.step_pending = True, True
        elif kind == "slower":
            self.slower()
        elif kind == "faster":
            self.faster()
        elif kind == "rate":
            self.rate = float(action[1])


def rate_label(r: float) -> str:
    """A rate in a few characters: .5, 30, 1.9k."""
    if r >= 1000:
        return f"{r / 1000:.1f}k"
    return f"{r:g}".lstrip("0") if r < 1 else f"{r:g}"


def time_widgets(x: int, height: int) -> list[tuple]:
    """The time block's clickable parts, as (rect, action, label): a row of buttons, then the
    bar of RATES. Placed at the bottom of the side panel, `x` its left edge."""
    top = height - TIME_H + 56
    widgets = []
    for i, (action, label) in enumerate([(("pause",), "pause"), (("step",), "step 1"),
                                         (("slower",), "slower"), (("faster",), "faster")]):
        widgets.append((pygame.Rect(x + i * 77, top, 72, 22), action, label))
    width = (PANEL - 20) // len(RATES)
    for i, r in enumerate(RATES):
        widgets.append((pygame.Rect(x + i * width, top + 28, width - 2, 22), ("rate", r), rate_label(r)))
    return widgets


def time_click(tc: TimeControl, widgets, pos) -> bool:
    """Apply the control under `pos`, if any; True when one was hit."""
    for rect, action, _label in widgets:
        if rect.collidepoint(pos):
            tc.apply(action)
            return True
    return False


def panel_click(tc: TimeControl, view: Slice, x: int, height: int, pos) -> bool:
    """A left click on the side panel: the recenter button (pan_widgets) or a time control."""
    if pan_widgets(x, height)[0][0].collidepoint(pos):
        view.recenter()
        return True
    return time_click(tc, time_widgets(x, height), pos)


def time_lines(tc: TimeControl) -> list[tuple]:
    """The time block's text: what is asked, what was measured, and the controls."""
    white, dim = (230, 230, 230), (150, 150, 160)
    per = tc.rate / FPS
    frame = (f"{per:g} tick{'s' if per != 1 else ''} a frame" if per >= 1
             else f"1 tick every {1 / per:g} frames")
    state = "PAUSED  (. or step 1 = one tick)" if tc.paused else (
        f"measured {tc.measured:.1f} ticks/s" if tc.measured is not None else "measuring...")
    return [(f"time: {rate_label(tc.rate)} ticks/s asked ({frame})", white),
            (f"  {state}", (255, 180, 40) if tc.paused else white),
            ("  + / - , UP / DOWN, mouse wheel, or click below", dim)]


def draw_button(screen, font, rect, label: str, lit: bool) -> None:
    """One panel button (time block, pan row): lit blue when on."""
    pygame.draw.rect(screen, (90, 140, 220) if lit else (45, 45, 58), rect)
    pygame.draw.rect(screen, (120, 120, 140), rect, 1)
    text = font.render(label, True, (240, 240, 240))
    screen.blit(text, text.get_rect(center=rect.center))


def draw_time(screen, font, tc: TimeControl, widgets) -> None:
    """The time block: its text, the buttons, and the rate bar with the current rate lit."""
    x, top = widgets[0][0].x, screen.get_height() - TIME_H
    for i, (text, c) in enumerate(time_lines(tc)):
        screen.blit(font.render(text, True, c), (x, top + 4 + 16 * i))
    for rect, action, label in widgets:
        lit = (action[0] == "rate" and action[1] == tc.rate) or (action[0] == "pause" and tc.paused)
        if action[0] == "pause":
            label = "play" if tc.paused else "pause"
        draw_button(screen, font, rect, label, lit)


# ------------------------------------------------------------------ pan (item V3)
PAN_H = 28            # pixels the pan row takes, just above the time block


def pan_widgets(x: int, height: int) -> list[tuple]:
    """The pan row's clickable part, as time_widgets gives them: the recenter button."""
    return [(pygame.Rect(x, height - TIME_H - PAN_H + 2, 80, 22), ("recenter",), "recenter")]


def shown_pan(view: Slice) -> tuple[int, int]:
    """How far the content was dragged right and down on the shown axes, in cells, as the shorter
    way around the wrap (a drag one cell left reads -1, not size - 1)."""
    half = view.size // 2
    return tuple(((-view.pan[a] + half) % view.size) - half for a in view.axes)


def pan_label(view: Slice) -> str:
    dx, dy = shown_pan(view)
    hidden = any(view.pan[d] for d in range(len(view.pan)) if d not in view.axes)
    tail = "; other axes panned too" if hidden else ""
    return (f"pan {dx:+d},{dy:+d} cells (C/Home){tail}" if (dx, dy) != (0, 0)
            else f"pan: none (right-drag){tail}")


def draw_pan(screen, font, view: Slice, widgets) -> None:
    rect, _action, label = widgets[0]
    draw_button(screen, font, rect, label, shown_pan(view) != (0, 0))
    screen.blit(font.render(pan_label(view), True, (150, 150, 160)), (rect.right + 8, rect.top + 5))


class Drag:
    """A right-button drag on the map: the pan follows the mouse in whole cells, measured from
    where the drag began (so rounding never drifts)."""

    def __init__(self):
        self.start, self.moved = None, (0, 0)

    def begin(self, pos) -> None:
        self.start, self.moved = pos, (0, 0)

    def move(self, view: Slice, pos, cell: int) -> None:
        if self.start is None:
            return
        dx, dy = round((pos[0] - self.start[0]) / cell), round((pos[1] - self.start[1]) / cell)
        view.pan_by(dx - self.moved[0], dy - self.moved[1])
        self.moved = (dx, dy)

    def end(self) -> None:
        self.start = None


# ------------------------------------------------------------------ hover (item V2)
# Where each sense group comes from, by its name in Simulation.sense_layout: "tile" (the cell
# and what is near it), "npc" (the NPC's own state), "both" (its state read from this cell), or
# "const". tests/test_view.py checks every group the sim can lay out has an entry here.
SENSE_SOURCES = {
    "nutrients": ("npc", "nutrient levels"), "health": ("npc", "health"),
    "age": ("npc", "age / old_age, max 1.5"), "body": ("npc", "body / npc_start_mass"),
    "bowel": ("npc", "bowel / bowel_capacity"), "satiation": ("npc", "satiation per food type"),
    "food_here": ("tile", "world.food here / food_capacity"),
    "food_grad": ("tile", "food at +1 minus -1 / capacity, per axis, per type"),
    "stink_here": ("tile", "world.stink here"), "stink_grad": ("tile", "stink at +1 minus -1, per axis"),
    "neighbors": ("tile", "other NPCs here or 1 step away / 4, max 1"),
    "inventory": ("npc", "pack / carry_capacity"), "piety": ("npc", "piety"), "smite": ("npc", "smite"),
    "secret": ("both", "knows a secret; its direction from here"),
    "shrine": ("tile", "direction to the nearest shrine; on one"),
    "moved": ("npc", "moved last tick"), "memory": ("npc", "memory units"), "bias": ("const", "always 1"),
    "scent_here": ("tile", "world.scent here, as s / (s + scent_half)"),
    "scent_grad": ("tile", "scent +1 vs -1, relative, per axis, per type"),
    "craving": ("both", "scent slope of foods rich in its lowest nutrient"),
    "can_mate": ("npc", "can mate"), "partner_ready": ("tile", "a ready partner here or 1 step away"),
    "pheromone_here": ("tile", "world.pheromone here, as p / (p + half)"),
    "pheromone_grad": ("tile", "pheromone +1 vs -1, relative, per axis"),
    "queue": ("npc", "pending actions, one-hot"),
    "slots": ("both", "memory slots: filled, direction from here, freshness, food"),
    "work": ("both", "post, shift, time, reach, frazzled, direction from here (+ sandbox task)"),
    "creatures": ("both", "creature scent s / (s + half), its slope per axis, their level minus mine"),
}
SOURCE_COLOURS = {"tile": (150, 220, 150), "npc": (150, 180, 255), "both": (220, 200, 140), "const": (150, 150, 160)}


def hover_cell(sim, view: Slice, cell: int, mouse) -> tuple | None:
    """The world cell under the mouse: the shown axes from the pixel (after the pan), the
    hidden ones from the followed plane (view.fixed). None off the map."""
    size = sim.cfg.size
    x, y = int(mouse[0] // cell), int(mouse[1] // cell)
    if not (0 <= x < size and 0 <= y < size):
        return None
    pos = list(view.fixed)
    pos[view.axes[0]], pos[view.axes[1]] = view.world_cell(x, y)
    return tuple(pos)


def tile_lines(sim, pos) -> list[tuple]:
    """What is stored on cell `pos`: the world's own fields, read directly, and the things
    placed there (shrine, post, outhouse, sandbox area and station, hole)."""
    cfg, w = sim.cfg, sim.world
    white, dim = (230, 230, 230), (150, 150, 160)
    fmt = lambda v: " ".join(f"{x:.3f}" for x in np.atleast_1d(v))   # noqa: E731
    lines = [(f"stored on the tile (world fields, read as they are):", dim),
             (f"  soil {w.soil[pos]:.3f}   poop {w.poop[pos]:.3f}   stink {w.stink[pos]:.3f}", white),
             (f"  food {fmt(w.food_at(pos))}  (cap {cfg.food_capacity:g})", white)]
    if cfg.food_scent:
        lines.append((f"  scent {fmt(w.scent_at(pos))}", white))
    if cfg.mate_sense:
        lines.append((f"  pheromone {w.pheromone[pos]:.3f}", white))
    things = []
    if w.blocked(pos):
        things.append("wall (can't be entered; holds nothing)")
    if pos in [tuple(int(c) for c in s) for s in w.shrines]:
        things.append("shrine")
    if w.quiet is not None and w.quiet[pos]:
        things.append("quiet (poop here makes no stink)")
    for k, (post, _start) in enumerate(sim.posts):
        post = tuple(int(c) for c in post)
        if pos == post:
            things.append(f"post {k}")
        if cfg.outhouses and pos == work.outhouse_cell(post, cfg.size, w.wall):
            things.append(f"outhouse of post {k}")
        if cfg.sandbox:
            if sandbox.in_area(cfg, np.array([pos]), post)[0]:
                things.append(f"sandbox area of post {k}")
            for s in range(sandbox.N_STATIONS):
                if pos == tuple(int(c) for c in sandbox.station_cell(cfg, post, s)):
                    open_here = sim.tasks[k][sandbox.STATION] == s
                    things.append(f"station {s} of post {k}" + (" (task open)" if open_here else ""))
    if pos in sim.holes:
        things.append(f"hole, closes at tick {sim.holes[pos]}")
    for c in sim.creatures:          # their own state, read directly (sim/creatures.py)
        if c.cell == pos:
            things.append(f"creature {c.id} (kind {kind_name(c.kind)}) body {c.body:.3f} health {c.health:.3f}")
    here = sum(1 for n in sim.npcs if tuple(n.pos) == pos)
    if here:
        things.append(f"{here} NPC{'s' if here > 1 else ''}")
    lines.append(("  " + ("; ".join(things) if things else "nothing placed here"), white))
    return lines


def sense_lines(sim, pos, npc, per_row: int = 6) -> list[tuple]:
    """The senses an NPC standing on `pos` would feel, from the sim's own sense code
    (Simulation.sense_at), by sense group, each tagged with its source (SENSE_SOURCES).
    The NPC's own-state parts are `npc`'s, so they're only an example."""
    dim = (150, 150, 160)
    if npc is None:
        return [("senses: no NPC alive to lend its own state", dim)]
    vec = sim.sense_at(npc, pos)
    lines = [(f"senses here (derived: sim.sense_at); own state from NPC {npc.id}", dim),
             ("  tag: tile = this cell, npc = its own state, both, const", dim)]
    if sim.world.blocked(pos):
        lines.append(("  (a wall: no NPC can stand here; these are hypothetical)", (255, 150, 90)))
    for name, sl in sim.sense_layout().items():
        kind, _what = SENSE_SOURCES.get(name, ("?", "no source listed"))
        vals = [f"{v:+.2f}" for v in vec[sl]]
        if name == "queue":               # one-hot rows, shown as the action each row picks
            onehot = vec[sl].reshape(-1, len(sim.actions))
            vals = [sim.actions[int(k)] for k in onehot.argmax(axis=1)]
        rows = [vals[i:i + per_row] for i in range(0, len(vals), per_row)] or [[]]
        colour = SOURCE_COLOURS.get(kind, (255, 90, 90))
        lines.append((f"  {name} [{kind}] " + " ".join(rows[0]), colour))
        lines += [("      " + " ".join(r), colour) for r in rows[1:]]
    return lines


def hover_lines(sim, view: Slice, pos, npc) -> list[tuple]:
    """The hover panel's text: the cell, what is stored there, and the senses there."""
    white, dim = (230, 230, 230), (150, 150, 160)
    if pos is None:
        return [("hover a tile to see what is there", dim),
                ("and what an NPC there would sense", dim)]
    lines = [(f"tile {pos}", white)]
    if sim.cfg.dims > 2:
        held = ", ".join(f"axis {d}={pos[d]}" for d in range(sim.cfg.dims) if d not in view.axes)
        lines.append((f"  hidden axes at the followed plane: {held}", dim))
        if view.project:
            lines.append(("  (projection: the map's colours are means over", dim))
            lines.append(("   the hidden axes; these numbers are this one cell)", dim))
    return lines + tile_lines(sim, pos) + [("", white)] + sense_lines(sim, pos, npc)


# ------------------------------------------------------------------ main
def parse(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", choices=WORLDS, default="plain")
    ap.add_argument("--load", default=None, help="a snapshot to watch instead")
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--pool", default=None, help=f"brain pool (zero-food, sandbox); default by dims: {POOLS}")
    ap.add_argument("--entry", type=int, default=0, help="which brain of the pool every founder runs")
    ap.add_argument("--scale", type=float, default=0.3, help="hunger scale (item Z's ladder)")
    ap.add_argument("--fraction", type=float, default=0.25, help="sandbox: plain wage as a share of the loop's")
    ap.add_argument("--sandbox-wage", type=float, default=None, help="sandbox: pay per task done (o5b's default)")
    ap.add_argument("--set", default=None, help="rules: for zero-food and sandbox, instead of the loop's (o5b_calibrate's "
                    "--set); for plain, on top of the default Config (e.g. walls=rooms)")
    ap.add_argument("--add", default=None, help="zero-food and sandbox: rules added on top of the world's own "
                    "(or --set's), e.g. sandbox_chime=true,sandbox_effort=0.5")
    ap.add_argument("--founders", type=int, default=None, help="founders (o5b_calibrate's default)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--speed", type=float, default=30, help="ticks per second at the start (30 = one tick a "
                    f"frame; the controls step through {', '.join(rate_label(r) for r in RATES)})")
    ap.add_argument("--frames", type=int, default=0, help="quit after N frames (0 = run until closed)")
    ap.add_argument("--select", type=int, default=None, help="NPC id selected at the start")
    ap.add_argument("--shot", default=None, help="save the last frame to this PNG")
    ap.add_argument("--hover", default=None, help="pin the hover to this screen cell of the map, 'x,y' "
                    "(after --pan; for --shot; the mouse is ignored then)")
    ap.add_argument("--pan", default=None, help="start panned: the map's content moved 'dx,dy' cells right and "
                    "down (as a right-drag would; for --shot)")
    return ap.parse_args(argv)


def main(argv=None) -> tuple:
    a = parse(argv)
    sim = build(a)
    cfg = sim.cfg
    if cfg.dims < 2:
        sys.exit("The viewer draws worlds of 2 or more dimensions. Use run_headless.py for 1D.")
    if not RATES[0] <= a.speed <= RATES[-1]:
        sys.exit(f"--speed must be {rate_label(RATES[0])} to {RATES[-1]} ticks per second, got {a.speed:g}")
    cell = max(VIEW // cfg.size, 4)
    rec = Recorder(sim)
    rec.after_tick()
    view = Slice(cfg.dims, cfg.size)
    selected = a.select if a.select is not None else (sim.npcs[0].id if cfg.dims > 2 and sim.npcs else None)
    pinned = None
    if a.hover:
        try:
            hx, hy = (int(v) for v in a.hover.split(","))
        except ValueError:
            sys.exit(f"--hover must be 'x,y' (two whole numbers), got {a.hover!r}")
        pinned = (hx * cell + cell // 2, hy * cell + cell // 2)
    if a.pan:
        try:
            dx, dy = (int(v) for v in a.pan.split(","))
        except ValueError:
            sys.exit(f"--pan must be 'dx,dy' (two whole numbers), got {a.pan!r}")
        view.pan_by(dx, dy)

    pygame.init()
    try:
        screen = pygame.display.set_mode((cfg.size * cell + PANEL + HOVER, max(cfg.size * cell, 560)))
        pygame.display.set_caption(f"Tesseract Folk - {a.load or a.world} ({cfg.dims}D)")
        font = pygame.font.Font(None, 20)
        small = pygame.font.Font(None, 17)
        clock = pygame.time.Clock()
        tc, frames, secrets, legend = TimeControl(a.speed), 0, False, True
        drag = Drag()
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if event.pos[0] < cfg.size * cell:
                        selected = pick(sim, view, cell, event.pos)
                    else:
                        panel_click(tc, view, panel_x(cfg, cell), screen.get_height(), event.pos)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and event.pos[0] < cfg.size * cell:
                    drag.begin(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    if event.buttons[2]:
                        drag.move(view, event.pos, cell)
                    else:
                        drag.end()      # the button-up was lost (e.g. focus left mid-drag)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
                    drag.end()
                elif event.type == pygame.MOUSEWHEEL and event.y > 0:
                    tc.faster()
                elif event.type == pygame.MOUSEWHEEL and event.y < 0:     # y == 0: a sideways scroll
                    tc.slower()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = selected is not None
                        selected = None
                    elif event.key == pygame.K_SPACE:
                        tc.apply(("pause",))
                    elif event.key == pygame.K_PERIOD:
                        tc.step_pending = tc.paused
                    elif event.key == pygame.K_a:
                        sim.clock.player_active = not sim.clock.player_active
                    elif event.key == pygame.K_f:
                        sim.fast_forward(500)
                        rec.after_tick(flash=False)
                    elif event.key == pygame.K_s:
                        secrets = not secrets
                    elif event.key == pygame.K_l:
                        legend = not legend
                    elif event.key in (pygame.K_c, pygame.K_HOME):
                        view.recenter()
                    elif event.key == pygame.K_TAB:
                        view.next_pair()
                    elif event.key == pygame.K_p and cfg.dims > 2:
                        view.project = not view.project
                    elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_UP):
                        tc.faster()
                    elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_DOWN):
                        tc.slower()
            for _ in range(tc.due()):
                sim.step()
                rec.after_tick()
            tc.measure(time.perf_counter())
            if selected is not None:
                followed = next((n for n in sim.npcs if n.id == selected), None)
                if followed is None:
                    selected = None                     # it died: the view stays where it was
                else:
                    view.fixed = [int(v) for v in followed.pos]
            mouse = pinned if pinned is not None else pygame.mouse.get_pos()
            draw(screen, font, sim, rec, view, cell, selected, tc, secrets,
                 hover_cell(sim, view, cell, mouse), small, legend)
            pygame.display.flip()
            clock.tick(FPS)
            frames += 1
            if a.frames and frames >= a.frames:
                running = False
    finally:
        if a.shot and pygame.display.get_surface() is not None:
            Path(a.shot).parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(pygame.display.get_surface(), a.shot)
        pygame.quit()
    return sim, rec


if __name__ == "__main__":
    main()

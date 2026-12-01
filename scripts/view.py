"""Watch a world live with Pygame (relay item V1, 5zorro 2026-11-29/30).

Worlds (--world):
    zero-food  item Z's zero-food race loop world (z_calibrate.world) at hunger --scale
    sandbox    O5's world: the same with sandbox duties (o5b_calibrate.world), plain wage
               cut to --fraction of the loop's, each task done paying --sandbox-wage
    plain      the default Config (no posts), random brains: the default, and the only one a fresh
               clone can show (brain pools live in snapshots/, which git ignores). It uses only
               --dims and --seed; the world options below are for zero-food and sandbox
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
    SPACE   pause / resume
    .       one tick while paused
    + / -   more / fewer ticks per frame
    A       toggle player AFK (aging pauses while AFK)
    F       turn the clock: fast-forward 500 ticks with aging on
    S       reveal / hide the deity's secrets (gold rings)
    TAB     4D: next pair of axes to show (the other two stay at the followed NPC's)
    P       4D: projection (everyone, squashed onto the shown axes; the default) or slice (the
            followed NPC's plane, as 4D Miner shows it, plus faint dots one step off it; ~1 NPC
            in 30 is on the plane)
    ESC     drop the selection, or quit if nothing is selected

Drawn (the legend is in the panel): food as red/green/blue (types 0/1/2), poop as brown, stink as
a haze; shrines as white crosses; posts as white squares (filled while on shift); the sandbox area
as a tint, its two stations as diamonds, an open task as an orange diamond with a bar for its time
left; compost holes as dark rings. NPC colours by state, first match wins:
    red      collapsed within the last COLLAPSE_SHOW ticks
    magenta  its last chosen action was `sandbox`: tried, not done (the sim refuses it off the
             task's station or with no task open; a refusal can't be seen from here)
    amber    holds a post whose shift is on (it may be away from the post). Posts are handed
             out to adults (Config.adult_age, 300 ticks, one day by default)
    green to blue  foraging, by health (blue = hurt)
A grey rim marks an elder. In 4D projection, NPCs off the followed NPC's plane are smaller, and a
number counts NPCs drawn on the same cell. The panel names the net in charge (forager or worker).
"""
from __future__ import annotations

import argparse
import itertools
import sys
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from sim import Config, Simulation, sandbox, work  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.snapshot import load_snapshot  # noqa: E402

VIEW = 720            # pixels for the map's side
PANEL = 330           # pixels for the side panel
HISTORY = 8           # last actions kept per NPC
COLLAPSE_SHOW = 40    # ticks an NPC stays red after a collapse
WORLDS = ("zero-food", "sandbox", "plain")
POOLS = {2: "snapshots/z3-best-2d", 4: "snapshots/z5-best-4d"}   # default --pool by dims

COLOURS = {"collapsed": (235, 60, 60), "tried sandbox": (230, 80, 230), "on shift": (255, 180, 40),
           "foraging": (60, 220, 255)}


# ------------------------------------------------------------------ worlds
def build(a) -> Simulation:
    """The world to watch, from the command line (see the module docstring)."""
    if a.load:
        return load_snapshot(a.load)
    if a.world == "plain":
        return Simulation(Config(seed=a.seed, dims=a.dims))
    import o5b_calibrate
    import z_calibrate
    from m3_ladder import ROOT
    from o2_race import clonal_world
    d = o5b_calibrate.parser().parse_args([])       # the measured worlds' defaults, from their own script
    d.set = a.set if a.set is not None else d.set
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
        return "foraging"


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


def net_in_charge(sim: Simulation, npc) -> str:
    """Which net picks this NPC's next action (Config.worker_net)."""
    return "worker" if sim.cfg.worker_net and on_shift(sim, npc) else "forager"


# ------------------------------------------------------------------ the slice
class Slice:
    """Which two axes are on screen (x, y) and where the others are held (4D: at the
    followed NPC's cell). In 2D it is the whole world."""

    def __init__(self, dims: int, size: int):
        if dims < 2:
            raise ValueError("the viewer draws worlds of 2 or more dimensions")
        self.pairs = list(itertools.combinations(range(dims), 2))   # each pair ascending
        self.k = 0
        self.size = size
        self.fixed = [0] * dims
        self.project = dims > 2     # projection: draw everything; off-plane NPCs smaller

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
        return int(pos[self.axes[0]]), int(pos[self.axes[1]])


# ------------------------------------------------------------------ drawing
def draw_ground(screen, sim, view: Slice, cell: int) -> None:
    cfg, w = sim.cfg, sim.world
    rgb = np.zeros((cfg.size, cfg.size, 3))
    for t in range(min(3, cfg.n_food_types)):
        rgb[..., t] = view.flat(w.food[t]) / cfg.food_capacity
    poop = np.clip(view.flat(w.poop) / max(cfg.food_capacity, 1e-9), 0, 1)[..., None]
    rgb = rgb * (1 - 0.7 * poop) + np.array([0.55, 0.35, 0.1]) * 0.7 * poop
    stink = np.clip(view.flat(w.stink) / (2 * cfg.stink_threshold), 0, 1)[..., None]
    rgb = rgb * (1 - 0.4 * stink) + np.array([0.45, 0.3, 0.1]) * 0.4 * stink
    img = (np.clip(rgb, 0, 1) * 200 + 12).astype(np.uint8)
    surf = pygame.surfarray.make_surface(img)
    screen.blit(pygame.transform.scale(surf, (cfg.size * cell, cfg.size * cell)), (0, 0))


def centre(view: Slice, pos, cell: int) -> tuple[int, int]:
    x, y = view.plane(pos)
    return x * cell + cell // 2, y * cell + cell // 2


def draw_shrines(screen, sim, view: Slice, cell: int) -> None:
    for s in sim.world.shrines:
        if view.shown(s):
            cx, cy = centre(view, s, cell)
            r = cell // 3
            pygame.draw.line(screen, (255, 255, 255), (cx - r, cy), (cx + r, cy), 2)
            pygame.draw.line(screen, (255, 255, 255), (cx, cy - r), (cx, cy + r), 2)


def draw_work(screen, font, sim, view: Slice, cell: int) -> None:
    cfg = sim.cfg
    for k, (post, _start) in enumerate(sim.posts):
        on = shift_on(sim, k)
        if cfg.sandbox:
            held = post if view.project else view.fixed    # projection: the area at the post's own plane
            grid = np.stack(np.meshgrid(*[np.arange(cfg.size) if d in view.axes else np.array([held[d]])
                                          for d in range(cfg.dims)], indexing="ij"), axis=-1).reshape(-1, cfg.dims)
            tint = pygame.Surface((cell, cell), pygame.SRCALPHA)
            tint.fill((255, 230, 120, 45))
            for c in grid[sandbox.in_area(cfg, grid, post)]:
                x, y = view.plane(c)
                screen.blit(tint, (x * cell, y * cell))
        if view.shown(post):
            x, y = view.plane(post)
            pygame.draw.rect(screen, (255, 255, 255), (x * cell + 2, y * cell + 2, cell - 4, cell - 4), 0 if on else 2)
            screen.blit(font.render(f"P{k}", True, (255, 255, 255)), (x * cell + cell, y * cell - 4))
        if not cfg.sandbox:
            continue
        task = sim.tasks[k]
        for s in range(sandbox.N_STATIONS):
            st = sandbox.station_cell(cfg, post, s)
            if not view.shown(st):
                continue
            cx, cy = centre(view, st, cell)
            r = cell // 2 - 1
            pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            open_here = task[sandbox.STATION] == s
            pygame.draw.polygon(screen, (255, 140, 0) if open_here else (200, 200, 120), pts, 0 if open_here else 1)
            if open_here:
                left = 1 - (sim.tick - task[sandbox.OPENED]) / cfg.sandbox_task_ticks
                pygame.draw.rect(screen, (255, 140, 0), (cx - r, cy + r + 2, int(2 * r * max(left, 0)), 3))


def draw_holes(screen, sim, view: Slice, cell: int) -> None:
    for c in sim.holes:
        if view.shown(c):
            pygame.draw.circle(screen, (20, 14, 8), centre(view, c, cell), cell // 3, 2)


def draw_secrets(screen, sim, view: Slice, cell: int) -> None:
    for secret in sim.deity.secrets.values():
        if view.shown(secret.pos):
            pygame.draw.circle(screen, (255, 215, 0), centre(view, secret.pos, cell), cell // 3, 1)


def colour(rec: Recorder, npc, state: str) -> tuple:
    if state != "foraging":
        return COLOURS[state]
    h = max(0.0, min(1.0, npc.health))
    return 40, int(120 + 120 * h), int(255 - 120 * h)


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
        pygame.draw.circle(screen, colour(rec, n, state), c, radius)
        if n.age >= cfg.old_age:
            pygame.draw.circle(screen, (150, 150, 150), c, radius, 2)
        if n.id == selected:
            pygame.draw.circle(screen, (255, 255, 255), c, cell // 2 + 2, 2)
    for (x, y), count in stacked.items():
        if count > 1:
            screen.blit(font.render(str(count), True, (255, 255, 255)), (x * cell + 2, y * cell + 1))


def panel_lines(sim, rec: Recorder, view: Slice, selected, paused: bool, speed: int, npcs, states) -> list[tuple]:
    """The panel's text, as (text, colour) rows."""
    cfg = sim.cfg
    white, dim = (230, 230, 230), (150, 150, 160)
    afk = "" if sim.clock.player_active else "   AFK (aging paused)"
    lines = [(f"tick {sim.tick}   pop {len(npcs)}   {'PAUSED' if paused else f'x{speed}'}{afk}", white)]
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
    lines.append(("  (foraging: green = healthy, blue = hurt)", dim))
    lines.append((f"collapses since tick {sim.tick - sim.tick % sim.stats.log_every}: "
                  f"{sim.stats.window.get('collapses', 0)}", dim))
    for k, (_post, start) in enumerate(sim.posts):
        phase = (sim.tick - start) % cfg.day_length
        when = f"on, {cfg.shift_length - phase} left" if shift_on(sim, k) else f"off, starts in {cfg.day_length - phase}"
        task = ""
        if cfg.sandbox:
            t = sim.tasks[k]
            task = f"; task at station {t[sandbox.STATION]}" if t[sandbox.STATION] >= 0 else "; no task"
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
        (f"collapses {npc.collapses}   kids {npc.offspring}   potty {npc.potty}", white),
        (f"pos {tuple(int(v) for v in npc.pos)}", dim),
        ("last actions (newest last):", dim),
    ]
    acts = rec.last(npc.id)
    for i in range(0, len(acts), 4):
        lines.append(("  " + " ".join(acts[i:i + 4]), white))
    return lines


def draw(screen, font, sim, rec, view, cell, selected, paused, speed, secrets) -> None:
    npcs = sim.npcs                                # one read per frame (each read builds views)
    states = [rec.state(n) for n in npcs]
    screen.fill((10, 10, 14))
    draw_ground(screen, sim, view, cell)
    draw_shrines(screen, sim, view, cell)
    draw_work(screen, font, sim, view, cell)
    draw_holes(screen, sim, view, cell)
    if secrets:
        draw_secrets(screen, sim, view, cell)
    draw_npcs(screen, font, sim, rec, view, cell, selected, npcs, states)
    x = sim.cfg.size * cell + 10
    for i, (text, c) in enumerate(panel_lines(sim, rec, view, selected, paused, speed, npcs, states)):
        screen.blit(font.render(text, True, c), (x, 8 + 18 * i))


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
    ap.add_argument("--set", default=None, help="rules instead of the zero-food loop's (o5b_calibrate's --set)")
    ap.add_argument("--founders", type=int, default=None, help="founders (o5b_calibrate's default)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--speed", type=int, default=1, help="ticks per frame at the start")
    ap.add_argument("--frames", type=int, default=0, help="quit after N frames (0 = run until closed)")
    ap.add_argument("--select", type=int, default=None, help="NPC id selected at the start")
    ap.add_argument("--shot", default=None, help="save the last frame to this PNG")
    return ap.parse_args(argv)


def main(argv=None) -> tuple:
    a = parse(argv)
    sim = build(a)
    cfg = sim.cfg
    if cfg.dims < 2:
        sys.exit("The viewer draws worlds of 2 or more dimensions. Use run_headless.py for 1D.")
    cell = max(VIEW // cfg.size, 4)
    rec = Recorder(sim)
    rec.after_tick()
    view = Slice(cfg.dims, cfg.size)
    selected = a.select if a.select is not None else (sim.npcs[0].id if cfg.dims > 2 and sim.npcs else None)

    pygame.init()
    try:
        screen = pygame.display.set_mode((cfg.size * cell + PANEL, max(cfg.size * cell, 560)))
        pygame.display.set_caption(f"Tesseract Folk - {a.load or a.world} ({cfg.dims}D)")
        font = pygame.font.Font(None, 20)
        clock = pygame.time.Clock()
        paused, speed, frames, step_once, secrets = False, a.speed, 0, False, False
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if event.pos[0] < cfg.size * cell:
                        selected = pick(sim, view, cell, event.pos)
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = selected is not None
                        selected = None
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_PERIOD:
                        step_once = True
                    elif event.key == pygame.K_a:
                        sim.clock.player_active = not sim.clock.player_active
                    elif event.key == pygame.K_f:
                        sim.fast_forward(500)
                        rec.after_tick(flash=False)
                    elif event.key == pygame.K_s:
                        secrets = not secrets
                    elif event.key == pygame.K_TAB:
                        view.next_pair()
                    elif event.key == pygame.K_p and cfg.dims > 2:
                        view.project = not view.project
                    elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                        speed = min(64, speed * 2)
                    elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                        speed = max(1, speed // 2)
            if not paused or step_once:
                for _ in range(1 if paused else speed):
                    sim.step()
                    rec.after_tick()
                step_once = False
            if selected is not None:
                followed = next((n for n in sim.npcs if n.id == selected), None)
                if followed is None:
                    selected = None                     # it died: the view stays where it was
                else:
                    view.fixed = [int(v) for v in followed.pos]
            draw(screen, font, sim, rec, view, cell, selected, paused, speed, secrets)
            pygame.display.flip()
            clock.tick(30)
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

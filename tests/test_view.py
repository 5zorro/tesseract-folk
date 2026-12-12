"""The live viewer (scripts/view.py, relay item V1) and the race helper it shares
(o2_race.clonal_world): it builds the measured worlds, runs headless, and only reads."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("pygame")

import o5b_calibrate  # noqa: E402
import view  # noqa: E402
import z_calibrate  # noqa: E402
from o2_race import clonal_world  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.snapshot import save_snapshot  # noqa: E402


@pytest.fixture(autouse=True)
def headless(monkeypatch):
    """No window: pygame's dummy video driver, for these tests only."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")


def pool(tmp_path, dims: int) -> Path:
    """A tiny brain pool: a fresh world's random brains."""
    path = tmp_path / f"pool-{dims}d"
    save_snapshot(Simulation(Config(seed=3, dims=dims, size=8, initial_npcs=4)), path)
    return path


def test_clonal_world_every_founder_runs_the_brain(tmp_path):
    d = o5b_calibrate.parser().parse_args([])
    d.wage = d.base_wage
    rules = z_calibrate.world(2, d, 0.3)
    brain = load_brain_pool(pool(tmp_path, 2))[0]["brain"]
    sim = clonal_world(rules, 5, 6, brain)
    assert len(sim.npcs) == 6 and sim.cfg.collapse_age_penalty == 0
    first = sim.npcs[0].brain
    assert all(np.array_equal(n.brain.w1, first.w1) for n in sim.npcs)


@pytest.mark.parametrize("world,dims", [("zero-food", 2), ("sandbox", 2), ("sandbox", 4), ("plain", 2)])
def test_viewer_runs_headless(tmp_path, world, dims):
    shot = tmp_path / "frame.png"
    sim, rec = view.main(["--world", world, "--dims", str(dims), "--pool", str(pool(tmp_path, dims)),
                          "--founders", "6", "--frames", "3", "--speed", "120", "--shot", str(shot)])
    assert shot.stat().st_size > 0
    assert sim.tick == 12
    for n in sim.npcs:
        acts = rec.last(n.id)
        assert acts and all(a in sim.actions for a in acts)
        assert rec.state(n) in view.COLOURS


def test_recorder_only_reads(tmp_path):
    """A world watched by the recorder ends exactly where an unwatched one does."""
    a = view.parse(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    watched, plain = view.build(a), view.build(a)
    view.Recorder(watched)
    for _ in range(40):
        watched.step()
        plain.step()
    pos = lambda s: sorted((n.id, tuple(n.pos), round(n.health, 12)) for n in s.npcs)  # noqa: E731
    assert pos(watched) == pos(plain)


def test_slice_wraps_and_projects():
    s = view.Slice(4, 10)
    s.fixed = [0, 0, 9, 0]
    assert s.axes == (0, 1) and s.project
    assert s.offset((3, 4, 0, 1)) == 2          # axis 2: 0 vs 9 wraps to 1; axis 3: 1
    field = np.arange(10 ** 4, dtype=float).reshape((10,) * 4)
    assert np.allclose(s.flat(field), field.mean(axis=(2, 3)))
    s.project = False
    assert np.array_equal(s.flat(field), field[:, :, 9, 0])
    assert not s.shown((3, 4, 0, 1)) and s.shown((3, 4, 9, 0))
    with pytest.raises(ValueError):
        view.Slice(1, 10)


def test_shift_helper_matches_the_rule(tmp_path):
    a = view.parse(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    sim = view.build(a)
    cfg = sim.cfg
    for tick in range(0, 2 * cfg.day_length, 7):
        sim.tick = tick
        for k, (_cell, start) in enumerate(sim.posts):
            assert view.shift_on(sim, k) == ((tick - start) % cfg.day_length < cfg.shift_length)


def test_pick_finds_the_clicked_npc(tmp_path):
    a = view.parse(["--world", "zero-food", "--pool", str(pool(tmp_path, 2)), "--founders", "6"])
    sim = view.build(a)
    s, cell = view.Slice(2, sim.cfg.size), 10
    n = sim.npcs[2]
    x, y = s.plane(n.pos)
    picked = view.pick(sim, s, cell, (x * cell + 5, y * cell + 5))
    assert picked is not None and tuple(next(m for m in sim.npcs if m.id == picked).pos) == tuple(n.pos)


def test_a_pool_from_other_dims_is_refused(tmp_path):
    a = view.parse(["--world", "zero-food", "--dims", "4", "--pool", str(pool(tmp_path, 2)), "--founders", "4"])
    with pytest.raises(SystemExit, match="don.t fit a 4D zero-food world"):
        view.build(a)


# ---------------------------------------------------------------- hover (item V2)
EVERY_SENSE = dict(size=8, initial_npcs=6, food_scent=True, craving_sense=True, mate_sense=True, reaction_queue=2,
                   memory_slots=2, n_posts=1, workers_per_post=0, wage_rule="pack", sandbox=True,
                   sandbox_task_ticks=4, outhouses=True, compost_holes=True, creature_counts="2+2", hunting=True)


@pytest.mark.parametrize("dims", [2, 4])
def test_every_sense_group_has_a_source(dims):
    sim = Simulation(Config(dims=dims, **EVERY_SENSE))
    missing = set(sim.sense_layout()) - set(view.SENSE_SOURCES)
    assert not missing, f"add these sense groups to view.SENSE_SOURCES: {missing}"
    assert set(kind for kind, _ in view.SENSE_SOURCES.values()) <= set(view.SOURCE_COLOURS)


@pytest.mark.parametrize("dims", [2, 4])
def test_hover_shows_the_tile_and_the_sims_own_senses(dims):
    sim = Simulation(Config(dims=dims, **EVERY_SENSE))
    sim.run(30)
    s = view.Slice(dims, sim.cfg.size)
    s.fixed = list(sim.npcs[0].pos)
    cell = 10
    pos = view.hover_cell(sim, s, cell, (3 * cell + 4, 5 * cell + 4))
    assert pos[s.axes[0]] == 3 and pos[s.axes[1]] == 5
    assert all(pos[d] == s.fixed[d] for d in range(dims) if d not in s.axes)   # hidden axes: the followed plane
    assert view.hover_cell(sim, s, cell, (sim.cfg.size * cell + 1, 0)) is None
    npc = view.lender(sim.npcs, None)
    text = [t for t, _ in view.hover_lines(sim, s, pos, npc)]
    assert any(f"soil {sim.world.soil[pos]:.3f}" in t for t in text)
    assert any(f"stink {sim.world.stink[pos]:.3f}" in t for t in text)
    vec = sim.sense_at(npc, pos)
    stink = sim.sense_layout()["stink_here"]
    assert any(t.startswith(f"  stink_here [tile] {vec[stink][0]:+.2f}") for t in text)
    assert sum(t.startswith("  ") and "[" in t for t in text) == len(sim.sense_layout())
    queue = vec[sim.sense_layout()["queue"]].reshape(-1, len(sim.actions)).argmax(axis=1)
    assert any(t == "  queue [npc] " + " ".join(sim.actions[int(k)] for k in queue) for t in text)
    post = tuple(int(c) for c in sim.posts[0][0])
    assert "post 0" in view.tile_lines(sim, post)[-1][0]


@pytest.mark.parametrize("dims", [2, 4])
def test_viewer_runs_with_a_pinned_hover(tmp_path, dims):
    shot = tmp_path / "hover.png"
    view.main(["--world", "sandbox", "--dims", str(dims), "--pool", str(pool(tmp_path, dims)), "--founders", "6",
               "--frames", "2", "--hover", "2,3", "--shot", str(shot)])
    assert shot.stat().st_size > 0
    with pytest.raises(SystemExit, match="--hover"):
        view.main(["--world", "plain", "--frames", "1", "--hover", "two"])


def test_hover_only_reads():
    """sense_at moves an NPC for a moment and puts it back: a world hovered every tick ends
    exactly where an unhovered one does."""
    cfg = Config(dims=2, seed=4, secret_interval=10, **EVERY_SENSE)
    hovered, plain = Simulation(cfg), Simulation(cfg)
    s = view.Slice(2, cfg.size)
    for t in range(60):
        pos = (t % cfg.size, (3 * t) % cfg.size)
        for n in hovered.npcs[:3]:
            view.hover_lines(hovered, s, pos, n)
        hovered.step()
        plain.step()
    state = lambda sim: sorted((n.id, tuple(n.pos), n.health, n.known_secret) for n in sim.npcs)  # noqa: E731
    assert state(hovered) == state(plain)
    assert np.array_equal(hovered.world.food, plain.world.food)


def test_walls_are_drawn_and_named(tmp_path):
    shot = tmp_path / "walls.png"
    sim, _rec = view.main(["--world", "plain", "--set", "walls=rooms", "--frames", "2", "--hover", "0,3",
                           "--shot", str(shot)])
    assert sim.world.wall is not None and shot.stat().st_size > 0
    assert "wall" in view.tile_lines(sim, (0, 3))[-1][0]
    assert "wall" not in view.tile_lines(sim, (2, 3))[-1][0]


def test_creatures_are_drawn_named_and_hoverable(tmp_path):
    """docs/plan-hunting.md HU1: a diamond per creature in its kind's colour, a legend row per
    kind saying its script, and the hover lines read each creature's own body and health."""
    shot = tmp_path / "creatures.png"
    sim, _rec = view.main(["--world", "plain", "--set", "creature_counts=3+2", "--frames", "3",
                           "--shot", str(shot)])
    assert len(sim.creatures) == 5 and shot.stat().st_size > 0
    labels = " | ".join(lab for _h, items in view.legend_sections(sim) for _s, lab in items)
    assert "creature A: step / 3 ticks" in labels and "creature B: step / 1 tick, flees" in labels
    c = sim.creatures[0]
    assert f"creature {c.id} (kind A) body {c.body:.3f}" in view.tile_lines(sim, c.cell)[-1][0]
    plain, _ = view.main(["--world", "plain", "--frames", "1"])
    assert "creature" not in " | ".join(lab for _h, items in view.legend_sections(plain) for _s, lab in items)


def test_time_runs_at_the_asked_rate_and_steps_through_the_rates():
    """Slower than one tick a frame works (the old floor), and the budget counts frames."""
    tc = view.TimeControl(2)
    assert sum(tc.due() for _ in range(view.FPS * 3)) == 6          # 2 ticks/s for 3 seconds of frames
    tc.rate = 120
    assert [tc.due() for _ in range(3)] == [4, 4, 4]
    tc = view.TimeControl(30)
    for _ in range(20):
        tc.slower()
    assert tc.rate == view.RATES[0] == 0.5
    for _ in range(20):
        tc.faster()
    assert tc.rate == view.RATES[-1]
    tc = view.TimeControl(7)                                         # off the ladder (--speed 7)
    tc.slower()
    assert tc.rate == 5
    with pytest.raises(ValueError):
        view.TimeControl(0)


def test_pause_and_step():
    tc = view.TimeControl(60)
    tc.apply(("pause",))
    assert [tc.due() for _ in range(5)] == [0] * 5
    tc.apply(("step",))
    assert tc.due() == 1 and tc.due() == 0 and tc.paused
    tc.step_pending = True
    tc.apply(("pause",))                                             # resumed: "." does nothing extra
    assert tc.due() == 2


def test_time_controls_are_clickable_and_inside_the_panel():
    x, height = 730, 720
    widgets = view.time_widgets(x, height)
    for rect, _action, _label in widgets:
        assert x <= rect.left and rect.right <= x - 10 + view.PANEL and rect.bottom <= height
        assert rect.top >= height - view.TIME_H
    tc = view.TimeControl(30)
    bar = {action[1]: rect for rect, action, _ in widgets if action[0] == "rate"}
    assert set(bar) == set(view.RATES)
    assert view.time_click(tc, widgets, bar[2].center) and tc.rate == 2
    buttons = {action[0]: rect for rect, action, _ in widgets if action[0] != "rate"}
    view.time_click(tc, widgets, buttons["faster"].center)
    assert tc.rate == 5
    view.time_click(tc, widgets, buttons["pause"].center)
    assert tc.paused
    assert not view.time_click(tc, widgets, (x + 5, 10))            # the text area is not a control


def test_measured_rate_comes_from_wall_time():
    tc = view.TimeControl(30)
    tc.measure(0.0)
    for _ in range(30):
        tc.due()
    tc.measure(0.5)
    assert tc.measured is None                                       # under a second: not yet
    tc.measure(2.0)
    assert tc.measured == 15.0                                       # 30 ticks in 2 s: a slow machine
    assert "measured 15.0" in view.time_lines(tc)[1][0]


def test_bad_speed_is_refused():
    for bad in ("0", "1e6"):
        with pytest.raises(SystemExit, match="--speed"):
            view.main(["--world", "plain", "--frames", "1", "--speed", bad])


def test_every_npc_state_is_in_the_legend():
    assert set(view.STATE_LEGEND) == set(view.COLOURS)


def test_legend_names_only_what_the_world_has_and_draws(tmp_path):
    """The legend's swatches come from the map's own drawing code (ground_rgb, mark_*), and
    it lists only what this world can show."""
    labels = lambda sim: " | ".join(lab for _h, items in view.legend_sections(sim) for _s, lab in items)  # noqa: E731
    plain = Simulation(Config(dims=2, seed=1))
    assert "food type 0" in labels(plain) and "station" not in labels(plain) and "post" not in labels(plain)
    assert "wall" not in labels(plain)
    walled = Simulation(Config(dims=2, seed=1, walls="rooms"))
    assert "wall" in labels(walled) and "outhouse" not in labels(walled)
    assert "outhouse" in labels(Simulation(Config(dims=2, seed=1, n_posts=2, outhouses=True)))
    sim, _rec = view.main(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--founders", "6", "--frames", "1"])
    for word in ("station", "task open", "post, shift on", "tried sandbox", "on shift", "sandbox area"):
        assert word in labels(sim)
    four = Simulation(Config(dims=4, size=8, seed=1))
    assert "off the followed plane" in labels(four)
    import pygame
    pygame.init()
    screen = pygame.Surface((400, 720))
    sections = view.legend_sections(sim)
    view.draw_legend(screen, pygame.font.Font(None, 17), sections, 0, 720 - view.legend_height(sections), 400)
    pygame.quit()


def test_ground_colours_match_the_legend():
    red, green, blue = (view.ground_rgb([np.array(float(i == t)) for i in range(3)], np.array(0.0), np.array(0.0))
                        for t in range(3))
    assert red.argmax() == 0 and green.argmax() == 1 and blue.argmax() == 2
    empty = view.ground_rgb([np.array(0.0)] * 3, np.array(0.0), np.array(0.0))
    assert tuple(empty) == (12, 12, 12)


# ------------------------------------------------------------------ pan (item V3)
PANS = [(0, 0), (1, 0), (0, 3), (5, 7), (-2, -9), (13, 1)]


@pytest.mark.parametrize("dims", [2, 4])
def test_pan_is_only_a_display_shift(dims):
    """Under every pan, the hover finds the very cell drawn at that spot, and the ground
    drawn there has that cell's own colour (the unpanned view's)."""
    import pygame
    pygame.init()
    sim = Simulation(Config(dims=dims, seed=2, size=12, walls="border"))   # small: the mapping, not the world
    sim.run(20)
    size, cell = sim.cfg.size, 6
    s = view.Slice(dims, size)
    s.fixed = [int(v) for v in sim.npcs[0].pos]
    s.project = False

    def ground():
        surf = pygame.Surface((size * cell, size * cell))
        view.draw_ground(surf, sim, s, cell)
        return pygame.surfarray.array3d(surf)

    plain = ground()
    grid = [(x, y) for x in range(size) for y in range(size)]
    for pan in PANS:
        s.recenter()
        s.pan_by(*pan)
        img = ground()
        for wx, wy in grid:
            pos = list(s.fixed)
            pos[s.axes[0]], pos[s.axes[1]] = wx, wy
            sx, sy = s.plane(pos)
            assert view.hover_cell(sim, s, cell, (sx * cell + cell // 2, sy * cell + cell // 2)) == tuple(pos)
            assert (img[sx * cell + 1, sy * cell + 1] == plain[wx * cell + 1, wy * cell + 1]).all()
        assert s.plane(s.fixed) == ((s.fixed[s.axes[0]] + pan[0]) % size, (s.fixed[s.axes[1]] + pan[1]) % size)
    s.recenter()
    assert not any(s.pan) and (ground() == plain).all()
    s.next_pair()
    assert all(s.plane(p) == (p[s.axes[0]], p[s.axes[1]]) for p in [tuple(range(dims)), tuple([size - 1] * dims)])


def test_pan_is_kept_per_axis_through_tab():
    s = view.Slice(4, 10)
    s.pan_by(2, 3)                      # axes 0, 1
    s.next_pair()                       # axes 0, 2
    assert s.axes == (0, 2) and s.pan == [8, 7, 0, 0]
    s.pan_by(0, 4)
    assert s.pan == [8, 7, 6, 0]
    s.recenter()
    assert s.pan == [0, 0, 0, 0]


def test_pan_label_reads_the_shown_axes_the_short_way_round():
    s = view.Slice(4, 10)
    assert view.shown_pan(s) == (0, 0) and "none" in view.pan_label(s)
    s.pan_by(-1, 3)
    assert view.shown_pan(s) == (-1, 3) and "-1,+3" in view.pan_label(s)
    s.next_pair()                       # axes 0, 2: axis 1's pan is hidden now
    assert view.shown_pan(s) == (-1, 0) and "other axes panned too" in view.pan_label(s)


def test_drag_pans_in_whole_cells_without_drift():
    s, cell, drag = view.Slice(2, 10), 8, view.Drag()
    drag.move(s, (50, 50), cell)        # no drag begun: nothing
    assert s.pan == [0, 0]
    drag.begin((100, 100))
    for x in range(100, 100 + 3 * cell + 1):     # 3 cells right, a pixel at a time
        drag.move(s, (x, 100 - (x - 100) // 2), cell)
    assert s.plane((0, 0)) == (3, (-round(3 * cell / 2 / cell)) % 10)
    drag.move(s, (100, 100), cell)      # back to the start: back to no pan
    assert s.pan == [0, 0]
    drag.end()
    drag.move(s, (300, 300), cell)
    assert s.pan == [0, 0]


def test_recenter_button_is_in_the_panel_above_the_time_block():
    x, height = 730, 720
    (rect, action, _label), = view.pan_widgets(x, height)
    assert action == ("recenter",) and x <= rect.left and rect.right <= x - 10 + view.PANEL
    assert height - view.TIME_H - view.PAN_H <= rect.top and rect.bottom <= height - view.TIME_H
    s, tc = view.Slice(2, 10), view.TimeControl(30)
    s.pan_by(4, 1)
    assert view.panel_click(tc, s, x, height, rect.center) and s.pan == [0, 0]
    buttons = {a[0]: r for r, a, _ in view.time_widgets(x, height) if a[0] != "rate"}
    assert view.panel_click(tc, s, x, height, buttons["faster"].center) and tc.rate == 60


@pytest.mark.parametrize("dims", [2, 4])
def test_viewer_runs_panned(tmp_path, dims):
    shot = tmp_path / "pan.png"
    sim, _rec = view.main(["--world", "plain", "--dims", str(dims), "--set", "walls=border", "--frames", "2",
                           "--pan", "4,-3", "--hover", "1,1", "--shot", str(shot)])
    assert shot.stat().st_size > 0
    with pytest.raises(SystemExit, match="--pan"):
        view.main(["--world", "plain", "--frames", "1", "--pan", "left"])


def test_nets_in_charge_count_every_npc():
    sim = Simulation(Config(dims=2, seed=1, n_posts=2, worker_net=True, adult_age=0))
    for _ in range(600):                     # until someone holds a post whose shift is on
        sim.step()
        if any(view.on_shift(sim, n) for n in sim.npcs):
            break
    assert any(view.on_shift(sim, n) for n in sim.npcs)
    counts = view.net_counts(sim, sim.npcs)
    assert set(counts) == set(view.NETS) and sum(counts.values()) == len(sim.npcs)
    assert counts["worker"] == sum(view.on_shift(sim, n) for n in sim.npcs)


def test_one_task_per_worker_shows_the_clicked_workers_own_tasks(headless):
    """sandbox_per_npc leaves the per-post records idle (gotchas.md): the stations and the panel read the
    clicked worker's own countdown, count-up and filler (view.worker_tasks), and the post line counts them."""
    cfg = Config(size=16, initial_npcs=4, min_population=0, seed=2, adult_age=0, n_posts=1, day_length=60,
                 shift_length=40, wage_rule="pack", sandbox=True, sandbox_width=3, sandbox_depth=3, sandbox_per_npc=True,
                 sandbox_filler=True, sandbox_countup=True)
    sim = Simulation(cfg)
    sim.run(2)
    npcs = sim.npcs
    w = view.worker_tasks(sim, npcs[0])
    assert w["countdown"] is not None and w["countup"] is not None and w["filler"] == (True, 0)
    assert w["countdown"][0] != w["countup"][0]                # they start at opposite corners
    rec = view.Recorder(sim)
    lines = [t for t, _ in view.panel_lines(sim, rec, view.Slice(2, cfg.size), npcs[0].id, npcs,
                                            [rec.state(n) for n in npcs])]
    assert "post 0: shift on" in lines[[i for i, t in enumerate(lines) if t.startswith("post 0")][0]]
    holders = sum(n.post == 0 for n in npcs)                  # each holder's own countdown opened on its first tick
    assert holders >= 1 and any(t.endswith(f"{holders} workers' tasks open") for t in lines)
    assert any(t.startswith("count-up: station") for t in lines) and "filler: ready" in lines
    labels = " | ".join(lab for _h, items in view.legend_sections(sim) for _s, lab in items)
    assert "count-up open" in labels and "filler, a press pays" in labels
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((900, 700))
    font = pygame.font.Font(None, 17)
    for selected in (npcs[0].id, None):                       # drawn with and without a worker clicked
        view.draw(screen, font, sim, rec, view.Slice(2, cfg.size), 20, selected, view.TimeControl(2), False)
    pygame.quit()


def test_launcher_case_13_is_the_o5s_test_world(tmp_path):
    """view-2d.bat's case 13 (the sandbox world plus its EXTRA) must be scripts/o5s_test.py's measured world: the
    launcher holds a copy of the rules, so this guards it (precompact review 2026-12-08)."""
    import re
    import o5s_test
    bat = (Path(__file__).resolve().parent.parent / "view-2d.bat").read_text(encoding="utf-8")
    base = re.search(r'set "GYMBASE=([^"]*)"', bat).group(1)
    extra = re.search(r'if "%GYM%"=="three" set "EXTRA=([^"]*)"', bat).group(1).replace("%GYMBASE%", base)
    sim, _rec = view.main(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--scale", "0.3",
                           "--add", extra, "--frames", "1"])
    rules = o5s_test.world(0.3)
    measured = clonal_world(rules, 0, 4, load_brain_pool(pool(tmp_path, 2))[0]["brain"]).cfg   # as its races build it
    for key in rules:
        assert getattr(sim.cfg, key) == getattr(measured, key), key


def test_launcher_case_16_is_the_tl_world(tmp_path):
    """view-2d.bat's case 16 (the sandbox world plus its EXTRA) must be the TL world its pool was measured in
    (scripts/tl_world.py at x0.3, the 2D wage 1), as case 13's guard above."""
    import re
    import tl_world
    bat = (Path(__file__).resolve().parent.parent / "view-2d.bat").read_text(encoding="utf-8")
    base = re.search(r'set "GYMBASE=([^"]*)"', bat).group(1)
    extra = re.search(r'if "%GYM%"=="tl" \(set "POOL=tl-gym-2d-s2x16b" & set "EXTRA=([^"]*)"\)', bat).group(1)
    sim, _rec = view.main(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--scale", "0.3",
                           "--add", extra.replace("%GYMBASE%", base), "--frames", "1"])
    rules = tl_world.world(0.3, 2, 1.0, tl_world.TL_SET)
    measured = clonal_world(rules, 0, 4, load_brain_pool(pool(tmp_path, 2))[0]["brain"]).cfg
    for key in rules:
        assert getattr(sim.cfg, key) == getattr(measured, key), key


def test_launcher_case_17_is_the_easy_direction_world(tmp_path):
    """view-2d.bat's case 17 (the sandbox world plus its EXTRA) must be the direction gym's world its pool was trained
    in: task_gym's direction stage with the easy rules of runs/relay-G3/commands.txt "easy direction gym" (2D, x0.3,
    wage 1), all but the gym-only rules (task_gym.GYM_ONLY: no births), which the comment in view-2d.bat names."""
    import re
    import task_gym
    from sim.config import parse_overrides
    bat = (Path(__file__).resolve().parent.parent / "view-2d.bat").read_text(encoding="utf-8")
    extra = re.search(r'if "%GYM%"=="wander" \(set "POOL=dg-easy-gym-2d" & set "EXTRA=([^"]*)"\)', bat).group(1)
    sim, _rec = view.main(["--world", "sandbox", "--pool", str(pool(tmp_path, 2)), "--scale", "0.3",
                           "--add", extra, "--frames", "1"])
    easy = "sandbox_task_ticks=20,sandbox_effort=0,walk_to_shift=true,post_moves=false,post_far_pain=0"
    rules = task_gym.stage_rules(2, 0.3, 1.0, 1, parse_overrides(easy), "direction")
    measured = clonal_world(rules, 0, 4, load_brain_pool(pool(tmp_path, 2))[0]["brain"]).cfg
    for key in rules:
        if key not in task_gym.GYM_ONLY:
            assert getattr(sim.cfg, key) == getattr(measured, key), key

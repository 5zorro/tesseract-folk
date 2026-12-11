"""The prayer gym (relay item PR; scripts/pr_gym.py): only the prayer weights change, a claim counts as
guided only for an NPC that knew the secret, and the hand-built script prays, walks and worships. No
snapshots needed (they're local only)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pr_gym  # noqa: E402
from sim import Config, Simulation  # noqa: E402
from sim.deity import Secret  # noqa: E402
from sim.simulation import Batch  # noqa: E402


def quiet(**kw) -> Simulation:
    """One NPC, no new secrets (the interval is never reached after tick 0), no walls."""
    return Simulation(Config(**{"size": 8, "initial_npcs": 1, "secret_interval": 10**6, **kw}), log_every=10**9)


def test_vary_changes_only_the_prayer_weights():
    sim = quiet()
    rows, cols = pr_gym.prayer_parts(sim, moves=False)
    assert rows == [sim.actions.index("pray"), sim.actions.index("worship")]
    lay = sim.sense_layout()
    assert cols == list(range(lay["piety"].start, lay["shrine"].stop))      # piety, smite, secret, shrine
    base = sim.npcs[0].brain
    new = pr_gym.vary_weights(base, rows, cols, np.random.default_rng(1), rate=1.0, scale=0.5)
    on2 = np.zeros(base.w2.shape, bool)
    on2[rows, :] = True
    assert np.array_equal(new.w2[~on2], base.w2[~on2]) and (new.w2[on2] != base.w2[on2]).all()
    others = np.delete(np.arange(base.n_in), cols)
    assert np.array_equal(new.w1[:, others], base.w1[:, others]) and (new.w1[:, cols] != base.w1[:, cols]).all()
    assert np.array_equal(new.b1, base.b1)
    moves, _ = pr_gym.prayer_parts(sim, moves=True)
    assert set(moves) - set(rows) == {i for i, a in enumerate(sim.actions) if a.startswith("move")}
    w_rows, w_cols = pr_gym.prayer_parts(sim, moves=False, senses=pr_gym.WORSHIP_SENSES)   # --parts worship
    assert w_rows == rows
    assert w_cols == list(range(lay["piety"].start, lay["piety"].stop)) + list(range(lay["shrine"].start, lay["shrine"].stop))
    assert not set(w_cols) & set(range(lay["secret"].start, lay["secret"].stop))


def plant(sim, steps: int) -> tuple:
    """A secret `steps` cells along axis 0 from the NPC; returns its cell."""
    pos = tuple(sim.npcs[0].pos)
    for _ in range(steps):
        pos = sim.world.neighbor(pos, 0, 1)
    sim.deity.secrets[0] = Secret(0, pos, 0, 0.5, 0, 10**6)
    sim.deity.next_id = 1
    return pos


def walk(sim, watch, ticks: int = 40) -> None:
    batch = Batch([sim])
    for _ in range(ticks):
        watch.pre(None)
        batch.step()
        watch.post()
        if not sim.deity.secrets:
            break


def test_a_knower_walking_onto_its_secret_is_a_guided_claim():
    sim = quiet(min_population=0)   # no top-ups: their moves would count (the old eat rule kept them eating in place)
    plant(sim, 3)
    sim.npcs[0].known_secret = 0
    sim.npcs[0].nutrients[:] = 0.9
    sim.npcs[0].nutrients[sim.world.rich[0]] = 0.3        # lowest in the nutrient the secret's food is rich in
    sim.overrides = pr_gym._Everyone(pr_gym.PrayerScript(worship=False))
    w = pr_gym.Watch(sim, eat_window=2)
    walk(sim, w)
    assert not sim.deity.secrets and w.guided == 1 and w.knower_ticks >= 1
    assert w.right == 1                                    # the secret's type 0 is rich in its lowest nutrient
    assert w.toward == 3 and w.away == 0 and w.moves == 3   # three steps, each closer
    assert abs(w.excess - 3 * (1 - 1 / 4)) < 1e-9          # 2D, offset on one axis: a random move goes closer 1 in 4
    assert w.bin_toward == [1, 1, 1, 0, 0, 0] and w.bin_away == [0] * 6    # one closer move from 3, 2 and 1 steps away
    assert w.bin_chance[:3] == [0.25] * 3 and w.stolen == 0 and w.shared_ticks == 0
    t = pr_gym.totals([w.row()])
    assert t["lean_by_dist"][:3] == [1.0] * 3 and t["null_by_dist"][:3] == [0.25] * 3 and t["bin_moves"][:3] == [1] * 3
    assert abs(t["near_excess_k"] - 3 * 0.75 * 1000 / w.npc_ticks) < 1e-9          # all three moves were within 3 steps


def test_a_secret_claimed_by_a_non_knower_while_another_knew_it_is_stolen():
    sim = quiet(initial_npcs=2)
    a, b = sim.npcs
    b.pos = tuple(a.pos)
    for _ in range(4):                                     # a 4 cells along axis 0 from b, in a size-8 world
        a.pos = sim.world.neighbor(a.pos, 0, 1)
    sim.deity.secrets[0] = Secret(0, sim.world.neighbor(b.pos, 0, 1), 0, 0.5, 0, 10**6)
    sim.deity.next_id = 1
    a.known_secret, b.known_secret = 0, -1                 # a knows it; b, walking east, steps on it first
    sim.overrides = pr_gym._Everyone(East())
    w = pr_gym.Watch(sim, eat_window=2)
    walk(sim, w)
    assert not sim.deity.secrets and w.guided == 0 and w.stolen == 1


def test_two_founders_knowing_one_secret_are_shared_knower_ticks():
    sim = quiet(initial_npcs=2)
    plant(sim, 3)
    for n in sim.npcs:
        n.known_secret = 0
    w = pr_gym.Watch(sim, eat_window=2)
    Batch([sim])
    w.pre(None)
    w.post()                                               # no step: both still know it
    assert w.knower_ticks == 2 and w.shared_ticks == 2


class East:
    """Always steps +1 along axis 0."""

    def decide(self, sim, npc, obs):
        return sim.actions.index("move+0")


def test_a_claim_by_an_npc_that_did_not_know_is_a_stumble():
    sim = quiet()
    cell = plant(sim, 0)                       # under the NPC: claimed on its first move back onto it
    sim.deity.secrets[0] = Secret(0, sim.world.neighbor(cell, 0, 1), 0, 0.5, 0, 10**6)
    sim.overrides = pr_gym._Everyone(East())
    w = pr_gym.Watch(sim, eat_window=2)
    walk(sim, w)
    assert not sim.deity.secrets and w.guided == 0 and sim.stats.window.get("secrets_claimed", 0) == 1
    assert w.toward == w.away == 0                       # nobody knew a secret


def test_hold_sets_every_live_founders_piety():
    sim = quiet(initial_npcs=3)
    Batch([sim])
    pr_gym.Watch(sim, 2).pre(0.9)
    assert all(n.piety == 0.9 for n in sim.npcs)


def test_script_prays_when_allowed_and_worships_when_low():
    sim = quiet(n_shrines=1)
    A = {a: i for i, a in enumerate(sim.actions)}
    npc = sim.npcs[0]
    script = pr_gym.PrayerScript(worship=True)
    obs = np.zeros(sim.n_inputs)
    L = sim.sense_layout()
    obs[L["piety"].start] = 1.0
    sim.tick, npc.last_prayer = 100, 0
    assert script.decide(sim, npc, obs) == A["pray"]
    obs[L["piety"].start] = 0.1
    obs[L["shrine"].stop - 1] = 1.0                    # standing on a shrine
    assert script.decide(sim, npc, obs) == A["worship"]
    obs[L["shrine"].stop - 1] = 0.0
    obs[L["shrine"].start + 1] = -0.5                  # the shrine is the minus way along axis 1
    assert script.decide(sim, npc, obs) == A["move-1"]
    assert pr_gym.PrayerScript(worship=False).decide(sim, npc, obs) is None   # step 1: the brain forages
    hungry = pr_gym.PrayerScript(worship=True, hungry=0.5)                    # --hungry: only while a satiation is low
    obs[L["satiation"]] = 1.0
    assert hungry.decide(sim, npc, obs) is None
    obs[L["satiation"].start] = 0.2
    assert hungry.decide(sim, npc, obs) == A["move-1"]
    starving = pr_gym.PrayerScript(worship=True, hungry_nutrient=0.3)         # --hungry-nutrient: only while hungry
    obs[L["nutrients"]] = 0.8
    assert starving.decide(sim, npc, obs) is None
    obs[L["nutrients"].start + 1] = 0.2
    assert starving.decide(sim, npc, obs) == A["move-1"]
    bank = pr_gym.PrayerScript(worship=True, hungry_nutrient=0.3, bank=True)   # --bank: worship while fed, never while hungry
    assert bank.decide(sim, npc, obs) is None          # hungry, piety 0.1, no prayer allowed: no worship walk
    obs[L["nutrients"]] = 0.8
    assert bank.decide(sim, npc, obs) == A["move-1"]   # fed: walk to the shrine to bank piety
    obs[L["piety"].start] = 0.8
    assert bank.decide(sim, npc, obs) is None          # banked one prayer's worth: the brain forages
    obs[L["piety"].start] = 0.6
    assert bank.decide(sim, npc, obs) == A["move-1"]   # over the threshold but under one prayer's worth: keeps banking


def test_totals_rates_per_thousand_npc_ticks():
    row = {"npc_ticks": 2000, "knower_ticks": 500, "guided": 6, "revealed": 3.0, "eaten": 1.5, "toward": 30, "away": 10, "moves": 40,
           "excess": 4.0,
           "prayers_answered": 10, "prayers_ignored": 40, "prayers_silent": 0, "worships": 0,
           "secrets_claimed": 8, "collapses": 1}
    t = pr_gym.totals([row])
    assert (t["guided_k"], t["stumbled_k"], t["ignored_k"], t["knowing"], t["eaten_share"]) == (3.0, 1.0, 20.0, 0.25, 0.5)
    assert (t["approach_k"], t["lean"], t["excess_k"]) == (10.0, 0.75, 2.0)
    assert np.isnan(pr_gym.spearman([1, 1, 1], [1, 2, 3]))
    assert pr_gym.spearman([1, 2, 3], [3, 2, 1]) == -1.0


def test_a_collapse_respawn_is_not_a_move():
    sim = quiet()
    plant(sim, 3)
    sim.npcs[0].known_secret = 0
    Batch([sim])
    w = pr_gym.Watch(sim, eat_window=2)
    w.pre(None)
    P, k = sim.pop, int(sim.pop.live(sim.index)[0])
    P.collapses[k] += 1                                   # as `_collapse` does, then a respawn elsewhere
    P.pos[k] = sim.world.neighbor(tuple(int(v) for v in P.pos[k]), 0, 1)
    w.post()
    assert w.moves == 0 and w.toward == w.away == 0


def test_reveal_tells_a_founder_that_knows_none_the_nearest_secret():
    sim = quiet()
    plant(sim, 2)
    sim.deity.secrets[1] = Secret(1, sim.world.neighbor(tuple(sim.npcs[0].pos), 1, -1), 0, 0.5, 0, 10**6)
    sim.deity.next_id = 2
    Batch([sim])
    w = pr_gym.Watch(sim, eat_window=2)
    P, k = sim.pop, int(sim.pop.live(sim.index)[0])
    w.pre(None)
    assert P.known_secret[k] == -1                       # off by default
    w.pre(None, reveal=True)
    assert P.known_secret[k] == 1                        # the nearer one (1 step, not 2)
    P.known_secret[k] = 0
    w.pre(None, reveal=True)
    assert P.known_secret[k] == 0                        # a founder that knows one keeps it


def test_blind_script_prays_by_chance_not_by_the_cooldown():
    sim = quiet()
    A = {a: i for i, a in enumerate(sim.actions)}
    npc = sim.npcs[0]
    obs = np.zeros(sim.n_inputs)
    obs[sim.sense_layout()["piety"].start] = 1.0
    sim.tick, npc.last_prayer = 100, 99                 # in the cooldown
    assert pr_gym.PrayerScript(worship=False).decide(sim, npc, obs) is None
    assert pr_gym.PrayerScript(worship=False, blind=1.0).decide(sim, npc, obs) == A["pray"]
    sim.tick, npc.last_prayer = 100, 0                  # allowed, but the blind script never sees it
    assert pr_gym.PrayerScript(worship=False, blind=0.0).decide(sim, npc, obs) is None


def test_follow_axes_walks_only_the_first_k_axes():
    sim = quiet()
    A = {a: i for i, a in enumerate(sim.actions)}
    obs = np.zeros(sim.n_inputs)
    L = sim.sense_layout()
    obs[L["secret"].start] = 1.0                        # knows a secret
    obs[L["secret"].start + 2] = 0.5                    # offset only along axis 1
    npc = sim.npcs[0]
    assert pr_gym.PrayerScript(worship=False).decide(sim, npc, obs) == A["move+1"]
    assert pr_gym.PrayerScript(worship=False, axes=1).decide(sim, npc, obs) is None    # axis 0 matched: the brain
    obs[L["secret"].start + 1] = -0.25
    assert pr_gym.PrayerScript(worship=False, axes=1).decide(sim, npc, obs) == A["move-0"]


def test_closer_chance_counts_both_moves_on_a_half_world_axis():
    assert pr_gym.closer_chance(np.array([3, 0, 0, 0]), 10) == 1 / 8
    assert pr_gym.closer_chance(np.array([5, 0, 0, 0]), 10) == 2 / 8      # both ways go closer
    assert pr_gym.closer_chance(np.array([5, 2]), 11) == 2 / 4            # odd world: no half-world case
    rng = np.random.default_rng(0)                                         # a uniform random move scores 0 on average
    size, d = 10, 4
    total, n = 0.0, 20000
    for _ in range(n):
        delta = rng.integers(-size // 2 + 1, size // 2 + 1, d)
        axis, sign = rng.integers(d), rng.choice([-1, 1])
        moved = delta.copy()
        moved[axis] -= sign
        moved = (moved + size // 2) % size - size // 2                     # wrap into [-size/2, size/2)
        closer = np.abs(moved).sum() < np.abs(((delta + size // 2) % size) - size // 2).sum()
        total += closer - pr_gym.closer_chance(np.abs((delta + size // 2) % size - size // 2), size)
    assert abs(total / n) < 0.01


def test_reveal_replaces_a_secret_that_is_gone():
    sim = quiet()
    plant(sim, 2)
    Batch([sim])
    P, k = sim.pop, int(sim.pop.live(sim.index)[0])
    P.known_secret[k] = 7                                  # claimed or stale since the last sense
    pr_gym.Watch(sim, eat_window=2).pre(None, reveal=True)
    assert P.known_secret[k] == 0


def test_follow_near_scripts_only_the_last_steps():
    sim = quiet()
    plant(sim, 3)
    npc = sim.npcs[0]
    npc.known_secret = 0
    Batch([sim])
    A = {a: i for i, a in enumerate(sim.actions)}
    lay = sim.sense_layout()
    obs = np.zeros(max(s.stop for s in lay.values()))                  # only the secret sense is read
    obs[lay["secret"].start] = 1.0
    obs[lay["secret"].start + 1] = 3 / (sim.cfg.size // 2)            # 3 steps along axis 0
    assert pr_gym.PrayerScript(worship=False, near=2).decide(sim, npc, obs) is None
    assert pr_gym.PrayerScript(worship=False, near=3).decide(sim, npc, obs) == A["move+0"]


def test_mutation_blocks_split_the_prayer_weights_by_axis():
    sim = quiet(dims=4, size=6)
    rows, cols = pr_gym.prayer_parts(sim, moves=True)
    for moves in (False, True):
        blocks = pr_gym.mutation_blocks(sim, moves)
        assert len(blocks) == 5                                         # four axes, then praying
        assert sorted(c for _, bc in blocks for c in bc) == sorted(cols)   # every prayer column once
        got = sorted(r for br, _ in blocks for r in br)
        want = sorted(rows) if moves else sorted(pr_gym.prayer_parts(sim, moves=False)[0])
        assert got == want
    A = sim.actions
    assert blocks[2][0] == [A.index("move+2"), A.index("move-2")] and blocks[2][1] == [sim.sense_layout()["secret"].start + 3]


def test_every_parent_meets_every_block():
    n_parents, n_blocks = 10, 5                              # the 4D runs: keep 10, four axes and praying
    for p in range(n_parents):
        got = {pr_gym.block_of(c, g, n_parents, n_blocks) for g in range(n_blocks)
               for c in range(p, 30, n_parents)}             # parent p's children over five generations
        assert got == set(range(n_blocks))
    one = [pr_gym.block_of(c, 0, n_parents, n_blocks) for c in range(30)]
    assert all(one.count(b) == 6 for b in range(n_blocks))   # balanced within a generation


def test_a_knower_leaving_its_secrets_cell_has_no_distance_bin():
    sim = quiet()
    plant(sim, 0)                                            # the secret under the NPC
    sim.npcs[0].known_secret = 0
    sim.overrides = pr_gym._Everyone(East())
    w = pr_gym.Watch(sim, eat_window=2)
    walk(sim, w, ticks=1)
    assert w.away == 1 and sum(w.bin_away) == 0 and sum(w.bin_toward) == 0


def test_follow_near_leaves_a_far_knower_to_the_brain_even_when_it_may_pray():
    sim = quiet()
    npc = sim.npcs[0]
    npc.piety, npc.last_prayer = 1.0, -1000                  # a prayer would be allowed
    lay = sim.sense_layout()
    obs = np.zeros(max(s.stop for s in lay.values()))
    obs[lay["piety"].start] = 1.0
    obs[lay["secret"].start] = 1.0
    obs[lay["secret"].start + 1] = 3 / (sim.cfg.size / 2)
    assert pr_gym.PrayerScript(worship=False, near=2).decide(sim, npc, obs) is None


def test_rows_count_collapses_by_cause():
    """PR3-7: a row carries every collapse cause, and totals give hunger and stink collapses per 1,000 NPC-ticks."""
    row = {c: 0 for c in ("npc_ticks", "knower_ticks", "guided", "revealed", "eaten", "toward", "away", "excess", "moves")
           + pr_gym.COUNTS + pr_gym.CAUSE_COUNTS}
    row.update(npc_ticks=2000, collapses=5, collapse_nutrient_starve=2, collapse_body_starve=1, collapse_stink=2)
    t = pr_gym.totals([row])
    assert t["hunger_k"] == 1.5 and t["stink_k"] == 1.0
    assert "hunger_k" not in pr_gym.totals([{k: v for k, v in row.items() if k not in pr_gym.CAUSE_COUNTS}])


def test_script_eats_only_its_own_claim():
    """The claim-specific eat rule (openitems "the prayer gym's eat rule"): ordinary food, however much, isn't eaten;
    the tick after the NPC claims the secret it knew, it eats on that cell, and stops once it steps off."""
    sim = quiet(n_shrines=1, n_food_types=3)
    A = {a: i for i, a in enumerate(sim.actions)}
    npc, L = sim.npcs[0], sim.sense_layout()
    script = pr_gym.PrayerScript(worship=False)
    obs = np.zeros(sim.n_inputs)
    obs[L["food_here"].start] = 1.0                    # a full pile of ordinary food here, no claim
    npc.satiation[:] = 0.0
    assert script.decide(sim, npc, obs) is None        # step 1, nothing known, piety 0: the brain decides
    pos = tuple(int(v) for v in npc.pos)
    sim.deity.secrets[7] = Secret(7, pos, 1, 0.3, 0, 400)
    npc.known_secret = 7
    script.decide(sim, npc, obs)                       # it knows the secret on its own cell (remembered)
    del sim.deity.secrets[7]                           # claimed; the sense forgets it before decide
    npc.known_secret = -1
    obs[L["food_here"]] = 0.0
    obs[L["food_here"].start + 1] = 0.3 / sim.cfg.food_capacity   # the claim's food, type 1, beside a bigger pile
    obs[L["food_here"].start] = 1.0
    sim.tick += 1
    assert script.decide(sim, npc, obs) == A["eat_need"]          # the claimed pile isn't the biggest: eat_need
    obs[L["food_here"].start] = 0.0
    sim.tick += 1
    assert script.decide(sim, npc, obs) == A["eat_most"]          # now it is: eat_most
    npc.satiation[1] = 0.95
    assert script.decide(sim, npc, obs) is None                    # full of that type: the claim is dropped
    npc.satiation[1] = 0.0
    assert script.decide(sim, npc, obs) is None                    # and stays dropped


def test_scripted_founders_alone_get_the_script_and_their_collapses_are_tracked():
    """--scripted k: the script on the first k founders only; tracked NPC-ticks count those founders alone."""
    rules = {"size": 8, "secret_interval": 10**6, "min_population": 0, "n_shrines": 1}
    scaffold = {"hold": None, "reveal": False, "scripted": 2, "blind": None, "axes": None, "near": None,
                "hungry": None, "hungry_nutrient": None, "bank": False}
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    brain = probe.npcs[0].brain
    rows = pr_gym.measure((0, brain, rules, [1], 5, 4, scaffold, 2, True))
    assert rows[0]["tracked_ticks"] == 2 * 5                       # two founders, five ticks, nobody dies that fast
    assert rows[0]["npc_ticks"] == 4 * 5
    t = pr_gym.totals(rows)
    assert t["tracked_collapses_k"] == rows[0]["tracked_collapses"] * 1000.0 / 10


def test_a_revealed_founder_still_eats_its_claim():
    """Fresh review F1 (leg-20261211-100402): with --reveal the next secret is given before decide runs, so the claim
    must be noticed from the remembered target, not from knowing nothing. Through real Batch steps."""
    sim = quiet(min_population=0)
    plant(sim, 2)
    far = sim.world.neighbor(sim.world.neighbor(tuple(sim.npcs[0].pos), 1, 1), 1, 1)
    sim.deity.secrets[1] = Secret(1, far, 1, 0.5, 0, 10**6)            # the next one --reveal will hand out
    sim.deity.next_id = 2
    sim.npcs[0].known_secret = 0
    sim.npcs[0].satiation[:] = 0.0
    script = pr_gym.PrayerScript(worship=False)
    sim.overrides = pr_gym._Everyone(script)
    w = pr_gym.Watch(sim, eat_window=2)
    batch = Batch([sim])
    ate = False
    for _ in range(6):
        w.pre(None, reveal=True)
        batch.step()
        w.post()
        ate = ate or bool(script.claims)
    assert w.guided >= 1 and ate


def test_paired_counts_entries_better_ties_ratio_and_sign_test():
    floor = [{"c": 1.0}, {"c": 2.0}, {"c": 1.0}, {"c": 0.0}]
    best = [{"c": 0.5}, {"c": 1.0}, {"c": 1.0}, {"c": 0.0}]
    p = pr_gym.paired(floor, best, "c")
    assert (p["n"], p["better"], p["ties"]) == (4, 2, 2) and p["p"] == 0.25 and p["ratio"] == 0.5   # 2 of 2 untied: 1/4
    assert pr_gym.paired(floor, best, "missing") is None

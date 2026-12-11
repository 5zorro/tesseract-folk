"""Relay item PR, the prayer gym (5zorro 2026-12-09; docs/plan-prayer-gym.md): select warm foragers on
praying for a secret and walking to it, a skill gym (AGENT_CONVENTIONS rule 6's exception).

**The AI-LLM's design, vetoable** (the plan's three steps are the AI-LLM's proposal; these details too):

- **World:** (`--world posts`, the default) the hall's own world (`z_calibrate.world` at hunger --scale, as `pg_gym.py` builds it, without
  compost holes) in clonal worlds (`o2_race.clonal_world`: --founders NPCs all running one brain). Gym-only
  settings: secrets near everyone. `--world forager` (added by slow thinking on step 1, `predictions.md` PR1: the
  Z halls barely move, 57-84 moves per 1,000 NPC-ticks, because the posts world's fallback walk travelled for them)
  uses the M2 forager world and halls instead (`FORAGER_POOLS`, item WS's starts). Gym-only
  settings in both: secrets near everyone (`secret_interval` 1, `max_secrets` --secrets, so a prayer is rarely
  "silent" and the nearest secret is a few cells away); --ticks stays under `adult_age` (300), so nobody
  works. Smiting stays off (the default; 5zorro's).
- **Step 1, "pray, then claim":** every live founder's piety is held at --hold (1.0) before each tick, so
  every prayer after the cooldown (`prayer_cooldown`, 30 ticks) is answered. A gym scaffold in this script,
  not a world rule. **Step 2, "worship first":** no hold; piety starts at 0 and only worship at a shrine
  raises it (`worship_piety_gain` 0.05 a worship, threshold 0.5: 10 worships before a prayer can be
  answered); more shrines with `--set n_shrines=N`. **`--reveal`, "follow first"** (a stepping stone before
  step 1, added by the proxy search on step 1's 4D misses, `predictions.md` PR1-21 to PR1-26): before each tick
  every live founder that knows no secret is told the nearest one (`known_secret`), as if a prayer had just been
  answered. Everyone always knows a secret, so praying no longer pays and the score measures following alone; the
  approach score's escape route (stop praying, so knowers' net drift away can't count against you) is closed. A
  gym scaffold, not a world rule. `--calibrate --blind-pray p`: the best case prays with chance p a tick (keyed)
  instead of reading `last_prayer`, which no brain senses: the ceiling for a brain without a cooldown sense.
  `--follow-axes k`: the best case walks toward a known secret along the first k axes only; once those match, its
  eat and pray rules act as usual (so its prayers stay timed, and an answered one retargets to the nearest
  secret), then the brain: does following on some axes pay (the fresh review's U3)? `--follow-near r`: the best case
  only steps toward a known secret within r steps of it, and the brain decides everything else (its prayers too):
  does the last stretch, where the trained brains stop leaning (U7), limit their claims? `--hungry s` (step 3a,
  `predictions.md` PR3-5): the whole prayer part (following a known secret, eating a claim, praying, worshipping)
  acts only while some food type's satiation is under s; otherwise the NPC is the brain's. Satiation means "ate this
  type lately", not hunger: in the forager world the gate is open on ~90% of NPC-ticks (PR3-6), so it is a weak
  gate, not a hunger gate. `--hungry-nutrient n` (PR3-8): the same, gated on true hunger, while the lowest nutrient
  is under n (the starving threshold is 0.1). `--bank` (with `--hungry-nutrient`, PR3-15): a fed NPC only worships, up
  to one prayer's worth above the threshold (piety never decays), and a hungry one prays and follows but never
  worships: religion as insurance, banked while fed.
- **Events:** a *guided claim* is a secret that leaves the world (not gone stale) while an NPC that knows it
  (`known_secret`, learned only from an answered prayer or a `share`) stands on its cell (a secret going
  stale under a knower would count too; it can't at --ticks under `secret_lifetime`, 400). Every other claim
  is a stumble. Also counted: answered, ignored and silent prayers, worships, NPC-ticks spent knowing a
  secret, and the *eaten share*: of the food a guided claim reveals, how much has left that cell (eaten, by
  anyone) --eat-window ticks later. A cell's food also grows, so this undercounts a little. The *right share*
  (leg-20261211-100402, the fresh list's item 7): of guided claims, the share whose food type is rich in the
  claimer's lowest nutrient at the claim (with 3 types and 3 nutrients, a random claim's is ~1/3).
  `--scripted k` (the fresh list's item 2, leg-20261211-100402): only the first k founders (by id) get the best
  case's script, among unscripted founders and top-ups, and their own collapses per 1,000 of their NPC-ticks
  (`tracked_collapses_k`) are compared with the same founders' in the floor: does a lone pray-er pay where a crowd
  of them doesn't (shrine crowds, shared secrets)? `--reveal` still tells every founder.
- **Score:** guided claims per 1,000 NPC-ticks, per brain, summed over the shared scenarios (every brain
  meets the same seeds). Spamming `pray` costs nothing but the tick (smiting off); the ignored prayers per
  1,000 NPC-ticks are reported beside the score, to see whether that escape route opens (as dig spam did in
  the potty gym, gotchas.md). `--score approach` ranks instead on the knowers' moves toward their secret minus
  moves away (wrapped steps), per 1,000 NPC-ticks: a graded score, added by slow thinking on step 1's misses
  (`predictions.md`, PR1); `lean` is toward / (toward + away). A walk that ignores the secret leans under 0.5: read
  a lean against the start hall's own (its values: RELATIONSHIPS "Prayer"). Moves and lean leave out collapse
  respawns (an NPC moved by a collapse). The approach score's null is below 0 (a random move goes closer with chance
  n / 2d, n the axes the offset is non-zero on, an axis offset by exactly half an even world counting twice:
  `closer_chance`), so it pays for standing still (`predictions.md` PR1-28);
  `--score excess` (added then) subtracts that chance from each knower move: a random walk and standing still both
  score 0. `--score near` counts the excess only over knower moves that start 1-3 steps from the secret (added when
  the trained 4D brains proved to follow from afar but not over the last steps, and a best case scripting only the
  last 2 steps lifted their claims 9x: `predictions.md` PR1-47, PR1-55); it pays closing to 2-3 steps and stepping
  away without claiming (PR1-61), so read it beside guided claims.
- **What changes** (`--blocks`: each child changes one block of these, `mutation_blocks`)**:** only the prayer weights: the `pray` and `worship` outputs' rows and biases, and the
  piety, smite, secret and shrine input columns (weights into the hidden layer, so a hidden unit can carry
  the secret's direction to the hall's own move outputs). `--parts moves` adds the move outputs' rows.
  `--parts worship` (step 2, added by leg-20261211-070401 when worship selection let the learned following drift,
  `predictions.md` PR2-c) keeps the rows but mutates only the piety and shrine columns (`WORSHIP_SENSES`), so the
  secret's columns stay as step 1 left them; it didn't help (PR2-17: +0.00 against the plain arm's +0.10), and step 2
  passed with `--parts moves` instead. Every other weight stays the hall's. With `--parts moves` foraging is not kept
  as bred: the move rows are the hall's foraging too, and the gym scores claims only (the step-2 group collapses 37x
  the hall over 1,200-tick lives, RELATIONSHIPS "Prayer").
- **Selection:** truncation on the same --scenarios training seeds every generation, as `pg_gym.py` (`--fresh-seeds`:
  new ones each generation, parents re-scored on them; added for the 2D stall, `predictions.md` U5; generation g
  uses round g's seeds, and round 0 is the fixed training set, so a continuation from --start reuses the rounds its
  start pool was selected on); the
  kept group is also measured on held-out seeds, and the pass mark (--pass-mark guided claims per 1,000
  NPC-ticks, the kept group's held-out median) reads those.
- **Calibration** (`--calibrate`, the plan's floor and best case): every hall entry on the held-out seeds
  as it is (the floor), then the same entry with `PrayerScript` deciding the prayer part (the best case:
  eat what its own guided claim revealed, for up to 10 ticks (`PrayerScript._eat_claim`; claim-specific since
  leg-20261211-100402: the old bar, any cell holding half a secret's food, fired on ordinary food on 77% of NPC-ticks
  and every best case before that leg used it), else walk to a known secret, else pray when
  allowed, else in step 2 walk to a shrine and worship when piety is low, else the brain decides). Because the
  brain decides the rest, a hall that spams `pray` restarts the cooldown and holds its own best case down
  (gotchas "Every prayer restarts the prayer cooldown"; the 2D forager hall). Also the price check (relay rule R2): the Spearman link, across hall
  entries, between the guided claim rate and founders' collapses per 1,000 NPC-ticks.

    python scripts/pr_gym.py --smoke
    python scripts/pr_gym.py --calibrate --dims 2 --out runs/relay-PR/cal-2d.json
    python scripts/pr_gym.py --dims 2 --out runs/relay-PR/gym-2d.json --save snapshots/pr-step1-2d
    python scripts/pr_gym.py --report-only --out runs/relay-PR/gym-2d.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import keyed  # noqa: E402
from sim.config import Config  # noqa: E402
from sim.nursery import load_brain_pool  # noqa: E402
from sim.simulation import Batch, Simulation  # noqa: E402
from sim.stats import CAUSES  # noqa: E402
from sim.world import wrapped_delta  # noqa: E402
from m3_ladder import ROOT  # noqa: E402
from o2_race import clonal_world, fit  # noqa: E402
from o2_race_loop import scenario_seeds  # noqa: E402
from o2_floor import spearman  # noqa: E402  (ties share their average rank)
from pg_gym import POOLS, HOLDOUT_FROM, refuse_existing, save_pool, vary_weights  # noqa: E402

GYM_SEED = 9_300        # keyed draws of the gym's mutations: Keys(GYM_SEED).stream(generation, child, SCRIPT)
SCORES = {"guided": "guided_k", "approach": "approach_k", "excess": "excess_k", "near": "near_excess_k"}   # --score: the totals key selection ranks on
COUNTS = ("prayers_answered", "prayers_ignored", "prayers_silent", "worships", "secrets_claimed", "collapses")
CAUSE_COUNTS = tuple(f"collapse_{c}" for c in CAUSES)   # collapses by cause (PR3-7: the script's extra collapses were stink)
HUNGER_CAUSES = ("collapse_nutrient_starve", "collapse_body_starve")
assert set(HUNGER_CAUSES) <= set(CAUSE_COUNTS), "a hunger cause was renamed in sim.npc.DAMAGE_CAUSES"
DIST_BINS = (1, 2, 3, 4, 6, 10)   # lean by distance (fresh review U7): a knower move's steps to its secret before the move,
#                                   binned 1, 2, 3, 4-5, 6-9, 10+
NEAR_BINS = 3                     # --score near: the excess of knower moves within 1-3 steps (bins 1, 2, 3)
PRAYER_SENSES = ("piety", "smite", "secret", "shrine")
CLAIM_EAT_TICKS = 10              # the best case eats its claim for up to this many ticks; also --eat-window's default (what the
#                                   eaten share measures), so a claim the script eats in full counts in full
WORSHIP_SENSES = ("piety", "shrine")   # --parts worship: step 2 without touching the secret's columns


# --world forager: the M2 forager halls item WS started from (runs/relay-WS/commands.txt), which walk to their food
FORAGER_POOLS = {2: "snapshots/hdist/d2-s32-r4-h16-metabolism_rate0.01-nutrient_decay0.003-n100",
                 4: "snapshots/arena-fixed/persist-n100-r35"}


def gym_rules(dims: int, scale: float, secrets: int, extra: dict, world: str = "posts") -> dict:
    """posts: the Z halls' world at hunger `scale`; forager: the M2 forager world (no posts, wild food; `scale`
    unused), where the brain's own moves do the travelling (the posts world's fallback walk does it there)."""
    if world == "forager":
        from ws2_walls import forager_world
        base = forager_world(dims, "", 0, {})          # no walls
    else:
        import o5b_calibrate
        import z_calibrate
        d = o5b_calibrate.parser().parse_args([])   # the measured world's defaults, as the viewer builds it
        d.wage = d.base_wage
        base = z_calibrate.world(dims, d, scale)
    return {**base, "secret_interval": 1, "max_secrets": secrets, **extra}


def prayer_parts(sim, moves: bool, senses: tuple = PRAYER_SENSES) -> tuple[list[int], list[int]]:
    """(output rows, input columns) of the prayer weights of a brain fitted to `sim`; `senses` names the columns."""
    rows = [sim.actions.index("pray"), sim.actions.index("worship")]
    if moves:
        rows += [i for i, a in enumerate(sim.actions) if a.startswith("move")]
    lay = sim.sense_layout()
    cols = [c for name in senses for c in range(lay[name].start, lay[name].stop)]
    return rows, cols


class PrayerScript:
    """The best case's prayer part (the plan's hand-built script): eat what its own claim revealed (`_eat_claim`);
    else go to a known secret; else pray when piety allows, the cooldown
    is over and no prayer is queued; else, with `worship` on, go to the nearest shrine and worship on
    it while piety is under the threshold; else None (the brain decides: foraging stays the hall's)."""

    def __init__(self, worship: bool, blind: float | None = None, axes: int | None = None, near: int | None = None,
                 hungry: float | None = None, hungry_nutrient: float | None = None, bank: bool = False):
        self.worship = worship
        self.hungry = hungry   # --hungry s: the prayer part acts only while some food type's satiation is under s (step 3a)
        self.hungry_nutrient = hungry_nutrient   # --hungry-nutrient n: only while the lowest nutrient is under n (PR3-8)
        self.bank = bank       # --bank: worship only while fed (up to threshold + one prayer's cost), pray only while hungry
        self.axes = axes       # --follow-axes k: walk toward the secret along the first k axes only (fresh review U3)
        self.blind = blind     # --blind-pray p: pray with chance p a tick, without reading the cooldown (fresh review U1)
        self.near = near       # --follow-near r: step toward a known secret only within r steps, else the brain decides (U7)
        self.targets: dict = {}   # NPC id -> (cell, food type) of the secret it knew last tick
        self.claims: dict = {}    # NPC id -> (cell, food type, last tick + 1) of the claim it is eating

    def decide(self, sim, npc, obs):
        cfg = sim.cfg
        A = {name: i for i, name in enumerate(sim.actions)}
        L = sim.sense_layout()
        secret = obs[L["secret"]]
        if self.hungry is not None and obs[L["satiation"]].min() >= self.hungry:
            return None                                # fed enough: the brain forages as bred
        if self.hungry_nutrient is not None and obs[L["nutrients"]].min() >= self.hungry_nutrient:
            if self.bank:                              # fed: bank piety for when it's hungry (even if it knows a secret)
                return self._worship(obs, L, A, cfg.piety_threshold + cfg.prayer_piety_cost)
            return None                                # not hungry: the brain forages as bred
        if self.near is not None:                      # only the last r steps are scripted; everything else is the brain's
            steps = int(np.rint(np.abs(np.asarray(secret[1:], dtype=float)) * (cfg.size / 2)).sum())   # the sense is offset / (size / 2): `sense`
            return step_toward(secret[1:], A) if secret[0] > 0.5 and steps <= self.near else None
        eat = self._eat_claim(sim, npc, obs, L, A)   # after the gates: a fed (or --follow-near) NPC's claims are the brain's
        if eat is not None:
            return eat                                 # eat what its own claim revealed
        if secret[0] > 0.5:
            delta = np.array(secret[1:], dtype=float)
            if self.axes is not None:
                delta[self.axes:] = 0.0                # the other axes: the brain decides
            step = step_toward(delta, A)
            if step is not None or self.axes is None:
                return step
        piety = float(obs[L["piety"]][0])
        queued = A["pray"] in np.asarray(npc.queue).tolist()   # the action queue delays a choice a few ticks
        if self.blind is not None:                     # a memoryless brain can't see `last_prayer`
            if piety >= cfg.piety_threshold and keyed.Keys(cfg.seed).uniform(sim.tick, npc.id, keyed.SCRIPT) < self.blind:
                return A["pray"]
        elif piety >= cfg.piety_threshold and sim.tick - npc.last_prayer >= cfg.prayer_cooldown and not queued:
            return A["pray"]
        if self.worship and not self.bank:
            return self._worship(obs, L, A, cfg.piety_threshold)
        return None

    def _eat_claim(self, sim, npc, obs, L, A):
        """The claim-specific eat rule (leg-20261211-100402; openitems "the prayer gym's eat rule"): remember the
        secret this NPC knows (its cell and food type); the tick after it stands on that cell with the secret gone, it
        claimed it, and for up to CLAIM_EAT_TICKS ticks, while it stays there, the claimed type is still on the cell
        and its satiation for that type is under 0.9, it eats: `eat_most` when the claimed pile is the cell's biggest,
        else `eat_need` (the bite that best fixes its deficits, which may be another type: no action names a type).
        The sense forgets a claimed secret before `decide` runs (`known_secret` -> -1), hence the memory."""
        nid, tick = npc.id, sim.tick
        pos = tuple(int(v) for v in npc.pos)
        k = npc.known_secret                           # None or -1: knows none (an NPC object or a population slot)
        known = sim.deity.secrets.get(int(k)) if k is not None and k >= 0 else None
        target = self.targets.pop(nid, None)
        if target is not None and target[0] == pos and not any(s.pos == pos for s in sim.deity.secrets.values()):
            self.claims[nid] = (pos, target[1], tick + CLAIM_EAT_TICKS)   # before `known`: --reveal (or an answer, a
            #   share) may already have given it the next secret this tick (fresh review F1, leg-20261211-100402)
        if known is not None:
            self.targets[nid] = (known.pos, known.food_type)
        claim = self.claims.get(nid)
        if claim is None:
            return None
        cell, ftype, until = claim
        here = obs[L["food_here"]]
        if cell != pos or tick >= until or here[ftype] <= 1e-9 or float(npc.satiation[ftype]) >= 0.9:
            del self.claims[nid]
            return None
        return A["eat_most"] if int(np.argmax(here)) == ftype else A["eat_need"]

    @staticmethod
    def _worship(obs, L, A, target: float):
        """Walk to the nearest shrine and worship there while piety is under `target`, else None."""
        if float(obs[L["piety"]][0]) >= target:
            return None
        shrine = obs[L["shrine"]]
        return A["worship"] if shrine[-1] > 0.5 else step_toward(shrine[:-1], A)


def mutation_blocks(sim, moves: bool) -> list[tuple[list[int], list[int]]]:
    """--blocks (the neuroevolution expert's pick for 4D, `predictions.md` PR1, after PR1-65): the prayer weights
    split into blocks, one per axis (that axis's secret-offset column, with its move+/move- rows when `moves`) and
    one for praying (the pray and worship rows, and the piety, smite, secret-known and shrine columns). Each child
    mutates one block, so a gain on one axis doesn't come bundled with random changes to the others."""
    A, lay = sim.actions, sim.sense_layout()
    sec = lay["secret"]
    per_axis = [([A.index(f"move+{a}"), A.index(f"move-{a}")] if moves else [], [sec.start + 1 + a])
                for a in range(sim.cfg.dims)]
    pray_cols = [c for name in PRAYER_SENSES for c in range(lay[name].start, lay[name].stop)
                 if not sec.start + 1 <= c < sec.stop]
    return per_axis + [([A.index("pray"), A.index("worship")], pray_cols)]


def block_of(c: int, g: int, n_parents: int, n_blocks: int) -> int:
    """--blocks: the block child c of generation g mutates. Its parent is c mod n_parents, so the block must not
    follow c mod n_blocks alone: with 10 parents and 5 blocks every parent would only ever get one block (fresh
    review F1, leg-20261211-040357: the first block runs gave the best parent axis 0 only). A parent's successive
    children take successive blocks, shifted by the generation, so each parent meets every block."""
    return (c + c // n_parents + g) % n_blocks


def step_toward(delta, A: dict):
    """The move along the axis with the largest offset (None when already there)."""
    if not np.any(np.abs(delta) > 1e-9):
        return None
    axis = int(np.argmax(np.abs(delta)))
    return A[f"move{'+' if delta[axis] > 0 else '-'}{axis}"]


def closer_chance(delta: np.ndarray, size: int) -> float:
    """A uniform random move's chance of going closer to a target `delta` away (absolute, wrapped): one of the
    2 moves on each axis the offset is non-zero on, both on an axis offset by exactly half an even world (fresh
    review F1: missing that case paid a random walk +0.05 a move in 4D, size 10)."""
    half = (size % 2 == 0) & (delta == size // 2)
    return float((delta > 0).sum() + half.sum()) / (2 * len(delta))


class _Everyone(dict):
    """sim.overrides for every NPC id, top-ups included (gotchas: overrides are keyed by id)."""

    def __init__(self, controller):
        super().__init__({-1: controller})
        self.controller = controller

    def get(self, key, default=None):
        return self.controller


class Watch:
    """Per world: guided claims, NPC-ticks, knower-ticks and the eaten share (see the docstring)."""

    def __init__(self, sim, eat_window: int, tracked=()):
        self.sim, self.eat_window = sim, eat_window
        self.tracked = set(tracked)          # --scripted: these founders' own NPC-ticks and collapses
        self.tracked_ticks = self.tracked_collapses = 0
        self.tracked_prev: list = []         # (slot, id, collapses) of the live tracked founders before the tick
        self.npc_ticks = self.knower_ticks = self.guided = 0
        self.revealed = self.eaten = 0.0
        self.toward = self.away = self.moves = 0
        self.excess = 0.0                    # knower moves closer minus each move's chance of that if random (n / 2d)
        nb = len(DIST_BINS)                  # by distance (U7): moves closer, farther, and their summed random chance
        self.bin_toward, self.bin_away, self.bin_chance = [0] * nb, [0] * nb, [0.0] * nb
        self.stolen = 0                      # U6: stumbles on a secret some live founder knew
        self.right = 0                       # the fresh list's (7): guided claims whose food is rich in the claimer's lowest nutrient
        self.shared_ticks = 0                # U6: knower-ticks on a secret another live founder also knows
        self.prev = (np.zeros(0, dtype=np.int64), np.zeros((0, 0)), np.zeros(0, dtype=np.int64))
        # ^ live slots, their cells and their collapse counts before the tick (a collapse respawns an NPC elsewhere)
        self.pending: list = []              # (due tick, food index, level just after the claim, amount)
        self.before: dict = {}
        self.knowers: dict = {}              # slot -> (its cell, its secret's cell) before the tick

    def pre(self, hold: float | None, reveal: bool = False) -> None:
        s = self.sim
        P = s.pop
        live = P.live(s.index)
        if hold is not None:
            P.piety[live] = hold
        if reveal:                                       # --reveal: tell every founder that knows none the nearest
            gone = ~np.isin(P.known_secret[live], list(s.deity.secrets))   # unknown, or claimed or stale since
            for k in live[gone].tolist():
                near = s.deity.nearest(tuple(int(v) for v in P.pos[k]))
                if near is not None:
                    P.known_secret[k] = near.id
        self.before = {sid: (sec.pos, sec.food_type, sec.amount) for sid, sec in s.deity.secrets.items()}
        self.prev = (live.copy(), P.pos[live].copy(), P.collapses[live].copy())
        if self.tracked:
            self.tracked_prev = [(k, int(P.id[k]), int(P.collapses[k])) for k in live.tolist()
                                 if int(P.id[k]) in self.tracked]
        self.knowers = {k: (tuple(int(v) for v in P.pos[k]), self.before[int(P.known_secret[k])][0])
                        for k in live[P.known_secret[live] >= 0].tolist() if int(P.known_secret[k]) in self.before}

    def post(self) -> None:
        s = self.sim
        P = s.pop
        live = P.live(s.index)
        self.npc_ticks += int(live.size)
        for k, nid, before in self.tracked_prev:     # a founder that died leaves its slot (id changes): no count
            if int(P.id[k]) == nid and P.alive[k]:
                self.tracked_ticks += 1
                self.tracked_collapses += int(P.collapses[k]) - before
        known = P.known_secret[live]
        self.knower_ticks += int((known >= 0).sum())
        _, counts = np.unique(known[known >= 0], return_counts=True)
        self.shared_ticks += int(counts[counts > 1].sum())
        size = s.cfg.size
        slots, cells, collapses = self.prev
        walked = P.alive[slots] & (P.collapses[slots] == collapses)      # a collapse respawn isn't a move
        self.moves += int(((P.pos[slots] != cells).any(axis=1) & walked).sum())
        walkers = set(slots[walked].tolist())
        for k, (cell, target) in self.knowers.items():   # approach: a knower's moves toward its secret
            now = tuple(int(v) for v in P.pos[k])
            if now != cell and k in walkers:
                delta = np.abs(wrapped_delta(cell, target, size))
                d0, d1 = delta.sum(), np.abs(wrapped_delta(now, target, size)).sum()
                chance = closer_chance(delta, size)
                self.toward += int(d1 < d0)
                self.away += int(d1 > d0)
                self.excess += int(d1 < d0) - chance
                if d0 > 0:                       # a knower standing on its secret (a secret can spawn under it) has no bin
                    b = int(np.searchsorted(DIST_BINS, d0, side="right")) - 1
                    self.bin_toward[b] += int(d1 < d0)
                    self.bin_away[b] += int(d1 > d0)
                    self.bin_chance[b] += chance
        for sid, (pos, ftype, amount) in self.before.items():
            if sid in s.deity.secrets:
                continue
            here = live[(known == sid)]
            claimers = [k for k in here.tolist() if tuple(int(v) for v in P.pos[k]) == pos]
            on = bool(claimers)
            self.stolen += int(here.size > 0 and not on)
            if on:
                self.guided += 1
                self.right += int(s.world.rich[ftype] == int(np.argmin(P.nutrients[claimers[0]])))
                idx = (ftype,) + pos
                self.pending.append((s.tick + self.eat_window, idx, float(s.world.food[idx]), amount))
        keep = []
        for due, idx, level, amount in self.pending:
            if s.tick >= due:
                self.revealed += amount
                self.eaten += min(max(level - float(s.world.food[idx]), 0.0), amount)
            else:
                keep.append((due, idx, level, amount))
        self.pending = keep

    def row(self) -> dict:
        w = self.sim.stats.window
        return {"npc_ticks": self.npc_ticks, "knower_ticks": self.knower_ticks, "guided": self.guided,
                "toward": self.toward, "away": self.away, "excess": self.excess, "moves": self.moves,
                "revealed": self.revealed, "eaten": self.eaten, "stolen": self.stolen, "shared_ticks": self.shared_ticks,
                "right": self.right, "tracked_ticks": self.tracked_ticks, "tracked_collapses": self.tracked_collapses,
                "bin_toward": self.bin_toward, "bin_away": self.bin_away, "bin_chance": self.bin_chance,
                **{c: int(w.get(c, 0)) for c in COUNTS + CAUSE_COUNTS}}


def measure(task: tuple) -> list[dict]:
    """One brain on the scenarios, one batch: its counts per world. `script`: None (the brains alone), or
    True/False for PrayerScript with worship on/off (the best case). `scaffold` (`setup`): "hold" (piety hold or
    None), "reveal", "scripted" (--scripted k: only the first k founders get the script, and their own NPC-ticks and
    collapses are tracked, in the floor too; None: everyone, top-ups included), and PrayerScript's keyword
    arguments (the best case only)."""
    key, brain, rules, seeds, ticks, founders, scaffold, eat_window, script = task
    hold, reveal, scripted = scaffold["hold"], scaffold["reveal"], scaffold["scripted"]
    kw = {k: v for k, v in scaffold.items() if k not in ("hold", "reveal", "scripted")}
    sims = [clonal_world(rules, seed, founders, brain, log_every=ticks + 1) for seed in seeds]
    tracked = [sorted(n.id for n in s.npcs)[:scripted] if scripted is not None else [] for s in sims]
    if script is not None:
        for s, ids in zip(sims, tracked):
            one = PrayerScript(worship=script, **kw)
            s.overrides = {i: one for i in ids} if scripted is not None else _Everyone(one)
    watches = [Watch(s, eat_window, ids) for s, ids in zip(sims, tracked)]
    batch = Batch(sims)
    for _ in range(ticks):
        for w in watches:
            w.pre(hold, reveal)
        batch.step()
        for w in watches:
            w.post()
    return [{"key": key, "seed": seed, **w.row()} for seed, w in zip(seeds, watches)]


def totals(rows: list[dict]) -> dict:
    keys = ("npc_ticks", "knower_ticks", "guided", "revealed", "eaten", "toward", "away", "excess", "moves") + COUNTS
    t = {c: sum(r[c] for r in rows) for c in keys}
    if rows and all(c in rows[0] for c in CAUSE_COUNTS):   # rows saved before PR3-7 lack the causes
        t.update({c: sum(r[c] for r in rows) for c in CAUSE_COUNTS})
        k1 = 1000.0 / t["npc_ticks"] if t["npc_ticks"] else float("nan")
        t.update(hunger_k=sum(t[c] for c in HUNGER_CAUSES) * k1, stink_k=t["collapse_stink"] * k1)
    if rows and "right" in rows[0]:                        # rows saved before leg-20261211-100402 lack these
        t.update({c: sum(r[c] for r in rows) for c in ("right", "tracked_ticks", "tracked_collapses")})
        t["tracked_collapses_k"] = (t["tracked_collapses"] * 1000.0 / t["tracked_ticks"] if t["tracked_ticks"]
                                    else float("nan"))
        t["right_share"] = t["right"] / t["guided"] if t["guided"] else float("nan")
    if rows and "stolen" in rows[0]:                       # U6 and U7's counts (rows saved before them lack these)
        t.update({c: sum(r[c] for r in rows) for c in ("stolen", "shared_ticks")})
        bins = {c: np.sum([r[c] for r in rows], axis=0) for c in ("bin_toward", "bin_away", "bin_chance")}
        n = bins["bin_toward"] + bins["bin_away"]       # every knower move, in an even-sized world (no move keeps the distance)
        with np.errstate(invalid="ignore", divide="ignore"):
            t.update(stolen_k=t["stolen"] * 1000.0 / t["npc_ticks"] if t["npc_ticks"] else float("nan"),
                     shared=t["shared_ticks"] / t["knower_ticks"] if t["knower_ticks"] else float("nan"),
                     near_excess_k=float(bins["bin_toward"][:NEAR_BINS].sum() - bins["bin_chance"][:NEAR_BINS].sum())
                     * 1000.0 / t["npc_ticks"] if t["npc_ticks"] else float("nan"),
                     bin_moves=n.tolist(), lean_by_dist=(bins["bin_toward"] / n).tolist(),
                     null_by_dist=(bins["bin_chance"] / n).tolist())
    k = 1000.0 / t["npc_ticks"] if t["npc_ticks"] else float("nan")
    t.update(guided_k=t["guided"] * k, stumbled_k=(t["secrets_claimed"] - t["guided"]) * k,
             answered_k=t["prayers_answered"] * k, ignored_k=t["prayers_ignored"] * k,
             worships_k=t["worships"] * k, collapses_k=t["collapses"] * k,
             approach_k=(t["toward"] - t["away"]) * k, excess_k=t["excess"] * k, moves_k=t["moves"] * k,
             lean=t["toward"] / (t["toward"] + t["away"]) if t["toward"] + t["away"] else float("nan"),
             knowing=t["knower_ticks"] / t["npc_ticks"] if t["npc_ticks"] else float("nan"),
             eaten_share=t["eaten"] / t["revealed"] if t["revealed"] else float("nan"))
    return t


def setup(a):
    rules = gym_rules(a.dims, a.scale, a.secrets, a.extra, a.world)
    probe = Simulation(Config(**{**rules, "initial_npcs": 1}))
    if probe.cfg.size % 2:       # the nulls by distance (and lean) assume every move changes the distance (fresh review F3)
        raise SystemExit(f"world size {probe.cfg.size} is odd: the gym's lean nulls need an even size")
    hall = [fit(e["brain"], probe) for e in load_brain_pool(ROOT / (a.start or a.pool))][: a.entries or None]
    scaffold = {"hold": a.hold if a.step == 1 else None, "reveal": a.reveal, "scripted": a.scripted,
                "blind": a.blind_pray, "axes": a.follow_axes, "near": a.follow_near, "hungry": a.hungry,
                "hungry_nutrient": a.hungry_nutrient, "bank": a.bank}   # measure's 7th field
    return rules, probe, hall, scaffold


def calibrate(a) -> dict:
    rules, _, hall, scaffold = setup(a)
    held = scenario_seeds(HOLDOUT_FROM, a.scenarios)
    base = (rules, held, a.ticks, a.founders, scaffold, a.eat_window)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        floor = list(ex.map(measure, [(i, b, *base, None) for i, b in enumerate(hall)]))
        best = list(ex.map(measure, [(i, b, *base, a.step == 2) for i, b in enumerate(hall)]))
    f = [totals(r) for r in floor]
    b = [totals(r) for r in best]
    return {"settings": settings(a), "floor": f, "best": b,
            "price_spearman": spearman([t["guided_k"] for t in f], [t["collapses_k"] for t in f])}


def run(a) -> dict:
    rules, probe, hall, scaffold = setup(a)
    parts = prayer_parts(probe, a.parts == "moves", WORSHIP_SENSES if a.parts == "worship" else PRAYER_SENSES)
    held = scenario_seeds(HOLDOUT_FROM, a.scenarios)
    if a.fresh_seeds and a.generations >= HOLDOUT_FROM:
        raise SystemExit("--fresh-seeds: generation seeds would reach the held-out ones")
    mut = (a.rate, a.mut_scale)
    blocks = mutation_blocks(probe, a.parts == "moves") if a.blocks else None

    def child(parent, g: int, c: int, n_parents: int):   # child c of generation g: every prayer weight, or one block
        rows, cols = blocks[block_of(c, g, n_parents, len(blocks))] if blocks else parts
        return vary_weights(parent, rows, cols, keyed.Keys(GYM_SEED).stream(g, c, keyed.SCRIPT), *mut)
    pop = list(hall)
    for c in range(a.size - len(pop)):                       # generation 0: the hall, then mutated copies
        pop.append(child(hall[c % len(hall)], 0, c, len(hall)))
    gens, final = [], []
    hbase = (rules, held, a.ticks, a.founders, scaffold, a.eat_window, None)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for g in range(a.generations):
            train = scenario_seeds(g if a.fresh_seeds else 0, a.scenarios)   # --fresh-seeds: new ones each generation
            base = (rules, train, a.ticks, a.founders, scaffold, a.eat_window, None)
            by = list(ex.map(measure, [(i, b, *base) for i, b in enumerate(pop)]))
            alls = [totals(r) for r in by]
            kept = sorted(range(len(pop)), key=lambda i: -alls[i][SCORES[a.score]])[: a.keep]
            final = [pop[i] for i in kept]
            held_t = [totals(r) for r in ex.map(measure, [(i, pop[i], *hbase) for i in kept])]
            gen = {"generation": g, "all": alls, "kept": kept, "held": held_t,
                   "held_median_guided_k": float(np.median([t["guided_k"] for t in held_t])),
                   "held_median_ignored_k": float(np.median([t["ignored_k"] for t in held_t])),
                   "held_median_collapses_k": float(np.median([t["collapses_k"] for t in held_t]))}
            gens.append(gen)
            line(gen)
            if gen["held_median_guided_k"] >= a.pass_mark:
                break
            parents = final
            pop = parents + [child(parents[c % len(parents)], g + 1, c, len(parents)) for c in range(a.size - len(parents))]
    if a.save and final:
        save_pool(final, rules, ROOT / a.save)
    return {"settings": settings(a), "parts": [list(p) for p in parts], "generations": gens}


def settings(a) -> dict:
    return {k: v for k, v in vars(a).items() if k not in ("jobs", "report_only")}


def med(ts: list[dict], key: str) -> float:
    """The median of `key` over `ts`, nan when no entry has it (results saved before a measure was added)."""
    vals = [t[key] for t in ts if key in t and np.isfinite(t[key])]
    return float(np.median(vals)) if vals else float("nan")


def line(gen: dict) -> None:
    alls, held = gen["all"], gen["held"]
    kept = [alls[i] for i in gen["kept"]]
    print(f"gen {gen['generation']:>3}: all guided/1k mean {np.mean([t['guided_k'] for t in alls]):.2f} "
          f"best {max(t['guided_k'] for t in alls):.2f}; kept median guided/1k {med(kept, 'guided_k'):.2f} "
          f"answered/1k {med(kept, 'answered_k'):.1f} ignored/1k {med(kept, 'ignored_k'):.0f} "
          f"knowing {med(kept, 'knowing'):.3f} lean {med(kept, 'lean'):.3f} approach/1k {med(kept, 'approach_k'):.1f} excess/1k {med(kept, 'excess_k'):.1f} near/1k {med(kept, 'near_excess_k'):.1f} eaten {med(kept, 'eaten_share'):.2f}; held-out median guided/1k "
          f"{gen['held_median_guided_k']:.2f} ignored/1k {gen['held_median_ignored_k']:.0f} "
          f"collapses/1k {gen['held_median_collapses_k']:.2f}", flush=True)


def summary(label: str, ts: list[dict]) -> None:
    keys = ("guided_k", "stumbled_k", "answered_k", "ignored_k", "worships_k", "knowing", "lean", "approach_k", "excess_k", "near_excess_k", "moves_k",
            "eaten_share", "collapses_k", "hunger_k", "stink_k", "stolen_k", "shared")
    print(f"{label:<6} median of {len(ts)} entries: " + " ".join(f"{k} {med(ts, k):.3g}" for k in keys)
          + f"; guided/1k range {min(t['guided_k'] for t in ts):.2f}-{max(t['guided_k'] for t in ts):.2f}")
    if ts and "lean_by_dist" in ts[0]:                     # U7: lean against its random null, by steps to the secret
        names = [f"{lo}" if hi == lo + 1 else f"{lo}-{hi - 1}" for lo, hi in zip(DIST_BINS, DIST_BINS[1:])] + [f"{DIST_BINS[-1]}+"]
        pooled = [sum(t["bin_moves"][b] for t in ts) for b in range(len(DIST_BINS))]
        print(f"{'':<6} lean / null by steps to the secret (median over entries; knower moves, all entries): " + "; ".join(
            f"{nm}: {np.nanmedian([t['lean_by_dist'][b] for t in ts]):.2f} / {np.nanmedian([t['null_by_dist'][b] for t in ts]):.2f} ({pooled[b]})"
            for b, nm in enumerate(names)))


def paired(floor: list[dict], best: list[dict], key: str) -> dict | None:
    """The floor-vs-best comparison by entry (the same brain on the same scenarios): entries where the best case's
    `key` is below the floor's, ties, the median of best / floor (entries with a floor of 0 left out) and the
    one-sided sign test of "better" (ties dropped). None when the rows lack `key` or every value is nan."""
    pairs = [(f[key], b[key]) for f, b in zip(floor, best) if key in f and f[key] == f[key] and b[key] == b[key]]
    if not pairs:
        return None
    better = sum(b < f for f, b in pairs)
    ties = sum(b == f for f, b in pairs)
    n = len(pairs) - ties
    p = sum(math.comb(n, k) for k in range(better, n + 1)) / 2 ** n if n else float("nan")
    ratios = [b / f for f, b in pairs if f > 0]
    return {"n": len(pairs), "better": better, "ties": ties, "p": p,
            "ratio": float(np.median(ratios)) if ratios else float("nan")}


def report(saved: dict) -> None:
    s = saved["settings"]
    print(f"PR prayer gym step {s['step']}, {s.get('world', 'posts')} world, {s['dims']}D, start {s.get('start') or s['pool']}, "
          f"{s['scenarios']} scenarios x {s['ticks']} ticks x {s['founders']} founders, "
          + (f"hunger x{s['scale']}, " if s.get("world", "posts") == "posts" else "the forager world's hunger, ")
          + f"max_secrets {s['secrets']}" + (f", piety held at {s['hold']}" if s["step"] == 1 else "")
          + (", every founder told the nearest secret (--reveal)" if s.get("reveal") else "")
          + (", fresh training seeds each generation" if s.get("fresh_seeds") else "")
          + f", mutation rate {s.get('rate')} scale {s.get('mut_scale')}"
          + (" in blocks (one axis or the prayer rows a child)" if s.get("blocks") else "")
          + (f"; best case prays blind at {s['blind_pray']}" if s.get("blind_pray") is not None else "")
          + (f"; best case follows {s['follow_axes']} axes" if s.get("follow_axes") is not None else "")
          + (f"; best case only steps toward a secret within {s['follow_near']} steps" if s.get("follow_near") is not None else "")
          + (f"; best case prays only while a food type's satiation is under {s['hungry']}" if s.get("hungry") is not None else "")
          + (f"; best case prays only while the lowest nutrient is under {s['hungry_nutrient']}" if s.get("hungry_nutrient") is not None else "")
          + ("; it worships only while fed (banking piety)" if s.get("bank") else ""))
    print("per 1,000 NPC-ticks: guided = secrets claimed by an NPC that knew them; knowing = share of NPC-ticks "
          f"knowing a secret; eaten = share of a guided claim's food gone {s['eat_window']} ticks later")
    if "floor" in saved:
        summary("floor", saved["floor"])
        summary("best", saved["best"])
        print(f"price check: Spearman(guided/1k, collapses/1k) across hall entries {saved['price_spearman']:.2f}")
        for key in ("collapses_k", "tracked_collapses_k"):
            p = paired(saved["floor"], saved["best"], key)
            if p:
                print(f"paired by entry, {key}: best below floor in {p['better']} of {p['n']} ({p['ties']} ties), "
                      f"median best/floor {p['ratio']:.2f}, one-sided sign test p {p['p']:.3f}")
        shares = [t["right_share"] for t in saved["best"] if t.get("right_share", float("nan")) == t.get("right_share")]
        if shares:
            print(f"best case's right share (guided claims rich in the claimer's lowest nutrient): median {np.median(shares):.2f}")
        return
    print(f"{s['size']} brains a generation, keep {s['keep']}, parts {s['parts']}, score {s.get('score', 'guided')}, "
          f"pass mark {s['pass_mark']} (held-out median guided)")
    for gen in saved["generations"]:
        line(gen)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, default=2)
    ap.add_argument("--world", default="posts", choices=("posts", "forager"),
                    help="posts: the Z halls' world (default); forager: the M2 forager world and halls (FORAGER_POOLS)")
    ap.add_argument("--step", type=int, default=1, choices=(1, 2), help="1: piety held; 2: worship first")
    ap.add_argument("--pool", default=None, help="default: the zero-food hall for --dims (pg_gym.POOLS)")
    ap.add_argument("--start", default=None, help="begin from this pool instead of the hall (e.g. a gym group); generations count from 0 again and reuse "
                         "the same keyed mutation draws, so a continuation's generation g is the g-th after --start")
    ap.add_argument("--entries", type=int, default=0, help="use only the first N hall entries (0: all)")
    ap.add_argument("--scale", type=float, default=0.6, help="hunger scale (pg_gym's)")
    ap.add_argument("--secrets", type=int, default=30, help="max_secrets in the gym world")
    ap.add_argument("--hold", type=float, default=1.0, help="step 1: founders' piety before every tick")
    ap.add_argument("--reveal", action="store_true",
                    help="follow first: every founder that knows no secret is told the nearest before each tick")
    ap.add_argument("--blind-pray", type=float, default=None, dest="blind_pray",
                    help="--calibrate: the best case prays with this chance a tick instead of reading the cooldown")
    ap.add_argument("--follow-axes", type=int, default=None, dest="follow_axes",
                    help="--calibrate: the best case walks toward a secret along the first k axes only (1..dims)")
    ap.add_argument("--follow-near", type=int, default=None, dest="follow_near",
                    help="--calibrate: the best case only steps toward a known secret within this many steps; the brain does the rest")
    ap.add_argument("--hungry", type=float, default=None,
                    help="--calibrate: the best case prays, worships and follows only while some food type's satiation (eaten lately, not hunger) is under this (0..1)")
    ap.add_argument("--hungry-nutrient", type=float, default=None, dest="hungry_nutrient",
                    help="--calibrate: the same, gated on hunger: only while the lowest nutrient is under this (0..1)")
    ap.add_argument("--bank", action="store_true",
                    help="--calibrate --hungry-nutrient: the best case worships only while fed and prays only while hungry")
    ap.add_argument("--scripted", type=int, default=None,
                    help="--calibrate: only the first k founders get the best case's script (the rest and top-ups are "
                         "the brain); their own collapses per 1,000 of their NPC-ticks are tracked in the floor too")
    ap.add_argument("--eat-window", type=int, default=CLAIM_EAT_TICKS, dest="eat_window")
    ap.add_argument("--parts", default="prayer", choices=("prayer", "moves", "worship"),
                    help="which weights mutate (the docstring's 'What changes')")
    ap.add_argument("--score", default="guided", choices=tuple(SCORES),
                    help="guided claims; approach: knowers' moves toward their secret minus away; excess: knowers' moves "
                         "closer minus each move's chance of that if random (per 1,000 NPC-ticks); near: excess within 1-3 steps (pays hovering there: RELATIONSHIPS 'Prayer')")
    ap.add_argument("--size", type=int, default=40, help="brains a generation")
    ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--generations", type=int, default=20)
    ap.add_argument("--pass-mark", type=float, default=10.0, dest="pass_mark",
                    help="held-out median guided claims per 1,000 NPC-ticks that ends the run")
    ap.add_argument("--blocks", action="store_true",
                    help="each child mutates one block: one axis's secret column (with --parts moves, its move rows too) or the prayer rows")
    ap.add_argument("--rate", type=float, default=0.3, help="chance a prayer weight mutates in a child")
    ap.add_argument("--mut-scale", type=float, default=0.5, dest="mut_scale")
    ap.add_argument("--scenarios", type=int, default=4)
    ap.add_argument("--fresh-seeds", action="store_true", dest="fresh_seeds",
                    help="new training seeds each generation, so a parent's lucky score isn't kept (fresh review U5)")
    ap.add_argument("--ticks", type=int, default=240, help="under adult_age (300): nobody works")
    ap.add_argument("--founders", type=int, default=30)
    ap.add_argument("--set", default="", help="extra rules, e.g. n_shrines=8")
    ap.add_argument("--calibrate", action="store_true", help="floor and best case on the held-out seeds")
    ap.add_argument("--smoke", action="store_true", help="3 entries, 6 brains, 2 generations, 2 scenarios, 60 ticks")
    ap.add_argument("--out", default=None)
    ap.add_argument("--save", default=None, help="snapshot folder for the last kept group")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    return ap


def main() -> None:
    from sim.config import parse_overrides
    ap = parser()
    a = ap.parse_args()
    if a.report_only:
        if not a.out:
            ap.error("--report-only needs --out")
        report(json.loads((ROOT / a.out).read_text()))
        return
    if not (a.smoke or a.out):
        ap.error("--out is needed (except with --smoke)")
    refuse_existing(ap, a.save)
    a.pool = a.pool or (FORAGER_POOLS if a.world == "forager" else POOLS)[a.dims]
    a.extra = parse_overrides(a.set) if a.set else {}
    if (a.blind_pray is not None or a.follow_axes is not None or a.follow_near is not None) and not a.calibrate:
        ap.error("--blind-pray, --follow-axes and --follow-near shape the best case: use them with --calibrate")
    if a.scripted is not None and not (a.calibrate and 0 < a.scripted <= a.founders):
        ap.error("--scripted shapes the best case: with --calibrate, 1..--founders")
    if a.hungry is not None and not (a.calibrate and 0.0 < a.hungry <= 1.0):
        ap.error("--hungry shapes the best case: with --calibrate, a satiation in (0, 1]")
    if a.hungry_nutrient is not None and not (a.calibrate and 0.0 < a.hungry_nutrient <= 1.0):
        ap.error("--hungry-nutrient shapes the best case: with --calibrate, a nutrient level in (0, 1]")
    if a.bank and (a.hungry_nutrient is None or a.step != 2):
        ap.error("--bank splits worship (fed) from prayer (hungry): with --hungry-nutrient and --step 2")
    if a.hungry is not None and a.hungry_nutrient is not None:
        ap.error("--hungry and --hungry-nutrient are two different gates: give one")
    if a.blind_pray is not None and not 0.0 <= a.blind_pray <= 1.0:
        ap.error("--blind-pray is a chance per tick, 0..1")
    if a.follow_axes is not None and not 1 <= a.follow_axes <= a.dims:
        ap.error("--follow-axes must be 1..dims")
    if a.follow_near is not None and a.follow_near < 1:
        ap.error("--follow-near is a number of steps, 1 or more")
    if a.follow_near is not None and (a.follow_axes is not None or a.blind_pray is not None or a.step == 2):
        ap.error("--follow-near hands everything but the last steps to the brain: not with --follow-axes, --blind-pray or --step 2")
    if a.parts == "worship" and (a.blocks or a.step != 2):
        ap.error("--parts worship is for step 2 without --blocks")
    if a.blocks and a.calibrate:
        ap.error("--blocks shapes the children of a gym run: not with --calibrate")
    if a.smoke:
        a.entries, a.size, a.keep, a.generations, a.scenarios, a.ticks = 3, 6, 2, 2, 2, 60
    saved = calibrate(a) if a.calibrate else run(a)
    if a.out:
        out = ROOT / a.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(saved, default=float))
    report(saved)


if __name__ == "__main__":
    main()

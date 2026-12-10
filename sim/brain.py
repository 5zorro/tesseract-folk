"""Tiny neural nets, Creatures-style.

Deliberately plain NumPy arrays with no ML framework, so a brain can be
saved to JSON and loaded by a ~30-line C++ forward pass in the 4D Miner mod.
"""
from __future__ import annotations

import numpy as np


class Brain:
    """inputs -> hidden (tanh) -> outputs. With 0 hidden units the net is linear:
    w1 and b1 are empty and w2 maps the inputs straight to the outputs (a
    baseline for "how much brain does this task need?", research 2026-11-06).

    `memory` is the NPC's memory net when Config.memory_slots is on
    (plan-memory-reaction MR2): a second Brain on the same inputs that manages
    the memory slots. It's part of the genome: mutated, crossed over, saved and
    checked with the forager, so a hall-of-fame entry holds both nets.

    `worker` is the NPC's worker net when Config.worker_net is on (plan-occupations
    O3): the forager's shape, the same inputs; it picks the actions from
    worker_lead_ticks before the NPC's shift until the shift ends. Part of the
    genome like the memory net; it has no memory net of its own (the forager's
    keeps running) and its memory outputs are unused."""

    def __init__(self, w1: np.ndarray, b1: np.ndarray, w2: np.ndarray, b2: np.ndarray,
                 memory: "Brain | None" = None, worker: "Brain | None" = None):
        self.w1, self.b1, self.w2, self.b2 = w1, b1, w2, b2
        self.memory = memory
        self.worker = worker

    @property
    def n_in(self) -> int:
        return self.w1.shape[1]

    @property
    def n_hidden(self) -> int:
        return self.w1.shape[0]

    @property
    def n_out(self) -> int:
        return self.w2.shape[0]

    @staticmethod
    def w2_width(n_in: int, n_hidden: int) -> int:
        """Columns of w2: the hidden units, or the inputs when there are none."""
        return n_hidden if n_hidden > 0 else n_in

    @property
    def n_params(self) -> int:
        """Weights in the genome (the memory and worker nets' too)."""
        return (self.own_params + (self.memory.n_params if self.memory else 0)
                + (self.worker.n_params if self.worker else 0))

    @property
    def own_params(self) -> int:
        """Weights in this net alone (a forager without its memory net)."""
        return sum(a.size for a in self._arrays())

    def _arrays(self):
        return (self.w1, self.b1, self.w2, self.b2)

    def check(self, n_in: int, n_hidden: int, n_out: int, memory: tuple | None = None,
              worker: bool = False) -> None:
        """Raise ValueError unless every array has exactly the expected shape and
        only finite weights. Brains can come from shared files, and JSON happily
        loads NaN and Infinity (docs/SAFETY.md §4). `memory`: the memory net's
        (n_in, n_hidden, n_out), or None when the world has no memory slots;
        `worker`: whether the world's brains carry a worker net (the forager's shape)."""
        if (memory is None) != (self.memory is None):
            raise ValueError("brain has a memory net but this world has no memory slots" if memory is None
                             else "brain lacks the memory net this world's memory slots need")
        if memory is not None:
            self.memory.check(*memory)
        if worker != (self.worker is not None):
            raise ValueError("brain lacks the worker net this world needs" if worker
                             else "brain has a worker net but this world has none")
        if worker:
            if self.worker.memory is not None or self.worker.worker is not None:
                raise ValueError("a worker net can't have nets of its own")
            self.worker.check(n_in, n_hidden, n_out)
        expected = {"w1": (n_hidden, n_in), "b1": (n_hidden,),
                    "w2": (n_out, self.w2_width(n_in, n_hidden)), "b2": (n_out,)}
        for (name, shape), a in zip(expected.items(), self._arrays()):
            if a.shape != shape:
                raise ValueError(f"brain {name} has shape {a.shape}, expected {shape}")
            if not np.isfinite(a).all():
                raise ValueError(f"brain {name} contains NaN or infinite weights")

    @classmethod
    def random(cls, n_in: int, n_hidden: int, n_out: int, rng: np.random.Generator) -> "Brain":
        width = cls.w2_width(n_in, n_hidden)
        return cls(
            rng.normal(0.0, 1.0 / np.sqrt(n_in), (n_hidden, n_in)),
            np.zeros(n_hidden),
            rng.normal(0.0, 1.0 / np.sqrt(width), (n_out, width)),
            np.zeros(n_out),
        )

    def widen(self, n_in: int) -> "Brain":
        """The same brain with zero-weight inputs appended up to n_in: it behaves
        exactly as before until mutation gives the new inputs weight (a warm start,
        Net2Net-style; plan-memory-reaction MR1). A memory net is widened too."""
        extra = n_in - self.n_in
        if extra < 0:
            raise ValueError(f"can't widen a brain of {self.n_in} inputs to {n_in}")
        return self.insert_inputs([self.n_in] * extra)

    def grow_hidden(self, n_hidden: int, rng: np.random.Generator) -> "Brain":
        """The same brain with hidden units appended up to n_hidden: small random incoming
        weights (Brain.random's scale), zero biases and zero outgoing weights, so the outputs
        are exactly as before until mutation gives the new units a say (Net2Net's idea, Chen
        et al. 2016; plan-brain-size BS1). A worker net (the forager's shape) grows too; a
        memory net keeps its own width (`memory_net_hidden`). A linear brain (no hidden
        layer) can't grow without changing what it does, nor can a brain shrink: both raise."""
        extra = n_hidden - self.n_hidden
        if extra < 0:
            raise ValueError(f"can't shrink a brain of {self.n_hidden} hidden units to {n_hidden}")
        if extra and not self.n_hidden:
            raise ValueError("can't grow a hidden layer on a linear brain (it reads its inputs directly)")
        worker = self.worker.grow_hidden(n_hidden, rng) if self.worker else None
        if not extra:
            return Brain(self.w1.copy(), self.b1.copy(), self.w2.copy(), self.b2.copy(), self.memory, worker)
        new = rng.normal(0.0, 1.0 / np.sqrt(self.n_in), (extra, self.n_in)).astype(self.w1.dtype)
        return Brain(np.concatenate([self.w1, new]), np.concatenate([self.b1, np.zeros(extra, self.b1.dtype)]),
                     np.concatenate([self.w2, np.zeros((self.n_out, extra), self.w2.dtype)], axis=1),
                     self.b2.copy(), self.memory, worker)

    def insert_inputs(self, at: list[int]) -> "Brain":
        """The same brain with zero-weight inputs inserted before the old input
        indices `at` (numpy.insert's rule; repeat an index to insert several
        there). Like `widen`, it behaves exactly as before; a memory net (same
        inputs) gains them too."""
        if self.n_hidden:
            w1, w2 = np.insert(self.w1, at, 0.0, axis=1), self.w2.copy()
        else:                                   # linear: w2 reads the inputs directly
            w1 = self.w1.reshape(0, self.n_in + len(at))
            w2 = np.insert(self.w2, at, 0.0, axis=1)
        return Brain(w1, self.b1.copy(), w2, self.b2.copy(),
                     self.memory.insert_inputs(at) if self.memory else None,
                     self.worker.insert_inputs(at) if self.worker else None)

    def add_output(self, bias: float, at: int | None = None) -> "Brain":
        """The same brain with one more output row at index `at` (default: last):
        zero weights and `bias`, so it changes the other outputs' odds only
        through its own (low) logit until mutation gives it weight (a warm start
        for a new action; the actions come before the memory outputs). A worker
        net (the forager's outputs) gains the same row."""
        at = self.n_out if at is None else at
        w2 = np.insert(self.w2, at, np.zeros(self.w2.shape[1], self.w2.dtype), axis=0)
        b2 = np.insert(self.b2, at, np.asarray(bias, self.b2.dtype))
        return Brain(self.w1.copy(), self.b1.copy(), w2, b2, self.memory,
                     self.worker.add_output(bias, at) if self.worker else None)

    def with_memory(self, memory: "Brain | None") -> "Brain":
        """This forager with another memory net (or none)."""
        return Brain(self.w1, self.b1, self.w2, self.b2, memory, self.worker)

    def with_worker(self, worker: "Brain | None") -> "Brain":
        """This forager with another worker net (or none)."""
        return Brain(self.w1, self.b1, self.w2, self.b2, self.memory, worker)

    def split_worker(self) -> "Brain":
        """This brain with a worker net that is an exact copy of its forager (O3's
        warm start: the worker acts exactly as the forager did until mutation
        makes it its own)."""
        return self.with_worker(Brain(self.w1.copy(), self.b1.copy(), self.w2.copy(), self.b2.copy()))

    def forward(self, x: np.ndarray) -> np.ndarray:
        hidden = np.tanh(self.w1 @ x + self.b1) if self.w1.shape[0] else x
        return self.w2 @ hidden + self.b2

    def mutation_rate(self, rate: float, per_birth: float) -> float:
        """This net's chance per weight: `rate`, or `per_birth` / its own weight count
        when per_birth > 0 (the same number of mutated weights per child at any
        brain size). Each net has its own budget: a memory net doesn't thin the
        forager's mutations (see `memory_rate`)."""
        if not (np.isfinite(per_birth) and per_birth >= 0):
            raise ValueError(f"mutations_per_birth must be a number >= 0, got {per_birth!r}")
        return min(1.0, per_birth / self.own_params) if per_birth > 0 else rate

    def memory_rate(self, rate: float, per_birth: float) -> float | None:
        """The memory net's chance per weight for a child whose forager mutates at
        `rate` (lineage factor included): the same expected number of mutated
        weights as the forager when per_birth > 0, else the same rate. None
        without a memory net."""
        if self.memory is None:
            return None
        return min(1.0, rate * self.own_params / self.memory.n_params) if per_birth > 0 else rate

    def expected_mutations(self, rate: float, memory_rate: float | None = None,
                           frozen: bool = False) -> float:
        """Expected mutated weights per child at these rates, every net (`frozen`:
        the forager and its memory net don't mutate). The worker net mutates at
        `rate`: it has the forager's shape, so that is its own budget too."""
        mine = 0.0 if frozen else rate * self.own_params
        if self.memory is not None and not frozen:
            mine += (rate if memory_rate is None else memory_rate) * self.memory.n_params
        if self.worker is not None:
            mine += rate * self.worker.n_params
        return mine

    def mutate(self, rate: float, scale: float, rng: np.random.Generator,
               memory_rate: float | None = None, frozen: bool = False) -> "Brain":
        """The memory net mutates at `memory_rate` (default: `rate`), after the
        forager (its draws come last, so a forager's mutations are the same with
        or without one); the worker net at `rate` (the forager's shape, so the
        forager's budget), last of all. `frozen` (Config.freeze_forager): the forager and its memory net keep
        their weights, but their draws are still made, so the worker's draws are
        the same frozen or not."""
        new = []
        for a in self._arrays():
            mask = rng.random(a.shape) < rate
            step = rng.normal(0.0, scale, a.shape)
            new.append(a.copy() if frozen else a + mask * step)
        memory = None
        if self.memory is not None:
            memory = self.memory.mutate(rate if memory_rate is None else memory_rate, scale, rng, frozen=frozen)
        worker = None
        if self.worker is not None:
            worker = self.worker.mutate(rate, scale, rng)
        return Brain(*new, memory, worker)

    @staticmethod
    def crossover(a: "Brain", b: "Brain", rng: np.random.Generator, frozen: bool = False) -> "Brain":
        """Each weight from either parent (a fair coin per weight). `frozen`
        (Config.freeze_forager): the child takes `a`'s forager and memory net whole,
        so no new forager arises; only the worker nets cross. The coins are still
        drawn, so the worker's draws are the same frozen or not."""
        if (a.memory is None) != (b.memory is None):
            raise ValueError("can't cross a brain that has a memory net with one that hasn't")
        if (a.worker is None) != (b.worker is None):
            raise ValueError("can't cross a brain that has a worker net with one that hasn't")
        new = []
        for x, y in zip(a._arrays(), b._arrays()):
            mask = rng.random(x.shape) < 0.5
            new.append(x.copy() if frozen else np.where(mask, x, y))
        memory = Brain.crossover(a.memory, b.memory, rng, frozen) if a.memory else None
        worker = Brain.crossover(a.worker, b.worker, rng) if a.worker else None   # drawn last
        return Brain(*new, memory, worker)

    def to_dict(self) -> dict:
        d = {
            "n_in": self.n_in,
            "n_hidden": self.n_hidden,
            "n_out": self.n_out,
            "w1": self.w1.tolist(),
            "b1": self.b1.tolist(),
            "w2": self.w2.tolist(),
            "b2": self.b2.tolist(),
        }
        if self.memory is not None:
            d["memory"] = self.memory.to_dict()
        if self.worker is not None:
            d["worker"] = self.worker.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: dict, _depth: int = 0) -> "Brain":
        w1, b1, w2, b2 = (np.asarray(data[k], dtype=float) for k in ("w1", "b1", "w2", "b2"))
        if w1.size == 0:                    # no hidden layer: JSON's [] loses the shape
            w1 = w1.reshape(0, int(data.get("n_in", w2.shape[1] if w2.ndim == 2 else 0)))
        memory = worker = None
        if data.get("memory") is not None:
            if _depth:                      # a memory net has no memory net of its own
                raise ValueError("a memory net can't have its own memory net")
            memory = cls.from_dict(data["memory"], _depth + 1)
        if data.get("worker") is not None:
            if _depth:                      # nor a worker net (nor a worker net its own nets)
                raise ValueError("a sub-net can't have its own worker net")
            worker = cls.from_dict(data["worker"], _depth + 1)
        return cls(w1, b1, w2, b2, memory, worker)

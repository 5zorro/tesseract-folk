"""Write the test vectors the native core is checked against (core/README.md, "Parity").

The Python sim is the oracle. For each brain this writes its JSON (as Python
saves it) and, for a handful of inputs per net, the bit patterns of:
- every weight, in the order w1, b1, w2, b2 (tier a: the loader parses exactly);
- the hidden pre-activations and the output layer fed Python's own tanh values,
  from a plain Python loop in the core's order (tier b: bit-exact arithmetic);
- NumPy's `Brain.forward` outputs (tier c: within a stated error bound).
It also writes number tokens with Python's parse of each (edge cases), and
brain texts with Python's verdict (load and check) next to the core's expected
verdict, with the reason wherever the core is deliberately stricter.

Expected values go in a plain text file, `cases.txt`, so the C++ test reads them
without the JSON parser it is testing. Saved pools (snapshots/, local only) are
used when present; random brains of every shape always are.

    .venv/Scripts/python.exe core/tools/make_vectors.py [--out core/build/vectors]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sim.brain import Brain  # noqa: E402

POOLS = ("z3-best-2d", "z5-best-4d")   # the 2D and 4D halls the plans use (relay items Z3, Z5)
SEED = 20261205
NETS = (("forager", 0), ("memory", 1), ("worker", 2))   # TF_NET_* in core/include/tf_core.h


def bits(x: float) -> str:
    return format(struct.unpack("<Q", struct.pack("<d", float(x)))[0], "016x")


def row(values) -> str:
    return " ".join(bits(v) for v in values)


def plain_pre(net: Brain, x: list[float]) -> list[float]:
    """Hidden pre-activations in the core's order: ascending k, bias added last."""
    pre = []
    for j in range(net.n_hidden):
        acc = 0.0
        for k in range(net.n_in):
            acc = acc + float(net.w1[j, k]) * x[k]
        pre.append(acc + float(net.b1[j]))
    return pre


def plain_out(net: Brain, h: list[float]) -> list[float]:
    out = []
    for i in range(net.n_out):
        acc = 0.0
        for j in range(len(h)):
            acc = acc + float(net.w2[i, j]) * h[j]
        out.append(acc + float(net.b2[i]))
    return out


def inputs_for(n_in: int, rng: np.random.Generator) -> list[list[float]]:
    return [
        [0.0] * n_in,
        rng.normal(0.0, 1.0, n_in).tolist(),
        (rng.normal(0.0, 1.0, n_in) * 0.1).tolist(),
        (rng.normal(0.0, 1.0, n_in) * 10.0).tolist(),     # saturates tanh
        rng.random(n_in).tolist(),                         # sense-like: 0..1
        (rng.normal(0.0, 1.0, n_in) * 1e-310).tolist(),    # subnormal inputs
    ]


def write_case(lines: list[str], name: str, brain_file: str, brain: Brain, rng: np.random.Generator) -> None:
    lines.append(f"case {name} {brain_file}")
    nets = {"forager": brain, "memory": brain.memory, "worker": brain.worker}
    for label, idx in NETS:
        net = nets[label]
        if net is None:
            continue
        lines.append(f"net {idx} {net.n_in} {net.n_hidden} {net.n_out}")
        weights = np.concatenate([a.ravel() for a in (net.w1, net.b1, net.w2, net.b2)])
        lines.append(f"weights {weights.size} {row(weights)}")
        for x in inputs_for(net.n_in, rng):
            lines.append(f"input {row(x)}")
            if net.n_hidden:
                pre = plain_pre(net, x)
                hidden = [math.tanh(p) for p in pre]
                lines.append(f"pre {row(pre)}")
                lines.append(f"hidden {row(hidden)}")
                lines.append(f"plain {row(plain_out(net, hidden))}")
            else:
                lines.append(f"plain {row(plain_out(net, x))}")
            lines.append(f"numpy {row(net.forward(np.asarray(x, dtype=float)))}")
        lines.append("endnet")
    lines.append("endcase")


def random_brains(rng: np.random.Generator) -> dict[str, Brain]:
    def r(n_in, n_hidden, n_out):
        return Brain.random(n_in, n_hidden, n_out, rng)
    big = r(25, 10, 7)
    big = Brain(big.w1 * 50.0, big.b1 + 3.0, big.w2 * 50.0, big.b2)   # far into tanh's flat tails
    return {
        "rand-plain": r(20, 8, 6),
        "rand-linear": r(12, 0, 5),
        "rand-memory": r(40, 16, 10).with_memory(r(40, 6, 4)),
        "rand-worker": r(30, 12, 9).with_worker(r(30, 12, 9)),
        "rand-all": r(99, 16, 17).with_memory(r(99, 8, 4)).with_worker(r(99, 16, 17)),
        "rand-linear-all": r(7, 0, 3).with_memory(r(7, 0, 2)).with_worker(r(7, 0, 3)),
        "rand-saturated": big,
    }


# Number tokens and what Python's json makes of each (tier a's edge cases; the
# expert's table plus classic rounding traps).
EDGE_TOKENS = [
    "0", "-0", "-0.0", "1", "1E5", "1e+5", "1e-5", "0.1", "-2.5e-3",
    "0.1000000000000000055511151231257827021181583404541015625",
    "9007199254740993", "2.2250738585072011e-308", "2.2250738585072014e-308",
    "4.9406564584124654e-324", "5e-324", "2.4703282292062327e-324", "2.4703282292062328e-324",
    "1e-400", "-1e-400", "1.7976931348623157e308", "1.7976931348623158e308", "1e309", "-1e309",
    "123456789012345678901234567890", "0.0000000000000000000000000000001e-290",
    "NaN", "Infinity", "-Infinity",
]


def edge_lines() -> list[str]:
    out = []
    for tok in EDGE_TOKENS:
        x = json.loads(tok)
        out.append(f"edge {tok} {bits(x) if math.isfinite(x) else 'nonfinite'}")
    return out


ESCAPES = r'\"\\\/\b\f\n\r\t' + ''.join(chr(92) + 'u' + h for h in ('0041', '00e9', 'd83d', 'de00'))   # JSON escapes as written in a file (built so no tool or editor turns them into characters)


def python_accepts(raw: bytes) -> bool:
    """Python's verdict: the sim's load path (text, json, Brain.from_dict) plus Brain.check."""
    try:
        b = Brain.from_dict(json.loads(raw.decode("utf-8")))
        memory = (b.n_in, b.memory.n_hidden, b.memory.n_out) if b.memory is not None else None
        b.check(b.n_in, b.n_hidden, b.n_out, memory=memory, worker=b.worker is not None)
        return True
    except Exception:   # any failure is a rejection; which one doesn't matter here
        return False


def loader_cases(rng: np.random.Generator) -> list[tuple[str, bytes, str]]:
    """(name, text, why the core differs or ''). Built from one small valid brain."""
    base = Brain.random(3, 2, 2, rng).with_memory(Brain.random(3, 2, 1, rng)).with_worker(Brain.random(3, 2, 2, rng))
    d0 = base.to_dict()

    def text(d) -> bytes:
        return json.dumps(d).encode("utf-8")

    def edit(fn):
        d = json.loads(json.dumps(d0))
        fn(d)
        return text(d)

    def setp(path, value):
        def fn(d):
            *head, last = path
            for p in head:
                d = d[p]
            d[last] = value
        return fn

    def delp(key):
        return lambda d: d.pop(key)

    good = text(d0).decode()
    deep = "[" * 40 + "]" * 40
    wide_hidden = Brain.random(1, 1100, 1, rng).to_dict()
    cases = [
        ("valid", text(d0), ""),
        ("valid-no-subnets", edit(lambda d: (d.pop("memory"), d.pop("worker"))), ""),
        ("valid-memory-null", edit(setp(["memory"], None)), ""),
        ("valid-unknown-key", edit(setp(["note"], "kept by neither")), ""),
        ("valid-linear", text(Brain.random(4, 0, 2, rng).to_dict()), ""),
        ("valid-lone-surrogate-key", good.replace('{"n_in"', '{"\\ud800": 1, "n_in"', 1).encode(), ""),
        # every escape, a surrogate pair, and raw 2-, 3- and 4-byte UTF-8, in a key the brain ignores
        ("valid-escapes-utf8-key", good.replace(
            '{"n_in"', '{"' + ESCAPES + ' é€\U0001f600": 1, "n_in"', 1).encode("utf-8"), ""),
        ("weights-past-limit", edit(lambda d: d.update(n_in=4096, n_hidden=1024)),   # each size within its own limit
         "declared sizes whose weights pass TF_MAX_NET_WEIGHTS: Python ignores the declared sizes"),
        ("nan-weight", edit(setp(["w1", 0, 0], float("nan"))), ""),
        ("inf-bias", edit(setp(["b2", 1], float("inf"))), ""),
        ("overflow-weight", edit(setp(["b1", 0], 0.125)).replace(b"0.125", b"1e309", 1), ""),
        ("null-weight", edit(setp(["b1", 0], None)), ""),
        ("short-row", edit(lambda d: d["w1"][0].pop()), ""),
        ("extra-row", edit(lambda d: d["w1"].append([0.0, 0.0, 0.0])), ""),
        ("b1-too-long", edit(lambda d: d["b1"].append(0.0)), ""),
        ("missing-b2", edit(delp("b2")), ""),
        ("w1-empty-but-hidden", edit(setp(["w1"], [])), ""),
        ("memory-has-memory", edit(setp(["memory", "memory"], json.loads(json.dumps(d0["memory"])))), ""),
        ("worker-wrong-shape", edit(setp(["worker"], Brain.random(3, 3, 2, rng).to_dict())), ""),
        ("memory-wrong-inputs", edit(setp(["memory"], Brain.random(4, 2, 1, rng).to_dict())), ""),
        ("top-level-array", b"[" + text(d0) + b"]", ""),
        ("empty-object", b"{}", ""),
        ("trailing-garbage", text(d0) + b" x", ""),
        ("bom", b"\xef\xbb\xbf" + text(d0), ""),
        ("control-char-in-key", good.replace('{"n_in"', '{"a\x01b": 1, "n_in"', 1).encode(), ""),
        ("invalid-utf8", good.replace('{"n_in"', '{"a\udcffb": 1, "n_in"', 1).encode("utf-8", "surrogateescape"), ""),
        ("truncated", text(d0)[:-7], ""),
        # Deliberately stricter than Python (core/README.md lists these):
        ("string-weight", edit(setp(["b1", 0], "1.5")),
         "a quoted number: NumPy converts it, the core wants a JSON number"),
        ("bool-weight", edit(setp(["b1", 0], True)),
         "true as a weight: NumPy makes it 1.0, the core wants a JSON number"),
        ("duplicate-key", good.replace('"b2": [', '"b2": [0.0, 0.0], "b2": [', 1).encode(),
         "a key twice: Python keeps the last, the core refuses to guess"),
        ("n-in-mismatch", edit(setp(["n_in"], 5)),
         "n_in disagrees with w1: Python ignores n_in when w1 has rows, the core checks it"),
        ("n-in-missing", edit(delp("n_in")),
         "n_in missing: Python needs it only for a linear net, the core always"),
        ("deep-unknown-key", good.replace('{"n_in"', '{"x": ' + deep + ', "n_in"', 1).encode(),
         "nesting past TF_MAX_DEPTH (32) in a key the brain doesn't use: Python allows ~1000"),
        ("hidden-past-limit", text(wide_hidden),
         "n_hidden 1100 > TF_MAX_HIDDEN (1024): a core limit, not a Python one"),
    ]
    return cases


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "core" / "build" / "vectors"))
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        # Only ever delete an earlier output of this script (a mistyped --out must not wipe a folder).
        if not (out / "cases.txt").is_file():
            sys.exit(f"{out} exists and holds no cases.txt: not deleting it; pick an empty or earlier --out")
        shutil.rmtree(out)
    (out / "brains").mkdir(parents=True)
    (out / "loader").mkdir()
    rng = np.random.default_rng(SEED)
    lines = [f"# written by core/tools/make_vectors.py, seed {SEED}; numbers are IEEE double bit patterns in hex"]
    lines += edge_lines()

    for name, brain in random_brains(rng).items():
        f = f"brains/{name}.json"
        (out / f).write_text(json.dumps(brain.to_dict()))
        write_case(lines, name, f, brain, rng)

    used = []
    for pool in POOLS:
        state_path = ROOT / "snapshots" / pool / "state.json"
        if not state_path.exists():
            print(f"skipped pool {pool}: {state_path} not found (snapshots are local only)")
            continue
        state = json.loads(state_path.read_text())
        shutil.copyfile(state_path, out / f"{pool}.state.json")
        hall = state["hall_of_fame"]
        lines.append(f"pool {pool}.state.json {len(hall)} pool-{pool}")
        for i, entry in enumerate(hall):
            f = f"brains/pool-{pool}-{i}.json"
            (out / f).write_text(json.dumps(entry["brain"]))
            write_case(lines, f"pool-{pool}-{i}", f, Brain.from_dict(entry["brain"]), rng)
        used.append(f"{pool} ({len(hall)} brains)")

    stricter = 0
    for name, raw, why in loader_cases(rng):
        f = f"loader/{name}.json"
        (out / f).write_bytes(raw)
        py = python_accepts(raw)
        core = py and not why
        if why:
            assert py, f"loader case {name} is meant to show the core stricter, but Python rejects it too"
            stricter += 1
        lines.append(f"loader {f} {int(py)} {int(core)} {why.replace(' ', '_') or '-'}")

    (out / "cases.txt").write_text("\n".join(lines) + "\n")
    print(f"wrote {out / 'cases.txt'}: pools {', '.join(used) or 'none'}; "
          f"{len(EDGE_TOKENS)} number tokens; loader cases: {stricter} where the core is stricter")


if __name__ == "__main__":
    main()

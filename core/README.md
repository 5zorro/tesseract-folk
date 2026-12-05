# Native core

The rules of Tesseract Folk, ported to a small native library with a plain C interface, so
almost any game can call it (`docs/DESIGN.md` section 13; `docs/host-interface.md`). C++
inside, C outside. The Python sim stays the oracle: every result here is checked against it.

**Step 1 (ROADMAP M11 step 1, relay item N1, 2026-12-05): the brain.** Load one brain from
the JSON that Python's `Brain.to_dict` writes (`sim/brain.py`) and run its forward pass, for
the forager and its memory and worker nets. Nothing else is ported yet.

| File | What it does |
|---|---|
| `include/tf_core.h` | The C interface: codes, limits, ownership and threading rules |
| `src/json.hpp`, `src/json.cpp` | A strict JSON parser for untrusted input |
| `src/brain.hpp`, `src/brain.cpp` | The brain loader (shapes, limits, NaN) and the forward pass |
| `src/c_api.cpp` | The C functions: argument checks, error text, no exception escapes |
| `tests/test_core.cpp` | Parity with Python, the interface's contract, loader verdicts |
| `tests/header_check.c` | The header compiled and called as C99 |
| `fuzz/fuzz_brain.cpp` | The fuzz target (libFuzzer's shape) |
| `fuzz/driver.cpp` | A fuzz driver for g++ (no libFuzzer): corpus, then mutations for a set time |
| `tools/make_vectors.py` | Writes the Python oracle's test vectors |
| `run_tests.sh` | Builds twice (sanitizers; plain -O2), tests both, fuzzes |

## Running it

Built and tested in WSL Ubuntu (g++ 13, cmake 3.28); there is no Windows build yet (it comes
with the 4D Miner DLL). From the repo root:

```
.venv/Scripts/python.exe core/tools/make_vectors.py
wsl.exe -d Ubuntu -- bash core/run_tests.sh
```

`FUZZ_SECONDS=300` sets the fuzz time (default 120); `COVERAGE=1` adds a gcov build that
reports which lines of `src/` the fuzz driver reached. Output goes to `core/build/`
(gitignored); `wsl.exe` starts in the current folder, so run both from the repo root. The vectors use the saved halls `snapshots/z3-best-2d` and `z5-best-4d` when
they exist (snapshots are local only) and random brains of every shape always.

## The interface in one paragraph

`tf_brain_load_json(buf, len, &brain, err, errlen)` makes a brain or returns a code (`TF_E_*`)
with `brain` set to NULL and a short message that never quotes the input.
`tf_brain_shape(brain, net, ...)` and `tf_brain_forward(brain, net, in, n_in, out, n_out)`
take the net by number (`TF_NET_FORAGER`, `TF_NET_MEMORY`, `TF_NET_WORKER`), so no pointer
into a brain is ever handed out; `tf_brain_free` destroys it. The caller owns every buffer;
the core keeps no global state, so one brain can be read by many threads. Forward allocates
nothing. These rules follow the C memory-safety expert (its notes, `experts/c-memory-safety/notes.md`
section 6, item 12, are kept local, not in the public repository), consulted before writing.

## Parity with Python

The expert's three tiers, each checked by `tests/test_core.cpp` from bit patterns that
`make_vectors.py` writes into a plain text file (not read through the parser being tested):

- **a. Loading is exact:** every weight the core parses has the same 64 bits as Python's.
- **b. The arithmetic is exact:** the hidden layer's sums, and the output layer fed Python's
  own tanh values, are bit-identical to a plain Python loop doing the same operations in the
  same order (ascending input index, bias added last). This needs no fused multiply-add:
  the build pins `-ffp-contract=off` and never uses `-ffast-math` or `-march=native`.
- **c. The forward pass is close:** the full pass is within a rounding-error bound of NumPy's
  `Brain.forward` (which sums in OpenBLAS's order). Not bit-exact, because NumPy's summation
  order differs and C libraries' `tanh` differ in the last bits (DESIGN 13: no promise of
  bit-identical results across platforms).

Measured 2026-12-05 (the predictions and their results are in the maintainer's local log), 47 brains (the 20 of each saved hall, 7
random shapes including memory, worker and no-hidden-layer nets), 6 inputs per net, both
builds: a and b exact everywhere; c's largest gap 4.3e-14 (3.1e-14 on the saved halls),
at most 0.073 of the bound. glibc's `tanh` and Windows Python's `math.tanh` differ on 24% of
values, by at most 2 ulp.

**Cost** (printed by `tf_test`, the 4D hall's first brain, 131 inputs, 16 hidden, 21 outputs,
WSL on 5zorro's PC, 2026-12-05): a forward pass 1.7 us and loading its 50 KB file 120 us in
the -O2 build (4.4 us and 1.5 ms under the sanitizers). Not yet timed: a load near the 16 MiB
limit (the parse tree can reach ~800,000 values).

## Where the loader differs from Python

The loader accepts what Python's load path (`json.loads`, `Brain.from_dict`, `Brain.check`)
accepts, except where it is deliberately stricter. Each of these is a case in
`tools/make_vectors.py` with Python's verdict beside the core's:

- a weight written as a string (`"1.5"`) or `true`: NumPy converts it; the core wants a number;
- a key twice in one object: Python keeps the last; the core refuses to guess;
- `n_in`, `n_hidden`, `n_out` must be present and match the arrays (Python ignores them,
  except `n_in` for a net with no hidden layer), and the weights they declare must be within
  the limit below;
- the limits in `tf_core.h`: 16 MiB of text, nesting 32 deep, 4,096 inputs, 1,024 hidden
  units, 1,024 outputs, 262,144 weights per net (today's largest net: 131 inputs, 16 hidden,
  21 outputs, ~2,400 weights), number tokens of at most 64 characters;
- text must be UTF-8 (Python's own reading depends on the machine's locale).

Python's own quirks the core copies: NaN, Infinity and numbers past a double's range parse,
and the brain then rejects them; numbers too small for a double become zero; the token `-0`
is +0.0 (Python reads it as an integer); a `memory` or `worker` of `null` means none;
unknown keys are ignored.

## Review against the expert's checklist (notes section 2), 2026-12-05

| # | Check | Here |
|---|---|---|
| 1 | Who owns each pointer | Stated in `tf_core.h`; nothing borrowed is handed out (nets by number) |
| 2 | Exceptions crossing the interface | Every function `noexcept`; load catches `bad_alloc` (as `TF_E_NOMEM`) and everything else, forward everything; shape and free can't throw |
| 3 | Pointer plus length, checked | `buf`/`len`, `in`/`n_in`, `out`/`n_out`, `err`/`errlen`; lengths must equal the shape |
| 4 | Sizes from input checked before use | Size fields range-checked as doubles before the cast; weight counts with checked multiply and add; no buffer sized from a declared number before the limits pass |
| 5 | Signed/unsigned | Builds clean with `-Wconversion -Wsign-conversion -Werror` |
| 6 | Pointers held while a container grows | The parser holds a reference to the newest item only while that item is parsed; key pointers are taken after the object is complete |
| 7 | Reads before writes, partly built objects | `*out` and `err[0]` cleared first; a brain is built in a `unique_ptr` and released only on success |
| 8 | Global state, threads | None in the core; contract in the header |
| 9 | Parser limits, NaN, duplicates, fuzzing | All limited; non-finite weights rejected; duplicate keys rejected; fuzzed (below) |
| 10 | Format strings | Literals only |
| 11 | Flags, floating-point model | `-Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -Wformat=2 -Wnull-dereference -Wold-style-cast -Werror`, `-ffp-contract=off`; the -O1 sanitizer build and the -O2 build pass the same tests |
| 12 | Sanitizers, platforms | ASan + UBSan (with float-cast-overflow, no recovery) on g++/Linux; confirmed to fire in this toolchain. Not yet: MSVC, MemorySanitizer (Clang only), CI (see "Not yet") |
| 13 | Do the tests reach the risky code | Fuzz driver alone (gcov, `COVERAGE=1`, 300 s, after the review's fixes, 2026-12-05): 99.6% of `json.cpp`'s lines, 100% of `brain.cpp`'s, 82% of `c_api.cpp`'s (the rest: null-argument and catch paths, which `test_core.cpp` covers). The same run: 1,056,192 mutated inputs, 33,650 of them valid brains, no crash or sanitizer report (logs kept local) |
| 14 | New code first | All of it is new |

## Not yet

- **A Windows/MSVC build** (for the 4D Miner DLL). Two things block it, each marked at the
  spot: `brain.cpp` uses GCC/Clang's `__builtin_mul_overflow`/`__builtin_add_overflow`
  (needs a portable checked multiply), and `CMakeLists.txt` sets GCC/Clang flags only. MSVC
  has ASan but no UBSan.
- **MemorySanitizer** (uninitialized reads; Clang only) and **CI**: nothing runs these tests
  automatically yet.
- **libFuzzer**: `fuzz/fuzz_brain.cpp` is in its shape, so a Clang build can use it unchanged.

Not guarded here (by design, stated in the header): a stale or double-freed handle (the
host's bug; handles with generations can come with worlds), and NaN inputs (they give NaN
outputs).

#!/usr/bin/env bash
# Build the native core twice and test both (run in WSL Ubuntu from the repo root,
# after `.venv/Scripts/python.exe core/tools/make_vectors.py` on Windows):
#   1. sanitizer build (ASan + UBSan, -O1): the parity and contract tests, then the
#      fuzz driver for FUZZ_SECONDS (default 120);
#   2. plain -O2 build: the same parity and contract tests.
# COVERAGE=1 adds a gcov build that runs the fuzz driver alone and prints line
# coverage of the core's sources (what the fuzzing reached).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
vectors="$here/build/vectors"
fuzz_seconds="${FUZZ_SECONDS:-120}"
export ASAN_OPTIONS="detect_stack_use_after_return=1:detect_leaks=1:abort_on_error=1"
export UBSAN_OPTIONS="print_stacktrace=1:halt_on_error=1"

build() {   # build <dir> <cmake options...>
    local dir="$1"; shift
    cmake -S "$here" -B "$dir" -DCMAKE_BUILD_TYPE=None "$@" > "$dir.cmake.log" 2>&1 \
        || { cat "$dir.cmake.log"; exit 1; }
    # A failed build must stop the script: an older binary left in the folder would
    # otherwise run and pass (fresh review, 2026-12-05).
    if ! cmake --build "$dir" -j "$(nproc)" > "$dir.build.log" 2>&1; then
        cat "$dir.build.log"; echo "BUILD FAILED: $dir"; exit 1
    fi
}

mkdir -p "$here/build"
echo "== sanitizer build (ASan + UBSan)"
build "$here/build/asan" -DTF_SANITIZE=ON
"$here/build/asan/tf_test" "$vectors"
echo "== fuzz (${fuzz_seconds} s, sanitizer build)"
mkdir -p "$here/build/fuzz-run"
(cd "$here/build/fuzz-run" && "$here/build/asan/tf_fuzz" --seconds "$fuzz_seconds" "$vectors/loader" "$vectors/brains")
echo "== plain -O2 build"
build "$here/build/release" -DTF_SANITIZE=OFF
"$here/build/release/tf_test" "$vectors"

if [ "${COVERAGE:-0}" = "1" ]; then
    echo "== coverage of the fuzz driver (gcov, sanitizer build)"
    rm -rf "$here/build/cov"
    build "$here/build/cov" -DTF_SANITIZE=ON -DTF_COVERAGE=ON
    (cd "$here/build/fuzz-run" && "$here/build/cov/tf_fuzz" --seconds "$fuzz_seconds" "$vectors/loader" "$vectors/brains" > /dev/null)
    objdir="$here/build/cov/CMakeFiles/tf_core.dir/src"
    (cd "$objdir" && gcov -n json.cpp.gcda brain.cpp.gcda c_api.cpp.gcda 2>/dev/null | grep -A1 "^File '.*core/src" )
fi
echo "== all core tests passed"

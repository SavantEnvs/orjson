#!/usr/bin/env bash
#
# orjson/mayhem/build.sh — build the orjson extension from this tree, then the ELF launchers that run
# the Atheris harnesses and the pytest oracle against it.
#
# orjson is a Rust cdylib (raw CPython C-API) with a thin Python wrapper in pysrc/orjson. The Dockerfile
# installs the pinned Rust toolchain under /opt/toolchains/rust (CARGO_HOME/RUSTUP_HOME pinned there) and
# prefetches the locked crates into $CARGO_HOME/registry; this script only compiles. The PATCH re-run
# is air-gapped (CARGO_NET_OFFLINE=true is exported by the runtime; --offline is deliberately NOT
# hard-coded here so the first, online image build also works).
#
# Output: /mayhem/build/pylib/orjson (the importable package; /build is upstream-gitignored) and the
# launchers /mayhem/fuzz-* and /mayhem/orjson-tests. Re-runnable: everything is rebuilt in place.
#
# Sanitizers: the yyjson C code (built by build.rs) gets $SANITIZER_FLAGS (ASan+UBSan, halting; empty = none).
# UBSan traps (-fsanitize-trap=undefined): atheris's preloaded runtime has ASan but no UBSan handlers, so the
# extension would not import with them; a trap still halts the process. The Rust code gets SanitizerCoverage and debug assertions + overflow checks, but no Rust ASan: that needs a
# nightly toolchain (-Zsanitizer=address), which this stable-pinned layer deliberately avoids; see the PR.
set -euo pipefail

# clang rejects SOURCE_DATE_EPOCH='' — must be unset or a valid integer.
[ -n "${SOURCE_DATE_EPOCH:-}" ] || unset SOURCE_DATE_EPOCH

SRC="${SRC:-/mayhem}"
cd "$SRC"

: "${CC:=clang}"
: "${MAYHEM_JOBS:=$(nproc)}"
export CARGO_BUILD_JOBS="$MAYHEM_JOBS"
# DWARF <= 3 (SPEC 6.2 item 10) for the ELF launchers; plain clang-19 -g would be DWARF-5.
: "${DEBUG_FLAGS:=-g -gdwarf-3}"
echo "SANITIZER_FLAGS=${SANITIZER_FLAGS-<unset>} (applied to the yyjson C build)"

PYLIB="$SRC/build/pylib"
WHEELS="$SRC/build/wheels"
rm -rf "$PYLIB" "$WHEELS"
mkdir -p "$PYLIB" "$WHEELS"

echo "=== maturin build (release + debug assertions, SanCov-instrumented) ==="
# The fuzzed code is the Rust extension, so it carries LLVM SanitizerCoverage (inline 8-bit counters, PC
# table, compare tracing); the hooks come from atheris's libFuzzer (the launchers LD_PRELOAD atheris's asan_with_fuzzer.so).
# Stable rustc accepts -Cpasses/-Cllvm-args. An explicit --target keeps RUSTFLAGS off build scripts, which
# would otherwise fail to link against the missing hooks. yyjson (C, built by orjson's build.rs) gets the
# same coverage through CFLAGS.
SANCOV_C="-fsanitize-coverage=inline-8bit-counters,pc-table,trace-cmp"
export RUSTFLAGS="${RUSTFLAGS:-} -Cpasses=sancov-module -Cllvm-args=-sanitizer-coverage-level=3 -Cllvm-args=-sanitizer-coverage-inline-8bit-counters -Cllvm-args=-sanitizer-coverage-pc-table -Cllvm-args=-sanitizer-coverage-trace-compares"
export CFLAGS_x86_64_unknown_linux_gnu="${CFLAGS_x86_64_unknown_linux_gnu:-} $SANCOV_C ${SANITIZER_FLAGS-}${SANITIZER_FLAGS:+ -fsanitize-trap=undefined}"
# orjson has ~124 debug_assert!/cfg(debug_assertions) uses; keep them (and overflow checks) in the optimised
# build. The release profile's panic=abort stays, so a failed assert aborts the process, which Mayhem reports.
export CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=true
export CARGO_PROFILE_RELEASE_OVERFLOW_CHECKS=true
maturin build --release --locked --target x86_64-unknown-linux-gnu -o "$WHEELS"
wheel="$(ls "$WHEELS"/orjson-*.whl)"
python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$wheel" "$PYLIB"
[ -d "$PYLIB/orjson" ] || { echo "ERROR: wheel did not contain the orjson package" >&2; exit 1; }
# The extension's SanCov hooks resolve from atheris's preloadable libFuzzer+ASan runtime.
PRELOAD="$(python3 -c 'import os, atheris; print(os.path.join(os.path.dirname(os.path.dirname(atheris.__file__)), "asan_with_fuzzer.so"))')"
[ -f "$PRELOAD" ] || { echo "ERROR: $PRELOAD missing" >&2; exit 1; }
LD_PRELOAD="$PRELOAD" ASAN_OPTIONS=detect_leaks=0 PYTHONPATH="$PYLIB" python3 -c 'import orjson; assert orjson.loads(b"[1]") == [1]; print("built orjson", orjson.__version__)'

LSAN_OFF="$SRC/build/liblsan_off.so"
clang++ ${SANITIZER_FLAGS-} $DEBUG_FLAGS -shared -fPIC -o "$LSAN_OFF" mayhem/lsan_off.cc

build_launcher() {
  local out="$1" script="$2"
  [ -f "$script" ] || { echo "missing $script" >&2; exit 1; }
  echo "--- $SRC/$out -> $script"
  "$CC" $DEBUG_FLAGS -O1 -DPY_SCRIPT="\"$script\"" -DSRC_ROOT="\"$PYLIB\"" -DPRELOAD_LIB="\"$PRELOAD\"" -DLSAN_OFF_LIB="\"$LSAN_OFF\"" -o "$SRC/$out.tmp" mayhem/launcher.c
  mv -f "$SRC/$out.tmp" "$SRC/$out"
}

for h in mayhem/harnesses/fuzz_*.py; do
  name="$(basename "$h" .py)"
  build_launcher "${name//_/-}" "$SRC/$h"
done
build_launcher orjson-tests "$SRC/mayhem/run_tests.py"

echo "build.sh complete:"
ls -la "$SRC"/fuzz-* "$SRC/orjson-tests"

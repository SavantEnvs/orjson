/* launcher.c — a tiny ELF that exec()s an orjson Python script, forwarding argv.
 *
 * Mayhem requires every target cmd: to be an ELF binary (it rejects a script/shebang wrapper).
 * orjson's Atheris harnesses are .py files; this shim is the ELF Mayhem
 * launches. It puts the freshly built package (SRC_ROOT, /mayhem/build/pylib, produced by
 * mayhem/build.sh from the checked-out Rust sources) first on PYTHONPATH, then execs
 * python3 <PY_SCRIPT> <args...>; libFuzzer/Atheris flags pass straight through and the Python
 * process IS the libFuzzer target.
 *
 * Built with $DEBUG_FLAGS (DWARF <= 3, SPEC 6.2 item 10) and dynamically linked so the verify-repo
 * sabotage oracle's LD_PRELOAD constructor can neuter it.
 */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#ifndef PY_SCRIPT
#error "build with -DPY_SCRIPT=\"/path/to/script.py\""
#endif
#ifndef SRC_ROOT
#define SRC_ROOT "/mayhem"
#endif

/* PRELOAD_LIB: atheris's asan_with_fuzzer.so (libFuzzer + ASan runtime). The Rust extension is built with
 * SanitizerCoverage, whose hooks resolve from it, so every python3 run (fuzz and tests) must preload it. */
#ifdef PRELOAD_LIB
#ifndef LSAN_OFF_LIB
#error "build with -DLSAN_OFF_LIB"
#endif
static void preload(void) {
    const char *old = getenv("LD_PRELOAD");
    char buf[4096];
    /* LSAN_OFF_LIB defines __lsan_is_turned_off() (mayhem/lsan_off.cc): leak detection is off at build time. */
    if (old && *old)
        snprintf(buf, sizeof buf, "%s:%s:%s", PRELOAD_LIB, LSAN_OFF_LIB, old);
    else
        snprintf(buf, sizeof buf, "%s:%s", PRELOAD_LIB, LSAN_OFF_LIB);
    setenv("LD_PRELOAD", buf, 1);
}
#endif

int main(int argc, char **argv) {
#ifdef PRELOAD_LIB
    preload();
#endif
    const char *old = getenv("PYTHONPATH");
    char buf[4096];
    if (old && *old)
        snprintf(buf, sizeof buf, "%s:%s", SRC_ROOT, old);
    else
        snprintf(buf, sizeof buf, "%s", SRC_ROOT);
    setenv("PYTHONPATH", buf, 1);

    char **nv = (char **)malloc((size_t)(argc + 2) * sizeof(char *));
    if (!nv) return 1;
    nv[0] = (char *)"python3";
    nv[1] = (char *)PY_SCRIPT;
    for (int i = 1; i < argc; i++) nv[i + 1] = argv[i];
    nv[argc + 1] = NULL;
    execvp("python3", nv);
    perror("execvp python3");
    return 127;
}

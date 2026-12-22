// Leak detection off at build time (ASan/UBSan stay on). CPython and the harness hold allocations
// until exit; those are not findings. Built into build/liblsan_off.so by mayhem/build.sh and preloaded
// by the launchers next to atheris's ASan runtime, which looks this hook up when it starts.
extern "C" int __lsan_is_turned_off() { return 1; }

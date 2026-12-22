#!/usr/bin/python3
"""run_tests.py — run orjson's own pytest suite (test/) and print a parseable summary line.

Invoked through the /mayhem/orjson-tests ELF launcher (PYTHONPATH = the freshly built package), so the
tests exercise the extension built from the checked-out sources. The suite asserts exact serialized
bytes, parsed values and error types, so a no-op or behaviour-changing patch fails it.
"""
import os
import sys

import pytest

SRC = os.environ.get("SRC", "/mayhem")


class Counter:
    def __init__(self):
        self.passed = self.failed = self.skipped = 0

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            if report.passed:
                self.passed += 1
            elif report.failed:
                self.failed += 1
            else:
                self.skipped += 1
        elif report.when == "setup" and report.failed:
            self.failed += 1
        elif report.when == "setup" and report.skipped:
            self.skipped += 1

    def pytest_collectreport(self, report):
        if report.failed:
            self.failed += 1


def main():
    os.chdir(SRC)
    c = Counter()
    # test_memory measures RSS growth over many iterations (slow, host dependent): not a functional oracle.
    rc = pytest.main(["-q", "-p", "no:cacheprovider", "-p", "no:randomly", "--ignore=test/test_memory.py",
                      "--continue-on-collection-errors", "test"], plugins=[c])
    tests = c.passed + c.failed + c.skipped
    print(f"RUNTESTS tests={tests} passed={c.passed} failed={c.failed} skipped={c.skipped}")
    return 0 if c.failed == 0 and rc in (0, 5) else 1


if __name__ == "__main__":
    sys.exit(main())

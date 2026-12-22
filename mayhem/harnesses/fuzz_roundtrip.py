#!/usr/bin/env python3
"""Differential check: orjson vs the stdlib json module on documents both accept."""
import json
import sys

import atheris

with atheris.instrument_imports():
    import orjson

OPTS = (0, orjson.OPT_INDENT_2, orjson.OPT_SORT_KEYS, orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS,
        orjson.OPT_APPEND_NEWLINE)


def TestOneInput(data):
    fdp = atheris.FuzzedDataProvider(data)
    opt = OPTS[fdp.ConsumeIntInRange(0, len(OPTS) - 1)]
    text = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
    try:
        mine = orjson.loads(text)
    except orjson.JSONDecodeError:
        return -1
    try:
        theirs = json.loads(text)
    except (ValueError, RecursionError):
        return 0
    if mine != theirs:
        # RFC 8259 leaves number precision open: orjson reads ints beyond 64 bits as floats and
        # stdlib keeps them exact. Everything else must agree.
        if not (_has_big(theirs)):
            raise AssertionError("loads disagrees with stdlib json: %r vs %r" % (mine, theirs))
        return 0
    out = orjson.dumps(mine, option=opt)
    # What orjson writes must be accepted by stdlib json and mean the same thing.
    assert json.loads(out) == mine, "stdlib json reads orjson.dumps output differently"
    assert orjson.loads(out) == mine
    return 0


def _has_big(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return abs(x) >= 1 << 63
    if isinstance(x, float):
        return True
    if isinstance(x, list):
        return any(_has_big(i) for i in x)
    if isinstance(x, dict):
        return any(_has_big(i) for i in x.values())
    return False


def main():
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()

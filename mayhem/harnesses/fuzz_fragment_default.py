#!/usr/bin/env python3
"""orjson.Fragment inside containers and the default= callback (recursion, returned Fragments)."""
import sys

import atheris

with atheris.instrument_imports():
    import orjson


class Opaque:
    def __init__(self, n):
        self.n = n


def TestOneInput(data):
    fdp = atheris.FuzzedDataProvider(data)
    mode = fdp.ConsumeIntInRange(0, 3)
    opts = fdp.ConsumeIntInRange(0, 0xFFFF) & (
        orjson.OPT_SORT_KEYS | orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS | orjson.OPT_APPEND_NEWLINE
    )
    payload = fdp.ConsumeBytes(fdp.ConsumeIntInRange(0, 64)) if fdp.ConsumeBool() \
        else fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 64))
    depth = fdp.ConsumeIntInRange(0, 6)

    def default(obj):
        # Returns a Fragment, another unsupported object (re-entering default) or a plain value.
        if isinstance(obj, Opaque):
            if obj.n <= 0:
                return orjson.Fragment(payload)
            return [Opaque(obj.n - 1), orjson.Fragment(payload)] if mode == 1 else Opaque(obj.n - 1)
        raise TypeError("no")

    try:
        frag = orjson.Fragment(payload)
    except (TypeError, ValueError, orjson.JSONEncodeError):
        return -1
    if mode == 0:
        obj = [frag, {"k": frag}]
    elif mode == 1:
        obj = {"a": Opaque(depth)}
    elif mode == 2:
        obj = {1: frag, "b": [Opaque(depth)], 2.5: None}
    else:
        obj = Opaque(depth * 100)  # deep default() chain: must hit the recursion limit, not crash
    try:
        orjson.dumps(obj, default=default, option=opts)
    except (orjson.JSONEncodeError, TypeError, ValueError):
        return


def main():
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()

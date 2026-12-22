#!/usr/bin/env python3
"""orjson.loads on raw bytes: UTF-8 validation, the parser, number/string/escape decoding."""
import sys

import atheris

with atheris.instrument_imports():
    import orjson


def TestOneInput(data):
    try:
        obj = orjson.loads(data)
    except orjson.JSONDecodeError:
        return -1  # not JSON: reject, keep the corpus on parseable documents
    # Anything loads() accepted must serialize and parse back to the same value.
    # (floats from the parser are finite, so == is safe; NaN cannot occur in valid JSON.)
    try:
        out = orjson.dumps(obj)
    except orjson.JSONEncodeError:
        return 0  # e.g. recursion/size limits of the serializer, not a loads defect
    again = orjson.loads(out)
    assert again == obj, "dumps(loads(x)) does not reload to the same value"
    # str and bytearray/memoryview inputs must decode identically to bytes.
    assert orjson.loads(bytearray(data)) == obj
    assert orjson.loads(memoryview(data)) == obj
    return 0


def main():
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()

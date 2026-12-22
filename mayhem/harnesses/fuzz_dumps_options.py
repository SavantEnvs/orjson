#!/usr/bin/env python3
"""orjson.dumps with OPT_* flag combinations over objects built from fuzz data."""
import dataclasses
import datetime
import decimal
import enum
import sys
import uuid

import atheris

with atheris.instrument_imports():
    import orjson

OPTIONS = (
    orjson.OPT_APPEND_NEWLINE,
    orjson.OPT_INDENT_2,
    orjson.OPT_NAIVE_UTC,
    orjson.OPT_NON_STR_KEYS,
    orjson.OPT_OMIT_MICROSECONDS,
    orjson.OPT_PASSTHROUGH_DATACLASS,
    orjson.OPT_PASSTHROUGH_DATETIME,
    orjson.OPT_PASSTHROUGH_SUBCLASS,
    orjson.OPT_SERIALIZE_NUMPY,
    orjson.OPT_SORT_KEYS,
    orjson.OPT_STRICT_INTEGER,
    orjson.OPT_UTC_Z,
)


@dataclasses.dataclass
class DC:
    a: object
    b: object = None


class Color(enum.Enum):
    RED = 1
    NAME = "n"


class StrSub(str):
    pass


def build(fdp, depth=0):
    kind = fdp.ConsumeIntInRange(0, 15 if depth < 4 else 8)
    if kind == 0:
        return None
    if kind == 1:
        return fdp.ConsumeBool()
    if kind == 2:
        return fdp.ConsumeInt(8)
    if kind == 3:
        return fdp.ConsumeFloat()
    if kind == 4:
        return fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 32))
    if kind == 5:
        return fdp.ConsumeBytes(fdp.ConsumeIntInRange(0, 16))
    if kind == 6:
        return uuid.UUID(int=int.from_bytes(fdp.ConsumeBytes(16).ljust(16, b"\0"), "big"))
    if kind == 7:
        try:
            return datetime.datetime(
                fdp.ConsumeIntInRange(1, 9999), fdp.ConsumeIntInRange(1, 12), fdp.ConsumeIntInRange(1, 28),
                fdp.ConsumeIntInRange(0, 23), fdp.ConsumeIntInRange(0, 59), fdp.ConsumeIntInRange(0, 59),
                fdp.ConsumeIntInRange(0, 999999),
                tzinfo=datetime.timezone(datetime.timedelta(minutes=fdp.ConsumeIntInRange(-1000, 1000)))
                if fdp.ConsumeBool() else None,
            )
        except ValueError:
            return datetime.date(2000, 1, 1)
    if kind == 8:
        return Color.RED if fdp.ConsumeBool() else Color.NAME
    n = fdp.ConsumeIntInRange(0, 4)
    if kind in (9, 10):
        return [build(fdp, depth + 1) for _ in range(n)]
    if kind == 11:
        return {fdp.ConsumeUnicodeNoSurrogates(4): build(fdp, depth + 1) for _ in range(n)}
    if kind == 12:  # non-str keys, only valid with OPT_NON_STR_KEYS
        # depth 4 builds only scalars (kinds 0-8), which are all hashable; a list/dict/dataclass is not.
        return {build(fdp, 4): build(fdp, depth + 1) for _ in range(n)}
    if kind == 13:
        return DC(build(fdp, depth + 1), build(fdp, depth + 1))
    if kind == 14:
        return StrSub(fdp.ConsumeUnicodeNoSurrogates(8))
    return tuple(build(fdp, depth + 1) for _ in range(n))


def default(obj):
    if isinstance(obj, (decimal.Decimal, bytes)):
        return str(obj)
    raise TypeError("unsupported")


def TestOneInput(data):
    fdp = atheris.FuzzedDataProvider(data)
    opts = 0
    mask = fdp.ConsumeIntInRange(0, (1 << len(OPTIONS)) - 1)
    for i, o in enumerate(OPTIONS):
        if mask & (1 << i):
            opts |= o
    obj = build(fdp)
    try:
        out = orjson.dumps(obj, default=default, option=opts)
    except (orjson.JSONEncodeError, TypeError, ValueError):
        return
    assert isinstance(out, bytes)
    # Whatever dumps() emitted must be valid JSON to orjson's own parser.
    orjson.loads(out)


def main():
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()

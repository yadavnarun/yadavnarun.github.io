"""safe_result(): turn whatever your agent's tool returns into JSON text the model can read.

    @tool
    def find_orders(customer: str) -> str:            # annotate the wrapped tool as str
        return safe_result(db.find(customer), empty="No orders for this customer.")

It never raises, never returns an empty string, and stays within max_chars (500 is the lowest it goes).
Standard library only, Python 3.9+. Run this file to see it work on made-up values.
"""
import dataclasses, enum, json, math
from collections.abc import Iterable, Mapping
from datetime import date, time


def _dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _unwrap(v):
    """Objects that know how to become plain data: Pydantic, dataclass, namedtuple, numpy, pandas."""
    if isinstance(v, type):
        return v
    if dataclasses.is_dataclass(v):
        return {f.name: getattr(v, f.name) for f in dataclasses.fields(v)}
    for method in ("model_dump", "_asdict", "tolist", "to_dict"):
        if callable(getattr(v, method, None)):
            return getattr(v, method)()
    return v


def _clean(v, limit, budget, path=()):
    """Copy v using only JSON types. budget[0] is how many more values and characters we are willing to copy."""
    budget[0] -= 1
    if isinstance(v, enum.Enum):
        v = v.value
    if v is None or isinstance(v, (bool, int)):
        return v
    if isinstance(v, str):
        if len(v) > limit:
            v = v[:limit] + f"... (cut, {len(v)} characters in total)"
        budget[0] -= len(v)
        return v.encode("utf-8", "replace").decode()  # a lone surrogate would crash the request later
    if isinstance(v, float):
        return v if math.isfinite(v) else "NaN" if math.isnan(v) else "Infinity" if v > 0 else "-Infinity"
    if isinstance(v, (date, time)):  # datetime is a date
        return v.isoformat()
    if isinstance(v, (bytes, bytearray, memoryview)):
        return f"({len(v)} bytes of binary data)"
    if id(v) in path:
        return "(circular reference)"
    if len(path) > 40:
        return "(nested too deep)"
    path = path + (id(v),)
    try:
        plain = _unwrap(v)
        if plain is not v:
            return _clean(plain, limit, budget, path)
        if isinstance(v, Mapping):
            out = {}
            for k, item in v.items():
                if budget[0] <= 0:
                    out["(cut)"] = f"{len(v) - len(out)} more keys"
                    break
                k = str(_clean(k, limit, budget, path))
                while k in out:  # {1: ..., "1": ...}
                    k += "_"
                out[k] = _clean(item, limit, budget, path)
            return out
        if isinstance(v, Iterable):
            out = []
            for item in v:
                if budget[0] <= 0:
                    out.append("(cut, more items)")
                    break
                out.append(_clean(item, limit, budget, path))
            return sorted(out, key=_dumps) if isinstance(v, (set, frozenset)) else out
        text = str(v)  # Decimal, UUID, Path, URL...
        return f"({type(v).__name__} object)" if " at 0x" in text else _clean(text, limit, budget)  # also a forgotten await
    except Exception as e:
        return f"(could not convert {type(v).__name__}: {type(e).__name__})"


def _parse(text):
    """The dict or list in a JSON text, else None."""
    try:
        data = json.loads(text, parse_constant=lambda name: 1 / 0)  # no NaN
        return data if isinstance(data, (dict, list)) else None
    except (ValueError, ZeroDivisionError, RecursionError):
        return None


def safe_result(value, empty="The tool finished and found 0 results.", max_chars=20_000):
    max_chars = max(max_chars, 500)
    room = max_chars - 300  # keep space for the message
    note = "Cut to fit: only the start of a longer result."
    try:
        if value is None:
            return _dumps({"result": None, "message": "The tool finished and returned no value."})
        if isinstance(value, str) and len(value) <= max_chars:
            data = _parse(value)
            if data:
                return value.encode("utf-8", "replace").decode()  # already JSON, don't encode it twice
            value = value if data is None else data  # "[]" or "{}"
        value = _unwrap(value)
        if isinstance(value, Iterable) and not isinstance(value, (str, bytes, bytearray, memoryview, Mapping)):
            total = len(value) if hasattr(value, "__len__") else None
            of = "(total unknown)" if total is None else f"of {total}"
            clean, used, cut = [], 0, False
            for row in value:
                row = _clean(row, room, [room], (id(value),))
                used += len(_dumps(row)) + 2
                if used > room and clean:  # keep whole rows, drop the rest
                    cut = True
                    break
                clean.append(row)
            if isinstance(value, (set, frozenset)):
                clean.sort(key=_dumps)
            if cut:
                note = f"Cut to fit: the first {len(clean)} results {of}. Narrow the search for the rest."
                clean = {"result": clean, "shown": len(clean), "count": total, "message": note}
            if len(_dumps(clean)) > max_chars:  # one giant row
                note = f"Cut to fit: only the start of result 1 {of}."
        else:
            clean = _clean(value, room, [room])
        if clean in ("", [], {}):
            clean = {"result": clean, "count": 0, "message": empty}
        text = full = _dumps(clean)
        while len(text) > max_chars:
            text = _dumps({"result_start": full[:room], "message": note})
            room //= 2
        return text
    except Exception as e:
        return _dumps({"error": f"The tool ran, but its result could not be turned into JSON ({type(e).__name__})."})


if __name__ == "__main__":
    from datetime import datetime
    from decimal import Decimal

    loop = {"id": 7}
    loop["self"] = loop
    for name, value in {
        "datetime + Decimal": {"due": datetime(2026, 12, 25, 9, 30), "amt": Decimal("10.50")},
        "None": None, "empty list": [], "empty string": "",
        "NaN": {"score": float("nan")}, "set": {"tags": {"b", "a"}}, "bytes": {"pdf": b"\x00" * 1024},
        "circular": loop, "non-ASCII": {"city": "दिल्ली"}, "JSON text": '{"id": 7}', "plain text": "Order 7 is open.",
    }.items():
        print(f"{name:19} {safe_result(value)}")
    big = json.loads(safe_result([{"id": i, "status": "open"} for i in range(100_000)]))
    print(f"{'100,000 rows':19} {big['message']}")

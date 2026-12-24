"""Use JSON that may be cut off, without guessing. Standard library only.

    args = read_args(text, finish)                              # for anything that acts
    args = read_args(text, finish, repair=json_repair.loads)    # same, but fixes typos
    fields, open_at = finished('{"id": "A1", "amount": 12')     # ({'id': 'A1'}, 23)

read_args   raises Unfinished unless the model said it was done AND the JSON is
            whole. Repair only runs on text where every bracket and quote closed.
finished    keeps the fields (or list items) whose end has arrived. open_at is
            where the first unfinished value starts, or None if nothing is open.
            finished(text, open_at) looks inside that value if it's a { or [.

finish is what your API calls it: finish_reason, stop_reason, finishReason or the
Responses status. Check the result against your schema after this.
"""
import json
import re

GOOD = {"stop", "tool_calls", "function_call", "tool_use", "end_turn", "completed", "STOP"}
decode = json.JSONDecoder().raw_decode


class Unfinished(ValueError):
    pass


def closed(text):
    """Did every bracket and every double quote that opened also close?"""
    bare = re.sub(r'"(?:[^"\\]|\\.)*"', "", text, flags=re.S)      # drop whole strings
    opened = sum(map(bare.count, "{["))
    return '"' not in bare and opened > 0 and opened == sum(map(bare.count, "}]"))


def read_args(text, finish, repair=None):
    if finish not in GOOD:
        raise Unfinished(f"the model didn't finish: {finish!r}")
    try:
        return json.loads(text)
    except ValueError:
        if not closed(text):
            raise Unfinished(f"finish says {finish!r}, but the JSON is cut: ...{text[-30:]!r}") from None
        if repair is None:
            raise
        return repair(text)


def finished(text, at=0):
    skip = lambda i: len(text) - len(text[i:].lstrip(" \t\r\n"))
    at = skip(at)
    if text[at:at + 1] not in ("{", "["):
        raise Unfinished("no { or [ here")
    is_object = text[at] == "{"
    end = "}" if is_object else "]"
    out = {} if is_object else []
    i = skip(at + 1)
    if text[i:i + 1] == end:
        return out, None
    while True:
        start = i
        try:
            if is_object:
                key, i = decode(text, i)
                i = skip(i)
                if not isinstance(key, str) or text[i:i + 1] != ":":
                    return out, start
                start = i = skip(i + 1)
            value, i = decode(text, i)
        except ValueError:
            return out, start
        i = skip(i)
        if text[i:i + 1] not in (",", end):      # "12" might still become "125"
            return out, start
        if is_object:
            out[key] = value
        else:
            out.append(value)
        if text[i] == end:
            return out, None
        i = skip(i + 1)

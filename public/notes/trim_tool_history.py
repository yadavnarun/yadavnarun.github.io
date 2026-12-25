#!/usr/bin/env python3
"""Trim a chat history without breaking its tool calls, and check one that is already broken.

    from trim_tool_history import check, trim
    check(messages)                 list of problems, empty when every call has its result
    trim(messages, 20)              at most 20 messages, cut in a safe place
    trim(messages, 8000, size=fn)   the same with your own measure: fn(list of messages) -> number

    python3 trim_tool_history.py history.json      prints the problems, exit code 1 if there are any

Works on three shapes, as dicts or as the SDKs' own objects:
    OpenAI Chat Completions   assistant "tool_calls"    -> role "tool" messages
    OpenAI Responses          "function_call" items     -> "function_call_output" items
    Anthropic Messages        "tool_use" blocks         -> "tool_result" blocks
LangChain messages raise a TypeError: run them through convert_to_openai_messages() first.

trim() cuts at a user message, so a turn stays whole. If the newest turn alone is too big, it keeps
that turn's question and as many of the newest steps as fit, and always at least one step. So the
result can be over the limit when nothing smaller is safe: compare size(result) with your limit.
System messages at the top are kept and not counted.

Not covered: tools the provider runs itself (web search and so on), Gemini, tool search you run
yourself, the old local_shell tool, the old "function_call" field in Chat Completions. New user text
in the same Anthropic message as a tool result isn't seen as a question. An async call that is still
running can be cut, and its late result then shows up in check() as a result without a call. Python 3.10+, standard library only. MIT licence.
"""
import json
import sys
from bisect import bisect_left
from itertools import accumulate

MAX_MESSAGES = 20_000
CALLS = {"function_call", "custom_tool_call", "computer_call", "apply_patch_call", "shell_call"}
OUTPUTS = {c + "_output" for c in CALLS}
LANGCHAIN = {"human", "ai", "tool", "system", "function", "AIMessageChunk"}


def _get(obj, key):
    return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)


def _blocks(message, kind):
    content = _get(message, "content")
    return [b for b in content if _get(b, "type") == kind] if isinstance(content, (list, tuple)) else []


def _calls(m):
    """Ids of the tool calls made in this message."""
    if _get(m, "type") in CALLS:
        return [_get(m, "call_id")]
    chat = [_get(c, "id") for c in _get(m, "tool_calls") or []]
    return chat + [_get(b, "id") for b in _blocks(m, "tool_use")]


def _results(m):
    """(id, still_running) for the tool results in this message."""
    if _get(m, "type") in OUTPUTS:
        return [(_get(m, "call_id"), False)]
    if _get(m, "role") == "tool":
        return [(_get(m, "tool_call_id"), False)]
    return [(_get(b, "tool_use_id"), _get(b, "status") == "running") for b in _blocks(m, "tool_result")]


def _is_responses(messages):
    return any(_get(m, "type") in CALLS | OUTPUTS | {"reasoning"} for m in messages)


def _is_user(m):
    return _get(m, "role") == "user" and not _results(m)


def _is_model(m):
    """True for anything the model wrote."""
    kind = _get(m, "type")
    return _get(m, "role") == "assistant" or kind in CALLS or kind == "reasoning"


def _walk(messages):
    """Problems, plus (index of call, index of result) for every pair that is fine."""
    if len(messages) > MAX_MESSAGES:
        raise ValueError(f"more than {MAX_MESSAGES} messages")
    for i, m in enumerate(messages):
        if _get(m, "role") is None and _get(m, "type") is None:
            raise TypeError(f"message {i} has no role and no type, so I can't check it")
        if _get(m, "role") is None and _get(m, "type") in LANGCHAIN:
            raise TypeError(f"message {i} is a LangChain message, use convert_to_openai_messages() first")

    anywhere = _is_responses(messages)
    problems, pairs, waiting, running = [], [], {}, {}

    def give_up():
        problems.extend({"problem": "call without result", "id": c, "index": i} for c, i in waiting.items())
        waiting.clear()

    for i, m in enumerate(messages):
        results = _results(m)
        first = [_get(b, "type") == "tool_result" for b in _get(m, "content")] if _blocks(m, "tool_result") else []
        if False in first[:len(results)]:                  # Anthropic wants the results before any text
            late = results[first.index(False)][0]
            problems.append({"problem": "result not first in its message", "id": late, "index": i})
        for call_id, still_running in results:
            if call_id not in waiting and call_id not in running:
                problems.append({"problem": "result without call", "id": call_id, "index": i})
                continue
            made_at = waiting.pop(call_id) if call_id in waiting else running.pop(call_id)
            pairs.append((made_at, i))
            if still_running:                              # Anthropic async tools: more results may follow
                running[call_id] = made_at
        if not results and not anywhere:
            give_up()                                      # something came between call and result
        is_async = _get(m, "async") is True or _get(m, "async_") is True      # OpenAI async tools
        (running if is_async else waiting).update((c, i) for c in _calls(m))
    give_up()
    return sorted(problems, key=lambda p: p["index"]), pairs


def check(messages):
    """List every result without its call, every call without its result, and Anthropic results behind text.

    Chat and Anthropic histories need the results straight after the call. In a Responses
    history the output only has to come later.
    """
    return _walk(list(messages))[0]


def trim(messages, limit, size=len):
    """Newest part of the history that fits in `limit` and is safe to send."""
    messages = list(messages)
    broken, _ = _walk(messages)
    if broken:
        raise ValueError(f"broken before trimming, fix that first: {broken[:3]}")

    top = 0
    while top < len(messages) and _get(messages[top], "role") in ("system", "developer"):
        top += 1
    system, rest = messages[:top], messages[top:]
    if size(rest) <= limit:
        return messages

    # Starting at i is unsafe when a call sits before i and its result at i or later.
    change = [0] * (len(rest) + 1)
    for call, result in _walk(rest)[1]:
        change[call + 1] += 1
        change[result + 1] -= 1
    safe = [open_pairs == 0 for open_pairs in accumulate(change)]

    def longest(starts, front):
        """First start whose tail fits. The tails only get smaller, so a binary search will do."""
        i = bisect_left(starts, True, key=lambda s: size(front + rest[s:]) <= limit)
        return front + rest[starts[i]:] if i < len(starts) else None

    users = [i for i, m in enumerate(rest) if _is_user(m)]
    turns = [i for i in users if safe[i]]
    kept = longest(turns, [])
    if kept is None:                                       # the newest turn alone is too big
        q = users[-1] if users else -1
        question = rest[q:q + 1] if users else []
        steps = [i for i in range(q + 1, len(rest))
                 if safe[i] and _is_model(rest[i]) and (i == 0 or not _is_model(rest[i - 1]))]
        kept = longest(steps, question)
        if kept is None:                                   # nothing safe fits: smallest safe one instead
            kept = question + rest[steps[-1]:] if steps else rest[turns[-1]:] if turns else rest
    return system + kept


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 trim_tool_history.py history.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):                             # a whole request body works too
        data = data.get("messages") or data.get("input")
    if not isinstance(data, list):
        sys.exit("expected a list of messages, or a request body with messages or input")
    found = check(data)
    for p in found:
        print(f"message {p['index']}: {p['problem']}, id {p['id']}")
    print(f"{len(data)} messages, {len(found)} problems")
    sys.exit(1 if found else 0)

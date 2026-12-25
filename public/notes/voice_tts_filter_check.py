#!/usr/bin/env python3
"""Which words does your text filter delete before the TTS, and which symbols does it leave in?

Runs every reply in voice-tts-replies.json (made-up phone replies with the text that
should be spoken) through a filter: whole, in chunks of 1, 2, 3, 5 and 7 characters,
word by word, and in 20 random splits. No speech engine, no network.

    python voice_tts_filter_check.py livekit                        LiveKit's default filters
    python voice_tts_filter_check.py voice_tts_safe_filter:stream   any filter, as module:name
    python voice_tts_filter_check.py mymodule:clean --all           print the passes too
    python voice_tts_filter_check.py mymodule:clean --set other.json

A filter can be text -> text, (text, type) -> text as in Pipecat, or a function that
takes an async stream of chunks and returns one, as in LiveKit. The first two may be
async. They have no memory between calls, so they are called once per chunk, which is
what happens if you put them on a token stream.

Exit code 1 if any reply fails when given whole or if chunking changes the result.
Python 3.9+. LiveKit is only needed for the first command.
"""
import argparse
import asyncio
import collections
import importlib
import inspect
import json
import os
import random
import re
import sys

IGNORE = set(",.;:!?।\"'")          # pauses, not words


def tokens(text):
    # Devanagari vowel signs are not \w in Python, so they are listed
    return [t for t in re.findall(r"(?:[^\W_]|[\u0900-\u0963])+|[^\w\s]|_", text) if t not in IGNORE]


def missing(a, b):
    """Tokens of a that b doesn't have. A word cut in two by a symbol is not missing."""
    glued = "".join(t for t in b if t[0].isalnum())
    return [t for t in (collections.Counter(a) - collections.Counter(b)).elements()
            if not (t[0].isalnum() and t in glued) or t.isdigit() and t not in b]


def judge(out, accepted):
    """(lost, left) against the closest accepted text. Both empty = pass."""
    got, best = tokens(out), None
    for want in map(tokens, accepted):
        if got == want:
            return [], []
        diff = missing(want, got), missing(got, want)
        if diff == ([], []):
            diff = [], ["(order changed)"]
        if best is None or len(diff[0]) + len(diff[1]) < len(best[0]) + len(best[1]):
            best = diff
    return best


def splits(text):
    yield "whole", [text]
    for n in (1, 2, 3, 5, 7):
        yield f"{n} characters", [text[i:i + n] for i in range(0, len(text), n)]
    yield "words", re.findall(r"\s*\S+|\s+$", text)
    if len(text) < 2:                # nothing to cut
        return
    rnd = random.Random(text)
    for i in range(20):
        cuts = sorted(rnd.sample(range(1, len(text)), rnd.randint(1, len(text) - 1)))
        yield f"random {i + 1}", [text[a:b] for a, b in zip([0, *cuts], [*cuts, len(text)])]


def load(name):
    if name == "livekit":
        from livekit.agents.voice.agent_session import DEFAULT_TTS_TEXT_TRANSFORMS as default
        from livekit.agents.voice.transcription.text_transforms import _apply_text_transforms
        return lambda stream: _apply_text_transforms(stream, default), "stream"
    sys.path.insert(0, os.getcwd())
    module, _, attr = name.partition(":")
    fn = getattr(importlib.import_module(module), attr)
    call = fn if inspect.isroutine(fn) else fn.__call__
    if inspect.isasyncgenfunction(call):
        return fn, "stream"
    need = [p for p in inspect.signature(call).parameters.values()
            if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return fn, "typed" if len(need) == 2 else "text"


async def run(fn, kind, chunks):
    if kind == "stream":
        async def feed():
            for c in chunks:
                yield c
        return "".join([c async for c in fn(feed())])
    out = []
    for c in chunks:
        r = fn(c, "*") if kind == "typed" else fn(c)
        out.append(await r if inspect.isawaitable(r) else r)
    return "".join(out)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("filter")
    ap.add_argument("--set", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice-tts-replies.json"))
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    fn, kind = load(a.filter)
    with open(a.set, encoding="utf-8") as f:
        cases = json.load(f)
    n = collections.Counter()
    for c in cases:
        results = {name: await run(fn, kind, chunks) for name, chunks in splits(c["reply"])}
        lost, left = judge(results["whole"], c["spoken"])
        differ = [k for k, v in results.items() if v != results["whole"]]
        n["pass"] += not lost and not left
        n["lost"] += bool(lost)
        n["left"] += bool(left)
        n["differ"] += bool(differ)
        if a.all or lost or left:
            verdict = " ".join(filter(None, [lost and "LOST " + " ".join(lost), left and "LEFT " + " ".join(left)])) or "ok"
            print(f"{c['id']:>3} {verdict}\n      in  {c['reply']!r}\n      out {results['whole']!r}")
        if differ:
            print(f"{c['id']:>3} CHUNKS CHANGE IT ({len(differ)} of {len(results) - 1} splits), {differ[0]}: {results[differ[0]]!r}")
    print(f"\n{a.filter}: {len(cases)} replies, {n['pass']} right, {n['lost']} lost something, "
          f"{n['left']} left a symbol in, {n['differ']} change with chunking")
    sys.exit(n["pass"] < len(cases) or n["differ"] > 0)


if __name__ == "__main__":
    asyncio.run(main())

#!/usr/bin/env python3
"""Find half an emoji (a lone surrogate) in a saved chat, and write a repaired copy.

    python3 repair-lone-surrogates.py chat.json                  only look
    python3 repair-lone-surrogates.py chat.json repaired.json    look, and write a repaired copy

Works on .json, and on .jsonl line by line. It doesn't care about the shape of the chat.
Every broken half becomes U+FFFD. Strings without a broken half are copied as they are,
so numbers, spaces and key order don't change. The input is never written to, and an
output file that already exists is never overwritten.

It also looks inside strings that hold JSON (tool call arguments), up to 5 levels deep.

Exit code: 0 = clean, 1 = found something, 2 = some or all of the file couldn't be checked.
Python 3.9+, standard library only.
From https://narun.in/notes/no-low-surrogate-in-string-surrogates-not-allowed-llm-api (MIT licence)
"""
import json
import os
import re
import sys
from json.decoder import scanstring

MAX_FILE, MAX_DOC, MAX_SHOWN = 200_000_000, 10_000_000, 100
RAW = re.compile(rb"\xed([\xa0-\xbf])([\x80-\xbf])")      # a surrogate written as raw bytes
ESCAPE = re.compile(r"\\u[dD][89a-fA-F]")                 # quick test: worth a closer look?
LONE = re.compile("[\ud800-\udfff]")                      # Python has already joined the good pairs
MARK = re.compile(r'["{}\[\],]')


def raw_to_escape(m):
    return b"\\u%x" % (0xD000 | (m[1][0] & 0x3F) << 6 | m[2][0] & 0x3F)


def not_json(name):
    raise ValueError(f"{name} is not JSON")


class Finder:
    def __init__(self):
        self.count, self.shown = 0, []

    def text(self, text, path, depth=0):
        """Check one JSON document, return it repaired. Raises ValueError if it isn't JSON."""
        json.loads(text, object_pairs_hook=len, parse_int=len, parse_float=len, parse_constant=not_json)
        if not ESCAPE.search(text):
            return text
        out, copied, at, stack = [], 0, 0, []             # stack: [is_object, key or index, waiting for a key]
        while m := MARK.search(text, at):
            at, c = m.end(), m[0]
            if c in "{[":
                stack.append([c == "{", 0, c == "{"])
            elif c in "}]":
                stack.pop()
            elif c == ",":
                stack[-1][2] = stack[-1][0]
                if not stack[-1][0]:
                    stack[-1][1] += 1
            else:
                value, end = scanstring(text, at)
                is_key = bool(stack) and stack[-1][2]
                if is_key:
                    stack[-1][1:] = [value, False]
                if ESCAPE.search(text, at, end):
                    fixed = self.string(value, lambda: path() + where(stack) + (" (the key)" if is_key else ""), depth)
                    if fixed != value:
                        out += [text[copied:at - 1], json.dumps(fixed, ensure_ascii=False)]
                        copied = end
                at = end
        return "".join(out) + text[copied:]

    def string(self, value, path, depth):
        for m in LONE.finditer(value):
            self.count += 1
            if len(self.shown) < MAX_SHOWN:
                i = m.start()
                around = LONE.sub("\ufffd", value[max(0, i - 20):i + 20])
                self.shown.append((short(path()), i, ord(m[0]), i == len(value) - 1, json.dumps(around, ensure_ascii=False)))
        value = LONE.sub("\ufffd", value)
        if depth < 5 and value.lstrip()[:1] in ("{", "[") and ESCAPE.search(value):
            try:
                value = self.text(value, lambda: path() + " -> $", depth + 1)
            except (ValueError, RecursionError):
                pass                                      # not JSON after all, so the escape is only text
        return value


def short(path):
    return path if len(path) <= 300 else path[:140] + " ... " + path[-140:]


def where(stack):
    steps = []
    for is_object, step, _ in stack:
        if not is_object:
            steps.append(f"[{step}]")
        elif re.fullmatch(r"[A-Za-z_]\w*", step, re.A):
            steps.append("." + step)
        else:
            steps.append("[" + json.dumps(LONE.sub("\ufffd", step), ensure_ascii=False) + "]")
    return "".join(steps)


def main(args):
    if len(args) not in (1, 2):
        print(__doc__)
        return 2
    if len(args) == 2 and os.path.lexists(args[1]):
        print(f"{args[1]} exists already. I don't overwrite files.")
        return 2
    try:
        if os.path.getsize(args[0]) > MAX_FILE:
            print(f"Bigger than {MAX_FILE // 10**6} MB. Split it first.")
            return 2
        with open(args[0], "rb") as f:
            data = f.read()
    except OSError as e:
        print(f"Can't read it: {e}")
        return 2

    lines = args[0].lower().endswith((".jsonl", ".ndjson"))
    find, out, copied, unread, joined, number, start = Finder(), bytearray(), 0, 0, 0, 0, 0
    while start <= len(data):
        end = data.find(b"\n", start) if lines else -1
        end = len(data) if end < 0 else end
        raw, number = data[start:end], number + 1
        name = f"line {number}: $" if lines else "$"
        bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
        try:
            if len(raw) > MAX_DOC:
                raise ValueError(f"one JSON document over {MAX_DOC // 10**6} MB")
            if raw.strip() or not lines:
                text = RAW.sub(raw_to_escape, raw[len(bom):]).decode("utf-8")
                before = find.count
                text = find.text(text, lambda: name)
                if find.count > before or RAW.search(raw):
                    out += data[copied:start] + bom + text.encode("utf-8")
                    copied = end
                    joined += find.count == before
        except (ValueError, RecursionError) as e:
            unread += 1
            if unread <= 10:
                print(f"NOT CHECKED {name[:-3] if lines else args[0]}: {str(e)[:150]}")
        start = end + 1

    for i, (path, at, code, last, around) in enumerate(find.shown):
        print(f"{path}\n    char {at}, {'high' if code < 0xDC00 else 'low'} half \\u{code:x}: {around}")
        if i and code >= 0xDC00 and at == 0:
            _, _, high, was_last, _ = find.shown[i - 1]
            if high < 0xDC00 and was_last:
                print(f"    if this belongs to the half above, it was U+{0x10000 + (high - 0xD800 << 10) + code - 0xDC00:X}")
    if find.count > len(find.shown):
        print(f"... and {find.count - len(find.shown)} more")
    if joined:
        print(f"{joined} part(s) with a whole emoji written as two raw halves, which isn't valid UTF-8")
    print(f"{find.count} broken half(s)" + (f", {unread} part(s) not checked" if unread else ""))
    if len(args) == 2:
        if out:
            with open(args[1], "xb") as f:
                f.write(out + data[copied:])
            print(f"Repaired copy: {args[1]}")
        else:
            print("Nothing to repair" + (" in the part I could check" if unread else "") + ", so I wrote no copy.")
    return 2 if unread else 1 if out else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""tool-id-scan.py: find integer IDs that lose digits once they pass 2^53, in tool schemas and sample results.

    python tool-id-scan.py tools.json result.json ...
    cat result.json | python tool-id-scan.py -

Give it JSON or JSON Lines: a tools list (OpenAI, Anthropic, Gemini or MCP format), a bare JSON schema, or a
saved tool result. It reports
  SCHEMA  a field that looks like an ID, or is marked int64, and is declared as a number with no safe maximum
  NUMBER  an integer in the data that a double can't be trusted with, and what JavaScript would print for it
  FLOAT   a whole number that size already written as a float, so it may have been rounded before you got it
  IN TEXT a NUMBER inside a JSON string. It's exact until somebody parses that string

Digits in quotes are fine and never reported. Field names are a guess: a long ID called "ref" is only caught in
sample data. It reads files up to 5 MB. Exit code: 0 clean, 1 something found, 2 a file couldn't be read, or was too
much to finish. Python 3.9+, standard library only.
"""
import json
import re
import sys
from decimal import Decimal

SAFE = 2 ** 53 - 1
MAX_BYTES, MAX_FINDINGS, MAX_NODES = 5_000_000, 200, 2_000_000
THINGS = ("account|booking|card|case|channel|chat|customer|event|guild|invoice|item|message|order|payment|phone|post|"
          "product|reference|serial|session|thread|ticket|tracking|transaction|tweet|user")
SCHEMA_KEYS = {"parameters", "parametersJsonSchema", "parameters_json_schema", "input_schema", "inputSchema",
               "output_schema", "outputSchema", "response", "responseJsonSchema", "schema"}
TYPES = {"object", "array", "integer", "number", "string", "boolean", "null"}
# Everything else in a schema is read as data: API results also have fields called "type" and "properties".
KEYWORDS = {"maximum", "exclusiveMaximum", "minimum", "exclusiveMinimum", "multipleOf", "description", "title", "$defs",
            "definitions", "properties", "patternProperties", "anyOf", "oneOf", "allOf", "prefixItems", "items", "additionalProperties"}


class Int(str):
    """An integer exactly as it was written."""
    __slots__ = ()


class Float(str):
    """Same for a number with a dot or an exponent."""
    __slots__ = ()


def parse(text):
    return json.loads(text, parse_int=Int, parse_float=Float)


def step(path, part):
    """The path one level down. Very long keys and very deep paths get cut, so they can't fill the memory."""
    return path + (part if len(part) < 100 else part[:97] + "...") if len(path) < 500 else path


def too_big(token):
    digits = token.lstrip("-")
    return len(digits) > 16 or int(digits) > SAFE


def javascript_prints(token):
    value = float(token)
    return format(Decimal(repr(value)), "f") if abs(value) < 1e21 else repr(value)


def looks_like_id(name):
    words = [w.lower() for w in re.findall(r"[A-Z]+s?(?![a-z])|[A-Z]?[a-z]+", name[-200:])]
    if {"id", "ids", "uid", "uids", "snowflake", "snowflakes"} & set(words):
        return True
    joined = "_".join(words)
    return bool(re.search(rf"(^|_)({THINGS})(ids?|_?(number|numbers|no|num))$", joined))


def is_schema(node):
    if not isinstance(node, dict):
        return False
    kinds = node.get("type")
    kinds = kinds if isinstance(kinds, list) else [kinds]
    typed = all(type(k) is str and k.lower() in TYPES for k in kinds)
    return typed or isinstance(node.get("properties"), dict) or any(isinstance(node.get(k), list) for k in ("anyOf", "oneOf", "allOf")) or type(node.get("$ref")) is str


def bounded(node):
    """True if the schema itself keeps every value inside the safe range."""
    options = node.get("enum") or ([node["const"]] if "const" in node else None)
    if options:
        return not any(isinstance(o, Int) and too_big(o) for o in options)
    def limit(*keys):
        found = [float(node[k]) for k in keys if isinstance(node.get(k), (Int, Float))]
        return found[0] if found else None
    top, bottom = limit("maximum", "exclusiveMaximum"), limit("minimum", "exclusiveMinimum")
    return top is not None and top <= SAFE + 1 and (bottom is None or bottom >= -SAFE - 1)


def resolve(node, root):
    for _ in range(20):                        # a $ref can point at a $ref, or at itself
        ref = node.get("$ref")
        if type(ref) is not str or not ref.startswith("#/"):
            break
        target = root
        for part in ref[2:].split("/"):
            target = target.get(part.replace("~1", "/").replace("~0", "~")) if isinstance(target, dict) else None
        if not isinstance(target, dict):
            break
        node = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
    return node


def scan(document):
    """Returns (list of (kind, path, explanation), whether a limit cut the scan short)."""
    found, seen = [], set()

    def add(kind, path, why):
        if (kind, path) not in seen:
            seen.add((kind, path))
            found.append((kind, path, why))

    # (what the node is, node, path, name of the field, root of its schema, how many JSON strings we're inside)
    stack, nodes = [("schema" if is_schema(document) else "data", document, "$", "", document, 0)], 0
    while stack:
        nodes += 1
        if len(found) >= MAX_FINDINGS or nodes > MAX_NODES:
            return found, True
        what, node, path, name, root, inside = stack.pop()
        if what == "data":
            if isinstance(node, Int) and too_big(node):
                shown = node if len(node) < 60 else node[:57] + "..."
                why = f"{shown}, JavaScript prints {javascript_prints(node)}" if len(node) < 300 else shown
                add("IN TEXT" if inside else "NUMBER", path, why)
            elif isinstance(node, Float):
                if abs(float(node)) > SAFE:    # a double this big is always a whole number
                    add("FLOAT", path, f"{node[:60]}, the last digits may be gone already")
            elif type(node) is str and inside < 3 and node.lstrip()[:1] in ("{", "["):
                try:
                    stack.append(("data", parse(node), step(path, " (text)"), "", None, inside + 1))
                except (ValueError, RecursionError):
                    pass
            elif isinstance(node, list):
                stack += [("data", v, step(path, f"[{i}]"), name, None, inside) for i, v in reversed(list(enumerate(node)))]
            elif isinstance(node, dict):
                for key, value in reversed(list(node.items())):
                    schema = key in SCHEMA_KEYS and is_schema(value)
                    stack.append(("schema" if schema else "data", value, step(path, "." + key), "" if schema else key, value if schema else None, inside))
            continue
        if not isinstance(node, dict):         # no schema after all, or true and false
            stack.append(("data", node, path, name, None, inside))
            continue
        whole = resolve(node, root)
        nodes += len(whole)
        kinds = whole.get("type")
        kinds = {k.lower() for k in (kinds if isinstance(kinds, list) else [kinds]) if type(k) is str}
        wide = str(whole.get("format", "")).lower() in ("int64", "uint64")
        if kinds & {"integer", "number"} and (wide or looks_like_id(name)) and not bounded(whole):
            add("SCHEMA", path, f"declared as {' or '.join(sorted(kinds))}{', format ' + whole['format'] if wide else ''}. Make it a string")
        for key in node:
            if key not in KEYWORDS:
                stack.append(("data", node[key], step(path, "." + key), "", None, inside))
        for key in ("$defs", "definitions", "properties", "patternProperties"):
            if isinstance(node.get(key), dict):
                stack += [("schema", v, step(step(path, "." + key), "." + k), k, root, inside) for k, v in reversed(list(node[key].items()))]
        for key in ("anyOf", "oneOf", "allOf", "prefixItems"):
            if isinstance(node.get(key), list):
                stack += [("schema", v, step(path, f".{key}[{i}]"), name, root, inside) for i, v in enumerate(node[key])]
        for key in ("items", "additionalProperties"):
            if key in node:
                stack.append(("schema", node[key], step(path, "." + key), name, root, inside))
        if "$ref" in node and whole is not node and not kinds:      # a named field that points at a union or a list
            for key in ("anyOf", "oneOf", "allOf"):
                for i, v in enumerate(whole.get(key) or []):
                    if isinstance(v, dict) and "$ref" not in v:
                        stack.append(("schema", {k: v[k] for k in v if k in ("type", "format", "maximum", "minimum", "enum")}, step(path, f".{key}[{i}]"), name, root, inside))
    return found, False


def documents(text):
    """One JSON document, or one per line."""
    try:
        return [("", parse(text))]
    except json.JSONDecodeError:
        lines = [(i, line) for i, line in enumerate(text.splitlines(), 1) if line.strip()]
        if len(lines) < 2:
            raise
        return [(f" line {i}", parse(line)) for i, line in lines]


def main(files):
    if not files or files[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    code = total = 0
    for file in files:
        try:
            with (sys.stdin.buffer if file == "-" else open(file, "rb")) as f:
                raw = f.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError(f"bigger than {MAX_BYTES // 1_000_000} MB, give me a sample")
            for where, document in documents(raw.decode("utf-8-sig")):
                found, cut = scan(document)
                total += len(found)
                for kind, path, why in found:
                    print(f"{kind:8} {file}{where} {path}: {why}")
                if cut:
                    code = code if found else 2
                    print(f"LIMIT    {file}{where}: stopped early, there may be more", file=sys.stderr)
        except (OSError, ValueError, RecursionError) as e:
            print(f"ERROR    {file}: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            code = 2
    print(f"{total} found")
    return code or int(total > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Tests for tool-id-scan.py: things it must report, and lookalikes it must leave alone. The data is made up,
except the long ID, which is the example in Claude Code issue 78762.

    python tool-id-scan-tests.py        both files in one folder, no packages needed
"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
here = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tool_id_scan", here / "tool-id-scan.py")
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)


def prop(name, schema, **extra):
    return json.dumps({"type": "object", "properties": {name: schema}, **extra})


INT, BIG = {"type": "integer"}, 1915883588174806058
HITS = {
    "OpenAI tool": ("SCHEMA", json.dumps([{"type": "function", "function": {"name": "f", "parameters": json.loads(prop("order_id", INT))}}])),
    "Anthropic tool": ("SCHEMA", json.dumps({"tools": [{"name": "f", "input_schema": json.loads(prop("orderId", INT))}]})),
    "Gemini tool, capitals": ("SCHEMA", json.dumps({"functionDeclarations": [{"name": "f", "parameters": {"type": "OBJECT", "properties": {"id": {"type": "INTEGER"}}}}]})),
    "MCP outputSchema": ("SCHEMA", json.dumps({"result": {"tools": [{"name": "f", "inputSchema": {"type": "object"}, "outputSchema": json.loads(prop("next_id", INT))}]}})),
    "declared as number": ("SCHEMA", prop("chatID", {"type": "number"})),
    "list of IDs": ("SCHEMA", prop("userIDs", {"type": "array", "items": INT})),
    "optional ID, anyOf null": ("SCHEMA", prop("user_id", {"anyOf": [INT, {"type": "null"}]})),
    "type list": ("SCHEMA", prop("user_id", {"type": ["integer", "string"]})),
    "through $ref": ("SCHEMA", prop("order_id", {"$ref": "#/$defs/Big"}, **{"$defs": {"Big": INT}})),
    "nested object": ("SCHEMA", prop("order", json.loads(prop("id", INT)))),
    "int64 without an ID name": ("SCHEMA", prop("ref", {"type": "integer", "format": "int64"})),
    "maximum above 2^53": ("SCHEMA", prop("order_id", {"type": "integer", "maximum": 2 ** 63 - 1})),
    "account_number": ("SCHEMA", prop("account_number", INT)),
    "field called type": ("SCHEMA", json.dumps({"type": "object", "properties": {"type": {"type": "string"}, "channelid": INT}})),
    "long number in a result": ("NUMBER", json.dumps({"id": BIG})),
    "2^53 itself": ("NUMBER", '{"id": 9007199254740992}'),
    "negative": ("NUMBER", '{"id": -9007199254740993}'),
    "5,000 digits": ("NUMBER", '{"id": %s}' % ("9" * 5000)),
    "in a list": ("NUMBER", json.dumps({"rows": [[1, BIG]]})),
    "big default in a schema": ("NUMBER", prop("page", {"type": "integer", "default": BIG})),
    "JSON inside MCP text": ("IN TEXT", json.dumps({"content": [{"type": "text", "text": json.dumps({"id": BIG})}]})),
    "already a float": ("FLOAT", '{"id": 1.915883588174806e+18}'),
    "result with a field called properties": ("NUMBER", json.dumps({"id": BIG, "properties": {"name": "x"}})),
    "ID inside properties": ("NUMBER", json.dumps({"type": "Feature", "properties": {"ref": BIG, "size": {"width": 3}}})),
    "JSON Lines": ("NUMBER", '{"id": 1}\n{"id": %d}\n' % BIG),
}
LOOKALIKES = {
    "string ID": prop("order_id", {"type": "string"}),
    "string with format int64": prop("order_id", {"type": "string", "format": "int64"}),
    "safe maximum, as zod 4 writes it": prop("order_id", {"type": "integer", "minimum": -9007199254740991, "maximum": 9007199254740991}),
    "small enum": prop("plan_id", {"type": "integer", "enum": [1, 2, 3]}),
    "quantity": prop("quantity", INT),
    "page_number": prop("page_number", INT),
    "number_of_orders": prop("number_of_orders", INT),
    "width, valid, paid, grid, idle, video": json.dumps({"type": "object", "properties": {k: INT for k in ("width", "valid", "paid", "grid", "idle", "video", "humidity", "bid", "identity_count")}}),
    "big maximum on a counter": prop("bytes", {"type": "integer", "maximum": 2 ** 63 - 1}),
    "boolean is_valid_id": prop("is_valid_id", {"type": "boolean"}),
    "long ID in quotes": json.dumps({"id": str(BIG)}),
    "digits in a sentence": json.dumps({"text": f"Order {BIG} shipped"}),
    "largest safe integer": '{"id": 9007199254740991}',
    "millisecond timestamp": '{"at": 1766650000000}',
    "small float": '{"price": 12500.0, "tiny": 1e-20}',
    "text that only starts like JSON": '{"text": "{not json 1915883588174806058"}',
    "a $ref to itself": prop("order", {"$ref": "#/$defs/A"}, **{"$defs": {"A": {"$ref": "#/$defs/A"}}}),
}

bad = 0
for name, (kind, text) in HITS.items():
    found = [f for _, d in scanner.documents(text) for f in scanner.scan(d)[0]]
    if [f[0] for f in found] != [kind]:
        bad += 1
        print("WRONG hit", name, found)
for name, text in LOOKALIKES.items():
    found = [f for _, d in scanner.documents(text) for f in scanner.scan(d)[0]]
    if found:
        bad += 1
        print("WRONG lookalike", name, found)

ends = {"clean": ('{"id": "1"}', 0), "found": (json.dumps({"id": BIG}), 1), "broken": ('{"id": 0001}', 2), "too many": (json.dumps([BIG] * 5000), 1),
        "too many, none bad": ("[" + "1," * 2_100_000 + "1]", 2), "long key, long list": ('{"%s": [%s1]}' % ("k" * 1_000_000, "1," * 20_000), 0),
        "too deep": ("[" * 200_000, 2), "too big": ("[" + "1," * 10_500_000 + "1]", 2)}
with tempfile.TemporaryDirectory() as folder:
    for name, (text, code) in ends.items():
        file = pathlib.Path(folder, "x.json")
        file.write_text(text)
        run = subprocess.run([sys.executable, here / "tool-id-scan.py", file], capture_output=True, text=True, timeout=60)
        if run.returncode != code or "Traceback" in run.stderr or (name == "too big") != ("bigger than" in run.stderr):
            bad += 1
            print("WRONG exit code", name, run.returncode, run.stderr[-300:])
print(f"{len(HITS)} hits, {len(LOOKALIKES)} lookalikes, {len(ends)} exit codes: {'all correct' if not bad else f'{bad} WRONG'}")
sys.exit(bad > 0)

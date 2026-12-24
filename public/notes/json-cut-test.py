"""Cut JSON after every character, hand the pieces to repair libraries, compare
what comes back with the uncut document.

    pip install json-repair jiter partial-json-parser
    npm install jsonrepair partial-json          # optional, needs Node
    python json-cut-test.py                      # prints the tables
    python json-cut-test.py --csv out.csv        # one row per cut, one column per library
    python json-cut-test.py --tokens             # cut at token boundaries (needs tiktoken)

Put finished_fields.py in the same folder. Libraries you don't have are skipped.
The payloads are made up. Swap in your own: the rates depend on them.
"""
import collections
import csv
import json
import re
import subprocess
import sys
from importlib import metadata

from finished_fields import Unfinished, closed, finished, read_args

PAYLOADS = {
    "tool: refund": '{"order_id":"A-10442","currency":"EUR","reason":"Arrived broken","notify":false,"amount":12500}',
    "tool: booking": '{"name": "Mira Olsen", "slot": {"start": "2026-12-26T14:30:00+01:00", "minutes": 45}, '
                     '"party_size": 14, "tags": ["new", "window"], "deposit": 49.95, "confirmed": true}',
    "tool: email": '{"to":["mira@example.com","kai@example.com"],"cc":null,"subject":"Re: your \\"urgent\\" order",'
                   '"body":"Hi Mira,\\n\\nyour order ships on Friday, not Thursday.\\n\\nKai","send_now":false}',
    "tool: stock": '{"warehouse":7,"changes":[{"sku":"B-220","delta":-120},{"sku":"C-4","delta":36},'
                   '{"sku":"A-104","delta":-1500}],"dry_run":true}',
    "extract: invoice": json.dumps({"invoice_no": "INV-20931", "date": "2026-11-30", "vendor": "Nordlys Kaffe AS",
                                    "lines": [{"item": "Beans, dark, 1 kg", "qty": 24, "price": 18.5},
                                              {"item": "Filter paper", "qty": 1000, "price": 0.045}],
                                    "tax": 122.25, "total": 611.25, "paid": False}, indent=2),
    "extract: people": '[{"name": "Ana Duarte", "age": 34, "city": "Porto", "vip": true}, '
                       '{"name": "Zo\\u00eb Blum", "age": 107, "city": "Bern", "vip": false}, '
                       '{"name": "Li Wei", "age": 28, "city": null, "vip": false}]',
    "extract: call": '{"outcome":"callback","summary":"Customer said the \\"new\\" router drops out at night. Wants a '
                     'call after 18:00, not before.","sentiment":-0.35,"minutes":12,"follow_up":true,"agent":null}',
    "extract: sensor": '{"site":"roof-2","lat":-33.8688,"lon":151.2093,"serial":884213907,"leak_rate":1.5e-4,'
                       '"readings":[21.5,21.75,220,19],"ok":true}',
}

NODE = r"""
const cuts = JSON.parse(require("fs").readFileSync(0)), out = {};
const add = (name, file, make) => { try { const m = require(file); out[name] = cuts.map(c => {
  try { const v = make(m, c); return v === undefined ? {} : {v} } catch (e) { return {} } }) } catch (e) {} };
add("jsonrepair", "jsonrepair", (m, c) => JSON.parse(m.jsonrepair(c)));
add("partial-json", "partial-json", (m, c) => m.parse(c));
add("partial-json, OBJ | ARR", "partial-json", (m, c) => m.parse(c, m.Allow.OBJ | m.Allow.ARR));
console.log(JSON.stringify(out));
"""


def libraries():
    libs = {}
    try:
        import jiter
        libs["jiter, partial_mode=True"] = lambda s: jiter.from_json(s.encode(), partial_mode=True)
        libs["jiter, trailing-strings"] = lambda s: jiter.from_json(s.encode(), partial_mode="trailing-strings")
    except ImportError:
        pass
    try:
        import json_repair
        libs["json_repair"] = json_repair.loads
        libs["json_repair, stream_stable=True"] = lambda s: json_repair.loads(s, stream_stable=True)
        libs["json_repair, strict=True"] = lambda s: json_repair.loads(s, strict=True)
    except ImportError:
        pass
    try:
        import partial_json_parser as p
        libs["partial_json_parser"] = p.loads
        libs["partial_json_parser, OBJ | ARR"] = lambda s: p.loads(s, p.OBJ | p.ARR)
    except ImportError:
        pass
    libs["finished_fields.py, finished()"] = lambda s: finished(s)[0]
    libs["json.loads"] = json.loads
    return libs


def run_all(cuts):
    """{library: [("value", v) or ("raises", None), ...]}"""
    out = {}
    for name, load in libraries().items():
        out[name] = []
        for c in cuts:
            try:
                out[name].append(("value", load(c)))
            except Exception:
                out[name].append(("raises", None))
    try:
        r = subprocess.run(["node", "-e", NODE], input=json.dumps(cuts), capture_output=True, text=True)
        for name, rows in json.loads(r.stdout).items():
            out[name] = [("value", x["v"]) if "v" in x else ("raises", None) for x in rows]
    except (OSError, ValueError):
        print("(no Node, skipping the npm packages)", file=sys.stderr)
    return dict(sorted(out.items(), key=lambda kv: kv[0].lower()))


def where(full, i):
    """What was the model writing when it got cut after i characters?"""
    for m in re.finditer(r'(?P<text>"(?:[^"\\]|\\.)*")(?P<key>\s*:)?|(?P<number>-?\d[\d.eE+-]*)|(?P<word>true|false|null)', full):
        start, end = m.span("text") if m["text"] else m.span()
        if start < i < end:
            return "a key" if m["key"] else "a string" if m["text"] else "a number" if m["number"] else "true, false or null"
        if i == end and m["number"]:
            return "right after a number"
    return "between values"


def wrong(out, full, spot):
    """Every way `out` says something the full document doesn't. Missing things aren't listed."""
    if isinstance(full, dict) and isinstance(out, dict):
        for k, v in out.items():
            yield from wrong(v, full[k], spot) if k in full else ["invented or garbled"]
    elif isinstance(full, list) and isinstance(out, list) and len(out) <= len(full):
        for a, b in zip(out, full):
            yield from wrong(a, b, spot)
    elif out is full or (type(out) in (int, float) and type(full) in (int, float) and out == full):
        pass
    elif isinstance(out, str) and isinstance(full, str) and full.startswith(out) and spot == "a string":
        if out != full:
            yield "short text"
    elif isinstance(out, str) and out == full:
        pass
    elif type(out) in (int, float) and type(full) in (int, float):
        yield "wrong number"
    else:
        yield "invented or garbled"


def judge(result, full, spot):
    kind, out = result
    if kind == "raises":
        return kind
    found = set(wrong(out, full, spot))
    return next((w for w in ("invented or garbled", "wrong number", "short text") if w in found), "right so far")


def fits(out, full):
    """A strict schema check: same keys, all required, same types. List length isn't checked."""
    if isinstance(full, dict):
        return isinstance(out, dict) and out.keys() == full.keys() and all(fits(out[k], full[k]) for k in full)
    if isinstance(full, list):
        return isinstance(out, list) and all(any(fits(x, y) for y in full) for x in out)
    number = (int, float)
    return type(out) is type(full) or (type(out) in number and type(full) in number)


def table(rows, first, columns):
    width = max(len(r) for r in rows) + 2
    print(first.ljust(width) + "".join(c.rjust(max(len(c), 6) + 3) for c in columns))
    for name, counts in rows.items():
        print(name.ljust(width) + "".join(str(counts[c]).rjust(max(len(c), 6) + 3) for c in columns))


def main():
    for p in ("jiter", "json-repair", "partial-json-parser"):
        try:
            print(p, metadata.version(p), end="  ")
        except metadata.PackageNotFoundError:
            pass
    cuts = [(name, text, i) for name, text in PAYLOADS.items() for i in range(1, len(text))]
    if "--tokens" in sys.argv:
        import tiktoken
        enc, cuts = tiktoken.get_encoding("o200k_base"), []
        for name, text in PAYLOADS.items():
            ids = enc.encode(text)
            cuts += [(name, text, len(enc.decode(ids[:n]))) for n in range(1, len(ids))]
    full = {name: json.loads(text) for name, text in PAYLOADS.items()}
    spots = [where(text, i) for _, text, i in cuts]
    pieces = [text[:i] for _, text, i in cuts]
    results = run_all(pieces)
    print(f"\n{len(cuts)} cuts in {len(PAYLOADS)} documents:",
          ", ".join(f"{n} in {s}" for s, n in collections.Counter(spots).most_common()))

    outcomes = ["raises", "right so far", "short text", "wrong number", "invented or garbled"]
    verdicts = {lib: [judge(r, full[c[0]], s) for r, c, s in zip(rs, cuts, spots)] for lib, rs in results.items()}
    print("\nWhat came back")
    table({lib: collections.Counter(v) for lib, v in verdicts.items()}, "", outcomes)

    print("\nCut while the model was writing a number")
    inside = [n for n, s in enumerate(spots) if s == "a number"]
    table({lib: collections.Counter(v[n] for n in inside) for lib, v in verdicts.items()}, "", outcomes)

    print("\nNot the full document, and a schema with every field required says it's fine")
    passed = {lib: collections.Counter() for lib in results}
    for lib, rs in results.items():
        for r, c, v in zip(rs, cuts, verdicts[lib]):
            if r[0] == "value" and r[1] != full[c[0]] and fits(r[1], full[c[0]]):
                passed[lib]["list too short" if v == "right so far" else "wrong value"] += 1
    table(passed, "", ["wrong value", "list too short"])

    broken = {"trailing comma": lambda t: re.sub(r"(\s*[}\]])$", r",\1", t),
              "Python True/False/None": lambda t: t.replace("true", "True").replace("false", "False").replace("null", "None"),
              "code fence": lambda t: f"```json\n{t}\n```",
              "unquoted keys": lambda t: re.sub(r'"(\w+)"(\s*:)', r"\1\2", t)}
    try:
        import json_repair
        silent = collections.Counter()
        for piece, v in zip(pieces, verdicts["json_repair"]):
            if v in ("wrong number", "short text"):
                log = json_repair.repair_json(piece, return_objects=True, logging=True)[1]
                silent[v, "empty log" if not log else "something in the log"] += 1
        print("\njson_repair with logging=True:", ", ".join(f"{v}, {log}: {n}" for (v, log), n in sorted(silent.items())))
        print("\nread_args(text, 'stop', repair=json_repair.loads): the finish signal says done")
        for name, breaks in {"cut, otherwise valid": lambda t: t, **broken}.items():
            ok = refused = bad = 0
            whole = 0
            for doc, text in PAYLOADS.items():
                text = breaks(text)
                try:
                    whole += read_args(text, "stop", json_repair.loads) == full[doc]
                except ValueError:
                    pass
                for i in range(1, len(text)):
                    try:
                        same = read_args(text[:i], "stop", json_repair.loads) == full[doc]
                        ok, bad = ok + same, bad + (not same)
                    except ValueError:
                        refused += 1
            print(f"  {name:24} whole: {whole}/{len(PAYLOADS)} right   cut: {refused} refused, {ok} right, {bad} wrong")
    except ImportError:
        pass

    if "--csv" in sys.argv:
        with open(sys.argv[sys.argv.index("--csv") + 1], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["document", "cut_after", "last_characters", "cut_inside", *verdicts])
            for n, (name, text, i) in enumerate(cuts):
                w.writerow([name, i, json.dumps(pieces[n][-12:])[1:-1], spots[n], *(v[n] for v in verdicts.values())])


if __name__ == "__main__":
    main()

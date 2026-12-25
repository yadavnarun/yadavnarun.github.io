#!/usr/bin/env python3
"""96 made-up amounts in six ways of writing, through Python number parsers.

    python3 amount_parsers.py                    counts for whatever is installed
    python3 amount_parsers.py --csv out.csv      every amount, every parser
    python3 amount_parsers.py --list list.json   writes the amounts for amount_parsers.mjs

Needs nothing. Tests Babel, Pydantic and json_repair if they're installed. Sends nothing.
"""
import csv
import json
import re
import sys
from decimal import Decimal

VALUES = ("0.75 12.50 950.00 1250.00 48900.50 100000.00 1234567.89 "      # two decimals
          "950 1250 48900 100000 1250000 "                                # printed without decimals
          "0.125 1.250 12.345 1250.375").split()                          # three decimals
STYLES = {"German": (".", ","), "French": ("\u202f", ","), "Swiss": ("\u2019", "."),
          "Indian": (",", "."), "US": (",", "."), "plain": ("", ".")}


def write(value, style):
    group, mark = STYLES[style]
    whole, _, part = value.partition(".")
    if style == "Indian" and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        whole = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head) + "," + tail
    else:
        whole = re.sub(r"(?<=\d)(?=(?:\d{3})+$)", group, whole)
    return whole + (mark + part if part else "")


AMOUNTS = [(style, write(v, style), v) for style in STYLES for v in VALUES]


def parsers():
    yield "float()", "", float
    yield "Decimal()", "", Decimal
    yield "float()", "commas removed first", lambda s: float(s.replace(",", ""))
    yield "float()", "all but digits and points removed", lambda s: float(re.sub(r"[^\d.]", "", s))
    yield "json.loads", "amount as a JSON number", lambda s: json.loads('{"a": %s}' % s)["a"]
    try:
        import babel
        from babel.numbers import parse_decimal
        for loc in ("de_DE", "fr_FR", "de_CH", "en_IN", "en_US"):
            for strict in (False, True):
                yield (f"Babel {babel.__version__}", loc + (", strict" if strict else ""),
                       lambda s, l=loc, k=strict: parse_decimal(s, locale=l, strict=k))
    except ImportError:
        pass
    try:
        import pydantic
        for t in (float, Decimal):
            for strict in (False, True):
                a = pydantic.TypeAdapter(t)
                yield (f"Pydantic {pydantic.VERSION}", f"{t.__name__}, JSON string" + (", strict" if strict else ""),
                       lambda s, a=a, k=strict: a.validate_json(json.dumps(s), strict=k))
            a = pydantic.TypeAdapter(dict[str, t])
            yield (f"Pydantic {pydantic.VERSION}", f"{t.__name__}, JSON number",
                   lambda s, a=a: a.validate_json('{"a": %s}' % s)["a"])
    except ImportError:
        pass
    try:
        import json_repair
        yield "json_repair", "amount as a JSON number", lambda s: json_repair.loads('{"a": %s, "b": 1}' % s)["a"]
    except ImportError:
        pass


def judge(parse, text, truth):
    try:
        got = parse(text)
    except Exception:
        return "rejected", ""
    if got is None or isinstance(got, (str, bool, dict, list)) or got != got:
        return "rejected", repr(got)
    return ("right" if Decimal(str(got)) == Decimal(truth) else "wrong"), str(got)


def main(argv):
    if argv[:1] == ["--list"]:
        with open(argv[1], "w", encoding="utf-8") as f:
            json.dump(AMOUNTS, f, ensure_ascii=False)
        return
    rows = []
    print(f"{'parser':18}{'setting':36}{'right':>6}{'wrong':>6}{'rejected':>9}   1.250     1.250,00")
    for name, setting, parse in parsers():
        n = {"right": 0, "wrong": 0, "rejected": 0}
        for style, text, truth in AMOUNTS:
            verdict, got = judge(parse, text, truth)
            n[verdict] += 1
            rows.append([name, setting, style, text, truth, got, verdict])
        show = [judge(parse, t, "0")[1] or "rejected" for t in ("1.250", "1.250,00")]
        print(f"{name:18}{setting:36}{n['right']:6}{n['wrong']:6}{n['rejected']:9}   {show[0]:9} {show[1]}")
    seen = {}
    for _, text, truth in AMOUNTS:
        seen.setdefault(text, []).append(Decimal(truth))
    clash = {t: v for t, v in seen.items() if len(set(v)) > 1}
    best = sum(max(v.count(x) for x in v) for v in seen.values())
    print(f"\n{len(AMOUNTS)} amounts, {len(seen)} different texts. Same text, two values: {', '.join(clash)}"
          f"\nbest possible without knowing the style: {best} of {len(AMOUNTS)}")
    if argv[:1] == ["--csv"]:
        with open(argv[1], "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow("parser setting style printed true_value got verdict".split())
            w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1:])

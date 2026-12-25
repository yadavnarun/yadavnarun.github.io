#!/usr/bin/env python3
"""Turn invoice amounts, exactly as printed, into numbers. Or say why that can't be done.

    python3 amounts_as_printed.py invoice.json
    python3 amounts_as_printed.py -              reads the JSON from stdin
    python3 amounts_as_printed.py --one 1.250    every reading of a single amount

invoice.json holds text, never numbers. Leave out what isn't printed:

    {"currency": "EUR",
     "lines": [{"quantity": "3", "unit_price": "1.250", "total": "3.750"}],
     "subtotal": "3.750", "tax_rate": "19 %", "tax": "712,50", "total": "4.462,50"}

It picks one decimal mark for the money and one for the quantities:
  1. from the shape of every amount (12,50 can only be a decimal comma).
     The tax rate has no say: 19.0 % can stand next to money in another style
  2. from the sums (quantity x price, line sum, tax, total)
  3. from the currency: a EUR total has no third decimal (ISO 4217). Off with --no-currency

status is "settled", "ambiguous" (more than one reading fits) or "conflict" (none fits).
Exit code: 0 settled and no sum is off (see sums_checked), 1 a person should look, 2 bad input.
Python 3.9+, standard library only. Reads one file, sends nothing anywhere.
"""
import json
import re
import sys
from decimal import Decimal

MAX_TEXT, MAX_LINES = 30, 1000
MARKS = {".": "decimal point", ",": "decimal comma"}
SPACES = " \u00a0\u202f\u2009"
QUOTES = "'\u2019"

# ISO 4217 list one, published 2026-09-17. Everything not listed here has 2, or none defined.
# IQD is left out on purpose: ISO says 3, Unicode CLDR says 0.
MINOR = {**dict.fromkeys("BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF".split(), 0),
         **dict.fromkeys("BHD JOD KWD LYD OMR TND".split(), 3),
         **dict.fromkeys("CLF UYW".split(), 4)}
TWO = set("AUD BRL CAD CHF CNY COP CZK DKK EUR GBP HKD HUF IDR ILS INR MXN MYR NOK NZD "
          "PHP PLN RON SEK SGD THB TRY TWD USD ZAR".split())      # add yours

GROUPED = re.compile(r"[0-9]{1,3}(?:([^0-9])[0-9]{3})(?:\1[0-9]{3})*|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}")


def readings(text):
    """{decimal mark: (value, decimals, grouping mark)} for one printed amount."""
    if not isinstance(text, str):
        raise ValueError(f"{text!r} is not text. Ask the model for the amount as printed")
    if len(text) > MAX_TEXT:
        raise ValueError(f"an amount is longer than {MAX_TEXT} characters")
    s = text.strip()
    for _ in range(3):      # US$ 1,250.00 and 1.250,00 EUR
        s = re.sub(r"^(?:[A-Za-z]{1,3}(?![A-Za-z])\.?|[$€£¥₹₩₫฿₺₽])\s*|\s*(?:(?<![A-Za-z])[A-Za-z]{1,3}\.?|[$€£¥₹₩₫฿₺₽%])$", "", s).strip()
    s = re.sub(r"([.,])[-\u2013\u2014]{1,2}$", r"\g<1>00", s)      # 1.250,- means no cents
    negative = s.startswith(("-", "\u2212")) or s.endswith("-") or (s[:1] == "(" and s[-1:] == ")")
    s = s.strip("-\u2212()").strip()
    for c in SPACES:
        s = s.replace(c, " ")
    for c in QUOTES:
        s = s.replace(c, "'")
    out = {}
    for mark in MARKS:
        whole, found, part = s.partition(mark)
        if found and not re.fullmatch(r"[0-9]+", part):
            continue
        whole = whole or ("0" if found else "")      # .75
        group = GROUPED.fullmatch(whole)
        if not re.fullmatch(r"[0-9]+", whole) and not group:
            continue
        used = "".join(sorted(set(re.sub(r"[0-9]", "", whole))))
        if used == mark or (used and whole[0] == "0"):     # 0.125 is never 125
            continue
        value = Decimal(re.sub(r"[^0-9]", "", whole) + ("." + part if part else ""))
        out[mark] = (-value if negative else value, len(part), used)
    if not out:
        raise ValueError(f"{text!r} does not look like an amount")
    return out


def check_sums(inv, value_of):
    """(sums tried, sums that rule this reading out, small differences)."""
    tried, broken, small = 0, [], []

    def compare(name, left, right, terms=1):
        nonlocal tried
        tried += 1
        gap, step = abs(left - right[0]), Decimal(1).scaleb(-right[1])
        if gap > max(step * terms, abs(right[0]) / 200):    # a wrong mark is off by far more than 0.5%
            broken.append(f"{name}: {left.normalize():f} is not {right[0]:f}")
        elif gap > step * terms:
            small.append(f"{name}: off by {gap.normalize():f}")

    totals = []
    for i in range(1, len(inv.get("lines") or []) + 1):
        q, p, t = (value_of(f"line {i} {k}") for k in ("quantity", "unit_price", "total"))
        totals.append(t)
        if q and p and t:
            compare(f"line {i}, quantity x price", q[0] * p[0], t)
    sub, rate, tax, total = map(value_of, ("subtotal", "tax_rate", "tax", "total"))
    if totals and all(totals):
        if sub:
            compare("line sum", sum(t[0] for t in totals), sub, len(totals))
        elif total and tax:
            compare("line sum plus tax", sum(t[0] for t in totals) + tax[0], total, len(totals) + 1)
    if sub and rate and tax:
        compare("tax", sub[0] * rate[0] / 100, tax)
    if sub and tax and total:
        compare("total", sub[0] + tax[0], total)
    return tried, broken, small


def possible_marks(amounts, printed):
    """Marks that every one of these amounts allows, and why the others are out."""
    left, why = [], {}
    for mark in MARKS:
        clash = [n for n, r in amounts.items() if mark not in r]
        if clash:
            why[mark] = f"{clash[0]} is printed {printed[clash[0]]}"
        elif len({r[mark][2] for r in amounts.values()} - {""}) > 1:
            why[mark] = "it needs two different thousands separators"
        else:
            left.append(mark)
    return left, why


def read_invoice(inv, use_sums=True, use_currency=True, same_mark=False):
    """same_mark=True trusts the quantities to use the same mark as the money. See the note first."""
    lines = inv.get("lines") or []
    if len(lines) > MAX_LINES:
        raise ValueError(f"more than {MAX_LINES} lines")
    printed = {f"line {i} {k}": line[k] for i, line in enumerate(lines, 1)
               for k in ("quantity", "unit_price", "total") if line.get(k) is not None}
    printed.update({k: inv[k] for k in ("subtotal", "tax_rate", "tax", "total") if inv.get(k) is not None})
    if not printed:
        raise ValueError("no amounts given")
    amounts = {name: readings(text) for name, text in printed.items()}
    if "tax_rate" in amounts:       # nobody charges 19,000 %, so take the small reading and let the money decide alone
        low = min(amounts["tax_rate"].values(), key=lambda r: abs(r[0]))
        amounts["tax_rate"] = dict.fromkeys(MARKS, (low[0], low[1], ""))
    ambiguous = [n for n, r in amounts.items() if len(r) == 2 and r["."][0] != r[","][0]]
    counts = {n: r for n, r in amounts.items() if n.endswith("quantity")}
    money = {n: r for n, r in amounts.items() if n not in counts}
    money_marks, why = possible_marks(money, printed)
    count_marks, why_counts = possible_marks(counts, printed)

    def reading(m, k):
        return {n: r[k if n in counts else m] for n, r in amounts.items()}

    left = {}       # different values -> (money mark, quantity mark). The same mark for both comes first
    for m, k in sorted(((m, k) for m in money_marks for k in count_marks), key=lambda x: x[0] != x[1]):
        if m == k or not same_mark:
            left.setdefault(tuple(v[0] for v in reading(m, k).values()), (m, k))
    pairs, steps = list(left.values()), ["shape"] if ambiguous and (why or why_counts) else []
    if not pairs:
        return {"status": "conflict", "why": list({**why_counts, **why}.values()) or ["marks differ"]}
    sums = {pair: check_sums(inv, reading(*pair).get) for pair in pairs}
    if use_sums:
        fits = [x for x in pairs if not sums[x][1]]
        if not fits:
            return {"status": "conflict", "why": [f"{MARKS[x[0]]}: {sums[x][1][0]}" for x in pairs]}
        if len(fits) < len(pairs):
            steps.append("sums")
        pairs = fits
    code = str(inv.get("currency", "")).upper()
    minor = MINOR.get(code, 2 if code in TWO else None)
    if use_currency and minor is not None and len({m for m, _ in pairs}) == 2:
        totals = [n for n in money if n.endswith("total") or n == "tax"]
        fits = [x for x in pairs if all(money[n][x[0]][1] <= minor for n in totals)]
        if 0 < len(fits) < len(pairs):
            pairs, steps = fits, steps + [f"{code} has {minor} decimals"]

    def values(pair):
        return {n: f"{v:.{places}f}" for n, (v, places, _) in reading(*pair).items()}

    if len({m for m, _ in pairs}) == 1 and len(pairs) == 2:     # only the quantities are open
        pairs, steps = pairs[:1], steps + ["quantities assumed to use the same mark"]
    if len(pairs) > 1:
        tried = sums[pairs[0]][0]
        return {"status": "ambiguous", "ambiguous_amounts": ambiguous,
                "why": f"every sum works in each reading ({tried} checked)" if tried and use_sums else "no sum was checked",
                "readings": [values(x) for x in pairs]}
    tried, _, small = sums[pairs[0]]
    return {"status": "settled", "settled_by": steps, "values": values(pairs[0]),
            "sums_checked": tried, "sums_off": small}


def main(argv):
    use_currency = "--no-currency" not in argv
    argv = [a for a in argv if a != "--no-currency"]
    try:
        if len(argv) == 2 and argv[0] == "--one":
            for mark, (value, decimals, _) in readings(argv[1]).items():
                print(f"{MARKS[mark]:14} {value:.{decimals}f}")
            return 0
        if len(argv) != 1:
            print(__doc__)
            return 2
        if argv[0] == "-":
            text = sys.stdin.read(2_000_001)
        else:
            with open(argv[0], encoding="utf-8") as f:
                text = f.read(2_000_001)
        if len(text) > 2_000_000:
            raise ValueError("the file is over 2 MB")
        result = read_invoice(json.loads(text), use_currency=use_currency)
    except (OSError, ValueError, AttributeError, TypeError, ArithmeticError, RecursionError) as e:
        print(f"can't read this: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0 if result["status"] == "settled" and not result["sums_off"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

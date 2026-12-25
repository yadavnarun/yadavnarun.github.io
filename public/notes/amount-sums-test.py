#!/usr/bin/env python3
"""How many ambiguous amounts do the sums on an invoice settle? Made-up invoices, fixed seed.

    python3 amount-sums-test.py [invoices per kind, default 1000]

Needs amounts_as_printed.py next to it. Standard library only, sends nothing.
"""
import itertools
import os
import random
import re
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal as D

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from amounts_as_printed import read_invoice, readings  # noqa: E402

KINDS = ["cents on every amount", "no decimals printed", "no decimals, every quantity 1",
         "no decimals, weights like 1.500", "3-decimal prices, totals with cents", "3-decimal currency"]


def write(value, places, mark):
    group = "," if mark == "." else "."
    return f"{value:,.{places}f}".replace(",", "g").replace(".", mark).replace("g", group)


def make(rng, kind, mark):
    """One invoice: (as printed, true values)."""
    k, places, rate, code = KINDS.index(kind), 2, 19, "EUR"
    lines, inv, true = [], {"lines": []}, {}
    for _ in range(rng.randint(1, 6)):
        q, qp, p, pp = D(rng.randint(1, 20)), 0, D(rng.randint(1, 99) * 100), 0     # whole hundreds
        if k == 0:
            q, p, pp = D(rng.randint(1, 5000)), D(rng.randint(50, 500000)) / 100, 2
        if k == 2:
            q = D(1)
        if k == 3:
            q, qp = D(rng.randint(1, 60)) / 2, 3
        if k == 4:
            q, p, pp = D(rng.randint(1, 5000)), D(rng.randint(500, 9999)) / 1000, 3
        if k == 5:
            p, pp = D(rng.randint(100, 99999)) / 1000, 3
        lines.append((q, qp, p, pp))
    if k in (1, 2, 3):
        places = 0
    if k == 5:
        places, rate, code = 3, 5, "KWD"
    unit = D(1).scaleb(-places)
    sub = D(0)
    for i, (q, qp, p, pp) in enumerate(lines, 1):
        t = (q * p).quantize(unit, ROUND_HALF_UP)
        sub += t
        inv["lines"].append({"quantity": write(q, qp, mark), "unit_price": write(p, pp, mark),
                             "total": write(t, places, mark)})
        true.update({f"line {i} quantity": q, f"line {i} unit_price": p, f"line {i} total": t})
    tax = (sub * rate / 100).quantize(unit, ROUND_HALF_UP)
    for name, v in (("subtotal", sub), ("tax", tax), ("total", sub + tax)):
        inv[name], true[name] = write(v, places, mark), v
    inv["currency"], inv["tax_rate"], true["tax_rate"] = code, str(rate), D(rate)
    return inv, true


def free_readings(inv):
    """Let every amount pick its own mark. (combinations where all sums work, amounts pinned down)."""
    def options(text):
        return list({v: (int(v * 1000), 10 ** (3 - d)) for v, d, _ in readings(text).values()}.values())

    names, opts = [], []
    for i, line in enumerate(inv["lines"], 1):
        good = {}
        for q, p, t in itertools.product(*(options(line[k]) for k in ("quantity", "unit_price", "total"))):
            if abs(q[0] * p[0] - t[0] * 1000) <= t[1] * 1000:
                good.setdefault(t, []).append((q, p))
        opts.append(good)
        names.append(f"line {i} ")
    rate = int(inv["tax_rate"])
    ends = [(s, x, g) for s, x, g in itertools.product(*(options(inv[k]) for k in ("subtotal", "tax", "total")))
            if abs(s[0] * rate - x[0] * 100) <= x[1] * 100 and abs(s[0] + x[0] - g[0]) <= g[1]]
    count, seen = 0, {}
    for pick in itertools.product(*opts):
        total = sum(t[0] for t in pick)
        for s, x, g in ends:
            if abs(total - s[0]) > s[1] * len(pick):
                continue
            ways = 1
            for name, good, t in zip(names, opts, pick):
                ways *= len(good[t])
                seen.setdefault(name + "total", set()).add(t)
                for q, p in good[t]:
                    seen.setdefault(name + "quantity", set()).add(q)
                    seen.setdefault(name + "unit_price", set()).add(p)
            for name, v in (("subtotal", s), ("tax", x), ("total", g)):
                seen.setdefault(name, set()).add(v)
            count += ways
    return count, {n for n, v in seen.items() if len(v) == 1}


def ambiguous(inv):
    flat = {f"line {i} {k}": v for i, line in enumerate(inv["lines"], 1) for k, v in line.items()}
    flat.update({k: inv[k] for k in ("subtotal", "tax", "total")})
    return [n for n, text in flat.items() if len({v for v, _, _ in readings(text).values()}) == 2]


def right(result, true):
    return all(D(v) == true[n] for n, v in result["values"].items())


WAYS = {"shape": {"use_sums": False, "use_currency": False}, "same mark": {"use_currency": False, "same_mark": True},
        "own mark": {"use_currency": False}, "currency": {}}


def broken(rng, what, kind):
    """One invoice with something wrong on purpose, and the marks it was really written with."""
    mark = rng.choice(".,")
    inv, true = make(rng, kind, mark)
    if what == "one digit changed":
        spots = [(line, k) for line in inv["lines"] for k in line] + [(inv, k) for k in ("subtotal", "tax", "total")]
        where, k = rng.choice(spots)
        at = rng.choice([m.start() for m in re.finditer(r"[0-9]", where[k])])
        new = rng.choice([d for d in "123456789" if d != where[k][at]])
        where[k] = where[k][:at] + new + where[k][at + 1:]
        return inv, true, mark
    other = "," if mark == "." else "."
    for i, line in enumerate(inv["lines"], 1):
        line["quantity"] = write(true[f"line {i} quantity"], 3, other)
    return inv, true, mark


def main(n):
    open_rule, survivors = Counter(), {}
    print(f"{n} made-up invoices per kind. Ambiguous amounts, and how many each step settles\n"
          f"{'':38}{'ambig.':>7}{'free':>7}" + "".join(f"{w:>11}" for w in WAYS) + "   wrong   open invoices")
    for kind in KINDS:
        rng = random.Random("amounts " + kind)
        c, survivors[kind] = Counter(), Counter()
        for _ in range(n):
            inv, true = make(rng, kind, rng.choice(".,"))
            amb = ambiguous(inv)
            c["ambiguous"] += len(amb)
            count, pinned = free_readings(inv)
            survivors[kind][count] += 1
            c["free"] += len(pinned & set(amb))
            for way, kw in WAYS.items():
                r = read_invoice(inv, **kw)
                if r["status"] == "settled":
                    c[way] += len(amb)
                    c["wrong"] += not right(r, true)
                else:
                    c[way + " " + r["status"]] += 1
                if way == "own mark" and kind == "no decimals printed":
                    money = [v for k, v in true.items() if k.endswith(("price", "total")) or k == "tax"]
                    open_rule[all(1000 <= v < 1000000 for v in money), r["status"]] += 1
        print(f"{kind:38}{c['ambiguous']:7}{c['free']:7}" + "".join(f"{c[w]:11}" for w in WAYS) + f"{c['wrong']:8}   "
              + ", ".join(f"{w} {c[w + ' ambiguous']}" for w in WAYS)
              + f", conflicts {sum(c[w + ' conflict'] for w in WAYS)}")
    print("\ninvoices by number of readings where every sum works, each amount free to pick its own mark")
    for kind, s in survivors.items():
        print(f"{kind:38}1: {s[1]}, 2: {s[2]}, 3 or 4: {s[3] + s[4]}, 5 or more: {sum(v for k, v in s.items() if k > 4)},"
              f" none: {s[0]}, most: {max(s)}")
    print("\n'no decimals printed', own mark: (every money amount from 1,000 to 999,999, status)")
    for key in sorted(open_rule, key=str):
        print(f"  {key}: {open_rule[key]} invoices")

    print("\nbroken on purpose, all kinds together")
    for what, ways in (("quantities use the other mark", ("same mark", "own mark", "currency")),
                       ("one digit changed", ("currency",))):
        for way in ways:
            rng, c = random.Random(what), Counter()
            for _ in range(n):
                for kind in KINDS:
                    inv, true, mark = broken(rng, what, kind)
                    r = read_invoice(inv, **WAYS[way])
                    verdict = r["status"]
                    if verdict == "settled":
                        if what == "one digit changed":
                            ok = all(D(v) == readings(t)[mark][0] for v, t in
                                     ((r["values"][k], inv[k]) for k in ("subtotal", "tax", "total")))
                        else:
                            ok = right(r, true)
                        verdict += (", right mark" if ok else ", WRONG mark") + (", sums off" if r["sums_off"] else "")
                    c[verdict] += 1
            print(f"  {what}, {way}: {dict(sorted(c.items()))}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)

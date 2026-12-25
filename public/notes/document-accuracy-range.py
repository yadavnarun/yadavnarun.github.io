#!/usr/bin/env python3
"""A vendor quotes accuracy per field. How many documents have a mistake in them?

    python3 document-accuracy-range.py range  --fields 20 --accuracy 98
    python3 document-accuracy-range.py range  --fields 20 --accuracy 98 --perfect 80
    python3 document-accuracy-range.py sample --checked 200 --perfect-docs 160
    python3 document-accuracy-range.py plan   --claim 80 --refuse 70
    python3 document-accuracy-range.py demo > made-up.csv
    python3 document-accuracy-range.py sheet made-up.csv
    python3 document-accuracy-range.py test

range   lowest and highest possible share of documents with a wrong field. Add
        --perfect (share of documents with zero errors) to see how errors bunch up.
        If documents differ in length, give the average number of fields. The high
        end still holds. The low end can then be lower than printed.
sample  exact 95% range (Clopper-Pearson) for the share of perfect documents.
plan    how many random documents to check, and how many may have an error.
sheet   the same numbers from your own checked sample. CSV columns: document,
        field, right (1 or 0), and optionally confidence (0 to 1).
demo    prints a made-up CSV to try sheet with.

Percentages are written as 98, not 0.98. Python 3.9+, standard library only.
Nothing is sent anywhere. MIT licence.
"""
import argparse
import csv
import math
import os
import random
import re
import sys
from fractions import Fraction

MAX_DOCS, MAX_PLAN, MAX_ROWS, MAX_BYTES = 20_000, 3_000, 500_000, 50_000_000


def die(message):
    sys.exit("error: " + message)


def number(text):
    if not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,6})?", text):
        raise argparse.ArgumentTypeError(f"{text[:20]!r} is not a plain number")
    return Fraction(text)


def percent(text):
    value = number(text.strip().removesuffix("%"))
    if 0 < value < 1:
        raise argparse.ArgumentTypeError(f"write {float(value * 100):g}, not {text}")
    if value > 100:
        raise argparse.ArgumentTypeError("must be between 0 and 100")
    return value / 100


def field_count(text):
    value = number(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def count(limit):
    def parse(text):
        if not re.fullmatch("[0-9]{1,6}", text) or not 1 <= int(text) <= limit:
            raise argparse.ArgumentTypeError(f"must be a whole number from 1 to {limit}")
        return int(text)
    return parse


def bad_range(fields, accuracy):
    """Lowest and highest share of documents with at least one wrong field."""
    wrong = 1 - accuracy
    return wrong, min(Fraction(1), fields * wrong)


def cdf(k, n, p):
    """P(X <= k) for a binomial, summed exactly term by term."""
    if k < 0:
        return 0.0
    if k >= n or p <= 0:
        return 1.0
    if p >= 1:
        return 0.0
    a, b, top = math.log(p), math.log1p(-p), math.lgamma(n + 1)
    return min(1.0, math.fsum(
        math.exp(top - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * a + (n - i) * b)
        for i in range(k + 1)))


def solve(f):
    """Root of a function that goes from true to false as p goes from 0 to 1."""
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) else (lo, mid)
    return (lo + hi) / 2


def exact_range(k, n, tail=0.025):
    low = 0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, n, p) < tail)
    high = 1.0 if k == n else solve(lambda p: cdf(k, n, p) > tail)
    return low, high


def plan(claim, refuse, risk=0.05):
    """Smallest sample, and documents with an error allowed in it."""
    good, bad, c = float(1 - claim), float(1 - refuse), -1
    for n in range(1, MAX_PLAN + 1):
        while c + 1 < n and cdf(c + 1, n, bad) <= risk:   # most errors that still stop a bad vendor
            c += 1
        if c >= 0 and 1 - cdf(c, n, good) <= risk:
            return n, c, 1 - cdf(c, n, good), cdf(c, n, bad)
    return None


def pc(x):
    return f"{float(x) * 100:.1f}%"


def show_range(fields, accuracy, perfect=None):
    low, high = bad_range(fields, accuracy)
    wrong = fields * (1 - accuracy)
    print(f"{float(fields):g} fields per document, {pc(accuracy)} of fields right")
    print(f"  wrong fields per 100 documents     {float(100 * wrong):.1f}")
    print(f"  documents with a wrong field       {pc(low)} to {pc(high)}")
    print(f"  if errors were independent         {pc(1 - float(accuracy) ** float(fields))}")
    if perfect is None:
        return
    bad = 1 - perfect
    print(f"  documents with a wrong field, from --perfect   {pc(bad)}")
    if bad > high:
        print("  These two numbers can't come from the same test, unless one was rounded. Ask how each was measured.")
    elif bad < low:
        print("  Only possible if some documents have many more fields than others. Ask.")
    elif bad:
        print(f"  wrong fields in each of those, on average      {float(wrong / bad):.2f}")


def show_sample(good, n):
    low, high = exact_range(good, n)
    print(f"{good} of {n} documents perfect ({pc(good / n)})")
    print(f"  95% range for perfect documents     {pc(low)} to {pc(high)}")
    print(f"  so documents with an error          {pc(1 - high)} to {pc(1 - low)}")


def read_sheet(path):
    docs, seen, scored = {}, set(), None
    if not os.path.isfile(path) or os.path.getsize(path) > MAX_BYTES:
        die(f"{path} is missing, not a normal file, or over {MAX_BYTES // 1_000_000} MB")
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            names = reader.fieldnames or []
            if not {"document", "field", "right"} <= set(names):
                die("the first line needs the columns document, field, right")
            if len(names) > 100:
                die("more than 100 columns, keep only the ones above")
            scored = "confidence" in names
            for i, row in enumerate(reader, 2):
                if i > MAX_ROWS + 1:
                    die(f"more than {MAX_ROWS} rows, check a smaller sample")
                doc, field, right = (str(row[c] or "").strip() for c in ("document", "field", "right"))
                if not doc or not field or right not in ("0", "1"):
                    die(f"line {i}: need a document, a field, and right = 1 or 0")
                if (doc, field) in seen:
                    die(f"line {i}: {doc} / {field} is there twice")
                seen.add((doc, field))
                conf = None
                if scored:
                    try:
                        conf = float(row["confidence"])
                    except (TypeError, ValueError):
                        conf = -1.0
                    if not 0 <= conf <= 1:
                        die(f"line {i}: confidence must be a number from 0 to 1")
                docs.setdefault(doc, []).append((right == "1", conf))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        die(f"can't read {path}: {e}")
    if not docs:
        die("no rows")
    if len(docs) > MAX_DOCS:
        die(f"more than {MAX_DOCS} documents, check a smaller sample")
    return list(docs.values()), scored


def sweep(docs, cut):
    """Send a document to a person if any field scores under the cut."""
    sent = fine = slipped = half = 0
    for d in docs:
        wrong = any(not r for r, _ in d)
        flagged = any(c < cut for _, c in d)
        sent += flagged
        fine += flagged and not wrong
        slipped += wrong and not flagged
        half += flagged and any(not r and c >= cut for r, c in d)
    return sent, fine, slipped, half


def show_sheet(path):
    docs, scored = read_sheet(path)
    n, fields = len(docs), sum(map(len, docs))
    wrong = sum(not r for d in docs for r, _ in d)
    good = sum(all(r for r, _ in d) for d in docs)
    print(f"{n} documents, {fields} fields, {pc(1 - wrong / fields)} of fields right")
    show_sample(good, n)
    if good < n:
        print(f"  wrong fields per bad document       {wrong / (n - good):.2f}")
    if scored:
        print("\nSend a document to a person if any field scores under the cut")
        print("  cut   sent  of those fine  wrong, not sent  sent, with a wrong field above the cut")
        for cut in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
            sent, fine, slipped, half = sweep(docs, cut)
            print(f"  {cut:<4}{sent:>6}{fine:>15}{slipped:>17}{half:>12}")


def demo_docs(n=1000, fields=20, seed=7):
    """Made up. 1 document in 10 is a bad scan with 10% wrong fields, the rest have 1.11%."""
    rng = random.Random(seed)
    for d in range(n):
        p = 0.10 if rng.random() < 0.10 else 0.10 / 9
        for f in range(fields):
            right = rng.random() >= p
            conf = rng.betavariate(40, 1.2) if right else rng.betavariate(5, 2)
            yield f"doc-{d + 1:04}", f"field-{f + 1:02}", int(right), round(conf, 3)


def tests():
    F = Fraction
    assert bad_range(20, F(98, 100)) == (F(2, 100), F(40, 100))
    assert bad_range(60, F(98, 100)) == (F(2, 100), 1)
    # every way to spread w wrong fields over 4 documents with 3 fields
    seen = {}
    for a in range(4):
        for b in range(4):
            for c in range(4):
                for d in range(4):
                    seen.setdefault(a + b + c + d, set()).add(sum(x > 0 for x in (a, b, c, d)))
    for w, bad in seen.items():
        low, high = bad_range(3, 1 - F(w, 12))
        assert min(bad) == math.ceil(low * 4) and max(bad) == math.floor(high * 4)
    # textbook check: 0 of n has the closed form 1 - 0.025 ** (1 / n)
    assert abs(exact_range(0, 30)[1] - (1 - 0.025 ** (1 / 30))) < 1e-9
    low, high = exact_range(37, 50)
    assert abs(1 - cdf(36, 50, low) - 0.025) < 1e-9 and abs(cdf(37, 50, high) - 0.025) < 1e-9
    assert plan(F(95, 100), F(90, 100))[:2] == (298, 21)
    assert plan(F(52, 100), F(50, 100)) is None
    assert sweep([[(True, .9), (False, .4)], [(False, .9)], [(True, .3)]], .5) == (2, 1, 1, 0)
    print("all tests passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("range")
    p.add_argument("--fields", type=field_count, required=True)
    p.add_argument("--accuracy", type=percent, required=True)
    p.add_argument("--perfect", type=percent)
    p = sub.add_parser("sample")
    p.add_argument("--checked", type=count(MAX_DOCS), required=True)
    p.add_argument("--perfect-docs", type=lambda t: 0 if t == "0" else count(MAX_DOCS)(t), required=True)
    p = sub.add_parser("plan")
    p.add_argument("--claim", type=percent, required=True)
    p.add_argument("--refuse", type=percent, required=True)
    p = sub.add_parser("sheet")
    p.add_argument("file")
    sub.add_parser("demo")
    sub.add_parser("test")
    a = parser.parse_args()
    if a.cmd == "range":
        show_range(a.fields, a.accuracy, a.perfect)
    elif a.cmd == "sample":
        if a.perfect_docs > a.checked:
            die("--perfect-docs can't be more than --checked")
        show_sample(a.perfect_docs, a.checked)
    elif a.cmd == "plan":
        if a.refuse >= a.claim:
            die("--refuse must be lower than --claim")
        found = plan(a.claim, a.refuse)
        if not found:
            die(f"needs more than {MAX_PLAN} documents, the two numbers are too close")
        n, c, fails, passes = found
        print(f"Check {n} random documents. Accept if at most {c} have an error ({n - c} perfect, {pc((n - c) / n)}).")
        print(f"  really {pc(a.claim)} perfect, fails anyway     {pc(fails)}")
        print(f"  really {pc(a.refuse)} perfect, passes anyway    {pc(passes)}")
    elif a.cmd == "sheet":
        show_sheet(a.file)
    elif a.cmd == "demo":
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow(["document", "field", "right", "confidence"])
        out.writerows(demo_docs())
    else:
        tests()


if __name__ == "__main__":
    main()

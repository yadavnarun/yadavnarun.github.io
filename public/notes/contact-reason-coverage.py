#!/usr/bin/env python3
"""Have you read enough tickets? Give it one column of contact reasons.

    python3 contact-reason-coverage.py reasons.txt                 one reason per line
    python3 contact-reason-coverage.py tickets.csv --column reason
    python3 contact-reason-coverage.py --demo                      made-up reasons

Read a RANDOM sample of past tickets, give each one main reason, then run this. It prints
how much of your volume probably has a reason you haven't met yet, and whether to stop.
It can't see trouble in the sample itself: tickets from one week, one channel or one team
will look finished when they aren't. Nothing leaves your machine.
Python 3.9+, standard library only.
"""
import argparse
import collections
import csv
import math
import os
import random
import sys

MAX_ROWS, MAX_LABEL, MAX_MB = 200_000, 200, 100


def load(path, column):
    """Count reasons. Case and spacing are ignored. Returns (counts, blank rows)."""
    if os.path.getsize(path) > MAX_MB * 1_000_000:
        sys.exit(f"That file is over {MAX_MB} MB. Export only the reason column.")
    counts, blank = collections.Counter(), 0
    with open(path, newline="", encoding="utf-8-sig") as f:
        if column:
            rows = csv.DictReader(f)
            if column not in (rows.fieldnames or []):
                sys.exit(f"No column {column!r}. This file has: {', '.join(map(str, rows.fieldnames or []))[:500]}")
            values = (r[column] or "" for r in rows)
        else:
            values = f
        for i, value in enumerate(values):
            if i >= MAX_ROWS:
                sys.exit(f"More than {MAX_ROWS:,} rows. Take a random sample first, that's the point.")
            label = " ".join(value.split()).lower()[:MAX_LABEL]
            if label:
                counts[label] += 1
            else:
                blank += 1
    return counts, blank


def unseen(n, once, twice):
    """(best guess, cautious guess) for the share of volume with a reason you haven't met.

    Best guess: Good-Turing, reasons seen once / tickets read. Cautious: plus 1.645 standard
    errors (Esty 1983), and never below 3/n, because seeing no one-offs doesn't prove zero.
    """
    guess = once / n
    error = math.sqrt(max(0.0, once * (n - once) + 2 * n * twice) / n ** 3)
    return guess, min(1.0, max(guess + 1.645 * error, 3 / n))


def expected(counts, n, size):
    """Average (reasons seen, reasons seen once) if you had read only `size` of these n tickets."""
    def log_choose(a, b):
        return math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(a - b + 1)
    total, seen, once = log_choose(n, size), 0.0, 0.0
    for c, reasons in collections.Counter(counts.values()).items():
        none = math.exp(log_choose(n - c, size) - total) if n - c >= size else 0.0
        one = c * math.exp(log_choose(n - c, size - 1) - total) if n - c >= size - 1 else 0.0
        seen, once = seen + reasons * (1 - none), once + reasons * one
    return seen, once


def demo():
    rng = random.Random(7)
    reasons = [f"made-up reason {i:02}" for i in range(1, 81)]
    return collections.Counter(rng.choices(reasons, [1 / i for i in range(1, 81)], k=300)), 0


def main():
    p = argparse.ArgumentParser(description="Have you read enough tickets?")
    p.add_argument("file", nargs="?")
    p.add_argument("--column", help="column name, if the file is a CSV")
    p.add_argument("--target", type=float, default=10, help="stop when the cautious guess is under this %% (default 10)")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    if not 0 < a.target < 100:
        p.error("--target is a percentage between 0 and 100")
    if not a.demo and not a.file:
        p.error("give me a file, or --demo")
    if not a.demo and not a.column and a.file.lower().endswith(".csv"):
        p.error("that's a CSV, so tell me which column has the reasons: --column reason")
    try:
        counts, blank = demo() if a.demo else load(a.file, a.column)
    except UnicodeError:
        sys.exit("That file isn't UTF-8 text. Save it again as 'CSV UTF-8' or plain text.")
    except (OSError, csv.Error) as e:
        sys.exit(f"Couldn't read that file: {e}")
    n = sum(counts.values())
    if n < 50:
        sys.exit(f"Only {n} tickets with a reason. Read at least 50 before asking.")

    print(f"{n:,} tickets, {len(counts):,} different reasons" + (f", {blank:,} blank rows skipped" if blank else ""))
    print("\n  read   reasons met   seen only once   volume still unseen (guess)")
    for size in [s for s in (50, 100, 200, 300, 500, 1000, 2000, 5000) if s < n] + [n]:
        seen, once = expected(counts, n, size)
        print(f"{size:6,}   {seen:11.0f}   {once:14.0f}   {once / size:27.1%}")

    singles = sorted(k for k, c in counts.items() if c == 1)
    guess, cautious = unseen(n, len(singles), sum(c == 2 for c in counts.values()))
    print(f"\nBest guess: {guess:.1%} of your volume has a reason you haven't met. Cautious guess: {cautious:.1%}.")
    if cautious * 100 <= a.target:
        print(f"STOP. The cautious guess is under your {a.target:g}% target.")
    else:
        print(f"KEEP READING. The cautious guess is over your {a.target:g}% target. Add 100 random tickets and rerun.")
    if singles:
        print(f"\nSeen only once ({len(singles)}). Merge any that are the same thing in other words, then rerun:")
        for label in singles[:15]:
            print(f"  - {label}")
        if len(singles) > 15:
            print(f"  ... and {len(singles) - 15} more")


if __name__ == "__main__":
    main()

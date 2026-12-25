#!/usr/bin/env python3
"""Pass mark for an AI agent acceptance test: how many cases, how many failures allowed.

  python3 agent-pass-mark.py plan --fine 5% --bad 10% --builder-risk 5% --buyer-risk 5%
  python3 agent-pass-mark.py plan --fine 5% --bad 10% --attempts 2     two tries, fresh cases each time
  python3 agent-pass-mark.py risk --cases 100 --allowed 5              what a clause you already have does
  python3 agent-pass-mark.py check                                     exact maths against simulation

fine          failure rate you would accept
bad           failure rate you can't accept
builder risk  chance that a "fine" agent fails the test anyway
buyer risk    chance that a "bad" agent passes the test anyway

Assumes every case is a different, randomly picked one, run once, and marked correctly.
Python 3.9+, standard library only. Nothing leaves your machine. Not legal advice.
"""
import argparse
import math
import random
import sys

MAX_CASES = 5000
RATES = (0.01, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15, 0.20)


def pass_chance(cases, allowed, rate):
    """Chance of seeing at most `allowed` failures. Plain binomial, added up term by term."""
    if allowed >= cases:
        return 1.0
    a, b = math.log(rate), math.log1p(-rate)
    top = math.lgamma(cases + 1)
    return min(1.0, math.fsum(
        math.exp(top - math.lgamma(k + 1) - math.lgamma(cases - k + 1) + k * a + (cases - k) * b)
        for k in range(allowed + 1)))


def smallest_test(fine, bad, builder_risk, buyer_risk):
    """Fewest cases that keep both risks. None if that takes more than MAX_CASES."""
    cases = 1
    for allowed in range(MAX_CASES):
        cases = max(cases, allowed + 1)
        while pass_chance(cases, allowed, bad) > buyer_risk:
            cases += 1
            if cases > MAX_CASES:
                return None
        if 1 - pass_chance(cases, allowed, fine) <= builder_risk:
            return cases, allowed


def share(text):
    """'5%' or '0.05', strictly between 0 and 1."""
    try:
        value = float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text[:20]!r} is not a share. Write 5% or 0.05")
    if not 0 < value < 1:
        raise argparse.ArgumentTypeError(f"{text[:20]} has to be between 0% and 100%. Write 5% or 0.05")
    return value


def whole(low, high):
    def parse(text):
        if not text.isascii() or not text.isdigit() or len(text) > 9 or not low <= int(text) <= high:
            raise argparse.ArgumentTypeError(f"needs a whole number from {low} to {high}")
        return int(text)
    return parse


def pct(x):
    if x > 0.9995:
        return "over 99.9%"
    if x < 0.0005:
        return "under 0.1%"
    return f"{100 * x:.1f}%"


def plan(o):
    if o.fine >= o.bad:
        sys.exit("--fine has to be lower than --bad. The gap between them is what you pay for in cases.")
    k = o.attempts
    # k tries, new cases each time, same agent: it passes if any one try passes
    one_buyer, one_builder = 1 - (1 - o.buyer_risk) ** (1 / k), o.builder_risk ** (1 / k)
    found = smallest_test(o.fine, o.bad, one_builder, one_buyer)
    if not found:
        sys.exit(f"That needs more than {MAX_CASES:,} cases. Move --fine and --bad further apart, or accept more risk.")
    cases, allowed = found
    good, bad = pass_chance(cases, allowed, o.fine), pass_chance(cases, allowed, o.bad)
    print(f"Test {cases:,} different cases. Pass = at most {allowed} failures "
          f"({cases - allowed:,} of {cases:,} right, {100 * (cases - allowed) / cases:.1f}%).")
    if k > 1:
        print(f"Up to {k} attempts, with {cases:,} new cases each time ({k * cases:,} in the bank).")
    print(f"  Fine agent ({100 * o.fine:g}% failures) fails anyway:  {pct((1 - good) ** k)}")
    print(f"  Bad agent ({100 * o.bad:g}% failures) passes anyway:  {pct(1 - (1 - bad) ** k)}")


def risk(o):
    if o.allowed >= o.cases:
        sys.exit("--allowed has to be lower than --cases, or everything passes.")
    print(f"{o.cases:,} cases, at most {o.allowed} failures. Chance of passing:")
    print("  really fails   passes")
    for rate in sorted(set(RATES) | set(o.rate or [])):
        print(f"  {100 * rate:>10.4g}%   {pct(pass_chance(o.cases, o.allowed, rate))}")


def check(o):
    # NIST's handbook prints a table for 52 cases with 3 allowed, at 1% to 12% bad
    nist = (0.998, 0.980, 0.930, 0.845, 0.739, 0.620, 0.502, 0.394, 0.300, 0.223, 0.162, 0.115)
    gap = max(abs(pass_chance(52, 3, i / 100) - x) for i, x in enumerate(nist, 1))
    print(f"NIST handbook table (52 cases, 3 allowed), 12 values: biggest gap {gap:.4f}")
    rng, worst, tests = random.Random(o.seed), 0, 20000
    for cases, allowed in ((50, 2), (100, 5), (200, 10), (181, 13)):
        for rate in (0.02, 0.05, 0.08, 0.10):
            hits = sum(sum(rng.random() < rate for _ in range(cases)) <= allowed for _ in range(tests))
            exact = pass_chance(cases, allowed, rate)
            worst = max(worst, abs(hits / tests - exact))
            print(f"{cases:>4} cases, {allowed:>2} allowed, {100 * rate:>3.0f}%: "
                  f"exact {100 * exact:5.1f}%  simulated {100 * hits / tests:5.1f}%")
    print(f"Biggest gap: {100 * worst:.2f} points, {tests:,} made-up tests per line")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan")
    a.add_argument("--fine", type=share, required=True)
    a.add_argument("--bad", type=share, required=True)
    a.add_argument("--builder-risk", type=share, default=0.05)
    a.add_argument("--buyer-risk", type=share, default=0.05)
    a.add_argument("--attempts", type=whole(1, 10), default=1)
    a.set_defaults(run=plan)
    b = sub.add_parser("risk")
    b.add_argument("--cases", type=whole(1, MAX_CASES), required=True)
    b.add_argument("--allowed", type=whole(0, MAX_CASES), required=True)
    b.add_argument("--rate", type=share, action="append", help="extra true failure rate to show")
    b.set_defaults(run=risk)
    c = sub.add_parser("check")
    c.add_argument("--seed", type=int, default=1)
    c.set_defaults(run=check)
    o = p.parse_args()
    o.run(o)


if __name__ == "__main__":
    main()

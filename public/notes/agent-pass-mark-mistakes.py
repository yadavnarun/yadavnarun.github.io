#!/usr/bin/env python3
"""Five ways a weak AI agent gets through an acceptance test. Everything here is made up.

  python3 agent-pass-mark-mistakes.py            all tables, under a minute
  python3 agent-pass-mark-mistakes.py --seed 2   the same with other random numbers

The clause is always "100 results, at most 5 failures" unless a line says otherwise.
"Alike" is how much repeats of one case agree: 0 = every run is a fresh draw,
1 = every repeat gives the same result. (Statisticians: intraclass correlation.)
Python 3.9+, standard library only.
"""
import argparse
import math
import random

TESTS = 20000


def binom(n, rate):
    return [math.comb(n, k) * rate ** k * (1 - rate) ** (n - k) for k in range(n + 1)]


def at_most(n, allowed, rate):
    return math.fsum(binom(n, rate)[:max(0, allowed + 1)])


def one_case(repeats, rate, alike):
    """Chance of 0, 1, 2... failures when one case is run `repeats` times (beta-binomial)."""
    if alike == 0:
        return binom(repeats, rate)
    if alike == 1:
        return [1 - rate] + [0.0] * (repeats - 1) + [rate]
    s = 1 / alike - 1
    a, b = rate * s, (1 - rate) * s
    lb = lambda x, y: math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)
    return [math.comb(repeats, k) * math.exp(lb(k + a, repeats - k + b) - lb(a, b)) for k in range(repeats + 1)]


def exact_repeats(cases, repeats, allowed, rate, alike):
    total, one = [1.0], one_case(repeats, rate, alike)
    for _ in range(cases):
        new = [0.0] * min(allowed + 1, len(total) + repeats)
        for i, x in enumerate(total):
            for j, y in enumerate(one):
                if i + j <= allowed:
                    new[i + j] += x * y
        total = new
    return math.fsum(total)


def case_rate(rng, rate, alike):
    """How often this one case fails. The average over cases is `rate`."""
    if alike == 0:
        return rate
    if alike == 1:
        return float(rng.random() < rate)
    s = 1 / alike - 1
    return rng.betavariate(rate * s, (1 - rate) * s)


def sim_repeats(rng, cases, repeats, allowed, rate, alike):
    good = 0
    for _ in range(TESTS):
        fails = 0
        for _ in range(cases):
            p = case_rate(rng, rate, alike)
            fails += sum(rng.random() < p for _ in range(repeats))
        good += fails <= allowed
    return good / TESTS


def sim_reruns(rng, rate, alike, tries, only_failed):
    """Same 100 cases every time. Chance of a pass by try 1, 2, ... `tries`."""
    done = [0] * tries
    for _ in range(TESTS):
        ps = [case_rate(rng, rate, alike) for _ in range(100)]
        still = ps
        for t in range(tries):
            failed = [p for p in still if rng.random() < p]
            if len(failed) <= 5:
                for later in range(t, tries):
                    done[later] += 1
                break
            still = failed if only_failed else ps
    return [d / TESTS for d in done]


def fails_every_time(rate, alike, runs):
    """Chance that a case fails `runs` runs in a row."""
    return one_case(runs, rate, alike)[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=1)
    rng = random.Random(ap.parse_args().seed)
    p = lambda x: f"{100 * x:6.1f}%"

    print("1. Repeats counted as separate cases. Exact (simulated)")
    for rate, what in ((0.10, "bad agent, 10%, passes"), (0.02, "fine agent, 2%, fails")):
        for alike in (0, 0.3, 0.7, 1):
            row = []
            for cases, repeats in ((100, 1), (20, 5), (10, 10)):
                e = exact_repeats(cases, repeats, 5, rate, alike)
                s = sim_repeats(rng, cases, repeats, 5, rate, alike)
                if rate == 0.02:
                    e, s = 1 - e, 1 - s
                row.append(f"{cases} x {repeats}: {p(e)} ({p(s).strip()})")
            print(f"   {what}, alike {alike}:  " + "   ".join(row))

    print("\n2. 'N of 40 cases pass on all three runs' (36 needed). Chance of passing, exact")
    for rate in (0.01, 0.02, 0.05, 0.10):
        print(f"   fails {100 * rate:.0f}% of runs:  " + "   ".join(
            f"alike {a}: {p(at_most(40, 4, 1 - one_case(3, rate, a)[0]))}" for a in (0, 0.3, 0.7, 1)))

    print("\n3. Try again until it passes, nothing changed. Tries 1 to 5")
    for rate in (0.10, 0.08):
        once = at_most(100, 5, rate)
        print(f"   {100 * rate:.0f}% agent, new cases each try:    " + " ".join(p(1 - (1 - once) ** k) for k in range(1, 6)))
        for alike in (0.3, 0.7):
            print(f"   {100 * rate:.0f}% agent, same cases, alike {alike}:  "
                  + " ".join(map(p, sim_reruns(rng, rate, alike, 5, False))))
            print(f"   ... rerun only the failed ones:    " + " ".join(map(p, sim_reruns(rng, rate, alike, 5, True))))
            print(f"   ... the same, exact:               "
                  + " ".join(p(at_most(100, 5, fails_every_time(rate, alike, k))) for k in range(1, 6)))

    print("\n4. The builder has seen some cases and fixed exactly those. 10% failures on anything new")
    for seen in (0, 25, 50, 75, 100):
        print(f"   {seen:>3} of 100 seen: passes {p(at_most(100 - seen, 5, 0.10))}")

    print("\n5. One group always fails, everything else fails 1%")
    for g in (2, 3, 4, 5, 6):
        hits = 0
        for _ in range(TESTS):
            hits += g + sum(rng.random() < 0.01 for _ in range(100 - g)) <= 5
        print(f"   {g} of the 100 cases are from that group: passes {p(at_most(100 - g, 5 - g, 0.01))} (simulated {p(hits / TESTS).strip()})")

    print("\n   Ten groups, 20 cases each, a separate limit per group")
    for allowed in range(4):
        fine = [at_most(20, allowed, r) ** 10 for r in (0.01, 0.02, 0.05)]
        slip = [at_most(20, allowed, r) for r in (0.2, 0.3, 0.5)]
        print(f"   {allowed} allowed: agent at 1/2/5% passes all ten {' '.join(map(p, fine))}"
              f"   one group at 20/30/50% slips through {' '.join(map(p, slip))}")

    print("\n6. Zero failures allowed. Chance of passing")
    for n in (20, 50, 100, 299):
        print(f"   {n:>3} cases: " + "   ".join(f"fails {100 * r:g}%: {p((1 - r) ** n)}" for r in (0.001, 0.005, 0.01, 0.03, 0.05)))


if __name__ == "__main__":
    main()

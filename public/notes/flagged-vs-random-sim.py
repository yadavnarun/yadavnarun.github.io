#!/usr/bin/env python3
"""What failure rate do you get if you only read flagged AI agent conversations?

    python3 flagged-vs-random-sim.py
    python3 flagged-vs-random-sim.py --reads 75 --weeks 2000 --volume 2000

Everything here is made up: the conversations, the failure rates and how often the flag fires.
There are two kinds of failure. LOUD ones upset the customer, so the flag usually catches them.
QUIET ones are polite wrong answers, so the flag fires on them no more than on a good chat.
The reader never misses, so every error you see comes from how the conversations were picked.
Python 3.9+, standard library only. Takes well under a minute.
"""
import argparse
import math
import random

# name, loud failures, quiet failures, flag fires on loud, flag fires on everything else
CASES = (
    ("Normal", 0.02, 0.03, 0.70, 0.08),
    ("Same agent, pickier flag", 0.02, 0.03, 0.70, 0.03),
    ("Quiet failures double", 0.02, 0.06, 0.70, 0.08),
    ("Loud ones fixed, quiet double", 0.005, 0.06, 0.70, 0.08),
)


def week(rng, volume, loud, quiet, on_loud, on_rest):
    """One made-up week. Each conversation is (kind, flagged), kind is '' when it went fine."""
    out = []
    for _ in range(volume):
        u = rng.random()
        kind = "loud" if u < loud else "quiet" if u < loud + quiet else ""
        out.append((kind, rng.random() < (on_loud if kind == "loud" else on_rest)))
    return out


def failed(chats):
    return sum(1 for kind, _ in chats if kind) / max(1, len(chats))


def spread(values):
    """Middle value, and the range that holds 90% of them."""
    v = sorted(values)
    return v[len(v) // 2], v[int(0.05 * len(v))], v[int(0.95 * len(v))]


def show(values):
    middle, low, high = spread(values)
    return f"{100 * middle:.0f}% ({100 * low:.0f} to {100 * high:.0f})"


def doubles(n, rate):
    """Chance that an unchanged agent shows at least twice as many failures as the week before. Exact."""
    p = [math.comb(n, k) * rate ** k * (1 - rate) ** (n - k) for k in range(n + 1)]
    return sum(p[a] * p[b] for a in range(n + 1) for b in range(max(2 * a, a + 1), n + 1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reads", type=int, default=75)
    p.add_argument("--weeks", type=int, default=2000)
    p.add_argument("--volume", type=int, default=2000)
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    if not (1 <= a.weeks <= 20_000 and 200 <= a.volume <= 20_000 and a.weeks * a.volume <= 20_000_000):
        p.error("keep volume between 200 and 20,000 and weeks x volume under 20 million")
    if not 10 <= a.reads <= a.volume // 20:
        p.error("--reads must be between 10 and volume / 20, or the flagged pile runs out")
    rng = random.Random(a.seed)
    print(f"{a.weeks:,} made-up weeks of {a.volume:,} conversations. {a.reads} random reads, {a.reads} flagged reads.")
    print("If a week has fewer flagged ones than that, all of them get read.")
    print("Middle value, with the range 90% of weeks fell in.\n")
    print(f"{'':31}{'real':>6}{'from random':>16}{'from flagged':>17}   failures found    quiet ones found")
    print(f"{'':31}{'rate':>6}{'':33}   random  flagged   random  flagged")
    three = {"random": [], "weighted": [], "lumped": []}
    for name, *numbers in CASES:
        rand_rate, flag_rate, found = [], [], [0, 0, 0, 0]
        for _ in range(a.weeks):
            chats = week(rng, a.volume, *numbers)
            flagged = [c for c in chats if c[1]]
            picked = rng.sample(chats, a.reads)
            flag_pile = rng.sample(flagged, min(a.reads, len(flagged)))
            rand_rate.append(failed(picked))
            if flag_pile:               # a tiny week can have nothing flagged
                flag_rate.append(failed(flag_pile))
            for i, pile in enumerate((picked, flag_pile)):
                found[i] += sum(1 for kind, _ in pile if kind)
                found[i + 2] += sum(1 for kind, _ in pile if kind == "quiet")
            if name == "Normal":        # the same number of reads, spent three ways
                rest = rng.sample([c for c in chats if not c[1]], a.reads)
                share = len(flagged) / len(chats)
                three["random"].append(failed(rng.sample(chats, 2 * a.reads)))
                three["weighted"].append(share * failed(flag_pile) + (1 - share) * failed(rest))
                three["lumped"].append(failed(picked + flag_pile))
        f = [x / a.weeks for x in found]
        print(f"{name:31}{100 * (numbers[0] + numbers[1]):>5.1f}%{show(rand_rate):>16}{show(flag_rate):>17}"
              f"{f[0]:>9.1f}{f[1]:>9.1f}{f[2]:>9.1f}{f[3]:>9.1f}")
    print(f"\n{2 * a.reads} reads in the normal case, where 5.0% really fail")
    print(f"  all random                                     {show(three['random'])}")
    print(f"  half flagged, half unflagged, weighted by size {show(three['weighted'])}")
    print(f"  half random, half flagged, just added up       {show(three['lumped'])}")
    print(f"\nAn agent that didn't change, {a.reads} random reads a week, 5% failing: it shows at least twice as")
    print(f"many failures as the week before {100 * doubles(a.reads, 0.05):.0f}% of the time.")


if __name__ == "__main__":
    main()

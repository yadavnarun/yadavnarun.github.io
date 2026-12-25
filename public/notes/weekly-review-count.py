#!/usr/bin/env python3
"""How many AI agent conversations should a person read this week?

    python3 weekly-review-count.py plan --volume 2000 --hours 8 --minutes 5
    python3 weekly-review-count.py plan --volume 2000 --hours 8 --minutes 5 --must-read 12 --catch 0.8 --rate 0.05
    python3 weekly-review-count.py pick --volume 2000 --count 73      random row numbers to read
    python3 weekly-review-count.py rate --read 75 --failed 4          what a random pile says about the week
    python3 weekly-review-count.py tables                             the tables in the article
    python3 weekly-review-count.py check                              the same maths against simulated weeks

--catch is the share of real failures your reviewer spots when they read one. 1 means they never
miss. Nobody is a 1, so the default is 0.8, which is a guess: measure yours.
--rate is the failure you want to be 95% sure of meeting: 0.05 means 1 conversation in 20.
Counts are for RANDOM picks from the whole week. Flagged picks don't follow this maths.
Nothing leaves your machine. Python 3.9+, standard library only.
"""
import argparse
import math
import random
import sys

SURE = 0.95
MAX_VOLUME = 10_000_000
VOLUMES = (100, 200, 400, 1000, 2000, 10000)
RATES = (20, 50, 100, 200)              # 1 failure in this many conversations


def chance_big(n, rate, catch=1.0):
    """Chance of spotting at least one failure in n random reads. Binomial: the week is huge."""
    return 1 - (1 - rate * catch) ** n


def log_choose(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def chance_week(n, volume, bad, catch=1.0):
    """The same, when the week has exactly `volume` conversations and `bad` of them failed.

    Hypergeometric: you never read the same conversation twice. Add up the ways to be handed x
    failures and miss all of them. Past x = 400 the terms are too small to matter (catch >= 0.1).
    """
    whole, missed = log_choose(volume, n), 0.0
    for x in range(max(0, n - (volume - bad)), min(n, bad, 400) + 1):
        if x and catch == 1:
            break
        ways = log_choose(bad, x) + log_choose(volume - bad, n - x) - whole
        missed += math.exp(ways) * (1 - catch) ** x
    return 1 - missed


def smallest(enough, top):
    """Smallest n from 1 to top where enough(n) is true, or None. More reads never hurt."""
    if not enough(top):
        return None
    low, high = 1, top
    while low < high:
        middle = (low + high) // 2
        low, high = (low, middle) if enough(middle) else (middle + 1, high)
    return low


def reads_big(rate, catch=1.0, sure=SURE):
    return math.ceil(math.log(1 - sure) / math.log(1 - rate * catch) - 1e-9)


def reads_week(volume, bad, catch=1.0, sure=SURE):
    return smallest(lambda n: chance_week(n, volume, bad, catch) >= sure - 1e-9, volume)


def wilson(failed, read, z=1.959964):
    """95% range for a rate, from `failed` failures in `read` random conversations."""
    p, d = failed / read, 1 + z * z / read
    middle, half = p + z * z / (2 * read), z * math.sqrt(p * (1 - p) / read + z * z / (4 * read * read))
    return max(0.0, (middle - half) / d), min(1.0, (middle + half) / d)


def pct(x):
    return f"{100 * x:.1f}%" if x < 0.0995 or 0.99 <= x < 1 else f"{100 * x:.0f}%"


def odds(x):
    return "over 99.9%" if x > 0.999 else pct(x)


def plan(a):
    bad = int(a.volume * a.rate + 1e-9)             # rounded down, so the count errs high
    reads = min(int(a.hours * 60 / a.minutes), a.volume)
    print(f"{a.volume:,} conversations, {a.hours:g} hours at {a.minutes:g} minutes each = {reads} reads")
    print(f"Goal: {SURE:.0%} sure of spotting a failure that hits 1 in {1 / a.rate:g}. "
          f"Reviewer spots {a.catch:.0%} of the failures they read.\n")
    need = reads_week(a.volume, bad, a.catch) if bad else None
    must = min(a.must_read, reads)
    rand = min(reads - must, need or a.volume)
    print(f"  1. Must read (money, safety, complaints)   {must:>5}")
    print(f"  2. Random, from the whole week             {rand:>5}")
    print(f"  3. Other flagged ones, with what's left    {reads - must - rand:>5}\n")
    if a.must_read > reads:
        print(f"SHORT: {a.must_read} must-reads don't fit in {reads} reads. Add hours first.")
    if not bad:
        print("That failure happens less than once in a week this size. Judge it over several weeks.")
    elif need is None:
        print(f"Can't be done in one week: only {bad} exist in the week, and reading everything still "
              f"gives {odds(chance_week(a.volume, a.volume, bad, a.catch))}. Use a second reader or several weeks.")
    elif rand < need:
        print(f"SHORT: the goal needs {need} random reads. That's {(need + must) * a.minutes / 60:.1f} hours "
              "with the must-reads.")
    if rand:
        print(f"What {rand} random reads get you:")
        for one_in in RATES:
            k = a.volume // one_in
            now = chance_week(rand, a.volume, k, a.catch) if k else chance_big(rand, 1 / one_in, a.catch)
            weeks = 1 if now >= SURE - 1e-9 else math.ceil(math.log(1 - SURE) / math.log(1 - now) - 1e-9)
            print(f"  1 in {one_in:<4} this week: {'over 99.9%' if now > 0.999 else f'{100 * now:.1f}%':<11} {SURE:.0%} sure after {weeks} week{'s' * (weeks > 1)}")
        if rand < a.volume:
            print("Weeks add up only if the agent stays the same. After a change, start counting again.")


def rate(a):
    low, high = wilson(a.failed, a.read)
    print(f"{a.failed} failures in {a.read} RANDOM reads: {pct(a.failed / a.read)}, "
          f"95% range {pct(low)} to {pct(high)}")
    if a.catch < 1:
        print(f"If the reviewer spots {a.catch:.0%} of failures: {pct(min(1, a.failed / a.read / a.catch))}, "
              f"range {pct(min(1, low / a.catch))} to {pct(min(1, high / a.catch))}")
    print("Only count failures a second person agreed with. Never add flagged picks to these numbers.")


def pick(a):
    rows = sorted(random.SystemRandom().sample(range(1, a.volume + 1), a.count))
    print("Read these rows of your export (1 = first conversation). Don't redraw if you dislike them.")
    print(", ".join(map(str, rows)))


def tables(_):
    print("Reads for a 95% chance of spotting at least one. 'all+' = reading everything isn't enough")
    for catch in (1.0, 0.8, 0.6):
        print(f"\nReviewer spots {catch:.0%} of failures\n{'a week':>9}" + "".join(f"{'1 in ' + str(r):>10}" for r in RATES))
        for v in VOLUMES:
            cells = [("<1 a week" if v < r else reads_week(v, v // r, catch) or "all+") for r in RATES]
            print(f"{v:>9,}" + "".join(f"{c:>10}" for c in cells))
        print(f"{'no limit':>9}" + "".join(f"{reads_big(1 / r, catch):>10}" for r in RATES))
    print("\nA 5% sample, reviewer never misses\n   a week   reads     1 in 20    1 in 100    1 in 200")
    for v in VOLUMES[1:] + (20000,):
        n = v // 20
        print(f"{v:>9,}{n:>8}" + "".join(f"{odds(chance_week(n, v, v // r)):>{w}}" for r, w in ((20, 12), (100, 12), (200, 12))))
    print("\nShare of the week you must read to be 95% sure of a 1 in 100 failure")
    for v in VOLUMES + (100000,):
        n = reads_week(v, v // 100)
        print(f"{v:>9,}{n:>8}{100 * n / v:>8.1f}%")
    print("\nReading everything once, when k failures exist and the reviewer spots 80% / 60%")
    for k in (1, 2, 3, 4):
        print(f"  k={k}: {odds(1 - .2 ** k)} / {odds(1 - .4 ** k)}")
    print("\nRandom reads, 5% of them failed: the 95% range for the real rate")
    for n in (20, 60, 100, 200, 400, 1000):
        print(f"{n:>9} reads, {n // 20:>3} failed: {pct(wilson(n // 20, n)[0])} to {pct(wilson(n // 20, n)[1])}")


def check(a):
    """Deal out fake weeks, read some of each at random, count how often something is spotted."""
    rng, worst, cells = random.Random(a.seed), 0.0, 0
    print(f"{a.weeks:,} simulated weeks per row\n   a week  1 in  spots  reads   maths  simulated")
    for catch in (1.0, 0.8, 0.6):
        for v in VOLUMES:
            for r in RATES:
                bad = v // r
                n = bad and (reads_week(v, bad, catch) or v)
                if not n:
                    continue
                hits = 0
                for _ in range(a.weeks):            # conversations 0..bad-1 are the failures
                    hits += any(c < bad and rng.random() < catch for c in rng.sample(range(v), n))
                maths, seen = chance_week(n, v, bad, catch), hits / a.weeks
                worst, cells = max(worst, abs(maths - seen)), cells + 1
                print(f"{v:>9,}{r:>6}{catch:>7.0%}{n:>7}{maths:>8.1%}{seen:>10.1%}")
    print(f"{cells} rows, biggest gap {100 * worst:.1f} points")


def number(low, high, kind=float):
    def read(text):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be between {low:g} and {high:g}")
        return value
    return read


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    catch = dict(type=number(0.1, 1), default=0.8, help="share of failures the reviewer spots (default 0.8)")
    q = sub.add_parser("plan")
    q.add_argument("--volume", type=number(1, MAX_VOLUME, int), required=True, help="conversations a week")
    q.add_argument("--hours", type=number(0.1, 1000), required=True, help="reading hours you have")
    q.add_argument("--minutes", type=number(0.1, 240), default=5, help="minutes per conversation (default 5)")
    q.add_argument("--must-read", type=number(0, MAX_VOLUME, int), default=0)
    q.add_argument("--catch", **catch)
    q.add_argument("--rate", type=number(0.0001, 0.5), default=0.05)
    q = sub.add_parser("rate")
    q.add_argument("--read", type=number(1, MAX_VOLUME, int), required=True)
    q.add_argument("--failed", type=number(0, MAX_VOLUME, int), required=True)
    q.add_argument("--catch", **catch)
    q = sub.add_parser("pick")
    q.add_argument("--volume", type=number(1, MAX_VOLUME, int), required=True)
    q.add_argument("--count", type=number(1, 10_000, int), required=True)
    sub.add_parser("tables")
    q = sub.add_parser("check")
    q.add_argument("--weeks", type=number(100, 20_000, int), default=4000)
    q.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    if a.command == "plan" and a.hours * 60 < a.minutes:
        sys.exit("That's not enough time to read one conversation.")
    if a.command == "rate" and a.failed > a.read:
        sys.exit("More failures than reads.")
    if a.command == "pick" and a.count > a.volume:
        sys.exit("You can't pick more conversations than you had.")
    {"plan": plan, "rate": rate, "pick": pick, "tables": tables, "check": check}[a.command](a)


if __name__ == "__main__":
    main()

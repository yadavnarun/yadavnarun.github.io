#!/usr/bin/env python3
"""How long should a new AI agent stay on 5% (or any share) of your calls or chats?

  python3 ai-agent-rollout-days.py plan --volume 50 --share 5
  python3 ai-agent-rollout-days.py plan --volume 50 --share 25 --fault 2 --noticed 80 --read-every 1
  python3 ai-agent-rollout-days.py stop --normal 5 --count 150     the early-stop table
  python3 ai-agent-rollout-days.py check                           simulates the maths, takes a few seconds

volume      conversations a day, all of them, not only the AI's
share       percent of them that go to the AI
fault       percent of the AI's conversations hit by the fault you want to see
noticed     percent of those faults that somebody notices
read-every  days between two reading sessions (1 = every evening, 7 = weekly)
normal      percent of bad conversations you can live with

Every conversation is treated as a separate coin flip. Repeat callers and outages break that.
Python 3.9+, standard library only. Reads no files, sends nothing.
"""
import argparse
import math
import random


def chance(n, q, k=1):
    """Chance of k or more hits in n conversations, when each one is a hit with chance q."""
    if n < k or q <= 0:
        return 0.0
    if q >= 1:
        return 1.0
    logs = (math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
            + i * math.log(q) + (n - i) * math.log1p(-q) for i in range(k))
    return max(0.0, 1 - math.fsum(math.exp(x) for x in logs))


def needed(q, k=1, sure=0.95):
    """Fewest conversations for that chance. None if it takes over a billion."""
    lo, hi = 0, 1
    while chance(hi, q, k) < sure:
        lo, hi = hi, hi * 2
        if hi > 1e9:
            return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if chance(mid, q, k) >= sure else (mid, hi)
    return hi


def days_needed(volume, share, fault, noticed=1.0, k=1):
    """Days until k noticed cases are 95% likely. The split is random, so each conversation
    of the day has a chance of share x fault x noticed to be one of them."""
    n = needed(share * fault * noticed, k)
    return n and math.ceil(n / volume)


def bad_until_stop(volume, share, fault, noticed=1.0, every=1):
    """Average number of bad conversations up to the reading session where the first is noticed:
    bad ones per session, divided by the chance that a session notices one."""
    batch = volume * every
    seen = chance(batch, share * fault * noticed)
    return batch * share * fault / seen if seen else None


def tails(count, normal):
    """tails[n][x] = chance of x or more bad ones in n conversations at the normal rate."""
    rows, pmf = [[1.0]], [1.0]
    for n in range(1, count + 1):
        pmf = [(pmf[x] * (1 - normal) if x < n else 0) + (pmf[x - 1] * normal if x else 0) for x in range(n + 1)]
        row, s = [0.0] * (n + 1), 0.0
        for x in range(n, -1, -1):
            s += pmf[x]
            row[x] = s
        rows.append(row)
    return rows


def limits(rows, level):
    """For every n, the smallest number of bad ones that means stop."""
    out, x = [1], 1
    for n in range(1, len(rows)):
        while x <= n and rows[n][x] > level:
            x += 1
        out.append(x)
    return out


def stops(limit, rate):
    """Exact chance of having stopped by the last conversation, looking after every one."""
    alive, stopped = [1.0], 0.0
    for n in range(1, len(limit)):
        new = [0.0] * (len(alive) + 1)
        for x, p in enumerate(alive):
            new[x] += p * (1 - rate)
            new[x + 1] += p * rate
        stopped += math.fsum(new[limit[n]:])
        alive = new[:limit[n]]
    return stopped


def stop_limits(count, normal, false_alarm=0.05):
    """Limits you may check as often as you like: all looks together stay under false_alarm."""
    rows, lo, hi = tails(count, normal), 0.0, false_alarm
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if stops(limits(rows, mid), normal) <= false_alarm else (lo, mid)
    return limits(rows, lo)


def as_steps(limit):
    """[(bad ones, within the first n)], the same limits written for people."""
    last = {}
    for n in range(1, len(limit)):
        if limit[n] <= n:
            last[limit[n]] = n
    return sorted(last.items())


def fmt(x):
    return "never" if x is None else f"{x:,}" if isinstance(x, int) else f"{x:,.1f}"


def plan(a):
    v, s, f, c = a.volume, a.share / 100, a.fault / 100, a.noticed / 100
    print(f"{v:,} conversations a day, {a.share:g}% to the AI = {v * s:,.1f} a day on average")
    print(f"Days with no AI conversation at all: {(1 - s) ** v:.0%}")
    print(f"Fault in {a.fault:g}% of AI conversations, {a.noticed:g}% of cases noticed, read every {a.read_every} day(s)\n")
    print("                          AI conversations   days at this share")
    for k in (1, 3):
        n, d = needed(f * c, k), days_needed(v, s, f, c, k)
        print(f"  95% sure to see it {k}x    {fmt(n):>12}   {fmt(d):>12}" + ("   (stay 7 anyway)" if d and d < 7 else ""))
    print(f"\nBad conversations before you stop, on average, if one case is enough: "
          f"{fmt(bad_until_stop(v, s, f, c, a.read_every))}")
    q = needed(f * c)
    for days in (7, 14):
        share = next((x for x in range(1, 1001) if chance(v * days, x / 1000 * f * c) >= 0.95), None) if q else None
        print(f"Share that does it in {days} days: " + (f"{share / 10:g}%" if share else "not even 100%"))


def stop(a):
    limit = stop_limits(a.count, a.normal / 100)
    print(f"Fine: {a.normal:g}% bad or less. For the first {a.count} AI conversations. Stop if you count")
    for bad, n in as_steps(limit):
        print(f"  {bad:>3} bad within the first {n}")
    print("\n  really bad   stops by then")
    for m in (1, 2, 3, 4):
        if a.normal * m < 100:
            print(f"  {a.normal * m:>9g}%   {stops(limit, a.normal * m / 100):.1%}")


def check(a):
    rng, runs = random.Random(a.seed), 4000
    print(f"{runs:,} made-up rollouts per row, seed {a.seed}")
    print("volume share fault noticed   within   maths   simulated")
    for v, s, f, c in ((50, .05, .02, 1), (50, .25, .02, .8), (200, .05, .05, 1), (20, .5, .1, .5)):
        d = days_needed(v, s, f, c)
        hits = sum(any(rng.random() < s and rng.random() < f and rng.random() < c for _ in range(v * d)) for _ in range(runs))
        print(f"{v:>6} {s:>5.0%} {f:>5.0%} {c:>7.0%} {d:>5} days  {chance(v * d, s * f * c):.1%}   {hits / runs:.1%}")
    def stopped(limit, rate, every):
        hits = 0
        for _ in range(runs * 5):
            bad = 0
            for n in range(1, 151):
                bad += rng.random() < rate
                if n % every == 0 and bad >= limit[n]:
                    hits += 1
                    break
        return hits / runs / 5

    print("\nStopped within 150 AI conversations, simulated")
    usual, table = limits(tails(150, .05), .05), stop_limits(150, .05)
    for name, every in (("once, at 150", 150), ("every 50", 50), ("every 10", 10), ("after each one", 1)):
        print(f"  5% bad is fine and true, usual 5% test, look {name:<15} {stopped(usual, .05, every):.1%}")
    for rate in (.05, .10, .15):
        print(f"  {rate:.0%} bad, stop table, look after each one: {stopped(table, rate, 1):.1%}  (maths {stops(table, rate):.1%})")


def number(low, high, kind=float):
    def read(text):
        x = kind(text)
        if not low <= x <= high:
            raise argparse.ArgumentTypeError(f"must be from {low} to {high}")
        return x
    return read


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    q = sub.add_parser("plan")
    q.add_argument("--volume", type=number(1, 1_000_000, int), required=True)
    q.add_argument("--share", type=number(0.1, 100), required=True)
    q.add_argument("--fault", type=number(0.01, 100), default=2)
    q.add_argument("--noticed", type=number(0, 100), default=100)
    q.add_argument("--read-every", type=number(1, 60, int), default=1)
    q = sub.add_parser("stop")
    q.add_argument("--normal", type=number(0.1, 50), default=5)
    q.add_argument("--count", type=number(10, 600, int), default=150)
    q = sub.add_parser("check")
    q.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    {"plan": plan, "stop": stop, "check": check}[a.do](a)

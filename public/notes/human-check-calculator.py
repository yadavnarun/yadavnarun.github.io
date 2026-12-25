#!/usr/bin/env python3
"""A person approves every AI answer before it is sent. Does it save time, and what gets through?

    python3 human-check-calculator.py time                       the example numbers
    python3 human-check-calculator.py time --write 240 --check 90 --bad 5 --catch 70 --false-alarm 5
    python3 human-check-calculator.py time --read 30             read a random 30%, send the rest unread
    python3 human-check-calculator.py time --read 30 --holds 70  read the risky 30% that hold 70% of the mistakes
    python3 human-check-calculator.py plant --planted 50 --caught 35    your catch rate, with its 95% range
    python3 human-check-calculator.py howmany                    how wide the range is for 20 to 400 planted
    python3 human-check-calculator.py simulate                   coin-flip checks of the maths (about 20 seconds)
    python3 human-check-calculator.py test                       the tests

Times are seconds. --bad, --catch, --false-alarm, --read and --holds are percentages.
  write        a person writes the answer from nothing, lookups included
  check        a person reads the AI draft and decides, lookups included
  bad          share of AI drafts that are wrong
  catch        share of the wrong drafts the checker stops
  false-alarm  share of the good drafts the checker stops anyway
  rewrite      seconds spent on every stopped draft (default: same as write)
All defaults are made up. Python 3.8+, standard library only, nothing leaves your machine.
"""
import argparse
import math
import random
import sys

MAX_PLANTED = 5000
MAX_SIZE = 10 ** 9           # most seconds per answer, and most answers


def plan(write, check, bad, catch, false_alarm, rewrite=None, read=1.0, holds=None):
    """Averages per answer. Shares are 0 to 1. A stopped draft is assumed to end up right."""
    rewrite = write if rewrite is None else rewrite
    holds = read if holds is None else holds          # random pick: 30% of answers hold 30% of mistakes
    for name, x in dict(bad=bad, catch=catch, false_alarm=false_alarm, read=read, holds=holds).items():
        if not 0 <= x <= 1:
            raise ValueError(f"{name} must be between 0% and 100%")
    if not all(0 <= x <= MAX_SIZE for x in (write, check, rewrite)) or write == 0:
        raise ValueError(f"times must be from 0 to {MAX_SIZE:,} seconds, and write above 0")
    bad_read, good_read = bad * holds, read - bad * holds
    if good_read < -1e-12 or good_read > 1 - bad + 1e-12:
        raise ValueError("--holds is impossible with that --read and --bad")
    caught, alarms = bad_read * catch, max(good_read, 0) * false_alarm
    spent = read * check + (caught + alarms) * rewrite
    return {
        "caught": caught, "alarms": alarms, "through": bad - caught, "spent": spent, "saved": write - spent,
        "break_even": (write - (caught + alarms) * rewrite) / read if read else math.inf,
        "per_catch": (read * check + alarms * rewrite) / caught if caught else math.inf,
    }


def pmf(k, n, p):
    if p <= 0 or p >= 1:
        return float(k == (0 if p <= 0 else n))
    return math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                    + k * math.log(p) + (n - k) * math.log1p(-p))


def exact_range(caught, planted, sure=0.95):
    """Clopper-Pearson: every catch rate that doesn't make your count surprising."""
    if not 1 <= planted <= MAX_PLANTED or not 0 <= caught <= planted:
        raise ValueError(f"need 0 <= caught <= planted, and planted from 1 to {MAX_PLANTED}")
    tail = (1 - sure) / 2

    def solve(too_low):
        lo, hi = 0.0, 1.0
        for _ in range(50):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if too_low(mid) else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if caught == 0 else solve(
        lambda p: sum(pmf(k, planted, p) for k in range(caught, planted + 1)) < tail)
    high = 1.0 if caught == planted else solve(
        lambda p: sum(pmf(k, planted, p) for k in range(caught + 1)) > tail)
    return low, high


def clock(seconds):
    if math.isinf(seconds):
        return "never"
    s = abs(seconds)
    text = f"{s / 3600:.1f} h" if s >= 5400 else f"{s / 60:.1f} min" if s >= 90 else f"{s:.0f} s"
    return "-" + text if seconds < 0 else text


def show_time(a):
    share = lambda x: None if x is None else x / 100
    r = plan(a.write, a.check, a.bad / 100, a.catch / 100, a.false_alarm / 100, a.rewrite,
             a.read / 100, share(a.holds))
    n = a.answers
    if not 1 <= n <= MAX_SIZE:
        raise ValueError(f"--answers must be from 1 to {MAX_SIZE:,}")
    print(f"Per {n:,} answers, on average")
    print(f"  writing them all yourself      {clock(a.write * n)}")
    print(f"  checking the AI's instead      {clock(r['spent'] * n)}")
    print(f"  time saved                     {clock(r['saved'] * n)}")
    print(f"  wrong drafts                   {a.bad / 100 * n:.1f}")
    print(f"  stopped by the checker         {r['caught'] * n:.1f}")
    print(f"  SENT TO CUSTOMERS WRONG        {r['through'] * n:.1f}")
    print(f"  good drafts stopped by mistake {r['alarms'] * n:.1f}")
    print("Break-even checking time         " + (f"{clock(r['break_even'])} per answer read" if a.read else "nothing is read"))
    print(f"Checking spent per mistake found {clock(r['per_catch'])}")


def show_plant(a):
    if not 0 <= a.bad <= 100:
        raise ValueError("bad must be between 0% and 100%")
    low, high = exact_range(a.caught, a.planted)
    print(f"Caught {a.caught} of {a.planted} planted: {a.caught / a.planted:.0%}. "
          f"95% range {low:.1%} to {high:.1%}")
    print(f"If {a.bad:g}% of drafts are wrong, that's {a.bad * 10 * (1 - high):.0f} to "
          f"{a.bad * 10 * (1 - low):.0f} wrong answers sent per 1,000 checked")


def show_howmany(_):
    print("planted   see 50%          see 70%          see 90%")
    for n in (20, 30, 50, 100, 200, 400):
        cells = ["{:.0%} to {:.0%}".format(*exact_range(round(n * p), n)) for p in (.5, .7, .9)]
        print(f"{n:<9} " + "  ".join(f"{c:<15}" for c in cells).rstrip())


def simulate(rng, runs=20000):
    """Three questions, answered by dealing made-up queues."""
    w, c, e, k, f = 240, 60, .05, .70, .05
    n, through, spent = 400_000, 0, 0
    for _ in range(n):
        wrong = rng.random() < e
        stopped = rng.random() < (k if wrong else f)
        through += wrong and not stopped
        spent += c + (w if stopped else 0)
    r = plan(w, c, e, k, f)
    print(f"1. {n:,} made-up answers. Wrong and sent, per 1,000: {through / n * 1000:.1f} (maths {r['through'] * 1000:.1f}). "
          f"Seconds each: {spent / n:.1f} (maths {r['spent']:.1f})")
    print(f"2. How often the 95% range holds the true catch rate, {runs:,} runs each")
    cache = {}

    def holds(caught, planted, truth):
        if (caught, planted) not in cache:
            cache[caught, planted] = exact_range(caught, planted)
        low, high = cache[caught, planted]
        return low <= truth <= high
    for planted in (30, 50, 100):
        for truth in (.5, .7, .9):
            ok = sum(holds(sum(rng.random() < truth for _ in range(planted)), planted, truth) for _ in range(runs))
            print(f"   {planted:>3} planted, true catch rate {truth:.0%}: {ok / runs:.1%}")
    print("3. Same 100 reads, but some mistakes are easy and some are hard. True average 70%")
    for different, readers in ((100, 1), (50, 2), (25, 4), (10, 10)):
        ok = 0
        for _ in range(runs):
            caught = 0
            for _ in range(different):
                ease = rng.betavariate(1.4, 0.6)          # averages 0.7, spread wide
                caught += sum(rng.random() < ease for _ in range(readers))
            ok += holds(caught, 100, .7)
        print(f"   {different:>3} different mistakes, each read {readers}x: {ok / runs:.1%}")


def test():
    from fractions import Fraction as F
    close = lambda a, b, tol=1e-9: abs(a - b) < tol

    def refuses(f, *a, **k):
        try:
            f(*a, **k)
        except ValueError:
            return True
        return False
    r = plan(240, 60, .05, .70, .05)
    exact_spent = 60 + (F(5, 100) * F(7, 10) + F(95, 100) * F(5, 100)) * 240
    assert close(r["spent"], float(exact_spent)) and close(r["through"], .015)
    assert close(r["saved"], 240 - float(exact_spent)) and close(r["break_even"], 220.2)
    at = plan(240, r["break_even"], .05, .70, .05)
    assert close(at["saved"], 0)                                             # break-even really is zero
    assert close(plan(240, 60, .05, 1, 0)["break_even"], 228)                # perfect checker
    assert plan(240, 60, .05, .5, .05)["saved"] > r["saved"]                 # missing more looks faster
    assert close(plan(240, 60, .05, .7, .05, read=0)["saved"], 240)          # read nothing
    assert close(plan(240, 60, .05, .7, .05, read=0)["through"], .05)
    assert close(plan(240, 60, .05, .7, .05, read=.3)["through"], .05 * (1 - .3 * .7))
    assert close(plan(240, 60, .05, .7, .05, read=.3, holds=.3)["spent"], .3 * r["spent"])
    assert close(plan(240, 60, .05, .7, .05, read=.3, holds=.7)["through"], .05 * (1 - .7 * .7))
    half = plan(240, 0, .05, .7, .05, read=.3, holds=.7)["break_even"]
    assert close(plan(240, half, .05, .7, .05, read=.3, holds=.7)["saved"], 0)
    assert plan(240, 60, 0, .7, 0)["per_catch"] == math.inf
    assert refuses(plan, 240, 60, .5, .7, .05, read=.1, holds=.9)            # can't fit
    assert refuses(plan, 240, 60, .05, .7, .05, read=.99, holds=0)           # can't fit
    assert refuses(plan, 240, 60, 1.2, .7, .05) and refuses(plan, float("nan"), 60, .05, .7, .05)
    assert refuses(plan, 1e308, 60, .05, .7, .05) and refuses(plan, 240, float("inf"), .05, .7, .05)
    for bad in (500, -5, float("nan")):
        assert refuses(show_plant, argparse.Namespace(planted=100, caught=70, bad=bad))
    for answers in (-5, 0, 10 ** 400):
        assert refuses(show_time, argparse.Namespace(write=240, check=60, bad=5, catch=70, false_alarm=5, rewrite=None,
                                                     read=100, holds=None, answers=answers))
    # exact range: both ends sit where the exact tail is 2.5%, checked with whole-number fractions
    for caught, planted in ((21, 30), (35, 50), (70, 100), (90, 100), (3, 7)):
        low, high = exact_range(caught, planted)
        tail = lambda p, ks: float(sum(math.comb(planted, k) * F(p) ** k * (1 - F(p)) ** (planted - k) for k in ks))
        assert close(tail(low, range(caught, planted + 1)), .025, 1e-7)
        assert close(tail(high, range(caught + 1)), .025, 1e-7)
    assert close(exact_range(30, 30)[0], .025 ** (1 / 30)) and exact_range(30, 30)[1] == 1
    assert exact_range(0, 30)[0] == 0 and close(exact_range(0, 30)[1], 1 - .025 ** (1 / 30))
    assert refuses(exact_range, 5, 4) and refuses(exact_range, 1, 10 ** 9) and refuses(exact_range, 0, 0)
    print("all tests passed")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("time")
    for name, default in (("write", 240), ("check", 60), ("bad", 5), ("catch", 70), ("false-alarm", 5),
                          ("rewrite", None), ("read", 100), ("holds", None)):
        t.add_argument("--" + name, type=float, default=default)
    t.add_argument("--answers", type=int, default=1000)
    pl = sub.add_parser("plant")
    pl.add_argument("--planted", type=int, required=True)
    pl.add_argument("--caught", type=int, required=True)
    pl.add_argument("--bad", type=float, default=5)
    for name in ("howmany", "simulate", "test"):
        sub.add_parser(name)
    a = p.parse_args()
    try:
        {"time": show_time, "plant": show_plant, "howmany": show_howmany,
         "simulate": lambda _: simulate(random.Random(7)), "test": lambda _: test()}[a.cmd](a)
    except ValueError as err:
        sys.exit(f"error: {err}")


if __name__ == "__main__":
    main()

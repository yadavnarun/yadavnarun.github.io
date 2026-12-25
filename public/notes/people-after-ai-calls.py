#!/usr/bin/env python3
"""How many people have to be on the phones after an AI takes a share of the calls.

Plain Erlang C, Python standard library only. Nothing is sent anywhere.
Every default below is an example. Put your own numbers in.

  python3 people-after-ai-calls.py plan --calls 30 --minutes 5 --share 60 --longer 50
  python3 people-after-ai-calls.py grid        people on the phones, by volume, share and call length
  python3 people-after-ai-calls.py breakeven   how much longer calls can get before the saving is gone
  python3 people-after-ai-calls.py floor       how many calls an hour a small team can take
  python3 people-after-ai-calls.py check       compare with published worked examples

--share is the share of calls that never reach a person, not today and not on a second call.
--longer is how much longer the remaining calls take than your average call takes now, in percent.
"""
import argparse
import math
import sys

MAX_LOAD = 2000      # calls in progress at once; far above any team this is meant for
MAX_LONGER = 1900    # percent, where the break-even search stops


def erlang_c(load, people):
    """Chance that a caller has to wait. load = calls per hour x hours per call."""
    if people <= load:
        return 1.0
    b = 1.0                                   # Erlang B, built up one person at a time
    for n in range(1, people + 1):
        b = load * b / (n + load * b)
    return b / (1 - (load / people) * (1 - b))


def answered_in_time(load, people, seconds, handle):
    if people <= load:
        return 0.0
    return 1 - erlang_c(load, people) * math.exp(-(people - load) * seconds / handle)


def average_wait(load, people, handle):
    return math.inf if people <= load else erlang_c(load, people) * handle / (people - load)


def people_needed(calls, handle, target=0.8, seconds=20, busiest=1.0, max_load=MAX_LOAD):
    """Smallest team that meets the target. calls per hour, handle time in seconds."""
    load = calls * handle / 3600
    if load > max_load:
        sys.exit(f"That is {load:,.0f} calls at once. This script stops at {max_load:,}.")
    if load <= 0:
        return 0
    b, n = 1.0, 0
    while True:
        n += 1
        b = load * b / (n + load * b)
        if n <= load or load / n > busiest:
            continue
        wait = b / (1 - (load / n) * (1 - b))
        if 1 - wait * math.exp(-(n - load) * seconds / handle) >= target:
            return n


def break_even(calls, handle, share, **kw):
    """Largest % longer that still saves at least one person. None if nothing is saved at all."""
    before = people_needed(calls, handle, **kw)

    def saves(pct):
        rest, longer = calls * (1 - share), handle * (1 + pct / 100)
        if rest * longer / 3600 >= before * kw.get("busiest", 1.0):
            return False                      # more work than one person fewer could ever do
        return people_needed(rest, longer, max_load=math.inf, **kw) < before

    if not saves(0):
        return None
    low, high = 0, MAX_LONGER
    if saves(high):
        return high
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if saves(mid) else (low, mid)
    return low


def most_calls(people, handle, **kw):
    """Most calls an hour this many people can take and still meet the target."""
    low, high = 0.0, people * 3600 / handle
    for _ in range(50):
        mid = (low + high) / 2
        low, high = (mid, high) if people_needed(mid, handle, **kw) <= people else (low, mid)
    return low


def number(low, high):
    def parse(text):
        value = float(text)
        if not low <= value <= high:          # also refuses nan
            raise argparse.ArgumentTypeError(f"must be between {low:g} and {high:g}")
        return value
    return parse


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["plan", "grid", "breakeven", "floor", "check"])
    p.add_argument("--calls", type=number(0.01, 100000), default=30, help="calls in your busiest hour")
    p.add_argument("--minutes", type=number(0.1, 240), default=5, help="average minutes per call, notes included")
    p.add_argument("--share", type=number(0, 99), default=60, help="%% of calls the AI finishes")
    p.add_argument("--longer", type=number(-90, 1900), default=0, help="%% longer the remaining calls take")
    p.add_argument("--target", type=number(1, 99.9), default=80, help="%% of calls answered in time")
    p.add_argument("--seconds", type=number(0, 3600), default=20, help="what 'in time' means")
    p.add_argument("--busiest", type=number(10, 100), default=100, help="most %% of the hour a person may be on calls")
    p.add_argument("--open-hours", type=number(0.5, 168), default=50, help="hours a week the phones are staffed")
    p.add_argument("--work-hours", type=number(1, 80), default=40, help="hours a week one person works")
    p.add_argument("--away", type=number(0, 90), default=30, help="%% of those hours not on the phones: breaks, leave, training")
    a = p.parse_args()
    handle = a.minutes * 60
    kw = dict(target=a.target / 100, seconds=a.seconds, busiest=a.busiest / 100)
    print(f"Target: {a.target:g}% of calls answered in {a.seconds:g} seconds. All inputs are examples.\n")

    if a.what == "plan":
        rows = [("No AI, or AI is down", a.calls, handle),
                ("AI working", a.calls * (1 - a.share / 100), handle * (1 + a.longer / 100))]
        print(f"{'':22}{'calls/h':>8}{'min each':>10}{'on phones':>11}{'answered':>10}{'busy':>7}{'employed':>10}")
        for name, calls, h in rows:
            n = people_needed(calls, h, **kw)
            load = calls * h / 3600
            staff = math.ceil(n * a.open_hours / (a.work_hours * (1 - a.away / 100)) - 1e-9)
            print(f"{name:22}{calls:8.1f}{h / 60:10.1f}{n:11d}"
                  f"{answered_in_time(load, n, a.seconds, h):10.0%}{load / n:7.0%}{staff:10d}")
        limit = break_even(a.calls, handle, a.share / 100, **kw)
        print("\nBreak-even: " + ("this share saves nobody, even if calls stay the same length." if limit is None
              else f"still saves somebody at {limit}% longer, where this script stops looking." if limit == MAX_LONGER
              else f"the saving is gone once the remaining calls take more than {limit}% longer."))
        print(f"'Employed' assumes the same team size for all {a.open_hours:g} open hours a week.")

    elif a.what == "grid":
        steps = (0, 25, 50, 100)
        print(f"{'calls/h':>8}{'no AI':>7}{'AI share':>10}" + "".join(f"{'+' + str(s) + '%':>7}" for s in steps))
        for calls in (10, 30, 60, 120, 300):
            for share in (20, 40, 60, 80):
                cells = [people_needed(calls * (1 - share / 100), handle * (1 + s / 100), **kw) for s in steps]
                print(f"{calls:8d}{people_needed(calls, handle, **kw):7d}{share:9d}%" + "".join(f"{c:7d}" for c in cells))

    elif a.what == "breakeven":
        shares = (20, 40, 60, 80)
        print("Largest increase in call length that still saves at least one person\n")
        print(f"{'calls/h':>8}" + "".join(f"{str(s) + '% AI':>10}" for s in shares))
        for calls in (10, 30, 60, 120, 300, 1000):
            cells = [break_even(calls, handle, s / 100, **kw) for s in shares]
            print(f"{calls:8d}" + "".join(f"{'none' if c is None else '+' + str(c) + '%':>10}" for c in cells))
        print(f"{'by work':>8}" + "".join(f"{'+' + format(100 / (1 - s / 100) - 100, '.0f') + '%':>10}" for s in shares))

    elif a.what == "floor":
        lengths = (3, 5, 7.5, 10)
        print("Most calls an hour, by average call length\n")
        print(f"{'people':>8}" + "".join(f"{format(m, 'g') + ' min':>10}" for m in lengths))
        for n in range(1, 7):
            print(f"{n:8d}" + "".join(f"{most_calls(n, m * 60, **kw):10.1f}" for m in lengths))

    else:
        print("Call Centre Helper: 200 calls/h, 180 s (page says 0.390, 0.640, 0.796, 0.888; wait 7.8 s at 14)")
        for n in (11, 12, 13, 14):
            print(f"  {n} people: {answered_in_time(10, n, 20, 180):.3f}   wait {average_wait(10, n, 180):.1f} s")
        print("Rework: 240 calls/h, 300 s (page says 50.3, 66.0, 77.2, 85.0, 90.4%)")
        for n in range(22, 27):
            print(f"  {n} people: {answered_in_time(20, n, 20, 300):.1%}   wait {average_wait(20, n, 300):.0f} s")
        print(f"Koole: 400 calls/h, 210 s, book says 28 people. Here: {people_needed(400, 210)}")
        print(f"Rework after AI: 168 calls/h, 390 s, page says 23. Here: {people_needed(168, 390)}")
        print(f"Mandelbaum and Zeltyn: 48 calls/min, 60 s, 50 people, paper says 20.8 s. Here: {average_wait(48, 50, 60):.1f} s")


if __name__ == "__main__":
    main()

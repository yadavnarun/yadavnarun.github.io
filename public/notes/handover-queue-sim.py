#!/usr/bin/env python3
"""Simulates the phone queue behind an AI agent, one made-up call at a time.

It tests what Erlang C leaves out: callers who hang up, handovers that come in
bunches, and a day when the AI is down. Python standard library only, nothing is
sent anywhere, no real call data. Same seed, same numbers.

  python3 handover-queue-sim.py check     against Erlang C and a published example with hang-ups
  python3 handover-queue-sim.py hangups   people needed when callers hang up
  python3 handover-queue-sim.py bunches   the AI hands over everything for ten minutes now and then
  python3 handover-queue-sim.py down      the AI is off all day and the smaller team gets every call

The numbers in capitals are examples. Change them to yours.
"""
import heapq
import math
import random
import sys

MINUTES = 5            # average call before AI
SHARE = 0.60           # calls the AI finishes
LONGER = 0.50          # how much longer the remaining calls take
PATIENCE = 120         # average seconds before a waiting caller hangs up
IN_TIME, TARGET = 20, 0.80
BAD_SPELL, BETWEEN = 10, 110   # minutes: AI hands over everything, then behaves again
AI_TALK = 90           # average seconds with the AI before a handover
CALLS = 400_000        # simulated calls per result
VOLUMES = (30, 120, 300)
MAX_PEOPLE = 500


def erlang_c_team(per_hour, handle):
    """Smallest team that meets the target according to Erlang C."""
    load, b = per_hour * handle / 3600, 1.0
    for n in range(1, MAX_PEOPLE + 1):
        b = load * b / (n + load * b)
        if n > load:
            wait = b / (1 - load / n * (1 - b))
            if 1 - wait * math.exp(-(n - load) * IN_TIME / handle) >= TARGET:
                return n
    sys.exit(f"More than {MAX_PEOPLE} people needed. This script stops there.")


def steady(per_hour, rng, count=CALLS):
    """Calls at random moments, same average rate all the time."""
    t = 0.0
    for _ in range(count):
        t += rng.expovariate(per_hour / 3600)
        yield t


def after_ai_talk(per_hour, rng):
    """Random callers, 1 - SHARE of them handed over after talking to the AI for a while."""
    return iter(sorted(t + rng.expovariate(1 / AI_TALK)
                       for t in steady(per_hour, rng, int(CALLS / (1 - SHARE))) if rng.random() > SHARE))


def bunched(per_hour, rng, spells):
    """Same average number of handovers, but in bad spells every call is handed over."""
    bad_part = BAD_SPELL / (BAD_SPELL + BETWEEN)
    normal = ((1 - SHARE) - bad_part) / (1 - bad_part)
    t, bad, switch = 0.0, False, rng.expovariate(1 / (BETWEEN * 60))
    for _ in range(int(CALLS / (1 - SHARE))):
        t += rng.expovariate(per_hour / 3600)
        while t > switch:
            bad = not bad
            switch += rng.expovariate(1 / ((BAD_SPELL if bad else BETWEEN) * 60))
        if bad or rng.random() < normal:
            if bad:
                spells.add(t)
            yield t


def queue(arrivals, people, handle, rng, patience=None, only=None):
    """First come, first served. Returns answered in time, hung up, average wait in seconds.

    With only=a set of arrival times, everyone is served but just those calls are counted.
    """
    free = [0.0] * people                 # when each person is next free
    calls = in_time = gone = 0
    waited = 0.0
    for t in arrivals:
        counted = only is None or t in only
        wait = max(0.0, free[0] - t)
        limit = rng.expovariate(1 / patience) if patience else math.inf
        calls += counted
        waited += min(wait, limit) * counted
        if wait > limit:
            gone += counted
            continue
        in_time += counted and wait <= IN_TIME
        heapq.heapreplace(free, t + wait + rng.expovariate(1 / handle))
    return in_time / calls, gone / calls, waited / calls


def team_for_target(make, handle, rng, patience=None):
    for n in range(1, MAX_PEOPLE + 1):
        result = queue(make(), n, handle, rng, patience)
        if result[0] >= TARGET:
            return n, result
    sys.exit(f"More than {MAX_PEOPLE} people needed. This script stops there.")


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("check", "hangups", "bunches", "down"):
        sys.exit(__doc__)
    rng = random.Random(51)
    before, after = MINUTES * 60, MINUTES * 60 * (1 + LONGER)
    print("Made-up calls. In time = answered within "
          f"{IN_TIME} s. People who hang up count as not answered.\n")

    if what == "check":
        print("Nobody hangs up, so Erlang C should be right")
        for per_hour, handle, n, formula in ((200, 180, 13, 0.796), (200, 180, 14, 0.888), (240, 300, 25, 0.850)):
            r = queue(steady(per_hour, rng, 1_500_000), n, handle, rng)
            print(f"  {per_hour}/h, {handle} s, {n} people: formula {formula:.1%}, simulated {r[0]:.1%}")
        r = queue(steady(48 * 60, rng, 2_000_000), 50, 60, rng, 120)
        print("With hang-ups: 48/min, 60 s, 50 people, 120 s patience")
        print(f"  paper: 3.1% hang up, 3.7 s wait. Simulated: {r[1]:.1%}, {r[2]:.1f} s")

    elif what == "hangups":
        print(f"{'calls/h':>8}{'Erlang C':>10}{'in time':>9}{'hang up':>9}{'enough':>9}{'in time':>9}{'hang up':>9}")
        for v in (10, 30, 60, 120, 300):
            n = erlang_c_team(v, before)
            r = queue(steady(v, rng), n, before, rng, PATIENCE)
            need, s = team_for_target(lambda: steady(v, rng), before, rng, PATIENCE)
            print(f"{v:8d}{n:10d}{r[0]:9.0%}{r[1]:9.1%}{need:9d}{s[0]:9.0%}{s[1]:9.1%}")

    elif what == "bunches":
        most = 1 - BAD_SPELL / (BAD_SPELL + BETWEEN)
        if not 0 <= SHARE <= most:
            sys.exit(f"With these bad spells the AI can finish {most:.0%} of calls at most. Lower SHARE or shorten BAD_SPELL.")
        print(f"{'calls/h':>8}{'people':>8}{'steady':>9}{'after AI talk':>15}{'bunched':>9}{'in bad spells':>15}{'hang up then':>14}")
        for v in VOLUMES:
            left = v * (1 - SHARE)
            n = erlang_c_team(left, after)
            a = queue(steady(left, rng), n, after, rng, PATIENCE)
            b = queue(after_ai_talk(v, rng), n, after, rng, PATIENCE)
            spells = set()
            times = list(bunched(v, rng, spells))
            c = queue(times, n, after, rng, PATIENCE)
            d = queue(times, n, after, rng, PATIENCE, only=spells)
            print(f"{v:8d}{n:8d}{a[0]:9.0%}{b[0]:15.0%}{c[0]:9.0%}{d[0]:15.0%}{d[1]:14.0%}")

    else:
        print(f"{'calls/h':>8}{'team with AI':>14}{'in time':>9}{'hang up':>9}{'team without AI':>17}{'in time':>9}{'hang up':>9}")
        for v in VOLUMES:
            small, full = erlang_c_team(v * (1 - SHARE), after), erlang_c_team(v, before)
            a = queue(steady(v, rng), small, before, rng, PATIENCE)
            b = queue(steady(v, rng), full, before, rng, PATIENCE)
            print(f"{v:8d}{small:14d}{a[0]:9.0%}{a[1]:9.1%}{full:17d}{b[0]:9.0%}{b[1]:9.1%}")


if __name__ == "__main__":
    main()

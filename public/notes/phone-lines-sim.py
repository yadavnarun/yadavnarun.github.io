#!/usr/bin/env python3
"""Simulate callers reaching a phone agent that can only take so many calls at once.

    python3 phone-lines-sim.py check      the simulation against the Erlang B formula
    python3 phone-lines-sim.py redial     callers who are turned away and ring straight back
    python3 phone-lines-sim.py burst      extra calls after an advert, a text campaign or an outage
    python3 phone-lines-sim.py outbound   your own outgoing calls taking lines from the same limit
    python3 phone-lines-sim.py hold       callers wait on the line instead of being turned away
    python3 phone-lines-sim.py makelog    print a made-up call log as CSV

Every caller in here is made up. Change the numbers in CAPITALS to fit yours.
Python 3.9+, standard library only. The whole set takes under a minute.
"""
import heapq
import math
import random
import statistics
import sys
from datetime import datetime, timedelta

MINUTES = 4.0                 # average call
REDIAL = 0.8                  # chance that somebody turned away rings again
REDIAL_WAIT = (5 / 60, 30 / 60)   # after 5 to 30 seconds
TRIES = 5                     # gives up after this many tries
CALLS = 300_000               # callers per case in the long runs
PARTS = 20                    # each long run is cut into parts, to see how much the answer moves


def erlang_b(lines, load):
    b = 1.0
    for n in range(1, lines + 1):
        b = load * b / (n + load * b)
    return b


def erlang_c(lines, load):
    b = erlang_b(lines, load)
    return lines * b / (lines - load * (1 - b))


def talk(rng, kind="random"):
    if kind == "same":
        return MINUTES
    if kind == "mixed":                       # many short calls, a few very long ones
        return rng.lognormvariate(math.log(MINUTES) - 0.5, 1.0)
    return rng.expovariate(1 / MINUTES)


def steady(rng, load, count):
    t = 0.0
    for _ in range(count):
        t += rng.expovariate(load / MINUTES)
        yield t


def loss(rng, lines, arrivals, redial=0.0, kind="random"):
    """No waiting. Yields (arrival, turned away at first, tries, got through) for every caller."""
    busy, again = [], []                      # end times; (time, first arrival, tries so far)
    arrivals = iter(arrivals)
    nxt = next(arrivals, None)
    while nxt is not None or again:
        if again and (nxt is None or again[0][0] < nxt):
            t, first, tries = heapq.heappop(again)
        else:
            t = first = nxt
            tries, nxt = 0, next(arrivals, None)
        while busy and busy[0] <= t:
            heapq.heappop(busy)
        tries += 1
        if len(busy) < lines:
            heapq.heappush(busy, t + talk(rng, kind))
            yield first, tries > 1, tries, True
        elif tries < TRIES and rng.random() < redial:
            heapq.heappush(again, (t + rng.uniform(*REDIAL_WAIT), first, tries))
        else:
            yield first, True, tries, False


def line_up(rng, lines, arrivals, longest):
    """Callers wait in line, in order, for at most `longest` minutes. Nobody hangs up earlier.
    Yields (arrival, minutes until a line would be free) for every caller."""
    free = [-1e9] * lines                     # when each line is free again
    for t in arrivals:
        wait = max(0.0, free[0] - t)
        if wait <= longest:
            heapq.heapreplace(free, t + wait + talk(rng))
        yield t, wait


def long_run(seed, lines, load, **kw):
    """Returns percentages (refused at first try, attempts refused, never got through) and the +- on the last."""
    rng, warm = random.Random(seed), CALLS // 50
    size = CALLS // PARTS
    parts = [[0, 0, 0, 0] for _ in range(PARTS)]
    for i, (_, away, tries, ok) in enumerate(loss(rng, lines, steady(rng, load, CALLS + warm), **kw)):
        if i < warm or (i - warm) // size >= PARTS:
            continue
        p = parts[(i - warm) // size]
        p[0] += away
        p[1] += tries
        p[2] += tries - ok
        p[3] += not ok
    n = PARTS * size
    first, tries, refused, never = (sum(p[k] for p in parts) for k in range(4))
    spread = statistics.stdev(100 * p[3] / size for p in parts) / math.sqrt(PARTS)
    return 100 * first / n, 100 * refused / tries, 100 * never / n, 1.96 * spread


def check():
    print(f"{'average':>8}{'lines':>7}{'formula':>9}{'simulated':>11}{'+-':>6}{'same length':>13}{'mixed lengths':>15}")
    for load, lines in ((2, 3), (5, 6), (5, 11), (10, 12), (20, 24), (40, 48), (80, 96)):
        r = long_run(1, lines, load)
        same = long_run(2, lines, load, kind="same")[2]
        mixed = long_run(3, lines, load, kind="mixed")[2]
        print(f"{load:>8}{lines:>7}{100 * erlang_b(lines, load):>8.2f}%{r[2]:>10.2f}%{r[3]:>6.2f}{same:>12.2f}%{mixed:>14.2f}%")


def redial():
    print(f"Turned away callers ring back with chance {REDIAL:.0%}, after 5 to 30 seconds, up to {TRIES} tries.")
    print(f"{'average':>8}{'lines':>7}{'formula':>9}{'first try fails':>17}{'attempts refused':>18}{'never get through':>19}{'+-':>6}")
    for load, lines in ((5, 6), (5, 11), (10, 12), (10, 18), (20, 24), (20, 30), (40, 48), (40, 53)):
        a, b, c, e = long_run(4, lines, load, redial=REDIAL)
        print(f"{load:>8}{lines:>7}{100 * erlang_b(lines, load):>8.1f}%{a:>16.1f}%{b:>17.1f}%{c:>18.1f}%{e:>6.1f}")


BURSTS = (("nothing special", 0, 1), ("advert", 40, 10), ("text campaign", 100, 20), ("outage", 100, 5))
DAYS = 1500


def burst_run(lines, load, extra, spread, again, longest=None, seed=5):
    """The hour after the start. Average over DAYS made-up days. `longest` = minutes on hold, or no hold."""
    rng = random.Random(seed)
    people = away = never = 0
    for _ in range(DAYS):
        times, t = [], -30.0                  # half an hour of normal calls first
        while True:
            t += rng.expovariate(load / MINUTES)
            if t > 60:
                break
            times.append(t)
        times += [x for x in (rng.expovariate(1 / spread) for _ in range(extra)) if x <= 60]
        if longest is not None:
            for t, wait in line_up(rng, lines, sorted(times), longest):
                if t >= 0:
                    people, away, never = people + 1, away + (wait > 0), never + (wait > longest)
            continue
        for first, bad, _, ok in loss(rng, lines, sorted(times), redial=again):
            if first >= 0:
                people, away, never = people + 1, away + bad, never + (not ok)
    return 100 * away / people, 100 * never / people


def burst():
    load = 5
    print(f"Normal traffic: {load} calls at once on average. The hour after the start, {DAYS} made-up days.")
    print(f"{'':17}{'':>6}{'':>7}{'':>13}{'80% redial':>21}{'3 minutes on hold':>22}".replace("80%", f"{REDIAL:.0%}"))
    print(f"{'':17}{'extra':>6}{'lines':>7}{'turned away':>13}{'first try':>13}{'never':>8}{'have to wait':>15}{'cut off':>9}")
    for name, extra, spread in BURSTS:
        need = 6
        while burst_run(need, load, extra, spread, 0)[1] > 1:
            need += 1
        for lines in sorted({6, 11, need}):
            plain = burst_run(lines, load, extra, spread, 0)[1]
            first, never = burst_run(lines, load, extra, spread, REDIAL)
            wait, cut = burst_run(lines, load, extra, spread, 0, longest=3.0)
            print(f"{name:17}{extra:>6}{lines:>7}{plain:>12.1f}%{first:>12.1f}%{never:>7.1f}%{wait:>14.1f}%{cut:>8.1f}%")


def outbound_run(lines, load, cap, seed=6):
    """A dialler that starts its next call the moment it may. Same average length."""
    rng = random.Random(seed)
    busy, out, people, lost, t = [], 0, 0, 0, 0.0
    out_time = freed = 0.0
    for _ in range(CALLS):
        t += rng.expovariate(load / MINUTES)
        while True:
            while out < cap and len(busy) < lines:
                d = talk(rng)
                heapq.heappush(busy, (freed + d, True))
                out, out_time = out + 1, out_time + d
            if busy and busy[0][0] <= t:
                freed, was_out = heapq.heappop(busy)
                out -= was_out
            else:
                break
        people += 1
        if len(busy) < lines:
            heapq.heappush(busy, (t + talk(rng), False))
        else:
            lost += 1
    return 100 * lost / people, out_time / t


def outbound():
    load = 5
    print(f"Callers: {load} at once on average. The dialler keeps its own lines busy all the time.")
    print(f"{'limit':>6}{'dialler may use':>17}{'it really used':>16}{'callers turned away':>21}{'formula':>9}")
    for lines, cap in ((11, 0), (11, 3), (11, 5), (11, 11), (16, 5), (22, 11)):
        away, used = outbound_run(lines, load, cap)
        f = f"{100 * erlang_b(lines - cap, load):.1f}%"
        print(f"{lines:>6}{cap:>17}{used:>16.1f}{away:>20.1f}%{f:>9}")


def hold_run(lines, load, longest, seed=7):
    rng = random.Random(seed)
    waits, cut = [], 0
    warm = CALLS // 50
    for i, (_, wait) in enumerate(line_up(rng, lines, steady(rng, load, CALLS + warm), longest)):
        if i >= warm:
            if wait > longest:
                cut += 1
            elif wait > 0:
                waits.append(wait * 60)
    waits.sort()
    held = len(waits) + cut
    return (100 * held / CALLS, statistics.mean(waits) if waits else 0,
            waits[int(len(waits) * 0.9)] if waits else 0, 100 * cut / CALLS)


def hold():
    print("Callers wait in line and never hang up themselves. Longest wait allowed, then the call is cut.")
    print("Average wait and '9 in 10' are for the held callers who did get a line.")
    print(f"{'average':>8}{'lines':>7}{'longest wait':>14}{'have to wait':>14}{'average wait':>14}{'9 in 10 under':>15}{'cut off':>9}")
    for load, lines in ((5, 6), (5, 11), (10, 12), (10, 18), (20, 24), (40, 48)):
        for longest in (40 / 60, 3.0):
            w, mean, p90, cut = hold_run(lines, load, longest)
            print(f"{load:>8}{lines:>7}{longest * 60:>12.0f} s{w:>13.1f}%{mean:>12.0f} s{p90:>13.0f} s{cut:>8.1f}%")
    w = hold_run(6, 5, 1e9)[0]
    print(f"No longest wait, 5 on 6 lines: {w:.1f}% wait. Erlang C says {100 * erlang_c(6, 5):.1f}%.")


def makelog():
    """Five weekdays, 9:00 to 18:00, about 5 calls at once in the busiest hour."""
    rng = random.Random(20261225)
    shape = (0.6, 0.9, 1.0, 0.8, 0.5, 0.6, 0.8, 0.7, 0.4)
    print("start_time,duration_seconds")
    for day in range(5):
        for h, share in enumerate(shape):
            t = datetime(2026, 11, 30, 9 + h) + timedelta(days=day)
            stop = t + timedelta(hours=1)
            while True:
                t += timedelta(minutes=rng.expovariate(75 * share / 60))
                if t >= stop:
                    break
                print(f"{t:%Y-%m-%d %H:%M:%S},{max(5, round(60 * talk(rng)))}")


if __name__ == "__main__":
    jobs = {f.__name__: f for f in (check, redial, burst, outbound, hold, makelog)}
    if len(sys.argv) != 2 or sys.argv[1] not in jobs:
        sys.exit(__doc__)
    jobs[sys.argv[1]]()

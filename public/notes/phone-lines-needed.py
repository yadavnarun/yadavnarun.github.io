#!/usr/bin/env python3
"""How many calls at the same time does a phone agent need to take?

    python3 phone-lines-needed.py plan --calls 75 --minutes 4
    python3 phone-lines-needed.py plan --calls 75 --minutes 4 --outbound 5
    python3 phone-lines-needed.py plan --calls 75 --minutes 4 --burst 60 --spread 10
    python3 phone-lines-needed.py log calls.csv
    python3 phone-lines-needed.py log calls.csv --start started_at --seconds duration --limit 10

plan  --calls     calls in your busiest hour (people calling in)
      --minutes   average length, from the moment the line is taken until it is free again
      --target    percent of callers you accept turning away (default 1)
      --outbound  lines your own outgoing calls keep busy at the same time
      --burst     extra calls after an advert, a text campaign or an outage
      --spread    how many minutes after the start those extra calls arrive, on average

log   A CSV with one row per call: a start time, plus a length in seconds or an end time.
      Times like 2026-12-01 09:30:00 or 1796117400 work. For anything else give --format, for example
      --format "%d/%m/%Y %H:%M:%S". It never guesses whether 03/04 is March or April.

The sums are Erlang B: calls come at random, and a caller who finds every line taken
is turned away. Python 3.9+, standard library only. Reads files, writes nothing.
"""
import argparse
import csv
import heapq
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

MAX_LOAD = 5000          # average calls at once
MAX_ROWS = 1_000_000     # rows in a log
MAX_CALL_HOURS = 24      # longer rows are treated as broken
MAX_LINE = 100_000       # characters in one line of a log
START = ("start", "start_time", "started_at", "start_timestamp", "starttime", "created_at")
END = ("end", "end_time", "ended_at", "end_timestamp", "endtime")
SECONDS = ("duration", "duration_seconds", "seconds", "call_duration", "duration_secs", "duration_ms")


def turned_away(lines, load):
    """Erlang B: share of callers who find every line taken."""
    b = 1.0
    for n in range(1, lines + 1):
        b = load * b / (n + load * b)
    return b


def lines_for(load, target):
    """Smallest number of lines that turns away at most `target` (0.01 = 1%)."""
    b, n = 1.0, 0
    while b > target:
        n += 1
        b = load * b / (n + load * b)
    return n


def plus_percent(load, percent):
    """The popular rule: average plus a percentage, rounded up."""
    return math.ceil(round(load * (100 + percent) / 100, 9))


def burst_peak(extra, spread, minutes):
    """Most extra calls in progress at once, on average, and when (minutes after the start)."""
    if abs(spread - minutes) < 1e-6:
        spread *= 1.00001
    when = math.log(spread / minutes) * spread * minutes / (spread - minutes)
    most = extra * minutes / (spread - minutes) * (math.exp(-when / spread) - math.exp(-when / minutes))
    return most, when


def pct(x):
    return f"{100 * x:.2g}%" if x < 0.0995 else f"{100 * x:.0f}%"


def show(load, target, outbound=0):
    rows = [("average, no buffer", max(1, math.ceil(round(load, 9)))),
            ("average + 20%", max(1, plus_percent(load, 20))),
            ("average + 30%", max(1, plus_percent(load, 30))),
            (f"{100 * target:g}% turned away", lines_for(load, target))]
    print(f"{'':22}{'lines':>7}{'turned away':>13}")
    for name, n in rows:
        print(f"{name:22}{n:>7}{pct(turned_away(n, load)):>13}")
    if outbound:
        need = rows[-1][1]
        print(f"\nYour own outgoing calls keep {outbound} lines busy. Same limit, so:")
        print(f"  limit stays at {need:<4} {pct(turned_away(max(0, need - outbound), load))} of callers turned away")
        print(f"  limit goes to {need + outbound:<5} {pct(turned_away(need, load))}")


def plan(a):
    if not all(map(math.isfinite, (a.calls, a.minutes, a.burst, a.spread))):
        sys.exit("Real numbers only, please.")
    if a.calls <= 0 or a.minutes <= 0 or not 0 < a.target < 100 or a.outbound < 0 or a.burst < 0 or a.spread <= 0:
        sys.exit("Calls, minutes, target and spread must be above 0. Outbound and burst can't be negative.")
    load = a.calls * a.minutes / 60
    extra, when = burst_peak(a.burst, a.spread, a.minutes) if a.burst else (0, 0)
    if load + extra > MAX_LOAD:
        sys.exit(f"That's more than {MAX_LOAD} calls at once on average. This little script stops there.")
    print(f"{a.calls:g} calls an hour x {a.minutes:g} minutes / 60 = {load:.2f} calls at once on average\n")
    show(load, a.target / 100, a.outbound)
    if a.burst:
        need = lines_for(load + extra, a.target / 100)
        print(f"\n{a.burst:g} extra calls, on average {a.spread:g} minutes after the start:")
        print(f"  about {load + extra:.1f} calls at once at the worst moment, {when:.0f} minutes in")
        print(f"  lines for that moment: {need + a.outbound}")


def pick(header, wanted, names, what):
    if wanted:
        if wanted not in header:
            sys.exit(f"No column called {wanted!r}. The file has: {', '.join(header)}")
        return wanted
    return next((h for h in header if h.strip().lower().replace(" ", "_") in names), None)


def when_is(text, fmt, zones):
    text = text.strip()
    if fmt:
        t = datetime.strptime(text, fmt)
    elif text.isdigit() and len(text) in (10, 13):          # seconds or milliseconds since 1970
        t = datetime.fromtimestamp(int(text) / (1000 if len(text) == 13 else 1), timezone.utc)
    elif len(text) < 13:
        raise ValueError("a date without a time")
    else:
        t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    zones.add(t.tzinfo is not None)
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t


def length(text):
    parts = text.strip().split(":")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def lines_of(f):
    while line := f.readline(MAX_LINE + 1):
        if len(line) > MAX_LINE:
            sys.exit(f"There's a line longer than {MAX_LINE:,} characters. That doesn't look like a call log.")
        yield line


def read_log(a):
    calls, bad, zero, zones = [], 0, 0, set()
    with open(a.file, newline="", encoding="utf-8-sig") as f:
        first = next(lines_of(f), "")
        f.seek(0)
        rows = csv.DictReader(lines_of(f), delimiter=";" if first.count(";") > first.count(",") else ",")
        head = rows.fieldnames or []
        c_start = pick(head, a.start, START, "start")
        c_end = pick(head, a.end, END, "end")
        c_sec = pick(head, a.seconds, SECONDS, "seconds")
        if not c_start or not (c_end or c_sec):
            sys.exit(f"Tell me the columns with --start and --seconds (or --end). The file has: {', '.join(head)}")
        for i, r in enumerate(rows):
            if i >= MAX_ROWS:
                sys.exit(f"More than {MAX_ROWS:,} rows. Give me a shorter period.")
            try:
                s = when_is(r[c_start], a.format, zones)
                if c_sec:
                    secs = length(r[c_sec]) / (1000 if c_sec.strip().lower().endswith("_ms") else 1)
                else:
                    secs = (when_is(r[c_end], a.format, zones) - s).total_seconds()
                if not 0 <= secs <= MAX_CALL_HOURS * 3600:
                    raise ValueError
                e = s + timedelta(seconds=secs)
            except (ValueError, TypeError, AttributeError, OverflowError):
                bad += 1
                continue
            if secs == 0:
                zero += 1
            else:
                calls.append((s, e))
    if len(zones) > 1:
        sys.exit("Some times have a time zone and some don't. Fix that first, or the overlaps are wrong.")
    if not calls:
        sys.exit(f"No usable calls. {bad} rows I couldn't read, {zero} with length 0. Try --format.")
    zone = calls[0][0].tzinfo                               # one clock for the whole file
    calls = sorted((s.astimezone(zone), e.astimezone(zone)) for s, e in calls)
    return calls, bad, zero, f" (UTC{calls[0][0]:%z})" if True in zones else ""


def real_peak(calls):
    """Most calls in progress at once, when it first happened, and seconds spent at each level."""
    events = sorted([(s, 1) for s, _ in calls] + [(e, -1) for _, e in calls])   # an end goes before a start
    now = best = 0
    at, last, spent = None, None, defaultdict(float)
    for t, step in events:
        if last is not None:
            spent[now] += (t - last).total_seconds()
        now, last = now + step, t
        if now > best:
            best, at = now, t
    return best, at, spent


def busiest_hour(calls):
    """Clock hour with the most talk time. Talk time / 60 minutes = average calls at once."""
    talk = defaultdict(float)
    for s, e in calls:
        while s < e:
            hour = s.replace(minute=0, second=0, microsecond=0)
            stop = min(e, hour + timedelta(hours=1))
            talk[hour] += (stop - s).total_seconds()
            s = stop
    hour = max(talk, key=talk.get)
    return hour, talk[hour] / 3600


def replay(calls, lines):
    """Same calls, only this many lines, nobody redials. How many are turned away?"""
    busy, lost = [], 0
    for s, e in calls:
        while busy and busy[0] <= s:
            heapq.heappop(busy)
        if len(busy) < lines:
            heapq.heappush(busy, e)
        else:
            lost += 1
    return lost


def log(a):
    try:
        calls, bad, zero, clock = read_log(a)
    except OSError as e:
        sys.exit(f"I can't open that file: {e.strerror}.")
    except UnicodeDecodeError:
        sys.exit("That file isn't UTF-8. Save it as CSV UTF-8 and try again.")
    except csv.Error as e:
        sys.exit(f"That CSV is broken, maybe a quote that never closes: {e}.")
    peak, at, spent = real_peak(calls)
    hour, load = busiest_hour(calls)
    if load > MAX_LOAD:
        sys.exit("That's a very big phone line. This little script stops here.")
    minutes = sum((e - s).total_seconds() for s, e in calls) / len(calls) / 60
    print(f"{len(calls):,} calls, {minutes:.1f} minutes on average. Skipped: {bad} unreadable, {zero} with length 0.")
    print(f"Real peak:    {peak} calls at once, first at {at:%Y-%m-%d %H:%M:%S}{clock}, {spent[peak]:.0f} seconds in total")
    print(f"Busiest hour: {hour:%Y-%m-%d %H:00}{clock}, {load:.2f} calls at once on average\n")
    print("Sized from that hour:")
    show(load, a.target / 100)
    print("\nThe same log replayed with fewer lines (nobody redials):")
    twenty = max(1, plus_percent(load, 20))
    for n in sorted({twenty, lines_for(load, a.target / 100), peak}):
        lost = replay(calls, n)
        print(f"  {n:>4} lines: {lost:>5} turned away, {pct(lost / len(calls))} of all calls")
    if a.limit:
        if peak > a.limit:
            print(f"\nThe peak is above {a.limit}, so that limit wasn't holding calls back (or a burst setting let them in).")
        full = sum(v for k, v in spent.items() if k >= a.limit)
        print(f"\nWith a limit of {a.limit}: {full / 60:.1f} minutes at or above it.")
        if full and peak <= a.limit:
            print("Anyone turned away in that time isn't in this file, so the real need may be higher.")
    else:
        print("\nIf that peak is the same as your current limit, the file is cut off: callers who")
        print("were turned away aren't in it. Run again with --limit to see how long you were full.")


def main():
    p = argparse.ArgumentParser(description="Lines needed for a phone agent. See the top of the file.")
    sub = p.add_subparsers(dest="what", required=True)
    q = sub.add_parser("plan")
    q.add_argument("--calls", type=float, required=True)
    q.add_argument("--minutes", type=float, required=True)
    q.add_argument("--target", type=float, default=1)
    q.add_argument("--outbound", type=int, default=0)
    q.add_argument("--burst", type=float, default=0)
    q.add_argument("--spread", type=float, default=10)
    q.set_defaults(go=plan)
    q = sub.add_parser("log")
    q.add_argument("file")
    for name in ("--start", "--end", "--seconds", "--format"):
        q.add_argument(name)
    q.add_argument("--limit", type=int, default=0)
    q.add_argument("--target", type=float, default=1)
    q.set_defaults(go=log)
    a = p.parse_args()
    if not 0 < a.target < 100:
        sys.exit("--target is a percentage between 0 and 100.")
    a.go(a)


if __name__ == "__main__":
    main()

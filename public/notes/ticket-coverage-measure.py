#!/usr/bin/env python3
"""Every table in the article, from the grouped counts.

    python3 ticket-coverage-measure.py ticket-coverage-counts.csv    under a minute
    python3 ticket-coverage-measure.py --weeks     every single week, from live counts per week (26 requests, a few minutes)

Draws random samples from the counts, 1,000 times per setting, fixed seed.
Python 3.9+, standard library only.
"""
import bisect
import csv
import datetime
import itertools
import json
import math
import random
import statistics
import sys
import urllib.parse
import urllib.request

RUNS, SIZES, STEP, CAP = 1000, (50, 100, 200, 300, 500, 1000), 50, 3000


def load(path):
    sets = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            sets.setdefault(r["set"], []).append((int(r["year"]), int(r["busy_week"]), int(r["after"])))
    return {k: [list(c) for c in zip(*v)] for k, v in sets.items()}


class Pool:
    """Tickets as counts per reason. draw() picks n of them at random. In the big sets the same
    ticket could come up twice, which is too rare to matter. In the small ones it can't."""
    def __init__(self, counts):
        self.edges = list(itertools.accumulate(counts))
        self.total = self.edges[-1]

    def draw(self, rng, n):
        if self.total > 100_000:
            return rng.choices(range(len(self.edges)), cum_weights=self.edges, k=n)
        return [bisect.bisect_right(self.edges, x) for x in rng.sample(range(self.total), n)]


def walk(sample, truth, total, marks):
    """Read the sample in order. At each mark: (reasons met, true unseen share, best guess, cautious guess)."""
    seen, once, twice, volume, out = {}, 0, 0, 0, []
    for n, reason in enumerate(sample, 1):
        c = seen[reason] = seen.get(reason, 0) + 1
        if c == 1:
            once, volume = once + 1, volume + truth[reason]
        elif c == 2:
            once, twice = once - 1, twice + 1
        elif c == 3:
            twice -= 1
        if n in marks:
            error = math.sqrt(max(0, once * (n - once) + 2 * n * twice) / n ** 3)
            out.append((len(seen), 1 - volume / total, once / n, min(1, max(once / n + 1.645 * error, 3 / n))))
    return out


def spread(values):
    v = sorted(values)
    return statistics.fmean(v), v[int(.05 * len(v))], v[int(.95 * len(v))]


def pct(values):
    return "{:5.1f} ({:.1f} to {:.1f})".format(*(100 * x for x in spread(values)))


def curve(name, counts):
    pool, rng = Pool(counts), random.Random(1)
    runs = [walk(pool.draw(rng, max(SIZES)), counts, pool.total, set(SIZES)) for _ in range(RUNS)]
    top = sorted(counts, reverse=True)
    print(f"\n## {name}: {pool.total:,} contacts, {sum(c > 0 for c in counts):,} reasons, "
          f"top 10 = {sum(top[:10]) / pool.total:.1%}, reasons for 80/90/95% = "
          + "/".join(str(bisect.bisect_left(list(itertools.accumulate(top)), s * pool.total) + 1) for s in (.8, .9, .95)))
    print("read | volume covered % (5th to 95th) | reasons met | rule's guess of unseen % | true unseen % "
          "| off by, avg points | true above guess by 5+ points | true above cautious guess")
    for i, n in enumerate(SIZES):
        met, true, guess, high = zip(*(r[i] for r in runs))
        print(f"{n:5} | {pct([1 - t for t in true])} | {statistics.fmean(met):5.0f} | {pct(guess)} | {pct(true)} | "
              f"{100 * statistics.fmean(abs(t - g) for t, g in zip(true, guess)):.1f} | "
              f"{100 * statistics.fmean(t > g + .05 for t, g in zip(true, guess)):.1f}% | "
              f"{100 * statistics.fmean(t > h for t, h in zip(true, high)):.1f}%")


def stopping(name, counts):
    """Check every 50 tickets from 100 on, stop the first time the rule says so."""
    pool, rng, marks = Pool(counts), random.Random(2), range(100, CAP + 1, STEP)
    runs = [walk(pool.draw(rng, CAP), counts, pool.total, set(marks)) for _ in range(RUNS)]
    print(f"\n## stopping, {name}\ntarget | rule | tickets read, median (5th to 95th) | true unseen % at the stop | over target | never stopped")
    for target in (.10, .05):
        by_hand = .07 if target == .10 else .03
        for label, col, limit in (("best guess", 2, target), ("cautious", 3, target), (f"by hand, one-offs {by_hand:.0%}", 2, by_hand)):
            stops = [next(((m, r[1]) for m, r in zip(marks, run) if r[col] <= limit), None) for run in runs]
            done = [s for s in stops if s]
            if not done:
                print(f"{target:.0%} | {label} | never within {CAP}")
                continue
            read = sorted(s[0] for s in done)
            print(f"{target:.0%} | {label} | {statistics.median(read):.0f} ({read[int(.05 * len(read))]} to {read[int(.95 * len(read))]}) | "
                  f"{pct([s[1] for s in done])} | {100 * statistics.fmean(s[1] > target for s in done):.0f}% | {len(stops) - len(done)}")


def against(name, source, truth, sizes=(100, 300, 500, 1000), runs=RUNS):
    pool, rng, total = Pool(source), random.Random(3), sum(truth)
    sizes = [s for s in sizes if s <= pool.total]
    got = [walk(pool.draw(rng, max(sizes)), truth, total, set(sizes)) for _ in range(runs)]
    for i, n in enumerate(sizes):
        _, true, guess, high = zip(*(r[i] for r in got))
        print(f"{name} | {n} | covered {pct([1 - t for t in true])} | true unseen {100 * statistics.fmean(true):.1f} | "
              f"rule's guess {100 * statistics.fmean(guess):.1f} | true above cautious {100 * statistics.fmean(t > h for t, h in zip(true, high)):.0f}%")


def weeks(name, site, dataset, date, what, cols, size, runs=200):
    """Same sample size from each week that has that many, scored on the whole year."""
    # 13 blocks of 4 weeks. Bigger blocks time out when the city's server is busy.
    rows, edges = [], [str(datetime.date(2025, 12, 1) + datetime.timedelta(weeks=4 * i)) for i in range(14)]
    for start, end in zip(edges, edges[1:]):
        q = {"$select": f"date_extract_woy({date}) as w,{cols},{what} as n", "$group": f"w,{cols}", "$limit": "50000",
             "$where": f"{date} >= '{start}T00:00:00' and {date} < '{end}T00:00:00'"}
        with urllib.request.urlopen(f"https://{site}/resource/{dataset}.json?{urllib.parse.urlencode(q)}", timeout=180) as r:
            rows += json.loads(r.read(20_000_000))
    for x in rows:
        x["r"] = " / ".join(x.get(c, "(none)").lower() for c in cols.split(",")) if x.get(cols.split(",")[0]) else ""
    reasons = {k: i for i, k in enumerate(sorted({x["r"] for x in rows if x["r"]}))}
    table = {}
    for x in rows:
        if x["r"]:
            table.setdefault(int(x["w"]), [0] * len(reasons))[reasons[x["r"]]] += int(x["n"])
    year = [sum(c) for c in zip(*table.values())]
    rng, result = random.Random(4), []
    for w, counts in sorted(table.items()):  # sorted, so the seed gives the same draw every run
        pool = Pool(counts)
        if pool.total < size:
            continue
        got = [walk(pool.draw(rng, size), year, sum(year), {size})[0] for _ in range(runs)]
        whole = 1 - sum(y for y, c in zip(year, counts) if c) / sum(year)
        result.append((statistics.fmean(1 - g[1] for g in got), statistics.fmean(g[2] for g in got), pool.total, w, whole))
    result.sort()
    pool = Pool(year)
    base = statistics.fmean(1 - walk(pool.draw(rng, size), year, pool.total, {size})[0][1] for _ in range(RUNS))
    print(f"\n## every week, {name}, {size} tickets from one week: {len(result)} of {len(table)} weeks are big enough")
    print(f"random across the year {base:.1%}; average week {statistics.fmean(r[0] for r in result):.1%}, "
          f"rule's guess of unseen {statistics.fmean(r[1] for r in result):.1%}; "
          f"weeks below random: {sum(r[0] < base for r in result)}")
    for tag, r in (("worst", result[0]), ("2nd worst", result[1]), ("middle", result[len(result) // 2]), ("best", result[-1]),
                   ("busiest", max(result, key=lambda r: r[2]))):
        print(f"{tag}: ISO week {r[3]}, {r[2]:,} contacts, covered {r[0]:.1%}, rule's guess of unseen {r[1]:.1%}, "
              f"unseen even if you read the entire week {r[4]:.1%}")


def main():
    if sys.argv[1] == "--weeks":
        weeks("nyc_requests_type", "data.cityofnewyork.us", "erm2-nwe9", "created_date", "count(*)", "complaint_type", 500)
        weeks("ct_insurance_detail", "data.ct.gov", "t64r-mt64", "opened", "count(distinct file_no)", "reason,subreason", 100)
        return
    sets = load(sys.argv[1])
    for name, (year, busy, after) in sets.items():
        curve(name, year)
    for name in ("nyc_calls", "nyc_requests_type", "nyc_requests_detail", "ct_insurance_detail"):
        stopping(name, sets[name][0])
    print("\n## where the sample comes from. Scored on the whole year, then on the 3 weeks after it")
    for name in ("nyc_calls", "nyc_requests_type", "nyc_requests_detail", "ct_insurance_detail"):
        year, busy, after = sets[name]
        print(f"-- {name}: {sum(busy):,} in the busiest week")
        against("random over the year -> year", year, year)
        against("busiest week -> year", busy, year)
        against("random over the year -> next 3 weeks", year, after)
        against("busiest week -> next 3 weeks", busy, after)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        main()
    except OSError as e:
        sys.exit(f"Couldn't read the file or reach the server: {e}")

#!/usr/bin/env python3
"""How many days until your numbers show that an AI agent got worse, and an alert rule you can run by hand.

    python3 agent-alert-days.py plan --chats 50 --normal 80 --drop 10
    python3 agent-alert-days.py table --normal 80
    python3 agent-alert-days.py baseline healthy-days.csv
    python3 agent-alert-days.py watch counts.csv --allow 25 --limit 8
    python3 agent-alert-days.py test

--chats    chats per day that get a good/bad label (all of them, or a random part)
--normal   percent of chats that go well when the agent is healthy
--drop     the drop you care about, in points: 80 to 70 is --drop 10
--wobble   how much the real daily rate moves by itself when nothing is wrong, in points (a standard deviation).
           0 means days differ only by luck. The baseline command estimates it from your own healthy days
*.csv      one line per day: date,labelled chats,bad chats

Three rules, tuned to the same number of false alarms. The one-day limit and the 7-day count explain themselves.
The running score:  score = max(0, score + bad today - allowance)   alert when score reaches the limit.
Days come from exact binomial counts with a Markov chain. Only the 7-day count is simulated.
(With --wobble the day's rate is a bell curve on a grid, and from about 6,000 / wobble chats a day, counts go in small blocks.)
It assumes chats are independent and your healthy rate is right. A weekday pattern is not covered by --wobble.
Python 3.9+, standard library only. Reads the file you give it. Sends nothing anywhere.
"""
import argparse
import csv
import itertools
import math
import random
import sys

MAX_CHATS = 5000        # above this, day-to-day wobble matters far more than counting noise


def binomial(n, q):
    """[(k, chance of exactly k bad chats)], without values too rare to matter (under 1e-15)."""
    logs = [math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(q) + (n - k) * math.log1p(-q) for k in range(n + 1)]
    return [(k, math.exp(v)) for k, v in enumerate(logs) if v > -34.5]


def one_day(chats, q, wobble=0.0):
    """Chances for one day's count. With wobble, the day's real rate is itself drawn from a bell curve around q."""
    if not wobble:
        return binomial(chats, q)
    mix, weight = [0.0] * (chats + 1), 0.0
    for i in range(-20, 21):                            # 41 points, out to 4 standard deviations
        w = math.exp(-(i / 5) ** 2 / 2)
        weight += w
        for k, p in binomial(chats, min(max(q + i / 5 * wobble, 1e-6), 1 - 1e-6)):
            mix[k] += w * p
    return [(k, p / weight) for k, p in enumerate(mix) if p > 1e-15]


def as_moves(day, allow, unit):
    """What each count does to the score, in 1/unit chats: [(up or down, chance)]."""
    moves = {}
    for k, p in day:
        step = round(k * unit) - allow
        moves[step] = moves.get(step, 0.0) + p
    return list(moves.items())


def next_day(scores, moves, limit):
    """One more day. scores[s] = chance of being at score s with no alert so far."""
    out = [0.0] * limit
    for s, have in enumerate(scores):
        if have > 1e-17:
            for move, p in moves:
                t = s + move
                if t < limit:
                    out[t if t > 0 else 0] += have * p
    return out


def false_alarm_days(moves, limit, enough=math.inf):
    """Average days from score 0 to an alert, when nothing is wrong. Also returns where the healthy score usually is.

    With `enough`, it stops as soon as the average is sure to be at least that.
    """
    usual, alive, total = [1.0] + [0.0] * (limit - 1), 1.0, 0.0
    for _ in range(20000):
        total += alive
        if total >= enough:
            return total, None
        after = next_day(usual, moves, limit)
        keep = sum(after)                               # chance of no alert today, given none before
        if keep < 1e-12:
            return total, usual
        after = [p / keep for p in after]
        settled = sum(abs(x - y) for x, y in zip(after, usual)) < 1e-9
        usual, alive = after, alive * keep
        if settled:                                     # from here on the same share survives every day
            return total + alive / max(1 - keep, 1e-15), usual
    return total + alive / max(1 - keep, 1e-15), usual


def running_score(chats, good, bad, days=365, wobble=0.0):
    """Allowance and limit for the running score, in 1/unit chats: the lowest limit that keeps the false alarms."""
    gap = chats * (bad - good)
    unit = next((u for u in (1, 2, 10, 20) if gap * u >= 10), 100)
    if wobble:                                          # big counts go in blocks, at most 1/30 of the daily spread
        unit = unit if chats * wobble < 60 else 1 / int(chats * wobble / 30)
    best = math.log((1 - good) / (1 - bad)) / math.log(bad * (1 - good) / (good * (1 - bad)))
    allow = round(chats * (best if not wobble else (good + bad) / 2) * unit)
    moves, low, high = as_moves(one_day(chats, good, wobble), allow, unit), 0, 8
    while false_alarm_days(moves, high, days)[0] < days:
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if false_alarm_days(moves, middle, days)[0] >= days else (middle, high)
    return allow, high, unit


def delay(moves, start, limit):
    """After the drop: days until half / 90% of cases have alerted, and the chance of silence after 30 days."""
    scores, days, half, most, silent = start, 0, None, None, None
    while most is None or silent is None:
        days += 1
        scores = next_day(scores, moves, limit)
        left = sum(scores)
        half = days if half is None and left <= 0.5 else half
        most = days if most is None and left <= 0.1 else most
        silent = left if days == 30 else silent
        if days > 5000:
            return half or math.inf, math.inf, silent
    return half, most, silent


def one_day_rule(chats, good, bad, days=365, wobble=0.0):
    """Fewest bad chats in one day that a healthy agent reaches at most once in `days` days on average."""
    tail, count = 0.0, chats + 1
    for k, p in reversed(one_day(chats, good, wobble)):
        if tail + p > 1 / days:
            break
        tail, count = tail + p, k
    hit = sum(p for k, p in one_day(chats, bad, wobble) if k >= count)
    if hit <= 0:
        return count, tail, math.inf, math.inf, 1.0
    wait = lambda chance: 1 if hit >= chance else math.ceil(math.log(1 - chance) / math.log1p(-hit))
    return count, tail, wait(0.5), wait(0.9), (1 - hit) ** 30


def week_rule(chats, good, bad, days=365, wobble=0.0, seed=1):
    """Limit for the bad chats of the last 7 days added up. Simulated, because there are too many weeks to list."""
    draw = random.Random(seed).choices
    well, ill = zip(*one_day(chats, good, wobble)), zip(*one_day(chats, bad, wobble))
    (well, well_p), (ill, ill_p) = well, ill
    run = list(itertools.accumulate(draw(well, well_p, k=1000 * days), initial=0))
    weeks = [b - a for a, b in zip(run, run[7:])]

    def quiet(limit):                                   # healthy days per alert. After an alert, wait for a new week
        alerts = free = 0
        for i in (i for i, bad_chats in enumerate(weeks) if bad_chats >= limit):
            if i >= free:
                alerts, free = alerts + 1, i + 7
        return (len(weeks) - 6 * alerts) / alerts if alerts else math.inf

    low, high = min(weeks), max(weeks) + 1
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if quiet(middle) >= days else (middle, high)
    waits = []
    while len(waits) < 5000:
        week = draw(well, well_p, k=7)
        if sum(week) >= high:                           # already a false alarm before the drop
            continue
        total, day = sum(week), 0
        while total < high and day < 1000:
            if day % 50 == 0:
                week += draw(ill, ill_p, k=50)
            total += week[day + 7] - week[day]
            day += 1
        waits.append(day if total >= high else math.inf)
    waits.sort()
    return high, quiet(high), waits[2499], waits[4499], sum(w > 30 for w in waits) / 5000


def solve(chats, normal, drop, days=365, wobble=0.0):
    good, bad, wobble = 1 - normal / 100, 1 - (normal - drop) / 100, wobble / 100
    allow, limit, unit = running_score(chats, good, bad, days, wobble)
    quiet, start = false_alarm_days(as_moves(one_day(chats, good, wobble), allow, unit), limit)
    return allow, limit, unit, quiet, delay(as_moves(one_day(chats, bad, wobble), allow, unit), start, limit)


def show(days, cap=5000):
    return f"over {cap:,}" if days == math.inf else f"{days:,}"


def silent(p):
    return "under 0.1%" if p < 0.001 else "over 99.9%" if p > 0.999 else f"{100 * p:.1f}%"


def plan(a):
    allow, limit, unit, quiet, (half, most, miss) = solve(a.chats, a.normal, a.drop, a.quiet_days, a.wobble)
    count, tail, half1, most1, miss1 = one_day_rule(a.chats, 1 - a.normal / 100, 1 - (a.normal - a.drop) / 100,
                                                    a.quiet_days, a.wobble / 100)
    print(f"{a.chats} labelled chats a day, {a.normal:g}% go well, you care about a fall to {a.normal - a.drop:g}%"
          + (f"\nThe healthy rate wobbles by {a.wobble:g} points from day to day" if a.wobble else "") + "\n")
    print(f"RUNNING SCORE   every evening: score = score + bad today - {allow / unit:g}   (never below 0)")
    print(f"                alert when the score reaches {limit / unit:g}, then start again from 0")
    print(f"                if the number of chats changes, take off {100 * allow / unit / a.chats:.2f}% of that day's chats")
    print(f"                alerts within {show(half)} days half the time, within {show(most)} days 9 times out of 10")
    print(f"                still silent after 30 days: {silent(miss)}")
    print(f"                false alarm every {quiet:,.0f} days on average\n")
    week, quiet7, half7, most7, miss7 = week_rule(a.chats, 1 - a.normal / 100, 1 - (a.normal - a.drop) / 100,
                                                  a.quiet_days, a.wobble / 100)
    print(f"7-DAY COUNT     alert when the last 7 days have {week} or more bad chats out of {7 * a.chats:,} "
          f"({100 * week / a.chats / 7:.1f}%)")
    print(f"                alerts within {show(half7, 1000)} days half the time, within {show(most7, 1000)} days 9 times out of 10")
    print(f"                still silent after 30 days: {silent(miss7)}")
    print(f"                false alarm every {quiet7:,.0f} days on average (this rule is simulated)\n")
    if count > a.chats:
        print("ONE-DAY LIMIT   impossible: even a day with only bad chats happens too often by luck")
        return
    print(f"ONE-DAY LIMIT   alert when a day has {count} or more bad chats out of {a.chats}")
    print(f"                alerts within {show(half1)} days half the time, within {show(most1)} days 9 times out of 10")
    print(f"                still silent after 30 days: {silent(miss1)}")
    print(f"                false alarm every {1 / tail:,.0f} days on average")


def table(a):
    drops = [d for d in a.drops if d < a.normal]
    print(f"{a.normal:g}% go well. Days until the running score alerts: half the time / 9 times out of 10\n")
    print("chats a day" + "".join(f"{'to %g%%' % (a.normal - d):>14}" for d in drops))
    for chats in a.volumes:
        cells = [solve(chats, a.normal, d, a.quiet_days, a.wobble)[4] for d in drops]
        print(f"{chats:>11,}" + "".join(f"{show(h) + ' / ' + show(m):>14}" for h, m, _ in cells), flush=True)


def read_days(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        for number, row in enumerate(csv.reader(f), 1):
            if not row:
                continue
            try:
                chats, bad = int(row[1]), int(row[2])
            except (ValueError, IndexError):
                if number == 1 and not any(c.isdigit() for c in "".join(row[1:])):
                    continue                            # a header line
                sys.exit(f"line {number}: expected date,labelled chats,bad chats")
            if not 0 <= bad <= chats:
                sys.exit(f"line {number}: {bad} bad out of {chats} chats can't be right")
            yield row[0], chats, bad


def baseline(a):
    days = [(chats, bad) for _, chats, bad in read_days(a.file) if chats]
    if len(days) < 14:
        sys.exit(f"{len(days)} days with chats. Give it at least 14 healthy ones, better 60")
    total, bad = sum(n for n, _ in days), sum(b for _, b in days)
    rate = bad / total
    # spread between days, minus the part that luck alone explains
    extra = sum((b - n * rate) ** 2 - n * rate * (1 - rate) for n, b in days) / sum(n * n for n, _ in days)
    slip = math.sqrt(rate * (1 - rate) / total + max(extra, 0) / len(days))
    print(f"{len(days)} days, {total / len(days):.0f} labelled chats a day")
    print(f"--normal {100 * (1 - rate):.1f}   give or take {196 * slip:.1f} points")
    print(f"--wobble {100 * math.sqrt(max(extra, 0)):.1f}")


def watch(a):
    score = 0.0
    for date, chats, bad in read_days(a.file):
        score = max(0.0, score + bad - chats * a.allow / 100)
        alert = score >= a.limit - 1e-9
        print(f"{date}  {bad:>4} of {chats:<5} score {score:6.2f}{'  ALERT' if alert else ''}")
        score = 0.0 if alert else score


def test(_):
    from fractions import Fraction
    for n, q in ((20, Fraction(1, 5)), (200, Fraction(3, 10))):         # floats against exact fractions
        exact = {k: math.comb(n, k) * q ** k * (1 - q) ** (n - k) for k in range(n + 1)}
        assert all(abs(p - exact[k]) < 1e-12 for k, p in binomial(n, float(q)))
        assert abs(sum(p for _, p in binomial(n, float(q))) - 1) < 1e-11
    # allowance 0 and a limit of 1 chat is "alert on the first bad chat": average wait 1 / P(any bad chat)
    assert abs(false_alarm_days(as_moves(binomial(5, 0.1), 0, 1), 1)[0] - 1 / (1 - 0.9 ** 5)) < 1e-9
    # allowance c-1 and a limit of 1 is the one-day rule "c or more"
    count, tail, half, most, miss = one_day_rule(50, 0.2, 0.3)
    assert abs(false_alarm_days(as_moves(binomial(50, 0.2), count - 1, 1), 1)[0] * tail - 1) < 1e-6
    h, m, s = delay(as_moves(binomial(50, 0.3), count - 1, 1), [1.0], 1)
    assert (h, m) == (half, most) and abs(s - miss) < 1e-9
    for chats, normal, drop in ((20, 80, 10), (50, 80, 5), (200, 95, 3)):
        allow, limit, unit, quiet, (h, m, s) = solve(chats, normal, drop)
        well, ill = (as_moves(binomial(chats, 1 - r / 100), allow, unit) for r in (normal, normal - drop))
        assert quiet >= 365 > false_alarm_days(well, limit - 1)[0]
        rng, waits = random.Random(7), []                               # and against 4,000 made-up drops
        bad_chats = lambda q: sum(rng.random() < q for _ in range(chats))
        while len(waits) < 4000:
            score, day = 0, -40                                         # 40 healthy days, then the drop
            while score < limit:
                day += 1
                score = max(0, score + bad_chats(1 - (normal - (drop if day > 0 else 0)) / 100) * unit - allow)
            if day > 0:                                                 # an alert before the drop was a false one
                waits.append(day)
        waits.sort()
        share = sum(w <= h for w in waits) / 4000                       # the exact chance at the median, simulated
        start = false_alarm_days(well, limit)[1]
        for _ in range(h):
            start = next_day(start, ill, limit)
        assert abs(share - (1 - sum(start))) < 0.03, (share, 1 - sum(start))
        print(f"ok  {chats} chats, {normal} to {normal - drop}: exact {h} / {m} days, "
              f"simulated {waits[1999]} / {waits[3599]}")
    limit, quiet, half, most, _ = week_rule(50, 0.2, 0.3)               # 91 / 490 / 5 / 7 in a separate numpy simulation
    assert limit == 91 and 440 < quiet < 540 and (half, most) == (5, 7)
    mixed = one_day(100, 0.2, 0.03)                                     # wobble adds n(n-1)sd^2 to the variance
    mean = sum(k * p for k, p in mixed)
    assert abs(mean - 20) < 1e-3 and abs(sum((k - mean) ** 2 * p for k, p in mixed) - (16 + 9900 * 0.0009)) < 0.05
    print("all tests passed")


def main():
    p = argparse.ArgumentParser(description="Days until your numbers show that an AI agent got worse.")
    sub = p.add_subparsers(dest="command", required=True)
    for name, run in (("plan", plan), ("table", table), ("baseline", baseline), ("watch", watch), ("test", test)):
        c = sub.add_parser(name)
        c.set_defaults(run=run)
        if name in ("plan", "table"):
            c.add_argument("--normal", type=float, default=80, help="percent that go well when healthy")
            c.add_argument("--quiet-days", type=int, default=365, help="average days between false alarms")
            c.add_argument("--wobble", type=float, default=0, help="day-to-day movement of the real rate, in points")
        if name == "plan":
            c.add_argument("--chats", type=int, required=True, help="labelled chats per day")
            c.add_argument("--drop", type=float, required=True, help="points, 80 to 70 is 10")
        if name == "table":
            c.add_argument("--drops", type=float, nargs="+", default=[3, 5, 10, 20])
            c.add_argument("--volumes", type=int, nargs="+", default=[10, 20, 50, 100, 200, 500, 1000])
        if name in ("baseline", "watch"):
            c.add_argument("file")
        if name == "watch":
            c.add_argument("--allow", type=float, required=True, help="allowance in percent of the day's chats")
            c.add_argument("--limit", type=float, required=True)
    a = p.parse_args()
    if a.command in ("plan", "table"):
        if not 1 <= a.normal <= 99.9:
            p.error("--normal must be between 1 and 99.9")
        if not 30 <= a.quiet_days <= 1000:
            p.error("--quiet-days must be between 30 and 1000")
        if not 0 <= a.wobble <= 5:
            p.error("--wobble must be between 0 and 5")
        if not all(1 <= n <= MAX_CHATS for n in ([a.chats] if a.command == "plan" else a.volumes)):
            p.error(f"chats per day must be between 1 and {MAX_CHATS}")
        if not all(1 <= d < a.normal for d in ([a.drop] if a.command == "plan" else a.drops)):
            p.error("the drop must be at least 1 point and smaller than the normal rate")
    if a.command == "watch" and not (0 < a.allow < 100 and 0 < a.limit < math.inf):
        p.error("--allow is a percent between 0 and 100, and --limit must be above 0")
    a.run(a)


if __name__ == "__main__":
    main()

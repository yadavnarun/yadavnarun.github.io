#!/usr/bin/env python3
"""First response time from one message log, under eight published definitions.

  python3 first-reply-clock.py first-reply-clock-log.csv
  python3 first-reply-clock.py your-log.csv --target 30
  python3 first-reply-clock.py --mix                     # same team, more AI
  python3 first-reply-clock.py --make-log new-log.csv    # rebuild the sample

The CSV needs three columns: ticket_id,time,sender
  time    ISO format, e.g. 2026-11-02T09:15:00 (one time zone for the whole file)
  sender  customer | ai | auto | human      a message the customer can see
          handoff | assigned                an event, not a message
"auto" is an acknowledgement ("we got your email"). "handoff" is the moment the
customer asked for a person, or the AI passed them on, whichever came first.

Clock time only: no business hours, no pauses. Python 3.9+, nothing to install.
The sample log is made up.
"""
import argparse, csv, os, random, statistics, sys
from datetime import datetime, timedelta

SENDERS = {"customer", "ai", "auto", "human", "handoff", "assigned"}
MAX_ROWS, MAX_MB = 1_000_000, 100


def first(events, kinds, after=None):
    return next((t for t, s in events if s in kinds and (after is None or t >= after)), None)


def last_before(events, kind, end):
    return max((t for t, s in events if s == kind and t <= end), default=None)


def clocks(events):
    """events: time-sorted (time, sender). Returns {rule: seconds}; no key = no value."""
    start = first(events, {"customer"})
    if start is None:
        return None
    ev = [e for e in events if e[0] >= start]
    human, ai = first(ev, {"human"}), first(ev, {"ai"})
    ai_was_first = ai is not None and (human is None or ai <= human)
    ends = {
        "1 any message, even automatic": (start, first(ev, {"ai", "auto", "human"})),
        "2 AI or human": (start, first(ev, {"ai", "human"})),
        "3 AI only": (start, ai),
        "4 human, from first message": (start, human),
    }
    if human is not None:
        handoff = first(ev, {"handoff"})
        if not ai_was_first:
            ends["5 human, from handoff"] = (start, human)
        elif handoff is not None and handoff <= human:
            ends["5 human, from handoff"] = (handoff, human)
        if ai_was_first:
            ends["6 human, from AI's last message"] = (last_before(ev, "ai", human), human)
        if ai is None:
            ends["7 human, tickets AI never touched"] = (start, human)
        ends["8 human, from last assignment"] = (last_before(ev, "assigned", human), human)
    return {k: (b - a).total_seconds() for k, (a, b) in ends.items() if a and b}


RULES = ["1 any message, even automatic", "2 AI or human", "3 AI only",
         "4 human, from first message", "5 human, from handoff",
         "6 human, from AI's last message", "7 human, tickets AI never touched",
         "8 human, from last assignment"]


def show(sec):
    return f"{sec:.0f} s" if sec < 60 else f"{sec / 60:.1f} min"


def score(tickets, target):
    values, waiting, maybe, no_handoff, skipped = {r: [] for r in RULES}, 0, 0, 0, 0
    for events in tickets.values():
        got = clocks(events)
        if got is None:
            skipped += 1
            continue
        for rule, sec in got.items():
            values[rule].append(sec)
        kinds = {s for t, s in events if t >= first(events, {"customer"})}
        if "human" not in kinds and ("handoff" in kinds or "ai" not in kinds):
            waiting += 1
        elif "human" not in kinds and "assigned" in kinds:
            maybe += 1
        if RULES[3] in got and RULES[4] not in got:
            no_handoff += 1
    print(f"{'rule':<36}{'tickets':>8}{'average':>12}{'median':>12}{f'in {target:g} min':>12}")
    for rule in RULES:
        v = values[rule]
        if v:
            hit = sum(x <= target * 60 for x in v) / len(v)
            print(f"{rule:<36}{len(v):>8}{show(statistics.mean(v)):>12}"
                  f"{show(statistics.median(v)):>12}{hit:>12.1%}")
        else:
            print(f"{rule:<36}{0:>8}{'-':>12}{'-':>12}{'-':>12}")
    print(f"\n{len(tickets)} tickets. {waiting} need a person and have no human reply yet,"
          " so rules 4 to 8 can't see them.")
    v = values[RULES[4]]
    if waiting and v:
        hits = sum(x <= target * 60 for x in v)
        print(f"Count those as misses and rule 5 goes from {hits / len(v):.1%}"
              f" to {hits / (len(v) + waiting):.1%} in {target:g} min.")
    if maybe:
        print(f"{maybe} more were assigned but have no handoff row and no human reply. Check if they're waiting too.")
    if no_handoff:
        print(f"{no_handoff} tickets went from AI to human with no handoff row. Rule 5 leaves them out.")
    if skipped:
        print(f"{skipped} tickets have no customer message and were skipped.")


def read(path):
    if os.path.getsize(path) > MAX_MB * 1_000_000:
        sys.exit(f"{path} is over {MAX_MB} MB. Split it by month and keep only the three columns.")
    tickets = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        missing = {"ticket_id", "time", "sender"} - set(rows.fieldnames or [])
        if missing:
            sys.exit(f"{path}: missing column(s) {', '.join(sorted(missing))}")
        for n, row in enumerate(rows, 1):
            if n > MAX_ROWS:
                sys.exit(f"Stopped at {MAX_ROWS:,} rows. Split the file by month.")
            sender = (row["sender"] or "").strip().lower()
            if sender not in SENDERS:
                sys.exit(f"Row {n}: sender {sender!r} isn't one of {', '.join(sorted(SENDERS))}")
            try:
                when = datetime.fromisoformat((row["time"] or "").strip().replace("Z", "+00:00"))
            except ValueError:
                sys.exit(f"Row {n}: can't read the time {row['time']!r}, use 2026-11-02T09:15:00")
            tickets.setdefault(row["ticket_id"], []).append((when, sender))
    try:
        for events in tickets.values():
            events.sort(key=lambda e: e[0])      # stable: same second keeps file order
    except TypeError:
        sys.exit("Some times have a time zone and some don't. Use one style for the whole file.")
    return tickets


def made_up(ai_first=0.87, seed=1, n=1000):
    """n made-up tickets. A ticket's human wait never depends on ai_first."""
    rng = random.Random(seed)
    people = [dict(arrive=rng.randrange(7 * 86400),
                   ai=rng.randint(5, 20),                         # AI answers in 5 to 20 s
                   bot_time=round(rng.lognormvariate(0, 1) * 360),   # median 6 min with the AI
                   wait=round(rng.lognormvariate(0, 1) * 2700),      # median 45 min for a person
                   queue=rng.uniform(0.1, 0.6),                   # part of it before assignment
                   ack=rng.random()) for _ in range(n)]
    order = list(range(n))
    rng.shuffle(order)
    cut = round(n * ai_first)
    alone, unanswered = round(cut * 620 / 870), round(cut * 20 / 870)
    tickets = {}
    for place, i in enumerate(order):
        p = people[i]
        t0 = datetime(2026, 11, 2) + timedelta(seconds=p["arrive"])
        at = lambda s: t0 + timedelta(seconds=round(s))
        ev = [(t0, "customer")]
        if place < cut:
            ev.append((at(p["ai"]), "ai"))
            asked = p["ai"] + p["bot_time"]
        else:
            asked = 0
            if p["ack"] < 0.25:
                ev.append((at(2), "auto"))
        if place >= alone or place >= cut:                        # needs a person
            if place < cut:
                ev += [(at(asked), "customer"), (at(asked), "handoff"), (at(asked), "ai")]
            if place >= cut or place >= alone + unanswered:
                ev += [(at(asked + p["wait"] * p["queue"]), "assigned"),
                       (at(asked + p["wait"]), "human")]
        tickets[f"T{i + 1:04d}"] = ev
    return dict(sorted(tickets.items()))


def mix(seed):
    print("Same 1,000 made-up tickets, same human wait per ticket. Average / median.\n")
    print(f"{'AI answers first on':<21}{'2 AI or human':>22}{'4 human, first msg':>22}{'5 human, handoff':>22}")
    for share in (0, 0.25, 0.45, 0.55, 0.87):
        got = [clocks(e) for e in made_up(share, seed).values()]
        cells = []
        for rule in (RULES[1], RULES[3], RULES[4]):
            v = [g[rule] for g in got if rule in g]
            cells.append(f"{show(statistics.mean(v))} / {show(statistics.median(v))}")
        print(f"{share:<21.0%}" + "".join(f"{c:>22}" for c in cells))


def main():
    ap = argparse.ArgumentParser(description="First response time under eight definitions.")
    ap.add_argument("log", nargs="?", help="CSV with ticket_id,time,sender")
    ap.add_argument("--target", type=float, default=60, help="target in minutes (default 60)")
    ap.add_argument("--mix", action="store_true", help="show what more AI does to each number")
    ap.add_argument("--make-log", metavar="FILE", help="write the made-up sample log")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    if not 0 < a.target < float("inf"):
        ap.error("--target must be a number of minutes above 0")
    if a.make_log:
        with open(a.make_log, "x", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["ticket_id", "time", "sender"])
            for tid, events in made_up(seed=a.seed).items():
                w.writerows([tid, t.isoformat(), s] for t, s in events)
        print(f"wrote {a.make_log}")
    elif a.mix:
        mix(a.seed)
    elif a.log:
        score(read(a.log), a.target)
    else:
        ap.print_help()


if __name__ == "__main__":
    try:
        main()
    except (UnicodeDecodeError, csv.Error) as e:
        sys.exit(f"Can't read that file as a UTF-8 CSV: {str(e)[:200]}")
    except OSError as e:                         # missing file, or --make-log would overwrite one
        sys.exit(f"{e.filename}: {e.strerror}")

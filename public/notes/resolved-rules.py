#!/usr/bin/env python3
"""Score one conversation log with several published definitions of "resolved".

    python3 resolved-rules.py                      three made-up mixes, then 300 random ones
    python3 resolved-rules.py --write log.csv      save one made-up log (--mix simple|account|dropout)
    python3 resolved-rules.py --log log.csv        score a log, yours or the made-up one
    python3 resolved-rules.py --grid               what each rule does with each kind of conversation

A log has one row per conversation: id,kind,solved,judge,events
  events  "hours who what|hours who what|...", hours counted from the first message, in order
          customer: ask, thanks, no, again, human, hello, elsewhere    bot: answer, question, handoff
          human: reply     ("elsewhere" = came back about the same thing in a new thread or channel)
  judge   yes/no, a reviewer's verdict on the transcript. Leave empty if you have none.
  solved  yes/no, what really happened. kind: a label. Both can be empty.

The rules are my reading of public docs on 25 December 2026, not anybody's code. Each one scores
the first conversation only. The made-up data comes from the generator below, nobody's customers.
Standard library only, Python 3.9+.
"""
import argparse, csv, math, os, random, sys

MAX_ROWS, MAX_EVENTS, MAX_MB = 200_000, 200, 50
WORDS = {"customer": "ask thanks no again human hello elsewhere", "bot": "answer question handoff",
         "human": "reply"}

# ---------------------------------------------------------------- the made-up log
MIXES = {  # conversations per 100
    #              simple account dropout
    "said_thanks":     (12,  8,  5),   # good answer, customer says so
    "silent_solved":   (48, 22, 20),   # good answer, customer just leaves
    "silent_wrong":    ( 8, 10, 18),   # bad answer, customer just leaves
    "went_elsewhere":  ( 4,  6,  8),   # bad answer, customer tries another channel
    "came_back":       ( 6, 12,  8),   # bad answer, same thread later, wants a person
    "said_no":         ( 2,  4,  5),   # "that didn't help", then gone
    "left_mid_question":(3,  6, 14),   # bot asked something back, customer gone
    "asked_for_human": ( 7, 14,  6),   # answer, then "can I talk to someone"
    "sent_to_human":   ( 4, 10,  4),   # a rule hands over before any answer
    "human_jumped_in": ( 2,  4,  2),   # a colleague steps in, nobody asked
    "no_request":      ( 4,  4, 10),   # hello, spam
}
NAMES = ("simple", "account", "dropout")

def make(shares, n, rng, wrong_passes=0.5, latest=240):
    """n conversations. wrong_passes: how often the judge passes a bad answer nobody complained
    about. latest: the last hour at which people come back (log-uniform from 0.6)."""
    total, rows = sum(shares.values()), []
    exact = {k: v * n / total for k, v in shares.items()}
    counts = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: counts[k] - exact[k])[:n - sum(counts.values())]:
        counts[k] += 1
    for kind, count in counts.items():
        for _ in range(count):
            back = 0.6 * (latest / 0.6) ** rng.random()
            ev = [(0, "customer", "ask"), (0.01, "bot", "answer")]
            if kind == "said_thanks": ev += [(0.05, "customer", "thanks")]
            elif kind == "went_elsewhere": ev += [(back, "customer", "elsewhere")]
            elif kind == "came_back":
                ev += [(back, "customer", "again"), (back + 0.01, "customer", "human"),
                       (back + 0.02, "bot", "handoff"), (back + 0.3, "human", "reply")]
            elif kind == "said_no": ev += [(0.05, "customer", "no")]
            elif kind == "left_mid_question": ev[1] = (0.01, "bot", "question")
            elif kind == "asked_for_human":
                ev += [(0.05, "customer", "human"), (0.06, "bot", "handoff"), (0.4, "human", "reply")]
            elif kind == "sent_to_human": ev[1:] = [(0.01, "bot", "handoff"), (0.4, "human", "reply")]
            elif kind == "human_jumped_in": ev += [(0.1 + 20 * rng.random(), "human", "reply")]
            elif kind == "no_request": ev = [(0, "customer", "hello")]
            solved = kind in ("said_thanks", "silent_solved")
            answered = any(w == "answer" for _, _, w in ev)
            p = 0 if not answered else 0.95 if solved else 0.05 if kind == "said_no" else wrong_passes
            rows.append(dict(kind=kind, solved=solved, judge=rng.random() < p, events=ev))
    rng.shuffle(rows)
    return rows

# ---------------------------------------------------------------- small helpers
def did(ev, *what): return any(w in what for _, _, w in ev)
def human_in(ev): return any(who == "human" or w == "handoff" for _, who, w in ev)
def thread(c): return [e for e in c["events"] if e[2] != "elsewhere"]   # what one thread shows
def until(ev, hour): return [e for e in ev if e[0] <= hour]
def first(ev, what): return next((t for t, _, w in ev if w == what), None)
def until_idle(ev, hours, who=None):
    """Everything before the first silence longer than `hours` (silence of `who`, or of anybody)."""
    last, seen = 0, []
    for e in ev:
        if e[0] - last > hours: break
        seen.append(e)
        if who in (None, e[1]): last = e[0]
    return seen

# ---------------------------------------------------------------- the rules
# Each returns True (resolved), False (counts against) or None (left out of the rate).
def ada(c):
    ev = until_idle(thread(c), 24)
    return None if not did(ev, "ask") else c["judge"] and not human_in(ev)

def gorgias(c):
    ev = until(thread(c), 72)
    if not did(ev, "ask"): return None
    return False if human_in(ev) else True if did(ev, "answer") else None

def hubspot(c):
    ev = until_idle(thread(c), 72, "customer")
    return did(ev, "answer") and not did(ev, "human")

def fin_resolved(c):
    start = first(c["events"], "answer")
    return start is not None and not did(until(thread(c), start + 48), "again", "human", "no")

def fin_involved(c):
    return fin_resolved(c) if did(c["events"], "answer", "question") else None

def copilot(c):
    ev = until_idle(thread(c), 0.5)
    if not did(ev, "ask"): return None
    return not did(ev, "handoff") and [w for _, who, w in ev if who == "bot"][-1:] != ["question"]

def zendesk_contained(c):
    ev = until(thread(c), 72)
    return did(ev, "answer") and not human_in(ev) and not did(ev, "again", "no", "human")

def zendesk_verified(c): return zendesk_contained(c) and c["judge"]

RULES = [
    ("Ada, automated resolution", ada, True),
    ("Gorgias, automation rate", gorgias, False),
    ("HubSpot, resolution rate", hubspot, False),
    ("Intercom Fin, resolution rate", fin_involved, False),
    ("Intercom Fin, automation rate", fin_resolved, False),
    ("Microsoft Copilot Studio, resolved", copilot, False),
    ("Zendesk, contained + verified", zendesk_contained, False),
    ("Zendesk, verified only", zendesk_verified, True),
]
PLAIN = [
    ("The customer said it worked", lambda c: did(c["events"], "thanks"), False),
    ("No person ever joined the thread", lambda c: not human_in(thread(c)), False),
]

def scope(c, days=7, elsewhere=True, jumped_in_ok=False, answered_only=False, silence=True,
          everything=False):
    """The definition at the end of the article, one switch per clause."""
    ev = until(c["events"] if elsewhere else thread(c), 24 * days)
    if not did(ev, "ask"): return False if everything else None
    if answered_only and not did(ev, "answer"): return None
    person = did(ev, "handoff", "human") or (human_in(ev) and not jumped_in_ok)
    return (did(ev, "answer") and not person and not did(ev, "again", "no", "elsewhere")
            and (silence or did(ev, "thanks")))

CLAUSES = [
    ("As written: 7 days, any channel", {}),
    ("Window of 72 hours", dict(days=3)),
    ("Window of 24 hours", dict(days=1)),
    ("Window of 30 minutes", dict(days=0.5 / 24)),
    ("Only look in the same thread", dict(elsewhere=False)),
    ("A colleague stepping in is fine", dict(jumped_in_ok=True)),
    ("Divide by answered ones only", dict(answered_only=True)),
    ("Divide by everything, spam included", dict(everything=True)),
    ("Silence doesn't count, only a yes", dict(silence=False)),
]

def rate(rows, rule):
    marks = [m for m in map(rule, rows) if m is not None]
    return 100 * sum(marks) / len(marks) if marks else float("nan")

def truth(rows): return rate(rows, lambda c: c["solved"] if did(c["events"], "ask") else None)

# ---------------------------------------------------------------- reading a log
def load(path):
    rows = []
    try: size = os.path.getsize(path)
    except OSError as e: sys.exit(f"can't open {path}: {e.strerror}")
    if size > MAX_MB * 1_000_000: sys.exit(f"stopped: more than {MAX_MB} MB, split the file")
    with open(path, newline="", encoding="utf-8") as f:
        reader = enumerate(csv.DictReader(f), 2)
        while True:
            try: i, r = next(reader)
            except StopIteration: break
            except (csv.Error, UnicodeDecodeError) as e: sys.exit(f"stopped: {e}")
            if len(rows) >= MAX_ROWS: sys.exit(f"stopped: more than {MAX_ROWS} rows, split the file")
            parts = (r.get("events") or "").split("|", MAX_EVENTS)
            if len(parts) > MAX_EVENTS: sys.exit(f"line {i}: more than {MAX_EVENTS} events")
            try:
                ev = [(float(t), who, what) for t, who, what in (p.split() for p in parts)]
            except ValueError:
                sys.exit(f"line {i}: events must look like '0 customer ask|0.01 bot answer'")
            if not all(math.isfinite(e[0]) for e in ev) or ev[0][0] != 0 or ev != sorted(ev, key=lambda e: e[0]):
                sys.exit(f"line {i}: hours must start at 0 and go up")
            for _, who, what in ev:
                if what not in WORDS.get(who, "").split(): sys.exit(f"line {i}: unknown event '{who} {what}'")
            yes = lambda k: {"yes": True, "no": False}.get((r.get(k) or "").strip().lower())
            rows.append(dict(kind=r.get("kind"), solved=yes("solved"), judge=yes("judge"), events=ev))
    if not rows: sys.exit("no rows in that file")
    return rows

def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "solved", "judge", "events"])
        for i, c in enumerate(rows, 1):
            w.writerow([f"c{i:04}", c["kind"], *("yes" if c[k] else "no" for k in ("solved", "judge")),
                        "|".join(f"{t:.2f} {who} {what}" for t, who, what in c["events"])])

# ---------------------------------------------------------------- reports
def table(title, columns, lines):
    print(f"\n{title}\n{'':38}" + "".join(f"{c:>10}" for c in columns))
    for name, cells in lines: print(f"{name:38}" + "".join(f"{c:>10}" for c in cells))

def score(logs, names):
    judged = all(c["judge"] is not None for rows in logs for c in rows)
    known = all(c["solved"] is not None for rows in logs for c in rows)
    def line(name, rule, needs=False):
        return name, ["needs judge" if needs and not judged else f"{rate(r, rule):.1f}%" for r in logs]
    table("Published rules, as I read them", names, [line(*r) for r in RULES])
    table("Two plain rules", names, [line(*r) for r in PLAIN])
    if known: table("What really happened", names, [("Bot solved it, of real requests", [f"{truth(r):.1f}%" for r in logs])])
    table("My definition, one clause changed at a time", names,
          [line(n, lambda c, k=k: scope(c, **k)) for n, k in CLAUSES])

def grid():
    made = {c["kind"]: c for c in make({k: 1 for k in MIXES}, len(MIXES), random.Random(1))}
    cases = [(k, made[k]["events"]) for k in MIXES if k != "came_back"]
    for h in (12, 36, 60, 100):
        cases.append((f"came_back after {h} h", [(0, "customer", "ask"), (0.01, "bot", "answer"), (h, "customer", "again"),
                      (h, "customer", "human"), (h, "bot", "handoff"), (h + 0.3, "human", "reply")]))
    rules = RULES + [("My definition", scope, False)]
    print("Columns, in order:\n" + "\n".join(f"  {i} {r[0]}" for i, r in enumerate(rules, 1)))
    table("yes = resolved, no = counts against, out = left out, judge = the reviewer decides", range(1, len(rules) + 1), [(k, [cell(rule, ev) for _, rule, _ in rules]) for k, ev in cases])

def cell(rule, ev):
    a, b = (rule(dict(events=ev, judge=j)) for j in (True, False))
    return "judge" if a != b else {True: "yes", False: "no", None: "out"}[a]

def ranges(count, n, seed):
    rng, got, extra, results = random.Random(seed), {}, [], []
    for _ in range(count):
        col = rng.randrange(3)
        shares = {k: v[col] * 3 ** rng.uniform(-1, 1) for k, v in MIXES.items()}
        rows = make(shares, n, rng, rng.uniform(0.2, 0.8), rng.uniform(72, 720))
        r = {name: rate(rows, rule) for name, rule, _ in RULES}
        results.append(r)
        rest = [r[k] for k, _, judged in RULES if not judged and "Copilot" not in k]
        extra.append((max(r.values()) - min(r.values()), max(rest) - min(rest)))
        base = rate(rows, scope)
        for name, k in CLAUSES[1:]:
            got.setdefault(name, []).append(rate(rows, lambda c: scope(c, **k)) - base)
        got.setdefault("solved", []).append(base - truth(rows))
    def mid(v):
        v = sorted(v); q = lambda p: v[round(p * (len(v) - 1))]
        return [f"{q(p):+.1f}" for p in (0, 0.05, 0.5, 0.95, 1)]
    heads = ["lowest", "5%", "middle", "95%", "highest"]
    table(f"{count} random mixes: gap between highest and lowest published rule, points", heads,
          [("All eight", mid([e[0] for e in extra])),
           ("Without Copilot and the judge rules", mid([e[1] for e in extra]))])
    table("Same mixes: points each clause adds to or takes from my definition", heads,
          [(name, mid(got[name])) for name, _ in CLAUSES[1:]])
    table("Same mixes: my definition minus what really happened, points", heads, [("As written", mid(got["solved"]))])
    flips = 0
    for a, b in zip(results[::2], results[1::2]):
        d = [a[k] - b[k] for k in a]
        flips += max(d) >= 3 and min(d) <= -3
    print(f"\nPairs of bots where two rules disagree on which is better, by 3+ points each way: "
          f"{flips} of {len(results) // 2}")

def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--log"); p.add_argument("--write")
    p.add_argument("--mix", choices=NAMES, default="account")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--grid", action="store_true")
    a = p.parse_args()
    if a.grid: return grid()
    if a.log: return score([load(a.log)], ["your log"])
    made = {m: make({k: v[i] for k, v in MIXES.items()}, 1000, random.Random(a.seed)) for i, m in enumerate(NAMES)}
    if a.write: return write(a.write, made[a.mix])
    score(list(made.values()), list(made))
    ranges(300, 1000, a.seed)

if __name__ == "__main__":
    main()

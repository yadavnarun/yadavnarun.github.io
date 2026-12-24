"""Ask six date parsers what day a caller means, on every day of the week.

Setup, any one library is enough and missing ones are skipped:
    pip install dateparser parsedatetime timefhuman
    npm install chrono-node sugar compromise compromise-dates
Run it from the folder that has node_modules:
    python date-phrase-test.py              week of Monday 11 January 2027
    python date-phrase-test.py 2027-03-22   any other week, give its Monday

It prints the tables and writes date-phrase-results.csv (every answer) and
date-read-back-list.csv (phrases to confirm out loud). It makes no network calls.
A phrase with several fair meanings gets all of them, and an answer only counts as
wrong when it matches none of them.
"""
import contextlib, csv, io, json, os, re, subprocess, sys, warnings
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta

os.environ["TZ"] = "UTC"
warnings.filterwarnings("ignore")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
CLOCK = time(10, 17)            # an odd time, so a copied "now" is easy to spot
FRI = 4


# ---------- what a caller can fairly mean, as a set of dates ----------
def plus(d, n): return d + timedelta(days=n)
def coming(d, w): return plus(d, (w - d.weekday() - 1) % 7 + 1)     # 1 to 7 days ahead
def in_week(d, w, weeks, first):                                   # first=0: weeks start Monday, 6: Sunday
    return plus(d, 7 * weeks - (d.weekday() - first) % 7 + (w - first) % 7)

def bare(d, w): return {coming(d, w)} | ({d} if d.weekday() == w else set())
def of_next_week(d, w): return {in_week(d, w, 1, 0), in_week(d, w, 1, 6)}
def next_day(d, w):
    this = d if d.weekday() == w else coming(d, w)
    return {coming(d, w), plus(this, 7)} | of_next_week(d, w)
def week_after(d, w): return {plus(x, 7) for x in bare(d, w)}
def last_day(d, w):
    nearest = plus(coming(d, w), -7) if d.weekday() != w else plus(d, -7)
    return {x for x in (nearest, plus(nearest, -7), in_week(d, w, -1, 0), in_week(d, w, -1, 6)) if x < d}

def day_of_month(d, n):
    while d.day != n: d = plus(d, 1)
    return d
def next_month(d): return day_of_month(plus(d, 1), 1)
def yearly(d, m, n):
    x = date(d.year, m, n)
    return x if x >= d else date(d.year + 1, m, n)
def ahead(n): return lambda d: {plus(d, n)}
def on(f, *args): return lambda d: {f(d, *args)}
def fri(f): return lambda d: f(d, FRI)
def at(*hhmm): return lambda t: (t.hour, t.minute) in hhmm
def between(a, b): return lambda t: a <= t.hour <= b and (t.hour, t.minute) != (10, 17)

# phrase: dates it can mean, time it can mean (None = no time was said)
PHRASES = {
    "today": (ahead(0), None), "tomorrow": (ahead(1), None), "yesterday": (ahead(-1), None),
    "the day after tomorrow": (ahead(2), None), "day after tomorrow": (ahead(2), None),
    "in 3 days": (ahead(3), None), "in three days": (ahead(3), None),
    "three days from now": (ahead(3), None), "3 days from today": (ahead(3), None),
    "in a week": (ahead(7), None), "a week from today": (ahead(7), None),
    "a week from tomorrow": (ahead(8), None), "in two weeks": (ahead(14), None),
    "two weeks from today": (ahead(14), None), "in a fortnight": (ahead(14), None),
    "Friday": (fri(bare), None), "on Friday": (fri(bare), None), "this Friday": (fri(bare), None),
    "coming Friday": (fri(bare), None), "this coming Friday": (fri(bare), None),
    "next Friday": (fri(next_day), None),
    "Friday next week": (fri(of_next_week), None), "next week Friday": (fri(of_next_week), None),
    "Friday of next week": (fri(of_next_week), None),
    "a week from Friday": (fri(week_after), None), "a week on Friday": (fri(week_after), None),
    "Friday week": (fri(week_after), None), "last Friday": (fri(last_day), None),
    "the 20th": (on(day_of_month, 20), None), "the 5th": (on(day_of_month, 5), None),
    "January 20th": (on(yearly, 1, 20), None), "20 January": (on(yearly, 1, 20), None),
    "the 20th of January": (on(yearly, 1, 20), None),
    "the first of next month": (on(next_month), None),
    "the first Monday of next month": (lambda d: {coming(plus(next_month(d), -1), 0)}, None),
    "the last day of the month": (lambda d: {plus(next_month(d), -1)}, None),
    "5/6": (lambda d: {yearly(d, 5, 6), yearly(d, 6, 5)}, None),
    "13/2": (on(yearly, 2, 13), None), "2/13": (on(yearly, 2, 13), None),
    "tomorrow at 3pm": (ahead(1), at((15, 0))), "tomorrow at 3": (ahead(1), at((3, 0), (15, 0))),
    "tomorrow at noon": (ahead(1), at((12, 0))),
    "tomorrow at half past 2": (ahead(1), at((2, 30), (14, 30))),
    "quarter to five tomorrow": (ahead(1), at((4, 45), (16, 45))),
    "tomorrow morning": (ahead(1), between(5, 11)), "tomorrow evening": (ahead(1), between(17, 22)),
    "Friday at noon": (fri(bare), at((12, 0))), "Friday at 3pm": (fri(bare), at((15, 0))),
    "Friday afternoon": (fri(bare), between(12, 17)),
    "tonight": (ahead(0), between(17, 23)), "at 3pm": (ahead(0), at((15, 0))),
    "in an hour": (ahead(0), at((11, 17))), "in half an hour": (ahead(0), at((10, 47))),
}
# no single day was said, so any answer is a guess: always ask, never score
VAGUE = ["this weekend", "next weekend", "next week", "early next week", "end of the week",
         "end of the month", "in a couple of days"]


# ---------- the parsers: each returns (answer or None, the text it matched or None) ----------
def python_parsers():
    found = {}
    try:
        import dateparser
        def dp(**extra):
            return lambda p, now: (dateparser.parse(p, languages=["en"], settings={"RELATIVE_BASE": now, **extra}), None)
        found["dateparser"] = dp()
        found["dateparser future"] = dp(PREFER_DATES_FROM="future")
    except ImportError: print("skipping dateparser")
    try:
        import parsedatetime
        cal = parsedatetime.Calendar(version=parsedatetime.VERSION_CONTEXT_STYLE)
        def pdt(p, now):
            with contextlib.redirect_stdout(io.StringIO()):         # 2.7 has a leftover print()
                hits, (value, ctx) = cal.nlp(p, sourceTime=now), cal.parseDT(p, sourceTime=now)
            return (value if ctx.hasDateOrTime else None), hits[0][4] if hits else ""
        found["parsedatetime"] = pdt
    except ImportError: print("skipping parsedatetime")
    try:
        from timefhuman import timefhuman, tfhConfig
        def tfh(p, now):
            hits = timefhuman(p, tfhConfig(now=now, return_matched_text=True))
            if not hits: return None, None
            text, _, value = hits[0]
            while isinstance(value, (list, tuple)): value = value[0]
            return value, text
        found["timefhuman"] = tfh
    except ImportError: print("skipping timefhuman")
    return found

JS = r"""
const cases = JSON.parse(require('fs').readFileSync(0)), out = {};
const put = (name, i, d, text) => ((out[name] ||= {})[i] = [d && !isNaN(d) ? d.toISOString().slice(0, 19) : null, text ?? null]);
const load = f => { try { return f(); } catch (e) { console.error('skipping: ' + e.message.split('\n')[0]); } };
const chrono = load(() => require('chrono-node'));
const Sugar = load(() => require('sugar'));
const nlp = load(() => { const n = require('compromise'); n.plugin(require('compromise-dates')); return n; });
cases.forEach(([phrase, iso], i) => {
  const now = () => new Date(iso + 'Z');
  if (chrono) for (const forwardDate of [false, true]) {
    const r = chrono.parse(phrase, now(), { forwardDate })[0];
    put(forwardDate ? 'chrono-node forwardDate' : 'chrono-node', i, r?.start.date(), r?.text);
  }
  if (Sugar) for (const future of [false, true])
    put(future ? 'sugar future' : 'sugar', i, Sugar.Date.get(now(), phrase, future ? { future } : {}));
  if (nlp) {
    const r = nlp(phrase).dates({ today: iso, timezone: 'UTC' }), start = r.get()[0]?.start;
    put('compromise-dates', i, start ? new Date(start) : null, r.first().out('text'));
  }
});
console.log(JSON.stringify(out));
"""

def ask_all(cases):
    """cases is a list of (phrase, now). Returns {parser: [(answer, matched text), ...]}"""
    results = {}
    for name, parse in python_parsers().items():
        results[name] = []
        for p, now in cases:
            try: value, text = parse(p, now)
            except Exception: value, text = None, None
            results[name].append((value.replace(tzinfo=None) if isinstance(value, datetime) else None, text))
    try:
        js = subprocess.run(["node", "-e", JS], input=json.dumps([(p, n.isoformat()) for p, n in cases]), capture_output=True, text=True)
        if js.returncode: sys.exit(js.stderr)
        print(js.stderr, end="")
        for name, rows in json.loads(js.stdout).items():
            results[name] = [(datetime.fromisoformat(v) if v else None, t) for v, t in (rows[str(i)] for i in range(len(cases)))]
    except FileNotFoundError: print("skipping the JavaScript parsers, node not found")
    return dict(sorted(results.items()))


def judge(phrase, value, today):
    if phrase in VAGUE: return "not scored"
    dates, clock = PHRASES[phrase]
    if value is None: return "no answer"
    if value.date() not in dates(today): return "wrong date"
    if clock and not clock(value.time()): return "time lost"
    return "right" if len(dates(today)) == 1 else "fair guess"

def skipped_words(phrase, matched):
    """Words the parser never used. 'on', 'the' and 'at' carry nothing."""
    words = lambda s: Counter(re.findall(r"[\w/]+", s.lower()))
    return set(words(phrase) - words(matched)) - {"on", "the", "at"}

def looks_back(phrase): return re.search(r"\b(last|yesterday|ago)\b", phrase)


def main():
    monday = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2027, 1, 11)
    week = [plus(monday, i) for i in range(7)]
    grid = [(p, d) for p in [*PHRASES, *VAGUE] for d in week]
    results = ask_all([(p, datetime.combine(d, CLOCK)) for p, d in grid])
    if not results: sys.exit("No parser found. Install at least one, see the top of this file.")
    tally, cell, caught = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)

    with open("date-phrase-results.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["phrase", "today", "today_weekday", "parser", "answer", "days_ahead", "matched_text", "verdict", "fair_dates"])
        for i, (phrase, d) in enumerate(grid):
            for name, rows in results.items():
                value, text = rows[i]
                verdict = judge(phrase, value, d)
                tally[name][verdict] += 1
                cell[phrase, name][verdict] += 1
                if verdict != "not scored" and value:
                    bad = verdict in ("wrong date", "time lost")
                    past = value.date() < d and not looks_back(phrase)
                    skipped = text is not None and bool(skipped_words(phrase, text))
                    caught[name][bad, past, skipped] += 1
                fair = "" if phrase in VAGUE else " or ".join(map(str, sorted(PHRASES[phrase][0](d))))
                out.writerow([phrase, d, DAYS[d.weekday()], name, value or "", (value.date() - d).days if value else "", text or "", verdict, fair])

    print(f"\nWeek of {monday}: {len(PHRASES)} scored phrases x 7 days = {7 * len(PHRASES)} questions per parser\n")
    kinds = ["right", "fair guess", "wrong date", "time lost", "no answer"]
    print(f"{'':25}" + "".join(f"{k:>12}" for k in kinds))
    for name, c in tally.items(): print(f"{name:25}" + "".join(f"{c[k]:12}" for k in kinds))

    print("\nHow many of the 7 days went wrong. w = wrong date, t = time lost, - = no answer, . = fine\n")
    print(f"{'':31}" + "".join(f"{n.replace('-node', '').replace('forwardDate', 'fwd').replace('future', 'fut')[:13]:>14}" for n in results))
    for phrase in PHRASES:
        row = [cell[phrase, n] for n in results]
        text = [f"{c['wrong date']}w" if c["wrong date"] else f"{c['time lost']}t" if c["time lost"] else "-" if c["no answer"] == 7 else "." for c in row]
        print(f"{phrase:31}" + "".join(f"{t:>14}" for t in text))

    print("\nBad answers that two cheap checks would stop\n")
    print(f"{'':25}{'bad':>8}{'in the past':>13}{'skipped words':>15}{'either':>8}{'good ones stopped':>19}")
    for name, c in caught.items():
        count = lambda f: sum(n for k, n in c.items() if f(*k))
        reads = name.split()[0] not in ("dateparser", "sugar")      # these two don't report matched text here
        print(f"{name:25}{count(lambda b, p, s: b):8}{count(lambda b, p, s: b and p):13}"
              f"{count(lambda b, p, s: b and s) if reads else 'n/a':>15}{count(lambda b, p, s: b and (p or s)):8}{count(lambda b, p, s: not b and (p or s)):19}")

    pairs = [(d, w) for d in week for w in range(7)]
    nexts = ask_all([(f"next {DAYS[w]}", datetime.combine(d, CLOCK)) for d, w in pairs])
    print(f'\n"next Friday", days ahead\n\n{"today is":25}' + "".join(f"{DAYS[d.weekday()][:3]:>5}" for d in week))
    for name, rows in nexts.items():
        print(f"{name:25}" + "".join(f"{(rows[i][0].date() - d).days if rows[i][0] else '-':>5}" for i, (d, w) in enumerate(pairs) if w == FRI))
    same = sum(len({rows[i][0] and rows[i][0].date() for rows in nexts.values()}) == 1 for i in range(49))
    print(f"\n'next <weekday>': all parsers agree on {same} of 49 pairs of today and weekday")

    with open("date-read-back-list.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["phrase", "why", "two_dates_when_today_is", "example_today", "example_dates", "parsers_wrong_with_future_setting"])
        for phrase in [*PHRASES, *VAGUE]:
            wrong = [n for n in results if n not in ("chrono-node", "dateparser", "sugar") and (cell[phrase, n]["wrong date"] or cell[phrase, n]["time lost"])]
            why, when, example, dates = [], [], "", ""
            if phrase in VAGUE: why.append("no single day was said")
            else:
                fair, clock = PHRASES[phrase]
                split = [d for d in week if len(fair(d)) > 1 and not looks_back(phrase)]
                if split:
                    why.append("more than one fair date")
                    when, example = [DAYS[d.weekday()][:3] for d in split], split[0]
                    dates = " or ".join(map(str, sorted(fair(split[0]))))
                if clock and clock(time(3)) and clock(time(15)) or phrase in ("tomorrow at half past 2", "quarter to five tomorrow"): why.append("am or pm was not said")
                if wrong: why.append("parsers get it wrong")
            if why: out.writerow([phrase, "; ".join(why), " ".join(when), example, dates, " ".join(n.split()[0] for n in wrong)])

if __name__ == "__main__":
    main()

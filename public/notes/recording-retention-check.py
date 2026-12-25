#!/usr/bin/env python3
"""Which recordings are past their delete date, and which are too young to delete?

It only reads and prints. It has no code that deletes, moves or changes a file.

  python3 recording-retention-check.py RULES.csv RECORDINGS.csv
  python3 recording-retention-check.py RULES.csv FOLDER
  python3 recording-retention-check.py RULES.csv FOLDER --mtime     use the file time if the name has no date
  python3 recording-retention-check.py RULES.csv RECORDINGS.csv --csv    one line per recording, for a spreadsheet
  add --today 2026-12-25 to check for another day, --show 50 to list more per group

RULES.csv       type,keep_at_least,keep_no_longer,clock,source
                Periods look like 30 days, 6 months, 5 years. Leave one blank if there isn't one.
                clock = the date column that starts the period (blank means date).
                Several lines for one type are fine: the longest minimum and the shortest maximum win.
RECORDINGS.csv  id,type,date  plus any other clock columns, plus an optional hold column (yes = legal hold)
FOLDER          the first folder level is the type: FOLDER/support_call/2026-10-01_ab12.wav
                The date comes from the file name, as 2026-10-01 or 20261001. Hidden files are skipped.

Dates must be year first. 03/04/2026 is refused, because it means two different days.
Exit code: 0 nothing to look at, 1 something is past its date, in conflict or unreadable, 2 bad input.
The periods are yours. This script doesn't know the law.
"""
import argparse, calendar, csv, datetime as dt, os, re, sys

LINE, SPAN, ROWS, RULES = 20_000, 200, 2_000_000, 1_000        # hard caps, so a broken file can't eat your memory
PERIOD = re.compile(r"(\d{1,5}) ?(day|week|month|year)s?")
ISO = re.compile(r"(\d{4})-(\d\d)-(\d\d)(?:[T ].{0,40})?")
IN_NAME = re.compile(r"(?<!\d)((?:19|20)\d\d)([-_]?)(\d\d)\2(\d\d)(?=\D|$|\d{6}(?!\d))")
ORDER = ["PAST", "CONFLICT", "UNKNOWN", "HOLD", "TOO YOUNG", "OK"]
TITLE = {"PAST": "Past its date, should be gone", "CONFLICT": "Rules disagree, a person has to decide",
         "UNKNOWN": "Can't tell", "HOLD": "On legal hold, keep", "TOO YOUNG": "Too young to delete",
         "OK": "May be deleted, or kept a while longer"}


def stop(message):
    print("STOPPED:", message, file=sys.stderr)
    sys.exit(2)


def lines(handle, name, done):
    for number in range(1, ROWS + 2):
        line = handle.readline(LINE + 1)
        if not line:
            return
        if len(line) > LINE:
            stop(f"{name} line {number} is longer than {LINE} characters")
        if number - done[0] > SPAN:
            stop(f"{name}: the row after line {done[0]} runs over {SPAN} lines, look for a stray quote mark")
        yield line
    stop(f"{name} has more than {ROWS:,} lines, split it")


def table(path, need):
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            done = [0]                                  # last line of the last finished row
            rows = csv.reader(lines(handle, path, done), strict=True)
            head = [h.strip().lower() for h in next(rows, [])]
            done[0] = rows.line_num
            missing = [c for c in need if c not in head]
            if missing:
                stop(f"{path} has no column called {', '.join(missing)}")
            if len(set(head)) < len(head):
                stop(f"{path} has two columns with the same name")
            for row in rows:
                done[0] = rows.line_num
                if any(cell.strip() for cell in row):
                    if len(row) != len(head):
                        stop(f"{path} line {rows.line_num} has {len(row)} cells, the header has {len(head)}")
                    yield dict(zip(head, (cell.strip() for cell in row)))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        stop(f"can't read {path}: {error}")


def period(text):
    found = PERIOD.fullmatch(text.lower())
    if not found:
        stop(f"can't read the period {text[:40]!r}, write it like 30 days, 6 months or 5 years")
    return int(found[1]), found[2]


def end(start, span, minimum):
    """Last day of the period. 29 February plus a year: a minimum rounds up, a maximum rounds down."""
    n, unit = span
    if unit in ("day", "week"):
        return start + dt.timedelta(days=n * (7 if unit == "week" else 1))
    months = start.year * 12 + start.month - 1 + n * (12 if unit == "year" else 1)
    year, month = months // 12, months % 12 + 1
    last = calendar.monthrange(year, month)[1]
    if start.day <= last:
        return dt.date(year, month, start.day)
    return dt.date(year, month, last) + dt.timedelta(days=1 if minimum else 0)


def load_rules(path):
    rules = {}
    for count, row in enumerate(table(path, ["type", "keep_at_least", "keep_no_longer"]), 1):
        if count > RULES:
            stop(f"more than {RULES} rules")
        low, high = row["keep_at_least"], row["keep_no_longer"]
        if not row["type"] or not (low or high):
            stop(f"{path}: every rule needs a type and at least one period")
        rules.setdefault(row["type"].lower(), []).append(
            (period(low) if low else None, period(high) if high else None,
             (row.get("clock") or "date").lower(), (row.get("source") or "no source given")[:80]))
    return rules or stop(f"{path} has no rules")


def read_date(text):
    found = ISO.fullmatch(text)
    try:
        return dt.date(*map(int, found.groups())) if found else None
    except ValueError:
        return None


def folder(root, use_mtime):
    seen = 0
    for here, folders, files in os.walk(root, onerror=lambda e: stop(f"can't open {e.filename}")):
        folders.sort()
        for name in folders:
            if os.path.islink(os.path.join(here, name)):
                link = os.path.relpath(os.path.join(here, name), root)
                yield {"id": link, "type": "linked folder, not opened", "date": ""}
        for name in sorted(files):
            if name.startswith("."):
                continue
            seen += 1
            if seen > ROWS:
                stop(f"more than {ROWS:,} files, check one folder at a time")
            path = os.path.join(here, name)
            parts = os.path.relpath(path, root).split(os.sep)
            dates = {f"{y}-{m}-{d}" for y, _, m, d in IN_NAME.findall(name)}
            date = dates.pop() if len(dates) == 1 else ""
            if not date and not dates and use_mtime:
                date = dt.date.fromtimestamp(os.lstat(path).st_mtime).isoformat()
            yield {"id": os.path.join(*parts), "type": parts[0] if len(parts) > 1 else "", "date": date}


def judge(row, rules, today):
    """Returns (status, why)."""
    mine = rules.get(row["type"].lower())
    if row.get("hold", "").lower() not in ("", "no", "n", "false", "0"):
        return "HOLD", "the hold column says " + row["hold"][:30]
    if not mine:
        return "UNKNOWN", f"no rule for type {row['type'][:40]!r}"
    lows, highs = [], []
    for low, high, clock, source in mine:
        start = read_date(row.get(clock, ""))
        if not start or start > today:
            return "UNKNOWN", f"{clock} is {'in the future' if start else 'missing or not year-month-day'}"
        try:
            if low:
                lows.append((end(start, low, True), source))
            if high:
                highs.append((end(start, high, False), source, high[0] == 0))
        except (ValueError, OverflowError):
            return "UNKNOWN", "the period runs past the calendar"
    low, high = max(lows, default=None), min(highs, key=lambda h: (h[0], not h[2]), default=None)
    young = low and today <= low[0]
    past = high and (today > high[0] or high[2])
    if young and high and (past or high[0] < low[0]):
        return "CONFLICT", f"keep until {low[0]} ({low[1]}), delete by {high[0]} ({high[1]})"
    if young:
        return "TOO YOUNG", f"keep until {low[0]} ({low[1]})"
    if past:
        return "PAST", f"delete by {high[0]} ({high[1]})"
    return "OK", f"delete by {high[0]} ({high[1]})" if high else "minimum is over, no delete date set"


def clean(text):
    """A file name can hold line breaks and other odd characters. Don't let them fake a line of the report."""
    return "".join(c if c.isprintable() else "?" for c in str(text))[:200]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rules")
    ap.add_argument("recordings")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--show", type=int, default=20)
    ap.add_argument("--mtime", action="store_true")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")
    today = read_date(a.today) or stop("--today has to look like 2026-12-25")
    rules = load_rules(a.rules)
    rows = folder(a.recordings, a.mtime) if os.path.isdir(a.recordings) else table(a.recordings, ["id", "type", "date"])
    counts, listed = dict.fromkeys(ORDER, 0), {s: [] for s in ORDER}
    out = csv.writer(sys.stdout) if a.csv else None
    if out:
        out.writerow(["status", "id", "type", "why"])
    for row in rows:
        status, why = judge(row, rules, today)
        counts[status] += 1
        if out:
            out.writerow([status, clean(row["id"]), clean(row["type"]), clean(why)])
        elif len(listed[status]) < a.show:
            listed[status].append(f"  {clean(row['id'])}  [{clean(row['type'])}]  {clean(why)}")
    if not out:
        print(f"Checked for {today}. Report only, nothing was deleted.")
        for status in ORDER:
            if counts[status]:
                print(f"\n{status}: {TITLE[status]} ({counts[status]})", *listed[status], sep="\n")
                if counts[status] > len(listed[status]):
                    print(f"  ... and {counts[status] - len(listed[status])} more")
        endless = [t for t, r in rules.items() if not any(high for _, high, _, _ in r)]
        if endless:
            print("\nNo delete date in your rules for:", ", ".join(endless))
    sys.exit(1 if counts["PAST"] or counts["CONFLICT"] or counts["UNKNOWN"] else 0)


if __name__ == "__main__":
    main()

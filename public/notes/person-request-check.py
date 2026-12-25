#!/usr/bin/env python3
"""person-request-check.py

Reads bot transcripts and measures what happened after a customer asked for a
person: did one arrive, how long did it take, how often did they have to ask.

Run:   python3 person-request-check.py transcripts.jsonl
       python3 person-request-check.py transcripts.jsonl --open 08:00-18:00 --days 1-5

One JSON object per line, in time order inside each call:
  call    id of the conversation
  at      time with an offset, like 2027-01-04T10:00:00-08:00
  who     customer, bot, person or system
  text    what was said
  channel optional, "phone" or "chat" (the Brazil numbers are for phone only)
  asks_person  on a customer line: true if it asks for a person, false if not
  event   on a system line: transfer_started, appointment (with "for"), ended

You label the requests, because a script that guesses can miss one and hide a
failure. Unlabelled lines that look like a request are printed as warnings.
--guess counts those too, for logs nobody has labelled yet.

The clock starts at the FIRST request and stops at the first line a person says.
"Connecting you now" does not stop it. Someone who never got a person stays in
the numbers. This is a measurement. It can't tell you whether you obey a law.

Exit code: 0 every request in opening hours got a person or an appointment,
1 at least one didn't, 2 bad input or nothing to measure.
Standard library only, Python 3.8+.
"""
import argparse
import json
import math
import re
import sys
from datetime import date, datetime, timedelta

MAX_LINES, MAX_CHARS, MAX_TOTAL = 200_000, 20_000, 100_000_000
KEYS = {"call", "at", "who", "text", "channel", "asks_person", "event", "for"}
WHO = {"customer", "bot", "person", "system"}
EVENTS = {"transfer_started", "appointment", "ended"}
HINT = re.compile(
    r"\b(agent|human|person|someone|somebody|anyone|anybody|operator|representative|"
    r"rep|supervisor|manager|real people|agente|persona|humano|humana|operador|"
    r"operadora|alguien|atendente|pessoa|algu[eé]m)\b", re.I)


class BadInput(Exception):
    pass


def clean(value, most=60):
    return "".join(c if c.isprintable() else "?" for c in str(value)[:most])


def when(value, n):
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise BadInput(f"line {n}: can't read the time {clean(value)!r}")
    if t.tzinfo is None:
        raise BadInput(f"line {n}: time {clean(value)!r} has no offset like -08:00")
    if not 2000 <= t.year <= 2100:
        raise BadInput(f"line {n}: year {t.year} looks wrong")
    return t


def load(path):
    calls, odd_keys = {}, set()
    with open(path, encoding="utf-8-sig") as f:
        n = total = 0
        while True:
            line = f.readline(MAX_CHARS + 1)
            if not line:
                break
            n += 1
            if n > MAX_LINES:
                raise BadInput(f"more than {MAX_LINES} lines, split the file")
            if len(line) > MAX_CHARS:
                raise BadInput(f"line {n} is longer than {MAX_CHARS} characters")
            total += len(line)
            if total > MAX_TOTAL:
                raise BadInput(f"more than {MAX_TOTAL} characters, split the file")
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                raise BadInput(f"line {n} is not valid JSON")
            if not isinstance(row, dict) or not row.get("call") or "at" not in row:
                raise BadInput(f"line {n} needs call, at and who")
            for key in ("who", "text", "event", "channel"):
                if not isinstance(row.get(key, ""), str):
                    raise BadInput(f"line {n}: {key} must be text")
            if row.get("who") not in WHO:
                raise BadInput(f"line {n}: who must be one of {sorted(WHO)}")
            if row["who"] == "system" and row.get("event") not in EVENTS:
                raise BadInput(f"line {n}: event must be one of {sorted(EVENTS)}")
            if row.get("asks_person") not in (True, False, None):
                raise BadInput(f"line {n}: asks_person must be true or false")
            if row.get("asks_person") and row["who"] != "customer":
                raise BadInput(f"line {n}: asks_person only goes on customer lines")
            if len(odd_keys) < 10:
                odd_keys |= {clean(k) for k in set(row) - KEYS}
            row["at"] = when(row["at"], n)
            if row.get("event") == "appointment":
                row["for"] = when(row.get("for"), n)
            rows = calls.setdefault(str(row["call"]), [])
            if rows and row["at"] < rows[-1]["at"]:
                raise BadInput(f"line {n}: goes back in time inside {clean(row['call'])!r}")
            rows.append({k: row[k] for k in KEYS - {"call"} if k in row})
    return calls, odd_keys


def next_business_day(day, holidays):
    day += timedelta(days=1)
    while day.isoweekday() > 5 or day in holidays:
        day += timedelta(days=1)
    return day


def measure(rows, guess, holidays):
    """What happened in one conversation after the first request for a person."""
    def asks(r):
        if r["who"] != "customer":
            return False
        if r.get("asks_person") is None:
            return guess and bool(HINT.search(r.get("text") or ""))
        return r["asks_person"]

    first = next((i for i, r in enumerate(rows) if asks(r)), None)
    if first is None:
        return None
    start, after = rows[first]["at"], rows[first:]
    out = {"start": start, "asks": 0, "bot_lines": 0, "wait": math.inf,
           "result": "NOBODY", "in_time": False,
           "channel": next((r["channel"] for r in rows if r.get("channel")), None)}
    if any(r["who"] == "person" for r in rows[:first]):
        out["result"] = "already with a person"
        return out
    for r in after:
        if r["who"] == "person" and (r.get("text") or "").strip():
            out["wait"] = (r["at"] - start).total_seconds()
            out["result"] = "person"
            out["in_time"] = out["wait"] <= 15 * 60
            break
        out["asks"] += asks(r)
        out["bot_lines"] += r["who"] == "bot"
        if r.get("event") == "appointment":
            slot = r["for"].astimezone(start.tzinfo)
            ok = start < slot and slot.date() <= next_business_day(start.date(), holidays)
            out["result"] = "appointment" if ok else "appointment, too late"
            out["in_time"] = ok
    return out


def is_open(t, hours, days):
    if hours is None:
        return True
    return days[0] <= t.isoweekday() <= days[1] and hours[0] <= t.strftime("%H:%M") < hours[1]


def pct(part, whole):
    return f"{part} of {whole} ({100 * part / whole:.0f}%)"


def number_checks(done):
    waits = sorted(d["wait"] for d in done)
    n = len(waits)
    print(f"\nNumbers from the laws, over {n} requests in opening hours")
    ok = sum(d["in_time"] for d in done)
    print(f"  California: person in 15 min, or appointment by next business day: {pct(ok, n)}")
    fast = sum(w < 180 for w in waits)
    kept = waits[:-(-95 * n // 100)]
    mean = sum(kept) / len(kept)
    print(f"  Spain, reading A: at least 95% wait under 3 min: {pct(fast, n)}"
          f" -> {'yes' if 100 * fast >= 95 * n else 'no'}")
    shown = "someone in it never got a person" if math.isinf(mean) else f"{mean:.0f} s"
    print(f"  Spain, reading B: average of the fastest 95% is under 3 min: {shown}"
          f" -> {'yes' if mean < 180 else 'no'}")
    phone = [d["wait"] for d in done if d["channel"] == "phone"]
    if phone:
        quick, slow = sum(w <= 20 for w in phone), sum(w > 300 for w in phone)
        good = 100 * quick >= 80 * len(phone) and not slow
        print(f"  Brazil, phone: 80% in 20 s, everyone in 300 s: {pct(quick, len(phone))}"
              f" in 20 s, {slow} over 300 s or never -> {'yes' if good else 'no'}")
    else:
        print("  Brazil, phone: no lines marked channel phone")


def main():
    p = argparse.ArgumentParser(description="What happened after a customer asked for a person?")
    p.add_argument("file")
    p.add_argument("--open", help="opening hours in the transcript's own offset, like 08:00-18:00")
    p.add_argument("--days", default="1-7", help="open days, 1 is Monday, like 1-5")
    p.add_argument("--holiday", action="append", default=[], help="YYYY-MM-DD, repeatable")
    p.add_argument("--guess", action="store_true", help="count unlabelled lines that look like a request")
    a = p.parse_args()
    try:
        hours = None
        if a.open:
            if not re.fullmatch(r"[0-2]\d:[0-5]\d-[0-2]\d:[0-5]\d", a.open):
                raise BadInput("--open must look like 08:00-18:00")
            hours = a.open.split("-")
            if hours[0] >= hours[1]:
                raise BadInput("--open must start before it ends")
        if not re.fullmatch(r"[1-7]-[1-7]", a.days):
            raise BadInput("--days must look like 1-5")
        days = [int(d) for d in a.days.split("-")]
        try:
            holidays = {date.fromisoformat(h) for h in a.holiday}
        except ValueError:
            raise BadInput("--holiday must look like 2027-01-18")
        calls, odd_keys = load(a.file)
    except (BadInput, OSError, UnicodeDecodeError) as e:
        print(f"ERROR: {e}")
        return 2

    done, silent, closed_nobody = [], [], 0
    print(f"{'conversation':<22}{'asked at':<11}{'asks':>4}{'bot lines':>11}{'wait':>9}  result")
    for name, rows in calls.items():
        name = clean(name)
        m = measure(rows, a.guess, holidays)
        if m is None:
            silent.append(name)
            continue
        opened = is_open(m["start"], hours, days)
        wait = "-" if math.isinf(m["wait"]) else f"{m['wait']:.0f} s"
        note = "" if opened else "  [outside opening hours]"
        print(f"{name[:21]:<22}{m['start'].strftime('%a %H:%M'):<11}{m['asks']:>4}"
              f"{m['bot_lines']:>11}{wait:>9}  {m['result']}{note}")
        if opened and m["result"] != "already with a person":
            done.append(m)
        elif not opened and m["result"] in ("NOBODY", "appointment, too late"):
            closed_nobody += 1
    if silent:
        print(f"\nNo request for a person in: {', '.join(silent[:20])}"
              + (f" and {len(silent) - 20} more" if len(silent) > 20 else ""))
    if not a.guess:
        maybe = [(name, r["text"]) for name, rows in calls.items() for r in rows
                 if r["who"] == "customer" and r.get("asks_person") is None
                 and HINT.search(r.get("text") or "")]
        for name, text in maybe[:20]:
            print(f"WARNING: unlabelled, maybe a request, {clean(name)}: {text[:80]!r}")
        if len(maybe) > 20:
            print(f"WARNING: {len(maybe) - 20} more like that")
    if odd_keys:
        print(f"WARNING: ignored keys I don't know: {', '.join(sorted(odd_keys)[:10])}")
    if not done:
        print("\nNothing to measure: no request for a person in opening hours")
        return 2
    number_checks(done)
    failed = sum(d["result"] not in ("person", "appointment") for d in done)
    print(f"\nEnded with no person and no appointment in time: {failed}")
    if closed_nobody:
        print(f"Same thing outside opening hours, not in the numbers above: {closed_nobody}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

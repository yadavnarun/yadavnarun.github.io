#!/usr/bin/env python3
"""Does your date parser swap day and month? Feeds it every day of a year and counts.

    python3 day_month_test.py --demo                        four small parsers, to see the output
    python3 day_month_test.py my_dates.py:parse             your own Python function
    python3 day_month_test.py --cmd "node my-dates.mjs"     anything else

A Python function gets one string and returns a date, a datetime or "YYYY-MM-DD".
None, an empty string or an exception counts as a rejection.
A command gets one date per line on stdin and prints one line for each: YYYY-MM-DD, or an
empty line for a rejection. It is started without a shell.

    --month-first     your customers write 04/03/2027 for 3 April
    --year 2028       another year
    --formats a,b     only these, for example "DD/MM/YYYY,YYYY-MM-DD"
    --timeout 60      seconds a command may take, per format
    --json            print the counts as JSON

Exit code: 0 = nothing silently wrong, 1 = something was, 2 = the test itself could not run.
Your parser runs for real, so give it the parsing function, not the one that books.
Python 3.9+, standard library only. MIT licence.
"""
import argparse
import importlib.util
import json
import os
import shlex
import subprocess
import sys
import threading
from datetime import date, datetime, timedelta

FORMATS = ["DD/MM/YYYY", "D/M/YYYY", "DD-MM-YYYY", "DD.MM.YYYY", "DD/MM/YY", "YYYY-MM-DD"]
MAX_OUTPUT = 1_000_000      # bytes a command may print per format. A good answer is about 4,000


def write(day, fmt):
    """The date as a customer types it."""
    return (fmt.replace("YYYY", f"{day.year:04}").replace("YY", f"{day.year % 100:02}")
            .replace("DD", f"{day.day:02}").replace("MM", f"{day.month:02}")
            .replace("D", str(day.day)).replace("M", str(day.month)))


def as_date(answer):
    """What the parser returned, as a date. None means it refused."""
    if answer is None or answer == "":
        return None
    if isinstance(answer, datetime):
        return answer.date()
    if isinstance(answer, date):
        return answer
    if isinstance(answer, str):
        return datetime.strptime(answer.strip()[:10], "%Y-%m-%d").date()
    raise TypeError(f"the parser returned {type(answer).__name__}, I need a date or YYYY-MM-DD")


def swap(day):
    """The same numbers with day and month exchanged, or None if there is no such date."""
    return date(day.year, day.day, day.month) if day.day <= 12 else None


def score(days, answers):
    out = {"right": 0, "wrong": 0, "swapped": 0, "rejected": 0, "example": ""}
    for day, got in zip(days, answers):
        if got is None:
            out["rejected"] += 1
        elif got == day:
            out["right"] += 1
        else:
            out["wrong"] += 1
            out["swapped"] += got == swap(day)
            if not out["example"] or (day.day, day.month) == (3, 4):
                out["example"] = f"{day:%d %b} became {got:%d %b %Y}"
    return out


def run_function(parse, texts):
    answers = []
    for text in texts:
        try:
            answer = parse(text)
        except Exception:                       # a refusal, however the parser says it
            answer = None
        answers.append(as_date(answer))         # outside the try: a strange type is your bug
    return answers


def run_command(command, texts, timeout):
    child = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    got = []                                    # read in a thread, so the timeout and the cap both hold
    reader = threading.Thread(target=lambda: got.append(child.stdout.read(MAX_OUTPUT + 1)), daemon=True)
    reader.start()
    try:
        try:
            child.stdin.write(("\n".join(texts) + "\n").encode())
            child.stdin.close()
        except OSError:                         # it stopped reading. The line count below tells
            pass
        reader.join(timeout)
        if not got:
            raise TimeoutError(f"no complete answer after {timeout:g} seconds")
        if len(got[0]) > MAX_OUTPUT:
            raise RuntimeError(f"it printed more than {MAX_OUTPUT:,} bytes for {len(texts)} dates")
        code = child.wait(timeout)
    finally:
        child.kill()
    lines = got[0].decode().replace("\r\n", "\n").split("\n")[:-1]
    if code or len(lines) != len(texts):
        raise RuntimeError(f"exit code {code}, {len(lines)} lines for {len(texts)} dates")
    return [as_date(line.strip()) for line in lines]


def load(target):
    path, _, name = target.rpartition(":")
    if not path:
        raise ValueError("write it as file.py:function")
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec = importlib.util.spec_from_file_location("parser_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


def month_first(text):
    return datetime.strptime(text, "%m/%d/%Y")


def day_first(text):
    return datetime.strptime(text, "%d/%m/%Y")


def helpful(text):
    """What many defaults do: month first, and if that is impossible, day first."""
    try:
        return month_first(text)
    except ValueError:
        return day_first(text)


def iso_only(text):
    return datetime.strptime(text, "%Y-%m-%d")


def report(name, answer, args):
    first, after = date(args.year, 1, 1), date(args.year + 1, 1, 1)
    days = [first + timedelta(n) for n in range((after - first).days)]
    results = {}
    for fmt in args.formats:
        real = fmt.replace("DD/MM", "MM/DD").replace("D/M", "M/D").replace("DD-MM", "MM-DD") \
                  .replace("DD.MM", "MM.DD") if args.month_first and fmt[0] == "D" else fmt
        results[real] = score(days, answer([write(day, real) for day in days]))
    if args.json:
        print(json.dumps({"parser": name, "year": args.year, "formats": results}))
    else:
        print(f"{name}, {len(days)} days of {args.year}")
        print(f"  {'written as':<11} {'right':>6} {'wrong':>6} {'rejected':>9}")
        for fmt, r in results.items():
            other = r["wrong"] - r["swapped"]
            note = f"  {r['example']}" if r["wrong"] else ""
            note += f"  ({other} not a day/month swap)" if other else ""
            print(f"  {fmt:<11} {r['right']:>6} {r['wrong']:>6} {r['rejected']:>9}{note}")
    return any(r["wrong"] for r in results.values())


def main():
    p = argparse.ArgumentParser(description="Count day and month swaps in a date parser.")
    p.add_argument("target", nargs="?", help="file.py:function")
    p.add_argument("--cmd")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--month-first", action="store_true")
    p.add_argument("--year", type=int, default=2027)
    p.add_argument("--formats", default=",".join(FORMATS))
    p.add_argument("--timeout", type=float, default=60)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    args.formats = args.formats.split(",")
    if set(args.formats) - set(FORMATS):
        p.error("formats I know: " + ", ".join(FORMATS))
    if not 1970 <= args.year <= 2068:
        p.error("pick a year from 1970 to 2068")
    if sum(map(bool, (args.target, args.cmd, args.demo))) != 1:
        p.error("give me one of: file.py:function, --cmd or --demo")
    try:
        if args.demo:
            args.formats = ["DD/MM/YYYY", "YYYY-MM-DD"]
            jobs = [(f.__name__, lambda texts, f=f: run_function(f, texts))
                    for f in (month_first, day_first, helpful, iso_only)]
        elif args.cmd:
            jobs = [(args.cmd, lambda texts: run_command(args.cmd, texts, args.timeout))]
        else:
            parse = load(args.target)
            jobs = [(args.target, lambda texts: run_function(parse, texts))]
        return int(any([report(name, answer, args) for name, answer in jobs]))
    except (Exception, SystemExit) as error:    # a parser that calls sys.exit() must not look like a pass
        print(f"could not test it: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

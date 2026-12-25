#!/usr/bin/env python3
"""Count how many of your customers share the same last four digits, birth date, postcode or name.

    python3 customer_id_clashes.py customers.csv --phone Mobile --dob "Date of birth" \\
        --postcode Postcode --name "First name" "Last name"

Use your own column titles. Leave out any field you don't have.

Runs on your computer and never connects to anything. It prints counts only: no
names, numbers, dates or postcodes, not even in an error message. It writes no files.
"Clash" means the value is on two or more rows, so the same person entered twice counts.
Python 3.9+, standard library only. MIT licence.
"""
import argparse
import csv
import re
import sys
import unicodedata
from array import array

MAX_ROWS, MAX_LINE = 2_000_000, 1_000_000
BLANK = {"", "na", "none", "null", "nil", "unknown", "nan", "notgiven", "notprovided", "tbc"}
KEYS = [  # what gets counted, in this order
    ("full phone number", ("phone",)), ("last four", ("last4",)), ("last six", ("last6",)),
    ("birth date", ("dob",)), ("postcode", ("postcode",)), ("name", ("name",)),
    ("name + birth date", ("name", "dob")), ("birth date + last four", ("dob", "last4")),
    ("name + last four", ("name", "last4")), ("postcode + last four", ("postcode", "last4")),
    ("birth date + postcode", ("dob", "postcode"))]


class Stop(Exception):
    """A message that is safe to print: it never contains anything from the file."""


def tidy(text, limit):
    """Full-width and other scripts' digits become 0-9. The limit keeps one huge cell from slowing things down."""
    text = unicodedata.normalize("NFKC", text[:limit]).strip().casefold()
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)


def plain(text):
    """Letters, accents and digits only, lower case. Keeps vowel signs in Hindi and similar scripts."""
    return "".join(c for c in tidy(text, 300) if unicodedata.category(c)[0] in "LMN")


def phone(text):
    """All the digits, or None if this isn't one complete phone number."""
    text = re.sub(r"\.0$", "", tidy(text, 100))                    # 447700900123.0 from a spreadsheet
    text = re.split(r"\s*(?:ext\.?|extension|x|#)\s*\d", text)[0]
    if re.search(r"\de\+?\d", text):                              # 4.477e+11, the end digits are gone
        return None
    numbers = [re.sub(r"\D", "", part) for part in re.split(r"[/,;|]", text)]
    if sum(len(n) >= 7 for n in numbers) > 1:                     # two numbers in one cell
        return None
    digits = "".join(numbers)
    return digits if 7 <= len(digits) <= 15 else None


def birth_date(text):
    """(style, parts). Day and month stay in the order written, so there's no guessing between 3/4 and 4/3."""
    text = re.split(r"(?<=\d)t(?=\d)|(?<=\d)\s+\d{1,2}:\d\d", tidy(text, 60))[0]   # drop a time of day
    parts = re.findall(r"\d+|[^\W\d_]+", text)
    if re.fullmatch(r"\d{8}|\d{5}", text):                       # 19800201, or a spreadsheet's day number
        return f"{len(text)} digits", (text,)
    if len(parts) != 3 or not all(len(p) <= 9 for p in parts):
        return None
    style = "-".join("word" if not p.isdigit() else "year" if len(p) == 4 else "n" for p in parts)
    if sum(p.isdigit() for p in parts) < 2 or all(set(p) == {"0"} for p in parts if p.isdigit()):
        return None
    return style, tuple(p.lstrip("0") if p.isdigit() else p[:3] for p in parts)


def capped_lines(f):
    """Stop on one endless line instead of filling the memory."""
    while True:
        line = f.readline(MAX_LINE)
        if not line:
            return
        if len(line) == MAX_LINE:
            raise Stop("One line is over a million characters. Is this really a CSV?")
        yield line


def count(prints):
    """(filled rows, rows whose value is on 2+ rows, biggest group)."""
    clashing = biggest = run = 0
    last = None
    for h in sorted(prints):
        run = run + 1 if h == last else 1
        last = h
        clashing += 2 if run == 2 else 1 if run > 2 else 0
        biggest = max(biggest, run)
    return len(prints), clashing, biggest


def analyse(path, columns, delimiter=None):
    """columns: {"phone": [title], "dob": [title], "postcode": [title], "name": [title, ...]}"""
    with open(path, "rb") as f:
        utf16 = f.read(2) in (b"\xff\xfe", b"\xfe\xff")
    with open(path, encoding="utf-16" if utf16 else "utf-8-sig", errors="surrogateescape", newline="") as f:
        lines = capped_lines(f)
        first = next(lines, "")
        delimiter = delimiter or max(",;\t|", key=first.count)
        titles = [plain(t) for t in next(csv.reader([first], delimiter=delimiter), [])]
        where = {}
        for field, wanted in columns.items():
            for title in wanted:
                hits = [i for i, t in enumerate(titles) if t == plain(title)]
                if len(hits) != 1:
                    raise Stop(f"{'More than one' if hits else 'No'} column called {title!r}. "
                               "Check the first line of your file.")
                where.setdefault(field, []).append(hits[0])
        keys = [(name, parts) for name, parts in KEYS
                if all({"last4": "phone", "last6": "phone"}.get(p, p) in where for p in parts)]
        prints = {name: array("q") for name, _ in keys}
        rows, blank, unread, styles = 0, dict.fromkeys(where, 0), dict.fromkeys(where, 0), {}
        for row in csv.reader(lines, delimiter=delimiter):
            if not any(cell.strip() for cell in row):
                continue
            rows += 1
            if rows > MAX_ROWS:
                raise Stop(f"More than {MAX_ROWS:,} rows. Split the file, or raise MAX_ROWS.")
            v = {}
            for field, places in where.items():
                cells = [row[i] if i < len(row) else "" for i in places]
                if all(plain(c) in BLANK for c in cells):
                    blank[field] += 1
                elif field == "phone":
                    digits = phone(cells[0])
                    if digits:   # last ten digits, so 07700 900123 and +44 7700 900123 are one number
                        v.update(phone=digits[-10:], last4=digits[-4:], last6=digits[-6:])
                    else:
                        unread[field] += 1
                elif field == "dob":
                    found = birth_date(cells[0])
                    if found:
                        styles[found[0]] = styles.get(found[0], 0) + 1
                        v["dob"] = found
                    else:
                        unread[field] += 1
                else:
                    v[field] = " ".join(plain(c) for c in cells)
            for name, parts in keys:
                if all(p in v for p in parts):   # keeps a 64-bit fingerprint, never the value
                    prints[name].append(hash(tuple(v[p] for p in parts)))
    return {"rows": rows, "blank": blank, "unread": unread, "date_styles": len(styles),
            "keys": {name: count(prints[name]) for name, _ in keys}}


def expected(n, values):
    """Share of rows that would clash if every ending were equally likely."""
    return 1 - (1 - 1 / values) ** (n - 1) if n else 0


def report(result):
    out = [f"{result['rows']:,} customer rows"]
    for field in result["blank"]:
        out.append(f"{field}: {result['blank'][field]:,} blank, {result['unread'][field]:,} not readable")
    out.append(f"\n{'':26}{'rows with it':>13}{'clash':>10}{'':>8}{'biggest group':>15}{'if even':>10}")
    for name, (n, clashing, biggest) in result["keys"].items():
        even = {"last four": 10_000, "last six": 1_000_000}.get(name)
        out.append(f"{name:26}{n:>13,}{clashing:>10,}{clashing / n if n else 0:>8.1%}{biggest:>15,}"
                   + (f"{expected(n, even):>10.1%}" if even else ""))
    if result["date_styles"] > 1:
        out.append("\nBirth dates are written in more than one style, so their real clash count may be higher.")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Count clashing customer details. Prints counts, never values.")
    ap.add_argument("csv_file")
    for field in ("phone", "dob", "postcode"):
        ap.add_argument(f"--{field}", nargs=1, metavar="COLUMN")
    ap.add_argument("--name", nargs="+", metavar="COLUMN")
    ap.add_argument("--delimiter", help="only if the script guesses wrong")
    a = ap.parse_args(argv)
    columns = {f: getattr(a, f) for f in ("phone", "dob", "postcode", "name") if getattr(a, f)}
    try:
        if not columns:
            raise Stop("Give at least one of --phone, --dob, --postcode, --name.")
        print(report(analyse(a.csv_file, columns, a.delimiter)))
    except Stop as e:
        sys.exit(str(e))
    except Exception as e:   # the message could quote a row, so only the type is shown
        sys.exit(f"Couldn't read that file ({type(e).__name__}). Save it as a plain CSV and try again.")


if __name__ == "__main__":
    main()

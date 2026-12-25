#!/usr/bin/env python3
"""Find duplicate contacts in a CRM export, by rule. Reads one CSV, prints to the screen.
It never merges, never changes the file, and makes no network calls.

    python3 crm_duplicate_check.py contacts.csv --id "Record ID" --name "First name" "Last name" \
        --phone Phone Mobile --email Email --default-country GB

--country NAME       the column that holds each contact's country, if you have one
--default-country    used when a number has no country code and the row has no country
--show 20            how many groups to list per section (0 = counts only)

Numbers without a country code are read for: US, CA, GB, DE, FR, AU. The patterns check
length and first digit. They don't know which numbers are in use. A number from any other
country is only used if it starts with + or the prefix for dialling abroad (011 for US and CA,
0011 for AU, 00 for the rest), and then its digits are kept as typed.
Python 3.9 or newer, standard library only. No warranty: read the list before you merge anything.
"""
import argparse
import csv
import re
import sys
import unicodedata
from collections import defaultdict

MAX_ROWS = 300_000
MAX_LEN = 80          # a phone field longer than this is not one phone number

# country: (country code, trunk prefix, prefix for dialling abroad, pattern without the trunk prefix)
RULES = {
    "US": ("1", "1", "011", r"[2-9]\d\d[2-9]\d{6}"),
    "CA": ("1", "1", "011", r"[2-9]\d\d[2-9]\d{6}"),
    "GB": ("44", "0", "00", r"[1235789]\d{9}|1\d{8}|800\d{6}"),
    "DE": ("49", "0", "00", r"[1-9]\d{6,10}"),
    "FR": ("33", "0", "00", r"[1-9]\d{8}"),
    "AU": ("61", "0", "0011", r"[23478]\d{8}|1[38]00\d{6}|13\d{4}"),
}
BY_CODE = {rule[0]: rule for rule in RULES.values()}
COUNTRY_NAMES = {
    "usa": "US", "united states": "US", "united states of america": "US", "canada": "CA",
    "uk": "GB", "united kingdom": "GB", "great britain": "GB", "england": "GB", "scotland": "GB",
    "wales": "GB", "germany": "DE", "deutschland": "DE", "france": "FR", "australia": "AU",
}
WITHHELD = ("anonymous", "restricted", "unavailable", "unknown", "private", "blocked", "withheld")
KEYPAD = str.maketrans("abcdefghijklmnopqrstuvwxyz", "22233344455566677778889999")
WITHHELD_DIGITS = {word.translate(KEYPAD) for word in WITHHELD}     # 266696687 is ANONYMOUS
EXTENSION = re.compile(r"(?:(?<![a-z])(?:extension|extn|ext|x)\.?\s*[:=]?|#|,+|;\s*ext=)\s*(\d{1,6})\s*$", re.I)


def normalise(raw, country=None):
    """Return (number, extension, note). number is like +447700900123, or None if it can't be read."""
    text = unicodedata.normalize("NFKC", str(raw or "")[:MAX_LEN + 1])
    text = "".join(str(unicodedata.decimal(c, c)) for c in text if unicodedata.category(c) != "Cf").strip().lstrip("'").strip()
    if not text:
        return None, "", "blank"
    if len(text) > MAX_LEN:
        return None, "", "too long"
    if re.sub(r"\W", "", text) in WITHHELD_DIGITS or (
            any(w in text.lower() for w in WITHHELD) and not re.search(r"\d", text)):
        return None, "", "withheld"
    if re.fullmatch(r"\d(\.\d+)?e\+?\d+", text, re.I):
        return None, "", "damaged by a spreadsheet"
    text = re.sub(r"^tel:", "", text, flags=re.I)
    text = re.sub(r"^(\d{6,15})\.0$", r"\1", text)                 # 7700900123.0
    ext = EXTENSION.search(text)
    extension = ext[1] if ext else ""
    text = text[:ext.start()] if ext else text
    if sum(len(re.sub(r"\D", "", part)) >= 7 for part in re.split(r"[/;,|\n]| or ", text)) > 1:
        return None, extension, "more than one number"
    plus = re.match(r"[\s(]*\+", text)
    if re.search(r"[^\d\s().\-/\u2010-\u2015+]", text) or text.count("+") > bool(plus):
        return None, extension, "not a phone number"
    digits = re.sub(r"\D", "", text)
    code, trunk, abroad, pattern = RULES.get(country or "", ("", "", "00", ""))
    if not plus and digits.startswith(abroad):
        plus, digits = True, digits[len(abroad):]
    if plus:
        for known, rule in BY_CODE.items():
            if digits.startswith(known):
                rest = digits[len(known):]
                if rule[1] == "0" and rest.startswith("0"):         # +44 (0)7700 900123
                    rest = rest[1:]
                if re.fullmatch(rule[3], rest):
                    return f"+{known}{rest}", extension, "ok"
                return None, extension, "wrong length for its country"
        if 8 <= len(digits) <= 15:
            return f"+{digits}", extension, "ok, kept as typed"
        return None, extension, "wrong length"
    if not code:
        return None, extension, "no country code"
    readings = {digits}                                            # the 0 was lost
    if digits.startswith(trunk):
        readings.add(digits[len(trunk):])
    if digits.startswith(code):
        readings.add(digits[len(code):])
    readings = {r for r in readings if re.fullmatch(pattern, r)}
    if len(readings) == 1:
        return f"+{code}{readings.pop()}", extension, "ok"
    return None, extension, "two possible readings" if readings else "wrong length for its country"


def clean_name(text):
    """Same words in any order count as the same name. Placeholders count as no name."""
    text = unicodedata.normalize("NFD", (text or "")[:200].casefold())
    text = re.sub(r"[\u0300-\u036f]", "", text)
    words = [w for w in re.split(r"[\s.,;:_()+\-\d]+", unicodedata.normalize("NFC", text)) if w]
    empty = {"unknown", "caller", "contact", "anonymous", "no", "name", "n/a", "new", "lead", "customer"}
    return "" if set(words) <= empty else " ".join(sorted(words))


def read_contacts(path, args):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        first = f.readline(1_000_000)
        if len(first) == 1_000_000:
            sys.exit("The first line is a million characters long. That's not a contact export.")
        f.seek(0)
        reader = csv.DictReader(f, delimiter=max(",;\t", key=first.count))
        have = reader.fieldnames or []
        for column in [*args.phone, *args.name, args.email, args.id, args.country]:
            if column and column not in have:
                sys.exit(f"No column called {column!r}. This file has: {', '.join(map(str, have))}")
            if have.count(column) > 1:
                sys.exit(f"There are {have.count(column)} columns called {column!r}. Rename them first, or one gets ignored.")
        for n, row in enumerate(reader, 2):
            if n > MAX_ROWS + 1:
                sys.exit(f"Stopped at {MAX_ROWS:,} rows. Split the file by country or region.")
            place = (row.get(args.country) or "").strip() if args.country else ""
            place = COUNTRY_NAMES.get(place.lower(), place.upper()) or args.default_country
            yield {
                "id": (row.get(args.id) or "").strip() if args.id else f"row {n}",
                "name": clean_name(" ".join(row.get(c) or "" for c in args.name)),
                "email": (row.get(args.email) or "").strip().lower() if args.email else "",
                "raw": [row.get(c) or "" for c in args.phone],
                "phones": [normalise(row.get(c), place) for c in args.phone],
            }


def find_groups(contacts):
    """Return {rule: [(label, [contact, ...]), ...]}. A contact is in a group once."""
    index = {rule: defaultdict(dict) for rule in ("email", "exact", "last10", "normal")}
    for i, c in enumerate(contacts):
        if c["email"]:
            index["email"][c["email"]][i] = c
        for raw, (number, _, note) in zip(c["raw"], c["phones"]):
            digits = re.sub(r"\D", "", raw)
            if len(digits) >= 6 and note != "withheld":
                index["exact"][raw.strip()][i] = c
            if len(digits) >= 10 and note != "withheld":
                index["last10"][digits[-10:]][i] = c
            if number:
                index["normal"][number][i] = c
    groups = {r: [(k, list(v.values())) for k, v in d.items() if len(v) > 1] for r, d in index.items()}
    groups["same person"], groups["no name"], groups["shared"] = [], [], []
    for number, people in groups["normal"]:
        names = defaultdict(list)
        for c in people:
            names[c["name"]].append(c)
        real = [n for n in names if n]
        extensions = {e for c in people for num, e, _ in c["phones"] if num == number and e}
        if len(real) > 1 or len(extensions) > 1:
            groups["shared"].append((number, people))
        elif "" in names:
            groups["no name"].append((number, people))
        if len(extensions) < 2:
            groups["same person"] += [(number, names[n]) for n in real if len(names[n]) > 1]
    return groups


SECTIONS = (
    ("email", "same email"),
    ("exact", "same phone, exact text"),
    ("last10", "same last 10 digits"),
    ("normal", "same phone, normalised"),
    ("same person", "  same name too"),
    ("no name", "  a name is missing"),
    ("shared", "  shared number"),
)


def report(contacts, show):
    groups = find_groups(contacts)
    print(f"{len(contacts):,} contacts\n\n{'rule':<28}{'groups':>8}{'contacts':>10}")
    for rule, title in SECTIONS:
        ids = {id(c) for _, people in groups[rule] for c in people}
        print(f"{title:<28}{len(groups[rule]):>8,}{len(ids):>10,}")
    notes = defaultdict(int)
    for c in contacts:
        for _, _, note in c["phones"]:
            notes[note] += 1
    print("\nphone fields: " + ", ".join(f"{n:,} {note}" for note, n in sorted(notes.items(), key=lambda x: -x[1])))
    for rule, title in (("same person", "Same number and same name. Probably one person:"),
                        ("no name", "Same number, a name is missing. Check:"),
                        ("shared", "Shared number: different names or extensions. Check by hand, don't merge on the number:")):
        if show and groups[rule]:
            print(f"\n{title}")
            for number, people in groups[rule][:show]:
                print(f"  number ending {number[-3:]}: " + ", ".join(c["id"] for c in people[:10])
                      + (f" and {len(people) - 10} more" if len(people) > 10 else ""))
            if len(groups[rule]) > show:
                print(f"  ... {len(groups[rule]) - show:,} more groups. Raise --show to see them.")


def main():
    p = argparse.ArgumentParser(description="List duplicate contacts in a CSV, by rule. Reads only.")
    p.add_argument("file")
    p.add_argument("--phone", nargs="+", required=True)
    p.add_argument("--name", nargs="+", default=[])
    p.add_argument("--email")
    p.add_argument("--id")
    p.add_argument("--country")
    p.add_argument("--default-country", choices=sorted(RULES))
    p.add_argument("--show", type=int, default=20)
    args = p.parse_args()
    try:
        report(list(read_contacts(args.file, args)), max(args.show, 0))
    except (OSError, csv.Error) as e:
        sys.exit(f"Can't read {args.file}: {e}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""How often does a phone lookup miss the contact, or find the wrong one?
Needs crm_duplicate_check.py in the same folder:   python3 phone-match-test.py

All contacts are made up. The numbers come only from ranges set aside for film, TV and drama:
US 555-0100 to 0199 (NANPA), GB (Ofcom), DE (Bundesnetzagentur), FR (Arcep), AU (ACMA).
The one Italian example at the end is a dummy made of zeros.
200 contacts, 40 per country. Each one is stored once in each of 10 formats, so 2,000 lookups
by the caller's own number (+447700900123 style), plus 1,000 by callers who aren't in the list.
Python 3.9 or newer, standard library only.
"""
import importlib.util
import pathlib
import re
from collections import Counter, defaultdict

spec = importlib.util.spec_from_file_location("check", pathlib.Path(__file__).with_name("crm_duplicate_check.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

# (country, area code without the 0, rest of the number)
CONTACTS = (
    [("US", area, f"555{n:04d}") for area in ("212", "415") for n in range(100, 120)]
    + [("GB", area, f"496{n:04d}") for area in ("113", "161") for n in range(120, 130)]
    + [("GB", "7700", f"900{n:03d}") for n in range(120, 140)]
    + [("DE", "30", f"23125{n:03d}") for n in range(120, 140)]
    + [("DE", "171", f"39200{n:02d}") for n in range(20, 30)]
    + [("DE", "176", f"040690{n:02d}") for n in range(20, 30)]
    + [("FR", "1", f"9900{n:04d}") for n in range(1220, 1240)]
    + [("FR", "6", f"3998{n:04d}") for n in range(1220, 1240)]
    + [("AU", area, f"7010{n:04d}") for area in ("2", "3") for n in range(1220, 1240)]
)
# Not in the list. The first 10 of US, GB and AU share an ending with a contact in another area.
STRANGERS = (
    [("US", "312", f"555{n:04d}") for n in range(110, 130)]
    + [("GB", "121", f"496{n:04d}") for n in range(120, 140)]
    + [("DE", "40", f"66969{n:03d}") for n in range(120, 140)]
    + [("FR", "4", f"6571{n:04d}") for n in range(1220, 1240)]
    + [("AU", "7", f"7010{n:04d}") for n in range(1230, 1250)]
)
FORMATS = ("+ and digits", "+ with spaces", "00 prefix", "+ with (0)", "no +", "national digits",
           "national, punctuated", "leading 0 lost", "leading 0 lost, .0 added", "with extension")


def caller_id(c):
    return f"+{check.RULES[c[0]][0]}{c[1]}{c[2]}"


def store(c, style):
    country, area, rest = c
    code, _, abroad, _ = check.RULES[country]
    zero = "" if country == "US" else "0"
    a, b = rest[:3], rest[3:]
    return (
        f"+{code}{area}{rest}",
        f"+{code} {area} {a} {b}",
        f"{abroad} {code} {area} {a} {b}",
        f"+{code} ({zero}){area} {a} {b}" if zero else f"+{code} ({area}) {a}-{b}",
        f"{code}{area}{rest}",
        f"{zero}{area}{rest}",
        f"({zero}{area}) {a}-{b}",
        f"{area}{rest}" if zero else f"1-{area}-{a}-{b}",       # the US has no 0 to lose
        f"{area}{rest}.0",
        f"{zero}{area} {a} {b} ext. 204",
    )[style]


def last(n):
    return lambda text, country: re.sub(r"\D", "", text)[-n:]


RULES = {
    "Exact text": lambda text, country: text,
    "All digits": lambda text, country: re.sub(r"\D", "", text),
    "Last 10 digits": last(10),
    "Last 9 digits": last(9),
    "Last 8 digits": last(8),
    "Last 7 digits": last(7),
    "Normalised, everyone read as GB": lambda text, country: check.normalise(text, "GB")[0],
    "Normalised, each contact's own country": lambda text, country: check.normalise(text, country)[0],
}


def run():
    print(f"{'rule':<40}{'only them':>10}{'+ others':>10}{'nobody':>8}{'wrong one':>10}{'stranger hit':>14}")
    misses, by_country = {}, {}
    for name, key in RULES.items():
        out, by_style, by_place = Counter(), Counter(), Counter()
        for turn in range(10):
            index = defaultdict(set)
            for i, c in enumerate(CONTACTS):
                k = key(store(c, (i + turn) % 10), c[0])
                if k:
                    index[k].add(i)
            for i, c in enumerate(CONTACTS):
                hits = index.get(key(caller_id(c), None), set())
                result = ("nobody" if not hits else "wrong" if i not in hits else "right" if len(hits) == 1 else "mixed")
                out[result] += 1
                if i not in hits:
                    by_style[(i + turn) % 10] += 1
                    by_place[c[0]] += 1
            out["stranger"] += sum(bool(index.get(key(caller_id(c), None))) for c in STRANGERS)
        misses[name], by_country[name] = by_style, by_place
        print(f"{name:<40}{out['right']:>10,}{out['mixed']:>10,}{out['nobody']:>8,}{out['wrong']:>10,}{out['stranger']:>14,}")
    print(f"\n{len(CONTACTS) * 10:,} lookups by contacts, {len(STRANGERS) * 10:,} by strangers")
    bad = Counter(c[0] for c in CONTACTS for s in range(10)
                  if check.normalise(store(c, s), "GB")[0] not in (None, caller_id(c)))
    print(f"Read as GB: {sum(bad.values())} of 2,000 stored numbers became a different, valid-looking number: {dict(bad)}")
    print("\nNot found, out of 200 per format")
    print(f"{'stored as':<28}" + "".join(f"{h:>10}" for h in ("exact", "digits", "last 10", "last 9", "as GB", "own")))
    pick = [list(RULES)[i] for i in (0, 1, 2, 3, 6, 7)]
    for s, label in enumerate(FORMATS):
        print(f"{label:<28}" + "".join(f"{misses[r][s]:>10}" for r in pick))
    print("(US numbers have no leading 0. Theirs are 1-212-555-0100 and 2125550100.0 on those two lines.)")
    print("\nNot found, out of 400 per country")
    for place in ("AU", "DE", "FR", "GB", "US"):
        print(f"{place:<28}" + "".join(f"{by_country[r][place]:>10}" for r in pick))
    print("\nOne contact, 10 formats (made up, Ofcom drama range)")
    for s, label in enumerate(FORMATS):
        print(f"  {label:<28}{store(('GB', '7700', '900123'), s)}")

    blanks = ["", "anonymous", "n/a", None, "07700 900 123"]
    hits = sum(re.sub(r"\D", "", b or "")[-10:] == re.sub(r"\D", "", "anonymous")[-10:] for b in blanks)
    print(f"\nWithheld caller, last 10 digits: 'anonymous' has no digits, so it matches {hits} of 5 records"
          f" (the ones with no number). Normalised: {check.normalise('anonymous', 'GB')}")
    print("\nWhere the normaliser gives up or can be wrong")
    for text, country in (("7.7009E+09", "GB"), ("4930231250", "DE"), ("020 7946 0123 / 07700 900123", "GB"),
                          ("030 23125-0", "DE"), ("030 23125-120", "DE"), ("(02) 7010 1234", None),
                          ("(02) 7010 1234", "GB"), ("+39 06 0000 0000", "GB")):
        print(f"  {text!r:<34}{country or 'none':<6}{check.normalise(text, country)}")


if __name__ == "__main__":
    run()

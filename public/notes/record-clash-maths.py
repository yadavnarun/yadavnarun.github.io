#!/usr/bin/env python3
"""How often will two customers share the same last four digits, or birth date?

    python3 record-clash-maths.py 2000 10000

prints the table for evenly spread values. Add real birth dates (US births per
day, and US population by age) without saving any file, in bash or zsh:

    B=https://raw.githubusercontent.com/fivethirtyeight/data/master/births/US_births_1994-2003_CDC_NCHS.csv
    A=https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/national/asrh/nc-est2024-agesex-res.csv
    python3 record-clash-maths.py 2000 10000 --births <(curl -sL $B) --ages <(curl -sL $A)

Exact formulas, no random numbers. Assumes customers are unrelated to each other.
Python 3.9+, standard library only. MIT licence.
"""
import argparse
import csv
import math

EVEN_DATES = 21915  # 60 birth years, every day equally likely


def shares(n, probs, extra=1):
    """Chance that one customer's value is also held by at least one of the other n - 1.

    probs: how likely each value is. extra: a second, independent, evenly spread
    field with that many values (10,000 for the last four digits)."""
    return sum(-p * math.expm1((n - 1) * math.log1p(-p / extra)) if p < extra else p
               for p in probs if p > 0)


def pairs(n, probs, extra=1):
    """Average number of matching pairs in the whole customer list."""
    return n * (n - 1) / 2 * sum(p * p for p in probs) / extra


def even(values):
    return [1 / values] * values


def any_clash(n, values):
    """Birthday problem: chance of at least one matching pair, evenly spread."""
    if n > values:
        return 1.0
    return -math.expm1(sum(math.log1p(-i / values) for i in range(n)))


def stranger(n, values):
    """A random value (misheard, or not a customer): chance it hits (someone, exactly one)."""
    p = 1 / values
    return -math.expm1(n * math.log1p(-p)), n * p * math.exp((n - 1) * math.log1p(-p))


def read_public_data(births_file, ages_file):
    """Births for each day, grouped by year, and the number of US residents at each age in July 2024."""
    days = {}
    with open(births_file, newline="") as f:
        for r in csv.DictReader(f):
            days.setdefault(int(r["year"]), []).append(int(r["births"]))
    with open(ages_file, newline="") as f:
        people = {int(r["AGE"]): int(r["POPESTIMATE2024"]) for r in csv.DictReader(f) if r["SEX"] == "0"}
    return days, people


def birth_dates(days, people, youngest=18, oldest=99):
    """Chance of each birth date for US residents aged youngest to oldest in July 2024.

    Year: the real 2024 age counts, taking birth year = 2024 - age.
    Day inside the year: the real births per day of 1994-2003, reused in turn for other years."""
    ages = range(youngest, oldest + 1)
    everyone, out = sum(people[a] for a in ages), []
    years = sorted(days)
    for a in ages:
        year = days[years[(2024 - a) % len(years)]]
        out += [people[a] / everyone * b / sum(year) for b in year]
    return out


def with_default(probs, part):
    """The same dates, but `part` of all records carry one made-up default date."""
    return [p * (1 - part) for p in probs] + [part]


def pct(x):
    return ">99%" if 0.995 <= x < 1 else f"{x:.0%}" if x >= 0.095 else f"{x:.1%}" if x >= 0.001 else f"{x:.4%}"


def table(title, sizes, rows):
    print(f"\n{title}\n{'':44}" + "".join(f"{n:>12,}" for n in sizes))
    for name, cells in rows:
        print(f"{name:44}" + "".join(f"{c:>12}" for c in cells))


def main():
    ap = argparse.ArgumentParser(description="Clash maths for caller lookup")
    ap.add_argument("customers", type=int, nargs="*", default=[500, 2000, 10000, 50000])
    ap.add_argument("--births")
    ap.add_argument("--ages")
    a = ap.parse_args()
    sizes = a.customers
    if any(not 2 <= n <= 10_000_000 for n in sizes) or len(sizes) > 8:
        ap.error("give up to 8 customer counts between 2 and 10,000,000")
    four, dates = even(10_000), even(EVEN_DATES)

    def share_row(name, probs, extra=1):
        return name, [pct(shares(n, probs, extra)) for n in sizes]

    def pair_row(name, probs, extra=1):
        return name, [f"{pairs(n, probs, extra):,.2f}" for n in sizes]

    table("Customers who share it with someone else, evenly spread", sizes, [
        share_row("last four digits", four),
        share_row("birth date, 60 even years", dates),
        share_row("last six digits", even(1_000_000)),
        share_row("birth date + last four", dates, 10_000),
        share_row("birth date + last six", dates, 1_000_000)])
    table("Matching pairs in the whole list, evenly spread", sizes, [
        pair_row("last four digits", four), pair_row("birth date, 60 even years", dates),
        pair_row("last six digits", even(1_000_000)), pair_row("birth date + last four", dates, 10_000),
        pair_row("birth date + last six", dates, 1_000_000)])
    table("Chance of at least one matching pair, evenly spread", sizes, [
        (k, [pct(any_clash(n, v)) for n in sizes]) for k, v in
        [("last four digits", 10_000), ("birth date, 60 even years", EVEN_DATES), ("last six digits", 1_000_000),
         ("birth date + last four", EVEN_DATES * 10_000), ("birth date + last six", EVEN_DATES * 1_000_000)]])
    table("Last four digits of someone who isn't in the list", sizes, [
        ("hits at least one customer", [pct(stranger(n, 10_000)[0]) for n in sizes]),
        ("hits exactly one customer", [pct(stranger(n, 10_000)[1]) for n in sizes])])

    if a.births and a.ages:
        data = read_public_data(a.births, a.ages)
        adults, thirties = birth_dates(*data), birth_dates(*data, 30, 39)
        print(f"\nReal dates: adults 18-99 behave like {1 / sum(p * p for p in adults):,.0f} equally likely dates")
        rows = [("60 even years", dates), ("US adults, real ages and birth days", adults),
                ("same, everyone aged 30 to 39", thirties),
                ("US adults, 1% on one default date", with_default(adults, .01)),
                ("US adults, 5% on one default date", with_default(adults, .05))]
        table("Customers who share a birth date", sizes, [share_row(*r) for r in rows])
        table("Customers who share birth date + last four", sizes, [share_row(*r, 10_000) for r in rows])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Ask three public datasets for grouped counts and save them as one small CSV.

    python3 ticket-coverage-counts.py > ticket-coverage-counts.csv

Only counts come back from the servers, never a single request or call. Columns:
set, reason, year (52 weeks from Mon 1 Dec 2025), busy_week (the week with the most
contacts in that year), after (the 3 weeks from Mon 30 Nov 2026). Rows with no reason
are dropped and reported on stderr. The insurance file has a row for every mix of company,
reason and outcome, so one complaint can fill dozens of rows. There, each complaint counts
once per reason. The datasets are live, so later runs differ a bit.
Takes about four minutes, most of it waiting for the servers. Python 3.9+, standard library only.
"""
import csv
import json
import sys
import urllib.parse
import urllib.request

YEAR, AFTER = ("2025-12-01", "2026-11-30"), ("2026-11-30", "2026-12-21")
NYC, CT = "data.cityofnewyork.us", "data.ct.gov"
ROWS, FILES = "count(*)", "count(distinct file_no)"
# name: (site, dataset, date column, what to count, reason columns)
SETS = {
    "nyc_calls": (NYC, "wewp-mm3p", "date", ROWS, ["inquiry_name"]),
    "nyc_requests_team": (NYC, "erm2-nwe9", "created_date", ROWS, ["agency"]),
    "nyc_requests_type": (NYC, "erm2-nwe9", "created_date", ROWS, ["complaint_type"]),
    "nyc_requests_detail": (NYC, "erm2-nwe9", "created_date", ROWS, ["complaint_type", "descriptor"]),
    "ct_insurance_reason": (CT, "t64r-mt64", "opened", FILES, ["reason"]),
    "ct_insurance_detail": (CT, "t64r-mt64", "opened", FILES, ["reason", "subreason"]),
}


def ask(site, dataset, **soql):
    query = urllib.parse.urlencode({"$" + k: v for k, v in soql.items()})
    with urllib.request.urlopen(f"https://{site}/resource/{dataset}.json?{query}", timeout=180) as r:
        return json.loads(r.read(20_000_000))


def counts(site, dataset, date, what, cols, span, extra=""):
    names, limit = ",".join(cols), 20_000
    rows = ask(site, dataset, select=f"{names},{what} as n", group=names, order=f"n desc,{names}", limit=limit,
               where=f"{date} >= '{span[0]}T00:00:00' and {date} < '{span[1]}T00:00:00'{extra}")
    if len(rows) == limit:
        sys.exit("more groups than the limit, so the counts would be incomplete")
    out, blank = {}, 0
    for r in rows:
        if not r.get(cols[0]):
            blank += int(r["n"])
            continue
        key = " / ".join(" ".join(r.get(c, "").split()) or "(none)" for c in cols).lower()
        out[key] = out.get(key, 0) + int(r["n"])
    return out, blank


def main():
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["set", "reason", "year", "busy_week", "after"])
    busiest = {}
    for name, (site, dataset, date, what, cols) in SETS.items():
        if dataset not in busiest:
            busiest[dataset] = ask(
                site, dataset, select=f"date_extract_woy({date}) as w,min({date}) as first,{what} as n", group="w",
                order="n desc", limit=1,
                where=f"{date} >= '{YEAR[0]}T00:00:00' and {date} < '{YEAR[1]}T00:00:00'")[0]
        week = busiest[dataset]
        year, blank = counts(site, dataset, date, what, cols, YEAR)
        busy, _ = counts(site, dataset, date, what, cols, YEAR, f" and date_extract_woy({date}) = {week['w']}")
        after, _ = counts(site, dataset, date, what, cols, AFTER)
        for reason in sorted(set(year) | set(after), key=lambda k: (-year.get(k, 0), k)):
            out.writerow([name, reason, year.get(reason, 0), busy.get(reason, 0), after.get(reason, 0)])
        print(f"{name}: {sum(year.values()):,} with a reason, {blank:,} without, {len(year):,} reasons; "
              f"busiest week starts {week['first'][:10]} with {sum(busy.values()):,}; "
              f"after: {sum(after.values()):,}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except OSError as e:
        sys.exit(f"A server didn't answer ({e}). Try again later. The CSV is incomplete.")

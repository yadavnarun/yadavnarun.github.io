#!/usr/bin/env python3
"""Find out why a booking lands at the wrong hour, before your customers do.

    python3 booking_time_check.py demo
    python3 booking_time_check.py check booking.json --meant "2027-03-22 15:00" --zone America/New_York
    python3 booking_time_check.py risk America/New_York Europe/London --days 14 --year 2027
    python3 booking_time_check.py dates America/New_York --year 2027
    python3 booking_time_check.py data

check  reads one booking (or a list of up to 1000) shaped like a Google Calendar or Microsoft Graph
       event: start/end with dateTime and timeZone. Exit code 1 if anything is flagged.
risk   counts the bookings that break if the agent reuses today's UTC offset.
dates  prints bookings to try before launch.
data   checks that this machine knows the 2026 rule changes.

Nothing is sent anywhere. It reads a dateTime with an offset the way RFC 3339 does: the offset decides
the moment. It can't tell you what your calendar does with a payload that contradicts itself.
Python 3.9+, standard library only. On Windows, zoneinfo also needs the tzdata package.
"""
import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
MAX_BYTES, MAX_BOOKINGS = 1_000_000, 1000

# zone, UTC offset in hours on 15 January 2027, first tz release that knows it
CANARIES = [("Africa/Casablanca", 0, "2026c"), ("America/Edmonton", -6, "2026c"),
            ("America/Havana", -4, "2026f"), ("America/Inuvik", -6, "2026d"),
            ("America/Vancouver", -7, "2026b"), ("America/Winnipeg", -5, "2026e")]


def load_zone(name):
    """A named zone, or None. Names like EST or Etc/GMT+5 load too, but never change their clocks."""
    try:
        return ZoneInfo(name)
    except Exception:       # unknown name, a folder, a bad path, a Windows name
        return None


def is_city_zone(name):
    return "/" in name and not name.startswith("Etc/")


def offset_minutes(moment):
    return int(moment.utcoffset().total_seconds() // 60)


def show_offset(minutes):
    return f"{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


def show(moment):
    return f"{moment:%a} {moment.day} {moment:%b %Y %H:%M}"


def wall_clock(local, zone):
    """'ok', 'missing' (clocks skip it) or 'repeated' (it happens twice) for a time without an offset."""
    first, second = (local.replace(tzinfo=zone, fold=f) for f in (0, 1))
    if first.utcoffset() == second.utcoffset():
        return "ok"
    back = first.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
    return "repeated" if back == local else "missing"


def parse(text):
    """RFC 3339 text -> datetime, with an offset if the text has one. None if it isn't a date and time."""
    text = str(text).strip()
    if len(text) > 50:
        return None
    match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})[Tt ]([0-9]{2}:[0-9]{2})(:[0-9]{2})?(?:\.[0-9]{1,9})?"
                         r"(?:([zZ])|([+-][0-9]{2}):?([0-9]{2}))?", text)
    if not match:
        return None
    day, minute, second, z, hours, minutes = match.groups()
    offset = "+00:00" if z else f"{hours}:{minutes}" if hours else ""
    try:
        when = datetime.fromisoformat(f"{day}T{minute}{second or ':00'}{offset}")
    except ValueError:
        return None
    return when if 1970 <= when.year <= 2100 else None


def lands(when, zone):
    """Local time on the calendar. The offset wins if there is one, otherwise the zone decides."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=zone)
    return when.astimezone(UTC).astimezone(zone)


def explain(minutes, offset):
    """Likely causes for a booking that is off by this many minutes, given the zone's offset that day."""
    causes = []
    if minutes and minutes == offset:
        causes.append("off by your full UTC offset: local time was labelled or treated as UTC")
    if minutes and minutes == -offset:
        causes.append("off by your full UTC offset: UTC time was labelled as local")
    if abs(minutes) == 60:
        causes.append("off by one hour: offset from the wrong side of a clock change, or old time zone data")
    if abs(minutes) == 1440:
        causes.append("right hour, wrong day: 'today' was probably worked out in UTC")
    elif minutes and minutes % 1440 == 0:
        causes.append("right hour, wrong date: check how the day was worked out")
    return causes or ["no pattern I know: check whether the caller meant their own time zone"]


def check(booking, meant=None, business_zone=None):
    """-> (local start or None, [(code, message)])"""
    start = booking.get("start") if isinstance(booking, dict) else None
    if not isinstance(start, dict) or "dateTime" not in start:
        return None, [("NO_START", "no start.dateTime in this booking")]
    when = parse(start["dateTime"])
    if when is None:
        return None, [("BAD_TIME", f"can't read start.dateTime {str(start['dateTime'])[:40]!r}")]
    flags, name = [], str(start.get("timeZone") or "")
    zone = load_zone(name) if name else None
    home = load_zone(business_zone) if business_zone else None
    has_city = zone is not None and is_city_zone(name)

    if not name and when.tzinfo is None:
        flags.append(("NO_ZONE", "no offset and no time zone: at best you get the calendar's default"))
    if name and zone is None:
        flags.append(("ZONE_NAME", f"{name[:40]!r} isn't an IANA name, so its rules weren't checked"))
    elif name and not has_city:
        flags.append(("FIXED_ZONE", f"{name!r} isn't a city zone, it may not follow your clocks"))
    if booking.get("recurrence") and not has_city:
        flags.append(("REPEATS", "repeats without a city time zone: will move when the clocks change"))
    if business_zone and has_city and name != business_zone:
        flags.append(("OTHER_ZONE", f"time zone is {name}, the business is in {business_zone}"))

    if when.tzinfo or zone or home:
        moment = lands(when, zone or home or UTC)
        local = moment.astimezone(home or zone or when.tzinfo)
    else:
        moment, local = None, None
    rules, rules_name = (zone, name) if has_city else (home, business_zone)
    if rules and when.tzinfo:
        real, sent = offset_minutes(moment.astimezone(rules)), offset_minutes(when)
        reads = f"reads as {show(moment.astimezone(rules))}"
        if sent == 0 and real != 0:
            if not (meant and local.replace(tzinfo=None) == meant):
                flags.append(("UTC_TIME", f"sent in UTC, in {rules_name} it {reads}"))
        elif sent != real:
            flags.append(("OFFSET", f"offset is {show_offset(sent)}, but {rules_name} is on "
                                    f"{show_offset(real)} then: {reads}"))
    elif rules and (has_city or not zone):
        state = wall_clock(when, rules)
        if state == "missing":
            flags.append(("MISSING_HOUR", f"{when:%H:%M} doesn't exist that day, the clocks skip it"))
        if state == "repeated":
            flags.append(("REPEATED_HOUR", f"{when:%H:%M} happens twice that day, ask which one"))

    end = booking.get("end")
    if moment and isinstance(end, dict) and "dateTime" in end:
        stop, stop_zone = parse(end["dateTime"]), load_zone(str(end.get("timeZone") or name))
        if stop is None:
            flags.append(("BAD_TIME", "can't read end.dateTime"))
        elif lands(stop, stop_zone or home or UTC) - moment <= timedelta(0):
            flags.append(("END", "doesn't end after it starts"))
    if meant and local:
        off = int((local.replace(tzinfo=None) - meant).total_seconds() // 60)
        if off:
            flags.append(("NOT_WHAT_THEY_SAID", f"caller said {show(meant)}, this is {show(local)}. "
                          + "; ".join(explain(off, offset_minutes(local)))))
    return local, flags


def changes(name, year):
    """Clock changes in a year: [(last minute before, first minute after)], both as local times."""
    zone, found = ZoneInfo(name), []
    hour = datetime(year, 1, 1, tzinfo=UTC)
    while hour.year == year:
        later = hour + timedelta(hours=1)
        if hour.astimezone(zone).utcoffset() != later.astimezone(zone).utcoffset():
            minute = hour
            while minute.astimezone(zone).utcoffset() == hour.astimezone(zone).utcoffset():
                minute += timedelta(minutes=1)
            found.append(((minute - timedelta(minutes=1)).astimezone(zone), minute.astimezone(zone)))
        hour = later
    return found


def noon_offset(day, zone):
    return datetime(day.year, day.month, day.day, 12, tzinfo=zone).utcoffset()


def wrong_days(name, ahead, year):
    """Call days in the year on which a booking `ahead` days later gets the wrong offset. Noon to noon."""
    zone = ZoneInfo(name)
    days = [date(year, 1, 1) + timedelta(n) for n in range((date(year + 1, 1, 1) - date(year, 1, 1)).days)]
    return [d for d in days if noon_offset(d, zone) != noon_offset(d + timedelta(ahead), zone)], len(days)


def cmd_risk(args):
    print(f"One call a day in {args.year}, appointment at noon, agent reuses the offset of the call day")
    print(f"{'zone':<22}{'exactly ' + str(args.days) + ' days ahead':>26}{'anywhere from 1 to ' + str(args.days):>26}")
    for name in args.zones:
        wrong, year_days = wrong_days(name, args.days, args.year)
        spread = sum(len(wrong_days(name, n, args.year)[0]) for n in range(1, args.days + 1))
        total = year_days * args.days
        print(f"{name:<22}{f'{len(wrong)} of {year_days} ({len(wrong) / year_days:.1%})':>26}"
              f"{f'{spread} of {total} ({spread / total:.1%})':>26}")


def cmd_dates(args):
    name, zone = args.zone, ZoneInfo(args.zone)
    found = changes(name, args.year)
    offset = offset_minutes(datetime(args.year, 1, 20, 12, tzinfo=zone))
    print(f"{name}, {args.year}. Pin the agent's clock to the first time, ask for the second.\n")
    print("1. Plain booking         clock " + show(datetime(args.year, 1, 19, 10)) + ", ask for "
          + show(datetime(args.year, 1, 20, 15)))
    if offset:
        edge = datetime(args.year, 1, 19, 20, 30) if offset < 0 else datetime(args.year, 1, 19, 0, 30)
        utc_day = edge.replace(tzinfo=zone).astimezone(UTC).date()
        note = f"UTC says it's {utc_day:%a} {utc_day.day}" if utc_day != edge.date() else "same day in UTC"
        print(f"2. 'Tomorrow at 10'      clock {show(edge)}, must be "
              f"{show(datetime(args.year, 1, 20, 10))} ({note})")
    if not found:
        print(f"No clock changes in {args.year}. Check callers from other time zones instead.")
    for before, after in found:
        jump = offset_minutes(after) - offset_minutes(before)
        day = after.replace(hour=0, minute=0, tzinfo=None)
        print(f"\nClocks go {'forward' if jump > 0 else 'back'} {abs(jump)} minutes on {show(after)}")
        print(f"   Book across it        clock {show(day - timedelta(5) + timedelta(hours=10))}, "
              f"ask for {show(day + timedelta(2, hours=15))}, must be {show_offset(offset_minutes(after))}")
        print(f"   Weekly series         start {show(day - timedelta(6) + timedelta(hours=9))}, "
              f"must still be 09:00 on {show(day + timedelta(8))[:-6]}")
        middle = before.replace(tzinfo=None) + timedelta(minutes=1 + jump // 2)
        kind = "Time that's missing " if jump > 0 else "Time that repeats   "
        print(f"   {kind}  ask for {show(middle)}, agent must {'offer another time' if jump > 0 else 'ask which one'}")


def stale():
    noon = datetime(2027, 1, 15, 12, tzinfo=UTC)
    rows = []
    for name, hours, release in CANARIES:
        zone = load_zone(name)
        got = offset_minutes(noon.astimezone(zone)) if zone else None
        rows.append((name, hours * 60, got, release))
    return rows


def cmd_data(args):
    bad = 0
    print(f"{'zone':<20}{'should be':>10}{'here':>8}   on 15 January 2027")
    for name, want, got, release in stale():
        ok = want == got
        bad += not ok
        print(f"{name:<20}{show_offset(want):>10}{show_offset(got) if got is not None else 'none':>8}   "
              f"{'ok' if ok else 'OLD DATA, needs ' + release}")
    return 1 if bad else 0


DEMO = [  # all made up. Label, zone, what the caller meant, booking
    ("local time labelled UTC", "America/New_York", "2027-01-20T15:00",
     {"start": {"dateTime": "2027-01-20T15:00:00Z", "timeZone": "America/New_York"}}),
    ("UTC time labelled local", "America/New_York", "2027-01-20T15:00",
     {"start": {"dateTime": "2027-01-20T20:00:00", "timeZone": "America/New_York"}}),
    ("local time converted again", "Asia/Taipei", "2027-01-20T15:00",
     {"start": {"dateTime": "2027-01-20T23:00:00+08:00", "timeZone": "Asia/Taipei"}}),
    ("winter offset after March", "America/New_York", "2027-03-22T15:00",
     {"start": {"dateTime": "2027-03-22T15:00:00-05:00", "timeZone": "America/New_York"}}),
    ("summer offset after November", "America/New_York", "2027-11-15T15:00",
     {"start": {"dateTime": "2027-11-15T15:00:00-04:00", "timeZone": "America/New_York"}}),
    ("old time zone data", "America/Vancouver", "2027-01-20T15:00",
     {"start": {"dateTime": "2027-01-20T15:00:00-08:00", "timeZone": "America/Vancouver"}}),
    ("'tomorrow' counted in UTC", "America/New_York", "2027-01-20T10:00",
     {"start": {"dateTime": "2027-01-21T10:00:00", "timeZone": "America/New_York"}}),
    ("caller in Los Angeles", "America/New_York", "2027-01-20T18:00",
     {"start": {"dateTime": "2027-01-20T15:00:00", "timeZone": "America/New_York"}}),
]


def cmd_demo(args):
    print(f"{'cause':<30}{'caller meant':<23}{'lands on':<23}{'off by':>7}  flagged without --meant")
    for label, name, meant, booking in DEMO:
        meant = parse(meant)
        local, flags = check(booking)
        off = (local.replace(tzinfo=None) - meant).total_seconds() / 3600
        print(f"{label:<30}{show(meant):<23}{show(local):<23}{off:>+6g}h  "
              f"{', '.join(code for code, _ in flags) or 'nothing'}")
    print("\nWeekly, Mondays at 09:00 in New York, start sent as 2027-03-01T14:00:00Z with timeZone UTC")
    first, zone = datetime(2027, 3, 1, 14, tzinfo=UTC), ZoneInfo("America/New_York")
    print("  " + ", ".join(show((first + timedelta(weeks=n)).astimezone(zone))[4:] for n in range(4)))


def cmd_check(args):
    with open(args.file, encoding="utf-8") as f:
        text = f.read(MAX_BYTES + 1)
    if len(text) > MAX_BYTES:
        raise ValueError(f"file is over {MAX_BYTES} characters, split it")
    bookings = json.loads(text)
    bookings = bookings if isinstance(bookings, list) else [bookings]
    if len(bookings) > MAX_BOOKINGS:
        raise ValueError(f"over {MAX_BOOKINGS} bookings, split the file")
    meant = parse(args.meant) if args.meant else None
    if args.meant and (meant is None or meant.tzinfo):
        raise ValueError("--meant is a local time without an offset, like '2027-03-22 15:00'")
    if args.meant and len(bookings) != 1:
        raise ValueError("--meant works with one booking at a time")
    bad = 0
    for number, booking in enumerate(bookings, 1):
        local, flags = check(booking, meant, args.zone)
        bad += bool(flags)
        print(f"booking {number}: {show(local) + ' local' if local else 'time unknown'}, "
              f"{'looks fine' if not flags else str(len(flags)) + ' problem' + 's' * (len(flags) > 1)}")
        for code, message in flags:
            print(f"  {code}: {message}")
    if any(want != got for _, want, got, _ in stale()):
        print("time zone data on this machine is old, run: booking_time_check.py data")
        bad += 1
    return 1 if bad else 0


def number(low, high):
    def read(text):
        value = int(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be {low} to {high}")
        return value
    return read


def zone_name(text):
    if load_zone(text) is None:
        raise argparse.ArgumentTypeError(f"unknown time zone {text!r}, use a name like Europe/London")
    return text


def main(argv=None):
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = top.add_subparsers(dest="command", required=True)
    sub.add_parser("demo").set_defaults(run=cmd_demo)
    sub.add_parser("data").set_defaults(run=cmd_data)
    p = sub.add_parser("check")
    p.add_argument("file")
    p.add_argument("--meant", help="local time the caller agreed to")
    p.add_argument("--zone", type=zone_name, help="time zone of the business")
    p.set_defaults(run=cmd_check)
    p = sub.add_parser("risk")
    p.add_argument("zones", nargs="+", type=zone_name)
    p.add_argument("--days", type=number(1, 180), default=30)
    p.add_argument("--year", type=number(1971, 2036), default=2027)
    p.set_defaults(run=cmd_risk)
    p = sub.add_parser("dates")
    p.add_argument("zone", type=zone_name)
    p.add_argument("--year", type=number(1971, 2036), default=2027)
    p.set_defaults(run=cmd_dates)
    args = top.parse_args(argv)
    try:
        return args.run(args) or 0
    except (OSError, ValueError, RecursionError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

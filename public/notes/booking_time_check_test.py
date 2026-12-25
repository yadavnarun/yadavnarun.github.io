#!/usr/bin/env python3
"""Tests for booking_time_check.py. Keep both files in one folder and run:

    python3 booking_time_check_test.py

Needs time zone data from release 2026f or later (python3 booking_time_check.py data). All bookings are made up.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import booking_time_check as b

NY = "America/New_York"


def booking(when, zone=None, **more):
    start = {"dateTime": when}
    if zone:
        start["timeZone"] = zone
    return {"start": start, **more}


def codes(item, meant=None, zone=None):
    return [code for code, _ in b.check(item, b.parse(meant) if meant else None, zone)[1]]


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = b.main(list(argv))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue()


class Payloads(unittest.TestCase):
    def test_good_ones_pass(self):
        for item in (booking("2027-03-22T15:00:00-04:00", NY), booking("2027-03-22T15:00:00", NY),
                     booking("2027-03-22T15:00:00.0000000", NY), booking("2027-01-20T15:00:00+08:00", "Asia/Taipei"),
                     booking("2027-01-20T15:00:00Z", "Europe/London")):
            self.assertEqual(codes(item, item["start"]["dateTime"][:16]), [], item)

    def test_google_sample_shape(self):
        item = booking("2011-06-03T10:00:00.000-07:00", "America/Los_Angeles",
                       end={"dateTime": "2011-06-03T10:25:00.000-07:00", "timeZone": "America/Los_Angeles"},
                       recurrence=["RRULE:FREQ=WEEKLY;UNTIL=20110701T170000Z"])
        self.assertEqual(codes(item), [])

    def test_offset_from_the_wrong_season(self):
        self.assertEqual(codes(booking("2027-03-22T15:00:00-05:00", NY)), ["OFFSET"])
        self.assertEqual(codes(booking("2027-11-15T15:00:00-04:00", NY)), ["OFFSET"])
        self.assertEqual(codes(booking("2027-03-22T15:00:00-05:00"), zone=NY), ["OFFSET"])

    def test_utc_label(self):
        self.assertEqual(codes(booking("2027-01-20T15:00:00Z", NY)), ["UTC_TIME"])
        self.assertEqual(codes(booking("2027-01-20T20:00:00Z", NY), "2027-01-20 15:00"), [])
        self.assertEqual(codes(booking("2027-01-20T15:00:00Z", NY), "2027-01-20 15:00"),
                         ["UTC_TIME", "NOT_WHAT_THEY_SAID"])

    def test_double_shift_needs_what_the_caller_said(self):
        item = booking("2025-03-27T23:00:00+08:00", "Asia/Taipei")
        self.assertEqual(codes(item), [])
        self.assertEqual(codes(item, "2025-03-27 15:00"), ["NOT_WHAT_THEY_SAID"])

    def test_no_zone_and_bad_names(self):
        self.assertEqual(codes(booking("2027-01-20T15:00:00")), ["NO_ZONE"])
        self.assertEqual(codes(booking("2027-01-20T15:00:00", "Pacific Standard Time")), ["ZONE_NAME"])
        self.assertEqual(codes(booking("2027-01-20T15:00:00", "../../etc/passwd")), ["ZONE_NAME"])
        for name in ("UTC", "EST", "Etc/GMT+5"):
            self.assertEqual(codes(booking("2027-01-20T15:00:00", name)), ["FIXED_ZONE"], name)

    def test_a_week_late_is_not_blamed_on_utc(self):
        week, day = (b.check(booking(f"2027-01-{d}T15:00", NY), b.parse("2027-01-20 15:00"))[1][0][1] for d in (27, 21))
        self.assertNotIn("UTC", week)
        self.assertIn("UTC", day)

    def test_repeating(self):
        for name in ("UTC", "EST"):
            self.assertIn("REPEATS", codes(booking("2027-03-01T14:00:00Z", name, recurrence=["RRULE:FREQ=WEEKLY"])))
        self.assertIn("REPEATS", codes(booking("2027-03-01T09:00:00-05:00", recurrence=["RRULE:FREQ=WEEKLY"])))

    def test_missing_and_repeated_hour(self):
        self.assertEqual(codes(booking("2027-03-14T02:30:00", NY)), ["MISSING_HOUR"])
        self.assertEqual(codes(booking("2027-11-07T01:30:00", NY)), ["REPEATED_HOUR"])
        self.assertEqual(codes(booking("2027-11-07T01:30:00-05:00", NY)), [])
        for good in ("2027-03-14T01:59:00", "2027-03-14T03:00:00", "2027-11-07T00:59:00", "2027-11-07T02:00:00"):
            self.assertEqual(codes(booking(good, NY)), [], good)

    def test_same_as_rfc_5545_examples(self):
        zone = ZoneInfo(NY)
        self.assertEqual(b.lands(b.parse("2007-11-04T01:30"), zone).utcoffset(), timedelta(hours=-4))
        self.assertEqual(b.show(b.lands(b.parse("2007-03-11T02:30"), zone)), "Sun 11 Mar 2007 03:30")

    def test_other_zone_and_end(self):
        item = booking("2027-01-20T15:00:00", "America/Los_Angeles", end={"dateTime": "2027-01-20T14:00:00"})
        self.assertEqual(codes(item, zone=NY), ["OTHER_ZONE", "END"])
        self.assertEqual(b.show(b.check(item, None, NY)[0]), "Wed 20 Jan 2027 18:00")

    def test_junk(self):
        for item in (None, [], "x", {}, {"start": 3}, {"start": {"date": "2027-01-20"}}):
            self.assertEqual(codes(item), ["NO_START"], item)
        for when in ("2027-01-20", "tomorrow", "2027-13-40T99:00", "", None, 5, "0001-01-01T00:00:00Z", "9" * 10 ** 6,
                     "2027-01-20T15:00:00" + " " * 40 + "junk"):
            self.assertEqual(codes(booking(when, NY)), ["BAD_TIME"], str(when)[:20])
        self.assertEqual(codes(booking("2027-01-20T15:00", 5)), ["ZONE_NAME"])


class Counting(unittest.TestCase):
    def test_two_wrong_days_per_day_ahead(self):
        for name in (NY, "Europe/London", "Australia/Sydney"):
            for ahead in (1, 7, 14, 60):
                self.assertEqual(len(b.wrong_days(name, ahead, 2027)[0]), 2 * ahead, (name, ahead))
        self.assertEqual(b.wrong_days("Asia/Kolkata", 90, 2027), ([], 365))

    def test_wrong_days_sit_right_before_the_change(self):
        days = [str(day) for day in b.wrong_days(NY, 3, 2027)[0]]
        self.assertEqual(days, ["2027-03-11", "2027-03-12", "2027-03-13", "2027-11-04", "2027-11-05", "2027-11-06"])

    def test_changes(self):
        self.assertEqual([b.show(after) for _, after in b.changes(NY, 2027)],
                         ["Sun 14 Mar 2027 03:00", "Sun 7 Nov 2027 01:00"])
        self.assertEqual(b.changes("Asia/Kolkata", 2027), [])

    def test_times_offered_by_dates_are_really_missing_or_repeated(self):
        for name in (NY, "Europe/London", "Australia/Lord_Howe", "Africa/Cairo", "America/Santiago"):
            text = run("dates", name)[1]
            for line in text.splitlines():
                if "Time that" in line:
                    when = datetime.strptime(line.split("ask for ")[1].split(",")[0], "%a %d %b %Y %H:%M")
                    want = "missing" if "missing" in line else "repeated"
                    self.assertEqual(b.wall_clock(when, ZoneInfo(name)), want, (name, line))


class Commands(unittest.TestCase):
    def check_file(self, content, *more):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "booking.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return run("check", path, *more)

    def test_exit_codes(self):
        self.assertEqual(self.check_file(json.dumps(booking("2027-03-22T15:00:00-04:00", NY)))[0], 0)
        self.assertEqual(self.check_file(json.dumps(booking("2027-03-22T15:00:00-05:00", NY)))[0], 1)
        for broken in ("{", "[" * 100_000, " " * 1_000_001, json.dumps([{}] * 1001)):
            code, text = self.check_file(broken)
            self.assertEqual(code, 2, text[:80])
            self.assertLess(len(text), 300)

    def test_bad_arguments(self):
        self.assertEqual(run("risk", "Mars/Base")[0], 2)
        self.assertEqual(run("risk", NY, "--days", "999999")[0], 2)
        self.assertEqual(self.check_file("{}", "--meant", "3pm")[0], 2)

    def test_old_data_is_reported(self):
        real = b.load_zone
        old = {"America/Vancouver": "America/Los_Angeles"}
        with mock.patch.object(b, "load_zone", lambda name: real(old.get(name, name))):
            code, text = run("data")
            self.assertEqual(code, 1)
            self.assertIn("OLD DATA, needs 2026b", text)
            self.assertEqual(self.check_file(json.dumps(booking("2027-03-22T15:00:00-04:00", NY)))[0], 1)

    def test_this_machine_is_current(self):
        self.assertEqual(run("data")[0], 0)

    def test_demo(self):
        code, text = run("demo")
        self.assertEqual(code, 0)
        self.assertIn("15 Mar 2027 10:00", text)


if __name__ == "__main__":
    unittest.main()

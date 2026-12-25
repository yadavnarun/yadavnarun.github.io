#!/usr/bin/env python3
"""Tests for crm_duplicate_check.py. Keep both in one folder:  python3 crm_duplicate_check_test.py
All names are made up. Numbers come from ranges set aside for film, TV and drama,
apart from dummies made of zeros or nines.
"""
import csv
import hashlib
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "crm_duplicate_check.py"
spec = importlib.util.spec_from_file_location("check", TOOL)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
norm = check.normalise


def run_tool(rows, *args):
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder, "c.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        before = hashlib.sha256(path.read_bytes()).digest()
        out = subprocess.run([sys.executable, "-I", "-B", str(TOOL), str(path), *args], capture_output=True, text=True)
        same = before == hashlib.sha256(path.read_bytes()).digest() and len(list(pathlib.Path(folder).iterdir())) == 1
        return out, same


class Numbers(unittest.TestCase):
    def ok(self, want, country, *texts):
        for t in texts:
            with self.subTest(t):
                self.assertEqual(norm(t, country)[0], want)

    def test_gb(self):
        self.ok("+447700900123", "GB", "07700900123", "+44 7700 900123", "0044 7700 900123", "+44 (0)7700 900123",
                "447700900123", "7700900123", "7700900123.0", "'07700900123", "(+44) 7700 900123", "tel:+447700900123",
                "07700\u00a0900\u2011123", "\u202a+44 7700 900123\u202c", "\uff10\uff17\uff17\uff10\uff10900123",
                "+\u0664\u0664 7700 900123")

    def test_us_de_fr_au(self):
        self.ok("+12125550123", "US", "(212) 555-0123", "1-212-555-0123", "212.555.0123", "011 1 212 555 0123")
        self.ok("+493023125120", "DE", "030/23125120", "030 23125-120", "+49 (0)30 23125120", "493023125120")
        self.ok("+4917604069012", "DE", "0176 04069012", "4917604069012", "17604069012")
        self.ok("+33199001220", "FR", "01 99 00 12 20", "0033199001220", "199001220")
        self.ok("+61270101220", "AU", "(02) 7010 1220", "0011 61 2 7010 1220", "270101220")
        self.ok("+611800975707", "AU", "1800 975 707")

    def test_extensions(self):
        for t in ("020 7946 0123 ext. 204", "02079460123x204", "020 7946 0123 #204", "+442079460123;ext=204",
                  "02079460123,,204", "020 7946 0123 Extension: 204"):
            with self.subTest(t):
                self.assertEqual(norm(t, "GB")[:2], ("+442079460123", "204"))

    def test_withheld_is_never_a_number(self):
        for t in ("anonymous", "Restricted", "+266696687", "266696687", "UNKNOWN", "Private number"):
            with self.subTest(t):
                self.assertEqual(norm(t, "GB"), (None, "", "withheld"))

    def test_refuses_instead_of_guessing(self):
        for t, c, why in (("7.7009E+09", "GB", "damaged by a spreadsheet"), ("4930231250", "DE", "two possible readings"),
                          ("020 7946 0123 / 07700 900123", "GB", "more than one number"), ("07700 900123", None, "no country code"),
                          ("07700 9001", "GB", "wrong length for its country"), ("call Bob", "GB", "not a phone number"),
                          ("", "GB", "blank"), (None, "GB", "blank"), ("9" * 5000, "GB", "too long")):
            with self.subTest(t):
                self.assertEqual(norm(t, c)[0::2], (None, why))

    def test_other_countries_keep_their_zero(self):
        self.assertEqual(norm("+39 06 0000 0000", "GB")[0], "+390600000000")
        self.assertEqual(norm("011 44 7700 900123", "US")[0], "+447700900123")
        self.assertIsNone(norm("0044 7700 900123", "US")[0])            # in the US it's 011, not 00

    def test_running_it_twice_changes_nothing(self):
        for t, c in (("07700900123", "GB"), ("0176 04069012", "DE"), ("1800 975 707", "AU")):
            self.assertEqual(norm(norm(t, c)[0], None)[0], norm(t, c)[0])


class Groups(unittest.TestCase):
    head = ["id", "name", "phone", "mobile"]

    def section(self, rows, title):
        out, same = run_tool([self.head, *rows], "--id", "id", "--name", "name", "--phone", "phone", "mobile",
                             "--default-country", "GB")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(same, "the tool changed or added a file")
        line = next(x for x in out.stdout.splitlines() if x.strip().startswith(title))
        return tuple(int(x) for x in line.split()[-2:]), out.stdout

    def test_same_person(self):
        rows = [[1, "Priya Shah", "07700 900123", ""], [2, "SHAH, Priya", "+447700900123", ""]]
        self.assertEqual(self.section(rows, "same name too")[0], (1, 2))
        self.assertEqual(self.section(rows, "same phone, exact text")[0], (0, 0))

    def test_shared_number_is_not_a_duplicate(self):
        rows = [[1, "Priya Shah", "07700 900123", ""], [2, "Daniel Shah", "", "+447700900123"]]
        self.assertEqual(self.section(rows, "shared number")[0], (1, 2))
        self.assertEqual(self.section(rows, "same name too")[0], (0, 0))

    def test_same_name_on_two_extensions_is_checked_by_hand(self):
        rows = [[1, "Priya Shah", "020 7946 0100 x12", ""], [2, "Priya Shah", "020 7946 0100 x34", ""]]
        self.assertEqual(self.section(rows, "shared number")[0], (1, 2))
        self.assertEqual(self.section(rows, "same name too")[0], (0, 0))

    def test_nameless_record(self):
        rows = [[1, "Priya Shah", "07700 900123", ""], [2, "Unknown caller", "+447700900123", ""]]
        self.assertEqual(self.section(rows, "a name is missing")[0], (1, 2))

    def test_withheld_and_blank_never_group(self):
        rows = [[1, "", "anonymous", ""], [2, "", "anonymous", ""], [3, "", "", ""], [4, "", "+266696687", ""], [5, "", "266696687", ""]]
        for title in ("same phone, exact text", "same last 10 digits", "same phone, normalised", "a name is missing"):
            self.assertEqual(self.section(rows, title)[0], (0, 0), title)

    def test_one_contact_with_the_number_twice(self):
        rows = [[1, "Priya Shah", "07700 900123", "+447700900123"]]
        self.assertEqual(self.section(rows, "same phone, normalised")[0], (0, 0))

    def test_no_full_number_or_name_is_printed(self):
        rows = [[1, "Priya Shah", "07700 900123", ""], [2, "Priya Shah", "+447700900123", ""]]
        text = self.section(rows, "same name too")[1]
        self.assertNotIn("900123", text.replace(" ", ""))
        self.assertNotIn("Priya", text)

    def test_wrong_column_and_missing_file(self):
        out, _ = run_tool([self.head, [1, "a", "b", "c"]], "--phone", "Telephone")
        self.assertIn("No column called 'Telephone'", out.stderr)
        out, _ = run_tool([["id", "phone", "phone"], [1, "", "07700 900123"]], "--phone", "phone")
        self.assertIn("2 columns called 'phone'", out.stderr)
        out = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "nope.csv", "--phone", "x"], capture_output=True, text=True)
        self.assertIn("Can't read nope.csv", out.stderr)


if __name__ == "__main__":
    unittest.main()

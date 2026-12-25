#!/usr/bin/env python3
"""Tests for customer_id_clashes.py, record-clash-maths.py and caller_lookup.py.

    python3 customer_id_clashes_test.py

Keep the four files in one folder. All data here is made up. Takes a few seconds.
"""
import contextlib
import importlib.util
import io
import os
import random
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from itertools import product

import caller_lookup
import customer_id_clashes as clash

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("maths", os.path.join(HERE, "record-clash-maths.py"))
maths = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maths)


class WithFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "c.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text, encoding="utf-8"):
        with open(self.path, "w", encoding=encoding, newline="") as f:
            f.write(text)
        return self.path

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                clash.main([self.path, *args])
            except SystemExit as e:
                out.write(str(e))
        return out.getvalue()


class Counting(WithFile):
    def test_same_answer_as_comparing_every_pair(self):
        rng = random.Random(1)
        people = [(f"07700{rng.randrange(900000, 900400)}", f"{rng.randint(1, 28)}/{rng.randint(1, 3)}/1980",
                   f"ZZ{rng.randint(1, 60)}", rng.choice("abcdefgh")) for _ in range(300)]
        self.write("Mobile,DOB,PC,Name\n" + "".join(",".join(p) + "\n" for p in people))
        got = clash.analyse(self.path, {"phone": ["Mobile"], "dob": ["DOB"], "postcode": ["PC"], "name": ["Name"]})
        pick = {"phone": lambda p: p[0], "last4": lambda p: p[0][-4:], "last6": lambda p: p[0][-6:],
                "dob": lambda p: p[1], "postcode": lambda p: p[2], "name": lambda p: p[3]}
        for name, parts in clash.KEYS:
            vals = [tuple(pick[x](p) for x in parts) for p in people]
            slow = sum(any(i != j and a == b for j, b in enumerate(vals)) for i, a in enumerate(vals))
            self.assertEqual(got["keys"][name], (300, slow, max(Counter(vals).values())), name)

    def test_ways_to_write_one_number(self):
        for t in ["07700 900123", "+44 7700 900123", "+44 (0)7700-900123", "447700900123.0", "07700900123 ext 5",
                  "०७७०० ९००१२३", "０７７００９００１２３"]:
            self.assertEqual(clash.phone(t)[-10:], "7700900123", t)

    def test_unreadable_numbers_are_refused(self):
        for t in ["4.477E+11", "4.47701e11", "12345", "07700900123 / 07700900456", "5550123, 5550124", "call me", ""]:
            self.assertIsNone(clash.phone(t), t)

    def test_ways_to_write_one_date(self):
        same = {clash.birth_date(t) for t in ["1/2/1980", "01/02/1980", "01-02-1980", "01.02.1980 00:00:00"]}
        self.assertEqual(len(same), 1)
        self.assertEqual(clash.birth_date("1980-02-01T00:00:00"), clash.birth_date("1980-2-1"))
        self.assertEqual(clash.birth_date("2 Jan 1980"), clash.birth_date("02 January 1980"))
        self.assertNotEqual(clash.birth_date("1/2/1980"), clash.birth_date("2/1/1980"))
        for t in ["1980", "00/00/0000", "not sure", "1/2"]:
            self.assertIsNone(clash.birth_date(t), t)

    def test_hindi_names_keep_their_vowel_signs(self):
        self.assertNotEqual(clash.plain("किरण"), clash.plain("करण"))

    def test_blank_rows_short_rows_and_mixed_dates(self):
        self.write("Mobile;DOB\n07700900123;1/2/1980\n07700900123\n;\nN/A;1980-02-01\n")
        got = clash.analyse(self.path, {"phone": ["mobile"], "dob": ["dob"]})
        self.assertEqual((got["rows"], got["blank"], got["date_styles"]), (3, {"phone": 1, "dob": 1}, 2))
        self.assertEqual(got["keys"]["last four"], (2, 2, 2))
        self.assertIn("more than one style", clash.report(got))

    def test_encodings(self):
        for enc in ["utf-8", "utf-8-sig", "utf-16", "latin-1"]:
            self.write("Mobile\tNamé\n07700900123\tJosé\n07700910123\tJosé\n", enc)
            got = clash.analyse(self.path, {"phone": ["Mobile"]})
            self.assertEqual(got["keys"]["last four"], (2, 2, 2), enc)


class NothingLeaks(WithFile):
    SECRETS = ["900123", "0123", "Zebedee", "1980", "ZZ1"]
    ARGS = ["--phone", "Mobile", "--dob", "DOB", "--postcode", "PC", "--name", "Name"]
    ROW = "07700900123,1/2/1980,ZZ1 1AA,Zebedee\n"

    def check(self, text):
        for s in self.SECRETS:
            self.assertNotIn(s, text)
        self.assertNotIn("Traceback", text)

    def test_normal_run_and_bad_files(self):
        self.write("Mobile,DOB,PC,Name\n" + self.ROW * 2)
        out = self.run_main(*self.ARGS)
        self.assertIn("2 customer rows", out)
        self.check(out)
        for body in [self.ROW * 3, "", "Mobile,DOB,PC,Name\n" + '"' + self.ROW * 9000, "\0" + self.ROW,
                     "Mobile,Mobile,DOB,PC,Name\n" + self.ROW]:
            self.write(body)
            out = self.run_main(*self.ARGS)
            self.assertNotIn("customer rows", out)
            self.check(out)

    def test_limits_stop_with_a_message(self):
        self.write("Mobile\n" + "7" * 3_000_000)
        self.assertIn("million characters", self.run_main("--phone", "Mobile"))
        old, clash.MAX_ROWS = clash.MAX_ROWS, 5
        self.addCleanup(setattr, clash, "MAX_ROWS", old)
        self.write("Mobile\n" + "07700900123\n" * 9)
        self.assertIn("More than 5 rows", self.run_main("--phone", "Mobile"))


class Maths(unittest.TestCase):
    def test_against_every_possible_small_list(self):
        probs, n = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6)], 4
        share = pairs = 0
        for people in product(range(3), repeat=n):
            p = Fraction(1)
            for x in people:
                p *= probs[x]
            c = Counter(people)
            share += p * Fraction(sum(v for v in c.values() if v > 1), n)
            pairs += p * sum(v * (v - 1) // 2 for v in c.values())
        self.assertAlmostEqual(maths.shares(n, [float(p) for p in probs]), float(share), 12)
        self.assertAlmostEqual(maths.pairs(n, [float(p) for p in probs]), float(pairs), 12)
        self.assertAlmostEqual(maths.any_clash(23, 365), 0.507297, 6)

    def test_combining_two_fields(self):
        both = [a / 10 for a in (.5, .3, .2) for _ in range(10)]
        self.assertAlmostEqual(maths.shares(7, [.5, .3, .2], 10), maths.shares(7, both), 12)

    def test_against_random_customer_lists(self):
        rng, n, rounds = random.Random(3), 2000, 60
        got = hit = one = 0
        for _ in range(rounds):
            c = Counter(rng.randrange(10_000) for _ in range(n))
            got += sum(v for v in c.values() if v > 1) / n / rounds
            hit += len(c) / 10_000 / rounds
            one += sum(v == 1 for v in c.values()) / 10_000 / rounds
        self.assertAlmostEqual(got, maths.shares(n, maths.even(10_000)), delta=.005)
        self.assertAlmostEqual(hit, maths.stranger(n, 10_000)[0], delta=.005)
        self.assertAlmostEqual(one, maths.stranger(n, 10_000)[1], delta=.005)


class Lookup(unittest.TestCase):
    R = [{"id": "c1", "last4": "0123", "dob": "a", "postcode": "p"}, {"id": "c2", "last4": "0123", "dob": "b", "postcode": "p"},
         {"id": "c3", "last4": "0456", "dob": "b", "postcode": "q"}, {"id": "c4", "last4": "0123", "dob": "b", "postcode": "p"},
         {"id": "c5", "last4": "0789", "dob": "", "postcode": None}]

    def test_two_one_and_none_look_the_same_at_first(self):
        said = {str(caller_lookup.next_step(self.R, {"last4": x})) for x in ("0123", "0456", "0999")}
        self.assertEqual(said, {"{'do': 'ask', 'field': 'dob'}"})

    def test_found_twins_and_nobody(self):
        self.assertEqual(caller_lookup.next_step(self.R, {"last4": "0123", "dob": "a"}),
                         {"do": "found", "record": "c1", "verified": False})
        for answers in [{"last4": "0123", "dob": "b", "postcode": "p"}, {"last4": "9", "dob": "b", "postcode": "p"}]:
            self.assertEqual(caller_lookup.next_step(self.R, answers), {"do": "person"})

    def test_a_blank_answer_never_matches_a_blank_record(self):
        for blank in ("", None):
            self.assertEqual(caller_lookup.next_step(self.R, {"last4": "0789", "dob": blank}), {"do": "ask", "field": "postcode"})
            self.assertEqual(caller_lookup.next_step(self.R, {"last4": "0789", "dob": blank, "postcode": blank}), {"do": "person"})


if __name__ == "__main__":
    unittest.main()

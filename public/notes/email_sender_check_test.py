#!/usr/bin/env python3
"""Tests for email_sender_check.py. Keep both files in one folder: python3 email_sender_check_test.py"""
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import email_sender_check as c  # noqa: E402

ME = c.CUSTOMERS.__contains__


def ask(raw, **how):
    return c.check(raw, ME, **(how or {"server": c.SERVER}))["answer"]


def mail(sender="maya@riverside.example", results=None, extra=""):
    return c.sample(sender, results or c.dmarc("pass", c.RIVER), extra)


class Samples(unittest.TestCase):
    def test_counts(self):
        got = [(real, ask(raw)) for _, real, raw in c.SAMPLES]
        self.assertEqual(got.count((True, "matched")), 4)
        self.assertEqual(got.count((False, "matched")), 3)
        self.assertEqual((len([1 for r, _ in got if r]), len(got)), (11, 25))

    def test_windows_line_ends_change_nothing(self):
        for name, _, raw in c.SAMPLES:
            self.assertEqual(ask(raw), ask(raw.replace(b"\n", b"\r\n")), name)


class From(unittest.TestCase):
    def test_readable(self):
        for text in ("maya@riverside.example", "<maya@riverside.example>",
                     '"Rao, Maya (home) <x>" <maya@riverside.example>',
                     "=?utf-8?B?TWF5YQ==?= <maya@riverside.example>", "M\u00e4ya <maya@riverside.example>",
                     "Maya\n <maya@riverside.example>"):
            self.assertEqual(ask(mail(text)), "matched", text)

    def test_unclear(self):
        for text in ("", "<>", "maya", "maya@riverside", "maya@riverside.example, x@other.example",
                     "maya@riverside.example <x@other.example>", "<maya@riverside.example> <x@other.example>",
                     "<x@other.example> maya@riverside.example", "Team: maya@riverside.example;",
                     '"maya@riverside.example', '"maya"@riverside.example', "maya(x)@riverside.example",
                     "maya@@riverside.example", "maya@riverside.example.", ".maya@riverside.example",
                     "maya@[127.0.0.1]", "maya@riverside..example", "<maya@riverside.example>>",
                     "maya @riverside.example", "\u212aim@other.example", "a" * 65 + "@other.example"):
            self.assertEqual(ask(mail(text)), "second_check", text)

    def test_no_from_or_split_name(self):
        self.assertEqual(ask(b"To: x@shop.example\n\nFrom: maya@riverside.example"), "second_check")
        self.assertEqual(ask(mail().replace(b"\nFrom:", b"\nFrom :")), "second_check")
        self.assertEqual(ask(b"FROM: a@b.example\n" + mail()), "second_check")


class Results(unittest.TestCase):
    def one(self, value, sender="maya@riverside.example"):
        return ask(f"Authentication-Results: {value}\nFrom: {sender}\n\n".encode())

    def test_only_my_server(self):
        good = "dmarc=pass header.from=riverside.example"
        self.assertEqual(self.one(f"mx.shop.example; {good}"), "matched")
        self.assertEqual(self.one(f'"MX.shop.example" 1; {good}'), "matched")
        for name in ("mx.shop.example.other.example", "xmx.shop.example", "other", "", "(mx.shop.example)"):
            self.assertEqual(self.one(f"{name}; {good}"), "second_check", name)

    def test_values(self):
        tail = "header.from=riverside.example"
        for text in ("dmarc=fail " + tail, "dmarc=passed " + tail, "dmarc=bestguesspass " + tail,
                     "xdmarc=pass " + tail, "dmarc=pass", "dmarc=pass header.from=other.example",
                     f"dmarc=pass {tail} header.from=other.example", f"dmarc=fail {tail}; dmarc=pass {tail}",
                     f"spf=pass (dmarc=pass {tail})", f'spf=pass smtp.mailfrom="; dmarc=pass {tail};"@other.example',
                     f'spf=pass smtp.mailfrom="x; dmarc=pass {tail}', "none", "", "(" * 50):
            self.assertEqual(self.one("mx.shop.example; " + text), "second_check", text)
        self.assertEqual(self.one(f"mx.shop.example; dmarc=pass(p=NONE sp=(x) dis=NONE){tail}"), "matched")

    def test_microsoft_sample_has_no_server_name(self):
        # from learn.microsoft.com, "Email authentication in Microsoft 365", names shortened
        text = ("spf=pass (sender IP is 10.2.3.4)\n smtp.mailfrom=riverside.example; shop.example; dkim=none\n"
                " (message not signed) header.d=none; shop.example; dmarc=pass\n"
                " action=none header.from=riverside.example; compauth=pass reason=109")
        self.assertEqual(self.one(text), "second_check")
        for word in ("spf=pass", "mx.shop.example;", "mx.shop.example 1", " "):   # not a server name
            with self.assertRaises(ValueError):
                c.check(mail(), ME, server=word)

    def test_verdict_field(self):
        raw = b"From: maya@riverside.example\n\n"
        self.assertEqual(ask(raw, dmarc_verdict="PASS"), "matched")
        for word in ("GRAY", "FAIL", "PROCESSING_FAILED", "PASSED", " "):
            self.assertEqual(ask(raw, dmarc_verdict=word), "second_check", word)
        for how in ({}, {"server": "x", "dmarc_verdict": "PASS"}, {"server": ""}):
            with self.assertRaises(ValueError):
                c.check(raw, ME, **how)


class Broken(unittest.TestCase):
    def test_junk(self):
        for raw in (b"", b"\n", b"\n\n", b"\0", b"hello", b" x: y\n\n", b"\xff\xfe" * 99, b"From",
                    b"From:", b"\rFrom: maya@riverside.example\n\n", mail()[:40], b"\xef\xbb\xbf" + mail(),
                    mail(extra="X: a\rFrom: b@c.example\n"), mail(extra="not a header\n"), mail(extra="X: \0\n")):
            self.assertEqual(ask(raw), "second_check", raw[:40])

    def test_long(self):
        n = 5_000_000
        big = [b"a" * n, b"From: " + b"<" * n, b"From: " + b"(" * n, b'From: "' + b"\\" * n, b"a: b\n" * (n // 5),
               b"From: " + b"a@" * (n // 2), b"From: x\n" + b" \n" * (n // 2), b"\r\n" * n, b"From: " + b"a." * n]
        for size in (15_000, 19_000, 200_000):
            for bit in ("(", ")", '"', "\\", ";", "dmarc=pass ", "header.from=a ", "a.", "a-", "<", ","):
                text = bit * (size // len(bit))
                big += [mail(text), mail(results=text), mail(results=text + "; dmarc=pass header.from=a.example")]
        for raw in big:
            began = time.monotonic()
            self.assertEqual(ask(raw), "second_check", raw[:60])
            self.assertLess(time.monotonic() - began, 5)

    def test_long_body_is_fine(self):
        self.assertEqual(ask(mail() + b"x" * 5_000_000), "matched")

    def test_random_edits_never_crash_or_name_someone_else(self):
        rng = random.Random(7)
        bits = [b'"', b"(", b")", b"<", b">", b"\\", b";", b"\n", b"\r", b"\0", b",", b"@", b" ", b":", b"\xff"]
        fake = [raw for name, real, raw in c.SAMPLES if not real and ask(raw) != "matched"]
        for _ in range(20_000):
            raw = bytearray(rng.choice(fake))
            for _ in range(rng.randint(1, 3)):
                at = rng.randrange(len(raw))
                raw[at:at + rng.randint(0, 2)] = rng.choice(bits)
            got = c.check(bytes(raw), ME, server=c.SERVER)
            self.assertIn(got["answer"], ("matched", "second_check", "unknown"))
            if got["answer"] == "matched":
                self.assertIn(got["address"], c.CUSTOMERS)


class CommandLine(unittest.TestCase):
    def run_it(self, *args, data=None):
        return subprocess.run([sys.executable, os.path.join(HERE, "email_sender_check.py"), *args],
                              input=data, capture_output=True, timeout=60)

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            box, people = os.path.join(d, "a.eml"), os.path.join(d, "people.txt")
            with open(box, "wb") as f:
                f.write(mail() + b"x" * 1_000_000)
            for text, code in (("Maya@Riverside.example\n", 0), ("\ufeffmaya@riverside.example", 0), ("", 1),
                               ("x" * 1000 + "maya@riverside.example\n", 1), ("x" * 3_000_000, 1)):
                with open(people, "w", encoding="utf-8") as f:
                    f.write(text)
                got = self.run_it(box, "--customers", people, "--server", c.SERVER)
                self.assertEqual((got.returncode, got.stderr), (code, b""))
            got = self.run_it("-", "--customers", people, "--dmarc-verdict", "GRAY", data=mail())
            self.assertEqual(got.returncode, 1)
            got = self.run_it(os.path.join(d, "none"), "--customers", people, "--server", "x")
            self.assertIn(b"can't read", got.stderr)
            self.assertNotIn(b"Traceback", got.stderr + self.run_it().stderr)
            got = self.run_it(box, "--customers", people, "--server", "spf=pass")
            self.assertEqual((got.returncode, b"Traceback" in got.stderr), (2, False))


if __name__ == "__main__":
    unittest.main()

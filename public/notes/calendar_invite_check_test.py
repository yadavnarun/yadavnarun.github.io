"""Tests for calendar_invite_check.py. Keep both files in one folder. Stays on 127.0.0.1.

    python3 calendar_invite_check_test.py
"""
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calendar_invite_check as c  # noqa: E402

TOOL = os.path.join(HERE, "calendar_invite_check.py")
ONE = {"attendees": [{"email": "lee@example.com"}]}


def codes(method, url, body):
    return [code for code, _ in c.check(method, url, body)[2]]


class Rules(unittest.TestCase):
    def test_table(self):
        event = c.BASE + "/abc"
        rows = [
            ("POST", c.BASE, ONE, ["NOT_SET"]),
            ("POST", c.BASE + "?sendUpdates=all", ONE, []),
            ("POST", c.BASE + "?sendUpdates=externalOnly", ONE, ["EXTERNAL_ONLY"]),
            ("POST", c.BASE + "?sendUpdates=none", ONE, ["NONE"]),
            ("POST", c.BASE + "?sendUpdates=All", ONE, ["BAD_VALUE"]),
            ("POST", c.BASE + "?sendUpdates=", ONE, ["BAD_VALUE"]),
            ("POST", c.BASE + "?sendUpdates=true", ONE, ["BAD_VALUE"]),
            ("POST", c.BASE + "?sendNotifications=true", ONE, ["NOT_SET"]),
            ("POST", c.BASE, {**ONE, "sendUpdates": "all"}, ["WRONG_PLACE", "NOT_SET"]),
            ("POST", c.BASE + "?sendUpdates=all", {}, ["NO_GUESTS"]),
            ("POST", c.BASE, {"attendees": []}, ["NO_GUESTS"]),
            ("POST", c.BASE + "?sendUpdates=all", {"attendees": [{"displayName": "Lee"}]}, ["BAD_GUEST"]),
            ("POST", c.BASE + "?sendUpdates=all", {"attendees": ["lee@example.com"]}, ["BAD_GUEST"]),
            ("POST", c.BASE + "/import", ONE, ["IMPORT"]),
            ("POST", c.BASE + "/quickAdd?text=hi", None, ["NOT_SET"]),
            ("POST", event + "/move?destination=x&sendUpdates=all", None, []),
            ("PUT", event + "?sendUpdates=all", ONE, []),
            ("PUT", event + "?sendUpdates=all", {"summary": "x"}, ["NO_GUESTS"]),
            ("PATCH", event, {"summary": "x"}, ["NOT_SET"]),
            ("PATCH", event + "?sendUpdates=all", ONE, ["REPLACES_GUESTS"]),
            ("PATCH", event + "?sendUpdates=all", {"summary": "x"}, []),
            ("DELETE", event, None, ["NOT_SET"]),
            ("DELETE", event + "?sendUpdates=all", None, []),
        ]
        for method, url, body, want in rows:
            with self.subTest(method=method, url=url, body=body):
                self.assertEqual(codes(method, url, body), want)

    def test_email_in_the_text_is_pointed_out(self):
        text = c.check("POST", c.BASE, {"description": "Customer: lee@example.com"})[2][0][1]
        self.assertIn("invites nobody", text)
        self.assertNotIn("lee@", text)

    def test_unreadable(self):
        for method, url, body in [("GET", c.BASE, None), ("POST", "https://example.com/x", {}),
                                  ("POST", c.BASE, []), ("POST", c.BASE, {"attendees": "lee"}),
                                  ("POST", c.BASE, {"attendees": [{}] * 1001}), (1, c.BASE, {})]:
            with self.subTest(method=method, url=url):
                with self.assertRaises(c.Unreadable):
                    c.check(method, url, body)


class CommandLine(unittest.TestCase):
    def run_tool(self, *args, stdin=b""):
        done = subprocess.run([sys.executable, TOOL, *args], input=stdin, capture_output=True, timeout=30)
        return done.returncode, done.stdout.decode(), done.stderr.decode()

    def test_exit_codes(self):
        good = json.dumps({"method": "POST", "url": c.BASE + "?sendUpdates=all", "body": ONE}).encode()
        bad = json.dumps({"method": "POST", "url": c.BASE, "body": ONE}).encode()
        self.assertEqual(self.run_tool("check", "-", stdin=good)[0], 0)
        self.assertEqual(self.run_tool("check", "-", stdin=bad)[0], 1)
        for raw in (b"", b"{", b"[]", b"\xff\xfe", b"[" * 200000, b" " * 1_000_001):
            code, _, err = self.run_tool("check", "-", stdin=raw)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)
        self.assertEqual(self.run_tool("check", "/no/such/file")[0], 2)
        self.assertEqual(self.run_tool("demo")[0], 1)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "request.json")
            with open(path, "w") as handle:
                json.dump({"method": "POST", "url": c.BASE, "body": ONE}, handle)
            self.assertIn("NOT_SET", self.run_tool("check", path)[1])


class Server(unittest.TestCase):
    def test_stand_in(self):
        tool = subprocess.Popen([sys.executable, TOOL, "serve", "--port", "0"], stdout=subprocess.PIPE)
        try:
            port = int(re.search(rb":(\d+) ", tool.stdout.readline()).group(1))
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            path = "/calendar/v3/calendars/primary/events"
            conn.request("POST", path, json.dumps(ONE), {"Authorization": "Bearer secret-token"})
            reply = conn.getresponse()
            self.assertEqual(reply.status, 200)
            self.assertEqual(json.loads(reply.read())["id"], "standin1")
            seen = tool.stdout.readline() + tool.stdout.readline()
            self.assertIn(b"NOT_SET", seen)
            self.assertNotIn(b"secret-token", seen)
            self.assertNotIn(b"lee@", seen)
            conn.close()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("DELETE", path + "/abc?sendUpdates=all")
            reply = conn.getresponse()
            self.assertEqual((reply.status, reply.read()), (204, b""))
            conn.close()
            for size in ("9999999", "-5", "abc"):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.putrequest("POST", path)
                conn.putheader("Content-Length", size)
                conn.endheaders()
                self.assertEqual(conn.getresponse().status, 400)
                conn.close()
        finally:
            tool.terminate()
            tool.wait(10)
            tool.stdout.close()


if __name__ == "__main__":
    unittest.main()

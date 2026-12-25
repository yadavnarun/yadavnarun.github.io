#!/usr/bin/env python3
"""Stale-message guard: what an agent may do with messages that arrive after an outage.

    python3 stale-message-guard.py          runs the demo and the checks

Python 3.9+, standard library only. The demo server listens on 127.0.0.1, the clock is fake,
the messages are made up, and nothing is sent anywhere.

For every conversation the guard gives ONE decision, about the newest message:
    answer      fresh enough, let the agent reply (older unanswered messages come along as context)
    ask_first   old, but you may still write: say you were offline and ask if it still matters
    person      too old, no usable time, older than your last reply, or a person already has this chat
In ask_first and person the agent must not run tools (refund, cancel, book).

To use it: call receive() in your webhook and answer 200 only after it returns, run decide()
every few seconds, call done() after sending, and show unfinished() to a person after a crash.
"""
import json
import os
import sqlite3
import tempfile
import threading
import urllib.error
import urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MIN, HOUR, DAY = 60, 3600, 86400
# channel: (answer up to this age, ask_first up to this age). My starting values, not a standard.
# The upper limit for messenger and whatsapp is Meta's 24 hour reply window minus 10 minutes.
LIMITS = {
    "email": (1 * DAY, 7 * DAY),
    "messenger": (30 * MIN, DAY - 10 * MIN),
    "sms": (30 * MIN, 1 * DAY),
    "whatsapp": (30 * MIN, DAY - 10 * MIN),
}
SETTLE = 60           # wait until a conversation has been quiet for this long
CLOCK_SKEW = 5 * MIN  # a message from further in the future than this has a broken time


class Guard:
    def __init__(self, path, clock):
        self.clock, self.lock = clock, threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute("""CREATE TABLE IF NOT EXISTS msg(channel TEXT, id TEXT, conv TEXT, sent REAL,
            got REAL, text TEXT, state TEXT DEFAULT 'new', PRIMARY KEY(channel, id))""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS replied(channel TEXT, conv TEXT, upto REAL,
            PRIMARY KEY(channel, conv))""")

    def receive(self, channel, conv, msg_id, sent, text):
        """Save first. `sent` is when the CUSTOMER wrote (unix seconds), never when it reached you."""
        if channel not in LIMITS or not msg_id or not conv:
            raise ValueError("unknown channel, or no message id or conversation id")
        ok = type(sent) in (int, float) and 0 < sent <= self.clock() + CLOCK_SKEW
        with self.lock:
            new = self.db.execute("INSERT OR IGNORE INTO msg(channel,id,conv,sent,got,text) VALUES(?,?,?,?,?,?)",
                                  (channel, str(msg_id), str(conv), sent if ok else None,
                                   self.clock(), str(text).encode("utf-8", "replace").decode())).rowcount
        return "saved" if new else "duplicate"

    def replied(self, channel, conv, upto):
        """Somebody (a colleague, during the outage) already answered everything up to this time."""
        with self.lock:
            self._replied(channel, conv, upto)

    def _replied(self, channel, conv, upto):
        self.db.execute("""INSERT INTO replied VALUES(?,?,?) ON CONFLICT(channel,conv)
            DO UPDATE SET upto=max(upto, excluded.upto)""", (channel, conv, upto))

    def decide(self):
        now, out = self.clock(), []
        with self.lock:
            quiet = self.db.execute("""SELECT channel, conv FROM msg WHERE state='new'
                GROUP BY channel, conv HAVING max(got) <= ? ORDER BY min(rowid)""", (now - SETTLE,)).fetchall()
            for channel, conv in quiet:
                rows = self.db.execute("""SELECT id, sent, text FROM msg WHERE state='new' AND channel=?
                    AND conv=? ORDER BY sent, rowid""", (channel, conv)).fetchall()
                upto = self.db.execute("SELECT max(upto) FROM replied WHERE channel=? AND conv=?",
                                       (channel, conv)).fetchone()[0]
                taken = self.db.execute("SELECT 1 FROM msg WHERE state='person' AND channel=? AND conv=?",
                                        (channel, conv)).fetchone()
                newest, (fresh, window) = rows[-1], LIMITS[channel]
                if any(r[1] is None for r in rows):
                    do, why = "person", "no usable time"
                elif taken:
                    do, why = "person", "a person has this chat"
                elif upto is not None and newest[1] <= upto:
                    do, why = "person", "older than the last reply"
                elif now - newest[1] <= fresh:
                    do, why = "answer", "fresh"
                elif now - newest[1] <= window:
                    do, why = "ask_first", "stale"
                else:
                    do, why = "person", "too old"
                ids = [r[0] for r in rows]
                self.db.executemany("UPDATE msg SET state=? WHERE channel=? AND id=?", [(do, channel, i) for i in ids])
                out.append({"do": do, "why": why, "channel": channel, "conv": conv, "ids": ids, "text": newest[2],
                            "context": [r[2] for r in rows[:-1]], "newest": newest[1]})
        return out

    def done(self, d):
        """Call after the reply went out, or after the person took it."""
        with self.lock:
            self.db.executemany("UPDATE msg SET state='done' WHERE channel=? AND id=?",
                                [(d["channel"], i) for i in d["ids"]])
            if d["do"] != "person":
                self._replied(d["channel"], d["conv"], d["newest"])

    def unfinished(self):
        """Decided, never finished. After a crash nobody knows if these went out: show them to a person."""
        with self.lock:
            return self.db.execute("SELECT channel, conv, id, state FROM msg WHERE state NOT IN ('new','done')").fetchall()


def serve(guard):
    class Hook(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 1_000_000:
                    raise ValueError("bad size")
                m = json.loads(self.rfile.read(size))
                code, body = 200, guard.receive(m["channel"], m["conv"], m["id"], m.get("sent"), m.get("text", ""))
            except (ValueError, KeyError, TypeError) as e:
                code, body = 400, type(e).__name__
            except sqlite3.Error:
                code, body = 503, "not saved"      # not 200, so the provider tries again
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        request_queue_size = 128                   # the default is 5: a backlog landing at once gets refused

    server = Server(("127.0.0.1", 0), Hook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def demo(folder):
    now, passed = [1_800_000_000.0], []
    clock = lambda: now[0]

    def check(name, ok):
        if not ok:
            raise SystemExit(f"FAILED: {name}")
        passed.append(name)

    guard = Guard(os.path.join(folder, "guard.db"), clock)
    server = serve(guard)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # ignore any proxy setting

    def post(channel, conv, msg_id, age, text):
        body = {"channel": channel, "conv": conv, "id": msg_id, "text": text}
        if age is not None:
            body["sent"] = now[0] - age
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/", json.dumps(body).encode())
        try:
            return opener.open(request, timeout=10).read().decode()
        except urllib.error.HTTPError as e:
            return str(e.code)

    # The agent is back. The backlog lands at once, out of order, some of it twice.
    backlog = [
        ("whatsapp", "Asha", "w3", 4 * MIN, "hello??"),
        ("whatsapp", "Asha", "w1", 110 * MIN, "Is my table for tonight confirmed?"),
        ("whatsapp", "Asha", "w2", 95 * MIN, "It's for 6 people"),
        ("whatsapp", "Asha", "w1", 110 * MIN, "Is my table for tonight confirmed?"),
        ("whatsapp", "Ben", "w4", 100 * MIN, "Can you hold the blue one for me?"),
        ("whatsapp", "Ben", "w4", 100 * MIN, "Can you hold the blue one for me?"),
        ("whatsapp", "Chen", "w5", 49 * HOUR, "Please cancel tomorrow's visit"),
        ("sms", "Dina", "s1", 70 * MIN, "What time do you close?"),
        ("email", "Eli", "e1", 10 * HOUR, "Could you resend my invoice?"),
        ("sms", "Fay", "s2", None, "Is anyone there?"),
    ]
    guard.replied("sms", "Dina", now[0] - 60 * MIN)     # a colleague texted Dina back by hand
    results = [post(*m) for m in backlog]
    check("nothing is decided while messages are still landing", guard.decide() == [])
    now[0] += SETTLE
    decisions = guard.decide()

    print(f"{len(backlog)} deliveries, {results.count('duplicate')} duplicates, {len(decisions)} conversations\n")
    print(f"{'who':<6}{'channel':<10}{'do':<11}{'why':<27}newest message")
    for d in decisions:
        print(f"{d['conv']:<6}{d['channel']:<10}{d['do']:<11}{d['why']:<27}{d['text']}")
    n = Counter(d["do"] for d in decisions)
    print(f"\none reply per delivery: {len(backlog)} replies")
    print(f"with the guard: {n['answer']} answered, {n['ask_first']} asked first, {n['person']} for a person\n")

    by = {d["conv"]: d for d in decisions}
    check("one decision per conversation", len(by) == len(decisions) == 6)
    check("newest wins, older ones come as context", by["Asha"]["text"] == "hello??" and
          by["Asha"]["context"] == ["Is my table for tonight confirmed?", "It's for 6 people"])
    check("stale but still inside the window: ask first", by["Ben"]["do"] == "ask_first")
    check("two days old: person", by["Chen"]["why"] == "too old")
    check("a colleague already replied: person", by["Dina"]["why"] == "older than the last reply")
    check("ten hours is fine for email: answer", by["Eli"]["do"] == "answer")
    check("no time on the message: person", by["Fay"]["why"] == "no usable time")

    # Crash: Asha's reply went out, everything else was decided and never finished.
    guard.done(by["Asha"])
    server.shutdown()
    server.server_close()
    guard.db.close()
    guard = Guard(os.path.join(folder, "guard.db"), clock)
    server = serve(guard)
    check("after a restart, unfinished work is listed", len(guard.unfinished()) == 5)
    check("after a restart, a repeat is still a duplicate", post(*backlog[0]) == "duplicate")
    for d in decisions:
        guard.done(d)
    now[0] += SETTLE
    check("nothing is decided twice", guard.decide() == [] and guard.unfinished() == [])

    post("whatsapp", "Asha", "w0", 115 * MIN, "Hi, quick question")
    now[0] += SETTLE
    check("an older message after your reply: person",
          [d["why"] for d in guard.decide()] == ["older than the last reply"])
    post("whatsapp", "Asha", "w9", 5, "Are you there?")
    now[0] += SETTLE
    check("a fresh message while a person still has the chat: person",
          [d["why"] for d in guard.decide()] == ["a person has this chat"])

    codes = []
    crowd = [threading.Thread(target=lambda: codes.append(post("sms", "Gus", "s9", 5, "hi"))) for _ in range(20)]
    for t in crowd:
        t.start()
    for t in crowd:
        t.join()
    check("20 copies at the same moment: saved once", Counter(codes) == {"saved": 1, "duplicate": 19})
    now[0] += SETTLE
    check("20 copies: one decision", len(guard.decide()) == 1)

    for channel, (fresh, window) in LIMITS.items():
        for age, want in ((fresh, "answer"), (fresh + 1, "ask_first"), (window, "ask_first"), (window + 1, "person")):
            post(channel, f"limit{age}", f"limit{age}", age - SETTLE, "at the limit")
            now[0] += SETTLE
            check(f"{channel}, {age} s old: {want}", [d["do"] for d in guard.decide()] == [want])

    post("whatsapp", "Hal", "f1", -2 * HOUR, "from the future")
    now[0] += SETTLE
    check("a time two hours ahead: person", [d["why"] for d in guard.decide()] == ["no usable time"])
    check("an unknown channel is refused", post("fax", "Ida", "x1", 5, "hi") == "400")
    check("half an emoji in the text: still saved", post("sms", "Ida", "x2", 5, "hi \ud83d") == "saved")
    guard.db.close()
    check("database gone: 503, never 200", post("sms", "Jon", "s10", 5, "hi") == "503")
    server.shutdown()
    server.server_close()
    print(f"{len(passed)} checks passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        demo(tmp)

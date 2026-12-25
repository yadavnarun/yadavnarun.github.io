#!/usr/bin/env python3
"""Fail the build when customer text shows up in outgoing trace data.

    from trace_canary import Collector

    with Collector() as c:
        ...point your trace exporter at c.url, run your agent with c.marker("user")
           and friends in the messages, tool arguments, tool results and errors, flush...
    c.check()

check() raises AssertionError when a marker is found, and also when no trace arrived or a
body couldn't be read, because an empty collector would pass for the wrong reason.

Run this file on its own for a self-test: python trace_canary.py
Python 3.9+, standard library only. zstd bodies (LangSmith's client sends them when the
server offers it) need Python 3.14 or the zstandard package.
"""
import base64
import gzip
import json
import secrets
import threading
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIMIT = 50_000_000      # bytes of unpacked trace data, for one whole test


def unpack(body, encoding, room=LIMIT):
    """The plain bytes. Raises when the body is cut short, too large or in a format we
    don't know, so that nothing passes unread."""
    if encoding in ("", "identity"):
        if len(body) > room:
            raise ValueError("too much trace data for this test")
        return body
    if encoding in ("gzip", "deflate"):
        def new():
            return zlib.decompressobj(zlib.MAX_WBITS | 32)      # reads both
    elif encoding == "zstd":
        try:
            from compression.zstd import ZstdDecompressor as new
        except ImportError:
            import zstandard

            def new():
                return zstandard.ZstdDecompressor().decompressobj()
    else:
        raise ValueError(f"unknown content-encoding {encoding!r}")
    parts, at, size = [], 0, 0
    while at < len(body):           # one body can hold several compressed parts
        d = new()
        while not d.eof:
            piece = body[at:at + 1024]      # small steps, so a tiny body can't fill the memory
            if not piece:
                raise ValueError("body is cut short")
            parts.append(d.decompress(piece))
            at += len(piece)
            size += len(parts[-1])
            if size > room:
                raise ValueError("too much trace data for this test")
        at -= len(d.unused_data)
    return b"".join(parts)


class Collector:
    """A trace backend on 127.0.0.1 that accepts anything and remembers it."""

    def __init__(self, replies=None):
        # replies: {"/v1/chat/completions": [first answer, second answer]} lets the same
        # server play the model. Those requests aren't traces, so they aren't checked.
        self.markers, self.bodies, self.unreadable = {}, [], []
        self.replies = {path: list(answers) for path, answers in (replies or {}).items()}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
                    body = b""
                    while size := int(self.rfile.readline().split(b";")[0], 16):
                        body += self.rfile.read(size)
                        self.rfile.readline()
                    self.rfile.readline()
                else:
                    length = int(self.headers.get("Content-Length", 0))
                    if length > LIMIT:
                        outer.unreadable.append(f"{self.path}: too much trace data for this test")
                        self.close_connection = True
                        return self.reply(status=413)
                    body = self.rfile.read(length)
                if self.path in outer.replies:
                    answers = outer.replies[self.path]
                    if not answers:
                        return self.reply(b'{"error": {"message": "no replies left"}}', 400)
                    return self.reply(json.dumps(answers.pop(0)).encode())
                try:
                    encoding = self.headers.get("Content-Encoding", "").strip().lower()
                    room = LIMIT - sum(len(b) for _, b in outer.bodies)
                    if data := unpack(body, encoding, room):
                        outer.bodies.append((self.path, data))
                except Exception as e:
                    outer.unreadable.append(f"{self.path}: {e}")
                self.reply()

            def reply(self, data=b"{}", status=200):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_PUT = do_PATCH = do_POST
            do_GET = reply

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def marker(self, name):
        """A random word to plant. One name per place, so a failure says where from."""
        return self.markers.setdefault(name, "CANARY" + secrets.token_hex(6))

    def leaks(self):
        found = set()
        for path, body in self.bodies:
            for name, word in self.markers.items():
                plain = word.encode()
                # base64 of the word at each of the 3 possible offsets, edges trimmed
                coded = [base64.b64encode(b"\0" * i + plain)[4 if i else 0:-4] for i in range(3)]
                if any(form in body for form in [plain, *coded]):
                    found.add((name, path))
        return sorted(found)

    def check(self):
        assert self.markers, "no markers were planted, so this test checks nothing"
        assert not self.unreadable, f"couldn't read: {self.unreadable}"
        assert self.bodies, "no trace arrived, so this test checks nothing"
        assert not self.leaks(), f"customer text in trace data: {self.leaks()}"


def self_test():
    def outcome(send):
        with Collector() as c:
            send(c)
        try:
            c.check()
            return "passes"
        except AssertionError as e:
            return "fails: " + str(e).split(":")[0].split(",")[0]

    def post(c, body, encoding=""):
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            urllib.request.Request(c.url + "/v1/traces", data=body,
                                   headers={"Content-Encoding": encoding}), timeout=5).read()

    def b64(c, pad):
        return base64.b64encode(b"x" * pad + f"hi {c.marker('user')} there".encode())

    tests = {
        "marker in JSON": (lambda c: post(c, json.dumps({"input": c.marker("user")}).encode()), "customer"),
        "marker in gzip": (lambda c: post(c, gzip.compress(c.marker("user").encode()), "gzip"), "customer"),
        "marker in 2nd gzip part": (lambda c: post(c, gzip.compress(b"{}") + gzip.compress(c.marker("user").encode()), "gzip"), "customer"),
        "gzip cut short": (lambda c: (c.marker("user"), post(c, gzip.compress(b"{}")[:-9], "gzip")), "couldn't read"),
        "too much data": (lambda c: (c.marker("user"), post(c, gzip.compress(b" " * (LIMIT + 1)), "gzip")), "couldn't read"),
        "empty body": (lambda c: (c.marker("user"), post(c, b"")), "no trace arrived"),
        "marker in base64, offset 0": (lambda c: post(c, b64(c, 0)), "customer"),
        "marker in base64, offset 1": (lambda c: post(c, b64(c, 1)), "customer"),
        "marker in base64, offset 2": (lambda c: post(c, b64(c, 2)), "customer"),
        "clean trace": (lambda c: (c.marker("user"), post(c, b'{"tokens": 12}')), "passes"),
        "nothing sent": (lambda c: c.marker("user"), "no trace arrived"),
        "no marker planted": (lambda c: post(c, b"{}"), "no markers"),
        "unknown encoding": (lambda c: (c.marker("user"), post(c, b"??", "br")), "couldn't read"),
    }
    ok = True
    for name, (send, expected) in tests.items():
        got = outcome(send)
        good = expected in got
        ok &= good
        print(f"{'ok ' if good else 'BAD'}  {name:<27} {got}")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if self_test() else 1)

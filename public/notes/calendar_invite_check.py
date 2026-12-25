#!/usr/bin/env python3
"""Will Google Calendar email the guests? Checks the request your agent sends.

    python3 calendar_invite_check.py demo                 made-up requests, to see the output
    python3 calendar_invite_check.py check request.json   one saved request, "-" reads stdin
    python3 calendar_invite_check.py serve --port 8765    stand-in server on 127.0.0.1

request.json: {"method": "POST", "url": "https://www.googleapis.com/calendar/v3/...", "body": {...}}

It reads the request and nothing else. It never contacts Google, never forwards a
request, and never prints headers, tokens or guest addresses. The stand-in server
only listens on 127.0.0.1 and answers with a fake event.

Rules come from Google's Calendar API reference as read on 26 December 2026. They say
what Google documents, not what arrived in anybody's inbox.

Exit code: 0 nothing flagged, 1 flagged, 2 could not read the request.
Standard library only, Python 3.9 or newer.
"""
import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

MAX_BYTES = 1_000_000
MAX_GUESTS = 1000
VALUES = ("all", "externalOnly", "none")
EMAIL = re.compile(r"[^\s@<>,;:\"()]{1,64}@[^\s@<>,;:\"()]{1,190}\.[A-Za-z]{2,24}")
PATH = re.compile(r"/calendars/[^/]+/events(?:/([^/]+))?(?:/([^/]+))?/?$")


class Unreadable(Exception):
    pass


def what_call(method, path):
    match = PATH.search(path)
    if not match:
        raise Unreadable("not a Google Calendar events request")
    first, second = match.groups()
    if method == "POST":
        if first is None:
            return "insert"
        if second is None and first in ("quickAdd", "import"):
            return first
        if second == "move":
            return "move"
    if first and second is None and method in ("PUT", "PATCH", "DELETE"):
        return {"PUT": "update", "PATCH": "patch", "DELETE": "delete"}[method]
    raise Unreadable("this method and path don't write an event")


def check(method, url, body):
    """Return (call, facts, problems). problems is a list of (code, text)."""
    if not isinstance(method, str) or not isinstance(url, str):
        raise Unreadable("method and url must be text")
    parts = urlsplit(url)
    call = what_call(method.upper(), parts.path)
    body = {} if body is None else body
    if not isinstance(body, dict):
        raise Unreadable("body must be a JSON object")
    query = parse_qs(parts.query, keep_blank_values=True)
    setting = query.get("sendUpdates", [None])[-1]
    problems = []

    guests = body.get("attendees")
    listed = guests is not None
    guests = guests or []
    if not isinstance(guests, list):
        raise Unreadable("attendees must be a list")
    if len(guests) > MAX_GUESTS:
        raise Unreadable(f"more than {MAX_GUESTS} attendees, not checking that")
    emails = [g.get("email") if isinstance(g, dict) else None for g in guests]
    good = [e.strip().lower() for e in emails if isinstance(e, str) and EMAIL.fullmatch(e.strip())]
    gmail = sum(e.endswith(("@gmail.com", "@googlemail.com")) for e in good)

    if len(good) < len(guests):
        problems.append(("BAD_GUEST", f"{len(guests) - len(good)} of {len(guests)} attendees "
                         "have no usable email address"))
    if call == "insert" and not guests:
        text = " ".join(str(body.get(k, "")) for k in ("summary", "description", "location"))
        extra = ". There is an email address in the event text, which invites nobody" \
            if EMAIL.search(text[:20000]) else ""
        problems.append(("NO_GUESTS", "no attendees, so there is nobody to invite" + extra))
    if call == "update" and not guests:
        problems.append(("NO_GUESTS", "a PUT replaces the entire event, and this one lists no attendees"))
    if call == "patch" and listed:
        problems.append(("REPLACES_GUESTS", "a patch replaces the whole guest list. "
                         f"After this one it has {len(guests)}"))
    if "sendUpdates" in body or "sendNotifications" in body:
        problems.append(("WRONG_PLACE", "the notification setting is in the JSON body. "
                         "It's a query parameter, so it belongs in the URL"))

    if call == "import":
        problems.append(("IMPORT", "events.import adds a copy to a calendar. Google says the "
                         "attendee gets no invitation email"))
    elif guests or call != "insert":
        if setting is None:
            text = "only the deprecated sendNotifications is set. Google says to use sendUpdates" \
                if "sendNotifications" in query else "no sendUpdates in the URL. Documented default: " \
                "externalOnly, so guests on Google Calendar get no email"
            problems.append(("NOT_SET", text))
        elif setting not in VALUES:
            problems.append(("BAD_VALUE", f"sendUpdates={setting[:30]!r} is not one of "
                             + ", ".join(VALUES)))
        elif setting == "externalOnly":
            problems.append(("EXTERNAL_ONLY", "guests on Google Calendar get no email"))
        elif setting == "none":
            problems.append(("NONE", "no guest gets an email"))

    facts = f"guests: {len(guests)}" if listed or call == "insert" else "guests: not in this request"
    if good:
        facts += f" ({gmail} on gmail.com, {len(good) - gmail} the address doesn't tell)"
    return call, facts, problems


def report(name, method, url, body):
    call, facts, problems = check(method, url, body)
    print(f"{name}: events.{call}, {facts}, flagged: {len(problems)}")
    for code, text in problems:
        print(f"  {code}: {text}")
    if not problems:
        print("  asks Google to email all guests")
    return bool(problems)


def parse(raw):
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise Unreadable("not valid JSON") from None


def load(path):
    if path == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise Unreadable("file is over 1 MB")
    data = parse(raw)
    if not isinstance(data, dict) or "url" not in data:
        raise Unreadable('need {"method": ..., "url": ..., "body": {...}}')
    return data.get("method", "POST"), data["url"], data.get("body")


class StandIn(BaseHTTPRequestHandler):
    timeout = 10
    flagged = False

    def answer(self, status, data):
        out = b"" if data is None else json.dumps(data).encode()
        self.send_response(status)
        if data is not None:
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def handle_write(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if self.headers.get("Transfer-Encoding") or not 0 <= size <= MAX_BYTES:
                raise Unreadable("body needs a Content-Length of 1 MB or less")
            raw = self.rfile.read(size)
            body = parse(raw) if raw else None
            if report("request", self.command, self.path, body):
                StandIn.flagged = True
        except (Unreadable, ValueError) as problem:
            StandIn.flagged = True
            self.close_connection = True
            print(f"request: could not read it: {problem}")
            return self.answer(400, {"error": {"code": 400, "message": str(problem)}})
        finally:
            sys.stdout.flush()
        if self.command == "DELETE":
            return self.answer(204, None)
        return self.answer(200, {**(body or {}), "kind": "calendar#event", "id": "standin1",
                                 "status": "confirmed", "htmlLink": "http://127.0.0.1/stand-in"})

    do_POST = do_PUT = do_PATCH = do_DELETE = handle_write

    def log_message(self, *args):
        pass


def serve(port):
    server = HTTPServer(("127.0.0.1", port), StandIn)
    print(f"stand-in calendar on http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 1 if StandIn.flagged else 0


BASE = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
GUESTS = {"attendees": [{"email": "sam@gmail.com"}, {"email": "lee@example.com"}]}
DEMO = [
    ("the usual one", "POST", BASE, GUESTS),
    ("in the body", "POST", BASE, {**GUESTS, "sendUpdates": "all"}),
    ("email in the notes", "POST", BASE + "?sendUpdates=all",
     {"summary": "Demo call", "description": "Customer: sam@gmail.com"}),
    ("cancellation", "DELETE", BASE + "/abc123", None),
    ("asks for everyone", "POST", BASE + "?sendUpdates=all", GUESTS),
]


def main():
    parser = argparse.ArgumentParser(description="Will Google Calendar email the guests?")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo")
    commands.add_parser("check").add_argument("file")
    commands.add_parser("serve").add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            return serve(args.port)
        if args.command == "demo":
            return int(any([report(*item) for item in DEMO]))
        return int(report("request", *load(args.file)))
    except (Unreadable, OSError, OverflowError, ValueError) as problem:
        print(f"could not read it: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

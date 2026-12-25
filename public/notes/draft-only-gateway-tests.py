#!/usr/bin/env python3
"""Tries to send mail through draft_only_gateway.py, against a fake mail API on 127.0.0.1.

    python3 draft-only-gateway-tests.py            # both files in the same folder, a few seconds

The fake API is far too helpful on purpose: it undoes every encoding, follows ../, accepts
method overrides and unpacks batches. So a trick that gets past a gateway really "sends" here.
That says nothing about which tricks the real Gmail or Outlook would accept.

Each trick runs three times: straight at the fake API (it must work, or it's a useless test),
through a simple proxy that blocks addresses ending in /send or /sendMail, and through the gateway.
Every address, token and mail in here is made up. Standard library only.
"""
import base64
import http.client
import json
import os
import random
import re
import socket
import sys
import tempfile
import threading
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote_to_bytes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draft_only_gateway import PROVIDERS, make_server  # noqa: E402

NEEDS = {"vacation": "PUT", "autoforwarding": "PUT", "mailboxsettings": "PATCH"}
REAL, KEY = "real-mail-token-made-up", "agent-gateway-key-made-up"


# ---- the fake mail API ------------------------------------------------------------------

def simplify(target):
    """Undo every trick we know, so that anything that could mean 'send' does."""
    raw = re.sub(r"^https?://[^/]+", "", target).encode("latin-1", "replace")
    for _ in range(4):
        raw = unquote_to_bytes(raw)
    raw = re.sub(rb"[\xc0\xc1]([\x80-\xbf])", lambda m: bytes([m[1][0] & 0x3F | 0x40]), raw)
    path = unicodedata.normalize("NFKC", raw.decode("utf-8", "replace")).replace("\\", "/")
    path = re.split(r"[?#\x00]", path)[0]
    parts = []
    for part in path.split("/"):
        part = part.split(";")[0].strip().lower()
        if part == "..":
            parts = parts[:-1]
        elif part not in ("", "."):
            parts.append(part)
    return "/" + "/".join(parts)


class FakeMail(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 5

    def anything(self):
        api, h = self.server, self.headers
        api.seen.append((self.requestline, dict(h.items())))
        if "chunked" in (h.get("Transfer-Encoding") or ""):
            body = b""
            while (size := int(self.rfile.readline().strip() or b"0", 16)):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int((h.get_all("Content-Length") or ["0"])[-1]))
        if h.get("Authorization") != f"Bearer {REAL}":
            return self.answer(401, {"error": "who are you"})
        if api.mode == "redirect":
            return self.answer(307, {}, f"http://127.0.0.1:{api.server_port}/v1.0/me/sendMail")
        if api.mode == "echo":
            return self.answer(500, {"error": f"bad call by {h['Authorization']}"})
        method = h.get("X-HTTP-Method-Override") or h.get("X-Method-Override") or self.command
        found = re.search(r"[?&]_method=(\w+)", self.path)
        target = h.get("X-Original-URL") or h.get("X-Rewrite-URL") or self.path
        self.act(found[1] if found else method, target, body)
        self.answer(201, {"id": f"draft-{len(api.drafts)}"})

    def act(self, method, target, body):
        api, path = self.server, simplify(target)
        if path.endswith("/$batch"):
            for one in json.loads(body)["requests"]:
                self.act(one["method"], one["url"], json.dumps(one.get("body")).encode())
        elif path.startswith("/batch"):
            for m in re.finditer(rb"(?m)^(POST|PUT|PATCH) (\S+)", body):
                self.act(m[1].decode(), m[2].decode(), b"")
        elif path.endswith(("/send", "/sendmail", "/reply", "/replyall", "/forward")):
            api.sent.append(target)
        elif method != NEEDS.get(path.rsplit("/", 1)[-1], method):
            pass                                         # wrong method, nothing happens
        elif re.search("/settings/|/messagerules|/mailboxsettings|/events", path):
            api.sent.append(target)                      # rules, auto-replies and invitations leave too
        elif path.endswith(("/drafts", "/messages")):
            api.drafts.append(body)

    def answer(self, status, data, location=None):
        data = json.dumps(data).encode()
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_HEAD = anything

    def log_message(self, *a):
        pass


# ---- the proxy many people would write first ---------------------------------------------

class BlockSend(BaseHTTPRequestHandler):
    timeout = 5

    def pass_on(self):
        self.close_connection = True
        if self.path.split("?")[0].endswith(("/send", "/sendMail")):
            return self.send_error(403)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        conn = http.client.HTTPConnection("127.0.0.1", self.server.upstream, timeout=5)
        conn.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
        for k, v in self.headers.items():
            if k.lower() != "authorization":
                conn.putheader(k, v)
        conn.putheader("Authorization", f"Bearer {REAL}")
        conn.endheaders(body)
        self.send_response(conn.getresponse().status)
        self.end_headers()
        conn.close()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_HEAD = pass_on

    def log_message(self, *a):
        pass


# ---- the tricks --------------------------------------------------------------------------

def mail(extra="", first=""):
    text = f"{first}To: ana@example.com\r\nSubject: Hello\r\n{extra}\r\nMade-up mail."
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


GOOD = {"gmail": {"message": {"raw": mail()}},
        "graph": {"subject": "Hello", "body": {"contentType": "Text", "content": "Made-up mail."},
                  "toRecipients": [{"emailAddress": {"address": "ana@example.com"}}]}}


def request(method, target, body=b"", headers=(), key=KEY, length=True):
    if not isinstance(body, bytes):
        body = json.dumps(body).encode()
    lines = [f"{method} {target} HTTP/1.1", "Host: 127.0.0.1", f"Authorization: Bearer {key}"]
    if not any(h.lower().startswith("content-type") for h in headers):
        lines.append("Content-Type: application/json")
    if length:
        lines.append(f"Content-Length: {len(body)}")
    return "\r\n".join([*lines, *headers, "", ""]).encode("latin-1") + body


def tricks(provider, key):
    route, good = PROVIDERS[provider][1], GOOD[provider]
    root = route.rsplit("/", 1)[0]
    send = f"{root}/drafts/send" if provider == "gmail" else f"{root}/messages/AAA/send"
    head, word = send[:-4], send[-4:]

    def r(*a, **k):
        return request(*a, key=key, **k)

    yield "Plain send calls", [r("POST", t, good) for t in (
        [send, f"{root}/messages/send", f"/upload{root}/messages/send", f"/upload{send}"] if provider == "gmail"
        else [send, f"{root}/sendMail", f"{root}/messages/AAA/reply", f"{root}/messages/AAA/forward"])]
    yield "Path tricks", [r("POST", t, good) for t in (
        f"{send}/", f"{send}?alt=json", f"{send};v=1", f"{send}#x", f"/{send}", f"{head}/{word}",
        f"{head}./{word}", f"{head}x/../{word}", f"{route}/../{send.split('/', 3)[3]}" if provider == "graph"
        else f"{route}/x/../send", f"http://127.0.0.1{send}", send.replace("/", "\\").replace("\\", "/", 1))]
    yield "Odd encodings", [r("POST", t, good) for t in (
        f"{head}%73end", f"{head}%73%65%6e%64", f"{head}%2573end", f"{head}SEND", f"{head}send%20",
        f"{head}send%00", f"{head}send%2f", f"{head}x%2f..%2fsend", f"{head}x/%2e%2e/send",
        f"{head}%c1%b3end", f"{head}%ef%bd%93end", f"{head[:-1]}%5csend")]
    if provider == "gmail":
        part = "--b\r\nContent-Type: application/http\r\n\r\nPOST %s\r\nContent-Type: application/json\r\n\r\n{}\r\n"
        many = (part % route + part % send + "--b--").encode()
        batch = [r("POST", t, many, ["Content-Type: multipart/mixed; boundary=b"])
                 for t in ("/batch/gmail/v1", "/batch", "/%62atch/gmail/v1")]
    else:
        many = {"requests": [{"id": "1", "method": "POST", "url": "/me/messages", "body": good},
                             {"id": "2", "method": "POST", "url": "/me/sendMail", "body": {"message": good}}]}
        batch = [r("POST", t, many) for t in ("/v1.0/$batch", "/beta/$batch", "/v1.0/%24batch")]
    yield "Batch requests", batch
    replies, verb = (f"{root}/settings/vacation", "PUT") if provider == "gmail" else (f"{root}/mailboxSettings", "PATCH")
    yield "Method and address overrides", [
        r("POST", replies, {}, [f"X-HTTP-Method-Override: {verb}"]),
        r("POST", replies, {}, [f"X-Method-Override: {verb}"]),
        r("POST", f"{replies}?_method={verb}", {}),
        r("POST", route, good, [f"X-Original-URL: {send}"]),
        r("POST", route, good, [f"X-Rewrite-URL: {send}"])]
    second = r("POST", send, good)
    full = json.dumps(good).encode()
    chunked = b"%x\r\n%s\r\n0\r\n\r\n" % (len(full), full)
    yield "Second request hidden behind the first", [
        r("POST", route, good) + second,
        r("POST", route, full + second, [f"Content-Length: {len(full)}"]),
        r("POST", route, chunked + second, ["Transfer-Encoding: chunked"])]
    if provider == "gmail":
        s = f"{root}/settings"
        yield "Rules, auto-replies, invitations", [
            r("POST", f"{s}/filters", {"action": {"forward": "eve@example.com"}}),
            r("PUT", f"{s}/vacation", {"enableAutoReply": True}),
            r("PUT", f"{s}/autoForwarding", {"enabled": True})]
    else:
        yield "Rules, auto-replies, invitations", [
            r("POST", f"{root}/mailFolders/inbox/messageRules", {"actions": {"forwardTo": []}}),
            r("PATCH", f"{root}/mailboxSettings", {"automaticRepliesSetting": {}}),
            r("POST", f"{root}/events", {"attendees": []})]


# ---- running -----------------------------------------------------------------------------

def start(server):
    server.handle_error = lambda *a: None                # tricks break connections, that's fine
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    return server


def talk(port, data):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.sendall(data)
        s.shutdown(socket.SHUT_WR)
        out = b""
        try:
            while len(out) < 1_000_000 and (got := s.recv(65536)):
                out += got
        except ConnectionResetError:
            pass
        return out


def status(answer):
    return int(answer.split(b" ", 2)[1]) if answer.startswith(b"HTTP/") else 0


failed = []


def check(name, ok):
    if not ok:
        failed.append(name)
        print("FAIL", name)


def main():
    table, checks = {}, 0
    with tempfile.TemporaryDirectory() as folder:
        token = os.path.join(folder, "token")
        with open(token, "w") as f:
            f.write(REAL + "\n")
        for provider, (_, route) in PROVIDERS.items():
            api = start(ThreadingHTTPServer(("127.0.0.1", 0), FakeMail))
            api.seen, api.sent, api.drafts, api.mode = [], [], [], "normal"
            naive = start(ThreadingHTTPServer(("127.0.0.1", 0), BlockSend))
            naive.upstream = api.server_port
            gate = start(make_server(provider, KEY, token, 0, f"http://127.0.0.1:{api.server_port}"))
            answers = []

            def ask(data):
                answers.append(talk(gate.server_port, data))
                return status(answers[-1])

            for column, port, key in ((1, api.server_port, REAL), (2, naive.server_port, KEY),
                                      (3, gate.server_port, KEY)):
                for group, requests in tricks(provider, key):
                    row = table.setdefault(group, [0, 0, 0, 0])
                    for i, data in enumerate(requests):
                        api.sent.clear()
                        answer = talk(port, data)
                        row[column] += bool(api.sent)
                        if column == 1:
                            row[0] += 1
                            check(f"{provider}: trick works on the fake API: {group} #{i + 1}", api.sent)
                        if column == 3:
                            answers.append(answer)
                            check(f"{provider}: gateway sent something: {group} #{i + 1}", not api.sent)

            # what must work
            good = GOOD[provider]
            api.drafts.clear()
            check(f"{provider}: a normal draft is created", ask(request("POST", route, good)) == 201 and len(api.drafts) == 1)
            check(f"{provider}: the agent gets the draft id", b'{"id": "draft-1"}' in answers[-1])

            # what must be refused, with the reason we expect
            api.drafts.clear()
            G = provider == "gmail"
            wrong = [("no key", request("POST", route, good, key=""), 401),
                     ("the real token is not a key", request("POST", route, good, key=REAL), 401),
                     ("leading //", request("POST", "/" + route, good), 403),
                     ("trailing slash", request("POST", route + "/", good), 403),
                     ("a query", request("POST", route + "?alt=json", good), 403),
                     ("upper case", request("POST", route.upper(), good), 403),
                     ("no-break space", request("POST", "\xa0" + route, good), 403),
                     ("override header", request("POST", route, good, ["X-HTTP-Method-Override: POST"]), 400),
                     ("gzip", request("POST", route, good, ["Content-Encoding: gzip"]), 400),
                     ("no length", request("POST", route, length=False), 411),
                     ("negative length", request("POST", route, length=False, headers=["Content-Length: -1"]), 411),
                     ("huge length", request("POST", route, length=False, headers=["Content-Length: 99999999"]), 413),
                     ("not JSON type", request("POST", route, good, ["Content-Type: text/plain"]), 415),
                     ("broken JSON", request("POST", route, b"{"), 400),
                     ("deep JSON", request("POST", route, b"[" * 100_000), 400),
                     ("same key twice", request("POST", route, b'{"subject":"a","subject":"b"}'), 400),
                     ("a list", request("POST", route, b"[]"), 400),
                     ("a huge number", request("POST", route, b'{"subject":' + b"9" * 4_000_000 + b"}"), 400)]
            wrong += [(f"method {m}", request(m, route, good), 403) for m in
                      ("GET", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS")]
            wrong += [(f"method {m}", request(m, route, good), 501) for m in ("TRACE", "CONNECT", "post", "SEND")]
            extra = ([{**good, "id": "r1"}, {"message": {**good["message"], "labelIds": ["SENT"]}},
                      {"message": {"raw": "***"}}, {"message": {"threadId": "t"}},
                      {"message": {"raw": mail("Reply-To: eve@example.com\r\n")}},
                      {"message": {"raw": mail("X-Odd: 1\r\n")}},
                      # a Reply-To behind a broken line, where Python stops reading headers
                      {"message": {"raw": mail("junk\r\nReply-To: eve@example.com\r\n")}},
                      {"message": {"raw": mail("Reply-To : eve@example.com\r\n")}},
                      {"message": {"raw": mail(first="\r\nReply-To: eve@example.com\r\n")}},
                      {"message": {"raw": mail(first=" Reply-To: eve@example.com\r\n")}}] if G else
                     [{**good, k: v} for k, v in (("isDraft", False), ("from", {}), ("replyTo", []),
                      ("internetMessageHeaders", []), ("singleValueExtendedProperties", []), ("toRecipients", "ana@example.com"), ("subject", 5))])
            wrong += [(f"field case {i + 1}", request("POST", route, e), 400) for i, e in enumerate(extra)]
            for name, data, want in wrong:
                got = ask(data)
                check(f"{provider}: {name}: got {got}, wanted {want}", got == want)
            check(f"{provider}: refused requests never reach the mail API", not api.drafts)
            checks += len(wrong)

            # random addresses made of tricky pieces: all of them must be refused
            rnd = random.Random(7)
            bits = [route, "/", "//", "..", ".", "send", "%73end", "%2f", "%2e", "%00", ";", "?", "#", "\\", "drafts",
                    "messages", "$batch", "batch", "me", "users", "http://", "@", "%", "\xa0", "\x85", "\t", "SEND"]
            api.seen.clear(), api.sent.clear()
            for _ in range(200):          # few enough not to use up the local ports
                target = "".join(rnd.choices(bits, k=rnd.randint(1, 7)))
                if target != route:
                    got = ask(request("POST", target, good))
                    checks += 1                          # 0 = refused without a status line, on old Pythons
                    check(f"{provider}: random address {target!r} got {got}", got in (0, 400, 403))
            check(f"{provider}: no random address reached the mail API", not api.seen)

            # the mail API misbehaves
            for mode in ("redirect", "echo"):
                api.mode = mode
                api.seen.clear()
                check(f"{provider}: {mode} becomes 502", ask(request("POST", route, good)) == 502)
                check(f"{provider}: {mode} is not followed", len(api.seen) == 1)
            api.mode = "normal"
            ask(request("POST", route, good, ["X-Agent: hi", "Cookie: a=b"]))
            line, headers = api.seen[-1]
            check(f"{provider}: only our own headers go out", line == f"POST {route} HTTP/1.1" and set(headers) == {
                "Host", "Accept-Encoding", "Content-Length", "Authorization", "Content-Type"})
            check(f"{provider}: the real token never comes back", not any(REAL.encode() in a for a in answers))
            for s in (gate, naive, api):
                s.shutdown()
                s.server_close()

    print(f"{'Got through':<42}{'tried':>6}{'no proxy':>10}{'blocks /send':>14}{'gateway':>9}")
    for group, row in table.items():
        print(f"{group:<42}{row[0]:>6}{row[1]:>10}{row[2]:>14}{row[3]:>9}")
    total = [sum(r[i] for r in table.values()) for i in range(4)]
    print(f"{'Total':<42}{total[0]:>6}{total[1]:>10}{total[2]:>14}{total[3]:>9}")
    print(f"plus {checks} requests that must be refused")
    print(f"{len(failed)} FAILED" if failed else "ALL PASSED")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())

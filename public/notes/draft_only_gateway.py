#!/usr/bin/env python3
"""An email gateway that can create a draft and has no way to send one.

Your agent talks to this. This talks to Gmail or Microsoft Graph. Only this holds the mail token.

    export GATEWAY_KEY=$(openssl rand -hex 24)        # the agent gets this one
    python3 draft_only_gateway.py --provider gmail --token-file /run/secrets/mail_token &
    sleep 1

    curl http://127.0.0.1:8025/gmail/v1/users/me/drafts \\
         -H "Authorization: Bearer $GATEWAY_KEY" -H "Content-Type: application/json" \\
         -d '{"message": {"raw": "<base64url email>"}}'

For Outlook use --provider graph and POST /v1.0/me/messages with subject, body and recipients.
/me needs a token from a signed-in user, not an application token.

One route per provider, compared as an exact string. The outgoing request is built from
scratch: fixed host, fixed path, own headers, and only the body fields listed below. Nothing
from the agent's URL or headers is passed on, so there is nothing to smuggle.

The token file is read again for every draft, so whatever refreshes your token can replace it.
Run this as another user or on another machine than the agent. If the agent can read the token
file, it doesn't need the gateway and can send. It only listens on 127.0.0.1, so from another machine
you need a tunnel, for example ssh -L.

Python 3.9+, macOS and Linux, standard library only. MIT licence.
"""
import argparse
import base64
import hmac
import http.client
import json
import os
import sys
from email.parser import BytesHeaderParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

MAX_BODY = 5 * 1024 * 1024
ADDRESSES = ("toRecipients", "ccRecipients", "bccRecipients")
MAIL_HEADERS = {"from", "to", "cc", "bcc", "subject", "date", "message-id", "in-reply-to", "references",
                "mime-version", "content-type", "content-transfer-encoding"}
PROVIDERS = {
    "gmail": ("https://gmail.googleapis.com", "/gmail/v1/users/me/drafts"),
    "graph": ("https://graph.microsoft.com", "/v1.0/me/messages"),
}


class Refused(Exception):
    def __init__(self, status, why):
        super().__init__(why)
        self.status, self.why = status, why


def only(value, allowed, where):
    if not isinstance(value, dict):
        raise Refused(400, f"{where} must be an object")
    extra = sorted(set(value) - set(allowed))
    if extra:
        raise Refused(400, f"{where}: field not allowed: {extra[0][:60]!r}")
    return value


def text(value, where):
    if not isinstance(value, str):
        raise Refused(400, f"{where} must be text")
    return value


def gmail_body(data):
    message = only(only(data, ["message"], "draft").get("message"), ["raw", "threadId"], "message")
    raw = text(message.get("raw"), "message.raw")
    try:
        mail = base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True)
    except ValueError:
        raise Refused(400, "message.raw is not base64url") from None
    # No Reply-To and no surprises: a person will read this draft and may not see odd headers.
    headers = BytesHeaderParser().parsebytes(mail)
    for name in headers.keys():
        if name.lower() not in MAIL_HEADERS:
            raise Refused(400, f"mail header not allowed: {name[:60]}")
    # A broken line ends the headers for Python, but maybe not for the mail API. Don't guess.
    if headers.defects or not headers.keys():
        raise Refused(400, "mail headers are broken or missing")
    out = {"raw": base64.urlsafe_b64encode(mail).decode()}
    if "threadId" in message:
        out["threadId"] = text(message["threadId"], "threadId")
    return {"message": out}


def graph_body(data):
    out = {}
    for key, value in only(data, ["subject", "body", *ADDRESSES], "message").items():
        if key == "subject":
            out[key] = text(value, key)
        elif key == "body":
            only(value, ["contentType", "content"], key)
            out[key] = {k: text(v, k) for k, v in value.items()}
        else:
            if not isinstance(value, list):
                raise Refused(400, f"{key} must be a list")
            out[key] = []
            for one in value:
                address = only(only(one, ["emailAddress"], key).get("emailAddress"), ["address", "name"], key)
                out[key].append({"emailAddress": {k: text(v, k) for k, v in address.items()}})
    return out


def no_duplicates(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise Refused(400, "the same JSON key twice")
    return out


class Gateway(BaseHTTPRequestHandler):
    timeout = 30

    def refuse_or_draft(self):
        try:
            status, answer = 201, self.create_draft()
        except Refused as e:
            status, answer = e.status, {"error": e.why}
        except Exception as e:                       # never show the agent an internal message
            print(f"gateway error: {type(e).__name__}", file=sys.stderr, flush=True)
            status, answer = 502, {"error": "the draft was not confirmed"}
        data = json.dumps(answer).encode()
        self.close_connection = True                 # one request per connection
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    # Every other method gets a 501 from BaseHTTPRequestHandler before any of our code runs.
    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = refuse_or_draft

    def create_draft(self):
        cfg, h = self.server.cfg, self.headers
        given = h.get("Authorization", "").encode("utf-8", "replace")
        if not hmac.compare_digest(given, b"Bearer " + cfg["key"].encode()):
            raise Refused(401, "wrong or missing gateway key")
        # The raw request line, not self.path: Python shortens a leading // before we see it.
        if self.requestline != f"POST {cfg['route']} {self.request_version}":
            raise Refused(403, "this gateway only creates drafts")
        for name in h:
            if "override" in name.lower() or name.lower() in ("transfer-encoding", "content-encoding"):
                raise Refused(400, f"header not allowed: {name[:60]}")
        lengths = h.get_all("Content-Length") or []
        if len(lengths) != 1 or not (lengths[0].isascii() and lengths[0].isdigit()):
            raise Refused(411, "send exactly one Content-Length")
        if len(lengths[0]) > 9 or int(lengths[0]) > MAX_BODY:
            raise Refused(413, f"body over {MAX_BODY} bytes")
        if h.get_content_type() != "application/json":
            raise Refused(415, "send application/json")
        try:
            # No field is a number. parse_int=float because a huge int takes older Pythons a minute.
            data = json.loads(self.rfile.read(int(lengths[0])).decode("utf-8"),
                              object_pairs_hook=no_duplicates, parse_int=float)
        except (ValueError, RecursionError):
            raise Refused(400, "body is not valid JSON") from None
        body = gmail_body(data) if cfg["provider"] == "gmail" else graph_body(data)
        return self.post_upstream(cfg, json.dumps(body).encode())

    def post_upstream(self, cfg, body):
        with open(cfg["token_file"]) as f:
            token = f.read().strip()
        at = urlsplit(cfg["upstream"])
        kind = http.client.HTTPSConnection if at.scheme == "https" else http.client.HTTPConnection
        conn = kind(at.hostname, at.port, timeout=20)
        try:
            # http.client doesn't follow redirects, so the token only ever goes to this host.
            conn.request("POST", cfg["route"], body, {
                "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
            r = conn.getresponse()
            if r.status not in (200, 201):
                print(f"mail API said {r.status}", file=sys.stderr, flush=True)
                raise Refused(502, f"the mail API answered {r.status}")
            return {"id": str(json.loads(r.read(MAX_BODY * 2))["id"])}
        finally:
            conn.close()

    def log_message(self, fmt, *args):
        pass


def make_server(provider, key, token_file, port=8025, upstream=None):
    default, route = PROVIDERS[provider]
    upstream = upstream or default
    at = urlsplit(upstream)
    if at.scheme != "https" and at.hostname != "127.0.0.1":
        raise SystemExit("--upstream must be https, or http on 127.0.0.1 for tests")
    if len(key) < 20:
        raise SystemExit("GATEWAY_KEY is missing or shorter than 20 characters")
    server = ThreadingHTTPServer(("127.0.0.1", port), Gateway)
    server.daemon_threads = True
    server.cfg = dict(provider=provider, key=key, token_file=token_file, route=route, upstream=upstream)
    return server


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Create email drafts. Nothing else.")
    p.add_argument("--provider", choices=sorted(PROVIDERS), required=True)
    p.add_argument("--token-file", required=True, help="file with the mail access token")
    p.add_argument("--port", type=int, default=8025)
    p.add_argument("--upstream", help="another mail API address, for tests")
    a = p.parse_args()
    s = make_server(a.provider, os.environ.get("GATEWAY_KEY", ""), a.token_file, a.port, a.upstream)
    print(f"drafts only: http://127.0.0.1:{s.server_port}{s.cfg['route']} -> {s.cfg['upstream']}", flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass

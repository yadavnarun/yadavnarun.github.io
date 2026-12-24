#!/usr/bin/env python3
"""mcp-sleep-server.py: find out when YOUR MCP client gives up, and whether it tells the server.

One tool, sleep(seconds, progress_every). Everything that happens to the call goes into a log file:
when it started, each progress message, the cancel or the dropped connection, or "finished".
Python 3.9 or newer, standard library only. Test with one client at a time.

  stdio   add this to your client's MCP config:
            command: python3    args: ["/full/path/mcp-sleep-server.py"]
  http    python3 mcp-sleep-server.py --http 8765     then point the client at http://127.0.0.1:8765/mcp

Ask the client:  call sleep with seconds=900 and progress_every=0
Then again with: call sleep with seconds=900 and progress_every=10
Read the log:    ~/mcp-sleep.log     (or --log some/other/path)
"""
import argparse, json, os, select, signal, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

MODERN, LEGACY = "2026-07-28", ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
INFO = {"name": "mcp-sleep-server", "version": "1.0"}
TOOL = {"name": "sleep", "description": "Sleep, then answer. Used to measure client timeouts.",
        "inputSchema": {"type": "object", "required": ["seconds"], "properties": {
            "seconds": {"type": "number", "description": "how long to sleep"},
            "progress_every": {"type": "number", "description": "send progress every N seconds, 0 = never"}}}}
calls, lock = {}, threading.Lock()          # request id -> Event that is set when the client cancels


def log(text):
    line = time.strftime("%H:%M:%S ") + text
    with lock, open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, file=sys.stderr, flush=True)


def answer(msg):
    """Everything except the tool call itself."""
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        wanted = params.get("protocolVersion")
        who = params.get("clientInfo") or {}
        log(f"client {who.get('name')} {who.get('version')}, protocol {wanted} (initialize)")
        return {"protocolVersion": wanted if wanted in LEGACY else LEGACY[0],
                "capabilities": {"tools": {}}, "serverInfo": INFO}
    if method == "server/discover":
        who = (params.get("_meta") or {}).get("io.modelcontextprotocol/clientInfo") or {}
        log(f"client {who.get('name')} {who.get('version')}, protocol {MODERN} (server/discover)")
        return {"supportedVersions": [MODERN], "capabilities": {"tools": {}}, "ttlMs": 0, "cacheScope": "private"}
    if method == "tools/list":
        return {"tools": [TOOL], "ttlMs": 0, "cacheScope": "private"}
    return {} if method == "ping" else None


def envelope(msg, result):
    if result is None:
        return {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "Method not found"}}
    if ((msg.get("params") or {}).get("_meta") or {}).get("io.modelcontextprotocol/protocolVersion") == MODERN:
        result = {**result, "resultType": "complete", "_meta": {"io.modelcontextprotocol/serverInfo": INFO}}
    else:
        result = {k: v for k, v in result.items() if k not in ("ttlMs", "cacheScope")}
    return {"jsonrpc": "2.0", "id": msg["id"], "result": result}


def run_sleep(msg, send, gone=lambda: False):
    """send(message) writes to the client. gone() is True once an HTTP client has hung up."""
    params = msg.get("params") or {}
    args, token = params.get("arguments") or {}, (params.get("_meta") or {}).get("progressToken")
    seconds, every = float(args.get("seconds", 60)), float(args.get("progress_every") or 0)
    cancelled = calls[msg["id"]] = threading.Event()
    start, sent = time.monotonic(), 0
    log(f"call {msg['id']}: sleep {seconds:g}s, progress every {every:g}s"
        + ("" if token is not None or not every else ", but the client gave no progressToken, so none can be sent"))
    try:
        while (now := time.monotonic() - start) < seconds:
            if cancelled.wait(0.1):
                return log(f"call {msg['id']}: CANCEL MESSAGE after {time.monotonic() - start:.1f}s")
            if gone():
                return log(f"call {msg['id']}: CLIENT HUNG UP after {time.monotonic() - start:.1f}s")
            if every and token is not None and now >= (sent + 1) * every:
                sent += 1
                send({"jsonrpc": "2.0", "method": "notifications/progress",
                      "params": {"progressToken": token, "progress": sent, "message": f"{now:.0f}s"}})
                log(f"call {msg['id']}: progress {sent} at {now:.1f}s")
        log(f"call {msg['id']}: FINISHED after {seconds:g}s, nobody told me to stop")
        send(envelope(msg, {"content": [{"type": "text", "text": f"slept {seconds:g}s"}], "isError": False}))
    except OSError as e:
        log(f"call {msg['id']}: could not write to the client ({e.__class__.__name__})")
    finally:
        calls.pop(msg["id"], None)


def on_notification(msg):
    if msg.get("method") == "notifications/cancelled":
        params = msg.get("params") or {}
        log(f"got notifications/cancelled for call {params.get('requestId')}, reason: {params.get('reason')}")
        if params.get("requestId") in calls:
            calls[params["requestId"]].set()


def serve_stdio():
    out = threading.Lock()

    def send(message):
        with out:
            sys.stdout.write(json.dumps(message) + "\n")
            sys.stdout.flush()
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        if "id" not in msg:
            on_notification(msg)
        elif msg.get("method") == "tools/call":
            threading.Thread(target=run_sleep, args=(msg, send), daemon=True).start()
        else:
            send(envelope(msg, answer(msg)))
    log(f"stdin closed, {len(calls)} call(s) still running")


class Http(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, body=None):
        data = json.dumps(body).encode() if body else b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(405)

    do_DELETE = do_GET

    def do_POST(self):
        origin = self.headers.get("Origin")
        msg = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if origin and urlsplit(origin).hostname not in ("127.0.0.1", "localhost"):
            return self.reply(403)
        if "id" not in msg:
            on_notification(msg)
            return self.reply(202)
        if msg.get("method") != "tools/call":
            return self.reply(200, envelope(msg, answer(msg)))
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.flush()

        def send(message):
            self.wfile.write(b"event: message\ndata: " + json.dumps(message).encode() + b"\n\n")
            self.wfile.flush()

        def gone():
            try:
                return bool(select.select([self.connection], [], [], 0)[0]) \
                    and self.connection.recv(1, socket.MSG_PEEK) == b""
            except OSError:
                return True
        run_sleep(msg, send, gone)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--http", type=int, metavar="PORT")
    ap.add_argument("--log", default=os.path.expanduser("~/mcp-sleep.log"))
    opt = ap.parse_args()
    LOG = opt.log
    signal.signal(signal.SIGTERM, lambda *_: (log(f"SIGTERM, {len(calls)} call(s) still running"), os._exit(0)))
    log(f"--- server up ({'http ' + str(opt.http) if opt.http else 'stdio'})")
    if opt.http:
        ThreadingHTTPServer(("127.0.0.1", opt.http), Http).serve_forever()
    else:
        serve_stdio()

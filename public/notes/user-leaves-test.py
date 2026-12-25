#!/usr/bin/env python3
"""What keeps running on your server when the user closes the chat?

    pip install starlette uvicorn websockets openai
    python user-leaves-test.py          about 40 seconds, no API key

Starts a web server and a fake LLM on 127.0.0.1. A client opens each kind of
endpoint and hangs up in the middle of (1) a 10 step job, (2) a refund tool that
writes twice, (3) an LLM answer of 40 tokens. Every case runs 5 times. The refund
is made up: "paid" and "recorded" are lines in a Python list.

If agent_runs.py is in the same folder, the two fixes are tested as well.
"""
import asyncio
import json
import os
import socket
import sys
import threading
import time
from collections import defaultdict
from importlib.metadata import version

import uvicorn
from openai import AsyncOpenAI, OpenAI
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Mount, Route, WebSocketRoute
from websockets.sync.client import connect

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import agent_runs
except ImportError:
    agent_runs = None

REPEATS, STEPS, TOKENS = 5, 10, 40
LOG = defaultdict(list)  # run id -> [(time, what happened)]


def note(run, what):
    LOG[run].append((time.monotonic(), what))


def count(run, what, since=0.0):
    return sum(1 for t, w in list(LOG[run]) if w == what and t > since)


# ---------------------------------------------------------------- fake LLM
async def fake_llm(reader, writer):
    head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
    size = int(head.split("content-length:")[1].split("\r\n")[0])
    run = json.loads(await reader.readexactly(size))["messages"][-1]["content"]
    hangup = asyncio.ensure_future(reader.read())  # returns when the caller is gone
    writer.write(b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\nconnection: close\r\n\r\n")
    for i in range(TOKENS):
        chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                 "choices": [{"index": 0, "delta": {"content": f"word{i} "}, "finish_reason": None}]}
        writer.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
        note(run, "token")
        await asyncio.wait([hangup], timeout=0.05)
        if hangup.done():
            note(run, "llm saw hang-up")
            break
    else:
        writer.write(b"data: [DONE]\n\n")
        hangup.cancel()
    writer.close()


# ---------------------------------------------------------------- the "agent"
async def refund(run):
    note(run, "paid")
    await asyncio.sleep(0.4)
    note(run, "recorded")


async def agent(run, job, refund=refund):
    if job == "steps":
        for i in range(STEPS):
            note(run, "step")
            await asyncio.sleep(0.1)
            yield f"step {i}\n"
    elif job == "tool":
        yield "refunding\n"
        await refund(run)
        yield "refunded\n"
        note(run, "next tool")
        yield "emailed\n"
    else:
        async with AsyncOpenAI(base_url=LLM_URL, api_key="none", max_retries=0) as client:
            messages = [{"role": "user", "content": run}]
            async for c in await client.chat.completions.create(model="fake", messages=messages, stream=True):
                yield c.choices[0].delta.content
    note(run, "end")


def sync_agent(run, job):
    if job == "steps":
        for i in range(STEPS):
            note(run, "step")
            time.sleep(0.1)
            yield f"step {i}\n"
    elif job == "tool":
        yield "refunding\n"
        note(run, "paid")
        time.sleep(0.4)
        note(run, "recorded")
        yield "refunded\n"
        note(run, "next tool")
        yield "emailed\n"
    else:
        with OpenAI(base_url=LLM_URL, api_key="none", max_retries=0) as client:
            messages = [{"role": "user", "content": run}]
            for c in client.chat.completions.create(model="fake", messages=messages, stream=True):
                yield c.choices[0].delta.content
    note(run, "end")


async def work(run, job):
    return "".join([text async for text in agent(run, job)])


# ---------------------------------------------------------------- endpoints
def args(conn):
    return conn.query_params["run"], conn.query_params["job"]


async def stream(request):
    return StreamingResponse(agent(*args(request)))


async def sync_stream(request):
    return StreamingResponse(sync_agent(*args(request)))


async def json_async(request):
    return JSONResponse({"answer": await work(*args(request))})


def json_sync(request):
    return JSONResponse({"answer": "".join(sync_agent(*args(request)))})


async def background(request):
    return JSONResponse({"ok": True}, background=BackgroundTask(work, *args(request)))


TASKS = set()


async def queue(request):
    q = asyncio.Queue()

    async def worker():
        async for text in agent(*args(request)):
            q.put_nowait(text)
        q.put_nowait(None)

    async def read():
        while (text := await q.get()) is not None:
            yield text

    task = asyncio.create_task(worker())
    TASKS.add(task)  # asyncio only keeps a weak reference
    task.add_done_callback(TASKS.discard)
    return StreamingResponse(read())


async def ws_chatty(ws):
    await ws.accept()
    async for text in agent(*args(ws)):
        await ws.send_text(text)
    await ws.close()


async def ws_quiet(ws):
    await ws.accept()
    await ws.send_text(await work(*args(ws)))
    await ws.close()


async def stream_then_background(request):
    run, job = args(request)
    return StreamingResponse(agent(run, job), background=BackgroundTask(note, run, "background ran"))


async def passthrough(request, call_next):
    return await call_next(request)


routes = [Route("/stream", stream), Route("/sync", sync_stream), Route("/json", json_async),
          Route("/jsonsync", json_sync), Route("/background", background), Route("/queue", queue),
          Route("/streambg", stream_then_background), WebSocketRoute("/ws", ws_chatty),
          WebSocketRoute("/wsquiet", ws_quiet),
          Mount("/mw", routes=[Route("/stream", stream)],
                middleware=[Middleware(BaseHTTPMiddleware, dispatch=passthrough)])]
PATTERNS = [("Async stream", "/stream"), ("Async stream, http middleware", "/mw/stream"),
            ("Sync stream", "/sync"), ("JSON endpoint, async def", "/json"),
            ("JSON endpoint, def", "/jsonsync"), ("Background task", "/background"),
            ("Own task and a queue", "/queue"), ("WebSocket, sends each step", "/ws"),
            ("WebSocket, sends at the end", "/wsquiet")]

if agent_runs:
    safe_refund = agent_runs.finish_once_started(refund)
    RUNS = agent_runs.Runs()

    def fixed(on_leave):
        async def endpoint(request):
            run, job = args(request)
            RUNS.start(run, agent(run, job, safe_refund))
            return agent_runs.RunResponse(RUNS, run, on_leave=on_leave)
        return endpoint

    async def show(request):
        return agent_runs.RunResponse(RUNS, request.query_params["run"])

    routes += [Route("/fixstop", fixed("stop")), Route("/fixfinish", fixed("finish")), Route("/show", show)]
    PATTERNS += [("FIX: stop when they leave", "/fixstop"), ("FIX: finish without them", "/fixfinish")]


# ---------------------------------------------------------------- the client that leaves
LEAVE_AT = {"steps": ("step", 3), "tool": ("paid", 1), "llm": ("token", 5)}


def visit(path, run, job, leave=True):
    """Open the endpoint, wait for the moment, hang up. Returns the time of the hang-up."""
    url = f"{path}?run={run}&job={job}"
    if path.startswith("/ws"):
        ws = connect(f"ws://127.0.0.1:{PORT}{url}")
        sock = ws.socket
    else:
        ws, sock = None, socket.create_connection(("127.0.0.1", PORT))
        sock.sendall(f"GET {url} HTTP/1.1\r\nhost: x\r\n\r\n".encode())
        sock.settimeout(0.01)
    what, n = LEAVE_AT[job]
    deadline = time.monotonic() + 10
    while count(run, what) < n and time.monotonic() < deadline:
        if ws:
            time.sleep(0.01)
        else:
            try:
                if not sock.recv(65536):
                    break  # the server closed first
            except TimeoutError:
                pass
    time.sleep(0.03)
    left = time.monotonic()
    if leave:
        if ws:
            sock.shutdown(socket.SHUT_RDWR)
        sock.close()
    else:
        OPEN.append(sock)
    return left


OPEN = []


def several(path, job, leave=True):
    runs = [f"{path}-{job}-{leave}-{i}".replace("/", "") for i in range(REPEATS)]
    left = {}
    threads = [threading.Thread(target=lambda r=r: left.update({r: visit(path, r, job, leave)})) for r in runs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return left


def spread(values):
    return str(values[0]) if len(set(values)) == 1 else f"{min(values)}-{max(values)}"


def tool_result(run):
    paid, recorded, nxt = (count(run, w) for w in ("paid", "recorded", "next tool"))
    if not paid:
        return "never started"
    return ("done, went on" if nxt else "done, stopped") if recorded else "HALF DONE"


def tally(values):
    return ", ".join(f"{values.count(v)}x {v}" if len(set(values)) > 1 else v for v in dict.fromkeys(values))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    global PORT, LLM_URL
    PORT, llm_port = free_port(), free_port()
    LLM_URL = f"http://127.0.0.1:{llm_port}/v1"

    async def run_llm():
        async with await asyncio.start_server(fake_llm, "127.0.0.1", llm_port) as s:
            await s.serve_forever()

    threading.Thread(target=lambda: asyncio.run(run_llm()), daemon=True).start()
    server = uvicorn.Server(uvicorn.Config(Starlette(routes=routes), host="127.0.0.1", port=PORT, log_level="critical"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)

    print("Python", sys.version.split()[0], *(f"{p} {version(p)}" for p in ("starlette", "uvicorn", "websockets", "openai", "anyio")))
    print(f"{REPEATS} runs per cell\n")
    print(f"{'pattern':<31}{'steps after leaving':<21}{'refund tool':<17}LLM tokens of {TOKENS}")
    results = {}
    for name, path in PATTERNS:
        for job in LEAVE_AT:
            results[name, job] = several(path, job)
        time.sleep(2)  # an LLM answer that nobody stopped takes 2 seconds
        steps = [count(r, "step", since) for r, since in results[name, "steps"].items()]
        tool = [tool_result(r) for r in results[name, "tool"]]
        tokens = [count(r, "token") for r in results[name, "llm"]]
        seen = [count(r, "llm saw hang-up") for r in results[name, "llm"]]
        how = "cut off" if all(seen) else "ran to the end" if not any(seen) else "mixed"
        print(f"{name:<31}{spread(steps) + ' of ' + str(STEPS - 3):<21}{tally(tool):<17}{spread(tokens)}, {how}")

    print("\nMore cases")
    runs = several("/stream", "steps", leave=False)
    time.sleep(1.5)
    print("  async stream, client goes silent but never hangs up: steps after:",
          spread([count(r, "step", t) for r, t in runs.items()]))
    runs = several("/streambg", "steps")
    time.sleep(1.5)
    print("  async stream with background=, client leaves: steps after:", spread([count(r, "step", t) for r, t in runs.items()]),
          "| background task ran:", sum(count(r, "background ran") for r in runs), "of", REPEATS)
    if agent_runs:
        print("\nComing back later to a run the user left (GET /show)")
        import urllib.request
        for path in ("/fixstop", "/fixfinish"):
            run = f"{path}-tool-True-0".replace("/", "")
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/show?run={run}", timeout=5) as r:
                print(f"  {path}: status {RUNS.status(run)}, text {r.read().decode()!r}")
    for s in OPEN:
        s.close()
    server.should_exit = True
    time.sleep(0.3)


if __name__ == "__main__":
    main()

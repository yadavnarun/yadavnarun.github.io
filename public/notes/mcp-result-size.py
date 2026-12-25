# Finds the biggest MCP tool result the Python SDK client accepts, per transport and kind of text.
#
#   uv run --python 3.12 --with mcp==2.4.1 mcp-result-size.py          measure, a minute or two
#   uv run --python 3.12 --with mcp==2.4.1 mcp-result-size.py serve    test server for your own client on
#                                                                      http://127.0.0.1:8765/mcp (--json for JSON mode)
# For a stdio client, use the same command with "stdio" at the end.
# Everything stays on 127.0.0.1. The text is generated filler.
import asyncio, logging, socket, sys, threading, time

import uvicorn
from mcp import Client, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.mcpserver import Context, MCPServer

TOP = 8 * 1024 * 1024                       # never build a result with more characters than this
KINDS = {"ascii": "x", "accent": "é", "hindi": "क", "emoji": "😀", "quote": '"', "newline": "\n"}
app = MCPServer("size-test")


async def work(ctx, size, kind, wait):
    await ctx.report_progress(1)            # only sent if the client asked for progress
    await asyncio.sleep(min(wait, 60))
    return KINDS[kind] * max(0, min(size, TOP))


@app.tool()
async def text(ctx: Context, size: int, kind: str = "ascii", wait: float = 0) -> str:
    """Return `size` characters. Default settings, so the SDK adds structured content."""
    return await work(ctx, size, kind, wait)


@app.tool(structured_output=False)
async def text_once(ctx: Context, size: int, kind: str = "ascii", wait: float = 0) -> str:
    """Return `size` characters as text only."""
    return await work(ctx, size, kind, wait)


@app.resource("filler://{size}")
def filler(size: str) -> str:
    return "x" * max(0, min(int(size), TOP))


class Spy:
    """ASGI wrapper that keeps the last tool or resource response, to see what went over the wire."""
    seen = {}

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        parts, kind = [], [b""]

        async def spy(message):
            if message["type"] == "http.response.start":
                kind[0] = dict(message["headers"]).get(b"content-type", b"")
            else:
                parts.append(message.get("body", b""))
                if b'"content"' in parts[-1]:
                    Spy.seen = {"type": kind[0].decode(), "body": b"".join(parts)}
            await send(message)
        await self.inner(scope, receive, spy if scope["type"] == "http" else send)


def start(asgi):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(asgi, log_level="critical"))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    return f"http://127.0.0.1:{sock.getsockname()[1]}"


async def on_progress(progress, total, message):
    pass


async def call(way, tool, size, kind="ascii", wait=0):
    """None if the result arrived complete, otherwise the error text."""
    connect, mode, progress = way
    error = None
    try:
        async with Client(connect(), mode=mode, read_timeout_seconds=60) as client:
            try:
                if tool == "resource":
                    got = (await client.read_resource(f"filler://{size}")).contents[0].text
                else:
                    got = (await client.call_tool(tool, {"size": size, "kind": kind, "wait": wait},
                                                  progress_callback=progress)).content[0].text
                error = None if len(got) == size else f"only {len(got)} characters arrived"
            except Exception as exc:
                error = str(exc)
    except BaseException as exc:            # the old SSE transport also raises when it closes
        while getattr(exc, "exceptions", None):
            exc = exc.exceptions[0]
        error = f"{error}, then {type(exc).__name__}: {exc}"
    return error


async def largest(way, tool, kind="ascii", raised=False):
    """Largest size that arrives, and the error one character above it."""
    if await call(way, tool, TOP, kind) is None:
        return TOP, None
    good, bad, error = 0, TOP if raised else 1_100_000, None
    while bad - good > 1:
        middle = (good + bad) // 2
        result = await call(way, tool, middle, kind)
        good, bad, error = (middle, bad, error) if result is None else (good, middle, result)
    return good, error


def number(found):
    return f"{found[0]:>10,}" if found[1] else f"{found[0] // 1024 // 1024} MiB ok"


async def measure():
    http, plain = start(Spy(app.streamable_http_app())), start(app.streamable_http_app(json_response=True))
    old = start(app.sse_app())
    big = 32 * 1024 * 1024

    def default(): return streamable_http_client(http + "/mcp")
    def raised(): return streamable_http_client(http + "/mcp", max_sse_event_size=big)
    def json_mode(): return streamable_http_client(plain + "/mcp")
    def old_sse(): return sse_client(old + "/sse")
    def stdio(): return StdioServerParameters(command=sys.executable, args=["-I", __file__, "stdio"])

    ways = {                                # connect, protocol mode, progress callback
        "HTTP, 2025-11-25": (default, "legacy", None),
        "HTTP, 2026-07-28, plain call": (default, "auto", None),
        "HTTP, 2026-07-28, with progress": (default, "auto", on_progress),
        "HTTP, server json_response=True": (json_mode, "legacy", None),
        "HTTP, client limit at 32 MiB": (raised, "legacy", None),
        "old SSE transport": (old_sse, "legacy", None),
        "stdio": (stdio, "legacy", None),
    }
    errors = {}
    print(f"largest result that arrives, in characters\n\n{'ASCII text':<34}{'default':>12}{'text only':>12}")
    for name, way in ways.items():
        found = [await largest(way, tool) for tool in ("text", "text_once")]
        errors[name] = found[0][1]
        print(f"{name:<34}{number(found[0]):>12}{number(found[1]):>12}")

    before, after = ways["HTTP, 2025-11-25"], ways["HTTP, 2026-07-28, with progress"]
    print(f"\n{'':<10}{'2025-11-25':>24}{'2026-07-28, progress':>24}")
    print(f"{'':<10}" + f"{'default':>12}{'text only':>12}" * 2)
    for kind in KINDS:
        found = [await largest(way, tool, kind) for way in (before, after) for tool in ("text", "text_once")]
        print(f"{kind:<10}" + "".join(f"{number(f):>12}" for f in found))
    print(f"resource  {number(await largest(before, 'resource')):>12}")

    print("\n1,000 characters on the wire")
    for label, way in (("2025-11-25", before), ("2026-07-28", ways["HTTP, 2026-07-28, plain call"]),
                       ("2026-07-28, progress", after)):
        for tool in ("text", "text_once"):
            await call(way, tool, 1000)
            print(f"  {label:<21} {tool:<10} {Spy.seen['type']:<18} {len(Spy.seen['body']):,} bytes, "
                  f"filler {Spy.seen['body'].count(b'x' * 1000)}x")

    print("\n600,000 characters, 2026-07-28, no progress")
    for wait in (1, 16):
        print(f"  tool takes {wait} s: {await call(ways['HTTP, 2026-07-28, plain call'], 'text', 600_000, wait=wait) or 'ok'}")
    print("\nerrors")
    for name, error in errors.items():
        if error:
            print(f"  {name}: {error}")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    if "stdio" in sys.argv:
        app.run("stdio")
    elif "serve" in sys.argv:
        uvicorn.run(app.streamable_http_app(json_response="--json" in sys.argv), host="127.0.0.1", port=8765)
    else:
        asyncio.run(measure())

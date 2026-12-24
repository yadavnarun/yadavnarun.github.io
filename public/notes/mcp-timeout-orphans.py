#!/usr/bin/env python3
"""mcp-timeout-orphans.py: after the MCP client gives up, what does the tool still do?

Starts a server built with the Python MCP SDK on 127.0.0.1 and gives up on each call after 1 second.
Every tool writes line 1, works for 3 seconds, then writes line 2. One is sync, one is async, one is
async with a shield. Then it retries a write that already started, with and without a request key.
Takes about 45 seconds.

  uv run --python 3.12 --with mcp==2.4.1 mcp-timeout-orphans.py
"""
import asyncio, http.client, json, os, socket, sqlite3, subprocess, sys, tempfile, time

WORK, GIVE_UP = 3.0, 1.0


def server(kind, db):
    import anyio
    from mcp.server.mcpserver import MCPServer
    app = MCPServer("orphans")

    def write(call, text):
        with sqlite3.connect(db) as c:
            c.execute("insert into log values (?, ?)", (call, text))

    @app.tool()
    def sync_tool(call: str) -> str:
        write(call, "line 1")
        time.sleep(WORK)
        write(call, "line 2")
        return "ok"

    @app.tool()
    async def async_tool(call: str) -> str:
        write(call, "line 1")
        await anyio.sleep(WORK)
        write(call, "line 2")
        return "ok"

    @app.tool()
    async def shielded_tool(call: str) -> str:
        with anyio.CancelScope(shield=True):
            write(call, "line 1")
            await anyio.sleep(WORK)
            write(call, "line 2")
        return "ok"

    @app.tool()
    def create_order(key: str) -> str:
        with sqlite3.connect(db) as c:      # key is the primary key, so a second insert does nothing
            new = c.execute("insert or ignore into orders values (?, 'running')", (key,)).rowcount
        if not new:
            return f"already {rows(db, 'select state from orders where key = ?', key)[0]}, nothing started"
        time.sleep(WORK)                    # the slow part
        with sqlite3.connect(db) as c:
            c.execute("update orders set state = 'done' where key = ?", (key,))
        return "done"

    if kind == "stdio":
        app.run("stdio")
    else:
        app.run("streamable-http", port=int(kind.split(":")[1]), json_response=kind.startswith("json"))


def rows(db, sql, *args):
    with sqlite3.connect(db) as c:
        return [r[0] for r in c.execute(sql, args)]


def verdict(db, call):
    got = rows(db, "select text from log where call = ?", call)
    return {0: "never started", 1: "stopped halfway: line 1 only", 2: "kept running: both lines"}[len(got)]


async def with_sdk(target, mode, tool, call):
    from mcp import Client
    async with Client(target, mode=mode, read_timeout_seconds=GIVE_UP) as c:
        try:
            await c.call_tool(tool, {"call": call})
        except Exception:
            pass
        await asyncio.sleep(WORK + 1)


def drop_socket(port, version, tool, call):
    """A bare HTTP client: send tools/call, wait a second, close the socket. No cancel message."""
    head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": version}
    params = {"name": tool, "arguments": {"call": call}}
    who = {"name": "drop", "version": "1"}

    def post(body, extra=()):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("POST", "/mcp", json.dumps(body), {**head, **dict(extra)})
        return c
    if version == "2026-07-28":
        head.update({"Mcp-Method": "tools/call", "Mcp-Name": tool})
        ns = "io.modelcontextprotocol/"
        params["_meta"] = {ns + "protocolVersion": version, ns + "clientInfo": who, ns + "clientCapabilities": {}}
    else:
        r = post({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
            "protocolVersion": version, "capabilities": {}, "clientInfo": who}}).getresponse()
        r.read()
        head["Mcp-Session-Id"] = r.getheader("Mcp-Session-Id")
        post({"jsonrpc": "2.0", "method": "notifications/initialized"}).getresponse().read()
    c = post({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params})
    time.sleep(GIVE_UP)
    c.sock.close()
    time.sleep(WORK + 1)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def main():
    from importlib.metadata import version
    from mcp import Client, StdioServerParameters
    db = os.path.join(tempfile.mkdtemp(), "orphans.db")
    with sqlite3.connect(db) as c:
        c.execute("create table log (call, text)")
        c.execute("create table orders (key primary key, state)")
    procs, ports = [], {}
    for kind in ("sse", "json"):
        ports[kind] = free_port()
        procs.append(subprocess.Popen([sys.executable, __file__, "serve", f"{kind}:{ports[kind]}", db],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    stdio = StdioServerParameters(command=sys.executable, args=[os.path.abspath(__file__), "serve", "stdio", db])
    try:
        for port in ports.values():
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", port), 0.2).close()
                    break
                except OSError:
                    await asyncio.sleep(0.1)
        print(f"mcp {version('mcp')}, Python {sys.version.split()[0]}, client gives up after {GIVE_UP:g}s, "
              f"tool needs {WORK:g}s\n")
        url = f"http://127.0.0.1:{ports['sse']}/mcp"
        ways = []
        for v, mode in (("2025-11-25", "legacy"), ("2026-07-28", "2026-07-28")):
            ways.append((f"{v}  stdio  SDK client times out", lambda t, c, m=mode: with_sdk(stdio, m, t, c)))
            ways.append((f"{v}  HTTP   SDK client times out", lambda t, c, m=mode: with_sdk(url, m, t, c)))
            ways.append((f"{v}  HTTP   connection just drops",
                         lambda t, c, v=v: asyncio.to_thread(drop_socket, ports["sse"], v, t, c)))
        ways.append(("2026-07-28  HTTP   drops, json_response=True",
                     lambda t, c: asyncio.to_thread(drop_socket, ports["json"], "2026-07-28", t, c)))
        tools = ("async_tool", "shielded_tool", "sync_tool")
        for name, way in ways:
            await asyncio.gather(*(way(tool, name + tool) for tool in tools))
            for tool in tools:
                print(f"{name:46} {tool:14} {verdict(db, name + tool)}", flush=True)

        print("\nretry after a timeout, create_order over HTTP")
        for label, keys in (("new key each time", ("a1", "a2")), ("same key", ("b1", "b1", "b1"))):
            async with Client(url, read_timeout_seconds=GIVE_UP) as c:
                for i, key in enumerate(keys):
                    await asyncio.sleep(WORK if i == 2 else 0)
                    try:
                        out = (await c.call_tool("create_order", {"key": key})).content[0].text
                    except Exception as e:
                        out = str(e)
                    print(f"  {label:18} {out}")
            made = rows(db, "select count(*) from orders where key in (?, ?)", *keys[:2])[0]
            print(f"  {label:18} orders in the database: {made}")
    finally:
        for p in procs:
            p.terminate()
            p.wait()


if __name__ == "__main__":
    server(*sys.argv[2:]) if sys.argv[1:2] == ["serve"] else asyncio.run(main())

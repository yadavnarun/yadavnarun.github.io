#!/usr/bin/env python3
"""Edge cases for mcp_owner_task.py: failed connects, timeouts, a server that dies, closing twice.

    python mcp_owner_task_test.py

Needs mcp 2.x and mcp_owner_task.py next to this file. Real local stdio and HTTP servers with a made-up
echo tool, nothing leaves the machine. macOS and Linux. Prints one line per check, exit code 1 if one fails.
"""
import asyncio, os, signal, socket, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contextlib import asynccontextmanager
from mcp import Client, ClientSession, StdioServerParameters, stdio_client
from mcp_owner_task import OwnedClient

SERVER = """
import os, sys
from mcp.server import MCPServer
s = MCPServer("echo", log_level="ERROR")
@s.tool()
def pid() -> int:
    return os.getpid()
if len(sys.argv) > 1:
    s.run(transport="streamable-http", port=int(sys.argv[1]))
else:
    s.run()
"""
STDIO = StdioServerParameters(command=sys.executable, args=["-c", SERVER])
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", name, note, flush=True)


def owners():
    return [t for t in asyncio.all_tasks() if t.get_name() == "mcp-owner"]


def text(e):
    while isinstance(e, BaseExceptionGroup):
        e = e.exceptions[0]
    return f"{type(e).__name__}: {e}"[:70]


async def error_of(coro, limit=10):
    try:
        await asyncio.wait_for(coro, limit)
    except BaseException as e:
        return e


async def pid_of(session):
    return (await session.call_tool("pid", {})).structured_content["result"]


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def free_port():
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


async def main():
    c = OwnedClient(lambda: Client(StdioServerParameters(command="no-such-command-here")))
    e = await error_of(c.open())
    check("missing command raises the real error", isinstance(e, FileNotFoundError), text(e))
    check("  and leaves no task", not owners())

    c = OwnedClient(lambda: Client(f"http://127.0.0.1:{free_port()}/mcp"))
    e = await error_of(c.open())
    check("nothing listening raises the real error", "ConnectError" in text(e), text(e))
    check("  and leaves no task", not owners())

    with tempfile.TemporaryDirectory() as d:                   # a server that starts and never answers
        path = os.path.join(d, "pid")
        mute = f"import os, sys; open({path!r}, 'w').write(str(os.getpid())); sys.stdin.read()"
        c = OwnedClient(lambda: Client(StdioServerParameters(command=sys.executable, args=["-c", mute])))
        e = await error_of(c.open(), 2)
        check("timeout while connecting", isinstance(e, TimeoutError), text(e))
        check("  stops the server and the task", gone(int(open(path).read())) and not owners())

    @asynccontextmanager
    async def low_level():
        async with stdio_client(STDIO) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            yield session
    c = OwnedClient(low_level)
    pid = await pid_of(await asyncio.create_task(c.open()))
    await asyncio.create_task(c.close())
    check("works with stdio_client + ClientSession too", gone(pid) and not owners())

    c = OwnedClient(lambda: Client(STDIO))
    pid = await pid_of(await c.open())
    await asyncio.gather(c.close(), c.close())
    await c.close()
    check("closing three times is fine", gone(pid) and not owners())

    c = OwnedClient(lambda: Client(STDIO))
    pid = await pid_of(await c.open())
    closer = asyncio.create_task(c.close())
    await asyncio.sleep(0)
    closer.cancel()
    await asyncio.wait({closer})
    await asyncio.wait(owners(), timeout=5)
    check("a cancelled close still stops the server", closer.cancelled() and gone(pid) and not owners())

    a, b = OwnedClient(lambda: Client(STDIO)), OwnedClient(lambda: Client(STDIO))
    dead, other = await a.open(), await b.open()
    pid = await pid_of(dead)
    os.kill(pid, signal.SIGKILL)                               # our own server, its pid came from its own tool
    e = await error_of(pid_of(dead))
    check("a stdio server dies, its next call raises", e is not None and not isinstance(e, TimeoutError), text(e))
    check("  the other client still works", await error_of(pid_of(other)) is None)
    e = await error_of(a.close())
    check("  and the dead one closes", len(owners()) == 1, f"raised {text(e)}" if e else "without an error")
    await b.close()

    port = free_port()
    server = subprocess.Popen([sys.executable, "-c", SERVER, str(port)])
    try:
        for _ in range(200):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.05)
        c = OwnedClient(lambda: Client(f"http://127.0.0.1:{port}/mcp"))
        session = await c.open()
        await pid_of(session)
        server.kill()
        server.wait()
        e = await error_of(pid_of(session))
        check("HTTP server dies, the call raises", e is not None and not isinstance(e, TimeoutError), text(e))
        e = await error_of(c.close())
        check("  close() then raises the reason", e is not None and not owners(), text(e))
    finally:
        server.kill()
        server.wait()


asyncio.run(main())
sys.exit(bad > 0)

#!/usr/bin/env python3
"""Open and close MCP clients the common ways and see which ones error, hang or leave a server running.

    python mcp-close-patterns.py                       every pattern, stdio and HTTP, once
    python mcp-close-patterns.py -n 5 fifo opener_done   only these, 5 times
    python mcp-close-patterns.py --api owned           same patterns through mcp_owner_task.py
    python mcp-close-patterns.py --list                names and what they do

Needs: mcp 2.x (run with 2.4.1 on Python 3.12), mcp_owner_task.py next to this file for --api owned, and
openai-agents for openai_manager and --api openai.
--api stack    stdio_client/streamable_http_client + ClientSession on an AsyncExitStack (default)
--api client   mcp.Client, entered with __aenter__() and left with __aexit__()
--api owned    OwnedClient
--api openai   MCPServerStdio / MCPServerStreamableHttp from openai-agents, connect() and cleanup()

Every run is its own process with a time limit (--limit, 8 seconds). The servers are local, have one made-up
echo tool, and the HTTP one listens on 127.0.0.1. Only processes started here are stopped. macOS and Linux.
"""
import argparse, asyncio, collections, contextlib, fcntl, gc, json, os, re, signal, socket, subprocess, sys, tempfile, time
import threading, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PATTERNS = {}


def pattern(fn):
    PATTERNS[fn.__name__] = fn
    return fn


# ---- the server, for both transports ---------------------------------------------------------------------

def serve(kind, folder):
    from mcp.server import MCPServer
    server = MCPServer("echo", log_level="ERROR")

    @server.tool()
    async def echo(text: str, wait: float = 0) -> str:
        await asyncio.sleep(wait)
        return text

    if kind == "stdio":
        mine = open(os.path.join(folder, f"server-{os.getpid()}"), "w")
        fcntl.flock(mine, fcntl.LOCK_EX)               # held until this process ends
        server.run()
        return
    import uvicorn
    inner = server.streamable_http_app()

    async def app(scope, receive, send):
        if scope["type"] == "http":
            with open(os.path.join(folder, "methods"), "a") as f:
                f.write(scope["method"] + "\n")
        await inner(scope, receive, send)

    open(os.path.join(folder, "methods"), "a").close()
    sock = socket.create_server(("127.0.0.1", 0))
    with open(os.path.join(folder, "port.tmp"), "w") as f:
        f.write(str(sock.getsockname()[1]))
    os.rename(os.path.join(folder, "port.tmp"), os.path.join(folder, "port"))
    asyncio.run(uvicorn.Server(uvicorn.Config(app, log_level="error")).serve(sockets=[sock]))


# ---- the clients: something with open() and close() ------------------------------------------------------

def note(event, **more):
    print(json.dumps({"event": event, **more}), flush=True)


class Stack:
    """The connect()/close() pair most people write."""
    async def open(self):
        from mcp import ClientSession, stdio_client
        from mcp.client.streamable_http import streamable_http_client
        self.stack = contextlib.AsyncExitStack()
        cm = streamable_http_client(TARGET) if isinstance(TARGET, str) else stdio_client(TARGET)
        read, write = await self.stack.enter_async_context(cm)
        self.session = await self.stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()

    async def close(self):
        await self.stack.aclose()


class Plain:
    async def open(self):
        from mcp import Client
        self.session = await Client(TARGET).__aenter__()

    async def close(self):
        await self.session.__aexit__(None, None, None)


class Owned:
    async def open(self):
        from mcp import Client
        from mcp_owner_task import OwnedClient
        self.owner = OwnedClient(lambda: Client(TARGET))
        self.session = await self.owner.open()

    async def close(self):
        await self.owner.close()


class OpenAI:
    async def open(self):
        self.session = openai_server()
        await self.session.connect()

    async def close(self):
        await self.session.cleanup()


def openai_server():
    from agents.mcp import MCPServerStdio, MCPServerStreamableHttp
    if isinstance(TARGET, str):
        return MCPServerStreamableHttp(params={"url": TARGET})
    return MCPServerStdio(params={"command": TARGET.command, "args": TARGET.args})


async def opened():
    c = API()
    await c.open()
    await use(c)
    return c


async def use(c, **more):
    await c.session.call_tool("echo", {"text": "hi", **more})


async def closing(*clients):
    """Close in the order given, and write down what each close did."""
    for c in clients:
        note("closing")
        try:
            await c.close()
            note("closed")
        except BaseException as e:
            note("close raised", error=flat(e))
            if not isinstance(e, Exception):
                raise


def flat(e):
    while isinstance(e, BaseExceptionGroup) and e.exceptions:
        e = e.exceptions[0]
    return f"{type(e).__name__}: {e}"


# ---- the patterns ----------------------------------------------------------------------------------------

@pattern
async def same_task():
    """one task opens and closes one client"""
    await closing(await opened())


@pattern
async def newest_first():
    """one task opens A then B, closes B then A"""
    a, b = await opened(), await opened()
    await closing(b, a)


@pattern
async def fifo():
    """one task opens A then B, closes A then B"""
    a, b = await opened(), await opened()
    await closing(a, b)


@pattern
async def one_stack():
    """one shared AsyncExitStack for both clients, one task"""
    async with contextlib.AsyncExitStack() as stack:
        for _ in range(2):
            stack.push_async_callback(closing, await opened())


@pattern
async def opener_done():
    """a short task opens it and ends, another task closes it"""
    c = await asyncio.create_task(opened())
    await closing(c)


@pattern
async def opener_busy():
    """the opener is still running something else when another task closes it"""
    ready, never = asyncio.get_running_loop().create_future(), asyncio.Event()

    async def opener():
        ready.set_result(await opened())
        await never.wait()
    task = asyncio.create_task(opener())
    await closing(await ready)
    never.set()
    result, = await asyncio.gather(task, return_exceptions=True)
    note("opener ended", how=type(result).__name__)


@pattern
async def opener_waits():
    """main opens it, starts a task to close it and waits for that task"""
    c = await opened()
    await asyncio.create_task(closing(c))


@pattern
async def gather_open():
    """asyncio.gather opens two, main closes them newest first"""
    a, b = await asyncio.gather(opened(), opened())
    await closing(b, a)


@pattern
async def gather_both():
    """gather opens two, a second gather closes them"""
    a, b = await asyncio.gather(opened(), opened())
    await asyncio.gather(closing(a), closing(b))


@pattern
async def gather_whole_life():
    """gather runs two jobs, each opens, uses and closes its own client"""
    async def job():
        await closing(await opened())
    await asyncio.gather(job(), job())


@pattern
async def break_generator():
    """async generator with try/finally, the reader breaks out of the loop"""
    async def items():
        c = await opened()
        try:
            yield 1
            yield 2
        finally:
            await closing(c)
    async for _ in items():
        break
    gc.collect()
    await asyncio.sleep(0.5)


@pattern
def pytest_fixture():
    """setup and teardown the way pytest-asyncio runs an async generator fixture"""
    async def fixture():
        c = await opened()
        yield c
        await closing(c)

    async def step(gen):
        with contextlib.suppress(StopAsyncIteration):
            return await gen.__anext__()
    with asyncio.Runner() as runner:
        gen = fixture()
        c = runner.run(step(gen))
        runner.run(use(c))
        runner.run(step(gen))


@pattern
async def timeout_call():
    """anyio.fail_after around a slow call, then a normal close"""
    import anyio
    c = await opened()
    try:
        with anyio.fail_after(0.3):
            await use(c, wait=2)
        note("no timeout")
    except TimeoutError:
        pass
    await use(c)
    await closing(c)


@pattern
async def anyio_timeout_open():
    """anyio.fail_after around open() only, close later"""
    import anyio
    with anyio.fail_after(5):
        c = await opened()
    await closing(c)


@pattern
async def wait_for_open():
    """asyncio.wait_for around open() only, close later"""
    c = await asyncio.wait_for(opened(), 5)
    await closing(c)


async def web(lifespan=None, routes=(), paths=()):
    """A real Starlette app on a local port, called from a thread, then stopped the normal way."""
    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route

    def route(path, fn):
        async def handler(request):
            await fn()
            return PlainTextResponse("ok")
        return Route(path, handler)
    app = Starlette(routes=[route(p, f) for p, f in routes], lifespan=lifespan)
    sock = socket.create_server(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))

    def browser():
        for path in paths:
            with contextlib.suppress(OSError):
                urllib.request.urlopen(f"http://127.0.0.1:{sock.getsockname()[1]}{path}", timeout=30).read()
        server.should_exit = True
    threading.Thread(target=browser, daemon=True).start()
    await server.serve(sockets=[sock])


@pattern
async def web_lifespan():
    """web app: opened and closed in the lifespan function"""
    box = []

    @contextlib.asynccontextmanager
    async def lifespan(app):
        box.append(await opened())
        yield
        await closing(*box)
    await web(lifespan, [("/use", lambda: use(box[0]))], ["/use", "/use"])


@pattern
async def web_lazy():
    """web app: opened in the first request, closed at shutdown"""
    box = []

    async def first():
        box.append(await opened())

    @contextlib.asynccontextmanager
    async def lifespan(app):
        yield
        await closing(*box)
    await web(lifespan, [("/first", first)], ["/first"])


@pattern
async def web_two_requests():
    """web app: opened in one request, closed in another"""
    box = []

    async def connect():
        box.append(await opened())
    await web(None, [("/connect", connect), ("/close", lambda: closing(*box))], ["/connect", "/close"])


@pattern
async def crash():
    """your own code raises while the client is open, nothing closes it"""
    globals()["KEEP"] = await opened()
    raise ValueError("a bug of mine")


@pattern
async def crash_in_with():
    """the same bug inside async with (ignores --api)"""
    from mcp import Client
    async with Client(TARGET) as c:
        await c.call_tool("echo", {"text": "hi"})
        raise ValueError("a bug of mine")


# ---- helpers that manage clients for you (these ignore --api, so they only run with the default) ---------

def group_params():
    from mcp.client.session_group import StreamableHttpParameters
    return StreamableHttpParameters(url=TARGET) if isinstance(TARGET, str) else TARGET


@pattern
async def group():
    """mcp.ClientSessionGroup, two servers, async with"""
    from mcp import ClientSessionGroup
    async with ClientSessionGroup(component_name_hook=namer()) as g:
        await g.connect_to_server(group_params())
        await g.connect_to_server(group_params())
        note("closing")
    note("closed")


@pattern
async def group_own_stack():
    """ClientSessionGroup with your own exit_stack"""
    from mcp import ClientSessionGroup
    try:
        async with contextlib.AsyncExitStack() as stack:
            async with ClientSessionGroup(exit_stack=stack) as g:
                await g.connect_to_server(group_params())
                note("closing")
        note("closed")
    except Exception as e:
        note("close raised", error=flat(e))


@pattern
async def group_drop_oldest():
    """ClientSessionGroup, disconnect_from_server on the older of two"""
    from mcp import ClientSessionGroup
    async with ClientSessionGroup(component_name_hook=namer()) as g:
        first = await g.connect_to_server(group_params())
        await g.connect_to_server(group_params())
        note("closing")
        try:
            await g.disconnect_from_server(first)
            note("closed")
        except Exception as e:
            note("close raised", error=flat(e))


def namer():
    names = iter(range(100))
    return lambda name, info: f"{next(names)}_{name}"


@pattern
async def openai_manager():
    """openai-agents MCPServerManager, opened in one task, closed in another, in parallel"""
    from agents.mcp import MCPServerManager
    m = MCPServerManager([openai_server(), openai_server()], connect_in_parallel=True)
    await asyncio.create_task(m.connect_all())
    assert len(m.active_servers) == 2, m.errors
    note("closing")
    await asyncio.create_task(m.cleanup_all())
    note("closed")


# ---- one run, and the driver -----------------------------------------------------------------------------

APIS = {"stack": Stack, "client": Plain, "owned": Owned, "openai": OpenAI}


def watch_cpu(folder):
    """Every second, write how much of one core this process used."""
    while True:
        used = time.process_time()
        time.sleep(1)
        with open(os.path.join(folder, "cpu"), "w") as f:
            f.write(f"{time.process_time() - used:.2f}")


def child(name, api, folder, url):
    global API, TARGET
    from mcp import StdioServerParameters
    sys.path.insert(0, HERE)
    API = APIS[api]
    TARGET = url or StdioServerParameters(command=sys.executable, args=[os.path.abspath(__file__), "--serve", "stdio", folder])
    fn = PATTERNS[name]
    threading.Thread(target=watch_cpu, args=(folder,), daemon=True).start()
    asyncio.run(fn()) if asyncio.iscoroutinefunction(fn) else fn()
    note("end")


def running(folder):
    """Process ids of our stdio servers that still run: each one keeps its own file locked."""
    pids = []
    for name in os.listdir(folder):
        if name.startswith("server-"):
            with open(os.path.join(folder, name)) as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pids.append(int(name.split("-")[1]))
    return pids


def run(name, api, url, limit, http_folder):
    """Returns (what happened, detail dict)."""
    with tempfile.TemporaryDirectory() as folder:
        count = lambda: open(os.path.join(http_folder, "methods")).read().split().count("DELETE") if url else 0
        deletes = count() if url and os.path.exists(os.path.join(http_folder, "methods")) else 0
        with open(os.path.join(folder, "out"), "w+") as out, open(os.path.join(folder, "err"), "w+") as err:
            start = time.monotonic()
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--child", name, api, folder, url or ""],
                                 stdout=out, stderr=err, start_new_session=True)
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(limit)
            hung = p.returncode is None
            at_limit = len(running(folder)) if hung else 0
            cpu_file = os.path.join(folder, "cpu")
            cpu = float(open(cpu_file).read() or 0) if hung and os.path.exists(cpu_file) else 0
            if hung:
                p.kill()
                p.wait()
            took = time.monotonic() - start
            time.sleep(1)                              # a server gets a second to notice its stdin is gone
            left = running(folder)
            for pid in left:
                os.kill(pid, signal.SIGKILL)
            out.seek(0), err.seek(0)
            events, errors = [json.loads(x) for x in out if x.startswith("{")], err.read()
        raised = [e["error"] for e in events if e["event"] == "close raised"]
        text = " ".join(raised) + errors
        d = dict(seconds=round(took, 1), cpu=cpu, exit=p.returncode,
                 last=events[-1]["event"] if events else "-", raised=raised, servers_at_limit=at_limit, servers_left=len(left),
                 closes=[e["event"] for e in events if e["event"] in ("closed", "close raised")],
                 other=[e for e in events if e["event"] in ("no timeout", "opener ended")],
                 different_task="in a different task than" in text, not_current="isn't the current task" in text,
                 deletes=count() - deletes if url else None, stderr=errors[-6000:])
        d["my_bug_shown"] = "ValueError: a bug of mine" in errors
        failed = p.returncode not in (0, -9) and not d["my_bug_shown"]
        problem = raised or d["different_task"] or d["not_current"] or failed
        what = ("hang + error" if problem else "hang") if hung else ("error" if problem else "clean")
        missing = re.search("ModuleNotFoundError: .*", errors)
        if missing:                                    # nothing was tested, so it isn't an MCP error
            what = f"not run, {missing[0]}"
        return what, d


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("patterns", nargs="*")
    a.add_argument("-n", type=int, default=1)
    a.add_argument("--api", default="stack", choices=APIS)
    a.add_argument("--transport", choices=["stdio", "http"])
    a.add_argument("--limit", type=float, default=8)
    a.add_argument("--json", help="also append every run to this file")
    a.add_argument("--list", action="store_true")
    o = a.parse_args()
    if o.list:
        for name, fn in PATTERNS.items():
            print(f"{name:20} {fn.__doc__}")
        return
    if unknown := [x for x in o.patterns if x not in PATTERNS]:
        a.error(f"no pattern called {', '.join(unknown)}, see --list")
    if o.limit < 3:
        a.error("--limit has to be 3 seconds or more, starting up takes about one")
    with tempfile.TemporaryDirectory() as http_folder:
        http = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--serve", "http", http_folder], start_new_session=True)
        try:
            port_file = os.path.join(http_folder, "port")
            deadline = time.monotonic() + 30
            while not os.path.exists(port_file):
                if http.poll() is not None or time.monotonic() > deadline:
                    sys.exit("the local HTTP server didn't start")
                time.sleep(0.05)
            url = f"http://127.0.0.1:{open(port_file).read()}/mcp"
            print(f"{'pattern':20}{'transport':10} what happened")
            helpers = {"crash_in_with", "group", "group_own_stack", "group_drop_oldest", "openai_manager"}
            for name in o.patterns or [x for x in PATTERNS if o.api == "stack" or x not in helpers]:
                for transport in [o.transport] if o.transport else ["stdio", "http"]:
                    seen = collections.Counter()
                    for _ in range(o.n):
                        what, d = run(name, o.api, url if transport == "http" else None, o.limit, http_folder)
                        kind = "different task" if d["different_task"] else "wrong order" if d["not_current"] else ""
                        extra = [f"says: {kind}"] if kind else []
                        if what.startswith("hang"):
                            extra.append("CPU busy" if d["cpu"] > 0.1 else "CPU idle")
                            extra.append(f"{d['servers_at_limit']} servers still up" if transport == "stdio" else "")
                        if name.startswith("crash"):
                            extra.append("my traceback shows" if d["my_bug_shown"] else "MY TRACEBACK IS MISSING")
                        if d["servers_left"]:
                            extra.append(f"{d['servers_left']} SERVERS LEFT")
                        seen[" | ".join([what] + [x for x in extra if x])] += 1
                        if o.json:
                            with open(o.json, "a") as f:
                                f.write(json.dumps(dict(pattern=name, api=o.api, transport=transport, what=what, **d)) + "\n")
                    print(f"{name:20}{transport:10} " + "; ".join(f"{n}x {k}" for k, n in seen.items()), flush=True)
        finally:
            http.terminate()
            try:
                http.wait(5)
            except subprocess.TimeoutExpired:
                http.kill()
                http.wait()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(*sys.argv[2:4])
    elif sys.argv[1:2] == ["--child"]:
        child(*sys.argv[2:6])
    else:
        main()

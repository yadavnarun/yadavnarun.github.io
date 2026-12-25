"""What does LangGraph's RetryPolicy retry, and when does that place an order twice?

Runs against a small server on 127.0.0.1. No API keys, nothing leaves your machine.
Orders, tools and model replies are made up. Takes about 20 seconds.

    pip install langgraph langchain requests httpx httpx2 openai anthropic aiohttp
    python langgraph-retry-check.py

Prints 1. which errors each policy retries  2. orders on the server after one lost reply
3. ToolNode and agent cases. Ran on Python 3.12.
"""
import asyncio, json, os, socket, sqlite3, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version

os.environ.update(LANGSMITH_TRACING="false", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
import aiohttp, anthropic, httpx, httpx2, openai, requests
from langchain.agents import create_agent
from langchain.agents.middleware import ToolRetryMiddleware
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import NodeTimeoutError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, ToolRuntime
from langgraph.types import RetryPolicy, Send, default_retry_on
from urllib3.exceptions import NewConnectionError


# ---- the two functions to copy ----------------------------------------------------------

def retry_writes(exc):
    """For nodes that change something: True only if no connection was ever made.
    One write per node, no redirects (aiohttp, requests: allow_redirects=False), no POST retries in the client."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout, httpx2.ConnectError,
                        httpx2.ConnectTimeout, requests.ConnectTimeout,
                        aiohttp.ClientConnectorError, ConnectionRefusedError)):
        return True
    if isinstance(exc, requests.ConnectionError):       # also covers lost replies, so look inside
        cause = exc.args[0] if exc.args else None
        return isinstance(getattr(cause, "reason", None), NewConnectionError)
    if isinstance(exc, urllib.error.URLError):
        return isinstance(exc.reason, (ConnectionRefusedError, socket.gaierror))
    return False


def retry_reads(exc):
    """For nodes that only read, or only call a model: anything that may pass by itself."""
    response = getattr(exc, "response", None)
    for status in (getattr(response, "status_code", None), getattr(exc, "status_code", None),
                   getattr(exc, "status", None)):
        if isinstance(status, int):
            return status in (408, 429) or status >= 500
    return isinstance(exc, (
        ConnectionError, TimeoutError, NodeTimeoutError, urllib.error.URLError,
        requests.ConnectionError, requests.Timeout, httpx.TransportError, httpx2.TransportError,
        aiohttp.ClientConnectionError, openai.APIConnectionError, anthropic.APIConnectionError))


# ---- the server: it always commits the order first, then misbehaves once -----------------

ORDERS, SEEN, HITS = [], {}, []


class Server(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        HITS.append(self.path)
        kind, _, arg = self.path.strip("/").partition("/")
        if kind == "status":
            return self.reply(int(arg.split("/")[0]))
        if kind == "hang":
            time.sleep(0.8)
            return self.reply(200)
        if kind == "cut":
            self.close_connection = True
            return
        key = self.headers.get("Idempotency-Key")       # kind == "orders"
        first = not ORDERS or arg == "lost-always"
        if key is None or key not in SEEN:
            ORDERS.append(key)                          # committed here, before any reply
            SEEN[key] = True
        if first and arg.startswith("lost"):
            self.close_connection = True
            return
        if first and arg == "slow":
            time.sleep(0.8)
        if first and arg == "redirect":
            self.send_response(303)
            self.send_header("Location", f"{DEAD}/receipt")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        self.reply(503 if first and arg == "503" else 200)

    do_GET = do_POST

    def reply(self, code):
        body = json.dumps({"error": {"message": "made up", "type": "test"}} if code > 399 else {}).encode()
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass                                        # the client gave up; the order stands

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
server.daemon_threads = True
server.handle_error = lambda *args: None
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"
with socket.socket() as spare:
    spare.bind(("127.0.0.1", 0))
    DEAD = f"http://127.0.0.1:{spare.getsockname()[1]}"     # closed again: refuses connections


# ---- five HTTP clients, same request -----------------------------------------------------

def head(key):
    return {"Idempotency-Key": key} if key else {}


def with_requests(url, key=None):
    requests.post(url, json={}, headers=head(key), timeout=0.3).raise_for_status()


def with_httpx(url, key=None):
    httpx.post(url, json={}, headers=head(key), timeout=0.3).raise_for_status()


def with_httpx2(url, key=None):
    httpx2.post(url, json={}, headers=head(key), timeout=0.3).raise_for_status()


def with_urllib(url, key=None):
    urllib.request.urlopen(urllib.request.Request(url, b"{}", head(key)), timeout=0.3).read()


def with_aiohttp(url, key=None):
    async def go():
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=0.3)) as session:
            async with session.post(url, json={}, headers=head(key)) as response:
                response.raise_for_status()
    asyncio.run(go())


CLIENTS = {"aiohttp": with_aiohttp, "httpx": with_httpx, "httpx2": with_httpx2,
           "requests": with_requests, "urllib": with_urllib}


def caught(call, *args):
    try:
        call(*args)
    except Exception as exc:
        return exc
    raise SystemExit(f"{call} {args} did not fail")


def with_sdk(sdk, path, timeout=0.3):
    kwargs = dict(api_key="dummy", base_url=path, max_retries=0, timeout=timeout)
    messages = [{"role": "user", "content": "hi"}]
    if sdk is openai:
        openai.OpenAI(**kwargs).chat.completions.create(model="m", messages=messages)
    else:
        anthropic.Anthropic(**kwargs).messages.create(model="m", max_tokens=9, messages=messages)


# ---- 1. real exceptions through the predicates ---------------------------------------------

def part1():
    print("1. RETRIED?\n")
    print(f"{'error':55}{'default':>9}{'reads':>8}{'writes':>8}")
    rows = []
    for name, post in CLIENTS.items():
        for what, path in (("400", "/status/400"), ("429", "/status/429"), ("503", "/status/503"),
                           ("no reply in time", "/hang"), ("connection dropped", "/cut")):
            rows.append((f"{name} {what}", caught(post, URL + path)))
        rows.append((f"{name} refused", caught(post, DEAD)))
    for sdk in (anthropic, openai):
        name = sdk.__name__
        for code in (400, 401, 429, 503):
            rows.append((f"{name} {code}", caught(with_sdk, sdk, f"{URL}/status/{code}")))
        rows.append((f"{name} no reply in time", caught(with_sdk, sdk, URL + "/hang")))
        rows.append((f"{name} connection dropped", caught(with_sdk, sdk, URL + "/cut")))
        rows.append((f"{name} refused", caught(with_sdk, sdk, DEAD)))

    db = sqlite3.connect(":memory:")
    db.execute("create table t (id integer primary key)")
    db.execute("insert into t values (1)")

    async def late():
        await asyncio.wait_for(asyncio.sleep(1), 0.01)

    rows += [
        ("stdlib ValueError (bad JSON)", caught(json.loads, "{")),
        ("stdlib KeyError", caught({}.__getitem__, "x")),
        ("stdlib FileNotFoundError", caught(open, "/no/such/file")),
        ("stdlib asyncio.wait_for", caught(lambda: asyncio.run(late()))),
        ("stdlib sqlite3 duplicate key", caught(db.execute, "insert into t values (1)")),
        ("stdlib subprocess exit code 1",
         caught(lambda: subprocess.run([sys.executable, "-c", "raise SystemExit(1)"], check=True))),
        ("langgraph node timeout", NodeTimeoutError("node", 1.0, kind="run", run_timeout=0.5)),
    ]
    for label, exc in rows:
        full = f"{label}: {type(exc).__name__}"
        cells = ["yes" if f(exc) else "no" for f in (default_retry_on, retry_reads, retry_writes)]
        print(f"{full:55}{cells[0]:>9}{cells[1]:>8}{cells[2]:>8}")


# ---- 2. one lost reply, counted on the server ----------------------------------------------

def fast(retry_on=default_retry_on):                    # default policy, minus the waiting
    return RetryPolicy(initial_interval=0.01, jitter=False, retry_on=retry_on)


def reset():
    ORDERS.clear(), SEEN.clear(), HITS.clear()


def run(node, policy=None, **kwargs):
    """Runs a one-node graph. Returns (orders on the server, how the graph ended)."""
    reset()
    graph = StateGraph(MessagesState).add_node("n", node, retry_policy=policy, **kwargs)
    app = graph.add_edge(START, "n").compile()
    try:
        asyncio.run(app.ainvoke({"messages": []})) if kwargs else app.invoke({"messages": []})
        return len(ORDERS), "ok"
    except Exception as exc:
        return len(ORDERS), type(exc).__name__


def requests_fix(exc):                                  # default + "requests timeouts are transient"
    return isinstance(exc, (requests.ConnectionError, requests.Timeout)) or default_retry_on(exc)


def part2():
    print("\n2. ORDERS ON THE SERVER, one order wanted, first reply goes wrong\n")
    print(f"{'':44}" + "".join(f"{name:>10}" for name in CLIENTS))
    for title, policy, key in (("no retry policy", None, None), ("RetryPolicy()", fast(), None),
                               ("retry_on=retry_writes", fast(retry_writes), None),
                               ("RetryPolicy() + idempotency key", fast(), "order-42")):
        for fault in ("lost", "slow", "503", "refused"):
            cells = []
            for post in CLIENTS.values():
                tries = []

                def node(state):
                    tries.append(1)
                    dead = fault == "refused" and len(tries) == 1
                    post(DEAD if dead else f"{URL}/orders/{fault}", key)

                orders, end = run(node, policy)
                cells.append(f"{orders}{'' if end == 'ok' else ' err'}")
            print(f"{title + ', ' + fault:44}" + "".join(f"{c:>10}" for c in cells))
    print("\nextra cases")
    print(f"  {'httpx, every reply lost, RetryPolicy()':56}", *run(lambda s: with_httpx(f"{URL}/orders/lost-always"), fast()))
    for title, fault, policy in (
            ("requests, lost reply, retrying all ConnectionErrors", "lost", fast(requests_fix)),
            ("requests, slow reply, retrying all Timeouts", "slow", fast(requests_fix))):
        print(f"  {title:56}", *run(lambda s: with_requests(f"{URL}/orders/{fault}"), policy))
    for name, post in CLIENTS.items():
        print(f"  {name + ', redirect to a dead host, retry_writes':56}",
              *run(lambda s: post(f"{URL}/orders/redirect"), fast(retry_writes)))


# ---- 3. ToolNode, agents, timeouts, SDK retries ----------------------------------------------

def make_tools(fault="none", key="none", post=with_httpx):
    stock_tries = []

    @tool
    def place_order(sku: str, runtime: ToolRuntime) -> str:
        """Place an order."""
        thread = (runtime.config.get("configurable") or {}).get("thread_id", "")
        value = {"none": None, "uuid": str(uuid.uuid4()), "call": f"{thread}:{runtime.tool_call_id}"}[key]
        post(f"{URL}/orders/{fault}", value)
        return "ordered"

    @tool
    def reserve_stock(sku: str) -> str:
        """Reserve stock. Can't connect the first time."""
        stock_tries.append(1)
        with_httpx(DEAD if len(stock_tries) == 1 else f"{URL}/status/200")
        return "reserved"

    return [place_order, reserve_stock]


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def ask(*names):
    return AIMessage("", tool_calls=[{"name": n, "id": f"call-{n}", "args": {"sku": "A1"}} for n in names])


def tool_graph(tools, policy, names, split=False, saver=None, **kwargs):
    graph = StateGraph(MessagesState).add_node("tools", ToolNode(tools, **kwargs), retry_policy=policy)
    if split:                                           # one task per tool call
        graph.add_conditional_edges(
            START, lambda s: [Send("tools", [c]) for c in s["messages"][-1].tool_calls], ["tools"])
    else:
        graph.add_edge(START, "tools")
    reset()
    app, config = graph.compile(checkpointer=saver), {"configurable": {"thread_id": "t1"}}
    try:
        app.invoke({"messages": [ask(*names)]}, config)
        end = "ok"
    except Exception as exc:
        end = type(exc).__name__
    return app, config, end


def show(title, *cells):
    print(f"  {title:62}", *cells)


def part3():
    print("\n3. TOOLNODE AND AGENTS (orders on the server, how it ended)\n")
    both = ("place_order", "reserve_stock")
    for title, split in (("two calls in one ToolNode, only the other one failed", False),
                         ("same, one Send per call", True)):
        *_, end = tool_graph(make_tools(), fast(retry_writes), both, split)
        show(title, len(ORDERS), end)
    *_, end = tool_graph(make_tools("lost"), fast(), ["place_order"], handle_tool_errors=True)
    show("lost reply, handle_tool_errors=True", len(ORDERS), end)
    for key in ("uuid", "call"):
        *_, end = tool_graph(make_tools("lost", key), fast(), ["place_order"])
        show(f"lost reply, key from {'uuid4() in the tool' if key == 'uuid' else 'thread + tool call id'}",
             len(ORDERS), end)
    for key in ("none", "call"):
        app, config, end = tool_graph(make_tools("lost", key), fast(retry_writes), ["place_order"],
                                      saver=InMemorySaver())
        before = len(ORDERS)
        app.invoke(None, config)
        show(f"retry_writes, then resume, {'no key' if key == 'none' else 'with that key'}",
             f"{before} {end}, then {len(ORDERS)}")

    reset()
    model = FakeModel(messages=iter([ask("place_order"), AIMessage("done")]))
    agent = create_agent(model, make_tools("slow", post=with_requests),
                         middleware=[ToolRetryMiddleware(initial_delay=0.01, jitter=False)])
    agent.invoke({"messages": [("user", "order one")]})
    show("create_agent + ToolRetryMiddleware(), requests, slow reply", len(ORDERS), "ok")

    async def slow_node(state):
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(f"{URL}/orders/slow", json={})
    show("add_node(timeout=0.3), slow reply", *run(slow_node, fast(), timeout=0.3))

    async def own_deadline(state):
        await asyncio.wait_for(slow_node(state), 0.3)
    show("asyncio.wait_for inside the node, slow reply", *run(own_deadline, fast(), timeout=9))

    def model_node(state):
        openai.OpenAI(api_key="dummy", base_url=f"{URL}/status/500", timeout=5).chat.completions.create(
            model="m", messages=[{"role": "user", "content": "hi"}])
    run(model_node, fast())
    show("openai SDK with its own retries + RetryPolicy(), 500", len(HITS), "requests sent")


if __name__ == "__main__":
    print(", ".join(f"{p} {version(p)}" for p in (
        "langgraph", "langchain", "aiohttp", "anthropic", "httpx", "httpx2", "openai", "requests")), "\n")
    part1()
    part2()
    part3()

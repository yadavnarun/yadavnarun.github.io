"""Which LLM calls get lost or sent twice when one async client is used from several asyncio.run() calls?

    python event-loop-closed-counter.py              every test, about 4 minutes
    python event-loop-closed-counter.py sdks fixes   only these: sdks size gap pool setups fixes tls
    python event-loop-closed-counter.py --json sdks  also print the raw rows

It starts a dummy LLM server on 127.0.0.1, points each installed SDK at it with a fake key,
and counts what the server received. Libraries you don't have are skipped. No real API is called.
The prompts are made up: "job-3" and padding. Needs Python 3.11+; tls also needs the openssl command.
"""
import asyncio, collections, importlib.metadata, json, os, re, shutil, ssl, subprocess, sys, tempfile
import threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

for name in [k for k in os.environ if k.lower().endswith("_proxy")]:
    del os.environ[name]
os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false", OPENAI_AGENTS_DISABLE_TRACING="1",
                  OPENAI_API_KEY="fake", ANTHROPIC_API_KEY="fake", NO_PROXY="*")

# ---------------------------------------------------------------- the server that counts

LOG = []            # one entry per request that reached the server
IDLE_CLOSE = None   # seconds after which the server drops a quiet connection
USAGE = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
         "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
         "output_tokens_details": {"reasoning_tokens": 0}}
CHAT = {"id": "c1", "object": "chat.completion", "created": 1, "model": "dummy", "choices": [
    {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"ok": true}'}}],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
CLAUDE = {"id": "m1", "type": "message", "role": "assistant", "model": "dummy", "stop_reason": "end_turn",
          "stop_sequence": None, "content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 1, "output_tokens": 1}}
RESPONSES = {"id": "r1", "object": "response", "created_at": 1, "model": "dummy", "status": "completed", "output": [
    {"id": "m1", "type": "message", "role": "assistant", "status": "completed",
     "content": [{"type": "output_text", "text": "ok", "annotations": []}]}],
    "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "usage": USAGE}
GEMINI = {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"          # keep-alive is on

    def setup(self):
        self.timeout = IDLE_CLOSE
        super().setup()

    def do_POST(self):
        entry = {"job": None, "whole": False, "retry": self.headers.get("x-stainless-retry-count"),
                 "idempotency": self.headers.get("idempotency-key"), "conn": self.client_address[1]}
        LOG.append(entry)
        left, body = int(self.headers.get("content-length", 0)), b""
        while left > 0:
            try:
                piece = self.rfile.read1(min(left, 65536))
            except OSError:
                piece = b""
            if not piece:
                self.close_connection = True
                return                     # the rest of the request never came
            body, left = body + piece, left - len(piece)
            if entry["job"] is None and (found := re.search(rb"job-\d+", body)):
                entry["job"] = found[0].decode()
        entry["whole"] = True
        if b'"stream":true' in body.replace(b" ", b""):
            return self.stream()
        reply = (CLAUDE if "messages" in self.path else RESPONSES if "responses" in self.path
                 else GEMINI if "generateContent" in self.path else CHAT)
        self.answer(json.dumps(reply).encode(), "application/json")

    def stream(self):
        chunk = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "dummy", "choices": [
            {"index": 0, "delta": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]}
        self.answer(f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode(), "text/event-stream")

    def answer(self, data, kind):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_):
        pass


def make_certificate(folder):
    cert, key = os.path.join(folder, "cert.pem"), os.path.join(folder, "key.pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=localhost",
                    "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1", "-keyout", key, "-out", cert],
                   check=True, capture_output=True)
    return cert, key


def start_server(tls):
    server = Server(("127.0.0.1", 0), Handler)
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*tls)
        server.socket = ctx.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        os.environ["SSL_CERT_FILE"] = tls[0]          # the clients trust our certificate
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http{'s' if tls else ''}://127.0.0.1:{server.server_address[1]}"


# ---------------------------------------------------------------- one shared client per library
# Each function returns (async function taking a prompt, the client). keep=False turns client keep-alive off.

def msgs(prompt):
    return [{"role": "user", "content": prompt}]


def off(retries):
    return {} if retries else {"max_retries": 0}


def no_pool(sdk, keep):
    if keep:
        return {}
    import httpx2
    return {"http_client": sdk.DefaultAsyncHttpxClient(limits=httpx2.Limits(max_keepalive_connections=0))}


def use_openai(url, retries, keep=True, timeout=600, stream=False):
    import openai
    client = openai.AsyncOpenAI(base_url=url + "/v1", timeout=timeout, **off(retries), **no_pool(openai, keep))

    async def call(prompt):
        reply = await client.chat.completions.create(model="dummy", messages=msgs(prompt), stream=stream)
        if stream:
            async for _ in reply:
                pass
    return call, client


def use_openai_stream(url, retries, **kw):
    return use_openai(url, retries, stream=True, **kw)


def use_anthropic(url, retries, keep=True, timeout=600):
    import anthropic
    client = anthropic.AsyncAnthropic(base_url=url, timeout=timeout, **off(retries), **no_pool(anthropic, keep))
    return lambda p: client.messages.create(model="dummy", max_tokens=9, messages=msgs(p)), client


def use_google(url, retries, httpx=False):
    from google import genai
    options = {"base_url": url}
    if httpx:
        genai._api_client.has_aiohttp = False         # what you get when aiohttp isn't installed
    if retries:
        options["retry_options"] = {"attempts": 5}    # off by default in this SDK
    client = genai.Client(api_key="fake", http_options=options)
    return lambda p: client.aio.models.generate_content(model="dummy", contents=p), client


def use_google_httpx(url, retries):
    return use_google(url, retries, httpx=True)


def use_litellm(url, retries, model="openai/dummy", path="/v1"):
    import litellm
    litellm.suppress_debug_info = True
    return lambda p: litellm.acompletion(model=model, messages=msgs(p), api_base=url + path, api_key="fake", **off(retries)), None


def use_litellm_claude(url, retries):
    return use_litellm(url, retries, "anthropic/claude-dummy", "")


def use_chatopenai(url, retries):
    from langchain_openai import ChatOpenAI
    model = ChatOpenAI(model="dummy", base_url=url + "/v1", api_key="fake", **off(retries))
    return model.ainvoke, None


def use_chatopenai_new(url, retries):
    return lambda p: use_chatopenai(url, retries)[0](p), None


def use_chatanthropic(url, retries):
    from langchain_anthropic import ChatAnthropic
    model = ChatAnthropic(model="dummy", base_url=url, api_key="fake", max_tokens=9, **off(retries))
    return model.ainvoke, None


def use_chatanthropic_new(url, retries):
    return lambda p: use_chatanthropic(url, retries)[0](p), None


def use_pydantic_ai(url, retries, own=False):
    import openai
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    if own:
        provider = OpenAIProvider(openai_client=openai.AsyncOpenAI(base_url=url + "/v1", **off(retries)))
    else:
        provider = OpenAIProvider(base_url=url + "/v1", api_key="fake")
        if not retries:
            provider.client.max_retries = 0
    return Agent(OpenAIChatModel("dummy", provider=provider)).run, None


def use_pydantic_ai_own(url, retries):
    return use_pydantic_ai(url, retries, own=True)


def use_instructor(url, retries):
    import instructor, openai, pydantic
    Answer = pydantic.create_model("Answer", ok=(bool, ...))
    client = instructor.from_openai(openai.AsyncOpenAI(base_url=url + "/v1", **off(retries)), mode=instructor.Mode.JSON)
    return lambda p: client.chat.completions.create(model="dummy", messages=msgs(p), response_model=Answer, **off(retries)), None


def use_agents(url, retries, fresh=False):
    from agents import Agent, OpenAIProvider, RunConfig, Runner
    agent = Agent(name="a", model="dummy")

    def config():
        provider = OpenAIProvider(base_url=url + "/v1", api_key="fake")
        if not retries:
            provider._get_client().max_retries = 0
        return RunConfig(model_provider=provider, tracing_disabled=True)
    shared = config()
    return lambda p: Runner.run(agent, p, run_config=config() if fresh else shared), None


def use_agents_new(url, retries):
    return use_agents(url, retries, fresh=True)


def use_agents_own(url, retries):
    """The fix: every run brings its own AsyncOpenAI and closes it."""
    import openai
    from agents import Agent, OpenAIProvider, RunConfig, Runner

    async def call(prompt):
        async with openai.AsyncOpenAI(base_url=url + "/v1", **off(retries)) as client:
            config = RunConfig(model_provider=OpenAIProvider(openai_client=client), tracing_disabled=True)
            await Runner.run(Agent(name="a", model="dummy"), prompt, run_config=config)
    return call, None


LIBS = {  # name: (package, function)
    "anthropic": ("anthropic", use_anthropic),
    "google-genai, aiohttp": ("google-genai", use_google),
    "google-genai, httpx2": ("google-genai", use_google_httpx),
    "instructor + openai": ("instructor", use_instructor),
    "langchain-anthropic, one model": ("langchain-anthropic", use_chatanthropic),
    "langchain-anthropic, new model per run": ("langchain-anthropic", use_chatanthropic_new),
    "langchain-openai, one model": ("langchain-openai", use_chatopenai),
    "langchain-openai, new model per run": ("langchain-openai", use_chatopenai_new),
    "litellm, anthropic/": ("litellm", use_litellm_claude),
    "litellm, openai/": ("litellm", use_litellm),
    "openai": ("openai", use_openai),
    "openai, stream=True": ("openai", use_openai_stream),
    "openai-agents, one provider": ("openai-agents", use_agents),
    "openai-agents, new provider per run": ("openai-agents", use_agents_new),
    "openai-agents, own client per run": ("openai-agents", use_agents_own),
    "pydantic-ai, its own client": ("pydantic-ai-slim", use_pydantic_ai),
    "pydantic-ai, your AsyncOpenAI": ("pydantic-ai-slim", use_pydantic_ai_own),
}

# ---------------------------------------------------------------- running calls and matching them to the log


def describe(error):
    names, seen = [], error
    while seen is not None and len(names) < 4:
        names.append(f"{type(seen).__name__}: {str(seen).splitlines()[0][:90] if str(seen) else ''}")
        seen = seen.__cause__
    return " <- ".join(names)


def was_sent(error):
    """True if the traceback says bytes of the request had already gone out when it broke. Sees only the last retry."""
    while error is not None:
        frame = error.__traceback__
        while frame is not None:
            if frame.tb_frame.f_code.co_name in ("_response_closed", "_receive_response_headers"):
                return True
            frame = frame.tb_next
        error = error.__cause__
    return False


class Jobs:
    def __init__(self, pad=0):
        self.rows, self.pad, self.lock = [], "x" * pad, threading.Lock()

    async def one(self, call):
        with self.lock:
            row = {"job": f"job-{len(self.rows) + 1}", "error": None}
            self.rows.append(row)
        start = time.perf_counter()
        try:
            await call(row["job"] + " " + self.pad)
        except Exception as error:
            row["error"], row["trace_says_sent"] = describe(error), was_sent(error)
        row["seconds"] = round(time.perf_counter() - start, 2)

    def finish(self):
        time.sleep(0.3)
        for row in self.rows:
            mine = [e for e in LOG if e["job"] == row["job"]]
            row["whole"] = sum(e["whole"] for e in mine)
            row["part"] = len(mine) - row["whole"]
            row["retry"] = [e["retry"] for e in mine]
            row["idempotency"] = any(e["idempotency"] for e in mine)
        return self.rows


def child(spec):
    """One test in a fresh process, so no library carries a client over from the last test."""
    global IDLE_CLOSE
    IDLE_CLOSE = spec.get("idle_close")
    url = start_server(spec.get("tls"))
    make = LIBS[spec["lib"]][1]
    call, _ = make(url, spec.get("retries", True), **spec.get("kw", {}))
    jobs, runs, how = Jobs(spec.get("pad", 0)), spec.get("runs", 6), spec.get("how", "asyncio.run")

    def run_each():
        for i in range(runs):
            if i and spec.get("gap"):
                time.sleep(spec["gap"])
            asyncio.run(jobs.one(call))

    if how == "asyncio.run":            # also a Celery-style worker: one asyncio.run per job
        run_each()
    elif how == "burst first":          # the first run opens several connections at once
        async def burst():
            await asyncio.gather(*(jobs.one(call) for _ in range(spec["burst"])))
        asyncio.run(burst())
        run_each()
    elif how == "loop per test":        # what pytest-asyncio does by default, without pytest
        for _ in range(runs):
            with asyncio.Runner() as runner:
                runner.run(jobs.one(call))
    elif how == "one loop":             # one loop for the process: a server, a notebook cell with await, or a Runner
        with asyncio.Runner() as runner:
            for _ in range(runs):
                runner.run(jobs.one(call))
    elif how == "thread helper":        # the notebook trick: asyncio.run in a throwaway thread
        async def notebook():
            for _ in range(runs):
                thread = threading.Thread(target=lambda: asyncio.run(jobs.one(call)))
                thread.start()
                thread.join()
        asyncio.run(notebook())
    elif how == "threads":              # each job on a pool thread that calls asyncio.run
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: asyncio.run(jobs.one(call)), range(runs)))
    elif how == "two live loops":       # two threads take turns, both loops stay open
        loops = [asyncio.new_event_loop() for _ in range(2)]
        for loop in loops:
            threading.Thread(target=loop.run_forever, daemon=True).start()
        for i in range(runs):
            asyncio.run_coroutine_threadsafe(jobs.one(call), loops[i % 2]).result()
    elif how == "background loop":      # the fix for sync code: one loop thread, jobs handed over to it
        loop = asyncio.new_event_loop()
        threading.Thread(target=loop.run_forever, daemon=True).start()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: asyncio.run_coroutine_threadsafe(jobs.one(call), loop).result(), range(runs)))
    elif how == "client per run":       # the fix with a new client for every run, closed inside it
        async def job():
            fresh_call, fresh = make(url, spec.get("retries", True))
            async with fresh:
                await jobs.one(fresh_call)
        for _ in range(runs):
            asyncio.run(job())
    rows = jobs.finish()
    print("RESULT " + json.dumps({"rows": rows, "connections": len({e["conn"] for e in LOG})}), flush=True)
    os._exit(0)


CHECK = []          # per failed call: did the traceback agree with the server?


def test(show, **spec):
    package = LIBS[spec["lib"]][0]
    try:
        importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return print(f"{show:<46} skipped, {package} isn't installed")
    done = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "child", json.dumps(spec)],
                          capture_output=True, text=True, timeout=300)
    line = next((x for x in done.stdout.splitlines() if x.startswith("RESULT ")), None)
    if line is None:
        return print(f"{show:<46} the test itself broke: {done.stderr.strip()[-300:]}")
    result = json.loads(line[7:])
    rows = result["rows"]
    failed = [r for r in rows if r["error"]]
    quiet = [r for r in rows if not r["error"] and r["whole"] + r["part"] > 1]
    lost = sum(1 for r in failed if r["whole"])
    CHECK.extend(r["trace_says_sent"] == (r["whole"] + r["part"] > 0) for r in failed)
    print(f"{show:<46} {len(rows):>5} {len(failed):>6} {lost:>8} {len(quiet):>6} "
          f"{sum(r['whole'] for r in rows):>8} {sum(r['part'] for r in rows):>5} "
          f"{result['connections']:>5} {max(r['seconds'] for r in rows):>7.1f}")
    for error, n in collections.Counter(r["error"] for r in failed).items():
        print(f"      {n}x {error}")
    if "--json" in sys.argv:
        print("      " + json.dumps(rows))


def head(title):
    print(f"\n{title}\n{'':<46} {'calls':>5} {'failed':>6} {'..but':>8} {'quiet':>6} {'whole':>8} {'cut':>5} "
          f"{'conns':>5} {'slowest':>7}\n{'':<46} {'':>5} {'':>6} {'arrived':>8} {'double':>6} {'requests':>8} {'off':>5} "
          f"{'':>5} {'call, s':>7}")


def sdks(tls=None):
    for retries in (True, False):
        head(f"One client, 6 asyncio.run calls, {'TLS' if tls else 'HTTP'}, retries {'as shipped' if retries else 'off'}")
        for lib in LIBS:
            test(lib, lib=lib, retries=retries, tls=tls)


def tls():
    if not shutil.which("openssl"):
        return print("\ntls skipped, there is no openssl command")
    with tempfile.TemporaryDirectory() as folder:
        sdks(make_certificate(folder))


def size():
    head("Prompt size, retries off, 20 calls")
    for lib in ("anthropic", "openai"):
        for kb in (1, 100, 500, 2000, 8000):
            test(f"{lib}, {kb} KB", lib=lib, retries=False, pad=kb * 1000, runs=20)


def gap():
    head("Pause between runs, 4 calls")
    for lib in ("anthropic", "openai"):
        for seconds in (0, 3, 6):
            test(f"{lib}, {seconds} s pause", lib=lib, gap=seconds, runs=4)
        test(f"{lib}, 2 s pause, server hangs up after 1 s", lib=lib, gap=2, runs=4, idle_close=1)


def pool():
    head("First run makes 5 calls at once, then 4 runs of 1 call")
    for lib in ("anthropic", "openai"):
        test(lib, lib=lib, how="burst first", burst=5, runs=4)


def setups():
    head("Where people hit it, retries as shipped, client timeout 3 s")
    for lib in ("anthropic", "openai"):
        for how in ("asyncio.run", "loop per test", "one loop", "thread helper", "threads", "two live loops"):
            test(f"{lib}, {how}", lib=lib, how=how, runs=12 if how == "threads" else 6, kw={"timeout": 3})
    for lib in ("google-genai, aiohttp", "google-genai, httpx2", "litellm, anthropic/", "litellm, openai/",
                "pydantic-ai, its own client"):
        for how in ("threads", "two live loops"):
            test(f"{lib}, {how}", lib=lib, how=how, runs=12 if how == "threads" else 6)


def fixes():
    head("Fixes, retries as shipped")
    for lib in ("anthropic", "openai"):
        for how in ("one loop", "background loop", "client per run"):
            test(f"{lib}, {how}", lib=lib, how=how)
        test(f"{lib}, no keep-alive", lib=lib, kw={"keep": False})
        test(f"{lib}, no keep-alive, threads", lib=lib, how="threads", runs=40, kw={"keep": False})
    test("openai-agents, own client per run", lib="openai-agents, own client per run")
    test("openai-agents, one loop", lib="openai-agents, one provider", how="one loop")


TESTS = {"sdks": sdks, "size": size, "gap": gap, "pool": pool, "setups": setups, "fixes": fixes, "tls": tls}

if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        child(json.loads(sys.argv[2]))
    print("Python", sys.version.split()[0], sys.platform)
    for package in sorted({p for p, _ in LIBS.values()} | {"httpx", "httpcore", "httpx2", "httpcore2", "anyio", "aiohttp"}):
        try:
            print(f"  {package} {importlib.metadata.version(package)}")
        except importlib.metadata.PackageNotFoundError:
            pass
    for name in [a for a in sys.argv[1:] if a in TESTS] or TESTS:
        TESTS[name]()
    print(f"\nwas_sent() agreed with the server for {sum(CHECK)} of {len(CHECK)} failed calls")

# What do LLM SDKs really do when the API fails, hangs, or only sends keep-alives?
# Starts fake servers on 127.0.0.1, points each SDK at them with a dummy key, and prints
# the timeout each SDK uses, the requests it sends, and the seconds until it gives up.
# No real API calls. Needs Python 3.10+. Takes about 45 seconds.
#
# Run (SDKs you don't have are skipped, the numbers are the versions I tested):
#   uv run --with openai==3.76.1 --with anthropic==2.25.0 --with google-genai==3.12.0 \
#     --with instructor==1.18.0 --with langchain-anthropic==1.9.3 --with langchain-openai==1.8.11 \
#     --with litellm==1.115.0 --with openai-agents==0.30.0 --with pydantic-ai-slim==2.84.0 \
#     --python 3.12 llm-sdk-timeouts.py
import asyncio, json, logging, os, threading, time, warnings
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version

for k in list(os.environ):  # no real keys, URLs or proxies get near this test
    if k.upper().endswith(("API_KEY", "BASE_URL", "API_BASE", "AUTH_TOKEN", "_PROXY")):
        del os.environ[k]
os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false", OPENAI_AGENTS_DISABLE_TRACING="1",
                  PYDANTIC_AI_NO_BANNER="1")
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)

LIMIT = 2      # the timeout we ask for in the hang and ping tests
PINGS = 8      # keep-alives, one per second, before the answer finishes
ASK = [{"role": "user", "content": "hi"}]
CHAT = {"id": "x", "object": "chat.completion", "created": 1, "model": "gpt-4.1",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
        "candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}


class Fake(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, mode, retry_after=None):
        self.mode, self.retry_after, self.seen, self.limits, self.stop = mode, retry_after, [], [], threading.Event()
        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server_port}"
        SERVERS[self.server_port] = self


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        s = self.server
        self.rfile.read(int(self.headers.get("content-length", 0)))
        s.seen.append({k.lower(): v for k, v in self.headers.items()})
        try:
            if s.mode == "hang":                       # accept the request, never answer
                s.stop.wait(60)
            elif s.mode in ("500", "429"):
                body = b'{"error": {"message": "fake", "type": "fake", "code": "fake", "status": "FAKE"}}'
                self.send_response(int(s.mode))
                if s.retry_after:
                    self.send_header("retry-after", str(s.retry_after))
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                stream = s.mode in ("ping", "silent")
                self.send_response(200)
                self.send_header("content-type", "text/event-stream" if stream else "application/json")
                self.end_headers()
                claude = "messages" in self.path
                ping = b" " if not stream else b'event: ping\ndata: {"type": "ping"}\n\n' if claude else b": keep-alive\n\n"
                self.wfile.write(ping)
                if s.mode == "silent":                 # one ping, then nothing
                    s.stop.wait(60)
                for _ in range(0 if s.mode == "ok" else PINGS):
                    time.sleep(1)
                    self.wfile.write(ping)
                end = b'event: message_stop\ndata: {"type": "message_stop"}\n\n' if claude else b"data: [DONE]\n\n"
                self.wfile.write(end if stream else json.dumps(CHAT).encode())
        except OSError:
            pass                                       # the SDK hung up on us

    def log_message(self, *a):
        pass


SERVERS = {}


def watch(module):
    """Record the timeout that reaches the HTTP library. This is the number that counts."""
    real = module.Client.send, module.AsyncClient.send

    def note(req):
        if req.url.port in SERVERS:
            SERVERS[req.url.port].limits.append(req.extensions.get("timeout"))

    def send(self, req, **kw):
        note(req)
        return real[0](self, req, **kw)

    async def asend(self, req, **kw):
        note(req)
        return await real[1](self, req, **kw)

    module.Client.send, module.AsyncClient.send = send, asend


for name in ("httpx", "httpx2"):
    try:
        watch(__import__(name))
    except ImportError:
        pass


def opt(name, value):
    return {} if value is None else {name: value}


def use_openai(url, t=None, stream=False, **kw):
    import openai
    r = openai.OpenAI(api_key="x", base_url=url + "/v1", **opt("timeout", t)).chat.completions.create(
        model="gpt-4.1", messages=ASK, stream=stream, **kw)
    return list(r) if stream else r


def use_anthropic(url, t=None, stream=False, **kw):
    import anthropic
    r = anthropic.Anthropic(api_key="x", base_url=url, **opt("timeout", t)).messages.create(
        model="claude-x", max_tokens=5, messages=ASK, stream=stream, **kw)
    return list(r) if stream else r


def gemini(url, t, retry=False):
    from google import genai
    from google.genai import types
    return genai.Client(api_key="x", http_options=types.HttpOptions(
        base_url=url, **opt("timeout", t and t * 1000),  # milliseconds here
        **({"retry_options": types.HttpRetryOptions()} if retry else {})))


def use_gemini(url, t=None, retry=False):
    client = gemini(url, t, retry)                     # keep a reference, a temporary client closes itself
    client.models.generate_content(model="gemini-x", contents="hi")


def use_gemini_async(url, t=None):
    client = gemini(url, t)
    asyncio.run(client.aio.models.generate_content(model="gemini-x", contents="hi"))


def use_gemini_retry(url, t=None):
    use_gemini(url, t, retry=True)


def use_interactions(url, t=None):
    client = gemini(url, t)
    client.interactions.create(model="gemini-x", input="hi")


def use_instructor(url, t=None):
    import instructor, openai
    from pydantic import BaseModel

    class M(BaseModel):
        a: int
    instructor.from_openai(openai.OpenAI(api_key="x", base_url=url + "/v1", **opt("timeout", t))).chat.completions.create(
        model="gpt-4.1", messages=ASK, response_model=M)


def use_lc_anthropic(url, t=None):
    from langchain_anthropic import ChatAnthropic
    ChatAnthropic(model="claude-x", api_key="x", base_url=url, max_tokens=5, **opt("timeout", t)).invoke("hi")


def lc_openai(url, t):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="gpt-4.1", api_key="x", base_url=url + "/v1", **opt("timeout", t))


def use_lc_openai(url, t=None):
    lc_openai(url, t).invoke("hi")


def use_lc_with_retry(url, t=None):
    lc_openai(url, t).with_retry().invoke("hi")


def use_lc_openai_astream(url, t):
    from langchain_openai import ChatOpenAI

    async def go():
        llm = ChatOpenAI(model="gpt-4.1", api_key="x", base_url=url + "/v1", stream_chunk_timeout=t)
        return [c async for c in llm.astream("hi")]
    asyncio.run(go())


def use_openai_deadline(url, t):
    import openai

    async def go():
        client = openai.AsyncOpenAI(api_key="x", base_url=url + "/v1")
        return [c async for c in await client.chat.completions.create(model="gpt-4.1", messages=ASK, stream=True)]

    async def bounded():
        return await asyncio.wait_for(go(), t)         # the clock covers retries and the whole stream
    asyncio.run(bounded())


def use_litellm(url, t=None, **kw):
    import litellm
    litellm.suppress_debug_info = True
    litellm.completion(model="openai/gpt-4.1", api_key="x", api_base=url + "/v1", messages=ASK, **opt("timeout", t), **kw)


def use_litellm_3(url, t=None):
    use_litellm(url, t, num_retries=3)


def use_agents(url, t=None):
    import agents, openai
    client = openai.AsyncOpenAI(api_key="x", base_url=url + "/v1", **opt("timeout", t))
    agent = agents.Agent(name="a", model=agents.OpenAIChatCompletionsModel(model="gpt-4.1", openai_client=client))
    asyncio.run(agents.Runner.run(agent, "hi"))


def use_pydantic_ai(url, t=None):
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("gpt-4.1", provider=OpenAIProvider(api_key="x", base_url=url + "/v1"))
    asyncio.run(Agent(model).run("hi", **({"model_settings": {"timeout": t}} if t else {})))


SDKS = [("anthropic", "anthropic", use_anthropic),
        ("google-genai", "google-genai", use_gemini),
        ("google-genai + retry_options", "google-genai", use_gemini_retry),
        ("google-genai interactions", "google-genai", use_interactions),
        ("instructor (openai)", "instructor", use_instructor),
        ("langchain-anthropic", "langchain-anthropic", use_lc_anthropic),
        ("langchain-openai", "langchain-openai", use_lc_openai),
        ("langchain-openai .with_retry()", "langchain-openai", use_lc_with_retry),
        ("litellm", "litellm", use_litellm),
        ("litellm num_retries=3", "litellm", use_litellm_3),
        ("openai", "openai", use_openai),
        ("openai-agents", "openai-agents", use_agents),
        ("pydantic-ai (openai)", "pydantic-ai-slim", use_pydantic_ai)]


def run(call, mode, *args, retry_after=None, **kw):
    fake, start = Fake(mode, retry_after), time.monotonic()
    try:
        call(fake.url, *args, **kw)
        end = "finished, no error"
    except BaseException as e:
        end = type(e).__name__
    took = time.monotonic() - start
    fake.stop.set()
    return fake, took, end


def show(limits):
    if not limits or limits[0] is None:
        return "?"
    c, r = limits[0].get("connect"), limits[0].get("read")
    return " / ".join("none" if x is None else f"{x:g}s" for x in (c, r))


def have(package):
    try:
        return version(package)
    except PackageNotFoundError:
        return None


if __name__ == "__main__":
    rows = [(label, have(pkg), call) for label, pkg, call in SDKS if have(pkg)]
    for _, _, call in rows:                            # warm the imports so they don't count as waiting
        run(call, "ok")
    with ThreadPoolExecutor(32) as pool:
        fails = [pool.submit(run, call, "500") for _, _, call in rows]
        hangs = [pool.submit(run, call, "hang", LIMIT) for _, _, call in rows]
        print(f"{'':32}{'version':10}{'connect / read':17}{'500: requests':15}{f'hang, timeout={LIMIT}: requests, seconds'}")
        for (label, v, _), a, b in zip(rows, fails, hangs):
            a, b = a.result(), b.result()
            print(f"{label:32}{v:10}{show(a[0].limits):17}{len(a[0].seen):<15}{len(b[0].seen)}, {b[1]:.1f}s  {b[2]}")

    direct = [(n, c) for n, c in (("anthropic", use_anthropic), ("openai", use_openai)) if have(n)]
    streams = [("a ping every second", "ping"), ("one ping, then silence", "silent")]
    with ThreadPoolExecutor(16) as pool:
        jobs = [(n, "stream: " + text, pool.submit(run, c, mode, LIMIT, stream=True)) for n, c in direct for text, mode in streams]
        extra = [("openai", "openai", "no stream: a space every second", "drip", use_openai),
                 ("google-genai", "google-genai", "no stream: a space every second", "drip", use_gemini),
                 ("google-genai", "google-genai async", "no stream: a space every second", "drip", use_gemini_async),
                 ("langchain-openai", "langchain async", "stream_chunk_timeout: a ping every second", "ping", use_lc_openai_astream),
                 ("openai", "openai async", "asyncio.wait_for: a ping every second", "ping", use_openai_deadline)]
        jobs += [(name, text, pool.submit(run, c, mode, LIMIT)) for pkg, name, text, mode, c in extra if have(pkg)]
        print(f"\ntimeout={LIMIT}, but the server keeps sending something for {PINGS}s")
        for n, t, j in jobs:
            _, took, end = j.result()
            print(f"  {n:20}{t:43}{took:.1f}s  {end}")

    print("\n429 with Retry-After: 3600 (sleeps are recorded, not slept)")
    real, naps = time.sleep, []
    for n, c in direct + ([("interactions", use_interactions)] if have("google-genai") else []):
        naps.clear()
        time.sleep = lambda s: naps.append(round(s))
        f, _, end = run(c, "429", retry_after=3600)
        time.sleep = real
        print(f"  {n:14}{len(f.seen)} request(s), sleeps asked for: {naps or 'none'}  {end}")

    keyed = sum("idempot" in k for f in fails for h in f.result()[0].seen for k in h)
    print(f"\nidempotency headers in all {sum(len(f.result()[0].seen) for f in fails)} requests of the 500 column: {keyed}")
    print("\nheaders on each attempt of one failing call")
    for n, c in direct:
        f, _, _ = run(c, "500")
        for h in f.seen:
            key = {k: v for k, v in h.items() if "idempot" in k}
            print(f"  {n:12}x-stainless-retry-count={h.get('x-stainless-retry-count')}  idempotency header: {key or 'none'}")

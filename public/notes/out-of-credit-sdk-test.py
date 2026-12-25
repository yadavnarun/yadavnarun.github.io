# What do LLM SDKs do when the account behind them is out of money?
# A fake server on 127.0.0.1 answers with each vendor's out-of-credit reply. Prints how many requests one
# call makes, the seconds until it gives up, the exception your code sees, and what money_error.py says.
# Made-up requests, dummy keys, no real API calls. Python 3.10+. Takes about two minutes.
#
# Put money_error.py in the same folder, then (SDKs you don't have are skipped):
#   uv run --with openai==3.76.1 --with anthropic==2.25.0 --with google-genai==3.12.0 \
#     --with instructor==1.18.0 --with langchain-anthropic==1.9.3 --with langchain-openai==1.8.11 \
#     --with litellm==1.115.0 --with openai-agents==0.30.0 --with pydantic-ai-slim==2.84.0 \
#     --python 3.12 out-of-credit-sdk-test.py
import json, logging, os, sys, threading, time, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version

for k in list(os.environ):  # no real keys, URLs or proxies get near this test
    if k.upper().endswith(("API_KEY", "BASE_URL", "API_BASE", "AUTH_TOKEN", "_PROXY")):
        del os.environ[k]
os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false",
                  OPENAI_AGENTS_DISABLE_TRACING="1", PYDANTIC_AI_NO_BANNER="1")
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from money_error import sort_error

ASK = [{"role": "user", "content": "hi"}]


def openai_body(code, type_, message):
    return {"error": {"message": message, "type": type_, "param": None, "code": code}}


def claude_body(type_, message, **more):
    return {"type": "error", "error": {"type": type_, "message": message, **more}, "request_id": "req_fake"}


LOW = "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."
QUOTA = "You exceeded your current quota, please check your plan and billing details."
# name: (status, body, extra headers)
OPENAI = {
    "no money, old code": (429, openai_body("insufficient_quota", "insufficient_quota", QUOTA), {}),
    "no money, new code": (429, openai_body("credit_balance_exhausted", "insufficient_quota", "Fake: no credits left."), {}),
    "same, x-should-retry: false": (429, openai_body("credit_balance_exhausted", "insufficient_quota", "Fake: no credits left."),
                                    {"x-should-retry": "false"}),
    "402": (402, openai_body(None, "payment_required", "Fake: pay first."), {}),
    "really busy": (429, openai_body("rate_limit_exceeded", "rate_limit_error", "Fake: slow down."), {}),
}
CLAUDE = {
    "no money, reported 400": (400, claude_body("invalid_request_error", LOW), {}),
    "no money, documented 402": (402, claude_body("billing_error", "Fake: billing problem."), {}),
    "monthly cap 429": (429, claude_body("rate_limit_error", "You have reached your API usage limits: fake.",
                                         details={"error_code": "enforced_spend_limit_reached"}), {}),
    "broken request 400": (400, claude_body("invalid_request_error", "max_tokens: Field required"), {}),
    "really busy": (429, claude_body("rate_limit_error", "Fake: slow down."), {}),
}
GEMINI = {
    "no money, documented 402": (402, {"error": {"code": "payment_required", "message": "Fake: Prepay balance is empty."}}, {}),
    "no money, reported 429": (429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                                               "message": "Your prepayment credits are depleted."}}, {}),
    "really busy": (429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": QUOTA}}, {}),
}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        self.server.hits += 1
        status, body, headers = self.server.reply
        data = json.dumps(body).encode()
        self.send_response(status)
        for k, v in {"content-type": "application/json", "content-length": str(len(data)), **headers}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"


def use_openai():
    import openai
    openai.OpenAI(api_key="x", base_url=URL + "/v1").chat.completions.create(model="gpt-4.1", messages=ASK)


def use_agents():
    import agents, openai
    agents.set_tracing_disabled(True)
    model = agents.OpenAIChatCompletionsModel(
        model="gpt-4.1", openai_client=openai.AsyncOpenAI(api_key="x", base_url=URL + "/v1"))
    agents.Runner.run_sync(agents.Agent(name="a", model=model), "hi")


def use_instructor():
    import instructor, openai
    from pydantic import BaseModel

    class M(BaseModel):
        a: int
    instructor.from_openai(openai.OpenAI(api_key="x", base_url=URL + "/v1")).chat.completions.create(
        model="gpt-4.1", messages=ASK, response_model=M)


def use_lc_openai():
    from langchain_openai import ChatOpenAI
    ChatOpenAI(model="gpt-4.1", api_key="x", base_url=URL + "/v1").invoke("hi")


def use_lc_retry():
    from langchain_openai import ChatOpenAI
    ChatOpenAI(model="gpt-4.1", api_key="x", base_url=URL + "/v1").with_retry().invoke("hi")


def use_litellm_openai():
    import litellm
    litellm.suppress_debug_info = True
    litellm.completion(model="openai/gpt-4.1", api_key="x", api_base=URL + "/v1", messages=ASK)


def use_pydantic_openai():
    import openai
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    client = openai.AsyncOpenAI(api_key="x", base_url=URL + "/v1")
    Agent(OpenAIChatModel("gpt-4.1", provider=OpenAIProvider(openai_client=client))).run_sync("hi")


def use_anthropic():
    import anthropic
    anthropic.Anthropic(api_key="x", base_url=URL).messages.create(model="claude-x", max_tokens=5, messages=ASK)


def use_lc_anthropic():
    from langchain_anthropic import ChatAnthropic
    ChatAnthropic(model="claude-x", api_key="x", base_url=URL, max_tokens=5).invoke("hi")


def use_litellm_anthropic():
    import litellm
    litellm.suppress_debug_info = True
    litellm.completion(model="anthropic/claude-x", api_key="x", api_base=URL, messages=ASK, max_tokens=5)


def use_pydantic_anthropic():
    import anthropic
    from pydantic_ai import Agent
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider
    client = anthropic.AsyncAnthropic(api_key="x", base_url=URL)
    Agent(AnthropicModel("claude-x", provider=AnthropicProvider(anthropic_client=client))).run_sync("hi")


def gemini(**kw):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key="x", http_options=types.HttpOptions(base_url=URL, **kw))
    client.models.generate_content(model="gemini-x", contents="hi")


def use_gemini_retry():
    from google.genai import types
    gemini(retry_options=types.HttpRetryOptions())


TESTS = [("openai", use_openai, OPENAI), ("openai-agents", use_agents, OPENAI), ("instructor", use_instructor, OPENAI),
         ("langchain-openai", use_lc_openai, OPENAI), ("langchain-openai .with_retry()", use_lc_retry, OPENAI),
         ("litellm", use_litellm_openai, OPENAI), ("pydantic-ai-slim", use_pydantic_openai, OPENAI),
         ("anthropic", use_anthropic, CLAUDE), ("langchain-anthropic", use_lc_anthropic, CLAUDE),
         ("litellm", use_litellm_anthropic, CLAUDE), ("pydantic-ai-slim", use_pydantic_anthropic, CLAUDE),
         ("google-genai", gemini, GEMINI), ("google-genai + HttpRetryOptions()", use_gemini_retry, GEMINI)]

wrong = 0
for name, call, replies in TESTS:
    try:
        v = version(name.split()[0])
    except PackageNotFoundError:
        print(f"\n{name}: not installed, skipped")
        continue
    vendor = {id(OPENAI): "OpenAI", id(CLAUDE): "Anthropic", id(GEMINI): "Gemini"}[id(replies)]
    print(f"\n{name} {v}, {vendor} replies")
    server.hits, server.reply = 0, (400, {"error": {"message": "warm up"}}, {})
    try:
        call()                                         # loads the library, so the times below are only waiting
    except Exception:
        pass
    for case, reply in replies.items():
        server.hits, server.reply = 0, reply
        t = time.monotonic()
        try:
            call()
            seen, verdict = "no error", "none"
        except Exception as e:
            seen, verdict = type(e).__name__, sort_error(e)
        want = "too_busy" if case == "really busy" else "other" if case.startswith("broken") else "no_money"
        wrong += verdict != want
        print(f"  {case:28} requests {server.hits}  {time.monotonic() - t:5.1f} s  {seen:26} {verdict}"
              + ("" if verdict == want else f"   WRONG, wanted {want}"), flush=True)
print(f"\nmoney_error.py got {wrong} wrong")
sys.exit(bool(wrong))

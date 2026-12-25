#!/usr/bin/env python3
"""What does each LLM library call "input tokens" when part of the prompt was cached?

    python cached-token-usage-table.py              three tables: one request, one tool run, streams that lose the count
    python cached-token-usage-table.py --json       the same rows as JSON

A fake server on 127.0.0.1 answers every API with the same made-up prompt: 1,000 new tokens,
8,000 read from cache, 500 written to cache, so 9,500 in total. The script sends that answer
through every library you have installed and prints the fields you'd read. What you haven't
installed is skipped. No API key needed, and connections to other machines are refused.

Python 3.10+. Any of: anthropic, openai, google-genai, langchain, langchain-anthropic,
langchain-openai, litellm, openai-agents, pydantic-ai, instructor, livekit-agents.
"""
import asyncio
import importlib.metadata
import importlib.util
import json
import logging
import os
import socket
import sys
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                  OPENAI_AGENTS_DISABLE_TRACING="1", PYDANTIC_AI_NO_BANNER="1",
                  ANTHROPIC_API_KEY="dummy", OPENAI_API_KEY="dummy",
                  GEMINI_API_KEY="dummy", NO_PROXY="*")
for name in ("GOOGLE_API_KEY", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(name, None)
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)

# ---------------------------------------------------------------- nothing leaves this machine
LOCAL = ("127.0.0.1", "localhost", "::1")


def only_local(real):
    def connect(self, address):
        if isinstance(address, tuple) and address[0] not in LOCAL:
            raise OSError(f"blocked: {address[0]}")
        return real(self, address)
    return connect


def local_lookup(host, *rest, _real=socket.getaddrinfo, **options):
    if host not in LOCAL + (None, b"127.0.0.1", b"localhost"):
        raise socket.gaierror(f"blocked: {host}")
    return _real(host, *rest, **options)


socket.socket.connect = only_local(socket.socket.connect)
socket.socket.connect_ex = only_local(socket.socket.connect_ex)
socket.getaddrinfo = local_lookup

# ---------------------------------------------------------------- the made-up answers
FIRST = dict(new=1000, read=8000, write=500, out=200)      # 9,500 tokens in
SECOND = dict(new=300, read=8500, write=1200, out=50)      # 10,000 tokens in, after the tool result
ASK_USAGE = True                                           # False: leave every "include usage" option alone
SHORT_DELTA = False                                        # True: Anthropic's message_delta has output_tokens only
CLAUDE, GPT, GEMINI = "claude-opus-5-6", "gpt-5.6", "gemini-3.6-flash"


def usage_anthropic(u):
    return {"input_tokens": u["new"], "cache_read_input_tokens": u["read"],
            "cache_creation_input_tokens": u["write"], "output_tokens": u["out"],
            "cache_creation": {"ephemeral_5m_input_tokens": u["write"], "ephemeral_1h_input_tokens": 0}}


def usage_chat(u):
    total = u["new"] + u["read"] + u["write"]
    return {"prompt_tokens": total, "completion_tokens": u["out"], "total_tokens": total + u["out"],
            "prompt_tokens_details": {"cached_tokens": u["read"], "cache_write_tokens": u["write"]},
            "completion_tokens_details": {"reasoning_tokens": 0}}


def usage_responses(u):
    total = u["new"] + u["read"] + u["write"]
    return {"input_tokens": total, "output_tokens": u["out"], "total_tokens": total + u["out"],
            "input_tokens_details": {"cached_tokens": u["read"], "cache_write_tokens": u["write"]},
            "output_tokens_details": {"reasoning_tokens": 0}}


def usage_gemini(u):                                       # Gemini has no field for cache writes
    total = u["new"] + u["read"] + u["write"]
    return {"promptTokenCount": total, "cachedContentTokenCount": u["read"],
            "candidatesTokenCount": u["out"], "totalTokenCount": total + u["out"]}


class Fake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("content-length", 0))).decode()
        body = json.loads(text)
        # Tools in the request: ask for the tool first, answer once its result is in the history.
        done = any(mark in text for mark in ('"tool_result"', '"function_call_output"', '"functionResponse"',
                                             '"role":"tool"', '"role": "tool"'))
        choice = body.get("tool_choice")
        forced = isinstance(choice, dict) and choice.get("type") in ("tool", "function")
        tool = bool(body.get("tools")) and (forced or not done)
        u = SECOND if done else FIRST
        if "messages" in self.path:
            self.answer_anthropic(body, u, tool)
        elif "chat/completions" in self.path:
            self.answer_chat(body, u, tool)
        elif "responses" in self.path:
            self.answer_responses(body, u, tool)
        else:
            self.answer_gemini(u, tool)

    def send(self, data, kind="application/json"):
        data = data.encode()
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def events(self, events, named=True, end=""):
        self.send("".join((f"event: {e['type']}\n" if named else "") + f"data: {json.dumps(e)}\n\n" for e in events)
                  + end, "text/event-stream")

    def answer_anthropic(self, body, u, tool):
        block = {"type": "tool_use", "id": "t1", "name": "get_order", "input": {}} if tool else {"type": "text", "text": "ok"}
        stop = "tool_use" if tool else "end_turn"
        message = {"id": "m1", "type": "message", "role": "assistant", "model": CLAUDE, "content": [block],
                   "stop_reason": stop, "stop_sequence": None, "usage": usage_anthropic(u)}
        if not body.get("stream"):
            return self.send(json.dumps(message))
        start = {**message, "content": [], "stop_reason": None, "usage": {**usage_anthropic(u), "output_tokens": 1}}
        final = {k: v for k, v in usage_anthropic(u).items() if k != "cache_creation"}
        delta = ({"type": "input_json_delta", "partial_json": "{}"} if tool else {"type": "text_delta", "text": "ok"})
        self.events([
            {"type": "message_start", "message": start},
            {"type": "content_block_start", "index": 0, "content_block": block if tool else {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
             "usage": {"output_tokens": u["out"]} if SHORT_DELTA else final},
            {"type": "message_stop"}])

    def answer_chat(self, body, u, tool):
        base = {"id": "c1", "created": 1, "model": body.get("model", GPT)}
        message = {"role": "assistant", "content": None if tool else "ok"}
        if tool:
            message["tool_calls"] = [{"index": 0, "id": "t1", "type": "function",
                                      "function": {"name": "get_order", "arguments": "{}"}}]
        stop = "tool_calls" if tool else "stop"
        if not body.get("stream"):
            return self.send(json.dumps({**base, "object": "chat.completion", "usage": usage_chat(u),
                                         "choices": [{"index": 0, "message": message, "finish_reason": stop}]}))
        base["object"] = "chat.completion.chunk"
        chunks = [{**base, "choices": [{"index": 0, "delta": message, "finish_reason": None}]},
                  {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": stop}]}]
        if (body.get("stream_options") or {}).get("include_usage"):          # like the real API: only on request
            chunks.append({**base, "choices": [], "usage": usage_chat(u)})
        self.events(chunks, named=False, end="data: [DONE]\n\n")

    def answer_responses(self, body, u, tool):
        item = ({"type": "function_call", "id": "f1", "call_id": "t1", "name": "get_order", "arguments": "{}",
                 "status": "completed"} if tool else
                {"type": "message", "id": "o1", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": "ok", "annotations": []}]})
        done = {"id": "r1", "object": "response", "created_at": 1, "status": "completed", "model": GPT, "output": [item],
                "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "usage": usage_responses(u)}
        if not body.get("stream"):
            return self.send(json.dumps(done))
        events = [{"type": "response.created", "response": {**done, "status": "in_progress", "output": [], "usage": None}},
                  {"type": "response.output_item.added", "output_index": 0, "item": item if tool else {**item, "content": []}}]
        if not tool:
            place = {"item_id": "o1", "output_index": 0, "content_index": 0}
            events += [{"type": "response.content_part.added", **place, "part": {**item["content"][0], "text": ""}},
                       {"type": "response.output_text.delta", **place, "delta": "ok", "logprobs": []},
                       {"type": "response.output_text.done", **place, "text": "ok", "logprobs": []},
                       {"type": "response.content_part.done", **place, "part": item["content"][0]}]
        events += [{"type": "response.output_item.done", "output_index": 0, "item": item},
                  {"type": "response.completed", "response": done}]
        self.events([{**e, "sequence_number": n} for n, e in enumerate(events)])

    def answer_gemini(self, u, tool):
        part = {"functionCall": {"name": "get_order", "args": {}}} if tool else {"text": "ok"}

        def chunk(usage, **extra):
            return {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, **extra}],
                    "usageMetadata": usage, "modelVersion": GEMINI, "responseId": "g1"}
        last = chunk(usage_gemini(u), finishReason="STOP")
        if "stream" not in self.path:
            return self.send(json.dumps(last))
        if tool:
            return self.events([last], named=False)
        self.events([chunk(usage_gemini({**u, "out": u["out"] // 2})), last], named=False)     # running total


server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"

# ---------------------------------------------------------------- the libraries
ROWS, TESTS, SKIP = [], [], object()
ASK = [{"role": "user", "content": "hi"}]


def test(part, library, api, *needs):
    def add(function):
        TESTS.append((part, library, api, needs, function))
        return function
    return add


def pick(usage, *paths):
    """Read "a.b" from objects or dicts. None if it isn't there."""
    values = []
    for path in paths:
        value = usage
        for key in (path.split(".") if path else ["-"]):
            value = value.get(key) if isinstance(value, dict) else getattr(value, key, None)
        values.append(value)
    return values


RAW_A = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
RAW_C = ("prompt_tokens", "prompt_tokens_details.cached_tokens", "prompt_tokens_details.cache_write_tokens")
RAW_R = ("input_tokens", "input_tokens_details.cached_tokens", "input_tokens_details.cache_write_tokens")
RAW_G = ("prompt_token_count", "cached_content_token_count", "")
LANGCHAIN = ("input_tokens", "input_token_details.cache_read", "input_token_details.cache_creation")
LITELLM = ("prompt_tokens", "prompt_tokens_details.cached_tokens", "prompt_tokens_details.cache_creation_tokens")
PYDANTIC = ("input_tokens", "cache_read_tokens", "cache_write_tokens")
LIVEKIT = ("prompt_tokens", "prompt_cached_tokens", "cache_creation_tokens")


def get_order() -> str:
    """Look up the order."""
    return "shipped"


# --- Anthropic, OpenAI and Google SDKs
@test("one", "anthropic", "Anthropic", "anthropic")
def _(stream):
    import anthropic
    client = anthropic.Anthropic(base_url=URL)
    if not stream:
        return client.messages.create(model=CLAUDE, max_tokens=9, messages=ASK).usage, RAW_A
    with client.messages.stream(model=CLAUDE, max_tokens=9, messages=ASK) as events:
        return events.get_final_message().usage, RAW_A


@test("one", "openai", "OpenAI Chat", "openai")
def _(stream):
    import openai
    client = openai.OpenAI(base_url=URL + "/v1")
    if not stream:
        return client.chat.completions.create(model=GPT, messages=ASK).usage, RAW_C
    ask = {"stream_options": {"include_usage": True}} if ASK_USAGE else {}
    chunks = list(client.chat.completions.create(model=GPT, messages=ASK, stream=True, **ask))
    return chunks[-1].usage, RAW_C


@test("one", "openai", "OpenAI Responses", "openai")
def _(stream):
    import openai
    client = openai.OpenAI(base_url=URL + "/v1")
    if not stream:
        return client.responses.create(model=GPT, input="hi").usage, RAW_R
    return list(client.responses.create(model=GPT, input="hi", stream=True))[-1].response.usage, RAW_R


def google():
    from google import genai
    return genai.Client(api_key="dummy", http_options={"base_url": URL})


@test("one", "google-genai", "Gemini", "google.genai")
def _(stream):
    client = google()
    if not stream:
        return client.models.generate_content(model=GEMINI, contents="hi").usage_metadata, RAW_G
    return list(client.models.generate_content_stream(model=GEMINI, contents="hi"))[-1].usage_metadata, RAW_G


# --- LangChain
def langchain_model(api):
    if api == "Anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=CLAUDE, base_url=URL, api_key="dummy")
    from langchain_openai import ChatOpenAI
    ask = {"stream_usage": True} if ASK_USAGE else {}
    return ChatOpenAI(model=GPT, base_url=URL + "/v1", api_key="dummy", use_responses_api=api == "OpenAI Responses", **ask)


def langchain_one(api):
    def run(stream):
        model = langchain_model(api)
        if not stream:
            return model.invoke("hi").usage_metadata, LANGCHAIN
        total = None
        for chunk in model.stream("hi"):
            total = chunk if total is None else total + chunk
        return total.usage_metadata, LANGCHAIN
    return run


test("one", "langchain-anthropic", "Anthropic", "langchain_anthropic")(langchain_one("Anthropic"))
test("one", "langchain-openai", "OpenAI Chat", "langchain_openai")(langchain_one("OpenAI Chat"))
test("one", "langchain-openai", "OpenAI Responses", "langchain_openai")(langchain_one("OpenAI Responses"))


# --- LiteLLM
def litellm_one(model, base):
    def run(stream):
        import litellm
        options = dict(model=model, api_base=base, api_key="dummy", messages=ASK)
        if not stream:
            return litellm.completion(**options).usage, LITELLM
        ask = {"stream_options": {"include_usage": True}} if ASK_USAGE else {}
        chunks = list(litellm.completion(**options, stream=True, **ask))
        found = [c.usage for c in chunks if getattr(c, "usage", None)]
        return found[-1] if found else litellm.stream_chunk_builder(chunks, messages=ASK).usage, LITELLM
    return run


test("one", "litellm", "Anthropic", "litellm")(litellm_one("anthropic/" + CLAUDE, URL))
test("one", "litellm", "OpenAI Chat", "litellm")(litellm_one("openai/" + GPT, URL + "/v1"))
test("one", "litellm", "Gemini", "litellm")(litellm_one("gemini/" + GEMINI, URL + "/v1beta/models/" + GEMINI))


@test("one", "litellm .anthropic.messages", "Anthropic", "litellm")
def _(stream):
    import litellm

    async def go():
        answer = await litellm.anthropic.messages.acreate(
            model="anthropic/" + CLAUDE, api_base=URL, api_key="dummy", messages=ASK, max_tokens=9, stream=stream)
        if not stream:
            return answer["usage"]
        text = b"".join([c async for c in answer]).decode()
        return next(json.loads(line[6:])["usage"] for line in text.splitlines() if line.startswith('data: {"type": "message_delta"'))
    return asyncio.run(go()), RAW_A


# --- Pydantic AI
def pydantic_model(api):
    if api == "Anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel
        from pydantic_ai.providers.anthropic import AnthropicProvider
        return AnthropicModel(CLAUDE, provider=AnthropicProvider(api_key="dummy", base_url=URL))
    if api == "Gemini":
        from pydantic_ai.models.google import GoogleModel
        from pydantic_ai.providers.google import GoogleProvider
        return GoogleModel(GEMINI, provider=GoogleProvider(api_key="dummy", base_url=URL))
    from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
    from pydantic_ai.providers.openai import OpenAIProvider
    kind = OpenAIChatModel if api == "OpenAI Chat" else OpenAIResponsesModel
    return kind(GPT, provider=OpenAIProvider(api_key="dummy", base_url=URL + "/v1"))


def usage_of(result):                                      # a method in older versions, a property in newer ones
    return result.usage() if callable(result.usage) else result.usage


def pydantic_one(api):
    def run(stream):
        from pydantic_ai import Agent
        agent = Agent(pydantic_model(api))

        async def go():
            if not stream:
                return usage_of(await agent.run("hi"))
            async with agent.run_stream("hi") as result:
                await result.get_output()
                return usage_of(result)
        return asyncio.run(go()), PYDANTIC
    return run


for api_name, package in (("Anthropic", "anthropic"), ("OpenAI Chat", "openai"), ("OpenAI Responses", "openai"),
                          ("Gemini", "google.genai")):
    test("one", "pydantic-ai", api_name, "pydantic_ai", package)(pydantic_one(api_name))


# --- OpenAI Agents SDK
def agents_model(api):
    if api in ("Anthropic", "Gemini"):
        from agents.extensions.models.litellm_model import LitellmModel
        if api == "Anthropic":
            return LitellmModel("anthropic/" + CLAUDE, base_url=URL, api_key="dummy")
        return LitellmModel("gemini/" + GEMINI, base_url=URL + "/v1beta/models/" + GEMINI, api_key="dummy")
    import openai
    from agents import OpenAIChatCompletionsModel, OpenAIResponsesModel
    kind = OpenAIChatCompletionsModel if api == "OpenAI Chat" else OpenAIResponsesModel
    return kind(GPT, openai.AsyncOpenAI(base_url=URL + "/v1"))


def agents_run(api, stream, tools=()):
    from agents import Agent, ModelSettings, Runner, function_tool

    async def go():
        agent = Agent("a", model=agents_model(api), tools=[function_tool(t) for t in tools],
                      model_settings=ModelSettings(include_usage=True if ASK_USAGE else None))
        if not stream:
            return await Runner.run(agent, "hi")
        result = Runner.run_streamed(agent, "hi")
        async for _ in result.stream_events():
            pass
        return result
    return asyncio.run(go())


def agents_one(api):
    return lambda stream: (agents_run(api, stream).context_wrapper.usage, RAW_R)


test("one", "openai-agents", "OpenAI Chat", "agents")(agents_one("OpenAI Chat"))
test("one", "openai-agents", "OpenAI Responses", "agents")(agents_one("OpenAI Responses"))
test("one", "openai-agents + litellm", "Anthropic", "agents", "litellm")(agents_one("Anthropic"))
test("one", "openai-agents + litellm", "Gemini", "agents", "litellm")(agents_one("Gemini"))


# --- LiveKit Agents (always streams)
def livekit_model(api):
    from livekit.agents import inference
    keys = dict(base_url=URL + "/v1", api_key="dummy", api_secret="dummy-secret-that-is-long-enough")
    return inference.LLM("openai/" + GPT, **keys) if api == "OpenAI Chat" else inference.responses.LLM("openai/" + GPT, **keys)


def livekit_one(api):
    def run(stream):
        if not stream:
            return SKIP, LIVEKIT
        from livekit.agents.llm import ChatContext

        async def go():
            context = ChatContext.empty()
            context.add_message(role="user", content="hi")
            model = livekit_model(api)
            async with model.chat(chat_ctx=context) as events:
                found = [c.usage async for c in events if c.usage]
            await model.aclose()
            return found[-1]
        return asyncio.run(go()), LIVEKIT
    return run


test("one", "livekit-agents", "OpenAI Chat", "livekit.agents")(livekit_one("OpenAI Chat"))
test("one", "livekit-agents", "OpenAI Responses", "livekit.agents")(livekit_one("OpenAI Responses"))


# ---------------------------------------------------------------- a tool call: two requests in one run
@test("run", "anthropic", "tool_runner: last message", "anthropic")
def _(stream):
    import anthropic
    runner = anthropic.Anthropic(base_url=URL).beta.messages.tool_runner(
        model=CLAUDE, max_tokens=9, messages=ASK, tools=[anthropic.beta_tool(get_order)])
    return runner.until_done().usage, RAW_A


@test("run", "google-genai", "automatic function calling: response", "google.genai")
def _(stream):
    client = google()
    return client.models.generate_content(model=GEMINI, contents="hi", config={"tools": [get_order]}).usage_metadata, RAW_G


@test("run", "instructor", "one retry: completion.usage", "instructor", "anthropic")
def _(stream):
    import anthropic
    import instructor
    from pydantic import create_model, model_validator
    seen = []

    def fail_once(self):
        seen.append(1)
        if len(seen) == 1:
            raise ValueError("try again")
        return self
    model = create_model("get_order", __validators__={"check": model_validator(mode="after")(fail_once)})
    client = instructor.from_anthropic(anthropic.Anthropic(base_url=URL))
    _, completion = client.messages.create_with_completion(model=CLAUDE, max_tokens=9, messages=ASK, response_model=model,
                                                           max_retries=2)
    return completion.usage, RAW_A


def langchain_agent(callback=None):
    from langchain.agents import create_agent
    agent = create_agent(langchain_model("Anthropic"), [get_order])
    return agent.invoke({"messages": ASK}, config={"callbacks": [callback] if callback else []})


@test("run", "langchain", "create_agent: last message", "langchain", "langchain_anthropic")
def _(stream):
    return langchain_agent()["messages"][-1].usage_metadata, LANGCHAIN


@test("run", "langchain", "UsageMetadataCallbackHandler", "langchain", "langchain_anthropic")
def _(stream):
    from langchain_core.callbacks import UsageMetadataCallbackHandler
    callback = UsageMetadataCallbackHandler()
    langchain_agent(callback)
    return callback.usage_metadata[CLAUDE], LANGCHAIN


@test("run", "openai-agents", "context_wrapper.usage", "agents")
def _(stream):
    return agents_run("OpenAI Responses", False, [get_order]).context_wrapper.usage, RAW_R


@test("run", "openai-agents", "raw_responses[-1].usage", "agents")
def _(stream):
    return agents_run("OpenAI Responses", False, [get_order]).raw_responses[-1].usage, RAW_R


def pydantic_agent():
    from pydantic_ai import Agent
    return Agent(pydantic_model("Anthropic"), tools=[get_order])


@test("run", "pydantic-ai", "result.usage", "pydantic_ai", "anthropic")
def _(stream):
    return usage_of(asyncio.run(pydantic_agent().run("hi"))), PYDANTIC


@test("run", "pydantic-ai", "last ModelResponse.usage", "pydantic_ai", "anthropic")
def _(stream):
    return asyncio.run(pydantic_agent().run("hi")).all_messages()[-1].usage, PYDANTIC


@test("run", "livekit-agents", "session.usage", "livekit.agents")
def _(stream):
    from livekit.agents import Agent, AgentSession, function_tool

    async def go():
        async with AgentSession(llm=livekit_model("OpenAI Chat")) as session:
            await session.start(Agent(instructions="x", tools=[function_tool(get_order)]))
            await session.run(user_input="hi")
            return session.usage.model_usage[0]
    return asyncio.run(go()), ("input_tokens", "input_cached_tokens", "input_cache_creation_tokens")


# ---------------------------------------------------------------- run and print
def missing(needs):
    for name in needs:
        try:
            if importlib.util.find_spec(name) is None:
                return name
        except ModuleNotFoundError:
            return name


def measure_one(part, library, api, stream, function):
    row = dict(part=part, library=library, api=api, stream=stream)
    try:
        usage, fields = function(stream)
        if usage is SKIP:
            return
        row.update(fields=fields, values=pick(usage, *fields))
        details = usage.get("input_token_details") if isinstance(usage, dict) else None
        row["ttl_key"] = bool(details and details.get("ephemeral_5m_input_tokens"))
    except Exception as error:
        row.update(error=f"{type(error).__name__}: {error}"[:200])
    ROWS.append(row)


def measure():
    global ASK_USAGE, SHORT_DELTA
    ready = [t for t in TESTS if not missing(t[3])]
    for part, library, api, _, function in ready:
        for stream in (False, True) if part == "one" else (False,):
            measure_one(part, library, api, stream, function)
    ASK_USAGE = False
    for part, library, api, _, function in ready:
        if part == "one" and (api == "OpenAI Chat" or library == "openai-agents + litellm"):
            measure_one("lost", library, api + ", default options", True, function)
    ASK_USAGE, SHORT_DELTA = True, True
    for part, library, api, _, function in ready:
        if part == "one" and api == "Anthropic" and "messages" not in library:      # that one hands you the raw events
            measure_one("lost", library, "Anthropic, short message_delta", True, function)
    SHORT_DELTA = False


def number(value):
    return "-" if value is None else f"{value:,}" if isinstance(value, int) else str(value)


SUMS = {9500: "everything", 1000: "new tokens only", None: "nothing", 0: "zero"}
COVERS = {8000: "the first request", 8500: "the last request", 16500: "both requests"}


def table(part, place, meaning):
    print(f"{'library':<28}{place:<37}{'input':>8}{'read':>8}{'write':>7}  {meaning}")
    for row in (r for r in ROWS if r["part"] == part):
        label = row["api"] + (", stream" if part == "one" and row["stream"] else "")
        if "error" in row:
            print(f"{row['library']:<28}{label:<37}{row['error']}")
            continue
        total, read, write = row["values"]
        what = COVERS.get(read, "?") if part == "run" else SUMS.get(total, "not from the API")
        if row["ttl_key"]:
            what += " (writes: ephemeral_5m_input_tokens)"
        print(f"{row['library']:<28}{label:<37}{number(total):>8}{number(read):>8}{number(write):>7}  {what}")


def main():
    measure()
    if "--json" in sys.argv:
        return print(json.dumps(ROWS, indent=1))
    names = ("anthropic", "google-genai", "instructor", "langchain", "langchain-anthropic", "langchain-core", "langchain-openai",
             "litellm", "livekit-agents", "openai", "openai-agents", "pydantic-ai", "pydantic-ai-slim")
    found = []
    for name in names:
        try:
            found.append(f"{name} {importlib.metadata.version(name)}")
        except importlib.metadata.PackageNotFoundError:
            pass
    if not ROWS:
        return print("None of the libraries is installed here. See the list at the top of this file.")
    print(", ".join(found), "\n")
    print("ONE REQUEST: 1,000 new + 8,000 read from cache + 500 written to cache = 9,500\n")
    table("one", "api", "the input number is")
    print("\nONE RUN WITH A TOOL CALL: two requests, 9,500 and then 10,000 tokens in\n")
    table("run", "where you read it", "it covers")
    print("\nSTREAMS THAT CAN LOSE THE COUNT: the same 9,500 tokens\n")
    table("lost", "api", "the input number is")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)                                            # some libraries leave threads behind

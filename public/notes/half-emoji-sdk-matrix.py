#!/usr/bin/env python3
"""What does each Python LLM client do with half an emoji? No real API is called.

Starts a fake provider on 127.0.0.1, puts one lone surrogate into one place of a small
tool-calling chat, sends it with every client that is installed, and prints what happened
and the raw bytes that arrived.

    uv run --with openai --with anthropic half-emoji-sdk-matrix.py
    python half-emoji-sdk-matrix.py --bytes        also print the bytes

Clients that aren't installed are skipped. More: google-genai, langchain-openai,
langchain-anthropic, litellm, pydantic-ai, openai-agents, huggingface_hub, boto3,
instructor, livekit-agents, httpx, requests.
From https://narun.in/notes/no-low-surrogate-in-string-surrogates-not-allowed-llm-api (MIT licence)
"""
import asyncio, importlib.metadata as md, json, os, sys, threading, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LITELLM_LOCAL_ANTHROPIC_BETA_HEADERS="True",
                  LANGSMITH_TRACING="false",
                  OPENAI_AGENTS_DISABLE_TRACING="1", HF_HUB_DISABLE_TELEMETRY="1",
                  AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", AWS_EC2_METADATA_DISABLED="true",
                  NO_PROXY="*", PYDANTIC_AI_NO_LOGO="1")
for k in ("OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)
warnings.filterwarnings("ignore")

BODIES = []
OK = {
    "/messages": {"id": "m", "type": "message", "role": "assistant", "model": "m", "stop_reason": "end_turn",
                  "stop_sequence": None, "content": [{"type": "text", "text": "ok"}],
                  "usage": {"input_tokens": 1, "output_tokens": 1}},
    "/chat/completions": {"id": "c", "object": "chat.completion", "created": 1, "model": "m", "choices": [
        {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}},
    "/responses": {"id": "r", "object": "response", "created_at": 1, "model": "m", "status": "completed",
                   "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "output": [
        {"type": "message", "id": "x", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": "ok", "annotations": []}]}],
        "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                  "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}},
    "/embeddings": {"object": "list", "model": "m", "data": [{"object": "embedding", "index": 0, "embedding": [0.1]}],
                    "usage": {"prompt_tokens": 1, "total_tokens": 1}},
    ":generateContent": {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}],
                         "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}},
    "/converse": {"output": {"message": {"role": "assistant", "content": [{"text": "ok"}]}}, "stopReason": "end_turn",
                  "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}},
}


class Fake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        if "chunked" in self.headers.get("transfer-encoding", ""):
            body = b""
            while n := int(self.rfile.readline(), 16):
                body += self.rfile.read(n)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
        BODIES.append(body)
        path = self.path.split("?")[0]
        out, kind = json.dumps(next((v for k, v in OK.items() if path.endswith(k)), {})).encode(), "application/json"
        if b'"stream":true' in body.replace(b" ", b""):       # LiveKit always streams
            out, kind = b'data: {"id":"c","object":"chat.completion.chunk","created":1,"model":"m","choices":[{"index":0,' \
                        b'"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n', "text/event-stream"
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


PLACES = ("user", "system", "tool result", "tool args")
HALVES = {"high": "\ud83d", "low": "\ude00", "whole": "\U0001f600"}     # "whole" is the control


def texts(place, half):
    return {p: ("AA" + half + "ZZ" if p == place else "plain") for p in PLACES}


# ---- the same chat in each API's own shape
def openai_chat(t):
    return [{"role": "system", "content": t["system"]}, {"role": "user", "content": t["user"]},
            {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": "look", "arguments": json.dumps({"q": t["tool args"]}, ensure_ascii=False)}}]},
            {"role": "tool", "tool_call_id": "c1", "content": t["tool result"]}]


def anthropic_msgs(t):
    return [{"role": "user", "content": t["user"]},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "look", "input": {"q": t["tool args"]}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": t["tool result"]}]}]


def responses_items(t):
    return [{"role": "user", "content": t["user"]},
            {"type": "function_call", "call_id": "c1", "name": "look",
             "arguments": json.dumps({"q": t["tool args"]}, ensure_ascii=False)},
            {"type": "function_call_output", "call_id": "c1", "output": t["tool result"]}]


SCHEMA = {"type": "object", "properties": {"q": {"type": "string"}}}


# ---- clients: each builder returns a function that sends one chat
def c_openai_chat(url):
    from openai import OpenAI
    c = OpenAI(api_key="x", base_url=url + "/v1", max_retries=0)
    return lambda t: c.chat.completions.create(model="m", messages=openai_chat(t))


def c_openai_responses(url):
    from openai import OpenAI
    c = OpenAI(api_key="x", base_url=url + "/v1", max_retries=0)
    return lambda t: c.responses.create(model="m", instructions=t["system"], input=responses_items(t))


def c_openai_embeddings(url):
    from openai import OpenAI
    c = OpenAI(api_key="x", base_url=url + "/v1", max_retries=0)
    return lambda t: c.embeddings.create(model="m", input=[t["user"]])


def c_anthropic(url):
    from anthropic import Anthropic
    c = Anthropic(api_key="x", base_url=url, max_retries=0)
    return lambda t: c.messages.create(model="m", max_tokens=9, system=t["system"], messages=anthropic_msgs(t))


def c_genai(url):
    from google import genai
    from google.genai import types as g
    c = genai.Client(api_key="x", http_options=g.HttpOptions(base_url=url))
    return lambda t: c.models.generate_content(
        model="m", config=g.GenerateContentConfig(system_instruction=t["system"]),
        contents=[g.Content(role="user", parts=[g.Part(text=t["user"])]),
                  g.Content(role="model", parts=[g.Part(function_call=g.FunctionCall(name="look", args={"q": t["tool args"]}))]),
                  g.Content(role="user", parts=[g.Part(function_response=g.FunctionResponse(name="look", response={"r": t["tool result"]}))])])


def lc_msgs(t):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
    return [SystemMessage(t["system"]), HumanMessage(t["user"]),
            AIMessage("", tool_calls=[{"id": "c1", "name": "look", "args": {"q": t["tool args"]}}]),
            ToolMessage(t["tool result"], tool_call_id="c1")]


def c_lc_openai(url):
    from langchain_openai import ChatOpenAI
    m = ChatOpenAI(model="m", api_key="x", base_url=url + "/v1", max_retries=0)
    return lambda t: m.invoke(lc_msgs(t))


def c_lc_anthropic(url):
    from langchain_anthropic import ChatAnthropic
    m = ChatAnthropic(model="m", api_key="x", base_url=url, max_retries=0, max_tokens=9)
    return lambda t: m.invoke(lc_msgs(t))


def _litellm(model, base, use_async=False, **more):
    import litellm
    litellm.telemetry = False
    litellm.suppress_debug_info = True

    def send(t):
        args = dict(model=model, messages=openai_chat(t), api_key="x", api_base=base, max_retries=0, max_tokens=9,
                    tools=[{"type": "function", "function": {"name": "look", "parameters": SCHEMA}}], **more)
        return asyncio.run(litellm.acompletion(**args)) if use_async else litellm.completion(**args)
    return send


def c_litellm_openai(url):
    return _litellm("openai/m", url + "/v1")


def c_litellm_anthropic(url):
    return _litellm("anthropic/m", url)


def c_litellm_anthropic_stream(url):
    return _litellm("anthropic/m", url, stream=True)


def c_litellm_anthropic_async(url):
    return _litellm("anthropic/m", url, use_async=True)


def c_litellm_anthropic_async_stream(url):
    return _litellm("anthropic/m", url, use_async=True, stream=True)


def _pydantic_ai(model):
    from pydantic_ai import Agent
    from pydantic_ai.messages import (ModelRequest, ModelResponse, SystemPromptPart, ToolCallPart,
                                      ToolReturnPart, UserPromptPart)

    def send(t):
        history = [ModelRequest(parts=[SystemPromptPart(t["system"]), UserPromptPart(t["user"])]),
                   ModelResponse(parts=[ToolCallPart("look", {"q": t["tool args"]}, "c1")]),
                   ModelRequest(parts=[ToolReturnPart("look", t["tool result"], "c1")])]
        return asyncio.run(Agent(model(), retries=0).run("go on", message_history=history))
    return send


def c_pai_openai(url):
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    return _pydantic_ai(lambda: OpenAIChatModel("m", provider=OpenAIProvider(
        openai_client=AsyncOpenAI(api_key="x", base_url=url + "/v1", max_retries=0))))


def c_pai_anthropic(url):
    from anthropic import AsyncAnthropic
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider
    return _pydantic_ai(lambda: AnthropicModel("m", provider=AnthropicProvider(
        anthropic_client=AsyncAnthropic(api_key="x", base_url=url, max_retries=0))))


def _agents(kind, url):
    from agents import Agent, OpenAIChatCompletionsModel, OpenAIResponsesModel, Runner
    from openai import AsyncOpenAI
    cls = {"chat": OpenAIChatCompletionsModel, "responses": OpenAIResponsesModel}[kind]

    def send(t):
        model = cls(model="m", openai_client=AsyncOpenAI(api_key="x", base_url=url + "/v1", max_retries=0))
        return asyncio.run(Runner.run(Agent(name="a", instructions=t["system"], model=model), responses_items(t)))
    return send


def c_agents_chat(url):
    return _agents("chat", url)


def c_agents_responses(url):
    return _agents("responses", url)


def c_hf(url):
    from huggingface_hub import InferenceClient
    c = InferenceClient(base_url=url + "/v1", api_key="x")
    return lambda t: c.chat_completion(messages=openai_chat(t), model="m")


def c_instructor(url):
    import instructor
    from openai import OpenAI
    from pydantic import BaseModel

    class R(BaseModel):
        ok: str = "ok"
    c = instructor.from_openai(OpenAI(api_key="x", base_url=url + "/v1", max_retries=0), mode=instructor.Mode.JSON)

    def send(t):
        try:
            return c.chat.completions.create(model="m", messages=openai_chat(t), response_model=R, max_retries=0)
        except Exception as e:
            if "Unicode" in repr(e) or "surrogate" in str(e):
                raise
    return send


def c_livekit(url):
    from livekit.agents import APIConnectOptions, inference, llm

    async def run(t):
        chat = llm.ChatContext.empty()
        chat.add_message(role="system", content=t["system"])
        chat.add_message(role="user", content=t["user"])
        chat.items.append(llm.FunctionCall(call_id="c1", name="look", arguments=json.dumps({"q": t["tool args"]}, ensure_ascii=False)))
        chat.items.append(llm.FunctionCallOutput(call_id="c1", name="look", output=t["tool result"], is_error=False))
        model = inference.LLM("openai/gpt-4o", base_url=url + "/v1", api_key="x", api_secret="x" * 40)
        async with model.chat(chat_ctx=chat, conn_options=APIConnectOptions(max_retry=0, timeout=5)) as stream:
            async for _ in stream:
                pass
    return lambda t: asyncio.run(run(t))


def c_bedrock(url):
    import boto3
    c = boto3.client("bedrock-runtime", region_name="us-east-1", endpoint_url=url)
    return lambda t: c.converse(modelId="m", system=[{"text": t["system"]}], messages=[
        {"role": "user", "content": [{"text": t["user"]}]},
        {"role": "assistant", "content": [{"toolUse": {"toolUseId": "c1", "name": "look", "input": {"q": t["tool args"]}}}]},
        {"role": "user", "content": [{"toolResult": {"toolUseId": "c1", "content": [{"text": t["tool result"]}]}}]}])


def c_httpx(url):
    import httpx
    return lambda t: httpx.post(url + "/v1/chat/completions", json={"messages": openai_chat(t)})


def c_requests(url):
    import requests
    return lambda t: requests.post(url + "/v1/chat/completions", json={"messages": openai_chat(t)})


CLIENTS = [
    ("anthropic", "messages.create", c_anthropic), ("boto3", "Bedrock converse", c_bedrock),
    ("google-genai", "generate_content", c_genai), ("httpx", "post(json=...)", c_httpx),
    ("huggingface_hub", "chat_completion", c_hf), ("instructor", "from_openai", c_instructor),
    ("langchain-anthropic", "ChatAnthropic", c_lc_anthropic), ("langchain-openai", "ChatOpenAI", c_lc_openai),
    ("litellm", "anthropic/ completion", c_litellm_anthropic),
    ("litellm", "anthropic/ completion, stream", c_litellm_anthropic_stream),
    ("litellm", "anthropic/ acompletion", c_litellm_anthropic_async),
    ("litellm", "anthropic/ acompletion, stream", c_litellm_anthropic_async_stream),
    ("litellm", "openai/ completion", c_litellm_openai),
    ("livekit-agents", "inference.LLM", c_livekit),
    ("openai", "chat.completions", c_openai_chat), ("openai", "embeddings", c_openai_embeddings),
    ("openai", "responses", c_openai_responses), ("openai-agents", "chat", c_agents_chat),
    ("openai-agents", "responses", c_agents_responses), ("pydantic-ai-slim", "Anthropic", c_pai_anthropic),
    ("pydantic-ai-slim", "OpenAI chat", c_pai_openai), ("requests", "post(json=...)", c_requests),
]


def verdict(raw):
    if b"\\\\ud83d" in raw.lower() or b"\\\\ude00" in raw.lower():
        return "sends it escaped twice"
    if b"\xf0\x9f\x98\x80" in raw or b"\\ud83d\\ude00" in raw.lower():
        return "sends the whole emoji"
    if b"\\ud83d" in raw.lower() or b"\\ude00" in raw.lower():
        return "sends the escaped half"
    if b"\xef\xbf\xbd" in raw or b"\\ufffd" in raw.lower():
        return "sends a replacement character"
    if b"\xed\xa0" in raw or b"\xed\xb8" in raw:
        return "sends raw surrogate bytes"
    return "sends something else"


def main():
    show = "--bytes" in sys.argv
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    for package, what, build in CLIENTS:
        try:
            send, version = build(url), md.version(package)
        except ImportError:
            print(f"\n{package} {what}: not installed, skipped")
            continue
        print(f"\n{package} {version}, {what}")
        for half in HALVES:
            for place in PLACES:
                if what == "embeddings" and place != "user":
                    continue
                BODIES.clear()
                error = ""
                try:
                    send(texts(place, HALVES[half]))
                except Exception as e:
                    cause = e
                    while cause.__cause__ or cause.__context__:
                        cause = cause.__cause__ or cause.__context__
                    error = type(e).__name__ + ("" if cause is e else f" from {type(cause).__name__}")
                    error += ": " + ascii(str(cause))[:110]
                arrived = b"|".join(b[b.find(b"AA"):b.find(b"ZZ") + 2] for b in BODIES if b"AA" in b)
                line = "nothing sent, raises " + error if not BODIES else verdict(arrived) + (" AND RAISES " + error if error else "")
                print(f"  {half:5} {place:11} requests={len(BODIES)}  {line}")
                if show and arrived:
                    print(f"        {arrived!r}")
    server.shutdown()


if __name__ == "__main__":
    main()

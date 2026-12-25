#!/usr/bin/env python3
"""Which max_tokens do your installed libraries send to Claude when you set none?

    python claude-default-max-tokens.py                       the usual model names
    python claude-default-max-tokens.py claude-opus-5-6 my-alias
    python claude-default-max-tokens.py --cut                 replies that stop at max_tokens

It starts a small fake Claude on 127.0.0.1, points each library at it with a dummy key and
reads the number out of the request. No real API call, nothing to pay. Libraries you don't
have are skipped: instructor, langchain-anthropic, litellm, openai-agents (through litellm),
pydantic-ai. --cut also needs claude_cut_off.py in the same folder.

LiteLLM normally downloads its model table when it starts. This script tells it to use the
table inside the package, so your running app may know more models than this shows.
"""
import asyncio
import importlib.metadata
import json
import logging
import os
import sys
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

for name in [n for n in os.environ if n.startswith("ANTHROPIC_")]:
    del os.environ[name]                     # never pick up a real key or address
os.environ.update(
    ANTHROPIC_API_KEY="dummy", LITELLM_LOCAL_MODEL_COST_MAP="True",
    LITELLM_LOCAL_ANTHROPIC_BETA_HEADERS="True", LANGSMITH_TRACING="false",
    LANGCHAIN_TRACING_V2="false", OPENAI_AGENTS_DISABLE_TRACING="1", PYDANTIC_AI_NO_BANNER="1")
warnings.simplefilter("ignore")

MODELS = ["claude-opus-5-6", "claude-haiku-5-5", "claude-haiku-4-5", "claude-opus-4-1",
          "claude-opus-6", "prod-claude"]
HALF = "Your refund is approved and the money will arrive within"
SEEN, RAN = [], []


# ---------- the fake Claude: the first part of the path picks the ending ----------

def reply(kind):
    text = {"type": "text", "text": HALF}
    call = {"type": "tool_use", "id": "toolu_1", "name": "refund",
            "input": {"order_id": "A1", "amount": 12}}
    return {"full": ([{**text, "text": HALF + " 5 days."}], "end_turn"),
            "text": ([text], "max_tokens"),
            "thinking": ([{"type": "thinking", "thinking": "", "signature": "eA=="}], "max_tokens"),
            "tool": ([call], "max_tokens")}[kind]


class FakeClaude(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        SEEN.append(body)
        kind = self.path.strip("/").split("/")[0]
        if "tool_result" in json.dumps(body.get("messages", [])):
            kind = "full"                    # the agent loop came back with a tool result
        blocks, stop = reply(kind)
        used = body.get("max_tokens") if stop == "max_tokens" else 14
        msg = {"id": "msg_1", "type": "message", "role": "assistant", "model": body.get("model"),
               "content": blocks, "stop_reason": stop, "stop_sequence": None,
               "usage": {"input_tokens": 10, "output_tokens": used}}
        if not body.get("stream"):
            return self.send("application/json", json.dumps(msg))
        events = [{"type": "message_start", "message": {**msg, "content": [], "stop_reason": None}}]
        for i, block in enumerate(blocks):
            if block["type"] == "text":
                start = {"type": "text", "text": ""}
                delta = {"type": "text_delta", "text": block["text"]}
            elif block["type"] == "thinking":
                start = {**block, "signature": ""}
                delta = {"type": "signature_delta", "signature": block["signature"]}
            else:                            # the model was still writing 1250
                start = {**block, "input": {}}
                delta = {"type": "input_json_delta", "partial_json": '{"order_id": "A1", "amount": 12'}
            events += [{"type": "content_block_start", "index": i, "content_block": start},
                       {"type": "content_block_delta", "index": i, "delta": delta},
                       {"type": "content_block_stop", "index": i}]
        events += [{"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                    "usage": msg["usage"]}, {"type": "message_stop"}]
        self.send("text/event-stream",
                  "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events))

    def send(self, kind, text):
        data = text.encode()
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ---------- one plain call per library, max_tokens never set ----------
# Each returns (text the caller gets, the object claude_cut_off.py should look at).

def refund(order_id: str, amount: int) -> str:
    """Refund an order."""
    RAN.append(amount)
    return "refunded"


def use_instructor(model, url, stream):
    import instructor
    from pydantic import BaseModel

    class Refund(BaseModel):
        order_id: str
        amount: int

    os.environ["ANTHROPIC_BASE_URL"] = url
    client = instructor.from_provider("anthropic/" + model)
    ask = dict(response_model=Refund, messages=[{"role": "user", "content": "hi"}], max_retries=0)
    if not stream:
        return repr(client.create(**ask)), None
    parts = list(client.create_partial(**ask))
    return repr(parts[-1]) if parts else "(an empty stream)", None


def use_langchain(model, url, stream):
    from langchain_anthropic import ChatAnthropic
    llm = ChatAnthropic(model=model, base_url=url)
    try:
        from langchain.agents import create_agent
    except ImportError:
        out = llm.invoke("hi")
        return out.text, out
    agent, ask = create_agent(llm, tools=[refund]), {"messages": [("user", "hi")]}
    if stream:
        for mode, part in agent.stream(ask, stream_mode=["messages", "values"]):
            out = part if mode == "values" else None
    else:
        out = agent.invoke(ask)
    return out["messages"][-1].text, out


def use_litellm(model, url, stream):
    import litellm
    litellm.suppress_debug_info = True
    ask = dict(model="anthropic/" + model, api_base=url, messages=[{"role": "user", "content": "hi"}])
    out = litellm.completion(stream=stream, **ask)
    if stream:
        out = litellm.stream_chunk_builder(list(out))
    msg = out.choices[0].message
    return msg.content or [c.function.arguments for c in msg.tool_calls or []] or "", out


def use_openai_agents(model, url, stream):
    from agents import Agent, Runner, function_tool
    from agents.extensions.models.litellm_model import LitellmModel
    agent = Agent(name="a", tools=[function_tool(refund)],
                  model=LitellmModel(model="anthropic/" + model, base_url=url, api_key="dummy"))

    async def go():
        if not stream:
            return await Runner.run(agent, "hi")
        run = Runner.run_streamed(agent, "hi")
        async for _ in run.stream_events():
            pass
        return run
    return asyncio.run(go()).final_output, None


def use_pydantic_ai(model, url, stream):
    from pydantic_ai import Agent
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider
    agent = Agent(AnthropicModel(model, provider=AnthropicProvider(api_key="dummy", base_url=url)),
                  tools=[refund])

    async def go():
        if not stream:
            out = await agent.run("hi")
            return out.output, out
        async with agent.run_stream("hi") as out:
            return await out.get_output(), out
    return asyncio.run(go())


LIBRARIES = {"instructor": use_instructor, "langchain-anthropic": use_langchain,
             "litellm": use_litellm, "openai-agents": use_openai_agents,
             "pydantic-ai-slim": use_pydantic_ai}


def attempt(use, model, url, stream):
    SEEN.clear()
    RAN.clear()
    try:
        return use(model, url, stream)
    except Exception as error:
        return error, None


def show_defaults(models, base):
    print(f"{'max_tokens sent':29}" + "".join(f"{m:>{max(len(m), 6) + 2}}" for m in models))
    for name, use in installed():
        row = ""
        for model in models:
            sent = set()
            for stream in (False, True):
                attempt(use, model, base + "/full", stream)
                sent |= {body.get("max_tokens") for body in SEEN}
            row += f"{'/'.join(map(str, sorted(sent, key=str))) or 'error':>{max(len(model), 6) + 2}}"
        print(f"{name + ' ' + importlib.metadata.version(name):29}" + row, flush=True)


def show_cut(models, base):
    from claude_cut_off import cut_off
    for kind in ("text", "thinking", "tool"):
        print(f"\nstops at max_tokens, {kind}:")
        for name, use in installed():
            for stream in (False, True):
                out, evidence = attempt(use, models[0], base + "/" + kind, stream)
                what = f"raises {type(out).__name__}" if isinstance(out, Exception) else f"returns {out if name == 'instructor' else str(out)!r}"
                extra = f", refund ran with {RAN[0]}" if RAN else ""
                if evidence is not None:
                    extra += f", cut_off() says {cut_off(evidence)}"
                print(f"  {name:20}{'stream' if stream else 'plain':8}{what}{extra}", flush=True)


def installed():
    for name, use in LIBRARIES.items():
        try:
            importlib.metadata.version(name)
            yield name, use
        except importlib.metadata.PackageNotFoundError:
            print(f"{name}: not installed, skipped")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--cut"]
    logging.disable(logging.CRITICAL)
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeClaude)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    if "--cut" in sys.argv:
        show_cut(args or ["claude-haiku-5-5"], address)
    else:
        show_defaults(args or MODELS, address)

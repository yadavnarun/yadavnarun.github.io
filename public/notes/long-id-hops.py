#!/usr/bin/env python3
"""long-id-hops.py: send long IDs through Python agent SDKs and parsers. Which step changes the digits?

A fake model server on 127.0.0.1 writes the tool call, byte for byte as I tell it to. The tool notes what
it received, returns an ID as an integer, and the script reads the digits in the SDK's next HTTP request.
So each row covers both directions: model to tool, and tool to model. The long ID is the example in Claude
Code issue 78762. The tool and the model are made up. No API key, no internet.

    python long-id-hops.py            the tables
    python long-id-hops.py --json     the same as JSON

It tests what you have installed and skips the rest: anthropic, google-genai, instructor, jiter,
json-repair, langchain (+ langchain-openai, langchain-anthropic), langgraph-checkpoint, litellm, livekit-agents, mcp 2.x, numpy,
openai, openai-agents, partial-json-parser, protobuf, pydantic-ai-slim, pyyaml. And jq, if it's there.
"""
import asyncio, http.server, importlib.metadata as md, json, logging, os, re, shutil, subprocess, sys, threading, warnings

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", PYDANTIC_AI_NO_BANNER="1",
                  LITELLM_LOCAL_MODEL_COST_MAP="True", NO_PROXY="127.0.0.1")
for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ[key] = "dummy"
for key in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
    os.environ.pop(key, None)
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")

LONG, EDGE, ZEROS = "1915883588174806058", "9007199254740993", "00071234"
CASES = {                      # name: (type the tool declares, what the model writes as JSON, digits that would be right)
    "long number": (int, LONG, LONG),
    "2^53+1 as number": (int, EDGE, EDGE),
    "long, float on the wire": (int, repr(float(LONG)), LONG),       # 1.915883588174806e+18, as a double prints
    "zeros in quotes, int tool": (int, f'"{ZEROS}"', ZEROS),
    "zeros in quotes, str tool": (str, f'"{ZEROS}"', ZEROS),
    "long in quotes, str tool": (str, f'"{LONG}"', LONG),
    "long number, str tool": (str, LONG, LONG),
}
got, back = [], LONG           # what the tool received, and the integer it returns


def make_tool(kind):
    def get_order(order_id) -> dict[str, int]:
        """Look up one order.

        Args:
            order_id: The order ID.
        """
        got.append(order_id)
        return {"next_id": int(back)}
    get_order.__annotations__["order_id"] = kind
    return get_order


# ---- the fake model: OpenAI chat completions, Anthropic messages and Gemini, on one port, streaming or not
class FakeModel(http.server.BaseHTTPRequestHandler):
    args, bodies = "{}", []

    def log_message(self, *a):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
        FakeModel.bodies.append(raw)
        call, args, body = len(FakeModel.bodies) == 1, FakeModel.args, json.loads(raw)
        cut = len(args) // 2                   # streams cut the ID in half
        kind = "application/json"
        if "/messages" in self.path:
            start = '{"id":"m1","type":"message","role":"assistant","model":"fake","content":[%s],"stop_sequence":null,"stop_reason":%s,"usage":{"input_tokens":1,"output_tokens":1}}'
            stop = '"tool_use"' if call else '"end_turn"'
            if body.get("stream"):
                block = '{"type":"tool_use","id":"t1","name":"get_order","input":{}}' if call else '{"type":"text","text":""}'
                deltas = [json.dumps({"type": "input_json_delta", "partial_json": p}) for p in (args[:cut], args[cut:])] if call else ['{"type":"text_delta","text":"bye"}']
                events = [("message_start", '"message":' + start % ("", "null")), ("content_block_start", f'"index":0,"content_block":{block}')]
                events += [("content_block_delta", f'"index":0,"delta":{d}') for d in deltas] + [("content_block_stop", '"index":0')]
                events += [("message_delta", '"delta":{"stop_reason":%s,"stop_sequence":null},"usage":{"output_tokens":1}' % stop), ("message_stop", '"x":0')]
                out, kind = "".join(f'event: {n}\ndata: {{"type":"{n}",{d}}}\n\n' for n, d in events), "text/event-stream"
            else:
                out = start % ('{"type":"tool_use","id":"t1","name":"get_order","input":%s}' % args if call else '{"type":"text","text":"bye"}', stop)
        elif "enerateContent" in self.path:
            part = '{"functionCall":{"name":"get_order","args":%s}}' % args if call else '{"text":"bye"}'
            out = '{"candidates":[{"content":{"role":"model","parts":[%s]},"finishReason":"STOP"}],"usageMetadata":{"promptTokenCount":1,"candidatesTokenCount":1,"totalTokenCount":2}}' % part
        else:
            def tool(a, **first):
                return {"index": 0, **first, "function": {"arguments": a, **({"name": "get_order"} if first else {})}}
            reason, base = "tool_calls" if call else "stop", {"id": "c1", "created": 0, "model": "fake"}
            if body.get("stream"):
                deltas = [{"tool_calls": [tool(args[:cut], id="t1", type="function")]}, {"tool_calls": [tool(args[cut:])]}] if call else [{"content": "bye"}]
                chunks = [{"index": 0, "delta": {"role": "assistant", **d}, "finish_reason": None} for d in deltas] + [{"index": 0, "delta": {}, "finish_reason": reason}]
                out = "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [c]}) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
                kind = "text/event-stream"
            else:
                msg = {"role": "assistant", "content": None if call else "bye", **({"tool_calls": [tool(args, id="t1", type="function")]} if call else {})}
                out = json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": reason}],
                                  "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(out.encode())))
        self.end_headers()
        self.wfile.write(out.encode())


# ---- one runner per SDK, default settings
def anthropic_runner(stream):
    async def run(url, tool):
        from anthropic import Anthropic, beta_tool
        import functools
        as_text = functools.wraps(tool)(lambda order_id: json.dumps(tool(order_id)))     # this runner wants text back
        as_text.__annotations__ = {"order_id": tool.__annotations__["order_id"], "return": str}
        client = Anthropic(base_url=url, max_retries=0)
        runner = client.beta.messages.tool_runner(model="fake", max_tokens=100, tools=[beta_tool(as_text)], stream=stream,
                                                  messages=[{"role": "user", "content": "go"}])
        await asyncio.to_thread(runner.until_done)
    return run


async def google_genai(url, tool):
    from google import genai
    client = genai.Client(api_key="dummy", http_options={"base_url": url})
    await asyncio.to_thread(client.models.generate_content, model="fake", contents="go", config={"tools": [tool]})


def langchain(provider, stream=False):
    async def run(url, tool):
        from langchain.agents import create_agent
        if provider == "openai":
            from langchain_openai import ChatOpenAI
            model = ChatOpenAI(model="fake", base_url=url, max_retries=0, use_responses_api=False, streaming=stream)
        else:
            from langchain_anthropic import ChatAnthropic
            model = ChatAnthropic(model="fake", base_url=url, max_retries=0, streaming=stream)
        await create_agent(model, tools=[tool]).ainvoke({"messages": [("user", "go")]})
    return run


def litellm(provider):
    async def run(url, tool):
        import litellm
        litellm.suppress_debug_info = True
        kw = {"model": f"{provider}/fake", "api_base": url, "api_key": "dummy", "num_retries": 0}
        kind = {int: "integer", str: "string"}[tool.__annotations__["order_id"]]
        kw["tools"] = [{"type": "function", "function": {"name": "get_order", "parameters": {"type": "object", "properties": {"order_id": {"type": kind}}}}}]
        messages = [{"role": "user", "content": "go"}]
        msg = (await litellm.acompletion(messages=messages, **kw)).choices[0].message
        call = msg.tool_calls[0]
        result = tool(json.loads(call.function.arguments)["order_id"])
        await litellm.acompletion(messages=messages + [msg.model_dump(), {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)}], **kw)
    return run


def openai_agents(stream):
    async def run(url, tool):
        from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool
        from openai import AsyncOpenAI
        model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=url, max_retries=0))
        agent = Agent(name="a", model=model, tools=[function_tool(tool)])
        if not stream:
            return await Runner.run(agent, "go")
        async for _ in Runner.run_streamed(agent, "go").stream_events():
            pass
    return run


async def pydantic_ai(url, tool):
    from openai import AsyncOpenAI
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=AsyncOpenAI(base_url=url, max_retries=0)))
    await Agent(model, tools=[tool]).run("go")


async def instructor(url, tool):
    import instructor
    from openai import OpenAI
    from pydantic import create_model
    Order = create_model("get_order", order_id=(tool.__annotations__["order_id"], ...))
    client = instructor.from_openai(OpenAI(base_url=url, max_retries=0))
    got.append((await asyncio.to_thread(client.chat.completions.create, model="fake", response_model=Order, max_retries=0,
                                        messages=[{"role": "user", "content": "go"}])).order_id)


async def livekit(url, tool):
    from livekit.agents import llm
    fnc = llm.function_tool(tool)
    call = llm.FunctionCall(name="get_order", arguments=FakeModel.args, call_id="t1")
    out = await llm.execute_function_call(llm.FunctionToolCall(name="get_order", arguments=call.arguments, call_id="t1"), llm.ToolContext([fnc]))
    FakeModel.bodies = ["", out.fnc_call_out.output]


async def mcp_python(url, tool):
    from mcp import Client
    from mcp.server.mcpserver import MCPServer
    server = MCPServer("shop")
    server.tool()(tool)
    async with Client(server) as client:
        r = await client.call_tool("get_order", json.loads(FakeModel.args))
        FakeModel.bodies = ["", r.content[0].text + " | structuredContent " + json.dumps(r.structured_content)]


SDKS = {                       # name: (runner, packages)
    "Anthropic SDK tool runner": (anthropic_runner(False), ["anthropic"]),
    "Anthropic SDK, streaming": (anthropic_runner(True), ["anthropic"]),
    "Google Gen AI SDK": (google_genai, ["google-genai"]),
    "Instructor": (instructor, ["instructor"]),
    "LangChain, Anthropic model": (langchain("anthropic"), ["langchain", "langchain-anthropic"]),
    "LangChain, Anthropic, streaming": (langchain("anthropic", True), ["langchain", "langchain-anthropic"]),
    "LangChain, OpenAI model": (langchain("openai"), ["langchain", "langchain-openai"]),
    "LangChain, OpenAI, streaming": (langchain("openai", True), ["langchain", "langchain-openai"]),
    "LiteLLM to Anthropic": (litellm("anthropic"), ["litellm"]),
    "LiteLLM to Gemini": (litellm("gemini"), ["litellm"]),
    "LiteLLM to OpenAI": (litellm("openai"), ["litellm"]),
    "LiveKit Agents": (livekit, ["livekit-agents"]),
    "MCP Python SDK, client and server": (mcp_python, ["mcp"]),
    "OpenAI Agents SDK": (openai_agents(False), ["openai-agents"]),
    "OpenAI Agents SDK, streaming": (openai_agents(True), ["openai-agents"]),
    "Pydantic AI": (pydantic_ai, ["pydantic-ai-slim"]),
}


def installed(packages):
    try:
        return ", ".join(f"{p} {md.version(p)}" for p in packages)
    except md.PackageNotFoundError:
        return None


def judge(value, right):
    """exact / the changed value. 1915883588174806058.0 can't be exact: a float has lost the digits already."""
    if isinstance(value, (int, str)) and str(value) == right:
        return "exact"
    return f"CHANGED to {value!r}"


def result_digits(raw):
    """Every number after next_id in a request body, read as raw text so no parser here can hide a change."""
    return set(re.findall(r"""next_id[\\"':\s]*([\d.eE+-]+)""", raw))


async def sdk_row(run, url, case):
    global got
    kind, written, right = CASES[case]
    got, FakeModel.args, FakeModel.bodies = [], '{"order_id": %s}' % written, []
    died = ""
    try:
        await asyncio.wait_for(run(url, make_tool(kind)), 30)
    except (Exception, ExceptionGroup) as e:
        while isinstance(e, ExceptionGroup):
            e = e.exceptions[0]
        died = " ".join(f"{type(e).__name__}: {e}".split())[:220]
    to_tool = judge(got[0], right) if got else "ERROR, tool didn't run" + (f" ({died})" if died else " (the model was told)")
    to_model = "-"
    if got and len(FakeModel.bodies) > 1:
        digits = result_digits(FakeModel.bodies[1])
        to_model = "exact" if digits == {back} else f"CHANGED to {sorted(digits)}"
    return {"to_tool": to_tool, "to_model": to_model, "error": died}


# ---- parsers and converters on their own
def struct_trip(text):
    from google.protobuf import json_format, struct_pb2
    s = struct_pb2.Struct()
    json_format.Parse('{"id": %s}' % text, s)
    return json_format.MessageToJson(s, indent=None)


def checkpoint(m, text):
    serde = m.JsonPlusSerializer()
    return serde.loads_typed(serde.dumps_typed({"id": int(text)}))


def jq(program):
    return lambda t: subprocess.run(["jq", "-c", program], input='{"id": %s}' % t, capture_output=True, text=True, check=True).stdout.strip()


def with_doc(fn):
    return lambda t: fn('{"id": %s}' % t)


def lazy(module, call):
    def go(t):
        import importlib
        return call(importlib.import_module(module), t)
    return go


PARSERS = {                    # name: (package or None, function from an unquoted number to whatever comes out)
    "json.loads": (None, with_doc(json.loads)),
    "json.loads, then float()": (None, lambda t: int(float(json.loads(t)))),
    "jiter": ("jiter", lazy("jiter", lambda m, t: m.from_json(b'{"id": %s}' % t.encode()))),
    "json_repair": ("json-repair", lazy("json_repair", lambda m, t: m.loads("{'id': %s," % t))),
    "partial_json_parser": ("partial-json-parser", lazy("partial_json_parser", lambda m, t: m.loads('{"id": %s, "x' % t))),
    "pydantic_core.from_json": ("pydantic-core", lazy("pydantic_core", lambda m, t: m.from_json('{"id": %s}' % t))),
    "PyYAML safe_load": ("pyyaml", lazy("yaml", lambda m, t: m.safe_load("id: " + t))),
    "protobuf Struct, there and back": ("protobuf", struct_trip),
    "LangGraph checkpoint, save and load": ("langgraph-checkpoint", lazy("langgraph.checkpoint.serde.jsonplus", checkpoint)),
    "numpy array of IDs": ("numpy", lazy("numpy", lambda m, t: m.array([int(t), 1]).tolist()[0])),
    "numpy array with a missing value (nan)": ("numpy", lazy("numpy", lambda m, t: int(m.array([int(t), m.nan])[0]))),
    "jq .": ("jq", jq(".")),
    "jq .id + 0": ("jq", jq(".id + 0")),
}
FROM_INT = {n for n in PARSERS if n.startswith(("numpy", "LangGraph"))}      # no text to lose zeros from


def parser_row(fn, text):
    try:
        out = fn(text)
    except Exception as e:
        return f"ERROR {type(e).__name__}"
    if isinstance(out, dict):
        out = out.get("id", out)
    text_out = str(out)
    return "exact" if re.search(rf"(?<!\d){text}(?![\d.eE])", text_out) and not isinstance(out, float) else f"CHANGED to {out!r}"


async def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    report = {"sdks": {}, "parsers": {}}
    for name, (run, packages) in SDKS.items():
        if found := installed(packages):
            report["sdks"][name] = {"versions": found, **{case: await sdk_row(run, url, case) for case in CASES}}
    server.shutdown()
    for name, (package, fn) in PARSERS.items():
        there = shutil.which("jq") if package == "jq" else package is None or installed([package])
        if there:
            version = subprocess.run(["jq", "--version"], capture_output=True, text=True).stdout.strip() if package == "jq" else there if package else sys.version.split()[0]
            report["parsers"][name] = {"version": version, **{t: parser_row(fn, t) for t in (LONG, EDGE, ZEROS) if t != ZEROS or name not in FROM_INT}}
    if "--json" in sys.argv:
        return print(json.dumps(report, indent=1))
    for name, r in report["sdks"].items():
        print(f"\n===== {name} ({r['versions']})")
        for case in CASES:
            print(f"  {case:27} to tool: {r[case]['to_tool']}\n  {'':27} to model: {r[case]['to_model']}")
    print("\n===== parsers, given an unquoted number")
    for name, r in report["parsers"].items():
        print(f"  {name} ({r['version']})")
        for t in (LONG, EDGE, ZEROS):
            print(f"      {t:20} {r.get(t, 'not tested, this one starts from an integer')}")


if __name__ == "__main__":
    asyncio.run(main())

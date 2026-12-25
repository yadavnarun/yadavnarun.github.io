#!/usr/bin/env python3
"""tool-error-text.py: a tool call goes wrong. Does the run die, and what text does the model get?

A fake model server on 127.0.0.1 always makes the bad call I tell it to. The text printed here is
what each SDK then sent back to the "model" in its next HTTP request. LiveKit and the MCP server have
no HTTP step here: for those it's the tool result handed to the model class, or to the MCP client.
The shop, the tool, the password and the model are made up. No API key, no internet.

    python tool-error-text.py            the table and the exact texts
    python tool-error-text.py --json     the same as JSON

It tests what you have installed and skips the rest: anthropic, google-genai, langchain +
langchain-openai (LangChain and LangGraph), livekit-agents, mcp 2.x, openai-agents, pydantic-ai-slim.
"""
import asyncio, http.server, importlib.metadata as md, importlib.util, json, logging, os, sys, threading, warnings

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", PYDANTIC_AI_NO_BANNER="1")
for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ[key] = "dummy"
for key in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
    os.environ.pop(key, None)
os.environ["NO_PROXY"] = "127.0.0.1"
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")

SECRET = "hunter2"
CRASH = f"could not connect to postgresql://shop:{SECRET}@10.0.0.5:5432/orders (/srv/shop/db.py, line 88)"
CAP = 30                       # in the "same bad call for ever" test the fake model gives up here

CASES = {                      # name: (tool the model calls, its arguments as raw JSON, what the tool does)
    "good call": ("get_order", '{"order_id": 17}', "ok"),
    "tool crashes": ("get_order", '{"order_id": 17}', "crash"),
    "unknown tool": ("fetch_order", '{"order_id": 17}', "ok"),
    "wrong type": ("get_order", '{"order_id": "seventeen"}', "ok"),
    "missing argument": ("get_order", '{"id": 17}', "ok"),
    "broken JSON": ("get_order", '{"order_id": 17', "ok"),
    "bad row inside tool": ("get_order", '{"order_id": 17}', "row"),
}
mode = "ok"                    # what the tool does right now
ran = 0


def get_order(order_id: int) -> str:
    """Look up one order.

    Args:
        order_id: The order number.
    """
    global ran
    ran += 1
    if mode == "crash":
        raise RuntimeError(CRASH)
    if mode == "row":          # our own data is broken, the model did nothing wrong
        from pydantic import BaseModel
        class Row(BaseModel):
            total: int
        Row(total=f"n/a ({SECRET})")
    return "Order 17: shipped"


# ---- the fake model: OpenAI chat completions, Anthropic messages and Gemini, on one port
class FakeModel(http.server.BaseHTTPRequestHandler):
    call, bad_calls, requests = ("", "{}"), 1, []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeModel.requests.append(body)
        n, (name, args) = len(FakeModel.requests), FakeModel.call
        call = n <= FakeModel.bad_calls
        if "messages" in self.path:
            block = {"type": "tool_use", "id": f"t{n}", "name": name, "input": json.loads(args)} if call else {"type": "text", "text": "bye"}
            out = {"id": f"m{n}", "type": "message", "role": "assistant", "model": "fake", "content": [block], "stop_sequence": None,
                   "stop_reason": "tool_use" if call else "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}
        elif "generateContent" in self.path:
            part = {"functionCall": {"name": name, "args": json.loads(args)}} if call else {"text": "bye"}
            out = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        else:
            msg = {"role": "assistant", "content": None if call else "bye"}
            if call:
                msg["tool_calls"] = [{"id": f"t{n}", "type": "function", "function": {"name": name, "arguments": args}}]
            out = {"id": f"c{n}", "object": "chat.completion", "created": 0, "model": "fake",
                   "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def tool_result(body):
    """The last tool result in a request, as (text, error flag or None if the API has no flag)."""
    if "contents" in body:
        part = body["contents"][-1]["parts"][-1]["functionResponse"]["response"]
        return json.dumps(part, ensure_ascii=False), None
    last = body["messages"][-1]
    if last["role"] == "tool":
        return last["content"], None
    if last["role"] == "user" and isinstance(last["content"], list) and last["content"][-1]["type"] == "tool_result":
        block = last["content"][-1]
        text = block["content"]
        return text if isinstance(text, str) else "".join(b["text"] for b in text), block.get("is_error", False)
    return json.dumps(last, ensure_ascii=False), None


# ---- one runner per framework, all with default settings. Each returns the final answer.
async def anthropic_runner(url):
    from anthropic import Anthropic, beta_tool
    client = Anthropic(base_url=url, max_retries=0)
    runner = client.beta.messages.tool_runner(model="fake", max_tokens=100, tools=[beta_tool(get_order)],
                                              messages=[{"role": "user", "content": "go"}])
    return "".join(b.text for b in (await asyncio.to_thread(runner.until_done)).content if b.type == "text")


async def google_genai(url):
    from google import genai
    client = genai.Client(api_key="dummy", http_options={"base_url": url})
    r = await asyncio.to_thread(client.models.generate_content, model="fake", contents="go", config={"tools": [get_order]})
    return r.text


async def langchain(url):
    from langchain.agents import create_agent
    from langchain_openai import ChatOpenAI
    model = ChatOpenAI(model="fake", base_url=url, max_retries=0, use_responses_api=False)
    out = await create_agent(model, tools=[get_order]).ainvoke({"messages": [("user", "go")]})
    return out["messages"][-1].text


async def langgraph(url):
    from langchain_openai import ChatOpenAI
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode, tools_condition
    model = ChatOpenAI(model="fake", base_url=url, max_retries=0, use_responses_api=False).bind_tools([get_order])

    async def agent(state):
        return {"messages": [await model.ainvoke(state["messages"])]}
    g = StateGraph(MessagesState)
    g.add_node("agent", agent)
    g.add_node("tools", ToolNode([get_order]))
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", tools_condition)
    g.add_edge("tools", "agent")
    return (await g.compile().ainvoke({"messages": [("user", "go")]}))["messages"][-1].text


async def openai_agents(url):
    from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool
    from openai import AsyncOpenAI
    model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=url, max_retries=0))
    return (await Runner.run(Agent(name="a", model=model, tools=[function_tool(get_order)]), "go")).final_output


async def pydantic_ai(url):
    from openai import AsyncOpenAI
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=AsyncOpenAI(base_url=url, max_retries=0)))
    return (await Agent(model, tools=[get_order]).run("go")).output


async def livekit(url):
    from livekit.agents import Agent, AgentSession, APIConnectOptions, function_tool, llm

    async def tool(order_id: int) -> str:
        return get_order(order_id)
    tool.__name__, tool.__doc__ = "get_order", get_order.__doc__

    class Stream(llm.LLMStream):
        async def _run(self):
            FakeModel.requests.append({"livekit": [i for i in self._chat_ctx.items if i.type == "function_call_output"]})
            n, (name, args) = len(FakeModel.requests), FakeModel.call
            call = n <= FakeModel.bad_calls and self.tool_choice != "none"
            delta = llm.ChoiceDelta(role="assistant", content=None if call else "bye")
            if call:
                delta.tool_calls = [llm.FunctionToolCall(name=name, arguments=args, call_id=f"t{n}")]
            self._event_ch.send_nowait(llm.ChatChunk(id=f"c{n}", delta=delta))

    class Model(llm.LLM):
        def chat(self, *, chat_ctx, tools=None, conn_options=None, tool_choice=None, **kw):
            stream = Stream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=APIConnectOptions(max_retry=0))
            stream.tool_choice = tool_choice
            return stream

    async with AgentSession(llm=Model()) as session:
        await session.start(Agent(instructions="x", tools=[function_tool(tool)]), record=False)
        await session.run(user_input="go")
        said = [i for i in session.history.items if i.type == "message" and i.role == "assistant"]
        return said[-1].text_content if said else ""


async def mcp_server(url):
    from mcp import Client
    from mcp.server.mcpserver import MCPServer
    server = MCPServer("shop")
    server.tool()(get_order)
    async with Client(server) as client:
        FakeModel.requests.append({})
        r = await client.call_tool(FakeModel.call[0], json.loads(FakeModel.call[1]))
        FakeModel.requests.append({"mcp": r})
        return "bye"


FRAMEWORKS = {                 # name: (runner, packages, broken JSON is possible)
    "Anthropic SDK tool runner": (anthropic_runner, ["anthropic"], False),
    "Google Gen AI SDK": (google_genai, ["google-genai"], False),
    "LangChain create_agent": (langchain, ["langchain", "langchain-openai", "langgraph-prebuilt"], True),
    "LangGraph ToolNode": (langgraph, ["langgraph", "langgraph-prebuilt", "langchain-openai"], True),
    "LiveKit Agents": (livekit, ["livekit-agents"], True),
    "MCP Python SDK server": (mcp_server, ["mcp"], False),
    "OpenAI Agents SDK": (openai_agents, ["openai-agents"], True),
    "Pydantic AI": (pydantic_ai, ["pydantic-ai-slim"], True),
}


def versions(packages):
    try:
        return ", ".join(f"{p} {md.version(p)}" for p in packages)
    except md.PackageNotFoundError:
        return None


async def once(run, url, case, bad_calls=1):
    global mode, ran
    name, args, mode = CASES[case]
    ran, FakeModel.requests, FakeModel.call, FakeModel.bad_calls = 0, [], (name, args), bad_calls
    try:
        answer = await asyncio.wait_for(run(url), 30)
        died = None if answer else "no exception, but the final answer is empty"
    except (Exception, ExceptionGroup) as e:
        while isinstance(e, ExceptionGroup):
            e = e.exceptions[0]
        died = f"{type(e).__name__}: {e}"
    text = flag = None
    if len(FakeModel.requests) > 1:
        body = FakeModel.requests[1]
        if "livekit" in body:
            text, flag = body["livekit"][-1].output, body["livekit"][-1].is_error
        elif "mcp" in body:
            text, flag = body["mcp"].content[0].text, body["mcp"].is_error
        else:
            text, flag = tool_result(body)
    return {"died": died, "text": text, "flag": flag, "tool_ran": ran, "model_requests": len(FakeModel.requests)}


def verdict(case, r):
    """What the text gives the model. Plain string checks, no real model involved."""
    if r["text"] is None:
        return "RUN ENDS SILENTLY" if r["died"].startswith("no exception") else "RUN DIES"
    if SECRET in r["text"]:
        return "LEAKS"
    if r["tool_ran"] and case != "tool crashes" and "shipped" in r["text"]:
        return "tool ran, normal result"
    if case == "bad row inside tool" and ("Invalid arguments" in r["text"] or "invoking tool" in r["text"]):
        return "BLAMES THE ARGUMENTS"
    if case == "unknown tool":
        return "names the real tool" if "get_order" in r["text"].replace("fetch_order", "") else "no tool names"
    if case in ("wrong type", "missing argument"):
        return "names the argument" if "order_id" in r["text"].replace('"order_id": "seventeen"', "").replace("'order_id': 'seventeen'", "") else "no detail"
    if case == "broken JSON":
        return "says it's the JSON" if any(w in r["text"].lower() for w in ("json", "malformed", "parsing")) else "no detail"
    return "generic"


async def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    results = {}
    for name, (run, packages, raw_json) in FRAMEWORKS.items():
        if not (found := versions(packages)):
            print(f"skipped {name}: not installed", file=sys.stderr)
            continue
        rows = {c: await once(run, url, c) for c in CASES if raw_json or c != "broken JSON"}
        if name != "MCP Python SDK server":
            rows["same mistake for ever"] = await once(run, url, "wrong type", CAP)
        results[name] = {"versions": found, "cases": rows}
    server.shutdown()
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1, ensure_ascii=False))
        return
    for name, r in results.items():
        print(f"\n===== {name} ({r['versions']})")
        for case, row in r["cases"].items():
            if case == "same mistake for ever":
                calls = row["model_requests"] - (row["died"] is None)
                end = "no limit reached, the fake model stopped" if calls >= CAP else "ended"
                print(f"\n[{case}] {end} after {calls} bad calls. {(row['died'] or 'normal answer').splitlines()[0]}")
                continue
            print(f"\n[{case}] {verdict(case, row)}, tool ran {row['tool_ran']}x" + ("" if row["flag"] is None else f", error flag {row['flag']}"))
            print("   " + (row["text"] or row["died"]).replace("\n", "\n   "))


if __name__ == "__main__":
    asyncio.run(main())

"""What text does the model get when your tool returns a dict, a datetime, None or []?

Prints it for the agent frameworks you have installed. Each one runs its real agent loop
against a dummy LLM server on 127.0.0.1, and the script prints the tool result found in
the HTTP request. No API key, no real model. All values are made up.

    python tool_return_table.py            every framework it can import
    python tool_return_table.py pydantic   only rows whose name contains "pydantic"

Looks for: langchain + langchain-openai / langchain-anthropic, openai-agents, pydantic-ai, mcp (2.x).
"""
import asyncio, dataclasses, enum, json, logging, os, socket, sys, threading
from datetime import datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false",
                  LANGCHAIN_TRACING_V2="false", PYDANTIC_AI_NO_BANNER="1",
                  NO_PROXY="127.0.0.1", OPENAI_API_KEY="dummy", ANTHROPIC_API_KEY="dummy")
from pydantic import BaseModel


class Order(BaseModel):
    id: int
    due: datetime


@dataclasses.dataclass
class Row:
    id: int
    ok: bool


class Status(enum.Enum):
    OPEN = "open"


DUE = datetime(2026, 12, 25, 9, 30)
CASES = [  # name, return annotation, value
    ("plain dict", dict, {"id": 7, "ok": True, "note": None}),
    ("dict + datetime", dict, {"id": 7, "ok": True, "due": DUE}),
    ("dict + Decimal", dict, {"id": 7, "ok": True, "amt": Decimal("10.50")}),
    ("Pydantic model", Order, Order(id=7, due=DUE)),
    ("list of models", list[Order], [Order(id=7, due=DUE), Order(id=8, due=DUE)]),
    ("dataclass", Row, Row(7, True)),
    ("enum", Status, Status.OPEN),
    ("datetime", datetime, DUE),
    ("non-ASCII dict", dict, {"city": "दिल्ली", "name": "Zoë"}),
    ("list of strings", list[str], ["red", "blue"]),
    ("None", type(None), None),
    ("empty list", list[Order], []),
    ("empty string", str, ""),
]
SEEN = []  # tool results found in requests


class DummyLLM(BaseHTTPRequestHandler):
    """First request: ask for the tool. Second request: note the tool result, say 'done'."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2, "prompt_tokens": 1, "completion_tokens": 1,
                 "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}
        if self.path.endswith("/responses"):
            found = [i for i in body["input"] if i.get("type") == "function_call_output"]
            if found:
                SEEN.append(found[-1].get("output", "(no output key)"))
                out = {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                       "content": [{"type": "output_text", "text": "done", "annotations": []}]}
            else:
                out = {"type": "function_call", "id": "f1", "call_id": "c1", "name": "lookup", "arguments": "{}",
                       "status": "completed"}
            reply = {"id": "r1", "object": "response", "created_at": 1, "status": "completed", "model": "dummy",
                     "output": [out], "usage": usage, "tools": [], "tool_choice": "auto", "parallel_tool_calls": False}
        elif self.path.endswith("/chat/completions"):
            found = [m for m in body["messages"] if m["role"] == "tool"]
            message = {"role": "assistant", "content": "done"}
            if found:
                SEEN.append(found[-1].get("content", "(no content key)"))
            else:
                message = {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "lookup", "arguments": "{}"}}]}
            reply = {"id": "r1", "object": "chat.completion", "created": 1, "model": "dummy", "usage": usage,
                     "choices": [{"index": 0, "message": message, "finish_reason": "stop" if found else "tool_calls"}]}
        else:  # Anthropic /v1/messages
            last = body["messages"][-1]["content"]
            found = [b for b in last if isinstance(b, dict) and b["type"] == "tool_result"]
            block = {"type": "text", "text": "done"}
            if found:
                SEEN.append(found[-1].get("content", "(no content key)"))
            else:
                block = {"type": "tool_use", "id": "toolu_1", "name": "lookup", "input": {}}
            reply = {"id": "r1", "type": "message", "role": "assistant", "model": "dummy", "content": [block],
                     "stop_reason": "end_turn" if found else "tool_use", "usage": usage}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_tool(annotation, value):
    def lookup():
        """Look something up."""
        return value
    lookup.__annotations__ = {} if annotation is None else {"return": annotation}
    return lookup


def langchain(fn, base, api):
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    if api == "anthropic":
        from langchain_anthropic import ChatAnthropic
        model = ChatAnthropic(model="claude-dummy", base_url=base, max_tokens=50)
    else:
        from langchain_openai import ChatOpenAI
        model = ChatOpenAI(model="dummy", base_url=base + "/v1", use_responses_api=api == "responses")
    create_agent(model, tools=[tool(fn)]).invoke({"messages": [("user", "go")]})


def openai_agents(fn, base, api, servers=()):
    from agents import Agent, OpenAIChatCompletionsModel, OpenAIResponsesModel, Runner, function_tool
    from openai import AsyncOpenAI
    kind = OpenAIChatCompletionsModel if api == "chat" else OpenAIResponsesModel
    model = kind(model="dummy", openai_client=AsyncOpenAI(base_url=base + "/v1"))
    agent = Agent(name="a", model=model, tools=[function_tool(fn)] if fn else [], mcp_servers=list(servers))
    return Runner.run(agent, "go")


def pydantic_ai(fn, base, api):
    from pydantic_ai import Agent
    if api == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel
        from pydantic_ai.providers.anthropic import AnthropicProvider
        model = AnthropicModel("claude-dummy", provider=AnthropicProvider(api_key="dummy", base_url=base))
    else:
        from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
        from pydantic_ai.providers.openai import OpenAIProvider
        kind = OpenAIChatModel if api == "chat" else OpenAIResponsesModel
        model = kind("dummy", provider=OpenAIProvider(base_url=base + "/v1", api_key="dummy"))
    return Agent(model, tools=[fn]).run("go")


async def with_mcp(fn, base, client):
    """Real MCP server over HTTP on loopback; `client` decides who reads the result."""
    import uvicorn
    from mcp.server.mcpserver import MCPServer
    server = MCPServer("demo", log_level="ERROR")
    server.tool()(fn)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    web = uvicorn.Server(uvicorn.Config(server.streamable_http_app(), host="127.0.0.1", port=port, log_level="error"))
    task = asyncio.create_task(web.serve())
    while not web.started:
        await asyncio.sleep(0.01)
    url = f"http://127.0.0.1:{port}/mcp"
    try:
        if client == "raw":
            from mcp import Client
            async with Client(url) as c:
                r = (await c.call_tool("lookup", {})).model_dump(mode="json", by_alias=True, exclude_none=True)
            SEEN.append({"content": [b.get("text", b) for b in r["content"]],
                         "structuredContent": r.get("structuredContent", "(absent)")})
        else:
            from agents.mcp import MCPServerStreamableHttp
            async with MCPServerStreamableHttp(params={"url": url}) as s:
                await openai_agents(None, base, "responses", [s])
    finally:
        web.should_exit = True
        await task


RUNS = [  # label, packages to report, function(tool, base_url)
    ("langchain, OpenAI chat", "langchain-core", lambda f, b: langchain(f, b, "chat")),
    ("langchain, OpenAI responses", "langchain-openai", lambda f, b: langchain(f, b, "responses")),
    ("langchain, Anthropic", "langchain-anthropic", lambda f, b: langchain(f, b, "anthropic")),
    ("openai-agents, responses", "openai-agents", lambda f, b: asyncio.run(openai_agents(f, b, "responses"))),
    ("openai-agents, chat", "openai-agents", lambda f, b: asyncio.run(openai_agents(f, b, "chat"))),
    ("pydantic-ai, OpenAI responses", "pydantic-ai-slim", lambda f, b: asyncio.run(pydantic_ai(f, b, "responses"))),
    ("pydantic-ai, OpenAI chat", "pydantic-ai-slim", lambda f, b: asyncio.run(pydantic_ai(f, b, "chat"))),
    ("pydantic-ai, Anthropic", "pydantic-ai-slim", lambda f, b: asyncio.run(pydantic_ai(f, b, "anthropic"))),
    ("mcp result", "mcp", lambda f, b: asyncio.run(with_mcp(f, b, "raw"))),
    ("mcp result, no annotation", "mcp", lambda f, b: asyncio.run(with_mcp(f, b, "raw"))),
    ("mcp -> openai-agents", "openai-agents", lambda f, b: asyncio.run(with_mcp(f, b, "agents"))),
]


def verdict(got, value):
    """json, python (= str(value)), text, N blocks, or EMPTY."""
    if got in ("", []):
        return "EMPTY"
    if isinstance(got, dict):
        return "result"
    if isinstance(got, list):
        return f"{len(got)} block" + "s" * (len(got) > 1)
    try:
        json.loads(got)
        return "json"
    except ValueError:
        return "python" if got == str(value) else "text"


def main():
    logging.disable(logging.CRITICAL)
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    llm = ThreadingHTTPServer(("127.0.0.1", 0), DummyLLM)
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{llm.server_port}"
    for label, package, run in RUNS:
        if only not in label:
            continue
        try:
            print(f"\n== {label} ({package} {version(package)})")
        except Exception:
            print(f"\n== {label}: {package} not installed, skipped")
            continue
        for name, annotation, value in CASES:
            SEEN.clear()
            try:
                run(make_tool(None if "no annotation" in label else annotation, value), base)
                got = SEEN[-1] if SEEN else "(no second request)"
            except ImportError as e:
                print("  skipped:", e)
                break
            except Exception as e:
                while getattr(e, "exceptions", None):
                    e = e.exceptions[0]
                got = f"(crashed: {type(e).__name__}: {str(e)[:150]})"
            shown = got if isinstance(got, str) and got else json.dumps(got, ensure_ascii=False)
            if got == []:
                shown = "[]   (a list with no text parts in it, not the text \"[]\")"
            print(f"  {name:16} {verdict(got, value):9} {shown}")


if __name__ == "__main__":
    main()

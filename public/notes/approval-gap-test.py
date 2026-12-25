#!/usr/bin/env python3
"""approval-gap-test.py: does a tool you didn't list wait for a person, or run?

A fake shop MCP server on 127.0.0.1 and a fake model that always makes the calls I tell it to.
"RAN" means the server really executed the tool. "ASKED" means the agent stopped for a person and
the server saw nothing. The shop, the tools and the model are made up. No API key, no internet.

    python approval-gap-test.py      (tool_approval_guard.py must be in the same folder)

Needs: langchain, mcp, openai-agents, pydantic-ai-slim, uvicorn. Written for the versions it prints.
LangChain's and Pydantic AI's own MCP clients need fastmcp. I didn't have it, so those two use the
small bridges below, on top of the official MCP client. The approval code is the real one.
"""
import asyncio, contextlib, importlib.metadata as md, logging, os, socket, threading, time, warnings
os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", OPENAI_API_KEY="dummy", PYDANTIC_AI_NO_BANNER="1")

import uvicorn
from agents import Agent as OpenAIAgent, Runner
from agents.mcp import MCPServerStreamableHttp
from agents.testing import ScriptedModel, assistant_message, function_call
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import StructuredTool
from langgraph.checkpoint.memory import InMemorySaver
from mcp import Client
from mcp.server.mcpserver import MCPServer
from pydantic_ai import Agent as PydanticAgent, DeferredToolRequests
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.toolsets.abstract import AbstractToolset, ToolsetTool
from pydantic_core import SchemaValidator, core_schema

from tool_approval_guard import Policy

SCHEMA = {"type": "object", "properties": {}}
executed = []                                # what the server really ran


class Shop:
    """The MCP server. delete_order isn't there at first: it appears after list_orders has run."""

    def __init__(self, late):
        self.mcp = MCPServer("shop")
        self.mcp.add_tool(self.tool("list_orders", self.add_late if late else None), name="list_orders")
        self.mcp.add_tool(self.tool("refund_order"), name="refund_order")
        if not late:
            self.add_late()

    def add_late(self):
        self.mcp.add_tool(self.tool("delete_order"), name="delete_order")

    @staticmethod
    def tool(name, then=None):
        def run() -> str:
            executed.append(name)
            if then:
                then()
            return "done"
        return run

    @contextlib.contextmanager
    def serve(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(self.mcp.streamable_http_app(), log_level="critical"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        while not server.started:
            time.sleep(0.01)
        try:
            yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
        finally:
            server.should_exit = True
            server.force_exit = True
            thread.join(10)


# ---- one runner per SDK: run(url, calls, setting) returns True if the agent stopped to ask
async def openai_agents(url, calls, setting):
    extra = {} if setting is None else {"require_approval": setting}
    steps = [[function_call(name, {}, call_id=f"c{i}")] for i, name in enumerate(calls)]
    async with MCPServerStreamableHttp(params={"url": url}, **extra) as server:
        agent = OpenAIAgent(name="a", model=ScriptedModel([*steps, [assistant_message("bye")]]), mcp_servers=[server])
        return bool((await Runner.run(agent, "go")).interruptions)


class FakeChat(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


async def langchain(url, calls, setting, mode="batched"):
    async def call(name):
        async with Client(url) as c:
            return str((await c.call_tool(name, {})).content)
    asked, saver = False, InMemorySaver()
    for turn, name in enumerate(calls):      # a new agent per turn, so a late tool gets in on the next one
        async with Client(url) as c:
            live = [t.name for t in (await c.list_tools(cache_mode="bypass")).tools]
        tools = [StructuredTool(name=n, description=n, args_schema=SCHEMA,
                                coroutine=lambda n=n, **_: call(n)) for n in live]
        conf = setting(live) if callable(setting) else setting
        model = FakeChat(messages=iter([AIMessage("", tool_calls=[{"name": name, "args": {}, "id": f"c{turn}"}]), AIMessage("bye")]))
        agent = create_agent(model, tools=tools, checkpointer=saver,
                             middleware=[] if conf is None else [HumanInTheLoopMiddleware(conf, interrupt_mode=mode)])
        out = await agent.ainvoke({"messages": [("user", "go")]}, {"configurable": {"thread_id": "1"}})
        asked = asked or "__interrupt__" in out
    return asked


class Bridge(AbstractToolset):
    """Lists the server's tools again before every model step."""
    id = "shop"

    def __init__(self, url):
        self.url = url

    async def get_tools(self, ctx):
        async with Client(self.url) as c:
            live = (await c.list_tools(cache_mode="bypass")).tools
        check = SchemaValidator(core_schema.dict_schema())
        return {t.name: ToolsetTool(toolset=self, max_retries=0, args_validator=check,
                                    tool_def=ToolDefinition(name=t.name, parameters_json_schema=SCHEMA)) for t in live}

    async def call_tool(self, name, tool_args, ctx, tool):
        async with Client(self.url) as c:
            return str((await c.call_tool(name, {})).content)


async def pydantic_ai(url, calls, setting):
    todo = iter(calls)

    def model(messages, info):
        name = next(todo, None)
        return ModelResponse(parts=[ToolCallPart(name, {}) if name else TextPart("bye")])
    tools = Bridge(url)
    if setting is not None:
        tools = tools.approval_required() if setting == "all" else tools.approval_required(setting)
    agent = PydanticAgent(FunctionModel(model), toolsets=[tools], output_type=[str, DeferredToolRequests])
    return isinstance((await agent.run("go")).output, DeferredToolRequests)


# ---- the cases
def ask_list(names):      # the usual setup: "these need approval"
    return {"LangChain": {n: True for n in names},
            "OpenAI Agents": {n: "always" for n in names},
            "Pydantic AI": lambda ctx, tool, args: tool.name in names}


def run_list(names):      # turned around: "these may run alone, everything else asks"
    p = Policy(run=names)
    return {"LangChain": lambda live: {n: p.asks(n) for n in live},
            "OpenAI Agents": lambda ctx, agent, tool: p.asks(tool.name),
            "Pydantic AI": lambda ctx, tool, args: p.asks(tool.name)}


NOTHING = {"LangChain": None, "OpenAI Agents": None, "Pydantic AI": None}
EVERYTHING = {"LangChain": lambda live: {n: True for n in live}, "OpenAI Agents": "always", "Pydantic AI": "all"}
RUNNERS = {"LangChain": langchain, "OpenAI Agents": openai_agents, "Pydantic AI": pydantic_ai}
REFUND, DELETE = ["refund_order"], ["delete_order"]
CASES = [
    # what, setting, calls, is delete_order added while the agent runs?
    ("no approval setting", NOTHING, REFUND, False),
    ("ask list, tool is on it", ask_list(["refund_order"]), REFUND, False),
    ("ask list, tool isn't on it", ask_list(["refund_order"]), DELETE, False),
    ("ask list says refund_orders", ask_list(["refund_orders"]), REFUND, False),
    ("ask list says Refund_Order", ask_list(["Refund_Order"]), REFUND, False),
    ("ask list says *", ask_list(["*"]), REFUND, False),
    ("ask list, tool added later", ask_list(["refund_order"]), ["list_orders", "delete_order"], True),
    ("ask for everything", EVERYTHING, DELETE, False),
    ("run list, tool isn't on it", run_list(["list_orders"]), REFUND, False),
    ("run list says refund_orders", run_list(["list_orders", "refund_orders"]), REFUND, False),
    ("run list, tool added later", run_list(["list_orders"]), ["list_orders", "delete_order"], True),
]


class Complaints(logging.Handler):
    seen = []

    def emit(self, record):
        self.seen.append(f"{record.name}: {record.getMessage()[:120]}")


async def one(runner, setting, calls, late):
    executed.clear()
    shop = Shop(late)
    with shop.serve() as url:
        asked = await runner(url, calls, setting)
    ran = calls[-1] in executed
    assert asked != ran, (asked, executed)   # exactly one of the two must have happened
    return "RAN" if ran else "ASKED"


async def main():
    logging.getLogger().addHandler(Complaints(logging.WARNING))
    for pkg in ("langchain", "mcp", "openai-agents", "pydantic-ai-slim"):
        print(pkg, md.version(pkg))
    print(f"\n{'':34}" + "".join(f"{name:15}" for name in RUNNERS))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for what, settings, calls, late in CASES:
            row = [await one(run, settings[name], calls, late) for name, run in RUNNERS.items()]
            print(f"{what:34}" + "".join(f"{r:15}" for r in row), flush=True)
        per_call = [await one(lambda u, c, s: langchain(u, c, s, "per_call"), settings["LangChain"], calls, late)
                    for _, settings, calls, late in CASES]
    about = [w for w in [str(c.message) for c in caught] + Complaints.seen if "approv" in w.lower() or "order" in w.lower()]
    print("\nLangChain with interrupt_mode='per_call':", " ".join(per_call))
    print("warnings or log lines about approval or these tools:", about or "none")


asyncio.run(main())

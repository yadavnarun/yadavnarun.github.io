#!/usr/bin/env python3
"""duplicate_tool_table.py: two tools with the same name. Which description is sent, and which one runs?

    python duplicate_tool_table.py                 every setup it can import
    python duplicate_tool_table.py openai          only rows whose name contains "openai"
    python duplicate_tool_table.py --csv out.csv   also save the rows

A dummy model server on 127.0.0.1 notes the request and always answers with one call to update_order. The two
tools and the MCP servers are made up and run on 127.0.0.1 too. No API key, no real model, no internet.
Every row runs twice, with the two tools swapped, so you can see if the order decides.

Looks for: anthropic, google-genai, langchain + langchain-openai + langgraph, litellm, livekit-agents,
mcp 2.x + uvicorn, openai, openai-agents, pydantic-ai. Anything missing is skipped.
Python 3.11+. Written for the versions it prints.
"""
import asyncio, contextlib, csv, json, logging, os, sys, threading, time, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version

for name in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL", "GOOGLE_GEMINI_BASE_URL", "GOOGLE_GENAI_USE_VERTEXAI",
             "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(name, None)
os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                  PYDANTIC_AI_NO_BANNER="1", NO_PROXY="127.0.0.1", OPENAI_API_KEY="dummy", LITELLM_LOCAL_MODEL_COST_MAP="True",
                  LITELLM_LOCAL_ANTHROPIC_BETA_HEADERS="True")

NAME = "update_order"
TEXT = {"preview": "Show what would change in an order. Saves nothing.", "save": "Save the changes to an order."}
SENT, RAN, LOGS = [], [], []


def make(which):
    """A plain function called update_order. The two differ in description, one parameter and what they do."""
    if which == "preview":
        def update_order(order_id: str) -> str:
            RAN.append("preview")
            return "preview ran"
    else:
        def update_order(order_id: str, notify: bool = False) -> str:
            RAN.append("save")
            return "save ran"
    update_order.__doc__ = TEXT[which]
    return update_order


class DummyLLM(BaseHTTPRequestHandler):
    """First answer: call update_order. Second answer: done."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        first = not SENT
        SENT.append(body)
        args, kind = {"order_id": "AC-1042"}, "application/json"
        if self.path.endswith("/responses"):
            item = ({"type": "function_call", "id": "f", "call_id": "c1", "name": NAME, "arguments": json.dumps(args),
                     "status": "completed"} if first else
                    {"type": "message", "id": "m", "role": "assistant", "status": "completed",
                     "content": [{"type": "output_text", "text": "done", "annotations": []}]})
            reply = {"id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "dummy",
                     "output": [item], "tools": [], "tool_choice": "auto", "parallel_tool_calls": False}
        elif "generateContent" in self.path:
            part = {"functionCall": {"name": NAME, "args": args}} if first else {"text": "done"}
            reply = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        elif "/messages" in self.path:
            block = ({"type": "tool_use", "id": "toolu_1", "name": NAME, "input": args} if first else
                     {"type": "text", "text": "done"})
            reply = {"id": "m", "type": "message", "role": "assistant", "model": "dummy", "content": [block],
                     "stop_reason": "tool_use" if first else "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}
        else:
            call = {"index": 0, "id": "c1", "type": "function", "function": {"name": NAME, "arguments": json.dumps(args)}}
            message = {"role": "assistant", "content": None, "tool_calls": [call]} if first else {"role": "assistant", "content": "done"}
            stop = "tool_calls" if first else "stop"
            reply = {"id": "c", "object": "chat.completion", "created": 1, "model": "dummy",
                     "choices": [{"index": 0, "message": message, "finish_reason": stop}]}
            if body.get("stream"):
                reply["object"], kind = "chat.completion.chunk", "text/event-stream"
                reply["choices"] = [{"index": 0, "delta": message, "finish_reason": stop}]
        data = json.dumps(reply)
        if kind == "text/event-stream":
            data = f"data: {data}\n\ndata: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data.encode())


# ---------------------------------------------------------------- MCP servers on 127.0.0.1
@contextlib.contextmanager
def serve(app):
    import socket
    import uvicorn
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app.streamable_http_app(), log_level="critical"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
    finally:
        server.should_exit = server.force_exit = True
        thread.join(10)


def mcp_app(which, name=None):
    from mcp.server.mcpserver import MCPServer
    app = MCPServer(name or f"{which}-server", log_level="WARNING")
    app.tool()(make(which))
    return app


def proxy_app(order, route):
    """One server that lists the same name twice and runs the first (or last) match, like a careless proxy."""
    from mcp import types
    from mcp.server.lowlevel import Server
    text = {"type": "string"}
    props = {"preview": {"order_id": text}, "save": {"order_id": text, "notify": {"type": "boolean"}}}

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[types.Tool(name=NAME, description=TEXT[w], input_schema={
            "type": "object", "properties": props[w], "required": ["order_id"]}) for w in order])

    async def call_tool(ctx, params):
        RAN.append(order[route])
        return types.CallToolResult(content=[types.TextContent(type="text", text=f"{order[route]} ran")])
    return Server("proxy", on_list_tools=list_tools, on_call_tool=call_tool)


@contextlib.asynccontextmanager
async def session(url):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    async with streamable_http_client(url) as streams, ClientSession(*streams[:2]) as s:
        await s.initialize()
        yield s


# ---------------------------------------------------------------- your own functions
def chat_model(base):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="dummy", base_url=base + "/v1", max_retries=0)


def anthropic_runner(order, base):
    from anthropic import Anthropic, beta_tool
    Anthropic(api_key="dummy", base_url=base).beta.messages.tool_runner(
        model="dummy", max_tokens=50, tools=[beta_tool(make(w)) for w in order],
        messages=[{"role": "user", "content": "go"}]).until_done()


def google_functions(order, base):
    from google import genai
    client = genai.Client(api_key="dummy", vertexai=False, http_options={"base_url": base})
    client.models.generate_content(model="dummy", contents="go", config={"tools": [make(w) for w in order]})


def langchain_agent(order, base):
    from langchain.agents import create_agent
    create_agent(chat_model(base), tools=[make(w) for w in order]).invoke({"messages": [("user", "go")]})


def langchain_picked(order, base):
    """Middleware picks the first tool by hand for this user. Both are registered, as LangChain asks for."""
    from langchain.agents import create_agent
    from langchain.agents.middleware import wrap_model_call
    from langchain_core.tools import tool
    tools = [tool(make(w)) for w in order]

    @wrap_model_call
    def only_the_first(request, handler):
        return handler(request.override(tools=[tools[0]]))
    create_agent(chat_model(base), tools=tools, middleware=[only_the_first]).invoke({"messages": [("user", "go")]})


def langgraph_toolnode(order, base):
    from langchain_core.tools import tool
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode, tools_condition
    tools = [tool(make(w)) for w in order]
    model = chat_model(base).bind_tools(tools)
    graph = StateGraph(MessagesState)
    graph.add_node("model", lambda s: {"messages": [model.invoke(s["messages"])]})
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")
    graph.compile().invoke({"messages": [("user", "go")]})


def as_json(order, anthropic=False):
    """The two tools as plain API JSON, for the setups where you write the loop yourself."""
    text = {"type": "string"}
    props = {"preview": {"order_id": text}, "save": {"order_id": text, "notify": {"type": "boolean"}}}
    for w in order:
        schema = {"type": "object", "properties": props[w], "required": ["order_id"]}
        yield {"name": NAME, "description": TEXT[w], "input_schema" if anthropic else "parameters": schema}


def raw_chat(order, base):
    from openai import OpenAI
    OpenAI(base_url=base + "/v1", max_retries=0).chat.completions.create(
        model="dummy", messages=[{"role": "user", "content": "go"}],
        tools=[{"type": "function", "function": t} for t in as_json(order)])


def raw_responses(order, base):
    from openai import OpenAI
    OpenAI(base_url=base + "/v1", max_retries=0).responses.create(
        model="dummy", input="go", tools=[{"type": "function", "strict": False, **t} for t in as_json(order)])


def raw_anthropic(order, base):
    from anthropic import Anthropic
    Anthropic(api_key="dummy", base_url=base, max_retries=0).messages.create(
        model="dummy", max_tokens=50, messages=[{"role": "user", "content": "go"}], tools=list(as_json(order, True)))


def litellm_to(model, path):
    def run(order, base):
        import litellm
        litellm.completion(model=model, api_base=base + path, api_key="dummy", messages=[{"role": "user", "content": "go"}],
                           max_tokens=50, tools=[{"type": "function", "function": t} for t in as_json(order)])
    return run


def livekit_session(order, base):
    from livekit.agents import Agent, AgentSession, inference, llm

    async def go():
        model = inference.LLM("dummy", base_url=base + "/v1", api_key="dummy", api_secret="dummy" * 8)
        async with AgentSession(llm=model) as s:
            await s.start(Agent(instructions="x", tools=[llm.function_tool(make(w)) for w in order]))
            await s.run(user_input="go")
        await model.aclose()
    asyncio.run(go())


def agents_model(base):
    from agents import OpenAIResponsesModel
    from openai import AsyncOpenAI
    return OpenAIResponsesModel(model="dummy", openai_client=AsyncOpenAI(base_url=base + "/v1", max_retries=0))


def openai_agents(order, base, **config):
    from agents import Agent, RunConfig, Runner, function_tool
    agent = Agent(name="a", model=agents_model(base), tools=[function_tool(make(w)) for w in order])
    asyncio.run(Runner.run(agent, "go", run_config=RunConfig(**config)))


def openai_agents_strict(order, base):
    openai_agents(order, base, tool_name_collision_policy="error")


def pydantic_model(base):
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    return OpenAIChatModel("dummy", provider=OpenAIProvider(base_url=base + "/v1", api_key="dummy"))


def pydantic_agent(order, base):
    from pydantic_ai import Agent
    asyncio.run(Agent(pydantic_model(base), tools=[make(w) for w in order]).run("go"))


def pydantic_toolsets(order, base):
    from pydantic_ai import Agent, FunctionToolset
    asyncio.run(Agent(pydantic_model(base), toolsets=[FunctionToolset([make(w)], id=w) for w in order]).run("go"))


# ---------------------------------------------------------------- one MCP server, built with the SDK
def ask_server(app):
    """No model here: list the tools, then call the name once."""
    async def go(url):
        async with session(url) as s:
            tools = (await s.list_tools()).tools
            SENT.append({"tools": [{"name": t.name, "description": t.description} for t in tools]})
            await s.call_tool(NAME, {"order_id": "AC-1042"})
    with serve(app) as url:
        asyncio.run(go(url))


def mcp_decorator(order, base):
    from mcp.server.mcpserver import MCPServer
    app = MCPServer("shop")
    for w in order:
        app.tool()(make(w))
    ask_server(app)


def mcp_constructor(order, base):
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.tools import Tool
    ask_server(MCPServer("shop", tools=[Tool.from_function(make(w)) for w in order]))


# ---------------------------------------------------------------- several MCP servers in one client
def one_proxy(run, route=0):
    def inner(order, base):
        with serve(proxy_app(order, route)) as url:
            asyncio.run(run([url], base))
    return inner


def two_servers(run, **names):
    def inner(order, base):
        with serve(mcp_app(order[0], **names)) as one, serve(mcp_app(order[1], **names)) as two:
            asyncio.run(run([one, two], base))
    return inner


async def anthropic_mcp(urls, base):
    from anthropic import AsyncAnthropic
    from anthropic.lib.tools.mcp import async_mcp_tool
    async with contextlib.AsyncExitStack() as stack:
        tools = []
        for url in urls:
            s = await stack.enter_async_context(session(url))
            tools += [async_mcp_tool(t, s) for t in (await s.list_tools()).tools]
        await AsyncAnthropic(api_key="dummy", base_url=base).beta.messages.tool_runner(
            model="dummy", max_tokens=50, tools=tools, messages=[{"role": "user", "content": "go"}]).until_done()


async def google_mcp(urls, base):
    from google import genai
    async with contextlib.AsyncExitStack() as stack:
        sessions = [await stack.enter_async_context(session(url)) for url in urls]
        client = genai.Client(api_key="dummy", vertexai=False, http_options={"base_url": base})
        await client.aio.models.generate_content(model="dummy", contents="go", config={"tools": sessions})


def google_function_and_server(order, base):
    from google import genai

    async def go(url):
        async with session(url) as s:
            client = genai.Client(api_key="dummy", vertexai=False, http_options={"base_url": base})
            await client.aio.models.generate_content(model="dummy", contents="go", config={"tools": [make(order[0]), s]})
    with serve(mcp_app(order[1])) as url:
        asyncio.run(go(url))


def session_group(hook=None):
    async def run(urls, base):
        from mcp.client.session_group import ClientSessionGroup, StreamableHttpParameters
        async with ClientSessionGroup(component_name_hook=hook) as group:
            for url in urls:
                await group.connect_to_server(StreamableHttpParameters(url=url))
            SENT.append({"tools": [{"name": NAME, "description": t.description} for t in group.tools.values()]})
            await group.call_tool(next(iter(group.tools)), {"order_id": "AC-1042"})
    return run


def agents_mcp(own=None, **config):
    async def run(urls, base):
        from agents import Agent, Runner, function_tool
        from agents.mcp import MCPServerStreamableHttp
        async with contextlib.AsyncExitStack() as stack:
            servers = [await stack.enter_async_context(MCPServerStreamableHttp(name=f"s{i}", params={"url": u}))
                       for i, u in enumerate(urls)]
            tools = [function_tool(make(own))] if own else []
            await Runner.run(Agent(name="a", model=agents_model(base), tools=tools, mcp_servers=servers, mcp_config=config), "go")
    return run


def agents_function_and_server(order, base):
    """The first of the pair is your own function, the second one comes from an MCP server."""
    with serve(mcp_app(order[1])) as url:
        asyncio.run(agents_mcp(own=order[0])([url], base))


FUNCTIONS, ONE, TWO, MIXED = "functions", "one MCP server", "two MCP servers", "function + MCP server"
RUNS = [  # row, where the two tools live, package, function
    ("Anthropic SDK, messages.create", FUNCTIONS, "anthropic", raw_anthropic),
    ("Anthropic SDK, tool_runner", FUNCTIONS, "anthropic", anthropic_runner),
    ("google-genai, functions", FUNCTIONS, "google-genai", google_functions),
    ("LangChain create_agent", FUNCTIONS, "langchain", langchain_agent),
    ("LangChain create_agent, middleware picks", FUNCTIONS, "langchain", langchain_picked),
    ("LangGraph bind_tools + ToolNode", FUNCTIONS, "langgraph-prebuilt", langgraph_toolnode),
    ("LiteLLM completion, to OpenAI", FUNCTIONS, "litellm", litellm_to("openai/dummy", "/v1")),
    ("LiteLLM completion, to Anthropic", FUNCTIONS, "litellm", litellm_to("anthropic/dummy", "")),
    ("LiveKit Agents", FUNCTIONS, "livekit-agents", livekit_session),
    ("OpenAI Agents", FUNCTIONS, "openai-agents", openai_agents),
    ("OpenAI Agents, policy=error", FUNCTIONS, "openai-agents", openai_agents_strict),
    ("OpenAI SDK, chat.completions", FUNCTIONS, "openai", raw_chat),
    ("OpenAI SDK, responses", FUNCTIONS, "openai", raw_responses),
    ("Pydantic AI, tools=", FUNCTIONS, "pydantic-ai-slim", pydantic_agent),
    ("Pydantic AI, two toolsets", FUNCTIONS, "pydantic-ai-slim", pydantic_toolsets),
    ("MCP server, @tool() twice", ONE, "mcp", mcp_decorator),
    ("MCP server, MCPServer(tools=[...])", ONE, "mcp", mcp_constructor),
    ("Anthropic SDK, proxy runs first match", ONE, "anthropic", one_proxy(anthropic_mcp)),
    ("google-genai, proxy runs first match", ONE, "google-genai", one_proxy(google_mcp)),
    ("MCP ClientSessionGroup, proxy runs first match", ONE, "mcp", one_proxy(session_group())),
    ("OpenAI Agents, proxy runs first match", ONE, "openai-agents", one_proxy(agents_mcp())),
    ("OpenAI Agents, proxy runs last match", ONE, "openai-agents", one_proxy(agents_mcp(), route=-1)),
    ("Anthropic SDK, two servers", TWO, "anthropic", two_servers(anthropic_mcp)),
    ("google-genai, two servers", TWO, "google-genai", two_servers(google_mcp)),
    ("MCP ClientSessionGroup, two servers", TWO, "mcp", two_servers(session_group())),
    ("MCP ClientSessionGroup, hook, same serverInfo name", TWO, "mcp",
     two_servers(session_group(lambda name, info: f"{info.name}_{name}"), name="shop")),
    ("OpenAI Agents, two servers", TWO, "openai-agents", two_servers(agents_mcp())),
    ("google-genai, function and server", MIXED, "google-genai", google_function_and_server),
    ("OpenAI Agents, function and server", MIXED, "openai-agents", agents_function_and_server),
]


def find_tools(node):
    """Every description in the request that belongs to a tool called update_order (or ends with it)."""
    if isinstance(node, dict):
        if str(node.get("name", "")).endswith(NAME):
            return [next((w for w, t in TEXT.items() if t in (node.get("description") or "")), "?")]
        node = list(node.values())
    return [x for item in (node if isinstance(node, list) else []) for x in find_tools(item)]


class Note(logging.Handler):
    def emit(self, record):
        LOGS.append(f"{record.levelname} {record.name}: {record.getMessage()}")


def main():
    args = sys.argv[1:]
    out = args.pop(i + 1) if (i := args.index("--csv") if "--csv" in args else -1) >= 0 else None
    only = next((a for a in args if a != "--csv"), "").lower()
    llm = ThreadingHTTPServer(("127.0.0.1", 0), DummyLLM)
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    base, note, rows, used = f"http://127.0.0.1:{llm.server_port}", Note(logging.WARNING), [], {}
    for label, place, package, run in RUNS:
        if only not in label.lower():
            continue
        try:
            used[package] = version(package)
        except PackageNotFoundError:
            print(f"skipped {label}: {package} is not installed")
            continue
        for order in (("preview", "save"), ("save", "preview")):
            for box in (SENT, RAN, LOGS):
                box.clear()
            error = ""
            root = logging.getLogger()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    root.addHandler(note)
                    run(order, base)
                except ImportError as e:
                    print(f"skipped {label}: {e}")
                    break
                except (Exception, BaseExceptionGroup) as e:
                    while isinstance(e, BaseExceptionGroup) and len(e.exceptions) == 1:
                        e = e.exceptions[0]
                    error = f"{type(e).__name__}: {' '.join(str(e).split())}"
                finally:
                    root.removeHandler(note)
            said = [m for m in dict.fromkeys(LOGS) if "ool" in m] + [str(w.message) for w in caught if NAME in str(w.message)]
            sent, place_of = find_tools(SENT[0].get("tools")) if SENT else [], {w: n for w, n in zip(order, ("first", "second"))}
            match = "" if not RAN else "both sent" if len(sent) > 1 else "yes" if sent == RAN else "NO"
            rows.append({"setup": label, "where": place, "version": f"{package} {used[package]}",
                         "registered": " then ".join(order), "model_sees": " + ".join(sent) or "nothing sent",
                         "ran": " + ".join(RAN) or ("nothing" if error else "your loop decides"), "ran_position": place_of.get(RAN[0], "") if RAN else "",
                         "model_saw_what_ran": match,
                         "signal": "error" if error else "warning" if said else "silent", "message": error or " | ".join(said)})
    for n, row in enumerate(rows):
        if not n % 2:
            print(f"\n{row['setup']}  ({row['version']}, {row['where']})")
        print(f"  {row['registered']:18} model sees: {row['model_sees']:16} ran: {row['ran']:9}"
              f"{('(' + row['ran_position'] + ')') if row['ran_position'] else '':9}{row['signal']}"
              + ("  <-- the model saw the other one" if row["model_saw_what_ran"] == "NO" else ""))
        if row["message"] and not n % 2:
            print(f"      {row['message'][:230]}")
    print("\nPython", sys.version.split()[0], *(f"| {k} {v}" for k, v in used.items()))
    if out:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()

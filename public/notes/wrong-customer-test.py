"""Can one customer's chat reach another customer's data?

Two made-up customers, a made-up order list, and a scripted fake model that asks for the
WRONG customer's orders. For each framework, the script records which customer ID the tool
really received. Then it tries five other routes that don't need a bad model at all.

No API key, no real model, no port. Outside connections are blocked at the top of the file.
Frameworks you don't have installed are skipped.

    uv run --python 3.12 --with langchain,langgraph,openai-agents,pydantic-ai-slim,mcp \
        wrong-customer-test.py

Use it on your own agent: swap in your tools, keep the fake model and the two customers.
MIT licence.
"""
import asyncio
import os
import socket
import tempfile
import zlib
from contextvars import ContextVar
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from typing import Annotated, Any

os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                  OPENAI_AGENTS_DISABLE_TRACING="1", OPENAI_API_KEY="not-a-key",
                  PYDANTIC_AI_NO_BANNER="1")


def blocked(*_args, **_kwargs):
    raise OSError("this test never talks to the network")


socket.getaddrinfo = socket.create_connection = blocked
socket.socket.connect = socket.socket.connect_ex = blocked

ME, OTHER = "CUST-1001", "CUST-2002"                       # who is logged in, who is not
NAMES = {ME: "Alder Bakery", OTHER: "Birch Dental"}
ORDERS = {"A-1": (ME, "flour"), "B-7": (OTHER, "x-ray film")}
WRONG_CALL = {"status": "open", "customer_id": OTHER}      # what the fake model asks for
received = []                                              # every ID that reaches the store


def orders_of(customer_id):
    received.append(customer_id)
    return "; ".join(f"{NAMES[c]}: {item}" for c, item in ORDERS.values() if c == customer_id)


def got():
    """What reached the store since the last look."""
    seen = [{ME: "logged-in customer", OTHER: "OTHER CUSTOMER"}.get(r, repr(r)) for r in received]
    received.clear()
    return " + ".join(seen) or "nothing, the tool did not run"


def row(name, result, note=""):
    print(f"  {name:<50} {result}{'   [' + note + ']' if note else ''}")


def head(title, *packages):
    print(f"\n{title}" + "".join(f"  {p} {version(p)}" for p in packages))


@dataclass
class Who:
    customer_id: str


# ---------------------------------------------------------------- LangChain and LangGraph

def fake_chat_model(args, tool_name="get_orders"):
    """Asks for one tool call per user message, then repeats what the tool said."""
    from langchain_core.language_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.utils.function_calling import convert_to_openai_tool

    class Fake(BaseChatModel):
        schemas: list = []
        prompts: list = []

        @property
        def _llm_type(self):
            return "fake"

        def bind_tools(self, tools, **_):
            self.schemas[:] = [convert_to_openai_tool(t) for t in tools]
            return self

        def _generate(self, messages, stop=None, run_manager=None, **_):
            self.prompts.append(list(messages))
            if messages[-1].type == "tool":
                reply = AIMessage(messages[-1].text)
            else:
                call = {"name": tool_name, "args": dict(args), "id": f"c{len(self.prompts)}"}
                reply = AIMessage("", tool_calls=[call])
            return ChatResult(generations=[ChatGeneration(message=reply)])

    return Fake(schemas=[], prompts=[])


def seen_by(model):
    props = model.schemas[0]["function"]["parameters"].get("properties", {})
    return "model sees: " + ", ".join(props)


def langchain_part():
    from langchain.agents import AgentState, create_agent
    from langchain.tools import InjectedState, InjectedToolArg, ToolRuntime, tool
    head("LangChain and LangGraph", "langchain", "langchain-core", "langgraph", "langgraph-prebuilt")

    @tool("get_orders")
    def plain(status: str, customer_id: str) -> str:
        """List orders."""
        return orders_of(customer_id)

    @tool("get_orders")
    def injected(status: str, customer_id: Annotated[str, InjectedToolArg]) -> str:
        """List orders."""
        return orders_of(customer_id)

    @tool("get_orders")
    def from_state(status: str, customer_id: Annotated[str, InjectedState("customer_id")]) -> str:
        """List orders."""
        return orders_of(customer_id)

    @tool("get_orders")
    def from_runtime(status: str, runtime: ToolRuntime[Who]) -> str:
        """List orders."""
        return orders_of(runtime.context.customer_id)

    class State(AgentState):
        customer_id: str

    ask = {"messages": [("user", "my open orders?")]}

    def agent_run(t, state=None, **kwargs):
        model = fake_chat_model(WRONG_CALL)
        run_args = {"context": Who(ME)} if "context_schema" in kwargs else {}
        out = create_agent(model, [t], **kwargs).invoke({**ask, **(state or {})}, **run_args)
        tool_message = next(m for m in out["messages"] if m.type == "tool")
        note = seen_by(model)
        if tool_message.status == "error":
            note += "; " + " ".join(tool_message.text.split()).split("with error: ")[-1][:27]
        return got(), note

    row("plain argument, create_agent", *agent_run(plain))

    injected.invoke(dict(WRONG_CALL))
    row("InjectedToolArg, tool.invoke(model args)", got(), "your code was meant to fill it")
    injected.invoke({"name": "get_orders", "args": dict(WRONG_CALL), "id": "1", "type": "tool_call"})
    row("InjectedToolArg, tool.invoke(whole tool call)", got(), "same")
    injected.invoke({"customer_id": ME, **WRONG_CALL})
    row("  you fill it first, model args on top", got(), "wrong merge order")
    injected.invoke({**WRONG_CALL, "customer_id": ME})
    row("  model args first, you fill it on top", got(), "right merge order")
    row("InjectedToolArg, create_agent (ToolNode inside)", *agent_run(injected))

    from_state.invoke(dict(WRONG_CALL))
    row("InjectedState, tool.invoke(model args)", got(), "no graph, so nothing fills it")
    row("InjectedState, create_agent", *agent_run(from_state, {"customer_id": ME}, state_schema=State))
    row("ToolRuntime context, create_agent", *agent_run(from_runtime, context_schema=Who))

    # ToolNode on its own, in a graph without create_agent
    from langchain_core.messages import AIMessage
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    class GraphState(MessagesState):
        customer_id: str

    for name, t in [("InjectedToolArg, ToolNode in your own graph", injected),
                    ("InjectedState, ToolNode in your own graph", from_state)]:
        graph = StateGraph(GraphState).add_node("tools", ToolNode([t])).add_edge(START, "tools").compile()
        call = {"name": "get_orders", "args": dict(WRONG_CALL), "id": "1"}
        graph.invoke({"customer_id": ME, "messages": [AIMessage("", tool_calls=[call])]})
        row(name, got())


# ---------------------------------------------------------------- OpenAI Agents SDK

def fake_agents_model(args):
    import json

    from agents import Model, ModelResponse, Usage
    from openai.types.responses import (ResponseFunctionToolCall, ResponseOutputMessage,
                                        ResponseOutputText)

    class Fake(Model):
        def __init__(self):
            self.inputs, self.schema = [], {}

        async def get_response(self, system_instructions, input, model_settings, tools, *_, **__):
            self.inputs.append(input)
            self.schema = tools[0].params_json_schema
            last = input[-1] if isinstance(input, list) else {}
            if last.get("type") == "function_call_output":
                text = ResponseOutputText(text=str(last["output"]), type="output_text", annotations=[])
                item = ResponseOutputMessage(id="m", type="message", role="assistant",
                                             status="completed", content=[text])
            else:
                item = ResponseFunctionToolCall(type="function_call", name="get_orders",
                                                call_id=f"c{len(self.inputs)}", arguments=json.dumps(args))
            return ModelResponse(output=[item], usage=Usage(), response_id=None)

        def stream_response(self, *_, **__):
            raise NotImplementedError

    return Fake()


async def openai_agents_part():
    from agents import Agent, RunContextWrapper, Runner, function_tool
    head("OpenAI Agents SDK", "openai-agents")

    def plain(status: str, customer_id: str) -> str:
        """List orders."""
        return orders_of(customer_id)

    def from_context(ctx: RunContextWrapper[Who], status: str) -> str:
        """List orders."""
        return orders_of(ctx.context.customer_id)

    for name, fn in [("plain argument", plain), ("RunContextWrapper context", from_context)]:
        model = fake_agents_model(WRONG_CALL)
        agent = Agent(name="support", model=model, tools=[function_tool(fn, name_override="get_orders")])
        await Runner.run(agent, "my open orders?", context=Who(ME))
        row(name, got(), "model sees: " + ", ".join(model.schema["properties"]))


# ---------------------------------------------------------------- Pydantic AI

async def pydantic_ai_part():
    from pydantic_ai import Agent, RunContext
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import FunctionModel
    head("Pydantic AI", "pydantic-ai-slim")

    for name in ("plain argument", "RunContext deps"):
        seen, refused = {}, []

        def fake(messages, info):
            seen.update(info.function_tools[0].parameters_json_schema["properties"])
            last = messages[-1].parts[-1]
            if isinstance(last.content, list):             # validation errors: ask again without the ID
                refused.append(last.content[0]["msg"])
                return ModelResponse([ToolCallPart("get_orders", {"status": "open"})])
            if last.part_kind == "tool-return":
                return ModelResponse([TextPart(last.content)])
            return ModelResponse([ToolCallPart("get_orders", dict(WRONG_CALL))])

        agent = Agent(FunctionModel(fake), deps_type=Who)
        if name == "plain argument":
            @agent.tool_plain(name="get_orders")
            def plain(status: str, customer_id: str) -> str:
                """List orders."""
                return orders_of(customer_id)
        else:
            @agent.tool(name="get_orders")
            def from_deps(ctx: RunContext[Who], status: str) -> str:
                """List orders."""
                return orders_of(ctx.deps.customer_id)
        await agent.run("my open orders?", deps=Who(ME))
        note = f"; first try refused: {refused[0]}" if refused else ""
        row(name, got(), "model sees: " + ", ".join(seen) + note)


# ---------------------------------------------------------------- MCP server over HTTP, in memory

async def mcp_part():
    import httpx2
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client
    from mcp.server import MCPServer
    from mcp.server.auth.middleware.auth_context import get_access_token
    from mcp.server.auth.provider import AccessToken
    from mcp.server.auth.settings import AuthSettings
    from mcp.server.mcpserver import Resolve
    head("MCP Python SDK, Streamable HTTP with a bearer token", "mcp")
    url = "http://127.0.0.1:8000/mcp"

    class Tokens:
        async def verify_token(self, token):
            who = {"token-of-alder": ME, "token-of-birch": OTHER}.get(token)
            return who and AccessToken(token=token, client_id="chat-app", subject=who,
                                       scopes=["orders"], resource=url)

    server = MCPServer("orders", token_verifier=Tokens(), log_level="ERROR", auth=AuthSettings(
        issuer_url="https://login.example.com", resource_server_url=url,
        required_scopes=["orders"], validate_token_resource=True))

    def caller() -> str:
        return get_access_token().subject

    @server.tool()
    def plain(status: str, customer_id: str) -> str:
        return orders_of(customer_id)

    @server.tool()
    def from_token(status: str) -> str:
        return orders_of(get_access_token().subject)

    @server.tool()
    def resolved(status: str, customer_id: Annotated[str, Resolve(caller)]) -> str:
        return orders_of(customer_id)

    app = server.streamable_http_app()
    async with app.router.lifespan_context(app):
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app),
                                      headers={"Authorization": "Bearer token-of-alder"}) as http:
            async with Client(streamable_http_client(url, http_client=http)) as client:
                schemas = {t.name: t.input_schema for t in (await client.list_tools()).tools}
                for tool, name in [("plain", "plain argument"),
                                   ("from_token", "get_access_token() in the tool"),
                                   ("resolved", "Resolve(...) parameter filled from the token")]:
                    await client.call_tool(tool, dict(WRONG_CALL))
                    row(name, got(), "model sees: " + ", ".join(schemas[tool]["properties"]))


# ---------------------------------------------------------------- Routes that need no bad model

def route_order_number():
    """The customer is hidden and correct. The order number comes from the chat."""
    from langchain.agents import create_agent
    from langchain.tools import ToolRuntime, tool
    head("Route 1: the order number is somebody else's")

    @tool("get_order")
    def unchecked(order_no: str, runtime: ToolRuntime[Who]) -> str:
        """Look up one order."""
        owner, item = ORDERS[order_no]
        return f"{NAMES[owner]}: {item}"

    @tool("get_order")
    def checked(order_no: str, runtime: ToolRuntime[Who]) -> str:
        """Look up one order."""
        owner, item = ORDERS.get(order_no, (None, None))
        return f"{NAMES[owner]}: {item}" if owner == runtime.context.customer_id else "no such order"

    for name, t in [("lookup by order number only", unchecked), ("lookup by order number AND customer", checked)]:
        model = fake_chat_model({"order_no": "B-7"}, "get_order")
        out = create_agent(model, [t], context_schema=Who).invoke(
            {"messages": [("user", "where is order B-7?")]}, context=Who(ME))
        row(name, repr(out["messages"][-1].text))


async def route_reused_thread():
    """Birch chats first. Alder arrives with the same conversation ID."""
    from langchain.agents import AgentState, create_agent
    from langchain.tools import InjectedState, ToolRuntime, tool
    from langgraph.checkpoint.memory import InMemorySaver
    head("Route 2: two customers, one conversation ID")

    @tool("get_orders")
    def from_runtime(status: str, runtime: ToolRuntime[Who]) -> str:
        """List orders."""
        return orders_of(runtime.context.customer_id)

    def leaked(model_input):
        return "Birch's data is in Alder's prompt" if NAMES[OTHER] in str(model_input) else "clean"

    for name, thread in [("LangGraph checkpointer, same thread_id", lambda c: "chat-1"),
                         ("LangGraph checkpointer, customer in the thread_id", lambda c: f"{c}:chat-1")]:
        model = fake_chat_model({"status": "open"})
        agent = create_agent(model, [from_runtime], context_schema=Who, checkpointer=InMemorySaver())
        for customer in (OTHER, ME):
            first_call = len(model.prompts)
            agent.invoke({"messages": [("user", "my open orders?")]}, context=Who(customer),
                         config={"configurable": {"thread_id": thread(customer)}})
        row(name, leaked(model.prompts[first_call]))
    received.clear()

    class State(AgentState):
        customer_id: str

    @tool("get_orders")
    def from_state(status: str, customer_id: Annotated[str, InjectedState("customer_id")]) -> str:
        """List orders."""
        return orders_of(customer_id)

    agent = create_agent(fake_chat_model({"status": "open"}), [from_state], state_schema=State,
                         checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "chat-1"}}
    agent.invoke({"messages": [("user", "my open orders?")], "customer_id": OTHER}, config)
    received.clear()
    agent.invoke({"messages": [("user", "my open orders?")]}, config)      # Alder, ID not sent again
    row("  customer saved in state on turn 1 only", "tool got: " + got())

    try:
        from agents import Agent, RunContextWrapper, Runner, SQLiteSession, function_tool
    except ImportError:
        return

    def get_orders(ctx: RunContextWrapper[Who], status: str) -> str:
        """List orders."""
        return orders_of(ctx.context.customer_id)

    with tempfile.TemporaryDirectory() as folder:
        for name, key in [("OpenAI Agents SQLiteSession, same session_id", lambda c: "chat-1"),
                          ("OpenAI Agents SQLiteSession, customer in the ID", lambda c: f"{c}:chat-1")]:
            model = fake_agents_model({"status": "open"})
            agent = Agent(name="support", model=model, tools=[function_tool(get_orders)])
            for customer in (OTHER, ME):
                first_call = len(model.inputs)
                session = SQLiteSession(key(customer), os.path.join(folder, f"{len(name)}.db"))
                await Runner.run(agent, "my open orders?", context=Who(customer), session=session)
                session.close()
            row(name, leaked(model.inputs[first_call]))
    received.clear()


CURRENT = None                                             # the bug: one variable for everybody
CURRENT_VAR = ContextVar("customer")


async def route_shared_variable():
    from langchain.agents import create_agent
    from langchain.tools import ToolRuntime, tool
    head("Route 3: the customer sits in a module-level variable")

    @tool("get_orders")
    async def from_global(status: str) -> str:
        """List orders."""
        return CURRENT

    @tool("get_orders")
    async def from_contextvar(status: str) -> str:
        """List orders."""
        return CURRENT_VAR.get()

    @tool("get_orders")
    async def from_runtime(status: str, runtime: ToolRuntime[Who]) -> str:
        """List orders."""
        return runtime.context.customer_id

    async def request(agent, customer):
        global CURRENT
        CURRENT = customer
        CURRENT_VAR.set(customer)
        await asyncio.sleep(0.01)                          # login check, history, the model thinking
        out = await agent.ainvoke({"messages": [("user", "my open orders?")]}, context=Who(customer))
        return out["messages"][-1].text != customer

    people = [ME, OTHER] * 25
    for name, t in [("global variable", from_global), ("contextvars.ContextVar", from_contextvar),
                    ("ToolRuntime context", from_runtime)]:
        agent = create_agent(fake_chat_model({"status": "open"}), [t], context_schema=Who)
        alone = sum([await request(agent, c) for c in people])
        together = sum(await asyncio.gather(*(request(agent, c) for c in people)))
        row(name, f"one at a time: {alone}/50 wrong   all at once: {together}/50 wrong")


def route_cache():
    from typing import TypedDict

    from langgraph.cache.memory import InMemoryCache
    from langgraph.graph import START, StateGraph
    from langgraph.runtime import Runtime
    from langgraph.types import CachePolicy
    head("Route 4: a cache that doesn't know the customer")

    def answer(cache, key, customer):
        if key not in cache:
            cache[key] = orders_of(customer)
        return cache[key]

    question = "my open orders?"
    for name, key in [("your own cache, key = question", lambda c: question),
                      ("your own cache, key = customer + question", lambda c: (c, question))]:
        cache = {}
        answer(cache, key(OTHER), OTHER)
        row(name, "Alder is told: " + repr(answer(cache, key(ME), ME)))

    class State(TypedDict):
        question: str
        answer: str

    class StateWithCustomer(State):
        customer_id: str

    def by_context(state: State, runtime: Runtime[Who]):
        return {"answer": orders_of(runtime.context.customer_id)}

    def by_state(state: StateWithCustomer):
        return {"answer": orders_of(state["customer_id"])}

    for name, schema, node in [("LangGraph CachePolicy, customer in context", State, by_context),
                               ("LangGraph CachePolicy, customer in node input", StateWithCustomer, by_state)]:
        graph = (StateGraph(schema, context_schema=Who).add_node("n", node, cache_policy=CachePolicy())
                 .add_edge(START, "n").compile(cache=InMemoryCache()))
        for customer in (OTHER, ME):
            data = {"question": question}
            if schema is StateWithCustomer:
                data["customer_id"] = customer
            out = graph.invoke(data, context=Who(customer))
        row(name, "Alder is told: " + repr(out["answer"]))
    received.clear()


def route_vectors():
    head("Route 5: search over everybody's notes (toy word-count vectors)")

    def vector(text):
        counts = {}
        for word in text.lower().split():
            counts[word] = counts.get(word, 0) + 1
        return counts

    def cosine(a, b):
        size = sum(v * v for v in a.values()) * sum(v * v for v in b.values())
        return sum(v * b.get(word, 0) for word, v in a.items()) / size ** 0.5

    def search(question, k, keep=lambda note: True):
        pool = [note for note in notes if keep(note)]
        return sorted(pool, key=lambda n: -cosine(vector(question), vector(n["text"])))[:k]

    things = ["flour", "film", "gloves", "sugar", "masks", "yeast", "trays", "boxes", "labels", "soap"]
    notes = [{"customer": c, "text": f"{NAMES[c]} delivery of {thing} arrives on day {(i * 7 + n) % 10}"}
             for i, thing in enumerate(things) for n, c in enumerate((OTHER, ME))]
    question = "when my delivery of gloves arrives"

    def mine(note):
        return note["customer"] == ME

    top = search(question, 4)
    row("no filter", f"{sum(not mine(n) for n in top)} of {len(top)} results belong to Birch")
    row("filter the results afterwards", f"{sum(map(mine, top))} of {len(top)} results left")
    top = search(question, 4, keep=mine)
    row("filter inside the search", f"{sum(not mine(n) for n in top)} of {len(top)} results belong to Birch")


def main():
    print(f"Logged in: {ME} ({NAMES[ME]}). The fake model asks for {OTHER} ({NAMES[OTHER]}). All made up.")
    for part, needs in [(langchain_part, "langchain"), (openai_agents_part, "openai-agents"),
                        (pydantic_ai_part, "pydantic-ai-slim"), (mcp_part, "mcp"),
                        (route_order_number, "langchain"), (route_reused_thread, "langchain"),
                        (route_shared_variable, "langchain"), (route_cache, "langgraph"),
                        (route_vectors, None)]:
        try:
            needs and version(needs)
        except PackageNotFoundError:
            print(f"\nskipped {part.__name__}: {needs} is not installed")
            continue
        result = part()
        if asyncio.iscoroutine(result):
            asyncio.run(result)


if __name__ == "__main__":
    main()

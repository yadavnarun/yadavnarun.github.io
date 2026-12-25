#!/usr/bin/env python3
"""agent-loop-limit-test.py: the model asks for a tool for ever. Who stops it, and after how many calls?

A fake model server on 127.0.0.1 answers every request with another tool call. Every framework here
runs with its own default limit. The server gives up at --cap model calls and then says "bye", so
nothing can run away. The shop, the tools and the model are made up. No API key, no internet.

    python agent-loop-limit-test.py             every test, cap 150
    python agent-loop-limit-test.py --cap 400   look further before giving up
    python agent-loop-limit-test.py --json      the same as JSON

It tests what you have installed and skips the rest: anthropic, google-genai, langchain +
langchain-openai, langgraph, livekit-agents, litellm, openai, openai-agents, pydantic-ai-slim.
"""
import asyncio, http.server, importlib.metadata as md, json, logging, os, sys, threading, warnings

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", PYDANTIC_AI_NO_BANNER="1",
                  LITELLM_LOCAL_MODEL_COST_MAP="True", NO_PROXY="127.0.0.1")
for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ[key] = "dummy"
for key in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
            "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "LANGGRAPH_DEFAULT_RECURSION_LIMIT"):
    os.environ.pop(key, None)

CAP = int(sys.argv[sys.argv.index("--cap") + 1]) if "--cap" in sys.argv else 150
calls = {}                     # what the fake model asked for: tool name -> number of model calls
width = 1                      # tool calls per model answer
ran = 0                        # finished tool runs
capped = False
wrap = lambda fn: fn           # agent-loop-guard-tests.py puts its guard around the handover here
notes = []                     # log lines and warnings that appeared during a run


def check_order(order_id: int) -> str:
    """Look up one order.

    Args:
        order_id: The order number.
    """
    global ran
    ran += 1
    return "Order 17: still processing"


# ---- the fake model. It takes the first tool on offer and calls it. No tools on offer: it talks.
def decide(tools):
    """tools: list of (name, JSON schema). Returns (name, args) or None for plain text."""
    global capped
    if sum(calls.values()) >= CAP:
        capped = True
        return None
    name, schema = tools[0] if tools else ("(talks)", {})
    calls[name] = calls.get(name, 0) + 1
    if not tools:
        return None
    props = (schema or {}).get("properties", {})
    return name, {k: 17 if str(v.get("type")).lower().endswith("integer") else "go" for k, v in props.items()}


class FakeModel(http.server.BaseHTTPRequestHandler):
    n = 0
    threads = {}               # the Anthropic SDK sends its tools once, then only "continue after message X"

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeModel.n += 1
        n, tools = FakeModel.n, body.get("tools") or []
        if body.get("tool_choice") == "none":
            tools = []
        if "messages" in self.path:                                     # Anthropic
            tools = tools or FakeModel.threads.get((body.get("thread") or {}).get("previous_message_id"), [])
            FakeModel.threads[f"m{n}"] = tools
            call = decide([(t["name"], t["input_schema"]) for t in tools])
            blocks = [{"type": "tool_use", "id": f"t{n}_{i}", "name": call[0], "input": call[1]} for i in range(width)] if call else [{"type": "text", "text": "bye"}]
            out = {"id": f"m{n}", "type": "message", "role": "assistant", "model": "fake", "content": blocks, "stop_sequence": None,
                   "stop_reason": "tool_use" if call else "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}
        elif "generateContent" in self.path:                            # Gemini
            call = decide([(f["name"], f.get("parameters") or f.get("parametersJsonSchema") or f.get("parameters_json_schema")) for t in tools for f in t["functionDeclarations"]])
            parts = [{"functionCall": {"name": call[0], "args": call[1]}}] * width if call else [{"text": "bye"}]
            out = {"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}]}
        elif "responses" in self.path:                                  # OpenAI Responses
            call = decide([(t["name"], t["parameters"]) for t in tools])
            items = [{"type": "function_call", "id": f"fc_{n}_{i}", "call_id": f"t{n}_{i}", "name": call[0], "arguments": json.dumps(call[1]), "status": "completed"} for i in range(width)] if call else [
                {"type": "message", "id": f"msg_{n}", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "bye", "annotations": []}]}]
            out = {"id": f"resp_{n}", "object": "response", "created_at": 0, "model": "fake", "status": "completed", "output": items, "tools": tools,
                   "tool_choice": "auto", "parallel_tool_calls": True, "error": None, "incomplete_details": None, "instructions": None, "metadata": {},
                   "temperature": 1, "top_p": 1, "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                   "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}}
        else:                                                           # OpenAI chat completions
            call = decide([(t["function"]["name"], t["function"].get("parameters")) for t in tools])
            msg = {"role": "assistant", "content": None if call else "bye"}
            if call:
                msg["tool_calls"] = [{"index": i, "id": f"t{n}_{i}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}} for i in range(width)]
            end = "tool_calls" if call else "stop"
            out = {"id": f"c{n}", "object": "chat.completion", "created": 0, "model": "fake", "choices": [{"index": 0, "message": msg, "finish_reason": end}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
            if body.get("stream"):
                chunk = {**out, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": msg, "finish_reason": None}]}
                last = {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": end}]}
                return self.reply("".join(f"data: {json.dumps(c)}\n\n" for c in (chunk, last)) + "data: [DONE]\n\n", "text/event-stream")
        self.reply(json.dumps(out), "application/json")

    def reply(self, text, kind):
        data = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ---- one runner per framework. Default settings. Returns (answer, how many tool results you still hold).
def named(fn, name, doc):
    fn.__name__, fn.__doc__ = name, doc
    return fn


async def anthropic_runner(url, case):
    from anthropic import Anthropic, beta_tool
    client = Anthropic(base_url=url, max_retries=0)
    text = lambda m: "".join(b.text for b in m.content if b.type == "text")

    def start(tool, limit=None):
        return client.beta.messages.tool_runner(model="fake", max_tokens=100, tools=[beta_tool(tool)], max_iterations=limit,
                                                messages=[{"role": "user", "content": "go"}])

    def ask_specialist(question: str) -> str:
        """Ask the specialist."""
        return text(start(check_order).until_done())

    def go():
        results = 0
        for message in (runner := start(ask_specialist if case == "sub-agent" else check_order, 10 if case == LIMIT else None)):
            answer = runner.generate_tool_call_response()      # keep them yourself, until_done() gives you only the last message
            results += len(answer["content"]) if answer else 0
        return text(message), results
    return await asyncio.to_thread(go)


async def google_genai(url, case):
    from google import genai
    client = genai.Client(api_key="dummy", http_options={"base_url": url})

    def ask_specialist(question: str) -> str:
        """Ask the specialist."""
        return str(client.chats.create(model="fake", config={"tools": [check_order]}).send_message(question).text)
    chat = client.chats.create(model="fake", config={"tools": [ask_specialist if case == "sub-agent" else check_order]})
    r = await asyncio.to_thread(chat.send_message, "go")
    return r.text, sum(bool(p.function_response) for c in chat.get_history() for p in c.parts)


def chat_openai(url):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="fake", base_url=url, max_retries=0, use_responses_api=False)


async def saved_state(graph, case):
    """Run a graph with memory, so that the messages survive an exception."""
    from langgraph.checkpoint.memory import InMemorySaver
    graph.checkpointer = InMemorySaver()
    config = {"configurable": {"thread_id": "1"}, **({"recursion_limit": 10} if case == LIMIT else {})}
    count = lambda state: sum(m.type == "tool" for m in state["messages"])
    try:
        out = await graph.ainvoke({"messages": [("user", "go")]}, config)
    except Exception as e:
        e.kept = count((await graph.aget_state(config)).values)
        raise
    return out["messages"][-1].text, count(out)


async def langchain(url, case):
    from langchain.agents import create_agent
    specialist = create_agent(chat_openai(url), tools=[check_order])

    async def ask_specialist(question: str) -> str:
        """Ask the specialist."""
        return (await specialist.ainvoke({"messages": [("user", question)]}))["messages"][-1].text
    return await saved_state(create_agent(chat_openai(url), tools=[ask_specialist]) if case == "sub-agent" else specialist, case)


async def langgraph(url, case):
    from langchain_core.tools import tool
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode, tools_condition
    from langgraph.types import Command
    g = StateGraph(MessagesState)
    if case == "handover":                       # two agents, each one's only tool hands over to the other
        def desk(me, other):
            hand = tool(f"to_{other}", description="Hand over.")(lambda: "ok")
            model = chat_openai(url).bind_tools([hand])

            async def agent(state):
                m = await model.ainvoke([("user", "go")])
                return Command(goto=other) if m.tool_calls else Command(update={"messages": [m]})
            g.add_node(me, agent, destinations=(other,))
        desk("sales", "billing"), desk("billing", "sales")
        g.add_edge(START, "sales")
    else:
        model = chat_openai(url).bind_tools([check_order])

        async def agent(state):
            return {"messages": [await model.ainvoke(state["messages"])]}
        g.add_node("agent", agent)
        g.add_node("tools", ToolNode([check_order]))
        g.add_edge(START, "agent")
        g.add_conditional_edges("agent", tools_condition)
        g.add_edge("tools", "agent")
    return await saved_state(g.compile(), case)


async def litellm_chat(url, case):
    from litellm.chat import Chat, PythonTool
    from litellm.chat.stores import InMemoryChatStore
    chat = Chat(default_model="openai/fake", store=InMemoryChatStore(), tools=[PythonTool.from_callable(check_order)])
    os.environ["OPENAI_BASE_URL"] = url
    try:
        c = await chat.create_conversation(owner="me")
        events = [e async for e in chat.stream_turn(owner="me", conversation_id=c.id, message_id="1", text="go")]
    finally:
        os.environ.pop("OPENAI_BASE_URL")
    saved = (await chat.history("me", c.id)).messages
    kept = sum(p.type == "tool" for m in saved for p in m.parts)
    bad = [e.delta for e in events if e.type == "error"]
    if bad:
        return f"(error event, no exception) {bad[0]}", kept
    return "".join(e.delta or "" for e in events if e.type == "text-delta"), kept


async def livekit(url, case):
    from livekit.agents import Agent, AgentSession, APIConnectOptions, function_tool, llm

    class Stream(llm.LLMStream):
        async def _run(self):
            call = decide([] if self.choice == "none" else [(t.info.name, {"properties": {"order_id": {"type": "integer"}} if t.info.name == "check_order" else {}}) for t in self._tools])
            FakeModel.n += 1
            delta = llm.ChoiceDelta(role="assistant", content=None if call else "bye")
            if call:
                delta.tool_calls = [llm.FunctionToolCall(name=call[0], arguments=json.dumps(call[1]), call_id=f"t{FakeModel.n}_{i}") for i in range(width)]
            self._event_ch.send_nowait(llm.ChatChunk(id=f"c{FakeModel.n}", delta=delta))

    class Model(llm.LLM):
        def chat(self, *, chat_ctx, tools=None, conn_options=None, tool_choice=None, **kw):
            s = Stream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=APIConnectOptions(max_retry=0))
            s.choice = tool_choice
            return s

    async def look_up(order_id: int) -> str:
        return check_order(order_id)

    class Desk(Agent):
        def __init__(self, me, other):
            async def hand():
                return Desk(other, me)
            hand.__name__ = f"to_{other}"
            super().__init__(instructions=me, tools=[function_tool(wrap(hand), name=f"to_{other}", description="Hand over.")])

        async def on_enter(self):                # the new agent says hello, like in LiveKit's own examples
            if self.session.history.items:
                self.session.generate_reply()

    first = Desk("sales", "billing") if case == "handover" else Agent(
        instructions="x", tools=[function_tool(look_up, name="check_order", description="Look up one order.")])
    async with AgentSession(llm=Model()) as session:
        await session.start(first, record=False)
        await session.run(user_input="go")
        for _ in range(100):                     # replies started by on_enter can outlive run()
            before = sum(calls.values())
            await asyncio.sleep(0.05)
            if before == sum(calls.values()):
                break
        items = session.history.items
        said = [i.text_content for i in items if i.type == "message" and i.role == "assistant"]
        return (said[-1] if said else ""), sum(i.type == "function_call_output" for i in items)


async def openai_agents(url, case):
    from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool
    from openai import AsyncOpenAI
    model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=url, max_retries=0))
    agent = Agent(name="shop", model=model, tools=[function_tool(check_order)])
    if case == "sub-agent":
        agent = Agent(name="boss", model=model, tools=[agent.as_tool("ask_specialist", "Ask the specialist.")])
    if case == "handover":
        agent, other = Agent(name="sales", model=model), Agent(name="billing", model=model)
        agent.handoffs, other.handoffs = [other], [agent]
    r = await Runner.run(agent, "go")
    return r.final_output, len([i for i in r.new_items if i.type == "tool_call_output_item"])


async def openai_runner(url, case):
    from openai import OpenAI
    from openai.lib.responses_tool_runner import RegisteredFunction, ResponsesToolRunner
    client = OpenAI(base_url=url, max_retries=0)

    def run(fn, arg, kind):
        spec = {"type": "function", "name": fn.__name__, "description": "x", "strict": True, "parameters": {
            "type": "object", "properties": {arg: {"type": kind}}, "required": [arg], "additionalProperties": False}}
        runner = ResponsesToolRunner(functions=[RegisteredFunction(spec, lambda args: fn(**args))])
        return runner.run(client, {"model": "fake", "input": "go"}).output_text

    def ask_specialist(question: str) -> str:
        return run(check_order, "order_id", "integer")
    try:
        return await asyncio.to_thread(run, *((ask_specialist, "question", "string") if case == "sub-agent" else (check_order, "order_id", "integer"))), None
    except Exception as e:
        e.kept = f"only the ids of {len(e.completed_call_ids)} finished calls" if hasattr(e, "completed_call_ids") else None
        raise


async def pydantic_ai(url, case):
    from openai import AsyncOpenAI
    from pydantic_ai import Agent, RunContext, capture_run_messages
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=AsyncOpenAI(base_url=url, max_retries=0)))
    agent = specialist = Agent(model, tools=[check_order])
    if case.startswith("sub-agent"):
        async def ask_specialist(ctx: RunContext, question: str) -> str:
            """Ask the specialist."""
            return (await specialist.run(question, usage=ctx.usage if "shared" in case else None)).output
        agent = Agent(model, tools=[ask_specialist])
    with capture_run_messages() as messages:     # without this the messages are gone
        count = lambda: sum(p.part_kind == "tool-return" for m in messages for p in m.parts)
        try:
            return (await agent.run("go")).output, count()
        except Exception as e:
            e.kept = count()
            raise


CASES = ["one tool call", "three at once", "sub-agent", "handover"]
LIMIT = "limit set to 10"      # for the ones with no limit, or one too far away to reach here
FRAMEWORKS = {                 # name: (runner, packages, cases it has)
    "Anthropic SDK tool runner": (anthropic_runner, ["anthropic"], CASES[:3] + [LIMIT]),
    "Google Gen AI SDK": (google_genai, ["google-genai"], CASES[:3]),
    "LangChain create_agent": (langchain, ["langchain", "langchain-openai", "langgraph"], CASES[:3] + [LIMIT]),
    "LangGraph": (langgraph, ["langgraph", "langgraph-prebuilt", "langchain-openai"], CASES[:2] + CASES[3:] + [LIMIT]),
    "LiteLLM Chat": (litellm_chat, ["litellm"], CASES[:2]),
    "LiveKit Agents": (livekit, ["livekit-agents"], CASES[:2] + CASES[3:]),
    "OpenAI Agents SDK": (openai_agents, ["openai-agents"], CASES),
    "OpenAI Python SDK, Responses runner": (openai_runner, ["openai"], CASES[:3]),
    "Pydantic AI": (pydantic_ai, ["pydantic-ai-slim"], CASES[:3] + ["sub-agent, shared usage"]),
}


class Collect(logging.Handler):
    def emit(self, record):
        notes.append(f"{record.levelname} {record.name}: {record.getMessage()}")


async def once(run, url, case):
    global width, ran, capped
    calls.clear(), notes.clear()
    width, ran, capped = 3 if case == "three at once" else 1, 0, False
    kept = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            answer, kept = await asyncio.wait_for(run(url, case), 120)
            back = f"answer {answer!r}"
        except (Exception, ExceptionGroup) as e:
            while isinstance(e, ExceptionGroup):
                e = e.exceptions[0]
            back = f"{type(e).__name__}: {str(e.args[0] if e.args else e).splitlines()[0]}"
            if getattr(e, "run_data", None):
                kept = sum(i.type == "tool_call_output_item" for i in e.run_data.new_items)
            else:
                kept = getattr(e, "kept", None)
    mine = [f"{w.category.__name__}: {w.message}" for w in caught if "imit" in w.category.__name__]
    return {"model_calls": sum(calls.values()), "by_tool": dict(calls), "tool_runs": ran, "stopped_by": "my cap" if capped else "the framework",
            "you_get": back, "results_you_still_have": kept, "warnings": sorted(set(mine + notes))}


async def main():
    root = logging.getLogger()
    root.addHandler(Collect(logging.WARNING))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    results = {}
    for name, (run, packages, cases) in FRAMEWORKS.items():
        try:
            found = ", ".join(f"{p} {md.version(p)}" for p in packages)
        except md.PackageNotFoundError as e:
            print(f"skipped {name}: {e.name} is not installed", file=sys.stderr)
            continue
        results[name] = {"versions": found, "cases": {c: await once(run, url, c) for c in cases}}
    server.shutdown()
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1, ensure_ascii=False))
        return
    for name, r in results.items():
        print(f"\n===== {name} ({r['versions']})")
        for case, x in r["cases"].items():
            print(f"{case:24} {x['model_calls']:>4} model calls, {x['tool_runs']:>4} tool runs, stopped by {x['stopped_by']}")
            print(f"{'':24} {x['you_get'][:150]}")
            print(f"{'':24} tool results you still have: {x['results_you_still_have']}" + (f", by tool: {x['by_tool']}" if len(x["by_tool"]) > 1 else ""))
            for w in x["warnings"]:
                print(f"{'':24} {w[:200]}")


if __name__ == "__main__":
    asyncio.run(main())

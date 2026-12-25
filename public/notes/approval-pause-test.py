#!/usr/bin/env python3
"""approval-pause-test.py: an agent asks before a refund, and the yes comes 90 days later. Does it run?

Three SDKs, a fake model and a fake shop, all on 127.0.0.1. The order and the refunds are made up. No API key.

    python approval-pause-test.py      (approval_deadline.py must be in the same folder)

Each case: one process pauses, saves its state to a file and ends. All dates inside that file are moved
back 90 days. Support refunds the order by hand. Then a new process loads the file and approves.
Needs: langgraph, langchain-openai, openai-agents, pydantic-ai-slim[openai]. Takes about half a minute.
"""
import asyncio, datetime as dt, http.server, importlib.metadata as md, json, os, pickle, re, subprocess, sys
import tempfile, threading, time, urllib.request
os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", OPENAI_API_KEY="dummy", PYDANTIC_AI_NO_BANNER="1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DAYS = 90
ARGS = {"order": "A-100", "amount": 40}
ASK = "Refund order A-100, all 40."


# ---- the fake model and the fake shop
class World(http.server.BaseHTTPRequestHandler):
    log = []                                     # "model" or a refund, in the order they came in

    def log_message(self, *a):
        pass

    def reply(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply({"refunded": sum(e["amount"] for e in self.log if e != "model")})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path == "/refund":
            self.log.append(data)
            time.sleep(0.3)                      # a slow shop, so two calls really overlap
            return self.reply("refunded")
        self.log.append("model")
        answered = any(m["role"] == "tool" for m in data["messages"])
        call = {"id": "call_1", "type": "function", "function": {"name": "refund_order", "arguments": json.dumps(ARGS)}}
        message = {"role": "assistant", "content": "ok"} if answered else {"role": "assistant", "content": None, "tool_calls": [call]}
        self.reply({"id": "x", "object": "chat.completion", "created": int(time.time()), "model": "fake",
                    "choices": [{"index": 0, "message": message, "finish_reason": "stop" if answered else "tool_calls"}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})


def http_json(url, data=None):
    body = None if data is None else json.dumps(data).encode()
    with urllib.request.urlopen(urllib.request.Request(url, body), timeout=30) as r:
        return json.load(r)


# ---- one class per SDK: pause() -> bytes, age(bytes) -> (bytes, dates found), resume(bytes, yes)
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)|\b1[78]\d{8}(?:\.\d+)?\b")


def older(match):
    text = match.group()
    if "T" not in text:
        return str(float(text) - DAYS * 86400)
    return (dt.datetime.fromisoformat(text.replace("Z", "+00:00")) - dt.timedelta(days=DAYS)).isoformat()


class JsonState:
    @staticmethod
    def age(state):
        text, n = STAMP.subn(older, state.decode())
        return text.encode(), n


class LangGraph:
    """Two nodes: the model proposes, then interrupt() asks and the same node does the refund."""
    package = "langgraph"

    def __init__(self, url):
        from langchain_openai import ChatOpenAI
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.graph import START, MessagesState, StateGraph
        from langgraph.types import interrupt
        tool = {"type": "function", "function": {"name": "refund_order", "parameters": {"type": "object", "properties": {
            "order": {"type": "string"}, "amount": {"type": "number"}}}}}
        model = ChatOpenAI(model="fake", base_url=url + "/v1", api_key="dummy").bind_tools([tool])

        def propose(state):
            return {"messages": [model.invoke(state["messages"])]}

        def refund(state):
            call = state["messages"][-1].tool_calls[0]
            said = interrupt(call["args"])
            text = http_json(url + "/refund", call["args"]) if said == "yes" else f"not done: {said}"
            return {"messages": [{"role": "tool", "content": text, "tool_call_id": call["id"]}]}
        g = StateGraph(MessagesState)
        g.add_node(propose), g.add_node(refund), g.add_node("answer", propose)
        g.add_edge(START, "propose"), g.add_edge("propose", "refund"), g.add_edge("refund", "answer")
        self.saver, self.cfg = InMemorySaver(), {"configurable": {"thread_id": "1"}}
        self.graph = g.compile(checkpointer=self.saver)

    async def pause(self):
        out = await asyncio.to_thread(self.graph.invoke, {"messages": [("user", ASK)]}, self.cfg)
        assert out["__interrupt__"], out
        s = self.saver
        return pickle.dumps(({t: {n: dict(c) for n, c in ns.items()} for t, ns in s.storage.items()}, dict(s.writes), dict(s.blobs)))

    def age(self, state):
        storage, writes, blobs = pickle.loads(state)
        n = 0
        for ns in storage["1"].values():
            for id, (checkpoint, *rest) in ns.items():
                c = self.saver.serde.loads_typed(checkpoint)
                c["ts"], k = STAMP.subn(older, c["ts"])
                ns[id], n = (self.saver.serde.dumps_typed(c), *rest), n + k
        return pickle.dumps((storage, writes, blobs)), n

    def load(self, state):
        storage, writes, blobs = pickle.loads(state)
        for t, namespaces in storage.items():
            for n, c in namespaces.items():
                self.saver.storage[t][n].update(c)
        self.saver.writes.update(writes), self.saver.blobs.update(blobs)

    async def resume(self, state, said):
        from langgraph.types import Command
        if not self.saver.storage:               # both approvals use one shared store, like a real database
            self.load(state)
        await asyncio.to_thread(self.graph.invoke, Command(resume=said), self.cfg)


class OpenAIAgents(JsonState):
    package = "openai-agents"

    def __init__(self, url):
        from agents import Agent, OpenAIChatCompletionsModel, function_tool
        from openai import AsyncOpenAI

        @function_tool(needs_approval=True)
        def refund_order(order: str, amount: float) -> str:
            return http_json(url + "/refund", {"order": order, "amount": amount})
        client = AsyncOpenAI(base_url=url + "/v1", api_key="dummy")
        self.agent = Agent(name="shop", tools=[refund_order], model=OpenAIChatCompletionsModel("fake", client))

    async def pause(self):
        from agents import Runner
        result = await Runner.run(self.agent, ASK)
        assert result.interruptions
        return result.to_state().to_string().encode()

    async def resume(self, state, said):
        from agents import Runner, RunState
        state = await RunState.from_string(self.agent, state.decode())
        for item in state.get_interruptions():
            state.approve(item) if said == "yes" else state.reject(item, rejection_message=f"not done: {said}")
        await Runner.run(self.agent, state)


class PydanticAI(JsonState):
    package = "pydantic-ai-slim"

    def __init__(self, url, capabilities=()):
        from pydantic_ai import Agent, DeferredToolRequests
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider
        model = OpenAIChatModel("fake", provider=OpenAIProvider(base_url=url + "/v1", api_key="dummy"))
        self.agent = Agent(model, output_type=[str, DeferredToolRequests], capabilities=list(capabilities))

        @self.agent.tool_plain(requires_approval=True)
        def refund_order(order: str, amount: float) -> str:
            return http_json(url + "/refund", {"order": order, "amount": amount})

    async def pause(self):
        result = await self.agent.run(ASK)
        assert result.output.approvals
        return result.all_messages_json()

    async def resume(self, state, said):
        from pydantic_ai import DeferredToolResults, ToolDenied
        from pydantic_ai.messages import ModelMessagesTypeAdapter
        answer = True if said == "yes" else ToolDenied(f"not done: {said}")
        await self.agent.run(message_history=ModelMessagesTypeAdapter.validate_json(state),
                             deferred_tool_results=DeferredToolResults(approvals={"call_1": answer}))


SDKS = {"LangGraph": LangGraph, "OpenAI Agents": OpenAIAgents, "Pydantic AI": PydanticAI}


# ---- the child processes
async def child(what, sdk, url, path):
    sdk = SDKS[sdk](url)
    if what == "pause":
        state, stamps = sdk.age(await sdk.pause())
        with open(path, "wb") as f:
            f.write(state)
        return print(stamps)
    with open(path, "rb") as f:
        state = f.read()
    if what == "late":
        await sdk.resume(state, "yes")
    elif what == "twice":                        # two people click at the same moment
        await asyncio.gather(sdk.resume(state, "yes"), sdk.resume(state, "yes"), return_exceptions=True)
    elif what == "again":                        # the second click comes after the first run is finished
        await sdk.resume(state, "yes")
        await sdk.resume(state, "yes")
    else:                                        # the same three clicks, through approval_deadline.py
        from approval_deadline import Desk
        now = [time.time() - DAYS * 86400]
        desk = Desk(path + ".db", tell=print, clock=lambda: now[0])
        ttl = 3600 if what == "desk-late" else 2 * DAYS * 86400
        id = desk.ask("refund_order", ARGS, {"refunded": 0} if what != "desk-twice" else http_json(url), ttl)
        now[0] = time.time()

        async def click(who):
            desk.decide(id, True, who)
            verdict = desk.claim(id, lambda: http_json(url))
            if verdict == "go":
                await sdk.resume(state, "yes")
                desk.finish(id, True)
            elif verdict in ("expired", "changed"):
                await sdk.resume(state, verdict)
        await asyncio.gather(*[click(who) for who in (("sam", "kim") if what == "desk-twice" else ("sam",))])


def run(what, sdk, url, path):
    p = subprocess.run([sys.executable, os.path.abspath(__file__), what, sdk, url, path], capture_output=True, text=True, timeout=120)
    if p.returncode:
        sys.exit(p.stderr[-3000:])
    return p.stdout.strip()


async def pydantic_timeout(url):
    """Pydantic AI's own time limit: it works while the run stays alive and waits in this process."""
    from pydantic_ai.capabilities import HandleDeferredToolCalls
    from pydantic_ai.external_events import resolve_external_event
    from pydantic_ai.messages import ToolReturnPart
    tokens = []
    wait = HandleDeferredToolCalls(lambda ctx, requests, token: tokens.append(token), timeout=dt.timedelta(seconds=0.5))
    result = await PydanticAI(url, [wait]).agent.run(ASK)
    told = [p.content for m in result.all_messages() for p in m.parts if isinstance(p, ToolReturnPart)]
    try:
        resolve_external_event(tokens[0], {"approvals": {"call_1": True}})
        late = "accepted"
    except Exception as e:
        late = f"{type(e).__name__}: {e}"
    return told, late


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), World)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, log = f"http://127.0.0.1:{server.server_port}", World.log
    for sdk in SDKS.values():
        print(sdk.package, md.version(sdk.package))
    print(f"\n{'':52}" + "".join(f"{name:15}" for name in SDKS))
    rows = {}

    def put(what, value):
        rows.setdefault(what, []).append(value)
    with tempfile.TemporaryDirectory() as tmp:
        for name in SDKS:
            path = os.path.join(tmp, name)
            put("dates in the saved pause", run("pause", name, url, path))
            for what, by_hand in (("late", True), ("twice", False), ("again", False), ("desk-late", True), ("desk-changed", True), ("desk-twice", False)):
                log.clear()
                if by_hand:
                    log.append({**ARGS, "by": "support"})
                run(what, name, url, path)
                mine = [e for e in log if e != "model" and "by" not in e]
                assert all(e == ARGS for e in mine), mine
                if what == "late":
                    put("yes after 90 days, already refunded: refunds sent", len(mine))
                    put("  with the old arguments", "yes" if mine else "-")
                    put("  model calls before the refund", log[1:].index(mine[0]) if mine else "-")
                    put("  total refunded, the order was 40", http_json(url)["refunded"])
                else:
                    put({"twice": "two yeses at once: refunds sent", "again": "second yes after the first is done: refunds sent",
                         "desk-late": "with the desk, yes after 90 days", "desk-changed": "with the desk, in time but already refunded",
                         "desk-twice": "with the desk, two yeses at once"}[what], len(mine))
    for what, values in rows.items():
        print(f"{what:52}" + "".join(f"{v!s:15}" for v in values))
    log.clear()
    told, late = asyncio.run(pydantic_timeout(url))
    print("\nPydantic AI with its own timeout of 0.5 s, nobody answers. Refunds sent:", len([e for e in log if e != "model"]))
    print("  the model is told:", *told)
    print("  a yes after that:", late)


if __name__ == "__main__":
    asyncio.run(child(*sys.argv[1:])) if len(sys.argv) > 1 else main()

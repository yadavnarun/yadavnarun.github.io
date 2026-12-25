#!/usr/bin/env python3
"""The user closes the chat while LangGraph, OpenAI Agents or Pydantic AI runs a tool.

    pip install starlette uvicorn openai langchain langchain-openai openai-agents pydantic-ai-slim
    python user-leaves-agents-test.py       about 90 seconds, no API key

Needs agent_runs.py in the same folder. The LLM is fake and runs on 127.0.0.1: it always
asks for refund(order_id), then answers with 40 words. The refund is made up: "paid" and
"recorded" are lines in a Python list, 0.4 seconds apart.
"""
import asyncio
import json
import os
import socket
import sys
import threading
import time
from collections import defaultdict
from importlib.metadata import version
from urllib.parse import quote

os.environ.update(LANGSMITH_TRACING="false", OPENAI_AGENTS_DISABLE_TRACING="1", PYDANTIC_AI_NO_BANNER="1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn
from agent_runs import RunResponse, Runs, finish_once_started
from agents import Agent as OpenAIAgent
from agents import OpenAIChatCompletionsModel, Runner, function_tool
from langchain.agents import create_agent
from langchain_core.tools import tool as langchain_tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from openai import AsyncOpenAI
from pydantic_ai import Agent as PydanticAgent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route

REPEATS, TOKENS = 5, 40
LOG = defaultdict(list)


def note(run, what):
    LOG[run].append((time.monotonic(), what))


def count(run, what, since=0.0):
    return sum(1 for t, w in list(LOG[run]) if w == what and t > since)


# ---------------------------------------------------------------- fake LLM
async def fake_llm(reader, writer):
    head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
    size = int(head.split("content-length:")[1].split("\r\n")[0])
    body = json.loads(await reader.readexactly(size))
    messages, streaming = body["messages"], body.get("stream")
    content = next(m["content"] for m in messages if m["role"] == "user")
    run = content if isinstance(content, str) else content[0]["text"]
    hangup = asyncio.ensure_future(reader.read())
    kind = b"text/event-stream" if streaming else b"application/json"
    writer.write(b"HTTP/1.1 200 OK\r\nconnection: close\r\ncontent-type: " + kind + b"\r\n\r\n")
    whole = {"role": "assistant", "content": ""}  # for callers that don't stream

    def send(delta, finish=None):
        if not streaming:
            whole["content"] += delta.pop("content", "")
            whole.update(delta)
            return
        chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        writer.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")

    if messages[-1]["role"] != "tool":
        call = {"name": "refund", "arguments": json.dumps({"order_id": run})}
        calls = [{"index": i, "id": f"c{i}", "type": "function", "function": call} for i in range(2 if "asynctwo" in run else 1)]
        send({"role": "assistant", "tool_calls": calls})
        send({}, "tool_calls")
    else:
        for i in range(TOKENS):
            send({"content": f"word{i} "})
            note(run, "token")
            await asyncio.wait([hangup], timeout=0.05)
            if hangup.done():
                break
        else:
            send({}, "stop")
    if not hangup.done():
        finish = "tool_calls" if "tool_calls" in whole else "stop"
        answer = {"id": "x", "object": "chat.completion", "created": 0, "model": "fake",
                  "choices": [{"index": 0, "message": whole, "finish_reason": finish}]}
        writer.write(b"data: [DONE]\n\n" if streaming else json.dumps(answer).encode())
        hangup.cancel()
    writer.close()


# ---------------------------------------------------------------- the tool, in several versions
async def refund(order_id: str) -> str:
    """Refund an order."""
    note(order_id, "paid")
    await asyncio.sleep(0.4)
    note(order_id, "recorded")
    return "refunded"


def refund_sync(order_id: str) -> str:
    """Refund an order."""
    note(order_id, "paid")
    time.sleep(0.4)
    note(order_id, "recorded")
    return "refunded"


async def refund_with_key(order_id: str) -> str:
    """Refund an order."""
    if count(order_id, "paid"):  # stands in for an idempotency key at the payment provider
        return "already refunded"
    return await refund(order_id)


refund_sync.__name__ = refund_with_key.__name__ = "refund"
TOOLS = {"async": refund, "async two": refund, "sync": refund_sync, "safe": finish_once_started(refund),
         "safe+key": finish_once_started(refund_with_key)}


# ---------------------------------------------------------------- the three agents
def client():
    return AsyncOpenAI(base_url=LLM_URL, api_key="none", max_retries=0)


def langgraph_agent(tool, saver=None):
    model = ChatOpenAI(model="fake", base_url=LLM_URL, api_key="none", max_retries=0, use_responses_api=False)
    return create_agent(model, [langchain_tool("refund")(TOOLS[tool])], checkpointer=saver)


def langgraph(mode):
    async def stream(run, tool):
        messages = {"messages": [{"role": "user", "content": run}]}
        async for _ in langgraph_agent(tool).astream(messages, stream_mode=mode):
            yield "."
    return stream


def openai_stream(run, tool):
    model = OpenAIChatCompletionsModel(model="fake", openai_client=client())
    agent = OpenAIAgent(name="shop", model=model, tools=[function_tool(TOOLS[tool], name_override="refund")])
    return Runner.run_streamed(agent, run)


async def openai_agents(run, tool):
    async for event in openai_stream(run, tool).stream_events():
        yield "."


async def pydantic_ai(run, tool):
    model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=client()))
    agent = PydanticAgent(model)
    agent.tool_plain(name="refund")(TOOLS[tool])
    async with agent.run_stream_events(run) as events:
        async for event in events:
            yield "."


AGENTS = {"LangGraph, messages": langgraph("messages"), "LangGraph, updates": langgraph("updates"),
          "OpenAI Agents": openai_agents, "Pydantic AI": pydantic_ai}
RUNS = Runs()


async def chat(request):
    q = request.query_params
    generator = AGENTS[q["agent"]](q["run"], q["tool"])
    if q["mode"] == "plain":
        return StreamingResponse(generator)
    RUNS.start(q["run"], generator)
    return RunResponse(RUNS, q["run"], on_leave=q["mode"])


# ---------------------------------------------------------------- the client that leaves
def visit(run, agent, tool, mode, what, n):
    with socket.create_connection(("127.0.0.1", PORT)) as sock:
        path = f"/chat?run={run}&agent={quote(agent)}&tool={quote(tool)}&mode={mode}"
        sock.sendall(f"GET {path} HTTP/1.1\r\nhost: x\r\n\r\n".encode())
        sock.settimeout(0.01)
        deadline = time.monotonic() + 15
        while count(run, what) < n and time.monotonic() < deadline:
            try:
                if not sock.recv(65536):
                    break  # the server closed first
            except TimeoutError:
                pass
        time.sleep(0.03)


def several(agent, tool, mode, what, n):
    runs = [f"{agent}-{tool}-{mode}-{what}-{i}".replace(" ", "").replace("+", "").replace(",", "") for i in range(REPEATS)]
    threads = [threading.Thread(target=visit, args=(r, agent, tool, mode, what, n)) for r in runs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    time.sleep(3 if what == "token" or mode == "finish" else 1.5)
    return runs


def tally(values):
    return ", ".join(f"{values.count(v)}x {v}" if len(set(values)) > 1 else str(v) for v in dict.fromkeys(values))


def tool_result(run):
    if not count(run, "paid"):
        return "never started"
    return "done" if count(run, "recorded") == count(run, "paid") else "HALF DONE"


async def resume_after_cut():
    """LangGraph with a checkpointer: the stream is cut inside the tool, then somebody resumes the thread."""
    print("\nLangGraph with a checkpointer: cut inside the tool, then resumed with astream(None, config)")
    for tool in ("async", "safe", "safe+key"):
        run = f"resume-{tool}"
        agent, config = langgraph_agent(tool, InMemorySaver()), {"configurable": {"thread_id": run}}

        async def first():
            async for _ in agent.astream({"messages": [{"role": "user", "content": run}]}, config, stream_mode="messages"):
                pass

        task = asyncio.create_task(first())
        while not count(run, "paid"):
            await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.wait([task])
        state = await agent.aget_state(config)
        async for _ in agent.astream(None, config, stream_mode="messages"):
            pass
        print(f"  {tool:<9} saved: {[m.type for m in state.values['messages']]}, next: {state.next}"
              f" | after resuming: paid {count(run, 'paid')}x, recorded {count(run, 'recorded')}x")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    global PORT, LLM_URL
    PORT, llm_port = free_port(), free_port()
    LLM_URL = f"http://127.0.0.1:{llm_port}/v1"

    async def run_llm():
        async with await asyncio.start_server(fake_llm, "127.0.0.1", llm_port) as s:
            await s.serve_forever()

    threading.Thread(target=lambda: asyncio.run(run_llm()), daemon=True).start()
    app = Starlette(routes=[Route("/chat", chat)])
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="critical"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)

    names = ("langgraph", "langchain", "openai-agents", "pydantic-ai-slim", "starlette", "uvicorn")
    print("Python", sys.version.split()[0], *(f"{p} {version(p)}" for p in names))
    print(f"{REPEATS} runs per row\n\nThe user leaves while the refund tool is running")
    print(f"{'agent':<21}{'tool':<7}{'endpoint':<20}{'refund':<14}{'LLM asked again':<17}")
    label = {"plain": "StreamingResponse", "stop": "FIX, stop", "finish": "FIX, finish"}
    for tool, mode in (("async", "plain"), ("sync", "plain"), ("safe", "stop"), ("safe", "finish")):
        for agent in AGENTS:
            runs = several(agent, tool, mode, "paid", 1)
            again = ["yes" if count(r, "token") else "no" for r in runs]
            print(f"{agent:<21}{tool:<7}{label[mode]:<20}{tally([tool_result(r) for r in runs]):<14}{tally(again):<17}")
    print("\nThe LLM asks for two refunds at once, async tool, StreamingResponse")
    for agent in AGENTS:
        print(f"{agent:<21}{tally([tool_result(r) for r in several(agent, 'async two', 'plain', 'paid', 2)])}")
    print("\nThe user leaves while the LLM writes the answer (after 5 words)")
    for mode in ("plain", "stop", "finish"):
        for agent in AGENTS:
            words = [count(r, "token") for r in several(agent, "safe", mode, "token", 5)]
            spread = f"{min(words)}-{max(words)}" if len(set(words)) > 1 else words[0]
            print(f"{agent:<21}{label[mode]:<20}LLM wrote {spread} of {TOKENS} words")
    asyncio.run(resume_after_cut())
    server.should_exit = True
    time.sleep(0.3)


if __name__ == "__main__":
    main()

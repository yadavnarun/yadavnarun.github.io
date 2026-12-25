#!/usr/bin/env python3
"""Runs every window size through the history trimmers you have installed and counts what broke.

Needs trim_tool_history.py in the same folder. Trimmers that aren't installed are skipped:

    uv run --python 3.12 --with langchain==1.7.1 --with langchain-core==1.9.6 --with litellm==1.115.0 \
        --with openai-agents==0.30.0 --with pydantic-ai-slim==2.84.0 trimmer-window-sweep.py
    uv run --python 3.12 --with livekit-agents==1.9.7 trimmer-window-sweep.py

The histories are made up. No model is called: where a framework wants one, it gets a fake that
answers "ok" and writes down what it was sent. MIT licence.
"""
import asyncio
import logging
import os
import sys
import warnings

os.environ.update(LANGSMITH_TRACING="false", OPENAI_AGENTS_DISABLE_TRACING="1", OPENAI_API_KEY="none",
                  LITELLM_LOCAL_MODEL_COST_MAP="True", PYDANTIC_AI_NO_BANNER="1")
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trim_tool_history import check, trim  # noqa: E402

# "user", "text", or a pair: the calls in one model response, and which of them have a result
HEALTHY = {
    "one call per turn": ["user", ("a", "a"), "text", "user", ("b", "b"), "text", "user"],
    "two calls at once": ["user", ("ab", "ab"), "text", "user", ("cd", "cd"), "text", "user"],
    "chain of three":    ["user", "text", "user", ("a", "a"), ("b", "b"), ("c", "c"), "text", "user"],
    "inside the loop":   ["user", "text", "user", ("a", "a"), ("bc", "bc"), ("d", "d")],
}
ALREADY_BROKEN = {
    "call never answered, user moved on": ["user", ("a", "a"), "text", "user", ("b", ""), "user"],
    "ends on an unanswered call":         ["user", ("a", "a"), "text", "user", ("b", "")],
    "ends with one of two answered":      ["user", ("a", "a"), "text", "user", ("bc", "b")],
}
RESULT = "order 1042: shipped on Monday, two parcels, the second one arrives a day later than the first"


def render(steps, shape, reasoning=False):
    out = []
    for n, s in enumerate(steps):
        if isinstance(s, str):
            if s == "text" and reasoning:
                out.append({"type": "reasoning", "id": f"rs_{n}", "summary": []})
            out.append({"role": "user" if s == "user" else "assistant", "content": f"{s} number {n}"})
        elif shape == "chat":
            out.append({"role": "assistant", "content": "", "tool_calls": [
                {"id": c, "type": "function", "function": {"name": "look_up", "arguments": "{}"}} for c in s[0]]})
            out += [{"role": "tool", "tool_call_id": c, "content": RESULT} for c in s[1]]
        elif shape == "responses":
            if reasoning:
                out.append({"type": "reasoning", "id": f"rs_{n}", "summary": []})
            out += [{"type": "function_call", "id": f"fc_{c}", "call_id": c, "name": "look_up", "arguments": "{}"}
                    for c in s[0]]
            out += [{"type": "function_call_output", "call_id": c, "output": RESULT} for c in s[1]]
        else:
            out.append({"role": "assistant", "content": [
                {"type": "tool_use", "id": c, "name": "look_up", "input": {}} for c in s[0]]})
            if s[1]:
                out.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": c, "content": RESULT} for c in s[1]]})
    return out


def ids(messages):
    """Ids of calls and of results, read without the checker."""
    calls, results = set(), set()
    for m in messages:
        calls |= {c["id"] for c in m.get("tool_calls") or []}
        if m.get("role") == "tool":
            results.add(m["tool_call_id"])
        if m.get("type") in ("function_call", "function_call_output"):
            (calls if m["type"] == "function_call" else results).add(m["call_id"])
        for b in m["content"] if isinstance(m.get("content"), list) else []:
            if b.get("type") in ("tool_use", "tool_result"):
                (calls if b["type"] == "tool_use" else results).add(b.get("id") or b.get("tool_use_id"))
    return calls, results


def judge(steps, out):
    calls, results = ids(out)
    broken = bool(check(out))
    assert broken == (calls != results), "checker and plain id sets disagree"
    split = any(isinstance(s, tuple) and 0 < len(calls & set(s[0])) < len(s[0]) for s in steps)
    last = max(n for n, s in enumerate(steps) if s == "user")
    question = any(m.get("role") == "user" and f"user number {last}" in str(m.get("content")) for m in out)
    return broken, split and not broken, not question, not out


TRIMMERS = []


def trimmer(name, shape):
    def add(fn):
        TRIMMERS.append((name, shape, fn))
        return fn
    return add


# Each trimmer yields one output per window size, from 1 up to one less than everything.
def windows(m):
    return range(1, len(m))


for _shape, _label in (("chat", "OpenAI Chat"), ("responses", "OpenAI Responses"), ("anthropic", "Anthropic")):
    trimmer(f"messages[-n:], {_label}", _shape)(lambda m, s: (m[-n:] for n in windows(m)))
    trimmer(f"trim() from this note, {_label}", _shape)(lambda m, s: (trim(m, n) for n in windows(m)))

try:
    import langchain_core
    from langchain_core.messages import convert_to_messages, convert_to_openai_messages, trim_messages

    def lc(**settings):
        def run(m, s):
            for n in windows(m):
                yield convert_to_openai_messages(
                    trim_messages(convert_to_messages(m), max_tokens=n, token_counter=len, **settings))
        return run

    trimmer("LangChain trim_messages, defaults", "chat")(lc())
    trimmer("LangChain trim_messages, start_on=human", "chat")(lc(start_on="human"))
    trimmer("LangChain trim_messages, start_on=human, end_on=(human, tool)", "chat")(
        lc(start_on="human", end_on=("human", "tool")))
    trimmer("LangChain trim_messages, strategy=first", "chat")(lc(strategy="first"))
    print("langchain-core", langchain_core.__version__)
except ImportError:
    pass

try:
    import langchain
    from langchain.agents.middleware import ClearToolUsesEdit, SummarizationMiddleware
    from langchain_core.language_models import FakeListChatModel
    from langchain_core.messages import RemoveMessage

    @trimmer("LangChain SummarizationMiddleware, keep=(messages, n)", "chat")
    def summarize(m, s):
        for n in windows(m):
            mw = SummarizationMiddleware(FakeListChatModel(responses=["ok"]), trigger=("messages", 1),
                                         keep=("messages", n))
            new = mw.before_model({"messages": convert_to_messages(m)}, None)
            yield convert_to_openai_messages(
                [x for x in new["messages"] if not isinstance(x, RemoveMessage)]) if new else m

    @trimmer("LangChain ClearToolUsesEdit, keep=n", "chat")
    def clear(m, s):
        for n in range(sum(x["role"] == "tool" for x in m)):
            msgs = convert_to_messages(m)
            ClearToolUsesEdit(trigger=0, keep=n).apply(msgs, count_tokens=len)
            yield convert_to_openai_messages(msgs)

    def summary_input(repeat):
        """Loop history with longer tool results: does the summarizer still get to see the question?"""
        m = [{**x, "content": x["content"] * repeat} if x["role"] == "tool" else x
             for x in render(HEALTHY["inside the loop"], "chat")]
        lost = 0
        for n in range(1, 8):                               # the 7 windows where the question gets summarized
            asked = []

            class Fake(FakeListChatModel):
                def _call(self, messages, *a, **kw):
                    asked.append(str(messages))
                    return super()._call(messages, *a, **kw)
            SummarizationMiddleware(Fake(responses=["ok"]), trigger=("messages", 1), keep=("messages", n)).before_model(
                {"messages": convert_to_messages(m)}, None)
            lost += "user number 2" not in str(asked)
        return lost

    # The "Trim messages" example from LangChain's short-term memory page, December 2026, body unchanged
    from langchain.agents import create_agent
    from langchain.agents.middleware import before_model
    from langchain_core.language_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph.message import REMOVE_ALL_MESSAGES

    @before_model
    def docs_example(state, runtime):
        """Keep only the last few messages to fit context window."""
        messages = state["messages"]

        if len(messages) <= 3:
            return None  # No changes needed

        first_msg = messages[0]
        recent_messages = messages[-3:] if len(messages) % 2 == 0 else messages[-4:]
        new_messages = [first_msg] + recent_messages

        return {
            "messages": [
                RemoveMessage(id=REMOVE_ALL_MESSAGES),
                *new_messages
            ]
        }

    def look_up():
        """Look something up."""
        return RESULT

    def run_docs_example(turns):
        """turns: how many tool calls each model response makes, one list per user message."""
        sent = []

        class Fake(GenericFakeChatModel):
            def bind_tools(self, tools, **kw):
                return self

            def _generate(self, messages, *a, **kw):
                sent.append(convert_to_openai_messages(messages))
                return super()._generate(messages, *a, **kw)
        script = [AIMessage("", tool_calls=[{"name": "look_up", "args": {}, "id": f"c{t}{r}{k}"} for k in range(n)])
                  if n else AIMessage("ok") for t, turn in enumerate(turns) for r, n in enumerate(turn + [0])]
        agent = create_agent(Fake(messages=iter(script)), tools=[look_up], middleware=[docs_example],
                             checkpointer=InMemorySaver())
        for t in range(len(turns)):
            agent.invoke({"messages": f"question {t}"}, {"configurable": {"thread_id": "1"}})
        return [bool(check(m)) for m in sent]
    print("langchain", langchain.__version__)
except ImportError:
    pass

try:
    from importlib.metadata import version

    import litellm

    @trimmer("LiteLLM trim_messages, max_tokens=n", "chat")
    def lite(m, s):
        for budget in range(1, litellm.token_counter(model="", messages=m)):
            yield litellm.utils.trim_messages(m, max_tokens=budget)
    print("litellm", version("litellm"))
except ImportError:
    pass

try:
    from agents import Agent, RunConfig, Runner, SessionSettings, SQLiteSession
    from agents.testing import ScriptedModel, assistant_message

    async def agents_sdk(m, limit, callback=None):
        """Store everything but the last user message, send that one as the new input."""
        stored, new = (m[:-1], m[-1:]) if m[-1].get("role") == "user" else (m, [])
        session = SQLiteSession("s")
        await session.add_items(stored)
        model = ScriptedModel([[assistant_message("ok")]])
        await Runner.run(Agent(name="a", model=model), new, session=session, run_config=RunConfig(
            session_settings=SessionSettings(limit=limit), session_input_callback=callback, tracing_disabled=True))
        return [dict(x) for x in model.calls[0].input]

    @trimmer("OpenAI Agents SDK, SessionSettings(limit=n)", "responses")
    def session_limit(m, s):
        stored = len(m) - (m[-1].get("role") == "user")
        return (asyncio.run(agents_sdk(m, n)) for n in range(1, stored))
    print("openai-agents", version("openai-agents"))
except ImportError:
    pass

try:
    import pydantic_ai
    from pydantic_ai import messages as pm
    from pydantic_ai.capabilities import ProcessHistory
    from pydantic_ai.models.function import FunctionModel

    def to_pydantic(m):
        out = []
        for x in m:
            if x["role"] == "assistant":
                out.append(pm.ModelResponse(parts=[pm.ToolCallPart("look_up", "{}", c["id"]) for c in
                                                   x.get("tool_calls") or []] or [pm.TextPart(x["content"])]))
                continue
            part = (pm.UserPromptPart(x["content"]) if x["role"] == "user" else
                    pm.ToolReturnPart("look_up", x["content"], x["tool_call_id"]))
            if x["role"] == "tool" and isinstance(out[-1], pm.ModelRequest):
                out[-1].parts.append(part)
            else:
                out.append(pm.ModelRequest(parts=[part]))
        return out

    def from_pydantic(messages):
        out = []
        for x in messages:
            if isinstance(x, pm.ModelResponse):
                calls = [{"id": p.tool_call_id} for p in x.parts if isinstance(p, pm.ToolCallPart)]
                out.append({"role": "assistant", "content": "", **({"tool_calls": calls} if calls else {})})
            for p in x.parts if isinstance(x, pm.ModelRequest) else []:
                out.append({"role": "tool", "tool_call_id": p.tool_call_id} if isinstance(p, pm.ToolReturnPart)
                           else {"role": "user", "content": p.content})
        return out

    @trimmer("Pydantic AI, messages[-n:] in ProcessHistory", "chat")
    def pydantic_slice(m, s):
        history = to_pydantic(m)
        for n in windows(history):
            sent = []

            def fake(messages, info):
                sent.append(from_pydantic(messages))
                return pm.ModelResponse(parts=[pm.TextPart("ok")])
            agent = pydantic_ai.Agent(FunctionModel(fake), capabilities=[ProcessHistory(lambda ms, n=n: ms[-n:])])
            new = m[-1]["content"] if m[-1]["role"] == "user" else None
            agent.run_sync(new, message_history=history[:-1] if new else history)
            yield sent[0]
    print("pydantic-ai", pydantic_ai.__version__)
except ImportError:
    pass

try:
    from livekit.agents import __version__ as lk_version
    from livekit.agents import llm

    @trimmer("LiveKit ChatContext.truncate(max_items=n)", "responses")
    def livekit(m, s):
        for n in windows(m):
            ctx = llm.ChatContext.empty()
            for x in m:
                if x.get("type") == "function_call":
                    ctx.items.append(llm.FunctionCall(call_id=x["call_id"], name="look_up", arguments="{}"))
                elif x.get("type") == "function_call_output":
                    ctx.items.append(llm.FunctionCallOutput(call_id=x["call_id"], name="look_up",
                                                            output=x["output"], is_error=False))
                else:
                    ctx.add_message(role=x["role"], content=x["content"])
            yield [{"type": i.type, "call_id": i.call_id} if i.type != "message" else
                   {"role": i.role, "content": i.text_content} for i in ctx.truncate(max_items=n).items]
    print("livekit-agents", lk_version)
except ImportError:
    pass


def main():
    print(f"\n{'healthy histories':64} {'windows':>7} {'broken':>6} {'split':>6} {'no question':>11} {'empty':>5}")
    for name, shape, fn in sorted(TRIMMERS):
        total, detail = [0] * 5, []
        for label, steps in HEALTHY.items():
            rows = [judge(steps, out) for out in fn(render(steps, shape), steps)]
            sums = [len(rows)] + [sum(r[k] for r in rows) for k in range(4)]
            total = [a + b for a, b in zip(total, sums)]
            detail.append(f"{label} {sums[1]}/{sums[2]}/{sums[3]}/{sums[4]} of {sums[0]}")
        print(f"{name:64} {total[0]:7} {total[1]:6} {total[2]:6} {total[3]:11} {total[4]:5}")
        if "-v" in sys.argv:
            print("      " + "; ".join(detail))

    print("\nhistories that were broken before trimming: windows still broken after it")
    for name, shape, fn in sorted(TRIMMERS):
        cells = []
        for label, steps in ALREADY_BROKEN.items():
            try:
                rows = [judge(steps, out) for out in fn(render(steps, shape), steps)]
                cells.append(f"{sum(r[0] for r in rows)} of {len(rows)}")
            except Exception as e:                          # refusing is a fine answer here
                cells.append("raises " + type(e).__name__)
        print(f"{name:64} " + " | ".join(cells))

    if "summary_input" in globals():
        print("\nSummarizationMiddleware inside the loop: windows where the summarizer never saw the question")
        for repeat in (1, 200):
            print(f"  tool results of {len(RESULT) * repeat:6} characters   {summary_input(repeat)} of 7")

    if "run_docs_example" in globals():
        print("\nLangChain docs example inside create_agent, 4 user messages: requests that were broken")
        for label, turns in (("no tools", [[]] * 4), ("one call per turn", [[1]] * 4), ("two calls at once", [[2]] * 4),
                             ("chain of three", [[1, 1, 1]] * 4)):
            bad = run_docs_example(turns)
            first = f", first one is request {bad.index(True) + 1}" if any(bad) else ""
            print(f"  {label:20} {sum(bad)} of {len(bad)}{first}")

    if "agents_sdk" in globals():
        def keep_complete_turns(history, new_input):        # from the SDK's Sessions guide
            if not history:
                return new_input
            for index, item in enumerate(history):
                if item.get("role") == "user":
                    return history[index:] + new_input
            raise ValueError("Increase the history limit to include a complete turn.")

        print("\nOpenAI Agents SDK with reasoning items: windows with a function call whose reasoning was cut off")
        for label, callback in (("limit only", None), ("limit and the guide's callback", keep_complete_turns)):
            bad = split = refused = count = 0
            for steps in list(HEALTHY.values())[:3]:
                m = render(steps, "responses", reasoning=True)
                for n in range(1, len(m) - 1):
                    count += 1
                    try:
                        out = asyncio.run(agents_sdk(m, n, callback))
                    except ValueError:
                        refused += 1
                        continue
                    # in these histories every function call sits right behind its reasoning item
                    first = next((i for i, x in enumerate(out) if x.get("type") == "function_call"), None)
                    bad += first is not None and not any(x.get("type") == "reasoning" for x in out[:first])
                    split += judge(steps, out)[1]
            print(f"  {label:32} {bad} of {count}, split {split}, refused {refused}")


if __name__ == "__main__":
    main()

"""Reproduces the tables in "what still gets through when you mask customer data".

  pip install langchain langchain-openai litellm openai-agents    (any that are missing are skipped)
  python pii-masker-probe.py            needs pii_leak_check.py and pii_placeholders.py next to it

Refuses to start while the internet is reachable. On a Mac:
  sandbox-exec -p '(version 1)(allow default)(deny network*)(allow network-bind (local ip "localhost:*"))(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))' python pii-masker-probe.py
The model is fake and local, all people are made up. Tested on Python 3.12 with langchain 1.7.1,
langchain-openai 1.8.11, litellm 1.115.0 and openai-agents 0.30.0.
"""
import asyncio
import copy
import json
import logging
import os
import socket
import sys
import types
import warnings

os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false",
                  OPENAI_AGENTS_DISABLE_TRACING="1", OPENAI_API_KEY="dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pii_leak_check import FORMATS, HARMLESS, LeakCheck, call_tool, survives  # noqa: E402

logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")


def refuse_if_online():
    for target in (("1.1.1.1", 443), ("8.8.8.8", 53), ("example.com", 443)):
        try:
            socket.create_connection(target, 4).close()
        except OSError as e:
            print(f"block check  {target[0]:<12} {type(e).__name__}")
        else:
            sys.exit(f"{target[0]} is reachable. Run this with the network blocked.")


def missing(module):
    try:
        __import__(module)
    except ImportError:
        print(f"\n{module}: not installed, skipped")
        return True
    return False


def show(title, rows):
    print(f"\n== {title}")
    for row in rows:
        print("  " + "".join(f"{str(c):<34}" for c in row[:-1]) + str(row[-1]))


# ---------------------------------------------------------------- LangChain
def lc_model(check, **kw):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="fake", base_url=check.url, api_key="dummy", max_retries=0, use_responses_api=False, **kw)


def pii(everything, types_=("email", "credit_card", "ip", "mac_address", "url"), strategy="redact"):
    from langchain.agents.middleware import PIIMiddleware
    extra = {"apply_to_output": True, "apply_to_tool_results": True} if everything else {}
    return [PIIMiddleware(t, strategy=strategy, **extra) for t in types_]


def conversation(middleware):
    """Two turns with a different made-up address in every place, in one saved thread."""
    from langchain.agents import create_agent
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    with LeakCheck() as check:
        p = {k: check.plant(k, f"{v}@example.com") for k, v in {
            "system prompt": "nisha.pillai", "old user message": "kabir.sen", "old reply": "leela.das",
            "old tool arguments": "arjun.mehta", "old tool result": "tara.bose", "user message": "asha.rao",
            "tool result": "meera.iyer", "new tool arguments": "vikram.shah", "final answer": "rohan.gill"}.items()}
        got = []

        @tool
        def find_customer(email: str) -> str:
            """Find a customer."""
            got.append(email)
            return json.dumps({"partner_email": p["tool result"].text})

        old = [HumanMessage(p["old user message"].text),
               AIMessage("", tool_calls=[{"name": "find_customer", "args": {"email": p["old tool arguments"].text}, "id": "c0"}]),
               ToolMessage(p["old tool result"].text, tool_call_id="c0"), AIMessage(p["old reply"].text)]
        saver = InMemorySaver()
        agent = create_agent(lc_model(check), [find_customer], middleware=middleware, checkpointer=saver,
                             system_prompt=p["system prompt"].text)
        config = {"configurable": {"thread_id": "1"}}
        check.replies = [call_tool("find_customer", {"email": p["new tool arguments"].text}), p["final answer"].text, "Bye."]
        first = agent.invoke({"messages": [*old, HumanMessage(p["user message"].text)]}, config)
        agent.invoke({"messages": [("user", "Thanks!")]}, config)
        saved = " ".join(str(c.checkpoint["channel_values"]) + str(c.pending_writes) for c in saver.list(config))
        latest = str(agent.get_state(config).values["messages"])
        rows = [(label, status, places[0] if places else "", "raw" if p[label].value in saved else "clean",
                 "raw" if p[label].value in latest else "clean") for label, status, places in check.results()]
        return rows, got, first["messages"][-1].content, check


def langchain_places():
    for title, middleware in (("no masker", []), ("default settings", pii(False)), ("everything on", pii(True))):
        rows, got, answer, _ = conversation(middleware)
        show(f"LangChain, {title}: place / what the model got / where / in any checkpoint / in the latest state", rows)
        print("  the tool received:", got[0].split()[0], "  the user sees:", answer.split()[0])
    from pii_placeholders import PATTERNS, Placeholders
    masker = Placeholders(PATTERNS, restore_for={"find_customer"})
    rows, got, answer, _ = conversation([masker])
    show("LangChain, pii_placeholders.py: place / what the model got / where / checkpoint / state", rows)


def langchain_formats(middleware):
    from langchain.agents import create_agent
    out = {}
    with LeakCheck() as check:
        agent = create_agent(lc_model(check), [], middleware=middleware)
        for kind, name, sentence, value in FORMATS:
            agent.invoke({"messages": [("user", sentence.format(value))]})
            out[kind, name] = survives(value, check.requests[-1]["messages"][-1]["content"]), check.requests[-1]["messages"][-1]["content"]
        for name, text in HARMLESS:
            agent.invoke({"messages": [("user", text)]})
            sent = check.requests[-1]["messages"][-1]["content"]
            out["harmless", name] = "kept" if sent == text else "CHANGED", sent
    return out


def langchain_spoken():
    """A spoken address goes in, the model writes it out properly, and it stays in the history."""
    from langchain.agents import create_agent
    from langchain_core.tools import tool

    @tool
    def send_receipt(to: str) -> str:
        """Send a receipt."""
        return "sent"
    with LeakCheck([call_tool("send_receipt", {"to": "asha.rao@example.com"}), "Sent."]) as check:
        create_agent(lc_model(check), [send_receipt], middleware=pii(True)).invoke(
            {"messages": [("user", "Send it to asha dot rao at example dot com")]})
        print("\n== LangChain, everything on, spoken address. Second request to the model:")
        for m in check.requests[1]["messages"]:
            print("  ", json.dumps({k: v for k, v in m.items() if k in ("role", "content", "tool_calls") and v}))


def langchain_stream():
    from langchain.agents import create_agent
    from langchain_core.tools import tool

    @tool
    def find_customer(email: str) -> str:
        """Find a customer."""
        return json.dumps({"email": "meera.iyer@example.com"})
    values = {"tool arguments": "vikram.shah@example.com", "tool result": "meera.iyer@example.com",
              "final answer": "rohan.gill@example.com"}
    rows = []
    for title, on in (("default", False), ("everything on", True)):
        for mode in ("messages", "updates", "v3 events"):
            with LeakCheck([call_tool("find_customer", {"email": values["tool arguments"]}),
                            "The address is " + values["final answer"] + ", all good."]) as check:
                agent = create_agent(lc_model(check, streaming=True), [find_customer], middleware=pii(on))
                task = {"messages": [("user", "hi")]}
                if mode == "v3 events":
                    seen = [str(e) for e in agent.stream_events(task, version="v3")]
                    text = "".join(seen)
                else:
                    text, joined = "", ""
                    for part in agent.stream(task, stream_mode=mode):
                        text += str(part)
                        if mode == "messages":
                            chunk = part[0]
                            joined += str(chunk.content) + "".join(c.get("args") or "" for c in getattr(chunk, "tool_call_chunks", []))
                    text += joined
                assert not on or "[REDACTED_EMAIL]" in text, "nothing was masked, so this row means nothing"
                sent = json.dumps(check.requests[-1])
                rows.append((title, mode, ", ".join(k for k, v in values.items() if v in text) or "nothing",
                             ", ".join(k for k, v in values.items() if v in sent) or "nothing"))
    show("LangChain streaming: setting / stream mode / raw in the stream / raw in the next request to the model", rows)


def langchain_breaks():
    """The model copies the address it can see into the tool call, like a real one would try to."""
    import re
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    from pii_placeholders import PATTERNS, Placeholders
    got = []

    @tool
    def change_email(old: str, new: str) -> str:
        """Change a customer's email."""
        got.append((old, new))
        return "changed"

    def copy(body):
        words = re.findall(r"from (\S+) to (\S+)$", body["messages"][-1]["content"])[0]
        return call_tool("change_email", {"old": words[0], "new": words[1]})
    rows = []
    for name, middleware in [(s, pii(False, ["email"], s)) for s in ("redact", "mask", "hash")] + [
            ("placeholders", [Placeholders(PATTERNS, {"change_email"})]), ("placeholders, tool not listed", [Placeholders(PATTERNS)])]:
        with LeakCheck([copy, "Done."]) as check:
            create_agent(lc_model(check), [change_email], middleware=middleware).invoke(
                {"messages": [("user", "Change my email from asha.rao@example.com to asha.new@example.com")]})
            rows.append((name, got[-1][0], got[-1][1]))
    show("What the tool receives: strategy / old / new", rows)
    import hashlib
    listed = {hashlib.sha256(f"customer{i}@example.com".encode()).hexdigest()[:8]: i for i in range(100_000)}
    target = "customer73520@example.com"
    from langchain.agents.middleware import PIIMiddleware
    masked = PIIMiddleware("email", strategy="hash")._process_content(target)[0]
    print("  hash looked up in a list of 100,000 addresses:", masked, "-> customer", listed.get(masked[12:20]))


# ---------------------------------------------------------------- LiteLLM
def fake_fastapi():
    """litellm's proxy imports fastapi. If it isn't installed, an empty stand-in is enough for this."""
    try:
        import fastapi  # noqa: F401
    except ImportError:
        class HTTPException(Exception):
            def __init__(self, status_code=500, detail=None, headers=None):
                self.status_code, self.detail = status_code, detail
        module = types.ModuleType("fastapi")
        module.__path__ = []
        module.HTTPException = HTTPException
        module.__getattr__ = lambda name: type(name, (), {"__init__": lambda self, *a, **k: None})
        sys.modules["fastapi"] = module
        print("\nfastapi is not installed, using a stand-in for its exception class")


async def litellm_send(check, guardrail, messages):
    """The gateway's own pre-call path for a guardrail, then a real litellm call to the fake model."""
    import litellm
    from litellm.proxy._types import UserAPIKeyAuth
    from litellm.proxy.guardrails.guardrail_hooks.unified_guardrail.unified_guardrail import UnifiedLLMGuardrails
    data = {"model": "openai/fake", "messages": copy.deepcopy(messages), "guardrail_to_apply": guardrail}
    if guardrail:
        data = await UnifiedLLMGuardrails().async_pre_call_hook(UserAPIKeyAuth(), None, data, "acompletion")
    await litellm.acompletion(model="openai/fake", messages=data["messages"], api_base=check.url, api_key="dummy", num_retries=0)
    return check.requests[-1]


def content_filter(names):
    from litellm.proxy.guardrails.guardrail_hooks.litellm_content_filter.content_filter import ContentFilterGuardrail
    from litellm.types.guardrails import ContentFilterAction, ContentFilterPattern
    return ContentFilterGuardrail(guardrail_name="probe", event_hook="pre_call", default_on=True, patterns=[
        ContentFilterPattern(pattern_type="prebuilt", pattern_name=n, action=ContentFilterAction.MASK) for n in names])


def pattern_sets():
    from litellm.proxy.guardrails.guardrail_hooks.litellm_content_filter.patterns import PATTERN_CATEGORIES
    every = [n for c, names in PATTERN_CATEGORIES.items() if "PII" in c or c == "Payment Card Patterns" for n in names]
    return {"three": ["email", "credit_card", "us_phone"], "every": every}


def litellm_formats(names):
    async def run():
        out = {}
        guardrail = content_filter(names)
        with LeakCheck() as check:
            for kind, name, sentence, value in FORMATS:
                sent = (await litellm_send(check, guardrail, [{"role": "user", "content": sentence.format(value)}]))["messages"][-1]["content"]
                out[kind, name] = survives(value, sent), sent
            for name, text in HARMLESS:
                sent = (await litellm_send(check, guardrail, [{"role": "user", "content": text}]))["messages"][-1]["content"]
                out["harmless", name] = "kept" if sent == text else "CHANGED", sent
        return out
    return asyncio.run(run())


def presidio(check, **kw):
    """LiteLLM's Presidio guardrail with a stand-in analyzer that knows every planted address.
    So this shows WHERE it looks. It says nothing about what the real Presidio detects."""
    from litellm.proxy.guardrails.guardrail_hooks.presidio import _OPTIONAL_PresidioPIIMasking as Presidio
    guardrail = Presidio(mock_testing=True, guardrail_name="probe", event_hook="pre_call", default_on=True, **kw)

    async def analyze_text(text, presidio_config=None, request_data=None):
        found = [{"entity_type": "EMAIL_ADDRESS", "start": text.index(p.value), "end": text.index(p.value) + len(p.value), "score": 1.0}
                 for p in check.plants if p.value in text]
        return found

    async def anonymize_text(text, analyze_results, **_):
        for r in sorted(analyze_results, key=lambda r: -r["start"]):
            text = text[:r["start"]] + "<EMAIL_ADDRESS>" + text[r["end"]:]
        return text
    guardrail.analyze_text, guardrail.anonymize_text = analyze_text, anonymize_text
    return guardrail


def litellm_places():
    async def run(make):
        with LeakCheck() as check:
            p = {k: check.plant(k, f"{v}@example.com") for k, v in {
                "system prompt": "nisha.pillai", "old user message": "kabir.sen", "tool arguments": "arjun.mehta",
                "tool result": "tara.bose", "assistant reply": "leela.das", "user message": "asha.rao"}.items()}
            messages = [{"role": "system", "content": p["system prompt"].text}, {"role": "user", "content": p["old user message"].text},
                        call_tool("find_customer", {"email": p["tool arguments"].text}),
                        {"role": "tool", "tool_call_id": "call_1", "content": p["tool result"].text},
                        {"role": "assistant", "content": p["assistant reply"].text}, {"role": "user", "content": p["user message"].text}]
            await litellm_send(check, make(check), messages)
            return {label: status for label, status, _ in check.results()}
    setups = {"no guardrail": lambda c: None, "content filter, email": lambda c: content_filter(["email"]),
              "Presidio, no entity list": lambda c: presidio(c),
              "Presidio, entity list": lambda c: presidio(c, pii_entities_config={"EMAIL_ADDRESS": "MASK"})}
    results = {name: asyncio.run(run(make)) for name, make in setups.items()}
    show("LiteLLM: place / " + " / ".join(setups), [(place, *(r[place] for r in results.values())) for place in results["no guardrail"]])


# ---------------------------------------------------------------- OpenAI Agents SDK
def openai_agents():
    from agents import (Agent, GuardrailFunctionOutput, InputGuardrail, InputGuardrailTripwireTriggered, ModelSettings,
                        OpenAIChatCompletionsModel, RunConfig, Runner, function_tool)
    from agents.run_config import ModelInputData
    from openai import AsyncOpenAI
    import re

    async def run(guard=None, filtered=False):
        with LeakCheck() as check:
            user, args, result = (check.plant(k, v + "@example.com") for k, v in
                                  (("user message", "asha.rao"), ("tool arguments", "vikram.shah"), ("tool result", "meera.iyer")))
            check.replies = [call_tool("find_customer", {"email": args.text}), "Done."]

            @function_tool
            def find_customer(email: str) -> str:
                """Find a customer."""
                return result.text

            async def slow_check(context, agent, text):
                await asyncio.sleep(0.5)                       # a detector that takes half a second
                return GuardrailFunctionOutput(output_info=None, tripwire_triggered="@" in str(text))

            def clean(data):
                text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]*\w", "[EMAIL]", json.dumps(data.model_data.input))
                return ModelInputData(input=json.loads(text), instructions=data.model_data.instructions)
            agent = Agent("probe", tools=[find_customer], model_settings=ModelSettings(),
                          model=OpenAIChatCompletionsModel("fake", AsyncOpenAI(base_url=check.url, api_key="dummy", max_retries=0)),
                          input_guardrails=[] if guard is None else [InputGuardrail(slow_check, run_in_parallel=guard == "parallel")])
            stopped = "no"
            try:
                await Runner.run(agent, user.text, run_config=RunConfig(call_model_input_filter=clean if filtered else None))
            except InputGuardrailTripwireTriggered:
                stopped = "yes"
            return stopped, len(check.requests), ", ".join(f"{label}: {status}" for label, status, _ in check.results())
    show("OpenAI Agents SDK: setup / run stopped / requests the model got / result", [
        ("nothing", *asyncio.run(run())), ("guardrail, default (parallel)", *asyncio.run(run("parallel"))),
        ("guardrail, run_in_parallel=False", *asyncio.run(run("blocking"))), ("call_model_input_filter", *asyncio.run(run(filtered=True)))])


if __name__ == "__main__":
    refuse_if_online()
    formats = {}
    if not (missing("langchain") or missing("langchain_openai")):
        langchain_places()
        langchain_spoken()
        langchain_stream()
        langchain_breaks()
        formats["LangChain"] = langchain_formats(pii(True))
    if not missing("litellm"):
        fake_fastapi()
        litellm_places()
        sets = pattern_sets()
        print("  patterns in the 'every' set:", len(sets["every"]))
        for name, patterns in sets.items():
            formats["LiteLLM " + name] = litellm_formats(patterns)
    if not missing("agents"):
        openai_agents()
    if "LangChain" in formats:
        from pii_placeholders import PATTERNS, Placeholders
        formats["pii_placeholders"] = langchain_formats([Placeholders(PATTERNS)])
    if formats:
        words = {"yes": "GOT THROUGH", "no": "caught"}
        keys = list(next(iter(formats.values())))
        show("Formats: " + " / ".join(["kind", "format", *formats]),
             [(*key, *(words.get(f[key][0], f[key][0]) for f in formats.values())) for key in keys])
        if "-v" in sys.argv:
            for key in keys:
                print(key, [f[key][1] for f in formats.values()])

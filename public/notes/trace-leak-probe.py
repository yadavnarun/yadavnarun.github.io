#!/usr/bin/env python3
"""Which parts of a conversation end up in your agent library's outgoing trace data?

Runs one made-up support chat through each library it finds installed, with a different
marker word in the system prompt, user message, tool arguments, tool result, model reply,
tool error and metadata. A fake model and a fake trace collector listen on 127.0.0.1.
It prints which markers reached the collector, and which outside hosts were asked for.

It refuses to start while the internet is reachable. Block it first:

  macOS   sandbox-exec -p '(version 1)(allow default)(deny network*)(allow network-bind (local ip "localhost:*"))(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))' python trace-leak-probe.py
  Linux   unshare -rn sh -c 'ip link set lo up && exec python trace-leak-probe.py'
          (not tested by me)

Libraries, any subset: openai-agents, pydantic-ai-slim[openai] plus
opentelemetry-exporter-otlp-proto-http, langchain plus langchain-openai, litellm,
livekit-agents. Pick cases by name: python trace-leak-probe.py langsmith litellm
PROBE_DUMP=some/folder keeps the raw trace bodies so you can read them.
No real keys are needed. Any it finds in the environment are removed for the run.
"""
import asyncio
import gzip
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MARKS = {
    "system": "ZQSYSTEM", "user": "ZQUSER", "args": "ZQARGS", "result": "ZQRESULT",
    "reply": "ZQREPLY", "error": "ZQERROR", "meta": "ZQMETA",
}
SYSTEM = f"You are a support agent for a made-up shop. {MARKS['system']}"
USER = f"Where is my order? {MARKS['user']}"
ARGS = json.dumps({"order_id": MARKS["args"]})
RESULT = f"Order found, address on file {MARKS['result']}"
REPLY = f"It arrives on Tuesday. {MARKS['reply']}"
FAILURE = f"no customer named {MARKS['error']}"
MODEL_PATHS = ("/v1/responses", "/v1/chat/completions")

# name -> (module that must be installed, extra environment, what it shows)
OTLP = {"OTEL_EXPORTER_OTLP_ENDPOINT": "{base}"}
LS = {"LANGSMITH_API_KEY": "dummy", "LANGSMITH_ENDPOINT": "{base}/langsmith"}
LS_ON = {**LS, "LANGSMITH_TRACING": "true"}
LS_HIDE = {**LS_ON, "LANGSMITH_HIDE_INPUTS": "true", "LANGSMITH_HIDE_OUTPUTS": "true"}
LL = {"LANGSMITH_API_KEY": "dummy", "LANGSMITH_BASE_URL": "{base}/langsmith"}
OA_OFF = {"OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA": "false"}
CASES = {
    "openai-agents: as installed, real address": ("agents", {}, "real"),
    "openai-agents: as installed": ("agents", {}, ""),
    "openai-agents: as installed, tool fails": ("agents", {}, "fail"),
    "openai-agents: Chat Completions model": ("agents", {}, "chat"),
    "openai-agents: Chat Completions model, content off": ("agents", OA_OFF, "chat"),
    "openai-agents: content off": ("agents", OA_OFF, ""),
    "openai-agents: content off, tool fails": ("agents", OA_OFF, "fail"),
    "openai-agents: OPENAI_AGENTS_DISABLE_TRACING=1":
        ("agents", {"OPENAI_AGENTS_DISABLE_TRACING": "1"}, ""),
    "pydantic-ai: exporter set up, not instrumented": ("pydantic_ai", OTLP, "plain"),
    "pydantic-ai: instrument_all()": ("pydantic_ai", OTLP, ""),
    "pydantic-ai: instrument_all(), tool fails": ("pydantic_ai", OTLP, "fail"),
    "pydantic-ai: include_content=False": ("pydantic_ai", OTLP, "off"),
    "pydantic-ai: include_content=False, tool fails": ("pydantic_ai", OTLP, "off fail"),
    "langsmith: langchain, key set, tracing not set": ("langchain", LS, ""),
    "langsmith: LANGSMITH_TRACING=true, real address":
        ("langchain", {"LANGSMITH_API_KEY": "dummy", "LANGSMITH_TRACING": "true"}, "real"),
    "langsmith: LANGSMITH_TRACING=true": ("langchain", LS_ON, ""),
    "langsmith: hide inputs and outputs": ("langchain", LS_HIDE, ""),
    "langsmith: hide inputs and outputs, tool fails": ("langchain", LS_HIDE, "fail"),
    "langsmith: hide inputs, outputs, metadata":
        ("langchain", {**LS_HIDE, "LANGSMITH_HIDE_METADATA": "true"}, ""),
    "langsmith: hide all three plus an anonymizer, tool fails":
        ("langchain", LS_ON, "anon fail"),
    "litellm: no callback": ("litellm", LL, "plain"),
    "litellm: langsmith callback, real address":
        ("litellm", {"LANGSMITH_API_KEY": "dummy"}, "real"),
    "litellm: langsmith callback": ("litellm", LL, ""),
    "litellm: langsmith callback, model call fails": ("litellm", LL, "fail"),
    "litellm: turn_off, success_callback only, model call fails":
        ("litellm", LL, "off success fail"),
    "litellm: turn_off_message_logging": ("litellm", LL, "off"),
    "litellm: turn_off_message_logging, model call fails": ("litellm", LL, "off fail"),
    "livekit-agents: no tracer provider": ("livekit.agents", OTLP, "plain"),
    "livekit-agents: only the app's global provider": ("livekit.agents", OTLP, "global"),
    "livekit-agents: global provider, LIVEKIT_TELEMETRY_ALLOW_PII=0":
        ("livekit.agents", {**OTLP, "LIVEKIT_TELEMETRY_ALLOW_PII": "0"}, "global"),
    "livekit-agents: set_tracer_provider()": ("livekit.agents", OTLP, ""),
    "livekit-agents: set_tracer_provider(), tool fails": ("livekit.agents", OTLP, "fail"),
    "livekit-agents: allow_pii=False": ("livekit.agents", OTLP, "off"),
    "livekit-agents: allow_pii=False, tool fails": ("livekit.agents", OTLP, "off fail"),
}


# ---------------------------------------------------------------- the two fake servers
def unpack(body, encoding):
    """Plain bytes of a request body. Raises if we can't read it, so nothing slips by."""
    if encoding in ("", "identity"):
        return body
    if encoding == "gzip":
        return gzip.decompress(body)
    if encoding == "deflate":
        return zlib.decompress(body)
    raise ValueError(f"can't read content-encoding {encoding!r}")


class Local(BaseHTTPRequestHandler):
    traces, asked_for, problems, model_calls = [], set(), [], 0

    def log_message(self, *a):
        pass

    def answer(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_CONNECT(self):           # we are also the HTTPS proxy: note the host, refuse
        Local.asked_for.add(self.path)
        self.send_error(403)

    def do_GET(self):
        self.answer(200, {})

    def do_POST(self):
        if "chunked" in self.headers.get("Transfer-Encoding", ""):
            body = b""
            while size := int(self.rfile.readline().split(b";")[0], 16):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path in MODEL_PATHS:
            Local.model_calls += 1
            if b"fake-broken" in body:      # a provider error that quotes the request
                return self.answer(400, {"error": {"message": f"bad input: {MARKS['error']}"}})
            return self.answer(200, fake_model(self.path, json.loads(body)))
        try:
            Local.traces.append(unpack(body, self.headers.get("Content-Encoding", "")))
        except Exception as e:
            Local.problems.append(f"{self.path}: {e!r}")
        self.answer(200, {})

    do_PATCH = do_POST


def fake_model(path, request):
    """First call: ask for the tool. Once a tool result is in the request: the reply."""
    if path == "/v1/responses":
        done = any(i.get("type") == "function_call_output" for i in request["input"])
        item = ({"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": REPLY, "annotations": []}]}
                if done else
                {"type": "function_call", "id": "fc_1", "call_id": "call_1",
                 "name": "find_order", "arguments": ARGS, "status": "completed"})
        return {"id": "resp_1", "object": "response", "created_at": 1, "model": "fake",
                "status": "completed", "output": [item], "tools": [], "tool_choice": "auto",
                "parallel_tool_calls": False, "usage": {
                    "input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                    "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0}}}
    done = any(m["role"] == "tool" for m in request["messages"])
    message = {"role": "assistant", "content": REPLY} if done else {
        "role": "assistant", "content": None, "tool_calls": [
            {"id": "call_1", "type": "function",
             "function": {"name": "find_order", "arguments": ARGS}}]}
    return {"id": "chatcmpl-1", "object": "chat.completion", "created": 1, "model": "fake",
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "stop" if done else "tool_calls"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


# ---------------------------------------------------------------- one chat per library
def the_tool(how):
    def find_order(order_id: str) -> str:
        """Look up an order."""
        if "fail" in how:
            raise ValueError(FAILURE)
        return RESULT
    return find_order


def otel_provider():
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    return provider


def run_agents(how, base):
    from agents import (Agent, RunConfig, Runner, flush_traces, function_tool,
                        set_default_openai_api)
    if how == "chat":
        set_default_openai_api("chat_completions")
    if how != "real":       # same exporter, pointed at this machine
        from agents.tracing.processors import default_exporter
        default_exporter().endpoint = base + "/openai-traces"
    agent = Agent(name="Support", instructions=SYSTEM, model="fake",
                  tools=[function_tool(the_tool(how))])
    Runner.run_sync(agent, USER,
                    run_config=RunConfig(trace_metadata={"customer": MARKS["meta"]}))
    flush_traces()


def run_pydantic_ai(how, base):
    from opentelemetry import trace
    from pydantic_ai import Agent, InstrumentationSettings
    from pydantic_ai.models.openai import OpenAIChatModel
    provider = otel_provider()
    trace.set_tracer_provider(provider)
    if "off" in how:
        Agent.instrument_all(InstrumentationSettings(include_content=False))
    elif how != "plain":
        Agent.instrument_all()
    agent = Agent(OpenAIChatModel("fake"), instructions=SYSTEM, tools=[the_tool(how)])
    try:
        agent.run_sync(USER, metadata={"customer": MARKS["meta"]})
    finally:
        provider.shutdown()


def run_langchain(how, base):
    from langchain.agents import create_agent
    from langchain_core.tracers.langchain import wait_for_all_tracers
    from langchain_openai import ChatOpenAI
    from langsmith import Client, tracing_context
    client = None
    if "anon" in how:
        client = Client(hide_inputs=True, hide_outputs=True, hide_metadata=True,
                        anonymizer=lambda d: {k: "hidden" for k in d})
    agent = create_agent(ChatOpenAI(model="fake"), [the_tool(how)], system_prompt=SYSTEM)
    try:
        with tracing_context(client=client):
            agent.invoke({"messages": [("user", USER)]},
                         config={"metadata": {"customer": MARKS["meta"]}})
    finally:
        wait_for_all_tracers()
        if client:
            client.flush()


def run_litellm(how, base):
    import litellm
    if "success" in how:
        litellm.success_callback = ["langsmith"]
    elif how != "plain":
        litellm.callbacks = ["langsmith"]
        os.environ["LANGSMITH_BATCH_SIZE"] = "1"
    litellm.turn_off_message_logging = "off" in how
    model = "openai/fake-broken" if "fail" in how else "openai/fake"

    async def chat():
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
        tools = [{"type": "function", "function": {"name": "find_order", "parameters": {
            "type": "object", "properties": {"order_id": {"type": "string"}}}}}]
        for _ in range(2):
            try:
                r = await litellm.acompletion(model, messages, tools=tools,
                                              metadata={"customer": MARKS["meta"]})
            except litellm.BadRequestError:
                break
            messages += [r.choices[0].message.model_dump(exclude_none=True),
                         {"role": "tool", "tool_call_id": "call_1", "content": RESULT}]
        await asyncio.sleep(3)      # the callback sends in the background
    asyncio.run(chat())


def run_livekit(how, base):
    from livekit.agents import Agent, AgentSession, llm
    from livekit.agents.telemetry import set_tracer_provider

    class FakeStream(llm.LLMStream):
        async def _run(self):
            done = any(i.type == "function_call_output" for i in self._chat_ctx.items)
            call = llm.FunctionToolCall(name="find_order", arguments=ARGS, call_id="call_1")
            delta = (llm.ChoiceDelta(role="assistant", content=REPLY) if done
                     else llm.ChoiceDelta(role="assistant", tool_calls=[call]))
            self._event_ch.send_nowait(llm.ChatChunk(id="1", delta=delta))

    class FakeLLM(llm.LLM):
        def chat(self, *, chat_ctx, tools=None, conn_options=None, **_):
            from livekit.agents import DEFAULT_API_CONNECT_OPTIONS
            return FakeStream(self, chat_ctx=chat_ctx, tools=tools or [],
                              conn_options=conn_options or DEFAULT_API_CONNECT_OPTIONS)

    async def find_order(order_id: str) -> str:     # LiveKit tools are coroutines
        """Look up an order."""
        return the_tool(how)(order_id)

    async def chat():
        provider = None
        if how == "global":     # what an app with its own OpenTelemetry setup does
            from opentelemetry import trace
            provider = otel_provider()
            trace.set_tracer_provider(provider)
        elif how != "plain":
            provider = otel_provider()
            options = {"allow_pii": False} if "off" in how else {}
            set_tracer_provider(provider, metadata={"customer": MARKS["meta"]}, **options)
        session = AgentSession(llm=FakeLLM())
        await session.start(Agent(instructions=SYSTEM, tools=[llm.function_tool(find_order)]))
        await session.run(user_input=USER)
        await session.aclose()
        if provider:
            await asyncio.to_thread(provider.shutdown)
    asyncio.run(chat())


RUN = {"agents": run_agents, "pydantic_ai": run_pydantic_ai, "langchain": run_langchain,
       "litellm": run_litellm, "livekit.agents": run_livekit}


# ---------------------------------------------------------------- the runner
def network_open():
    """Proof that the block works: every one of these has to fail."""
    reached = []
    for target in (("1.1.1.1", 443), ("8.8.8.8", 53), ("example.com", 443)):
        try:
            socket.create_connection(target, 4).close()
            reached.append(target[0])
        except OSError as e:
            print(f"block check  {target[0]:<12} {type(e).__name__}")
    return reached


def note_lookups(event, args):
    """In the child: say which outside names Python code asks for, proxy or not."""
    if event == "socket.getaddrinfo" and args[0] not in (None, "127.0.0.1", "localhost"):
        print(f"ASKED {args[0]}:{args[1]}", file=sys.stderr)


def installed(module):
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


def main():
    if reached := network_open():
        sys.exit(f"The network is open ({', '.join(reached)}). Block it first, see the top of this file.")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Local)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    clean = {k: v for k, v in os.environ.items() if not re.match(
        r"OPENAI|LANG(SMITH|CHAIN|FUSE)|LITELLM|LIVEKIT|OTEL|LOGFIRE|.*_PROXY$|.*(API_KEY|TOKEN|SECRET)",
        k, re.I)}
    failed = False
    with tempfile.TemporaryDirectory() as home:
        for name, (module, extra, how) in CASES.items():
            if sys.argv[1:] and not any(a in name for a in sys.argv[1:]):
                continue
            needs = [module] + (["opentelemetry.sdk"] if OTLP.items() <= extra.items() else [])
            if missing := [m for m in needs if not installed(m)]:
                print(f"\n{name}\n  skipped, not installed: {', '.join(missing)}")
                continue
            Local.traces, Local.asked_for, Local.problems, Local.model_calls = [], set(), [], 0
            env = {**clean, "HOME": home, "OPENAI_API_KEY": "dummy",
                   "OPENAI_BASE_URL": base + "/v1", "LITELLM_LOCAL_MODEL_COST_MAP": "True",
                   "HTTPS_PROXY": base, "HTTP_PROXY": base, "NO_PROXY": "127.0.0.1",
                   **{k: v.format(base=base) for k, v in extra.items()}}
            p = subprocess.run([sys.executable, __file__, "--child", module, how, base],
                               env=env, capture_output=True, text=True, timeout=90)
            Local.asked_for.update(re.findall(r"^ASKED (\S+)", p.stderr, re.M))
            blob = b"\n".join(Local.traces)
            found = [k for k, m in MARKS.items() if m.encode() in blob]
            print(f"\n{name}")
            print(f"  trace requests caught: {len(Local.traces)}, {len(blob)} bytes")
            print(f"  markers in them:       {', '.join(found) or 'none'}")
            print(f"  outside hosts asked:   {', '.join(sorted(Local.asked_for)) or 'none'}")
            crash = p.returncode and MARKS["error"] not in p.stderr
            if crash or Local.problems or Local.model_calls == 0 and module != "livekit.agents":
                failed = True
                print("  THIS CASE DIDN'T RUN PROPERLY", Local.problems, p.stderr[-1500:])
            if os.environ.get("PROBE_DUMP"):
                with open(os.path.join(os.environ["PROBE_DUMP"],
                                       re.sub(r"\W+", "-", name) + ".bin"), "wb") as f:
                    f.write(blob + b"\n---stderr\n" + p.stderr.encode())
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        sys.addaudithook(note_lookups)
        RUN[sys.argv[2]](sys.argv[3], sys.argv[4])
    else:
        main()

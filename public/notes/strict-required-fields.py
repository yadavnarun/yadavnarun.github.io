"""Which optional tool arguments does your framework turn into required ones?

Registers one tool, update_customer(customer_id, email=None, phone=None, language="en"),
in every framework it finds, and prints the schema that really goes over the wire. A fake
LLM on 127.0.0.1 then sends the SHORTEST call that schema allows for "change the email".
No API key, no real model. Anything you don't have installed is skipped.

    python strict-required-fields.py            the table
    python strict-required-fields.py --schema   the raw schemas too

Python 3.10+. Looks for: anthropic, google-genai, instructor, langchain + langchain-openai,
livekit-agents, mcp, openai, openai-agents, pydantic-ai. MIT licence.
"""
import asyncio
import json
import logging
import os
import sys
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false",
                  LANGSMITH_TRACING_V2="false",      # wins over an old LANGCHAIN_TRACING_V2=true
                  PYDANTIC_AI_NO_BANNER="1", NO_PROXY="127.0.0.1")
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)

NAME, SAID = "update_customer", {"customer_id": "c_1", "email": "new@example.com"}
MODEL, CHAT_MODEL = "gpt-5.6-sol", "gpt-4.1"      # only names, nothing is called
wire, got = {}, {}


# ---------- the shortest call a schema allows ----------
def deref(p, root):
    while "$ref" in p:
        node = root
        for key in p["$ref"].lstrip("#/").split("/"):
            node = node[key]
        p = {**node, **{k: v for k, v in p.items() if k != "$ref"}}
    return p


def nullable(p):
    t = p.get("type")
    return p.get("nullable") or t == "null" or (isinstance(t, list) and "null" in t) or any(
        nullable(s) for s in p.get("anyOf", []))


def shortest_call(schema, root=None):
    root, args = root or schema, {}
    for name, p in schema.get("properties", {}).items():
        p = deref(p, root)
        if name in SAID:
            args[name] = SAID[name]
        elif name not in schema.get("required", []):
            continue                                  # allowed to leave it out, so leave it out
        elif p.get("properties"):
            args[name] = shortest_call(p, root)
        else:
            args[name] = None if nullable(p) else p.get("default", "en")
    return args


# ---------- the fake LLM ----------
def find_tool(body):
    for t in body.get("tools", []):
        for f in t.get("functionDeclarations", [t.get("function", t)]):
            if f.get("name") == NAME:
                schema = next(f[k] for k in ("parameters", "input_schema", "parametersJsonSchema",
                                             "parameters_json_schema") if f.get(k))
                return schema, f.get("strict", "not sent")


class FakeLLM(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        text = json.dumps(body)
        done = any(k in text for k in ('"role": "tool"', "function_call_output", '"tool_result"', "functionResponse"))
        if not done:
            wire["schema"], wire["strict"] = find_tool(body)
            wire["args"] = shortest_call(wire["schema"])
        args = json.dumps(wire["args"])
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        events = None
        if self.path.endswith("/chat/completions"):
            call = {"index": 0, "id": "call_1", "type": "function", "function": {"name": NAME, "arguments": args}}
            msg = {"role": "assistant", "content": "ok"} if done else {
                "role": "assistant", "content": None, "tool_calls": [call]}
            choice = {"index": 0, "finish_reason": "stop" if done else "tool_calls"}
            out = {"id": "x", "object": "chat.completion", "created": 1, "model": MODEL, "usage": usage,
                   "choices": [{**choice, "message": msg}]}
            if body.get("stream"):
                events = [{**out, "object": "chat.completion.chunk", "choices": [{**choice, "delta": msg}]}]
        elif self.path.endswith("/responses"):
            item = {"type": "message", "id": "m", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": "ok", "annotations": []}]} if done else {
                "type": "function_call", "id": "f", "call_id": "call_1", "name": NAME, "arguments": args,
                "status": "completed"}
            out = {"id": "r", "object": "response", "created_at": 1, "model": MODEL, "status": "completed",
                   "output": [item], "tools": [], "tool_choice": "auto", "parallel_tool_calls": True,
                   "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                             "input_tokens_details": {"cached_tokens": 0},
                             "output_tokens_details": {"reasoning_tokens": 0}}}
        elif self.path.endswith(":generateContent"):
            part = {"text": "ok"} if done else {"functionCall": {"name": NAME, "args": wire["args"]}}
            out = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        else:
            block = {"type": "text", "text": "ok"} if done else {
                "type": "tool_use", "id": "t1", "name": NAME, "input": wire["args"]}
            out = {"id": "m", "type": "message", "role": "assistant", "model": "claude", "content": [block],
                   "stop_reason": "end_turn" if done else "tool_use", "stop_sequence": None,
                   "usage": {"input_tokens": 1, "output_tokens": 1}}
        data = json.dumps(out).encode()
        if events:
            data = "".join(f"data: {json.dumps(e)}\n\n" for e in events).encode() + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("content-type", "text/event-stream" if events else "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ---------- the tool, exactly as most people write it ----------
def update_customer(customer_id: str, email: str | None = None, phone: str | None = None,
                    language: str = "en") -> str:
    """Update a customer.

    Args:
        customer_id: Which customer.
        email: New email.
        phone: New phone.
        language: Language code.
    """
    got.update(email=email, phone=phone, language=language)
    return "saved"


def patch_model():
    from pydantic import BaseModel
    fields = {"customer_id": str, "email": str | None, "phone": str | None, "language": str}
    return type("CustomerPatch", (BaseModel,), {
        "__annotations__": fields, "__doc__": "Update a customer.", "email": None, "phone": None, "language": "en"})


# ---------- one function per setup ----------
def agents_run(api, mcp=None, **tool_options):
    from agents import Agent, OpenAIChatCompletionsModel, OpenAIResponsesModel, Runner, function_tool
    from openai import AsyncOpenAI
    cls = OpenAIResponsesModel if api == "responses" else OpenAIChatCompletionsModel
    model = cls(MODEL if api == "responses" else CHAT_MODEL, AsyncOpenAI(base_url=URL + "/v1", api_key="x"))

    async def go():
        if mcp is None:
            agent = Agent(name="a", model=model, tools=[function_tool(update_customer, **tool_options)])
            return await Runner.run(agent, "hi")
        from agents.mcp import MCPServerStdio
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            log = os.path.join(tmp, "got.json")
            params = {"command": sys.executable, "args": ["-I", os.path.abspath(__file__), "--mcp", mcp, log]}
            async with MCPServerStdio(params, client_session_timeout_seconds=30) as server:
                await Runner.run(Agent(name="a", model=model, mcp_servers=[server], mcp_config=tool_options), "hi")
            with open(log) as f:
                got.update(json.load(f))
    asyncio.run(go())


def anthropic_run(**options):
    from anthropic import Anthropic, beta_tool
    client = Anthropic(base_url=URL, api_key="x")
    client.beta.messages.tool_runner(model="claude-opus-5", max_tokens=99, tools=[beta_tool(**options)(update_customer)],
                                     messages=[{"role": "user", "content": "hi"}]).until_done()


def google_run():
    from google import genai
    client = genai.Client(api_key="x", http_options={"base_url": URL})
    client.models.generate_content(model="gemini-3.7-flash", contents="hi", config={"tools": [update_customer]})


def langchain_run(responses, strict):
    from langchain.agents import create_agent
    from langchain.agents.middleware import wrap_model_call
    from langchain_openai import ChatOpenAI

    @wrap_model_call
    def set_strict(request, handler):
        return handler(request.override(model_settings={**request.model_settings, "strict": strict}))
    llm = ChatOpenAI(model=MODEL if responses else CHAT_MODEL, base_url=URL + "/v1", api_key="x", use_responses_api=responses)
    agent = create_agent(llm, tools=[update_customer], middleware=[] if strict is None else [set_strict])
    agent.invoke({"messages": [("user", "hi")]})


def pydantic_ai_run(responses, strict):
    from pydantic_ai import Agent, Tool
    from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = (OpenAIResponsesModel if responses else OpenAIChatModel)(
        MODEL if responses else CHAT_MODEL, provider=OpenAIProvider(base_url=URL + "/v1", api_key="x"))
    Agent(model, tools=[Tool(update_customer, strict=strict)]).run_sync("hi")


def livekit_run():
    from livekit.agents import inference, llm

    async def go():
        tool = llm.function_tool(update_customer)
        ctx = llm.ChatContext.empty()
        ctx.add_message(role="user", content="hi")
        model = inference.LLM("openai/" + CHAT_MODEL, base_url=URL + "/v1", api_key="x", api_secret="x")
        async with model.chat(chat_ctx=ctx, tools=[tool]) as stream:
            calls = [c async for chunk in stream if chunk.delta for c in chunk.delta.tool_calls]
        await llm.utils.execute_function_call(calls[0], llm.ToolContext([tool]))
    asyncio.run(go())


def openai_run():
    from openai import OpenAI, pydantic_function_tool
    r = OpenAI(base_url=URL + "/v1", api_key="x").chat.completions.parse(
        model=CHAT_MODEL, messages=[{"role": "user", "content": "hi"}], tools=[pydantic_function_tool(patch_model(), name=NAME)])
    got.update(r.choices[0].message.tool_calls[0].function.parsed_arguments.model_dump(exclude={"customer_id"}))


def instructor_run(mode):
    import instructor
    from openai import OpenAI
    model = patch_model()
    model.__name__ = NAME
    client = instructor.from_openai(OpenAI(base_url=URL + "/v1", api_key="x"), mode=getattr(instructor.Mode, mode))
    r = client.chat.completions.create(model=CHAT_MODEL, messages=[{"role": "user", "content": "hi"}], response_model=model)
    got.update(r.model_dump(exclude={"customer_id"}))


def mcp_server(kind, log):
    """'python' lets the SDK write the schema. 'plain' is the shape zod .optional() gives you in a Node server."""
    def save(args):
        with open(log, "w") as f:
            json.dump({k: args.get(k, "LEFT OUT") for k in ("email", "phone", "language")}, f)
    if kind == "python":
        from mcp.server.mcpserver import MCPServer
        server = MCPServer("crm")

        @server.tool(name=NAME)
        def tool(customer_id: str, email: str | None = None, phone: str | None = None, language: str = "en") -> str:
            save({"email": email, "phone": phone, "language": language})
            return "saved"
        return server.run()
    import mcp.types as t
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server
    text = {"type": "string"}
    schema = {"type": "object", "properties": {k: dict(text) for k in ("customer_id", "email", "phone", "language")},
              "required": ["customer_id"]}

    async def tools(ctx, params):
        return t.ListToolsResult(tools=[t.Tool(name=NAME, description="Update a customer.", input_schema=schema)])

    async def call(ctx, params):
        save(params.arguments)
        return t.CallToolResult(content=[t.TextContent(type="text", text="saved")])

    async def main():
        server = Server("crm", on_list_tools=tools, on_call_tool=call)
        async with stdio_server() as (r, w):
            await server.run(r, w, server.create_initialization_options())
    asyncio.run(main())


SETUPS = [
    ("anthropic", "Anthropic tool runner", anthropic_run),
    ("anthropic", "Anthropic tool runner, strict=True", lambda: anthropic_run(strict=True)),
    ("google-genai", "Google Gen AI, Python function", google_run),
    ("instructor", "Instructor, Mode.TOOLS", lambda: instructor_run("TOOLS")),
    ("instructor", "Instructor, Mode.TOOLS_STRICT", lambda: instructor_run("TOOLS_STRICT")),
    ("langchain-openai", "LangChain agent, chat", lambda: langchain_run(False, None)),
    ("langchain-openai", "LangChain agent, responses", lambda: langchain_run(True, None)),
    ("langchain-openai", "LangChain agent, chat, strict=True", lambda: langchain_run(False, True)),
    ("langchain-openai", "LangChain agent, responses, strict=True", lambda: langchain_run(True, True)),
    ("livekit-agents", "LiveKit Agents, inference.LLM", livekit_run),
    ("openai", "OpenAI pydantic_function_tool", openai_run),
    ("openai-agents", "OpenAI Agents, chat", lambda: agents_run("chat")),
    ("openai-agents", "OpenAI Agents, responses", lambda: agents_run("responses")),
    ("openai-agents", "OpenAI Agents, strict_mode=False", lambda: agents_run("responses", strict_mode=False)),
    ("openai-agents", "OpenAI Agents, MCP python", lambda: agents_run("responses", "python")),
    ("openai-agents", "OpenAI Agents, MCP python, to strict",
     lambda: agents_run("responses", "python", convert_schemas_to_strict=True)),
    ("openai-agents", "OpenAI Agents, MCP plain", lambda: agents_run("responses", "plain")),
    ("openai-agents", "OpenAI Agents, MCP plain, to strict",
     lambda: agents_run("responses", "plain", convert_schemas_to_strict=True)),
    ("pydantic-ai-slim", "Pydantic AI, chat", lambda: pydantic_ai_run(False, None)),
    ("pydantic-ai-slim", "Pydantic AI, responses", lambda: pydantic_ai_run(True, None)),
    ("pydantic-ai-slim", "Pydantic AI, chat, strict=True", lambda: pydantic_ai_run(False, True)),
    ("pydantic-ai-slim", "Pydantic AI, responses, strict=True", lambda: pydantic_ai_run(True, True)),
]


def main():
    print(f"{'setup':<41}{'strict':<10}{'required besides id':<24}{'phone in call':<15}function got")
    for package, label, run in SETUPS:
        wire.clear()
        got.clear()
        try:
            version(package)
        except PackageNotFoundError:
            continue
        try:
            run()
            error = ""
        except Exception as e:
            error = f"  {type(e).__name__}: {e}"[:300]
        if "args" not in wire:
            print(f"{label:<41}no tool reached the server{error}")
            continue
        required = [k for k in wire["schema"].get("required", []) if k != "customer_id"]
        phone = json.dumps(wire["args"]["phone"]) if "phone" in wire["args"] else "left out"
        tool = " ".join(f"{k}={got[k]!r}" for k in ("phone", "language") if k in got)
        print(f"{label:<41}{str(wire['strict']):<10}{', '.join(required) or '-':<24}{phone:<15}{tool}{error}")
        if "--schema" in sys.argv:
            print("   ", json.dumps(wire["schema"]["properties"]))
    names = sorted({p for p, _, _ in SETUPS} | {"langchain", "mcp", "pydantic"})
    have = []
    for p in names:
        try:
            have.append(f"{p} {version(p)}")
        except PackageNotFoundError:
            pass
    print("\n" + ", ".join(have))


if __name__ == "__main__":
    if "--mcp" in sys.argv:
        mcp_server(*sys.argv[sys.argv.index("--mcp") + 1:])
    else:
        http = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLM)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        URL = f"http://127.0.0.1:{http.server_port}"
        main()

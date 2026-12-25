#!/usr/bin/env python3
"""stringified-args.py: the model sends a list, an object or a number as text. What does each library do?

A fake model server on 127.0.0.1 makes one tool call with exactly the arguments in CASES (LiveKit and MCP get
the same call directly, without a model). The script prints what the tool got, or the text the model got back
when the tool didn't run. All data is made up. No API key, no internet.

    python stringified-args.py            one line per library and case, then the exact error texts
    python stringified-args.py --json     everything as JSON

It tests what you have installed and skips the rest: anthropic, google-genai, instructor, langchain +
langchain-openai, litellm, livekit-agents, mcp 2.x, openai-agents, pydantic-ai-slim. Python 3.11+.
"""
import asyncio, http.server, importlib.metadata as md, json, logging, os, sys, threading, warnings
from typing import Any

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", PYDANTIC_AI_NO_BANNER="1",
                  LITELLM_LOCAL_MODEL_COST_MAP="True", NO_PROXY="127.0.0.1")
for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ[key] = "dummy"
for key in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
    os.environ.pop(key, None)
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")

from pydantic import BaseModel


class Address(BaseModel):
    city: str
    zip: str


class Order(BaseModel):
    tags: list[str]


LIST, OBJ = '["red", "blue"]', '{"a": 1}'
CASES = {           # name: (type hint of the parameter, what the model sends, what the tool should get)
    "list": (list[str], LIST, ["red", "blue"]),
    "dict": (dict[str, int], OBJ, {"a": 1}),
    "model": (Address, '{"city": "Springfield", "zip": "01101"}', Address(city="Springfield", zip="01101")),
    "list inside a model": (Order, {"tags": LIST}, Order(tags=["red", "blue"])),
    "models inside a list": (list[Address], ['{"city": "Springfield", "zip": "01101"}'], [Address(city="Springfield", zip="01101")]),
    "int": (int, "3", 3),
    "bool": (bool, "false", False),
    "null for int or None": (int | None, "null", None),
    "null for list or None": (list[str] | None, "null", None),
    "list or None": (list[str] | None, LIST, ["red", "blue"]),
    "list, encoded twice": (list[str], json.dumps(LIST), ["red", "blue"]),
    "list, Python quotes": (list[str], "['red', 'blue']", ["red", "blue"]),
    # from here on the text is what was meant
    "plain text for a list": (list[str], "red", "an error"),
    "str": (str, LIST, LIST),
    "str or None": (str | None, LIST, LIST),
    "str or list": (str | list[str], LIST, LIST),
    "str or dict": (str | dict[str, Any], OBJ, OBJ),
    "str or int": (str | int, "0042", "0042"),
    "Any": (Any, OBJ, OBJ),
    "Any, the text null": (Any, "null", "null"),
}
NOTHING = object()
got = NOTHING


def make_tool(hint, is_async=False):
    def save(name, value):
        """Save one value.

        Args:
            name: Where to save it.
            value: The value.
        """
        global got
        got = value
        return "saved"

    async def asave(name, value):
        return save(name, value)
    f = asave if is_async else save
    f.__name__, f.__doc__, f.__annotations__ = "save", save.__doc__, {"name": str, "value": hint, "return": str}
    return f


class FakeModel(http.server.BaseHTTPRequestHandler):
    """Speaks OpenAI chat completions, Anthropic messages and Gemini. First answer: the tool call. Then: bye."""
    args, name, requests = {}, "save", []

    def log_message(self, *a):
        pass

    def do_POST(self):
        FakeModel.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        call, name, args = len(FakeModel.requests) == 1, FakeModel.name, FakeModel.args
        if "messages" in self.path:
            block = {"type": "tool_use", "id": "t1", "name": name, "input": args} if call else {"type": "text", "text": "bye"}
            out = {"id": "m1", "type": "message", "role": "assistant", "model": "fake", "content": [block], "stop_sequence": None,
                   "stop_reason": "tool_use" if call else "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}
        elif "generateContent" in self.path:
            part = {"functionCall": {"name": name, "args": args}} if call else {"text": "bye"}
            out = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        else:
            msg = {"role": "assistant", "content": None if call else "bye"}
            if call:
                msg["tool_calls"] = [{"id": "t1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]
            out = {"id": "c1", "object": "chat.completion", "created": 0, "model": "fake",
                   "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def model_sees(body):
    """The text of the tool result in the SDK's second request."""
    if "contents" in body:
        return json.dumps(body["contents"][-1]["parts"][-1]["functionResponse"]["response"], ensure_ascii=False)
    content = body["messages"][-1]["content"]
    if isinstance(content, list):
        content = content[-1].get("content", content[-1].get("text"))
    return content if isinstance(content, str) else "".join(b["text"] for b in content)


# ---- one runner per library, default settings
async def anthropic(url, hint):
    from anthropic import Anthropic, beta_tool
    runner = Anthropic(base_url=url, max_retries=0).beta.messages.tool_runner(
        model="fake", max_tokens=100, tools=[beta_tool(make_tool(hint))], messages=[{"role": "user", "content": "go"}])
    await asyncio.to_thread(runner.until_done)


async def google(url, hint):
    from google import genai
    client = genai.Client(api_key="dummy", http_options={"base_url": url})
    await asyncio.to_thread(client.models.generate_content, model="fake", contents="go", config={"tools": [make_tool(hint)]})


async def instructor(url, hint):
    import instructor
    from openai import OpenAI
    from pydantic import create_model
    global got
    model = create_model("save", name=(str, ...), value=(hint, ...))
    client = instructor.from_openai(OpenAI(base_url=url, max_retries=0))
    try:
        got = (await asyncio.to_thread(client.chat.completions.create, model="fake", response_model=model, max_retries=2,
                                       messages=[{"role": "user", "content": "go"}])).value
    except Exception:
        if len(FakeModel.requests) < 2:      # the second answer is only "bye", so it always fails after the repair request
            raise


async def langchain(url, hint):
    from langchain.agents import create_agent
    from langchain_openai import ChatOpenAI
    model = ChatOpenAI(model="fake", base_url=url, max_retries=0, use_responses_api=False)
    await create_agent(model, tools=[make_tool(hint)]).ainvoke({"messages": [("user", "go")]})


async def litellm(url, hint):
    import litellm
    r = await litellm.acompletion(model="openai/fake", api_base=url, messages=[{"role": "user", "content": "go"}], max_retries=0)
    make_tool(hint)(**json.loads(r.choices[0].message.tool_calls[0].function.arguments))


async def livekit(url, hint):
    from livekit.agents import function_tool, llm
    tool = function_tool(make_tool(hint, is_async=True))
    call = llm.FunctionCall(call_id="t1", name="save", arguments=json.dumps(FakeModel.args))
    r = await llm.execute_function_call(llm.FunctionToolCall(name="save", arguments=call.arguments, call_id="t1"), llm.ToolContext([tool]))
    return r.fnc_call_out.output


async def mcp(url, hint):
    from mcp import Client
    from mcp.server.mcpserver import MCPServer
    server = MCPServer("test")
    server.tool()(make_tool(hint))
    async with Client(server) as client:
        return (await client.call_tool("save", FakeModel.args)).content[0].text


async def openai_agents(url, hint):
    from agents import Agent, OpenAIChatCompletionsModel, Runner, UserError, function_tool
    from openai import AsyncOpenAI
    model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=url, max_retries=0))
    try:
        tool = function_tool(make_tool(hint))
    except UserError:                        # its strict schema can't describe a free-form dict or Any
        tool = function_tool(make_tool(hint), strict_mode=False)
    await Runner.run(Agent(name="a", model=model, tools=[tool]), "go")


async def pydantic_ai(url, hint):
    from openai import AsyncOpenAI
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=AsyncOpenAI(base_url=url, max_retries=0)))
    await Agent(model, tools=[make_tool(hint)]).run("go")


LIBRARIES = {
    "Anthropic SDK tool runner": (anthropic, "anthropic"),
    "Google Gen AI SDK": (google, "google-genai"),
    "Instructor": (instructor, "instructor"),
    "LangChain create_agent": (langchain, "langchain"),
    "LiteLLM, own loop": (litellm, "litellm"),
    "LiveKit Agents": (livekit, "livekit-agents"),
    "MCP Python SDK server": (mcp, "mcp"),
    "OpenAI Agents SDK": (openai_agents, "openai-agents"),
    "Pydantic AI": (pydantic_ai, "pydantic-ai-slim"),
}


async def once(run, url, case, control=False):
    """One call. With control=True the model sends the real value, which should always work."""
    global got
    hint, sent, wanted = CASES[case]
    if control:
        sent = json.loads(json.dumps(wanted, default=lambda m: m.model_dump()))
    got, FakeModel.requests, FakeModel.args = NOTHING, [], {"name": "x", "value": sent}
    text = died = None
    try:
        text = await asyncio.wait_for(run(url, hint), 30)
    except (Exception, ExceptionGroup) as e:
        while isinstance(e, ExceptionGroup):
            e = e.exceptions[0]
        died = f"{type(e).__name__}: {e}"
    if len(FakeModel.requests) > 1:
        text = model_sees(FakeModel.requests[1])
    if got is not NOTHING:
        same = type(got) is type(wanted) and got == wanted or control and got == sent
        return {"result": "ok" if same else "TURNED INTO" if wanted == sent else "WRONG VALUE", "tool_got": repr(got), "died": died}
    if text is None:
        return {"result": "run died", "died": died}
    # clear: says what the argument should be. The second kind names the type, but not that it got a text.
    result = ("clear error" if "value" in text and "Input should be" in text else
              "HIDES TYPE" if "not compatible with" in text or "cannot be converted" in text else "VAGUE ERROR")
    return {"result": result, "model_sees": text, "died": died}


async def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, results = f"http://127.0.0.1:{server.server_port}", {}
    for name, (run, package) in LIBRARIES.items():
        try:
            version = md.version(package)
        except md.PackageNotFoundError:
            print(f"skipped {name}: not installed", file=sys.stderr)
            continue
        rows = results[f"{name} {version}"] = {case: await once(run, url, case) for case in CASES}
        for case, (_, sent, wanted) in CASES.items():
            if wanted not in (sent, "an error") and (c := await once(run, url, case, control=True))["result"] != "ok":
                rows[case]["with_the_real_value"] = c
    server.shutdown()
    if "--json" in sys.argv:
        return print(json.dumps(results, indent=1, ensure_ascii=False))
    for name, rows in results.items():
        print(f"\n===== {name}")
        for case, r in rows.items():
            print(f"  {case:24}{r['result']:13}{r.get('tool_got', '')}{'  (fails with the real value too)' if 'with_the_real_value' in r else ''}")
        text = rows["list"].get("model_sees")
        if text:
            print("  -- what the model reads in the case 'list':\n     " + text.replace("\n", "\n     "))


if __name__ == "__main__":
    asyncio.run(main())
